#!/usr/bin/env python3
"""130-A 회귀 테스트 — 1차 검증 KPI 게이트 현재 상태 · LFG(파티 매칭)/크로스 플랫폼 프로필 스키마 초안.

    python3 -m pytest tests/130a/ -v

검증 범위
  1) KPI 게이트 현재 상태(reports/130a-kpi-gate-status.json)
     - 125-A 자산을 재사용해 현재 상태가 PENDING(실측 미수집)임을 확인 — 가짜 PASS 금지
     - 임계치 경계(199/200/201 · 14.99/15.0/15.01 · None → PENDING)를 125-A 헬퍼와 대조
     - 합성 예시(9건 · 42.86%)는 실측이 아니며 게이트 value 로 새지 않았음을 확인
     - 실측 투입 체크리스트 · 차단 사유 · 열린 PR #231~#235 충돌 검증 기록
  2) data/schemas/lfg-party.schema.json (JSON Schema draft 2020-12)
     - 필수 필드(expires_at 포함) · status/moderation_status enum · additionalProperties=false
     - slots_open <= party_size · status↔slots_open · TTL 24시간 · rank 순서 · 만료/노출 필터
     - PII 금지 필드 거부 · 자유 텍스트 연락처 패턴 거부
  3) data/schemas/cross-platform-profile.schema.json (JSON Schema draft 2020-12)
     - visibility enum(private/friends/public) · linked_accounts 구조 · 인증 상태
     - 민감 키(password·email·token·phone …) 거부 · 연락처 텍스트 거부
     - consent_version · deletion_requested_at
  4) 합성 샘플 2종(synthetic: true · 실존 유저 정보 없음 · wired_into_build=false)
  5) docs/130a-kpi-gate-and-lfg-profile-schema.md 필수 기록 · 113-A supa_refs 스냅샷 보호

외부 jsonschema 패키지 없이 테스트에 포함한 최소 검증기로 스키마 키워드를 직접 해석한다.
실제 DB·빌드·라우트에는 연결하지 않는다(초안 문서·스키마만).
"""
from __future__ import annotations

import copy
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
import sys

if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import kpi_report_125a as K  # noqa: E402

REPORT_PATH = ROOT / "reports" / "130a-kpi-gate-status.json"
TEMPLATE_PATH = ROOT / "data" / "templates" / "125a-kpi-report-template.json"
HELPER_PATH = ROOT / "scripts" / "kpi_report_125a.py"
LFG_SCHEMA_PATH = ROOT / "data" / "schemas" / "lfg-party.schema.json"
LFG_SAMPLE_PATH = ROOT / "data" / "schemas" / "lfg-party.sample.json"
PROFILE_SCHEMA_PATH = ROOT / "data" / "schemas" / "cross-platform-profile.schema.json"
PROFILE_SAMPLE_PATH = ROOT / "data" / "schemas" / "cross-platform-profile.sample.json"
DOC_PATH = ROOT / "docs" / "130a-kpi-gate-and-lfg-profile-schema.md"
APPS_PATH = ROOT / "data" / "apps.json"
I18N_PATH = ROOT / "data" / "i18n.json"
BUILD_PY_PATH = ROOT / "scripts" / "build.py"
CHECK_BUILD_PATH = ROOT / "scripts" / "check_build.py"

BASE_COMMIT = "1e2b9de7753bf704cdb3435886089874c719a83d"
OPEN_PR_NUMBERS = [231, 232, 233, 234, 235]

REPORT = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
TEMPLATE = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
LFG_SCHEMA = json.loads(LFG_SCHEMA_PATH.read_text(encoding="utf-8"))
LFG_SAMPLE = json.loads(LFG_SAMPLE_PATH.read_text(encoding="utf-8"))
PROFILE_SCHEMA = json.loads(PROFILE_SCHEMA_PATH.read_text(encoding="utf-8"))
PROFILE_SAMPLE = json.loads(PROFILE_SAMPLE_PATH.read_text(encoding="utf-8"))
APPS = json.loads(APPS_PATH.read_text(encoding="utf-8"))["apps"]
I18N = json.loads(I18N_PATH.read_text(encoding="utf-8"))

GAME_SLUGS = sorted(slug for slug in APPS if slug not in ("codes", "calendar", "my", "feed"))
LANGS = I18N["languages"]
RANK_ORDER = LFG_SCHEMA["x-nexa"]["rank_order"]
RANK_INDEX = {name: i for i, name in enumerate(RANK_ORDER)}

LIVE_NUMERIC_FIELDS = (
    "report_date", "window_start_kst", "window_end_kst",
    "first_search_browsers", "new_first_seen_browsers",
    "zero_result_events", "researched_events", "researched_rate_14d_pct",
    "excluded_incomplete_events", "incomplete_browsers",
    "unknown_results_events", "test_events_excluded", "pii_masked_events",
)


# --------------------------------------------------------------------------- #
# 최소 JSON Schema (draft 2020-12 부분집합) 검증기 — 테스트 전용
# 지원: $ref(로컬 #/…) · type · enum · const · pattern · min/maxLength · minimum/maximum ·
#       min/maxItems · uniqueItems · items · properties · required · additionalProperties ·
#       allOf · anyOf · oneOf · not · if/then/else
# --------------------------------------------------------------------------- #
def _type_ok(instance, t: str) -> bool:
    if t == "object":
        return isinstance(instance, dict)
    if t == "array":
        return isinstance(instance, list)
    if t == "string":
        return isinstance(instance, str)
    if t == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if t == "number":
        return isinstance(instance, (int, float)) and not isinstance(instance, bool)
    if t == "boolean":
        return isinstance(instance, bool)
    if t == "null":
        return instance is None
    raise ValueError(f"unsupported schema type: {t!r}")


def _resolve_ref(ref: str, root) -> dict:
    assert ref.startswith("#/"), f"로컬 $ref 만 지원: {ref!r}"
    node = root
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        node = node[part]
    return node


def validate(instance, schema, root=None, path: str = "$") -> list[str]:
    """JSON Schema 부분집합 검증 — 오류 메시지 목록(빈 목록이면 유효)."""
    if root is None:
        root = schema
    if schema is True or schema == {}:
        return []
    if schema is False:
        return [f"{path}: schema is false"]
    errors: list[str] = []
    if "$ref" in schema:
        errors += validate(instance, _resolve_ref(schema["$ref"], root), root, path)
        # draft 2020-12: $ref 와 형제 키워드를 함께 적용한다
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(instance, t) for t in types):
            errors.append(f"{path}: type {type(instance).__name__} not in {types}")
            return errors
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} not in enum")
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: {instance!r} != const {schema['const']!r}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: longer than maxLength {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append(f"{path}: {instance!r} does not match pattern")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: fewer than minItems {schema['minItems']}")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: more than maxItems {schema['maxItems']}")
        if schema.get("uniqueItems"):
            seen = [json.dumps(x, sort_keys=True, ensure_ascii=False) for x in instance]
            if len(seen) != len(set(seen)):
                errors.append(f"{path}: items not unique")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors += validate(item, schema["items"], root, f"{path}[{i}]")
    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: missing required {req!r}")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                errors += validate(value, props[key], root, f"{path}.{key}")
            else:
                ap = schema.get("additionalProperties", True)
                if ap is False:
                    errors.append(f"{path}: additional property {key!r} not allowed")
                elif isinstance(ap, dict):
                    errors += validate(value, ap, root, f"{path}.{key}")
    for sub in schema.get("allOf", []):
        errors += validate(instance, sub, root, path)
    if "anyOf" in schema:
        if not any(not validate(instance, sub, root, path) for sub in schema["anyOf"]):
            errors.append(f"{path}: anyOf failed")
    if "oneOf" in schema:
        matched = sum(1 for sub in schema["oneOf"] if not validate(instance, sub, root, path))
        if matched != 1:
            errors.append(f"{path}: oneOf matched {matched} schemas")
    if "not" in schema:
        if not validate(instance, schema["not"], root, path):
            errors.append(f"{path}: matched forbidden 'not' schema")
    if "if" in schema:
        if not validate(instance, schema["if"], root, path):
            if "then" in schema:
                errors += validate(instance, schema["then"], root, path)
        elif "else" in schema:
            errors += validate(instance, schema["else"], root, path)
    return errors


def lfg_errors(party: dict) -> list[str]:
    return validate(party, LFG_SCHEMA)


def profile_errors(profile: dict) -> list[str]:
    return validate(profile, PROFILE_SCHEMA)


# --------------------------------------------------------------------------- #
# 스키마로 표현할 수 없는 교차 필드·시간 규칙 (x-nexa.semantic_rules 와 같은 규칙)
# --------------------------------------------------------------------------- #
def parse_dt(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def lfg_semantics(party: dict) -> list[str]:
    errs: list[str] = []
    if party["slots_open"] > party["party_size"]:
        errs.append("slots_open > party_size")
    if party["status"] == "open" and party["slots_open"] < 1:
        errs.append("open without free slot")
    if party["status"] == "full" and party["slots_open"] != 0:
        errs.append("full with free slot")
    created = parse_dt(party["created_at"])
    expires = parse_dt(party["expires_at"])
    if not created < expires:
        errs.append("expires_at must be after created_at")
    if expires - created > timedelta(hours=24):
        errs.append("ttl over 24h")
    if "rank_min" in party and "rank_max" in party:
        lo, hi = party["rank_min"], party["rank_max"]
        if lo != "any" and hi != "any" and RANK_INDEX[lo] > RANK_INDEX[hi]:
            errs.append("rank_min > rank_max")
    if party.get("report_count", 0) >= 3 and party["moderation_status"] == "clean":
        errs.append("3+ reports must not stay clean")
    return errs


def effective_status(party: dict, now: datetime) -> str:
    if parse_dt(party["expires_at"]) <= now:
        return "expired"
    return party["status"]


def is_publicly_visible(party: dict, now: datetime) -> bool:
    return (
        party["moderation_status"] == "clean"
        and party["status"] in ("open", "full")
        and parse_dt(party["expires_at"]) > now
    )


def profile_semantics(profile: dict) -> list[str]:
    errs: list[str] = []
    if profile["deletion_requested_at"] is not None and profile["visibility"] != "private":
        errs.append("deletion_requested_at requires private visibility")
    platforms = [a["platform"] for a in profile["linked_accounts"]]
    if len(platforms) != len(set(platforms)):
        errs.append("duplicate platform in linked_accounts")
    return errs


def base_lfg() -> dict:
    return copy.deepcopy(LFG_SAMPLE["samples"][0])


def base_profile() -> dict:
    return copy.deepcopy(PROFILE_SAMPLE["samples"][0])


# =========================================================================== #
# 1. 1차 검증 KPI 게이트 현재 상태
# =========================================================================== #
def test_report_header_and_internal_only():
    assert REPORT["schema"] == "nexa-kpi-gate-status"
    assert REPORT["schema_version"] == "1.0.0"
    assert REPORT["round"] == "130-A"
    assert REPORT["base_commit"] == BASE_COMMIT
    assert REPORT["site_visible"] is False
    assert REPORT["internal_only"] is True
    assert REPORT["fake_pass_forbidden"] is True
    assert REPORT["as_of_kst_date"] == "2026-12-26"
    datetime.fromisoformat(REPORT["generated_at"])
    assert "PENDING" in REPORT["title"]


def test_source_assets_reuse_125a_without_duplicate_implementation():
    src = REPORT["source_assets"]
    assert src["reused"] is True
    assert src["duplicate_implementation"] is False
    for key in ("template", "helper", "tests", "doc"):
        assert (ROOT / src[key]).is_file(), f"125-A 자산 경로 없음: {src[key]}"
    assert src["template_kpi_round"] == "125-A"
    assert src["template_status"] == TEMPLATE["status"] == "template_pending_live_data"
    assert src["template_base_commit"] == TEMPLATE["base_commit"]


def test_125a_template_still_pending_with_all_live_nulls():
    live = TEMPLATE["live_report"]
    for field in LIVE_NUMERIC_FIELDS:
        assert live[field] is None, f"live_report.{field} 는 실측 전이라 null 이어야 합니다"
    assert live["decision_first_search_browsers"] == "PENDING"
    assert live["decision_research_rate_14d_pct"] == "PENDING"
    assert live["decision_overall"] == "PENDING"
    assert TEMPLATE["data_status"]["live_data_available"] is False


def test_report_live_data_uncollected_and_pending():
    live = REPORT["live_data"]
    assert live["available"] is False
    assert live["measured"] is False
    assert live["status"] == "uncollected"
    assert live["template_live_status"] == "PENDING"
    assert live["template_live_nulls_confirmed"] is True
    assert len(live["blockers"]) >= 3
    assert any("analytics.enabled=false" in b for b in live["blockers"])
    assert any("D-14" in b for b in live["blockers"])


def test_report_gate_criteria_are_null_pending_no_fake_pass():
    gate = REPORT["gate"]
    assert gate["overall_decision"] == "PENDING"
    criteria = gate["criteria"]
    assert [c["id"] for c in criteria] == ["first_search_browsers", "research_rate_14d_pct"]
    for c in criteria:
        assert c["value"] is None, "실측 투입 전에는 value 를 숫자로 채우지 않는다(가짜 달성 수치 금지)"
        assert c["decision"] == "PENDING"
        assert c["decision"] not in ("PASS", "FAIL")
    assert gate["overall_decision"] not in ("PASS", "FAIL")
    # 미측정을 FAIL 로도 보지 않는다
    assert K.evaluate(None, None)["decision"] == gate["overall_decision"]
    # 템플릿 live_report 값으로 다시 계산해도 PENDING 이어야 한다
    assert K.evaluate(TEMPLATE["live_report"]["first_search_browsers"],
                      TEMPLATE["live_report"]["researched_rate_14d_pct"])["decision"] == "PENDING"


def test_report_targets_match_125a_template():
    tpl_kpis = {k["id"]: k for k in TEMPLATE["kpis"]}
    crit = {c["id"]: c for c in REPORT["gate"]["criteria"]}
    for kid in ("first_search_browsers", "research_rate_14d_pct"):
        assert crit[kid]["target"] == tpl_kpis[kid]["target"]
        assert crit[kid]["operator"] == tpl_kpis[kid]["operator"] == ">="
        assert crit[kid]["unit"] == tpl_kpis[kid]["unit"]
    assert crit["first_search_browsers"]["target"] == 200
    assert crit["research_rate_14d_pct"]["target"] == 15.0


@pytest.mark.parametrize("value,expected", [(199, "FAIL"), (200, "PASS"), (201, "PASS"), (None, "PENDING")])
def test_first_search_browsers_boundary_matches_125a_helper(value, expected):
    assert K.evaluate_kpi("first_search_browsers", value) == expected


@pytest.mark.parametrize("value,expected", [
    (14.99, "FAIL"), (15.0, "PASS"), (15.01, "PASS"), (None, "PENDING"),
])
def test_research_rate_boundary_matches_125a_helper(value, expected):
    assert K.evaluate_kpi("research_rate_14d_pct", value) == expected


def test_report_boundary_checks_match_125a_helper():
    crit = {c["id"]: c for c in REPORT["gate"]["criteria"]}
    expected_values = {
        "first_search_browsers": [199, 200, 201, None],
        "research_rate_14d_pct": [14.99, 15.0, 15.01, None],
    }
    for kid, exp_values in expected_values.items():
        checks = crit[kid]["boundary_checks"]
        assert [c["value"] for c in checks] == exp_values
        for item in checks:
            assert K.evaluate_kpi(kid, item["value"]) == item["decision"], (kid, item)
    assert K.evaluate(200, 15.0)["decision"] == "PASS"
    assert K.evaluate(199, 15.0)["decision"] == "FAIL"
    assert K.evaluate(200, 14.99)["decision"] == "FAIL"
    assert K.evaluate(200, None)["decision"] == "PENDING"
    assert K.evaluate(None, 15.0)["decision"] == "PENDING"


def test_synthetic_reference_is_labelled_not_live():
    syn = REPORT["synthetic_reference"]
    assert syn["is_synthetic"] is True
    assert "합성" in syn["label"] and "실측 아님" in syn["label"]
    assert "옮기지 않는다" in syn["note"]
    exp = TEMPLATE["synthetic_sample"]["expected"]
    assert syn["first_search_browsers"] == exp["first_search_browsers"] == 9
    assert syn["researched_rate_14d_pct"] == exp["researched_rate_14d_pct"] == 42.86
    assert syn["decisions"] == exp["decisions"]
    recomputed = K.run_synthetic_sample(TEMPLATE)
    assert recomputed["first_search_browsers"] == syn["first_search_browsers"]
    assert recomputed["researched_rate_14d_pct"] == syn["researched_rate_14d_pct"]
    assert recomputed["decision"] == syn["decisions"]["overall"]
    # 합성 수치가 실측 게이트 value 로 새지 않았다
    for c in REPORT["gate"]["criteria"]:
        assert c["value"] is None
        assert c["value"] not in (9, 42.86)


def test_live_input_checklist_is_ordered_and_incomplete():
    checklist = REPORT["live_input_checklist"]
    assert [s["step"] for s in checklist] == list(range(1, len(checklist) + 1))
    ids = [s["id"] for s in checklist]
    assert len(ids) == len(set(ids)) >= 5
    assert all(s["done"] is False for s in checklist), "실측 미수집 상태에서는 어떤 단계도 완료로 표시하지 않는다"
    joined = " ".join(s["action"] + " " + s["evidence"] for s in checklist)
    for token in ("report_date", "first_search_browsers", "researched_rate_14d_pct", "evaluate"):
        assert token in joined
    assert "live_measured" in joined


def test_open_pr_conflict_check_recorded():
    chk = REPORT["open_pr_conflict_check"]
    assert chk["base_commit"] == BASE_COMMIT
    prs = chk["prs"]
    assert [p["number"] for p in prs] == OPEN_PR_NUMBERS
    assert all(p["merge_tree_clean"] is True for p in prs)
    assert all(p["merge_base_equals_source"] is True for p in prs)
    assert all(p["merge_state"] == "CLEAN" and p["mergeable"] == "MERGEABLE" for p in prs)
    assert all("Build and test SUCCESS" in p["ci"] and "screenshots SUCCESS" in p["ci"] for p in prs)
    assert sum(p["file_count"] for p in prs) == chk["total_distinct_files"] == 25
    assert chk["shared_files_between_prs"] == []
    assert chk["pairwise_intersections_checked"] == 10
    assert chk["pairwise_intersections_nonempty"] == 0
    assert sorted(chk["recommended_sequence"]) == OPEN_PR_NUMBERS
    assert chk["cumulative_merge_clean"] is True
    assert chk["merged_or_deployed"] is False
    assert "merge-tree" in chk["method"]


# =========================================================================== #
# 2. LFG 파티 매칭 스키마
# =========================================================================== #
def test_lfg_schema_header_draft_2020_12_not_wired():
    assert LFG_SCHEMA["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert LFG_SCHEMA["$id"] == "https://goldmir-95.github.io/data/schemas/lfg-party.schema.json"
    x = LFG_SCHEMA["x-nexa"]
    assert x["version"] == "130-A"
    assert x["status"] == "draft-proposal"
    assert x["wired_into_build"] is False
    assert x["synthetic_sample"] is True
    assert (ROOT / x["sample"]).is_file()
    assert LFG_SCHEMA["type"] == "object"
    assert LFG_SCHEMA["additionalProperties"] is False


def test_lfg_schema_required_fields_and_enums():
    req = set(LFG_SCHEMA["required"])
    for field in ("game_slug", "mode", "region", "party_size", "slots_open", "lang",
                  "voice_chat", "expires_at", "status", "moderation_status", "host_handle"):
        assert field in req, f"LFG 필수 필드 누락: {field}"
    props = LFG_SCHEMA["properties"]
    assert "rank_min" in props and "rank_max" in props
    assert "rank_min" not in req and "rank_max" not in req  # 티어 조건은 선택
    assert props["status"]["enum"] == ["open", "full", "closed", "expired"]
    assert props["moderation_status"]["enum"] == ["pending", "clean", "flagged", "hidden", "removed"]
    assert props["lang"]["enum"] == LANGS == ["ko", "en", "zh-Hant"]
    assert sorted(props["game_slug"]["enum"]) == GAME_SLUGS
    assert props["voice_chat"]["type"] == "boolean"
    assert props["party_size"]["minimum"] == 2 and props["slots_open"]["minimum"] == 0
    assert props["rank_min"]["enum"] == RANK_ORDER + ["any"]
    assert LFG_SCHEMA["x-nexa"]["ttl_hours_max"] == 24


def test_lfg_schema_forbids_pii_fields_by_design():
    props = set(LFG_SCHEMA["properties"])
    forbidden = LFG_SCHEMA["x-nexa"]["pii_policy"]["forbidden_fields"]
    for name in ("real_name", "phone", "email", "address", "resident_number",
                 "kakao_id", "password", "token"):
        assert name in forbidden
        assert name not in props, f"LFG 스키마에 PII 필드가 있으면 안 됩니다: {name}"
    assert "anonymous" in LFG_SCHEMA["x-nexa"]["pii_policy"]["anonymous_handle_only"].lower() \
        or "익명 핸들" in LFG_SCHEMA["x-nexa"]["pii_policy"]["anonymous_handle_only"]
    assert set(LFG_SCHEMA["x-nexa"]["pii_policy"]["text_filtered_fields"]) == {"mode", "description"}
    assert LFG_SCHEMA["properties"]["host_handle"]["pattern"] == r"^[a-z0-9_]{3,24}$"


def test_lfg_moderation_policy_fields():
    mod = LFG_SCHEMA["x-nexa"]["moderation"]
    assert mod["moderation_status_enum"] == LFG_SCHEMA["properties"]["moderation_status"]["enum"]
    assert set(mod["states"]) == set(mod["moderation_status_enum"])
    assert "clean" in mod["public_visibility_rule"] and "expires_at > now" in mod["public_visibility_rule"]
    assert "3건" in mod["report_threshold"]
    assert "pii" in mod["report_reasons"] and "abuse" in mod["report_reasons"]
    assert "차단" in mod["block_rule"] and "글에 저장하지 않는다" in mod["block_rule"]


def test_lfg_samples_are_synthetic_and_valid():
    assert LFG_SAMPLE["synthetic"] is True
    assert LFG_SAMPLE["status"] == "draft"
    assert LFG_SAMPLE["schema_ref"] == "data/schemas/lfg-party.schema.json"
    assert "합성" in LFG_SAMPLE["note"] and "실존 유저" in LFG_SAMPLE["note"]
    samples = LFG_SAMPLE["samples"]
    assert 1 <= len(samples) <= 2
    for party in samples:
        assert party["synthetic"] is True
        assert lfg_errors(party) == [], lfg_errors(party)
        assert lfg_semantics(party) == [], lfg_semantics(party)
        assert party["game_slug"] in GAME_SLUGS
        assert party["lang"] in LANGS
    # 샘플 작성자 핸들은 프로필 합성 샘플의 handle 과 이어진다
    handles = {p["handle"] for p in PROFILE_SAMPLE["samples"]}
    assert {p["host_handle"] for p in samples} <= handles
    # 상태·슬롯 커버리지: open(자리 있음) · full(자리 0)
    statuses = {p["status"] for p in samples}
    assert {"open", "full"} <= statuses


@pytest.mark.parametrize("field", [
    "post_id", "game_slug", "mode", "region", "party_size", "slots_open",
    "lang", "voice_chat", "created_at", "expires_at", "status",
    "moderation_status", "host_handle",
])
def test_lfg_missing_required_field_rejected(field):
    party = base_lfg()
    del party[field]
    errs = lfg_errors(party)
    assert errs, f"필수 필드 {field} 누락이 통과됐습니다"
    assert any(field in e for e in errs)


def test_lfg_expires_at_required_and_iso_with_offset():
    party = base_lfg()
    del party["expires_at"]
    assert any("expires_at" in e for e in lfg_errors(party))
    for bad in ("2026-12-27T05:30:00", "2026-12-27 05:30:00+09:00", "tomorrow", "2026-12-27"):
        p = base_lfg()
        p["expires_at"] = bad
        assert lfg_errors(p), f"잘못된 expires_at 이 통과됨: {bad!r}"
    for good in ("2026-12-27T05:30:00+09:00", "2026-12-26T20:30:00Z"):
        p = base_lfg()
        p["expires_at"] = good
        assert lfg_errors(p) == []


def test_lfg_slots_open_must_not_exceed_party_size():
    party = base_lfg()
    party["party_size"] = 2
    party["slots_open"] = 2
    party["status"] = "open"
    assert lfg_errors(party) == []
    assert lfg_semantics(party) == [], "slots_open == party_size 는 허용"
    party["slots_open"] = 3
    assert lfg_semantics(party) == ["slots_open > party_size"]
    party["slots_open"] = -1
    assert lfg_errors(party)  # minimum 0


def test_lfg_status_slots_open_rule_enforced_by_schema():
    open_zero = base_lfg()
    open_zero["status"] = "open"
    open_zero["slots_open"] = 0
    assert lfg_errors(open_zero), "open 인데 빈 자리 0 은 거부돼야 합니다"
    full_one = base_lfg()
    full_one["status"] = "full"
    full_one["slots_open"] = 1
    assert lfg_errors(full_one), "full 인데 빈 자리가 있으면 거부돼야 합니다"
    for status, slots in (("full", 0), ("closed", 0), ("expired", 1)):
        p = base_lfg()
        p["status"] = status
        p["slots_open"] = slots
        assert lfg_errors(p) == [], (status, slots, lfg_errors(p))


@pytest.mark.parametrize("key", [
    "email", "phone", "real_name", "address", "password", "token",
    "kakao_id", "discord", "resident_number", "birthday",
])
def test_lfg_rejects_pii_and_credential_fields(key):
    party = base_lfg()
    party[key] = "test-value"
    errs = lfg_errors(party)
    assert errs, f"PII/자격증명 필드 {key} 가 통과됐습니다"
    assert any(key in e and "additional property" in e for e in errs)


@pytest.mark.parametrize("bad_text", [
    "연락은 abc@example.com 으로 주세요",
    "010-1234-5678 로 문자 주세요",
    "02-123-4567",
    "https://discord.gg/abc123",
    "open.kakao.com/o/abc",
    "주민번호 900101-1234567",
])
def test_lfg_rejects_contact_text_in_description(bad_text):
    party = base_lfg()
    party["description"] = bad_text
    errs = lfg_errors(party)
    assert errs, f"연락처 텍스트가 통과됐습니다: {bad_text!r}"
    assert any("not" in e or "forbidden" in e for e in errs)


def test_lfg_rejects_contact_text_in_mode_and_too_long_description():
    party = base_lfg()
    party["mode"] = "010-1234-5678"
    assert lfg_errors(party)
    long_party = base_lfg()
    long_party["description"] = "가" * 201
    assert any("maxLength" in e for e in lfg_errors(long_party))
    ok_party = base_lfg()
    ok_party["description"] = "저녁 9시부터 듀오 랭크 같이 하실 분 구해요. 음성 채팅은 선택입니다."
    assert lfg_errors(ok_party) == []


def test_lfg_ttl_and_expiry_semantics():
    exact = base_lfg()
    exact["created_at"] = "2026-12-26T05:30:00+09:00"
    exact["expires_at"] = "2026-12-27T05:30:00+09:00"   # 정확히 24시간 — 허용 상한
    assert lfg_semantics(exact) == []
    over = base_lfg()
    over["expires_at"] = "2026-12-27T05:30:01+09:00"
    assert "ttl over 24h" in lfg_semantics(over)
    reversed_ = base_lfg()
    reversed_["expires_at"] = reversed_["created_at"]
    assert "expires_at must be after created_at" in lfg_semantics(reversed_)

    party = base_lfg()
    now_in = parse_dt("2026-12-26T12:00:00+09:00")
    now_after = parse_dt("2026-12-27T05:30:00+09:00")   # 만료 시각 정각 = 만료
    assert effective_status(party, now_in) == "open"
    assert effective_status(party, now_after) == "expired"
    assert is_publicly_visible(party, now_in) is True
    assert is_publicly_visible(party, now_after) is False


def test_lfg_visibility_filter_by_moderation_and_status():
    now = parse_dt("2026-12-26T12:00:00+09:00")
    party = base_lfg()
    for mod in ("pending", "flagged", "hidden", "removed"):
        p = copy.deepcopy(party)
        p["moderation_status"] = mod
        assert is_publicly_visible(p, now) is False, mod
    closed = copy.deepcopy(party)
    closed["status"] = "closed"
    assert is_publicly_visible(closed, now) is False
    full = copy.deepcopy(LFG_SAMPLE["samples"][1])
    assert is_publicly_visible(full, parse_dt("2026-12-26T10:00:00+09:00")) is True
    assert is_publicly_visible(full, parse_dt("2026-12-26T16:00:00+09:00")) is False  # 만료


def test_lfg_rank_order_and_report_count_rules():
    party = base_lfg()
    party["rank_min"], party["rank_max"] = "gold", "gold"
    assert lfg_semantics(party) == []
    party["rank_min"], party["rank_max"] = "diamond", "gold"
    assert "rank_min > rank_max" in lfg_semantics(party)
    party["rank_min"], party["rank_max"] = "any", "gold"
    assert lfg_semantics(party) == []
    bad = base_lfg()
    bad["rank_min"] = "mythic"
    assert lfg_errors(bad)

    third = base_lfg()
    third["report_count"] = 3
    assert "3+ reports must not stay clean" in lfg_semantics(third)
    third["moderation_status"] = "flagged"
    assert lfg_semantics(third) == []


def test_lfg_rejects_unknown_game_lang_and_bad_ids():
    party = base_lfg()
    party["game_slug"] = "minecraft"
    assert lfg_errors(party)
    party = base_lfg()
    party["lang"] = "fr"
    assert lfg_errors(party)
    party = base_lfg()
    party["post_id"] = "ABC-123"
    assert lfg_errors(party)
    party = base_lfg()
    party["host_handle"] = "real name"
    assert lfg_errors(party)
    party = base_lfg()
    party["voice_chat"] = "yes"
    assert lfg_errors(party)


# =========================================================================== #
# 3. 크로스 플랫폼 프로필 스키마
# =========================================================================== #
def test_profile_schema_header_draft_2020_12_not_wired():
    assert PROFILE_SCHEMA["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert PROFILE_SCHEMA["$id"] == "https://goldmir-95.github.io/data/schemas/cross-platform-profile.schema.json"
    x = PROFILE_SCHEMA["x-nexa"]
    assert x["version"] == "130-A"
    assert x["status"] == "draft-proposal"
    assert x["wired_into_build"] is False
    assert x["synthetic_sample"] is True
    assert (ROOT / x["sample"]).is_file()
    assert PROFILE_SCHEMA["type"] == "object"
    assert PROFILE_SCHEMA["additionalProperties"] is False


def test_profile_schema_required_fields_and_visibility_enum():
    req = set(PROFILE_SCHEMA["required"])
    for field in ("handle", "display_name", "preferred_langs", "timezone", "favorite_games",
                  "linked_accounts", "visibility", "consent_version", "deletion_requested_at"):
        assert field in req, f"프로필 필수 필드 누락: {field}"
    props = PROFILE_SCHEMA["properties"]
    assert props["visibility"]["enum"] == ["private", "friends", "public"]
    assert set(PROFILE_SCHEMA["x-nexa"]["visibility"]["rules"]) == {"private", "friends", "public"}
    assert props["preferred_langs"]["items"]["enum"] == LANGS
    assert props["preferred_langs"]["uniqueItems"] is True
    assert sorted(props["favorite_games"]["items"]["enum"]) == GAME_SLUGS
    assert props["handle"]["pattern"] == r"^[a-z0-9_]{3,24}$"
    assert props["timezone"]["pattern"]
    assert props["consent_version"]["pattern"] == r"^\d{4}-\d{2}-\d{2}$"


def test_profile_linked_accounts_structure():
    la = PROFILE_SCHEMA["$defs"]["linked_account"]
    assert la["additionalProperties"] is False
    assert set(la["required"]) == {"platform", "game_nick", "region", "verification_status"}
    assert set(la["properties"]) >= {"platform", "game_nick", "region", "verification_status",
                                     "verified_at", "linked_at", "visible_on_profile"}
    enum = PROFILE_SCHEMA["x-nexa"]["linked_accounts"]
    assert la["properties"]["platform"]["enum"] == enum["platforms"]
    assert la["properties"]["verification_status"]["enum"] == enum["verification_status_enum"]
    assert "verified" in enum["verification_status_enum"] and "unverified" in enum["verification_status_enum"]
    assert "oauth" in enum["oauth_flow_note"].lower() or "OAuth" in enum["oauth_flow_note"]
    assert "토큰" in enum["rule"] or "토큰" in PROFILE_SCHEMA["x-nexa"]["credential_rule"]

    # verified 이면 verified_at 필수 (스키마 if/then)
    verified = base_profile()["linked_accounts"][0]
    assert verified["verification_status"] == "verified" and "verified_at" in verified
    missing = copy.deepcopy(verified)
    del missing["verified_at"]
    p = base_profile()
    p["linked_accounts"] = [missing]
    assert any("verified_at" in e for e in profile_errors(p))
    # unverified 는 verified_at 없이 허용
    unverified = base_profile()["linked_accounts"][1]
    assert unverified["verification_status"] == "unverified" and "verified_at" not in unverified
    p2 = base_profile()
    p2["linked_accounts"] = [unverified]
    assert profile_errors(p2) == []


def test_profile_samples_are_synthetic_and_valid():
    assert PROFILE_SAMPLE["synthetic"] is True
    assert PROFILE_SAMPLE["status"] == "draft"
    assert PROFILE_SAMPLE["schema_ref"] == "data/schemas/cross-platform-profile.schema.json"
    assert "합성" in PROFILE_SAMPLE["note"] and "실존 유저" in PROFILE_SAMPLE["note"]
    samples = PROFILE_SAMPLE["samples"]
    assert 1 <= len(samples) <= 2
    handles = set()
    for profile in samples:
        assert profile["synthetic"] is True
        assert profile_errors(profile) == [], profile_errors(profile)
        assert profile_semantics(profile) == [], profile_semantics(profile)
        assert profile["visibility"] in ("private", "friends", "public")
        assert all(lang in LANGS for lang in profile["preferred_langs"])
        assert all(g in GAME_SLUGS for g in profile["favorite_games"])
        handles.add(profile["handle"])
    assert len(handles) == len(samples)
    # 공개(public · deletion 없음) 와 비공개(private · 삭제 요청) 샘플이 둘 다 있다
    assert any(p["visibility"] == "public" and p["deletion_requested_at"] is None for p in samples)
    assert any(p["deletion_requested_at"] is not None for p in samples)


def _walk_strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for x in node:
            yield from _walk_strings(x)
    elif isinstance(node, dict):
        for x in node.values():
            yield from _walk_strings(x)


def test_samples_contain_no_real_contact_details():
    for wrapper in (LFG_SAMPLE, PROFILE_SAMPLE):
        for text in _walk_strings(wrapper["samples"]):
            assert "@" not in text, f"샘플에 이메일 형태 문자열: {text!r}"
            assert not re.search(r"\d{2,3}-\d{3,4}-\d{4}", text), f"샘플에 전화번호 형태: {text!r}"
            assert "discord.gg" not in text and "kakao.com" not in text


@pytest.mark.parametrize("key", [
    "password", "password_hash", "token", "access_token", "refresh_token",
    "email", "phone", "phone_number", "real_name", "address", "birthday",
    "resident_number", "ip", "api_key", "cookie",
])
def test_profile_rejects_sensitive_top_level_keys(key):
    profile = base_profile()
    profile[key] = "secret-value"
    errs = profile_errors(profile)
    assert errs, f"민감 키 {key} 가 통과됐습니다"
    assert any(key in e and "additional property" in e for e in errs)
    assert key in PROFILE_SCHEMA["x-nexa"]["pii_policy"]["forbidden_fields"]


@pytest.mark.parametrize("key", ["password", "token", "email", "phone", "access_token", "real_name"])
def test_profile_rejects_sensitive_keys_inside_linked_accounts(key):
    profile = base_profile()
    profile["linked_accounts"][0][key] = "secret-value"
    errs = profile_errors(profile)
    assert errs, f"linked_accounts 내부 민감 키 {key} 가 통과됐습니다"
    assert any("additional property" in e for e in errs)


def test_profile_sensitive_keys_absent_from_schema_properties():
    props = set(PROFILE_SCHEMA["properties"])
    la_props = set(PROFILE_SCHEMA["$defs"]["linked_account"]["properties"])
    forbidden = set(PROFILE_SCHEMA["x-nexa"]["pii_policy"]["forbidden_fields"])
    assert {"password", "email", "token", "phone", "access_token", "real_name"} <= forbidden
    assert props.isdisjoint(forbidden)
    assert la_props.isdisjoint(forbidden)
    assert la_props == {"platform", "game_nick", "region", "verification_status",
                        "verified_at", "linked_at", "visible_on_profile"}


@pytest.mark.parametrize("bad", ["abc@example.com", "010-1234-5678", "https://discord.gg/x", "900101-1234567"])
def test_profile_rejects_contact_text_in_display_name_and_game_nick(bad):
    profile = base_profile()
    profile["display_name"] = bad
    assert profile_errors(profile), f"display_name 연락처 텍스트가 통과됨: {bad!r}"
    profile2 = base_profile()
    profile2["linked_accounts"][0]["game_nick"] = bad
    assert profile_errors(profile2), f"game_nick 연락처 텍스트가 통과됨: {bad!r}"


def test_profile_visibility_enum_and_deletion_consent_rules():
    for vis in ("private", "friends", "public"):
        p = base_profile()
        p["visibility"] = vis
        assert profile_errors(p) == []
    for bad in ("friends_only", "everyone", "unlisted", ""):
        p = base_profile()
        p["visibility"] = bad
        assert profile_errors(p), f"허용되지 않은 visibility 가 통과됨: {bad!r}"

    # 삭제 요청 시각: null 또는 오프셋 포함 ISO 8601
    p = base_profile()
    p["deletion_requested_at"] = None
    assert profile_errors(p) == []
    p["deletion_requested_at"] = "2026-12-26T04:00:00+09:00"
    assert profile_errors(p) == []
    p["deletion_requested_at"] = "2026-12-26"
    assert profile_errors(p)
    # 삭제 요청이 있으면 비공개여야 한다(교차 규칙)
    p = base_profile()
    p["deletion_requested_at"] = "2026-12-26T04:00:00+09:00"
    assert "deletion_requested_at requires private visibility" in profile_semantics(p)
    p["visibility"] = "private"
    assert profile_semantics(p) == []

    p = base_profile()
    p["consent_version"] = "v1"
    assert profile_errors(p)
    p["consent_version"] = "2026-12-26"
    assert profile_errors(p) == []


def test_profile_langs_games_timezone_and_duplicates():
    p = base_profile()
    p["preferred_langs"] = ["ko", "ko"]
    assert profile_errors(p)          # uniqueItems
    p["preferred_langs"] = []
    assert profile_errors(p)          # minItems 1
    p["preferred_langs"] = ["fr"]
    assert profile_errors(p)
    p = base_profile()
    p["favorite_games"] = ["minecraft"]
    assert profile_errors(p)
    p["favorite_games"] = []
    assert profile_errors(p) == []
    p = base_profile()
    for tz in ("Asia/Seoul", "America/Los_Angeles", "UTC"):
        p["timezone"] = tz
        assert profile_errors(p) == [], tz
    for tz in ("Seoul", "KST", ""):
        p["timezone"] = tz
        assert profile_errors(p), tz
    # 같은 platform 중복은 교차 규칙 위반
    p = base_profile()
    p["linked_accounts"] = [copy.deepcopy(p["linked_accounts"][0]) for _ in range(2)]
    assert "duplicate platform in linked_accounts" in profile_semantics(p)


@pytest.mark.parametrize("field", [
    "handle", "display_name", "preferred_langs", "timezone", "favorite_games",
    "linked_accounts", "visibility", "consent_version", "deletion_requested_at",
])
def test_profile_missing_required_field_rejected(field):
    profile = base_profile()
    del profile[field]
    assert any(field in e for e in profile_errors(profile))


def test_profile_handle_and_linked_account_required():
    p = base_profile()
    p["handle"] = "AB"
    assert profile_errors(p)
    p["handle"] = "Real Name"
    assert profile_errors(p)
    la = copy.deepcopy(p["linked_accounts"][0])
    del la["region"]
    p2 = base_profile()
    p2["linked_accounts"] = [la]
    assert any("region" in e for e in profile_errors(p2))
    bad_platform = copy.deepcopy(base_profile()["linked_accounts"][0])
    bad_platform["platform"] = "myspace"
    p3 = base_profile()
    p3["linked_accounts"] = [bad_platform]
    assert profile_errors(p3)


# =========================================================================== #
# 4. 문서 · 스냅샷 보호 · 빌드 미연결
# =========================================================================== #
def test_doc_covers_kpi_schema_and_merge_sequence():
    assert DOC_PATH.is_file(), "docs/130a-kpi-gate-and-lfg-profile-schema.md 없음"
    doc = DOC_PATH.read_text(encoding="utf-8")
    for token in (
        "130-A", BASE_COMMIT, "PENDING", "template_pending_live_data",
        "200", "15.0", "15%", "199", "14.99", "실측", "합성",
        "data/templates/125a-kpi-report-template.json", "scripts/kpi_report_125a.py",
        "reports/130a-kpi-gate-status.json",
        "2020-12", "wired_into_build", "expires_at", "slots_open", "party_size",
        "moderation_status", "rank_min", "rank_max", "voice_chat",
        "visibility", "linked_accounts", "verification_status",
        "consent_version", "deletion_requested_at", "synthetic",
        "data/schemas/lfg-party.schema.json", "data/schemas/cross-platform-profile.schema.json",
        "tests/130a/test_130a_kpi_and_lfg_profile.py",
        "PR #231", "PR #232", "PR #233", "PR #234", "PR #235",
        "Draft", "병합·운영 배포", "가짜",
    ):
        assert token in doc, f"문서에 필수 기록 누락: {token!r}"


def test_new_data_files_do_not_add_supabase_postgres_tokens():
    # 113-A supa_refs 스냅샷 보호: scripts/·site/·data/ 안에서 supabase|postgres 단어는 search_pii_guard.py 1건뿐
    pat = re.compile(r"\bsupabase\b|\bpostgres(?:ql)?\b", re.I)
    for path in (LFG_SCHEMA_PATH, LFG_SAMPLE_PATH, PROFILE_SCHEMA_PATH, PROFILE_SAMPLE_PATH):
        assert not pat.search(path.read_text(encoding="utf-8")), f"{path.name} 에 supabase/postgres 단어 금지"
    guard = re.compile(r"sheets\.googleapis", re.I)
    for path in (LFG_SCHEMA_PATH, LFG_SAMPLE_PATH, PROFILE_SCHEMA_PATH, PROFILE_SAMPLE_PATH):
        assert not guard.search(path.read_text(encoding="utf-8"))


def test_schemas_not_wired_into_build():
    assert LFG_SCHEMA["x-nexa"]["wired_into_build"] is False
    assert PROFILE_SCHEMA["x-nexa"]["wired_into_build"] is False
    build_text = BUILD_PY_PATH.read_text(encoding="utf-8")
    check_text = CHECK_BUILD_PATH.read_text(encoding="utf-8")
    for token in ("lfg-party", "cross-platform-profile", "130a-kpi-gate-status"):
        assert token not in build_text, f"build.py 가 아직 {token} 를 읽으면 안 됩니다(초안)"
        assert token not in check_text, f"check_build.py 가 아직 {token} 를 읽으면 안 됩니다(초안)"


def test_report_and_schema_files_are_valid_json():
    for path in (REPORT_PATH, LFG_SCHEMA_PATH, LFG_SAMPLE_PATH, PROFILE_SCHEMA_PATH, PROFILE_SAMPLE_PATH):
        json.loads(path.read_text(encoding="utf-8"))
