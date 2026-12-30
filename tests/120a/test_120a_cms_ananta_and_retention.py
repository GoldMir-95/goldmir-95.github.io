#!/usr/bin/env python3
"""120-A 회귀 테스트 — ANANTA missions 스키마 매핑 · 10열 CMS 5분 캐시/Stale 폴백 · slug 불변 ·
14일 KST 재검색률 '관찰 미완료 브라우저 분모 제외' 경계 · 초성/i18n/쿠폰 변동 점검.

    python3 -m pytest tests/120a/test_120a_cms_ananta_and_retention.py -v

검증 층
  1) ANANTA 스키마 (data/schemas/ananta-missions.schema.json · data/schemas/ananta-missions.sample.json ·
     scripts/validate_ananta_missions_sheet.py) — 실버 팰리스 10열 공통 기반 + ANANTA 확장 열
     (region·district·chapter·open_world_elements·official_source_url) · published/draft 필터 ·
     slug 중복/필수값 누락 · 제목 변경 시 slug 유지(URL 불변) · 셀 왕복 변환 · CLI
  2) Google Sheets missions 10열 CMS — 5분(300초) TTL 캐시 · Stale 폴백 (scripts/cms_cache_sim.py):
     t=0 신선 → t=299 캐시 히트(업스트림 0회) → t=300/301 만료 갱신 → 실패 시 Stale 폴백 + 경고 플래그 →
     콜드 스타트 실패 시 빈 목록(크래시 없음) · 제목만 바꾼 시트에서도 slug·URL 불변
  3) Supabase 14일 KST 재검색률 — 관찰 기간 [first_seen+1일, first_seen+14일] 이 끝나지 않은
     신규 브라우저(cohort 미완성)를 분모에서 제외 · first_seen = D-14 포함 / D-13 제외 / D 제외 ·
     당일(0일) 제외 · +1~+14일 포함 · +15일 제외 · is_test·results<0·자기 자신 제외 —
     SQLite 시뮬레이터(supabase/analytics.sql ④ 의 SQLite 판) + Python 레퍼런스 교차
  4) search_pii_guard — 이메일·전화·URL 은 null(None) 처리 · 80자 절단 전 PII 검사 · 80자 제한
  5) 한글 초성 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·ㅍㅋㅁ (source 95b1014f ↔ 119-A 93c7753c 실측) · 3언어 i18n 키 누락 0건 ·
     문서 필수 항목
실제 Postgres/Supabase·Google Sheets API 에는 연결하지 않는다(로컬 검증만).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests" / "116a"))

import build as nexa_build  # noqa: E402
import cms_cache_sim as cms  # noqa: E402
import search_pii_guard as guard  # noqa: E402
import validate_ananta_missions_sheet as vam  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402
import test_116a_supabase_and_pii as t116  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
LANGS = ("ko", "en", "zh-Hant")
D = "2026-12-25"

SCHEMA_PATH = ROOT / "data" / "schemas" / "ananta-missions.schema.json"
SAMPLE_PATH = ROOT / "data" / "schemas" / "ananta-missions.sample.json"
LOCATIONS_PATH = ROOT / "data" / "games" / "ananta" / "locations.json"
GAME_META_PATH = ROOT / "data" / "games" / "ananta" / "game_meta.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
SAMPLE = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
LOCATIONS = json.loads(LOCATIONS_PATH.read_text(encoding="utf-8"))
GAME_META = json.loads(GAME_META_PATH.read_text(encoding="utf-8"))
ANALYTICS_SQL = (ROOT / "supabase" / "analytics.sql").read_text(encoding="utf-8")
APPS = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
I18N = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))
I18N_STRINGS = I18N["strings"]
TOOL_PAGES = json.loads((ROOT / "data" / "tool-pages.json").read_text(encoding="utf-8"))
BUILD_PY = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
COUPON_PY = (ROOT / "scripts" / "coupon_pages.py").read_text(encoding="utf-8")
SEARCH_JS = (ROOT / "site" / "static" / "js" / "search.js").read_text(encoding="utf-8")
DOC_PATH = ROOT / "docs" / "120a-ananta-schema-cms-cache-and-retention.md"
DOC = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""

VALIDATOR = ROOT / "scripts" / "validate_ananta_missions_sheet.py"


def make_ananta_row(**over) -> dict:
    row = {
        "status": "published",
        "slug": "sample-mission",
        "title": "샘플 임무",
        "aliases": ["샘플", "테스트 임무"],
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
        "tip": "팁",
        "likes": 0,
    }
    row.update(over)
    return row


def make_sheet(rows) -> dict:
    return {"verified_at": "2026-12-25", "status": "draft", "note": "합성 테스트 시트", "rows": rows}


# =========================================================================== #
# 1. ANANTA missions 스키마 · 검증기
# =========================================================================== #
class AnantaSchemaTests(unittest.TestCase):
    def test_schema_matches_silver_palace_base_10(self):
        cols = SCHEMA["x-nexa-columns"]
        self.assertEqual(tuple(cols["base_10"]), tuple(vms.SHEET_COLUMNS))
        self.assertEqual(cols["sheet_order"], cols["base_10"] + cols["ananta_extension"])
        self.assertEqual(len(cols["sheet_order"]), 18)
        self.assertEqual(tuple(vam.ALL_COLUMNS), tuple(cols["sheet_order"]))
        self.assertEqual(SCHEMA["properties"]["status"]["enum"], list(vms.STATUS_VALUES))
        self.assertEqual(SCHEMA["properties"]["slug"]["pattern"], vms.SLUG_RE.pattern)
        self.assertEqual(tuple(SCHEMA["x-nexa-required-columns"]), vam.REQUIRED_COLUMNS)
        self.assertEqual(set(SCHEMA["properties"]), set(vam.ALL_COLUMNS))
        self.assertIs(SCHEMA["x-nexa"]["wired_into_build"], False)
        self.assertEqual(SCHEMA["x-nexa"]["status"], "draft-proposal")

    def test_ananta_only_columns_are_documented(self):
        extra = set(SCHEMA["x-nexa-columns"]["ananta_extension"])
        self.assertEqual(extra, {"category", "region", "district", "chapter", "open_world_elements",
                                 "official_source_url", "tip", "likes"})
        mapping = SCHEMA["x-nexa-mapping"]
        for col in ("region", "district", "chapter", "open_world_elements", "official_source_url"):
            self.assertIn(col, mapping["ananta_only"])
        self.assertTrue(set(mapping["common_with_silver_palace"]) <= set(vam.ALL_COLUMNS))
        self.assertIn("slug_immutable", SCHEMA["x-nexa-rules"])

    def test_region_district_vocab_from_locations_json(self):
        rmap = vam.region_districts(LOCATIONS)
        self.assertEqual(list(rmap), [c["id"] for c in LOCATIONS["cities"]])
        self.assertEqual(rmap["nova-city"], ["downtown", "residential", "financial", "nightlife"])
        self.assertEqual(rmap["chongxiao"], ["longqi-village", "temple-district"])
        self.assertEqual(SCHEMA["properties"]["region"]["enum"], list(rmap))

    def test_open_world_vocab_from_locations_json(self):
        vocab = vam.open_world_elements_vocab(LOCATIONS)
        self.assertEqual(vocab[:2], ("exploration", "puzzle"))
        for marker in LOCATIONS["marker_types"]:
            self.assertIn(marker["id"], vocab)
        for layer in LOCATIONS["layers"]:
            self.assertIn("layer:" + layer["id"], vocab)
        self.assertEqual(SCHEMA["properties"]["open_world_elements"]["items"]["enum"], list(vocab))

    def test_official_hosts_from_game_meta(self):
        hosts = vam.official_hosts(GAME_META)
        self.assertEqual(hosts, ("www.anantagame.com", "store.steampowered.com", "prtimes.jp"))
        self.assertEqual(tuple(SCHEMA["x-nexa-rules"]["official_source_hosts"]), hosts)
        # investor·wikipedia 는 official_source_url 로 쓰지 않는다
        self.assertNotIn("quartr.com", hosts)
        self.assertNotIn("en.wikipedia.org", hosts)
        self.assertTrue(vam.is_allowed_official_host("www.anantagame.com", hosts))
        self.assertTrue(vam.is_allowed_official_host("anantagame.com", hosts))
        self.assertTrue(vam.is_allowed_official_host("cdn.anantagame.com", hosts))
        self.assertFalse(vam.is_allowed_official_host("anantagame.com.evil.com", hosts))
        self.assertFalse(vam.is_allowed_official_host("example.com", hosts))

    # ---- 샘플 시트 · 필터 · 필수 열 ----
    def test_sample_sheet_is_valid_and_filtered(self):
        summary = vam.summarize(SAMPLE)
        self.assertTrue(summary["ok"], summary["problems"][:5])
        self.assertEqual(summary["rows"], 3)
        self.assertEqual(summary["published"], 1)
        self.assertEqual(summary["draft"], 2)
        self.assertTrue(summary["roundtrip_lossless"])
        published = vam.published_rows(SAMPLE["rows"])
        self.assertEqual([r["slug"] for r in published], ["sample-nova-city-downtown-explore"])
        self.assertEqual([r["slug"] for r in vam.draft_rows(SAMPLE["rows"])],
                         ["sample-chongxiao-longqi-village-collectible", "sample-nova-city-sky-layer-vehicle"])
        # 샘플은 빌드에 연결되지 않는다
        self.assertNotIn("ananta-missions", BUILD_PY)
        self.assertNotIn("ananta-missions", (ROOT / "scripts" / "check_build.py").read_text(encoding="utf-8"))

    def test_published_draft_filter_and_slug_duplicate_across_statuses(self):
        rows = [make_ananta_row(slug="a-mission", status="published"),
                make_ananta_row(slug="b-mission", status="draft"),
                make_ananta_row(slug="c-mission", status="published")]
        self.assertEqual([r["slug"] for r in vam.published_rows(rows)], ["a-mission", "c-mission"])
        self.assertEqual([r["slug"] for r in vam.draft_rows(rows)], ["b-mission"])
        self.assertEqual(vam.validate_ananta_rows(rows), [])
        dup = rows + [make_ananta_row(slug="b-mission", status="published")]
        self.assertTrue(any("slug 중복" in p for p in vam.validate_ananta_rows(dup)))
        self.assertTrue(any("status" in p for p in vam.validate_ananta_rows([make_ananta_row(status="Draft")])))
        self.assertEqual(vam.published_rows([make_ananta_row(status="draft")]), [])

    def test_required_columns_missing_blocked(self):
        self.assertEqual(vam.validate_ananta_rows([make_ananta_row()]), [])
        for col in vam.REQUIRED_COLUMNS:
            row = make_ananta_row()
            row.pop(col)
            problems = vam.validate_ananta_rows([row])
            self.assertTrue(problems, f"필수 열 {col} 누락이 통과됨")
        for col in ("status", "slug", "title", "next_action", "location_or_requirement",
                    "game_version", "verified_at", "category", "region"):
            row = make_ananta_row(**{col: "   "})
            self.assertTrue(vam.validate_ananta_rows([row]), f"공백 {col} 이 통과됨")
        self.assertTrue(any("region" in p for p in vam.validate_ananta_rows([make_ananta_row(region="seoul")])))

    def test_district_must_belong_to_region(self):
        self.assertEqual(vam.validate_ananta_rows([make_ananta_row(region="chongxiao", district="longqi-village")]), [])
        bad = vam.validate_ananta_rows([make_ananta_row(region="nova-city", district="longqi-village")])
        self.assertTrue(any("district" in p for p in bad), bad)
        bad_city = vam.validate_ananta_rows([make_ananta_row(region="chongxiao", district="downtown")])
        self.assertTrue(any("district" in p for p in bad_city))
        self.assertTrue(vam.validate_ananta_rows([make_ananta_row(district="nowhere")]))
        self.assertTrue(vam.validate_ananta_rows([make_ananta_row(district="")]))
        row = make_ananta_row()
        row.pop("district")
        self.assertEqual(vam.validate_ananta_rows([row]), [])

    def test_chapter_and_open_world_elements_rules(self):
        row = make_ananta_row()
        row.pop("chapter")
        self.assertEqual(vam.validate_ananta_rows([row]), [])
        self.assertTrue(vam.validate_ananta_rows([make_ananta_row(chapter="")]))
        self.assertTrue(vam.validate_ananta_rows([make_ananta_row(chapter=3)]))
        valid = ["exploration", "puzzle", "collectible", "shop", "vehicle", "quest", "boss", "npc",
                 "layer:ground", "layer:sky", "layer:underground"]
        self.assertEqual(vam.validate_ananta_rows([make_ananta_row(open_world_elements=valid)]), [])
        self.assertEqual(vam.validate_ananta_rows([make_ananta_row(open_world_elements=[])]), [])
        row = make_ananta_row()
        row.pop("open_world_elements")
        self.assertEqual(vam.validate_ananta_rows([row]), [])
        for bad in (["unknown"], ["exploration", "exploration"], "exploration", ["exploration", ""], [1]):
            self.assertTrue(vam.validate_ananta_rows([make_ananta_row(open_world_elements=bad)]), repr(bad))

    def test_official_source_url_rules(self):
        # published 는 필수, draft 는 옵션
        row = make_ananta_row()
        row.pop("official_source_url")
        self.assertTrue(any("official_source_url" in p for p in vam.validate_ananta_rows([row])))
        draft = make_ananta_row(status="draft")
        draft.pop("official_source_url")
        self.assertEqual(vam.validate_ananta_rows([draft]), [])
        for good in ("https://www.anantagame.com/", "https://anantagame.com/news/1",
                     "https://store.steampowered.com/app/4814120/",
                     "https://prtimes.jp/main/html/rd/p/000000668.000071247.html"):
            self.assertEqual(vam.validate_ananta_rows([make_ananta_row(official_source_url=good)]), [], good)
        for bad in ("https://example.com/guide", "https://quartr.com/events/x", "https://en.wikipedia.org/wiki/ANANTA",
                    "ftp://www.anantagame.com/", "javascript:alert(1)", "", "www.anantagame.com"):
            self.assertTrue(vam.validate_ananta_rows([make_ananta_row(official_source_url=bad)]), bad)

    def test_sheet_roundtrip_lossless(self):
        row = make_ananta_row(extra_unlisted={"nested": [1, 2]})
        sheet = vam.to_sheet_row(row)
        self.assertEqual(list(sheet.keys())[:10], list(vms.SHEET_COLUMNS))
        self.assertEqual(set(sheet.keys()) - set(vam.ALL_COLUMNS), {"extra_unlisted"})
        self.assertEqual(vam.from_sheet_row(sheet), row)
        self.assertEqual(vam.validate_ananta_rows([vam.from_sheet_row(sheet)]), [])
        # 목록 열 이스케이프(| · \ · 줄바꿈) 왕복
        tricky = make_ananta_row(aliases=["a|b", "c\\d", "줄\n바꿈"], steps=["1단계 | 선택", "2단계 \\ 경로"])
        self.assertEqual(vam.from_sheet_row(vam.to_sheet_row(tricky)), tricky)
        # 빈 open_world_elements 셀은 [] 로 돌아온다(aliases 와 같은 목록 열)
        blank = vam.to_sheet_row(make_ananta_row(open_world_elements=[]))
        self.assertEqual(blank["open_world_elements"], "")
        self.assertEqual(vam.from_sheet_row(blank)["open_world_elements"], [])
        # 선택 확장 열이 없으면 시트 행에도 없다
        row2 = make_ananta_row()
        del row2["tip"]
        sheet2 = vam.to_sheet_row(row2)
        self.assertNotIn("tip", sheet2)
        self.assertNotIn("tip", vam.from_sheet_row(sheet2))
        # 시트 행 전체 왕복이 실제 샘플에서 무손실
        self.assertEqual(vam.from_sheet_rows(vam.to_sheet_rows(SAMPLE["rows"])), SAMPLE["rows"])

    def test_sheet_meta_rules_inherited(self):
        self.assertTrue(vam.validate_ananta_sheet({"rows": []}))
        self.assertTrue(vam.validate_ananta_sheet({"verified_at": "2026-02-30", "rows": [make_ananta_row()]}))
        self.assertTrue(vam.validate_ananta_sheet({"status": "Draft", "rows": [make_ananta_row()]}))
        self.assertTrue(vam.validate_ananta_sheet([]))
        self.assertEqual(vam.validate_ananta_sheet(make_sheet([make_ananta_row()])), [])

    # ---- 제목 변경 시 slug 유지 (URL 불변) ----
    def test_title_change_keeps_slug_and_url(self):
        before = make_ananta_row(slug="nova-downtown-safe", title="다운타운 금고 — 1209")
        after = make_ananta_row(slug="nova-downtown-safe", title="다운타운 금고 — 비밀번호 1209 (수정)")
        self.assertEqual(vam.slug_stability_problems([before], [after]), [])
        self.assertEqual(vam.mission_url(before["slug"]), vam.mission_url(after["slug"]))
        self.assertEqual(vam.mission_url("nova-downtown-safe"), "/ananta/missions/nova-downtown-safe")
        self.assertEqual(vam.mission_url("nova-downtown-safe", "en"), "/en/ananta/missions/nova-downtown-safe")
        self.assertEqual(vam.mission_url("nova-downtown-safe", "zh-Hant"),
                         "/zh-hant/ananta/missions/nova-downtown-safe")
        self.assertEqual(vam.to_sheet_row(before)["slug"], vam.to_sheet_row(after)["slug"])

    def test_slug_change_with_same_title_is_violation(self):
        before = make_ananta_row(slug="old-slug", title="같은 제목")
        after = make_ananta_row(slug="new-slug", title="같은 제목  ")
        problems = vam.slug_stability_problems([before], [after])
        self.assertTrue(any("slug 불변 위반" in p for p in problems), problems)
        # 제목을 바꾸면서 slug 도 바꾼 경우 → 이전 slug 가 사라짐으로 오류(의도한 삭제는 removed_slugs)
        moved = make_ananta_row(slug="new-slug", title="다른 제목")
        self.assertTrue(any("이전 slug" in p for p in vam.slug_stability_problems([before], [moved])))
        self.assertEqual(vam.slug_stability_problems([before], [moved], removed_slugs=["old-slug"]), [])
        # 새 slug 추가는 문제 없음
        added = make_ananta_row(slug="brand-new", title="새 임무")
        self.assertEqual(vam.slug_stability_problems([before], [before, added]), [])

    # ---- CLI ----
    def test_cli_exit_codes_and_previous_compare(self):
        ok = subprocess.run([sys.executable, str(VALIDATOR), "--json"], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        parsed = json.loads(ok.stdout)
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["rows"], 3)

        with tempfile.TemporaryDirectory() as tmp:
            bad_path = pathlib.Path(tmp) / "bad.json"
            bad = make_sheet([make_ananta_row(region="seoul", official_source_url="https://example.com/x")])
            bad_path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
            bad_run = subprocess.run([sys.executable, str(VALIDATOR), "--path", str(bad_path)],
                                     capture_output=True, text=True)
            self.assertEqual(bad_run.returncode, 1)
            self.assertIn("region", bad_run.stderr)

            prev_path = pathlib.Path(tmp) / "prev.json"
            cur_path = pathlib.Path(tmp) / "cur.json"
            prev_path.write_text(json.dumps(make_sheet([make_ananta_row(slug="keep-slug", title="원래 제목")]),
                                            ensure_ascii=False), encoding="utf-8")
            cur_path.write_text(json.dumps(make_sheet([make_ananta_row(slug="keep-slug", title="바뀐 제목")]),
                                           ensure_ascii=False), encoding="utf-8")
            same_slug = subprocess.run([sys.executable, str(VALIDATOR), "--path", str(cur_path),
                                        "--previous", str(prev_path)], capture_output=True, text=True)
            self.assertEqual(same_slug.returncode, 0, same_slug.stderr)

            cur_path.write_text(json.dumps(make_sheet([make_ananta_row(slug="other-slug", title="원래 제목")]),
                                           ensure_ascii=False), encoding="utf-8")
            changed = subprocess.run([sys.executable, str(VALIDATOR), "--path", str(cur_path),
                                      "--previous", str(prev_path)], capture_output=True, text=True)
            self.assertEqual(changed.returncode, 1)
            self.assertIn("slug 불변 위반", changed.stderr)


# =========================================================================== #
# 2. 10열 CMS — 5분(300초) TTL 캐시 · Stale 폴백 · slug 불변
# =========================================================================== #
SHEET_ROWS_V1 = [
    {"status": "published", "slug": "constabulary-safe", "title": "강당 금고 비밀번호 — 1209",
     "aliases": "금고|비밀번호", "next_action": "기록관 메모를 읽는다",
     "location_or_requirement": "리버 콘스터블러리 · Act II Scene II", "steps": "이동한다\n입력한다",
     "game_version": "1.0", "verified_at": "2026-12-25", "source_url": "https://example.com/safe"},
    {"status": "draft", "slug": "draft-mission", "title": "초안 임무", "aliases": "",
     "next_action": "대기", "location_or_requirement": "장소", "steps": "1단계",
     "game_version": "1.0", "verified_at": "2026-12-25", "source_url": ""},
]
SHEET_ROWS_V2 = [
    dict(SHEET_ROWS_V1[0], title="강당 금고 — 비밀번호 1209 (제목 수정)"),
    SHEET_ROWS_V1[1],
]


class CmsCacheTests(unittest.TestCase):
    def _cache(self, fetch):
        return cms.SheetCmsCache(fetch)

    def test_ttl_300_seconds_timeline(self):
        state = {"version": 1, "fail": None}
        calls = {"n": 0}

        def fetch(now):
            calls["n"] += 1
            if state["fail"]:
                raise state["fail"]
            return SHEET_ROWS_V1 if state["version"] == 1 else SHEET_ROWS_V2

        cache = self._cache(fetch)
        self.assertEqual(cms.TTL_SECONDS, 300)
        self.assertEqual(cache.ttl_seconds, 300)

        # t=0 — 최초 조회: 업스트림 성공(1회), published 만 노출
        r0 = cache.get(0)
        self.assertEqual(r0.source, "fresh")
        self.assertFalse(r0.stale)
        self.assertIsNone(r0.warning)
        self.assertTrue(r0.upstream_called)
        self.assertEqual(r0.upstream_calls, 1)
        self.assertEqual(r0.fetched_at, 0.0)
        self.assertEqual(r0.cache_age, 0.0)
        self.assertEqual([r["slug"] for r in r0.rows], ["constabulary-safe"])
        self.assertEqual(r0.rows[0]["aliases"], ["금고", "비밀번호"])       # 10열 셀 → 목록 복원
        self.assertEqual(r0.rows[0]["steps"], ["이동한다", "입력한다"])
        self.assertEqual(calls["n"], 1)

        # t=299 — 캐시 히트, 업스트림 호출 0
        r299 = cache.get(299)
        self.assertEqual(r299.source, "cache")
        self.assertFalse(r299.stale)
        self.assertFalse(r299.upstream_called)
        self.assertEqual(r299.upstream_calls, 1)
        self.assertEqual(r299.cache_age, 299.0)
        self.assertEqual(r299.rows, r0.rows)
        self.assertEqual(calls["n"], 1)

        # t=300 — TTL 경계: age >= 300 이면 만료 → 업스트림 재시도(성공: 제목만 바뀐 새 데이터)
        state["version"] = 2
        r300 = cache.get(300)
        self.assertEqual(r300.source, "fresh")
        self.assertTrue(r300.upstream_called)
        self.assertEqual(r300.upstream_calls, 2)
        self.assertEqual(r300.fetched_at, 300.0)
        self.assertEqual(r300.rows[0]["title"], "강당 금고 — 비밀번호 1209 (제목 수정)")
        self.assertEqual(r300.rows[0]["slug"], "constabulary-safe")         # 제목이 바뀌어도 slug 유지
        self.assertEqual(vms.published_rows(r300.rows)[0]["slug"], "constabulary-safe")

        # t=601 — 만료 + 업스트림 5xx/타임아웃 → Stale 캐시 폴백 + 경고 플래그
        state["fail"] = TimeoutError("upstream timeout")
        r601 = cache.get(601)
        self.assertEqual(r601.source, "stale")
        self.assertTrue(r601.stale)
        self.assertEqual(r601.warning, cms.WARN_STALE_FALLBACK)
        self.assertIn("TimeoutError", r601.error)
        self.assertTrue(r601.upstream_called)
        self.assertEqual(r601.upstream_calls, 3)
        self.assertEqual(r601.fetched_at, 300.0)
        self.assertEqual(r601.cache_age, 301.0)
        self.assertEqual(r601.rows, r300.rows)                               # 마지막 성공 데이터 그대로

        # Stale 폴백 뒤에도 캐시는 유지 → 다음 조회도 재시도, 성공하면 갱신
        state["fail"] = RuntimeError("503 Service Unavailable")
        r602 = cache.get(602)
        self.assertEqual(r602.source, "stale")
        self.assertEqual(r602.upstream_calls, 4)
        state["fail"] = None
        r700 = cache.get(700)
        self.assertEqual(r700.source, "fresh")
        self.assertEqual(r700.upstream_calls, 5)
        self.assertEqual(r700.fetched_at, 700.0)

    def test_t301_success_and_failure_paths(self):
        state = {"fail": None, "rows": SHEET_ROWS_V1}

        def fetch(now):
            if state["fail"]:
                raise state["fail"]
            return state["rows"]

        cache = self._cache(fetch)
        r0 = cache.get(0)
        self.assertEqual(r0.upstream_calls, 1)
        # t=301 + 성공 → 갱신된 새 데이터
        state["rows"] = SHEET_ROWS_V2
        r301 = cache.get(301)
        self.assertEqual(r301.source, "fresh")
        self.assertEqual(r301.rows[0]["title"], "강당 금고 — 비밀번호 1209 (제목 수정)")
        self.assertEqual(r301.upstream_calls, 2)
        self.assertEqual(cache.get(500).source, "cache")
        # t=602(=301+301) + 실패(5xx) → Stale 캐시 폴백 + 경고 플래그
        state["fail"] = RuntimeError("500 Internal Server Error")
        r602 = cache.get(602)
        self.assertEqual(r602.source, "stale")
        self.assertTrue(r602.stale)
        self.assertEqual(r602.warning, cms.WARN_STALE_FALLBACK)
        self.assertIn("500", r602.error)
        self.assertEqual(r602.cache_age, 301.0)
        self.assertEqual(r602.rows, r301.rows)
        # t=301 + 실패(타임아웃) 단독 시나리오 — 마지막 성공(301)에서 정확히 301초 뒤
        state2 = {"fail": None, "rows": SHEET_ROWS_V1}

        def fetch2(now):
            if state2["fail"]:
                raise state2["fail"]
            return state2["rows"]

        cache2 = self._cache(fetch2)
        self.assertEqual(cache2.get(0).source, "fresh")
        state2["fail"] = TimeoutError("timeout")
        r301_fail = cache2.get(301)
        self.assertEqual(r301_fail.source, "stale")
        self.assertTrue(r301_fail.stale)
        self.assertEqual(r301_fail.warning, cms.WARN_STALE_FALLBACK)
        self.assertEqual(r301_fail.cache_age, 301.0)
        self.assertEqual(r301_fail.upstream_calls, 2)
        self.assertEqual(r301_fail.rows, cache2.get(0).rows)

    def test_cold_start_failure_returns_empty_without_crash(self):
        def broken(now):
            raise RuntimeError("503 Service Unavailable")

        cache = self._cache(broken)
        result = cache.get(0)        # 예외가 밖으로 나오지 않는다
        self.assertEqual(result.rows, [])
        self.assertEqual(result.source, "empty")
        self.assertFalse(result.stale)
        self.assertEqual(result.warning, cms.WARN_COLD_START_FAILURE)
        self.assertIn("503", result.error)
        self.assertTrue(result.upstream_called)
        self.assertEqual(result.upstream_calls, 1)
        self.assertIsNone(result.fetched_at)
        self.assertIsNone(result.cache_age)

        # 콜드 스타트 실패 뒤 업스트림이 복구되면 정상 신선 응답
        state = {"fail": True}

        def flaky(now):
            if state["fail"]:
                raise TimeoutError("timeout")
            return SHEET_ROWS_V1

        cache2 = self._cache(flaky)
        self.assertEqual(cache2.get(0).warning, cms.WARN_COLD_START_FAILURE)
        state["fail"] = False
        r5 = cache2.get(5)
        self.assertEqual(r5.source, "fresh")
        self.assertEqual([r["slug"] for r in r5.rows], ["constabulary-safe"])

    def test_non_list_payload_is_treated_as_failure(self):
        responses = {"value": None}

        def fetch(now):
            return responses["value"]

        cache = self._cache(fetch)
        responses["value"] = SHEET_ROWS_V1
        self.assertEqual(cache.get(0).source, "fresh")
        responses["value"] = None
        r400 = cache.get(400)
        self.assertEqual(r400.source, "stale")
        self.assertTrue(r400.stale)
        self.assertEqual(r400.warning, cms.WARN_STALE_FALLBACK)

    def test_ttl_boundary_is_half_open(self):
        cache = self._cache(lambda now: SHEET_ROWS_V1)
        self.assertEqual(cache.get(1000).source, "fresh")
        self.assertEqual(cache.get(1299).source, "cache")       # 299초 → 캐시
        self.assertEqual(cache.get(1300).source, "fresh")       # 300초 정각 → 만료(재조회)

    def test_title_edit_keeps_url_but_draft_never_served(self):
        state = {"rows": SHEET_ROWS_V1}
        cache = self._cache(lambda now: state["rows"])
        before = cache.get(0).rows[0]
        state["rows"] = SHEET_ROWS_V2
        after = cache.get(301).rows[0]
        self.assertNotEqual(before["title"], after["title"])
        self.assertEqual(before["slug"], after["slug"])
        self.assertEqual(vam.mission_url(before["slug"]), vam.mission_url(after["slug"]))
        self.assertNotIn("draft-mission", [r["slug"] for r in cache.get(301).rows])
        self.assertEqual([r["slug"] for r in vms.draft_rows([vms.from_sheet_row(SHEET_ROWS_V1[1])])],
                         ["draft-mission"])


# =========================================================================== #
# 3. 14일 KST 재검색률 — 관찰 미완료 브라우저 분모 제외
# =========================================================================== #
COHORT_RATE_SQLITE = """
with bounds as (select ? as win_start, ? as win_end, ? as report_date),
browser_first as (
  select session_id as browser_key,
         min(date(created_at, '+9 hours')) as first_seen
  from search_events
  where is_test = 0
  group by session_id
),
complete_browsers as (
  select bf.browser_key
  from browser_first bf, bounds b
  where bf.first_seen <= date(b.report_date, '-14 days')
),
win as (
  select e.id, e.created_at, e.session_id, e.query_norm, e.results
  from search_events e, bounds b
  where e.created_at >= b.win_start
    and e.created_at < b.win_end
    and e.is_test = 0
),
zero_all as (
  select z.id, z.created_at, z.session_id, z.query_norm,
         date(z.created_at, '+9 hours') as zero_date
  from win z
  where z.results = 0
),
zero_events as (
  select z.id, z.query_norm, z.created_at, z.zero_date
  from zero_all z
  join complete_browsers cb on cb.browser_key = z.session_id
),
researched as (
  select z.id,
    exists (
      select 1
      from search_events r
      where r.query_norm = z.query_norm
        and r.is_test = 0
        and r.results >= 0
        and r.id <> z.id
        and r.created_at >= datetime(z.zero_date, '+1 day', '-9 hours')
        and r.created_at <  datetime(z.zero_date, '+15 days', '-9 hours')
    ) as is_researched
  from zero_events z
)
select
  (select count(*) from zero_events) as zero_result_events,
  coalesce(sum(case when is_researched then 1 else 0 end), 0) as researched_events,
  round(sum(case when is_researched then 1 else 0 end) * 100.0 / nullif(count(*), 0), 2)
    as researched_rate_pct,
  (select count(*) from zero_all z
    where z.session_id not in (select browser_key from complete_browsers)) as excluded_incomplete_events,
  (select count(distinct z.session_id) from zero_all z
    where z.session_id not in (select browser_key from complete_browsers)) as incomplete_browsers,
  (select count(*) from win w
    where w.results < 0
      and w.session_id in (select browser_key from complete_browsers)) as unknown_results_events,
  (select count(*) from search_events e, bounds b
    where e.created_at >= b.win_start and e.created_at < b.win_end
      and e.is_test = 1) as test_events_excluded
from researched
"""


class CohortSimulator(t116.Simulator):
    """116-A Simulator 의 search_events 테이블에 ④ 코호트 재검색률을 더한다.

    session_id 를 브라우저 대리 키로 사용한다(현 스키마의 유일한 익명 키).
    """

    def cohort_rate(self, report_date: str = D) -> dict:
        start, end = t116.window_bounds_utc(report_date)
        row = self.con.execute(COHORT_RATE_SQLITE, (start, end, report_date)).fetchone()
        return {
            "zero_result_events": row[0],
            "researched_events": row[1],
            "researched_rate_pct": row[2],
            "excluded_incomplete_events": row[3],
            "incomplete_browsers": row[4],
            "unknown_results_events": row[5],
            "test_events_excluded": row[6],
        }


def cohort_reference(events, report_date: str = D) -> dict:
    """Python 순수 레퍼런스 — SQLite 와 독립된 구현.

    events: (KST 시각, browser_key, query_norm, results, is_test) 5-튜플 목록
    """
    day = dt.date.fromisoformat(report_date)
    win_start = dt.datetime.combine(day - dt.timedelta(days=13), dt.time.min, tzinfo=KST)
    win_end = dt.datetime.combine(day + dt.timedelta(days=1), dt.time.min, tzinfo=KST)
    complete_cut = day - dt.timedelta(days=14)   # first_seen <= D-14 → 관찰 완료

    parsed = [
        (idx, dt.datetime.fromisoformat(e[0]).replace(tzinfo=KST), e[1], e[2], e[3], bool(e[4]))
        for idx, e in enumerate(events)
    ]
    first_seen: dict[str, dt.date] = {}
    for _idx, at, browser, _q, _res, is_test in parsed:
        if is_test:
            continue
        d0 = at.astimezone(KST).date()
        if browser not in first_seen or d0 < first_seen[browser]:
            first_seen[browser] = d0

    def complete(browser: str) -> bool:
        return browser in first_seen and first_seen[browser] <= complete_cut

    win = [p for p in parsed if win_start <= p[1] < win_end and not p[5]]
    zero_all = [p for p in win if p[4] == 0]
    zero_included = [p for p in zero_all if complete(p[2])]
    zero_excluded = [p for p in zero_all if not complete(p[2])]

    def is_researched(zero) -> bool:
        idx, at, _browser, query, _res, _test = zero
        d0 = at.astimezone(KST).date()
        lo = dt.datetime.combine(d0 + dt.timedelta(days=1), dt.time.min, tzinfo=KST)
        hi = dt.datetime.combine(d0 + dt.timedelta(days=15), dt.time.min, tzinfo=KST)
        return any(
            idx2 != idx and q2 == query and not t2 and r2 >= 0 and lo <= at2 < hi
            for idx2, at2, _b2, q2, r2, t2 in parsed
        )

    researched = sum(1 for z in zero_included if is_researched(z))
    rate = round(researched * 100 / len(zero_included), 2) if zero_included else None
    return {
        "zero_result_events": len(zero_included),
        "researched_events": researched,
        "researched_rate_pct": rate,
        "excluded_incomplete_events": len(zero_excluded),
        "incomplete_browsers": len({z[2] for z in zero_excluded}),
        "unknown_results_events": sum(1 for p in win if p[4] < 0 and complete(p[2])),
        "test_events_excluded": sum(1 for p in parsed if p[5] and win_start <= p[1] < win_end),
    }


# 합성 검색 로그 — 기준일 D = 2026-12-25, 창 [2026-12-12 00:00, 2026-12-26 00:00) KST
# 관찰 완료 경계: first_seen <= 2026-12-11 (= D-14) 포함 / >= 2026-12-12 (= D-13) 제외
# 열: (KST 시각, browser_key, query_norm, results, is_test)
COHORT_ROWS = [
    # ── old: 2026-11-20 첫 검색 → 관찰 완료
    ("2026-11-20 09:00:00", "old", "역사검색", 5, False),
    ("2026-12-11 23:59:59", "old", "옛검색", 0, False),        # 창 시작 전 0건 → 제외
    ("2026-12-12 00:30:00", "old", "옛검색", 3, False),
    ("2026-12-13 10:00:00", "old", "십오일정각", 0, False),
    ("2026-12-28 00:00:00", "old", "십오일정각", 3, False),    # +15일 00:00 → 제외
    ("2026-12-14 10:00:00", "old", "십사일끝", 0, False),
    ("2026-12-28 23:59:59", "old", "십사일끝", 3, False),      # +14일 23:59:59 → 포함 ✓
    ("2026-12-15 10:00:00", "old", "보석건틀릿", 0, False),
    ("2026-12-16 10:00:00", "old", "보석건틀릿", 5, False),    # +1일 → 포함 ✓
    ("2026-12-15 11:00:00", "old", "당일재검색", 0, False),
    ("2026-12-15 23:59:59", "old", "당일재검색", 3, False),    # 당일(0일) → 제외 ✗
    ("2026-12-18 11:00:00", "old", "로딩검색", -1, False),     # results<0 → unknown 별도
    ("2026-12-18 12:00:00", "old", "테스트재검색", 0, False),
    ("2026-12-19 12:00:00", "old", "테스트재검색", 5, True),   # is_test 재검색 → 제외 ✗, test_events_excluded +1
    ("2026-12-19 09:00:00", "old", "자기자신", 0, False),      # 자기 자신만 → ✗
    ("2026-12-19 09:00:00", "old", "단어A", 0, False),
    ("2026-12-20 09:00:00", "old", "단어B", 4, False),         # 다른 query_norm → ✗
    ("2026-12-25 23:59:59", "old", "창끝검색", 0, False),      # 창 끝 직전 0건 → 포함
    ("2026-12-26 00:00:00", "old", "창끝검색", 3, False),      # +1일 00:00 → 포함 ✓
    # ── edge-complete: first_seen = 2026-12-11 = D-14 → 관찰 완료(포함)
    ("2026-12-11 09:00:00", "edge-complete", "역사검색2", 5, False),
    ("2026-12-12 00:00:00", "edge-complete", "경계완료", 0, False),  # 창 시작 정각 → 포함
    ("2026-12-13 00:00:00", "edge-complete", "경계완료", 2, False),  # +1일 00:00 → ✓
    # ── edge-incomplete: first_seen = 2026-12-12 = D-13 → 관찰 미완료(분모 제외)
    ("2026-12-12 09:00:00", "edge-incomplete", "신규검색", 5, False),
    ("2026-12-20 10:00:00", "edge-incomplete", "신규브라우저", 0, False),
    ("2026-12-21 10:00:00", "edge-incomplete", "신규브라우저", 4, False),
    # ── new-today: first_seen = 2026-12-25 = D → 관찰 미완료(분모 제외)
    ("2026-12-25 09:00:00", "new-today", "오늘신규", 0, False),
    # ── tester: 2026-12-01 비테스트 첫 검색 → 관찰 완료. is_test 0건은 통째로 제외
    ("2026-12-01 09:00:00", "tester", "역사검색3", 5, False),
    ("2026-12-18 09:00:00", "tester", "테스트검색", 0, True),
]


class RetentionCohortBoundaryTests(unittest.TestCase):
    def test_first_seen_boundary_d_minus_14_complete_vs_d_minus_13_incomplete(self):
        # A: first_seen = D-14 (2026-12-11) → 관찰 기간 [12-12, 12-25] 이 D+1 00:00 경계에 끝남 → 포함
        case_a = [
            ("2026-12-11 09:00:00", "b", "초기", 5, False),
            ("2026-12-12 10:00:00", "b", "임무A", 0, False),
            ("2026-12-13 10:00:00", "b", "임무A", 3, False),
        ]
        ra = CohortSimulator(case_a).cohort_rate(D)
        self.assertEqual(ra["zero_result_events"], 1)
        self.assertEqual(ra["researched_events"], 1)
        self.assertEqual(ra["researched_rate_pct"], 100.0)
        self.assertEqual(ra["excluded_incomplete_events"], 0)
        self.assertEqual(ra["incomplete_browsers"], 0)
        self.assertEqual(ra, cohort_reference(case_a, D))

        # B: first_seen = D-13 (2026-12-12) → 관찰 기간이 D+2 에 끝남 → 미완료 → 분모 제외
        case_b = [
            ("2026-12-12 09:00:00", "b", "초기", 5, False),
            ("2026-12-12 10:00:00", "b", "임무B", 0, False),
            ("2026-12-13 10:00:00", "b", "임무B", 3, False),   # 재검색이 있어도 분모 제외라 분자도 0
        ]
        rb = CohortSimulator(case_b).cohort_rate(D)
        self.assertEqual(rb["zero_result_events"], 0)
        self.assertEqual(rb["researched_events"], 0)
        self.assertIsNone(rb["researched_rate_pct"])
        self.assertEqual(rb["excluded_incomplete_events"], 1)
        self.assertEqual(rb["incomplete_browsers"], 1)
        self.assertEqual(rb, cohort_reference(case_b, D))

        # C: first_seen = D (2026-12-25, 오늘 신규) → 미완료 → 제외
        case_c = [("2026-12-25 09:00:00", "b", "오늘", 0, False)]
        rc = CohortSimulator(case_c).cohort_rate(D)
        self.assertEqual(rc["zero_result_events"], 0)
        self.assertIsNone(rc["researched_rate_pct"])
        self.assertEqual(rc["excluded_incomplete_events"], 1)
        self.assertEqual(rc["incomplete_browsers"], 1)
        self.assertEqual(rc, cohort_reference(case_c, D))

        # D: 창 이전부터 있던 브라우저(first_seen 2026-11-20) → 포함
        case_d = [
            ("2026-11-20 09:00:00", "b", "초기", 5, False),
            ("2026-12-20 09:00:00", "b", "임무D", 0, False),
            ("2026-12-21 09:00:00", "b", "임무D", 3, False),
        ]
        rd = CohortSimulator(case_d).cohort_rate(D)
        self.assertEqual(rd["zero_result_events"], 1)
        self.assertEqual(rd["researched_events"], 1)
        self.assertEqual(rd["excluded_incomplete_events"], 0)
        self.assertEqual(rd, cohort_reference(case_d, D))

    def test_re_research_offsets_0_to_15_with_complete_browser(self):
        events = [("2026-11-20 09:00:00", "old", "초기", 5, False)]
        base = dt.date(2026, 12, 15)   # zero_date d0 (창 안)
        for k in range(0, 16):
            q = f"검색{k:02d}"
            events.append(("2026-12-15 12:00:00", "old", q, 0, False))
            at = dt.datetime.combine(base + dt.timedelta(days=k), dt.time(12, 0), tzinfo=KST)
            events.append((at.strftime("%Y-%m-%d %H:%M:%S"), "old", q, 5, False))
        sim = CohortSimulator(events)
        rate = sim.cohort_rate(D)
        self.assertEqual(rate["zero_result_events"], 16)
        self.assertEqual(rate["researched_events"], 14)   # +1~+14일만
        self.assertEqual(rate["researched_rate_pct"], 87.5)
        self.assertEqual(rate, cohort_reference(events, D))

    def test_midnight_boundaries_000000_and_235959(self):
        events = [
            ("2026-11-20 09:00:00", "old", "초기", 5, False),
            # 당일 23:59:59 → 제외 / +1일 00:00:00 → 포함
            ("2026-12-15 10:00:00", "old", "당일밤", 0, False),
            ("2026-12-15 23:59:59", "old", "당일밤", 3, False),
            ("2026-12-15 10:00:00", "old", "다음날정각", 0, False),
            ("2026-12-16 00:00:00", "old", "다음날정각", 3, False),
            # +14일 23:59:59 → 포함 / +15일 00:00:00 → 제외
            ("2026-12-15 10:00:00", "old", "십사일끝", 0, False),
            ("2026-12-29 23:59:59", "old", "십사일끝", 3, False),
            ("2026-12-15 10:00:00", "old", "십오일정각", 0, False),
            ("2026-12-30 00:00:00", "old", "십오일정각", 3, False),
        ]
        rate = CohortSimulator(events).cohort_rate(D)
        self.assertEqual(rate["zero_result_events"], 4)
        self.assertEqual(rate["researched_events"], 2)
        self.assertEqual(rate["researched_rate_pct"], 50.0)
        self.assertEqual(rate, cohort_reference(events, D))

    def test_result_window_edges_start_end(self):
        events = [
            ("2026-11-20 09:00:00", "old", "초기", 5, False),
            ("2026-12-11 23:59:59", "old", "시작전", 0, False),   # 창 시작 전 → 제외
            ("2026-12-12 00:00:00", "old", "시작정각", 0, False), # 창 시작 정각 → 포함
            ("2026-12-25 23:59:59", "old", "끝직전", 0, False),   # 끝 직전 → 포함
            ("2026-12-26 00:00:00", "old", "끝정각", 0, False),   # 끝 정각 → 제외
        ]
        rate = CohortSimulator(events).cohort_rate(D)
        self.assertEqual(rate["zero_result_events"], 2)
        self.assertEqual(rate, cohort_reference(events, D))

    def test_is_test_results_negative_self_and_other_query(self):
        events = [
            ("2026-11-20 09:00:00", "old", "초기", 5, False),
            # is_test 0건 → 창에서 제외(별도 test 건수)
            ("2026-12-13 09:00:00", "old", "테스트검색", 0, True),
            ("2026-12-14 12:00:00", "old", "테스트검색", 5, True),
            # is_test 재검색 → 분자 불인정
            ("2026-12-18 14:00:00", "old", "명조", 0, False),
            ("2026-12-19 15:00:00", "old", "명조", 7, True),
            # results<0 재검색 → 불인정, 0건 이벤트도 아님
            ("2026-12-13 09:00:00", "old", "증강3택", 2, False),
            ("2026-12-20 09:00:00", "old", "증강3택", 0, False),
            ("2026-12-22 10:00:00", "old", "증강3택", -1, False),
            # results=0 재검색도 results>=0 이므로 인정
            ("2026-12-13 09:00:00", "old", "재검색0건", 0, False),
            ("2026-12-14 09:00:00", "old", "재검색0건", 0, False),
            # 자기 자신 제외
            ("2026-12-13 09:00:00", "old", "자기자신", 0, False),
            # 다른 query_norm 은 섞지 않는다
            ("2026-12-13 09:00:00", "old", "단어A", 0, False),
            ("2026-12-14 09:00:00", "old", "단어B", 4, False),
            # unknown 별도 카운트
            ("2026-12-18 11:00:00", "old", "로딩검색", -1, False),
        ]
        rate = CohortSimulator(events).cohort_rate(D)
        self.assertEqual(rate["zero_result_events"], 6)   # 명조·증강3택·재검색0건·자기자신·단어A + (증강3택1)...
        self.assertEqual(rate["researched_events"], 1)    # 재검색0건만
        self.assertEqual(rate["researched_rate_pct"], 16.67)
        self.assertEqual(rate["unknown_results_events"], 2)
        self.assertEqual(rate["test_events_excluded"], 3)
        self.assertEqual(rate, cohort_reference(events, D))

    def test_incomplete_browser_events_do_not_enter_denominator_or_numerator(self):
        events = [
            ("2026-12-20 09:00:00", "fresh", "신규", 0, False),    # first_seen 12-20 → 미완료
            ("2026-12-21 09:00:00", "fresh", "신규", 5, False),
            ("2026-11-20 09:00:00", "old", "초기", 5, False),
            ("2026-12-20 09:00:00", "old", "기존", 0, False),
            ("2026-12-21 09:00:00", "old", "기존", 4, False),
        ]
        rate = CohortSimulator(events).cohort_rate(D)
        self.assertEqual(rate["zero_result_events"], 1)          # 기존만
        self.assertEqual(rate["researched_events"], 1)
        self.assertEqual(rate["researched_rate_pct"], 100.0)
        self.assertEqual(rate["excluded_incomplete_events"], 1)
        self.assertEqual(rate["incomplete_browsers"], 1)
        self.assertEqual(rate, cohort_reference(events, D))

    def test_first_seen_ignores_test_events_and_uses_full_history(self):
        # is_test 첫 이벤트는 first_seen 에 쓰지 않는다 → 첫 비테스트가 12-20 이면 미완료
        events = [
            ("2026-11-01 09:00:00", "b", "테스트", 5, True),
            ("2026-12-20 09:00:00", "b", "임무", 0, False),
        ]
        rate = CohortSimulator(events).cohort_rate(D)
        self.assertEqual(rate["zero_result_events"], 0)
        self.assertEqual(rate["excluded_incomplete_events"], 1)
        self.assertEqual(rate["test_events_excluded"], 0)   # 창 밖 is_test
        self.assertEqual(rate, cohort_reference(events, D))

        # 창 밖 전체 이력으로 first_seen 이 정해진다(창 안 첫 이벤트가 아니어도)
        events2 = [
            ("2026-10-01 09:00:00", "b", "옛날", 5, False),
            ("2026-12-20 09:00:00", "b", "임무", 0, False),
            ("2026-12-21 09:00:00", "b", "임무", 2, False),
        ]
        rate2 = CohortSimulator(events2).cohort_rate(D)
        self.assertEqual(rate2["zero_result_events"], 1)
        self.assertEqual(rate2["researched_events"], 1)
        self.assertEqual(rate2, cohort_reference(events2, D))

    def test_synthetic_cohort_dataset_expected_and_reference(self):
        sim = CohortSimulator(COHORT_ROWS)
        rate = sim.cohort_rate(D)
        ref = cohort_reference(COHORT_ROWS, D)
        # 관찰 완료 브라우저(old·edge-complete)의 0건 9건 중 재검색 4건
        self.assertEqual(rate["zero_result_events"], 9)
        self.assertEqual(rate["researched_events"], 4)
        self.assertEqual(rate["researched_rate_pct"], 44.44)
        self.assertEqual(rate["excluded_incomplete_events"], 2)
        self.assertEqual(rate["incomplete_browsers"], 2)
        self.assertEqual(rate["unknown_results_events"], 1)
        self.assertEqual(rate["test_events_excluded"], 2)
        self.assertEqual(rate, ref)

    def test_empty_and_all_incomplete_return_null_rate(self):
        empty = CohortSimulator([]).cohort_rate(D)
        self.assertEqual(empty["zero_result_events"], 0)
        self.assertIsNone(empty["researched_rate_pct"])
        self.assertEqual(empty, cohort_reference([], D))

        only_new = [
            ("2026-12-20 09:00:00", "a", "신규1", 0, False),
            ("2026-12-21 09:00:00", "b", "신규2", 0, False),
        ]
        rate = CohortSimulator(only_new).cohort_rate(D)
        self.assertEqual(rate["zero_result_events"], 0)
        self.assertIsNone(rate["researched_rate_pct"])
        self.assertEqual(rate["excluded_incomplete_events"], 2)
        self.assertEqual(rate["incomplete_browsers"], 2)
        self.assertEqual(rate, cohort_reference(only_new, D))

    def test_analytics_sql_has_cohort_section_tokens(self):
        for token in ("④ 관찰 완료 브라우저 코호트 기준 14일 KST 재검색률",
                      "관찰 미완료 브라우저 분모 제외", "first_seen", "browser_first", "complete_browsers",
                      "bf.first_seen <= p.report_date - 14",
                      "excluded_incomplete_events", "incomplete_browsers",
                      "first_seen + 15 <= report_date + 1",
                      "[first_seen + 1일 00:00 KST, first_seen + 15일 00:00 KST)",
                      "first_seen = D-14", "first_seen = D-13", "first_seen = D"):
            self.assertIn(token, ANALYTICS_SQL, token)


# =========================================================================== #
# 4. PII 마스킹 — 이메일·전화·URL 은 null, 80자 제한
# =========================================================================== #
class PiiMaskingTests(unittest.TestCase):
    def test_email_phone_url_masked_to_null(self):
        for text in ("user@example.com", "User@Example.COM", "010-1234-5678", "01012345678",
                     "https://example.com/path", "www.example.com", "010 1234 5678",
                     "ｕｓｅｒ＠ｅｘａｍｐｌｅ．ｃｏｍ"):
            self.assertIsNone(guard.sanitize_query(text), text)

    def test_80_char_limit_and_pii_checked_before_truncation(self):
        self.assertEqual(guard.MAX_LEN, 80)
        self.assertEqual(len(guard.sanitize_query("가" * 100)), 80)
        self.assertEqual(guard.sanitize_query("가" * 80), "가" * 80)
        self.assertEqual(guard.sanitize_query(" 명조   핫픽스 "), "명조 핫픽스")
        for tail in (" user@example.com", " 010-1234-5678", " https://example.com/x"):
            text = "가" * 70 + tail
            self.assertGreater(len(text), 80)
            self.assertIsNone(guard.sanitize_query(text), tail)

    def test_normal_query_untouched_and_idempotent(self):
        for text in ("실버 팰리스 금고 1209", "원신 7.3", "ㅅㅂㅍㄹㅅ"):
            out = guard.sanitize_query(text)
            self.assertEqual(out, text)
            self.assertEqual(guard.sanitize_query(out), out)


# =========================================================================== #
# 5. 초성 · i18n 0건 · 문서
# =========================================================================== #
INITIAL_QUERIES = {
    "ㅅㅂㅍㄹㅅ": "silver-palace",
    "ㅈㅂㄹ": "lol",
    "ㅍㅋㅁ": "pokemon",
}


def _search_ctx(entries: list[dict]):
    import quickjs

    prelude = r"""
var document = {
  documentElement: { getAttribute: function () { return "ko"; } },
  getElementById: function () { return null; },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  createElement: function () { return { style: {} }; },
  addEventListener: function () {}
};
var window = globalThis;
window.localStorage = { _d: {}, getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); } };
window.addEventListener = function () {};
setTimeout = function () { return 1; };
clearTimeout = function () {};
"""
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(SEARCH_JS)
    ctx.eval("var entries = " + json.dumps(entries, ensure_ascii=False) + ";")
    return ctx


class InitialConsonantAndI18nTests(unittest.TestCase):
    def test_initial_consonant_aliases_present(self):
        for token, slug in INITIAL_QUERIES.items():
            self.assertIn(token, APPS[slug]["aliases"], f"{token} → {slug} 별칭 없음")

    def test_initial_consonant_search_simulation(self):
        entries_path = ROOT / "dist" / "assets" / "data" / "search.json"
        if not entries_path.is_file():
            self.skipTest("dist 없음 — python3 scripts/build.py --clean 후 실행")
        try:
            import quickjs  # noqa: F401
        except ImportError:  # pragma: no cover
            self.skipTest("quickjs 없음")
        entries = json.loads(entries_path.read_text(encoding="utf-8"))["entries"]
        ctx = _search_ctx(entries)
        for token, slug in INITIAL_QUERIES.items():
            raw = ctx.eval("JSON.stringify(__MIRSEARCH__.filter(entries, %s, \"ko\", null, 5))"
                           % json.dumps(token, ensure_ascii=False))
            results = json.loads(raw)
            self.assertTrue(results, f"'{token}' 결과 0건")
            self.assertEqual(results[0].get("slug"), slug, f"'{token}' 1위 {results[0].get('slug')}")
        # 125-A 해소: 119-A(PR #214) 병합 후에는 추가 초성이 실제로 존재한다 — 존재 검증으로 전환
        for added in ("ㄹㅌㅊ", "ㄹㄷㅋㄷ"):
            self.assertIn(added, APPS["tft"]["aliases"] + APPS["codes"]["aliases"])


def collect_i18n_refs() -> set[str]:
    """build.py·coupon_pages.py·data 가 참조하는 플랫폼 i18n 키 전체."""
    refs: set[str] = set()
    for m in re.finditer(r"(?:self\.P|self\.S|game\.S|\bP|\bS)\.(?:get|raw_value|has)\(\s*(['\"])([A-Za-z0-9_.\-]+)\1",
                         BUILD_PY):
        refs.add(m.group(2))
    for m in re.finditer(r"(?<![\w.])(?:self\.t|t)\(\s*(['\"])([A-Za-z0-9_.\-]+)\1", BUILD_PY):
        refs.add(m.group(2))
    for m in re.finditer(r"(?:self\.P|\bP)\.get\(\s*(['\"])([A-Za-z0-9_.\-]+)\1", COUPON_PY):
        refs.add(m.group(2))
    for gs in nexa_build.STATE_GAME_VALUES:
        refs.add(f"state.game.{gs}")
    for ds in nexa_build.STATE_DATA_VALUES:
        refs.add(f"state.data.{ds}")
    refs.update({"badge.active", "badge.upcoming", "badge.new", "badge.soon", "badge.updated"})
    for lang in LANGS:
        refs.add(f"lang.{lang.lower()}")
    for slug, meta in nexa_build.EXTRA_APPS.items():
        for key in ("label_key", "release_note_key"):
            if meta.get(key):
                refs.add(meta[key])
        for item in meta.get("mods", []) or []:
            refs.add(item[0])
        if not any(k in I18N_STRINGS for k in (f"hub.{slug}.card", f"hub.{slug}.desc")):
            refs.add(f"hub.{slug}.card")
    for key, _slug, _href in nexa_build.HUB_TOOLS:
        for part in ("tag", "title", "desc"):
            refs.add(f"hub.tool.{key}.{part}")
    for _fid, key in nexa_build.HUB_CATEGORY_TABS:
        refs.add(key)
    for key, _slug in nexa_build.SEARCH_EMPTY_CTAS:
        refs.add(key)
    for n in range(1, 6):
        refs.add(f"search.pop.{n}")
    cats = {"action", "game", "tool", "stats", "guide", "character", "related"}
    for meta in APPS.values():
        for tool in meta.get("tools") or []:
            if tool.get("cat"):
                cats.add(tool["cat"])
    for tool in TOOL_PAGES.get("tools", []):
        if tool.get("cat"):
            cats.add(tool["cat"])
    for cat in cats:
        refs.add(f"search.cat.{cat}")
    genres = json.loads((ROOT / "data" / "genres.json").read_text(encoding="utf-8"))
    for group in genres.get("groups", []):
        refs.add(f"genre.{group['id']}")
        refs.add(f"genre.{group['id']}.sub")
        for item in group.get("items", []):
            refs.add(item["meta"]["name_key"])
    for page in nexa_build.PAGES:
        refs.add(f"meta.page.{page}")
    refs.update(nexa_build.NAV_KEY.values())
    for value in nexa_build.TOOL_KEY.values():
        refs.add(f"{value}.title")
        refs.add(f"{value}.desc")
    for n in (1, 2, 3):
        refs.add(f"guides.index_faq.{n}.q")
        refs.add(f"guides.index_faq.{n}.a")
    return {k for k in refs if not k.endswith(".")}


class I18nCoverageTests(unittest.TestCase):
    def test_all_referenced_keys_exist_in_three_languages(self):
        refs = collect_i18n_refs()
        self.assertGreater(len(refs), 300)
        optional = set(re.findall(r"\.has\(\s*['\"]([A-Za-z0-9_.\-]+)['\"]", BUILD_PY))
        optional |= set(re.findall(r"t_opt\(\s*['\"]([A-Za-z0-9_.\-]+)['\"]", BUILD_PY))
        missing = sorted(k for k in refs if k not in I18N_STRINGS and k not in optional)
        self.assertEqual(missing, [], f"data/i18n.json 누락 키: {missing}")
        empty = [(k, lang) for k in refs if k in I18N_STRINGS for lang in LANGS
                 if not str(I18N_STRINGS[k].get(lang, "")).strip()]
        self.assertEqual(empty, [], f"빈 번역: {empty}")

    def test_i18n_file_integrity(self):
        self.assertEqual(I18N["languages"], list(LANGS))
        self.assertEqual(len(I18N_STRINGS), 741)  # 234-A: 현행 741키(153-A 743 스냅샷에서 2키 감소, hub.ananta.card/desc 존재)
        bad = []
        for key, entry in I18N_STRINGS.items():
            for lang in LANGS:
                if not str(entry.get(lang, "")).strip():
                    bad.append((key, lang))
        self.assertEqual(bad, [], f"i18n.json 결손: {bad[:10]}")


# =========================================================================== #
# 6. 문서
# =========================================================================== #
class DocumentationTests(unittest.TestCase):
    def test_doc_covers_required_topics(self):
        self.assertTrue(DOC_PATH.is_file(), "docs/120a-ananta-schema-cms-cache-and-retention.md 없음")
        for needle in (
            "120-A", "PR #214", "95b1014f", "93c7753c", "중복 회피",
            "ANANTA", "ananta_missions", "region", "district", "chapter", "open_world_elements",
            "official_source_url", "10열", "published", "draft", "slug", "URL 불변",
            "300초", "5분", "TTL", "Stale", "stale_cache_fallback", "cold_start_upstream_failure",
            "t=299", "t=301", "콜드 스타트",
            "관찰 미완료", "first_seen", "first_seen+1", "first_seen+14", "report_date - 14",
            "분모", "cohort", "D-14", "D-13",
            "ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "ㅍㅋㅁ", "i18n", "zh-Hant", "739", "변동 없음",
            "PII", "80자", "null", "is_test", "results<0", "당일", "+14일", "+15일",
        ):
            self.assertIn(needle, DOC, needle)

    def test_doc_records_audit_evidence(self):
        for needle in ("활성 40", "만료 37", "warn 30", "warn 48", "23:54", "23:00",
                       "PR #214 파일", "충돌 0"):
            self.assertIn(needle, DOC, needle)


if __name__ == "__main__":
    unittest.main(verbosity=2)
