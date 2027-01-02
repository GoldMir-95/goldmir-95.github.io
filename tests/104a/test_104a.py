"""104-A 회귀 테스트 — 날짜/상태 모순 정리 · /ko/ 검색 보정 · LoL·메이플 카드 문구.

    python3 -m unittest discover -s tests/104a -v
    python3 tests/104a/test_104a.py
"""
from __future__ import annotations

import glob
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CAL = (ROOT / "site" / "extra" / "calendar" / "index.html").read_text(encoding="utf-8")
FEED = (ROOT / "site" / "extra" / "feed" / "index.html").read_text(encoding="utf-8")
MY = (ROOT / "site" / "extra" / "my" / "index.html").read_text(encoding="utf-8")
I18N = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]
APPS = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
SEARCH_JS = (ROOT / "site" / "static" / "js" / "search.js").read_text(encoding="utf-8")
BUILD_PY = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
BASE_HTML = (ROOT / "site" / "templates" / "base.html").read_text(encoding="utf-8")

TODAY = "2026-12-24"


def calendar_events() -> dict[str, dict]:
    block = CAL[CAL.find("var EVENTS = ["):CAL.find("];", CAL.find("var EVENTS = ["))]
    out = {}
    for m in re.finditer(r'\{ id: "([^"]+)"(.*?)(?=\{ id: "|\Z)', block, re.S):
        body = m.group(2)
        def grab(key):
            mm = re.search(rf'{key}: "([^"]+)"', body)
            return mm.group(1) if mm else ""
        out[m.group(1)] = {
            "g": grab("g"), "t": grab("t"), "start": grab("start"), "end": grab("end"),
            "title": grab("title"), "short": grab("short"),
        }
    return out


def feed_items() -> list[dict]:
    pat = re.compile(
        r'id: "([^"]+)", g: "([^"]+)", t: "([^"]+)", date: "([^"]+)"'
        r'(?:, end: "([^"]+)")?(?:, status: "([^"]+)")?'
    )
    return [{"id": m.group(1), "g": m.group(2), "t": m.group(3), "date": m.group(4),
             "end": m.group(5) or "", "status": m.group(6) or ""}
            for m in pat.finditer(FEED)]


def quickjs_ctx(src: str, entries: list[dict], root_attrs: dict | None = None):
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
    ctx.eval(SEARCH_JS)
    ctx.eval("var entries = " + json.dumps(entries, ensure_ascii=False) + ";")
    return ctx


class CalendarDateStatus104A(unittest.TestCase):
    def test_ananta_release_is_upcoming(self):
        events = calendar_events()
        self.assertEqual(events["a-release"]["start"], "2027-01-15")
        self.assertIn("출시 예정", events["a-release"]["title"])
        self.assertIn("출시 예정", events["a-release"]["short"])
        self.assertIn("typeLabel", CAL)
        self.assertIn('return "출시 예정"', CAL)
        # typeLabel은 시작 전 release만 '출시 예정'으로 바꾸고 TYPES의 '출시'는 유지한다.
        self.assertIn('release: "출시"', CAL)

    def test_faq_and_noscript_not_stale(self):
        faq = re.search(r'"@type":"FAQPage".*?"text":"(.*?)"', CAL, re.S)
        self.assertIsNotNone(faq)
        answer = faq.group(1)
        # night-20261230: 날짜 고정 FAQ 를 자동 정렬 안내(에버그린)로 교체 — 오래된 날짜가 남지 않았는지 검사.
        self.assertIn("마감 임박 순", answer)
        self.assertIn("자동 정렬", answer)
        self.assertNotIn("2026년 12월 24일", answer)
        self.assertNotIn("2026년 12월 20일", answer)
        self.assertNotIn("12-22 00:59(한국 시간", answer)
        self.assertNotIn("POYMANSXF877 만료(이미 지남)", CAL)
        self.assertIn("2027-01-15 무한대(ANANTA) 출시 예정", CAL)

    def test_countdown_wording(self):
        # 대회 시작 전은 '마감'이 아니라 '개최'로 센다.
        self.assertIn('t === "cup" ? "개최"', CAL)
        # '다음 TFT 다음 패치' 중복 접두 제거.
        self.assertNotIn('" · 다음 <b>" + esc(nextPatch.title)', CAL)
        self.assertIn('" · <b>" + esc(nextPatch.title)', CAL)

    def test_feed_past_items_not_soon(self):
        items = {it["id"]: it for it in feed_items()}
        for item_id in ("p-code", "w-maint", "s-maint"):
            it = items[item_id]
            self.assertLess(it["date"][:10], TODAY, item_id)
            self.assertNotEqual(it["status"], "soon", f"{item_id} 지난 일정이 status=soon")
        self.assertEqual(items["a-release"]["status"], "soon")
        self.assertIn("출시 예정", FEED)
        self.assertIn('id: "a-release", g: "ananta", t: "release", date: "2027-01-15", status: "soon"', FEED)
        # feed도 미래 release는 '출시 예정'으로 표시한다.
        self.assertIn("function typeLabel(it)", FEED)
        self.assertIn('esc(typeLabel(it))', FEED)

    def test_my_future_release_label(self):
        self.assertIn("무한대(ANANTA) 전 세계 동시 출시 예정", MY)
        self.assertIn("function eventTypeLabel(ev)", MY)
        self.assertIn('return "출시 예정"', MY)


class HubDateStatus104A(unittest.TestCase):
    def test_ananta_hub_says_upcoming(self):
        home = json.loads((ROOT / "data" / "games" / "ananta" / "home.json").read_text(encoding="utf-8"))
        release = next(s for s in home["hero"]["specs"] if s["id"] == "release")
        self.assertEqual(release["value"]["ko"], "2027-01-15 (금)")
        self.assertIn("출시 예정", release["note"]["ko"])
        self.assertIn("scheduled", release["note"]["en"].lower())
        meta = json.loads((ROOT / "data" / "games" / "ananta" / "game_meta.json").read_text(encoding="utf-8"))
        self.assertIn("출시 예정", meta["facts"][0]["label"]["ko"])
        self.assertIn("출시 예정", meta["card"]["summary"]["ko"])
        i18n = json.loads((ROOT / "data" / "games" / "ananta" / "i18n.json").read_text(encoding="utf-8"))["strings"]
        self.assertIn("출시 예정", i18n["home.kicker"]["ko"])
        self.assertIn("출시 예정", i18n["feature.launch.desc"]["ko"])
        # 지난 출시(GTA 6)는 그대로 '정식 출시'
        gta = json.loads((ROOT / "data" / "games" / "gta-6" / "home.json").read_text(encoding="utf-8"))
        gta_rel = next(s for s in gta["hero"]["specs"] if s["id"] == "release")
        self.assertEqual(gta_rel["note"]["ko"], "정식 출시")
        self.assertNotIn("예정", gta_rel["note"]["ko"])

    def test_hub_card_versions_match_pages(self):
        arc = (ROOT / "site" / "extra" / "arc-raiders" / "index.html").read_text(encoding="utf-8")
        self.assertIn("버전 2.12.0 · 티어 2.9.0 기준", arc)
        self.assertEqual(I18N["hub.arc-raiders.release"]["ko"], "버전 2.12.0 · 티어 2.9.0 기준")
        self.assertNotIn("2.10.0", I18N["hub.arc-raiders.release"]["ko"])
        self.assertEqual(len(calendar_events()), 27)  # 271-A: k-ny2027 추가로 26 → 27
        self.assertIn("일정 27건", I18N["hub.calendar.card"]["ko"])
        self.assertNotIn("23건", I18N["hub.calendar.card"]["ko"])


class SpecialCardCopy104A(unittest.TestCase):
    def test_lol_card_copy(self):
        self.assertEqual(I18N["hub.lol.mod.augments"]["ko"], APPS["lol"]["tools"][1]["label"]["ko"])
        self.assertEqual(I18N["hub.lol.mod.solo"]["ko"], APPS["lol"]["tools"][2]["label"]["ko"])
        self.assertEqual(I18N["hub.lol.mod.solo"]["ko"], "솔로 전 포지션 추천")
        self.assertNotEqual(I18N["hub.lol.mod.solo"]["ko"], "탑 티어 TOP 10")
        self.assertEqual(I18N["hub.lol.mod.augments"]["ko"], "증강 도감 83종")
        self.assertIn("증바람 3택 비교기", I18N["hub.lol.mod.mayhem"]["ko"])
        # 허브 본문 표기와 일치(206-C 이후 증강 도감 수는 정적 small 대신 #lol-data 길이를 JS 가 주입)
        lol = (ROOT / "site" / "extra" / "lol" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<button type="button" id="tab-augments" onclick="setTab(\'augments\')">증강 도감</button>', lol)
        self.assertIn('증강 <b id="kpi-augs">83</b>종', lol)
        m = re.search(r'<script id="lol-data"[^>]*>(.*?)</script>', lol, re.S)
        self.assertEqual(len(json.loads(m.group(1))["augments"]), 83)
        self.assertIn("솔로 전 포지션 추천", lol)

    def test_maplestory_card_copy(self):
        self.assertIn("모험가 15직업", I18N["hub.maplestory.card"]["ko"])
        self.assertIn("모험가 15직업", I18N["hub.maplestory.mod.jobs"]["ko"])
        self.assertNotIn("직업 15개", I18N["hub.maplestory.card"]["ko"])
        self.assertNotIn("직업 15개", I18N["hub.maplestory.mod.jobs"]["ko"])
        maple = (ROOT / "site" / "extra" / "maplestory" / "index.html").read_text(encoding="utf-8")
        self.assertIn("모험가 직업", maple)
        data = re.search(r'<script id="maple-data" type="application/json">(.*?)</script>', maple, re.S)
        self.assertIsNotNone(data)
        self.assertEqual(len(json.loads(data.group(1))["jobs"]), 15)
        self.assertEqual(I18N["hub.maplestory.release"]["ko"],
                         "현재 1.2.422(4) · 수치 1.2.421 기준")


class Search104A(unittest.TestCase):
    def test_index_candidates_include_stable_path(self):
        ctx = quickjs_ctx(SEARCH_JS, [])
        cands = json.loads(ctx.eval("JSON.stringify(__MIRSEARCH__.indexCandidates())"))
        self.assertIn("/assets/data/search.json", cands)
        self.assertTrue(any(c.endswith("/assets/data/search.json") for c in cands))
        self.assertIn("search.json", SEARCH_JS)

    def test_search_box_attributes(self):
        self.assertIn('data-label-empty-tools', BUILD_PY)
        self.assertIn('data-report-url', BUILD_PY)
        self.assertIn('data-label-report', BUILD_PY)
        self.assertIn("data-label-empty-tools=\"{{SEARCH_LABEL_EMPTY_TOOLS}}\"", BASE_HTML)
        self.assertIn("data-report-url=\"{{SEARCH_REPORT_URL}}\"", BASE_HTML)
        self.assertIn("data-label-report=\"{{SEARCH_LABEL_REPORT}}\"", BASE_HTML)
        for lang in ("ko", "en", "zh-Hant"):
            self.assertIn(lang, I18N["search.empty_tools"])
            self.assertIn(lang, I18N["search.empty_report"])
        # 검색 인덱스는 해시 이름 + 고정 이름(search.json)을 함께 쓴다.
        self.assertIn('self.config.get("search_index_path")', BUILD_PY)
        self.assertIn("/assets/data/search.json", BUILD_PY)

    def test_built_search_index_alias(self):
        if not (ROOT / "dist").is_dir():
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        hashed = sorted(glob.glob(str(ROOT / "dist" / "assets" / "data" / "search-*.json")))
        self.assertTrue(hashed, "해시 검색 색인 없음")
        stable = ROOT / "dist" / "assets" / "data" / "search.json"
        self.assertTrue(stable.is_file(), "고정 주소 search.json 없음")
        self.assertEqual(json.loads(stable.read_text(encoding="utf-8")),
                         json.loads(pathlib.Path(hashed[-1]).read_text(encoding="utf-8")))
        for lang in ("ko", "en", "zh-hant"):
            html = (ROOT / "dist" / lang / "index.html").read_text(encoding="utf-8")
            m = re.search(r'<meta name="search-index" content="([^"]+)">', html)
            self.assertIsNotNone(m, lang)
            rel = m.group(1).lstrip("/")
            self.assertTrue((ROOT / "dist" / rel).is_file(), f"{lang}: {m.group(1)} 없음")
            self.assertIn(f'data-report-url="/{lang}/contact/"', html)
        en = (ROOT / "dist" / "en" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Can&#x27;t find it? Send a correction", en)
        zh = (ROOT / "dist" / "zh-hant" / "index.html").read_text(encoding="utf-8")
        self.assertIn("找不到嗎？回報或聯絡我們", zh)

    def test_chosung_search_clean(self):
        indexes = sorted(glob.glob(str(ROOT / "dist" / "assets" / "data" / "search-*.json")))
        if not indexes:
            self.skipTest("dist 없음 — build.py --clean 후 실행")
        entries = json.loads(pathlib.Path(indexes[-1]).read_text(encoding="utf-8"))["entries"]
        ctx = quickjs_ctx(SEARCH_JS, entries)

        def search(q):
            raw = ctx.eval(f'JSON.stringify(__MIRSEARCH__.filter(entries, {json.dumps(q, ensure_ascii=False)}, "ko", null, 10))')
            return json.loads(raw)

        cases = {"ㅇㅅ": "/genshin/", "ㅁㅈ": "/wuwa/", "ㅍㅋㅁ": "/pokemon/", "ㅈㅂㄹ": "/lol/"}
        for q, frag in cases.items():
            res = search(q)
            self.assertTrue(res, q)
            self.assertIn(frag, res[0]["url"], f"{q} 1위 {res[0]['url']}")
        # 초성 'ㅇㅅ' 상위 결과에는 원신 계열만 — 포켓몬(챔피언스)·명조가 섞이지 않는다.
        plain = [e for e in search("ㅇㅅ") if not e.get("related")]
        self.assertTrue(all("/genshin/" in e["url"] or e["title"] in ("리딤 코드",) or "롤토체스" not in e["title"] for e in plain[:5]))
        self.assertFalse(any("포켓몬" in e["title"] for e in plain[:5]))
        plain_mj = [e for e in search("ㅁㅈ") if not e.get("related")]
        self.assertTrue(all("/wuwa/" in e["url"] or e["title"] in ("리딤 코드",) or "파밍 루틴" == e["title"] for e in plain_mj[:6]))
        self.assertFalse(any("포켓몬" in e["title"] for e in plain_mj[:6]))

    def test_zero_result_ui(self):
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
        setup = """
        var input = __mkEl("q", ""); input.tagName = "INPUT";
        var panel = __mkEl("panel", ""); panel.hidden = true;
        var list = __mkEl("list", "");
        var chips = __mkEl("chips", ""); chips.hidden = true;
        var status = __mkEl("status", ""); status.hidden = true;
        var empty = __mkEl("empty", ""); empty.hidden = true; empty.textContent = "일치하는 게임·페이지가 없습니다.";
        var clearBtn = __mkEl("clear", ""); clearBtn.hidden = true;
        var filters = __mkEl("filters", ""); filters.hidden = true;
        var root = __mkEl("root", "");
        root.getAttribute = function (k) {
          if (k === "data-popular") return "롤 증바람";
          if (k === "data-popular-tools") return "/lol/#tab-mayhem|/silver-palace/#tab-roster|/pokemon/#tab-type|/tft/#tab-items";
          if (k === "data-label-empty-tools") return "인기 도구";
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
        html = ctx.eval("empty.innerHTML")
        self.assertIn("인기 도구", html)
        self.assertIn('href="/lol/#tab-mayhem"', html)
        self.assertIn('href="/silver-palace/#tab-roster"', html)
        self.assertIn('href="/pokemon/#tab-type"', html)
        self.assertNotIn("/tft/#tab-items", html)  # 3개만
        # 116-B(PR #205) 이후 0건 CTA 링크에 data-empty-cta 속성이 붙는다(동작 동일, 문자열 단정 갱신)
        self.assertEqual(html.count('class="quick-chip quick-chip--lg" data-empty-cta='), 3)
        self.assertIn('href="/ko/contact/"', html)
        self.assertIn("제보·문의하기", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
