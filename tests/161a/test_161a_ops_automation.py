"""161-A 회귀 테스트 — Day 1~14 실트래픽 운영 자동화 (0건 검색어→시트 초안 · 주간 KPI 리포트).

    python3 -m pytest tests/161a/ -v

검증 층:
  1) scripts/export_zero_query_drafts.py — PII 35+ 패턴 차단/마스킹(과차단 0 포함),
     status=draft 강제, slug 정규화·기존 slug 중복 제외, CSV/JSON 양쪽 입력(analytics_day1.sql
     내보내기 형태 포함), missions 10열 헤더 일치(sheets.ts BASE_SHEET_COLUMNS · validate_missions_sheet),
     초안 셀 규격(필수 열·steps·verified_at·source_url), 리포트 PII 원문 0, CLI.
  2) scripts/weekly_kpi_digest.py — 14일 KST 재검색률 경계(당일 / +1일 / +14일 / +15일 / 관찰 미완료 /
     is_test / results<0), 임계치 경계(199/200 · 14.9%/15.0% · 200/15.0% → NOT_MET/HOLD · MET/READY),
     모수 부족 PENDING_DATA, 유입경로 6채널 비중, 마크다운 4부, CSV/JSON 입력, CLI.

실제 DB·시트에는 연결하지 않는다(로컬 파일 검증만 · 초안 전용).
"""
from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import export_zero_query_drafts as zq  # noqa: E402
import weekly_kpi_digest as wk  # noqa: E402
import kpi_report_125a as kpi125  # noqa: E402
import search_pii_guard as base_pii  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402

EXPORT_SCRIPT = SCRIPTS / "export_zero_query_drafts.py"
DIGEST_SCRIPT = SCRIPTS / "weekly_kpi_digest.py"
SHEETS_TS = ROOT / "nextjs-app" / "src" / "lib" / "sheets.ts"

D = date(2026, 12, 27)
AS_OF = "2026-12-27T16:00:00+09:00"

EXPECTED_10_COLUMNS = (
    "status", "slug", "title", "aliases", "next_action", "location_or_requirement",
    "steps", "game_version", "verified_at", "source_url",
)


# --------------------------------------------------------------------------- #
# 도우미
# --------------------------------------------------------------------------- #
def parse_tsv(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text), delimiter="\t"))


def ev(i, sid, at, results, q, game="tft", is_test=False):
    return {
        "id": i, "created_at": at, "session_id": sid, "query_norm": q,
        "results": results, "is_test": is_test, "game": game,
    }


def _browser_set(n, *, research=True, game="tft"):
    """브라우저 n 종 — 각자 관찰 완료 시드(12-01) + 창 안 0건(12-20) + 재검색(12-21)."""
    out = []
    for i in range(n):
        out.append(ev(f"s{i}", f"b{i}", "2026-12-01 10:00:00", 1, f"seed{i}", game))
        out.append(ev(f"z{i}", f"b{i}", "2026-12-20 10:00:00", 0, f"q{i}", game))
        if research:
            out.append(ev(f"r{i}", f"b{i}", "2026-12-21 10:00:00", 1, f"q{i}", game))
    return out


def _zero_volume(researched: int, denom: int = 1000, game="tft"):
    """denom 개 0건 이벤트(브라우저 500 · 각 2건) 중 researched 건만 재검색(다음 날)."""
    out = []
    n_browsers = denom // 2
    for i in range(n_browsers):
        out.append(ev(f"s{i}", f"b{i}", "2026-12-01 10:00:00", 1, f"seed{i}", game))
        out.append(ev(f"za{i}", f"b{i}", "2026-12-20 10:00:00", 0, f"qa{i}", game))
        out.append(ev(f"zb{i}", f"b{i}", "2026-12-20 11:00:00", 0, f"qb{i}", game))
    for i in range(min(researched, n_browsers)):
        out.append(ev(f"r{i}", f"b{i}", "2026-12-21 10:00:00", 1, f"qa{i}", game))
    return out


# =========================================================================== #
# 1) missions 10열 헤더 규격
# =========================================================================== #
class TestMissionsColumns:
    def test_columns_match_validate_and_sheets_ts(self):
        assert zq.COLUMNS == EXPECTED_10_COLUMNS
        assert tuple(vms.SHEET_COLUMNS) == EXPECTED_10_COLUMNS
        ts = SHEETS_TS.read_text(encoding="utf-8")
        m = re.search(r"BASE_SHEET_COLUMNS\s*=\s*\[(.*?)\]\s*as const", ts, re.S)
        assert m, "sheets.ts 의 BASE_SHEET_COLUMNS 를 찾지 못함"
        ts_columns = tuple(re.findall(r"\"([a-z0-9_]+)\"", m.group(1)))
        assert ts_columns == zq.COLUMNS

    def test_tsv_header_equals_10_columns(self):
        tsv = zq.render_tsv([])
        rows = parse_tsv(tsv)
        assert rows == [list(EXPECTED_10_COLUMNS)]
        assert tsv.endswith("\n")


# =========================================================================== #
# 2) PII 35+ 패턴 재필터링
# =========================================================================== #
PII_SAMPLES = [
    # 이메일
    "hong@naver.com",
    "HONG@NAVER.COM",
    "test.user+tag@example.co.kr",
    "hong＠naver.com",
    "ｈｏｎｇ＠ｎａｖｅｒ．ｃｏｍ",
    "메일 hong@naver.com",
    "hong [at] naver [dot] com",
    "mailto:hong@naver.com",
    "hong%40naver.com",
    # 전화
    "010-1234-5678",
    "01012345678",
    "010 1234 5678",
    "010.1234.5678",
    "010－1234－5678",
    "０１０-１２３４-５６７８",
    "02-123-4567",
    "031-123-4567",
    "1588-1234",
    "+82 10-1234-5678",
    "+82-10-1234-5678",
    "+1 (415) 555-2671",
    "(02) 123-4567",
    # 주민·외국인등록번호 · 여권 · 운전면허 · SSN
    "900101-1234567",
    "9001011234567",
    "900101 1234567",
    "９００１０１-１２３４５６７",
    "900101-5234567",
    "주민번호 900101-1234567",
    "M12345678",
    "11-22-123456-78",
    "123-45-6789",
    # 카드 · 계좌
    "4111-1111-1111-1111",
    "4111111111111111",
    "4111 1111 1111 1111",
    "5500-0000-0000-0004",
    "４１１１-１１１１-１１１１-１１１１",
    "3782-822463-10005",
    "cvc 123",
    "유효기간 12/28",
    "1234567890123",
    "1234-5678-9012-3456",
    "국민은행 110-123-456789",
    "계좌 110-123-456789",
    "IBAN DE89370400440532013000",
    "swift: KAKAOKRSE",
    # URL · URL 토큰
    "https://example.com",
    "http://naver.com/x?y=1",
    "www.naver.com",
    "WWW.NAVER.COM",
    "HTTPS://A.B",
    "문의 https://cafe.naver.com/abc",
    "discord.gg/abc123",
    "https://x.com/p?token=abc12345",
    "https://a.com/login?email=hong@naver.com",
    "https://user:pass@example.com/x",
    "op.gg/summoners/kr",
    # IP · MAC
    "192.168.0.1",
    "10.0.0.1:8080",
    "2001:0db8:85a3:0000:0000:8a2e:0370:7334",
    "fe80::1",
    "아이피 192.168.0.1",
    "aa:bb:cc:dd:ee:ff",
    # API 키 · 비밀 토큰
    "sk-abcdefghijklmnopqrstuvwxyz123456",
    "AIzaSyA1234567890abcdefghijklmnopqrs",
    "ghp_abcdefghijklmnopqrstuvwxyz1234567890",
    "AKIAIOSFODNN7EXAMPLE",
    "xoxb-1234567890-abcdefghij",
    "sk_live_abcdefghij123456",
    "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmnop",
    "Bearer abcdefghijk12345",
    "-----BEGIN RSA PRIVATE KEY-----",
    "api_key=abcdefgh12345678",
    # 비밀번호
    "password: hunter2",
    "pwd=1234",
    "비밀번호: 123456",
    "passwd: qwerty",
    # 생년월일
    "생일 1995-01-06",
    "생일 950106",
    "19950106",
    "birthday 1990-05-05",
    "생일 1995년 1월 6일",
]

NORMAL_QUERIES = [
    "실버 팰리스", "실버팰리스", "ㅅㅂㅍㄹㅅ", "ㅍㅋㅁ", "10M1NTRNR",
    "LoL 26.24", "TFT 19.2", "증강3택", "원신 7.3", "활력240", "메이플",
    "보석건틀릿", "2026-12-25", "디아4 시즌10", "명조", "스타레일 4.8",
    "LoL 26.24 패치", "tft 14.9 패치", "원신 5.3 업데이트", "명조 등급표",
    "실버 팰리스 강당 금고", "아르카 리브", "메이플 스토리", "tft 시즌 15",
    "롤 26.24", "디아4 2.4 패치", "활력 240", "포켓몬 챔피언스", "금고 비밀번호",
    "성능 개선 패치노트",
]


class TestPiiPatterns:
    def test_35_plus_patterns_and_category_coverage(self):
        assert zq.PII_PATTERN_COUNT >= 35
        assert zq.PII_PATTERN_COUNT == len(base_pii.PII_PATTERNS) + len(zq.EXTENDED_PII_PATTERNS)
        assert zq.PII_PATTERN_COUNT == len(zq.PII_PATTERN_NAMES)
        assert len(set(zq.PII_PATTERN_NAMES)) == len(zq.PII_PATTERN_NAMES), "패턴 이름 중복"
        kinds = set(zq.PII_KINDS)
        for required in ("email", "phone", "rrn", "foreigner_id", "card", "account",
                         "url", "url_token", "ip", "api_key", "password", "birthdate"):
            assert required in kinds, f"PII 카테고리 누락: {required}"

    @pytest.mark.parametrize("sample", PII_SAMPLES)
    def test_pii_sample_detected_and_masked(self, sample):
        kinds = zq.detect_pii(sample)
        assert kinds, f"PII 미탐지: {sample!r}"
        assert zq.pii_pattern_names(sample), f"패턴 이름 미기록: {sample!r}"
        masked = zq.mask_query(sample)
        assert "[PII:" in masked
        assert zq.detect_pii(masked) == [], f"마스킹 뒤 PII 잔존: {sample!r} → {masked!r}"

    @pytest.mark.parametrize("query", NORMAL_QUERIES)
    def test_normal_game_queries_not_overblocked(self, query):
        assert zq.detect_pii(query) == [], f"정상 검색어 과차단: {query!r}"
        assert zq.pii_pattern_names(query) == []
        assert zq.mask_query(query) == query

    def test_pii_checked_before_80_char_truncation(self):
        long_pii = "a" * 75 + "@example.com"  # 80자 밖에 이메일 꼬리가 걸린다
        assert zq.detect_pii(long_pii)
        built = zq.build_drafts([{"query_norm": long_pii, "zero_results": 2}], as_of=AS_OF)
        assert built["report"]["summary"]["excluded_pii"] == 1
        assert built["report"]["summary"]["draft_rows"] == 0

    def test_pii_rows_excluded_and_raw_text_not_in_report(self):
        raw_secret_email = "hong@naver.com"
        raw_secret_phone = "010-9999-8888"
        rows = [
            {"query_norm": raw_secret_email, "zero_results": 3},
            {"query_norm": f"연락 {raw_secret_phone}", "zero_results": 2},
            {"query_norm": "900101-1234567", "zero_results": 4},
            {"query_norm": "sk-abcdefghijklmnopqrstuvwxyz123456", "zero_results": 1},
            {"query_norm": "생일 1995-01-06", "zero_results": 1},
            {"query_norm": "명조 등급표", "zero_results": 5},
        ]
        built = zq.build_drafts(rows, as_of=AS_OF, input_name="x.json", input_format="json-list")
        report = built["report"]
        assert report["summary"]["excluded_pii"] == 5
        assert report["summary"]["draft_rows"] == 1
        assert report["pii"]["detected_rows"] == 5
        assert report["pii"]["pattern_count"] >= 35
        for kind in ("email", "phone", "rrn", "api_key", "birthdate"):
            assert report["pii"]["by_kind"].get(kind, 0) >= 1, kind
        assert report["pii"]["by_pattern"]
        assert report["pii"]["raw_text_in_report"] is False
        blob = json.dumps(report, ensure_ascii=False)
        for raw in (raw_secret_email, raw_secret_phone, "900101-1234567",
                    "sk-abcdefghijklmnopqrstuvwxyz123456", "1995-01-06"):
            assert raw not in blob, f"PII 원문이 리포트에 남음: {raw!r}"
        tsv = zq.render_tsv(built["sheet_rows"])
        for raw in (raw_secret_email, raw_secret_phone, "900101-1234567"):
            assert raw not in tsv
        assert [d["term"] for d in report["drafts"]] == ["명조 등급표"]
        assert all("[PII:" in p for p in report["pii"]["masked_previews"])

    def test_pii_mask_mode_masks_span_and_keeps_meaningful_remainder(self):
        rows = [
            {"query_norm": "연락 010-9999-8888 문의", "zero_results": 2},
            {"query_norm": "hong@naver.com", "zero_results": 3},  # 남는 글자 없음 → 제외
            {"query_norm": "명조 등급표", "zero_results": 4},
        ]
        built = zq.build_drafts(rows, as_of=AS_OF, pii_mode="mask")
        summary = built["report"]["summary"]
        assert summary["excluded_pii"] == 2
        assert summary["masked_rows_kept"] == 1
        assert summary["draft_rows"] == 2
        terms = [d["term"] for d in built["report"]["drafts"]]
        assert any("[PII:phone]" in t for t in terms), terms
        blob = json.dumps(built["report"], ensure_ascii=False) + zq.render_tsv(built["sheet_rows"])
        assert "010-9999-8888" not in blob
        assert "hong@naver.com" not in blob
        assert built["guardrail_problems"] == []
        assert built["validation_problems"] == []


# =========================================================================== #
# 3) 초안 규칙 — status=draft 강제 · slug 정규화 · 중복 제거 · 10열 규격
# =========================================================================== #
class TestDraftRules:
    def test_status_forced_draft_even_if_input_says_published(self):
        rows = [
            {"query_norm": "명조 등급표", "zero_results": 5, "status": "published"},
            {"query_norm": "tft 증강 티어", "zero_results": 3, "status": "live"},
            {"query_norm": "원신 티어표", "zero_results": 2, "status": "released"},
        ]
        built = zq.build_drafts(rows, as_of=AS_OF)
        assert built["report"]["summary"]["draft_rows"] == 3
        assert all(r["status"] == "draft" for r in built["sheet_rows"])
        assert all(d["status"] == "draft" for d in built["report"]["drafts"])
        assert built["report"]["status"] == "draft"
        assert built["report"]["auto_publish"] is False
        assert built["report"]["guardrails"]["forbidden_statuses"] == ["published", "live", "released"]
        assert built["guardrail_problems"] == []

    def test_slug_normalized_deterministic_and_pattern_valid(self):
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", zq.make_slug("명조등급표", "lol"))
        s1 = zq.make_slug("명조등급표", "TFT 시즌!")
        s2 = zq.make_slug("명조등급표", "TFT 시즌!")
        assert s1 == s2
        assert s1.startswith("zero-draft-tft-")
        assert ".." not in s1 and " " not in s1 and s1 == s1.lower()
        # 한국어 허브는 영문 토큰이 안 나오므로 query 로 떨어진다
        assert zq.make_slug("명조등급표", "원신").startswith("zero-draft-query-")
        assert zq.make_slug("명조등급표") != zq.make_slug("tft증강")
        # hub 영문은 slug 에 그대로
        built = zq.build_drafts([{"query_norm": "lol 탱커 추천", "zero_results": 3, "hub": "lol"}], as_of=AS_OF)
        slug = built["report"]["drafts"][0]["slug"]
        assert slug.startswith("zero-draft-lol-")
        assert re.fullmatch(r"zero-draft-lol-[0-9a-f]{8}", slug)

    def test_existing_slugs_excluded_txt_csv_json_and_literal(self, tmp_path):
        term = "명조 등급표"
        slug = zq.make_slug(zq.term_key_of(term))
        rows = [
            {"query_norm": term, "zero_results": 5},
            {"query_norm": "tft 증강 티어", "zero_results": 3},
        ]
        # txt
        txt = tmp_path / "existing.txt"
        txt.write_text(f"# comment\n{slug}\nother-slug\n", encoding="utf-8")
        assert zq.load_existing_slugs(str(txt)) == [slug, "other-slug"]
        # csv (slug 열)
        csv_file = tmp_path / "existing.csv"
        csv_file.write_text(f"slug,title\n{slug},x\n", encoding="utf-8")
        assert zq.load_existing_slugs(str(csv_file)) == [slug]
        # json 목록
        js = tmp_path / "existing.json"
        js.write_text(json.dumps({"slugs": [slug]}), encoding="utf-8")
        assert zq.load_existing_slugs(str(js)) == [slug]
        # 쉼표 목록
        assert zq.load_existing_slugs(f"{slug}, another") == [slug, "another"]

        for existing in (zq.load_existing_slugs(str(txt)), [slug], [slug.upper()]):
            built = zq.build_drafts(rows, existing_slugs=existing, as_of=AS_OF)
            assert built["report"]["summary"]["excluded_existing_slug"] == 1
            assert built["report"]["summary"]["draft_rows"] == 1
            assert all(d["slug"] != slug for d in built["report"]["drafts"])

    def test_duplicate_terms_merged_and_counts_summed(self):
        rows = [
            {"query_norm": "명조 등급표", "zero_results": 3},
            {"query_norm": "명조등급표", "zero_results": 2},   # 구두점 제거 키 동일
            {"query_norm": "명조 등급표", "zero_results": 4},   # 같은 검색어
            {"query_norm": "TFT 증강 티어", "zero_results": 1},
        ]
        built = zq.build_drafts(rows, as_of=AS_OF)
        s = built["report"]["summary"]
        assert s["duplicates_merged"] == 2
        assert s["draft_rows"] == 2
        drafts = built["report"]["drafts"]
        assert drafts[0]["term"] == "명조 등급표"
        assert drafts[0]["zero_count"] == 9  # 3 + 2 + 4
        assert drafts[1]["zero_count"] == 1
        # 결정적 정렬 — 빈도 내림차순
        assert [d["zero_count"] for d in drafts] == [9, 1]

    def test_filters_invalid_single_char_is_test(self):
        rows = [
            {"query_norm": "", "zero_results": 3},
            {"query_norm": "   ", "zero_results": 2},
            {"query_norm": "명조", "zero_results": 0},
            {"query_norm": "명조", "zero_results": "abc"},
            {"query_norm": "a", "zero_results": 2},
            {"query_norm": "ㅁ", "zero_results": 4},
            {"query_norm": "테스트 검색", "zero_results": 5, "is_test": "true"},
            {"query_norm": "정상 검색어", "zero_results": 2},
        ]
        built = zq.build_drafts(rows, as_of=AS_OF)
        s = built["report"]["summary"]
        assert s["input_rows"] == 8
        assert s["excluded_invalid"] == 4
        assert s["excluded_single_char"] == 2
        assert s["excluded_is_test"] == 1
        assert s["draft_rows"] == 1
        assert built["report"]["drafts"][0]["term"] == "정상 검색어"

    def test_draft_10col_row_shape_and_honest_placeholders(self):
        built = zq.build_drafts(
            [{"query_norm": "명조 등급표", "zero_results": 5, "hub": "wuwa",
              "source_url": "javascript:alert(1)", "aliases": "명조 티어|명조 등급표|메일 hong@naver.com"}],
            as_of=AS_OF,
        )
        logical = built["sheet_rows"][0]
        required_cols = [c for c in EXPECTED_10_COLUMNS if c != "source_url"]
        assert all(c in logical for c in required_cols)
        assert "source_url" not in logical  # 잘못된 URL 은 싣지 않는다
        assert logical["status"] == "draft"
        assert logical["title"] == "명조 등급표 가이드"
        assert logical["aliases"][0] == "명조 등급표"
        assert "명조 티어" in logical["aliases"]
        assert "메일 hong@naver.com" not in logical["aliases"]
        assert logical["next_action"] == zq.DRAFT_NEXT_ACTION
        assert logical["location_or_requirement"] == zq.DRAFT_LOCATION
        assert logical["game_version"] == "미정"
        assert logical["verified_at"] == "2026-12-27"
        assert len(logical["steps"]) == 3
        assert all(isinstance(s, str) and s.strip() for s in logical["steps"])
        assert built["validation_problems"] == []
        assert built["guardrail_problems"] == []

        # 유효한 source_url 은 그대로 싣는다
        built2 = zq.build_drafts(
            [{"query_norm": "tft 증강 티어", "zero_results": 1,
              "source_url": "https://example.com/official"}],
            as_of=AS_OF,
        )
        assert built2["sheet_rows"][0]["source_url"] == "https://example.com/official"

    def test_tsv_serialization_roundtrip_and_validation(self, tmp_path):
        rows = [
            {"query_norm": "명조 등급표", "zero_results": 5, "hub": "wuwa"},
            {"query_norm": "TFT 증강 티어", "zero_results": 3, "aliases": "tft 증강|증강체 티어"},
        ]
        built = zq.build_drafts(rows, as_of=AS_OF)
        tsv = zq.render_tsv(built["sheet_rows"])
        parsed = parse_tsv(tsv)
        assert parsed[0] == list(EXPECTED_10_COLUMNS)
        assert len(parsed) == 3
        for row in parsed[1:]:
            assert len(row) == 10
            cells = dict(zip(EXPECTED_10_COLUMNS, row))
            assert cells["status"] == "draft"
            decoded = vms.from_sheet_row(cells)
            assert isinstance(decoded["steps"], list) and len(decoded["steps"]) == 3
            assert isinstance(decoded["aliases"], list) and decoded["aliases"]
        # RFC 4180 — 줄바꿈 든 셀은 큰따옴표로 감싼다
        assert '"' in tsv
        # 시트 규칙 검증기(10열)로도 문제 0
        logical = [vms.from_sheet_row(dict(zip(EXPECTED_10_COLUMNS, r))) for r in parsed[1:]]
        assert vms.validate_rows(logical, require_category=False) == []
        # 왕복 무손실
        for original, back in zip(built["sheet_rows"], logical):
            assert vms.from_sheet_row(vms.to_sheet_row(original)) == original

    def test_limit_option(self):
        rows = [{"query_norm": f"검색어 {i}", "zero_results": 10 - i} for i in range(5)]
        built = zq.build_drafts(rows, as_of=AS_OF, limit=2)
        assert built["report"]["summary"]["draft_rows"] == 2
        assert built["report"]["summary"]["truncated_by_limit"] == 3
        assert built["report"]["drafts"][0]["zero_count"] == 10


# =========================================================================== #
# 4) 입력 형식 — CSV/JSON (analytics_day1.sql 내보내기 포함)
# =========================================================================== #
class TestInputFormats:
    def test_json_flat_list(self, tmp_path):
        p = tmp_path / "flat.json"
        p.write_text(json.dumps([
            {"query_norm": "명조 등급표", "zero_results": 5, "n": 7, "zero_rate_pct": 71.43,
             "last_kst": "2026-12-26 10:00:00", "zero_then_researched": False, "rank": 1},
            {"query_norm": "tft 증강 티어", "zero_results": 2, "rank": 2},
        ], ensure_ascii=False), encoding="utf-8")
        rows, kind = zq.load_input(p)
        assert len(rows) == 2
        built = zq.build_drafts(rows, as_of=AS_OF, input_format=kind)
        assert built["report"]["summary"]["draft_rows"] == 2

    def test_json_sql_export_shape_filters_section(self, tmp_path):
        payload = [
            {"section": "1_daily_uv_pv", "row_no": 1,
             "data": {"kst_date": "2026-12-27", "pv": 10, "uv": 5}},
            {"section": "4_zero_result_queries", "row_no": 1,
             "data": {"rank": 1, "query_norm": "명조 등급표", "n": 7, "zero_results": 5,
                      "zero_rate_pct": 71.43, "last_kst": "2026-12-26 10:00:00",
                      "zero_then_researched": False}},
            {"section": "4_zero_result_queries", "row_no": 2,
             "data": {"rank": 2, "query_norm": "tft 증강 티어", "n": 3, "zero_results": 2}},
            {"section": "2_referrer_channels", "row_no": 1, "data": {"channel": "google"}},
        ]
        p = tmp_path / "sql_export.json"
        p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        rows, kind = zq.load_input(p)
        assert kind == "json-list"
        assert [r["query_norm"] for r in rows] == ["명조 등급표", "tft 증강 티어"]
        built = zq.build_drafts(rows, as_of=AS_OF)
        assert built["report"]["summary"]["draft_rows"] == 2
        assert built["report"]["drafts"][0]["zero_count"] == 5

    def test_json_object_variants(self, tmp_path):
        for key in ("4_zero_result_queries", "rows", "data"):
            p = tmp_path / f"obj_{key}.json"
            p.write_text(json.dumps({key: [{"query_norm": "명조 등급표", "zero_results": 3}]},
                                    ensure_ascii=False), encoding="utf-8")
            rows, _kind = zq.load_input(p)
            assert len(rows) == 1, key
            assert rows[0]["query_norm"] == "명조 등급표"

    def test_csv_flat_with_bom(self, tmp_path):
        p = tmp_path / "flat.csv"
        p.write_text(
            "\ufeffrank,query_norm,n,zero_results,zero_rate_pct,last_kst,zero_then_researched\n"
            "1,명조 등급표,7,5,71.43,2026-12-26 10:00:00,false\n"
            "2,tft 증강 티어,3,2,66.67,2026-12-25 09:00:00,true\n",
            encoding="utf-8",
        )
        rows, kind = zq.load_input(p)
        assert kind == "csv"
        assert len(rows) == 2
        assert rows[0]["query_norm"] == "명조 등급표"
        built = zq.build_drafts(rows, as_of=AS_OF, input_format=kind)
        assert built["report"]["summary"]["draft_rows"] == 2
        assert built["report"]["drafts"][0]["zero_count"] == 5

    def test_csv_sql_export_shape_with_section_and_json_data(self, tmp_path):
        p = tmp_path / "sql_export.csv"
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["section", "row_no", "data"])
        writer.writerow(["1_daily_uv_pv", 1, json.dumps({"kst_date": "2026-12-27", "pv": 0})])
        writer.writerow(["4_zero_result_queries", 1,
                         json.dumps({"rank": 1, "query_norm": "명조 등급표", "zero_results": 4})])
        writer.writerow(["4_zero_result_queries", 2,
                         json.dumps({"rank": 2, "query_norm": "tft 증강 티어", "zero_results": 2})])
        p.write_text(buf.getvalue(), encoding="utf-8")
        rows, kind = zq.load_input(p)
        assert kind == "csv"
        assert [r["query_norm"] for r in rows] == ["명조 등급표", "tft 증강 티어"]
        built = zq.build_drafts(rows, as_of=AS_OF)
        assert built["report"]["summary"]["draft_rows"] == 2

    def test_csv_and_json_inputs_give_identical_drafts(self, tmp_path):
        records = [
            {"query_norm": "명조 등급표", "zero_results": 5, "hub": "wuwa"},
            {"query_norm": "tft 증강 티어", "zero_results": 2},
        ]
        js = tmp_path / "in.json"
        js.write_text(json.dumps({"rows": records}, ensure_ascii=False), encoding="utf-8")
        cs = tmp_path / "in.csv"
        with cs.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["query_norm", "zero_results", "hub"])
            w.writeheader()
            for r in records:
                w.writerow(r)
        a = zq.build_drafts(zq.load_input(js)[0], as_of=AS_OF)
        b = zq.build_drafts(zq.load_input(cs)[0], as_of=AS_OF)
        assert zq.render_tsv(a["sheet_rows"]) == zq.render_tsv(b["sheet_rows"])
        assert a["report"]["drafts"] == b["report"]["drafts"]


# =========================================================================== #
# 5) export CLI · 스캔 키워드 가드
# =========================================================================== #
class TestExportCli:
    def test_cli_end_to_end(self, tmp_path):
        inp = tmp_path / "zero.json"
        inp.write_text(json.dumps({
            "4_zero_result_queries": [
                {"query_norm": "명조 등급표", "zero_results": 5},
                {"query_norm": "hong@naver.com", "zero_results": 3},
                {"query_norm": "tft 증강 티어", "zero_results": 2},
            ]
        }, ensure_ascii=False), encoding="utf-8")
        existing = tmp_path / "existing.txt"
        existing.write_text(zq.make_slug(zq.term_key_of("tft 증강 티어")) + "\n", encoding="utf-8")
        out_tsv = tmp_path / "out" / "drafts.tsv"
        out_rep = tmp_path / "out" / "report.json"
        proc = subprocess.run(
            [sys.executable, str(EXPORT_SCRIPT), "--input", str(inp),
             "--existing-slugs", str(existing), "--output", str(out_tsv),
             "--report", str(out_rep), "--as-of", AS_OF, "--strict"],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        assert proc.returncode == 0, proc.stderr
        assert out_tsv.is_file() and out_rep.is_file()
        parsed = parse_tsv(out_tsv.read_text(encoding="utf-8"))
        assert parsed[0] == list(EXPECTED_10_COLUMNS)
        assert len(parsed) == 2  # 헤더 + 초안 1
        assert parsed[1][0] == "draft"
        report = json.loads(out_rep.read_text(encoding="utf-8"))
        assert report["summary"]["draft_rows"] == 1
        assert report["summary"]["excluded_pii"] == 1
        assert report["summary"]["excluded_existing_slug"] == 1
        assert "hong@naver.com" not in out_tsv.read_text(encoding="utf-8")
        assert "hong@naver.com" not in out_rep.read_text(encoding="utf-8")
        assert "[161-A]" in proc.stdout

    def test_cli_prints_tsv_to_stdout_without_output(self, tmp_path):
        inp = tmp_path / "zero.json"
        inp.write_text(json.dumps([{"query_norm": "명조 등급표", "zero_results": 5}],
                                  ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(EXPORT_SCRIPT), "--input", str(inp), "--as-of", AS_OF],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.splitlines()[0] == "\t".join(EXPECTED_10_COLUMNS)

    def test_cli_missing_input_returns_2(self, tmp_path):
        proc = subprocess.run(
            [sys.executable, str(EXPORT_SCRIPT), "--input", str(tmp_path / "nope.json")],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        assert proc.returncode == 2
        assert "error" in proc.stderr

    def test_new_scripts_do_not_add_scanned_repo_keywords(self):
        # tests/113a 스냅샷(저장소 참조 수)을 깨지 않도록 — 새 스크립트에 금지 문자열이 없어야 한다
        for path in (EXPORT_SCRIPT, DIGEST_SCRIPT):
            text = path.read_text(encoding="utf-8").lower()
            assert "supabase" not in text, path.name
            assert "postgres" not in text, path.name
            assert "sheets.googleapis" not in text, path.name


# =========================================================================== #
# 6) 주간 KPI 다이제스트 — 14일 KST 경계
# =========================================================================== #
class TestKpi14DayBoundaries:
    def test_boundary_scenario_day0_plus1_plus14_plus15_incomplete_is_test(self):
        events = [
            ev("seed", "bA", "2026-12-01 10:00:00", 3, "시드"),
            # 0일(당일) 재검색 → 제외
            ev("z1", "bA", "2026-12-15 10:00:00", 0, "당일검색"),
            ev("r1", "bA", "2026-12-15 23:59:59", 2, "당일검색"),
            # +1일 00:00:00 → 인정
            ev("z2", "bA", "2026-12-16 12:00:00", 0, "플러스원"),
            ev("r2", "bA", "2026-12-17 00:00:00", 2, "플러스원"),
            # +14일 23:59:59 → 인정 (zero_date 12-14 → hi 12-29 00:00)
            ev("z3", "bA", "2026-12-14 00:00:00", 0, "플러스십사"),
            ev("r3", "bA", "2026-12-28 23:59:59", 2, "플러스십사"),
            # +15일 00:00:00 → 제외
            ev("z4", "bA", "2026-12-14 09:00:00", 0, "플러스십오"),
            ev("r4", "bA", "2026-12-29 00:00:00", 2, "플러스십오"),
            # 관찰 미완료(first_seen 12-20 > D-14=12-13) → 분모 분리
            ev("z5", "bNew", "2026-12-20 10:00:00", 0, "미완료검색"),
            ev("r5", "bNew", "2026-12-21 10:00:00", 2, "미완료검색"),
            # is_test=true → 제외
            ev("z6", "bA", "2026-12-18 10:00:00", 0, "테스트0건", is_test=True),
            ev("z7", "bA", "2026-12-18 11:00:00", 0, "테스트재검색"),
            ev("r6", "bA", "2026-12-19 11:00:00", 2, "테스트재검색", is_test=True),
            # results<0 unknown → 제외
            ev("z8", "bA", "2026-12-18 12:00:00", 0, "음수재검색"),
            ev("r7", "bA", "2026-12-19 12:00:00", -1, "음수재검색"),
            ev("u1", "bA", "2026-12-19 13:00:00", -1, "로딩검색"),
        ]
        digest = wk.build_digest(events, [], as_of=AS_OF)
        rep = digest["games"]["tft"]["research_rate_14d_pct"]
        assert rep["zero_result_events"] == 6
        assert rep["researched_events"] == 2
        assert rep["value"] == 33.33
        assert rep["verdict"] == wk.MET
        assert rep["excluded_incomplete_events"] == 1
        assert rep["incomplete_browsers"] == 1
        assert rep["unknown_results_events"] == 2
        assert rep["test_events_excluded"] == 2

        # kpi_report_125a 순수 함수와 동일 결과 (경계 로직 일관성)
        ref = kpi125.compute_research_rate(events, D)
        assert (ref["zero_result_events"], ref["researched_events"],
                ref["researched_rate_14d_pct"]) == (6, 2, 33.33)

    def test_incomplete_browser_separated_not_in_denominator(self):
        events = [
            ev("z1", "bNew", "2026-12-20 10:00:00", 0, "미완료검색"),
            ev("r1", "bNew", "2026-12-21 10:00:00", 2, "미완료검색"),
        ]
        rep = wk.build_digest(events, [], as_of=AS_OF)["games"]["tft"]["research_rate_14d_pct"]
        assert rep["zero_result_events"] == 0
        assert rep["value"] is None
        assert rep["verdict"] == wk.PENDING_DATA
        assert rep["excluded_incomplete_events"] == 1
        assert rep["incomplete_browsers"] == 1

    def test_is_test_excluded_from_first_browsers_and_rate(self):
        events = [ev(f"t{i}", f"tb{i}", "2026-12-20 10:00:00", 0, f"q{i}", is_test=True) for i in range(250)]
        digest = wk.build_digest(events, [], as_of=AS_OF)
        g = digest["games"]["tft"]
        assert g["first_search_browsers"]["value"] is None
        assert g["first_search_browsers"]["verdict"] == wk.PENDING_DATA
        assert g["research_rate_14d_pct"]["test_events_excluded"] == 250
        assert g["research_rate_14d_pct"]["verdict"] == wk.PENDING_DATA
        assert g["stage2"]["verdict"] == wk.PENDING_DATA

    def test_window_boundary_events_outside_window_excluded(self):
        # 창 = [12-14 00:00, 12-28 00:00) KST
        events = [
            ev("a", "b1", "2026-12-13 23:59:59", 1, "밖-전날"),   # 창 밖
            ev("b", "b2", "2026-12-14 00:00:00", 1, "경계-시작"),  # 창 안
            ev("c", "b3", "2026-12-27 23:59:59", 1, "경계-끝"),   # 창 안
            ev("d", "b4", "2026-12-28 00:00:00", 1, "밖-다음날"),  # 창 밖
        ]
        digest = wk.build_digest(events, [], as_of=AS_OF)
        g = digest["games"]["tft"]
        assert g["first_search_browsers"]["value"] == 2
        assert g["events_in_window_valid"] == 2


# =========================================================================== #
# 7) 임계치 경계 — 199/200 · 14.9%/15.0% · 200/15.0%
# =========================================================================== #
class TestThresholdBoundaries:
    def test_metric_verdict_units(self):
        assert wk.verdict_for_browsers(199) == wk.NOT_MET
        assert wk.verdict_for_browsers(200) == wk.MET
        assert wk.verdict_for_browsers(None) == wk.PENDING_DATA
        assert wk.verdict_for_browsers(0, measured=False) == wk.PENDING_DATA
        assert wk.verdict_for_rate(14.9, 1000) == wk.NOT_MET
        assert wk.verdict_for_rate(15.0, 1000) == wk.MET
        assert wk.verdict_for_rate(14.99, 1000) == wk.NOT_MET
        assert wk.verdict_for_rate(None, 0) == wk.PENDING_DATA
        assert wk.verdict_for_rate(None, 5) == wk.PENDING_DATA
        assert wk.verdict_for_rate(100.0, 0) == wk.PENDING_DATA
        assert wk.overall_stage2_verdict(wk.NOT_MET, wk.MET) == wk.HOLD
        assert wk.overall_stage2_verdict(wk.MET, wk.NOT_MET) == wk.HOLD
        assert wk.overall_stage2_verdict(wk.NOT_MET, wk.PENDING_DATA) == wk.HOLD
        assert wk.overall_stage2_verdict(wk.MET, wk.PENDING_DATA) == wk.PENDING_DATA
        assert wk.overall_stage2_verdict(wk.PENDING_DATA, wk.PENDING_DATA) == wk.PENDING_DATA
        assert wk.overall_stage2_verdict(wk.MET, wk.MET) == wk.READY

    def test_199_browsers_not_met_and_hold(self):
        digest = wk.build_digest(_browser_set(199), [], as_of=AS_OF)
        g = digest["games"]["tft"]
        assert g["first_search_browsers"]["value"] == 199
        assert g["first_search_browsers"]["verdict"] == wk.NOT_MET
        assert g["research_rate_14d_pct"]["value"] == 100.0
        assert g["research_rate_14d_pct"]["verdict"] == wk.MET
        assert g["stage2"]["verdict"] == wk.HOLD
        assert g["stage2"]["ugc_lfg_ready"] is False

    def test_200_browsers_met_but_rate_pending_is_pending_data(self):
        # 200 브라우저가 창 안에 검색(results=1)은 했지만 0건 이벤트가 없음 → KPI② 모수 부족
        events = []
        for i in range(200):
            events.append(ev(f"s{i}", f"b{i}", "2026-12-20 10:00:00", 2, f"q{i}"))
        digest = wk.build_digest(events, [], as_of=AS_OF)
        g = digest["games"]["tft"]
        assert g["first_search_browsers"]["value"] == 200
        assert g["first_search_browsers"]["verdict"] == wk.MET
        assert g["research_rate_14d_pct"]["zero_result_events"] == 0
        assert g["research_rate_14d_pct"]["value"] is None
        assert g["research_rate_14d_pct"]["verdict"] == wk.PENDING_DATA
        assert g["stage2"]["verdict"] == wk.PENDING_DATA

    def test_200_browsers_and_15_percent_rate_is_ready(self):
        # 200 브라우저 · 200 0건 이벤트 중 30 재검색 = 15.0% → 200/15.0% READY
        events = _browser_set(200, research=False)
        for i in range(30):
            events.append(ev(f"r{i}", f"b{i}", "2026-12-21 10:00:00", 1, f"q{i}"))
        digest = wk.build_digest(events, [], as_of=AS_OF)
        g = digest["games"]["tft"]
        assert g["first_search_browsers"]["value"] == 200
        assert g["first_search_browsers"]["verdict"] == wk.MET
        assert g["research_rate_14d_pct"]["zero_result_events"] == 200
        assert g["research_rate_14d_pct"]["researched_events"] == 30
        assert g["research_rate_14d_pct"]["value"] == 15.0
        assert g["research_rate_14d_pct"]["verdict"] == wk.MET
        assert g["stage2"]["verdict"] == wk.READY
        assert digest["stage2"]["ready"] == ["tft"]

    def test_149_percent_rate_not_met_and_hold(self):
        digest = wk.build_digest(_zero_volume(149, 1000), [], as_of=AS_OF)
        g = digest["games"]["tft"]
        assert g["first_search_browsers"]["verdict"] == wk.MET  # 500 >= 200
        assert g["research_rate_14d_pct"]["zero_result_events"] == 1000
        assert g["research_rate_14d_pct"]["researched_events"] == 149
        assert g["research_rate_14d_pct"]["value"] == 14.9
        assert g["research_rate_14d_pct"]["verdict"] == wk.NOT_MET
        assert g["stage2"]["verdict"] == wk.HOLD

    def test_150_percent_rate_met_and_ready(self):
        digest = wk.build_digest(_zero_volume(150, 1000), [], as_of=AS_OF)
        g = digest["games"]["tft"]
        assert g["research_rate_14d_pct"]["value"] == 15.0
        assert g["research_rate_14d_pct"]["verdict"] == wk.MET
        assert g["stage2"]["verdict"] == wk.READY

    def test_199_browsers_with_15_percent_rate_still_hold(self):
        # 199 브라우저 · 199 0건 이벤트 중 30 재검색 = 15.08% MET → 그래도 199 라 HOLD
        events = _browser_set(199, research=False)
        for i in range(30):
            events.append(ev(f"r{i}", f"b{i}", "2026-12-21 10:00:00", 1, f"q{i}"))
        digest = wk.build_digest(events, [], as_of=AS_OF)
        g = digest["games"]["tft"]
        assert g["first_search_browsers"]["value"] == 199
        assert g["first_search_browsers"]["verdict"] == wk.NOT_MET
        assert g["research_rate_14d_pct"]["verdict"] == wk.MET
        assert g["stage2"]["verdict"] == wk.HOLD

    def test_empty_input_all_pending_data(self):
        digest = wk.build_digest([], [], as_of=AS_OF, games=["tft", "lol"])
        assert set(digest["games"]) == {"tft", "lol"}
        for slug in ("tft", "lol"):
            g = digest["games"][slug]
            assert g["first_search_browsers"]["value"] is None
            assert g["first_search_browsers"]["verdict"] == wk.PENDING_DATA
            assert g["research_rate_14d_pct"]["value"] is None
            assert g["research_rate_14d_pct"]["verdict"] == wk.PENDING_DATA
            assert g["stage2"]["verdict"] == wk.PENDING_DATA
        assert digest["stage2"]["ready"] == []
        md = wk.render_markdown(digest)
        assert "PENDING_DATA" in md

    def test_unattributed_events_grouped_and_labelled(self):
        events = [{
            "id": "a1", "created_at": "2026-12-20 10:00:00", "session_id": "b1",
            "query_norm": "명조", "results": 1, "is_test": False,
        }]
        digest = wk.build_digest(events, [], as_of=AS_OF)
        assert "unattributed" in digest["games"]
        assert digest["games"]["unattributed"]["label"] == "(게임 미지정)"
        assert any("unattributed" in note for note in digest["notes"])


# =========================================================================== #
# 8) 유입경로 비중
# =========================================================================== #
class TestChannels:
    def test_classify_channel_order(self):
        assert wk.classify_channel({"utm_source": "newsletter", "referrer_host": "google.com"}) == "utm"
        assert wk.classify_channel({"utm_medium": "email", "referrer_host": None}) == "utm"
        assert wk.classify_channel({"referrer_host": None}) == "direct"
        assert wk.classify_channel({"referrer_host": "(none)"}) == "direct"
        assert wk.classify_channel({"referrer_host": "goldmir-95.github.io"}) == "internal"
        assert wk.classify_channel({"referrer_host": "internal"}) == "internal"
        assert wk.classify_channel({"referrer_host": "www.google.com"}) == "google"
        assert wk.classify_channel({"referrer_host": "search.naver.com"}) == "naver"
        assert wk.classify_channel({"referrer_host": "www.dcinside.com"}) == "dcinside"
        assert wk.classify_channel({"referrer_host": "arca.live"}) == "arca_live"
        assert wk.classify_channel({"referrer_host": "m.arca.live"}) == "arca_live"
        assert wk.classify_channel({"referrer_host": "blog.example.org"}) == "other"

    def test_channel_shares_window_and_is_test(self):
        views = [
            {"created_at": "2026-12-20 10:00:00", "browser_id": "b1", "referrer_host": "www.google.com"},
            {"created_at": "2026-12-20 10:01:00", "browser_id": "b2", "referrer_host": "search.naver.com"},
            {"created_at": "2026-12-20 10:02:00", "browser_id": "b3", "referrer_host": "www.dcinside.com"},
            {"created_at": "2026-12-20 10:03:00", "browser_id": "b4", "referrer_host": "arca.live"},
            {"created_at": "2026-12-20 10:04:00", "browser_id": "b5", "referrer_host": ""},
            {"created_at": "2026-12-20 10:05:00", "browser_id": "b6", "referrer_host": "x.com", "utm_source": "newsletter"},
            {"created_at": "2026-12-20 10:06:00", "browser_id": "b7", "referrer_host": "goldmir-95.github.io"},
            {"created_at": "2026-12-20 10:07:00", "browser_id": "b8", "referrer_host": "t.co"},
            # 창 밖 · is_test 는 제외
            {"created_at": "2026-12-13 23:59:59", "browser_id": "b9", "referrer_host": "google.com"},
            {"created_at": "2026-12-20 10:08:00", "browser_id": "b10", "referrer_host": "google.com", "is_test": True},
            # referrer 가 전체 URL 이어도 호스트를 뽑는다
            {"created_at": "2026-12-20 10:09:00", "browser_id": "b11", "referrer": "https://www.naver.com/search?q=x"},
        ]
        digest = wk.build_digest([], views, as_of=AS_OF)
        ch = digest["channels"]
        assert ch["total_pv"] == 9
        by_name = {row["channel"]: row for row in ch["rows"]}
        assert [row["channel"] for row in ch["rows"]] == [
            "google", "naver", "dcinside", "arca_live", "direct", "utm", "internal", "other"]
        assert by_name["google"]["page_views"] == 1
        assert by_name["naver"]["page_views"] == 2
        assert by_name["dcinside"]["page_views"] == 1
        assert by_name["arca_live"]["page_views"] == 1
        assert by_name["direct"]["page_views"] == 1
        assert by_name["utm"]["page_views"] == 1
        assert by_name["internal"]["page_views"] == 1
        assert by_name["other"]["page_views"] == 1
        assert by_name["naver"]["share_pct"] == 22.22
        assert sum(r["page_views"] for r in ch["rows"]) == ch["total_pv"]
        shares = sum(Decimal(str(r["share_pct"])) for r in ch["rows"])
        assert abs(shares - Decimal(100)) < Decimal("0.1")

    def test_no_page_views_null_shares(self):
        digest = wk.build_digest([], [], as_of=AS_OF)
        assert digest["channels"]["total_pv"] == 0
        assert all(row["share_pct"] is None for row in digest["channels"]["rows"])
        md = wk.render_markdown(digest)
        assert "페이지뷰 이벤트 없음" in md


# =========================================================================== #
# 9) 마크다운 · CLI · 입력 형식
# =========================================================================== #
class TestDigestRenderingAndCli:
    def _sample(self):
        events = _browser_set(200, research=False) + [
            ev(f"r{i}", f"b{i}", "2026-12-21 10:00:00", 1, f"q{i}") for i in range(30)
        ]
        views = [
            {"created_at": "2026-12-20 10:00:00", "browser_id": "v1", "referrer_host": "www.google.com"},
            {"created_at": "2026-12-20 10:01:00", "browser_id": "v2", "referrer_host": "search.naver.com"},
            {"created_at": "2026-12-20 10:02:00", "browser_id": "v3", "referrer_host": "www.dcinside.com"},
            {"created_at": "2026-12-20 10:03:00", "browser_id": "v4", "referrer_host": "arca.live"},
            {"created_at": "2026-12-20 10:04:00", "browser_id": "v5", "referrer_host": ""},
            {"created_at": "2026-12-20 10:05:00", "browser_id": "v6", "referrer_host": "x.com", "utm_source": "news"},
        ]
        return events, views

    def test_markdown_has_four_sections_and_boundary_terms(self):
        events, views = self._sample()
        digest = wk.build_digest(events, views, as_of=AS_OF)
        md = wk.render_markdown(digest)
        for heading in (
            "## 1. 게임별 첫 검색 브라우저 수",
            "## 2. 14일 KST 재검색률",
            "## 3. 유입경로 비중",
            "## 4. 2단계(UGC/LFG) 오픈 가능 여부 판정",
        ):
            assert heading in md
        for term in (">= 200", ">= 15.0%", "MET", "READY", "HOLD", "PENDING_DATA",
                     "google", "naver", "dcinside", "arca_live", "direct", "utm",
                     "당일(0일) 재검색 제외", "+15일 00:00", "관찰 미완료"):
            assert term in md, term
        assert "15.00%" in md
        assert "2026-W52" in md
        assert digest["report_date"] == "2026-12-27"

    def test_markdown_does_not_leak_query_text(self):
        events, views = self._sample()
        digest = wk.build_digest(events, views, as_of=AS_OF)
        blob = wk.render_markdown(digest) + json.dumps(digest, ensure_ascii=False)
        for raw in ("seed0", "q0", "qa0"):
            assert raw not in blob

    def test_cli_json_input_markdown_and_json_output(self, tmp_path):
        events, views = self._sample()
        inp = tmp_path / "events.json"
        inp.write_text(json.dumps({"search_events": events, "page_views": views}, ensure_ascii=False),
                       encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(DIGEST_SCRIPT), "--input", str(inp), "--as-of", AS_OF],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        assert proc.returncode == 0, proc.stderr
        assert "## 4. 2단계(UGC/LFG) 오픈 가능 여부 판정" in proc.stdout
        assert "READY" in proc.stdout

        out_json = tmp_path / "out" / "digest.json"
        proc2 = subprocess.run(
            [sys.executable, str(DIGEST_SCRIPT), "--input", str(inp), "--as-of", AS_OF,
             "--format", "json", "--out", str(out_json)],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        assert proc2.returncode == 0, proc2.stderr
        digest = json.loads(out_json.read_text(encoding="utf-8"))
        assert digest["task"] == "161-A"
        assert digest["games"]["tft"]["first_search_browsers"]["value"] == 200
        assert digest["games"]["tft"]["research_rate_14d_pct"]["value"] == 15.0
        assert digest["stage2"]["verdicts"]["tft"] == "READY"

    def test_cli_csv_mixed_event_type_equals_json_input(self, tmp_path):
        events, views = self._sample()
        events = events[:12]   # 작게
        views = views[:3]
        fields = ["event_type", "id", "created_at", "session_id", "query_norm", "results",
                  "is_test", "game", "browser_id", "referrer_host", "utm_source", "utm_medium"]
        csv_path = tmp_path / "events.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            for e in events:
                w.writerow({"event_type": "search", "id": e["id"], "created_at": e["created_at"],
                            "session_id": e["session_id"], "query_norm": e["query_norm"],
                            "results": e["results"], "is_test": str(e["is_test"]).lower(),
                            "game": e["game"]})
            for v in views:
                w.writerow({"event_type": "page_view", "created_at": v["created_at"],
                            "browser_id": v["browser_id"], "referrer_host": v["referrer_host"]})
        loaded = wk.load_inputs(csv_path)
        assert loaded["meta"]["format"] == "csv"
        assert len(loaded["search_events"]) == len(events)
        assert len(loaded["page_views"]) == len(views)

        digest_csv = wk.build_digest(loaded["search_events"], loaded["page_views"], as_of=AS_OF)
        digest_json = wk.build_digest(events, views, as_of=AS_OF)
        assert digest_csv["games"] == digest_json["games"]
        assert digest_csv["channels"] == digest_json["channels"]

    def test_cli_separate_page_views_file(self, tmp_path):
        events, views = self._sample()
        e_path = tmp_path / "events.json"
        e_path.write_text(json.dumps(events, ensure_ascii=False), encoding="utf-8")
        v_path = tmp_path / "views.json"
        v_path.write_text(json.dumps(views, ensure_ascii=False), encoding="utf-8")
        loaded = wk.load_inputs(e_path, v_path)
        assert len(loaded["page_views"]) == len(views)
        digest = wk.build_digest(loaded["search_events"], loaded["page_views"], as_of=AS_OF)
        assert digest["channels"]["total_pv"] == 6

    def test_cli_missing_input_returns_2(self, tmp_path):
        proc = subprocess.run(
            [sys.executable, str(DIGEST_SCRIPT), "--input", str(tmp_path / "nope.json")],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        assert proc.returncode == 2
        assert "error" in proc.stderr

    def test_as_of_string_naive_and_offset_forms(self):
        assert wk.parse_as_of("2026-12-27").date() == date(2026, 12, 27)
        assert wk.parse_as_of("2026-12-27 16:00").hour == 16
        # UTC 07:00 = KST 16:00 → 같은 날
        assert wk.parse_as_of("2026-12-27T07:00:00Z").date() == date(2026, 12, 27)
        # UTC 16:00 = KST 다음날 01:00
        assert wk.parse_as_of("2026-12-27T16:00:00Z").date() == date(2026, 12, 28)
        with pytest.raises(ValueError):
            wk.parse_as_of("not-a-date")
