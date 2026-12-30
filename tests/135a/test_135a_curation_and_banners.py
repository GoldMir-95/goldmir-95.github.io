#!/usr/bin/env python3
"""135-A 회귀 테스트 — 0건 검색어 큐레이션 엔진 v2 + 마감 임박 쿠폰·패치 배너 자동화.

    python3 -m pytest tests/135a/ -v
    python3 -m pytest tests/129a/ -v      # 기존 129-A 회귀 없음 확인

검증 범위
  1) 큐레이션 v2 — 정규화(canonical token: 한영·동의어·허브 별칭·초성·오타) · 클러스터링 · 집계
  2) 점수 v2 — 빈도·최근성(경계 7/8/14/15/30/31일)·허브 매핑 가산·등급 경계(10.0/6.0) · 결정적 정렬
  3) PII 차단(이메일·전화·URL·주민번호·카드) — 마스킹·제외, 원문이 JSON/Markdown 에 없음
  4) draft 강제 — status=draft · auto_publish=false · 금지 status 미출현 · 가드레일 검사기
  5) 118-A 합성 표본 분류가 129-A 와 같은 결론(17 already_covered + 3 new_guide_draft) · top20 상한
  6) 배너 — 쿠폰 D-day 경계(D-8/D-7/D-1/D-0/만료) · 미검증 분리 · 만료일 미정 제외(거짓 만료일 금지)
  7) 배너 — 예정 패치 D-day · null 일정 미생성 · 72시간 업데이트 경계 · 05:00 KST 일일 초기화 메타
  8) 2026-12-26 스냅샷 동결 검증(data/generated/home-alerts-banner.json 무수정 · sha256 고정) · 결정성 · 원본 무수정
  9) 현행일(now KST) source 기준 독립 검증 — 배너 생성·가드레일·쿠폰/패치 D-day 경계(-8/-7/0/+1)·
     만료 섹션 분리·72시간 업데이트 (2026-12-26 스냅샷과 분리, 241-A)
"""
from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import random
import subprocess
import sys
from datetime import date
import datetime as dt

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import zero_result_curator as zrc  # noqa: E402
import curate_zero_results_v2 as v2  # noqa: E402
import build_alert_banners as bab  # noqa: E402
import coupon_pages as cp  # noqa: E402
import search_pii_guard as pii_guard  # noqa: E402

V2_RULES_PATH = ROOT / "data" / "policies" / "135a-zero-result-curation-v2-rules.json"
BASE_RULES_PATH = ROOT / "data" / "policies" / "129a-zero-result-curation-rules.json"
DRAFT_PATH = ROOT / "data" / "drafts" / "118a-zero-result-aliases.json"
APPS_PATH = ROOT / "data" / "apps.json"
PATCH_PATH = ROOT / "data" / "patch-pipeline.json"
TOOL_PAGES_PATH = ROOT / "data" / "tool-pages.json"
MISSIONS_PATH = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
COUPON_JS_PATH = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
BANNER_PATH = ROOT / "data" / "generated" / "home-alerts-banner.json"
SAMPLE_JSON_PATH = ROOT / "reports" / "135a-curation-v2-sample.json"
DOC_PATH = ROOT / "docs" / "135a-curation-and-banner-automation.md"
V2_SCRIPT = ROOT / "scripts" / "curate_zero_results_v2.py"
BANNER_SCRIPT = ROOT / "scripts" / "build_alert_banners.py"

V2_RULES = json.loads(V2_RULES_PATH.read_text(encoding="utf-8"))
BASE_RULES = json.loads(BASE_RULES_PATH.read_text(encoding="utf-8"))
INDEX = zrc.load_index(ROOT)
PRIOR = zrc.load_prior_draft(DRAFT_PATH)
MATCHING = zrc.Matching(BASE_RULES, INDEX)
CANON = v2.Canonicalizer(BASE_RULES, V2_RULES, INDEX)
AS_OF = "2026-12-26T15:00:00+09:00"
REAL_BANNER_AS_OF = "2026-12-26 15:00"


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


HASHES_BEFORE = {
    "apps": sha(APPS_PATH),
    "draft": sha(DRAFT_PATH),
    "tool_pages": sha(TOOL_PAGES_PATH),
    "missions": sha(MISSIONS_PATH),
    "coupon_js": sha(COUPON_JS_PATH),
    "patch": sha(PATCH_PATH),
    "base_rules": sha(BASE_RULES_PATH),
}


def write_json(tmp_path: pathlib.Path, data, name: str = "input.json") -> pathlib.Path:
    path = tmp_path / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def run_v2(tmp_path: pathlib.Path, rows, as_of: str = AS_OF, top_n: int | None = None) -> dict:
    path = write_json(tmp_path, rows)
    return v2.curate_v2(path, BASE_RULES, V2_RULES, INDEX, PRIOR, fmt="auto", as_of=as_of, top_n=top_n)


def all_items(result: dict):
    for name in v2.CLASSIFICATIONS:
        yield from result["queues"][name]


def by_term(result: dict, term: str) -> dict:
    key = zrc.squish(term)
    for item in all_items(result):
        if item["term_key"] == key:
            return item
    raise AssertionError(f"'{term}' 항목이 없습니다")


# =========================================================================== #
# 1. 큐레이션 v2 — 정규화·클러스터링
# =========================================================================== #
def test_canonical_normalization_han_yeong_and_synonym():
    def eq(a, b):
        fa = CANON.canonical_tokens(zrc.normalize(a))
        fb = CANON.canonical_tokens(zrc.normalize(b))
        return v2.forms_equivalent(fa, fb, MATCHING)

    assert eq("명조 등급표", "명조 티어표") == (True, "canonical_key_equal")
    assert eq("명조 티어표", "명조 tier list") == (True, "canonical_key_equal")
    assert eq("명조 지도", "명조 맵") == (True, "canonical_key_equal")
    assert eq("명조 핫픽스", "명조 hotfix") == (True, "canonical_key_equal")
    assert eq("롤 탱커", "lol 탱커") == (True, "canonical_key_equal")
    # 공백 변형은 129-A 중복 통합(term_key 동일)에서 이미 합쳐진다
    assert zrc.squish("명조티어표") == zrc.squish("명조 티어표")
    assert zrc.squish("  명조   TIER  ") == zrc.squish("명조 tier")


def test_canonical_initial_consonant_and_typo_cluster_rules():
    def eq(a, b):
        fa = CANON.canonical_tokens(zrc.normalize(a))
        fb = CANON.canonical_tokens(zrc.normalize(b))
        return v2.forms_equivalent(fa, fb, MATCHING)

    assert eq("ㅁㅈ 티어표", "명조 티어표") == (True, "initial_consonant_compatible")
    assert eq("ㅁㅈ 탱커", "명조 탱커") == (True, "initial_consonant_compatible")
    # 'ㅈㅂㄹ' 은 lol 허브 별칭이라 hub:lol 로 접혀 canonical_key_equal 로도 합쳐진다
    assert eq("ㅈㅂㄹ 탱커", "증바람 탱커") == (True, "canonical_key_equal")
    assert eq("증바람 메이지", "증바람 메이쥐") == (True, "single_token_typo")
    # 2자 토큰은 오타 한도 0 — 서로 다른 검색어로 남는다
    assert eq("증바람 탱커", "증바람 탱켜") == (False, None)
    # 허브 별칭 하나짜리 검색어는 hub:<slug> 로 뭉개지 않는다
    assert eq("보석 건틀릿", "롤 증바람 공략") == (False, None)
    assert eq("롤", "lol") == (False, None)
    assert "raw:" in CANON.canonical_tokens(zrc.normalize("보석 건틀릿"))[0]["canon"]


def test_cluster_aggregation_and_representative(tmp_path):
    rows = [
        {"term": "명조 등급표", "zero_count": 3, "unique_browsers": 2, "last_seen": "2026-12-24"},
        {"term": "명조 티어표", "zero_count": 2, "unique_browsers": 2},
        {"term": "명조 tier list", "zero_count": 1, "unique_browsers": 1},
        {"term": "ㅁㅈ 티어표", "zero_count": 2, "unique_browsers": 1},
        {"term": "명조 지도", "zero_count": 2, "unique_browsers": 1},
        {"term": "명조 맵", "zero_count": 1, "unique_browsers": 1},
    ]
    result = run_v2(tmp_path, rows)
    clusters = result["clusters"]
    assert len(clusters) == 2  # 등급표 계열 4개 → 1, 지도 계열 2개 → 1
    assert result["summary"]["merged_variants"] == 4

    tier = next(c for c in clusters if c["term_key"] == zrc.squish("명조 등급표"))
    assert tier["term"] == "명조 등급표"          # 최다 빈도가 대표 검색어
    assert tier["member_count"] == 4
    assert tier["zero_count"] == 8               # 3+2+1+2
    assert tier["unique_browsers"] == 2          # 최대값(보수적)
    assert tier["days_since_last_seen"] == 2     # 2026-12-24 → 2026-12-26
    assert tier["cluster_id"].startswith("cl-") and len(tier["cluster_id"]) == 11
    members = {m["term"]: m["match"] for m in tier["member_terms"]}
    assert set(members) == {"명조 등급표", "명조 티어표", "명조 tier list", "ㅁㅈ 티어표"}
    assert "initial_consonant_compatible" in members.values()

    map_cluster = next(c for c in clusters if c["term_key"] == zrc.squish("명조 지도"))
    assert map_cluster["member_count"] == 2
    assert map_cluster["zero_count"] == 3
    assert map_cluster["researched_rate"] == 0.0
    # 등급표 클러스터는 지도 클러스터보다 먼저(등급→점수→term_key)
    assert clusters.index(tier) < clusters.index(map_cluster)


def test_cluster_order_independent_deterministic(tmp_path):
    rows = [
        {"term": "명조 등급표", "zero_count": 3, "unique_browsers": 2},
        {"term": "명조 티어표", "zero_count": 2, "unique_browsers": 2},
        {"term": "ㅁㅈ 티어표", "zero_count": 2, "unique_browsers": 1},
        {"term": "롤 탱커", "zero_count": 4, "unique_browsers": 3},
        {"term": "lol 탱커", "zero_count": 1, "unique_browsers": 1},
    ]
    base = run_v2(tmp_path, rows)
    shuffled = copy.deepcopy(rows)
    random.Random(135).shuffle(shuffled)
    other = run_v2(tmp_path, shuffled)
    # 입력 행 순서가 바뀌어도 clusters·queues·top_clusters 는 동일해야 한다
    assert base["clusters"] == other["clusters"]
    assert base["queues"] == other["queues"]
    assert base["top_clusters"] == other["top_clusters"]


# =========================================================================== #
# 2. 점수 v2 — 빈도·최근성·허브 매핑
# =========================================================================== #
@pytest.mark.parametrize("days,expected_bonus", [
    (0, 3.0), (7, 3.0), (8, 1.5), (14, 1.5), (15, 0.5), (30, 0.5), (31, 0.0), (None, 0.0),
])
def test_recency_bonus_tier_boundaries(days, expected_bonus):
    bonus, label = v2.recency_bonus(days, V2_RULES)
    assert bonus == expected_bonus
    assert isinstance(label, str) and label


@pytest.mark.parametrize("days,hub_mapped,expected_score,expected_grade", [
    (7, False, 12.5, "P0"),    # 9.5 + 3.0
    (8, False, 11.0, "P0"),    # 9.5 + 1.5
    (15, False, 10.0, "P0"),   # 9.5 + 0.5 = 10.0 경계
    (30, False, 10.0, "P0"),
    (31, False, 9.5, "P1"),    # 보너스 없음
    (None, False, 9.5, "P1"),
    (31, True, 10.5, "P0"),    # 허브 매핑 +1.0
    (None, True, 10.5, "P0"),
])
def test_score_v2_recency_hub_grade(days, hub_mapped, expected_score, expected_grade):
    rec = {"zero_count": 4, "unique_browsers": 3, "researched_rate": 0.1, "days_since_last_seen": days}
    score, grade, breakdown = v2.score_cluster(rec, V2_RULES, hub_mapped)
    assert score == expected_score
    assert grade == expected_grade
    assert breakdown["hub_bonus"] == (1.0 if hub_mapped else 0.0)
    assert breakdown["base"] == 9.5


@pytest.mark.parametrize("score,expected_grade", [
    (10.0, "P0"), (9.99, "P1"), (6.0, "P1"), (5.99, "P2"), (0.0, "P2"),
])
def test_grade_boundaries(score, expected_grade):
    assert v2.grade_for(score, V2_RULES["scoring"]) == expected_grade


def test_extract_recency_dates_days_and_clamp():
    rows = [
        {"term": "명조 지도", "zero_count": 2, "last_seen": "2026-12-26"},          # 0일
        {"term": "명조 맵", "zero_count": 2, "last_seen_date": "2026-12-12"},        # 14일
        {"term": "증바람 탱커", "zero_count": 2, "days_since_last_seen": 5},          # 5일
        {"term": "증바람 탱커", "zero_count": 2, "days_since_last_seen": 9},          # 최소 5일 유지
        {"term": "롤 탱커", "zero_count": 2, "last_seen": "2027-01-01"},              # 미래 → 0일 보정
        {"term": "명조 에코", "zero_count": 2},                                        # 최근성 없음
    ]
    as_of = v2.parse_as_of("2026-12-26T15:00:00+09:00")
    recency = v2.extract_recency(rows, BASE_RULES, V2_RULES, as_of)
    assert recency[zrc.squish("명조 지도")] == 0
    assert recency[zrc.squish("명조 맵")] == 14
    assert recency[zrc.squish("증바람 탱커")] == 5
    assert recency[zrc.squish("롤 탱커")] == 0
    assert zrc.squish("명조 에코") not in recency


def test_recency_changes_score_and_order(tmp_path):
    plain = [{"term": "명조 에코", "zero_count": 2, "unique_browsers": 2}]
    recent = [{"term": "명조 지도", "zero_count": 2, "unique_browsers": 2, "last_seen": "2026-12-25"}]
    r1 = run_v2(tmp_path, plain)
    r2 = run_v2(tmp_path, recent)
    assert by_term(r1, "명조 에코")["score"] == 6.0      # 5.0 + hub 1.0
    assert by_term(r2, "명조 지도")["score"] == 9.0      # 5.0 + 3.0 + hub 1.0
    assert by_term(r2, "명조 지도")["grade"] == "P1"
    assert by_term(r2, "명조 지도")["score_breakdown"]["recency_bonus"] == 3.0


# =========================================================================== #
# 3. PII 차단
# =========================================================================== #
PII_TERMS = [
    "user@example.com",
    "010-1234-5678",
    "https://evil.example/leak",
    "900101-1234567",
    "4111-1111-1111-1111",
]


def test_pii_rows_masked_and_dropped_never_in_output(tmp_path):
    rows = [{"term": t, "zero_count": 5} for t in PII_TERMS]
    rows.append({"term": "명조 지도", "zero_count": 2, "unique_browsers": 2})
    result = run_v2(tmp_path, rows)
    summary = result["summary"]
    assert summary["dropped_pii_rows"] == len(PII_TERMS)
    assert summary["triage_rows"] == 1
    assert len(result["excluded"]["dropped_pii"]) >= 1
    for entry in result["excluded"]["dropped_pii"]:
        assert entry["masked_term"].startswith("[PII:")
        assert entry["pii_kinds"]
        assert entry["rows"] >= 1
    for term in PII_TERMS:
        assert term not in json.dumps(result, ensure_ascii=False)
        assert term not in v2.markdown_summary(result)
    assert v2.check_guardrails(result) == []


def test_pii_guard_covers_all_required_kinds():
    kinds = set()
    for term in PII_TERMS:
        kinds.update(pii_guard.pii_kinds(term))
    assert "email" in kinds
    assert "url" in kinds
    assert "rrn" in kinds
    assert "card" in kinds
    assert any(k.startswith("phone") for k in kinds)


def test_is_test_single_char_invalid_excluded(tmp_path):
    rows = [
        {"term": "명조 지도", "zero_count": 2, "is_test": True},
        {"term": "명", "zero_count": 3},
        {"term": "", "zero_count": 3},
        {"term": "명조 에코", "zero_count": 0},
        {"term": "명조 맵", "zero_count": 2},
    ]
    result = run_v2(tmp_path, rows)
    s = result["summary"]
    assert s["dropped_is_test"] == 1
    assert s["excluded_single_char"] == 1
    assert s["dropped_invalid"] == 2
    assert s["triage_rows"] == 1


# =========================================================================== #
# 4. 트리아지·draft 강제
# =========================================================================== #
def test_triage_alias_faq_guide_and_draft_forced(tmp_path):
    rows = [
        {"term": "아수라장 등급표", "zero_count": 4, "unique_browsers": 3, "researched_rate": 0.1},
        {"term": "명조 지도 어떻게 봐요?", "zero_count": 3, "unique_browsers": 2},
        {"term": "명조 지도", "zero_count": 2, "unique_browsers": 2},
    ]
    result = run_v2(tmp_path, rows)
    alias = by_term(result, "아수라장 등급표")
    faq = by_term(result, "명조 지도 어떻게 봐요?")
    guide = by_term(result, "명조 지도")
    assert alias["classification"] == "alias_add"
    assert faq["classification"] == "faq_add"
    assert guide["classification"] == "new_guide_draft"
    assert result["status"] == "draft" and result["auto_publish"] is False
    for item in (alias, faq, guide):
        assert item["status"] == "draft"
        assert item["auto_publish"] is False
        assert item["proposal"]["requires_human_review"] is True
    assert guide["proposal"]["status"] == "draft"
    assert guide["proposal"]["auto_publish"] is False
    assert faq["proposal"]["answer_lines"] == []
    assert faq["proposal"]["answer_status"] == "needs_official_source"
    # 금지 status 는 산출물 어디에도 없다
    dumped = json.dumps(result, ensure_ascii=False)
    for forbidden in ("published", "live", "released"):
        assert f'"status": "{forbidden}"' not in dumped
    assert v2.check_guardrails(result) == []


def test_guardrail_checker_detects_tampering(tmp_path):
    result = run_v2(tmp_path, [{"term": "명조 지도", "zero_count": 2, "unique_browsers": 2}])
    assert v2.check_guardrails(result) == []
    tampered = copy.deepcopy(result)
    tampered["queues"]["new_guide_draft"][0]["status"] = "published"
    problems = v2.check_guardrails(tampered)
    assert any("draft" in p or "금지 status" in p for p in problems)

    tampered2 = copy.deepcopy(result)
    tampered2["status"] = "live"
    assert v2.check_guardrails(tampered2)

    tampered3 = copy.deepcopy(result)
    assert tampered3["top_clusters"][0]["classification"] in v2.ACTIONABLE
    tampered3["top_clusters"][0]["auto_publish"] = True
    assert v2.check_guardrails(tampered3)

    tampered4 = copy.deepcopy(result)
    tampered4["queues"]["new_guide_draft"][0]["term"] = "010-1234-5678"
    assert any("PII" in p for p in v2.check_guardrails(tampered4))


# =========================================================================== #
# 5. 118-A 합성 표본 · top N · CLI
# =========================================================================== #
def test_118a_sample_parity_with_129a_and_top20(tmp_path):
    result = v2.curate_v2(DRAFT_PATH, BASE_RULES, V2_RULES, INDEX, PRIOR, as_of=AS_OF)
    s = result["summary"]
    assert s["input_rows"] == 20
    assert s["clusters"] == 20 and s["merged_variants"] == 0
    assert s["by_classification"] == {
        "alias_add": 0, "faq_add": 0, "new_guide_draft": 3, "ignore_or_out_of_scope": 17,
    }
    assert s["ignore_reasons"] == {"already_covered": 17}
    guide_terms = {i["term"] for i in result["queues"]["new_guide_draft"]}
    assert guide_terms == {"명조 에코", "명조 지도", "증바람 신규 증강"}
    for item in result["queues"]["new_guide_draft"]:
        assert item["status"] == "draft" and item["auto_publish"] is False
        assert item["score"] == 6.0 and item["grade"] == "P1"  # 5.0 + hub 1.0
    assert len(result["top_clusters"]) == 20
    assert [r["rank"] for r in result["top_clusters"]] == list(range(1, 21))

    capped = v2.curate_v2(DRAFT_PATH, BASE_RULES, V2_RULES, INDEX, PRIOR, as_of=AS_OF, top_n=5)
    assert len(capped["top_clusters"]) == 5
    assert [r["term"] for r in capped["top_clusters"]] == [r["term"] for r in result["top_clusters"][:5]]
    assert v2.check_guardrails(result) == []


def test_cli_outputs_and_source_immutability(tmp_path):
    out_json = tmp_path / "v2.json"
    out_md = tmp_path / "v2.md"
    proc = subprocess.run(
        [sys.executable, str(V2_SCRIPT), "--input", str(DRAFT_PATH), "--as-of", AS_OF,
         "--out-json", str(out_json), "--out-md", str(out_md), "--strict", "--quiet"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert proc.returncode == 0, proc.stderr
    first = out_json.read_bytes()
    assert json.loads(first)["kind"] == "nexa-zero-result-curation-queue-v2"
    assert "135-A" in out_md.read_text(encoding="utf-8")
    # 같은 입력·같은 --as-of → 바이트까지 같은 결정적 출력
    proc2 = subprocess.run(
        [sys.executable, str(V2_SCRIPT), "--input", str(DRAFT_PATH), "--as-of", AS_OF,
         "--out-json", str(out_json), "--out-md", str(out_md), "--strict", "--quiet"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert proc2.returncode == 0, proc2.stderr
    assert out_json.read_bytes() == first
    for name, before in HASHES_BEFORE.items():
        assert sha({"apps": APPS_PATH, "draft": DRAFT_PATH, "tool_pages": TOOL_PAGES_PATH,
                    "missions": MISSIONS_PATH, "coupon_js": COUPON_JS_PATH, "patch": PATCH_PATH,
                    "base_rules": BASE_RULES_PATH}[name]) == before, name


def test_sample_report_and_policy_files_exist():
    assert V2_RULES["kind"] == "nexa-zero-result-curation-v2-rules"
    assert V2_RULES["execution_mode"] == "draft-only"
    assert V2_RULES["guardrails"]["auto_publish"] is False
    assert V2_RULES["guardrails"]["draft_status_forced"] == "draft"
    assert V2_RULES["scoring"]["hub_bonus"] == 1.0
    assert SAMPLE_JSON_PATH.is_file()
    sample = json.loads(SAMPLE_JSON_PATH.read_text(encoding="utf-8"))
    assert sample["summary"]["clusters"] == 20
    assert sample["generated_at"] == AS_OF
    assert DOC_PATH.is_file()
    doc = DOC_PATH.read_text(encoding="utf-8")
    for marker in ("135-A", "curate_zero_results_v2.py", "build_alert_banners.py",
                   "home-alerts-banner.json", "05:00 KST", "D-7", "PII", "draft"):
        assert marker in doc, marker


# =========================================================================== #
# 6. 배너 — 쿠폰 D-day 경계 · 미검증/만료 분리
# =========================================================================== #
BANNER_AS_OF = bab.parse_as_of("2026-12-26 15:00")
KST = bab.KST


def _code(g, code, *, expireDate=None, expireAt=None, s="official", verify=False, report=None):
    rec = {
        "g": g, "code": code, "reward": "보석 10", "note": "2026-12-20 공식 공지",
        "src": "https://genshin.hoyoverse.com/ko/news/1", "s": s,
    }
    if expireDate:
        rec["expireDate"] = expireDate
        rec["ends"] = expireDate
    if expireAt:
        rec["expireAt"] = expireAt
        rec["ends"] = expireAt
    if verify:
        rec["verify"] = True
    if report:
        rec["report"] = report
    return rec


SYNTH_COUPON_DATA = {
    "games": {"genshin": {"label": "원신"}, "pokemon": {"label": "포켓몬 챔피언스"}},
    "verified_at": "2026-12-21 16:00 KST",
    "verified_date": "2026-12-21",
    "active": [
        _code("genshin", "D8CODE", expireDate="2027-01-03"),          # D-8 → 제외
        _code("genshin", "D7CODE", expireDate="2027-01-02"),          # D-7 → 포함
        _code("genshin", "D1CODE", expireDate="2026-12-27"),          # D-1 → 포함(urgent)
        _code("genshin", "D0CODE", expireDate="2026-12-26"),          # D-0 → 포함(오늘 마감)
        _code("genshin", "EXPIREDDATE", expireDate="2026-12-25"),     # D<0 → 만료 분리
        _code("genshin", "EXACTIN", expireAt="2026-12-28T12:00"),     # D-2 exact → 포함
        _code("genshin", "EXACTPAST", expireAt="2026-12-26T10:00"),   # 시각 경과 → 만료 분리
        _code("pokemon", "REPD5", expireDate="2026-12-31", s="reported"),               # 미검증 D-5 → 분리
        _code("pokemon", "VERIFY3", expireDate="2026-12-29", s="reported", verify=True), # 만료 확인 중 → 미검증
        _code("pokemon", "SUCC1", expireDate="2026-12-27", s="reported", report="success"),  # 사용 성공 제보 → 미검증
        _code("pokemon", "REPNOEXP", s="reported"),                    # 만료일 없음 → 어디에도 안 넣음
        _code("pokemon", "OFFNOEXP"),                                  # 만료일 없음 → 제외 + unknown 카운트
    ],
    "expired": [],
}


def test_coupon_dday_boundaries_and_sections():
    sections = bab.classify_coupons(SYNTH_COUPON_DATA, BANNER_AS_OF)
    expiring = {e["code"]: e for e in sections["coupons_expiring"]}
    unverified = {e["code"]: e for e in sections["coupons_unverified_expiring"]}
    expired = {e["code"]: e for e in sections["coupons_expired"]}

    # D-8 제외 · D-7 포함 · D-1 · D-0 포함
    assert "D8CODE" not in expiring
    assert expiring["D7CODE"]["dday"] == 7
    assert expiring["D1CODE"]["dday"] == 1 and expiring["D1CODE"]["urgency"] == "urgent"
    assert expiring["D0CODE"]["dday"] == 0
    assert expiring["D0CODE"]["expiry_label"].startswith("오늘 만료")
    assert expiring["EXACTIN"]["dday"] == 2 and expiring["EXACTIN"]["expires_kind"] == "exact"
    # D<0 · 시각 경과는 만료 섹션
    assert "EXPIREDDATE" in expired and expired["EXPIREDDATE"]["dday"] == -1
    assert "EXACTPAST" in expired and "expired" in expired["EXACTPAST"]["flags"]
    assert "EXPIREDDATE" not in expiring
    # 미검증(reported)·verify·사용 성공 제보는 미검증 섹션으로 분리
    assert set(unverified) == {"REPD5", "VERIFY3", "SUCC1"}
    assert all(e["unverified"] for e in unverified.values())
    assert all("unverified" in e["flags"] for e in unverified.values())
    assert unverified["REPD5"]["dday"] == 5
    assert "REPD5" not in expiring
    # 만료일 미정은 어떤 목록에도 없고 임의 만료일을 만들지 않는다
    assert "REPNOEXP" not in expiring and "REPNOEXP" not in unverified and "REPNOEXP" not in expired
    assert "OFFNOEXP" not in expiring and "OFFNOEXP" not in expired
    assert sections["coupons_unknown_expiry_active"] == 2
    for entry in list(expiring.values()) + list(unverified.values()) + list(expired.values()):
        assert entry["expires"]  # 만료일 없는 항목은 목록에 없다
    # 정렬은 D-day 오름차순
    assert [e["dday"] for e in sections["coupons_expiring"]] == sorted(e["dday"] for e in sections["coupons_expiring"])


def test_banner_payload_coupon_flags_and_guardrail_check():
    coupon_data = {k: v for k, v in SYNTH_COUPON_DATA.items()}
    payload = bab.build_banner_payload(
        BANNER_AS_OF, coupon_data,
        {"updated_at": "2026-12-26", "games": {}},
        {"updated_at": "2026-12-26", "apps": {}},
    )
    assert bab.check_guardrails(payload) == []
    types = [c["type"] for c in payload["banners"]]
    assert "coupon_unverified" in types and "coupon_expiring" in types
    unverified_cards = [c for c in payload["banners"] if c["type"] == "coupon_unverified"]
    assert all("unverified" in c["flags"] for c in unverified_cards)
    # 만료·D-8 은 배너 카드에 없다
    ids = " ".join(c["id"] for c in payload["banners"])
    for absent in ("D8CODE", "EXPIREDDATE", "EXACTPAST", "REPNOEXP", "OFFNOEXP"):
        assert absent not in ids
    # 우선순위: D-0/D-1/D-2 쿠폰이 1
    assert [c["priority"] for c in payload["banners"] if c["id"].endswith("D0CODE")] == [1]
    assert [c["priority"] for c in payload["banners"] if c["id"].endswith("D7CODE")] == [2]

    tampered = copy.deepcopy(payload)
    tampered["sections"]["coupons_expiring"][0]["dday"] = 8
    assert bab.check_guardrails(tampered)
    tampered2 = copy.deepcopy(payload)
    tampered2["sections"]["coupons_expiring"][0]["unverified"] = True
    assert bab.check_guardrails(tampered2)
    tampered3 = copy.deepcopy(payload)
    tampered3["sections"]["coupons_expiring"][0]["expires"] = None
    assert bab.check_guardrails(tampered3)


# =========================================================================== #
# 7. 배너 — 패치·업데이트·일일 초기화
# =========================================================================== #
SYNTH_PATCH = {
    "updated_at": "2026-12-26",
    "games": {
        "lol": {"label": "LoL 증바람", "version": "26.24", "checked_at": "2026-12-26",
                "next_patch_at": "2027-01-07", "next_patch": "27.1", "next_patch_note": "예정",
                "source_url": "https://www.leagueoflegends.com/news/1"},
        "tft": {"label": "TFT", "version": "19.2", "checked_at": "2026-12-26",
                "next_patch_at": "2027-01-25", "next_patch": "19.4", "next_patch_note": "예정",
                "source_url": "https://teamfighttactics.leagueoflegends.com/news/1"},
        "arc": {"label": "아크 레이더스", "version": "2.11.0", "checked_at": "2026-12-22",
                "next_patch_at": None, "next_patch": None, "next_patch_note": "일정 미공개",
                "source_url": "https://arcraiders.com/news/1"},
        "old": {"label": "옛패치", "version": "1.0", "checked_at": "2026-12-01",
                "next_patch_at": "2026-12-20", "next_patch": "1.1", "next_patch_note": "지연",
                "source_url": "https://example.com/news/1"},
    },
}
SYNTH_APPS = {
    "updated_at": "2026-12-26",
    "apps": {
        "lol": {"name": {"ko": "리그 오브 레전드"}, "updated": "2026-12-26"},
        "tft": {"name": {"ko": "TFT"}, "updated": "2026-12-26"},
        "wuwa": {"name": {"ko": "명조"}, "updated": "2026-12-24"},
        "maplestory": {"name": {"ko": "메이플"}, "updated": "2026-12-23"},
        "old": {"name": {"ko": "옛것"}, "updated": "2026-12-01"},
    },
}


def test_patch_upcoming_dday_null_overdue_and_window():
    result = bab.classify_patches(SYNTH_PATCH, SYNTH_APPS, BANNER_AS_OF)
    upcoming = {e["game"]: e for e in result["patch_upcoming"]}
    overdue = {e["game"]: e for e in result["patch_overdue"]}
    assert upcoming["lol"]["dday"] == 12                       # 2027-01-07 − 2026-12-26
    assert upcoming["tft"]["dday"] == 30                       # 30일 경계 포함
    assert "arc" not in upcoming and "arc" not in overdue      # next_patch_at null → 생성 안 함
    assert overdue["old"]["dday"] == -6 and overdue["old"]["overdue"] is True
    assert [e["game"] for e in result["patch_upcoming"]] == ["lol", "tft"]  # dday asc


def test_recent_update_72h_boundary_and_merge():
    result = bab.classify_patches(SYNTH_PATCH, SYNTH_APPS, BANNER_AS_OF)
    recent = {e["game"]: e for e in result["updates_recent"]}
    assert set(recent) == {"lol", "tft", "wuwa"}
    # lol 은 apps.json(12-26) + patch-pipeline checked_at(12-26) 이 한 항목으로 합쳐진다
    assert recent["lol"]["sources"] == ["apps.json", "patch-pipeline.json"]
    assert recent["lol"]["patch_current"] == "26.24"
    assert recent["wuwa"]["sources"] == ["apps.json"] and recent["wuwa"]["patch_current"] is None
    assert recent["wuwa"]["age_hours"] == 63.0
    assert "maplestory" not in recent   # 12-23 00:00 → 87시간 경과
    assert "arc" not in recent          # checked_at 12-22 → 72시간 초과

    # 72시간 정확히 경계: 12-23 00:00 업데이트 = 12-26 00:00 기준 72.0h → 포함, 00:01 → 제외
    at = bab.parse_as_of("2026-12-26 00:00")
    assert bab._date_age_hours(bab.parse_date_loose("2026-12-23"), at) == 72.0
    res_in = bab.classify_patches(SYNTH_PATCH, SYNTH_APPS, at)
    assert "maplestory" in {e["game"] for e in res_in["updates_recent"]}
    res_out = bab.classify_patches(SYNTH_PATCH, SYNTH_APPS, bab.parse_as_of("2026-12-26 00:01"))
    assert "maplestory" not in {e["game"] for e in res_out["updates_recent"]}


def test_daily_reset_0500_kst_boundary():
    before = bab.service_day(bab.parse_as_of("2026-12-26 04:59"))
    assert before["service_date"] == "2026-12-25"
    assert before["next_reset_at"] == "2026-12-26T05:00:00+09:00"
    assert before["as_of_before_reset"] is True

    at = bab.service_day(bab.parse_as_of("2026-12-26 05:00"))
    assert at["service_date"] == "2026-12-26"
    assert at["next_reset_at"] == "2026-12-27T05:00:00+09:00"
    assert at["as_of_before_reset"] is False
    assert at["service_window"] == {"start": "2026-12-26T05:00:00+09:00", "end": "2026-12-27T05:00:00+09:00"}

    afternoon = bab.service_day(bab.parse_as_of("2026-12-26 15:00"))
    assert afternoon["service_date"] == "2026-12-26"
    assert afternoon["reset_hour"] == 5 and afternoon["reset_time"] == "05:00 KST"


# =========================================================================== #
# 8. 2026-12-26 과거 산출물 동결(스냅샷) · 현행일(now KST) source 배너 가드레일
# =========================================================================== #
# 2026-12-26 커밋 스냅샷은 그대로 동결한다(무수정). 그 스냅샷의 sha256 이 바뀌면 과거
# 산출물을 고친 것이므로 실패한다. 현행 source 검증은 §9 의 현행일 테스트가 독립으로 맡는다.
FROZEN_BANNER_SHA256 = "ea3c9540bda78df719144b37b986d0251a1574dd44089b1cbb0e70257d825439"
FROZEN_BANNER_AS_OF = "2026-12-26T15:00:00+09:00"


def test_frozen_snapshot_2026_12_26_artifact_invariants():
    """과거 산출물 동결 검증 — data/generated/home-alerts-banner.json (as_of 2026-12-26 15:00) 무수정."""
    assert sha(BANNER_PATH) == FROZEN_BANNER_SHA256, "2026-12-26 스냅샷 파일이 바뀌었다(동결 위반)"
    committed = json.loads(BANNER_PATH.read_text(encoding="utf-8"))
    assert bab.check_guardrails(committed) == []
    assert committed["as_of"] == FROZEN_BANNER_AS_OF
    assert committed["daily_reset"]["service_date"] == "2026-12-26"
    assert committed["daily_reset"]["next_reset_at"] == "2026-12-27T05:00:00+09:00"
    assert committed["sources"]["coupons"]["sha256"] == "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf"
    # 스냅샷 시점(12-26 15:00) 기준 D-day·만료 분리가 내부적으로 맞다
    snap = bab.parse_as_of(REAL_BANNER_AS_OF)
    sec = committed["sections"]
    assert committed["summary"]["banner_count"] == len(committed["banners"]) == 7
    assert len(sec["coupons_expiring"]) == 1 and len(sec["coupons_unverified_expiring"]) == 1
    assert [e["code"] for e in sec["coupons_expiring"]] == ["PJ2KEBRAYSRM"]
    assert [e["code"] for e in sec["coupons_unverified_expiring"]] == ["10M1NTRNR"]
    for name in ("coupons_expiring", "coupons_unverified_expiring"):
        for e in sec[name]:
            assert 0 <= e["dday"] <= 7
            assert e["dday"] == (date.fromisoformat(e["expires"][:10]) - snap.date()).days
    for e in sec["coupons_expired"]:
        assert e["dday"] < 0 or "expired" in (e.get("flags") or [])
    assert sec["patch_overdue"] == []
    for e in sec["patch_upcoming"]:
        assert e["dday"] == (date.fromisoformat(e["next_patch_at"]) - snap.date()).days
    # 스냅샷 카드 ↔ 섹션 수 일치(140-B 소비 계약 포함: 쿠폰 카드는 code, 이동 카드는 href)
    assert committed["summary"]["coupons_expiring"] == len(sec["coupons_expiring"])
    assert committed["summary"]["coupons_unverified_expiring"] == len(sec["coupons_unverified_expiring"])
    assert committed["summary"]["patch_upcoming"] == len(sec["patch_upcoming"])
    assert committed["summary"]["updates_recent"] == len(sec["updates_recent"])
    assert sum(1 for c in committed["banners"] if c["type"].startswith("coupon")) == 2
    assert sum(1 for c in committed["banners"] if c["type"] == "patch_upcoming") == 2
    assert sum(1 for c in committed["banners"] if c["type"] == "update_recent") == 3


def test_frozen_snapshot_2026_12_26_matches_regeneration_only_when_sources_unchanged():
    """스냅샷은 소스 3종 sha 가 스냅샷과 같을 때만 현행 재생성과 바이트까지 같다(다르면 동결 유지가 정상)."""
    committed = json.loads(BANNER_PATH.read_text(encoding="utf-8"))
    coupon_data, patch_pipeline, apps, meta = bab.load_sources(ROOT)
    payload = bab.build_banner_payload(bab.parse_as_of(REAL_BANNER_AS_OF), coupon_data,
                                       patch_pipeline, apps, source_meta=meta)
    assert bab.check_guardrails(payload) == []
    assert payload["as_of"] == FROZEN_BANNER_AS_OF
    if committed["sources"] == payload["sources"]:
        assert committed == payload
    else:
        # 현행 소스가 스냅샷과 다르면 스냅샷은 과거 산출물 그대로 남는다(무수정 동결)
        assert committed["sources"] != payload["sources"]
        assert sha(BANNER_PATH) == FROZEN_BANNER_SHA256


# =========================================================================== #
# 9. 현행일(now KST) source 기준 — 배너 생성·만료·D-day 가드레일 독립 검증
# =========================================================================== #
def _now_kst() -> dt.datetime:
    return dt.datetime.now(KST).replace(microsecond=0)


def _current_sources():
    coupon_data, patch_pipeline, apps, meta = bab.load_sources(ROOT)
    return coupon_data, patch_pipeline, apps, meta


def test_current_day_banner_build_passes_guardrails_and_is_deterministic():
    """현행일(now KST) 기준으로 배너를 만들면 가드레일 위반 0 · 결정적 · 요약↔섹션↔카드 정합."""
    coupon_data, patch_pipeline, apps, meta = _current_sources()
    now = _now_kst()
    payload = bab.build_banner_payload(now, coupon_data, patch_pipeline, apps, source_meta=meta)
    assert bab.check_guardrails(payload) == []
    again = bab.build_banner_payload(now, coupon_data, patch_pipeline, apps, source_meta=meta)
    assert payload == again
    assert payload["as_of"] == bab.kst_iso(now)
    assert payload["daily_reset"]["service_date"] == bab.service_day(now)["service_date"]
    assert payload["daily_reset"]["next_reset_at"] == bab.service_day(now)["next_reset_at"]
    sec = payload["sections"]
    s = payload["summary"]
    assert s["banner_count"] == len(payload["banners"])
    assert s["coupons_expiring"] == len(sec["coupons_expiring"])
    assert s["coupons_unverified_expiring"] == len(sec["coupons_unverified_expiring"])
    assert s["coupons_expired"] == len(sec["coupons_expired"])
    assert s["patch_upcoming"] == len(sec["patch_upcoming"])
    assert s["patch_overdue"] == len(sec["patch_overdue"])
    assert s["updates_recent"] == len(sec["updates_recent"])
    assert s["coupons_expiring_today_d0"] == sum(1 for e in sec["coupons_expiring"] if e["dday"] == 0)
    assert len(payload["banners"]) == (
        len(sec["coupons_expiring"]) + len(sec["coupons_unverified_expiring"])
        + len(sec["patch_upcoming"]) + len(sec["updates_recent"])
    )
    # 카드 우선순위 정렬(D-day 오름차순, None 은 뒤)
    keys = [(c["priority"], c["dday"] if c["dday"] is not None else 10 ** 6, c["id"]) for c in payload["banners"]]
    assert keys == sorted(keys)


def test_current_day_coupon_dday_is_relative_to_today_and_expired_are_split():
    """현행일 기준 — 임박(공식/미검증)은 0<=D-day<=7 이고 날짜 차이와 일치, 지난 코드는 만료 섹션 밖으로."""
    coupon_data, patch_pipeline, apps, meta = _current_sources()
    now = _now_kst()
    today = now.astimezone(KST).date()
    sections = bab.classify_coupons(coupon_data, now)
    expiring = {e["code"]: e for e in sections["coupons_expiring"]}
    unverified = {e["code"]: e for e in sections["coupons_unverified_expiring"]}
    expired = {e["code"]: e for e in sections["coupons_expired"]}
    assert bab.check_guardrails(bab.build_banner_payload(now, coupon_data, patch_pipeline, apps, source_meta=meta)) == []
    for name, bucket in (("expiring", expiring), ("unverified", unverified)):
        for code, e in bucket.items():
            assert isinstance(e["dday"], int) and 0 <= e["dday"] <= 7, (name, code, e["dday"])
            assert e["expires"], (name, code)
            expires_day = date.fromisoformat(e["expires"][:10])
            assert e["dday"] == (expires_day - today).days, (name, code)
            assert expires_day >= today, (name, code)
    for code, e in expired.items():
        assert e["dday"] < 0 or "expired" in (e.get("flags") or []), code
        assert "expired" in (e.get("flags") or []), code
    # 같은 코드가 두 섹션에 동시에 있지 않다
    assert not (set(expiring) & set(unverified))
    assert not (set(expiring) & set(expired))
    assert not (set(unverified) & set(expired))
    # 만료 버킷(EXPIRED)의 코드는 활성 섹션에 나오지 않는다
    dead = {c.get("code") for c in (coupon_data.get("expired") or []) if isinstance(c, dict)}
    assert dead & (set(expiring) | set(unverified)) == set()
    # 만료일이 없는 활성 코드는 어떤 섹션에도 넣지 않는다(거짓 만료일 0)
    listed = set(expiring) | set(unverified) | set(expired)
    for code in coupon_data.get("active") or []:
        if not (code.get("expireAt") or code.get("expireDate") or code.get("ends")):
            assert code.get("code") not in listed, code.get("code")
    # 활성 코드의 만료일이 오늘보다 과거면 임박 섹션(공식/미검증)에는 있을 수 없다
    for c in coupon_data.get("active") or []:
        raw = c.get("expireAt") or c.get("expireDate")
        if raw and date.fromisoformat(str(raw)[:10]) < today:
            assert c.get("code") not in expiring and c.get("code") not in unverified, c.get("code")


@pytest.mark.parametrize("offset_days,expect", [
    (-8, "absent"),   # D-8: 창 밖 → 어떤 섹션에도 없음
    (-7, "urgent"),   # D-7: 창 경계 포함
    (0, "urgent"),    # D-0: 오늘 마감 포함
    (1, "expired"),   # 만료 다음 날 → 만료 섹션
])
def test_current_day_date_only_expiry_boundaries(offset_days, expect):
    """현행 활성 코드의 날짜 만료(D-day 경계 -8/-7/0/+1)를 현행일 기준으로 독립 검증한다."""
    coupon_data, _, _, _ = _current_sources()
    date_only = [c for c in (coupon_data.get("active") or [])
                 if c.get("expireDate") and not c.get("expireAt") and c.get("s")]
    if not date_only:
        pytest.skip("날짜 만료 활성 코드가 없다")
    for c in date_only:
        expiry = date.fromisoformat(str(c["expireDate"])[:10])
        as_of = dt.datetime(expiry.year, expiry.month, expiry.day, 12, 0, tzinfo=KST) + dt.timedelta(days=offset_days)
        sections = bab.classify_coupons(coupon_data, as_of)
        where = {e["code"]: name for name in ("coupons_expiring", "coupons_unverified_expiring", "coupons_expired")
                 for e in sections[name]}
        entry = {e["code"]: e for name in ("coupons_expiring", "coupons_unverified_expiring", "coupons_expired")
                 for e in sections[name]}.get(c["code"])
        if expect == "absent":
            assert c["code"] not in where, (c["code"], offset_days, where.get(c["code"]))
        elif expect == "expired":
            assert where.get(c["code"]) == "coupons_expired", (c["code"], offset_days)
            assert entry["dday"] < 0
        else:
            assert where.get(c["code"]) in ("coupons_expiring", "coupons_unverified_expiring"), (c["code"], offset_days)
            assert entry["dday"] == -offset_days
            official = where[c["code"]] == "coupons_expiring"
            assert official == (c.get("s") == "official" and not c.get("verify")), c["code"]
        payload = bab.build_banner_payload(as_of, coupon_data, {}, {})
        assert bab.check_guardrails(payload) == [], (c["code"], offset_days)


def test_current_day_patch_dday_relative_and_null_skipped():
    """현행일 기준 — 예정 패치는 0~30일이면 patch_upcoming, 지났으면 patch_overdue, null 은 미생성."""
    coupon_data, patch_pipeline, apps, _ = _current_sources()
    now = _now_kst()
    today = now.astimezone(KST).date()
    result = bab.classify_patches(patch_pipeline, apps, now)
    upcoming = {e["game"]: e for e in result["patch_upcoming"]}
    overdue = {e["game"]: e for e in result["patch_overdue"]}
    games = patch_pipeline.get("games") or {}
    for slug, meta in games.items():
        nxt = bab.parse_date_loose(meta.get("next_patch_at"))
        if nxt is None:
            assert slug not in upcoming and slug not in overdue, slug
            continue
        dday = (nxt - today).days
        if dday < 0:
            assert slug in overdue and overdue[slug]["dday"] == dday and overdue[slug]["overdue"] is True
            assert slug not in upcoming
        elif dday <= 30:
            assert slug in upcoming and upcoming[slug]["dday"] == dday and upcoming[slug]["overdue"] is False
            assert slug not in overdue
        else:
            assert slug not in upcoming and slug not in overdue
    assert [e["dday"] for e in result["patch_upcoming"]] == sorted(e["dday"] for e in result["patch_upcoming"])


def test_current_day_recent_updates_within_72h_only():
    """현행일 기준 — 최근 72시간 업데이트는 0<=age<=72 이고 기준일보다 미래 날짜를 끌어오지 않는다."""
    _, patch_pipeline, apps, _ = _current_sources()
    now = _now_kst()
    recent = bab.classify_patches(patch_pipeline, apps, now)["updates_recent"]
    for e in recent:
        assert 0.0 <= e["age_hours"] <= 72.0, e
        assert e["updated"] <= now.astimezone(KST).date().isoformat(), e
        raw = bab._date_age_hours(bab.parse_date_loose(e["updated"]), now)
        assert round(raw, 1) == e["age_hours"], e
        assert isinstance(e["sources"], list) and e["sources"], e
        assert e["href"] == f"/{e['game']}/", e
    # 병합 항목은 같은 허브가 두 번 나오지 않는다
    assert len({e["game"] for e in recent}) == len(recent)
    # 72시간 밖(3일 초과) 날짜의 apps.json·checked_at 은 최근 업데이트가 아니다
    for slug, meta in (apps.get("apps") or {}).items():
        updated = bab.parse_date_loose(meta.get("updated"))
        if updated is not None and bab._date_age_hours(updated, now) > 72.0:
            assert slug not in {e["game"] for e in recent if "apps.json" in e["sources"]}, slug
    for slug, meta in (patch_pipeline.get("games") or {}).items():
        checked = bab.parse_date_loose(meta.get("checked_at"))
        if checked is not None and bab._date_age_hours(checked, now) > 72.0:
            assert slug not in {e["game"] for e in recent if "patch-pipeline.json" in e["sources"]}, slug


def test_banner_cli_deterministic_and_sources_unmutated(tmp_path):
    out1 = tmp_path / "b1.json"
    out2 = tmp_path / "b2.json"
    for out in (out1, out2):
        proc = subprocess.run(
            [sys.executable, str(BANNER_SCRIPT), "--as-of", REAL_BANNER_AS_OF, "--out", str(out), "--strict", "--quiet"],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        assert proc.returncode == 0, proc.stderr
    assert out1.read_bytes() == out2.read_bytes()
    # 소스가 스냅샷과 같으면 커밋된 2026-12-26 산출물과 바이트까지 같고, 바뀌었으면 재생성 payload 와 같아야 한다
    coupon_data, patch_pipeline, apps, meta = bab.load_sources(ROOT)
    payload = bab.build_banner_payload(bab.parse_as_of(REAL_BANNER_AS_OF), coupon_data, patch_pipeline, apps, source_meta=meta)
    assert bab.check_guardrails(payload) == []
    assert json.loads(out1.read_text(encoding="utf-8")) == payload
    committed = json.loads(BANNER_PATH.read_text(encoding="utf-8"))
    if committed["sources"] == payload["sources"]:
        assert out1.read_bytes() == BANNER_PATH.read_bytes()  # 커밋된 2026-12-26 산출물과 바이트까지 같음
    for name, before in (("coupon_js", HASHES_BEFORE["coupon_js"]), ("patch", HASHES_BEFORE["patch"]),
                         ("apps", HASHES_BEFORE["apps"])):
        path = {"coupon_js": COUPON_JS_PATH, "patch": PATCH_PATH, "apps": APPS_PATH}[name]
        assert sha(path) == before, name


def test_banner_output_independent_of_coupon_row_order(tmp_path):
    coupon_data, patch_pipeline, apps, _ = bab.load_sources(ROOT)
    shuffled = copy.deepcopy(coupon_data)
    random.Random(135).shuffle(shuffled["active"])
    random.Random(136).shuffle(shuffled["expired"])
    a = bab.build_banner_payload(BANNER_AS_OF, coupon_data, patch_pipeline, apps)
    b = bab.build_banner_payload(BANNER_AS_OF, shuffled, patch_pipeline, apps)
    assert a == b
