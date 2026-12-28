#!/usr/bin/env python3
"""128-A — LoL 증바람 · TFT · 아크 레이더스(+140-A 실버 팰리스) 패치 파이프라인 + 아크 메타데이터 점검.

    python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40"
    python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --json
    python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --md
    python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --strict

설계 원칙
  · 패치 메타 기준값은 `data/patch-pipeline.json`(신규 레지스트리)에서 읽고,
    허브 실제 값은 각 허브 인라인 JSON/HTML 에서 읽어 대조한다.
      - LoL: site/extra/lol/index.html #lol-data → dataChecked.patch · dataChecked.date · version · cdn
      - TFT: site/extra/tft/index.html #tft-data → patch.currentVersion · patch.sampleVersion · patch.checked
      - 아크: site/extra/arc-raiders/index.html #arc-data + HTML 문구 "2.11.0 · 2026-12-22 기준"
  · 아크 레이더스 #arc-data 는 `data/schemas/arc-raiders-v2.schema.json`(신규 v2 초안)으로 검증한다.
    외부 jsonschema 패키지 없이 이 저장소에서 쓰는 키워드(type·required·properties·additionalProperties·
    items·enum·pattern·minimum·maximum·exclusiveMinimum·minLength·minItems·oneOf·anyOf·$ref)만 구현한다.
  · 기본은 리포트 전용(항상 exit 0). `--strict` 도 **구조 오류(error)** 가 있을 때만 exit 2 다.
    기준일 경과·패치 예정일 초과·교차 참조 누락·apps.json 기준일 불일치는 strict 에서도 실패로 바꾸지 않는다.
  · 기준일은 `--as-of` 로 고정한다(생략 시 지금 KST). CI(check_build.py · workflow)는 이 스크립트를 호출하지 않는다.

규칙
  PM1 version_mismatch          레지스트리 version ↔ 허브 버전(DDragon 버전·cdn 포함) 불일치              error
  PM2 checked_at_mismatch       레지스트리 checked_at ↔ 허브 기준일 불일치                                  error
  PM3 checked_at_future         레지스트리 기준일이 --as-of 보다 미래                                          error
  PM4 stale                     허브 기준일 경과 일수 > stale_after_days                                       warn
  PM5 patch_overdue             다음 패치 예정일이 지났는데 허브 기준일이 그 전(패치 미반영)                  warn
  PM6 next_patch_missing        next_patch_at 이 null 이고 사유 없음 / 형식 오류 / checked_at 이전           warn/error
                                (null + next_patch_note 있으면 info — 일정 미공개 게임)
  PM7 source_url_invalid        현재 패치 공식 출처 URL 형식 오류                                              error
  PM8 stale_after_days_invalid  stale_after_days 가 1~60 정수 아님                                             error
  PM9 registry_missing_field    레지스트리 게임 항목·필수 필드 누락                                            error
  XR1 dangling_augfit_ref       TFT augFit 덱·증강 이름이 현재 덱·증강 목록에 없음                              warn
  XR2 dangling_skill_prereq     아크 skills[].prereq 가 없는 스킬 id 를 가리킴(데이터가 생길 때만)             warn
  ID1 duplicate_id              목록 안 중복 이름·id (아크 무기·ARC·맵·스킬 / TFT 덱·증강 / LoL 증강·챔피언)     error
  ARC1 schema_violation         아크 #arc-data 가 arc-raiders-v2 스키마 위반                                    error
  ARC2 dual_mode_range_unexpressed  이중 모드(힙/ADS) 무기의 range: null — 수치 없음 표시(공백)               info
  ARC3 dual_mode_range_collapsed    이중 모드 무기를 단일 숫자 range 로 접음                                  warn
  ARC4 range_missing_invalid    이중 모드 표기가 없는데 range: null                                            error
  ARC5 skills_absent            스킬 트리 데이터 미보유(공백)                                                   info
  ARC6 map_poi_absent           맵 좌표·POI 데이터 없음(공백)                                                   info
  APP1 apps_updated_mismatch    data/apps.json <slug>.updated ≠ 허브 기준일                                     warn
  APP2 apps_updated_missing     data/apps.json <slug>.updated 누락·형식 오류                                     warn
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))

REGISTRY = "data/patch-pipeline.json"
SCHEMA = "data/schemas/arc-raiders-v2.schema.json"
APPS = "data/apps.json"

HUBS = {
    "lol": {"label": "LoL 증바람", "file": "site/extra/lol/index.html", "script": "lol-data"},
    "tft": {"label": "TFT", "file": "site/extra/tft/index.html", "script": "tft-data"},
    "arc-raiders": {"label": "아크 레이더스", "file": "site/extra/arc-raiders/index.html", "script": "arc-data"},
    "pokemon": {"label": "포켓몬 챔피언스", "file": "site/extra/pokemon/index.html", "script": "pkm-data"},
    # 140-A D-9: 실버 팰리스는 허브 인라인 JSON 블록이 없어 SSOT meta.json 을 직접 읽는다.
    "silver-palace": {"label": "실버 팰리스", "file": "data/game-data/silver-palace/meta.json", "script": None},
}
PIPELINE_GAMES = ("lol", "tft", "arc-raiders", "silver-palace")
APPS_GAME_SLUGS = ("lol", "tft", "arc-raiders", "pokemon", "silver-palace")  # apps.json 기준일 대조(191-B: 실버 팰리스 허브 문구·meta·apps.updated 를 2026-12-28 로 동기화해 대조에 포함)
REGISTRY_REQUIRED = ["version", "checked_at", "next_patch_at", "source_url", "stale_after_days"]
URL_RE = re.compile(r"^https?://[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9-]+)+(?::\d+)?(?:/[^\s\"'<>]*)?$")
ARC_BASIS_RE = re.compile(r"(\d+\.\d+\.\d+)\s*·\s*(\d{4}-\d{2}-\d{2})\s*기준")
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
LEVEL_ORDER = {"error": 0, "warn": 1, "info": 2}


# --------------------------------------------------------------------------- #
# 시각·날짜
# --------------------------------------------------------------------------- #
def parse_as_of(text: str | None) -> datetime:
    """'YYYY-MM-DD' / 'YYYY-MM-DD HH:MM' / ISO 문자열 → KST aware datetime. 생략 시 지금 KST."""
    if not text:
        return datetime.now(KST).replace(second=0, microsecond=0)
    s = str(text).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4) or 0)
        mi = int(m.group(5) or 0)
        ss = int(m.group(6) or 0)
        return datetime(y, mo, d, hh, mi, ss, tzinfo=KST)
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt.astimezone(KST)


def fmt_as_of(now: datetime) -> str:
    n = now.astimezone(KST)
    return f"{n.year:04d}-{n.month:02d}-{n.day:02d} {n.hour:02d}:{n.minute:02d} KST"


def _date_of(text: object) -> date | None:
    m = DATE_RE.match(str(text or "").strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _is_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# --------------------------------------------------------------------------- #
# 로딩
# --------------------------------------------------------------------------- #
def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def extract_json_block(html: str, script_id: str) -> dict:
    m = re.search(
        r'<script id="' + re.escape(script_id) + r'" type="application/json">(.*?)</script>', html, re.S
    )
    if not m:
        raise ValueError(f"#{script_id} JSON 블록을 찾지 못했습니다")
    obj = json.loads(m.group(1))
    if not isinstance(obj, dict):
        raise ValueError(f"#{script_id} JSON 최상위가 객체가 아닙니다")
    return obj


def load_hubs(root: Path | None = None) -> dict:
    base = Path(root or ROOT)
    out: dict[str, dict] = {}
    for slug, meta in HUBS.items():
        path = base / meta["file"]
        if not path.exists():
            out[slug] = {"html": "", "data": {}, "missing": True}
            continue
        html = path.read_text(encoding="utf-8")
        if meta.get("script") is None:
            # 140-A: meta.json 같은 순수 JSON 파일이 허브 기준값 원본인 경우(실버 팰리스)
            try:
                parsed = json.loads(html)
                data = parsed if isinstance(parsed, dict) else {}
            except ValueError:
                data = {}
        else:
            try:
                data = extract_json_block(html, meta["script"])
            except ValueError:
                data = {}
        out[slug] = {"html": html, "data": data}
    return out


def load_registry(root: Path | None = None) -> dict | None:
    path = Path(root or ROOT) / REGISTRY
    if not path.exists():
        return None
    try:
        return _read_json(path)  # type: ignore[return-value]
    except json.JSONDecodeError:
        return None


def load_schema(root: Path | None = None) -> dict | None:
    path = Path(root or ROOT) / SCHEMA
    if not path.exists():
        return None
    try:
        return _read_json(path)  # type: ignore[return-value]
    except json.JSONDecodeError:
        return None


def load_apps(root: Path | None = None) -> dict | None:
    path = Path(root or ROOT) / APPS
    if not path.exists():
        return None
    try:
        return _read_json(path)  # type: ignore[return-value]
    except json.JSONDecodeError:
        return None


# --------------------------------------------------------------------------- #
# 아크 v2 스키마 — 최소 JSON Schema 검증기
# --------------------------------------------------------------------------- #
def _matches_type(value: object, type_name: str) -> bool:
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "number":
        return _is_num(value)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "null":
        return value is None
    return True


def _type_name(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    if isinstance(value, str):
        return "string"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    return type(value).__name__


def _resolve_ref(node: object, root_schema: dict) -> object:
    while isinstance(node, dict) and "$ref" in node:
        ref = node["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/"):
            break
        target: object = root_schema
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(target, dict) or part not in target:
                return node
            target = target[part]
        node = target
    return node


def validate_schema(instance: object, schema: object, root_schema: dict | None = None, path: str = "$") -> list[str]:
    """arc-raiders-v2.schema.json 에 쓰는 JSON Schema 키워드만 구현한 최소 검증기."""
    root = root_schema if root_schema is not None else (schema if isinstance(schema, dict) else {})
    schema = _resolve_ref(schema, root)
    if not isinstance(schema, dict):
        return []
    errors: list[str] = []

    t = schema.get("type")
    if t is not None:
        types = [t] if isinstance(t, str) else list(t)
        if not any(_matches_type(instance, ty) for ty in types):
            return [f"{path}: 타입 {types} 기대, 실제 {_type_name(instance)}"]

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: {schema['const']!r} 이어야 함")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: 허용값 {schema['enum']} 밖({instance!r})")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: 길이 {schema['minLength']} 미만")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: 패턴 {schema['pattern']} 불일치({instance!r})")

    if _is_num(instance):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {schema['minimum']} 이상이어야 함({instance})")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {schema['maximum']} 이하여야 함({instance})")
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            errors.append(f"{path}: {schema['exclusiveMinimum']} 초과여야 함({instance})")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: 항목 {schema['minItems']}개 이상이어야 함")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors.extend(validate_schema(item, schema["items"], root, f"{path}[{i}]"))

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: 필수 필드 '{key}' 누락")
        props = schema.get("properties") or {}
        for key, value in instance.items():
            if key in props:
                errors.extend(validate_schema(value, props[key], root, f"{path}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: 허용되지 않은 필드 '{key}'")

    if "oneOf" in schema and isinstance(schema["oneOf"], list):
        branches = schema["oneOf"]
        ok = sum(1 for b in branches if not validate_schema(instance, b, root, path))
        if ok != 1:
            errors.append(f"{path}: oneOf {len(branches)}개 중 정확히 1개를 만족해야 하는데 {ok}개 만족")
    if "anyOf" in schema and isinstance(schema["anyOf"], list):
        branches = schema["anyOf"]
        ok = sum(1 for b in branches if not validate_schema(instance, b, root, path))
        if ok < 1:
            errors.append(f"{path}: anyOf 어느 조건도 만족하지 못함")

    return errors


# --------------------------------------------------------------------------- #
# 허브 실값 추출
# --------------------------------------------------------------------------- #
def hub_values(slug: str, hub: dict) -> dict:
    """허브 인라인 JSON·HTML 에서 패치 버전·기준일을 읽는다."""
    data = hub.get("data") or {}
    html = hub.get("html") or ""
    if slug == "lol":
        dc = data.get("dataChecked") or {}
        return {
            "version": dc.get("patch"),
            "checked_at": dc.get("date"),
            "ddragon_version": data.get("version"),
            "cdn": data.get("cdn"),
        }
    if slug == "tft":
        p = data.get("patch") or {}
        return {
            "version": p.get("currentVersion"),
            "sample_version": p.get("sampleVersion"),
            "checked_at": p.get("checked"),
        }
    if slug == "arc-raiders":
        m = ARC_BASIS_RE.search(html)
        return {
            "version": m.group(1) if m else None,
            "checked_at": m.group(2) if m else None,
        }
    if slug == "pokemon":
        meta = data.get("meta") or {}
        off = str(meta.get("official") or "")
        d = _date_of(off)
        return {"version": meta.get("season"), "checked_at": d.isoformat() if d else None}
    if slug == "silver-palace":
        # 140-A: 실버 팰리스 SSOT data/game-data/silver-palace/meta.json (game_version·patch_version 모두 1.0)
        return {
            "version": data.get("patch_version") or data.get("game_version"),
            "checked_at": data.get("checked_at"),
        }
    return {}


def _dups(values: list) -> list:
    seen: set = set()
    out: list = []
    for v in values:
        if v in seen and v not in out:
            out.append(v)
        seen.add(v)
    return out


# --------------------------------------------------------------------------- #
# 점검
# --------------------------------------------------------------------------- #
def audit(
    registry_obj: dict | None,
    schema_obj: dict | None,
    apps_obj: dict | None,
    hubs: dict,
    as_of_dt: datetime,
) -> dict:
    findings: list[dict] = []

    def add(rule: str, level: str, message: str, game: str | None = None, item: str | None = None) -> None:
        f: dict = {"rule": rule, "level": level, "message": message}
        if game is not None:
            f["game"] = game
        if item is not None:
            f["item"] = item
        findings.append(f)

    as_of_date = as_of_dt.date()
    reg_games = (registry_obj or {}).get("games") or {}
    if not isinstance(registry_obj, dict):
        add("PM9", "error", f"레지스트리 {REGISTRY} 를 읽지 못했습니다")
    if not isinstance(schema_obj, dict):
        add("ARC1", "error", f"스키마 {SCHEMA} 를 읽지 못했습니다", "arc-raiders")

    games_out: dict[str, dict] = {}
    hub_basis: dict[str, dict] = {}

    # ---- 1) 패치 메타 대조 (LoL · TFT · 아크) ---- #
    for slug in PIPELINE_GAMES:
        label = HUBS[slug]["label"]
        hub = hubs.get(slug) or {"html": "", "data": {}}
        h = hub_values(slug, hub)
        hub_basis[slug] = h
        if hub.get("missing"):
            add("PM9", "error", f"{label}: 허브 파일 {HUBS[slug]['file']} 이 없음", slug)
        meta = reg_games.get(slug)
        if not isinstance(meta, dict):
            add("PM9", "error", f"{label}: 레지스트리에 '{slug}' 항목이 없음", slug)
            continue

        for key in REGISTRY_REQUIRED:
            if key not in meta:
                add("PM9", "error", f"{label}: 레지스트리 필수 필드 '{key}' 누락", slug, key)

        version = meta.get("version")
        hub_version = h.get("version")
        if hub_version is None:
            add("PM1", "error", f"{label}: 허브에서 패치 버전을 찾지 못함", slug)
        elif version is not None and str(hub_version) != str(version):
            add("PM1", "error", f"{label}: 허브 버전 {hub_version} ≠ 레지스트리 {version}", slug, "version")

        if slug == "lol":
            dd_reg = meta.get("ddragon_version")
            dd_hub = h.get("ddragon_version")
            cdn = str(h.get("cdn") or "")
            if dd_hub and hub_version and dd_reg is None:
                add("PM1", "error", f"{label}: 레지스트리에 ddragon_version 누락(허브 {dd_hub})", slug, "ddragon_version")
            if dd_reg and not dd_hub:
                add("PM1", "error", f"{label}: 허브에서 Data Dragon 버전을 찾지 못함(레지스트리 {dd_reg})", slug, "ddragon_version")
            if dd_reg and dd_hub and str(dd_reg) != str(dd_hub):
                add("PM1", "error", f"{label}: Data Dragon 허브 {dd_hub} ≠ 레지스트리 {dd_reg}", slug, "ddragon_version")
            if dd_hub and cdn and f"/cdn/{dd_hub}" not in cdn:
                add("PM1", "error", f"{label}: cdn({cdn}) 이 Data Dragon {dd_hub} 를 가리키지 않음", slug, "cdn")
        if slug == "tft":
            sv = h.get("sample_version")
            if sv and hub_version and sv != hub_version:
                add("PM1", "error", f"{label}: sampleVersion {sv} ≠ currentVersion {hub_version}", slug, "sampleVersion")

        checked_at = _date_of(meta.get("checked_at"))
        hub_checked = _date_of(h.get("checked_at"))
        if "checked_at" in meta and checked_at is None:
            add("PM2", "error", f"{label}: 레지스트리 checked_at 형식 오류({meta.get('checked_at')!r})", slug, "checked_at")
        if hub_checked is None:
            add("PM2", "error", f"{label}: 허브에서 기준일을 찾지 못함", slug)
        elif checked_at is not None and hub_checked != checked_at:
            add("PM2", "error", f"{label}: 허브 기준일 {hub_checked} ≠ 레지스트리 {checked_at}", slug, "checked_at")
        if checked_at is not None and checked_at > as_of_date:
            add("PM3", "error", f"{label}: 기준일 {checked_at} 이 기준 시각보다 미래", slug)

        stale_limit = meta.get("stale_after_days")
        stale_limit_ok = isinstance(stale_limit, int) and not isinstance(stale_limit, bool) and 1 <= stale_limit <= 60
        if "stale_after_days" in meta and not stale_limit_ok:
            add("PM8", "error", f"{label}: stale_after_days 가 1~60 정수 아님({stale_limit!r})", slug, "stale_after_days")

        age = None
        stale = False
        if checked_at is not None:
            age = (as_of_date - checked_at).days
            if stale_limit_ok and age > stale_limit:
                stale = True
                add("PM4", "warn", f"{label}: 기준일 {checked_at} 경과 {age}일 > 임계 {stale_limit}일 — 재확인 필요", slug)

        # next_patch_at
        next_raw = meta.get("next_patch_at")
        next_date = None
        overdue = False
        not_public = False
        has_next_key = "next_patch_at" in meta
        if has_next_key and next_raw is None:
            if meta.get("next_patch_note"):
                not_public = True
                add("PM6", "info", f"{label}: 다음 패치 일정 미공개(next_patch_at null) — 공지 확인 주기로 대체", slug, "next_patch_at")
            else:
                add("PM6", "warn", f"{label}: next_patch_at 이 null 인데 사유(next_patch_note)도 없음", slug, "next_patch_at")
        elif has_next_key:
            next_date = _date_of(next_raw)
            if next_date is None:
                add("PM6", "error", f"{label}: next_patch_at 형식 오류({next_raw!r})", slug, "next_patch_at")
            elif checked_at is not None and next_date <= checked_at:
                add("PM6", "error", f"{label}: next_patch_at({next_date}) 이 checked_at({checked_at}) 보다 앞섬", slug, "next_patch_at")
            elif as_of_date >= next_date and checked_at is not None and checked_at < next_date:
                overdue = True
                np_label = meta.get("next_patch") or "다음 패치"
                add("PM5", "warn", f"{label}: {np_label} 예정일 {next_date} 이 지났는데 허브 기준일이 {checked_at} — 패치 반영 필요", slug, "next_patch_at")

        src = meta.get("source_url")
        if "source_url" in meta and (not isinstance(src, str) or not URL_RE.match(src)):
            add("PM7", "error", f"{label}: source_url 형식 오류({src!r})", slug, "source_url")

        entry = {
            "label": label,
            "version": version,
            "hub_version": hub_version,
            "checked_at": meta.get("checked_at"),
            "hub_checked_at": h.get("checked_at"),
            "checked_age_days": age,
            "stale_after_days": stale_limit if stale_limit_ok else None,
            "stale": stale,
            "next_patch": meta.get("next_patch"),
            "next_patch_at": next_raw if next_date is not None else None,
            "days_to_next_patch": (next_date - as_of_date).days if next_date is not None else None,
            "overdue": overdue,
            "next_patch_unpublished": not_public,
            "source_url": src,
        }
        if slug == "lol":
            entry["ddragon_version"] = meta.get("ddragon_version")
        games_out[slug] = entry

    # ---- 2) TFT augFit 교차 참조 ---- #
    tft = (hubs.get("tft") or {}).get("data") or {}
    decks = [d for d in (tft.get("decks") or []) if isinstance(d, dict)]
    augs = [a for a in (tft.get("augments") or []) if isinstance(a, dict)]
    deck_names = [d.get("name") for d in decks]
    aug_names = [a.get("n") for a in augs]
    for fit in tft.get("augFit") or []:
        if not isinstance(fit, dict):
            continue
        deck = fit.get("deck")
        for a in fit.get("augs") or []:
            if a not in aug_names:
                add("XR1", "warn", f"augFit '{deck}' 증강 '{a}' 이 증강 목록({len(aug_names)}종)에 없음", "tft", a)
        if deck not in deck_names:
            add("XR1", "warn", f"augFit 덱 '{deck}' 이 현재 덱 {len(deck_names)}종에 없음(링크 없이 표시됨)", "tft", deck)

    # ---- 3) 중복 ID ---- #
    arc = (hubs.get("arc-raiders") or {}).get("data") or {}
    weapons = [w for w in (arc.get("weapons") or []) if isinstance(w, dict)]
    arcs = [a for a in (arc.get("arc") or []) if isinstance(a, dict)]
    maps = [m for m in (arc.get("maps") or []) if isinstance(m, dict)]
    skills = [s for s in (arc.get("skills") or []) if isinstance(s, dict)]
    for coll, values, game in (
        ("weapons", [w.get("n") for w in weapons], "arc-raiders"),
        ("arc", [a.get("n") for a in arcs], "arc-raiders"),
        ("maps", [m.get("n") for m in maps], "arc-raiders"),
        ("skills", [s.get("id") for s in skills], "arc-raiders"),
        ("decks", [d.get("id") for d in decks], "tft"),
        ("deck_names", deck_names, "tft"),
        ("augments", aug_names, "tft"),
    ):
        for dup in _dups(values):
            if dup is not None:
                add("ID1", "error", f"{game}: {coll} 에 중복 ID '{dup}'", game, dup)
    lol = (hubs.get("lol") or {}).get("data") or {}
    for coll, values in (
        ("augments", [(a or {}).get("name") for a in (lol.get("augments") or []) if isinstance(a, dict)]),
        ("champs", [(c or {}).get("id") for c in (lol.get("champs") or []) if isinstance(c, dict)]),
    ):
        for dup in _dups(values):
            if dup is not None:
                add("ID1", "error", f"lol: {coll} 에 중복 ID '{dup}'", "lol", dup)

    # ---- 4) 아크 메타데이터 (v2 스키마·공백) ---- #
    schema_errors = validate_schema(arc, schema_obj) if isinstance(schema_obj, dict) else []
    for err in schema_errors:
        add("ARC1", "error", f"arc-data 스키마 위반: {err}", "arc-raiders")

    range_missing: list = []
    dual_mode: list[dict] = []
    for w in weapons:
        name = w.get("n")
        rng = w.get("range")
        mode = str(w.get("mode") or "")
        is_dual = ("힙" in mode and "ADS" in mode)
        if rng is None:
            range_missing.append(name)
        if is_dual:
            represented = isinstance(rng, dict) and all(k in rng for k in ("hip", "ads"))
            dual_mode.append({"name": name, "mode": mode, "range": rng, "represented": represented})
            if rng is None:
                add("ARC2", "info", f"weapons '{name}' — 이중 모드(힙/ADS) 사거리 미표현(range: null, 화면 '— 수치 없음')", "arc-raiders", name)
            elif _is_num(rng):
                add("ARC3", "warn", f"weapons '{name}' — 이중 모드 무기를 단일 range({rng})로 접음", "arc-raiders", name)
        elif rng is None:
            add("ARC4", "error", f"weapons '{name}' — range: null 인데 힙/ADS 이중 모드 표기가 없음", "arc-raiders", name)

    skills_present = len(skills) > 0
    if not skills_present:
        add("ARC5", "info", "스킬 트리 데이터 미보유(#arc-data 에 skills 없음) — v2 스키마 $defs.skill 로 정의", "arc-raiders", "skills")
    else:
        skill_ids = {s.get("id") for s in skills}
        for s in skills:
            for pre in s.get("prereq") or []:
                if pre not in skill_ids:
                    add("XR2", "warn", f"skills '{s.get('id')}' 선행 조건 '{pre}' 이 없는 스킬 id", "arc-raiders", pre)

    poi_present = any(isinstance(m.get("poi"), list) and len(m.get("poi")) > 0 for m in maps)
    coords_present = any(m.get("coordinates") is not None for m in maps)
    if not poi_present:
        add("ARC6", "info", "맵 좌표·POI 데이터 없음(maps[] 는 n·ko·rounds·dur·img·alt·tip 만 보유) — v2 maps[].poi·coordinates 로 정의", "arc-raiders", "maps[].poi")

    gap_rule_map = {"ARC2": "GAP-ARC-1", "ARC3": "GAP-ARC-1", "ARC4": "GAP-ARC-1", "ARC5": "GAP-ARC-2", "ARC6": "GAP-ARC-3"}
    gaps = [
        {"id": gap_rule_map[f["rule"]], "rule": f["rule"], "level": f["level"], "field": f.get("item"), "message": f["message"]}
        for f in findings
        if f["rule"] in gap_rule_map
    ]

    # ---- 5) data/apps.json ↔ 허브 기준일 ---- #
    apps_map = ((apps_obj or {}).get("apps") or {}) if isinstance(apps_obj, dict) else {}
    apps_dates: dict[str, dict] = {}
    for slug in APPS_GAME_SLUGS:
        if slug not in hub_basis:
            hub_basis[slug] = hub_values(slug, hubs.get(slug) or {"html": "", "data": {}})
        basis_date = hub_basis[slug].get("checked_at")
        app = apps_map.get(slug) if isinstance(apps_map, dict) else None
        updated = (app or {}).get("updated") if isinstance(app, dict) else None
        label = HUBS[slug]["label"]
        match = False
        if not isinstance(apps_obj, dict):
            add("APP2", "warn", f"data/apps.json 을 읽지 못했습니다({slug})", slug)
        elif _date_of(updated) is None:
            add("APP2", "warn", f"{label}: data/apps.json {slug}.updated 누락·형식 오류({updated!r})", slug, "updated")
        elif basis_date and updated != basis_date:
            add("APP1", "warn", f"{label}: data/apps.json {slug}.updated {updated} ≠ 허브 기준일 {basis_date}", slug, "updated")
        else:
            match = bool(basis_date)
        apps_dates[slug] = {"apps_updated": updated, "hub_basis_date": basis_date, "match": match}

    for slug, entry in games_out.items():
        ad = apps_dates.get(slug) or {}
        entry["apps_updated"] = ad.get("apps_updated")
        entry["apps_matches_hub_date"] = ad.get("match")

    summary = {
        "errors": sum(1 for f in findings if f["level"] == "error"),
        "warnings": sum(1 for f in findings if f["level"] == "warn"),
        "info": sum(1 for f in findings if f["level"] == "info"),
    }

    return {
        "as_of": fmt_as_of(as_of_dt),
        "as_of_date": as_of_date.isoformat(),
        "registry": REGISTRY,
        "schema": SCHEMA,
        "games": games_out,
        "apps_dates": apps_dates,
        "arc_metadata": {
            "schema_version": ((schema_obj or {}).get("x-nexa") or {}).get("version") if isinstance(schema_obj, dict) else None,
            "schema_errors": len(schema_errors),
            "counts": {
                "weapons": len(weapons),
                "arc": len(arcs),
                "maps": len(maps),
                "skills": len(skills),
            },
            "range_missing": range_missing,
            "dual_mode": dual_mode,
            "skills_present": skills_present,
            "map_poi_present": poi_present,
            "map_coordinates_present": coords_present,
            "gaps": gaps,
        },
        "summary": summary,
        "findings": findings,
    }


def check(root: Path | None = None, as_of: datetime | None = None) -> dict:
    base = Path(root or ROOT)
    return audit(
        load_registry(base),
        load_schema(base),
        load_apps(base),
        load_hubs(base),
        as_of or parse_as_of(None),
    )


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def exit_code(report: dict, strict: bool = False) -> int:
    if strict and (report.get("summary") or {}).get("errors", 0) > 0:
        return 2
    return 0


def render_text(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"[patch-pipeline] 기준 {report['as_of']} · error {s['errors']} · warn {s['warnings']} · info {s['info']}",
    ]
    for f in report["findings"]:
        game = f" ({f['game']})" if f.get("game") else ""
        lines.append(f"  [{f['level']}] {f['rule']}{game} {f['message']}")
    return "\n".join(lines) + "\n"


def render_md(report: dict) -> str:
    s = report["summary"]
    out: list[str] = []
    out.append("# 128-A 패치 파이프라인 · 아크 메타데이터 점검 리포트")
    out.append("")
    out.append(f"- 기준 시각: **{report['as_of']}**")
    out.append(f"- 레지스트리: `{report['registry']}` · 스키마: `{report['schema']}`")
    out.append(f"- 결과: **error {s['errors']} · warn {s['warnings']} · info {s['info']}**")
    out.append("")
    out.append("## 패치 메타 (LoL 증바람 · TFT · 아크 레이더스 · 실버 팰리스)")
    out.append("")
    out.append("| 게임 | 버전 | 기준일(경과 / 임계) | 다음 패치 | 출처 |")
    out.append("|---|---|---|---|---|")
    for slug in PIPELINE_GAMES:
        g = (report.get("games") or {}).get(slug)
        if not g:
            continue
        ver = str(g.get("version"))
        if g.get("ddragon_version"):
            ver += f" (DDragon {g['ddragon_version']})"
        age = g.get("checked_age_days")
        stale = " · **stale**" if g.get("stale") else ""
        basis = f"{g.get('checked_at')} ({age}일 / {g.get('stale_after_days')}일){stale}"
        if g.get("next_patch_at"):
            days = g.get("days_to_next_patch")
            dlabel = f"D-{days}" if isinstance(days, int) and days > 0 else (f"D+{-days}" if isinstance(days, int) and days < 0 else "D-day")
            nxt = f"{g.get('next_patch')} · {g['next_patch_at']} ({dlabel})"
            if g.get("overdue"):
                nxt += " · **지남**"
        else:
            nxt = "미공개(null)" if g.get("next_patch_unpublished") else "—"
        out.append(f"| {g.get('label')} | {ver} | {basis} | {nxt} | <{g.get('source_url')}> |")
    out.append("")
    out.append("## data/apps.json ↔ 허브 기준일")
    out.append("")
    out.append("| 게임 | apps.json updated | 허브 기준일 | 판정 |")
    out.append("|---|---|---|---|")
    for slug in APPS_GAME_SLUGS:
        a = (report.get("apps_dates") or {}).get(slug) or {}
        verdict = "일치" if a.get("match") else "불일치"
        out.append(f"| {slug} | {a.get('apps_updated')} | {a.get('hub_basis_date')} | {verdict} |")
    out.append("")
    am = report.get("arc_metadata") or {}
    c = am.get("counts") or {}
    out.append("## 아크 레이더스 메타데이터 (v2 스키마 점검)")
    out.append("")
    out.append(
        f"- 무기 {c.get('weapons')} · ARC {c.get('arc')} · 맵 {c.get('maps')} · 스킬 {c.get('skills')} · 스키마 위반 {am.get('schema_errors')}"
    )
    out.append(f"- range 결측: {', '.join(am.get('range_missing') or []) or '없음'}")
    for d in am.get("dual_mode") or []:
        state = "표현됨" if d.get("represented") else "미표현(null)"
        out.append(f"- 이중 모드: {d.get('name')} · {d.get('mode')} · {state}")
    out.append(f"- skills 키 존재: {am.get('skills_present')} · 맵 POI 존재: {am.get('map_poi_present')} · 맵 좌표 존재: {am.get('map_coordinates_present')}")
    for g in am.get("gaps") or []:
        out.append(f"- {g['id']} ({g['level']}): {g['message']}")
    out.append("")
    out.append("## 발견 항목")
    out.append("")
    if not report["findings"]:
        out.append("- 없음")
    for f in report["findings"]:
        game = f" ({f['game']})" if f.get("game") else ""
        out.append(f"- **[{f['level']}] {f['rule']}**{game}: {f['message']}")
    out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="128-A 패치 파이프라인 · 아크 메타데이터 점검")
    ap.add_argument("--as-of", default=None, help="기준 시각 (YYYY-MM-DD[ HH:MM], KST). 생략 시 지금")
    ap.add_argument("--root", default=None, help="저장소 루트 대신 읽을 디렉터리(테스트용)")
    ap.add_argument("--json", action="store_true", help="JSON 리포트 출력")
    ap.add_argument("--md", action="store_true", help="Markdown 리포트 출력")
    ap.add_argument("--strict", action="store_true", help="구조 오류(error)가 있으면 exit 2")
    args = ap.parse_args(argv)

    now = parse_as_of(args.as_of)
    report = check(Path(args.root) if args.root else None, now)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.md:
        print(render_md(report))
    else:
        sys.stdout.write(render_text(report))
    return exit_code(report, strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
