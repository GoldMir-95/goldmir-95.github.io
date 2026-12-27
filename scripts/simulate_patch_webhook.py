#!/usr/bin/env python3
"""171-A: 패치/핫픽스 웹훅 델타 풀 파이프라인 로컬 원샷 검증기.

    python3 scripts/simulate_patch_webhook.py            # 사람이 읽는 요약 + 전 시나리오 PASS/FAIL
    python3 scripts/simulate_patch_webhook.py --json     # 기계가 읽는 JSON (전부 PASS 면 exit 0)
    python3 scripts/simulate_patch_webhook.py --now 1798340400
    python3 scripts/simulate_patch_webhook.py --out-dir /tmp/nexa-171a-sim

검증 범위 (네트워크 없음 · 저장소 파일 수정 없음)
  1. `scripts/build_overlay_bundle.py` 로 TFT·LoL·실버 팰리스 경량 번들을 임시 폴더에 빌드
     (비압축·gzip 모두 < 50KB, ETag·checksum 계약 검증). 저장소의 overlay-app/api/generated/** 는 건드리지 않는다.
  2. 게임별 패치(patch) → 핫픽스(hotfix) 이벤트를 만들어
     - X-Nexa-Signature: `sha256=<hex>` (HMAC-SHA256, 서명 문자열 `<X-Nexa-Timestamp>.<raw body bytes>`)
     - X-Nexa-Timestamp / X-Nexa-Event-Id 헤더와 함께 로컬 수신기(OverlayWebhookReceiver)로 전송
     - 재생 공격(now±301s > 300s 허용 오차) → 401 stale_timestamp
     - 변조 서명·변조 본문 → 401 invalid_signature
     - 정상 → 200 applied:true
     - 같은 event_id·같은 본문 재전송 → 200 duplicate:true (멱등)
     - 같은 event_id·다른 본문 → 409 event_id_conflict (충돌)
     - 순번 건너뜀 → 202 sequence_gap · 스냅샷 기준 불일치 → 202 snapshot_mismatch · 지난 순번 → 200 stale
  3. 델타 적용 후 새 전체 스냅샷을 `build_overlay_bundle.make_bundle` 로 다시 계산해
     - 새 ETag 가 이벤트의 snapshot_etag 와 일치하고 이전 ETag 와 달라짐
     - 클라이언트 캐시 ETag 가 새 ETag 로 갱신됨
     - `If-None-Match: <새 ETag>` → 304(빈 본문), `<이전 ETag>` → 200(새 번들), 약한 ETag(W/) → 200
     - 새 번들도 < 50KB · checksum = etag 해시

수신기 규칙은 `overlay-app/api/webhook-delta-spec.json` x-nexa 와
`nextjs-app/src/lib/overlay-webhook.ts`(153-A) 구현을 그대로 옮긴 것이다(비밀·시각·저장소는 로컬 시뮬레이션).
비밀은 `NEXA_OVERLAY_WEBHOOK_SECRET` 환경변수가 있으면 그 값을, 없으면 시뮬레이션 전용 기본값을 쓴다
(기본값은 테스트 전용이며 실제 배포 비밀이 아니다).
"""
from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import hmac
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
SPEC_PATH = ROOT / "overlay-app" / "api" / "webhook-delta-spec.json"
BUNDLE_BUILDER_PATH = SCRIPTS_DIR / "build_overlay_bundle.py"

TASK = "171-A"
SIM_SCHEMA_VERSION = "1.0"
DEFAULT_SECRET = "nexa-171a-sim-webhook-secret"  # 시뮬레이션 전용(실제 배포 비밀 아님)
SECRET_ENV = "NEXA_OVERLAY_WEBHOOK_SECRET"
DEFAULT_NOW_SEC = 1798340400  # 2026-12-27T12:00:00+09:00 — 결정론적 고정 시계

SIGNATURE_HEADER = "X-Nexa-Signature"
TIMESTAMP_HEADER = "X-Nexa-Timestamp"
EVENT_ID_HEADER = "X-Nexa-Event-Id"
MAX_BODY_BYTES = 65536
TIMESTAMP_TOLERANCE_SEC = 300
RETENTION_HOURS = 168
SUPPORTED_GAMES: tuple[str, ...] = ("tft", "lol", "silver-palace")
EVENT_TYPES = ("patch", "hotfix")
DELTA_ENTITIES = ("deck", "item", "augment", "mission", "character", "boss", "fact")
DELTA_CHANGES = ("added", "updated", "removed")
MAX_BUNDLE_BYTES = 51200  # < 50KB 계약 (146-A)
ETAG_RE = re.compile(r'^"sha256-[0-9a-f]{64}"$')
CHECKSUM_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
EVENT_ID_RE = re.compile(r"^evt_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
SIGNATURE_RE = re.compile(r"^sha256=([0-9a-f]{64})$")
TIMESTAMP_RE = re.compile(r"^\d{1,12}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")


# --------------------------------------------------------------------------- #
# 공통 유틸
# --------------------------------------------------------------------------- #
def canonical_json(obj: Any) -> str:
    """build_overlay_bundle.py · 146-A · 152-A 와 같은 정규 JSON(키 정렬·공백 없음·UTF-8)."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def gzip_size(raw: bytes) -> int:
    return len(gzip.compress(raw, compresslevel=9, mtime=0))


def load_spec(path: Path = SPEC_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_bundle_builder():
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    import build_overlay_bundle  # noqa: WPS433 (저장소 단일 빌더 모듈)

    return build_overlay_bundle


# --------------------------------------------------------------------------- #
# 서명 — HMAC-SHA256(secret, "<timestamp>.<raw body bytes>")
# --------------------------------------------------------------------------- #
def compute_signature(secret: str, timestamp: str, raw_body: bytes) -> str:
    mac = hmac.new(secret.encode("utf-8"), timestamp.encode("ascii") + b"." + raw_body, hashlib.sha256)
    return "sha256=" + mac.hexdigest()


def _constant_time_hex_equal(expected_hex: str, actual_hex: str) -> bool:
    if not re.fullmatch(r"[0-9a-f]{64}", expected_hex) or not re.fullmatch(r"[0-9a-f]{64}", actual_hex):
        return False
    return hmac.compare_digest(expected_hex, actual_hex)


def verify_signature(secret: str, timestamp: str | None, signature: str | None, raw_body: bytes) -> bool:
    if not timestamp or not signature:
        return False
    match = SIGNATURE_RE.fullmatch(signature.strip())
    if not match:
        return False
    expected = compute_signature(secret, timestamp, raw_body)[len("sha256="):]
    return _constant_time_hex_equal(expected, match.group(1))


def is_fresh_timestamp(timestamp: str, now_sec: int) -> bool:
    if not TIMESTAMP_RE.fullmatch(timestamp):
        return False
    ts = int(timestamp, 10)
    return abs(now_sec - ts) <= TIMESTAMP_TOLERANCE_SEC


def build_headers(secret: str, timestamp: int | str, raw_body: bytes, event_id: str) -> dict[str, str]:
    ts = str(timestamp)
    return {
        "Content-Type": "application/json; charset=utf-8",
        TIMESTAMP_HEADER: ts,
        EVENT_ID_HEADER: event_id,
        SIGNATURE_HEADER: compute_signature(secret, ts, raw_body),
    }


def _header(headers: dict[str, str], name: str) -> str | None:
    lower = name.lower()
    for key, value in headers.items():
        if key.lower() == lower:
            return value
    return None


# --------------------------------------------------------------------------- #
# 스키마 검증 — webhook-delta-spec.json(2020-12) 부분집합 (외부 패키지 없음)
# --------------------------------------------------------------------------- #
def _is_type(value: Any, name: str) -> bool:
    if name == "null":
        return value is None
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "array":
        return isinstance(value, list)
    if name == "object":
        return isinstance(value, dict)
    return False


def validate_schema(instance: Any, schema: dict[str, Any], root: dict[str, Any] | None = None, path: str = "$") -> list[str]:
    """webhook-delta-spec.json 이 쓰는 키워드만 구현한 최소 JSON Schema 검증기."""
    if root is None:
        root = schema
    errors: list[str] = []

    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            return [f"{path}: 로컬 $ref 만 지원: {ref}"]
        target: Any = root
        for part in ref[2:].split("/"):
            target = target[part]
        errors += validate_schema(instance, target, root, path)

    if "anyOf" in schema:
        if not any(not validate_schema(instance, sub, root, path) for sub in schema["anyOf"]):
            errors.append(f"{path}: anyOf 조건을 만족하지 않음")

    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(instance, t) for t in types):
            return errors + [f"{path}: type {types} 기대, 실제 {type(instance).__name__}"]

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: const {schema['const']!r} 기대")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: enum {schema['enum']!r} 밖")

    if isinstance(instance, str):
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: pattern 불일치")
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: minLength {schema['minLength']} 미만")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: maxLength {schema['maxLength']} 초과")
        if schema.get("format") == "date-time" and not DATETIME_RE.fullmatch(instance):
            errors.append(f"{path}: date-time 형식 아님")
    elif isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: minimum {schema['minimum']} 미만")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: maximum {schema['maximum']} 초과")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: minItems {schema['minItems']} 미만")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: maxItems {schema['maxItems']} 초과")
        if isinstance(schema.get("items"), dict):
            for idx, item in enumerate(instance):
                errors += validate_schema(item, schema["items"], root, f"{path}[{idx}]")

    if isinstance(instance, dict):
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            errors.append(f"{path}: minProperties {schema['minProperties']} 미만")
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: 필수 키 {key!r} 누락")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                errors += validate_schema(value, props[key], root, f"{path}.{key}")
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: 허용되지 않은 키 {key!r}")
    elif "required" in schema:
        errors.append(f"{path}: object 가 필요한데 {type(instance).__name__}")
    return errors


def validate_payload(doc: Any, spec: dict[str, Any] | None = None) -> list[str]:
    spec = spec or load_spec()
    errors = validate_schema(doc, spec)
    if not errors and isinstance(doc, dict):
        prev = doc.get("previous_snapshot_etag")
        if isinstance(prev, str) and prev == doc.get("snapshot_etag"):
            errors.append("$.snapshot_etag: previous_snapshot_etag 와 같을 수 없음")
    return errors


# --------------------------------------------------------------------------- #
# 로컬 수신기 — nextjs-app/src/lib/overlay-webhook.ts(153-A) 와 같은 순서·응답
# --------------------------------------------------------------------------- #
@dataclass
class WebhookResponse:
    status: int
    body: dict[str, Any]


class OverlayWebhookReceiver:
    """메모리 저장소 기반 로컬 수신기. 네트워크·DB 없음."""

    def __init__(self, secret: str, spec: dict[str, Any] | None = None):
        self.secret = secret
        self.spec = spec or load_spec()
        self.events: dict[str, dict[str, Any]] = {}
        self.states: dict[str, dict[str, Any]] = {}

    def seed_snapshot(self, game_slug: str, snapshot_etag: str) -> None:
        """GET /api/overlay/v1/{game} 전체 스냅샷이 먼저 발행된 상태(계약 snapshot_baseline.current_snapshot)."""
        self.states[game_slug] = {"last_sequence": 0, "snapshot_etag": snapshot_etag}

    def state_of(self, game_slug: str) -> dict[str, Any] | None:
        state = self.states.get(game_slug)
        return copy.deepcopy(state) if state else None

    def handle(self, headers: dict[str, str], raw_body: bytes, now_sec: int) -> WebhookResponse:
        # 1) 본문 크기
        if len(raw_body) > MAX_BODY_BYTES:
            return WebhookResponse(413, {"ok": False, "code": "payload_too_large", "max_bytes": MAX_BODY_BYTES})

        # 2) 비밀 — 없으면 어떤 요청도 받지 않는다(fail closed)
        secret = (self.secret or "").strip()
        if not secret:
            return WebhookResponse(503, {"ok": False, "code": "webhook_not_configured"})

        # 3) 타임스탬프 ±300초 재생 공격 차단
        timestamp = _header(headers, TIMESTAMP_HEADER)
        if not timestamp or not TIMESTAMP_RE.fullmatch(timestamp):
            return WebhookResponse(401, {"ok": False, "code": "stale_timestamp"})
        if not is_fresh_timestamp(timestamp, now_sec):
            return WebhookResponse(401, {"ok": False, "code": "stale_timestamp"})

        # 4) HMAC-SHA256 상수시간 검증
        signature = _header(headers, SIGNATURE_HEADER)
        if not verify_signature(secret, timestamp, signature, raw_body):
            return WebhookResponse(401, {"ok": False, "code": "invalid_signature"})

        # 5) JSON · 스키마
        try:
            parsed = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return WebhookResponse(400, {"ok": False, "code": "invalid_json"})
        errors = validate_payload(parsed, self.spec)
        if errors:
            return WebhookResponse(400, {"ok": False, "code": "invalid_payload", "errors": errors[:20]})
        payload: dict[str, Any] = parsed

        # 6) 헤더 X-Nexa-Event-Id == 본문 event_id
        header_event_id = _header(headers, EVENT_ID_HEADER)
        if not header_event_id or header_event_id != payload["event_id"]:
            return WebhookResponse(400, {"ok": False, "code": "event_id_mismatch"})

        # 7) event_id 멱등 — 같은 본문 200 duplicate · 다른 본문 409 conflict
        fingerprint = sha256_hex(raw_body)
        existing = self.events.get(payload["event_id"])
        if existing is not None:
            if existing["fingerprint"] == fingerprint:
                return WebhookResponse(200, {"ok": True, "duplicate": True, "event_id": payload["event_id"]})
            return WebhookResponse(409, {"ok": False, "code": "event_id_conflict", "event_id": payload["event_id"]})

        # 8) 게임별 순번 · 스냅샷 기준선
        state = self.states.get(payload["game_slug"])
        if state is not None:
            if payload["sequence"] <= state["last_sequence"]:
                return WebhookResponse(
                    200,
                    {"ok": True, "stale": True, "event_id": payload["event_id"], "sequence": payload["sequence"]},
                )
            if payload["sequence"] != state["last_sequence"] + 1:
                return WebhookResponse(
                    202,
                    {
                        "ok": True,
                        "snapshot_required": True,
                        "code": "sequence_gap",
                        "event_id": payload["event_id"],
                        "expected_sequence": state["last_sequence"] + 1,
                    },
                )
            if payload["previous_snapshot_etag"] != state["snapshot_etag"]:
                return WebhookResponse(
                    202,
                    {"ok": True, "snapshot_required": True, "code": "snapshot_mismatch", "event_id": payload["event_id"]},
                )
        else:
            # 최초 발행: sequence 1 + previous_snapshot_etag null 만 허용
            if payload["sequence"] != 1:
                return WebhookResponse(
                    202,
                    {
                        "ok": True,
                        "snapshot_required": True,
                        "code": "sequence_gap",
                        "event_id": payload["event_id"],
                        "expected_sequence": 1,
                    },
                )
            if payload["previous_snapshot_etag"] is not None:
                return WebhookResponse(
                    202,
                    {"ok": True, "snapshot_required": True, "code": "snapshot_mismatch", "event_id": payload["event_id"]},
                )

        # 9) 적용
        self.events[payload["event_id"]] = {
            "event_id": payload["event_id"],
            "game_slug": payload["game_slug"],
            "sequence": payload["sequence"],
            "snapshot_etag": payload["snapshot_etag"],
            "fingerprint": fingerprint,
            "received_at": now_sec,
        }
        self.states[payload["game_slug"]] = {
            "last_sequence": payload["sequence"],
            "snapshot_etag": payload["snapshot_etag"],
        }
        return WebhookResponse(
            200,
            {
                "ok": True,
                "applied": True,
                "event_id": payload["event_id"],
                "sequence": payload["sequence"],
                "game_slug": payload["game_slug"],
            },
        )


# --------------------------------------------------------------------------- #
# 오버레이 번들 — build_overlay_bundle.py 재사용 + 델타 적용/ETag 재계산
# --------------------------------------------------------------------------- #
def bundle_digest(bundle: dict[str, Any]) -> str:
    payload = {k: bundle[k] for k in ("schema_version", "game_slug", "patch_version", "updated_at", "ttl_sec", "data")}
    return sha256_hex(canonical_json(payload).encode("utf-8"))


def verify_bundle_contract(bundle: dict[str, Any]) -> bool:
    digest = bundle_digest(bundle)
    return bundle.get("etag") == f'"sha256-{digest}"' and bundle.get("checksum") == f"sha256:{digest}"


def apply_delta_to_bundle(bundle: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    """델타 이벤트를 직전 전체 스냅샷에 적용해 새 전체 스냅샷을 만든다(시뮬레이션 전용 로컬 스냅샷).

    실제 머지 파이프라인에서는 원천 데이터가 바뀌어 build_overlay_bundle.py 가 새 번들을 만든다.
    여기서는 원천 파일을 수정할 수 없으므로(수정 금지: data/**), `data.applied_deltas` 에
    적용 이력을 덧붙인 새 데이터로 같은 `make_bundle` 함수를 호출해 ETag·checksum 을 다시 계산한다.
    """
    bob = _load_bundle_builder()
    data = copy.deepcopy(bundle["data"])
    log = data.setdefault("applied_deltas", [])
    log.append(
        {
            "event_id": event["event_id"],
            "event_type": event["event_type"],
            "sequence": event["sequence"],
            "patch_version": event["patch_version"],
            "occurred_at": event["occurred_at"],
            "delta_items": copy.deepcopy(event["delta_items"]),
        }
    )
    return bob.make_bundle(bundle["game_slug"], event["patch_version"], event["occurred_at"], data)


def serialize_bundle(bundle: dict[str, Any]) -> bytes:
    return (canonical_json(bundle) + "\n").encode("utf-8")


def conditional_get(snapshot_bundle: dict[str, Any], snapshot_bytes: bytes, if_none_match: str | None) -> tuple[int, bytes, str]:
    """GET /api/overlay/v1/{game} — 강한 ETag 일치 또는 '*' 만 304, W/ 약한 ETag 는 저장·비교하지 않는다."""
    etag = snapshot_bundle["etag"]
    if if_none_match is not None:
        candidates = [tag.strip() for tag in if_none_match.split(",")]
        if "*" in candidates or etag in candidates:
            return 304, b"", etag
    return 200, snapshot_bytes, etag


# --------------------------------------------------------------------------- #
# 이벤트 정의 — TFT · LoL · 실버 팰리스 패치 + 핫픽스
# --------------------------------------------------------------------------- #
EVENT_SPECS: dict[str, dict[str, Any]] = {
    "tft": {
        "patch": {
            "event_id": "evt_171a0001-0000-4000-8000-000000000001",
            "event_type": "patch",
            "patch_version": "19.3",
            "previous_patch_version": "19.2",
            "occurred_at": "2026-12-27T10:00:00+09:00",
            "delta_items": [
                {
                    "id": "tft:deck:ashe",
                    "entity": "deck",
                    "change": "updated",
                    "version": "19.3",
                    "summary": "전쟁기계 애쉬 리롤 — 3성 애쉬 코어 아이템 변경(무한의 대검·최후의 속삭임·크라켄의 분노)",
                },
                {
                    "id": "tft:item:deathblade",
                    "entity": "item",
                    "change": "added",
                    "version": "19.3",
                    "summary": "죽음의 검 — B.F. 대검 2개 조합, 공격력 15% 증폭",
                },
            ],
        },
        "hotfix": {
            "event_id": "evt_171a0002-0000-4000-8000-000000000002",
            "event_type": "hotfix",
            "patch_version": "19.3",
            "previous_patch_version": "19.3",
            "occurred_at": "2026-12-27T11:00:00+09:00",
            "delta_items": [
                {
                    "id": "tft:augment:보석 건틀릿",
                    "entity": "augment",
                    "change": "updated",
                    "version": "19.3",
                    "summary": "보석 건틀릿 — 획득 확률 핫픽스",
                },
            ],
        },
    },
    "lol": {
        "patch": {
            "event_id": "evt_171a0003-0000-4000-8000-000000000003",
            "event_type": "patch",
            "patch_version": "26.25",
            "previous_patch_version": "26.24",
            "occurred_at": "2026-12-27T10:30:00+09:00",
            "delta_items": [
                {
                    "id": "lol:augment:보석 건틀릿",
                    "entity": "augment",
                    "change": "updated",
                    "version": "26.25",
                    "summary": "증바람 — 보석 건틀릿 획득 조건·확률 조정",
                },
                {
                    "id": "lol:character:아크샨",
                    "entity": "character",
                    "change": "updated",
                    "version": "26.25",
                    "summary": "아크샨 — 기본 공격력·성장 공격력 상향",
                },
            ],
        },
        "hotfix": {
            "event_id": "evt_171a0004-0000-4000-8000-000000000004",
            "event_type": "hotfix",
            "patch_version": "26.25",
            "previous_patch_version": "26.25",
            "occurred_at": "2026-12-27T11:10:00+09:00",
            "delta_items": [
                {
                    "id": "lol:augment:이중 화력",
                    "entity": "augment",
                    "change": "updated",
                    "version": "26.25",
                    "summary": "증바람 — 이중 화력 중첩 계수 핫픽스",
                },
            ],
        },
    },
    "silver-palace": {
        "patch": {
            "event_id": "evt_171a0005-0000-4000-8000-000000000005",
            "event_type": "patch",
            "patch_version": "1.1",
            "previous_patch_version": "1.0",
            "occurred_at": "2026-12-27T10:45:00+09:00",
            "delta_items": [
                {
                    "id": "silver-palace:mission:constabulary-safe",
                    "entity": "mission",
                    "change": "updated",
                    "version": "1.1",
                    "summary": "경비대 금고 임무 — 보상 상자 위치·조건 갱신",
                },
                {
                    "id": "silver-palace:character:alf",
                    "entity": "character",
                    "change": "updated",
                    "version": "1.1",
                    "summary": "알프 — 스킬 계수 상향",
                },
            ],
        },
        "hotfix": {
            "event_id": "evt_171a0006-0000-4000-8000-000000000006",
            "event_type": "hotfix",
            "patch_version": "1.1",
            "previous_patch_version": "1.1",
            "occurred_at": "2026-12-27T11:20:00+09:00",
            "delta_items": [
                {
                    "id": "silver-palace:boss:volk",
                    "entity": "boss",
                    "change": "updated",
                    "version": "1.1",
                    "summary": "볼크 — 2페이즈 저항 수치 핫픽스",
                },
            ],
        },
    },
}

SEQUENCE_EVENT_IDS = {
    "gap": "evt_171a0007-0000-4000-8000-000000000007",
    "mismatch": "evt_171a0008-0000-4000-8000-000000000008",
    "stale": "evt_171a0009-0000-4000-8000-000000000009",
}


def make_payload(
    *,
    event_id: str,
    event_type: str,
    game_slug: str,
    patch_version: str,
    previous_patch_version: str,
    sequence: int,
    previous_snapshot_etag: str | None,
    snapshot_etag: str,
    occurred_at: str,
    delta_items: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "event_id": event_id,
        "event_type": event_type,
        "game_slug": game_slug,
        "patch_version": patch_version,
        "previous_patch_version": previous_patch_version,
        "sequence": sequence,
        "previous_snapshot_etag": previous_snapshot_etag,
        "snapshot_etag": snapshot_etag,
        "occurred_at": occurred_at,
        "delta_items": copy.deepcopy(delta_items),
    }


def payload_core_from_spec(game_slug: str, kind: str, sequence: int, previous_snapshot_etag: str | None) -> dict[str, Any]:
    spec = copy.deepcopy(EVENT_SPECS[game_slug][kind])
    payload = {
        "schema_version": "1.0",
        "event_id": spec["event_id"],
        "event_type": spec["event_type"],
        "game_slug": game_slug,
        "patch_version": spec["patch_version"],
        "previous_patch_version": spec["previous_patch_version"],
        "sequence": sequence,
        "previous_snapshot_etag": previous_snapshot_etag,
        "occurred_at": spec["occurred_at"],
        "delta_items": spec["delta_items"],
    }
    return payload


# --------------------------------------------------------------------------- #
# 원샷 시뮬레이터
# --------------------------------------------------------------------------- #
class ScenarioLog:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def record(self, sid: str, group: str, expected: dict[str, Any], actual: dict[str, Any]) -> bool:
        ok = all(actual.get(k) == v for k, v in expected.items())
        self.rows.append(
            {
                "id": sid,
                "group": group,
                "expected": expected,
                "actual": actual,
                "ok": ok,
            }
        )
        return ok

    def http(self, sid: str, group: str, expected: dict[str, Any], resp: WebhookResponse) -> bool:
        actual: dict[str, Any] = {"status": resp.status}
        for key, value in expected.items():
            if key != "status":
                actual[key] = resp.body.get(key)
        return self.record(sid, group, expected, actual)

    @property
    def passed(self) -> int:
        return sum(1 for row in self.rows if row["ok"])

    @property
    def failed(self) -> int:
        return sum(1 for row in self.rows if not row["ok"])


def _bundle_facts(bundle: dict[str, Any], raw: bytes) -> dict[str, Any]:
    gz = gzip_size(raw)
    return {
        "etag": bundle["etag"],
        "patch_version": bundle["patch_version"],
        "raw_bytes": len(raw),
        "gzip_bytes": gz,
        "under_50kb": len(raw) < MAX_BUNDLE_BYTES and gz < MAX_BUNDLE_BYTES,
        "etag_valid": bool(ETAG_RE.fullmatch(bundle["etag"])),
        "checksum_valid": bool(CHECKSUM_RE.fullmatch(bundle["checksum"])) and verify_bundle_contract(bundle),
    }


def run_simulation(now_sec: int = DEFAULT_NOW_SEC, secret: str | None = None, out_dir: Path | None = None) -> dict[str, Any]:
    bob = _load_bundle_builder()
    spec = load_spec()
    secret_value = secret if secret is not None else None
    secret_source = "argument"
    if secret_value is None:
        env_secret = (os.environ.get(SECRET_ENV) or "").strip()
        if env_secret:
            secret_value = env_secret
            secret_source = "env"
        else:
            secret_value = DEFAULT_SECRET
            secret_source = "simulation-default"
    if not secret_value:
        raise ValueError("웹훅 비밀이 비어 있습니다")

    log = ScenarioLog()

    # 0) 계약 상수 ↔ 스펙 x-nexa 대조
    x = spec["x-nexa"]
    sig = x["signature"]
    contract_expected = {
        "tolerance_sec": 300,
        "signature_header": SIGNATURE_HEADER,
        "timestamp_header": TIMESTAMP_HEADER,
        "event_id_header": EVENT_ID_HEADER,
        "secret_env": SECRET_ENV,
        "duplicate_status": 200,
        "conflict_status": 409,
        "invalid_signature_status": 401,
        "stale_timestamp_status": 401,
        "snapshot_required_status": 202,
    }
    contract_actual = {
        "tolerance_sec": TIMESTAMP_TOLERANCE_SEC,
        "signature_header": sig["header"],
        "timestamp_header": sig["timestamp_header"],
        "event_id_header": x["transport"]["event_id_header"],
        "secret_env": sig["secret_env"],
        "duplicate_status": x["idempotency"]["duplicate_response"]["status"],
        "conflict_status": x["idempotency"]["conflict_response"]["status"],
        "invalid_signature_status": sig["on_invalid"]["status"],
        "stale_timestamp_status": sig["on_stale_timestamp"]["status"],
        "snapshot_required_status": x["responses"]["snapshot_required"]["status"],
    }
    log.record("contract.spec_constants", "contract", contract_expected, contract_actual)

    # 0-1) 스펙 HMAC 테스트 벡터
    tv = x["test_vector"]
    tv_example = spec["examples"][tv["example_index"]]
    tv_raw = canonical_json(tv_example).encode("utf-8")
    log.record(
        "contract.hmac_test_vector",
        "contract",
        {"signature": tv["signature"]},
        {"signature": compute_signature(tv["secret"], tv["timestamp"], tv_raw)},
    )

    # 1) 기준 번들 빌드 — build_overlay_bundle.py (임시 폴더)
    outputs = bob.build_outputs(ROOT, max_bytes=bob.MAX_RESPONSE_BYTES)
    tmp_owner: tempfile.TemporaryDirectory[str] | None = None
    if out_dir is None:
        tmp_owner = tempfile.TemporaryDirectory(prefix="nexa-171a-sim-")
        work_dir = Path(tmp_owner.name)
    else:
        out_dir.mkdir(parents=True, exist_ok=True)
        work_dir = out_dir
    try:
        bob.write_outputs(outputs, work_dir / "baseline")

        server_snapshots: dict[str, dict[str, Any]] = {}
        client_snapshots: dict[str, dict[str, Any]] = {}
        client_etags: dict[str, str] = {}
        baseline_facts: dict[str, Any] = {}
        bundles_report: dict[str, Any] = {}

        receiver = OverlayWebhookReceiver(secret_value, spec)

        for game in SUPPORTED_GAMES:
            raw = outputs[game]["bytes"]
            bundle = json.loads(raw.decode("utf-8"))
            facts = _bundle_facts(bundle, raw)
            baseline_facts[game] = facts
            server_snapshots[game] = bundle
            client_snapshots[game] = copy.deepcopy(bundle)
            client_etags[game] = bundle["etag"]
            receiver.seed_snapshot(game, bundle["etag"])

            log.record(
                f"bundle.{game}.baseline",
                "bundle_baseline",
                {
                    "under_50kb": True,
                    "etag_valid": True,
                    "checksum_valid": True,
                    "patch_version_matches": True,
                },
                {
                    "under_50kb": facts["under_50kb"],
                    "etag_valid": facts["etag_valid"],
                    "checksum_valid": facts["checksum_valid"],
                    "patch_version_matches": bundle["patch_version"] == outputs[game]["patch_version"],
                },
            )

        # 2) 게임별 패치 → 핫픽스
        for game in SUPPORTED_GAMES:
            report: dict[str, Any] = {"game_slug": game, "baseline": baseline_facts[game]}
            prev_etag = server_snapshots[game]["etag"]
            sequence = 0

            for kind in ("patch", "hotfix"):
                sequence += 1
                core = payload_core_from_spec(game, kind, sequence, prev_etag)
                pending_bundle = apply_delta_to_bundle(server_snapshots[game], core)
                payload = dict(core, snapshot_etag=pending_bundle["etag"])
                raw_body = canonical_json(payload).encode("utf-8")
                event_id = payload["event_id"]

                if kind == "patch":
                    # 2-a) 재생 공격 — 허용 오차 ±300초 초과(301초)
                    for tag, skew in (("replay_past", -301), ("replay_future", 301)):
                        ts = now_sec + skew
                        headers = build_headers(secret_value, ts, raw_body, event_id)
                        resp = receiver.handle(headers, raw_body, now_sec)
                        log.http(
                            f"{game}.patch.{tag}",
                            "replay",
                            {"status": 401, "ok": False, "code": "stale_timestamp"},
                            resp,
                        )

                    # 2-b) 변조 서명 — 다른 비밀로 계산한 서명 / 서명 1글자 변조
                    ts_fresh = str(now_sec)
                    bad_signature = compute_signature(secret_value + "-wrong", ts_fresh, raw_body)
                    headers = {
                        "Content-Type": "application/json; charset=utf-8",
                        TIMESTAMP_HEADER: ts_fresh,
                        EVENT_ID_HEADER: event_id,
                        SIGNATURE_HEADER: bad_signature,
                    }
                    resp = receiver.handle(headers, raw_body, now_sec)
                    log.http(
                        f"{game}.patch.tampered_signature",
                        "tampered",
                        {"status": 401, "ok": False, "code": "invalid_signature"},
                        resp,
                    )

                    # 2-c) 변조 본문 — 서명은 원본 본문 기준, 본문만 바꿔치기
                    tampered = copy.deepcopy(payload)
                    tampered["delta_items"][0]["summary"] = tampered["delta_items"][0]["summary"] + " (변조)"
                    tampered_raw = canonical_json(tampered).encode("utf-8")
                    headers = build_headers(secret_value, ts_fresh, raw_body, event_id)
                    resp = receiver.handle(headers, tampered_raw, now_sec)
                    log.http(
                        f"{game}.patch.tampered_body",
                        "tampered",
                        {"status": 401, "ok": False, "code": "invalid_signature"},
                        resp,
                    )

                    # 2-d) 타임스탬프 헤더 누락
                    headers = build_headers(secret_value, ts_fresh, raw_body, event_id)
                    headers.pop(TIMESTAMP_HEADER)
                    resp = receiver.handle(headers, raw_body, now_sec)
                    log.http(
                        f"{game}.patch.missing_timestamp",
                        "replay",
                        {"status": 401, "ok": False, "code": "stale_timestamp"},
                        resp,
                    )

                    # 2-e) 거부된 요청들이 상태를 바꾸지 않았다
                    state = receiver.state_of(game)
                    log.record(
                        f"{game}.patch.rejected_no_state_change",
                        "replay",
                        {"last_sequence": 0, "snapshot_etag": prev_etag, "events_contain_event": False},
                        {
                            "last_sequence": state["last_sequence"] if state else None,
                            "snapshot_etag": state["snapshot_etag"] if state else None,
                            "events_contain_event": event_id in receiver.events,
                        },
                    )

                # 2-f) 정상 요청(패치·핫픽스 공통) → 200 applied
                headers = build_headers(secret_value, now_sec, raw_body, event_id)
                resp = receiver.handle(headers, raw_body, now_sec)
                log.http(
                    f"{game}.{kind}.normal",
                    "normal",
                    {"status": 200, "ok": True, "applied": True, "event_id": event_id, "sequence": sequence},
                    resp,
                )

                # 2-g) 델타 적용 → 새 스냅샷(ETag 갱신 · <50KB · checksum) · 클라이언트 캐시 · 조건부 GET
                new_bundle = apply_delta_to_bundle(server_snapshots[game], payload)
                new_bytes = serialize_bundle(new_bundle)
                new_facts = _bundle_facts(new_bundle, new_bytes)
                snapshot_etag_matches = new_bundle["etag"] == payload["snapshot_etag"]
                etag_changed = new_bundle["etag"] != prev_etag

                client_applied = apply_delta_to_bundle(client_snapshots[game], payload)
                client_etag_updated = client_applied["etag"] == new_bundle["etag"]
                if client_etag_updated:
                    client_snapshots[game] = client_applied
                    client_etags[game] = client_applied["etag"]

                status_new, body_new, cdn_etag_new = conditional_get(new_bundle, new_bytes, new_bundle["etag"])
                status_old, body_old, cdn_etag_old = conditional_get(new_bundle, new_bytes, prev_etag)
                status_weak, _, _ = conditional_get(new_bundle, new_bytes, "W/" + new_bundle["etag"])
                status_star, body_star, _ = conditional_get(new_bundle, new_bytes, "*")

                refresh_expected = {
                    "snapshot_etag_matches_bundle": True,
                    "etag_changed": True,
                    "under_50kb": True,
                    "checksum_valid": True,
                    "client_etag_updated": True,
                    "if_none_match_new": 304,
                    "not_modified_body_bytes": 0,
                    "if_none_match_old": 200,
                    "old_get_etag": new_bundle["etag"],
                    "old_get_body_bytes_match": True,
                    "weak_etag_not_matched": 200,
                    "star_if_none_match": 304,
                }
                refresh_actual = {
                    "snapshot_etag_matches_bundle": snapshot_etag_matches,
                    "etag_changed": etag_changed,
                    "under_50kb": new_facts["under_50kb"],
                    "checksum_valid": new_facts["checksum_valid"],
                    "client_etag_updated": client_etag_updated,
                    "if_none_match_new": status_new,
                    "not_modified_body_bytes": len(body_new),
                    "if_none_match_old": status_old,
                    "old_get_etag": cdn_etag_old,
                    "old_get_body_bytes_match": body_old == new_bytes and cdn_etag_old == new_bundle["etag"],
                    "weak_etag_not_matched": status_weak,
                    "star_if_none_match": status_star if body_star == b"" else None,
                }
                log.record(f"{game}.{kind}.etag_refresh", "etag_refresh", refresh_expected, refresh_actual)

                report[f"after_{kind}"] = {
                    "event_id": event_id,
                    "sequence": sequence,
                    "previous_patch_version": payload["previous_patch_version"],
                    "patch_version": payload["patch_version"],
                    "previous_etag": prev_etag,
                    "etag": new_bundle["etag"],
                    "raw_bytes": new_facts["raw_bytes"],
                    "gzip_bytes": new_facts["gzip_bytes"],
                    "under_50kb": new_facts["under_50kb"],
                    "etag_changed": etag_changed,
                    "checksum_valid": new_facts["checksum_valid"],
                    "client_cached_etag": client_etags[game],
                    "if_none_match_new": status_new,
                    "if_none_match_old": status_old,
                    "if_none_match_weak": status_weak,
                }

                if kind == "patch":
                    # 2-h) 중복 event_id — 같은 본문 재전송 → 200 duplicate(멱등), 상태 불변
                    headers = build_headers(secret_value, now_sec + 1, raw_body, event_id)
                    resp = receiver.handle(headers, raw_body, now_sec)
                    log.http(
                        f"{game}.patch.duplicate",
                        "idempotency",
                        {"status": 200, "ok": True, "duplicate": True, "event_id": event_id},
                        resp,
                    )
                    state_after_duplicate = receiver.state_of(game)

                    # 2-i) 충돌 — 같은 event_id · 다른 본문 → 409 event_id_conflict
                    conflict = copy.deepcopy(payload)
                    conflict["delta_items"][0]["summary"] = conflict["delta_items"][0]["summary"] + " (충돌)"
                    conflict_raw = canonical_json(conflict).encode("utf-8")
                    headers = build_headers(secret_value, now_sec, conflict_raw, event_id)
                    resp = receiver.handle(headers, conflict_raw, now_sec)
                    log.http(
                        f"{game}.patch.conflict",
                        "idempotency",
                        {"status": 409, "ok": False, "code": "event_id_conflict", "event_id": event_id},
                        resp,
                    )
                    state_after_conflict = receiver.state_of(game)
                    log.record(
                        f"{game}.patch.duplicate_conflict_state_unchanged",
                        "idempotency",
                        {"last_sequence": sequence, "snapshot_etag": new_bundle["etag"]},
                        {
                            "last_sequence": state_after_duplicate["last_sequence"],
                            "snapshot_etag": state_after_duplicate["snapshot_etag"],
                        },
                    )
                    log.record(
                        f"{game}.patch.conflict_state_unchanged",
                        "idempotency",
                        {"last_sequence": sequence, "snapshot_etag": new_bundle["etag"]},
                        {
                            "last_sequence": state_after_conflict["last_sequence"],
                            "snapshot_etag": state_after_conflict["snapshot_etag"],
                        },
                    )

                # 서버 스냅샷을 새 번들로 갱신
                server_snapshots[game] = new_bundle
                prev_etag = new_bundle["etag"]

                if out_dir is not None:
                    (work_dir / f"after-{kind}-{game}.json").write_bytes(new_bytes)

            report["final_etag"] = server_snapshots[game]["etag"]
            report["final_sequence"] = sequence
            report["state"] = receiver.state_of(game)
            bundles_report[game] = report

        # 3) 순번·기준선 예외 (TFT · 핫픽스 적용 뒤 상태 = last_sequence 2)
        state = receiver.state_of("tft")
        current_etag = server_snapshots["tft"]["etag"]
        current_patch = server_snapshots["tft"]["patch_version"]

        def _next_payload(event_id: str, sequence: int, prev_etag: str | None, patch_version: str) -> tuple[dict[str, Any], bytes]:
            core = make_payload(
                event_id=event_id,
                event_type="patch",
                game_slug="tft",
                patch_version=patch_version,
                previous_patch_version=current_patch,
                sequence=sequence,
                previous_snapshot_etag=prev_etag,
                snapshot_etag="",
                occurred_at="2026-12-27T11:30:00+09:00",
                delta_items=[
                    {
                        "id": "tft:fact:sequence-probe",
                        "entity": "fact",
                        "change": "updated",
                        "version": patch_version,
                        "summary": "순번 예외 시나리오용 델타",
                    }
                ],
            )
            new_bundle = apply_delta_to_bundle(server_snapshots["tft"], core)
            payload = dict(core, snapshot_etag=new_bundle["etag"])
            return payload, canonical_json(payload).encode("utf-8")

        gap_payload, gap_raw = _next_payload(SEQUENCE_EVENT_IDS["gap"], 4, current_etag, "19.4")
        resp = receiver.handle(build_headers(secret_value, now_sec, gap_raw, gap_payload["event_id"]), gap_raw, now_sec)
        log.http(
            "tft.sequence.gap",
            "sequencing",
            {"status": 202, "ok": True, "snapshot_required": True, "code": "sequence_gap", "expected_sequence": 3},
            resp,
        )

        mismatch_payload, mismatch_raw = _next_payload(SEQUENCE_EVENT_IDS["mismatch"], 3, baseline_facts["tft"]["etag"], "19.4")
        resp = receiver.handle(
            build_headers(secret_value, now_sec, mismatch_raw, mismatch_payload["event_id"]), mismatch_raw, now_sec
        )
        log.http(
            "tft.sequence.snapshot_mismatch",
            "sequencing",
            {"status": 202, "ok": True, "snapshot_required": True, "code": "snapshot_mismatch"},
            resp,
        )

        stale_payload, stale_raw = _next_payload(SEQUENCE_EVENT_IDS["stale"], 1, current_etag, "19.4")
        resp = receiver.handle(build_headers(secret_value, now_sec, stale_raw, stale_payload["event_id"]), stale_raw, now_sec)
        log.http(
            "tft.sequence.stale",
            "sequencing",
            {"status": 200, "ok": True, "stale": True, "sequence": 1},
            resp,
        )

        state_after_exceptions = receiver.state_of("tft")
        log.record(
            "tft.sequence.exceptions_state_unchanged",
            "sequencing",
            {"last_sequence": state["last_sequence"], "snapshot_etag": state["snapshot_etag"]},
            {
                "last_sequence": state_after_exceptions["last_sequence"],
                "snapshot_etag": state_after_exceptions["snapshot_etag"],
            },
        )

        result = {
            "schema_version": SIM_SCHEMA_VERSION,
            "task": TASK,
            "tool": "simulate_patch_webhook",
            "now_sec": now_sec,
            "secret_source": secret_source,
            "bundle_builder": "scripts/build_overlay_bundle.py",
            "max_bundle_bytes": MAX_BUNDLE_BYTES,
            "saved_snapshots_dir": str(out_dir) if out_dir is not None else None,
            "summary": {
                "total": len(log.rows),
                "passed": log.passed,
                "failed": log.failed,
                "status": "PASS" if log.failed == 0 else "FAIL",
            },
            "bundles": bundles_report,
            "scenarios": log.rows,
            "failures": [row["id"] for row in log.rows if not row["ok"]],
        }
        return result
    finally:
        if tmp_owner is not None:
            tmp_owner.cleanup()


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="171-A 패치/핫픽스 웹훅 델타 풀 파이프라인 로컬 원샷 검증기")
    parser.add_argument("--json", action="store_true", help="기계가 읽는 JSON만 출력(전 시나리오 PASS 면 exit 0)")
    parser.add_argument("--now", type=int, default=DEFAULT_NOW_SEC, help=f"시뮬레이션 현재 시각(unix 초, 기본 {DEFAULT_NOW_SEC})")
    parser.add_argument("--out-dir", type=Path, default=None, help="빌드·적용 후 스냅샷을 남길 폴더(생략 시 임시 폴더 후 삭제)")
    args = parser.parse_args(argv)

    try:
        result = run_simulation(now_sec=args.now, out_dir=args.out_dir)
    except Exception as exc:  # noqa: BLE001 — 원샷 검증기: 실패도 JSON/요약으로 보고하고 exit 1
        if args.json:
            print(json.dumps({"task": TASK, "status": "FAIL", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False, indent=2))
        else:
            print(f"simulate_patch_webhook failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"NEXA 171-A patch/hotfix webhook delta pipeline simulator (now={result['now_sec']}, secret={result['secret_source']})")
        for row in result["scenarios"]:
            mark = "PASS" if row["ok"] else "FAIL"
            actual = ", ".join(f"{k}={v}" for k, v in row["actual"].items())
            print(f"[{mark}] {row['id']}: {actual}")
        print("-" * 72)
        for game in SUPPORTED_GAMES:
            rep = result["bundles"][game]
            base = rep["baseline"]
            patch = rep["after_patch"]
            hotfix = rep["after_hotfix"]
            print(
                f"{game:>13}: baseline {base['raw_bytes']:,}B {base['etag'][:16]}… → "
                f"patch {patch['raw_bytes']:,}B {patch['etag'][:16]}… → "
                f"hotfix {hotfix['raw_bytes']:,}B {hotfix['etag'][:16]}… "
                f"(<50KB {patch['under_50kb'] and hotfix['under_50kb']}, 304 {patch['if_none_match_new']}/{hotfix['if_none_match_new']})"
            )
        summary = result["summary"]
        print(f"Summary: {summary['passed']}/{summary['total']} PASS · {summary['status']}")
        if result["failures"]:
            print("Failures: " + ", ".join(result["failures"]), file=sys.stderr)
    return 0 if result["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
