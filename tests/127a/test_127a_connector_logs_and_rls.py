#!/usr/bin/env python3
"""127-A 회귀 테스트 — ananta_missions 시트 탭 연결 계약 어댑터 · 5분 캐시/Stale 폴백 운영 로그 감사 ·
RLS 정책 재검증(1e2b9de7 배포본).

    python3 -m pytest tests/127a/test_127a_connector_logs_and_rls.py -v
    python3 -m unittest discover -s tests/127a -v

검증 층
  1) `scripts/ananta_sheet_connector_check.py` — Google Sheets 응답(CSV·TSV·JSON values·JSON records)을
     `validate_ananta_missions_sheet` 계약으로 변환·검증: published 필터 · slug 중복 차단 ·
     필수값 누락 · official_source_url 호스트 · Next.js `/ananta/missions/[slug]` 소비 구조 ·
     `not_connected_mock_contract_only` 연결 상태(자격증명 없음 — 실연결 주장 금지)
  2) `scripts/cms_cache_log_audit.py` — CmsResult → JSONL 운영 로그(ts·tab·event·cache_age_s·
     upstream_status·fallback_used·error_code, PII 없음) · 스키마 검증 · 경보 임계치 ·
     시뮬레이션 타임라인(신선 히트·성공 갱신·stale 폴백·콜드 스타트 실패) · CLI
  3) `scripts/rls_policy_audit.py` — 1e2b9de7 `supabase/schema.sql` 정적 RLS 감사(high 0) ·
     역할×작업 실효 권한 매트릭스(122-A 평가기와 교차) · 위험 요소 주입 시 탐지
  4) `docs/127a-ananta-sheet-cache-logs-and-rls.md` 정합성

한계: 실제 Google Sheets 자격증명·실제 Postgres 서버가 없다 → 합성 응답·정적 SQL·SQLite/파이썬
평가로만 검증한다(실연결 미검증을 테스트로도 고정한다).
"""
from __future__ import annotations

import copy
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests" / "122a"))

import ananta_sheet_connector_check as conn  # noqa: E402
import cms_cache_log_audit as audit  # noqa: E402
import cms_cache_sim as cms  # noqa: E402
import rls_policy_audit as rls  # noqa: E402
import search_pii_guard as guard  # noqa: E402
import validate_ananta_missions_sheet as vam  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402
import test_122a_rls_and_5_reports as t122  # noqa: E402

HEADER = list(vam.ALL_COLUMNS)  # 18열 (schema x-nexa-columns.sheet_order)
SAMPLE_PATH = ROOT / "data" / "schemas" / "ananta-missions.sample.json"
SCHEMA_JSON_PATH = ROOT / "data" / "schemas" / "ananta-missions.schema.json"
SCHEMA_SQL = (ROOT / "supabase" / "schema.sql").read_text(encoding="utf-8")
SCHEMA_SQL_SHA256 = "d0f75e611f7324734f582237bb97793e23f413c8ad4910f47a67d3eaf3c2c8ca"
DOC_PATH = ROOT / "docs" / "127a-ananta-sheet-cache-logs-and-rls.md"
DOC = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""

CONNECTOR = ROOT / "scripts" / "ananta_sheet_connector_check.py"
LOG_AUDIT = ROOT / "scripts" / "cms_cache_log_audit.py"
RLS_AUDIT = ROOT / "scripts" / "rls_policy_audit.py"


# =========================================================================== #
# 공통 도우미
# =========================================================================== #
def make_ananta_row(**over) -> dict:
    row = {
        "status": "published",
        "slug": "mission-one",
        "title": "첫 번째 임무",
        "aliases": ["첫 임무", "미션 원"],
        "next_action": "다운타운으로 이동한다",
        "location_or_requirement": "노바시티 · 다운타운 · 지상",
        "steps": ["도착한다", "조사한다"],
        "game_version": "v1.0-preview",
        "verified_at": "2026-12-25",
        "source_url": "https://example.com/guide",
        "category": "탐험",
        "region": "nova-city",
        "district": "downtown",
        "chapter": "프롤로그",
        "open_world_elements": ["exploration", "layer:ground"],
        "official_source_url": "https://www.anantagame.com/",
        "tip": "합성 테스트 행",
        "likes": 0,
    }
    row.update(over)
    return row


def make_rows() -> list[dict]:
    draft = make_ananta_row(slug="draft-only", status="draft", title="초안 임무")
    draft.pop("official_source_url")
    return [
        make_ananta_row(slug="mission-one"),
        make_ananta_row(slug="mission-two", title="두 번째 임무",
                        official_source_url="https://store.steampowered.com/app/4814120/"),
        draft,
    ]


def grid_of(rows: list[dict], header=None):
    cols = list(header) if header is not None else list(HEADER)
    sheet_rows = vam.to_sheet_rows(rows)
    grid = [[("" if sr.get(c) is None else str(sr.get(c))) for c in cols] for sr in sheet_rows]
    return cols, grid


def csv_of(rows, header=None) -> str:
    return conn.render_delimited(vam.to_sheet_rows(rows), header or HEADER, ",")


def tsv_of(rows, header=None) -> str:
    return conn.render_delimited(vam.to_sheet_rows(rows), header or HEADER, "\t")


def values_json_of(rows, header=None, *, major="ROWS") -> dict:
    cols, grid = grid_of(rows, header)
    values = [cols] + grid
    if major == "COLUMNS":
        values = [[values[r][c] for r in range(len(values))] for c in range(len(cols))]
    return {"range": "ananta_missions!A1:R10", "majorDimension": major, "values": values}


# =========================================================================== #
# 1. ananta_missions 연결 계약 어댑터
# =========================================================================== #
class AnantaConnectorContractTests(unittest.TestCase):
    def setUp(self):
        self.rows = make_rows()

    def test_three_response_formats_give_same_published_contract(self):
        payloads = [
            (csv_of(self.rows), "csv", "csv"),
            (tsv_of(self.rows), "tsv", "tsv"),
            (json.dumps(values_json_of(self.rows), ensure_ascii=False), "json", "json_values"),
            (values_json_of(self.rows), "auto", "json_values"),
            (values_json_of(self.rows, major="COLUMNS"), "json", "json_values"),
        ]
        reports = []
        for payload, fmt, expected_format in payloads:
            report = conn.run_connector(payload, fmt=fmt, environ={})
            self.assertTrue(report["contract_ok"], (fmt, report["problems"]))
            self.assertEqual(report["format"], expected_format)
            self.assertFalse(report["blocked"])
            self.assertEqual(report["rows_total"], 3)
            self.assertEqual(report["rows_published"], 2)
            self.assertEqual(report["rows_draft"], 1)
            self.assertEqual(report["rows_other_status"], 0)
            self.assertEqual(report["published_slugs"], ["mission-one", "mission-two"])
            self.assertEqual(report["excluded_draft_slugs"], ["draft-only"])
            self.assertEqual(report["duplicate_slugs"], {})
            self.assertEqual(report["problems"], [])
            self.assertEqual([m["params"]["slug"] for m in report["missions"]],
                             ["mission-one", "mission-two"])
            reports.append(report)
        first = reports[0]["missions"]
        for report in reports[1:]:
            self.assertEqual(report["missions"], first)

        # 공개 산출물에는 초안이 절대 들어가지 않는다
        dumped = json.dumps(first, ensure_ascii=False)
        self.assertNotIn("draft-only", dumped)
        self.assertNotIn("초안 임무", dumped)
        # 연결 상태는 자격증명 없음 → 명시적으로 모의 계약 전용
        self.assertEqual(reports[0]["connection"]["status"], "not_connected_mock_contract_only")
        self.assertFalse(reports[0]["connection"]["live_fetch_attempted"])

    def test_json_records_sample_sheet_from_120a(self):
        sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
        report = conn.run_connector(sample, fmt="json", environ={})
        self.assertTrue(report["contract_ok"], report["problems"])
        self.assertEqual(report["format"], "json_records")
        self.assertEqual(report["rows_total"], 3)
        self.assertEqual(report["rows_published"], 1)
        self.assertEqual(report["published_slugs"], ["sample-nova-city-downtown-explore"])
        self.assertEqual(report["missions"][0]["mission"], sample["rows"][0])
        self.assertEqual(report["excluded_draft_slugs"],
                         ["sample-chongxiao-longqi-village-collectible",
                          "sample-nova-city-sky-layer-vehicle"])

    def test_csv_multiline_and_escaped_list_cells_roundtrip(self):
        tricky = make_ananta_row(
            slug="tricky-row",
            aliases=["a|b", "c\\d", "줄\n바꿈"],
            steps=["1단계 | 선택", "2단계 \\ 경로"],
        )
        for payload, fmt in ((csv_of([tricky]), "csv"), (tsv_of([tricky]), "tsv")):
            report = conn.run_connector(payload, fmt=fmt, environ={})
            self.assertTrue(report["contract_ok"], (fmt, report["problems"]))
            self.assertEqual(report["missions"][0]["mission"], tricky, fmt)
            self.assertEqual(report["missions"][0]["mission"]["steps"],
                             ["1단계 | 선택", "2단계 \\ 경로"])
            self.assertEqual(report["missions"][0]["mission"]["aliases"],
                             ["a|b", "c\\d", "줄\n바꿈"])

    def test_duplicate_slug_blocked_across_published_and_draft(self):
        rows = self.rows + [make_ananta_row(slug="mission-one", status="draft", title="중복 초안")]
        report = conn.run_connector(csv_of(rows), fmt="csv", environ={})
        self.assertFalse(report["contract_ok"])
        self.assertTrue(report["blocked"])
        self.assertEqual(report["missions"], [])
        self.assertEqual(report["route_manifest"], [])
        self.assertEqual(report["nextjs_consumer"]["static_params"], [])
        self.assertEqual(report["duplicate_slugs"], {"mission-one": [0, 3]})
        self.assertTrue(any("slug 중복" in p for p in report["problems"]),
                        report["problems"])

    def test_missing_required_value_blocked(self):
        rows = [make_ananta_row(slug="missing-title", title="   ")]
        report = conn.run_connector(csv_of(rows), fmt="csv", environ={})
        self.assertFalse(report["contract_ok"])
        self.assertTrue(any("title" in p for p in report["problems"]), report["problems"])

        no_region = make_ananta_row(slug="no-region")
        no_region.pop("region")
        report2 = conn.run_connector(csv_of([no_region]), fmt="csv", environ={})
        self.assertFalse(report2["contract_ok"])
        self.assertTrue(any("region" in p for p in report2["problems"]))

        steps_row = make_ananta_row(slug="empty-steps", steps=[])
        report3 = conn.run_connector(csv_of([steps_row]), fmt="csv", environ={})
        self.assertFalse(report3["contract_ok"])
        self.assertTrue(any("steps" in p for p in report3["problems"]))

    def test_required_header_column_missing_blocked(self):
        cols, grid = grid_of(self.rows)
        idx = cols.index("region")
        header = cols[:idx] + cols[idx + 1:]
        thin = [row[:idx] + row[idx + 1:] for row in grid]
        values = {"values": [header] + thin}
        report = conn.run_connector(values, fmt="json", environ={})
        self.assertFalse(report["contract_ok"])
        self.assertIn("region", report["missing_required_columns"])
        self.assertTrue(any("필수 열 누락" in p for p in report["problems"]))
        self.assertEqual(report["missions"], [])

        dup = {"values": [cols + ["title"]] + [row + ["중복 제목"] for row in grid]}
        report2 = conn.run_connector(dup, fmt="json", environ={})
        self.assertFalse(report2["contract_ok"])
        self.assertTrue(any("헤더 열 이름 중복" in p for p in report2["problems"]), report2["problems"])

        blank = {"values": [cols[:-1] + [""]] + [row[:-1] + ["0"] for row in grid]}
        report3 = conn.run_connector(blank, fmt="json", environ={})
        self.assertFalse(report3["contract_ok"])
        self.assertTrue(any("빈 열 이름" in p for p in report3["problems"]), report3["problems"])

    def test_official_source_url_host_validation(self):
        for bad in ("https://example.com/guide", "https://anantagame.com.evil.com/x",
                    "https://quartr.com/events/x", "https://en.wikipedia.org/wiki/ANANTA", ""):
            row = make_ananta_row(slug="bad-official", official_source_url=bad)
            report = conn.run_connector(csv_of([row]), fmt="csv", environ={})
            self.assertFalse(report["contract_ok"], bad)
            self.assertTrue(any("official_source_url" in p for p in report["problems"]),
                            (bad, report["problems"]))
            self.assertEqual(report["missions"], [])

        for good in ("https://www.anantagame.com/", "https://cdn.anantagame.com/news/1",
                     "https://prtimes.jp/main/html/rd/p/000000668.000071247.html"):
            report = conn.run_connector(
                csv_of([make_ananta_row(slug="good-official", official_source_url=good)]),
                fmt="csv", environ={})
            self.assertTrue(report["contract_ok"], (good, report["problems"]))

        # published 는 official_source_url 필수, draft 는 옵션
        published_missing = make_ananta_row(slug="no-official")
        published_missing.pop("official_source_url")
        report = conn.run_connector(csv_of([published_missing]), fmt="csv", environ={})
        self.assertFalse(report["contract_ok"])
        self.assertTrue(any("official_source_url" in p for p in report["problems"]))
        draft_missing = make_ananta_row(slug="draft-no-official", status="draft")
        draft_missing.pop("official_source_url")
        report2 = conn.run_connector(csv_of([draft_missing]), fmt="csv", environ={})
        self.assertTrue(report2["contract_ok"], report2["problems"])
        self.assertEqual(report2["rows_published"], 0)
        self.assertEqual(report2["missions"], [])

    def test_nextjs_consumer_contract_shape(self):
        schema = json.loads(SCHEMA_JSON_PATH.read_text(encoding="utf-8"))
        report = conn.run_connector(csv_of(self.rows), fmt="csv", environ={})
        self.assertTrue(report["contract_ok"])
        item = report["missions"][0]
        self.assertEqual(item["params"], {"slug": "mission-one"})
        self.assertEqual(item["route"], "/ananta/missions/[slug]")
        self.assertEqual(item["canonical"], "/ananta/missions/mission-one")
        self.assertEqual(item["alternates"], {
            "ko": "/ananta/missions/mission-one",
            "en": "/en/ananta/missions/mission-one",
            "zh-Hant": "/zh-hant/ananta/missions/mission-one",
        })
        self.assertEqual(item["title"], "첫 번째 임무")
        self.assertEqual(item["verified_at"], "2026-12-25")
        self.assertEqual(item["lastmod"], "2026-12-25")
        self.assertEqual(item["mission"], self.rows[0])
        self.assertEqual(set(item["mission"]), set(HEADER))

        consumer = report["nextjs_consumer"]
        self.assertEqual(consumer["route"], "/ananta/missions/[slug]")
        self.assertEqual(consumer["schema_route_pattern"], schema["x-nexa"]["route"]["pattern"])
        self.assertEqual(consumer["param"], "slug")
        self.assertEqual(consumer["static_params"],
                         [{"slug": "mission-one"}, {"slug": "mission-two"}])
        self.assertEqual(consumer["alternates_langs"], ["ko", "en", "zh-Hant"])
        self.assertIs(consumer["wired_into_build"], False)
        self.assertEqual(report["route_manifest"], report["missions"])
        # 라우트는 slug 로만 결정된다 — 제목을 바꿔도 같은 URL
        edited = [make_ananta_row(slug="mission-one", title="제목만 바뀐 임무")]
        report2 = conn.run_connector(csv_of(edited), fmt="csv", environ={})
        self.assertEqual(report2["missions"][0]["canonical"], item["canonical"])
        self.assertNotEqual(report2["missions"][0]["title"], item["title"])

    def test_slug_stability_against_previous_rows(self):
        prev = [make_ananta_row(slug="mission-one", title="원래 제목")]
        cur = [make_ananta_row(slug="mission-one", title="바뀐 제목")]
        ok = conn.run_connector(csv_of(cur), fmt="csv", environ={}, previous_rows=prev)
        self.assertTrue(ok["contract_ok"], ok["problems"])
        self.assertEqual(ok["slug_stability_problems"], [])

        moved = [make_ananta_row(slug="other-slug", title="원래 제목")]
        bad = conn.run_connector(csv_of(moved), fmt="csv", environ={}, previous_rows=prev)
        self.assertFalse(bad["contract_ok"])
        self.assertTrue(any("slug 불변 위반" in p for p in bad["slug_stability_problems"]))
        lenient = conn.run_connector(csv_of(cur[:0] + [make_ananta_row(slug="other-slug",
                                                                        title="새 제목")]),
                                     fmt="csv", environ={}, previous_rows=prev,
                                     removed_slugs=["mission-one"])
        self.assertTrue(lenient["contract_ok"], lenient["problems"])

    def test_connection_status_reports_names_only_never_values(self):
        empty = conn.connection_status({})
        self.assertEqual(empty["status"], "not_connected_mock_contract_only")
        self.assertFalse(any(empty["env_present"].values()))
        self.assertFalse(any(empty["optional_env_present"].values()))
        self.assertFalse(empty["live_fetch_attempted"])
        self.assertIn("실제 시트 ID·서비스 계정 자격증명이 없어", empty["note"])
        self.assertEqual(empty["required_env_names"],
                         ["NEXA_ANANTA_SHEET_ID", "GOOGLE_SERVICE_ACCOUNT_EMAIL", "GOOGLE_PRIVATE_KEY"])

        secret_env = {
            "NEXA_ANANTA_SHEET_ID": "sheet-id-SECRET-123",
            "GOOGLE_SERVICE_ACCOUNT_EMAIL": "robot@proj.iam.gserviceaccount.com",
            "GOOGLE_PRIVATE_KEY": "-----BEGIN PRIVATE KEY-----TOPSECRET",
        }
        with_creds = conn.connection_status(secret_env)
        self.assertEqual(with_creds["status"], "credentials_present_live_unverified")
        self.assertTrue(all(with_creds["env_present"].values()))
        self.assertFalse(with_creds["live_fetch_attempted"])
        dumped = json.dumps(with_creds)
        for value in secret_env.values():
            self.assertNotIn(value, dumped)

        # 환경변수 이름만 있고 값이 비면 여전히 미연결
        blank = conn.connection_status({k: "  " for k in secret_env})
        self.assertEqual(blank["status"], "not_connected_mock_contract_only")

        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "ans.csv"
            p.write_text(csv_of(self.rows), encoding="utf-8")
            run = subprocess.run([sys.executable, str(CONNECTOR), "--input", str(p), "--json"],
                                 capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
            self.assertEqual(run.returncode, 0, run.stderr)
            parsed = json.loads(run.stdout)
            self.assertEqual(parsed["connection"]["status"], "not_connected_mock_contract_only")

    def test_unknown_column_passthrough_and_structural_problems(self):
        cols, grid = grid_of(self.rows)
        header = cols + ["notes"]
        values = {"values": [header] + [row + ["비고 메모"] for row in grid]}
        report = conn.run_connector(values, fmt="json", environ={})
        self.assertTrue(report["contract_ok"], report["problems"])
        self.assertEqual(report["unknown_columns"], ["notes"])
        self.assertEqual(report["missions"][0]["mission"]["notes"], "비고 메모")
        self.assertEqual(report["missing_optional_columns"], [])

        wider = {"values": [cols] + [row + ["extra-cell"] for row in grid]}
        report2 = conn.run_connector(wider, fmt="json", environ={})
        self.assertFalse(report2["contract_ok"])
        self.assertTrue(any("헤더 18열보다 많습니다" in p for p in report2["problems"]),
                        report2["problems"])

        short = {"values": [cols] + [row[:5] for row in grid]}
        report3 = conn.run_connector(short, fmt="json", environ={})
        self.assertFalse(report3["contract_ok"])
        self.assertEqual(report3["missions"], [])

        broken_json = conn.run_connector("{not json", fmt="json", environ={})
        self.assertFalse(broken_json["contract_ok"])
        self.assertTrue(any("JSON" in p for p in broken_json["problems"]))

        empty = conn.run_connector("", fmt="csv", environ={})
        self.assertFalse(empty["contract_ok"])
        self.assertEqual(empty["rows_total"], 0)
        self.assertTrue(empty["problems"])

    def test_connector_rejects_bad_status_and_region_values(self):
        bad_status = conn.run_connector(
            csv_of([make_ananta_row(slug="bad-status", status="Published")]), fmt="csv", environ={})
        self.assertFalse(bad_status["contract_ok"])
        self.assertTrue(any("status" in p for p in bad_status["problems"]))

        bad_district = conn.run_connector(
            csv_of([make_ananta_row(slug="bad-district", region="chongxiao", district="downtown")]),
            fmt="csv", environ={})
        self.assertFalse(bad_district["contract_ok"])
        self.assertTrue(any("district" in p for p in bad_district["problems"]))

    def test_connector_output_matches_120a_validator(self):
        sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
        report = conn.run_connector(csv_of(sample["rows"]), fmt="csv", environ={})
        self.assertTrue(report["contract_ok"], report["problems"])
        self.assertEqual([m["mission"] for m in report["missions"]],
                         vam.published_rows(sample["rows"]))
        self.assertEqual(vam.validate_ananta_rows([m["mission"] for m in report["missions"]]), [])

    def test_cli_exit_codes_and_selftest(self):
        ok = subprocess.run([sys.executable, str(CONNECTOR)], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("not_connected_mock_contract_only", ok.stdout)
        self.assertIn("contract OK", ok.stdout)

        self_run = subprocess.run([sys.executable, str(CONNECTOR), "--selftest"],
                                  capture_output=True, text=True)
        self.assertEqual(self_run.returncode, 0, self_run.stderr)
        self.assertIn("자체 점검 OK", self_run.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            bad = pathlib.Path(tmp) / "bad.tsv"
            rows = [make_ananta_row(slug="bad-host", official_source_url="https://example.com/x")]
            bad.write_text(tsv_of(rows), encoding="utf-8")
            fail = subprocess.run([sys.executable, str(CONNECTOR), "--input", str(bad), "--format", "tsv"],
                                  capture_output=True, text=True)
            self.assertEqual(fail.returncode, 1)
            self.assertIn("official_source_url", fail.stderr)

            bad.write_text(csv_of(rows), encoding="utf-8")
            fail_json = subprocess.run(
                [sys.executable, str(CONNECTOR), "--input", str(bad), "--format", "csv", "--json"],
                capture_output=True, text=True)
            self.assertEqual(fail_json.returncode, 1)
            parsed = json.loads(fail_json.stdout)
            self.assertFalse(parsed["contract_ok"])
            self.assertTrue(parsed["blocked"])
            self.assertEqual(parsed["missions"], [])


# =========================================================================== #
# 2. 5분 캐시/Stale 폴백 운영 로그 감사
# =========================================================================== #
RAW_SHEET = [
    {"status": "published", "slug": "a-mission", "title": "임무 A", "aliases": "에이",
     "next_action": "이동", "location_or_requirement": "장소", "steps": "1단계\n2단계",
     "game_version": "1.0", "verified_at": "2026-12-25", "source_url": "https://example.com/a"},
    {"status": "draft", "slug": "b-mission", "title": "임무 B", "aliases": "",
     "next_action": "이동", "location_or_requirement": "장소", "steps": "1단계",
     "game_version": "1.0", "verified_at": "2026-12-25", "source_url": ""},
]


def log_record(**over) -> dict:
    rec = {
        "ts": "2026-12-26T04:00:00Z",
        "tab": "ananta_missions",
        "event": audit.EVENT_CACHE_HIT_FRESH,
        "cache_age_s": 120.0,
        "upstream_status": None,
        "fallback_used": False,
        "error_code": None,
    }
    rec.update(over)
    return rec


def refresh_record(**over) -> dict:
    base = dict(event=audit.EVENT_UPSTREAM_REFRESH_OK, cache_age_s=0.0,
                upstream_status=200, fallback_used=False, error_code=None)
    base.update(over)
    return log_record(**base)


def stale_record(**over) -> dict:
    base = dict(event=audit.EVENT_STALE_CACHE_FALLBACK, cache_age_s=300.0,
                upstream_status=504, fallback_used=True, error_code="upstream_timeout")
    base.update(over)
    return log_record(**base)


def cold_record(**over) -> dict:
    base = dict(event=audit.EVENT_COLD_START_UPSTREAM_FAILURE, cache_age_s=None,
                upstream_status=503, fallback_used=False, error_code="upstream_5xx")
    base.update(over)
    return log_record(**base)


BASE_EPOCH = 1798257600  # 2026-12-26 04:00:00 UTC


def ts_at(offset: int) -> str:
    return audit.normalize_ts(BASE_EPOCH + offset)


class CacheLogRecordTests(unittest.TestCase):
    def _raw_cache(self, fail_box):
        def fetch(now):
            if fail_box["fail"] is not None:
                raise fail_box["fail"]
            return RAW_SHEET
        return cms.SheetCmsCache(fetch)

    def test_four_events_from_sheet_cms_cache(self):
        box = {"fail": None}
        cache = self._raw_cache(box)

        r0 = cache.get(0)
        rec0 = audit.record_from_result(r0, ts=0, tab="ananta_missions")
        self.assertEqual(set(rec0), set(audit.REQUIRED_FIELDS))
        self.assertEqual(rec0, {
            "ts": "1970-01-01T00:00:00Z", "tab": "ananta_missions",
            "event": "upstream_refresh_ok", "cache_age_s": 0.0,
            "upstream_status": 200, "fallback_used": False, "error_code": None,
        })
        self.assertEqual(audit.validate_log_record(rec0), [])

        r299 = cache.get(299)
        rec299 = audit.record_from_result(r299, ts=BASE_EPOCH + 299, tab="ananta_missions")
        self.assertEqual(rec299["event"], "cache_hit_fresh")
        self.assertEqual(rec299["cache_age_s"], 299.0)
        self.assertIsNone(rec299["upstream_status"])
        self.assertFalse(rec299["fallback_used"])
        self.assertIsNone(rec299["error_code"])
        self.assertEqual(rec299["ts"], "2026-12-26T04:04:59Z")
        self.assertEqual(audit.validate_log_record(rec299), [])

        box["fail"] = TimeoutError("upstream timeout")
        r300 = cache.get(300)
        rec300 = audit.record_from_result(r300, ts=BASE_EPOCH + 300, tab="ananta_missions")
        self.assertEqual(rec300["event"], "stale_cache_fallback")
        self.assertEqual(rec300["cache_age_s"], 300.0)
        self.assertEqual(rec300["upstream_status"], 504)
        self.assertTrue(rec300["fallback_used"])
        self.assertEqual(rec300["error_code"], "upstream_timeout")
        self.assertEqual(audit.validate_log_record(rec300), [])

        cold_cache = self._raw_cache({"fail": RuntimeError("503 Service Unavailable")})
        rcold = audit.record_from_result(cold_cache.get(0), ts=BASE_EPOCH, tab="ananta_missions")
        self.assertEqual(rcold["event"], "cold_start_upstream_failure")
        self.assertIsNone(rcold["cache_age_s"])
        self.assertEqual(rcold["upstream_status"], 503)
        self.assertFalse(rcold["fallback_used"])
        self.assertEqual(rcold["error_code"], "upstream_5xx")
        self.assertEqual(audit.validate_log_record(rcold), [])

        # 선택 필드 rows_served 는 있을 때만 허용
        with_rows = audit.record_from_result(r0, ts=0, tab="ananta_missions", rows_served=len(r0.rows))
        self.assertEqual(with_rows["rows_served"], 1)
        self.assertEqual(audit.validate_log_record(with_rows), [])

    def test_error_code_and_upstream_status_classification(self):
        cases = [
            ("TimeoutError: upstream timeout", "upstream_timeout", 504),
            ("ValueError: 업스트림 응답이 목록이 아닙니다: NoneType", "upstream_invalid_payload", 502),
            ("RuntimeError: 503 Service Unavailable", "upstream_5xx", 503),
            ("RuntimeError: 500 Internal Server Error", "upstream_5xx", 500),
            ("RuntimeError: 502 Bad Gateway", "upstream_5xx", 502),
            ("RuntimeError: boom", "upstream_error", 500),
            (None, None, 200),
        ]
        for error, code, status in cases:
            self.assertEqual(audit.error_code_for(error), code, error)
            self.assertEqual(audit.upstream_status_for(error), status, error)

        for fail, expected in ((None, "upstream_invalid_payload"),
                               (ValueError("x: y"), "upstream_invalid_payload")):
            box = {"fail": None}
            cache = self._raw_cache(box)
            cache.get(0)
            box["fail"] = fail if fail is not None else ValueError("형식 오류")
            rec = audit.record_from_result(cache.get(300), ts=300, tab="missions")
            self.assertEqual(rec["event"], "stale_cache_fallback")
            self.assertEqual(rec["error_code"], expected)
            self.assertEqual(rec["upstream_status"], 502)

    def test_non_list_payload_goes_to_stale_invalid_payload(self):
        box = {"fail": None, "raw": RAW_SHEET}

        def fetch(now):
            if box["fail"] is not None:
                raise box["fail"]
            return box["raw"]

        cache = cms.SheetCmsCache(fetch)
        self.assertEqual(cache.get(0).source, "fresh")
        box["raw"] = None
        rec = audit.record_from_result(cache.get(300), ts=300, tab="missions")
        self.assertEqual(rec["event"], "stale_cache_fallback")
        self.assertEqual(rec["error_code"], "upstream_invalid_payload")
        self.assertEqual(rec["upstream_status"], 502)
        self.assertEqual(rec["cache_age_s"], 300.0)
        self.assertTrue(rec["fallback_used"])

    def test_valid_record_variants(self):
        valid = [
            log_record(),
            refresh_record(),
            stale_record(),
            cold_record(),
            log_record(cache_age_s=0.0),
            log_record(cache_age_s=299.999),
            stale_record(cache_age_s=12345.5, upstream_status=503, error_code="upstream_5xx"),
            log_record(rows_served=12),
        ]
        for rec in valid:
            self.assertEqual(audit.validate_log_record(rec), [], rec)

    def test_validation_rejects_missing_unknown_and_bad_types(self):
        rec = log_record()
        del rec["tab"]
        self.assertTrue(any("필수 필드 'tab' 누락" in p for p in audit.validate_log_record(rec)))

        for key in ("query_norm", "email", "message", "url"):
            bad = log_record(**{key: "x"})
            problems = audit.validate_log_record(bad)
            self.assertTrue(any("허용되지 않은 필드" in p for p in problems), (key, problems))
            if key in ("email",):
                self.assertTrue(any("PII" in p for p in problems))

        bad_cases = [
            (log_record(ts="2026-12-26 04:00:00"), "ts"),
            (log_record(ts="not-a-time"), "ts"),
            (log_record(ts=1766721600), "ts"),
            (log_record(tab="Ananta Missions"), "tab"),
            (log_record(tab=""), "tab"),
            (log_record(event="weird_event"), "event"),
            (log_record(cache_age_s=-1), "cache_age_s"),
            (log_record(cache_age_s=True), "cache_age_s"),
            (log_record(upstream_status=200), "upstream_status"),
            (log_record(upstream_status=True), "upstream_status"),
            (log_record(fallback_used="no"), "fallback_used"),
            (log_record(error_code="boom"), "error_code"),
            (log_record(rows_served=-1), "rows_served"),
            (log_record(rows_served="2"), "rows_served"),
            (log_record(cache_age_s=300.0), "TTL"),
            (log_record(cache_age_s=300.0, tab="missions"), "TTL"),
            (refresh_record(upstream_status=500), "200"),
            (refresh_record(cache_age_s=5.0), "cache_age_s"),
            (refresh_record(fallback_used=True), "fallback_used"),
            (stale_record(cache_age_s=10.0), "TTL"),
            (stale_record(fallback_used=False), "fallback_used"),
            (stale_record(upstream_status=None), "upstream_status"),
            (stale_record(error_code=None), "error_code"),
            (cold_record(cache_age_s=0.0), "cache_age_s"),
            (cold_record(fallback_used=True), "fallback_used"),
            (cold_record(upstream_status=200), "upstream_status"),
            (cold_record(error_code=None), "error_code"),
            ("not a dict", "객체"),
        ]
        for rec, needle in bad_cases:
            problems = audit.validate_log_record(rec)
            self.assertTrue(problems, rec)
            self.assertTrue(any(needle in p for p in problems), (needle, problems))

    def test_pii_in_string_values_rejected_without_echo(self):
        pii_values = ["user@example.com", "010-1234-5678", "https://example.com/x",
                      "900101-1234567", "4111-1111-1111-1111"]
        for value in pii_values:
            rec = log_record(tab=value)
            problems = audit.validate_log_record(rec)
            self.assertTrue(any("PII" in p for p in problems), (value, problems))
            self.assertNotIn(value, " ".join(problems))

            rec2 = log_record(error_code=value)
            problems2 = audit.validate_log_record(rec2)
            self.assertTrue(any("PII" in p for p in problems2), (value, problems2))
            self.assertNotIn(value, " ".join(problems2))

        # tab 이 규칙을 지켜도 PII 가 들어가면 잡는다
        sneaky = log_record(tab="a@b.co")
        self.assertTrue(any("PII" in p for p in audit.validate_log_record(sneaky)))

    def test_jsonl_roundtrip(self):
        records = [refresh_record(ts=ts_at(0)), log_record(ts=ts_at(100), cache_age_s=100.0),
                   stale_record(ts=ts_at(300)), cold_record(ts=ts_at(400))]
        text = audit.records_to_jsonl(records)
        self.assertEqual(len(text.splitlines()), 4)
        for line in text.splitlines():
            obj = json.loads(line)
            self.assertEqual(audit.validate_log_record(obj), [])
            self.assertEqual(tuple(obj.keys()), audit.REQUIRED_FIELDS)
        summary = audit.audit_log_lines(text)
        self.assertEqual(summary["invalid_records"], 0)
        self.assertEqual(summary["valid_records"], 4)
        self.assertEqual(summary["total_records"], 4)


class CacheLogAuditAlertTests(unittest.TestCase):
    def test_simulated_mixed_timeline_counts_and_alerts(self):
        records = audit.simulate_ops_log("mixed")
        self.assertEqual(len(records), 21)
        self.assertTrue(all(r["tab"] == "ananta_missions" for r in records))
        for rec in records:
            self.assertEqual(audit.validate_log_record(rec), [], rec)
            self.assertEqual(set(rec), set(audit.REQUIRED_FIELDS))

        events = [r["event"] for r in records]
        self.assertEqual(events.count("cache_hit_fresh"), 9)
        self.assertEqual(events.count("upstream_refresh_ok"), 5)
        self.assertEqual(events.count("stale_cache_fallback"), 5)
        self.assertEqual(events.count("cold_start_upstream_failure"), 2)
        self.assertEqual(events[:6], ["upstream_refresh_ok", "cache_hit_fresh", "cache_hit_fresh",
                                      "upstream_refresh_ok", "cache_hit_fresh", "cache_hit_fresh"])
        self.assertEqual(events[6:9], ["stale_cache_fallback"] * 3)
        stale_codes = [(r["error_code"], r["upstream_status"], r["cache_age_s"])
                       for r in records if r["event"] == "stale_cache_fallback"]
        self.assertEqual(stale_codes[0], ("upstream_timeout", 504, 300.0))
        self.assertEqual(stale_codes[1], ("upstream_timeout", 504, 301.0))
        self.assertEqual(stale_codes[2], ("upstream_timeout", 504, 302.0))
        self.assertEqual(stale_codes[3], ("upstream_invalid_payload", 502, 300.0))
        self.assertEqual(stale_codes[4], ("upstream_5xx", 503, 300.0))
        cold = [r for r in records if r["event"] == "cold_start_upstream_failure"]
        self.assertTrue(all(r["upstream_status"] == 503 and r["cache_age_s"] is None for r in cold))

        summary = audit.audit_log_lines(audit.records_to_jsonl(records))
        self.assertEqual(summary["valid_records"], 21)
        self.assertEqual(summary["invalid_records"], 0)
        self.assertEqual(summary["counts"], {
            "cache_hit_fresh": 9, "upstream_refresh_ok": 5,
            "stale_cache_fallback": 5, "cold_start_upstream_failure": 2,
        })
        self.assertEqual(summary["stale_ratio"], round(5 / 21, 4))
        self.assertEqual(summary["cache_hit_ratio"], round(9 / 14, 4))
        self.assertEqual(summary["max_stale_cache_age_s"], 302.0)
        self.assertEqual(summary["max_cache_age_s"], 302.0)
        self.assertEqual(summary["max_consecutive_failures"], 3)
        self.assertEqual(summary["tabs"], ["ananta_missions"])
        codes = {a["code"]: a["severity"] for a in summary["alerts"]}
        self.assertEqual(codes.get("cold_start_served_empty"), "critical")
        self.assertEqual(codes.get("upstream_failure_burst"), "critical")
        self.assertEqual(codes.get("stale_fallback_ratio_critical"), "critical")
        self.assertNotIn("stale_fallback_ratio_warn", codes)
        self.assertNotIn("cache_hit_ratio_low", codes)
        self.assertEqual(summary["alert_counts"]["critical"], 3)
        self.assertEqual(summary["alert_counts"]["warning"], 0)
        self.assertTrue(summary["blocking"])
        self.assertFalse(summary["ok"])

    def test_simulated_healthy_timeline_has_no_alerts(self):
        records = audit.simulate_ops_log("healthy")
        self.assertEqual(len(records), 12)
        summary = audit.audit_log_lines(audit.records_to_jsonl(records))
        self.assertEqual(summary["counts"]["cache_hit_fresh"], 10)
        self.assertEqual(summary["counts"]["upstream_refresh_ok"], 2)
        self.assertEqual(summary["alerts"], [])
        self.assertEqual(summary["alert_counts"], {"critical": 0, "warning": 0})
        self.assertTrue(summary["ok"])
        self.assertFalse(summary["blocking"])
        self.assertEqual(summary["cache_hit_ratio"], round(10 / 12, 4))
        self.assertIsNone(summary["max_stale_cache_age_s"])

    def test_warn_only_thresholds_stale_ratio_and_age(self):
        records = [log_record(ts=ts_at(i * 100), cache_age_s=100.0) for i in range(15)]
        records.append(stale_record(ts=ts_at(2000), cache_age_s=950.0))
        summary = audit.audit_log_lines(records)
        codes = {a["code"]: a["severity"] for a in summary["alerts"]}
        self.assertEqual(codes, {"stale_fallback_ratio_warn": "warning",
                                 "stale_cache_age_over_3x_ttl": "warning"})
        self.assertEqual(summary["stale_ratio"], round(1 / 16, 4))
        self.assertEqual(summary["max_consecutive_failures"], 1)
        self.assertFalse(summary["blocking"])
        self.assertFalse(summary["ok"])  # warning 있음 → ok 아님, 차단은 아님
        # 정각 300초 stale 은 나이 경보 아님, 901초 이상이 경보 (폴백 비율은 5% warn 로 고정)
        boundary = [log_record(ts=ts_at(i), cache_age_s=100.0) for i in range(19)] + \
                   [stale_record(ts=ts_at(300), cache_age_s=300.0)]
        self.assertEqual({a["code"] for a in audit.audit_log_lines(boundary)["alerts"]},
                         {"stale_fallback_ratio_warn"})
        over = [log_record(ts=ts_at(i), cache_age_s=100.0) for i in range(19)] + \
               [stale_record(ts=ts_at(901), cache_age_s=901.0)]
        self.assertEqual({a["code"] for a in audit.audit_log_lines(over)["alerts"]},
                         {"stale_fallback_ratio_warn", "stale_cache_age_over_3x_ttl"})

    def test_stale_ratio_5pct_boundary(self):
        # 20건 중 1건 = 5.0% → warn (>= 0.05), 20건 중 4건 = 20% → critical (연속 실패는 끊어서 배치)
        one_of_20 = [log_record(ts=ts_at(i)) for i in range(19)] + [stale_record(ts=ts_at(20))]
        warn = audit.audit_log_lines(one_of_20)
        self.assertEqual({a["code"] for a in warn["alerts"]}, {"stale_fallback_ratio_warn"})
        four_of_20 = []
        for i in range(20):
            if i in (3, 8, 13, 18):
                four_of_20.append(stale_record(ts=ts_at(i)))
            else:
                four_of_20.append(log_record(ts=ts_at(i)))
        crit = audit.audit_log_lines(four_of_20)
        self.assertEqual(crit["max_consecutive_failures"], 1)
        self.assertEqual({a["code"] for a in crit["alerts"]}, {"stale_fallback_ratio_critical"})

    def test_cache_hit_ratio_low_warning(self):
        ten_refreshes = [refresh_record(ts=ts_at(i * 300)) for i in range(10)]
        summary = audit.audit_log_lines(ten_refreshes)
        self.assertEqual(summary["cache_hit_ratio"], 0.0)
        self.assertEqual({a["code"] for a in summary["alerts"]}, {"cache_hit_ratio_low"})
        self.assertFalse(summary["blocking"])

        # 표본 9회 미만은 비율 경보를 내지 않는다
        nine = ten_refreshes[:9]
        self.assertEqual(audit.audit_log_lines(nine)["alerts"], [])
        # 히트 비율 50% 정각은 경보 아님
        mixed = [refresh_record(ts=ts_at(i * 300)) for i in range(5)] + \
                [log_record(ts=ts_at(i * 100 + 50), cache_age_s=50.0) for i in range(5)]
        self.assertEqual(audit.audit_log_lines(mixed)["alerts"], [])

    def test_cold_start_and_consecutive_failure_burst(self):
        records = [stale_record(ts=ts_at(0), cache_age_s=300.0),
                   stale_record(ts=ts_at(1), cache_age_s=301.0),
                   stale_record(ts=ts_at(2), cache_age_s=302.0),
                   cold_record(ts=ts_at(3))]
        summary = audit.audit_log_lines(records)
        codes = {a["code"]: a["severity"] for a in summary["alerts"]}
        self.assertEqual(codes["cold_start_served_empty"], "critical")
        self.assertEqual(codes["upstream_failure_burst"], "critical")
        self.assertEqual(codes["stale_fallback_ratio_critical"], "critical")
        self.assertEqual(summary["max_consecutive_failures"], 4)
        self.assertTrue(summary["blocking"])

        # 연속 2회는 burst 아님(2/3 이하) — stale 비율은 critical
        two = records[:2] + [log_record(ts=ts_at(10))]
        s2 = audit.audit_log_lines(two)
        self.assertNotIn("upstream_failure_burst", {a["code"] for a in s2["alerts"]})
        self.assertEqual(s2["max_consecutive_failures"], 2)

        # 성공 갱신이 끼면 연속 수가 끊긴다
        broken = [stale_record(ts=ts_at(0), cache_age_s=300.0),
                  stale_record(ts=ts_at(1), cache_age_s=301.0),
                  refresh_record(ts=ts_at(2)),
                  stale_record(ts=ts_at(3), cache_age_s=300.0)]
        self.assertEqual(audit.audit_log_lines(broken)["max_consecutive_failures"], 2)

    def test_pii_alert_and_invalid_json_line(self):
        good = refresh_record(ts=ts_at(0))
        pii = log_record(ts=ts_at(1), tab="user@example.com")
        text = "\n".join([json.dumps(good, ensure_ascii=False), "{broken json",
                          json.dumps(pii, ensure_ascii=False)])
        summary = audit.audit_log_lines(text)
        self.assertEqual(summary["valid_records"], 1)
        self.assertEqual(summary["invalid_records"], 2)
        self.assertEqual(summary["total_records"], 3)
        self.assertEqual(summary["pii_findings"], 1)
        codes = {a["code"]: a["severity"] for a in summary["alerts"]}
        self.assertEqual(codes.get("pii_in_log"), "critical")
        self.assertEqual(codes.get("invalid_log_records"), "warning")
        self.assertTrue(summary["blocking"])
        self.assertEqual(summary["errors"][0]["line"], 2)
        self.assertEqual(summary["errors"][1]["line"], 3)
        # 오류 메시지에 PII 값 원문이 남지 않는다
        dumped = json.dumps(summary["errors"], ensure_ascii=False)
        self.assertNotIn("user@example.com", dumped)

    def test_empty_log_is_neutral(self):
        summary = audit.audit_log_lines("")
        self.assertEqual(summary["total_records"], 0)
        self.assertEqual(summary["alerts"], [])
        self.assertIsNone(summary["stale_ratio"])
        self.assertIsNone(summary["cache_hit_ratio"])
        self.assertTrue(summary["ok"])


class CacheLogEndToEndTests(unittest.TestCase):
    def test_ananta_rows_feed_cache_and_audit_end_to_end(self):
        rows = make_rows()
        header, grid = grid_of(rows)
        cells_rows = [dict(zip(header, grid_row)) for grid_row in grid]

        report = conn.run_connector(csv_of(rows), fmt="csv", environ={})
        self.assertTrue(report["contract_ok"], report["problems"])
        expected_published = [m["mission"] for m in report["missions"]]

        def decode(raw):
            return [vam.from_sheet_row(dict(r)) for r in raw]

        records = audit.simulate_ops_log(
            "mixed", raw_rows=cells_rows, decode=decode, filter_rows=vam.published_rows,
            tab="ananta_missions")
        self.assertEqual(len(records), 21)
        self.assertTrue(all(r["tab"] == "ananta_missions" for r in records))
        summary = audit.audit_log_lines(audit.records_to_jsonl(records))
        self.assertEqual(summary["invalid_records"], 0)
        self.assertEqual(summary["counts"], {
            "cache_hit_fresh": 9, "upstream_refresh_ok": 5,
            "stale_cache_fallback": 5, "cold_start_upstream_failure": 2,
        })
        self.assertEqual(summary["alert_counts"]["critical"], 3)

        # 캐시가 제공하는 행이 커넥터의 published 산출과 같다 (초안 제외 · 2건)
        cache = cms.SheetCmsCache(lambda now: cells_rows, decode=decode,
                                  filter_rows=vam.published_rows)
        result = cache.get(0)
        self.assertEqual(result.source, "fresh")
        self.assertEqual(result.rows, expected_published)
        self.assertEqual(len(result.rows), 2)
        rec = audit.record_from_result(result, ts=0, tab="ananta_missions", rows_served=len(result.rows))
        self.assertEqual(rec["rows_served"], 2)
        self.assertEqual(audit.validate_log_record(rec), [])

    def test_cli_selftest_and_input_exit_codes(self):
        selftest = subprocess.run([sys.executable, str(LOG_AUDIT)],
                                  capture_output=True, text=True)
        self.assertEqual(selftest.returncode, 0, selftest.stderr)
        self.assertIn("자체 점검 OK", selftest.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            healthy = d / "healthy.jsonl"
            healthy.write_text(audit.records_to_jsonl(audit.simulate_ops_log("healthy")),
                               encoding="utf-8")
            ok = subprocess.run([sys.executable, str(LOG_AUDIT), "--input", str(healthy), "--json"],
                                capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            parsed = json.loads(ok.stdout)
            self.assertTrue(parsed["ok"])
            self.assertEqual(parsed["alerts"], [])

            warn_records = [log_record(ts=ts_at(i * 100), cache_age_s=100.0) for i in range(15)]
            warn_records.append(stale_record(ts=ts_at(2000), cache_age_s=950.0))
            warn = d / "warn.jsonl"
            warn.write_text(audit.records_to_jsonl(warn_records), encoding="utf-8")
            warn_run = subprocess.run([sys.executable, str(LOG_AUDIT), "--input", str(warn)],
                                      capture_output=True, text=True)
            self.assertEqual(warn_run.returncode, 0, warn_run.stderr)
            self.assertIn("stale_fallback_ratio_warn", warn_run.stdout)
            strict_run = subprocess.run(
                [sys.executable, str(LOG_AUDIT), "--input", str(warn), "--strict"],
                capture_output=True, text=True)
            self.assertEqual(strict_run.returncode, 1)

            critical = d / "critical.jsonl"
            critical.write_text(audit.records_to_jsonl(audit.simulate_ops_log("mixed")),
                                encoding="utf-8")
            fail = subprocess.run([sys.executable, str(LOG_AUDIT), "--input", str(critical)],
                                  capture_output=True, text=True)
            self.assertEqual(fail.returncode, 1)
            for code in ("cold_start_served_empty", "upstream_failure_burst",
                         "stale_fallback_ratio_critical"):
                self.assertIn(code, fail.stdout)


# =========================================================================== #
# 3. RLS 정책 재검증 (1e2b9de7 배포본)
# =========================================================================== #
EXPECTED_MATRIX = {
    "search_events": {
        "anon": {"select": False, "insert": False, "update": False, "delete": False},
        "authenticated": {"select": False, "insert": False, "update": False, "delete": False},
        "service_role": {"select": True, "insert": True, "update": True, "delete": True},
    },
    "page_events": {
        "anon": {"select": False, "insert": False, "update": False, "delete": False},
        "authenticated": {"select": False, "insert": False, "update": False, "delete": False},
        "service_role": {"select": True, "insert": True, "update": False, "delete": False},
    },
}


def remove_snippet(sql: str, pattern: str) -> str:
    mutated, n = re.subn(pattern, "", sql, count=1, flags=re.S | re.I)
    assert n == 1, f"패턴이 없습니다: {pattern!r}"
    return mutated


class RlsReverifyTests(unittest.TestCase):
    def setUp(self):
        self.result = rls.audit_schema(SCHEMA_SQL)

    def test_schema_sql_sha256_is_1e2b9de7_deployed_copy(self):
        self.assertEqual(rls.sha256_text(SCHEMA_SQL), SCHEMA_SQL_SHA256)
        self.assertEqual(self.result["schema_sha256"], SCHEMA_SQL_SHA256)
        self.assertIn("d0f75e61", DOC)

    def test_static_audit_has_no_findings(self):
        self.assertTrue(self.result["ok"], self.result["high_findings"])
        self.assertEqual(self.result["high_findings"], [])
        self.assertEqual(self.result["warnings"], [])
        self.assertEqual(self.result["findings"], [])
        self.assertEqual(sorted(self.result["tables"]), ["page_events", "search_events"])
        self.assertGreaterEqual(len(self.result["checks"]), 29)
        self.assertTrue(all(c["ok"] for c in self.result["checks"]),
                        [c for c in self.result["checks"] if not c["ok"]])

    def test_required_check_codes_are_present(self):
        codes = {c["code"] for c in self.result["checks"]}
        for code in (
            "no_security_definer", "no_bypassrls", "no_default_privileges_grant",
            "no_schema_wide_grant", "grants_only_to_service_role",
            "revokes_target_public_roles_only", "tables_expected",
            "no_permissive_public_policy", "policy_expressions_literal",
            "rls_enabled:search_events", "rls_enabled:page_events",
            "table_revoke_public:search_events", "table_revoke_public:page_events",
            "sequence_revoke_public:search_events", "sequence_revoke_public:page_events",
            "sequence_service_role_grant:search_events", "sequence_service_role_grant:page_events",
            "service_role_insert_grant:search_events", "service_role_insert_grant:page_events",
            "append_only_no_update_delete:page_events",
            "columns_whitelist:search_events", "columns_whitelist:page_events",
            "no_pii_columns:search_events", "no_pii_columns:page_events",
            "restrictive_deny_policy:search_events", "restrictive_deny_policy:page_events",
            "search_events_pii_guard_trigger", "no_dml_in_schema",
        ):
            self.assertIn(code, codes)

    def test_role_operation_matrix_reverified_and_matches_122a_evaluator(self):
        self.assertEqual(self.result["matrix"], EXPECTED_MATRIX)
        model = t122.parse_rls_model(SCHEMA_SQL)
        ev = t122.RlsModelEvaluator(model)
        for table in ("search_events", "page_events"):
            self.assertEqual(self.result["matrix"][table], ev.matrix(table), table)
            self.assertEqual(self.result["matrix"][table], t122.rls_reference(model)[table], table)

    def test_public_roles_blocked_on_every_operation(self):
        for table in ("search_events", "page_events"):
            for role in ("anon", "authenticated"):
                for op in ("select", "insert", "update", "delete"):
                    self.assertFalse(self.result["matrix"][table][role][op], f"{table} {role} {op}")
            insert_roles = [r for r, ops in self.result["matrix"][table].items() if ops["insert"]]
            self.assertEqual(insert_roles, ["service_role"], table)
        self.assertFalse(self.result["matrix"]["page_events"]["service_role"]["update"])
        self.assertFalse(self.result["matrix"]["page_events"]["service_role"]["delete"])
        self.assertTrue(self.result["matrix"]["search_events"]["service_role"]["delete"])

    def test_columns_whitelist_reverified(self):
        self.assertEqual(self.result["tables"]["search_events"]["columns"],
                         ["id", "created_at", "session_id", "query_norm", "results", "lang", "is_test"])
        self.assertEqual(self.result["tables"]["page_events"]["columns"],
                         ["id", "created_at", "browser_id", "path", "referrer_host",
                          "utm_source", "utm_medium", "utm_campaign", "lang", "is_test"])
        for table in ("search_events", "page_events"):
            cols = self.result["tables"][table]["columns"]
            for banned in ("email", "phone", "ip_address", "user_agent", "address", "full_name"):
                self.assertNotIn(banned, cols, table)
            policies = self.result["tables"][table]["policies"]
            self.assertEqual(len(policies), 1, table)
            pol = policies[0]
            self.assertFalse(pol["permissive"])
            self.assertEqual(pol["for"], "all")
            self.assertEqual(pol["roles"], ["anon", "authenticated"])
            self.assertEqual(pol["using"], "false")
            self.assertEqual(pol["with_check"], "false")

    def test_injected_high_risk_statements_are_detected(self):
        appended = [
            ("grant select on table public.search_events to anon;", "grants_only_to_service_role"),
            ("grant usage on sequence public.page_events_id_seq to public;", "grants_only_to_service_role"),
            ("grant select on table public.page_events to authenticated;", "grants_only_to_service_role"),
            ("grant all on all tables in schema public to anon;", "no_schema_wide_grant"),
            ("alter default privileges in schema public grant select on tables to anon;",
             "no_default_privileges_grant"),
            ("create or replace function public.evil() returns void language plpgsql "
             "security definer as $$ begin end $$;", "no_security_definer"),
            ("alter role anon bypassrls;", "no_bypassrls"),
            ("create policy open_read on public.search_events as permissive for select to anon "
             "using (true);", "no_permissive_public_policy"),
            ("create policy public_read on public.page_events for select to public using (true);",
             "no_permissive_public_policy"),
            ("grant update on table public.page_events to service_role;",
             "append_only_no_update_delete:page_events"),
        ]
        for snippet, code in appended:
            mutated = rls.audit_schema(SCHEMA_SQL + "\n" + snippet + "\n")
            self.assertFalse(mutated["ok"], snippet)
            high_codes = {f["code"] for f in mutated["high_findings"]}
            self.assertIn(code, high_codes, (snippet, mutated["high_findings"]))
        # append-only 위반은 매트릭스에도 나타난다
        mutated = rls.audit_schema(SCHEMA_SQL + "\ngrant update on table public.page_events to service_role;\n")
        self.assertTrue(mutated["matrix"]["page_events"]["service_role"]["update"])

    def test_removed_protections_are_detected(self):
        cases = [
            (remove_snippet(SCHEMA_SQL,
                            r"alter\s+table\s+public\.search_events\s+enable\s+row\s+level\s+security;"),
             "rls_enabled:search_events"),
            (remove_snippet(SCHEMA_SQL,
                            r"revoke\s+all\s+on\s+table\s+public\.search_events\s+from\s+anon,\s*authenticated;"),
             "table_revoke_public:search_events"),
            (remove_snippet(SCHEMA_SQL,
                            r"revoke\s+all\s+on\s+sequence\s+public\.page_events_id_seq\s+from\s+anon,\s*authenticated;"),
             "sequence_revoke_public:page_events"),
            (remove_snippet(SCHEMA_SQL, r"create\s+policy\s+page_events_deny_public.*?;"),
             "restrictive_deny_policy:page_events"),
            (remove_snippet(SCHEMA_SQL, r"create\s+trigger\s+search_events_guard_pii_trg.*?;"),
             "search_events_pii_guard_trigger"),
            (SCHEMA_SQL.replace(
                "grant select, insert on table public.page_events to service_role;",
                "grant select on table public.page_events to service_role;", 1),
             "service_role_insert_grant:page_events"),
            (SCHEMA_SQL.replace(
                "  constraint page_events_path_format",
                "  email         text,\n  constraint page_events_path_format", 1),
             "columns_whitelist:page_events"),
        ]
        for mutated_sql, code in cases:
            mutated = rls.audit_schema(mutated_sql)
            self.assertFalse(mutated["ok"], code)
            high_codes = {f["code"] for f in mutated["high_findings"]}
            self.assertIn(code, high_codes, (code, mutated["high_findings"]))
            if code == "columns_whitelist:page_events":
                self.assertIn("no_pii_columns:page_events", high_codes)

    def test_warning_level_findings(self):
        # 시퀀스 service_role grant 누락 → warning (high 아님)
        mutated = remove_snippet(
            SCHEMA_SQL,
            r"grant\s+usage,\s*select\s+on\s+sequence\s+public\.search_events_id_seq\s+to\s+service_role;")
        res = rls.audit_schema(mutated)
        self.assertTrue(res["ok"])
        self.assertIn("sequence_service_role_grant:search_events",
                      {f["code"] for f in res["warnings"]})

        unknown_expr = rls.audit_schema(
            SCHEMA_SQL + "\ncreate policy weird on public.search_events as restrictive for select "
                         "to anon using (current_user = 'anon');\n")
        self.assertTrue(unknown_expr["ok"])
        self.assertIn("policy_expressions_literal", {f["code"] for f in unknown_expr["warnings"]})

        dml = rls.audit_schema(SCHEMA_SQL + "\ninsert into public.search_events (query_norm) values ('x');\n")
        self.assertIn("no_dml_in_schema", {f["code"] for f in dml["warnings"]})

    def test_cli_exit_codes_and_json(self):
        ok = subprocess.run([sys.executable, str(RLS_AUDIT)], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("OK", ok.stdout)
        self.assertIn("d0f75e611f73", ok.stdout)

        js = subprocess.run([sys.executable, str(RLS_AUDIT), "--json"], capture_output=True, text=True)
        self.assertEqual(js.returncode, 0, js.stderr)
        parsed = json.loads(js.stdout)
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["matrix"], EXPECTED_MATRIX)

        with tempfile.TemporaryDirectory() as tmp:
            bad = pathlib.Path(tmp) / "bad_schema.sql"
            bad.write_text(SCHEMA_SQL + "\ngrant select on table public.search_events to anon;\n",
                           encoding="utf-8")
            fail = subprocess.run([sys.executable, str(RLS_AUDIT), "--path", str(bad)],
                                  capture_output=True, text=True)
            self.assertEqual(fail.returncode, 1)
            self.assertIn("grants_only_to_service_role", fail.stderr)

    def test_no_db_server_binary_and_limitation_order_documented(self):
        self.assertFalse(any(shutil.which(b) for b in ("postgres", "initdb", "pg_ctl")))
        self.assertTrue(DOC)
        for token in ("실제 Postgres", "미검증", "한계"):
            self.assertIn(token, DOC)


# =========================================================================== #
# 4. 문서 정합성
# =========================================================================== #
class DocumentationTests(unittest.TestCase):
    def test_doc_exists_and_covers_required_topics(self):
        self.assertTrue(DOC_PATH.is_file(), "docs/127a-ananta-sheet-cache-logs-and-rls.md 없음")
        for needle in (
            "127-A", "1e2b9de7", "PR #231", "충돌 0",
            "ananta_sheet_connector_check.py", "validate_ananta_missions_sheet.py",
            "ananta-missions.schema.json", "ananta_missions",
            "not_connected_mock_contract_only",
            "NEXA_ANANTA_SHEET_ID", "GOOGLE_SERVICE_ACCOUNT_EMAIL", "GOOGLE_PRIVATE_KEY",
            "GOOGLE_APPLICATION_CREDENTIALS", "NEXA_ANANTA_SHEET_TAB", "NEXA_ANANTA_SHEET_RANGE",
            "CSV", "TSV", "JSON values", "JSON records",
            "published", "draft", "slug 중복", "official_source_url", "anantagame.com",
            "/ananta/missions/[slug]", "alternates", "zh-Hant", "generateStaticParams",
            "wired_into_build", "미검증",
            "cms_cache_log_audit.py", "cms_cache_sim.py", "JSONL", "300초", "5분", "TTL",
            "ts", "tab", "event", "cache_age_s", "upstream_status", "fallback_used", "error_code",
            "rows_served", "PII",
            "cache_hit_fresh", "upstream_refresh_ok", "stale_cache_fallback",
            "cold_start_upstream_failure",
            "upstream_timeout", "upstream_5xx", "upstream_invalid_payload", "upstream_error",
            "0.05", "0.20", "900", "3회", "critical", "warning",
            "cold_start_served_empty", "upstream_failure_burst", "stale_fallback_ratio_critical",
            "stale_fallback_ratio_warn", "stale_cache_age_over_3x_ttl", "cache_hit_ratio_low",
            "pii_in_log", "invalid_log_records",
            "rls_policy_audit.py", "RLS", "search_events", "page_events",
            "anon", "authenticated", "service_role",
            "enable row level security", "revoke all", "using (false)", "with check (false)",
            "as restrictive", "SECURITY DEFINER", "PUBLIC", "grant", "sequence",
            "d0f75e61", "rls_enabled", "restrictive_deny_policy", "append-only",
            "실제 Postgres", "한계", "psql",
        ):
            self.assertIn(needle, DOC, needle)

    def test_doc_records_actual_verified_numbers(self):
        for needle in ("21", "9", "5", "2", "연속 실패", "29", "d0f75e611f732473",
                       "104 passed", "0 failed"):
            self.assertIn(needle, DOC, needle)


if __name__ == "__main__":
    unittest.main(verbosity=2)
