#!/usr/bin/env python3
"""119-A 회귀 테스트 — 결과 0건 TOP 20 별칭 실반영 · i18n 0건 전수 · missions 10열 CMS 엣지 ·
Supabase search_events / PII 가드 / 14일 KST 재검색 경계 보강.

    python3 -m pytest tests/119a/test_119a_data_cms_supabase.py -v

검증 층
  1) 결과 0건 별칭 실반영 — 118-A 초안 20순위 중 실제 반영 위치(data/apps.json 허브·도구 별칭)와
     search.js 필터 시뮬레이션(quickjs)으로 검색어별 1위 결과 확인 · reserved/blocked 미반영 확인 ·
     초성 키워드(ㄹㅌㅊ·ㄹㄷㅋㄷ) · 10M1NTRNR 미검증(reported) 유지
  2) i18n 0건 — build.py·coupon_pages.py·data(genres·apps·tool-pages) 참조 키 ↔ data/i18n.json
     (ko/en/zh-Hant) 누락 0 · 빈 번역 0 · 0건 안내 문구 키 3언어 존재
  3) missions 10열 CMS 엣지 — published/draft 필터 · slug 중복/형식 · 필수값 공백 · URL/날짜 ·
     10열↔13필드 왕복 무손실(이스케이프·알 수 없는 필드 포함) · 실제 52행 왕복
  4) Supabase search_events · search_pii_guard — 대소문자/공백/전각 우회 변형 · 80자 절단 전 PII 검사 ·
     SQL CHECK 대소문자 무시(~*) · 유효 코드·날짜·초성 오탐 없음
  5) 14일 KST 재검색률 경계 — +1일~+14일 포함 / 당일·+15일·is_test·results<0 제외 / 자정 경계
     (23:59:59 KST vs 00:00:00 KST) · 창 반열린 경계 · SQLite 시뮬레이터 + Python 레퍼런스 교차
실제 Postgres/Supabase 에는 연결하지 않는다(116-A 와 같은 로컬 검증만).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests" / "116a"))

import build as nexa_build  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402
import search_pii_guard as guard  # noqa: E402
import test_116a_supabase_and_pii as t116  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
LANGS = ("ko", "en", "zh-Hant")

DRAFT = json.loads((ROOT / "data" / "drafts" / "118a-zero-result-aliases.json").read_text(encoding="utf-8"))
APPS = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
I18N = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))
I18N_STRINGS = I18N["strings"]
TOOL_PAGES = json.loads((ROOT / "data" / "tool-pages.json").read_text(encoding="utf-8"))
SHARED_JS = (ROOT / "site" / "static" / "js" / "nexa-shared-data.js").read_text(encoding="utf-8")
SEARCH_JS = (ROOT / "site" / "static" / "js" / "search.js").read_text(encoding="utf-8")
BUILD_PY = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
COUPON_PY = (ROOT / "scripts" / "coupon_pages.py").read_text(encoding="utf-8")
SCHEMA_SQL = (ROOT / "supabase" / "schema.sql").read_text(encoding="utf-8")
ANALYTICS_SQL = (ROOT / "supabase" / "analytics.sql").read_text(encoding="utf-8")
REAL_SHEET = json.loads((ROOT / "data" / "game-data" / "silver-palace" / "missions.json").read_text(encoding="utf-8"))


def squish(value: str) -> str:
    return re.sub(r"[\s\u00a0·,./|(){}'\"’\-_·・:;+]+", "", value).lower()


def tool_aliases(slug: str, href: str) -> list[str]:
    for tool in APPS[slug].get("tools") or []:
        if tool.get("href") == href:
            return tool.get("aliases") or []
    raise AssertionError(f"{slug} 에 {href} 도구가 없습니다")


# ---------------------------------------------------------------------------
# 119-A 실반영 매핑 — 순위 → (허브, 범위, 반영 토큰, 기대 1위 URL 접두)
# ---------------------------------------------------------------------------
APPLIED = {
    1: ("lol", "tool:#tab-augments", "보석 건틀릿", "/lol/#tab-augments"),
    2: ("wuwa", "hub", "핫픽스", "/wuwa/"),
    3: ("codes", "hub", "10M1NTRNR", "/codes/"),
    4: ("codes", "tool:#tab-active", "포켓몬 챔피언스 쿠폰", "/codes/#tab-active"),
    5: ("calendar", "tool:#tab-list", "글로벌 챌린지", "/calendar/#tab-list"),
    6: ("wuwa", "tool:#tab-roster", "안나", "/wuwa/#tab-roster"),
    7: ("lol", "tool:#tab-mayhem", "탱커", "/lol/#tab-mayhem"),
    8: ("wuwa", "tool:#tab-roster", "등급표", "/wuwa/#tab-roster"),
    9: ("codes", "hub", "이상한 소포", "/codes/"),
    10: ("lol", "tool:#tab-augments", "양손잡이", "/lol/#tab-augments"),
    12: ("lol", "tool:#tab-augments", "되풀이", "/lol/#tab-augments"),
    13: ("calendar", "tool:#tab-list", "증바람 27.1", "/calendar/#tab-list"),
    14: ("lol", "tool:#tab-mayhem", "메이지", "/lol/#tab-mayhem"),
    15: ("lol", "hub", "롤 증바람 공략", "/lol/#tab-mayhem"),
    16: ("wuwa", "tool:#tab-roster", "루시엘", "/wuwa/#tab-roster"),
    18: ("pokemon", "tool:#tab-rank", "티어표", "/pokemon/#tab-rank"),
    19: ("pokemon", "hub", "레귤레이션 M-D", "/pokemon/"),
    20: ("wuwa", "hub-fallback", "명조 지도", "/wuwa/"),
}
RESERVED_OR_BLOCKED = {
    11: ("증바람 신규 증강", ["증바람 신규 증강", "27.1 신규 증강"]),
    17: ("명조 에코", ["명조 에코", "에코 세팅"]),
}


def _search_ctx(entries: list[dict]):
    import quickjs  # 테스트 환경에만 필요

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


def _dist_entries() -> list[dict] | None:
    path = ROOT / "dist" / "assets" / "data" / "search.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))["entries"]


# =========================================================================== #
# 1. 결과 0건 TOP 20 별칭 실반영
# =========================================================================== #
class ZeroResultAliasAppliedTests(unittest.TestCase):
    def test_applied_tokens_live_in_expected_scope(self):
        self.assertEqual(len(DRAFT["aliases"]), 20)
        for rank, (slug, scope, token, _top) in APPLIED.items():
            self.assertIn(slug, APPS)
            if scope == "hub":
                aliases = APPS[slug]["aliases"]
            elif scope == "tool:#tab-augments":
                aliases = tool_aliases(slug, "#tab-augments")
            elif scope == "tool:#tab-mayhem":
                aliases = tool_aliases(slug, "#tab-mayhem")
            elif scope == "tool:#tab-roster":
                aliases = tool_aliases(slug, "#tab-roster")
            elif scope == "tool:#tab-list":
                aliases = tool_aliases(slug, "#tab-list")
            elif scope == "tool:#tab-rank":
                aliases = tool_aliases(slug, "#tab-rank")
            elif scope == "tool:#tab-active":
                aliases = tool_aliases(slug, "#tab-active")
            elif scope == "hub-fallback":
                # 20위는 신규 가이드(초안 B) — 별칭 실반영 없이 기존 '명조' 별칭으로 허브 폴백만 확인
                aliases = APPS[slug]["aliases"]
                self.assertIn("명조", aliases)
                continue
            else:  # pragma: no cover
                self.fail(f"알 수 없는 범위 {scope}")
            self.assertIn(token, aliases, f"{rank}위 '{token}' 이 {slug}/{scope}에 없음")
            # 대소문자만 다른 중복 별칭 금지
            lowered = [a.lower() for a in aliases]
            self.assertEqual(len(lowered), len(set(lowered)), f"{slug}/{scope} 별칭 중복")

    def test_touched_scope_lists_case_unique(self):
        # 119-A 가 손댄 허브·도구 별칭 목록만 검사(기존 my.aliases 의 MY NEXA/my nexa 대소문자 쌍은 119-A 범위 밖)
        touched = {(slug, "hub") for slug, _scope, _tok, _u in APPLIED.values()}
        touched |= {(slug, scope.split(":", 1)[1]) for slug, scope, _tok, _u in APPLIED.values()
                    if scope.startswith("tool:")}
        for slug, where in sorted(touched):
            aliases = APPS[slug]["aliases"] if where == "hub" else tool_aliases(slug, where)
            lowered = [a.lower() for a in aliases]
            self.assertEqual(len(lowered), len(set(lowered)), f"{slug}/{where} 별칭 대소문자 중복")

    def test_reserved_and_blocked_are_not_applied(self):
        all_alias_tokens: set[str] = set()
        for meta in APPS.values():
            all_alias_tokens.update(squish(a) for a in meta.get("aliases") or [])
            for tool in meta.get("tools") or []:
                all_alias_tokens.update(squish(a) for a in tool.get("aliases") or [])
        for rank, (label, tokens) in RESERVED_OR_BLOCKED.items():
            for token in tokens:
                self.assertNotIn(squish(token), all_alias_tokens,
                                 f"{rank}위({label}) '{token}' 은 reserved/blocked 라 반영하면 안 됨")
        # 10M1NTRNR 미검증 상태 유지 — 254-A 이중 상태: 만료 전 ACTIVE(reported) / 205-A 만료 전환 후 EXPIRED(dead).
        # 205-A 전환본은 ACTIVE 마지막 항목이 빠져 닫는 ] 앞에 쉼표가 남으므로 제거 후 파싱한다.
        def _block(name: str) -> list[dict]:
            raw = re.search(r"var %s = (\[.*?\n  \]);" % name, SHARED_JS, re.S).group(1)
            return json.loads(re.sub(r",\s*\]", "]", raw))

        active = _block("ACTIVE")
        expired = _block("EXPIRED")
        rec = [c for c in active if c.get("code") == "10M1NTRNR"]
        if rec:
            self.assertEqual(len(rec), 1)
            self.assertEqual(rec[0]["s"], "reported")
            self.assertNotIn("verify", rec[0])
            self.assertEqual(rec[0]["expireDate"], "2026-12-31")
            self.assertIn("공식 웹 출처 미확인", rec[0]["note"])
        else:
            ex = [c for c in expired if c.get("code") == "10M1NTRNR"]
            self.assertEqual(len(ex), 1)
            self.assertEqual(ex[0]["s"], "dead")
            self.assertNotIn("verify", ex[0])
            self.assertEqual(ex[0]["expireDate"], "2026-12-31")
            self.assertIn("공식 웹 출처 미확인", ex[0]["note"])
            self.assertIn("2027-01-01 00:00 KST 만료 처리", ex[0]["note"])

    def test_initial_consonant_keywords(self):
        self.assertIn("ㄹㅌㅊ", APPS["tft"]["aliases"])
        self.assertIn("ㄹㄷㅋㄷ", APPS["codes"]["aliases"])
        # 기존 초성 별칭 보존
        for slug, token in (("lol", "ㅈㅂㄹ"), ("pokemon", "ㅍㅋㅁ"), ("silver-palace", "ㅅㅂㅍㄹㅅ")):
            self.assertIn(token, APPS[slug]["aliases"])

    def test_search_index_keys_contain_tokens_all_langs(self):
        entries = _dist_entries()
        if entries is None:
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        for rank, (slug, scope, token, _top) in APPLIED.items():
            if scope == "hub-fallback":
                continue
            words = [w.lower() for w in token.split()]
            for lang in LANGS:
                owners = []
                for e in entries:
                    if e.get("lang") != lang or e.get("slug") != slug:
                        continue
                    key_words = {w.lower() for w in (e.get("keys") or "").split()}
                    if all(w in key_words for w in words):
                        owners.append(e)
                self.assertTrue(owners, f"{rank}위 '{token}' 이 {lang} 색인 {slug} 키에 없음")

    def test_search_filter_top_result_per_rank(self):
        entries = _dist_entries()
        if entries is None:
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        ctx = _search_ctx(entries)
        by_rank = {a["rank"]: a for a in DRAFT["aliases"]}
        for rank, (slug, scope, _token, expect_prefix) in APPLIED.items():
            term = by_rank[rank]["term"]
            raw = ctx.eval(
                "JSON.stringify(__MIRSEARCH__.filter(entries, %s, \"ko\", null, 5))"
                % json.dumps(term, ensure_ascii=False))
            results = json.loads(raw)
            self.assertTrue(results, f"{rank}위 '{term}' 결과 0건")
            top = results[0]
            self.assertTrue(top["url"].startswith(expect_prefix),
                            f"{rank}위 '{term}' 1위 {top['url']} (기대 {expect_prefix})")
            self.assertEqual(top.get("slug"), slug, f"{rank}위 '{term}' 1위 slug {top.get('slug')}")

    def test_initial_search_top_result(self):
        entries = _dist_entries()
        if entries is None:
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        ctx = _search_ctx(entries)
        raw = ctx.eval("JSON.stringify(__MIRSEARCH__.filter(entries, \"ㄹㅌㅊ\", \"ko\", null, 5))")
        results = json.loads(raw)
        self.assertTrue(results, "'ㄹㅌㅊ' 결과 0건")
        self.assertEqual(results[0].get("slug"), "tft", f"'ㄹㅌㅊ' 1위 {results[0].get('slug')}")
        self.assertIn("/tft/", [r["url"] for r in results if r.get("kind") == "game"])
        # ㄹㄷㅋㄷ(리딤 코드) — 게임별 리딤 코드 탭이 먼저고 리딤 코드 센터 허브도 결과에 든다
        raw = ctx.eval("JSON.stringify(__MIRSEARCH__.filter(entries, \"ㄹㄷㅋㄷ\", \"ko\", null, 10))")
        results = json.loads(raw)
        self.assertTrue(results, "'ㄹㄷㅋㄷ' 결과 0건")
        self.assertIn("codes", [r.get("slug") for r in results])
        self.assertTrue(any("/tab-codes" in r["url"] or r["url"].startswith("/codes/") for r in results))


# =========================================================================== #
# 2. i18n 키 누락 0건 전수 검증 (ko / en / zh-Hant)
# =========================================================================== #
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
    # f-문자열 접두 조각('badge.'·'lang.'·'state.game.' 등)은 동적 전개로 이미 대체됨
    return {k for k in refs if not k.endswith(".")}


class I18nCoverageTests(unittest.TestCase):
    def test_all_referenced_keys_exist_in_three_languages(self):
        refs = collect_i18n_refs()
        self.assertGreater(len(refs), 300)
        # `.has()` 로 존재를 먼저 보는 게임별 선택 키(game.S 전용)는 플랫폼 i18n 에 없어도 된다
        optional = set(re.findall(r"\.has\(\s*['\"]([A-Za-z0-9_.\-]+)['\"]", BUILD_PY))
        optional |= set(re.findall(r"t_opt\(\s*['\"]([A-Za-z0-9_.\-]+)['\"]", BUILD_PY))
        missing = sorted(k for k in refs if k not in I18N_STRINGS and k not in optional)
        self.assertEqual(missing, [], f"data/i18n.json 누락 키: {missing}")
        empty = [(k, lang) for k in refs if k in I18N_STRINGS for lang in LANGS
                 if not str(I18N_STRINGS[k].get(lang, "")).strip()]
        self.assertEqual(empty, [], f"빈 번역: {empty}")

    def test_optional_has_guarded_keys_are_documented(self):
        # build.py 가 `.has()` 로 존재를 먼저 확인하는 키는 게임별 i18n.json 에만 있을 수 있다
        has_guarded = set(re.findall(r"\.has\(\s*['\"]([A-Za-z0-9_.\-]+)['\"]", BUILD_PY))
        for key in ("home.countdown.note", "search.empty", "calc.formula.html", "map.roadmap.html"):
            self.assertIn(key, has_guarded, key)

    def test_i18n_file_integrity_all_entries(self):
        self.assertEqual(I18N["languages"], list(LANGS))
        bad = []
        for key, entry in I18N_STRINGS.items():
            if not isinstance(entry, dict):
                bad.append((key, "not-dict"))
                continue
            for lang in LANGS:
                if not str(entry.get(lang, "")).strip():
                    bad.append((key, lang))
        self.assertEqual(bad, [], f"i18n.json 결손: {bad[:10]}")
        self.assertEqual(len(I18N_STRINGS), 741)  # 234-A: 현행 741키(153-A 743 스냅샷에서 2키 감소, hub.ananta.card/desc 존재)

    def test_zero_result_guidance_keys_in_three_languages(self):
        for key in ("search.empty", "hub.search.empty", "search.empty_suggest", "search.empty_tools",
                    "search.empty_report", "search.empty_pii",
                    "search.empty_cta.codes", "search.empty_cta.silver", "search.empty_cta.lol"):
            self.assertIn(key, I18N_STRINGS, key)
            for lang in LANGS:
                self.assertTrue(str(I18N_STRINGS[key].get(lang, "")).strip(), f"{key}.{lang} 비어 있음")

    def test_data_categories_have_search_cat_labels(self):
        cats = set()
        for meta in APPS.values():
            for tool in meta.get("tools") or []:
                if tool.get("cat"):
                    cats.add(tool["cat"])
        for tool in TOOL_PAGES.get("tools", []):
            if tool.get("cat"):
                cats.add(tool["cat"])
        for cat in sorted(cats):
            self.assertIn(f"search.cat.{cat}", I18N_STRINGS, f"search.cat.{cat} 누락")


# =========================================================================== #
# 3. missions 10열 CMS 엣지 케이스
# =========================================================================== #
def make_row(**overrides) -> dict:
    row = {
        "status": "published",
        "slug": "sample-mission",
        "title": "샘플 임무",
        "aliases": ["샘플", "테스트 임무"],
        "next_action": "안내소로 이동",
        "location_or_requirement": "중앙 광장 · 1장",
        "steps": ["도착한다", "조사한다"],
        "game_version": "1.0",
        "verified_at": "2026-12-25",
        "source_url": "https://example.com/guide",
        "category": "초반",
        "tip": "팁",
        "likes": 0,
    }
    row.update(overrides)
    return row


class MissionsCmsEdgeTests(unittest.TestCase):
    def problems(self, rows):
        return vms.validate_rows(rows)

    def test_published_draft_filter_and_duplicate_across_statuses(self):
        rows = [make_row(slug="a-mission", status="published"),
                make_row(slug="b-mission", status="draft"),
                make_row(slug="c-mission", status="published")]
        self.assertEqual([r["slug"] for r in vms.published_rows(rows)], ["a-mission", "c-mission"])
        self.assertEqual([r["slug"] for r in vms.draft_rows(rows)], ["b-mission"])
        self.assertEqual(vms.validate_rows(rows), [])
        # 초안과 공개가 같은 slug → 차단
        dup = rows + [make_row(slug="b-mission", status="published")]
        self.assertTrue(any("slug 중복" in p for p in self.problems(dup)))
        # status는 대소문자 구분 — 'Draft' 는 허용값 아님
        self.assertTrue(any("status" in p for p in self.problems([make_row(status="Draft")])))
        self.assertTrue(any("status" in p for p in self.problems([make_row(status="archived")])))
        self.assertEqual(vms.published_rows([make_row(status="draft")]), [])
        self.assertEqual(vms.draft_rows([make_row(status="published")]), [])

    def test_slug_edges(self):
        bad_slugs = ["Upper-case", "-lead", "trail-", "double--hyphen", "한글-slug", "has space",
                     "under_score", "dot.slug", "a/b", ""]
        for slug in bad_slugs:
            problems = self.problems([make_row(slug=slug)])
            self.assertTrue(any("slug" in p for p in problems), f"slug {slug!r} 차단 실패: {problems}")
        for slug in ("a", "a1", "mission-123", "m-1-2-3"):
            self.assertEqual(self.problems([make_row(slug=slug)]), [], slug)
        # 누락 자체도 차단
        row = make_row()
        row.pop("slug")
        self.assertTrue(any("필수 열 'slug' 누락" in p for p in self.problems([row])))

    def test_required_fields_missing_or_whitespace_blocked(self):
        for col in vms.REQUIRED_COLUMNS:
            if col in vms.LIST_COLUMNS:
                continue
            row = make_row()
            row.pop(col)
            self.assertTrue(any(f"'{col}' 누락" in p for p in self.problems([row])), col)
            ws = make_row(**{col: "   "})
            self.assertTrue(any(f"'{col}'" in p for p in self.problems([ws])), col)
            none_value = make_row(**{col: None})
            self.assertTrue(self.problems([none_value]), col)

    def test_steps_and_aliases_edges(self):
        for bad in ([], ["", "b"], ["ok", "   "], ["ok", 3], "not-a-list"):
            problems = self.problems([make_row(steps=bad)])
            self.assertTrue(any("steps" in p for p in problems), f"steps {bad!r} 차단 실패")
        for bad in (["ok", "OK"], ["ok", " ok "], ["ok", ""], ["ok", 1], "not-a-list"):
            problems = self.problems([make_row(aliases=bad)])
            self.assertTrue(any("aliases" in p for p in problems), f"aliases {bad!r} 차단 실패")
        # aliases 는 선택 열
        row = make_row()
        row.pop("aliases")
        self.assertEqual(self.problems([row]), [])

    def test_dates_edges(self):
        for bad in ("2026-02-29", "2026-13-01", "2026-00-10", "2026-1-5", "20261225",
                    "2026-12-25T00:00", "2026-12-32", "2025-02-29", "not-a-date"):
            problems = self.problems([make_row(verified_at=bad)])
            self.assertTrue(any("verified_at" in p for p in problems), f"날짜 {bad!r} 차단 실패")
        for good in ("2028-02-29", "2026-12-31", "2027-01-01", "2024-02-29"):
            self.assertEqual(self.problems([make_row(verified_at=good)]), [], good)

    def test_url_edges(self):
        for bad in ("ftp://example.com/x", "javascript:alert(1)", "example.com/x", "https://",
                    "http://", "https://exa mple.com", "//example.com", "mailto:a@b.c",
                    "", " https://example.com", "https://example.com/a b"):
            problems = self.problems([make_row(source_url=bad)])
            self.assertTrue(any("source_url" in p for p in problems), f"URL {bad!r} 차단 실패")
        for good in ("https://example.com", "http://example.com/path?q=1#frag",
                     "https://example.com/한글-경로"):
            self.assertEqual(self.problems([make_row(source_url=good)]), [], good)
        # source_url 은 선택(없음·None 허용)
        row = make_row()
        row.pop("source_url")
        self.assertEqual(self.problems([row]), [])
        self.assertEqual(self.problems([make_row(source_url=None)]), [])

    def test_extension_columns_rules(self):
        self.assertTrue(any("category" in p for p in self.problems([make_row(category="")])))
        self.assertTrue(any("category" in p for p in self.problems([make_row(category=3)])))
        self.assertTrue(any("tip" in p for p in self.problems([make_row(tip=3)])))
        for bad_likes in (-1, 1.5, "3", True, False):
            problems = self.problems([make_row(likes=bad_likes)])
            self.assertTrue(any("likes" in p for p in problems), f"likes {bad_likes!r} 차단 실패")
        self.assertEqual(self.problems([make_row(likes=0)]), [])
        self.assertEqual(self.problems([make_row(likes=2_000_000_000)]), [])

    def test_ten_columns_to_thirteen_fields_lossless_roundtrip(self):
        tricky = make_row(
            slug="tricky-mission",
            title="제목 | 파이프 \\ 역슬래시",
            aliases=["a|b", "c\\d", "줄\n바꿈", "탭\t문자"],
            next_action="다음 | 행동 \\ 확인",
            location_or_requirement="조건\n두 줄",
            steps=["1단계 | 선택", "2단계 \\ 경로", "줄\n바꿈"],
            tip="팁\n두 줄",
            likes=7,
            extra_unlisted={"nested": [1, 2, 3]},
        )
        sheet = vms.to_sheet_row(tricky)
        self.assertEqual(list(sheet.keys())[:10], list(vms.SHEET_COLUMNS))
        self.assertEqual(set(sheet.keys()) - set(vms.ALL_COLUMNS), {"extra_unlisted"})
        back = vms.from_sheet_row(sheet)
        self.assertEqual(back, tricky)
        # 13필드 전부 + 10열 시트 문자열이 비지 않음
        for col in vms.SHEET_COLUMNS:
            self.assertTrue(str(sheet[col]).strip(), col)
        self.assertEqual(vms.validate_rows([back]), [])

    def test_optional_blank_cells_are_omitted_and_extras_not_invented(self):
        row = make_row()
        del row["aliases"]
        del row["source_url"]
        del row["tip"]
        del row["likes"]
        sheet = vms.to_sheet_row(row)
        self.assertEqual(sheet["aliases"], "")
        self.assertEqual(sheet["source_url"], "")
        self.assertNotIn("tip", sheet)
        self.assertNotIn("likes", sheet)
        back = vms.from_sheet_row(sheet)
        self.assertEqual(back["aliases"], [])   # 빈 셀 → 빈 목록(손실 아님)
        self.assertNotIn("source_url", back)    # 빈 선택 셀은 키 자체를 남기지 않음
        self.assertNotIn("tip", back)
        self.assertNotIn("likes", back)
        self.assertEqual(back, {"status": "published", "slug": "sample-mission", "title": "샘플 임무",
                                "aliases": [], "next_action": "안내소로 이동",
                                "location_or_requirement": "중앙 광장 · 1장",
                                "steps": ["도착한다", "조사한다"], "game_version": "1.0",
                                "verified_at": "2026-12-25", "category": "초반"})

    def test_list_escape_edge_roundtrip(self):
        values = ["a|b", "c\\d", "e\nf", "g\\|h", "i\\nj"]
        for sep, vals in ((("|"), values), (("\n"), values)):
            cell = vms.encode_list(vals, sep)
            self.assertEqual(vms.decode_list(cell, sep), vals)
        self.assertEqual(vms.decode_list("", "|"), [])
        self.assertEqual(vms.encode_list([], "|"), "")

    def test_real_missions_roundtrip_and_summary(self):
        rows = REAL_SHEET["rows"]
        self.assertEqual(len(rows), 52)
        sheet_rows = vms.to_sheet_rows(rows)
        back = vms.from_sheet_rows(sheet_rows)
        self.assertEqual(back, rows)
        self.assertEqual(vms.validate_rows(back), [])
        summary = vms.summarize(REAL_SHEET)
        self.assertTrue(summary["ok"], summary["problems"][:5])
        self.assertEqual(summary["rows"], 52)
        self.assertEqual(summary["published"], 52)
        self.assertEqual(summary["rows_with_all_10_columns"], 52)
        self.assertEqual(summary["rows_with_all_13_fields"], 52)
        self.assertTrue(summary["roundtrip_lossless"])

    def test_sheet_meta_and_structure_edges(self):
        sheet = {"verified_at": "2026-02-30", "status": "Draft", "rows": [make_row()]}
        problems = vms.validate_sheet(sheet)
        self.assertTrue(any("verified_at" in p for p in problems))
        self.assertTrue(any("status" in p for p in problems))
        self.assertTrue(vms.validate_sheet({"rows": []}))
        self.assertTrue(vms.validate_sheet({"rows": "no"}))
        self.assertTrue(vms.validate_sheet([]))
        self.assertTrue(vms.validate_rows("no"))
        # 시트 행(문자열 셀)도 같은 규칙 — 잘못된 날짜/URL/status 는 시트 행에서도 차단
        sheet_row = vms.to_sheet_row(make_row(source_url="ftp://x", verified_at="2026-02-29",
                                              status="nope"))
        self.assertTrue(vms.validate_rows([sheet_row]))


# =========================================================================== #
# 4. Supabase search_events · search_pii_guard 엣지
# =========================================================================== #
class PiiGuardEdgeTests(unittest.TestCase):
    def test_email_and_url_case_and_whitespace_variants(self):
        blocked = [
            "User@Example.COM", "USER@EXAMPLE.CO.KR", "a.b+c@sub.domain.org",
            "ｕｓｅｒ＠ｅｘａｍｐｌｅ．ｃｏｍ",  # 전각(NFKC)
            "www.example.com", "WWW.EXAMPLE.COM", "Www.Game8.Co.Kr/codes",
            "https://example.com", "HTTPS://EXAMPLE.COM/PATH", "HtTpS://x.io",
            "hTTp://a.b",
        ]
        for text in blocked:
            self.assertIsNone(guard.sanitize_query(text), text)
            self.assertTrue(guard.contains_pii(text), text)

    def test_phone_variants_case_space(self):
        blocked = [
            "010-1234-5678", "01012345678", "010 1234 5678", "010\t1234\t5678",
            "010   1234   5678", "  010-1234-5678  ", "call 010-1234-5678 now",
            "０１０-１２３４-５６７８", "+82 10-1234-5678", "+82-10-1234-5678",
            "02-123-4567", "1588-1234", "1599-0000", "+1 (415) 555-2671",
        ]
        for text in blocked:
            self.assertIsNone(guard.sanitize_query(text), text)
        # 날짜는 전화로 오인하지 않는다
        for text in ("2026-12-25", "2026-12-25 검색", "2026.12.25", "2026/12/25"):
            self.assertFalse(guard.contains_pii(text), text)
            self.assertIsNotNone(guard.sanitize_query(text), text)

    def test_rrn_and_card_variants(self):
        blocked = [
            "900101-1234567", "900101 1234567", "9001011234567",
            "4111-1111-1111-1111", "4111111111111111", "4111 1111 1111 1111",
            "4111-1111-1111-1112", "４１１１-１１１１-１１１１-１１１１",
            "1234567890123456",
        ]
        for text in blocked:
            self.assertIsNone(guard.sanitize_query(text), text)

    def test_normal_queries_not_false_positive(self):
        ok = ["보석 건틀릿", "명조 핫픽스", "10m1ntrnr", "10M1NTRNR", "5A5VAMGNBAV3", "IVYY41SS212I",
              "ㄹㅌㅊ", "ㅁㅈ", "롤토체스 19.2", "패치 26.24", "2026-12-25", "1,234,567",
              "원신 7.3", "20000", "1.0.4", "검색 테스트 123"]
        for text in ok:
            self.assertFalse(guard.contains_pii(text), text)
            self.assertIsNotNone(guard.sanitize_query(text), text)

    def test_pii_checked_before_80_char_truncation(self):
        prefix = "가" * 70
        for tail in (" user@example.com", " www.example.com", " 010-1234-5678", " 900101-1234567",
                     " 4111-1111-1111-1111"):
            text = prefix + tail
            self.assertGreater(len(text), 80)
            self.assertIsNone(guard.sanitize_query(text), tail)
        # 80자 안에서 PII 가 없으면 80자로 절단(폐기 아님) · 끝 공백 trim
        safe = ("가" * 78) + "  나"
        out = guard.sanitize_query(safe)
        self.assertIsNotNone(out)
        self.assertEqual(len(out), 80)
        self.assertEqual(guard.sanitize_query(("가" * 79) + "   나"), "가" * 79)
        self.assertEqual(guard.sanitize_query(("a" * 80)), "a" * 80)
        self.assertEqual(len(guard.sanitize_query("a" * 81)), 80)
        self.assertEqual(guard.sanitize_query("a" * 80 + " b"), "a" * 80)

    def test_whitespace_normalization_and_empty(self):
        self.assertEqual(guard.normalize_term("  명조 \t 핫픽스 \n"), "명조 핫픽스")
        for empty in (None, "", "   ", "\t\n"):
            self.assertIsNone(guard.sanitize_query(empty), repr(empty))
        self.assertEqual(guard.sanitize_query(" 명조   핫픽스 "), "명조 핫픽스")

    def test_sanitize_idempotent_and_keeps_original(self):
        for text in ("  명조   핫픽스 ", "a" * 90, "Ｇｅｎｓｈｉｎ　７.３", "롤토체스 19.2"):
            once = guard.sanitize_query(text)
            self.assertEqual(guard.sanitize_query(once), once, text)
        self.assertEqual(guard.sanitize_query("Ｇｅｎｓｈｉｎ　７.３"), "Ｇｅｎｓｈｉｎ ７.３")

    def test_schema_sql_checks_are_case_insensitive_and_trigger_order(self):
        # 대소문자 무시 정규식(~*) + PII 범주 4종
        for name in ("no_email", "no_url", "no_phone", "no_rrn_card"):
            self.assertIn(f"search_events_query_norm_{name}", SCHEMA_SQL)
        self.assertGreaterEqual(SCHEMA_SQL.count("!~*"), 8)
        # 트리거는 PII 검사 → 80자 절단 순서
        fn = SCHEMA_SQL.split("create or replace function", 1)[1]
        self.assertLess(fn.find("~* '[^[:space:]@]+@"), fn.find("left(new.query_norm, 80)"))
        self.assertIn("23514", fn)
        self.assertIn("before insert or update of query_norm", SCHEMA_SQL)
        self.assertIn("80", SCHEMA_SQL)

    def test_guard_and_sql_share_max_len_and_categories(self):
        self.assertEqual(guard.MAX_LEN, 80)
        names = {name for name, _rx in guard.PII_PATTERNS}
        self.assertTrue({"email", "url", "phone", "phone_kr", "rrn", "card"} <= names)
        src = (ROOT / "scripts" / "search_pii_guard.py").read_text(encoding="utf-8")
        self.assertIn("MAX_LEN = 80", src)
        self.assertIn("80자 절단 전", src)


# =========================================================================== #
# 5. 14일 KST 재검색률 경계 (SQLite 시뮬레이터 + Python 레퍼런스)
# =========================================================================== #
D_REPORT = "2026-12-25"


class ResearchWindowBoundaryTests(unittest.TestCase):
    def test_window_is_half_open_at_kst_midnight(self):
        rows = [
            ("2026-12-11 23:59:59", "w0", "옛검색", 0, False),   # 창 시작 전 → 제외
            ("2026-12-12 00:00:00", "w1", "시작정각", 0, False),  # 창 시작 정각 → 포함
            ("2026-12-25 23:59:59", "w2", "끝직전", 0, False),    # 끝 직전 → 포함
            ("2026-12-26 00:00:00", "w3", "끝정각", 0, False),    # 끝 정각 → 제외
        ]
        sim = t116.Simulator(rows)
        rate = sim.rate(D_REPORT)
        ref = t116.reference_analysis(rows, D_REPORT)
        self.assertEqual(rate["zero_result_events"], 2)  # 시작정각·끝직전
        self.assertEqual(rate, ref["rate"])

    def test_research_offsets_1_to_14_included_0_and_15_excluded(self):
        base = dt.date(2026, 12, 12)
        rows = []
        for k in range(0, 16):
            q = f"검색{k:02d}"
            rows.append(("2026-12-12 12:00:00", f"s{k}a", q, 0, False))       # 0건 이벤트(창 안)
            at = dt.datetime.combine(base + dt.timedelta(days=k), dt.time(12, 0), tzinfo=KST)
            rows.append((at.strftime("%Y-%m-%d %H:%M:%S"), f"s{k}b", q, 5, False))
        sim = t116.Simulator(rows)
        rate = sim.rate(D_REPORT)
        ref = t116.reference_analysis(rows, D_REPORT)
        self.assertEqual(rate["zero_result_events"], 16)
        self.assertEqual(rate["researched_events"], 14)  # +1~+14
        self.assertEqual(rate["researched_rate_pct"], 87.5)
        self.assertEqual(rate, ref["rate"])
        top = {r["query_norm"]: r for r in sim.top20(D_REPORT)}
        for k in range(0, 16):
            expect = 1 <= k <= 14
            self.assertEqual(top[f"검색{k:02d}"]["zero_then_researched"], expect,
                             f"offset +{k}일 → {expect}")

    def test_midnight_boundary_235959_vs_000000(self):
        # zero at 2026-12-15 10:00 KST (d0 = 12-15)
        rows = [
            ("2026-12-15 10:00:00", "z1", "당일밤", 0, False),
            ("2026-12-15 23:59:59", "r1", "당일밤", 3, False),   # 당일 23:59:59 → 제외
            ("2026-12-15 10:00:00", "z2", "다음날정각", 0, False),
            ("2026-12-16 00:00:00", "r2", "다음날정각", 3, False),  # +1일 00:00:00 → 포함
            ("2026-12-15 10:00:00", "z3", "십사일끝", 0, False),
            ("2026-12-29 23:59:59", "r3", "십사일끝", 3, False),   # +14일 23:59:59 → 포함
            ("2026-12-15 10:00:00", "z4", "십오일정각", 0, False),
            ("2026-12-30 00:00:00", "r4", "십오일정각", 3, False),  # +15일 00:00:00 → 제외
            ("2026-12-15 10:00:00", "z5", "전날밤", 0, False),
            ("2026-12-14 23:59:59", "r5", "전날밤", 3, False),     # 0일 전 → 제외
        ]
        sim = t116.Simulator(rows)
        rate = sim.rate(D_REPORT)
        ref = t116.reference_analysis(rows, D_REPORT)
        self.assertEqual(rate["zero_result_events"], 5)
        self.assertEqual(rate["researched_events"], 2)  # 다음날정각(+1)·십사일끝(+14)
        self.assertEqual(rate["researched_rate_pct"], 40.0)
        self.assertEqual(rate, ref["rate"])

    def test_test_flag_and_unknown_results_excluded(self):
        rows = [
            # is_test zero 이벤트 → 분모에서 제외
            ("2026-12-13 09:00:00", "t1", "테스트검색", 0, True),
            ("2026-12-14 12:00:00", "t2", "테스트검색", 5, True),
            # 재검색 이벤트가 is_test → 제외
            ("2026-12-18 14:00:00", "t3", "명조", 0, False),
            ("2026-12-19 15:00:00", "t4", "명조", 7, True),
            # 재검색 이벤트가 results<0 → 제외
            ("2026-12-13 09:00:00", "t5", "증강3택", 0, False),
            ("2026-12-22 10:00:00", "t6", "증강3택", -1, False),
            # 재검색 이벤트 results=0 도 results>=0 이므로 인정
            ("2026-12-13 09:00:00", "t7", "재검색0건", 0, False),
            ("2026-12-14 09:00:00", "t8", "재검색0건", 0, False),
            # 자기 자신 제외(같은 0건 이벤트 1건만)
            ("2026-12-13 09:00:00", "t9", "자기자신", 0, False),
            # 다른 query_norm 은 섞지 않는다
            ("2026-12-13 09:00:00", "t10", "단어A", 0, False),
            ("2026-12-14 09:00:00", "t11", "단어B", 4, False),
            # unknown (results<0) 별도 카운트
            ("2026-12-18 11:00:00", "t12", "로딩검색", -1, False),
        ]
        sim = t116.Simulator(rows)
        rate = sim.rate(D_REPORT)
        ref = t116.reference_analysis(rows, D_REPORT)
        self.assertEqual(rate["zero_result_events"], 6)  # 명조·증강3택·재검색0건(2)·자기자신·단어A
        self.assertEqual(rate["researched_events"], 1)   # 재검색0건(12-13)만
        self.assertEqual(rate["researched_rate_pct"], 16.67)
        self.assertEqual(rate["unknown_results_events"], 2)  # 증강3택 -1 + 로딩검색 -1
        self.assertEqual(rate["test_events_excluded"], 3)  # is_test 0건 t1 + t2 + 재검색 t4
        self.assertEqual(rate, ref["rate"])

    def test_research_outside_window_future_is_accepted_and_self_excluded(self):
        rows = [
            ("2026-12-25 23:59:59", "f1", "원신", 0, False),   # 창 마지막 순간
            ("2026-12-26 00:00:00", "f2", "원신", 6, False),   # +1일 00:00 (창 밖 미래) → 인정
            ("2026-12-25 23:59:59", "f3", "한글한글", 0, False),  # 자기 자신만 → 재검색 아님
        ]
        sim = t116.Simulator(rows)
        rate = sim.rate(D_REPORT)
        ref = t116.reference_analysis(rows, D_REPORT)
        self.assertEqual(rate["zero_result_events"], 2)
        self.assertEqual(rate["researched_events"], 1)
        self.assertEqual(rate, ref["rate"])

    def test_top20_excludes_one_char_and_orders(self):
        rows = [
            ("2026-12-20 09:00:00", "o1", "롤", 0, False),
            ("2026-12-21 10:00:00", "o2", "롤", 3, False),
            ("2026-12-20 09:00:00", "o3", "같은검색", 0, False),
            ("2026-12-20 10:00:00", "o4", "같은검색", 1, False),
            ("2026-12-21 09:00:00", "o5", "같은검색", 0, False),
            ("2026-12-22 09:00:00", "o6", "더많은제로", 0, False),
            ("2026-12-22 10:00:00", "o7", "더많은제로", 0, False),
            ("2026-12-22 11:00:00", "o8", "더많은제로", 2, False),
            ("2026-12-18 11:00:00", "o9", "로딩검색", -1, False),
        ]
        sim = t116.Simulator(rows)
        top = sim.top20(D_REPORT)
        ref = t116.reference_analysis(rows, D_REPORT)
        self.assertEqual([r["query_norm"] for r in top], [r["query_norm"] for r in ref["top20"]])
        self.assertEqual([r["query_norm"] for r in top], ["더많은제로", "같은검색"])  # 1자 롤 제외
        self.assertEqual(top[0]["zero_results"], 2)
        self.assertEqual(top[1]["zero_results"], 2)
        self.assertEqual(top[1]["n"], 3)
        self.assertFalse(top[0]["zero_then_researched"])
        self.assertTrue(top[1]["zero_then_researched"])
        self.assertEqual(sim.one_char(D_REPORT)["one_char_terms"], 1)
        # 1자 검색어도 재검색률 분모에는 포함된다 (롤 1 + 같은검색 2 + 더많은제로 2 = 5)
        self.assertEqual(sim.rate(D_REPORT)["zero_result_events"], 5)
        self.assertEqual(sim.rate(D_REPORT), ref["rate"])

    def test_empty_window_returns_null_rate(self):
        sim = t116.Simulator([("2026-12-18 11:00:00", "e1", "로딩검색", -1, False)])
        rate = sim.rate(D_REPORT)
        self.assertEqual(rate["zero_result_events"], 0)
        self.assertIsNone(rate["researched_rate_pct"])

    def test_analytics_sql_has_1_to_14_boundary_tokens(self):
        for token in ("report_date - 13", "report_date + 1", "zero_date + 1", "zero_date + 15",
                      "is_test = false", "results >= 0", "Asia/Seoul"):
            self.assertIn(token, ANALYTICS_SQL, token)


# =========================================================================== #
# 6. 문서
# =========================================================================== #
class DocumentationTests(unittest.TestCase):
    def test_doc_exists_and_covers_required_topics(self):
        path = ROOT / "docs" / "119a-zero-result-coupons-and-tests.md"
        self.assertTrue(path.is_file(), "docs/119a-zero-result-coupons-and-tests.md 없음")
        doc = path.read_text(encoding="utf-8")
        for needle in ("119-A", "0건 검색어 TOP 20", "실버 팰리스", "원신", "스타레일", "명조",
                       "메이플스토리", "LoL 증바람", "IVYY41SS212I", "5A5VAMGNBAV3", "PJ2KEBRAYSRM",
                       "10M1NTRNR", "D-4", "D-6", "missions", "10열", "search_events",
                       "80자", "14일", "+14일", "+15일", "is_test", "i18n", "zh-Hant"):
            self.assertIn(needle, doc, needle)


if __name__ == "__main__":
    unittest.main(verbosity=2)
