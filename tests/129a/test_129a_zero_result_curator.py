#!/usr/bin/env python3
"""129-A 회귀 테스트 — 결과 0건 검색어 큐레이션 기준·엔진.

    python3 -m pytest tests/129a/ -v

검증 범위
  1) 정책 JSON — kind·draft-only 가드레일·점수 공식/가중치·등급 경계·입력 필터 계약
  2) 점수·등급 — 경계값(10.0/9.99 · 6.0/5.99) · 반올림 · researched_rate 파싱 · 결정적 정렬
  3) 4단계 트리아지 — alias_add(동의어·오타·초성) → faq_add → new_guide_draft → ignore,
     주제 수정어의 alias 차단, 수요 임계치 미달(low_demand), 가이드 제외 허브
  4) 데이터 매칭 — 실제 data/apps.json(읽기 전용) · 118-A 합성 표본 top20 → 17 already_covered + 3 new_guide_draft
  5) PII — 유입 시 마스킹·제외, 원문이 JSON/Markdown 어디에도 남지 않음
  6) 입력 정리 — is_test 제외 · 1자 검색어 분리 · 중복 통합(합·최대·가중평균) · 잘못된 행 폐기
  7) draft 강제 — status=draft · auto_publish=false · 금지 status 미출현, 가드레일 검사기가 변조를 잡음
  8) CSV 입력 · CLI(--strict) · 원본 파일 무수정(sha256 불변)
"""
from __future__ import annotations

import copy
import csv
import hashlib
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import zero_result_curator as zrc  # noqa: E402
import search_pii_guard as pii_guard  # noqa: E402

RULES_PATH = ROOT / "data" / "policies" / "129a-zero-result-curation-rules.json"
DRAFT_PATH = ROOT / "data" / "drafts" / "118a-zero-result-aliases.json"
APPS_PATH = ROOT / "data" / "apps.json"
TOOL_PAGES_PATH = ROOT / "data" / "tool-pages.json"
MISSIONS_PATH = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
DOC_PATH = ROOT / "docs" / "129a-zero-result-curation-policy.md"
SCRIPT_PATH = ROOT / "scripts" / "zero_result_curator.py"

RULES = json.loads(RULES_PATH.read_text(encoding="utf-8"))
DRAFT = json.loads(DRAFT_PATH.read_text(encoding="utf-8"))
INDEX = zrc.load_index(ROOT)
PRIOR = zrc.load_prior_draft(DRAFT_PATH)
AS_OF = "2026-12-26T05:00:00+09:00"


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


HASHES_BEFORE = {
    "apps": sha(APPS_PATH),
    "draft": sha(DRAFT_PATH),
    "tool_pages": sha(TOOL_PAGES_PATH),
    "missions": sha(MISSIONS_PATH),
}


def write_json(tmp_path: pathlib.Path, rows, name: str = "input.json") -> pathlib.Path:
    path = tmp_path / name
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return path


def run_rows(tmp_path: pathlib.Path, rows, rules=None, prior=None, fmt: str = "auto"):
    path = write_json(tmp_path, rows)
    return zrc.curate(path, rules or RULES, INDEX, PRIOR if prior is None else prior, fmt=fmt, as_of=AS_OF)


def all_items(result: dict):
    for name in zrc.CLASSIFICATIONS:
        yield from result["queues"][name]


def find_item(result: dict, term_key: str) -> dict:
    key = zrc.squish(term_key)
    for item in all_items(result):
        if item["term_key"] == key:
            return item
    raise AssertionError(f"'{term_key}' 항목이 없습니다")


# =========================================================================== #
# 1. 정책 JSON
# =========================================================================== #
def test_policy_contract_and_draft_only_guardrails():
    assert RULES["schema_version"] == "1.0.0"
    assert RULES["kind"] == "nexa-zero-result-curation-rules"
    assert RULES["policy_id"] == "129a-zero-result-curation"
    assert RULES["execution_mode"] == "draft-only"
    g = RULES["guardrails"]
    assert g["auto_publish"] is False
    assert g["draft_status_forced"] == "draft"
    assert "published" in g["forbidden_statuses"]
    assert g["publishes_to_site"] is False
    assert g["writes_to_index_files"] is False
    assert g["mutates_source_data"] is False
    assert g["forbid_raw_pii_in_output"] is True
    assert "data/apps.json" in g["read_only_sources"]
    assert "data/drafts/118a-zero-result-aliases.json" in g["read_only_sources"]
    # 합성 표본·실측 원문 미수집 한계가 정책에 명시돼 있어야 한다
    ds = RULES["data_status"]
    assert ds["live_zero_result_raw"] == "not-collected"
    assert ds["label"] == "synthetic-sample"
    assert "합성" in ds["note"] and "미수집" in ds["note"]
    assert ds["synthetic_sample_path"] == "data/drafts/118a-zero-result-aliases.json"


def test_policy_triage_priority_order_and_stages():
    triage = RULES["triage"]
    assert triage["priority_order"] == ["alias_add", "faq_add", "new_guide_draft", "ignore_or_out_of_scope"]
    stages = triage["stages"]
    assert stages["alias_add"]["priority"] == 1
    assert stages["faq_add"]["priority"] == 2
    assert stages["new_guide_draft"]["priority"] == 3
    assert stages["ignore_or_out_of_scope"]["priority"] == 4
    assert "guide" not in stages["alias_add"]["target_kinds"], "가이드 JSON 에는 aliases 필드가 없다"
    assert "tool" in stages["alias_add"]["target_kinds"]
    assert stages["faq_add"]["answer_status"] == "needs_official_source"
    assert stages["faq_add"]["answer_lines"] == []
    assert stages["new_guide_draft"]["status"] == "draft"
    assert stages["new_guide_draft"]["auto_publish"] is False
    assert set(stages["new_guide_draft"]["hold_on_prior_statuses"]) == {"reserved", "blocked"}
    assert "codes" in stages["new_guide_draft"]["guide_excluded_hubs"]
    noise = triage["noise_gate"]
    assert noise["classification"] == "ignore_or_out_of_scope"
    assert noise["reason"] == "one_off_noise"


def test_policy_scoring_formula_matches_weights_and_thresholds():
    scoring = RULES["scoring"]
    w = scoring["weights"]
    assert (w["zero_count"], w["unique_browsers"], w["researched_rate"]) == (1.0, 1.5, 10.0)
    formula = scoring["formula"]
    for fragment in ("zero_count * 1.0", "unique_browsers * 1.5", "researched_rate * 10.0"):
        assert fragment in formula
    grades = scoring["grades"]
    assert [g["grade"] for g in grades] == ["P0", "P1", "P2"]
    mins = [g["min_score"] for g in grades]
    assert mins == sorted(mins, reverse=True), "등급 임계치는 내림차순이어야 결정적이다"
    assert mins[-1] == 0.0


def test_policy_input_contract_pre_filters():
    pre = RULES["input_contract"]["pre_filters"]
    assert pre["order"] == ["invalid", "is_test", "pii", "single_char", "duplicate_merge"]
    assert pre["pii"]["detector"] == "scripts/search_pii_guard.pii_kinds"
    assert pre["pii"]["action"] == "mask_and_drop"
    assert pre["pii"]["mask_template"] == "[PII:{kind}]"
    assert pre["single_char"]["bucket"] == "excluded_single_char"
    merge = pre["duplicate_merge"]["merge"]
    assert merge["zero_count"] == "sum"
    assert merge["unique_browsers"] == "max"
    assert merge["researched_rate"] == "weighted_mean_by_zero_count"
    assert RULES["input_contract"]["normalization"]["max_term_len"] == 80


def test_policy_limits_and_weekly_routine_present():
    limits = " ".join(RULES["limits"])
    assert "라이브" in limits and "미수집" in limits and "합성 표본" in limits
    assert "자동 공개하지 않는다" in limits
    routine = RULES["weekly_routine"]
    assert len(routine) >= 5
    assert [step["step"] for step in routine] == list(range(1, len(routine) + 1))
    text = " ".join(step["action"] for step in routine)
    for word in ("alias_add", "faq_add", "new_guide_draft", "ignore_or_out_of_scope"):
        assert word in text


# =========================================================================== #
# 2. 점수·등급·정렬
# =========================================================================== #
@pytest.mark.parametrize("zc,ub,rate,expected_score,expected_grade", [
    (4, 4, 0.0, 10.0, "P0"),      # 정확히 P0 하한
    (3, 3, 0.249, 9.99, "P1"),    # P0 바로 아래
    (3, 2, 0.0, 6.0, "P1"),       # 정확히 P1 하한
    (2, 1, 0.249, 5.99, "P2"),    # P1 바로 아래
    (5, 5, 0.0, 12.5, "P0"),
    (2, 1, 0.0, 3.5, "P2"),
    (5, 4, 0.2, 13.0, "P0"),
])
def test_score_formula_and_grade_boundaries(zc, ub, rate, expected_score, expected_grade):
    rec = {"zero_count": zc, "unique_browsers": ub, "researched_rate": rate}
    score, grade = zrc.score_record(rec, RULES["scoring"])
    assert score == pytest.approx(expected_score)
    assert grade == expected_grade


@pytest.mark.parametrize("raw,expected", [
    ("12.5%", 0.125), ("0.125", 0.125), (0.125, 0.125), (25, 0.25),
    ("100%", 1.0), ("0%", 0.0), ("", None), (None, None), ("abc", None), (True, None),
])
def test_researched_rate_parsing(raw, expected):
    assert zrc.parse_rate(raw) == expected


def test_policy_change_affects_score_and_grade(tmp_path):
    rules = copy.deepcopy(RULES)
    rules["scoring"]["weights"]["zero_count"] = 2.0
    result = run_rows(tmp_path, [{"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3, "researched_rate": 0.1}],
                      rules=rules)
    item = find_item(result, "아수라장 등급표")
    # 4*2.0 + 3*1.5 + 0.1*10 = 8 + 4.5 + 1 = 13.5
    assert item["score"] == pytest.approx(13.5)
    assert item["grade"] == "P0"


def test_policy_noise_gate_change_affects_reason(tmp_path):
    rules = copy.deepcopy(RULES)
    rules["triage"]["noise_gate"]["max_zero_count"] = 0
    result = run_rows(tmp_path, [{"term": "명조 신캐", "zero_count": 1, "unique_browsers": 1}], rules=rules)
    item = find_item(result, "명조 신캐")
    # 노이즈 게이트를 끄면 hub=wuwa · 주제 수정어(신캐) · 수요 미달 → low_demand
    assert item["reason"] == "low_demand"


def test_sort_is_deterministic_by_grade_score_termkey(tmp_path):
    rows = [
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2},          # 6.0 P1
        {"term": "증바람 3택 비교긱", "zero_count": 3, "unique_browsers": 2},  # 6.0 P1
        {"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3, "researched_rate": 0.1},  # 9.5 P1
        {"term": "명조 에코", "zero_count": 2, "unique_browsers": 4},          # 8.0 P1
    ]
    first = run_rows(tmp_path, rows)
    second = run_rows(tmp_path, list(reversed(rows)))
    assert [i["term_key"] for i in all_items(first)] == [i["term_key"] for i in all_items(second)]
    grade_rank = {g: i for i, g in enumerate(RULES["scoring"]["grade_order"])}
    for name in zrc.CLASSIFICATIONS:
        keys = [(grade_rank[i["grade"]], -i["score"], i["term_key"]) for i in first["queues"][name]]
        assert keys == sorted(keys), f"{name} 정렬이 (등급, -점수, term_key) 순이 아님"
    # new_guide_draft 큐: 8.0(명조 에코) → 6.0(명조 지도) 순
    assert [i["term_key"] for i in first["queues"]["new_guide_draft"]] == ["명조에코", "명조지도"]
    # 실행 결과 자체가 입력 순서와 무관하게 같아야 한다(생성 시각 고정)
    assert json.dumps(first, ensure_ascii=False, sort_keys=True) == json.dumps(second, ensure_ascii=False, sort_keys=True)


# =========================================================================== #
# 3. 4단계 트리아지
# =========================================================================== #
def test_alias_add_synonym_variant_targets_existing_tool(tmp_path):
    result = run_rows(tmp_path, [
        {"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3, "researched_rate": 0.1},
    ])
    item = find_item(result, "아수라장 등급표")
    assert item["classification"] == "alias_add"
    assert item["reason"] == "synonym_variant"
    assert item["hub"] == "lol"
    assert item["target"]["id"] == "tool:lol#tab-solo"
    proposal = item["proposal"]
    assert proposal["file"] == "data/apps.json"
    assert proposal["pointer"] == "apps.lol.tools[href=#tab-solo].aliases"
    assert proposal["aliases_to_add"] == ["아수라장 등급표"]
    assert proposal["operation"] == "append_if_absent"
    assert proposal["requires_human_review"] is True
    assert item["status"] == "draft" and item["auto_publish"] is False
    assert item["evidence"]["matched_tokens"][0]["kind"] == "synonym"
    assert item["evidence"]["matched_tokens"][0]["via"] == "티어표"
    # 원본 data/apps.json 에는 이 검색어가 아직 없다
    assert "아수라장 등급표" not in json.loads(APPS_PATH.read_text(encoding="utf-8"))["apps"]["lol"]["tools"][2]["aliases"]


def test_alias_add_typo_variant(tmp_path):
    result = run_rows(tmp_path, [{"term": "증바람 3택 비교긱", "zero_count": 3, "unique_browsers": 2}])
    item = find_item(result, "증바람 3택 비교긱")
    assert item["classification"] == "alias_add"
    assert item["reason"] == "typo_variant"
    assert item["target"]["id"] == "tool:lol#tab-mayhem"
    typo = [t for t in item["evidence"]["matched_tokens"] if t["kind"] == "typo"]
    assert typo and typo[0]["token"] == "비교긱" and typo[0]["detail"] == "비교기"


def test_alias_add_initial_consonant(tmp_path):
    result = run_rows(tmp_path, [{"term": "ㅁㅈ ㄷㄱㅍ", "zero_count": 3, "unique_browsers": 2}])
    item = find_item(result, "ㅁㅈㄷㄱㅍ")
    assert item["classification"] == "alias_add"
    assert item["reason"] == "initial_consonant"
    assert item["target"]["id"] == "tool:wuwa#tab-roster"
    assert all(t["kind"] == "initial" for t in item["evidence"]["matched_tokens"])


def test_alias_add_blocked_by_topic_modifier(tmp_path):
    result = run_rows(tmp_path, [{"term": "증바람 신규 증강", "zero_count": 2, "unique_browsers": 2}])
    item = find_item(result, "증바람 신규 증강")
    assert item["classification"] == "new_guide_draft", "주제 수정어(신규)가 있으면 기존 별칭으로 접지 않는다"
    assert item["reason"] == "demand_threshold_met"


def test_alias_targets_only_have_alias_field(tmp_path):
    rows = [
        {"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3},
        {"term": "증바람 3택 비교긱", "zero_count": 3, "unique_browsers": 2},
        {"term": "ㅁㅈ ㄷㄱㅍ", "zero_count": 3, "unique_browsers": 2},
    ]
    result = run_rows(tmp_path, rows)
    allowed = set(RULES["triage"]["stages"]["alias_add"]["target_kinds"])
    for item in result["queues"]["alias_add"]:
        assert item["target"]["kind"] in allowed
        assert item["proposal"]["file"] in ("data/apps.json", "data/tool-pages.json",
                                            "data/game-data/silver-palace/missions.json")
        assert item["proposal"]["pointer"].endswith(".aliases")


def test_faq_add_hub_target_without_fabricated_answer(tmp_path):
    result = run_rows(tmp_path, [{"term": "명조 지도 어떻게 봐요?", "zero_count": 3, "unique_browsers": 2}])
    item = find_item(result, "명조 지도 어떻게 봐요?")
    assert item["classification"] == "faq_add"
    assert item["reason"] == "faq_intent"
    assert item["target"]["id"] == "hub:wuwa"
    proposal = item["proposal"]
    assert proposal["file"] == "data/seo-related.json"
    assert proposal["pointer"] == "faq.wuwa"
    assert proposal["draft_question"] == "명조 지도 어떻게 봐요?"
    assert proposal["answer_lines"] == [], "엔진은 3줄 답변을 지어내지 않는다"
    assert proposal["answer_status"] == "needs_official_source"
    assert item["status"] == "draft" and item["auto_publish"] is False


def test_alias_add_has_priority_over_faq_add(tmp_path):
    rules = copy.deepcopy(RULES)
    rules["matching"]["faq_intent_patterns"].append("등급표")  # faq 패턴을 일부러 겹치게
    result = run_rows(tmp_path, [{"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3}], rules=rules)
    item = find_item(result, "아수라장 등급표")
    assert item["classification"] == "alias_add", "alias_add 가 faq_add 보다 먼저다"


def test_faq_intent_without_alias_candidate(tmp_path):
    result = run_rows(tmp_path, [{"term": "포켓몬 챔피언스 티어표 보는 방법", "zero_count": 2, "unique_browsers": 2}])
    item = find_item(result, "포켓몬 챔피언스 티어표 보는 방법")
    assert item["classification"] == "faq_add"
    assert item["hub"] == "pokemon"
    assert item["target"]["id"] == "hub:pokemon"


def test_new_guide_draft_demand_and_draft_only_proposal(tmp_path):
    result = run_rows(tmp_path, [{"term": "명조 지도", "zero_count": 3, "unique_browsers": 2}])
    item = find_item(result, "명조 지도")
    assert item["classification"] == "new_guide_draft"
    assert item["hub"] == "wuwa"
    assert item["grade"] == "P1"
    proposal = item["proposal"]
    assert proposal["operation"] == "create_draft"
    assert proposal["status"] == "draft"
    assert proposal["auto_publish"] is False
    assert proposal["hold"] is False and proposal["hold_reason"] is None
    assert re.fullmatch(r"zero-draft-wuwa-[0-9a-f]{8}", proposal["slug_suggestion"])
    assert proposal["file"] == f"data/guides/{proposal['slug_suggestion']}.json"
    assert proposal["title_suggestion"]["ko"] == "명조 지도 가이드"
    assert item["status"] == "draft" and item["auto_publish"] is False
    # 실제 data/guides 에 이 초안 파일이 없어야 한다(자동 공개·자동 생성 금지)
    assert not (ROOT / proposal["file"]).exists()


def test_new_guide_researched_rate_path(tmp_path):
    # zc=2, ub=1 → 2 + 1.5 + 1.0 = 4.5 (< 5.0) 이지만 researched_rate 0.10 이 '또는' 조건을 만족
    result = run_rows(tmp_path, [{"term": "명조 룬", "zero_count": 2, "unique_browsers": 1, "researched_rate": "10%"}])
    item = find_item(result, "명조 룬")
    assert item["classification"] == "new_guide_draft"
    assert item["score"] == pytest.approx(4.5)
    assert item["grade"] == "P2"


def test_low_demand_ignored(tmp_path):
    result = run_rows(tmp_path, [{"term": "명조 룬", "zero_count": 2, "unique_browsers": 1}])
    item = find_item(result, "명조 룬")
    assert item["classification"] == "ignore_or_out_of_scope"
    assert item["reason"] == "low_demand"
    assert "status" not in item or item.get("status") == "draft"


def test_guide_excluded_hub_ignored(tmp_path):
    result = run_rows(tmp_path, [{"term": "리딤 코드 센터 신규 이벤트", "zero_count": 4, "unique_browsers": 3}])
    item = find_item(result, "리딤 코드 센터 신규 이벤트")
    assert item["classification"] == "ignore_or_out_of_scope"
    assert item["reason"] == "out_of_scope_hub"
    assert item["hub"] == "codes"


def test_ignore_already_covered_with_evidence(tmp_path):
    result = run_rows(tmp_path, [{"term": "보석 건틀릿", "zero_count": 5, "unique_browsers": 5}])
    item = find_item(result, "보석 건틀릿")
    assert item["classification"] == "ignore_or_out_of_scope"
    assert item["reason"] == "already_covered"
    assert item["covered_by"]["id"] in ("tool:lol#tab-augments", "hub:lol")
    assert item["grade"] == "P0" and item["score"] == pytest.approx(12.5)


def test_ignore_unrelated_keyword(tmp_path):
    result = run_rows(tmp_path, [{"term": "날씨", "zero_count": 5, "unique_browsers": 4}])
    item = find_item(result, "날씨")
    assert item["classification"] == "ignore_or_out_of_scope"
    assert item["reason"] == "unrelated_keyword"
    assert item["hub"] is None


def test_ignore_one_off_noise(tmp_path):
    result = run_rows(tmp_path, [
        {"term": "냥냥펀치", "zero_count": 1, "unique_browsers": 1},
        {"term": "명조 신캐", "zero_count": 1, "unique_browsers": 1},
    ])
    for term in ("냥냥펀치", "명조 신캐"):
        item = find_item(result, term)
        assert item["classification"] == "ignore_or_out_of_scope"
        assert item["reason"] == "one_off_noise"


# =========================================================================== #
# 4. 실제 데이터 매칭 (118-A 합성 표본 · data/apps.json 읽기 전용)
# =========================================================================== #
def test_118a_synthetic_sample_matches_live_index_readonly():
    apps_before = APPS_PATH.read_bytes()
    draft_before = DRAFT_PATH.read_bytes()
    result = zrc.curate(DRAFT_PATH, RULES, INDEX, PRIOR, fmt="auto", as_of=AS_OF)

    summary = result["summary"]
    assert summary["input_rows"] == 20
    assert summary["triage_rows"] == 20
    assert summary["by_classification"] == {
        "alias_add": 0, "faq_add": 0, "new_guide_draft": 3, "ignore_or_out_of_scope": 17,
    }
    guides = {item["term"] for item in result["queues"]["new_guide_draft"]}
    assert guides == {"명조 에코", "증바람 신규 증강", "명조 지도"}
    by_term = {item["term"]: item for item in result["queues"]["new_guide_draft"]}
    assert by_term["명조 에코"]["proposal"]["hold"] is True
    assert by_term["명조 에코"]["proposal"]["hold_reason"] == "prior_118a_blocked"
    assert by_term["증바람 신규 증강"]["proposal"]["hold"] is True
    assert by_term["증바람 신규 증강"]["proposal"]["hold_reason"] == "prior_118a_reserved"
    assert by_term["명조 지도"]["proposal"]["hold"] is False
    for item in result["queues"]["new_guide_draft"]:
        assert item["status"] == "draft" and item["auto_publish"] is False
        assert item["grade"] == "P2" and item["score"] == pytest.approx(5.0)
        assert item["unique_browsers_assumed"] is True

    covered = {item["term"] for item in result["queues"]["ignore_or_out_of_scope"]}
    assert len(covered) == 17
    assert {"보석 건틀릿", "10m1ntrnr", "명조 핫픽스", "포켓몬 챔피언스 쿠폰", "명조 등급표",
            "포켓몬 챔피언스 티어표", "레귤레이션 M-D"} <= covered
    assert all(item["reason"] == "already_covered" for item in result["queues"]["ignore_or_out_of_scope"])

    # 입력(118-A 초안)은 참고용 — 파일 무수정
    assert APPS_PATH.read_bytes() == apps_before
    assert DRAFT_PATH.read_bytes() == draft_before
    assert result["index_snapshot"]["source_sha256"]["data/apps.json"] == HASHES_BEFORE["apps"]
    assert result["index_snapshot"]["read_only"] is True
    assert result["input"]["data_status"] == "synthetic-sample"
    assert result["input"]["live_zero_result_raw"] == "not-collected"
    assert zrc.check_guardrails(result) == []


def test_index_source_hashes_match_files_on_disk():
    assert INDEX.source_hashes["data/apps.json"] == sha(APPS_PATH)
    assert INDEX.source_hashes["data/tool-pages.json"] == sha(TOOL_PAGES_PATH)
    assert INDEX.source_hashes["data/game-data/silver-palace/missions.json"] == sha(MISSIONS_PATH)
    assert INDEX.counts["targets_total"] == len(INDEX.targets)
    assert INDEX.counts["hubs"] == 14


# =========================================================================== #
# 5. PII 유입 차단
# =========================================================================== #
def test_pii_rows_masked_and_dropped_never_in_output(tmp_path):
    rows = [
        {"term": "연락처 test@example.com 알려줘", "zero_count": 3, "unique_browsers": 2},
        {"term": "010-1234-5678 문의", "zero_count": 2, "unique_browsers": 2},
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2},
        {"term": "900101-1234567", "zero_count": 4, "unique_browsers": 2},
    ]
    result = run_rows(tmp_path, rows)
    assert result["summary"]["dropped_pii_rows"] == 3
    masked = {e["masked_term"] for e in result["excluded"]["dropped_pii"]}
    assert "[PII:email]" in masked
    assert any(m.startswith("[PII:phone") for m in masked)
    assert missing_pii(rows, result)
    # 큐에는 PII 행이 한 건도 없다
    terms = [item["term"] for item in all_items(result)]
    assert all("@" not in t and "010-" not in t and "900101" not in t for t in terms)
    assert terms == ["명조 지도"]
    # 마스킹 기록에는 원문·term_key 가 없다
    for entry in result["excluded"]["dropped_pii"]:
        assert "term" not in entry and "term_key" not in entry
        assert pii_guard.pii_kinds(entry["masked_term"]) == []


def missing_pii(raw_rows, result) -> bool:
    """원문 PII 문자열이 산출 JSON·Markdown 어디에도 없는지."""
    blob = json.dumps(result, ensure_ascii=False) + "\n" + zrc.markdown_summary(result)
    for raw in ("test@example.com", "010-1234-5678", "900101-1234567"):
        if raw in blob:
            return False
    return True


def test_pii_mask_uses_full_redaction_token():
    assert zrc.mask_pii("a@b.com", ["email"]) == "[PII:email]"
    assert zrc.mask_pii("010-1234-5678", ["phone", "phone_kr", "phone"]) == "[PII:phone+phone_kr]"


# =========================================================================== #
# 6. 입력 정리 — is_test · 1자 · 중복 · 잘못된 행
# =========================================================================== #
def test_is_test_rows_dropped_without_term_record(tmp_path):
    rows = [
        {"term": "테스트검색어", "zero_count": 9, "unique_browsers": 9, "is_test": True},
        {"term": "테스트2", "zero_count": 5, "unique_browsers": 5, "is_test": "true"},
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2, "is_test": "false"},
    ]
    result = run_rows(tmp_path, rows)
    assert result["summary"]["dropped_is_test"] == 2
    assert result["summary"]["triage_rows"] == 1
    assert [i["term"] for i in all_items(result)] == ["명조 지도"]
    assert "테스트검색어" not in json.dumps(result, ensure_ascii=False)


def test_single_char_terms_separated(tmp_path):
    rows = [
        {"term": "뷁", "zero_count": 2, "unique_browsers": 2},
        {"term": "a", "zero_count": 3, "unique_browsers": 2},
        {"term": "ㅁ", "zero_count": 1, "unique_browsers": 1},
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2},
    ]
    result = run_rows(tmp_path, rows)
    single = result["excluded"]["excluded_single_char"]
    assert {e["term"] for e in single} == {"뷁", "a", "ㅁ"}
    assert result["summary"]["excluded_single_char"] == 3
    assert result["summary"]["triage_rows"] == 1
    assert all(i["term_key"] != "뷁" for i in all_items(result))


def test_duplicate_rows_merged_sum_max_weighted_mean(tmp_path):
    rows = [
        {"term": "명조 에코", "zero_count": 2, "unique_browsers": 1, "researched_rate": "10%", "rank": 7},
        {"term": "  명조   에코 ", "zero_count": 3, "unique_browsers": 2, "researched_rate": "0%", "rank": 4},
    ]
    result = run_rows(tmp_path, rows)
    assert result["summary"]["duplicates_merged"] == 1
    assert result["summary"]["triage_rows"] == 1
    items = list(all_items(result))
    assert len(items) == 1
    item = items[0]
    assert item["zero_count"] == 5
    assert item["unique_browsers"] == 2
    # 가중 평균: (0.1*2 + 0.0*3) / 5 = 0.04
    assert item["researched_rate"] == pytest.approx(0.04)
    assert item["merged_rows"] == 2
    assert item["score"] == pytest.approx(5 * 1.0 + 2 * 1.5 + 0.04 * 10.0)
    # 118-A 초안과 같은 term_key(명조 에코)라 참고 정보가 붙는다 — 수정·반영은 하지 않는다
    assert item["prior"] == {"rank": 17, "action": "blocked_guide", "status": "blocked"}


def test_invalid_rows_dropped(tmp_path):
    rows = [
        {"term": "", "zero_count": 2},
        {"term": "냥", "zero_count": 0},
        {"term": "냥냥", "zero_count": -3},
        {"term": "냥냥냥", "zero_count": "abc"},
        {"term": "0건없음"},
        "not-a-dict",
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2},
    ]
    result = run_rows(tmp_path, rows)
    assert result["summary"]["dropped_invalid"] == 6
    assert result["summary"]["triage_rows"] == 1


# =========================================================================== #
# 7. draft 강제 · 가드레일
# =========================================================================== #
def test_draft_enforced_and_guardrail_checker_passes(tmp_path):
    rows = [
        {"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3},
        {"term": "명조 지도 어떻게 봐요?", "zero_count": 4, "unique_browsers": 3},
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2},
        {"term": "날씨", "zero_count": 5, "unique_browsers": 4},
    ]
    result = run_rows(tmp_path, rows)
    assert result["status"] == "draft"
    assert result["auto_publish"] is False
    assert result["guardrails"]["auto_publish"] is False
    assert result["guardrails"]["draft_status_forced"] == "draft"
    assert zrc.check_guardrails(result) == []
    forbidden = set(RULES["guardrails"]["forbidden_statuses"])

    def walk(node):
        if isinstance(node, dict):
            if "status" in node:
                assert node["status"] not in forbidden
            yield node
            for key, value in node.items():
                if key == "prior":
                    continue  # 118-A 참고 정보(proposed/reserved/blocked)는 산출 status 가 아니다
                yield from walk(value)
        elif isinstance(node, list):
            for value in node:
                yield from walk(value)

    dicts = list(walk(result))
    statuses = {d["status"] for d in dicts if "status" in d}
    assert statuses <= {"draft"}
    for name in zrc.ACTIONABLE:
        for item in result["queues"][name]:
            assert item["status"] == "draft"
            assert item["auto_publish"] is False
            assert item["proposal"]["requires_human_review"] is True


def test_guardrail_checker_detects_tampering(tmp_path):
    result = run_rows(tmp_path, [{"term": "명조 지도", "zero_count": 3, "unique_browsers": 2}])
    tampered = copy.deepcopy(result)
    tampered["queues"]["new_guide_draft"][0]["status"] = "published"
    assert any("draft" in p for p in zrc.check_guardrails(tampered))

    tampered = copy.deepcopy(result)
    tampered["queues"]["new_guide_draft"][0]["auto_publish"] = True
    assert any("auto_publish" in p for p in zrc.check_guardrails(tampered))

    tampered = copy.deepcopy(result)
    tampered["queues"]["new_guide_draft"][0]["term"] = "메일 someone@example.com"
    assert any("PII" in p for p in zrc.check_guardrails(tampered))

    tampered = copy.deepcopy(result)
    tampered["status"] = "published"
    assert zrc.check_guardrails(tampered)


# =========================================================================== #
# 8. CSV · CLI · Markdown · 원본 무수정
# =========================================================================== #
def test_csv_input_supported(tmp_path):
    csv_path = tmp_path / "weekly-zero-results.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["term", "zero_count", "unique_browsers", "researched_rate", "is_test"])
        writer.writeheader()
        writer.writerow({"term": "아수라장 등급표", "zero_count": "4", "unique_browsers": "3", "researched_rate": "10%", "is_test": "false"})
        writer.writerow({"term": "명조 지도", "zero_count": "3", "unique_browsers": "2", "researched_rate": "0", "is_test": "false"})
        writer.writerow({"term": "테스트", "zero_count": "9", "unique_browsers": "9", "researched_rate": "0", "is_test": "true"})
    result = zrc.curate(csv_path, RULES, INDEX, PRIOR, fmt="auto", as_of=AS_OF)
    assert result["input"]["format"] == "csv"
    assert result["summary"]["dropped_is_test"] == 1
    assert result["summary"]["by_classification"]["alias_add"] == 1
    assert result["summary"]["by_classification"]["new_guide_draft"] == 1
    assert find_item(result, "아수라장 등급표")["score"] == pytest.approx(9.5)


def test_cli_outputs_json_and_markdown_strict(tmp_path):
    rows = [
        {"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3},
        {"term": "명조 지도 어떻게 봐요?", "zero_count": 3, "unique_browsers": 2},
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2},
        {"term": "메일 test@example.com", "zero_count": 2, "unique_browsers": 2},
        {"term": "뷁", "zero_count": 2, "unique_browsers": 2},
        {"term": "날씨", "zero_count": 5, "unique_browsers": 4},
    ]
    in_path = write_json(tmp_path, rows, "cli-input.json")
    out_json = tmp_path / "out" / "queue.json"
    out_md = tmp_path / "out" / "summary.md"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--input", str(in_path),
         "--out-json", str(out_json), "--out-md", str(out_md),
         "--as-of", AS_OF, "--strict"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    md = out_md.read_text(encoding="utf-8")
    assert payload["kind"] == "nexa-zero-result-curation-queue"
    assert payload["generated_at"] == AS_OF
    assert payload["status"] == "draft"
    assert {p["classification"] for q in payload["queues"].values() for p in q} == set(zrc.CLASSIFICATIONS)
    assert "test@example.com" not in out_json.read_text(encoding="utf-8")
    assert "test@example.com" not in md
    assert "[PII:email]" in md
    assert "0건 검색어 큐레이션 결과" in md
    assert "status: draft" in md


def test_markdown_summary_sections_and_limitations(tmp_path):
    result = run_rows(tmp_path, [
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2},
        {"term": "명조 지도 어떻게 봐요?", "zero_count": 3, "unique_browsers": 2},
        {"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3},
        {"term": "보석 건틀릿", "zero_count": 5, "unique_browsers": 5},
    ])
    md = zrc.markdown_summary(result)
    for needle in ("alias_add", "faq_add", "new_guide_draft", "ignore_or_out_of_scope",
                   "synthetic-sample", "자동 공개 금지", "가드레일", "한계",
                   "라이브", "합성 표본", "auto_publish: false"):
        assert needle in md, needle
    assert "| P0 |" in md or "P0" in md


def test_sources_are_never_mutated_by_any_run(tmp_path):
    run_rows(tmp_path, [
        {"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3},
        {"term": "명조 지도", "zero_count": 3, "unique_browsers": 2},
        {"term": "증바람 3택 비교긱", "zero_count": 3, "unique_browsers": 2},
        {"term": "ㅁㅈ ㄷㄱㅍ", "zero_count": 3, "unique_browsers": 2},
    ])
    zrc.curate(DRAFT_PATH, RULES, INDEX, PRIOR, fmt="auto", as_of=AS_OF)
    assert sha(APPS_PATH) == HASHES_BEFORE["apps"], "data/apps.json 무수정"
    assert sha(DRAFT_PATH) == HASHES_BEFORE["draft"], "118-A 초안 무수정"
    assert sha(TOOL_PAGES_PATH) == HASHES_BEFORE["tool_pages"]
    assert sha(MISSIONS_PATH) == HASHES_BEFORE["missions"]
    # 새 초안 파일도 실제로 만들지 않는다
    guides_before = sorted(p.name for p in (ROOT / "data" / "guides").glob("*.json"))
    assert all(not name.startswith("zero-draft-") for name in guides_before)


def test_documented_policy_file_exists_with_required_sections():
    assert DOC_PATH.is_file()
    doc = DOC_PATH.read_text(encoding="utf-8")
    for needle in ("129-A", "alias_add", "faq_add", "new_guide_draft", "ignore_or_out_of_scope",
                   "zero_count * 1.0", "unique_browsers * 1.5", "researched_rate * 10.0",
                   "P0", "P1", "P2", "주간 운영", "자동 공개", "auto_publish", "합성 표본",
                   "미수집", "data/policies/129a-zero-result-curation-rules.json",
                   "scripts/zero_result_curator.py", "tests/129a/test_129a_zero_result_curator.py"):
        assert needle in doc, needle
