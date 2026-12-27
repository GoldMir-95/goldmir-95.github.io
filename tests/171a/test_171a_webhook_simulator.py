"""171-A: 패치/핫픽스 웹훅 델타 풀 파이프라인 시뮬레이터(scripts/simulate_patch_webhook.py) 회귀 테스트.

    python3 -m pytest tests/171a/ -v

검증 범위(네트워크·저장소 수정 없음)
  1) 상수·서명이 overlay-app/api/webhook-delta-spec.json x-nexa · nextjs-app/src/lib/overlay-webhook.ts 와 일치
  2) HMAC 테스트 벡터 · 스키마 검증(예시 유효 · 변조 거부)
  3) 수신기: 재생 공격(±300s 초과 401, 경계 ±300 허용) · 변조 서명/본문 401 · 정상 200 · 중복 200 멱등 ·
     충돌 409 · 순번 건너뜀/기준선 불일치 202 · 지난 순번 200 stale · 본문 크기 413
  4) 델타 적용 → 새 전체 스냅샷 ETag·checksum 재계산(<50KB) · 조건부 GET 304(강한 ETag 만)
  5) 원샷 CLI: `--json` 전 시나리오 PASS·exit 0 · 결정론 · 저장소 보호 파일 무수정
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
SIMULATOR = ROOT / "scripts" / "simulate_patch_webhook.py"
WEBHOOK_SPEC = ROOT / "overlay-app" / "api" / "webhook-delta-spec.json"
NEXT_WEBHOOK_TS = ROOT / "nextjs-app" / "src" / "lib" / "overlay-webhook.ts"
GENERATED_DIR = ROOT / "overlay-app" / "api" / "generated"
BUNDLE_BUILDER = ROOT / "scripts" / "build_overlay_bundle.py"

SECRET = "nexa-171a-test-secret"
NOW = 1798340400
ETAG_A = '"sha256-' + "a" * 64 + '"'
ETAG_B = '"sha256-' + "b" * 64 + '"'
ETAG_C = '"sha256-' + "c" * 64 + '"'


def load_simulator_module():
    assert SIMULATOR.exists(), "scripts/simulate_patch_webhook.py 없음"
    spec = importlib.util.spec_from_file_location("simulate_patch_webhook_171a", SIMULATOR)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


SIM = load_simulator_module()


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def sample_payload(
    *,
    event_id: str = "evt_171a00aa-0000-4000-8000-0000000000aa",
    sequence: int = 1,
    previous_snapshot_etag: str | None = None,
    snapshot_etag: str = ETAG_B,
    game_slug: str = "tft",
    event_type: str = "patch",
    patch_version: str = "19.3",
    previous_patch_version: str = "19.2",
    summary: str = "테스트 델타 항목",
) -> dict[str, Any]:
    return SIM.make_payload(
        event_id=event_id,
        event_type=event_type,
        game_slug=game_slug,
        patch_version=patch_version,
        previous_patch_version=previous_patch_version,
        sequence=sequence,
        previous_snapshot_etag=previous_snapshot_etag,
        snapshot_etag=snapshot_etag,
        occurred_at="2026-12-27T10:00:00+09:00",
        delta_items=[
            {
                "id": "tft:deck:ashe",
                "entity": "deck",
                "change": "updated",
                "version": patch_version,
                "summary": summary,
            }
        ],
    )


def raw_of(payload: dict[str, Any]) -> bytes:
    return SIM.canonical_json(payload).encode("utf-8")


def headers_for(raw: bytes, event_id: str, ts: int | str = NOW, secret: str = SECRET, signature: str | None = None) -> dict[str, str]:
    headers = SIM.build_headers(secret, ts, raw, event_id)
    if signature is not None:
        headers[SIM.SIGNATURE_HEADER] = signature
    return headers


# --------------------------------------------------------------------------- #
# 1) 계약 상수 · HMAC
# --------------------------------------------------------------------------- #
def test_constants_match_webhook_spec_and_nextjs_handler() -> None:
    spec = json.loads(read(WEBHOOK_SPEC))
    x = spec["x-nexa"]
    sig = x["signature"]
    assert SIM.TIMESTAMP_TOLERANCE_SEC == sig["tolerance_sec"] == 300
    assert SIM.SIGNATURE_HEADER == sig["header"] == "X-Nexa-Signature"
    assert SIM.TIMESTAMP_HEADER == sig["timestamp_header"] == "X-Nexa-Timestamp"
    assert SIM.EVENT_ID_HEADER == x["transport"]["event_id_header"] == "X-Nexa-Event-Id"
    assert SIM.SECRET_ENV == sig["secret_env"] == "NEXA_OVERLAY_WEBHOOK_SECRET"
    assert SIM.MAX_BODY_BYTES == x["transport"]["max_body_bytes"] == 65536
    assert SIM.RETENTION_HOURS == x["idempotency"]["retention_hours"] == 168
    assert x["idempotency"]["duplicate_response"]["status"] == 200
    assert x["idempotency"]["conflict_response"]["status"] == 409
    assert sig["on_invalid"]["status"] == 401 and sig["on_stale_timestamp"]["status"] == 401
    assert x["responses"]["snapshot_required"]["status"] == 202
    assert x["sequencing"]["first_sequence"] == 1

    # 153-A Next.js 수신기 구현(운영/전용)과 같은 상수·헤더
    ts_src = read(NEXT_WEBHOOK_TS)
    assert "MAX_BODY_BYTES = 65536" in ts_src
    assert "TIMESTAMP_TOLERANCE_SEC = 300" in ts_src
    assert 'SIGNATURE_HEADER = "x-nexa-signature"' in ts_src
    assert 'TIMESTAMP_HEADER = "x-nexa-timestamp"' in ts_src
    assert 'EVENT_ID_HEADER = "x-nexa-event-id"' in ts_src
    assert 'WEBHOOK_SECRET_ENV = "NEXA_OVERLAY_WEBHOOK_SECRET"' in ts_src
    assert "timingSafeEqual" in ts_src


def test_hmac_matches_spec_test_vector_and_detects_tampering() -> None:
    spec = json.loads(read(WEBHOOK_SPEC))
    tv = spec["x-nexa"]["test_vector"]
    example = spec["examples"][tv["example_index"]]
    raw = SIM.canonical_json(example).encode("utf-8")
    assert SIM.compute_signature(tv["secret"], tv["timestamp"], raw) == tv["signature"]
    assert tv["signature"].startswith("sha256=") and len(tv["signature"]) == len("sha256=") + 64

    wrong_secret = SIM.compute_signature("wrong-secret", tv["timestamp"], raw)
    assert wrong_secret != tv["signature"]
    wrong_ts = SIM.compute_signature(tv["secret"], "0", raw)
    assert wrong_ts != tv["signature"]
    tampered = copy.deepcopy(example)
    tampered["sequence"] += 1
    wrong_body = SIM.compute_signature(tv["secret"], tv["timestamp"], SIM.canonical_json(tampered).encode("utf-8"))
    assert wrong_body != tv["signature"]

    # 검증 함수 자체
    assert SIM.verify_signature(tv["secret"], tv["timestamp"], tv["signature"], raw) is True
    flipped = tv["signature"][:-1] + ("0" if tv["signature"][-1] != "0" else "1")
    assert SIM.verify_signature(tv["secret"], tv["timestamp"], flipped, raw) is False
    assert SIM.verify_signature(tv["secret"], tv["timestamp"], "deadbeef", raw) is False
    assert SIM.verify_signature(tv["secret"], tv["timestamp"], None, raw) is False


def test_timestamp_freshness_boundary_is_300_seconds() -> None:
    assert SIM.is_fresh_timestamp(str(NOW), NOW) is True
    assert SIM.is_fresh_timestamp(str(NOW - 300), NOW) is True
    assert SIM.is_fresh_timestamp(str(NOW + 300), NOW) is True
    assert SIM.is_fresh_timestamp(str(NOW - 301), NOW) is False
    assert SIM.is_fresh_timestamp(str(NOW + 301), NOW) is False
    assert SIM.is_fresh_timestamp("abc", NOW) is False
    assert SIM.is_fresh_timestamp("", NOW) is False


# --------------------------------------------------------------------------- #
# 2) 스키마 검증
# --------------------------------------------------------------------------- #
def test_schema_validation_accepts_examples_and_rejects_tampering() -> None:
    spec = json.loads(read(WEBHOOK_SPEC))
    examples = spec["examples"]
    assert len(examples) == 3
    for i, ex in enumerate(examples):
        assert SIM.validate_payload(ex, spec) == [], f"examples[{i}]"

    base = copy.deepcopy(examples[0])

    def broken(mutator) -> list[str]:
        doc = copy.deepcopy(base)
        mutator(doc)
        return SIM.validate_payload(doc, spec)

    assert broken(lambda d: d.pop("event_id"))
    assert broken(lambda d: d.update(extra_field="x"))
    assert broken(lambda d: d.update(event_id="not-an-event-id"))
    assert broken(lambda d: d.update(game_slug="unknown-game"))
    assert broken(lambda d: d.update(event_type="rumor"))
    assert broken(lambda d: d.update(sequence=0))
    assert broken(lambda d: d.update(sequence="42"))
    assert broken(lambda d: d.update(snapshot_etag="sha256-" + "a" * 64))
    assert broken(lambda d: d.update(previous_snapshot_etag="W/" + ETAG_A))
    assert broken(lambda d: d.update(previous_snapshot_etag=d["snapshot_etag"]))  # 교체 금지
    assert broken(lambda d: d.update(occurred_at="2026-12-26 15:30"))
    assert broken(lambda d: d.update(delta_items=[]))
    assert broken(lambda d: d["delta_items"][0].pop("summary"))
    assert broken(lambda d: d["delta_items"][0].update(change="changed"))
    assert broken(lambda d: d["delta_items"][0].update(entity="skin"))
    assert broken(lambda d: d["delta_items"][0].update(summary="가" * 201))
    assert broken(lambda d: d.update(delta_items=[d["delta_items"][0]] * 201))
    assert SIM.validate_payload(base, spec) == []


# --------------------------------------------------------------------------- #
# 3) 수신기 — 재생 · 변조 · 정상 · 멱등 · 충돌 · 순번
# --------------------------------------------------------------------------- #
def _fresh_receiver() -> Any:
    return SIM.OverlayWebhookReceiver(SECRET)


def test_receiver_replay_attack_rejected_beyond_tolerance_and_boundary_allowed() -> None:
    for idx, skew in enumerate((-301, 301), start=1):
        payload = sample_payload(event_id=f"evt_171a010{idx}-0000-4000-8000-00000000000{idx}")
        raw = raw_of(payload)
        receiver = _fresh_receiver()
        resp = receiver.handle(headers_for(raw, payload["event_id"], ts=NOW + skew), raw, NOW)
        assert (resp.status, resp.body.get("code")) == (401, "stale_timestamp")
        assert receiver.events == {} and receiver.states == {}

    # 경계 ±300 은 허용(정상 서명 + 최초 발행)
    for idx, skew in ((3, -300), (4, 300)):
        payload = sample_payload(event_id=f"evt_171a010{idx}-0000-4000-8000-00000000000{idx}")
        raw = raw_of(payload)
        receiver = _fresh_receiver()
        resp = receiver.handle(headers_for(raw, payload["event_id"], ts=NOW + skew), raw, NOW)
        assert resp.status == 200 and resp.body.get("applied") is True

    # 헤더 누락 · 형식 오류
    payload = sample_payload(event_id="evt_171a0105-0000-4000-8000-000000000005")
    raw = raw_of(payload)
    for bad_headers in (
        {k: v for k, v in headers_for(raw, payload["event_id"]).items() if k != SIM.TIMESTAMP_HEADER},
        headers_for(raw, payload["event_id"], ts="not-a-number"),
    ):
        resp = _fresh_receiver().handle(bad_headers, raw, NOW)
        assert (resp.status, resp.body.get("code")) == (401, "stale_timestamp")


def test_receiver_tampered_signature_and_body_rejected_401() -> None:
    payload = sample_payload(event_id="evt_171a0110-0000-4000-8000-000000000010")
    raw = raw_of(payload)
    good_sig = SIM.compute_signature(SECRET, str(NOW), raw)
    flipped = "sha256=" + good_sig[len("sha256="):-1] + ("0" if good_sig[-1] != "0" else "1")

    cases = [
        headers_for(raw, payload["event_id"], signature=SIM.compute_signature(SECRET + "-wrong", str(NOW), raw)),
        headers_for(raw, payload["event_id"], signature=flipped),
        headers_for(raw, payload["event_id"], signature="sha256=deadbeef"),
        {k: v for k, v in headers_for(raw, payload["event_id"]).items() if k != SIM.SIGNATURE_HEADER},
        headers_for(raw, payload["event_id"], ts=str(NOW - 1), signature=SIM.compute_signature(SECRET, str(NOW), raw)),  # 다른 ts 로 서명
    ]
    for idx, headers in enumerate(cases):
        receiver = _fresh_receiver()
        resp = receiver.handle(headers, raw, NOW)
        assert (resp.status, resp.body.get("code")) == (401, "invalid_signature"), idx
        assert receiver.events == {}

    # 본문만 변조(서명은 원본 기준)
    tampered = copy.deepcopy(payload)
    tampered["delta_items"][0]["summary"] = "변조된 요약"
    receiver = _fresh_receiver()
    resp = receiver.handle(headers_for(raw, payload["event_id"]), raw_of(tampered), NOW)
    assert (resp.status, resp.body.get("code")) == (401, "invalid_signature")
    assert receiver.events == {}

    # 이벤트 ID 헤더 불일치 → 400 event_id_mismatch (서명·스키마는 정상)
    receiver = _fresh_receiver()
    resp = receiver.handle(headers_for(raw, "evt_171a0111-0000-4000-8000-000000000011"), raw, NOW)
    assert (resp.status, resp.body.get("code")) == (400, "event_id_mismatch")
    # 스키마 위반 → 400 invalid_payload, JSON 아님 → 400 invalid_json, 크기 초과 → 413
    bad_payload = copy.deepcopy(payload)
    bad_payload["game_slug"] = "unknown-game"
    bad_raw = raw_of(bad_payload)
    resp = _fresh_receiver().handle(headers_for(bad_raw, payload["event_id"]), bad_raw, NOW)
    assert (resp.status, resp.body.get("code")) == (400, "invalid_payload")
    bad_json = b'{"not json"'
    resp = _fresh_receiver().handle(headers_for(bad_json, payload["event_id"]), bad_json, NOW)
    assert (resp.status, resp.body.get("code")) == (400, "invalid_json")
    big_raw = b" " * (SIM.MAX_BODY_BYTES + 1)
    resp = _fresh_receiver().handle(headers_for(big_raw, payload["event_id"]), big_raw, NOW)
    assert resp.status == 413 and resp.body.get("code") == "payload_too_large"
    # 비밀 미설정 → 503 fail closed
    resp = SIM.OverlayWebhookReceiver("").handle(headers_for(raw, payload["event_id"]), raw, NOW)
    assert (resp.status, resp.body.get("code")) == (503, "webhook_not_configured")


def test_receiver_duplicate_200_idempotent_and_conflict_409() -> None:
    receiver = _fresh_receiver()
    receiver.seed_snapshot("tft", ETAG_A)
    payload = sample_payload(previous_snapshot_etag=ETAG_A, snapshot_etag=ETAG_B)
    raw = raw_of(payload)
    resp = receiver.handle(headers_for(raw, payload["event_id"]), raw, NOW)
    assert resp.status == 200 and resp.body["applied"] is True and resp.body["sequence"] == 1
    state_after = receiver.state_of("tft")
    assert state_after == {"last_sequence": 1, "snapshot_etag": ETAG_B}

    # 같은 body 재전송(새 timestampp 로 재서명) → 200 duplicate:true, 상태 불변
    resp = receiver.handle(headers_for(raw, payload["event_id"], ts=NOW + 1), raw, NOW)
    assert (resp.status, resp.body.get("ok"), resp.body.get("duplicate")) == (200, True, True)
    assert receiver.state_of("tft") == state_after

    # 같은 event_id · 다른 본문 → 409 event_id_conflict, 상태 불변
    conflict = copy.deepcopy(payload)
    conflict["delta_items"][0]["summary"] = "다른 본문"
    conflict_raw = raw_of(conflict)
    resp = receiver.handle(headers_for(conflict_raw, payload["event_id"]), conflict_raw, NOW)
    assert (resp.status, resp.body.get("code")) == (409, "event_id_conflict")
    assert receiver.state_of("tft") == state_after

    # 다른 event_id · 지난 순번 → 200 stale:true(미적용)
    stale = sample_payload(
        event_id="evt_171a0120-0000-4000-8000-000000000020",
        previous_snapshot_etag=ETAG_B,
        snapshot_etag=ETAG_C,
    )
    stale_raw = raw_of(stale)
    resp = receiver.handle(headers_for(stale_raw, stale["event_id"]), stale_raw, NOW)
    assert (resp.status, resp.body.get("ok"), resp.body.get("stale")) == (200, True, True)
    assert receiver.state_of("tft") == state_after


def test_receiver_sequencing_gap_and_snapshot_baseline() -> None:
    receiver = _fresh_receiver()
    receiver.seed_snapshot("tft", ETAG_A)
    first = sample_payload(previous_snapshot_etag=ETAG_A, snapshot_etag=ETAG_B)
    resp = receiver.handle(headers_for(raw_of(first), first["event_id"]), raw_of(first), NOW)
    assert resp.status == 200

    # 순번 건너뜀(1 다음 3) → 202 sequence_gap expected_sequence 2
    gap = sample_payload(
        event_id="evt_171a0130-0000-4000-8000-000000000030",
        sequence=3,
        previous_snapshot_etag=ETAG_B,
        snapshot_etag=ETAG_C,
    )
    resp = receiver.handle(headers_for(raw_of(gap), gap["event_id"]), raw_of(gap), NOW)
    assert (resp.status, resp.body.get("snapshot_required"), resp.body.get("code"), resp.body.get("expected_sequence")) == (
        202, True, "sequence_gap", 2
    )

    # 스냅샷 기준 불일치(sequence 2 인데 previous_etag 가 옛 ETAG_A) → 202 snapshot_mismatch
    mismatch = sample_payload(
        event_id="evt_171a0131-0000-4000-8000-000000000031",
        sequence=2,
        previous_snapshot_etag=ETAG_A,
        snapshot_etag=ETAG_C,
    )
    resp = receiver.handle(headers_for(raw_of(mismatch), mismatch["event_id"]), raw_of(mismatch), NOW)
    assert (resp.status, resp.body.get("snapshot_required"), resp.body.get("code")) == (202, True, "snapshot_mismatch")
    assert receiver.state_of("tft") == {"last_sequence": 1, "snapshot_etag": ETAG_B}

    # 올바른 sequence 2 + 직전 ETag → 200 applied
    second = sample_payload(
        event_id="evt_171a0132-0000-4000-8000-000000000032",
        sequence=2,
        previous_snapshot_etag=ETAG_B,
        snapshot_etag=ETAG_C,
        event_type="hotfix",
        patch_version="19.3",
        previous_patch_version="19.3",
    )
    resp = receiver.handle(headers_for(raw_of(second), second["event_id"]), raw_of(second), NOW)
    assert resp.status == 200 and resp.body.get("applied") is True
    assert receiver.state_of("tft") == {"last_sequence": 2, "snapshot_etag": ETAG_C}

    # 최초 발행(시드 없음): sequence 1 + previous null 만 허용
    fresh = _fresh_receiver()
    first_publish = sample_payload(
        event_id="evt_171a0140-0000-4000-8000-000000000040",
        game_slug="silver-palace",
        previous_snapshot_etag=None,
        snapshot_etag=ETAG_B,
        patch_version="1.1",
        previous_patch_version="1.0",
    )
    assert fresh.handle(headers_for(raw_of(first_publish), first_publish["event_id"]), raw_of(first_publish), NOW).status == 200

    fresh = _fresh_receiver()
    wrong_first = sample_payload(
        event_id="evt_171a0141-0000-4000-8000-000000000041",
        game_slug="silver-palace",
        previous_snapshot_etag=ETAG_A,
        snapshot_etag=ETAG_B,
        patch_version="1.1",
        previous_patch_version="1.0",
    )
    resp = fresh.handle(headers_for(raw_of(wrong_first), wrong_first["event_id"]), raw_of(wrong_first), NOW)
    assert (resp.status, resp.body.get("code")) == (202, "snapshot_mismatch")

    fresh = _fresh_receiver()
    wrong_seq = sample_payload(
        event_id="evt_171a0142-0000-4000-8000-000000000042",
        game_slug="silver-palace",
        sequence=2,
        previous_snapshot_etag=None,
        snapshot_etag=ETAG_B,
    )
    resp = fresh.handle(headers_for(raw_of(wrong_seq), wrong_seq["event_id"]), raw_of(wrong_seq), NOW)
    assert (resp.status, resp.body.get("code"), resp.body.get("expected_sequence")) == (202, "sequence_gap", 1)


# --------------------------------------------------------------------------- #
# 4) 델타 적용 · ETag 갱신 · 조건부 GET
# --------------------------------------------------------------------------- #
def test_conditional_get_strong_etag_only() -> None:
    bundle = {"etag": ETAG_A}
    body = b'{"etag":"x"}'
    assert SIM.conditional_get(bundle, body, None)[0] == 200
    assert SIM.conditional_get(bundle, body, ETAG_A)[:2] == (304, b"")
    assert SIM.conditional_get(bundle, body, f"{ETAG_B}, {ETAG_A}")[:2] == (304, b"")
    assert SIM.conditional_get(bundle, body, "*")[:2] == (304, b"")
    assert SIM.conditional_get(bundle, body, ETAG_B)[0] == 200
    assert SIM.conditional_get(bundle, body, "W/" + ETAG_A)[0] == 200  # 약한 ETag 는 일치로 보지 않는다
    status, out, etag = SIM.conditional_get(bundle, body, ETAG_B)
    assert status == 200 and out == body and etag == ETAG_A


def test_apply_delta_recomputes_etag_checksum_and_stays_under_50kb() -> None:
    bob = SIM._load_bundle_builder()
    outputs = bob.build_outputs(ROOT, max_bytes=bob.MAX_RESPONSE_BYTES)
    assert set(outputs) == set(SIM.SUPPORTED_GAMES)

    for game in SIM.SUPPORTED_GAMES:
        raw = outputs[game]["bytes"]
        bundle = json.loads(raw.decode("utf-8"))
        assert len(raw) < 51200 and outputs[game]["gzip_bytes"] < 51200
        assert SIM.verify_bundle_contract(bundle) is True
        assert SIM.ETAG_RE.fullmatch(bundle["etag"]) and SIM.CHECKSUM_RE.fullmatch(bundle["checksum"])

        event = SIM.payload_core_from_spec(game, "patch", 1, bundle["etag"])
        new_bundle = SIM.apply_delta_to_bundle(bundle, event)
        new_raw = SIM.serialize_bundle(new_bundle)
        assert new_bundle["etag"] != bundle["etag"]
        assert new_bundle["patch_version"] == event["patch_version"]
        assert new_bundle["updated_at"] == event["occurred_at"]
        assert SIM.verify_bundle_contract(new_bundle) is True
        assert len(new_raw) < 51200 and SIM.gzip_size(new_raw) < 51200
        assert len(new_bundle["data"]["applied_deltas"]) == 1
        assert new_bundle["data"]["applied_deltas"][0]["event_id"] == event["event_id"]
        # 결정론: 같은 입력이면 같은 바이트
        again = SIM.apply_delta_to_bundle(bundle, event)
        assert SIM.serialize_bundle(again) == new_raw
        # 원본 번들 dict 는 바뀌지 않는다(deep copy)
        assert "applied_deltas" not in bundle["data"]


# --------------------------------------------------------------------------- #
# 5) 원샷 CLI — --json · 종료 코드 · 결정론 · 저장소 보호
# --------------------------------------------------------------------------- #
def _hash_tree(paths: list[Path]) -> dict[str, str]:
    out: dict[str, str] = {}
    for path in paths:
        files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
        for f in files:
            if "__pycache__" in f.parts:
                continue
            out[str(f.relative_to(ROOT))] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def test_one_shot_cli_json_all_pass_exit_zero_and_deterministic() -> None:
    protected = [GENERATED_DIR, ROOT / "data" / "tft" / "meta.json", ROOT / "data" / "game-data" / "silver-palace"]
    before = _hash_tree(protected)

    run1 = subprocess.run([sys.executable, str(SIMULATOR), "--json"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert run1.returncode == 0, run1.stderr
    result = json.loads(run1.stdout)
    assert result["task"] == "171-A"
    assert result["schema_version"] == "1.0"
    assert result["bundle_builder"] == "scripts/build_overlay_bundle.py"
    assert result["max_bundle_bytes"] == 51200
    assert result["summary"]["status"] == "PASS"
    assert result["summary"]["failed"] == 0
    assert result["summary"]["total"] == result["summary"]["passed"] >= 40
    assert result["failures"] == []

    # 시나리오 그룹·필수 시나리오
    groups = {row["group"] for row in result["scenarios"]}
    assert {"contract", "bundle_baseline", "replay", "tampered", "normal", "idempotency", "etag_refresh", "sequencing"} <= groups
    ids = {row["id"] for row in result["scenarios"]}
    for game in SIM.SUPPORTED_GAMES:
        for suffix in (
            "patch.replay_past", "patch.replay_future", "patch.tampered_signature", "patch.tampered_body",
            "patch.normal", "patch.duplicate", "patch.conflict", "patch.etag_refresh",
            "hotfix.normal", "hotfix.etag_refresh",
        ):
            assert f"{game}.{suffix}" in ids, f"{game}.{suffix}"
        rep = result["bundles"][game]
        assert rep["baseline"]["under_50kb"] is True
        assert rep["after_patch"]["under_50kb"] is True and rep["after_patch"]["checksum_valid"] is True
        assert rep["after_hotfix"]["under_50kb"] is True and rep["after_hotfix"]["checksum_valid"] is True
        assert rep["after_patch"]["sequence"] == 1 and rep["after_hotfix"]["sequence"] == 2
        assert rep["after_patch"]["previous_etag"] == rep["baseline"]["etag"]
        assert rep["after_patch"]["etag"] != rep["baseline"]["etag"]
        assert rep["after_patch"]["etag_changed"] is True
        assert rep["after_hotfix"]["previous_etag"] == rep["after_patch"]["etag"]
        assert rep["after_hotfix"]["etag"] != rep["after_patch"]["etag"]
        assert rep["after_patch"]["patch_version"] == SIM.EVENT_SPECS[game]["patch"]["patch_version"]
        assert rep["after_hotfix"]["patch_version"] == SIM.EVENT_SPECS[game]["hotfix"]["patch_version"]
        assert rep["after_hotfix"]["previous_patch_version"] == SIM.EVENT_SPECS[game]["hotfix"]["patch_version"]
        assert rep["after_patch"]["client_cached_etag"] == rep["after_patch"]["etag"]
        assert rep["after_hotfix"]["client_cached_etag"] == rep["after_hotfix"]["etag"]
        assert rep["after_patch"]["if_none_match_new"] == 304 and rep["after_patch"]["if_none_match_old"] == 200
        assert rep["after_hotfix"]["if_none_match_new"] == 304 and rep["after_hotfix"]["if_none_match_old"] == 200
        assert rep["final_etag"] == rep["after_hotfix"]["etag"]
        assert rep["state"] == {"last_sequence": 2, "snapshot_etag": rep["final_etag"]}

    assert "tft.sequence.gap" in ids and "tft.sequence.snapshot_mismatch" in ids and "tft.sequence.stale" in ids
    for row in result["scenarios"]:
        assert row["ok"] is True, row["id"]

    # 결정론 — 두 번째 실행과 바이트 단위 동일
    run2 = subprocess.run([sys.executable, str(SIMULATOR), "--json"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert run2.returncode == 0
    assert run2.stdout == run1.stdout

    # 사람이 읽는 모드도 exit 0 + 요약
    human = subprocess.run([sys.executable, str(SIMULATOR)], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert human.returncode == 0, human.stderr
    assert "Summary:" in human.stdout and "PASS" in human.stdout
    assert "FAIL" not in human.stdout

    # 저장소 보호 파일(생성 번들·데이터)은 무수정
    assert _hash_tree(protected) == before


def test_one_shot_cli_out_dir_and_custom_now(tmp_path: Path) -> None:
    out_dir = tmp_path / "sim-out"
    run = subprocess.run(
        [sys.executable, str(SIMULATOR), "--json", "--now", "1800000000", "--out-dir", str(out_dir)],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    assert result["summary"]["status"] == "PASS" and result["summary"]["failed"] == 0
    assert result["now_sec"] == 1800000000
    assert result["saved_snapshots_dir"] == str(out_dir)
    for game in SIM.SUPPORTED_GAMES:
        assert (out_dir / "baseline" / f"{game}.json").is_file()
        assert (out_dir / f"after-patch-{game}.json").is_file()
        assert (out_dir / f"after-hotfix-{game}.json").is_file()
        assert (out_dir / f"after-hotfix-{game}.json").stat().st_size < 51200
    # 네트워크 없음 · 환경변수 비밀이 있으면 그 값을 쓴다는 표시만 남긴다(비밀 값 자체는 출력하지 않음)
    assert result["secret_source"] in {"simulation-default", "env"}
    assert "1798340400" not in json.dumps(result["summary"])


def test_runner_api_directly_returns_pass() -> None:
    result = SIM.run_simulation(now_sec=NOW, secret=SECRET)
    assert result["summary"]["failed"] == 0 and result["summary"]["status"] == "PASS"
    assert result["secret_source"] == "argument"
    assert "nexa-171a-test-secret" not in json.dumps(result)
    with pytest.raises(ValueError):
        SIM.run_simulation(now_sec=NOW, secret="")
