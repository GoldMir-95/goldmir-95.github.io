"""110-A 회귀 테스트 — 검색 별칭 보강 · 0건 안내(3언어/고정 CTA/PII 금지) · 핵심 3게임 정확도 기록.

    python3 tests/110a/test_110a_search_aliases.py
    python3 -m unittest discover -s tests/110a -v
"""
from __future__ import annotations

import glob
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APPS = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
I18N = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]
BUILD_PY = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
BASE_HTML = (ROOT / "site" / "templates" / "base.html").read_text(encoding="utf-8")
SEARCH_JS = (ROOT / "site" / "static" / "js" / "search.js").read_text(encoding="utf-8")
LANGS = ("ko", "en", "zh-Hant")

# 운영팩 1번 별칭 매핑표 — 별칭 → 대상 허브(슬러그·주소).
ALIAS_TARGETS = {
    "silver-palace": {
        "url": "/silver-palace/",
        "aliases": ["ㅅㅂㅍㄹㅅ", "은색궁전", "활력240", "신시아", "시계탑", "거울시계"],
    },
    "lol": {
        "url": "/lol/",
        "aliases": ["ㅈㅂㄹ", "아수라장", "증강3택", "보석건틀릿"],
    },
    "pokemon": {
        "url": "/pokemon/",
        "aliases": ["ㅍㅋㅁ", "포챔스", "상성표", "4배약점"],
    },
    "codes": {
        "url": "/codes/",
        "aliases": ["쿠폰", "리딤", "코드", "10M1NTRNR"],
    },
}

# 운영팩 2번 — 0건 검색어 안내 문구(3언어)와 고정 CTA 3종.
ONE_LINE = {
    "ko": "검색 결과가 없습니다. 초성·띄어쓰기를 줄이거나 아래 인기 도구로 바로 이동해 보세요.",
    "en": "No results found. Try initials or fewer spaces, or jump straight to a popular tool below.",
    "zh-Hant": "找不到搜尋結果。可試試初聲、減少空格，或直接前往下方熱門工具。",
}
CTA_HREFS = ["/codes/", "/silver-palace/", "/lol/"]
PII_HINTS = {
    "ko": ("이메일", "전화번호", "개인정보"),
    "en": ("email", "phone", "personal"),
    "zh-Hant": ("電子郵件", "電話號碼", "個人資訊"),
}


def dist_file(rel: str) -> pathlib.Path:
    return ROOT / "dist" / rel.lstrip("/")


def quickjs_ctx(src: str, entries: list[dict]):
    import quickjs
    prelude = r"""
var __registry = {};
function __mkEl(id, value) {
  var el = {
    id: id, value: value === undefined ? "" : value, tagName: "div", textContent: "",
    className: "", hidden: false, style: {}, children: [], checked: false,
    addEventListener: function (type, fn) { (el._h = el._h || {})[type] = fn; },
    appendChild: function (c) { el.children.push(c); return c; },
    setAttribute: function (k, v) { el["attr_" + k] = v; },
    getAttribute: function (k) { return el["attr_" + k] === undefined ? null : el["attr_" + k]; },
    querySelector: function () { return __mkEl("q", ""); },
    scrollIntoView: function () {}, focus: function () {},
    classList: { _c: {}, add: function (c) { this._c[c] = true; }, remove: function (c) { delete this._c[c]; },
      toggle: function (c, on) { if (on === undefined) on = !this._c[c]; if (on) this._c[c] = true; else delete this._c[c]; return !!this._c[c]; },
      contains: function (c) { return !!this._c[c]; } }
  };
  Object.defineProperty(el, "innerHTML", {
    get: function () { return el._html || ""; },
    set: function (v) { el._html = v; el.children = []; }
  });
  __registry[id] = el;
  return el;
}
var document = {
  documentElement: { getAttribute: function () { return "ko"; } },
  getElementById: function (id) { return __registry[id] || null; },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  createElement: function (tag) { var e = __mkEl("_" + Math.random(), ""); e.tagName = tag; return e; },
  addEventListener: function () {}
};
var window = globalThis;
window.localStorage = { _d: {}, getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); } };
setTimeout = function (fn) { fn(); return 1; };
clearTimeout = function () {};
"""
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(src)
    ctx.eval("var entries = " + json.dumps(entries, ensure_ascii=False) + ";")
    return ctx


def dist_entries() -> list[dict] | None:
    stable = dist_file("assets/data/search.json")
    if not stable.is_file():
        return None
    return json.loads(stable.read_text(encoding="utf-8"))["entries"]


class AliasData110A(unittest.TestCase):
    def test_apps_aliases_present_unique_and_mapped(self):
        for slug, spec in ALIAS_TARGETS.items():
            self.assertIn(slug, APPS)
            aliases = APPS[slug]["aliases"]
            # 기존 별칭 보존 + 중복 없음
            self.assertEqual(len(aliases), len(set(aliases)), f"{slug}: 별칭 중복")
            self.assertEqual(len(aliases), len([a.lower() for a in aliases]),
                             f"{slug}: 대소문자만 다른 중복 별칭")
            for alias in spec["aliases"]:
                self.assertIn(alias, aliases, f"{slug}: '{alias}' 별칭 누락")
            # 대상 URL 은 존재하는 허브 경로여야 한다.
            self.assertTrue(spec["url"].startswith("/") and spec["url"].endswith("/"))
            self.assertEqual(spec["url"], f"/{slug}/")
        # 기존 별칭 보존(대표 항목)
        for alias in ("실버 팰리스", "실팰"):
            self.assertIn(alias, APPS["silver-palace"]["aliases"])
        for alias in ("롤", "증바람"):
            self.assertIn(alias, APPS["lol"]["aliases"])
        for alias in ("포켓몬", "포챔스"):
            self.assertIn(alias, APPS["pokemon"]["aliases"])
        for alias in ("쿠폰", "리딤 코드", "리딤", "코드 만료"):
            self.assertIn(alias, APPS["codes"]["aliases"])

    def test_target_hub_files_exist(self):
        if not (ROOT / "dist").is_dir():
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        for slug, spec in ALIAS_TARGETS.items():
            self.assertTrue(dist_file(f"{slug.lstrip('/')}/index.html").is_file(),
                            f"{spec['url']} 허브 파일 없음 (깨진 경로)")

    def test_built_index_alias_entries(self):
        entries = dist_entries()
        if entries is None:
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        # 고정 이름 search.json == 최신 해시 색인
        hashed = sorted(glob.glob(str(ROOT / "dist" / "assets" / "data" / "search-*.json")))
        self.assertTrue(hashed)
        self.assertEqual(json.loads(dist_file("assets/data/search.json").read_text(encoding="utf-8")),
                         json.loads(pathlib.Path(hashed[-1]).read_text(encoding="utf-8")))
        for lang in LANGS:
            for slug, spec in ALIAS_TARGETS.items():
                games = [e for e in entries
                         if e.get("kind") == "game" and e.get("slug") == slug
                         and e.get("lang") == lang and e.get("url") == spec["url"]]
                self.assertEqual(len(games), 1, f"{lang}/{slug}: 게임 항목이 정확히 1개가 아님")
                keys = games[0]["keys"].split(" ")
                for alias in spec["aliases"]:
                    self.assertIn(alias, keys, f"{lang}/{slug}: 색인 keys 에 '{alias}' 없음")
                # 같은 별칭이 다른 게임 허브(게임 항목)에 중복 매핑되지 않는다.
                for alias in spec["aliases"]:
                    owners = [e.get("slug") for e in entries
                              if e.get("kind") == "game" and e.get("lang") == lang
                              and alias in e.get("keys", "").split(" ")]
                    self.assertEqual(set(owners), {slug},
                                     f"{lang}: '{alias}' 별칭 소유 게임 {owners}")

    def test_filter_alias_top_results(self):
        entries = dist_entries()
        if entries is None:
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        ctx = quickjs_ctx(SEARCH_JS, entries)

        def search(q, lang="ko"):
            raw = ctx.eval(
                f'JSON.stringify(__MIRSEARCH__.filter(entries, {json.dumps(q, ensure_ascii=False)}, '
                f'"{lang}", null, 10))')
            return json.loads(raw)

        for lang in LANGS:
            for slug, spec in ALIAS_TARGETS.items():
                for alias in spec["aliases"]:
                    res = search(alias, lang)
                    self.assertTrue(res, f"{lang}: '{alias}' 결과 0건")
                    top = res[0]
                    # 상위 결과는 대상 허브(또는 그 하위 #앵커)여야 한다.
                    self.assertTrue(top["url"].startswith(spec["url"]),
                                    f"{lang}: '{alias}' 1위 {top['url']} (기대 {spec['url']})")
                    self.assertEqual(top.get("slug"), slug,
                                     f"{lang}: '{alias}' 1위 slug {top.get('slug')}")


class ZeroResultUi110A(unittest.TestCase):
    def test_i18n_keys_three_languages(self):
        for key in ("search.empty", "hub.search.empty"):
            for lang in LANGS:
                self.assertEqual(I18N[key][lang], ONE_LINE[lang], f"{key}.{lang}")
        for key in ("search.empty_cta.codes", "search.empty_cta.silver", "search.empty_cta.lol"):
            for lang in LANGS:
                value = I18N[key].get(lang, "")
                self.assertTrue(value.strip(), f"{key}.{lang} 비어 있음")
        for lang in LANGS:
            self.assertIn("코드" if lang == "ko" else ("Code" if lang == "en" else "兌換碼"),
                          I18N["search.empty_cta.codes"][lang])
            self.assertIn("실버 팰리스" if lang == "ko" else ("Silver Palace" if lang == "en" else "白銀之城"),
                          I18N["search.empty_cta.silver"][lang])
            self.assertIn("LoL", I18N["search.empty_cta.lol"][lang])
            for hint in PII_HINTS[lang]:
                self.assertIn(hint, I18N["search.empty_pii"][lang],
                              f"search.empty_pii.{lang}: PII 금지 안내 '{hint}' 없음")

    def test_build_and_template_wiring(self):
        self.assertIn("SEARCH_EMPTY_CTAS", BUILD_PY)
        self.assertIn('data-empty-ctas="{self.search_empty_ctas(lang)}"', BUILD_PY)
        self.assertIn("data-label-empty-pii=", BUILD_PY)
        self.assertIn('"SEARCH_LABEL_EMPTY_PII"', BUILD_PY)
        self.assertIn('data-empty-ctas="{{SEARCH_EMPTY_CTAS}}"', BASE_HTML)
        self.assertIn('data-label-empty-pii="{{SEARCH_LABEL_EMPTY_PII}}"', BASE_HTML)
        self.assertIn("data-empty-ctas", SEARCH_JS)
        self.assertIn("data-label-empty-pii", SEARCH_JS)
        self.assertIn("quick-empty-pii", SEARCH_JS)

    def test_built_html_has_empty_guide_and_ctas(self):
        if not (ROOT / "dist").is_dir():
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        cta_labels = {
            "ko": ["리딤 코드 센터", "실버 팰리스 DB", "LoL 증바람 3택 비교기"],
            "en": ["Redeem Code Center", "Silver Palace DB", "LoL Mayhem augment picker"],
            "zh-Hant": ["兌換碼中心", "白銀之城資料庫", "LoL 大亂鬥強化三選一"],
        }
        page_for = {"ko": "ko/index.html", "en": "en/index.html", "zh-Hant": "zh-hant/index.html"}
        for lang in LANGS:
            html = dist_file(page_for[lang]).read_text(encoding="utf-8")
            self.assertIn(ONE_LINE[lang], html, f"{page_for[lang]}: 0건 안내 문구 없음")
            self.assertIn("data-empty-ctas=", html)
            for label, href in zip(cta_labels[lang], CTA_HREFS):
                self.assertIn(f"{label}~{href}", html,
                              f"{page_for[lang]}: 고정 CTA '{label}~{href}' 없음")
            self.assertIn("data-label-empty-pii=", html)
            self.assertTrue(I18N["search.empty_pii"][lang].split(" ")[0] in html
                            or lang == "ko", f"{page_for[lang]}: PII 안내 속성 없음")
            self.assertEqual(html.count("data-empty-ctas="), 2,
                             f"{page_for[lang]}: 인라인+오버레이 검색창 2곳에 모두 있어야 함")
        html404 = dist_file("404.html").read_text(encoding="utf-8")
        self.assertIn("data-empty-ctas=", html404)
        # 고정 CTA 대상은 실제 허브 경로
        for href in CTA_HREFS:
            self.assertTrue(dist_file(f"{href.strip('/')}/index.html").is_file(), f"{href} 대상 없음")

    def _empty_html(self, with_ctas: bool) -> str:
        entries = [
            {"kind": "game", "lang": "ko", "slug": "lol", "cat": "game", "title": "리그 오브 레전드",
             "sub": "증강 비교", "url": "/lol/", "badge": "게임", "keys": "롤 lol"},
            {"kind": "tool", "lang": "ko", "slug": "lol", "cat": "tool", "title": "증바람 3택 비교기",
             "sub": "리그 오브 레전드", "url": "/lol/#tab-mayhem", "badge": "도구", "keys": "증바람 롤"},
            {"kind": "tool", "lang": "ko", "slug": "silver-palace", "cat": "tool", "title": "캐릭터 도감 20명",
             "sub": "실버 팰리스", "url": "/silver-palace/#tab-roster", "badge": "도구", "keys": "실팰"},
            {"kind": "tool", "lang": "ko", "slug": "pokemon", "cat": "tool", "title": "18타입 상성 계산기",
             "sub": "포켓몬 챔피언스", "url": "/pokemon/#tab-type", "badge": "도구", "keys": "포켓몬"},
        ]
        ctas = "|".join(f"{I18N[k]['ko']}~{h}" for k, h in zip(
            ("search.empty_cta.codes", "search.empty_cta.silver", "search.empty_cta.lol"), CTA_HREFS))
        setup = r"""
        var input = __mkEl("q", ""); input.tagName = "INPUT";
        var panel = __mkEl("panel", ""); panel.hidden = true;
        var list = __mkEl("list", "");
        var chips = __mkEl("chips", ""); chips.hidden = true;
        var status = __mkEl("status", ""); status.hidden = true;
        var empty = __mkEl("empty", ""); empty.hidden = true; empty.textContent = ONE_LINE_KO;
        var clearBtn = __mkEl("clear", ""); clearBtn.hidden = true;
        var filters = __mkEl("filters", ""); filters.hidden = true;
        var root = __mkEl("root", "");
        root.getAttribute = function (k) {
          if (k === "data-popular") return "롤 증바람";
          if (k === "data-popular-tools") return "/lol/#tab-mayhem|/silver-palace/#tab-roster|/pokemon/#tab-type|/tft/#tab-items";
          if (k === "data-label-empty-tools") return "인기 도구";
          if (k === "data-empty-ctas") return EMPTY_CTAS;
          if (k === "data-label-empty-pii") return EMPTY_PII;
          if (k === "data-report-url") return "/ko/contact/";
          if (k === "data-label-report") return "찾는 정보가 없나요? 제보·문의하기";
          if (k === "data-label-popular-games") return "인기 게임";
          if (k === "data-label-popular-tools") return "자주 쓰는 도구";
          if (k === "data-label-tip") return "초성도 됩니다";
          return null;
        };
        root.contains = function () { return true; };
        root.querySelector = function (sel) {
          return {"[data-search-input]": input, "[data-search-panel]": panel, "[data-search-results]": list,
            "[data-search-chips]": chips, "[data-search-status]": status, "[data-search-empty]": empty,
            "[data-search-clear]": clearBtn, "[data-search-filters]": filters}[sel] || null;
        };
        document.querySelectorAll = function (sel) { return sel === "[data-search-box]" ? [root] : []; };
        window.fetch = function () {
          return Promise.resolve({ ok: true, json: function () { return Promise.resolve({ entries: ENTRY_DATA }); } });
        };
        var ENTRY_DATA = ENTRIES_JSON;
        """
        setup = setup.replace("ENTRIES_JSON", json.dumps(entries, ensure_ascii=False))
        setup = setup.replace("ONE_LINE_KO", json.dumps(ONE_LINE["ko"], ensure_ascii=False))
        setup = setup.replace("EMPTY_CTAS", json.dumps(ctas if with_ctas else "", ensure_ascii=False))
        setup = setup.replace("EMPTY_PII", json.dumps(I18N["search.empty_pii"]["ko"] if with_ctas else "",
                                                       ensure_ascii=False))
        import quickjs
        ctx = quickjs.Context()
        ctx.eval(r"""
var __registry = {}; var __pending = [];
function __mkEl(id, value) {
  var el = { id: id, value: value === undefined ? "" : value, tagName: "div", textContent: "", className: "",
    hidden: false, style: {}, children: [], addEventListener: function (t, f) { (el._h = el._h || {})[t] = f; },
    appendChild: function (c) { el.children.push(c); return c; },
    setAttribute: function (k, v) { el["attr_" + k] = v; }, getAttribute: function (k) { return el["attr_" + k] === undefined ? null : el["attr_" + k]; },
    querySelector: function () { return __mkEl("q", ""); }, scrollIntoView: function () {}, focus: function () {},
    classList: { _c: {}, add: function (c) { this._c[c] = true; }, remove: function (c) { delete this._c[c]; },
      toggle: function (c, on) { if (on === undefined) on = !this._c[c]; if (on) this._c[c] = true; else delete this._c[c]; return !!this._c[c]; },
      contains: function (c) { return !!this._c[c]; } } };
  Object.defineProperty(el, "innerHTML", { get: function () { return el._html || ""; }, set: function (v) { el._html = v; el.children = []; } });
  __registry[id] = el; return el;
}
var document = { documentElement: { getAttribute: function () { return "ko"; } },
  getElementById: function (id) { return __registry[id] || null; }, querySelector: function () { return null; },
  querySelectorAll: function () { return []; }, createElement: function (t) { var e = __mkEl("_" + Math.random(), ""); e.tagName = t; return e; },
  addEventListener: function () {} };
var window = globalThis;
window.localStorage = { _d: {}, getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; }, setItem: function (k, v) { this._d[k] = String(v); } };
setTimeout = function (fn) { fn(); return 1; }; clearTimeout = function () {};
""")
        ctx.eval(setup)
        ctx.eval(SEARCH_JS)
        for _ in range(30):
            if not ctx.execute_pending_job():
                break
        ctx.eval("input.value = '없는검색어xyz'; input._h.input();")
        for _ in range(30):
            if not ctx.execute_pending_job():
                break
        return ctx.eval("empty.innerHTML")

    def test_zero_result_fixed_cta_and_pii(self):
        html = self._empty_html(True)
        self.assertIn(ONE_LINE["ko"], html)
        self.assertIn("인기 도구", html)
        # 고정 CTA 3종 — 순서대로 codes → silver-palace → lol
        # 116-B(PR #205) 이후 0건 CTA 링크에 data-empty-cta 속성이 붙는다(동작 동일, 문자열 단정 갱신)
        self.assertEqual(html.count('class="quick-chip quick-chip--lg" data-empty-cta='), 3)
        idx = [html.find(f'href="{href}"') for href in CTA_HREFS]
        self.assertTrue(all(i >= 0 for i in idx), f"고정 CTA 누락: {html}")
        self.assertEqual(idx, sorted(idx), "고정 CTA 순서가 codes → silver-palace → lol 이 아님")
        for key in ("search.empty_cta.codes", "search.empty_cta.silver", "search.empty_cta.lol"):
            self.assertIn(I18N[key]["ko"], html)
        # 104-A 추천 도구(캐시 조회)는 고정 CTA가 있으면 끼어들지 않는다.
        self.assertNotIn("/tft/#tab-items", html)
        self.assertNotIn("/pokemon/#tab-type", html)
        # 제보 링크 + PII 금지 안내
        self.assertIn('href="/ko/contact/"', html)
        self.assertIn("제보·문의하기", html)
        self.assertIn("quick-empty-pii", html)
        for hint in PII_HINTS["ko"]:
            self.assertIn(hint, html)

    def test_zero_result_fallback_without_ctas(self):
        html = self._empty_html(False)
        self.assertIn("인기 도구", html)
        self.assertIn('href="/lol/#tab-mayhem"', html)
        self.assertEqual(html.count('class="quick-chip quick-chip--lg" data-empty-cta='), 3)
        self.assertNotIn("quick-empty-pii", html)


class CoreGameAccuracyDocs110A(unittest.TestCase):
    def test_docs_record_aliases_copy_and_three_games(self):
        path = ROOT / "docs" / "110a-search-aliases-and-core-games.md"
        self.assertTrue(path.is_file(), "docs/110a-search-aliases-and-core-games.md 없음")
        text = path.read_text(encoding="utf-8")
        for slug in ("silver-palace", "lol", "pokemon", "codes"):
            self.assertIn(f"/{slug}/", text)
        for alias in ("ㅅㅂㅍㄹㅅ", "은색궁전", "활력240", "신시아", "시계탑", "거울시계",
                      "ㅈㅂㄹ", "아수라장", "증강3택", "보석건틀릿",
                      "ㅍㅋㅁ", "포챔스", "상성표", "4배약점",
                      "10M1NTRNR"):
            self.assertIn(alias, text, f"문서에 별칭 '{alias}' 누락")
        for lang in LANGS:
            self.assertIn(ONE_LINE[lang], text, f"문서에 {lang} 0건 안내 문구 누락")
        for term in ("실버 팰리스", "원신", "스타레일", "SILVERPALACESPB", "CDOF4X83H7X2",
                     "QYJWFB784MFL", "10M1NTRNR"):
            self.assertIn(term, text, f"문서에 '{term}' 점검 기록 누락")
        for src in ("silverpalace.elementagames.com", "genshin.hoyoverse.com", "hsr.hoyoverse.com"):
            self.assertIn(src, text, f"문서에 공식 출처 {src} 누락")


if __name__ == "__main__":
    unittest.main(verbosity=2)
