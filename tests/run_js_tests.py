"""계산기·필터·검색 스크립트를 실제로 실행해 보는 개발용 테스트 (배포물에는 영향 없음).

quickjs와 esprima는 이 저장소의 의존성이 아닙니다. 검증할 때만 설치해서 씁니다.
    pip install -r tests/requirements-dev.txt
    python3 tests/run_js_tests.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

try:
    import quickjs
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: pip install quickjs")

ROOT = pathlib.Path(__file__).resolve().parent.parent
JS = ROOT / "site" / "static" / "js"
ANANTA = ROOT / "data" / "games" / "ananta"
WEAPONS = json.loads((ANANTA / "weapons_sample.json").read_text(encoding="utf-8"))

PRELUDE = r"""
var __registry = {};
var __handlers = {};
function __mkEl(id, value) {
  var el = {
    id: id, value: value === undefined ? "" : value, tagName: "div", textContent: "",
    className: "", hidden: false, style: {}, children: [], checked: false,
    addEventListener: function (type, fn) { (el._h = el._h || {})[type] = fn; },
    appendChild: function (c) { el.children.push(c); return c; },
    setAttribute: function (k, v) { el["attr_" + k] = v; },
    getAttribute: function (k) { return el["attr_" + k] === undefined ? null : el["attr_" + k]; },
    querySelector: function () { return __mkEl("q", ""); },
    scrollIntoView: function () {},
    focus: function () {},
    classList: {
      _c: {},
      add: function (c) { this._c[c] = true; },
      remove: function (c) { delete this._c[c]; },
      toggle: function (c, on) {
        if (on === undefined) { on = !this._c[c]; }
        if (on) { this._c[c] = true; } else { delete this._c[c]; }
        return !!this._c[c];
      },
      contains: function (c) { return !!this._c[c]; }
    }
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
var Intl = {
  NumberFormat: function (locale, opts) {
    opts = opts || {};
    var max = opts.maximumFractionDigits === undefined ? 3 : opts.maximumFractionDigits;
    this.format = function (n) {
      if (n === null || n === undefined || !isFinite(n)) return "∞";
      var s = Number(n).toFixed(max);
      var parts = s.split(".");
      parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
      if (parts.length > 1) { parts[1] = parts[1].replace(/0+$/, ""); if (!parts[1]) parts.pop(); }
      return parts.join(".");
    };
  }
};
window.localStorage = {
  _d: {},
  getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); }
};
"""


def run_calculator() -> int:
    payload = {
        "defenseConstant": 1000,
        "unit": "초",
        "activeId": "sample-ar-01",
        "weapons": [
            {"id": w["id"], "name": w["name"]["ko"], "base": w["base_damage"],
             "pellets": w["pellet_count"], "rpm": w["rpm"],
             "critRate": w["crit_rate"], "critMult": w["crit_multiplier"]}
            for w in WEAPONS["weapons"]
        ],
        "targets": [
            {"id": t["id"], "name": t["name"]["ko"], "hp": t["hp"],
             "defense": t["defense"], "resistance": t["resistance"]}
            for t in WEAPONS["targets"]
        ],
    }
    first = WEAPONS["weapons"][0]
    target = WEAPONS["targets"][0]

    setup = f"""
    {PRELUDE}
    window.__CALC__ = {json.dumps(payload, ensure_ascii=False)};
    var ids = {{
      "in-base": "{first['base_damage']}", "in-pellets": "{first['pellet_count']}",
      "in-rpm": "{first['rpm']}", "in-crit-rate": "{round(first['crit_rate']*100, 1)}",
      "in-crit-mult": "{first['crit_multiplier']}", "in-defense": "{target['defense']}",
      "in-k": "1000", "in-resistance": "{round(target['resistance']*100, 1)}",
      "in-hp": "{target['hp']}"
    }};
    for (var k in ids) {{ __mkEl(k, ids[k]); }}
    __mkEl("in-preset", "{first['id']}");
    __mkEl("in-target", "{target['id']}");
    __mkEl("btn-reset", "");
    ["out-effective","out-ttk","out-expected","out-noncrit","out-shots","out-mitigation","compare-body","chart"].forEach(function (id) {{ __mkEl(id, ""); }});
    """
    src = (JS / "calculator.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    get = ctx.eval
    effective = get('document.getElementById("out-effective").textContent')
    ttk = get('document.getElementById("out-ttk").textContent')
    mitigation = get('document.getElementById("out-mitigation").textContent')
    rows = get('document.getElementById("compare-body").children.length')
    chart_rows = get('document.getElementById("chart").children.length')

    base = first["base_damage"] * first["pellet_count"]
    crit = 1 + first["crit_rate"] * (first["crit_multiplier"] - 1)
    mitigation_v = target["defense"] / (target["defense"] + 1000)
    eff_dps = base * (first["rpm"] / 60) * crit * (1 - mitigation_v) * (1 - target["resistance"])
    expected_ttk = target["hp"] / eff_dps

    problems = []
    if f"{eff_dps:,.2f}" != effective:
        problems.append(f"유효 DPS 불일치: JS={effective} 기대={eff_dps:,.2f}")
    if not ttk.startswith(f"{expected_ttk:,.2f}"):
        problems.append(f"TTK 불일치: JS={ttk} 기대={expected_ttk:,.2f}")
    if mitigation != f"{mitigation_v*100:.1f}%":
        problems.append(f"감소율 불일치: JS={mitigation}")
    if rows != len(WEAPONS["weapons"]):
        problems.append(f"비교표 행 {rows} (기대 {len(WEAPONS['weapons'])})")
    if chart_rows != len(WEAPONS["weapons"]):
        problems.append(f"차트 행 {chart_rows} (기대 {len(WEAPONS['weapons'])})")

    ctx.eval('document.getElementById("in-base").value = "84"; document.getElementById("in-base")._h.input();')
    changed = get('document.getElementById("out-effective").textContent')
    if f"{eff_dps*2:,.2f}" != changed:
        problems.append(f"입력 변경 후 재계산 실패: {changed} (기대 {eff_dps*2:,.2f})")

    ctx.eval('document.getElementById("in-preset").value = "sample-dmr-01"; document.getElementById("in-preset")._h.change();')
    swapped = get('document.getElementById("in-base").value')
    if str(swapped) != str(WEAPONS["weapons"][2]["base_damage"]):
        problems.append(f"프리셋 교체 실패: in-base={swapped}")

    print(f"[js] calculator.js — 유효 DPS {effective} · TTK {ttk} · 감소율 {mitigation} · 표 {rows}행 · 차트 {chart_rows}행")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_characters_filter() -> int:
    cards = "".join(
        f'__mkEl("c{i}", ""); __registry["c{i}"].setAttribute("data-status", "{s}");'
        f'__registry["c{i}"].setAttribute("data-search", "{q}");'
        for i, (s, q) in enumerate([("official_playable", "captain 캡틴"), ("reported", "aileen 아이린"),
                                    ("npc", "victor 빅터")])
    )
    setup = f"""
    {PRELUDE}
    var cards = [];
    {cards}
    for (var i = 0; i < 3; i++) cards.push(__registry["c" + i]);
    document.querySelectorAll = function (sel) {{
      if (sel === "[data-char-card]") return cards;
      return [];
    }};
    document.querySelector = function (sel) {{
      if (sel === "[data-char-search]") return __registry["search"];
      if (sel === "[data-char-count]") return __registry["countEl"];
      if (sel === "[data-char-empty]") return __registry["emptyEl"];
      return null;
    }};
    __mkEl("search", "");
    var count = __mkEl("countEl", ""); count.setAttribute("data-template", "{{n}}명 표시");
    __registry["countEl"] = count;
    var empty = __mkEl("emptyEl", ""); empty.hidden = true;
    """
    src = (JS / "characters.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    visible = ctx.eval("cards.filter(function(c){return !c.hidden}).length")
    problems = []
    if visible != 3:
        problems.append(f"초기 표시 카드 {visible} (기대 3)")
    print(f"[js] characters.js — 초기 표시 {visible}장")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_map_filter() -> int:
    setup = f"""
    {PRELUDE}
    window.localStorage.setItem("gmeta:ananta:visited:v1", JSON.stringify(["m1"]));
    window.__MAP__ = {{"storageKey": "gmeta:ananta:visited:v1"}};
    function pin(id, district, layer) {{
      var p = __mkEl("pin_" + id, "");
      p.setAttribute("data-marker-id", id);
      p.setAttribute("data-district", district);
      p.setAttribute("data-layer", layer);
      return p;
    }}
    var pins = [pin("m1", "downtown", "ground"), pin("m2", "chongxiao", "sky")];
    function item(id, district, layer) {{
      var it = __mkEl("item_" + id, "");
      it.setAttribute("data-marker-item", id);
      it.setAttribute("data-district", district);
      it.setAttribute("data-layer", layer);
      it.box = __mkEl("box_" + id, "");
      it.querySelector = function () {{ return it.box; }};
      it.scrollIntoView = function () {{}};
      return it;
    }}
    var items = [item("m1", "downtown", "ground"), item("m2", "chongxiao", "sky")];
    var districtSel = __mkEl("districtSel", "all");
    var layerAll = __mkEl("layerAll", ""); layerAll.setAttribute("data-layer-filter", "all");
    var layerGround = __mkEl("layerGround", ""); layerGround.setAttribute("data-layer-filter", "ground");
    var layerButtons = [layerAll, layerGround];
    var emptyEl = __mkEl("emptyEl", ""); emptyEl.hidden = true;
    var progressBar = __mkEl("progressBar", "");
    var progressText = __mkEl("progressText", ""); progressText.setAttribute("data-template", "{{done}} / {{total}} 완료");
    var resetBtn = __mkEl("resetBtn", "");
    document.querySelectorAll = function (sel) {{
      if (sel === "[data-marker-id]") return pins;
      if (sel === "[data-marker-item]") return items;
      if (sel === "[data-layer-filter]") return layerButtons;
      return [];
    }};
    document.querySelector = function (sel) {{
      if (sel === "[data-filter-district]") return districtSel;
      if (sel === "[data-map-empty]") return emptyEl;
      if (sel === "[data-progress-bar]") return progressBar;
      if (sel === "[data-progress-text]") return progressText;
      if (sel === "[data-progress-reset]") return resetBtn;
      return null;
    }};
    """
    src = (JS / "map.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    problems = []
    progress = ctx.eval("progressText.textContent")
    if progress != "1 / 2 완료":
        problems.append(f"초기 진행률 {progress!r} (기대 '1 / 2 완료')")
    if not ctx.eval('pins[0].classList.contains("is-done")'):
        problems.append("저장된 진행률이 핀에 반영되지 않음")

    ctx.eval('districtSel.value = "chongxiao"; districtSel._h.change();')
    if not ctx.eval("items[0].hidden"):
        problems.append("구역 필터로 목록이 숨겨지지 않음")
    if ctx.eval('pins[0].getAttribute("data-layer-hidden")') != "true":
        problems.append("구역 필터로 핀이 숨겨지지 않음")

    ctx.eval("items[1].box.checked = true; items[1].box._h.change();")
    progress2 = ctx.eval("progressText.textContent")
    if progress2 != "2 / 2 완료":
        problems.append(f"체크 후 진행률 {progress2!r}")

    print(f"[js] map.js — 초기 '{progress}' · 필터·체크 후 '{progress2}'")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_search_filter() -> int:
    entries = [
        {"kind": "game", "lang": "ko", "title": "아난타", "sub": "2027-01-15 출시",
         "url": "/ko/ananta/", "badge": "운영 중", "cat": "game", "keys": "ananta 아난타 넷이즈 netease"},
        {"kind": "game", "lang": "en", "title": "ANANTA", "sub": "Launch 2027-01-15",
         "url": "/en/ananta/", "badge": "Active", "cat": "game", "keys": "ananta netease"},
        {"kind": "game", "lang": "ko", "title": "포켓몬 챔피언스", "sub": "18타입 상성",
         "url": "/pokemon/", "badge": "게임", "cat": "game", "keys": "포켓몬 포챔스 pokemon champions 상성 타입"},
        {"kind": "game", "lang": "ko", "title": "실버 팰리스", "sub": "추리 어드벤처",
         "url": "/silver-palace/", "badge": "게임", "cat": "game", "keys": "실팰 silver palace 실버팰리스"},
        {"kind": "character", "lang": "ko", "title": "캡틴", "sub": "주인공 · A.C.D. 특수 태스크포스 캡틴",
         "url": "/ko/ananta/characters/#char-captain", "badge": "캐릭터", "cat": "character", "keys": "captain 캡틴 A.C.D."},
        {"kind": "page", "lang": "ko", "title": "아난타 · 피해 계산기", "sub": "DPS와 TTK를 실시간 계산",
         "url": "/ko/ananta/tools/calculator/", "badge": "도구", "cat": "tool", "keys": "아난타 계산기 calculator dps"},
        {"kind": "page", "lang": "ko", "title": "아난타 · 지도 허브", "sub": "노바시티 구역 필터",
         "url": "/ko/ananta/map/", "badge": "도구", "cat": "tool", "keys": "아난타 지도 map 노바시티"},
    ]
    setup = f"""
    {PRELUDE}
    document.documentElement.getAttribute = function () {{ return "ko"; }};
    """
    src = (JS / "search.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)
    ctx.eval(f"var entries = {json.dumps(entries, ensure_ascii=False)};")

    problems = []
    def search(query, lang="ko"):
        raw = ctx.eval(f'JSON.stringify(__MIRSEARCH__.filter(entries, {json.dumps(query, ensure_ascii=False)}, "{lang}"))')
        return json.loads(raw)

    captain = search("캡")
    if not captain or captain[0]["title"] != "캡틴":
        problems.append(f"'캡' 검색 1위가 캡틴이 아님: {captain}")
    calc = search("계산기")
    if not calc or "/tools/calculator/" not in calc[0]["url"]:
        problems.append(f"'계산기' 검색 결과 오류: {calc}")
    english = search("ananta", "en")
    if not english or english[0]["lang"] != "en":
        problems.append(f"영어 검색이 en 항목으로 좁혀지지 않음: {english}")
    none = search("없는검색어")
    if none:
        problems.append(f"없는 검색어에 결과가 나옴: {none}")
    spaced = ctx.eval('__MIRSEARCH__.normalize("아난타 · 캐릭터")')
    if spaced != "아난타 캐릭터":
        problems.append(f"normalize 결과 {spaced!r}")
    # 띄어쓰기 두 토큰 AND 매칭
    both = search("아난타 지도")
    if not both or "/map/" not in both[0]["url"]:
        problems.append(f"두 토큰 AND 검색 오류: {both}")

    # 초성·띄어쓰기 무시·오타 보정
    chosung = search("ㅇㄴㅌ")
    if not chosung or chosung[0]["title"] != "아난타":
        problems.append(f"초성 'ㅇㄴㅌ' 결과 오류: {chosung}")
    no_space = search("실버팰리스")
    if not no_space or no_space[0]["title"] != "실버 팰리스":
        problems.append(f"띄어쓰기 무시 검색 오류: {no_space}")
    typo = search("포캣몬")
    if not typo or not typo[0]["url"].startswith("/pokemon/"):
        problems.append(f"오타 보정 검색 오류: {typo}")

    print(f"[js] search.js — '캡'→{captain[0]['title'] if captain else '없음'} · "
          f"'계산기'→{calc[0]['title'] if calc else '없음'} · 두 토큰→{both[0]['title'] if both else '없음'} · "
          f"'ㅇㄴㅌ'→{chosung[0]['title'] if chosung else '없음'} · '포캣몬'→{typo[0]['title'] if typo else '없음'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_search_index() -> int:
    """빌드된 실제 검색 인덱스로 약칭·초성·오타 입력을 확인합니다 (게임 14종 전부)."""
    indexes = sorted((ROOT / "dist" / "assets" / "data").glob("search-*.json"))
    if not indexes:
        print("[js] 실패: dist/assets/data/search-*.json 이 없습니다 — build.py 를 먼저 실행하세요.",
              file=sys.stderr)
        return 1
    entries = json.loads(indexes[-1].read_text(encoding="utf-8")).get("entries") or []
    src = (JS / "search.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(PRELUDE)
    ctx.eval('document.documentElement.getAttribute = function () { return "ko"; };')
    ctx.eval(src)
    ctx.eval(f"var entries = {json.dumps(entries, ensure_ascii=False)};")

    def search(query, lang="ko"):
        raw = ctx.eval(f'JSON.stringify(__MIRSEARCH__.filter(entries, {json.dumps(query, ensure_ascii=False)}, "{lang}"))')
        return json.loads(raw)

    # (검색어, 1위 결과 주소에 반드시 들어 있어야 하는 조각)
    cases = [
        ("롤", "/lol/"), ("LoL", "/lol/"), ("증바람", "/lol/"),
        ("포켓몬", "/pokemon/"), ("포챔스", "/pokemon/"),
        ("원신", "/genshin/"), ("실버 팰리스", "/silver-palace/"), ("실팰", "/silver-palace/"),
        ("무한대", "/ananta/"), ("롤체", "/tft/"), ("슬더스", "/sts2/"), ("붕스", "/starrail/"),
        ("메이플", "/maplestory/"), ("명조", "/wuwa/"), ("아크", "/arc-raiders/"), ("배그", "/dednet/"),
        ("ㄹ", "/lol/"), ("ㅇㅅ", "/genshin/"), ("ㅁㅈ", "/wuwa/"), ("ㅍㅋㅁ", "/pokemon/"),
        ("실버팰리스", "/silver-palace/"), ("포캣몬", "/pokemon/"),
    ]
    problems = []
    for query, fragment in cases:
        result = search(query)
        if not result:
            problems.append(f"'{query}' 결과 0건")
        elif fragment not in result[0]["url"]:
            problems.append(f"'{query}' 1위가 {result[0]['url']} (기대 {fragment})")
    # 여러 단어 + 하위 도구
    depth = search("포켓몬 상성")
    if not any("/pokemon/#tab-type" in item["url"] for item in depth):
        problems.append(f"'포켓몬 상성'에서 타입 상성 도구를 찾지 못함: {[i['url'] for i in depth]}")
    tiers = search("티어표")
    if not tiers:
        problems.append("'티어표' 결과 0건")
    # 영어 페이지에서도 독립 허브가 잡히는지
    en = search("league", "en")
    if not en or "/lol/" not in en[0]["url"]:
        problems.append(f"영문 'league' 검색 오류: {[i['url'] for i in en[:3]]}")
    # 카테고리 배지 값
    badges = {item.get("cat") for item in search("계산기")}
    if not badges & {"tool", "stats"}:
        problems.append(f"검색 결과 카테고리 값이 없음: {badges}")

    print(f"[js] search index — 항목 {len(entries)}건 · 검증 {len(cases)}개 검색어 · "
          f"'롤'→{search('롤')[0]['title'] if search('롤') else '없음'} · "
          f"'ㅍㅋㅁ'→{search('ㅍㅋㅁ')[0]['title'] if search('ㅍㅋㅁ') else '없음'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_genre_filter() -> int:
    """홈 장르 필터 — 탭을 누르면 카드와 묶음 제목이 같이 걸러지는지."""
    setup = f"""
    {PRELUDE}
    function card(genre) {{
      var el = __mkEl("card" + Math.random(), "");
      el.setAttribute("data-genre-card", "");
      el.setAttribute("data-genre", genre);
      el.hidden = false;
      return el;
    }}
    function tab(genre, selected) {{
      var el = __mkEl("tab" + Math.random(), "");
      el.setAttribute("data-genre-filter", genre);
      el.setAttribute("aria-selected", selected ? "true" : "false");
      return el;
    }}
    var battleCards = [card("battle"), card("battle")];
    var rpgCards = [card("rpg")];
    var allCards = battleCards.concat(rpgCards);
    var battleBlock = __mkEl("blockBattle", "");
    battleBlock.setAttribute("data-genre-group", "battle");
    battleBlock.querySelectorAll = function () {{ return battleCards; }};
    var rpgBlock = __mkEl("blockRpg", "");
    rpgBlock.setAttribute("data-genre-group", "rpg");
    rpgBlock.querySelectorAll = function () {{ return rpgCards; }};
    var blocks = [battleBlock, rpgBlock];
    var tabs = [tab("all", true), tab("battle", false)];
    document.querySelectorAll = function (sel) {{
      if (sel === "[data-genre-filter]") return tabs;
      if (sel === "[data-genre-card]") return allCards;
      if (sel === "[data-genre-group]") return blocks;
      return [];
    }};
    """
    src = (JS / "genre.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    problems = []
    start = ctx.eval("allCards.filter(function(c){return !c.hidden}).length")
    if start != 3:
        problems.append(f"초기 표시 카드 {start} (기대 3)")

    ctx.eval("tabs[1]._h.click()")
    battle_only = ctx.eval("allCards.filter(function(c){return !c.hidden}).length")
    if battle_only != 2:
        problems.append(f"'전략' 탭 후 표시 카드 {battle_only} (기대 2)")
    if not ctx.eval("rpgCards[0].hidden"):
        problems.append("다른 장르 카드가 숨겨지지 않음")
    if not ctx.eval("rpgBlock.hidden"):
        problems.append("빈 장르 묶음 제목이 숨겨지지 않음")
    if ctx.eval('tabs[1].getAttribute("aria-selected")') != "true":
        problems.append("선택한 탭의 aria-selected 가 true 가 아님")
    if ctx.eval('tabs[0].getAttribute("aria-selected")') != "false":
        problems.append("나머지 탭의 aria-selected 가 false 가 아님")

    ctx.eval("tabs[0]._h.click()")
    back = ctx.eval("allCards.filter(function(c){return !c.hidden}).length")
    if back != 3 or ctx.eval("rpgBlock.hidden"):
        problems.append(f"'전체' 탭 복귀 실패 (표시 {back}, rpg 묶음 숨김 {ctx.eval('rpgBlock.hidden')})")

    print(f"[js] genre.js — 초기 {start}장 · '전략' 탭 {battle_only}장 · '전체' 복귀 {back}장")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_hub_personal() -> int:
    """허브 개인화 — ★ 즐겨찾기 토글·목록·최근 방문 바 (P1 #08 #09)."""
    setup = f"""
    {PRELUDE}
    var __click = null;
    document.addEventListener = function (type, fn) {{ if (type === "click") __click = fn; }};
    document.body = __mkEl("body", "");
    document.body.hasAttribute = function () {{ return false; }};
    function makeCard(slug, name, url, color) {{
      var el = __mkEl("card_" + slug, "");
      el.hasAttribute = function (k) {{ return this["attr_" + k] !== undefined; }};
      el.setAttribute("data-slug", slug);
      el.style = {{ getPropertyValue: function () {{ return color; }} }};
      el.querySelector = function (sel) {{
        if (sel === "a.game-card-main") {{ var a = __mkEl("a_" + slug, ""); a.getAttribute = function (k) {{ return k === "href" ? url : null; }}; return a; }}
        if (sel === ".game-card-name") {{ var n = __mkEl("n_" + slug, ""); n.childNodes = [{{ textContent: name }}]; return n; }}
        return null;
      }};
      return el;
    }}
    function makeButton(slug, name, url, color) {{
      var b = __mkEl("btn_" + slug, "");
      b.tagName = "BUTTON";
      b.hasAttribute = function (k) {{ return this["attr_" + k] !== undefined; }};
      b.setAttribute("data-fav-toggle", slug);
      b.setAttribute("data-fav-name", name);
      b.setAttribute("data-fav-url", url);
      b.setAttribute("data-fav-color", color);
      b.setAttribute("data-fav-img", "");
      b.setAttribute("data-fav-label", "즐겨찾기에 추가");
      b.setAttribute("data-fav-label-on", "즐겨찾기에서 빼기");
      return b;
    }}
    var cards = [makeCard("lol", "리그 오브 레전드", "/lol/", "#c8aa6e"),
                 makeCard("tft", "전략적 팀 전투", "/tft/", "#eab308")];
    var buttons = [makeButton("lol", "리그 오브 레전드", "/lol/", "#c8aa6e"),
                   makeButton("tft", "전략적 팀 전투", "/tft/", "#eab308")];
    var favList = __mkEl("favList", "");
    var favEmpty = __mkEl("favEmpty", ""); favEmpty.hidden = false;
    var favCount = __mkEl("favCount", ""); favCount.hidden = true;
    var favClear = __mkEl("favClear", ""); favClear.hidden = true;
    var recentBlock = __mkEl("recentBlock", ""); recentBlock.hidden = true;
    var recentList = __mkEl("recentList", "");
    document.querySelectorAll = function (sel) {{
      if (sel === "[data-slug]") return cards;
      if (sel === "[data-fav-toggle]") return buttons;
      return [];
    }};
    document.querySelector = function (sel) {{
      if (sel === "[data-fav-list]") return favList;
      if (sel === "[data-fav-empty]") return favEmpty;
      if (sel === "[data-fav-count]") return favCount;
      if (sel === "[data-fav-clear]") return favClear;
      if (sel === "[data-recent-block]") return recentBlock;
      if (sel === "[data-recent-list]") return recentList;
      if (sel === "[data-fav-toggle=\\"lol\\"]") return buttons[0];
      return null;
    }};
    window.localStorage.setItem("nexa:visited:v1", JSON.stringify([
      {{ slug: "lol", title: "LoL", url: "/lol/", t: 1 }}, {{ slug: "tft", title: "TFT", url: "/tft/", t: 2 }}
    ]));
    """
    src = (JS / "hub.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    problems = []
    if not ctx.eval("recentBlock.hidden") is False:
        problems.append("최근 방문 바가 보이지 않음")
    if ctx.eval("recentList.children.length") != 2:
        problems.append(f"최근 방문 칩 {ctx.eval('recentList.children.length')}개 (기대 2)")
    if "personal-item--card" not in (ctx.eval("recentList.children[0].className") or ""):
        problems.append("최근 방문이 카드형이 아님 (058-A)")
    if ctx.eval("favEmpty.hidden") is not False:
        problems.append("즐겨찾기가 비었을 때 안내가 보이지 않음")

    ctx.eval('__click({ target: buttons[0], preventDefault: function () {} });')
    stored = json.loads(ctx.eval('window.localStorage.getItem("nexa:favs:v1")'))
    if not stored or stored[0]["slug"] != "lol":
        problems.append(f"★ 클릭 후 저장된 즐겨찾기 오류: {stored}")
    if ctx.eval('buttons[0].getAttribute("aria-pressed")') != "true":
        problems.append("★ 클릭 후 aria-pressed 가 true 가 아님")
    if ctx.eval("favList.children.length") != 1 or ctx.eval("favEmpty.hidden") is not True:
        problems.append("즐겨찾기 목록/안내 상태 오류")

    ctx.eval('__click({ target: buttons[0], preventDefault: function () {} });')
    stored = json.loads(ctx.eval('window.localStorage.getItem("nexa:favs:v1")'))
    if stored:
        problems.append(f"★ 다시 클릭해도 즐겨찾기가 지워지지 않음: {stored}")

    print(f"[js] hub.js — 최근 방문 {ctx.eval('recentList.children.length')}건 · "
          f"즐겨찾기 토글 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_search_ui() -> int:
    """검색창 비어 있을 때 최근/인기 검색어 칩과 결과 목록이 실제로 그려지는지 (P1 #10)."""
    entries = [
        {"kind": "game", "lang": "ko", "title": "리그 오브 레전드", "sub": "증강 3택 비교",
         "url": "/lol/", "badge": "게임", "cat": "game", "keys": "롤 lol 증바람",
         "img": "/assets/img/games/lol.webp", "color": "#c8aa6e", "state": "정식 출시 · 데이터 연동 완료"},
        {"kind": "tool", "lang": "ko", "title": "증바람 3택 비교기", "sub": "리그 오브 레전드",
         "url": "/lol/#tab-mayhem", "badge": "도구", "cat": "tool", "keys": "증바람 롤 lol"},
    ]
    setup = f"""
    {PRELUDE}
    document.documentElement.getAttribute = function () {{ return "ko"; }};
    setTimeout = function (fn) {{ fn(); return 1; }};
    clearTimeout = function () {{}};
    window.fetch = function () {{
      return Promise.resolve({{ ok: true, json: function () {{ return Promise.resolve({{ entries: ENTRY_DATA }}); }} }});
    }};
    var ENTRY_DATA = {json.dumps(entries, ensure_ascii=False)};
    var input = __mkEl("q", ""); input.tagName = "INPUT";
    var panel = __mkEl("panel", ""); panel.hidden = true;
    var list = __mkEl("list", "");
    var chips = __mkEl("chips", ""); chips.hidden = true;
    var status = __mkEl("status", ""); status.hidden = true;
    var empty = __mkEl("empty", ""); empty.hidden = true;
    var clearBtn = __mkEl("clear", ""); clearBtn.hidden = true;
    var root = __mkEl("root", "");
    root.getAttribute = function (k) {{
      if (k === "data-popular") return "롤 증바람|포켓몬 상성|실버 팰리스";
      if (k === "data-label-recent") return "최근 검색어";
      if (k === "data-label-popular") return "인기 검색어";
      if (k === "data-label-clear") return "전체 지우기";
      if (k === "data-label-tip") return "초성도 됩니다";
      return null;
    }};
    root.contains = function () {{ return true; }};
    root.querySelector = function (sel) {{
      return {{"[data-search-input]": input, "[data-search-panel]": panel, "[data-search-results]": list,
        "[data-search-chips]": chips, "[data-search-status]": status, "[data-search-empty]": empty,
        "[data-search-clear]": clearBtn}}[sel] || null;
    }};
    document.querySelectorAll = function (sel) {{ return sel === "[data-search-box]" ? [root] : []; }};
    window.localStorage.setItem("nexa:recent-search:v1", JSON.stringify(["실버 팰리스"]));
    """
    src = (JS / "search.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)
    for _ in range(20):
        if not ctx.execute_pending_job():
            break

    problems = []
    ctx.eval("input.value = ''; input._h.focus();")
    for _ in range(20):
        if not ctx.execute_pending_job():
            break
    chips_html = ctx.eval("chips.innerHTML")
    for needle in ("최근 검색어", "실버 팰리스", "인기 검색어", "롤 증바람", "초성도 됩니다"):
        if needle not in (chips_html or ""):
            problems.append(f"칩 영역에 '{needle}' 없음")
    if ctx.eval("list.children.length") < 1:
        problems.append("비어 있을 때 기본 게임 목록이 없음")

    ctx.eval("input.value = '증바람'; input._h.input();")
    for _ in range(20):
        if not ctx.execute_pending_job():
            break
    first = ctx.eval("list.children.length ? list.children[0].innerHTML : ''")
    if "3택 비교기" not in (first or "") or "<mark>" not in (first or ""):
        problems.append("'증바람' 검색 결과가 그려지지 않음")
    if 'data-cat="tool"' not in (first or ""):
        problems.append("결과 배지(카테고리)가 없음")
    if "quick-result-thumb" not in (first or ""):
        problems.append("결과 썸네일이 없음")
    if "quick-result--card" not in (first or "") or "quick-result-badge" not in (first or ""):
        problems.append("결과 카드/종류 배지가 없음 (058-A)")
    if "quick-result-sub" not in (first or ""):
        problems.append("결과 설명 한 줄이 없음 (058-A)")
    # 무결과 — 추천/인기 칩이 큰 칩 모드로 다시 보인다 (058-A)
    ctx.eval("input.value = '없는게임xyz'; input._h.input();")
    for _ in range(20):
        if not ctx.execute_pending_job():
            break
    if ctx.eval("empty.hidden") is not False:
        problems.append("무결과 안내가 보이지 않음")
    if not ctx.eval("chips.classList.contains('is-large')"):
        problems.append("무결과 추천 칩이 큰 칩 모드가 아님 (058-A)")
    if "quick-chip" not in (ctx.eval("chips.innerHTML") or ""):
        problems.append("무결과일 때 인기 칩이 다시 보이지 않음")

    print(f"[js] search ui — 칩 {len(chips_html or '')}자 · '증바람' 결과 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_visit_recorder() -> int:
    """chrome.js — 독립 허브 방문은 '최근 방문'에 남기고, 멀티게임 허브 페이지는 남기지 않는다 (P1 #09)."""
    src = (JS / "chrome.js").read_text(encoding="utf-8")
    prelude = '''
    var __store = {};
    var window = globalThis;
    window.localStorage = {
      getItem: function (k) { return __store[k] === undefined ? null : __store[k]; },
      setItem: function (k, v) { __store[k] = String(v); },
      removeItem: function (k) { delete __store[k]; }
    };
    var __drop = function () {};
    var document = {
      body: { hasAttribute: function (n) { return __isBase; } },
      querySelector: function (sel) {
        if (sel === 'link[rel="canonical"]') return { getAttribute: function () { return __canonical; } };
        if (sel === '.nx-brand-title') return { textContent: __brand };
        return null;
      },
      querySelectorAll: function () { return []; },
      addEventListener: __drop
    };
    '''
    problems = []
    cases = [
        # (base 페이지인가, canonical, brand, hash, 기대 slug)
        (False, "https://goldmir-95.github.io/lol/", "리그 오브 레전드", "#tab-augments", "lol"),
        (False, "https://goldmir-95.github.io/wuwa/", "명조", "", "wuwa"),
        (False, "https://goldmir-95.github.io/ko/", "게임 허브", "", None),
        (True, "https://goldmir-95.github.io/ko/ananta/", "무한대(ANANTA)", "", None),
    ]
    for is_base, canonical, brand, hash, expected in cases:
        ctx = quickjs.Context()
        ctx.eval(
            "var __isBase = " + ("true" if is_base else "false") + ";"
            "var __canonical = %s; var __brand = %s; var location = {hash: %s};"
            % (json.dumps(canonical), json.dumps(brand, ensure_ascii=False), json.dumps(hash))
        )
        ctx.eval(prelude)
        ctx.eval(src)
        raw = ctx.eval('__store["nexa:visited:v1"] || ""')
        items = json.loads(raw) if raw else []
        got = items[0]["slug"] if items else None
        if got != expected:
            problems.append(f"{canonical} → 기록 {got!r} (기대 {expected!r})")
        elif expected and not items[0]["url"].startswith(canonical.replace("https://goldmir-95.github.io", "")):
            problems.append(f"{canonical} 기록 주소 {items[0]['url']!r}")

    print(f"[js] chrome.js — 방문 기록 {len(cases)}개 경우 확인")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_analytics() -> int:
    """chrome.js — 로컬 행동 집계 (P2 #17): 조회·검색(0건 포함)·즐겨찾기·NEXA_TRACK 훅."""
    src = (JS / "chrome.js").read_text(encoding="utf-8")
    prelude = '''
    var __store = {};
    var window = globalThis;
    window.localStorage = {
      getItem: function (k) { return __store[k] === undefined ? null : __store[k]; },
      setItem: function (k, v) { __store[k] = String(v); },
      removeItem: function (k) { delete __store[k]; }
    };
    var __timers = [];
    var setTimeout = function (fn) { __timers.push(fn); return __timers.length; };
    var clearTimeout = function () {};
    var __flush = function () { var list = __timers; __timers = []; list.forEach(function (f) { f(); }); };
    var __handlers = {};
    var __results = { count: 0, empty: true };
    var __favButton = {
      getAttribute: function (k) {
        if (k === "data-fav-toggle") return "lol";
        if (k === "aria-pressed") return "true";
        return null;
      },
      closest: function (sel) { return sel === "[data-fav-toggle]" ? __favButton : null; }
    };
    var document = {
      body: {
        hasAttribute: function (n) { return n === "data-page"; },
        getAttribute: function (n) {
          if (n === "data-page") return "hub";
          if (n === "data-game") return "";
          return null;
        }
      },
      documentElement: { getAttribute: function () { return "ko"; } },
      referrer: "",
      querySelector: function (sel) {
        if (sel === "[data-search-results]") return { children: { length: __results.count } };
        if (sel === "[data-search-empty]") return { hidden: !__results.empty };
        if (sel === "[data-search-input]") return { value: "" };
        return null;
      },
      querySelectorAll: function () { return []; },
      addEventListener: function (type, fn) { __handlers[type] = fn; }
    };
    var location = { pathname: "/ko/", hash: "", host: "goldmir-95.github.io" };
    '''
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(src)

    problems = []
    if not ctx.eval('typeof window.NEXA_TRACK === "function"'):
        problems.append("window.NEXA_TRACK 훅이 없음")
    if not ctx.eval('typeof window.NEXA_ANALYTICS === "object"'):
        problems.append("window.NEXA_ANALYTICS 가 없음")

    pages = ctx.eval('window.NEXA_ANALYTICS.summary().pageviews.total')
    if pages != 1:
        problems.append(f"페이지 조회 {pages}건 (기대 1)")
    if not ctx.eval('!!window.NEXA_ANALYTICS.summary().pageviews.paths["/ko/"]'):
        problems.append("조회 경로가 집계되지 않음")

    ctx.eval('window.NEXA_TRACK("custom_event", { key: "value" });')
    if not ctx.eval('window.NEXA_ANALYTICS.read().events.some(function (e) { return e.e === "custom_event" && e.key === "value"; })'):
        problems.append("NEXA_TRACK 으로 넣은 이벤트가 남지 않음")

    # 결과 0건 검색 — 입력이 멈추면 한 건으로 셉니다.
    ctx.eval('''
    __handlers.input({ target: { hasAttribute: function (n) { return n === "data-search-input"; }, value: "없는검색어" } });
    __flush();
    ''')
    summary = json.loads(ctx.eval('JSON.stringify(window.NEXA_ANALYTICS.summary().searches)'))
    if summary["total"] != 1 or summary["empty"] != 1:
        problems.append(f"0건 검색 집계 {summary} (기대 total 1 · empty 1)")

    # 결과가 있는 검색
    ctx.eval('__results.count = 3; __results.empty = false;')
    ctx.eval('''
    __handlers.input({ target: { hasAttribute: function (n) { return n === "data-search-input"; }, value: "포켓몬" } });
    __flush();
    ''')
    summary = json.loads(ctx.eval('JSON.stringify(window.NEXA_ANALYTICS.summary().searches)'))
    terms = {item["q"]: item for item in summary["top"]}
    if summary["total"] != 2 or summary["empty"] != 1:
        problems.append(f"검색 집계 {summary} (기대 total 2 · empty 1)")
    elif terms.get("포켓몬", {}).get("empty") != 0:
        problems.append(f"결과가 있는 검색이 0건으로 잡힘: {terms.get('포켓몬')}")

    # 즐겨찾기 토글 — hub.js 가 aria-pressed 를 바꾼 뒤 값을 읽습니다.
    ctx.eval('__handlers.click({ target: __favButton });')
    ctx.eval('__flush();')
    favs = json.loads(ctx.eval('JSON.stringify(window.NEXA_ANALYTICS.read().favorites)'))
    if favs.get("add") != 1 or not favs.get("items", {}).get("lol", {}).get("on"):
        problems.append(f"즐겨찾기 집계 {favs}")

    stored = ctx.eval('window.localStorage.getItem("nexa:analytics:v1")')
    if not stored or '"v":1' not in stored:
        problems.append("저장 키 nexa:analytics:v1 이 없거나 형식이 다름")

    ctx.eval('window.NEXA_ANALYTICS.clear();')
    if ctx.eval('window.NEXA_ANALYTICS.read().pageviews.total') != 0:
        problems.append("clear() 후에도 집계가 남음")

    print(f"[js] chrome.js 분석 — 조회 {pages}건 · 검색 0건 {summary['empty']}건 · 즐겨찾기 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_nexa_sync() -> int:
    src = (JS / "nexa-sync.js").read_text(encoding="utf-8")
    prelude = r'''
    var __winHandlers = {};
    var __docHandlers = {};
    var __customEvents = [];
    var __consoleErrors = [];
    var console = { error: function () { __consoleErrors.push(Array.prototype.slice.call(arguments).join(" ")); } };
    function CustomEvent(type, init) {
      this.type = type;
      this.detail = init && init.detail !== undefined ? init.detail : null;
    }
    var window = globalThis;
    window.CustomEvent = CustomEvent;
    window.localStorage = {
      _d: {
        "nexa:favs:v1": '[{"slug":"lol"}]',
        "nexa:codes:used": '{"silver:SP1214":true}'
      },
      getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
      setItem: function (k, v) { this._d[k] = String(v); },
      removeItem: function (k) { delete this._d[k]; },
      clear: function () { this._d = {}; }
    };
    window.addEventListener = function (type, fn) {
      (__winHandlers[type] = __winHandlers[type] || []).push(fn);
    };
    window.dispatchEvent = function (ev) {
      __customEvents.push(ev);
      return true;
    };
    var document = {
      visibilityState: "hidden",
      addEventListener: function (type, fn) {
        (__docHandlers[type] = __docHandlers[type] || []).push(fn);
      }
    };
    function __fireWin(type, ev) {
      var list = __winHandlers[type] || [];
      for (var i = 0; i < list.length; i += 1) list[i](ev);
    }
    function __fireDoc(type, ev) {
      var list = __docHandlers[type] || [];
      for (var i = 0; i < list.length; i += 1) list[i](ev);
    }
    '''
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(src)

    problems = []
    if not ctx.eval('window.NexaSync && window.NexaSync.supported === true'):
        problems.append("NexaSync 초기화 또는 supported=true 실패")
    if ctx.eval('window.NexaSync.keys.length') != 9:
        problems.append(f"감시 키 수 불일치: {ctx.eval('window.NexaSync.keys.length')} (기대 9)")
    if ctx.eval('window.NexaSync.get("nexa:favs:v1")') != '[{"slug":"lol"}]':
        problems.append("초기 localStorage 상태 복원 실패(nexa:favs:v1)")
    if ctx.eval('window.NexaSync.get("nexa:codes:used:v1")') != '{"silver:SP1214":true}':
        problems.append("별칭 키(nexa:codes:used:v1) 상태 조회 실패")
    if ctx.eval('window.NexaSync.canonical("nexa:tasks:done:v1")') != "nexa:my:tasks:v1":
        problems.append("별칭 정규화(nexa:tasks:done:v1) 실패")
    if ctx.eval('window.NexaSync.isWatched("nexa:codes:used:v1")') is not True:
        problems.append("별칭 키 isWatched 판별 실패")
    if ctx.eval('window.NexaSync.isWatched("unrelated:key")') is not False:
        problems.append("비감시 키가 isWatched=true 로 판별됨")

    # storage 이벤트 · 별칭 · 예외 격리 · 중복/다른 storageArea/비감시 키 무시
    ctx.eval(r'''
    var __seen = [];
    var __any = [];
    var __afterThrow = [];
    var __off = window.NexaSync.on(["nexa:favs:v1", "nexa:codes:used:v1"], function (c) { __seen.push(c); });
    window.NexaSync.on("nexa:favs:v1", function () { throw new Error("boom"); });
    window.NexaSync.on("nexa:favs:v1", function (c) { __afterThrow.push(c.newValue); });
    window.NexaSync.onAny(function (c) { __any.push(c); });

    // 1) 정상 감시 키 변경 (실제 브라우저처럼 다른 탭이 저장소에 쓴 뒤 storage 이벤트 도착)
    window.localStorage.setItem("nexa:favs:v1", '[{"slug":"lol"},{"slug":"tft"}]');
    __fireWin("storage", { key: "nexa:favs:v1", newValue: '[{"slug":"lol"},{"slug":"tft"}]', storageArea: window.localStorage });
    // 2) 동일 값 재전달 -> 무시되어야 함
    __fireWin("storage", { key: "nexa:favs:v1", newValue: '[{"slug":"lol"},{"slug":"tft"}]', storageArea: window.localStorage });
    // 3) 다른 storageArea -> 무시되어야 함
    __fireWin("storage", { key: "nexa:favs:v1", newValue: '[]', storageArea: {} });
    // 4) 비감시 키 -> 무시되어야 함
    __fireWin("storage", { key: "other:key", newValue: "1", storageArea: window.localStorage });
    // 5) 별칭 키 storage 이벤트 -> canonical 키로 전달
    window.localStorage.setItem("nexa:codes:used", '{"silver:SP1214":true,"wuwa:WUTHERINGGIFT":true}');
    __fireWin("storage", { key: "nexa:codes:used:v1", newValue: '{"silver:SP1214":true,"wuwa:WUTHERINGGIFT":true}', storageArea: window.localStorage });
    ''')
    seen = json.loads(ctx.eval('JSON.stringify(__seen)'))
    if len(seen) != 2:
        problems.append(f"storage 콜백 호출 수 {len(seen)} (기대 2)")
    else:
        if seen[0]["key"] != "nexa:favs:v1" or seen[0]["oldValue"] != '[{"slug":"lol"}]' or seen[0]["source"] != "storage":
            problems.append(f"첫 번째 storage 변경 페이로드 불일치: {seen[0]}")
        if seen[1]["key"] != "nexa:codes:used" or seen[1]["rawKey"] != "nexa:codes:used:v1":
            problems.append(f"별칭 storage 이벤트 정규화 실패: {seen[1]}")
    if json.loads(ctx.eval('JSON.stringify(__afterThrow)')) != ['[{"slug":"lol"},{"slug":"tft"}]']:
        problems.append("선행 콜백 예외가 후속 콜백 실행을 막음")
    if ctx.eval('__customEvents.length') != 2 or ctx.eval('__customEvents[0].type') != "nexasync:change":
        problems.append(f"nexasync:change CustomEvent 발행 수 이상: {ctx.eval('__customEvents.length')}")

    # visibilitychange 스냅샷 diff (손상된 JSON 문자열도 안전하게 전달)
    ctx.eval(r'''
    window.localStorage.setItem("nexa:my:tasks:v1", "{corrupted-json");
    document.visibilityState = "hidden";
    __fireDoc("visibilitychange");
    ''')
    if ctx.eval('__any.length') != 2:
        problems.append("visibilityState=hidden 일 때 불필요한 refresh 발생")
    ctx.eval('document.visibilityState = "visible"; __fireDoc("visibilitychange");')
    any_events = json.loads(ctx.eval('JSON.stringify(__any)'))
    if len(any_events) != 3 or any_events[2]["key"] != "nexa:my:tasks:v1" or any_events[2]["newValue"] != "{corrupted-json" or any_events[2]["source"] != "visibilitychange":
        problems.append(f"visibilitychange diff 동기화 실패: {any_events[-1] if any_events else None}")

    # 구독 해제(off) 및 수동 emit + clear(key=null)
    ctx.eval(r'''
    __off();
    window.localStorage.setItem("nexa:favs:v1", '[{"slug":"ananta"}]');
    var __emitted = window.NexaSync.emit("nexa:favs:v1");
    var __unwatchedEmit = window.NexaSync.emit("unknown:key");
    window.localStorage.clear();
    __fireWin("storage", { key: null, storageArea: window.localStorage });
    ''')
    if ctx.eval('__seen.length') != 2:
        problems.append("off() 해제 후에도 콜백이 다시 실행됨")
    if ctx.eval('__emitted') is not True or ctx.eval('__unwatchedEmit') is not False:
        problems.append("emit() 반환값 불일치")
    cleared_keys = [e["key"] for e in json.loads(ctx.eval('JSON.stringify(__any)'))[4:]]
    if set(cleared_keys) != {"nexa:favs:v1", "nexa:codes:used", "nexa:my:tasks:v1"}:
        problems.append(f"storage clear(key=null) 알림 키 불일치: {cleared_keys}")

    # 사생활 보호 모드 등 localStorage 접근 예외 시 안전 초기화
    ctx_locked = quickjs.Context()
    ctx_locked.eval(r'''
    var window = globalThis;
    Object.defineProperty(window, "localStorage", {
      get: function () { throw new Error("SecurityError"); }
    });
    ''')
    ctx_locked.eval(src)
    if ctx_locked.eval('window.NexaSync.supported') is not False:
        problems.append("localStorage 예외 환경에서 supported !== false")
    if ctx_locked.eval('window.NexaSync.get("nexa:favs:v1")') is not None:
        problems.append("localStorage 예외 환경에서 get() 이 null 이 아님")
    if ctx_locked.eval('window.NexaSync.refresh().length') != 0:
        problems.append("localStorage 예외 환경에서 refresh() 가 빈 배열이 아님")

    print(f"[js] nexa-sync.js — 감시 9키 · storage/별칭/diff/예외격리/차단복구 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_shared_data() -> int:
    src = (JS / "nexa-shared-data.js").read_text(encoding="utf-8")
    prelude = r'''
    var window = globalThis;
    window.localStorage = {
      _d: {},
      getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
      setItem: function (k, v) { this._d[k] = String(v); }
    };
    '''
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(src)

    problems = []
    if not ctx.eval('typeof window.NEXA_CODES === "object" && window.NEXA_CODES !== null'):
        problems.append("window.NEXA_CODES 가 등록되지 않음")
        return 1

    meta = json.loads(ctx.eval(r'''JSON.stringify({
      verifiedDate: window.NEXA_CODES.verifiedDate,
      verifiedAt: window.NEXA_CODES.verifiedAt,
      usedKey: window.NEXA_CODES.usedKey,
      order: window.NEXA_CODES.order,
      games: window.NEXA_CODES.games,
      status: window.NEXA_CODES.status,
      active: window.NEXA_CODES.active,
      expired: window.NEXA_CODES.expired
    })'''))
    if not meta["verifiedDate"] or len(meta["verifiedDate"]) != 10:
        problems.append(f"verifiedDate 형식 오류: {meta['verifiedDate']!r}")
    if not meta["verifiedAt"]:
        problems.append("verifiedAt 이 비어 있음")
    if meta["usedKey"] != "nexa:codes:used":
        problems.append(f"usedKey 불일치: {meta['usedKey']!r}")
    if set(meta["order"]) != set(meta["games"].keys()) or not meta["order"]:
        problems.append("order 와 games 키 집합 불일치")
    for g_key, g_info in meta["games"].items():
        for field in ("label", "short", "redeem", "redeemText"):
            if not str(g_info.get(field) or "").strip():
                problems.append(f"games.{g_key}.{field} 누락")
        if not str(g_info.get("redeem") or "").startswith(("http://", "https://")):
            problems.append(f"games.{g_key}.redeem URL 형식 오류")

    active_ids = set()
    expired_ids = set()
    for bucket_name, items, id_set, expect_dead in (
        ("active", meta["active"], active_ids, False),
        ("expired", meta["expired"], expired_ids, True),
    ):
        if not items:
            problems.append(f"{bucket_name} 목록이 비어 있음")
        for idx, item in enumerate(items):
            g = str(item.get("g") or "")
            code = str(item.get("code") or "")
            if g not in meta["games"]:
                problems.append(f"{bucket_name}[{idx}]: 알 수 없는 게임 태그 {g!r}")
            for field in ("label", "code", "reward", "s", "src"):
                if not str(item.get(field) or "").strip():
                    problems.append(f"{bucket_name}[{idx}]({code}): {field} 누락")
            if code != code.strip():
                problems.append(f"{bucket_name}[{idx}]: 코드에 앞뒤 공백 포함 {code!r}")
            if item.get("s") not in meta["status"]:
                problems.append(f"{bucket_name}[{idx}]({code}): 알 수 없는 상태 {item.get('s')!r}")
            elif expect_dead and item.get("s") != "dead":
                problems.append(f"expired[{idx}]({code}): 상태가 dead 가 아님 ({item.get('s')})")
            elif not expect_dead and item.get("s") == "dead":
                problems.append(f"active[{idx}]({code}): 활성 목록에 dead 상태 포함")
            if not str(item.get("src") or "").startswith(("http://", "https://")):
                problems.append(f"{bucket_name}[{idx}]({code}): 출처 URL 형식 오류")
            uid = f"{g}:{code}"
            if uid in id_set:
                problems.append(f"{bucket_name}: 중복 코드 {uid}")
            id_set.add(uid)

    overlap = sorted(active_ids & expired_ids)
    if overlap:
        problems.append(f"active·expired 중복 코드 존재: {overlap}")

    # 만료 표기 4단계(미확인 시각 카운트다운 금지 규칙 포함)
    expiry_checks = json.loads(ctx.eval(r'''(function () {
      var C = window.NEXA_CODES;
      var now = new Date("2026-12-16T10:00:00+09:00");
      return JSON.stringify({
        exactFuture: C.expiryInfo({ g: "silver", code: "A", expireAt: "2026-12-16T22:36" }, now),
        exactPast: C.expiryInfo({ g: "silver", code: "B", expireAt: "2026-12-16T09:59" }, now),
        dateTomorrow: C.expiryInfo({ g: "starrail", code: "C", expireDate: "2026-12-17" }, now),
        dateToday: C.expiryInfo({ g: "starrail", code: "D", expireDate: "2026-12-16" }, now),
        datePast: C.expiryInfo({ g: "starrail", code: "E", expireDate: "2026-12-15" }, now),
        unknown: C.expiryInfo({ g: "wuwa", code: "F", ends: "" }, now),
        verify: C.expiryInfo({ g: "starrail", code: "G", expireDate: "2026-12-17", verify: true }, now)
      });
    })()'''))
    if expiry_checks["exactFuture"]["tier"] != "exact" or expiry_checks["exactFuture"]["label"] != "12시간 36분 남음" or expiry_checks["exactFuture"]["urgency"] != "urgent":
        problems.append(f"정확 시각 카운트다운 오류: {expiry_checks['exactFuture']}")
    if not expiry_checks["exactPast"]["expired"] or expiry_checks["exactPast"]["label"] != "만료됨":
        problems.append(f"정확 시각 만료 판정 오류: {expiry_checks['exactPast']}")
    if expiry_checks["dateTomorrow"]["tier"] != "date" or expiry_checks["dateTomorrow"]["label"] != "내일 만료 예정 · 시각 미공지":
        problems.append(f"시각 미공지 내일 표기 오류: {expiry_checks['dateTomorrow']}")
    if "시간" in expiry_checks["dateTomorrow"]["label"] or "분 남음" in expiry_checks["dateTomorrow"]["label"]:
        problems.append("시각 미공지 코드에 분/시간 카운트다운이 노출됨")
    if expiry_checks["dateToday"]["label"] != "오늘 만료 예정 · 시각 미공지":
        problems.append(f"시각 미공지 오늘 표기 오류: {expiry_checks['dateToday']}")
    if not expiry_checks["datePast"]["expired"]:
        problems.append("지난 날짜 코드가 만료로 판정되지 않음")
    if expiry_checks["unknown"]["tier"] != "unknown" or expiry_checks["unknown"]["label"] != "만료일 미정":
        problems.append(f"만료일 미정 표기 오류: {expiry_checks['unknown']}")
    if expiry_checks["verify"]["tier"] != "check" or expiry_checks["verify"]["label"] != "사용 가능 여부 확인 중" or not expiry_checks["verify"]["detail"]:
        problems.append(f"오류 제보 확인 중 표기 오류: {expiry_checks['verify']}")

    # normalizeUsed · saveUsed/loadUsed · summarize/unusedList 정합성
    agg = json.loads(ctx.eval(r'''(function () {
      var C = window.NEXA_CODES;
      var now = new Date("2026-12-16T10:00:00+09:00");
      var badNorm = C.normalizeUsed("{broken-json");
      var arrNorm = C.normalizeUsed(["silver:A", "", "wuwa:B"]);
      var objNorm = C.normalizeUsed({ "silver:A": true, "silver:NO": false });
      var s0 = C.summarize({}, now);
      var list0 = C.unusedList({}, now);
      var pick = {};
      if (list0.length >= 2) {
        pick[C.usedId(list0[0].code)] = true;
        pick[C.usedId(list0[1].code)] = true;
      }
      C.saveUsed(pick);
      var loaded = C.loadUsed();
      var s1 = C.summarize(loaded, now);
      var list1 = C.unusedList(loaded, now);
      return JSON.stringify({
        badNorm: badNorm, arrNorm: arrNorm, objNorm: objNorm,
        s0: s0, list0Len: list0.length,
        loadedKeys: Object.keys(loaded).length, s1: s1, list1Len: list1.length
      });
    })()'''))
    if agg["badNorm"] != {}:
        problems.append(f"손상된 JSON normalizeUsed 복구 실패: {agg['badNorm']}")
    if agg["arrNorm"] != {"silver:A": True, "wuwa:B": True} or agg["objNorm"] != {"silver:A": True}:
        problems.append(f"normalizeUsed 정규화 오류: {agg['arrNorm']} / {agg['objNorm']}")
    s0, s1 = agg["s0"], agg["s1"]
    if s0["used"] + s0["unused"] + s0["expiredActive"] != s0["total"]:
        problems.append(f"summarize 합계 불일치: {s0}")
    if s0["official"] + s0["reported"] != s0["unused"]:
        problems.append(f"official+reported !== unused: {s0}")
    if agg["list0Len"] != s0["unused"]:
        problems.append(f"unusedList({agg['list0Len']}) !== summarize.unused({s0['unused']})")
    if agg["loadedKeys"] != 2 or s1["used"] != 2 or s1["unused"] != s0["unused"] - 2 or agg["list1Len"] != s1["unused"]:
        problems.append(f"사용 완료 차감 정합성 오류: s0={s0['unused']} s1={s1} list1={agg['list1Len']}")
    # 활성 = total - 만료. 사용 체크로는 줄지 않아야 합니다(PR #6 리뷰).
    if s0["active"] != s0["total"] - s0["byStatus"]["expired"] or s0["activeCount"] != s0["active"]:
        problems.append(f"활성(total-만료) 계산 오류: total={s0['total']} active={s0['active']} expired={s0['byStatus']['expired']}")
    if s1["active"] != s0["active"]:
        problems.append(f"사용 체크가 활성 수를 바꿈: {s0['active']} -> {s1['active']}")

    # 이슈 #21 — 화면 목록 분리(splitCodes): 기한 경과 코드는 활성 목록에서 빠지고 만료 목록에 딱 한 번.
    # 확인 중(verify)·기한 미정(ends 없음)은 만료로 만들지 않고, 분리 결과는 원본 배열을 건드리지 않습니다.
    split = json.loads(ctx.eval(r'''(function () {
      var C = window.NEXA_CODES;
      var nowMs = new Date("2026-12-16T10:00:00+09:00").getTime();
      var now = new Date(nowMs);
      var later = new Date(nowMs + 6000);
      var origA = C.active.length, origE = C.expired.length;
      function mk(code, fields) {
        var c = { g: "starrail", label: "스타레일", code: code, reward: "t", s: "official", note: "t", src: "https://example.com" };
        for (var k in fields) c[k] = fields[k];
        return c;
      }
      var edge = mk("SPLIT_EDGE", { expireAt: "2026-12-16T10:00:03", ends: "2026-12-16T10:00:03" });
      var verifying = mk("SPLIT_VERIFY", { verify: true, ends: "" });
      var unknown = mk("SPLIT_UNKNOWN", { ends: "" });
      var dupActive = mk("SPLIT_DUP", { s: "dead", ends: "" });
      C.active.push(edge); C.active.push(verifying); C.active.push(unknown); C.active.push(dupActive);
      C.expired.push(mk("SPLIT_DUP", { s: "dead", ends: "" }));
      var before = C.splitCodes(now);
      var after = C.splitCodes(later);
      function has(list, code) { for (var i = 0; i < list.length; i++) if (list[i].code === code) return true; return false; }
      function count(list, code) { var n = 0; for (var j = 0; j < list.length; j++) if (list[j].code === code) n += 1; return n; }
      var consistent = true;
      [before, after].forEach(function (s) {
        s.active.forEach(function (c) { if (C.classifyCodeStatus(c, s.now) === "expired") consistent = false; });
        s.expired.forEach(function (c) { if (C.classifyCodeStatus(c, s.now) !== "expired") consistent = false; });
      });
      var out = {
        beforeActive: has(before.active, "SPLIT_EDGE"), beforeExpired: has(before.expired, "SPLIT_EDGE"),
        afterActive: has(after.active, "SPLIT_EDGE"), afterExpired: count(after.expired, "SPLIT_EDGE"),
        dupExpiredOnce: count(before.expired, "SPLIT_DUP"), dupActive: has(before.active, "SPLIT_DUP"),
        verifyKept: has(after.active, "SPLIT_VERIFY"), unknownKept: has(after.active, "SPLIT_UNKNOWN"),
        verifyDead: has(after.expired, "SPLIT_VERIFY"), unknownDead: has(after.expired, "SPLIT_UNKNOWN"),
        activeLen: C.active.length === origA + 4, expiredLen: C.expired.length === origE + 1,
        consistent: consistent,
        activeMatches: before.active.length === C.summarize({}, now).active
      };
      C.active.length = origA;
      C.expired.length = origE;
      return JSON.stringify(out);
    })()'''))
    if not split["beforeActive"] or split["beforeExpired"]:
        problems.append(f"만료 직전 분리 오류: {split}")
    if split["afterActive"] or split["afterExpired"] != 1:
        problems.append(f"만료 직후 분리 오류(활성에 남거나 중복): {split}")
    if split["dupExpiredOnce"] != 1 or split["dupActive"]:
        problems.append(f"양쪽 배열 중복 코드 처리 오류: {split}")
    if not split["verifyKept"] or not split["unknownKept"] or split["verifyDead"] or split["unknownDead"]:
        problems.append(f"확인 중·기한 미정을 만료로 처리함: {split}")
    if not (split["activeLen"] and split["expiredLen"] and split["consistent"] and split["activeMatches"]):
        problems.append(f"분리 결과 불일치(원본 변형·판정 불일치·활성 수 불일치): {split}")

    print(f"[js] nexa-shared-data.js — 활성 {len(meta['active'])} · 만료 {len(meta['expired'])} · 중복 0 · 만료4단계·차감·목록분리 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_today() -> int:
    src = (JS / "today.js").read_text(encoding="utf-8")
    prelude = r'''
    var __winHandlers = {};
    var __docHandlers = {};
    var window = globalThis;
    window.localStorage = {
      _d: {},
      getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
      setItem: function (k, v) { this._d[k] = String(v); },
      removeItem: function (k) { delete this._d[k]; }
    };
    window.addEventListener = function (type, fn) {
      (__winHandlers[type] = __winHandlers[type] || []).push(fn);
    };
    function __pad2(n) { return n < 10 ? "0" + n : String(n); }
    var Intl = {
      DateTimeFormat: function () {
        this.formatToParts = function (date) {
          var k = new Date(date.getTime() + 9 * 3600000);
          return [
            { type: "year", value: String(k.getUTCFullYear()) },
            { type: "month", value: __pad2(k.getUTCMonth() + 1) },
            { type: "day", value: __pad2(k.getUTCDate()) },
            { type: "hour", value: __pad2(k.getUTCHours()) }
          ];
        };
      }
    };
    var __payloadEl = { textContent: "" };
    var __tiles = {};
    var __values = {};
    ["codes", "events", "tasks", "news"].forEach(function (k) {
      var tile = { className: "today-tile" };
      __tiles[k] = tile;
      __values[k] = {
        textContent: "",
        closest: function (sel) { return sel === "[data-today-tile]" ? tile : null; }
      };
    });
    var __card = {
      getAttribute: function (name) {
        if (name === "data-label-mine") return "내 게임 {n}개";
        if (name === "data-label-all") return "전체 게임";
        return null;
      }
    };
    var __scope = { textContent: "", hidden: true };
    var document = {
      querySelector: function (sel) {
        if (sel === "[data-today-data]") return __payloadEl;
        if (sel === "[data-today-card]") return __card;
        if (sel === "[data-today-scope]") return __scope;
        var m = sel.match(/^\[data-today-value="([^"]+)"\]$/);
        if (m) return __values[m[1]] || null;
        return null;
      },
      addEventListener: function (type, fn) {
        (__docHandlers[type] = __docHandlers[type] || []).push(fn);
      }
    };
    function __fireStorage(key) {
      var list = __winHandlers.storage || [];
      for (var i = 0; i < list.length; i += 1) list[i]({ key: key });
    }
    '''
    sample_payload = {
        "date": "2026-12-16",
        "codes": [
            ["silver", "silver-palace", "C1", "", "official"],
            ["silver", "silver-palace", "C2", "2099-01-01", "official"],
            ["genshin", "genshin", "G1", "", "official"],
            ["genshin", "genshin", "OLD", "2000-01-01", "official"],
            ["genshin", "genshin", "NOSTATUS", "", ""],
        ],
        "events": [
            ["silver-palace", "2026-12-15", "2026-12-18"],
            ["genshin", "2026-12-16", "2026-12-16"],
            ["wuwa", "2026-12-20", "2026-12-21"],
        ],
        "news": [
            ["silver-palace", "2026-12-16"],
            ["genshin", "2026-12-15"],
        ],
        "tasks": {
            "silver-palace": {"d": ["d1", "d2"], "w": ["w1"]},
            "genshin": {"d": ["gd1"], "w": ["gw1"]},
        },
        "taskDefault": ["silver-palace", "genshin"],
    }
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(f"__payloadEl.textContent = {json.dumps(json.dumps(sample_payload))};")
    ctx.eval(src)

    problems = []
    # 1) 전체 기준 초기 집계
    snap1 = json.loads(ctx.eval('JSON.stringify({c:__values.codes.textContent, e:__values.events.textContent, t:__values.tasks.textContent, n:__values.news.textContent, s:__scope.textContent})'))
    if snap1 != {"c": "3", "e": "2", "t": "5", "n": "1", "s": "전체 게임"}:
        problems.append(f"전체 기준 초기 집계 불일치: {snap1}")

    # 2) periodDay / periodWeek 경계 검증 (04:00 KST 초기화 기준)
    p_before = ctx.eval('window.__NEXATODAY__.periodDay(4, new Date("2026-12-16T03:59:00+09:00"))')
    p_after = ctx.eval('window.__NEXATODAY__.periodDay(4, new Date("2026-12-16T04:00:00+09:00"))')
    p_week = ctx.eval('window.__NEXATODAY__.periodWeek("2026-12-16")')
    if p_before != "2026-12-15" or p_after != "2026-12-16" or p_week != "2026-12-14":
        problems.append(f"기간 계산 오류: before={p_before} after={p_after} week={p_week}")

    # 3) 즐겨찾기 범위 축소 + 사용 코드 차감 + 오늘/이번주 숙제 완료 차감
    ctx.eval(r'''
    var dayKey = window.__NEXATODAY__.periodDay(window.__NEXATODAY__.resetHourForGame("silver-palace", {}), new Date());
    var weekKey = window.__NEXATODAY__.periodWeek(dayKey);
    window.localStorage.setItem("nexa:favs:v1", JSON.stringify([{ slug: "silver-palace" }]));
    window.localStorage.setItem("nexa:codes:used", JSON.stringify({ "silver:C1": true }));
    window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
      reset: "04",
      dailyKey: dayKey,
      weeklyKey: weekKey,
      dailyDone: { "silver-palace:d1": true },
      weeklyDone: { "silver-palace:w1": true }
    }));
    __fireStorage("nexa:favs:v1");
    ''')
    snap2 = json.loads(ctx.eval('JSON.stringify({c:__values.codes.textContent, e:__values.events.textContent, t:__values.tasks.textContent, n:__values.news.textContent, s:__scope.textContent})'))
    if snap2 != {"c": "1", "e": "1", "t": "1", "n": "1", "s": "내 게임 1개"}:
        problems.append(f"즐겨찾기·차감 후 집계 불일치: {snap2}")

    # 4) 지난 날짜 dailyKey 는 오늘 완료로 차감되지 않아야 함
    ctx.eval(r'''
    var curWeek = window.__NEXATODAY__.periodWeek(window.__NEXATODAY__.periodDay(window.__NEXATODAY__.resetHourForGame("silver-palace", {}), new Date()));
    window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
      reset: "04",
      dailyKey: "1999-01-01",
      weeklyKey: curWeek,
      dailyDone: { "silver-palace:d1": true, "silver-palace:d2": true },
      weeklyDone: { "silver-palace:w1": true }
    }));
    __fireStorage("nexa:my:tasks:v1");
    ''')
    if ctx.eval('__values.tasks.textContent') != "2":
        problems.append(f"지난 dailyKey 숙제가 차감됨: tasks={ctx.eval('__values.tasks.textContent')} (기대 2)")

    # 미지원 게임만 선택한 경우와 지원 게임이 섞인 경우를 구분한다.
    ctx.eval(r'''
    var originalFavs = window.localStorage.getItem("nexa:favs:v1");
    window.localStorage.setItem("nexa:favs:v1", JSON.stringify([{slug:"arc-raiders"}]));
    window.__NEXATODAY__.apply();
    ''')
    if ctx.eval('__values.tasks.textContent') != "—" or "is-missing" not in ctx.eval('__tiles.tasks.className'):
        problems.append("미지원 게임의 숙제가 완료 0건으로 표시됨")
    ctx.eval(r'''
    window.localStorage.setItem("nexa:favs:v1", JSON.stringify([{slug:"arc-raiders"}, {slug:"silver-palace"}]));
    window.__NEXATODAY__.apply();
    ''')
    if ctx.eval('__values.tasks.textContent') != "2" or "is-missing" in ctx.eval('__tiles.tasks.className'):
        problems.append("혼합 즐겨찾기에서 지원 게임의 숙제 집계 복원 실패")
    ctx.eval('window.localStorage.setItem("nexa:favs:v1", originalFavs)')

    # 5) 정상 0건(빈 배열) vs 파싱 실패(null) 구분
    ctx.eval('__payloadEl.textContent = JSON.stringify({ date: "2026-12-16", codes: [], events: [], news: [], tasks: {}, taskDefault: [] }); window.__NEXATODAY__.apply();')
    snap_empty = json.loads(ctx.eval('JSON.stringify({c:__values.codes.textContent, e:__values.events.textContent, t:__values.tasks.textContent, n:__values.news.textContent, cls:__tiles.events.className})'))
    if snap_empty["c"] != "0" or snap_empty["e"] != "0" or snap_empty["t"] != "0" or snap_empty["n"] != "0" or "is-empty" not in snap_empty["cls"]:
        problems.append(f"정상 0건 처리 오류: {snap_empty}")

    ctx.eval('__payloadEl.textContent = JSON.stringify({ date: "2026-12-16", codes: null, events: null, news: null, tasks: null, taskDefault: [] }); window.__NEXATODAY__.apply();')
    snap_null = json.loads(ctx.eval('JSON.stringify({c:__values.codes.textContent, e:__values.events.textContent, t:__values.tasks.textContent, n:__values.news.textContent})'))
    if snap_null != {"c": "—", "e": "—", "t": "—", "n": "—"}:
        problems.append(f"누락(null) 데이터 표기 오류: {snap_null}")

    # 6) 손상된 localStorage 복구
    ctx.eval(f"__payloadEl.textContent = {json.dumps(json.dumps(sample_payload))};")
    ctx.eval('window.localStorage.setItem("nexa:favs:v1", "{bad"); window.localStorage.setItem("nexa:codes:used", "{bad"); window.localStorage.setItem("nexa:my:tasks:v1", "[]"); window.__NEXATODAY__.apply();')
    if ctx.eval('__values.codes.textContent') != "3" or ctx.eval('__values.tasks.textContent') != "5":
        problems.append("손상된 localStorage 복구 실패")

    # 7) B-18: MY v2(dayKeys/weekKeys) 호환 · 게임별 경계 · 다른 게임 기록 보존 · 손상 데이터
    ctx.eval(f"__payloadEl.textContent = {json.dumps(json.dumps(sample_payload))};")
    ctx.eval('window.localStorage.setItem("nexa:favs:v1", "[]"); window.localStorage.setItem("nexa:codes:used", "{}");')
    ctx.eval(r"""
    var __NOW = new Date("2026-12-16T12:00:00+09:00");
    var __dk = window.__NEXATODAY__.periodDay(window.__NEXATODAY__.resetHourForGame("silver-palace", {}), __NOW);
    var __wk = window.__NEXATODAY__.periodWeek(__dk);
    var __gk = window.__NEXATODAY__.periodDay(window.__NEXATODAY__.resetHourForGame("genshin", {}), __NOW);
    var __gw = window.__NEXATODAY__.periodWeek(__gk);
    window.__v2 = function (done) {
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        v: 2,
        dayKeys: { "silver-palace": __dk, "genshin": __gk },
        weekKeys: { "silver-palace": __wk, "genshin": __gw },
        dailyDone: done.d || {}, weeklyDone: done.w || {}
      }));
      window.__NEXATODAY__.apply(__NOW);
      return __values.tasks.textContent;
    };
    """)
    base_left = ctx.eval('window.__v2({})')
    one_done = ctx.eval('window.__v2({d: {"silver-palace:d1": true}})')
    two_done = ctx.eval('window.__v2({d: {"silver-palace:d1": true, "genshin:gd1": true}, w: {"silver-palace:w1": true}})')
    undone = ctx.eval('window.__v2({})')
    if base_left != "5" or one_done != "4" or two_done != "2" or undone != "5":
        problems.append(f"B-18 v2 숙제 체크/해제 집계 오류: {base_left}/{one_done}/{two_done}/{undone} (기대 5/4/2/5)")
    # 일일 키가 지난 게임만 초기화, 다른 게임 기록은 보존
    stale = ctx.eval(r"""
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        v: 2, dayKeys: { "silver-palace": "1999-01-01", "genshin": __gk },
        weekKeys: { "silver-palace": __wk, "genshin": __gw },
        dailyDone: { "silver-palace:d1": true, "genshin:gd1": true }, weeklyDone: { "silver-palace:w1": true }
      }));
      window.__NEXATODAY__.apply(__NOW); __values.tasks.textContent;""")
    if stale != "3":
        problems.append(f"B-18 게임별 일일 키 경계 오류: {stale} (기대 3: silver d1 초기화, genshin gd1·silver w1 유지)")
    # 주간 키 경계(지난 주)
    stale_w = ctx.eval(r"""
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        v: 2, dayKeys: { "silver-palace": __dk, "genshin": __gk },
        weekKeys: { "silver-palace": "1999-01-04", "genshin": __gw },
        dailyDone: {}, weeklyDone: { "silver-palace:w1": true, "genshin:gw1": true }
      }));
      window.__NEXATODAY__.apply(__NOW); __values.tasks.textContent;""")
    if stale_w != "4":
        problems.append(f"B-18 주간 키 경계 오류: {stale_w} (기대 4)")
    # 게임별 초기화 시각: LoL/TFT 00시 vs 일반 지역 기준
    rh = ctx.eval('JSON.stringify([window.__NEXATODAY__.resetHourForGame("lol", {}), window.__NEXATODAY__.resetHourForGame("silver-palace", {})])')
    if json.loads(rh)[0] != 0 or json.loads(rh)[1] == 0:
        problems.append(f"B-18 게임별 초기화 시각 오류: {rh}")
    # 손상 데이터 여러 형태
    for bad in ('"str"', '123', 'null', '{"v":2,"dayKeys":"x","weekKeys":[],"dailyDone":5}', '{"v":2,"dayKeys":{"silver-palace":7}}'):
        out = ctx.eval(f'window.localStorage.setItem("nexa:my:tasks:v1", {json.dumps(bad)}); window.__NEXATODAY__.apply(__NOW); __values.tasks.textContent;')
        if out != "5":
            problems.append(f"B-18 손상 숙제 저장소 복구 실패({bad}): {out}")
    # 즐겨찾기 필터 + 다른 게임 기록 미반영
    fav_out = ctx.eval(r"""
      window.localStorage.setItem("nexa:favs:v1", JSON.stringify([{ slug: "genshin" }]));
      window.__v2({d: {"genshin:gd1": true, "silver-palace:d1": true}});""")
    if fav_out != "1":
        problems.append(f"B-18 즐겨찾기 필터 숙제 집계 오류: {fav_out} (기대 1)")

    # 7-B) 업무 014-B: 구형(v1) 숙제 저장 기록의 월요일 04:30 vs 05:00 KST 초기화 경계(아시아 실버 팰리스) · 지역별 시각 · 저장값 보존
    ctx.eval(r"""
      var __spPayload = {
        date: "2026-12-21",
        codes: [], events: [], news: [],
        tasks: {
          "silver-palace": {
            d: ["d-stamina", "d-commission", "d-login", "d-shop"],
            w: ["w-directive", "w-boss", "w-arena"]
          },
          "lol": { d: ["d-win"], w: ["w-clash"] }
        },
        taskDefault: ["silver-palace"]
      };
      __payloadEl.textContent = JSON.stringify(__spPayload);
      window.localStorage.setItem("nexa:favs:v1", JSON.stringify([{ slug: "silver-palace" }]));
      window.__rawV1 = JSON.stringify({
        reset: "04",
        dailyKey: "2026-12-20",
        weeklyKey: "2026-12-14",
        dailyDone: { "silver-palace:d-stamina": true },
        weeklyDone: { "silver-palace:w-directive": true }
      });
      window.localStorage.setItem("nexa:my:tasks:v1", window.__rawV1);
      window.__NEXATODAY__.apply(new Date("2026-12-21T04:30:00+09:00"));
      window.__v1At0430 = __values.tasks.textContent;
      window.__rawAfter0430 = window.localStorage.getItem("nexa:my:tasks:v1");
      window.__NEXATODAY__.apply(new Date("2026-12-21T05:00:00+09:00"));
      window.__v1At0500 = __values.tasks.textContent;
      window.__rawAfter0500 = window.localStorage.getItem("nexa:my:tasks:v1");
      // MY 방문(이관) 직후 동일 시각(04:30) 비교: dayKeys/weekKeys 로 이관되어도 수치 동일(5)
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        v: 2, region: "asia", games: { "silver-palace": true },
        dayKeys: { "silver-palace": "2026-12-20" },
        weekKeys: { "silver-palace": "2026-12-14" },
        dailyDone: { "silver-palace:d-stamina": true },
        weeklyDone: { "silver-palace:w-directive": true }
      }));
      window.__NEXATODAY__.apply(new Date("2026-12-21T04:30:00+09:00"));
      window.__v2At0430 = __values.tasks.textContent;
      window.__NEXATODAY__.apply(new Date("2026-12-21T05:00:00+09:00"));
      window.__v2At0500 = __values.tasks.textContent;
    """)
    v1_0430 = ctx.eval('window.__v1At0430')
    v1_0500 = ctx.eval('window.__v1At0500')
    v2_0430 = ctx.eval('window.__v2At0430')
    v2_0500 = ctx.eval('window.__v2At0500')
    preserved = ctx.eval('window.__rawAfter0430 === window.__rawV1 && window.__rawAfter0500 === window.__rawV1')
    if (v1_0430, v1_0500, v2_0430, v2_0500) != ("5", "7", "5", "7") or not preserved:
        problems.append(f"014-B 구형 v1 월 04:30/05:00 경계 또는 저장값 보존 오류: v1=({v1_0430},{v1_0500}) v2=({v2_0430},{v2_0500}) preserved={preserved}")
    # 지역별 서버 초기화 시각(asia=5, europe=12, america=18, lol/tft=0, 미등록=5)
    reg_hours = json.loads(ctx.eval('''JSON.stringify([
      window.__NEXATODAY__.resetHourForGame("silver-palace", {region:"asia"}),
      window.__NEXATODAY__.resetHourForGame("silver-palace", {region:"europe"}),
      window.__NEXATODAY__.resetHourForGame("silver-palace", {region:"america"}),
      window.__NEXATODAY__.resetHourForGame("lol", {region:"america"}),
      window.__NEXATODAY__.resetHourForGame("tft", {region:"europe"}),
      window.__NEXATODAY__.resetHourForGame("unknown-game", {reset:"00"})
    ])'''))
    if reg_hours != [5, 12, 18, 0, 0, 5]:
        problems.append(f"014-B 지역/게임별 초기화 시각 불일치: {reg_hours} (기대 [5, 12, 18, 0, 0, 5])")
    # 복구: 이후 B-19 테스트용 payload 복원
    ctx.eval(f"__payloadEl.textContent = {json.dumps(json.dumps(sample_payload))};")
    ctx.eval('window.localStorage.setItem("nexa:favs:v1", "[]");')

    # 8) B-19: 시각 주입 만료 경계 · 7일 경계 · 상태 누락 · 사용 처리 · NEXA_CODES 판정 일치
    ev = lambda entry, now: ctx.eval(f'JSON.stringify(window.__NEXATODAY__.classifyCode({json.dumps(entry)}, new Date({json.dumps(now)})))')
    exact = ["silver", "silver-palace", "X", "2026-12-18T01:00:00+09:00", "official"]
    before = json.loads(ev(exact, "2026-12-18T00:59:00+09:00"))
    after = json.loads(ev(exact, "2026-12-18T01:00:00+09:00"))
    if before != "official_active" or after == "official_active":
        problems.append(f"B-19 정확한 만료 시각 경계 오류: before={before} after={after}")
    day_entry = ["silver", "silver-palace", "Y", "2026-12-23", "official"]
    d7 = json.loads(ev(day_entry, "2026-12-16T09:00:00+09:00"))
    d8 = json.loads(ev(day_entry, "2026-12-15T09:00:00+09:00"))
    gone = json.loads(ev(day_entry, "2026-12-24T09:00:00+09:00"))
    if gone == "official_active" or d7 != "official_active" or d8 != "official_active":
        problems.append(f"B-19 날짜 기준 만료 판정 오류: d7={d7} d8={d8} gone={gone}")
    missing = json.loads(ev(["silver", "silver-palace", "Z", "", ""], "2026-12-16T09:00:00+09:00"))
    if missing == "official_active":
        problems.append(f"B-19 상태 누락 코드가 확정으로 판정됨: {missing}")
    # 만료 임박 배지는 확정·미사용·기간 내 코드만 (사용 처리 시 감소)
    ctx.eval(r"""
      var __sp = JSON.parse(__payloadEl.textContent);
      __sp.codes = [["silver","silver-palace","S1","2026-12-18","official"],["silver","silver-palace","S2","2026-12-18","official"]];
      __payloadEl.textContent = JSON.stringify(__sp);
      window.localStorage.setItem("nexa:codes:used", "{}");
      window.__NEXATODAY__.apply(new Date("2026-12-16T12:00:00+09:00"));
    """)
    c_before = ctx.eval('__values.codes.textContent')
    ctx.eval('window.localStorage.setItem("nexa:codes:used", JSON.stringify({"silver:S1": true})); window.__NEXATODAY__.apply(new Date("2026-12-16T12:00:00+09:00"));')
    c_used = ctx.eval('__values.codes.textContent')
    ctx.eval('window.localStorage.setItem("nexa:codes:used", "{}"); window.__NEXATODAY__.apply(new Date("2026-12-19T00:00:00+09:00"));')
    c_expired = ctx.eval('__values.codes.textContent')
    if (c_before, c_used, c_expired) != ("2", "1", "0"):
        problems.append(f"B-19 사용/만료 전후 집계 오류: {(c_before, c_used, c_expired)} (기대 2/1/0)")
    # 공통 판정(NEXA_CODES)과 동일 입력 비교
    shared = (JS / "nexa-shared-data.js").read_text(encoding="utf-8")
    if "classifyCodeStatus" in shared:
        c2 = quickjs.Context()
        c2.eval("var window = globalThis; window.localStorage = { getItem: function(){return null;}, setItem: function(){} }; var document = { addEventListener: function(){}, querySelector: function(){return null;}, readyState: 'complete' }; window.addEventListener = function(){};")
        try:
            c2.eval(shared)
            has_api = c2.eval("typeof (window.NEXA_CODES && window.NEXA_CODES.classifyCodeStatus)") == "function"
        except Exception:
            has_api = False
        if has_api:
            for now in ("2026-12-16T09:00:00+09:00", "2026-12-18T00:59:00+09:00", "2026-12-18T01:00:00+09:00", "2026-12-30T00:00:00+09:00"):
                for entry in (exact, day_entry, ["silver", "silver-palace", "Q", "", "official"]):
                    mine = json.loads(ev(entry, now))
                    theirs = c2.eval('JSON.stringify(window.NEXA_CODES.classifyCodeStatus({s:"official", ends:%s}, new Date(%s)))' % (json.dumps(entry[3]), json.dumps(now)))
                    theirs = json.loads(theirs)
                    if isinstance(theirs, dict):
                        theirs = theirs.get("status") or theirs.get("code")
                    if (mine == "official_active") != (theirs == "official_active"):
                        problems.append(f"B-19 NEXA_CODES 판정 불일치: now={now} entry={entry[3]!r} mine={mine} shared={theirs}")

    print(f"[js] today.js — 전체/즐겨찾기·차감·기간경계·0건/null구분 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_onboarding() -> int:
    src = (JS / "onboarding.js").read_text(encoding="utf-8")

    def make_ctx(initial_storage: dict[str, str]) -> quickjs.Context:
        ctx = quickjs.Context()
        ctx.eval(f'''
        var __dispatched = [];
        var __docHandlers = {{}};
        function Event(type) {{ this.type = type; }}
        function StorageEvent(type, init) {{
          this.type = type;
          this.key = init ? init.key : null;
          this.newValue = init ? init.newValue : null;
        }}
        var window = globalThis;
        window.Event = Event;
        window.StorageEvent = StorageEvent;
        window.dispatchEvent = function (ev) {{ __dispatched.push({{ type: ev.type, key: ev.key || null }}); return true; }};
        window.localStorage = {{
          _d: {json.dumps(initial_storage)},
          getItem: function (k) {{ return this._d[k] === undefined ? null : this._d[k]; }},
          setItem: function (k, v) {{ this._d[k] = String(v); }}
        }};
        function __mkBtn(attrs) {{
          var el = {{
            _a: Object.assign({{}}, attrs || {{}}),
            _h: {{}},
            className: "nx-onboard-card",
            disabled: false,
            hidden: false,
            textContent: (attrs && attrs["data-label-idle"]) || "",
            focused: false,
            getAttribute: function (k) {{ return this._a[k] === undefined ? null : this._a[k]; }},
            setAttribute: function (k, v) {{ this._a[k] = String(v); }},
            addEventListener: function (t, fn) {{ this._h[t] = fn; }},
            focus: function () {{ this.focused = true; }}
          }};
          return el;
        }}
        var __cards = [
          __mkBtn({{ "data-onboard-game": "silver-palace", "data-onboard-name": "실버 팰리스", "data-onboard-url": "/silver-palace/", "data-onboard-color": "#d9b779", "data-onboard-img": "/img/sp.webp", "aria-pressed": "false" }}),
          __mkBtn({{ "data-onboard-game": "lol", "data-onboard-name": "리그 오브 레전드", "data-onboard-url": "/lol/", "data-onboard-color": "#c8aa6e", "data-onboard-img": "/img/lol.webp", "aria-pressed": "false" }})
        ];
        var __done = __mkBtn({{ "data-label-idle": "게임을 선택해 주세요" }});
        var __skip = __mkBtn({{}});
        var __opener = __mkBtn({{}});
        var __expand = __mkBtn({{}});
        var __prompt = {{ hidden: false }};
        var __hint = {{ hidden: false }};
        var __panel = {{ hidden: true, _h: {{}}, addEventListener: function (t, fn) {{ this._h[t] = fn; }} }};
        var __labels = {{ textContent: JSON.stringify({{ picked: "{{n}}개 선택 완료" }}) }};
        var __bodyClasses = {{}};
        var __root = {{
          hidden: true,
          querySelector: function (sel) {{
            if (sel === "[data-onboard-prompt]") return __prompt;
            if (sel === "[data-onboard-panel]") return __panel;
            if (sel === "[data-onboard-expand]") return __expand;
            if (sel === ".nx-onboard-grid") return {{ children: __cards }};
            if (sel === "[data-onboard-done]") return __done;
            if (sel === "[data-onboard-hint]") return __hint;
            return null;
          }},
          querySelectorAll: function (sel) {{
            if (sel === "[data-onboard-game]") return __cards;
            if (sel === "[data-onboard-skip]") return [__skip];
            return [];
          }}
        }};
        var document = {{
          activeElement: __opener,
          body: {{
            classList: {{
              add: function (c) {{ __bodyClasses[c] = true; }},
              remove: function (c) {{ delete __bodyClasses[c]; }},
              contains: function (c) {{ return !!__bodyClasses[c]; }}
            }}
          }},
          querySelector: function (sel) {{
            if (sel === "[data-onboard]") return __root;
            if (sel === "[data-onboard-open]") return __opener;
            if (sel === "[data-onboard-labels]") return __labels;
            return null;
          }},
          addEventListener: function (t, fn) {{ __docHandlers[t] = fn; }}
        }};
        ''')
        ctx.eval(src)
        return ctx

    problems = []
    # 시나리오 A: 첫 방문 시 한 줄 안내만 표시(목록 접힘·스크롤 잠금 없음) → 설정하기 클릭 시 목록 펼침 → 2개 선택 → 1개 해제 → 저장
    ctx_a = make_ctx({})
    if ctx_a.eval('__root.hidden') is not False or ctx_a.eval('__prompt.hidden') is not False or ctx_a.eval('__panel.hidden') is not True:
        problems.append("첫 방문 시 한 줄 안내만 표시되고 목록이 접혀 있지 않음")
    if ctx_a.eval('document.body.classList.contains("is-onboard-open")'):
        problems.append("비차단형 온보딩에서 body.is-onboard-open 스크롤 잠금이 남아 있음")
    ctx_a.eval('__expand._h.click();')
    if ctx_a.eval('__panel.hidden') is not False or ctx_a.eval('__prompt.hidden') is not True:
        problems.append("'설정하기' 클릭 시 게임 선택 영역이 펼쳐지지 않음")
    if ctx_a.eval('__done.disabled') is not True:
        problems.append("미선택 상태에서 완료 버튼이 비활성화되지 않음")
    ctx_a.eval('__cards[0]._h.click(); __cards[1]._h.click();')
    if ctx_a.eval('__done.disabled') is not False or ctx_a.eval('__done.textContent') != "2개 선택 완료" or ctx_a.eval('__hint.hidden') is not True:
        problems.append(f"2개 선택 상태 동기화 오류: text={ctx_a.eval('__done.textContent')!r} disabled={ctx_a.eval('__done.disabled')}")
    ctx_a.eval('__cards[1]._h.click(); __done._h.click();')
    saved_favs = json.loads(ctx_a.eval('window.localStorage.getItem("nexa:favs:v1") || "[]"'))
    saved_onboard = json.loads(ctx_a.eval('window.localStorage.getItem("nexa:onboarded:v1") || "null"'))
    dispatched = json.loads(ctx_a.eval('JSON.stringify(__dispatched)'))
    if len(saved_favs) != 1 or saved_favs[0]["slug"] != "silver-palace" or saved_favs[0]["name"] != "실버 팰리스":
        problems.append(f"선택 저장 결과 불일치: {saved_favs}")
    if not saved_onboard or saved_onboard.get("v") != 1:
        problems.append(f"nexa:onboarded:v1 저장 실패: {saved_onboard}")
    if ctx_a.eval('__root.hidden') is not True or ctx_a.eval('__panel.hidden') is not True:
        problems.append("저장 후 온보딩 영역이 접히지 않음")
    if {e["type"] for e in dispatched} != {"storage", "nexa:favs"}:
        problems.append(f"저장 후 동기화 이벤트 누락: {dispatched}")

    # 시나리오 B: 닫기/건너뛰기 → 재실행 버튼으로 다시 열기 → Escape 닫기
    ctx_b = make_ctx({})
    ctx_b.eval('__skip._h.click();')
    if ctx_b.eval('__root.hidden') is not True or ctx_b.eval('window.localStorage.getItem("nexa:favs:v1")') is not None:
        problems.append("건너뛰기 시 즐겨찾기 미생성·닫기 규칙 위반")
    if not ctx_b.eval('window.localStorage.getItem("nexa:onboarded:v1")'):
        problems.append("건너뛰기 후 nexa:onboarded:v1 미기록")
    ctx_b.eval('__opener._h.click({ preventDefault: function () {} });')
    if ctx_b.eval('__root.hidden') is not False or ctx_b.eval('__panel.hidden') is not False or ctx_b.eval('__opener.getAttribute("aria-expanded")') != "true":
        problems.append("재오픈 버튼([data-onboard-open]) 동작 실패")
    ctx_b.eval('__docHandlers.keydown({ key: "Escape" });')
    if ctx_b.eval('__root.hidden') is not True or ctx_b.eval('__opener.getAttribute("aria-expanded")') != "false":
        problems.append("Escape 키로 온보딩 닫기 실패")

    # 시나리오 C: 재방문(nexa:onboarded:v1 존재) 시 자동 노출 금지
    ctx_c = make_ctx({"nexa:onboarded:v1": '{"v":1}'})
    if ctx_c.eval('__root.hidden') is not True:
        problems.append("재방문 사용자에게 온보딩 영역이 다시 열림")

    # 시나리오 D: 기존 즐겨찾기 보유 시 자동 노출 금지 + onboarded 기록 + 재열기 시 기존 선택 유지
    ctx_d = make_ctx({"nexa:favs:v1": '[{"slug":"lol"}]'})
    if ctx_d.eval('__root.hidden') is not True or not ctx_d.eval('window.localStorage.getItem("nexa:onboarded:v1")'):
        problems.append("기존 즐겨찾기 보유 사용자 처리 오류")
    ctx_d.eval('__opener._h.click({ preventDefault: function () {} });')
    if ctx_d.eval('__cards[1].getAttribute("aria-pressed")') != "true":
        problems.append("재열기 시 기존 즐겨찾기(lol)가 선택 상태로 동기화되지 않음")

    # 시나리오 E: 손상된 storage JSON 에서도 크래시 없이 초기화
    ctx_e = make_ctx({"nexa:favs:v1": "{broken", "nexa:onboarded:v1": "{broken"})
    if ctx_e.eval('__root.hidden') is not False or ctx_e.eval('__prompt.hidden') is not False:
        problems.append("손상된 storage 에서 첫 방문 복구 실패")

    print(f"[js] onboarding.js — 한줄안내·확장선택·저장·재실행·예외복구 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_hub_tools() -> int:
    src = (JS / "hub-tools.js").read_text(encoding="utf-8")

    def make_ctx(initial_hash: str, initial_store: str | None) -> quickjs.Context:
        ctx = quickjs.Context()
        store_map = {"nexa:check:ananta": initial_store} if initial_store is not None else {}
        ctx.eval(rf'''
        var __winHandlers = {{}};
        var __replaced = [];
        var window = globalThis;
        window.location = {{ hash: {json.dumps(initial_hash)} }};
        window.history = {{
          replaceState: function (_s, _t, url) {{ __replaced.push(url); window.location.hash = url; }}
        }};
        window.addEventListener = function (t, fn) {{ __winHandlers[t] = fn; }};
        window.localStorage = {{
          _d: {json.dumps(store_map)},
          getItem: function (k) {{ return this._d[k] === undefined ? null : this._d[k]; }},
          setItem: function (k, v) {{ this._d[k] = String(v); }}
        }};
        function __mkTab(id) {{
          return {{
            _a: {{ "data-nx-tab": id }},
            _h: {{}},
            focused: false,
            getAttribute: function (k) {{ return this._a[k] === undefined ? null : this._a[k]; }},
            setAttribute: function (k, v) {{ this._a[k] = String(v); }},
            addEventListener: function (t, fn) {{ this._h[t] = fn; }},
            focus: function () {{ this.focused = true; }},
            click: function () {{ if (this._h.click) this._h.click(); }}
          }};
        }}
        function __mkPanel(id) {{
          return {{
            _a: {{ "data-nx-panel": id }},
            hidden: false,
            getAttribute: function (k) {{ return this._a[k] === undefined ? null : this._a[k]; }}
          }};
        }}
        function __mkCheck(id) {{
          var labelClasses = {{}};
          var label = {{
            classList: {{
              toggle: function (c, on) {{ if (on) labelClasses[c] = true; else delete labelClasses[c]; }},
              contains: function (c) {{ return !!labelClasses[c]; }}
            }}
          }};
          return {{
            _a: {{ "data-check-id": id }},
            _h: {{}},
            checked: false,
            _label: label,
            getAttribute: function (k) {{ return this._a[k] === undefined ? null : this._a[k]; }},
            closest: function (sel) {{ return sel === ".nx-check" ? label : null; }},
            addEventListener: function (t, fn) {{ this._h[t] = fn; }}
          }};
        }}
        var __tabs = [__mkTab("overview"), __mkTab("checklist"), __mkTab("guide")];
        var __panels = [__mkPanel("overview"), __mkPanel("checklist"), __mkPanel("guide")];
        var __checks = [__mkCheck("c1"), __mkCheck("c2"), __mkCheck("c3")];
        var __bar = {{ style: {{ width: "" }} }};
        var __count = {{ textContent: "" }};
        var __meter = {{
          querySelector: function (sel) {{
            if (sel === ".nx-meter-bar span") return __bar;
            if (sel === "b") return __count;
            return null;
          }}
        }};
        var __reset = {{ _h: {{}}, addEventListener: function (t, fn) {{ this._h[t] = fn; }} }};
        var __tabsRoot = {{ querySelectorAll: function (sel) {{ return sel === "[data-nx-tab]" ? __tabs : []; }} }};
        var __checkBox = {{
          getAttribute: function (k) {{ return k === "data-nx-check" ? "ananta" : null; }},
          querySelectorAll: function (sel) {{ return sel === "input[data-check-id]" ? __checks : []; }}
        }};
        var document = {{
          readyState: "complete",
          querySelectorAll: function (sel) {{
            if (sel === "[data-nx-tabs]") return [__tabsRoot];
            if (sel === "[data-nx-panel]") return __panels;
            if (sel === "[data-nx-check]") return [__checkBox];
            return [];
          }},
          querySelector: function (sel) {{
            var m = sel.match(/^\[data-nx-tab="([^"]+)"\]$/);
            if (m) {{
              for (var i = 0; i < __tabs.length; i += 1) {{
                if (__tabs[i].getAttribute("data-nx-tab") === m[1]) return __tabs[i];
              }}
              return null;
            }}
            if (sel === '[data-nx-meter="ananta"]') return __meter;
            if (sel === '[data-nx-reset="ananta"]') return __reset;
            return null;
          }},
          addEventListener: function () {{}}
        }};
        ''')
        ctx.eval(src)
        return ctx

    problems = []
    # 시나리오 A: 초기 해시(#checklist) + 저장된 체크 복원 → 변경·초기화·키보드/해시 탭 전환
    ctx = make_ctx("#checklist", '{"c1":true}')
    if ctx.eval('__panels[1].hidden') is not False or ctx.eval('__panels[0].hidden') is not True or ctx.eval('__tabs[1].getAttribute("aria-selected")') != "true":
        problems.append("초기 해시(#checklist) 탭 활성화 실패")
    if ctx.eval('__count.textContent') != "1/3" or ctx.eval('__bar.style.width') != "33%" or not ctx.eval('__checks[0]._label.classList.contains("is-done")'):
        problems.append(f"체크리스트 초기 복원 오류: count={ctx.eval('__count.textContent')} width={ctx.eval('__bar.style.width')}")

    ctx.eval('__checks[1].checked = true; __checks[1]._h.change();')
    stored = json.loads(ctx.eval('window.localStorage.getItem("nexa:check:ananta")'))
    if stored != {"c1": True, "c2": True} or ctx.eval('__count.textContent') != "2/3" or ctx.eval('__bar.style.width') != "67%":
        problems.append(f"체크 추가 저장/진행률 오류: stored={stored} count={ctx.eval('__count.textContent')}")

    ctx.eval('__checks[0].checked = false; __checks[0]._h.change();')
    if json.loads(ctx.eval('window.localStorage.getItem("nexa:check:ananta")')) != {"c2": True} or ctx.eval('__count.textContent') != "1/3":
        problems.append("체크 해제 반영 실패")

    ctx.eval('__reset._h.click();')
    if json.loads(ctx.eval('window.localStorage.getItem("nexa:check:ananta")')) != {} or ctx.eval('__count.textContent') != "0/3" or ctx.eval('__bar.style.width') != "0%":
        problems.append("체크리스트 초기화 실패")

    # 탭 클릭 · ArrowRight 순환 · hashchange
    ctx.eval('__tabs[2].click();')
    if ctx.eval('__panels[2].hidden') is not False or ctx.eval('__replaced[__replaced.length - 1]') != "#guide":
        problems.append("탭 클릭 전환 또는 history.replaceState 실패")
    ctx.eval('__tabs[2]._h.keydown({ key: "ArrowRight", preventDefault: function () {} });')
    if ctx.eval('__panels[0].hidden') is not False or ctx.eval('__tabs[0].focused') is not True:
        problems.append("ArrowRight 끝→처음 순환 전환 실패")
    ctx.eval('window.location.hash = "#checklist"; __winHandlers.hashchange();')
    if ctx.eval('__panels[1].hidden') is not False:
        problems.append("hashchange 이벤트 탭 전환 실패")

    # 시나리오 B: 잘못된 해시 + 손상된 storage JSON 복구
    ctx_b = make_ctx("#does-not-exist", "{broken-json")
    if ctx_b.eval('__panels[0].hidden') is not False or ctx_b.eval('__count.textContent') != "0/3":
        problems.append("알 수 없는 해시 또는 손상된 storage 복구 실패")

    print(f"[js] hub-tools.js — 세그먼트탭·키보드/해시·체크리스트 저장/초기화 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_app() -> int:
    src = (JS / "app.js").read_text(encoding="utf-8")

    def make_ctx(release_iso: str, now_iso: str) -> quickjs.Context:
        ctx = quickjs.Context()
        ctx.eval(f'''
        var __docHandlers = {{}};
        var __cleared = [];
        var __intervals = 0;
        var __nowMs = new Date({json.dumps(now_iso)}).getTime();
        Date.now = function () {{ return __nowMs; }};
        function setInterval(fn, ms) {{ __intervals += 1; return 42; }}
        function clearInterval(id) {{ __cleared.push(id); }}
        function Event(type) {{ this.type = type; }}
        var window = globalThis;
        window.Event = Event;
        window.__RELEASE__ = {{ iso: {json.dumps(release_iso)}, liveLabel: "정식 출시!" }};
        function __mkClassList() {{
          var map = {{}};
          return {{
            add: function (c) {{ map[c] = true; }},
            remove: function (c) {{ delete map[c]; }},
            toggle: function (c) {{ if (map[c]) {{ delete map[c]; return false; }} map[c] = true; return true; }},
            contains: function (c) {{ return !!map[c]; }}
          }};
        }}
        var __nav = {{ classList: __mkClassList() }};
        var __toggle = {{
          _a: {{}}, _h: {{}},
          setAttribute: function (k, v) {{ this._a[k] = String(v); }},
          getAttribute: function (k) {{ return this._a[k] === undefined ? null : this._a[k]; }},
          addEventListener: function (t, fn) {{ this._h[t] = fn; }}
        }};
        var __cells = {{
          days: {{ textContent: "" }},
          hours: {{ textContent: "" }},
          minutes: {{ textContent: "" }},
          seconds: {{ textContent: "" }}
        }};
        var __label = {{ textContent: "출시까지" }};
        var __box = {{
          classList: __mkClassList(),
          querySelector: function (sel) {{
            if (sel === ".countdown-label") return __label;
            var m = sel.match(/data-unit='([^']+)'/);
            return m ? __cells[m[1]] : null;
          }}
        }};
        var __inputFocused = false;
        var __inputEvents = [];
        var __searchInput = {{
          focus: function () {{ __inputFocused = true; }},
          dispatchEvent: function (ev) {{ __inputEvents.push(ev.type); }}
        }};
        var __overlay = {{
          hidden: true,
          querySelector: function (sel) {{ return sel === "[data-search-input]" ? __searchInput : null; }}
        }};
        var __trigger = {{ focused: false, focus: function () {{ this.focused = true; }} }};
        var __openBtn = {{ _h: {{}}, addEventListener: function (t, fn) {{ this._h[t] = fn; }} }};
        var __closeBtn = {{ _h: {{}}, addEventListener: function (t, fn) {{ this._h[t] = fn; }} }};
        var document = {{
          activeElement: __trigger,
          body: {{ classList: __mkClassList() }},
          getElementById: function (id) {{ return id === "site-nav" ? __nav : null; }},
          querySelector: function (sel) {{
            if (sel === "[data-nav-toggle]") return __toggle;
            if (sel === "[data-countdown]") return __box;
            if (sel === "[data-search-overlay]") return __overlay;
            return null;
          }},
          querySelectorAll: function (sel) {{
            if (sel === "[data-search-open]") return [__openBtn];
            if (sel === "[data-search-close]") return [__closeBtn];
            return [];
          }},
          addEventListener: function (t, fn) {{ __docHandlers[t] = fn; }}
        }};
        ''')
        ctx.eval(src)
        return ctx

    problems = []
    # 시나리오 A: 미래 출시일 카운트다운(1일 02시간 03분 04초) + 내비 토글 + 검색 오버레이 단축키
    ctx_f = make_ctx("2026-12-17T12:03:04Z", "2026-12-16T10:00:00Z")
    cells = json.loads(ctx_f.eval('JSON.stringify({d:__cells.days.textContent, h:__cells.hours.textContent, m:__cells.minutes.textContent, s:__cells.seconds.textContent})'))
    if cells != {"d": "1", "h": "02", "m": "03", "s": "04"} or ctx_f.eval('__box.classList.contains("is-live")'):
        problems.append(f"미래 출시 카운트다운 계산 오류: {cells}")

    ctx_f.eval('__toggle._h.click();')
    if not ctx_f.eval('__nav.classList.contains("is-open")') or ctx_f.eval('__toggle.getAttribute("aria-expanded")') != "true":
        problems.append("모바일 내비 열기 상태 불일치")
    ctx_f.eval('__toggle._h.click();')
    if ctx_f.eval('__nav.classList.contains("is-open")') or ctx_f.eval('__toggle.getAttribute("aria-expanded")') != "false":
        problems.append("모바일 내비 닫기 상태 불일치")

    # 입력창(INPUT) 안에서 '/' 는 검색 오버레이를 열지 않아야 함
    ctx_f.eval('__docHandlers.keydown({ key: "/", target: { tagName: "INPUT" }, preventDefault: function () {} });')
    if ctx_f.eval('__overlay.hidden') is not True:
        problems.append("INPUT 입력 중 '/' 키로 검색 오버레이가 열림")
    # 일반 요소에서 '/' 는 검색 오버레이 열기, Escape 는 닫고 포커스 복원
    ctx_f.eval('__docHandlers.keydown({ key: "/", target: { tagName: "DIV" }, preventDefault: function () {} });')
    if ctx_f.eval('__overlay.hidden') is not False or not ctx_f.eval('document.body.classList.contains("is-search-open")') or not ctx_f.eval('__inputFocused'):
        problems.append("'/' 단축키로 검색 오버레이 열기 실패")
    ctx_f.eval('__docHandlers.keydown({ key: "Escape", target: { tagName: "DIV" } });')
    if ctx_f.eval('__overlay.hidden') is not True or ctx_f.eval('document.body.classList.contains("is-search-open")') or not ctx_f.eval('__trigger.focused'):
        problems.append("Escape 닫기 또는 포커스 복원 실패")

    # 시나리오 B: 지난 출시일 → is-live 전환 + 00 표기 + liveLabel 반영
    ctx_p = make_ctx("2026-12-15T00:00:00Z", "2026-12-16T10:00:00Z")
    past_cells = json.loads(ctx_p.eval('JSON.stringify({d:__cells.days.textContent, h:__cells.hours.textContent, m:__cells.minutes.textContent, s:__cells.seconds.textContent})'))
    if not ctx_p.eval('__box.classList.contains("is-live")') or past_cells != {"d": "00", "h": "00", "m": "00", "s": "00"} or ctx_p.eval('__label.textContent') != "정식 출시!":
        problems.append(f"출시 후 is-live 전환 오류: cells={past_cells} label={ctx_p.eval('__label.textContent')!r}")

    print(f"[js] app.js — 내비토글·카운트다운·검색오버레이 단축키 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_ux_regressions() -> int:
    problems = []

    # 1) hub.js 다국어 즐겨찾기 표시 + 기존 localStorage 호환성(유실 금지)
    hub_src = (JS / "hub.js").read_text(encoding="utf-8")
    for lang_label, expected_lol, expected_ananta, expected_url in (
        ("en", "League of Legends", "ANANTA", "/en/ananta/"),
        ("zh-Hant", "英雄聯盟", "無限大", "/zh-hant/ananta/"),
    ):
        ctx = quickjs.Context()
        ctx.eval(rf'''
        var window = globalThis;
        var __initialFavs = [
          {{ slug: "lol", name: "리그 오브 레전드", url: "/lol/", color: "#c8aa6e", img: "/assets/img/games/lol.webp" }},
          {{ slug: "ananta", name: "무한대(ANANTA)", url: "/ko/ananta/", color: "#ff2e63", img: "/assets/img/games/ananta.webp" }},
          {{ slug: "legacy-game", name: "기존 저장 게임", url: "/legacy/", color: "#888", img: "" }}
        ];
        window.localStorage = {{
          _d: {{ "nexa:favs:v1": JSON.stringify(__initialFavs) }},
          getItem: function (k) {{ return this._d[k] === undefined ? null : this._d[k]; }},
          setItem: function (k, v) {{ this._d[k] = String(v); }}
        }};
        function __mkEl(tag) {{
          return {{
            tagName: tag.toUpperCase(),
            className: "", textContent: "", href: "", hidden: false,
            style: {{}}, children: [], _a: {{}},
            classList: {{ add: function () {{}}, remove: function () {{}}, toggle: function () {{}} }},
            appendChild: function (c) {{ this.children.push(c); return c; }},
            setAttribute: function (k, v) {{ this._a[k] = String(v); }},
            getAttribute: function (k) {{ return this._a[k] === undefined ? null : this._a[k]; }}
          }};
        }}
        var __favList = __mkEl("ul");
        var __favBtns = [
          (function () {{
            var b = __mkEl("button");
            b.setAttribute("data-fav-toggle", "lol");
            b.setAttribute("data-fav-name", {json.dumps(expected_lol)});
            b.setAttribute("data-fav-url", "/lol/");
            b.setAttribute("data-fav-color", "#c8aa6e");
            return b;
          }})(),
          (function () {{
            var b = __mkEl("button");
            b.setAttribute("data-fav-toggle", "ananta");
            b.setAttribute("data-fav-name", {json.dumps(expected_ananta)});
            b.setAttribute("data-fav-url", {json.dumps(expected_url)});
            b.setAttribute("data-fav-color", "#ff2e63");
            return b;
          }})()
        ];
        var document = {{
          body: __mkEl("body"),
          createElement: __mkEl,
          addEventListener: function () {{}},
          querySelector: function (sel) {{
            if (sel === "[data-fav-list]") return __favList;
            return null;
          }},
          querySelectorAll: function (sel) {{
            if (sel === "[data-fav-toggle]") return __favBtns;
            return [];
          }}
        }};
        ''')
        ctx.eval(hub_src)
        rendered = json.loads(ctx.eval('''JSON.stringify(__favList.children.map(function (li) {
          var a = li.children[0];
          return { name: a.children[1].textContent, href: a.href };
        }))'''))
        stored_after = json.loads(ctx.eval('window.localStorage.getItem("nexa:favs:v1")'))
        if len(rendered) != 3:
            problems.append(f"hub.js({lang_label}): 즐겨찾기 렌더 수 {len(rendered)} (기대 3)")
        else:
            if rendered[0]["name"] != expected_lol:
                problems.append(f"hub.js({lang_label}): lol 표시명 {rendered[0]['name']!r} (기대 {expected_lol!r})")
            if rendered[1]["name"] != expected_ananta or rendered[1]["href"] != expected_url:
                problems.append(f"hub.js({lang_label}): ananta 표시/링크 불일치 {rendered[1]}")
            if rendered[2]["name"] != "기존 저장 게임":
                problems.append(f"hub.js({lang_label}): 기존 저장 항목 유실/변형 {rendered[2]}")
        if len(stored_after) != 3:
            problems.append(f"hub.js({lang_label}): localStorage 즐겨찾기 항목 유실 ({len(stored_after)})")

    # 2) 모바일 요약 칩 라벨 숨김 금지 & Today on NEXA 말줄임 금지 CSS 회귀 검증
    chrome_css = (ROOT / "site" / "static" / "css" / "nexa-chrome.css").read_text(encoding="utf-8")
    if "font-size: 0" in chrome_css and ".nx-strip-art" in chrome_css:
        m = re.search(r"@media\s*\(max-width:\s*520px\)\s*\{[^}]*\.nx-strip-art[^{]*\{[^}]*font-size:\s*0", chrome_css, re.S)
        if m:
            problems.append("nexa-chrome.css: 520px 이하에서 .nx-strip-art li font-size:0 회귀 감지")
    if "scroll-margin-top:" not in chrome_css:
        problems.append("nexa-chrome.css: .nx-tab scroll-margin-top 누락")

    style_css = (ROOT / "site" / "static" / "css" / "style.css").read_text(encoding="utf-8")
    m_today = re.search(r"\.today-label\s*\{([^}]+)\}", style_css)
    if not m_today:
        problems.append("style.css: .today-label 규칙 없음")
    else:
        body = m_today.group(1)
        if "nowrap" in body or "text-overflow: ellipsis" in body:
            problems.append("style.css: .today-label 에 nowrap/ellipsis 잘림 회귀 감지")

    # 3) /my/·/codes/·/calendar/ 초기 진입 해시 강제 스크롤 방지 + 뒤로가기 스크롤 복원 보존 검증
    for hub_slug, default_tab in (("my", "overview"), ("codes", "active"), ("calendar", "list")):
        hub_html = (ROOT / "site" / "extra" / hub_slug / "index.html").read_text(encoding="utf-8")
        if f'window.setTab("{default_tab}", true)' not in hub_html:
            problems.append(f"{hub_slug}/index.html: 기본 진입 skipHash(setTab('{default_tab}', true)) 누락")
        if 'scrollRestoration = "manual"' in hub_html or "scrollRestoration = 'manual'" in hub_html:
            problems.append(f"{hub_slug}/index.html: history.scrollRestoration='manual' 로 뒤로가기 스크롤 복원이 방해됨")

    # 4) /lol/ 외부 CDN 이미지 실패 대체 UI 로직 검증
    lol_html = (ROOT / "site" / "extra" / "lol" / "index.html").read_text(encoding="utf-8")
    m_fb = re.search(r"(function applyImgFallback\(img\)\s*\{.*?\n    \})", lol_html, re.S)
    if not m_fb or ".lol-img-fb" not in lol_html:
        problems.append("lol/index.html: 외부 이미지 대체 UI(.lol-img-fb / applyImgFallback) 누락")
    else:
        ctx_lol = quickjs.Context()
        ctx_lol.eval(r'''
        var __created = [];
        var document = {
          createElement: function (tag) {
            var el = {
              tagName: tag.toUpperCase(), className: "", style: {}, textContent: "", _a: {},
              setAttribute: function (k, v) { this._a[k] = String(v); },
              getAttribute: function (k) { return this._a[k] === undefined ? null : this._a[k]; }
            };
            __created.push(el);
            return el;
          }
        };
        function __mkImg(src, fb, w) {
          var parent = {
            children: [],
            insertBefore: function (node) { this.children.push(node); }
          };
          return {
            tagName: "IMG", className: "pf", hidden: false, dataset: {},
            parentNode: parent, nextSibling: null,
            _a: { src: src, "data-fb": fb, width: String(w), height: String(w) },
            getAttribute: function (k) { return this._a[k] === undefined ? null : this._a[k]; }
          };
        }
        ''')
        ctx_lol.eval(m_fb.group(1))
        ctx_lol.eval(r'''
        var __ext = __mkImg("https://ddragon.leagueoflegends.com/cdn/16.24.1/img/champion/Jinx.png", "징크스", 48);
        var __loc = __mkImg("/assets/img/favicon.svg", "로컬", 28);
        applyImgFallback(__ext);
        applyImgFallback(__ext); // 중복 실행 시 1개만 생성되어야 함
        applyImgFallback(__loc); // 로컬 이미지는 대체 대상 아님
        ''')
        if ctx_lol.eval('__ext.hidden') is not True or ctx_lol.eval('__ext.parentNode.children.length') != 1:
            problems.append("lol/index.html: 외부 이미지 실패 시 대체 배지 생성 또는 중복 방지 실패")
        elif ctx_lol.eval('__ext.parentNode.children[0].textContent') != "징크" or "lol-img-fb" not in ctx_lol.eval('__ext.parentNode.children[0].className'):
            problems.append("lol/index.html: 대체 배지 텍스트/클래스 불일치")
        if ctx_lol.eval('__loc.hidden') is not False or ctx_lol.eval('__loc.parentNode.children.length') != 0:
            problems.append("lol/index.html: 로컬 이미지가 잘못 대체 처리됨")

    # 5) 045-B 공통 UX: 터치 영역·선택 상태 대비·라이트 토큰·데이터 신선도
    def _lum(hex_color):
        vals = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        vals = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in vals]
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]
    def _contrast(a, b):
        la, lb = _lum(a), _lum(b)
        return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)
    for token, bg in (("#5b6b80", "#f1f4f9"), ("#047857", "#ffffff"), ("#0369a1", "#ffffff"), ("#b45309", "#ffffff")):
        if _contrast(token, bg) < 4.5:
            problems.append(f"045-B 라이트 토큰 {token} on {bg} 대비 {_contrast(token, bg):.2f} < 4.5")
    if 'color: #fff' in (re.search(r'\.chip\[aria-pressed="true"\] \{([^}]+)\}', style_css).group(1)):
        problems.append("045-B .chip 선택 상태 흰 글자 고정 회귀")
    if 'color: #fff' in (re.search(r'\.tab\[aria-current="page"\] \{([^}]+)\}', style_css).group(1)):
        problems.append("045-B .tab 선택 상태 흰 글자 고정 회귀")
    for needle in ("@media (pointer: coarse)", ".nx-icon-btn, .nx-nav-toggle { width: 44px",
                   ":where(a, button, input, select, textarea, [tabindex]):focus-visible",
                   ".nx-state-empty, .nx-state-error, .nx-state-loading"):
        if needle not in chrome_css:
            problems.append(f"045-B nexa-chrome.css 누락: {needle}")
    search_src = (JS / "search.js").read_text(encoding="utf-8")
    if "aria-activedescendant" not in search_src or '"-opt-"' not in search_src:
        problems.append("045-B search.js 옵션 id/aria-activedescendant 누락")
    genre_src = (JS / "genre.js").read_text(encoding="utf-8")
    if "data-genre-live" not in genre_src or "scrollIntoView" not in genre_src:
        problems.append("045-B genre.js live 안내/scrollIntoView 누락")
    maple_html = (ROOT / "site" / "extra" / "maplestory" / "index.html").read_text(encoding="utf-8")
    if "현재 1.2.422" not in maple_html or "패치 미리보기" in maple_html:
        problems.append("045-C 메이플 1.2.422 적용 표기 누락/미리보기 잔존")
    genshin_html = (ROOT / "site" / "extra" / "genshin" / "index.html").read_text(encoding="utf-8")
    ok_block = genshin_html.split("var CODES_OK = [")[1].split("];")[0]
    dead_block = genshin_html.split("var CODES_DEAD = [")[1].split("];")[0]
    if "POYMANSXF877" in ok_block or "POYMANSXF877" not in dead_block:
        problems.append("045-C 원신 만료 코드 POYMANSXF877 강등 실패")
    apps = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))
    for slug, expected in (("tft", "2026-12-20"), ("arc-raiders", "2026-12-20"),
                           ("silver-palace", "2026-12-16"), ("wuwa", "2026-12-20"),
                           ("starrail", "2026-12-20"), ("genshin", "2026-12-20"),
                           ("maplestory", "2026-12-21")):
        if apps["apps"][slug].get("updated") != expected:
            problems.append(f"045-C apps.json {slug} updated 불일치")

    # 6) 046-B 허브 인라인 잔존: 글자 하한·--text-3 대비·공통 터치 하한
    for needle in ("046-B 허브 인라인 CSS 잔존 정리", "min-height: 44px !important",
                   "overflow-x: clip", 'label:has(> input[type="checkbox"])'):
        if needle not in chrome_css:
            problems.append(f"046-B nexa-chrome.css 누락: {needle}")
    for hub_dir in sorted((ROOT / "site" / "extra").iterdir()):
        hub_html = (hub_dir / "index.html").read_text(encoding="utf-8")
        for size in re.findall(r"font-size\s*:\s*([0-9.]+)px", hub_html):
            value = float(size)
            if value < 10.5 or 10.5 < value <= 11:
                problems.append(f"046-B {hub_dir.name} 글자 하한 위반: {size}px")
                break
        for theme_pat in (r":root\s*\{([^}]*)\}", r'html\[data-theme="light"\]\s*\{([^}]*)\}'):
            m_block = re.search(theme_pat, hub_html)
            if not m_block:
                continue
            tokens = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", m_block.group(1)))
            panel = (tokens.get("--panel") or tokens.get("--surface") or "").strip()
            text3 = tokens.get("--text-3", "").strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", panel) and re.fullmatch(r"#[0-9a-fA-F]{6}", text3):
                if _contrast(text3, panel) < 4.5:
                    problems.append(
                        f"046-B {hub_dir.name} --text-3 {text3} on {panel} 대비 {_contrast(text3, panel):.2f} < 4.5")

    # 7) 047-B 홈 가독성: 섹션 위계·카드 밀도·오늘 할 것 동선
    for needle in ("047-B 홈 가독성", ".hub-flow > .section + .section",
                   ".today-my-link", ".pop-features", "flex-wrap: nowrap",
                   "#today,", "scroll-margin-top: calc(var(--nx-header-h, 64px) + 16px)"):
        if needle not in style_css:
            problems.append(f"047-B style.css 누락: {needle}")
    build_src = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    # 074-E: 홈 4섹션 압축으로 '오늘의 NEXA·추천 도구' 섹션이 빠져, 홈 쪽 지표를 새 구조로 바꿉니다.
    for needle in ("HUB_POPULAR_TOOLS", "HUB_CATEGORY_TABS", "hub.home.tools_title",
                   "hub.home.guides_title", "hub.card.release_info"):
        if needle not in build_src:
            problems.append(f"047-B build.py 누락: {needle}")
    today_src = (JS / "today.js").read_text(encoding="utf-8")
    if "[data-today-expiring]" not in today_src or "#today-favs" not in today_src:
        problems.append("047-B today.js 임박 pill 범위 해시 동기화 누락")
    i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]
    for key in ("hub.today.my_link", "hub.quick.sub"):
        entry = i18n.get(key) or {}
        if not all(entry.get(lang) for lang in ("ko", "en", "zh-Hant")):
            problems.append(f"047-B i18n {key} 3언어 누락")

    # 8) 060-B 홈/허브 밝은 심플: 라이트 잔존 어두운 요소·글 벽·카드 단순화
    for needle in ("060-B 홈 밝은 심플 후속",
                   'html[data-theme="light"] .site-footer { background: var(--surface); }',
                   'html[data-theme="light"] .notice {',
                   "body[data-page=\"hub\"] .hub-hero-main .quick-search-hint { display: none; }",
                   "-webkit-line-clamp: 1;", "-webkit-line-clamp: 2;",
                   ".pop-features .pop-feat-chip:nth-child(n + 4) { display: none; }",
                   "body[data-page=\"hub\"] .genre-head small { display: none; }"):
        if needle not in style_css:
            problems.append(f"060-B style.css 누락: {needle}")
    for needle in ("060-B 주요 허브 밝은 심플 후속",
                   'html[data-theme="light"] .nx-top {',
                   ".prerender-summary-text {",
                   ".nx-lede {",
                   ".foot, .gi-foot, .sr-foot, .wu-foot, .sitefoot {"):
        if needle not in chrome_css:
            problems.append(f"060-B nexa-chrome.css 누락: {needle}")
    # 라이트 notice 글자는 밝은 배경에서 읽혀야 합니다(다크용 연노랑 잔존 금지).
    if _contrast("#713f12", "#ffffff") < 4.5 or _contrast("#0c4a6e", "#ffffff") < 4.5:
        problems.append("060-B 라이트 notice 글자 대비 < 4.5")

    # 9) 061-B 실기기 후속: 글자 하한 11.5px·모달 뒤로가기·IME·라이트 본문 대비
    for css_path in sorted((ROOT / "site").rglob("*.css")) + sorted((ROOT / "site" / "extra").rglob("index.html")):
        css_text = css_path.read_text(encoding="utf-8")
        for size, unit in re.findall(r"font-size\s*:\s*([0-9.]+)(px|rem)", css_text):
            px = float(size) * (16 if unit == "rem" else 1)
            if px < 11.5:
                problems.append(f"061-B {css_path.relative_to(ROOT)} 글자 하한 위반: {size}{unit}")
                break
    for slug in ("genshin", "starrail", "wuwa", "maplestory", "codes"):
        hub_html = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
        if "modal-history:start" not in hub_html or "noteModalOpen()" not in hub_html:
            problems.append(f"061-B {slug} 모달 뒤로가기(modal-history) 누락")
    app_src = (JS / "app.js").read_text(encoding="utf-8")
    if 'nexaModal: "search"' not in app_src or "isComposing" not in app_src:
        problems.append("061-B app.js 검색 오버레이 뒤로가기/IME 가드 누락")
    if "isComposing" not in search_src or "229" not in search_src:
        problems.append("061-B search.js IME 조합 중 Enter 가드 누락")
    for needle in ("061-B 홈/가이드 밝은 심플 후속",
                   'html[data-theme="light"] .prose p,',
                   'html[data-theme="light"] .note-block { color: var(--text); }',
                   "overflow-x: clip"):
        if needle not in style_css:
            problems.append(f"061-B style.css 누락: {needle}")
    for needle in ("061-B 허브 실기기 후속", ".gi-modal-x, .sr-modal-x, .wu-modal-x, .m-close",
                   "select { font-size: 16px !important; }"):
        if needle not in chrome_css:
            problems.append(f"061-B nexa-chrome.css 누락: {needle}")
    if _contrast("#55606e", "#ffffff") < 4.5:
        problems.append("061-B 라이트 prose 글자(--muted) 대비 < 4.5")

    print(f"[js] UX 회귀(다국어즐겨찾기·모바일칩·Today줄바꿈·MY스크롤·LoL대체UI) — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_hub_scroll_restoration() -> int:
    """B-15 회귀 검증(#18): 6개 독립 허브의 setTab 실제 동작(초기 skipHash/탭전환 해시갱신) 및 scrollRestoration 보존."""
    problems: list[str] = []
    hub_specs = [
        ("lol", ["mayhem", "augments", "solo", "lck", "guide"], "mayhem", "augments", "lol"),
        ("pokemon", ["rank", "type", "stat", "team", "guide"], "rank", "type", "std"),
        ("maplestory", ["jobs", "boss", "starforce"], "jobs", "boss", "std"),
        ("arc-raiders", ["weapons", "planner", "maps", "guide"], "weapons", "planner", "std"),  # 050 가이드 탭
        ("tft", ["decks", "items", "aug", "guide"], "decks", "items", "std"),
        ("sts2", ["cards", "builds", "patch"], "cards", "builds", "std"),
    ]
    for slug, tabs, default_tab, second_tab, mode in hub_specs:
        html = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
        if re.search(r"scrollRestoration\s*=\s*['\"]manual['\"]", html):
            problems.append(f"{slug}: history.scrollRestoration='manual' 남아 있음")
        if re.search(r"function\s+resetTop|var\s+resetTop|const\s+resetTop", html):
            problems.append(f"{slug}: 초기/로드 시 window.scrollTo(0, 0) 강제 초기화(resetTop) 남아 있음")
        if "addEventListener('hashchange'" not in html and 'addEventListener("hashchange"' not in html:
            problems.append(f"{slug}: hashchange 리스너 누락")

        # 각 허브의 실제 setTab 함수를 중괄호 균형 기준으로 추출해 QuickJS에서 동작 검증
        m_start = re.search(r"function\s+setTab\s*\([^)]*\)\s*\{", html)
        if not m_start:
            problems.append(f"{slug}: setTab 함수 추출 실패")
            continue
        depth = 0
        end_pos = -1
        for pos in range(m_start.end() - 1, len(html)):
            ch = html[pos]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end_pos = pos + 1
                    break
        if end_pos < 0:
            problems.append(f"{slug}: setTab 함수 닫힘 괄호 추출 실패")
            continue
        fn_src = html[m_start.start():end_pos]
        ctx = quickjs.Context()
        tabs_js = json.dumps(tabs)
        ctx.eval(f'''
        var TABS = {tabs_js};
        var state = {{ tab: "", modal: null }};
        var __els = {{}};
        TABS.forEach(function (t) {{
          __els["view-" + t] = {{ hidden: true }};
          __els["tab-" + t] = {{
            tabIndex: -1, _attrs: {{}},
            setAttribute: function (k, v) {{ this._attrs[k] = String(v); }},
            focus: function () {{ this._focused = true; }}
          }};
        }});
        var document = {{ getElementById: function (id) {{ return __els[id] || null; }} }};
        function $(id) {{ return __els[id] || null; }}
        function byId(id) {{ return __els[id] || null; }}
        var __replaceCalls = [];
        var history = {{ replaceState: function (_s, _t, u) {{ __replaceCalls.push(u); }} }};
        function tabHash(n) {{ return "#tab-" + n; }}
        function currentHash(n) {{ return "#tab-" + n; }}
        function setHash(h) {{ history.replaceState(null, "", h); }}
        function closeModal() {{ state.modal = null; }}
        function renderPlanSum() {{}}
        function ensureHubImages() {{}} // 047-C: ARC 허브 이미지 지연 로드 스텁
        function applyHero() {{}} // 074-A: LoL 탭별 헤더 교체 스텁(헤더 DOM은 이 검증 범위 밖)
        function loadRoster() {{}} // 074-B: LoL 전체 챔피언 로드 스텁
        ''')
        ctx.eval(fn_src)
        if mode == "lol":
            # 초기 진입(keepHash=true) 시 replaceState 호출 없이 기본 탭만 활성화
            ctx.eval(f"setTab({json.dumps(default_tab)}, false, true);")
            if ctx.eval("__replaceCalls.length") != 0:
                problems.append(f"{slug}: 초기 진입 setTab({default_tab}, false, true)가 해시를 강제 변경함")
            if ctx.eval(f"__els['view-{default_tab}'].hidden") is not False or ctx.eval(f"__els['tab-{default_tab}']._attrs['aria-selected']") != "true":
                problems.append(f"{slug}: 초기 진입 기본 탭({default_tab}) 활성화 실패")
            # 사용자 탭 전환 시 패널 전환 + 해시 갱신
            ctx.eval(f"setTab({json.dumps(second_tab)});")
        else:
            # 초기 진입(skipHash=true) 시 replaceState 호출 없이 기본 탭만 활성화
            ctx.eval(f"setTab({json.dumps(default_tab)}, true);")
            if ctx.eval("__replaceCalls.length") != 0:
                problems.append(f"{slug}: 초기 진입 setTab({default_tab}, true)가 해시를 강제 변경함")
            if ctx.eval(f"__els['view-{default_tab}'].hidden") is not False or ctx.eval(f"__els['tab-{default_tab}']._attrs['aria-selected']") != "true":
                problems.append(f"{slug}: 초기 진입 기본 탭({default_tab}) 활성화 실패")
            # 사용자 탭 전환 시 패널 전환 + 해시 갱신
            ctx.eval(f"setTab({json.dumps(second_tab)});")

        if ctx.eval("__replaceCalls.length") != 1 or ctx.eval("__replaceCalls[0]") != f"#tab-{second_tab}":
            problems.append(f"{slug}: 탭 전환 시 해시 갱신 실패 ({ctx.eval('JSON.stringify(__replaceCalls)')})")
        if ctx.eval(f"__els['view-{second_tab}'].hidden") is not False or ctx.eval(f"__els['view-{default_tab}'].hidden") is not True:
            problems.append(f"{slug}: 탭 전환 시 패널 표시 전환 실패")
        if ctx.eval(f"__els['tab-{second_tab}']._attrs['aria-selected']") != "true":
            problems.append(f"{slug}: 탭 전환 시 aria-selected 갱신 실패")

    print(f"[js] 독립 허브 6종 스크롤·탭 회귀(B-15) — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_home_v2_regressions() -> int:
    """업무 010(홈 경험 v2) 회귀 검증: 테마 전환·Today 만료/진행/미확인·비차단 온보딩·KR 언어 배지."""
    problems: list[str] = []

    # 1) app.js 다크/라이트 테마 토글 및 localStorage(nexa:theme:v1) 복원
    app_src = (JS / "app.js").read_text(encoding="utf-8")
    ctx_theme = quickjs.Context()
    ctx_theme.eval(r'''
    var window = globalThis;
    var __store = {};
    window.localStorage = {
      getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
      setItem: function (k, v) { __store[k] = String(v); },
      removeItem: function (k) { delete __store[k]; }
    };
    var __rootAttrs = {};
    var __btnListeners = {};
    var __themeBtn = {
      _attrs: {},
      setAttribute: function (k, v) { this._attrs[k] = String(v); },
      getAttribute: function (k) { return this._attrs[k] || null; },
      addEventListener: function (ev, fn) { (__btnListeners[ev] = __btnListeners[ev] || []).push(fn); }
    };
    var document = {
      documentElement: {
        setAttribute: function (k, v) { __rootAttrs[k] = String(v); },
        getAttribute: function (k) { return __rootAttrs[k] || null; },
        removeAttribute: function (k) { delete __rootAttrs[k]; }
      },
      getElementById: function () { return null; },
      querySelector: function (sel) { return sel === "[data-theme-toggle]" ? __themeBtn : null; },
      querySelectorAll: function (sel) { return sel === "[data-theme-toggle]" ? [__themeBtn] : []; },
      addEventListener: function () {}
    };
    window.addEventListener = function () {};
    ''')
    ctx_theme.eval(app_src)
    # 055-A: 저장값이 없으면 라이트가 기본
    if ctx_theme.eval('__rootAttrs["data-theme"]') != "light":
        problems.append("저장값 없을 때 기본 테마가 light 가 아님")
    if ctx_theme.eval('__themeBtn._attrs["aria-pressed"]') != "true":
        problems.append("라이트 기본 모드에서 aria-pressed='true' 미반영")
    ctx_theme.eval('(__btnListeners.click || []).forEach(function (fn) { fn(); });')
    if ctx_theme.eval('__rootAttrs["data-theme"]') is not None or ctx_theme.eval('__store["nexa:theme:v1"]') != "dark":
        problems.append("테마 토글 1회 클릭 후 dark 모드 및 nexa:theme:v1 저장 실패")
    ctx_theme.eval('(__btnListeners.click || []).forEach(function (fn) { fn(); });')
    if ctx_theme.eval('__rootAttrs["data-theme"]') != "light" or ctx_theme.eval('__store["nexa:theme:v1"]') != "light":
        problems.append("테마 토글 재클릭 후 light 복귀 실패")

    # 2) today.js 만료 임박(7일 이내)·진행 중 이벤트 배지 및 0건 vs 미확인(missing) 상태 구분
    today_src = (JS / "today.js").read_text(encoding="utf-8")
    ctx_today = quickjs.Context()
    ctx_today.eval(r'''
    var window = globalThis;
    window.localStorage = { getItem: function () { return null; }, setItem: function () {} };
    window.addEventListener = function () {};
    function mkEl(tag, attrs) {
      return {
        tagName: tag, hidden: false, textContent: "", className: "",
        _attrs: attrs || {},
        setAttribute: function (k, v) { this._attrs[k] = String(v); },
        getAttribute: function (k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
        closest: function (sel) { return this._tile && sel === "[data-today-tile]" ? this._tile : null; }
      };
    }
    var __tiles = { codes: mkEl("a"), events: mkEl("a"), tasks: mkEl("a"), news: mkEl("a") };
    var __vals = { codes: mkEl("span"), events: mkEl("span"), tasks: mkEl("span"), news: mkEl("span") };
    for (var __k in __vals) __vals[__k]._tile = __tiles[__k];
    var __expEl = mkEl("a");
    var __ongEl = mkEl("a");
    var __scopeEl = mkEl("span");
    var __card = mkEl("section", {
      "data-label-all": "전체 게임",
      "data-label-mine": "내 게임 {n}개",
      "data-label-expiring": "7일 내 만료 임박 {n}건",
      "data-label-ongoing": "진행 중 이벤트 {n}건",
      "data-label-missing": "데이터 미확인"
    });
    var __data = {
      date: "2026-12-17",
      codes: [
        ["silver", "silver-palace", "SP1", "2026-12-19", "official"],
        ["lol", "lol", "L1", "2027-01-30", "official"],
        ["lol", "lol", "L2", "2026-12-19", ""]
      ],
      events: [
        ["genshin", "2026-12-15", "2026-12-25", "event"],
        ["wuwa", "2026-12-17", "2026-12-17", "patch"]
      ],
      tasks: null,
      news: []
    };
    var __dataEl = { textContent: JSON.stringify(__data) };
    var document = {
      querySelector: function (sel) {
        if (sel === "[data-today-data]") return __dataEl;
        if (sel === "[data-today-card]") return __card;
        if (sel === "[data-today-scope]") return __scopeEl;
        if (sel === "[data-today-expiring]") return __expEl;
        if (sel === "[data-today-ongoing]") return __ongEl;
        for (var k in __vals) {
          if (sel === '[data-today-value="' + k + '"]') return __vals[k];
        }
        return null;
      }
    };
    ''')
    ctx_today.eval(today_src)
    ctx_today.eval('window.__NEXATODAY__.apply(new Date("2026-12-17T12:00:00+09:00"))')
    if ctx_today.eval('__expEl.hidden') is not False or "1" not in ctx_today.eval('__expEl.textContent'):
        problems.append(f"만료 임박(7일 내) 배지 계산 오류: hidden={ctx_today.eval('__expEl.hidden')}, text={ctx_today.eval('__expEl.textContent')!r}")
    if ctx_today.eval('__ongEl.hidden') is not False or "1" not in ctx_today.eval('__ongEl.textContent'):
        problems.append(f"진행 중 이벤트 배지 계산 오류: hidden={ctx_today.eval('__ongEl.hidden')}, text={ctx_today.eval('__ongEl.textContent')!r}")
    if ctx_today.eval('__tiles.tasks._attrs["data-today-state"]') != "missing" or ctx_today.eval('__vals.tasks.textContent') != "—":
        problems.append("null 데이터(미확인) 상태 구분 실패")
    if ctx_today.eval('__tiles.news._attrs["data-today-state"]') != "zero" or ctx_today.eval('__vals.news.textContent') != "0":
        problems.append("0건(빈 배열) 상태 구분 실패")

    # 3) 빌드된 다국어 홈 HTML 정합성: 비차단 온보딩 · 한국어 전용 도구 KR 배지 · V3 SVG 아이콘 · 언어 메뉴 · 미확인 코드 제외
    ko_html = (ROOT / "dist" / "ko" / "index.html").read_text(encoding="utf-8")
    en_html = (ROOT / "dist" / "en" / "index.html").read_text(encoding="utf-8")
    zh_html = (ROOT / "dist" / "zh-hant" / "index.html").read_text(encoding="utf-8")
    if 'class="nx-lang-badge"' in ko_html:
        problems.append("/ko/ 홈에 불필요한 .nx-lang-badge 가 노출됨")
    for code, html in (("ko", ko_html), ("en", en_html), ("zh-hant", zh_html)):
        if 'data-nx-lang-btn' not in html or 'data-nx-lang-menu' not in html:
            problems.append(f"/{code}/ 홈 언어 선택 드롭다운 마크업 누락")
        # 074-E: 홈은 Header + 3섹션 — 슬림 헤더 · 다크 고정 · 카테고리 탭이 새 기준입니다.
        if 'class="nx-top nh-top"' not in html or 'data-theme-fixed="dark"' not in html:
            problems.append(f"/{code}/ 홈 56px 다크 슬림 헤더/고정 테마 누락")
        if 'data-genre-filter="upcoming"' not in html:
            problems.append(f"/{code}/ 홈 카테고리 필터 탭 누락")
        for emoji in ("⭐", "🎁", "📅", "✅", "🔥"):
            if emoji in html:
                problems.append(f"/{code}/ 홈에 미교체 시스템 이모지({emoji}) 잔존")
        if code != "ko":
            if html.count('class="nx-lang-badge"') < 10:
                problems.append(f"/{code}/ 홈 한국어 전용 도구 KR 배지 개수 부족")

    # 4) 미확인(reported/verify) 리딤 코드가 오늘의 NEXA 공식 확인 코드 집계에 포함되지 않는지 확인
    m_today = re.search(r'<script type="application/json" data-today-data>(.*?)</script>', ko_html, re.S)
    if m_today:
        td = json.loads(m_today.group(1).replace("<\\/", "</"))
        code_set = {row[2] for row in (td.get("codes") or [])}
        for unverified_code in ("JPOOH", "SP1214", "2026HYFXOXO", "5S6ZHRWTDNJB"):
            if unverified_code in code_set:
                problems.append(f"미확인/확인중 코드({unverified_code})가 오늘의 NEXA 공식 확인 코드에 포함됨")

    print(f"[js] 홈 V3 회귀(테마·Today확정집계·비차단온보딩·SVG·언어메뉴·KR배지) — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_home_v3_final_regressions() -> int:
    """업무 010-C V3 최종 UX 회귀 검증:
    1) 재방문자 #popular 중복 숨김 + 전체 등록 시 빈 섹션 자동 숨김 + 삭제 시 즉시 복원
    2) 내 게임 제거(×) 및 전체 비우기 후 Undo 토스트 노출 및 실행 취소 복구
    3) 긴 섹션 점진적 펼치기(data-fold-wrap / data-fold-toggle) 동작
    4) 3개 언어 추천 카드 실제 기능 표기 · 맨 위로 버튼 · Undo/Fold 마크업 정합성
    """
    problems: list[str] = []
    hub_src = (JS / "hub.js").read_text(encoding="utf-8")

    ctx = quickjs.Context()
    ctx.eval(r'''
    var window = globalThis;
    var __store = {};
    window.localStorage = {
      getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
      setItem: function (k, v) { __store[k] = String(v); },
      removeItem: function (k) { delete __store[k]; }
    };
    window.addEventListener = function () {};
    window.dispatchEvent = function () {};
    function setTimeout(fn) { return 1; }
    function clearTimeout() {}

    function mkEl(tag, attrs, cls) {
      var el = {
        tagName: tag.toUpperCase(),
        className: cls || "",
        hidden: false,
        textContent: "",
        innerHTML: "",
        children: [],
        childNodes: [],
        style: { getPropertyValue: function () { return ""; } },
        _attrs: attrs || {},
        _listeners: {},
        parentNode: null,
        classList: {
          _s: {},
          add: function (c) { this._s[c] = true; },
          remove: function (c) { delete this._s[c]; },
          toggle: function (c, f) { if (f) this._s[c] = true; else delete this._s[c]; },
          contains: function (c) { return !!this._s[c]; }
        },
        setAttribute: function (k, v) { this._attrs[k] = String(v); },
        getAttribute: function (k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
        hasAttribute: function (k) { return Object.prototype.hasOwnProperty.call(this._attrs, k); },
        removeAttribute: function (k) { delete this._attrs[k]; },
        appendChild: function (c) { c.parentNode = this; this.children.push(c); return c; },
        addEventListener: function (t, fn) { (this._listeners[t] = this._listeners[t] || []).push(fn); },
        click: function () {
          var ls = this._listeners.click || [];
          for (var i = 0; i < ls.length; i++) ls[i]({ target: this, preventDefault: function () {}, stopPropagation: function () {} });
        },
        querySelector: function (sel) {
          if (sel === "[data-pop-slug]") return this._popCard || null;
          return null;
        }
      };
      return el;
    }

    var __popItems = ["lol", "genshin", "silver-palace"].map(function (slug) {
      var li = mkEl("li", {}, "pop-item");
      li._popCard = mkEl("article", { "data-pop-slug": slug }, "pop-card");
      return li;
    });
    var __popSection = mkEl("section", { id: "popular" });
    __popSection.querySelectorAll = function (sel) { return sel === ".pop-item" ? __popItems : []; };

    var __favBtns = ["lol", "genshin", "silver-palace"].map(function (slug) {
      return mkEl("button", {
        "data-fav-toggle": slug,
        "data-fav-name": slug.toUpperCase(),
        "data-fav-url": "/" + slug + "/",
        "data-fav-color": "#ff2e63",
        "data-fav-img": "/img/" + slug + ".webp"
      }, "game-fav");
    });

    var __personal = mkEl("div", {
      "data-label-removed": "{name} 제거됨",
      "data-label-cleared": "모두 제거됨",
      "data-label-undo": "실행 취소",
      "data-label-remove-aria": "{name} 제거"
    });
    var __favList = mkEl("ul", {}, "personal-list personal-list--cards");
    var __favEmpty = mkEl("p");
    var __favCount = mkEl("span");
    var __favClear = mkEl("button");
    var __favBlock = mkEl("section");
    var __toast = mkEl("div");
    __toast.hidden = true;
    var __toastText = mkEl("span");
    var __foldWrap = mkEl("div", { "data-fold-wrap": "tools", "data-fold-limit": "2" });
    __foldWrap.children = [mkEl("a"), mkEl("a"), mkEl("a"), mkEl("a")];
    var __foldBar = mkEl("div", { "data-fold-bar": "tools" });
    __foldBar.hidden = true;
    var __foldBtn = mkEl("button", { "data-fold-toggle": "tools", "data-more": "2개 더 보기", "data-less": "접기", "aria-expanded": "false" });
    __foldBtn.hidden = true;

    var __docListeners = {};
    var document = {
      body: mkEl("body"),
      createElement: function (tag) { return mkEl(tag); },
      addEventListener: function (t, fn) { (__docListeners[t] = __docListeners[t] || []).push(fn); },
      querySelectorAll: function (sel) {
        if (sel === "[data-fav-toggle]") return __favBtns;
        if (sel === "[data-fold-wrap]") return [__foldWrap];
        return [];
      },
      querySelector: function (sel) {
        if (sel === "#popular") return __popSection;
        if (sel === "[data-hub-personal]") return __personal;
        if (sel === "[data-fav-list]") return __favList;
        if (sel === "[data-fav-empty]") return __favEmpty;
        if (sel === "[data-fav-count]") return __favCount;
        if (sel === "[data-fav-clear]") return __favClear;
        if (sel === "[data-fav-block]") return __favBlock;
        if (sel === "[data-fav-undo-toast]") return __toast;
        if (sel === "[data-fav-undo-text]") return __toastText;
        if (sel === '[data-fold-bar="tools"]') return __foldBar;
        if (sel === '[data-fold-toggle="tools"]') return __foldBtn;
        var m = sel.match(/^\[data-fav-toggle="([^"]+)"\]$/);
        if (m) {
          for (var i = 0; i < __favBtns.length; i++) if (__favBtns[i].getAttribute("data-fav-toggle") === m[1]) return __favBtns[i];
        }
        return null;
      }
    };
    function __docClick(target) {
      var stopped = false;
      var ev = { target: target, preventDefault: function () {}, stopPropagation: function () { stopped = true; } };
      var ls = __docListeners.click || [];
      for (var i = 0; i < ls.length; i++) ls[i](ev);
      return stopped;
    }

    // 재방문자 초기 즐겨찾기 2개 설정
    window.localStorage.setItem("nexa:favs:v1", JSON.stringify([
      { slug: "lol", name: "LOL", url: "/lol/" },
      { slug: "genshin", name: "GENSHIN", url: "/genshin/" }
    ]));
    ''')
    ctx.eval(hub_src)

    # 1) 초기 중복 제거: lol, genshin 숨김 / silver-palace 노출 / #popular 표시
    dedup = json.loads(ctx.eval('JSON.stringify({ h0: __popItems[0].hidden, h1: __popItems[1].hidden, h2: __popItems[2].hidden, secHidden: __popSection.hidden })'))
    if not (dedup["h0"] is True and dedup["h1"] is True and dedup["h2"] is False and dedup["secHidden"] is False):
        problems.append(f"재방문자 #popular 중복 제거 실패: {dedup}")

    # 2) 마지막 추천 게임까지 모두 즐겨찾기 → #popular 섹션 자체 자동 숨김 + stopPropagation 확인
    stopped_toggle = ctx.eval('__docClick(__favBtns[2])')
    if not stopped_toggle:
        problems.append("즐겨찾기 별표 클릭 시 stopPropagation 누락")
    all_hidden = ctx.eval('__popSection.hidden')
    if all_hidden is not True:
        problems.append("모든 추천 게임 등록 시 빈 #popular 섹션 자동 숨김 실패")

    # 3) 내 게임 카드에서 × 제거 → 즉시 #popular 재노출 + Undo 토스트 표시 → Undo 클릭 시 정확히 복구
    ctx.eval(r'''
    var __remBtn = __favList.children[0].children[1];
    var __remStopped = __docClick(__remBtn);
    ''')
    if ctx.eval('__remStopped') is not True:
        problems.append("내 게임 제거 버튼 클릭 시 stopPropagation 누락")
    after_remove = json.loads(ctx.eval('JSON.stringify({ favLen: JSON.parse(__store["nexa:favs:v1"]).length, pop0Hidden: __popItems[0].hidden, secHidden: __popSection.hidden, toastHidden: __toast.hidden, toastText: __toastText.textContent })'))
    if not (after_remove["favLen"] == 2 and after_remove["pop0Hidden"] is False and after_remove["secHidden"] is False and after_remove["toastHidden"] is False and "LOL" in after_remove["toastText"]):
        problems.append(f"내 게임 제거 후 상태/토스트 오류: {after_remove}")

    ctx.eval('__docClick(mkEl("button", { "data-fav-undo-btn": "" }))')
    after_undo = json.loads(ctx.eval('JSON.stringify({ favLen: JSON.parse(__store["nexa:favs:v1"]).length, secHidden: __popSection.hidden, toastHidden: __toast.hidden })'))
    if not (after_undo["favLen"] == 3 and after_undo["secHidden"] is True and after_undo["toastHidden"] is True):
        problems.append(f"Undo 실행 취소 복구 실패: {after_undo}")

    # 4) 섹션 점진적 펼치기(더 보기) 초기화 및 토글 확인
    fold_before = json.loads(ctx.eval('JSON.stringify({ state: __foldWrap.getAttribute("data-fold-state"), barHidden: __foldBar.hidden, btnHidden: __foldBtn.hidden })'))
    ctx.eval('__foldBtn.click()')
    fold_after = json.loads(ctx.eval('JSON.stringify({ state: __foldWrap.getAttribute("data-fold-state"), expanded: __foldBtn.getAttribute("aria-expanded") })'))
    if fold_before != {"state": "collapsed", "barHidden": False, "btnHidden": False} or fold_after != {"state": "expanded", "expanded": "true"}:
        problems.append(f"섹션 점진적 펼치기 동작 오류: before={fold_before}, after={fold_after}")

    # 5) 빌드 산출물(3언어) 마크업 확인: 실제 기능 표기 · Undo · Back-to-top · Fold
    for code, expected_feat in (
        # 074-E: 게임 카드에는 핵심 바로가기 칩(최대 3개)만 — 각 게임 mods 문구가 그대로 실립니다.
        ("ko", ("증바람 3택 비교기", "캐릭터 도감 20명", "캐릭터 도감 50명", "아이템 조합 계산기")),
        ("en", ("Mayhem picker", "20 characters", "50-character codex", "Item combine calculator")),
        ("zh-hant", ("大亂鬥三選一", "角色 20 名", "50 名角色圖鑑", "裝備合成計算器")),
    ):
        html = (ROOT / "dist" / code / "index.html").read_text(encoding="utf-8")
        for feat in expected_feat:
            if feat not in html:
                problems.append(f"/{code}/ 홈 카드 실제 기능 표기 누락: {feat}")
        # 074-E: Header + 3섹션 압축 마크업
        for marker in ('data-theme-fixed="dark"', 'class="nh-card"', 'data-cover-slot="silver-palace"',
                       'data-fav-toggle="lol"', 'data-genre-filter="upcoming"', 'class="nh-tool"',
                       'class="nh-guide"', 'data-search-box', 'nh-slash', 'data-popular-games=',
                       'data-popular-tools='):
            if marker not in html:
                problems.append(f"/{code}/ 074-E 홈 마크업 누락: {marker}")

    # 6) 업무 016-B/016-C: 신규 방문자 및 단순 /my/ 방문(autoInit:true) 시 '남은 숙제 33' 대신 설정 유도 유지 →
    #    실제 MY 숙제 체크 또는 관심 게임 등록 시 즉시 개인화 + 히어로 MY 바로가기 unset 상태 전환
    today_src = (JS / "today.js").read_text(encoding="utf-8")
    ctx_t = quickjs.Context()
    ctx_t.eval(r'''
    var window = globalThis;
    window.localStorage = { _d: {}, getItem: function(k){return this._d[k]===undefined?null:this._d[k];}, setItem: function(k,v){this._d[k]=String(v);}, removeItem: function(k){delete this._d[k];} };
    window.addEventListener = function(){};
    function mk(attrs){ return { textContent:"", className:"", hidden:false, _a: attrs||{}, getAttribute:function(k){return this._a[k]||null;}, setAttribute:function(k,v){this._a[k]=String(v);}, closest:function(s){ if (s === '[data-hero-shortcut="my"]') return this._heroLink || null; return this._tile||null; } }; }
    var __tiles = { codes: mk(), events: mk(), tasks: mk(), news: mk() };
    var __vals = { codes: mk(), events: mk(), tasks: mk(), news: mk() };
    for (var k in __vals) __vals[k]._tile = __tiles[k];
    var __taskLbl = mk();
    var __heroLink = mk({ "data-hero-shortcut": "my", "data-hero-my-unset": "true" });
    var __heroMy = mk({ "data-label-new": "관심 게임 설정", "data-label-mine": "내 게임 {n}개" });
    __heroMy._heroLink = __heroLink;
    var __card = mk({
      "data-label-all": "전체 게임", "data-label-mine": "내 게임 {n}개",
      "data-label-tasks-default": "남은 숙제", "data-label-tasks-setup": "설정", "data-label-tasks-setup-label": "관심 게임 선택 후 집계"
    });
    var __dataEl = { textContent: JSON.stringify({ date:"2026-12-17", codes:[["silver","silver-palace","C1","","official"]], events:[], news:[], tasks:{"silver-palace":{d:["d1","d2"],w:["w1"]}}, taskDefault:["silver-palace"] }) };
    var document = {
      addEventListener: function(){},
      querySelector: function(sel){
        if (sel === "[data-today-data]") return __dataEl;
        if (sel === "[data-today-card]") return __card;
        if (sel === '[data-today-label="tasks"]') return __taskLbl;
        if (sel === '[data-hero-stat="my"]') return __heroMy;
        var m = sel.match(/^\[data-today-value="([^"]+)"\]$/);
        if (m) return __vals[m[1]] || null;
        return null;
      }
    };
    ''')
    ctx_t.eval(today_src)
    new_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"], lbl:__taskLbl.textContent, heroMy:__heroMy.textContent, unset:__heroLink._a["data-hero-my-unset"] })'))
    # 단순 /my/ 방문으로 자동 생성된 저장 상태(autoInit:true, 체크 0건) → 여전히 설정 유도 유지!
    ctx_t.eval('''
      var dk = window.__NEXATODAY__.periodDay(5, new Date());
      var wk = window.__NEXATODAY__.periodWeek(dk);
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        v: 2, autoInit: true, region: "asia", games: { "silver-palace": true },
        dayKeys: { "silver-palace": dk }, weekKeys: { "silver-palace": wk },
        dailyDone: {}, weeklyDone: {}
      }));
      window.__NEXATODAY__.apply();
    ''')
    passive_my_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"], lbl:__taskLbl.textContent })'))
    # 구버전(autoInit 도입 전) 단순 /my/ 방문 저장값(기본 게임·아시아·완료 0건·userConfigured 없음) → 설정 유도 유지!
    ctx_t.eval('''
      var dk = window.__NEXATODAY__.periodDay(5, new Date());
      var wk = window.__NEXATODAY__.periodWeek(dk);
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        v: 2, region: "asia", games: { "silver-palace": true },
        dayKeys: { "silver-palace": dk }, weekKeys: { "silver-palace": wk },
        dailyDone: {}, weeklyDone: {}
      }));
      window.__NEXATODAY__.apply();
    ''')
    legacy_passive_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"], lbl:__taskLbl.textContent })'))
    # 구버전 v1 빈 기록(dailyKey/weeklyKey만 있고 완료 0건) → 설정 유도 유지!
    ctx_t.eval('''
      var dk = window.__NEXATODAY__.periodDay(5, new Date());
      var wk = window.__NEXATODAY__.periodWeek(dk);
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        reset: "04", dailyKey: dk, weeklyKey: wk, dailyDone: {}, weeklyDone: {}
      }));
      window.__NEXATODAY__.apply();
    ''')
    legacy_v1_empty_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"] })'))
    # 사용자가 명시적으로 설정(userConfigured:true, 완료 0건이어도) 또는 지역 변경(europe) → 개인화 유지!
    ctx_t.eval('''
      var dk = window.__NEXATODAY__.periodDay(5, new Date());
      var wk = window.__NEXATODAY__.periodWeek(dk);
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        v: 2, userConfigured: true, region: "asia", games: { "silver-palace": true },
        dayKeys: { "silver-palace": dk }, weekKeys: { "silver-palace": wk },
        dailyDone: {}, weeklyDone: {}
      }));
      window.__NEXATODAY__.apply();
    ''')
    user_cfg_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"] })'))
    # 사용자가 /my/에서 숙제 1건 체크(autoInit 제거) → 즉시 개인화 수치(2) 표시!
    ctx_t.eval('''
      var st = JSON.parse(window.localStorage.getItem("nexa:my:tasks:v1"));
      delete st.autoInit;
      st.dailyDone = { "silver-palace:d1": true };
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify(st));
      window.__NEXATODAY__.apply();
    ''')
    explicit_my_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"], lbl:__taskLbl.textContent })'))
    # MY에서 숙제 게임을 전부 끔(userConfigured:true, 모든 games=false) → taskDefault로 폴백하지 않고 0건(zero) 유지!
    ctx_t.eval('''
      var dk = window.__NEXATODAY__.periodDay(5, new Date());
      var wk = window.__NEXATODAY__.periodWeek(dk);
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        v: 2, userConfigured: true, region: "asia", games: { "silver-palace": false },
        dayKeys: { "silver-palace": dk }, weekKeys: { "silver-palace": wk },
        dailyDone: {}, weeklyDone: {}
      }));
      window.__NEXATODAY__.apply();
    ''')
    all_off_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"] })'))
    # 전부 끈 상태에서 게임 1개만 다시 켬 → 해당 게임만 집계(3건, active)
    ctx_t.eval('''
      var st = JSON.parse(window.localStorage.getItem("nexa:my:tasks:v1"));
      st.games["silver-palace"] = true;
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify(st));
      window.__NEXATODAY__.apply();
    ''')
    reenable_one_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"] })'))
    # 게임 설정 맵이 없는 구형 v1 완료 기록은 taskDefault로 폴백해 완료 차감(2건) 유지!
    ctx_t.eval('''
      var dk = window.__NEXATODAY__.periodDay(5, new Date());
      var wk = window.__NEXATODAY__.periodWeek(dk);
      window.localStorage.setItem("nexa:my:tasks:v1", JSON.stringify({
        reset: "04", dailyKey: dk, weeklyKey: wk,
        dailyDone: { "silver-palace:d1": true }, weeklyDone: {}
      }));
      window.__NEXATODAY__.apply();
    ''')
    legacy_v1_done_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"] })'))
    # 관심 게임 등록 → 개인화 및 히어로 MY 바로가기 unset=false 전환
    ctx_t.eval('window.localStorage.removeItem("nexa:my:tasks:v1"); window.localStorage.setItem("nexa:favs:v1", JSON.stringify([{slug:"silver-palace"}])); window.__NEXATODAY__.apply();')
    fav_snap = json.loads(ctx_t.eval('JSON.stringify({ val:__vals.tasks.textContent, state:__tiles.tasks._a["data-today-state"], lbl:__taskLbl.textContent, heroMy:__heroMy.textContent, unset:__heroLink._a["data-hero-my-unset"] })'))
    if new_snap != {"val": "설정", "state": "setup", "lbl": "관심 게임 선택 후 집계", "heroMy": "관심 게임 설정", "unset": "true"}:
        problems.append(f"016-B/C 신규 방문자 숙제 설정 유도 상태 오류: {new_snap}")
    if passive_my_snap != {"val": "설정", "state": "setup", "lbl": "관심 게임 선택 후 집계"}:
        problems.append(f"016-C 단순 /my/ 방문(autoInit) 후 설정 유도 유지 실패: {passive_my_snap}")
    if legacy_passive_snap != {"val": "설정", "state": "setup", "lbl": "관심 게임 선택 후 집계"}:
        problems.append(f"구버전 단순 /my/ 방문(autoInit 미존재) 설정 유도 유지 실패: {legacy_passive_snap}")
    if legacy_v1_empty_snap != {"val": "설정", "state": "setup"}:
        problems.append(f"구버전 v1 빈 기록 설정 유도 유지 실패: {legacy_v1_empty_snap}")
    if user_cfg_snap != {"val": "3", "state": "active"}:
        problems.append(f"userConfigured:true 사용자 설정 보존 실패: {user_cfg_snap}")
    if explicit_my_snap != {"val": "2", "state": "active", "lbl": "남은 숙제"}:
        problems.append(f"016-C 명시적 /my/ 숙제 체크 후 집계 전환 오류: {explicit_my_snap}")
    if all_off_snap != {"val": "0", "state": "zero"}:
        problems.append(f"MY 숙제 게임 전체 해제 시 0건 유지 실패(taskDefault 폴백 의심): {all_off_snap}")
    if reenable_one_snap != {"val": "3", "state": "active"}:
        problems.append(f"MY 전체 해제 후 1개 게임 재선택 집계 오류: {reenable_one_snap}")
    if legacy_v1_done_snap != {"val": "2", "state": "active"}:
        problems.append(f"구형 v1 완료 기록 호환 집계 오류: {legacy_v1_done_snap}")
    if fav_snap != {"val": "3", "state": "active", "lbl": "남은 숙제", "heroMy": "내 게임 1개", "unset": "false"}:
        problems.append(f"016-B/C 관심 게임 등록 후 개인화 전환 오류: {fav_snap}")

    print(f"[js] 홈 V3 최종 UX 회귀(중복제거·Undo·폴딩·기능카드·맨위로) — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_game_data_v1() -> int:
    """게임 자료 단일화(B-2) — 빌드가 만든 번들이 SSOT 와 같고 허브가 그대로 읽는지.

    허브(site/extra/silver-palace/index.html)는 이제 자료를 직접 들고 있지 않고
    `window.NEXA_GAME_DATA["silver-palace"]` 만 읽습니다. 그 경로를 그대로 재현합니다.
    """
    problems: list[str] = []
    bundle = ROOT / "dist" / "assets" / "data" / "game-data" / "silver-palace.js"
    bundle_json = ROOT / "dist" / "assets" / "data" / "game-data" / "silver-palace.json"
    hub = ROOT / "site" / "extra" / "silver-palace" / "index.html"
    for path in (bundle, bundle_json, hub):
        if not path.exists():
            print(f"[js] 게임 자료 번들 검사 건너뜀 — {path.relative_to(ROOT)} 가 없습니다(먼저 빌드)")
            return 1
    src = bundle.read_text(encoding="utf-8")
    if "localStorage" in src:
        problems.append("자료 번들이 localStorage 를 건드립니다 — 자료는 읽기 전용이어야 합니다")

    ctx = quickjs.Context()
    ctx.eval('var window = globalThis;')
    # 두 번째 게임이 붙어도 앞 게임 자료를 지우지 않는지 먼저 확인합니다.
    ctx.eval('window.NEXA_GAME_DATA = { "another-game": { meta: { slug: "another-game" } } };')
    ctx.eval(src)

    if not ctx.eval('typeof window.NEXA_GAME_DATA === "object" && window.NEXA_GAME_DATA !== null'):
        problems.append("window.NEXA_GAME_DATA 가 등록되지 않음")
        return 1
    if not ctx.eval('!!window.NEXA_GAME_DATA["another-game"]'):
        problems.append("다른 게임 자료를 덮어썼습니다 — 게임별 키로 나뉘어야 합니다")

    # 허브가 쓰는 접근 함수(SP_SECTION)를 그대로 재현해 봅니다.
    ctx.eval('''
      var SP_DATA = (window.NEXA_GAME_DATA || {})["silver-palace"] || {};
      function SP_SECTION(group, name) { var s = SP_DATA[group] || {}; return s[name]; }
    ''')
    summary = json.loads(ctx.eval(r'''JSON.stringify({
      roster: (SP_SECTION("characters", "roster") || []).length,
      free: (SP_SECTION("characters", "roster") || []).filter(function (c) { return c.obtain === "free"; }).length,
      guide: Object.keys(SP_SECTION("characters", "guide") || {}).length,
      aka: Object.keys(SP_SECTION("characters", "aka") || {}).length,
      attrs: Object.keys(SP_SECTION("attributes", "info") || {}).length,
      roles: (SP_SECTION("attributes", "roleOrder") || []).length,
      resonance: Object.keys(SP_SECTION("attributes", "resonance") || {}).length,
      bosses: (SP_SECTION("bosses", "resist") || []).length,
      bossRows: (SP_SECTION("bosses", "resist") || []).map(function (b) { return b.row; })
        .filter(function (v, i, a) { return a.indexOf(v) === i; }).length,
      missions: (SP_SECTION("missions", "rows") || []).length,
      factsTotal: SP_DATA.facts.roster.total,
      missingSection: SP_SECTION("nope", "x") === undefined,
      firstCharacter: SP_DATA.characters.roster[0].name,
      lastBossAttr: SP_DATA.bosses.resist[SP_DATA.bosses.resist.length - 1].attr
    })'''))
    expected_counts = {"roster": 20, "free": 6, "guide": 20, "aka": 6, "attrs": 7, "roles": 4,
                       "resonance": 7, "bosses": 13, "bossRows": 12, "missions": 52}
    for key, expected in expected_counts.items():
        if summary[key] != expected:
            problems.append(f"번들 {key} = {summary[key]} (기대 {expected})")
    if summary["factsTotal"] != summary["roster"]:
        problems.append(f"facts.roster.total({summary['factsTotal']}) 과 실제 로스터({summary['roster']}) 불일치")
    if summary["firstCharacter"] != "탐정":
        problems.append(f"첫 캐릭터 = {summary['firstCharacter']!r} (기대 '탐정')")
    if summary["lastBossAttr"] != "ignis":
        problems.append(f"마지막 보스 속성 = {summary['lastBossAttr']!r} (기대 'ignis')")
    if not summary["missingSection"]:
        problems.append("없는 섹션 조회가 undefined 가 아님 — 허브의 || [] 폴백이 동작하지 않습니다")

    # 번들 == SSOT(JSON) 값 대조 — 파이썬 쪽에서 정규화해 같은지 봅니다.
    ssot = json.loads(bundle_json.read_text(encoding="utf-8"))
    bundle_sections = json.loads(ctx.eval(
        'JSON.stringify({characters: window.NEXA_GAME_DATA["silver-palace"].characters,'
        'attributes: window.NEXA_GAME_DATA["silver-palace"].attributes,'
        'bosses: window.NEXA_GAME_DATA["silver-palace"].bosses,'
        'missions: window.NEXA_GAME_DATA["silver-palace"].missions})'))
    for section in ("characters", "attributes", "bosses", "missions"):
        if bundle_sections[section] != ssot[section]:
            problems.append(f"번들 {section} 이 SSOT JSON 과 다릅니다")

    # 허브가 자료를 다시 들고 있지 않은지
    hub_src = hub.read_text(encoding="utf-8")
    for name in ("ROSTER", "BOSS_RESIST", "CHAR_GUIDE", "sheetRows", "ATTR_RESONANCE"):
        if re.search(r"\b(?:const|let)\s+" + name + r"\s*=\s*[\[{]", hub_src):
            problems.append(f"허브에 {name} 자료가 남아 있습니다(B-2)")
    if 'SP_SECTION("characters", "roster")' not in hub_src:
        problems.append("허브가 자료를 SP_SECTION 으로 읽지 않습니다")
    if "/assets/data/game-data/silver-palace.js" not in hub_src:
        problems.append("허브에 자료 번들 script 태그가 없습니다")

    print(f"[js] 게임 자료 단일화(B-2: 번들==SSOT·허브 무하드코딩·게임별 키 분리) — "
          f"{'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_feed_personalization() -> int:
    html = (ROOT / "site" / "extra" / "feed" / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
    feed_src = max(scripts, key=len).replace("{{BASE}}", "")

    def make_ctx(initial_storage: dict[str, str], initial_hash: str = "") -> quickjs.Context:
        ctx = quickjs.Context()
        ctx.eval(rf'''
        var __els = {{}};
        var __winHandlers = {{}};
        var __docHandlers = {{}};
        var __syncCallbacks = [];
        function __mkEl(id) {{
          var el = {{
            id: id,
            value: "",
            textContent: "",
            innerHTML: "",
            hidden: false,
            disabled: false,
            _a: {{}},
            _c: {{}},
            _h: {{}},
            classList: {{
              add: function (c) {{ el._c[c] = true; }},
              remove: function (c) {{ delete el._c[c]; }},
              contains: function (c) {{ return !!el._c[c]; }}
            }},
            getAttribute: function (k) {{ return el._a[k] === undefined ? null : el._a[k]; }},
            setAttribute: function (k, v) {{ el._a[k] = String(v); }},
            addEventListener: function (t, fn) {{ el._h[t] = fn; }},
            focus: function () {{ el.focused = true; }},
            querySelectorAll: function (sel) {{
              if (sel === "article.fd") {{
                var m = String(el.innerHTML || "").match(/<article class="fd/g);
                return m ? new Array(m.length) : [];
              }}
              return [];
            }}
          }};
          __els[id] = el;
          return el;
        }}
        [
          "theme-btn", "feed-panel", "feed-groups", "feed-empty", "feed-count", "feed-mode",
          "feed-q", "feed-q-clear", "feed-active", "chips-game", "chips-type",
          "favs-toggle", "favs-note", "rail-fav", "rail-fav-note", "rail-fav-count", "rail-next",
          "kpi-total", "kpi-done", "kpi-soon", "kpi-games",
          "art-patch", "art-release", "art-balance", "art-event",
          "tab-all", "tab-week", "tab-game", "tab-n-all", "tab-n-week", "tab-n-game"
        ].forEach(__mkEl);

        var window = globalThis;
        window.location = {{ hash: {json.dumps(initial_hash)} }};
        window.history = {{ replaceState: function (_s, _t, u) {{ window.location.hash = u; }} }};
        window.addEventListener = function (t, fn) {{
          if (!__winHandlers[t]) __winHandlers[t] = [];
          __winHandlers[t].push(fn);
        }};
        window.localStorage = {{
          _d: {json.dumps(initial_storage)},
          getItem: function (k) {{ return this._d[k] === undefined ? null : this._d[k]; }},
          setItem: function (k, v) {{ this._d[k] = String(v); }},
          removeItem: function (k) {{ delete this._d[k]; }}
        }};
        window.NexaSync = {{
          on: function (keys, fn) {{ __syncCallbacks.push({{ keys: keys, fn: fn }}); }}
        }};
        var document = {{
          visibilityState: "visible",
          documentElement: {{ dataset: {{ theme: "dark" }} }},
          getElementById: function (id) {{ return __els[id] || null; }},
          addEventListener: function (t, fn) {{ __docHandlers[t] = fn; }}
        }};
        ''')
        ctx.eval(feed_src)
        return ctx

    problems = []

    # 1. 신규 사용자: 관심 게임 0개, 설정 유도 링크 표시, favOnly 차단
    c1 = make_ctx({})
    s1 = json.loads(c1.eval('JSON.stringify(window.__NEXAFEED__.interestSummary())'))
    if s1["total"] != 0 or s1["favCount"] != 0 or s1["calCount"] != 0:
        problems.append(f"신규 사용자 집계 오류: {s1}")
    if c1.eval('__els["favs-toggle"].disabled') is not True:
        problems.append("신규 사용자 favs-toggle 비활성화 누락")
    if "/ko/#games" not in c1.eval('__els["favs-note"].innerHTML') or "/my/" not in c1.eval('__els["rail-fav"].innerHTML'):
        problems.append("신규 사용자 관심 게임 설정 유도 링크 누락")
    c1.eval('window.__NEXAFEED__.toggleFavs();')
    if c1.eval('window.__NEXAFEED__.getState().favOnly') is not False:
        problems.append("관심 게임 0개 상태에서 favOnly가 켜짐")

    # 검색창에서 단어 사이 공백을 한 글자씩 입력해도 유지되어야 한다.
    typing = make_ctx({})
    typing.eval("""
      var field = __els["feed-q"];
      for (var ch of "원신 7.3 ") {
        field.value += ch;
        field._h.input.call(field);
      }
    """)
    if typing.eval("field.value") != "원신 7.3 " or typing.eval("window.__NEXAFEED__.getState().q") != "원신 7.3":
        problems.append("검색창 입력 중 공백 유지 또는 검색어 정규화 실패")
    typing.eval("window.__NEXAFEED__.setQuery('')")
    if typing.eval("field.value") != "":
        problems.append("검색어 지우기 실패")

    # 2. 즐겨찾기만 등록한 사용자
    c2 = make_ctx({"nexa:favs:v1": json.dumps([{"slug": "lol"}, {"slug": "silver-palace"}])})
    s2 = json.loads(c2.eval('JSON.stringify(window.__NEXAFEED__.interestSummary())'))
    if (s2["total"], s2["favCount"], s2["calCount"], s2["bothCount"]) != (2, 2, 0, 0):
        problems.append(f"즐겨찾기 전용 집계 오류: {s2}")
    if "즐겨찾기 2" not in c2.eval('__els["favs-note"].textContent'):
        problems.append(f"즐겨찾기 전용 출처 표시 누락: {c2.eval('__els[\"favs-note\"].textContent')}")

    # 3. 캘린더만 설정한 사용자 (silver -> silver-palace 별칭 매핑 포함)
    c3 = make_ctx({"nexa:cal:games": json.dumps({"silver": True, "genshin": True, "wuwa": False})})
    s3 = json.loads(c3.eval('JSON.stringify(window.__NEXAFEED__.interestSummary())'))
    if (s3["total"], s3["favCount"], s3["calCount"], s3["bothCount"]) != (2, 0, 2, 0):
        problems.append(f"캘린더 전용 집계 오류: {s3}")
    if s3["map"].get("silver-palace") != "cal" or s3["map"].get("genshin") != "cal":
        problems.append(f"캘린더 silver 별칭 매핑 오류: {s3['map']}")
    if "캘린더 2" not in c3.eval('__els["favs-note"].textContent'):
        problems.append(f"캘린더 전용 출처 표시 누락: {c3.eval('__els[\"favs-note\"].textContent')}")

    # 4. 양쪽에 동일 게임 등록 (B-1 핵심: 즐겨찾기 2 + 캘린더 2, silver-palace 중복 1 -> 총 3개)
    raw_favs = json.dumps([{"slug": "silver-palace"}, {"slug": "lol"}])
    raw_cal = json.dumps({"silver": True, "genshin": True})
    c4 = make_ctx({"nexa:favs:v1": raw_favs, "nexa:cal:games": raw_cal})
    s4 = json.loads(c4.eval('JSON.stringify(window.__NEXAFEED__.interestSummary())'))
    if (s4["total"], s4["favCount"], s4["calCount"], s4["bothCount"]) != (3, 2, 2, 1):
        problems.append(f"B-1 중복 제거 집계 오류: {s4}")
    if s4["map"] != {"lol": "fav", "silver-palace": "both", "genshin": "cal"}:
        problems.append(f"B-1 출처 맵 오류: {s4['map']}")
    rail_note4 = c4.eval('__els["rail-fav-note"].textContent')
    if "즐겨찾기 2 · 캘린더 2 · 중복 1 제외" not in rail_note4 or "즐겨찾기(3개)" in rail_note4:
        problems.append(f"B-1 출처 문구 오류: {rail_note4}")
    if c4.eval('window.localStorage.getItem("nexa:favs:v1")') != raw_favs or c4.eval('window.localStorage.getItem("nexa:cal:games")') != raw_cal:
        problems.append("피드가 기존 즐겨찾기/캘린더 저장 데이터를 변형함")

    # 5. 동시 필터(관심게임 + 게임 + 구분 + 검색) & 필터 저장/복원 & 빈 결과 복구 & 초기화
    c4.eval('window.__NEXAFEED__.toggleFavs(); window.__NEXAFEED__.setGame("genshin"); window.__NEXAFEED__.setQuery("7.3");')
    f_match = json.loads(c4.eval('JSON.stringify(window.__NEXAFEED__.filtered().map(function(x){return {id:x.id, g:x.g};}))'))
    if not f_match or not all(x["g"] == "genshin" for x in f_match):
        problems.append(f"관심게임+게임+검색 동시 필터 오류: {f_match}")
    saved_filters = c4.eval('window.localStorage.getItem("nexa:feed:filters:v1")')
    if not saved_filters:
        problems.append("필터 상태가 nexa:feed:filters:v1 에 저장되지 않음")
    # 새로고침 시뮬레이션: 저장된 필터가 그대로 복원되는지 확인
    c4_reload = make_ctx({
        "nexa:favs:v1": raw_favs,
        "nexa:cal:games": raw_cal,
        "nexa:feed:filters:v1": saved_filters,
    })
    st_reload = json.loads(c4_reload.eval('JSON.stringify(window.__NEXAFEED__.getState())'))
    if st_reload["favOnly"] is not True or st_reload["game"] != "genshin" or st_reload["q"] != "7.3":
        problems.append(f"새로고침 후 필터 복원 실패: {st_reload}")
    # 빈 결과 안내 + 복구 버튼
    c4_reload.eval('window.__NEXAFEED__.setQuery("존재하지않는키워드xyz");')
    if c4_reload.eval('__els["feed-empty"].hidden') is not False or "검색어 지우기" not in c4_reload.eval('__els["feed-empty"].innerHTML'):
        problems.append("빈 검색 결과 안내 및 복구 버튼 누락")
    c4_reload.eval('window.__NEXAFEED__.resetFilters(true);')
    if c4_reload.eval('window.localStorage.getItem("nexa:feed:filters:v1")') is not None:
        problems.append("필터 초기화 후 nexa:feed:filters:v1 미삭제")

    # 6. 전체 해제 및 다른 탭 변경 즉시 반영
    c4.eval('''
      window.localStorage.setItem("nexa:favs:v1", "[]");
      window.localStorage.setItem("nexa:cal:games", "{}");
      __syncCallbacks.forEach(function (cb) { cb.fn(); });
    ''')
    s4_after = json.loads(c4.eval('JSON.stringify(window.__NEXAFEED__.interestSummary())'))
    if s4_after["total"] != 0 or c4.eval('window.__NEXAFEED__.getState().favOnly') is not False:
        problems.append(f"전체 해제/타 탭 동기화 반영 실패: summary={s4_after}, favOnly={c4.eval('window.__NEXAFEED__.getState().favOnly')}")

    # 7. 손상된 저장 데이터 안전 복구
    c6 = make_ctx({
        "nexa:favs:v1": "{broken-json",
        "nexa:cal:games": json.dumps({"silver": "yes", "unknown-game": True}),
        "nexa:feed:filters:v1": "{broken"
    })
    s6 = json.loads(c6.eval('JSON.stringify(window.__NEXAFEED__.interestSummary())'))
    if s6["total"] != 0:
        problems.append(f"손상된 저장 데이터 안전 무시 실패: {s6}")

    # 8. 카드 게임 허브 링크 및 중요 공지 배지 확인
    cards_html = c1.eval('__els["feed-groups"].innerHTML')
    if 'class="fd-major"' not in cards_html or '<a class="fd-g"' not in cards_html:
        problems.append("중요 공지 배지(fd-major) 또는 게임 허브 링크(a.fd-g) 누락")

    print(f"[js] feed 개인화(B-1 중복제거·출처분리·필터유지·타탭동기화·손상복구) — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_pokemon_arc_ux_023a() -> int:
    """업무 023-A (이슈 #29): 포챔스 형식별 안내·ARC 비교 키보드 동선 회귀 검증.

    두 허브의 실제 인라인 스크립트를 가짜 DOM(QuickJS)에서 그대로 실행해
    싱글↔더블 전환 시 TOP 5 접근성 이름·표본·커뮤니티 형식, 행 선택/계산기 이동,
    ARC 검색 Enter 비추가·비교 버튼 토글·포커스 유지·최대 3정 교체를 확인한다.
    """
    problems: list[str] = []
    mock_dom = r'''
    function __mkEl(id) {
      return {
        id: id, textContent: "", innerHTML: "", value: "", hidden: false, options: { length: 0 },
        style: {}, dataset: {}, _attrs: {}, _listeners: {}, focused: false, checked: false,
        setAttribute: function (k, v) { this._attrs[k] = String(v); if (k === "hidden") this.hidden = true; },
        getAttribute: function (k) { return this._attrs[k] === undefined ? null : this._attrs[k]; },
        removeAttribute: function (k) { delete this._attrs[k]; },
        addEventListener: function (t, fn) { (this._listeners[t] = this._listeners[t] || []).push(fn); },
        focus: function () { this.focused = true; __focused = this; },
        blur: function () { this.focused = false; },
        classList: {
          _c: {},
          add: function (c) { this._c[c] = true; },
          remove: function (c) { delete this._c[c]; },
          toggle: function (c, on) { if (on === undefined) on = !this._c[c]; if (on) this._c[c] = true; else delete this._c[c]; return !!this._c[c]; },
          contains: function (c) { return !!this._c[c]; }
        },
        querySelector: function () { return null; },
        closest: function () { return null; },
        scrollIntoView: function () {}
      };
    }
    var __els = {};
    var __focused = null;
    var __focusTarget = null;
    function __getEl(id) { if (!__els[id]) __els[id] = __mkEl(id); return __els[id]; }
    var __winHandlers = {};
    var location = { hash: "" };
    var history = { replaceState: function (_s, _t, url) { location.hash = url; } };
    var document = {
      documentElement: { dataset: { theme: "dark" }, getAttribute: function () { return "ko"; } },
      body: { style: {} },
      getElementById: function (id) { return __getEl(id); },
      querySelector: function (sel) {
        var m = String(sel).match(/^#wrows \.cmpbtn\[data-cmp="(.+)"\]$/);
        if (m) { return { focus: function () { __focusTarget = m[1]; } }; }
        return null;
      },
      querySelectorAll: function () { return []; },
      addEventListener: function () {},
      createElement: function () { return __mkEl("_" + Math.random()); }
    };
    var window = globalThis;
    window.addEventListener = function (t, fn) { __winHandlers[t] = fn; };
    window.localStorage = {
      _d: {},
      getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
      setItem: function (k, v) { this._d[k] = String(v); },
      removeItem: function (k) { delete this._d[k]; }
    };
    var NXS = { portrait: function (o) { return '<span class="nxs" role="img" aria-label="' + (o.label || o.name) + ' 초상">' + o.name + '</span>'; } };
    '''

    # ---------------- /pokemon/ ----------------
    pkm_html = (ROOT / "site" / "extra" / "pokemon" / "index.html").read_text(encoding="utf-8")
    m_data = re.search(r'<script id="pkm-data" type="application/json">(.*?)</script>', pkm_html, re.S)
    m_script = next((s for s in re.findall(r"<script>(.*?)</script>", pkm_html, re.S) if "function renderArena" in s), None)
    if not m_data or not m_script:
        problems.append("pokemon: 데이터 또는 인라인 스크립트 추출 실패")
    else:
        if "행을 누르면 상세·약점을 봅니다" not in pkm_html or "계산기에 들어갑니다" in pkm_html:
            problems.append("pokemon: 행 안내 문구가 실제 동작(상세·약점)과 불일치")
        if "id=\"kpi-sample-label\"" not in pkm_html or "id=\"comm-title\"" not in pkm_html or "id=\"comm-src\"" not in pkm_html:
            problems.append("pokemon: 형식별 표본·커뮤니티 영역 id 누락")
        if pkm_html.count("scope-tag") < 3:
            problems.append("pokemon: 싱글 전용 범위 표기(.scope-tag) 2곳 이상 누락")
        ctx = quickjs.Context()
        ctx.eval(mock_dom)
        ctx.eval("document.getElementById('pkm-data').textContent = " + json.dumps(m_data.group(1)) + ";")
        ctx.eval(m_script)
        # 싱글 초기 상태
        if ctx.eval("document.getElementById('arena').getAttribute('aria-label')") != "싱글 사용률 TOP 5":
            problems.append("pokemon: 싱글 TOP 5 aria-label 불일치")
        arena_single = ctx.eval("document.getElementById('arena').innerHTML")
        if 'aria-label="1위 누리레느"' not in arena_single or 'aria-label="2위 한카리아스"' not in arena_single:
            problems.append("pokemon: TOP 5 항목 접근성 이름(순위+이름) 누락")
        # 더블 전환: TOP 5 이름·표본·커뮤니티 형식이 모두 더블로 바뀌어야 한다
        ctx.eval("setMode('double');")
        if ctx.eval("document.getElementById('arena').getAttribute('aria-label')") != "더블 사용률 TOP 5":
            problems.append("pokemon: 더블 전환 시 TOP 5 aria-label이 싱글로 남음")
        arena_dbl = ctx.eval("document.getElementById('arena').innerHTML")
        if 'aria-label="1위 고릴타"' not in arena_dbl or 'aria-label="5위 누리레느"' not in arena_dbl:
            problems.append("pokemon: 더블 TOP 5 항목 접근성 이름 불일치")
        if str(ctx.eval("document.getElementById('kpi-sample').textContent")) != "67" or ctx.eval("document.getElementById('kpi-sample-label').textContent") != "더블 표본 팀":
            problems.append("pokemon: 더블 전환 시 표본 수·라벨 불일치")
        if ctx.eval("document.getElementById('comm-title').textContent") != "더블 커뮤니티 채용률":
            problems.append("pokemon: 더블 전환 시 커뮤니티 제목이 싱글로 남음")
        comm_hint = ctx.eval("document.getElementById('comm-hint').textContent")
        comm_bars = ctx.eval("document.getElementById('comm-bars').innerHTML")
        if "67팀" not in comm_hint or "고릴타" not in comm_bars or "36%" not in comm_bars or comm_bars.count('class="brow"') != 10:
            problems.append(f"pokemon: 더블 커뮤니티 영역 형식 불일치(hint={comm_hint}, rows={comm_bars.count('class=\"brow\"')})")
        if "찌르호크" not in ctx.eval("document.getElementById('comm-src').textContent"):
            problems.append("pokemon: 더블 커뮤니티 출처에 제외 종 설명 누락")
        # 싱글 복귀
        ctx.eval("setMode('single');")
        if ctx.eval("document.getElementById('arena').getAttribute('aria-label')") != "싱글 사용률 TOP 5" or str(ctx.eval("document.getElementById('kpi-sample').textContent")) != "175" or ctx.eval("document.getElementById('kpi-sample-label').textContent") != "싱글 표본 팀":
            problems.append("pokemon: 싱글 복귀 시 TOP 5·표본 복원 실패")
        if ctx.eval("document.getElementById('comm-title').textContent") != "이번 주 커뮤니티 사용률" or ctx.eval("document.getElementById('comm-bars').innerHTML").count('class="brow"') != 20:
            problems.append("pokemon: 싱글 복귀 시 커뮤니티 영역 복원 실패")
        # 행 선택 = 상세·약점 갱신 (탭 유지), 계산기 이동 버튼 = 타입 탭
        ctx.eval("selectMon('garchomp');")
        if ctx.eval("state.tab") != "rank" or "한카리아스" not in ctx.eval("document.getElementById('detail').innerHTML"):
            problems.append("pokemon: 행 선택이 상세 갱신 없이 탭을 이동함")
        if "한카리아스" not in ctx.eval("document.getElementById('quick-weak').innerHTML"):
            problems.append("pokemon: 행 선택 시 약점 줄 갱신 실패")
        detail_html = ctx.eval("document.getElementById('detail').innerHTML")
        if "타입 상성 계산기에서 보기" not in detail_html or "aria-label=\"한카리아스 타입 상성 계산기에서 보기\"" not in detail_html:
            problems.append("pokemon: 상세의 계산기 이동 버튼 문구·aria-label 누락")
        quick_html = ctx.eval("document.getElementById('quick-weak').innerHTML")
        if "상성 계산기 열기" not in quick_html or "한카리아스 타입 상성 계산기 열기" not in quick_html:
            problems.append("pokemon: 약점 줄의 계산기 버튼 문구·aria-label 누락")
        ctx.eval("openCalc('garchomp');")
        if ctx.eval("state.tab") != "type" or ctx.eval("document.getElementById('view-type').hidden") is not False or "한카리아스" not in ctx.eval("document.getElementById('calc-name').textContent"):
            problems.append("pokemon: 계산기 이동 시 타입 탭·선택 유지 실패")

    # ---------------- /arc-raiders/ ----------------
    arc_html = (ROOT / "site" / "extra" / "arc-raiders" / "index.html").read_text(encoding="utf-8")
    m_adata = re.search(r'<script id="arc-data" type="application/json">(.*?)</script>', arc_html, re.S)
    m_ascript = next((s for s in re.findall(r"<script>(.*?)</script>", arc_html, re.S) if "function toggleCmp" in s), None)
    if not m_adata or not m_ascript:
        problems.append("arc-raiders: 데이터 또는 인라인 스크립트 추출 실패")
    else:
        if 'id="cmp-live"' not in arc_html or 'aria-describedby="cmp-help"' not in arc_html:
            problems.append("arc-raiders: 비교 상태 알림/도움말 연결 누락")
        if 'role="button"' in arc_html.split('<div id="wrows">')[0] and 'onkeydown' in arc_html:
            problems.append("arc-raiders: 행 role=button·onkeydown 잔존")
        if "＋ 비교" not in arc_html:
            problems.append("arc-raiders: 비교 버튼·안내에 '비교' 라벨 누락")
        actx = quickjs.Context()
        actx.eval(mock_dom)
        actx.eval("document.getElementById('arc-data').textContent = " + json.dumps(m_adata.group(1)) + ";")
        actx.eval(m_ascript)
        wrows0 = actx.eval("document.getElementById('wrows').innerHTML")
        if 'role="button"' in wrows0 or 'onkeydown' in wrows0:
            problems.append("arc-raiders: 무기 행에 role=button/onkeydown 잔존")
        if 'class="wdetail"' not in wrows0 or 'class="cmpbtn"' not in wrows0 or 'aria-label="Kettle 상세 보기"' not in wrows0 or 'aria-label="Kettle 비교에 담기"' not in wrows0:
            problems.append("arc-raiders: 행 상세 버튼·비교 버튼 분리/이름 누락")
        if '>＋</span><span class="cmp-txt"' not in wrows0:
            problems.append("arc-raiders: 비교 버튼 '비교' 텍스트 라벨 누락")
        # 검색 Enter는 비교 추가와 무관: #wq 에는 input 리스너만 등록되어 있어야 한다
        wq = json.loads(actx.eval("JSON.stringify(Object.keys(__els['wq']._listeners || {}))"))
        if "keydown" in wq or "keypress" in wq:
            problems.append(f"arc-raiders: 검색창에 Enter 키 핸들러가 등록됨({wq})")
        actx.eval("__els['wq']._listeners['input'][0]({ target: { value: 'Anvil' } });")
        wrows1 = actx.eval("document.getElementById('wrows').innerHTML")
        if "Anvil" not in wrows1 or wrows1.count('class="wrow"') != 1:
            problems.append("arc-raiders: 검색 필터 동작 실패")
        if actx.eval("document.getElementById('cmp-body').innerHTML") != "":
            problems.append("arc-raiders: 검색만으로 비교표가 채워짐")
        # 비교 버튼 토글(추가/해제) + 포커스 복원 + 상태 알림
        actx.eval("toggleCmp('Anvil');")
        added = actx.eval("document.getElementById('wrows').innerHTML")
        live1 = actx.eval("document.getElementById('cmp-live').textContent")
        if 'aria-pressed="true"' not in added or 'aria-label="Anvil 비교에서 빼기"' not in added or 'Anvil' not in actx.eval("document.getElementById('cmp-body').innerHTML"):
            problems.append("arc-raiders: toggleCmp 추가 상태/라벨 갱신 실패")
        if actx.eval("__focusTarget") != "Anvil" or "비교에 담김 (1/3)" not in live1:
            problems.append(f"arc-raiders: 토글 후 포커스 복원/상태 알림 실패(focus={actx.eval('__focusTarget')}, live={live1})")
        actx.eval("toggleCmp('Anvil');")
        removed = actx.eval("document.getElementById('wrows').innerHTML")
        if 'aria-pressed="false"' not in removed or 'aria-label="Anvil 비교에 담기"' not in removed or '빠짐' not in actx.eval("document.getElementById('cmp-live').textContent"):
            problems.append("arc-raiders: toggleCmp 해제 상태/알림 실패")
        # 최대 3정: 4번째를 담으면 가장 오래된 항목이 빠진다
        actx.eval("__els['wq']._listeners['input'][0]({ target: { value: '' } });")
        actx.eval("toggleCmp('Kettle'); toggleCmp('Rattler'); toggleCmp('Arpeggio'); toggleCmp('Tempest');")
        cmp_html = actx.eval("document.getElementById('cmp-body').innerHTML")
        if "Kettle" in cmp_html or 'Rattler' not in cmp_html or 'Tempest' not in cmp_html or "빠짐" not in actx.eval("document.getElementById('cmp-live').textContent"):
            problems.append("arc-raiders: 최대 3정 교체(가장 오래된 항목 제거) 실패")
        if 'aria-label="Tempest 비교에서 빼기"' not in actx.eval("document.getElementById('wrows').innerHTML"):
            problems.append("arc-raiders: 추가된 항목 비교 버튼 라벨 불일치")

    print(f"[js] 업무 023-A 포챔스 형식별 안내·ARC 비교 키보드 동선 — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_lol_tft_item_names_024a() -> int:
    """업무 024-A (이슈 #32): LoL·TFT 목록에서 핵심 아이템 이름 확인 회귀 검증.

    두 허브의 실제 인라인 스크립트를 가짜 DOM(QuickJS)에서 실행해
    - 아이템 버튼이 챔피언 선택 버튼/덱 상세 버튼 안에 중첩되지 않고 형제인지
    - 선택한 항목에만 전체 이름(중복은 '아이템명 ×2')이 표시되고, 선택·모달이 오작동하지 않는지
    - 기존 챔피언 선택·비교기·상세 모달이 그대로 동작하는지 확인한다.
    """
    problems: list[str] = []
    mock_dom = r'''
    function __mkEl(id) {
      return {
        id: id, textContent: "", innerHTML: "", value: "", hidden: false,
        style: {}, dataset: {}, _attrs: {}, _listeners: {}, focused: false, tabIndex: 0,
        setAttribute: function (k, v) { this._attrs[k] = String(v); if (k === "hidden") this.hidden = true; },
        getAttribute: function (k) { return this._attrs[k] === undefined ? null : this._attrs[k]; },
        removeAttribute: function (k) { delete this._attrs[k]; },
        addEventListener: function (t, fn) { (this._listeners[t] = this._listeners[t] || []).push(fn); },
        focus: function () { this.focused = true; },
        blur: function () { this.focused = false; },
        classList: {
          _c: {},
          add: function (c) { this._c[c] = true; },
          remove: function (c) { delete this._c[c]; },
          toggle: function (c, on) { if (on === undefined) on = !this._c[c]; if (on) this._c[c] = true; else delete this._c[c]; return !!this._c[c]; },
          contains: function (c) { return !!this._c[c]; }
        },
        querySelector: function () { return null; },
        querySelectorAll: function () { return []; },
        scrollIntoView: function () {}
      };
    }
    var __els = {};
    function __getEl(id) { if (!__els[id]) __els[id] = __mkEl(id); return __els[id]; }
    var location = { href: "http://127.0.0.1/lol/", hash: "" };
    var history = { replaceState: function (_s, _t, url) { location.hash = String(url); } };
    var document = {
      documentElement: { dataset: { theme: "dark" }, getAttribute: function () { return "ko"; } },
      body: { style: {} },
      getElementById: function (id) { return __getEl(id); },
      querySelector: function () { return null; },
      querySelectorAll: function () { return []; },
      addEventListener: function () {},
      createElement: function () { return __mkEl("_" + Math.random()); }
    };
    var window = globalThis;
    window.addEventListener = function () {};
    window.localStorage = {
      _d: {},
      getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
      setItem: function (k, v) { this._d[k] = String(v); },
      removeItem: function (k) { delete this._d[k]; }
    };
    var NXS = {
      portrait: function (o) { return '<span class="nxs" role="img" aria-label="' + (o.label || o.name) + ' 초상">' + o.name + '</span>'; },
      /* PR #33 공식 TFT 아이템 아이콘: 실제 이미지 + 실패 시 초상 타일 */
      media: function (o) { return '<span class="nxs-media" data-nxs="' + (o.id || '') + '"><img src="' + (o.src || '') + '" alt="' + (o.alt == null ? (o.name || '') : o.alt) + '"></span>'; },
      fail: function () {}
    };
    '''

    # ---------------- /lol/ ----------------
    lol_html = (ROOT / "site" / "extra" / "lol" / "index.html").read_text(encoding="utf-8")
    m_ldata = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', lol_html, re.S)
    m_lscript = next((s for s in re.findall(r"<script>(.*?)</script>", lol_html, re.S) if "function renderChampGrid" in s), None)
    if not m_ldata or not m_lscript:
        problems.append("lol: 데이터 또는 인라인 스크립트 추출 실패")
    else:
        ctx = quickjs.Context()
        ctx.eval(mock_dom)
        ctx.eval("document.getElementById('lol-data').textContent = " + json.dumps(m_ldata.group(1)) + ";")
        ctx.eval(m_lscript)
        grid = ctx.eval("document.getElementById('champ-grid').innerHTML")
        # 1) 아이템 버튼은 챔피언 선택 버튼(.cp-btn) 안이 아니라 형제
        cp_btns = re.findall(r'<button type="button" class="cp-btn"[^>]*>.*?</button>', grid, re.S)
        if len(cp_btns) != 24:
            problems.append(f"lol: 챔피언 선택 버튼 24개 추출 실패({len(cp_btns)})")
        if any("cp-item" in b or "cp-items" in b for b in cp_btns):
            problems.append("lol: 핵심 아이템 버튼이 챔피언 선택 버튼 안에 중첩됨")
        if grid.count('class="cp-item"') != 72:
            problems.append(f"lol: 핵심 아이템 버튼 72개(24명×3) 불일치({grid.count('class=\"cp-item\"')})")
        if '<div class="cp-items"' not in grid:
            problems.append("lol: 핵심 아이템 그룹이 형제 요소로 분리되지 않음")
        first_item = re.search(r'<button type="button" class="cp-item"[^>]*>', grid)
        if not first_item or "title=" in first_item.group(0) or 'type="button"' not in first_item.group(0):
            problems.append("lol: 아이템 버튼이 title 속성에 의존하거나 type=button 누락")
        for expect in ('aria-label="애쉬 핵심 아이템 크라켄 학살자 — 이름 확인"',
                       'aria-label="애쉬 핵심 아이템 무한의 대검 — 이름 확인"',
                       'aria-label="제이스 핵심 아이템 무라마나 — 이름 확인"',
                       'data-fb="크라켄 학살자"'):
            if expect not in grid:
                problems.append(f"lol: 아이템 버튼 전체 이름/대체 배지 이름 누락 — {expect}")
        if "cp-item-name" in grid:
            problems.append("lol: 선택 전인데 아이템 이름이 카드마다 상시 표시됨")
        # 2) 아이템 선택 — 선택한 카드에만 이름 표시, 챔피언 선택·모달 오작동 없음
        ctx.eval("toggleItemPeek('Ashe', '크라켄 학살자');")
        grid2 = ctx.eval("document.getElementById('champ-grid').innerHTML")
        if '<span class="cp-item-name" role="status">크라켄 학살자</span>' not in grid2:
            problems.append("lol: 아이템 선택 시 해당 카드에 전체 이름이 표시되지 않음")
        if grid2.count("cp-item-name") != 1:
            problems.append("lol: 아이템 이름이 선택한 카드 외에도 표시됨")
        if 'data-item-champ="Ashe" data-item-name="크라켄 학살자" aria-pressed="true"' not in grid2:
            problems.append("lol: 선택한 아이템 버튼 aria-pressed=true 누락")
        if ctx.eval("document.getElementById('modal').classList.contains('open')") is not False:
            problems.append("lol: 아이템 선택만으로 상세 모달이 열림")
        if "애쉬" in str(ctx.eval("document.getElementById('pick-name').textContent")):
            problems.append("lol: 아이템 선택만으로 챔피언이 선택됨")
        if ctx.eval("document.getElementById('cp-item-live').textContent") != "애쉬 크라켄 학살자":
            problems.append("lol: 아이템 선택 라이브 알림 텍스트 불일치")
        # 같은 카드의 다른 아이템 선택 시 이전 선택 해제
        ctx.eval("toggleItemPeek('Ashe', '무한의 대검');")
        grid3 = ctx.eval("document.getElementById('champ-grid').innerHTML")
        if '>무한의 대검</span>' not in grid3 or grid3.count("cp-item-name") != 1:
            problems.append("lol: 다른 아이템 선택 시 이름 교체 실패")
        ctx.eval("toggleItemPeek('Ashe', '무한의 대검');")
        grid4 = ctx.eval("document.getElementById('champ-grid').innerHTML")
        if "cp-item-name" in grid4:
            problems.append("lol: 같은 아이템 재선택 시 이름 숨김 실패")
        # 3) 기존 선택·상세 기능 회귀
        ctx.eval("pickChamp('Ashe');")
        if "애쉬" not in str(ctx.eval("document.getElementById('pick-name').textContent")):
            problems.append("lol: 아이템 버튼 추가 후 챔피언 선택 회귀")
        if 'data-pick-champ="Ashe" aria-pressed="true"' not in ctx.eval("document.getElementById('champ-grid').innerHTML"):
            problems.append("lol: 챔피언 선택 상태(aria-pressed) 반영 실패")
        ctx.eval("openModal('Ashe', null);")
        if ctx.eval("document.getElementById('modal').classList.contains('open')") is not True or "애쉬" not in ctx.eval("document.getElementById('modal-box').innerHTML"):
            problems.append("lol: 상세 모달 열기 회귀")
        ctx.eval("closeModal();")
        if ctx.eval("document.getElementById('modal').classList.contains('open')") is not False:
            problems.append("lol: 상세 모달 닫기 회귀")
        # 키보드 Tab으로 검색창을 지나칠 때 onblur가 찾는 함수가 전역에 노출돼 있어야 한다
        if ctx.eval("typeof window.closeComboSoon") != "function":
            problems.append("lol: 챔피언 검색창 onblur(closeComboSoon)가 전역에 노출되지 않아 콘솔 오류 발생")
        # 4) 중복 장착 수량·같은 첫 글자 구분 helper
        m_grp = re.search(r"(function groupItems\(names\)\s*\{.*?\n  \}\n  function itemLabel\(group\)\s*\{.*?\n  \})", lol_html, re.S)
        if not m_grp:
            problems.append("lol: groupItems/itemLabel 함수 추출 실패")
        else:
            gctx = quickjs.Context()
            gctx.eval(m_grp.group(1))
            groups = json.loads(gctx.eval("JSON.stringify(groupItems(['가고일 돌갑옷','가고일 돌갑옷','워모그의 갑옷']))"))
            if groups != [{"name": "가고일 돌갑옷", "count": 2}, {"name": "워모그의 갑옷", "count": 1}]:
                problems.append(f"lol: groupItems 중복 묶기 실패 {groups}")
            if gctx.eval("itemLabel(groupItems(['가고일 돌갑옷','가고일 돌갑옷'])[0])") != "가고일 돌갑옷 ×2":
                problems.append("lol: itemLabel 중복 수량 표기(아이템명 ×2) 실패")
            if gctx.eval("itemLabel(groupItems(['무한의 대검'])[0]) === itemLabel(groupItems(['무라마나'])[0])"):
                problems.append("lol: 같은 첫 글자 아이템이 전체 이름으로 구별되지 않음")

    # ---------------- /tft/ ----------------
    tft_html = (ROOT / "site" / "extra" / "tft" / "index.html").read_text(encoding="utf-8")
    m_tdata = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', tft_html, re.S)
    m_tscript = next((s for s in re.findall(r"<script>(.*?)</script>", tft_html, re.S) if "function renderDecks" in s), None)
    if not m_tdata or not m_tscript:
        problems.append("tft: 데이터 또는 인라인 스크립트 추출 실패")
    else:
        tctx = quickjs.Context()
        tctx.eval(mock_dom)
        tctx.eval("document.getElementById('tft-data').textContent = " + json.dumps(m_tdata.group(1)) + ";")
        tctx.eval(m_tscript)
        rows = tctx.eval("document.getElementById('deck-rows').innerHTML")
        # 1) 덱 행은 상세 버튼(.deck-hit)과 아이템 버튼(.dk-item)이 형제 (중첩 버튼 없음)
        #    19.2 메타 덱 11종 기준 (044)
        if rows.count('class="deck"') != 11 or rows.count('class="deck-hit"') != 11:
            problems.append("tft: 덱 행/상세 버튼 11개 구조 불일치")
        if '<button type="button" class="deck"' in rows:
            problems.append("tft: 덱 행 전체가 버튼으로 남아 있어 아이템 버튼이 중첩됨")
        hit_btns = re.findall(r'<button type="button" class="deck-hit"[^>]*>.*?</button>', rows, re.S)
        if len(hit_btns) != 11 or any("dk-item" in b or "<button" in b.split(">", 1)[1] for b in hit_btns):
            problems.append("tft: 상세 버튼 안에 아이템 버튼이 중첩됨")
        # 아이템 버튼: 캐리(없으면 첫 장착 유닛) 아이템 최대 3개를 중복 묶음 후 표시.
        # 049 가이드 데이터 재계산 — 11덱 모두 캐리 아이템 3개, 키아나는 정의의 손길 ×2 묶음으로 2 → 10×3+2=32
        item_total = rows.count('class="dk-item"')
        if item_total != 32:
            problems.append(f"tft: 아이템 버튼 수 불일치(중복 묶음 후 32 기대, {item_total})")
        if rows.count('data-item-deck="ashe"') != 3:
            problems.append("tft: 애쉬 덱 캐리 아이템 버튼 3개 불일치")
        first_titem = re.search(r'<button type="button" class="dk-item"[^>]*>', rows)
        if not first_titem or "title=" in first_titem.group(0):
            problems.append("tft: 아이템 버튼이 title 속성에 의존")
        # PR #33 유지: 공식 Data Dragon TFT 아이템 아이콘을 실제 <img>로 렌더
        if 'tft-item/DA_InfinityEdge.png' not in rows or 'tft-item/DA_HandOfJustice.png' not in rows:
            problems.append("tft: 공식 TFT 아이템 아이콘 이미지가 렌더되지 않음")
        # 2) 중복 장착은 수량으로 묶고(19.2에서는 키아나 정의의 손길 ×2가 유일한 중복), 전체 이름 표기
        if rows.count('data-item-deck="qiyana"') != 2 or rows.count('>×2</span>') != 1:
            problems.append("tft: 중복 장착 아이템이 수량으로 묶이지 않음")
        for expect in ('aria-label="True Damage 키아나 리롤 주요 아이템 정의의 손길 ×2 — 이름 확인"',
                       'aria-label="True Damage 키아나 리롤 주요 아이템 밤의 끝자락 — 이름 확인"',
                       '>×2</span>'):
            if expect not in rows:
                problems.append(f"tft: 중복 수량·전체 이름 표기 누락 — {expect}")
        if "dk-item-name" in rows:
            problems.append("tft: 선택 전인데 아이템 이름이 덱마다 상시 표시됨")
        # 3) 아이템 선택 — 그 덱 행에만 이름 표시, 덱 상세 모달 오작동 없음
        tctx.eval("toggleDeckItem('qiyana', '정의의 손길');")
        rows2 = tctx.eval("document.getElementById('deck-rows').innerHTML")
        if '<span class="dk-item-name" role="status">정의의 손길 ×2</span>' not in rows2:
            problems.append("tft: 중복 아이템 선택 시 '정의의 손길 ×2' 표시 실패")
        if rows2.count("dk-item-name") != 1:
            problems.append("tft: 아이템 이름이 선택한 덱 외에도 표시됨")
        if 'data-item-deck="qiyana" data-item-name="정의의 손길" aria-pressed="true"' not in rows2:
            problems.append("tft: 선택한 아이템 버튼 aria-pressed=true 누락")
        if tctx.eval("document.getElementById('modal').classList.contains('open')") is not False:
            problems.append("tft: 아이템 선택만으로 덱 상세 모달이 열림")
        if tctx.eval("document.getElementById('deck-item-live').textContent") != "True Damage 키아나 리롤 정의의 손길 ×2":
            problems.append("tft: 아이템 선택 라이브 알림 텍스트 불일치")
        # 다른 덱(비에고)의 아이템 선택 시 이전 선택이 교체되고 전체 이름으로 구분됨
        tctx.eval("toggleDeckItem('viego', '밤의 끝자락');")
        rows3 = tctx.eval("document.getElementById('deck-rows').innerHTML")
        if '>밤의 끝자락</span>' not in rows3 or rows3.count("dk-item-name") != 1:
            problems.append("tft: 다른 덱 아이템 선택 시 이름 교체 실패")
        tctx.eval("toggleDeckItem('viego', '밤의 끝자락');")
        if "dk-item-name" in tctx.eval("document.getElementById('deck-rows').innerHTML"):
            problems.append("tft: 같은 아이템 재선택 시 이름 숨김 실패")
        # 4) 기존 덱 상세 모달 회귀
        tctx.eval("openDeck('jax');")
        if tctx.eval("document.getElementById('modal').classList.contains('open')") is not True or "잭스 슬로우 롤" not in tctx.eval("document.getElementById('modal-box').innerHTML"):
            problems.append("tft: 덱 상세 모달 열기 회귀")
        tctx.eval("closeModal();")
        if tctx.eval("document.getElementById('modal').classList.contains('open')") is not False:
            problems.append("tft: 덱 상세 모달 닫기 회귀")

    print(f"[js] 업무 024-A LoL·TFT 핵심 아이템 이름 확인 — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_personal_patterns_045a() -> int:
    """045-A — 검색 패널 개인화(search.js)와 메가메뉴 내 게임 행(chrome.js)의 순수 함수.

    즐겨찾기 먼저, 최근 방문 다음, 주소 중복 제거, 상한(개인 5·패널 8 / 메가 6),
    지금 페이지 제외(메가), 기록이 없으면 기본 추천 그대로인지 확인합니다.
    """
    problems = []

    # search.js personalEntries
    ctx = quickjs.Context()
    ctx.eval(PRELUDE)
    ctx.eval((JS / "search.js").read_text(encoding="utf-8"))
    favs = [
        {"slug": "lol", "name": "리그 오브 레전드", "url": "/lol/", "color": "#c89b3c", "img": ""},
        {"slug": "wuwa", "name": "명조", "url": "/wuwa/", "color": "", "img": ""},
    ]
    visited = [
        {"slug": "lol", "title": "리그 오브 레전드", "url": "/lol/#tab-augments"},
        {"slug": "tft", "title": "전략적 팀 전투", "url": "/tft/"},
        {"slug": "bad", "title": "", "url": "/bad/"},
        {"slug": "nourl", "title": "주소 없음", "url": ""},
    ]
    fallback = [
        {"kind": "game", "title": "명조", "url": "/wuwa/", "badge": "게임", "cat": "game"},
        {"kind": "game", "title": "원신", "url": "/genshin/", "badge": "게임", "cat": "game"},
    ]
    raw = ctx.eval(
        "JSON.stringify(__MIRSEARCH__.personalEntries(%s, %s, %s, '내 게임', '최근 방문'))"
        % (json.dumps(favs, ensure_ascii=False), json.dumps(visited, ensure_ascii=False),
           json.dumps(fallback, ensure_ascii=False))
    )
    panel = json.loads(raw)
    urls = [item["url"] for item in panel]
    if urls[:3] != ["/lol/", "/wuwa/", "/tft/"]:
        problems.append(f"검색 패널 순서 오류(즐겨찾기→최근 방문): {urls}")
    if panel[0].get("badge") != "내 게임" or panel[2].get("badge") != "최근 방문":
        problems.append(f"검색 패널 배지 오류: {[item.get('badge') for item in panel]}")
    if urls.count("/wuwa/") != 1 or "/genshin/" not in urls:
        problems.append(f"검색 패널 중복 제거·기본 추천 채움 오류: {urls}")
    if any(item["url"] in ("/bad/", "") for item in panel):
        problems.append(f"검색 패널에 이름·주소 없는 항목 포함: {urls}")
    empty_raw = ctx.eval(
        "JSON.stringify(__MIRSEARCH__.personalEntries([], [], %s, '내 게임', '최근 방문'))"
        % json.dumps(fallback, ensure_ascii=False)
    )
    if [item["url"] for item in json.loads(empty_raw)] != ["/wuwa/", "/genshin/"]:
        problems.append("기록이 없을 때 기본 추천이 그대로 나오지 않음")
    many = [{"slug": f"g{i}", "name": f"게임{i}", "url": f"/g{i}/"} for i in range(9)]
    capped = json.loads(ctx.eval(
        "JSON.stringify(__MIRSEARCH__.personalEntries(%s, [], %s, '내 게임', '최근 방문'))"
        % (json.dumps(many, ensure_ascii=False), json.dumps(fallback, ensure_ascii=False))
    ))
    if len(capped) != 7 or capped[5]["url"] != "/wuwa/":
        problems.append(f"개인 항목 상한 5 + 기본 추천 채움 오류: {[i['url'] for i in capped]}")

    # chrome.js mineItems
    cctx = quickjs.Context()
    cctx.eval("""
    var window = globalThis;
    window.localStorage = { getItem: function () { return null; },
      setItem: function () {}, removeItem: function () {} };
    var document = { body: { hasAttribute: function () { return true; } },
      querySelector: function () { return null; },
      querySelectorAll: function () { return []; }, addEventListener: function () {} };
    var location = { hash: "", pathname: "/tft/" };
    """)
    cctx.eval((JS / "chrome.js").read_text(encoding="utf-8"))
    mine = json.loads(cctx.eval(
        "JSON.stringify(__NXMEGA__.mineItems(%s, %s, '/tft/'))"
        % (json.dumps(favs, ensure_ascii=False), json.dumps(visited, ensure_ascii=False))
    ))
    mine_urls = [item["url"] for item in mine]
    if mine_urls != ["/lol/", "/wuwa/"]:
        problems.append(f"메가메뉴 항목 오류(현재 페이지 /tft/ 제외 기대): {mine_urls}")
    if [item["kind"] for item in mine] != ["fav", "fav"]:
        problems.append(f"메가메뉴 종류 표시 오류: {[item['kind'] for item in mine]}")
    none_mine = json.loads(cctx.eval("JSON.stringify(__NXMEGA__.mineItems([], [], '/'))"))
    if none_mine:
        problems.append(f"기록이 없는데 메가메뉴 항목이 나옴: {none_mine}")

    print(f"[js] 045-A 개인화 패턴 — 검색 패널 {len(panel)}건 · 메가메뉴 {len(mine)}건 확인")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1



def run_arc_hub_050() -> int:
    """050 ARC 허브: 한줄 설명·장갑 효과성·핵심 스펙·가이드 탭·빠른 진입 회귀.

    상세 검사는 tests/050/arc-hub/arc-hub.test.js (node) 가 맡고, 여기서는
    CI 게이트에서 같은 계약의 핵심만 확인합니다.
    """
    problems = []
    arc = (ROOT / "site" / "extra" / "arc-raiders" / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script id="arc-data" type="application/json">(.*?)</script>', arc, re.S)
    weapons = json.loads(m.group(1))["weapons"] if m else []
    if len(weapons) != 26 or not all(10 <= len(w.get("one", "")) <= 60 for w in weapons):
        problems.append("050 무기 26종 한줄 설명(one) 누락·길이 이상")
    armor_of = {"light": "lo", "shotgun": "lo", "medium": "mid",
                "heavy": "hi", "energy": "hi", "launcher": "hi"}
    for ammo, armor in armor_of.items():
        if not re.search(ammo + r":\s+\{[^}]*armor: '" + armor + "'", arc):
            problems.append(f"050 탄약 {ammo} 장갑 효과성 {armor} 누락")
    for needle in ("장갑에 매우 효과적", "장갑에 다소 효과적", "장갑에 약함",
                   'class="wdesc"', "armorBadge(w)", "slotText(w)", "ammoSpec(w)",
                   'id="f-armor"', "function setArmor", "['장갑 효과성'", "['탄약 무게'",
                   'id="tab-guide"', 'id="view-guide"', "['weapons', 'planner', 'maps', 'guide']",
                   'id="guide-beginner"', 'id="guide-loadouts"', 'id="guide-farming"',
                   'id="guide-extract"', "function applyPreset", "window.applyPreset = applyPreset",
                   'href="#weapons-table"', 'href="#planner-form"', 'href="#maps-list"',
                   'href="#guide-beginner"', "var ANCHOR_TAB", "function routeHash",
                   "무기 자체 무게는 위키 표에 없어 표시하지 않고"):
        if needle not in arc:
            problems.append(f"050 ARC 허브 누락: {needle}")
    for key in ("solo", "farming", "pvp", "arc"):
        if f"applyPreset('{key}')" not in arc:
            problems.append(f"050 가이드 프리셋 버튼 누락: {key}")
    build = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    if '("hub.arc-raiders.mod.guide", "#tab-guide")' not in build:
        problems.append("050 build.py 가이드 모듈 등록 누락")
    i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]
    guide_key = i18n.get("hub.arc-raiders.mod.guide", {})
    if not all(guide_key.get(lang) for lang in ("ko", "en", "zh-Hant")):
        problems.append("050 i18n 가이드 모듈 3언어 누락")
    apps = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
    if not any(t.get("href") == "#tab-guide" for t in apps["arc-raiders"]["tools"]):
        problems.append("050 apps.json 가이드 도구 등록 누락")
    if re.search(r'<script[^>]*src="[^"]*arc-hub-images\.js', arc):
        problems.append("050 허브 이미지 지연 로딩 깨짐(초기 script 태그)")
    print(f"[js] 050 ARC 허브 — 무기 {len(weapons)}종 한줄 설명·장갑 효과성·가이드·빠른 진입 확인")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_lol_tft_party_062() -> int:
    """062 LoL·TFT '같이 할 사람 찾기' 공통 카드 확장.

    · 공통 엔진(nexa-party-finder.js + nexa-party-finder.css)을 두 허브가 공유
    · 게임별 선택지(목적·필요 인원)만 교체, 시작·음성·문구 조립·30분 만료·복사 흐름은 공통
    · 개인 ID 입력·노출 없음 · 44px 이상 칩 · 48px 복사 버튼 · 테마 변수 · 글자 하한 11.5px
    · ARC Raiders(PR #99) 파일은 건드리지 않음
    """
    from datetime import datetime, timezone

    problems: list[str] = []
    js_path = ROOT / "site" / "static" / "js" / "nexa-party-finder.js"
    css_path = ROOT / "site" / "static" / "css" / "nexa-party-finder.css"
    if not js_path.is_file():
        problems.append("062 공통 엔진 site/static/js/nexa-party-finder.js 없음")
    if not css_path.is_file():
        problems.append("062 공통 스타일 site/static/css/nexa-party-finder.css 없음")
    if problems:
        for problem in problems:
            print(f"[js] 실패: {problem}", file=sys.stderr)
        return 1
    js_src = js_path.read_text(encoding="utf-8")
    css_src = css_path.read_text(encoding="utf-8")

    # ---------------- 공통 CSS 계약 ----------------
    chip_css = re.search(r"\.pf-chip\s*\{([^}]*)\}", css_src)
    if not chip_css or "min-height: 44px" not in chip_css.group(1):
        problems.append("062 파티 칩 터치 최소 44px 누락")
    copy_css = re.search(r"\.pf-copy\s*\{([^}]*)\}", css_src)
    if not copy_css or "min-height: 48px" not in copy_css.group(1):
        problems.append("062 복사 버튼 높이 48px 누락")
    for size in re.findall(r"font-size\s*:\s*([0-9.]+)px", css_src):
        if float(size) < 11.5:
            problems.append(f"062 파티 카드 글자 하한 미달: {size}px")
    for v in ("var(--panel)", "var(--panel-2)", "var(--text)", "var(--text-2)", "var(--text-3)",
              "var(--gold-2)", "var(--line-2)", "var(--red)", "var(--teal, var(--cyan))"):
        if v not in css_src:
            problems.append(f"062 파티 카드 테마 변수 누락: {v}")
    if 'html[data-theme="light"]' not in css_src:
        problems.append("062 라이트 테마 대응 규칙 누락")
    if "prefers-reduced-motion" not in css_src:
        problems.append("062 모션 최소화 규칙 누락")

    # ---------------- 정적 계약 (LoL·TFT 공통 카드) ----------------
    hubs = {
        "lol": {
            "file": ROOT / "site" / "extra" / "lol" / "index.html",
            "prefix": "[LoL]",
            "purpose": ["솔랭·듀오", "자랭", "칼바람·증바람", "일반·신속대전"],
            "size": ["+1명 (듀오)", "+2명 (3인)", "+4명 (5인 풀파)"],
            "default": ("solo", "duo"),
        },
        "tft": {
            "file": ROOT / "site" / "extra" / "tft" / "index.html",
            "prefix": "[TFT]",
            "purpose": ["더블 업", "일반 파티", "랭크·수다", "증강·덱 연습"],
            "size": ["+1명 (더블업)", "+2~3명", "+4명+"],
            "default": ("doubleup", "duo"),
        },
    }
    shared = ["지금 바로", "오늘 저녁", "시간 조율", "음성 ON", "핑·채팅만", "상관없음"]
    configs = {}
    for slug, info in hubs.items():
        html = info["file"].read_text(encoding="utf-8")
        for needle in ('id="party-finder"', 'class="nx-card pf-card"', 'id="pf-opts"',
                       'id="party-preview"', 'id="party-copy"', 'id="party-status"', 'id="party-timer"',
                       'aria-live="polite"', '개인 ID 없이', 'aria-pressed', 'id="party-finder-config"',
                       'assets/js/nexa-party-finder.js?v={{BUILD_ID}}',
                       'assets/css/nexa-party-finder.css?v={{BUILD_ID}}'):
            if needle not in html:
                problems.append(f"062 {slug} 파티 카드 누락: {needle}")
        if 'onclick="copyParty()"' in html:
            problems.append(f"062 {slug} 복사 버튼이 공통 엔진 리스너 대신 인라인 onclick 사용")
        if 'id="party-finder"' in html and 'nx-layout' in html:
            if html.index('id="party-finder"') > html.index('<div class="nx-shell nx-layout">'):
                problems.append(f"062 {slug} 파티 카드가 본문 레이아웃 뒤에 있음(허브 상단 아님)")
        card_html = ""
        if 'id="party-finder"' in html:
            card_html = html.split('id="party-finder"', 1)[1].split("</section>", 1)[0]
            if re.search(r"<(?:input|textarea)\b", card_html, re.I):
                problems.append(f"062 {slug} 파티 카드에 개인 ID 입력 필드가 있음")
            if re.search(r"(?:discord\.gg|discord\.com|@)", card_html, re.I):
                problems.append(f"062 {slug} 파티 카드에 외부 계정·식별자 요소가 있음")
        m_cfg = re.search(r'<script id="party-finder-config" type="application/json">(.*?)</script>', html, re.S)
        if not m_cfg:
            problems.append(f"062 {slug} 파티 설정 JSON 없음")
            continue
        try:
            cfg = json.loads(m_cfg.group(1))
        except json.JSONDecodeError as exc:
            problems.append(f"062 {slug} 파티 설정 JSON 오류: {exc}")
            continue
        configs[slug] = cfg
        if re.search(r"riot\s*id|소환사명|닉네임|discord|#[a-z0-9]{2,5}\b", m_cfg.group(1), re.I):
            problems.append(f"062 {slug} 파티 설정에 개인 식별자 문구가 있음")
        if cfg.get("prefix") != info["prefix"]:
            problems.append(f"062 {slug} 문구 접두어 불일치: {cfg.get('prefix')!r}")
        gmap = {g["key"]: g for g in cfg.get("groups", [])}
        if list(gmap.keys()) != ["purpose", "size", "start", "voice"]:
            problems.append(f"062 {slug} 선택 그룹 구성이 공통(목적·인원·시작·음성)과 다름: {list(gmap.keys())}")
            continue
        if [o["label"] for o in gmap["purpose"]["options"]] != info["purpose"]:
            problems.append(f"062 {slug} 목적 선택지 불일치: {[o['label'] for o in gmap['purpose']['options']]}")
        if [o["label"] for o in gmap["size"]["options"]] != info["size"]:
            problems.append(f"062 {slug} 인원 선택지 불일치: {[o['label'] for o in gmap['size']['options']]}")
        if [o["label"] for o in gmap["start"]["options"]] != shared[:3]:
            problems.append(f"062 {slug} 시작 선택지 불일치: {[o['label'] for o in gmap['start']['options']]}")
        if gmap["start"].get("kind") != "start" or not any(o.get("now") for o in gmap["start"]["options"]):
            problems.append(f"062 {slug} '지금 바로' 시작 그룹 표시 누락")
        if [o["label"] for o in gmap["voice"]["options"]] != shared[3:]:
            problems.append(f"062 {slug} 음성 선택지 불일치: {[o['label'] for o in gmap['voice']['options']]}")
        if cfg.get("defaults", {}).get("purpose") != info["default"][0] or cfg.get("defaults", {}).get("size") != info["default"][1]:
            problems.append(f"062 {slug} 기본 선택값 불일치: {cfg.get('defaults')}")
    if configs.get("lol", {}).get("groups") == configs.get("tft", {}).get("groups"):
        problems.append("062 LoL·TFT 게임별 선택지가 같음(게임 특성 반영 안 됨)")

    # ---------------- 런타임(quickjs) — 허브별 공통 엔진 실행 ----------------
    fixed = int(datetime(2026, 12, 21, 2, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)  # 11:00 KST
    tail = "\n같이 하실 분 구해요. 관심 있으면 댓글이나 답글로 알려 주세요."
    for slug, info in hubs.items():
        cfg = configs.get(slug)
        if not cfg:
            continue
        cfg_json = json.dumps(cfg, ensure_ascii=False)
        setup = f"""
        {PRELUDE}
        window.__now = {fixed};
        Date.now = function () {{ return window.__now; }};
        var __cfg = __mkEl("party-finder-config", "");
        __cfg.textContent = {json.dumps(cfg_json)};
        [ "party-finder", "pf-opts", "party-preview", "party-copy", "party-status", "party-timer" ].forEach(function (id) {{ __mkEl(id, ""); }});
        document.body = {{ appendChild: function () {{}}, removeChild: function () {{}} }};
        var navigator = {{ clipboard: {{ writeText: function (t) {{
          window.__copied = t;
          return {{ then: function (ok) {{ ok(); }} }};
        }} }} }};
        function __grp(key) {{
          var gs = document.getElementById("pf-opts").children;
          for (var i = 0; i < gs.length; i++) {{ if (gs[i].getAttribute("data-group") === key) return gs[i]; }}
          return null;
        }}
        function __chips(group) {{ var g = __grp(group); return g ? g.children[1].children : []; }}
        function __click(group, id) {{
          var list = __chips(group);
          for (var i = 0; i < list.length; i++) {{
            if (list[i].getAttribute("data-id") === String(id)) {{ list[i]._h.click(); return true; }}
          }}
          return false;
        }}
        function __pressed(group, id) {{
          var list = __chips(group);
          for (var i = 0; i < list.length; i++) {{
            if (list[i].getAttribute("data-id") === String(id))
              return list[i].getAttribute("aria-pressed") === "true";
          }}
          return null;
        }}
        """
        ctx = quickjs.Context()
        ctx.eval(setup)
        ctx.eval(js_src)

        def ev(js):
            return ctx.eval(js)

        def preview():
            return ev("document.getElementById('party-preview').textContent")

        # 그룹 라벨·칩 렌더링
        labels = json.loads(ev("JSON.stringify(['purpose','size','start','voice'].map(function(k){var g=__grp(k);return g?g.children[0].textContent:null;}))"))
        if labels != ["목적", "필요 인원", "시작", "음성"]:
            problems.append(f"062 {slug} 그룹 라벨 불일치: {labels}")
        for grp, exp in (("purpose", info["purpose"]), ("size", info["size"]),
                         ("start", shared[:3]), ("voice", shared[3:])):
            got = json.loads(ev(f"JSON.stringify(__chips('{grp}').map(function(b){{return b.textContent;}}))"))
            if got != exp:
                problems.append(f"062 {slug} {grp} 칩 불일치: {got} vs {exp}")
            for g_attr in json.loads(ev(f"JSON.stringify(__chips('{grp}').map(function(b){{return b.getAttribute('data-group');}}))")):
                if g_attr != grp:
                    problems.append(f"062 {slug} {grp} 칩 data-group 불일치: {g_attr}")
        if ev("document.getElementById('party-timer').hidden") is not False:
            problems.append(f"062 {slug} '지금 바로' 기본 선택 시 타이머가 보이지 않음")

        def phrase(purpose_label, size_label, start_label, voice_label="음성 ON"):
            return f"{info['prefix']} {purpose_label} · {size_label} · {start_label} · {voice_label}" + tail

        default_text = phrase(info["purpose"][0], info["size"][0], "지금 바로 (11:30 만료 · 30분)")
        if preview() != default_text:
            problems.append(f"062 {slug} 기본 모집 문구 불일치: {preview()!r}")
        if ev("document.getElementById('party-timer').textContent") != "30:00 남음 · 11:30 만료":
            problems.append(f"062 {slug} 기본 만료 표시 불일치: {ev('document.getElementById(\"party-timer\").textContent')!r}")
        if not (ev(f"__pressed('purpose', '{info['default'][0]}')") is True and ev("__pressed('start', 'now')") is True):
            problems.append(f"062 {slug} 기본 선택 칩 aria-pressed 아님")

        # 조합 1: 목적 2번째 · 인원 2번째 · 오늘 저녁 · 핑·채팅만
        p2_id = json.loads(ev("JSON.stringify(__partyConfig.groups[0].options[1].id)"))
        s2_id = json.loads(ev("JSON.stringify(__partyConfig.groups[1].options[1].id)"))
        for g, i in (("purpose", p2_id), ("size", s2_id), ("start", "evening"), ("voice", "ping")):
            if ev(f"__click('{g}', '{i}')") is not True:
                problems.append(f"062 {slug} 칩 클릭 실패: {g}={i}")
        combo1 = phrase(info["purpose"][1], info["size"][1], "오늘 저녁", "핑·채팅만")
        if preview() != combo1:
            problems.append(f"062 {slug} 조합1 문구 불일치: {preview()!r}")
        if ev("document.getElementById('party-timer').hidden") is not True:
            problems.append(f"062 {slug} '지금 바로' 외 선택 시 타이머가 숨겨지지 않음")
        if ev(f"__pressed('purpose', '{p2_id}')") is not True or ev(f"__pressed('purpose', '{info['default'][0]}')") is not False:
            problems.append(f"062 {slug} 선택 변경 aria-pressed 불일치")

        # 조합 2: 마지막 목적 · 마지막 인원 · 시간 조율 · 상관없음
        p_last = json.loads(ev("JSON.stringify(__partyConfig.groups[0].options.slice(-1)[0].id)"))
        s_last = json.loads(ev("JSON.stringify(__partyConfig.groups[1].options.slice(-1)[0].id)"))
        for g, i in (("purpose", p_last), ("size", s_last), ("start", "flex"), ("voice", "any")):
            ev(f"__click('{g}', '{i}')")
        combo2 = phrase(info["purpose"][-1], info["size"][-1], "시간 조율", "상관없음")
        if preview() != combo2:
            problems.append(f"062 {slug} 조합2 문구 불일치: {preview()!r}")

        # 조합 3: '지금 바로' → 30분 만료·1초 카운트다운·만료·재선택 갱신
        ev("__click('start', 'now')")
        now_phrase = f"{info['prefix']} {info['purpose'][-1]} · {info['size'][-1]} · 지금 바로 (11:30 만료 · 30분) · 상관없음"
        if not preview().startswith(now_phrase):
            problems.append(f"062 {slug} '지금 바로' 문구 불일치: {preview()!r}")
        ev(f"window.__now = {fixed} + 10 * 60 * 1000 + 1000; tickParty();")
        timer1 = ev("document.getElementById('party-timer').textContent")
        if timer1 != "19:59 남음 · 11:30 만료":
            problems.append(f"062 {slug} 카운트다운 불일치: {timer1!r}")
        if "(11:30 만료 · 30분)" not in preview():
            problems.append(f"062 {slug} 만료 전 문구가 바뀜")
        ev(f"window.__now = {fixed} + 31 * 60 * 1000; tickParty();")
        if "지금 바로 (만료됨)" not in preview():
            problems.append(f"062 {slug} 30분 뒤 만료 문구 불일치: {preview()!r}")
        timer2 = ev("document.getElementById('party-timer').textContent")
        if "만료됨" not in timer2 or "is-expired" not in ev("document.getElementById('party-timer').className"):
            problems.append(f"062 {slug} 만료 타이머 표시 불일치: {timer2!r}")
        ev("__click('start', 'now')")
        if "(12:01 만료 · 30분)" not in preview() or ev("document.getElementById('party-timer').textContent") != "30:00 남음 · 12:01 만료":
            problems.append(f"062 {slug} '지금 바로' 재선택 30분 갱신 실패: {preview()!r} / {ev('document.getElementById(\"party-timer\").textContent')!r}")

        # 알 수 없는 그룹·값은 무시
        before = preview()
        ev("pickParty('unknown', 'x'); pickParty('size', 'nope');")
        if preview() != before:
            problems.append(f"062 {slug} 알 수 없는 선택값이 상태를 바꿈")

        # 개인 ID 미노출
        for text in (default_text, combo1, combo2, preview()):
            if re.search(r"@|\bID\b|닉네임|소환사명|Riot\s*ID|discord|https?://", text, re.I):
                problems.append(f"062 {slug} 모집 문구에 개인 식별자·링크 노출: {text!r}")

        # 복사 동작 + 피드백 (Clipboard API)
        ev("window.__copied = ''; copyParty();")
        if ev("window.__copied") != preview():
            problems.append(f"062 {slug} 복사된 문구가 미리보기와 다름: {ev('window.__copied')!r}")
        if ev("document.getElementById('party-copy').textContent") != "복사됨 ✓":
            problems.append(f"062 {slug} 복사 버튼 피드백 불일치: {ev('document.getElementById(\"party-copy\").textContent')!r}")
        if "복사했어요" not in ev("document.getElementById('party-status').textContent"):
            problems.append(f"062 {slug} 복사 완료 상태 메시지 누락")
        if "is-copied" not in ev("document.getElementById('party-copy').className"):
            problems.append(f"062 {slug} 복사 완료 버튼 스타일 클래스 누락")

        # execCommand 폴백 (클립보드 API 없음)
        fb_setup = f"""
        {PRELUDE}
        window.__now = {fixed};
        Date.now = function () {{ return window.__now; }};
        var __cfg = __mkEl("party-finder-config", "");
        __cfg.textContent = {json.dumps(cfg_json)};
        [ "party-finder", "pf-opts", "party-preview", "party-copy", "party-status", "party-timer" ].forEach(function (id) {{ __mkEl(id, ""); }});
        document.body = {{ appendChild: function (el) {{ window.__ta = el; }}, removeChild: function () {{}} }};
        var __origCreate = document.createElement;
        document.createElement = function (tag) {{
          var e = __origCreate(tag);
          e.select = function () {{}};
          e.setSelectionRange = function () {{}};
          return e;
        }};
        document.execCommand = function (cmd) {{ window.__execCmd = cmd; return true; }};
        """
        ctx2 = quickjs.Context()
        ctx2.eval(fb_setup)
        ctx2.eval(js_src)
        ctx2.eval("window.__ta = null; copyParty();")
        if ctx2.eval("window.__execCmd") != "copy":
            problems.append(f"062 {slug} execCommand 폴백이 호출되지 않음")
        if ctx2.eval("window.__ta && window.__ta.value") != ctx2.eval("document.getElementById('party-preview').textContent"):
            problems.append(f"062 {slug} execCommand 폴백이 미리보기 문구를 복사하지 않음")
        if ctx2.eval("document.getElementById('party-copy').textContent") != "복사됨 ✓":
            problems.append(f"062 {slug} 폴백 복사 피드백 불일치")

        print(f"[js] 062 {slug} 같이 할 사람 찾기 — 선택지 {len(info['purpose'])}·{len(info['size'])}·3·3 · 30분 만료 · 복사(API/폴백) 확인")

    print("[js] 062 LoL·TFT 공통 파티 카드 — 공통 엔진 공유·게임별 선택지·개인 ID 미노출 확인")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_guide_hubs_052b() -> int:
    """052-B 명조·원신·스타레일 초보 가이드 탭 회귀.

    각 허브에 시작 순서·첫 주·파티/빌드·루틴 동선 카드와 출처 링크가 있고,
    가이드에서 기존 파티 빌더·루틴 체크·코드 탭으로 이동할 수 있으며,
    기존 쿠폰/루틴 패널이 그대로 남아 있는지 확인합니다.
    """
    problems = []
    hubs = {
        "wuwa": ("routine", "tower"),
        "genshin": ("codes", "reactions"),
        "starrail": ("codes", "endgame"),
    }
    for slug, (routine_tab, builder_tab) in hubs.items():
        html = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
        for needle in ('data-tab="guide"', 'id="tab-guide"', 'id="panel-guide"',
                       "초보 가이드 · 시작 순서", "첫 주 할 일", "추천 파티 · 빌드 요약",
                       "일일 · 주간 루틴 동선", "출처 — 공개 초보·루틴 가이드",
                       f"switchTab('{routine_tab}')", f"switchTab('{builder_tab}')",
                       'id="panel-codes"', 'id="routine-list"', 'id="code-active"'):
            if needle not in html:
                problems.append(f"052-B {slug} 허브 누락: {needle}")
        if html.count('id="panel-guide"') != 1 or html.count('id="tab-guide"') != 1:
            problems.append(f"052-B {slug} 가이드 탭/패널 중복")
        if '"guide"' not in html and "'guide'" not in html and 'hash === "guide"' not in html:
            problems.append(f"052-B {slug} 가이드 탭 해시 등록 누락")
    print("[js] 052-B 명조·원신·스타레일 초보 가이드 탭 — 시작 순서·첫 주·파티/빌드·루틴 동선·출처 확인")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1



def run_guide_hubs_060d() -> int:
    """060-D LoL·TFT·포켓몬 초보 가이드 탭 회귀.

    가이드 없던 3허브에 시작 순서·첫 주/첫 판·추천 빌드/파티·팁 카드와
    출처 링크가 있고, 가이드에서 기존 탭으로 이동할 수 있으며,
    build.py mods·apps.json 도구·i18n 3언어 등록이 동기화됐는지 확인합니다.
    """
    problems = []
    hubs = {
        "lol": ("mayhem", "첫 주 할 일", "추천 빌드 방향"),
        "tft": ("decks", "첫 판 흐름", "추천 덱 방향"),
        "pokemon": ("rank", "첫 주 할 일", "추천 파티 구성"),
    }
    build = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    apps = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
    i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]
    for slug, (main_tab, week_title, build_title) in hubs.items():
        html = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
        for needle in ('id="tab-guide"', 'id="view-guide"', "초보 가이드 · 시작 순서",
                       week_title, build_title, "실전 팁",
                       "출처 — 공개 정보를 참고해 자체 문장으로 정리했습니다",
                       f"setTab('{main_tab}')", "'guide'"):
            if needle not in html:
                problems.append(f"060-D {slug} 허브 누락: {needle}")
        if html.count('id="view-guide"') != 1 or html.count('id="tab-guide"') != 1:
            problems.append(f"060-D {slug} 가이드 탭/패널 중복")
        # 062-D tft + 063-D lol·pokemon 실수 카드 4장 → 20장, 064-E 10분 루틴 3장 → 23장
        expected_cards = 23
        if html.count('class="gd-tip"') != expected_cards:
            problems.append(f"060-D {slug} 가이드 카드 {expected_cards}장 아님: {html.count(chr(34)+'gd-tip')}")
        if f'("hub.{slug}.mod.guide", "#tab-guide")' not in build:
            problems.append(f"060-D {slug} build.py 가이드 모듈 등록 누락")
        tools = apps[slug]["tools"]
        if not any(t.get("href") == "#tab-guide" and t.get("cat") == "guide"
                   and t["label"].get("ko") and t["label"].get("en")
                   and t["label"].get("zh-Hant") for t in tools):
            problems.append(f"060-D {slug} apps.json 가이드 도구 등록 누락")
        entry = i18n.get(f"hub.{slug}.mod.guide") or {}
        if not all(entry.get(lang) for lang in ("ko", "en", "zh-Hant")):
            problems.append(f"060-D {slug} i18n 가이드 3언어 누락")
    print("[js] 060-D LoL·TFT·포켓몬 초보 가이드 탭 — 카드 23장·출처·등록 동기화 확인")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_lol_hub_052a() -> int:
    """052-A LoL 허브: 역할·티어 필터/정렬 공유, 상세 룬·카운터, 딥링크, 솔로·증강 연계. (074-B 증바람 포지션 제거·전체 챔피언 목록)"""
    problems: list[str] = []
    lol_html = (ROOT / "site" / "extra" / "lol" / "index.html").read_text(encoding="utf-8")
    m_data = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', lol_html, re.S)
    m_script = next((x for x in re.findall(r"<script>(.*?)</script>", lol_html, re.S)
                     if "function renderChampGrid" in x), None)
    if not m_data or not m_script:
        print("[js] 052-A LoL 허브 — 데이터/스크립트 추출 실패", file=sys.stderr)
        return 1
    data = json.loads(m_data.group(1))
    ids = {c["id"] for c in data["champs"]}
    if len(data["champs"]) != 24:
        problems.append("052-A 챔피언 24명 유지 실패(067-A 확장)")
    for c in data["champs"]:
        if not (c.get("runes") or {}).get("key") or not c.get("summoners"):
            problems.append(f"052-A {c['id']} 룬/소환사 주문 누락")
        for kind in ("hard", "easy"):
            rows = (c.get("counters") or {}).get(kind) or []
            if len(rows) != 3 or any(r["id"] not in ids or r["id"] == c["id"] or not r.get("why") for r in rows):
                problems.append(f"052-A {c['id']} 카운터 {kind} 3종·근거 이상")
    for needle in ('id="role-filters"', 'id="tier-filters"', 'id="filter-reset"',
                   'id="b074-all-grid"', 'data-074b="all-champs"',
                   'id="aug-cat-filters"', 'id="aug-sort"', 'id="solo-q"', 'id="solo-sort"',
                   "function filteredChamps", "function counterRowsHtml", "function useAugInCompare",
                   "function currentHash", "min-height: 44px", ".cp-item { width: 44px; height: 44px; }",
                   "실경기 승률·표본 아님"):
        if needle not in lol_html:
            problems.append(f"052-A LoL 허브 누락: {needle}")
    # 074-B: 증바람 포지션 표/필터·선픽 카드·'보정 미확인' 화면 표기 제거 (솔로 포지션은 유지)
    for gone in ('id="pos-filters"', 'id="b070-matrix"', "포지션 × 티어", "선픽 안전",
                 ">보정 미확인<", "챔피언 · 포지션"):
        if gone in lol_html:
            problems.append(f"074-B 증바람 잔존 표기: {gone}")
    if 'data-solo-pos="top"' not in lol_html:
        problems.append("074-B 솔로 포지션 필터가 사라짐")

    mock = r"""
    function __mkEl(id) {
      return {
        id: id, textContent: "", innerHTML: "", value: "", hidden: false,
        style: {}, dataset: {}, _attrs: {}, _listeners: {}, focused: false, tabIndex: 0,
        setAttribute: function (k, v) { this._attrs[k] = String(v); if (k === "hidden") this.hidden = true; },
        getAttribute: function (k) { return this._attrs[k] === undefined ? null : this._attrs[k]; },
        removeAttribute: function (k) { delete this._attrs[k]; },
        addEventListener: function (t, fn) { (this._listeners[t] = this._listeners[t] || []).push(fn); },
        focus: function () { this.focused = true; },
        classList: { _c: {}, add: function (c) { this._c[c] = true; },
          remove: function (c) { delete this._c[c]; },
          contains: function (c) { return !!this._c[c]; } },
        querySelector: function () { return null; },
        querySelectorAll: function () { return []; },
        scrollIntoView: function () {}
      };
    }
    var __els = {};
    function __getEl(id) { if (!__els[id]) __els[id] = __mkEl(id); return __els[id]; }
    var location = { href: "http://127.0.0.1/lol/", hash: __HASH__ };
    var history = { replaceState: function (_s, _t, url) { location.hash = String(url); } };
    var document = {
      documentElement: { dataset: { theme: "dark" } },
      body: { style: {}, contains: function () { return false; } },
      getElementById: function (id) { return __getEl(id); },
      querySelector: function () { return null; },
      querySelectorAll: function () { return []; },
      addEventListener: function () {},
      createElement: function () { return __mkEl("_" + Math.random()); }
    };
    var window = globalThis;
    window.addEventListener = function () {};
    window.localStorage = { getItem: function () { return null; }, setItem: function () {} };
    var setTimeout = function () { return 0; };
    var clearTimeout = function () {};
    """

    def make_ctx(hash_value=""):
        ctx = quickjs.Context()
        ctx.eval(mock.replace("__HASH__", json.dumps(hash_value)))
        ctx.eval("document.getElementById('lol-data').textContent = " + json.dumps(m_data.group(1)) + ";")
        ctx.eval(m_script)
        return ctx

    ctx = make_ctx()
    grid = ctx.eval("document.getElementById('champ-grid').innerHTML")
    rows = ctx.eval("document.getElementById('tier-rows').innerHTML")
    if grid.count('class="cp-btn"') != 24 or rows.count('class="row"') != 24:
        problems.append("052-A 기본 그리드/티어표 24명 표시 실패(067-A 확장)")
    ctx.eval("setRole('메이지');")
    grid = ctx.eval("document.getElementById('champ-grid').innerHTML")
    rows = ctx.eval("document.getElementById('tier-rows').innerHTML")
    if grid.count('class="cp-btn"') != 7 or rows.count('class="row"') != 7:
        problems.append(f"052-A 메이지 역할 필터 그리드/티어표 공유 실패({grid.count(chr(34)+'cp-btn')}/{rows.count(chr(34)+'row')})")
    if ctx.eval("location.hash") != "#tab-mayhem/role-mage":
        problems.append(f"052-A 역할 딥링크 해시 이상: {ctx.eval('location.hash')}")
    ctx.eval("resetFilters(); setTierF('S+');")
    if ctx.eval("document.getElementById('tier-rows').innerHTML").count('class="row"') != 5:
        problems.append("052-A S+ 티어 필터 5명 표시 실패(067-A 확장)")
    ctx.eval("resetFilters(); setSort('name');")
    rows = ctx.eval("document.getElementById('tier-rows').innerHTML")
    if rows.find("럭스") > rows.find("카이사") or "럭스" not in rows:
        problems.append("052-A 이름순 정렬 실패")
    if ctx.eval("location.hash") != "#tab-mayhem/sort-name":
        problems.append(f"052-A 정렬 딥링크 해시 이상: {ctx.eval('location.hash')}")
    ctx.eval("resetFilters(); openModal('Ashe', null);")
    modal = ctx.eval("document.getElementById('modal-box').innerHTML")
    for needle in ("추천 룬", "치명적 속도", "카운터", "상대하기 어려운 챔피언",
                   'data-counter-champ="Malphite"', 'data-sec="counter"', "서리 궁수 · 원딜"):
        if needle not in modal:
            problems.append(f"052-A 애쉬 상세 누락: {needle}")
    if ctx.eval("location.hash") != "#champ=ashe":
        problems.append(f"052-A 챔피언 딥링크 해시 이상: {ctx.eval('location.hash')}")
    ctx.eval("openModal('Ashe', null, { build: 'jewel', sec: 'counter' });")
    modal = ctx.eval("document.getElementById('modal-box').innerHTML")
    if "보석 건틀릿 · 치명 W 포킹" not in modal:
        problems.append("052-A 빌드 딥링크(jewel) 반영 실패")
    if ctx.eval("location.hash") != "#champ=ashe/build-jewel/sec-counter":
        problems.append(f"052-A 빌드/섹션 딥링크 해시 이상: {ctx.eval('location.hash')}")
    ctx.eval("closeModal(); pickChamp('Brand'); useAugInCompare('보석 건틀릿');")
    if 'value="보석 건틀릿"' not in ctx.eval("document.getElementById('slots').innerHTML"):
        problems.append("052-A 증강 비교기 연계 실패")
    ctx.eval("setSoloSort('win');")
    solo = ctx.eval("document.getElementById('solo-rows').innerHTML")
    if solo.find("워윅") > solo.find("갱플랭크") or 'data-open-champ="Malphite"' not in solo:
        problems.append("052-A 솔로 승률순 정렬/상세 연계 실패")
    ctx.eval("setAugCat('피해량');")
    aug_count = ctx.eval("document.getElementById('aug-count').textContent")
    if "분류 피해량" not in aug_count or aug_count.startswith("83종"):
        problems.append(f"052-A 증강 분류 필터 실패: {aug_count}")

    deep = make_ctx("#tab-mayhem/role-mage/tier-s")
    if deep.eval("document.getElementById('tier-rows').innerHTML").count('class="row"') != 6:
        problems.append("052-A 딥링크 진입(메이지·S티어 6명) 실패(067-A 확장)")
    legacy = make_ctx("#tab-mayhem/pos-mid")
    if legacy.eval("document.getElementById('tier-rows').innerHTML").count('class="row"') != 24:
        problems.append("074-B 옛 pos- 딥링크가 무시되지 않음")
    deep2 = make_ctx("#champ=ashe/build-jewel/sec-counter")
    if "보석 건틀릿 · 치명 W 포킹" not in deep2.eval("document.getElementById('modal-box').innerHTML"):
        problems.append("052-A 챔피언 빌드 딥링크 진입 실패")

    print(f"[js] 052-A LoL 허브 — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_oneflow_068e() -> int:
    """068-E 한 화면 흐름 — 공용 모듈(오늘 마감 쿠폰·임박 패치·내 게임 바·범위 토글)과
    feed 전체/내 게임 범위 필터(저장·복원·빈 상태·즐겨찾기 변경 반영) 회귀 테스트."""
    shared_src = (JS / "nexa-shared-data.js").read_text(encoding="utf-8")
    of_src = (JS / "nexa-oneflow.js").read_text(encoding="utf-8")
    problems = []

    def make_of_ctx(storage: dict) -> quickjs.Context:
        ctx = quickjs.Context()
        ctx.eval(rf'''
        var window = globalThis;
        window.localStorage = {{
          _d: {json.dumps(storage)},
          getItem: function (k) {{ return this._d[k] === undefined ? null : this._d[k]; }},
          setItem: function (k, v) {{ this._d[k] = String(v); }},
          removeItem: function (k) {{ delete this._d[k]; }}
        }};
        ''')
        ctx.eval(shared_src)
        ctx.eval(of_src)
        return ctx

    # ---------- A. 공용 모듈 ----------
    favs = json.dumps([
        {"slug": "genshin"}, {"slug": "codes"}, {"slug": "wuwa"},
        {"slug": "old-game"}, {"slug": "genshin"}, {"slug": "palworld-mobile"},
    ])
    c = make_of_ctx({"nexa:favs:v1": favs})
    slugs = json.loads(c.eval("JSON.stringify(NEXA_ONEFLOW.readFavSlugs())"))
    if slugs != ["genshin", "wuwa", "palworld-mobile"]:
        problems.append(f"068-E readFavSlugs(게임만·중복/도구/옛 slug 제외) 오류: {slugs}")
    if c.eval("NEXA_ONEFLOW.favCountAll()") != 4:
        problems.append(f"068-E favCountAll 오류: {c.eval('NEXA_ONEFLOW.favCountAll()')}")

    # 오늘 마감 쿠폰: 2026-12-21 16:50 KST 기준 실버 SILVERPALACE1214 (12-22 00:59, 24시간 안)
    # 074-E: auto_refresh 가 만료 후 이 코드를 EXPIRED 로 강등하면 실제 데이터에서
    # 사라져 고정 시각 단언이 깨진다(2026-12-22 첫 예약 실행 Validate 실패 원인).
    # 실제 데이터에 없을 때만 같은 만료 시각의 픽스처를 주입해 경계 검증을 유지한다.
    def ensure_silver_fixture(ctx) -> None:
        ctx.eval(
            'if (!NEXA_CODES.active.some(function (c) { return c.code === "SILVERPALACE1214"; })) '
            'NEXA_CODES.active.push({g:"silver",label:"실버 팰리스",code:"SILVERPALACE1214",'
            'reward:"리액터 결정 1,600",s:"official",expireAt:"2026-12-22T00:59",'
            'ends:"2026-12-22T00:59"});'
        )

    c2 = make_of_ctx({"nexa:favs:v1": json.dumps([{"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"}])})
    ensure_silver_fixture(c2)
    c2.eval('var NOW = new Date("2026-12-21T16:50:00+09:00"); var CP = NEXA_ONEFLOW.todayCoupons(NOW);')
    coupons = json.loads(c2.eval("JSON.stringify(CP.map(function(x){return {code:x.code.code,g:x.code.g,slug:x.slug,left:x.left,when:x.when,status:x.status};}))"))
    if len(coupons) != 1 or coupons[0]["code"] != "SILVERPALACE1214" or coupons[0]["slug"] != "silver-palace":
        problems.append(f"068-E 오늘 마감 쿠폰 목록 오류: {coupons}")
    elif "12-22 00:59 마감" not in coupons[0]["when"] or "남음" not in coupons[0]["left"]:
        problems.append(f"068-E 오늘 마감 쿠폰 문구 오류: {coupons[0]}")
    if c2.eval('NEXA_ONEFLOW.todayCoupons(new Date("2026-12-21T16:50:00+09:00"), { favSlugs: ["genshin"] }).length') != 0:
        problems.append("068-E 즐겨찾기 게임이 아닌 쿠폰이 포함됨")
    used_silver = json.dumps({"silver:SILVERPALACE1214": True})
    c_used = make_of_ctx({"nexa:favs:v1": json.dumps([{"slug": "silver-palace"}]), "nexa:codes:used": used_silver})
    ensure_silver_fixture(c_used)
    if c_used.eval('NEXA_ONEFLOW.todayCoupons(new Date("2026-12-21T16:50:00+09:00")).length') != 0:
        problems.append("068-E 사용 완료(nexa:codes:used) 쿠폰이 목록에 남음")
    # 경계: 23:59 에는 여전히 오늘(24시간 안) / 만료 정각(00:59)과 그 뒤에는 빠짐 / 전날은 아직 아님
    if c2.eval('NEXA_ONEFLOW.todayCoupons(new Date("2026-12-21T23:59:00+09:00")).length') != 1:
        problems.append("068-E 12-21 23:59 에 오늘 마감 쿠폰이 빠짐")
    if c2.eval('NEXA_ONEFLOW.todayCoupons(new Date("2026-12-22T00:59:00+09:00")).length') != 0:
        problems.append("068-E 만료 정각 이후 쿠폰이 남음")
    if c2.eval('NEXA_ONEFLOW.todayCoupons(new Date("2026-12-20T10:00:00+09:00")).length') != 0:
        problems.append("068-E 24시간 밖 쿠폰이 포함됨")
    # 공식 확인(official_active)만 — verify/미검증 코드는 제외
    c_verify = make_of_ctx({"nexa:favs:v1": json.dumps([{"slug": "silver-palace"}])})
    ensure_silver_fixture(c_verify)
    c_verify.eval('''
      NEXA_CODES.active.push({g:"silver",label:"실버",code:"VERIFYTEST1",reward:"x",s:"official",verify:true,expireAt:"2026-12-21T23:00"});
      NEXA_CODES.active.push({g:"silver",label:"실버",code:"REPORTEDTEST2",reward:"x",s:"reported",expireAt:"2026-12-21T23:00"});
    ''')
    ids_v = json.loads(c_verify.eval('JSON.stringify(NEXA_ONEFLOW.todayCoupons(new Date("2026-12-21T16:50:00+09:00")).map(function(x){return x.code.code;}))'))
    if "VERIFYTEST1" in ids_v or "REPORTEDTEST2" in ids_v or "SILVERPALACE1214" not in ids_v:
        problems.append(f"068-E 쿠폰 상태 필터(official_active 만) 오류: {ids_v}")
    cp_html = c2.eval('NEXA_ONEFLOW.couponsHtml(CP, { base: "" })')
    for needle in ('class="of-coupon"', "/codes/?game=silver&amp;code=SILVERPALACE1214", "data-of-coupon=\"silver:SILVERPALACE1214\"", "오늘 마감 쿠폰"):
        if needle not in cp_html:
            problems.append(f"068-E 쿠폰 HTML에 {needle!r} 누락")
    if c2.eval('NEXA_ONEFLOW.couponsHtml([], { base: "" })') != "":
        problems.append("068-E 쿠폰 0건일 때 빈 문자열이 아님")

    # 임박 패치·점검: 즐겨찾기 우선, 14일 창, 허브 링크
    c_patch = make_of_ctx({"nexa:favs:v1": json.dumps([{"slug": "wuwa"}, {"slug": "starrail"}])})
    p1 = json.loads(c_patch.eval('JSON.stringify(NEXA_ONEFLOW.urgentPatches(new Date("2026-12-21T16:50:00+09:00"), { favSlugs: ["wuwa", "starrail"] }))'))
    if [x["id"] for x in p1] != ["w-maint", "s-maint"]:
        problems.append(f"068-E 임박 패치 목록/순서 오류: {[x['id'] for x in p1]}")
    else:
        if p1[0]["title"] != "명조 4.0 점검" or p1[0]["name"] != "명조 4.0" or p1[0]["ddayText"] != "D-1" or p1[0]["href"] != "/wuwa/":
            problems.append(f"068-E 명조 4.0 패치 표기 오류: {p1[0]}")
        if p1[1]["ddayText"] != "D-2" or p1[1]["href"] != "/starrail/":
            problems.append(f"068-E 스타레일 4.8 패치 표기 오류: {p1[1]}")
    # 즐겨찾기에 임박 패치가 없으면 전체 기준으로 보여 주고 scopeAll 로 알림
    p_fb = json.loads(c_patch.eval('JSON.stringify(NEXA_ONEFLOW.urgentPatches(new Date("2026-12-21T16:50:00+09:00"), { favSlugs: ["silver-palace"] }))'))
    if len(p_fb) != 2 or not all(x["scopeAll"] for x in p_fb):
        problems.append(f"068-E 임박 패치 즐겨찾기 0건 폴백 오류: {p_fb}")
    # 시각 미공지(날짜만) 일정과 한도
    p_jan = json.loads(c_patch.eval('JSON.stringify(NEXA_ONEFLOW.urgentPatches(new Date("2027-01-02T10:00:00+09:00"), { favSlugs: ["tft", "lol"] }))'))
    if [x["id"] for x in p_jan] != ["t-next", "l-next"] or "시각 미공지" not in p_jan[0]["when"]:
        problems.append(f"068-E 날짜만 있는 패치 표기 오류: {p_jan}")
    p_one = json.loads(c_patch.eval('JSON.stringify(NEXA_ONEFLOW.urgentPatches(new Date("2026-12-21T16:50:00+09:00"), { favSlugs: ["wuwa", "starrail"], limit: 1 }))'))
    if len(p_one) != 1:
        problems.append("068-E 임박 패치 limit 미적용")
    pt_html = c_patch.eval('NEXA_ONEFLOW.patchesHtml(NEXA_ONEFLOW.urgentPatches(new Date("2026-12-21T16:50:00+09:00"), { favSlugs: ["wuwa", "starrail"] }), { base: "" })')
    for needle in ('class="of-patch"', 'href="/wuwa/"', 'href="/starrail/"', "임박 패치·점검", ">점검<"):
        if needle not in pt_html:
            problems.append(f"068-E 패치 HTML에 {needle!r} 누락")

    # 내 게임 바 · 범위 토글 · 하단 바
    bar_empty = c2.eval('NEXA_ONEFLOW.gameBarHtml({ favSlugs: [], base: "" })')
    if "of-bigbtn" not in bar_empty or "/my/" not in bar_empty:
        problems.append("068-E 내 게임 0개 바 안내/링크 누락")
    bar = c2.eval('NEXA_ONEFLOW.gameBarHtml({ favSlugs: ["genshin", "wuwa"], active: "wuwa", base: "" })')
    if 'data-of-game="wuwa" aria-pressed="true"' not in bar or 'data-of-game="all" aria-pressed="false"' not in bar or "data-of-game=\"genshin\" aria-pressed=\"false\"" not in bar:
        problems.append(f"068-E 내 게임 바 활성 상태 오류: {bar[:220]}")
    scope0 = c2.eval('NEXA_ONEFLOW.scopeHtml({ value: "all", favCount: 0, allCount: 8 })')
    if 'data-of-scope="fav" aria-pressed="false" disabled aria-disabled="true"' not in scope0:
        problems.append(f"068-E 즐겨찾기 0개 범위 토글 비활성 누락: {scope0}")
    scope1 = c2.eval('NEXA_ONEFLOW.scopeHtml({ value: "fav", favCount: 3 })')
    if 'data-of-scope="fav" aria-pressed="true"' not in scope1:
        problems.append("068-E 내 게임 범위 활성 상태 오류")
    dock = c2.eval('NEXA_ONEFLOW.dockHtml({ base: "", page: "feed" })')
    for needle in ('href="/calendar/"', 'href="/feed/" aria-current="page"', 'href="/my/"', 'href="/codes/"', "홈", "일정", "피드", "MY", "코드"):
        if needle not in dock:
            problems.append(f"068-E 하단 바에 {needle!r} 누락")

    # ---------- B. 세 페이지 정적 구조 (흐름 순서·공용 자산) ----------
    for page in ("calendar", "feed", "my"):
        html = (ROOT / "site" / "extra" / page / "index.html").read_text(encoding="utf-8")
        for needle in ("nexa-oneflow.css", "nexa-oneflow.js", "nexa-shared-data.js", 'id="of-top"',
                       'id="of-fav-row"', 'id="of-scope"', 'id="of-coupons"', 'id="of-patches"', 'id="of-dock"'):
            if needle not in html:
                problems.append(f"068-E {page} 에 {needle!r} 누락")
        order = ['id="of-mygames-title"', 'id="of-today-title"', 'id="of-scope"', 'id="of-coupons"', 'id="of-patches"']
        pos = [html.find(x) for x in order]
        if any(p < 0 for p in pos) or pos != sorted(pos):
            problems.append(f"068-E {page} 흐름 순서 오류: {pos}")
        body_anchor = {"calendar": 'id="panel-list"', "feed": 'id="feed-panel"', "my": 'id="panel-overview"'}[page]
        if html.find('id="of-top"') > html.find(body_anchor):
            problems.append(f"068-E {page} 에서 한 화면 흐름이 본문 위에 있지 않음")
        if "prefers-reduced-motion" not in html and "min-height: 44px" not in html:
            problems.append(f"068-E {page} 터치 기준 누락")
    # MY: 오늘의 숙제 카드가 개요 첫 카드(한 화면 흐름 아래)로 올라왔는지
    my_html = (ROOT / "site" / "extra" / "my" / "index.html").read_text(encoding="utf-8")
    sec = my_html.split('id="panel-overview"')[1].split('<!-- ============================================================ 숙제 -->')[0]
    titles = re.findall(r"<h2>([^<]+)</h2>", sec)
    if titles[:6] != ["오늘의 숙제", "개인화 게임 비서", "내 게임", "최근 방문", "쿠폰 · 일정", "바로 이동"]:
        problems.append(f"068-E MY 개요 카드 위계 오류: {titles[:6]}")
    if 'id="my-today-line"' not in my_html or 'id="my-today-copy"' not in my_html:
        problems.append("068-E MY 오늘 요약 id 누락")
    # 피드: 기존 안읽음·일괄 읽음 흐름 보존(066-F)
    feed_html = (ROOT / "site" / "extra" / "feed" / "index.html").read_text(encoding="utf-8")
    for needle in ('id="unread-toggle"', 'id="feed-bulk-read"', "toggleUnread", "markVisibleRead", "안 읽은 것만 보기", "보이는 항목 모두 읽음"):
        if needle not in feed_html:
            problems.append(f"068-E feed 기존 읽음 흐름 누락: {needle!r}")

    # ---------- C. feed 전체/내 게임 범위 필터 (실제 인라인 스크립트) ----------
    feed_src = max(re.findall(r"<script>([\s\S]*?)</script>", feed_html), key=len).replace("{{BASE}}", "")

    def make_feed_ctx(initial_storage: dict) -> quickjs.Context:
        ctx = quickjs.Context()
        ctx.eval(rf'''
        var __els = {{}};
        var __winHandlers = {{}};
        var __docHandlers = {{}};
        var __syncCallbacks = [];
        function __mkEl(id) {{
          var el = {{
            id: id, value: "", textContent: "", innerHTML: "", hidden: false, disabled: false,
            _a: {{}}, _c: {{}}, _h: {{}},
            classList: {{ add: function (c) {{ el._c[c] = true; }}, remove: function (c) {{ delete el._c[c]; }},
              contains: function (c) {{ return !!el._c[c]; }} }},
            getAttribute: function (k) {{ return el._a[k] === undefined ? null : el._a[k]; }},
            setAttribute: function (k, v) {{ el._a[k] = String(v); }},
            addEventListener: function (t, fn) {{ el._h[t] = fn; }},
            focus: function () {{}},
            querySelectorAll: function (sel) {{
              if (sel === "article.fd") {{
                var m = String(el.innerHTML || "").match(/<article class="fd/g);
                return m ? new Array(m.length) : [];
              }}
              return [];
            }}
          }};
          __els[id] = el;
          return el;
        }}
        [
          "theme-btn", "feed-panel", "feed-groups", "feed-empty", "feed-count", "feed-mode",
          "feed-q", "feed-q-clear", "feed-active", "chips-game", "chips-type",
          "favs-toggle", "favs-note", "rail-fav", "rail-fav-note", "rail-fav-count", "rail-next",
          "feed-save-note", "feed-read-note", "feed-quiet", "feed-quiet-tag", "feed-quiet-msg",
          "feed-quiet-toggle", "feed-quiet-detail", "rail-week-static",
          "unread-toggle", "unread-n", "feed-bulk-read",
          "of-top", "of-fav-row", "of-fav-count", "of-today-date", "of-today-line", "of-scope",
          "of-scope-note", "of-coupons", "of-patches", "of-dock",
          "kpi-total", "kpi-done", "kpi-soon", "kpi-games",
          "art-patch", "art-release", "art-balance", "art-event",
          "tab-all", "tab-week", "tab-game", "tab-n-all", "tab-n-week", "tab-n-game"
        ].forEach(__mkEl);
        __els["feed-empty"].hidden = true;
        __els["feed-save-note"].hidden = true;
        __els["feed-read-note"].hidden = true;
        __els["feed-quiet"].hidden = true;
        var window = globalThis;
        window.location = {{ hash: "" }};
        window.history = {{ replaceState: function (_s, _t, u) {{ window.location.hash = u; }} }};
        window.addEventListener = function (t, fn) {{ (__winHandlers[t] = __winHandlers[t] || []).push(fn); }};
        window.localStorage = {{
          _d: {json.dumps(initial_storage)},
          _failSet: false,
          getItem: function (k) {{ return this._d[k] === undefined ? null : this._d[k]; }},
          setItem: function (k, v) {{ if (this._failSet) throw new Error("quota"); this._d[k] = String(v); }},
          removeItem: function (k) {{ delete this._d[k]; }}
        }};
        window.NexaSync = {{ on: function (keys, fn) {{ __syncCallbacks.push({{ keys: keys, fn: fn }}); }}, emit: function () {{ return true; }} }};
        var document = {{
          visibilityState: "visible",
          documentElement: {{ dataset: {{ theme: "light" }} }},
          getElementById: function (id) {{ return __els[id] || null; }},
          addEventListener: function (t, fn) {{ __docHandlers[t] = fn; }}
        }};
        ''')
        ctx.eval(shared_src)
        ctx.eval(of_src)
        ctx.eval(feed_src)
        return ctx

    favs_raw = json.dumps([{"slug": "lol"}, {"slug": "silver-palace"}, {"slug": "codes"}, {"slug": "old-x"}])
    f1 = make_feed_ctx({"nexa:favs:v1": favs_raw, "nexa:cal:games": json.dumps({"genshin": True})})
    s1 = json.loads(f1.eval("JSON.stringify(window.__NEXAFEED__.interestSummary())"))
    if s1.get("favGameCount") != 2 or s1.get("favGameList") != ["lol", "silver-palace"]:
        problems.append(f"068-E feed 내 게임(즐겨찾기 게임만·도구 제외) 집계 오류: {s1}")
    all_n = len(json.loads(f1.eval("JSON.stringify(window.__NEXAFEED__.filtered())")))
    f1.eval("window.__NEXAFEED__.setScope('fav')")
    st_fav = json.loads(f1.eval("JSON.stringify(window.__NEXAFEED__.getState())"))
    fav_items = json.loads(f1.eval("JSON.stringify(window.__NEXAFEED__.filtered().map(function(x){return x.g;}))"))
    if st_fav.get("scope") != "fav" or not fav_items or any(g not in ("lol", "silver-palace") for g in fav_items) or len(fav_items) >= all_n:
        problems.append(f"068-E feed 내 게임 필터 오류: scope={st_fav.get('scope')} items={sorted(set(fav_items))} all={all_n}")
    if f1.eval('localStorage.getItem("nexa:feed:scope:v1")') != "fav":
        problems.append("068-E feed 범위 선택이 nexa:feed:scope:v1 에 저장되지 않음")
    scope_html = str(f1.eval('__els["of-scope"].innerHTML'))
    if 'data-of-scope="fav" aria-pressed="true"' not in scope_html or 'data-of-scope="all" aria-pressed="false"' not in scope_html:
        problems.append(f"068-E feed 범위 토글 상태 오류: {scope_html}")
    # 새로고침 복원
    f2 = make_feed_ctx({"nexa:favs:v1": favs_raw, "nexa:cal:games": json.dumps({"genshin": True}), "nexa:feed:scope:v1": "fav"})
    if json.loads(f2.eval("JSON.stringify(window.__NEXAFEED__.getState())")).get("scope") != "fav":
        problems.append("068-E feed 범위 선택 복원 실패")
    # 즐겨찾기 0개: 내 게임 토글 비활성 + setScope 차단 + 빈 즐겨찾기면 비교적 전체
    f0 = make_feed_ctx({})
    scope0_html = str(f0.eval('__els["of-scope"].innerHTML'))
    if 'disabled aria-disabled="true"' not in scope0_html:
        problems.append(f"068-E feed 즐겨찾기 0개 내 게임 버튼 비활성 누락: {scope0_html}")
    if f0.eval("window.__NEXAFEED__.setScope('fav')") is not False or json.loads(f0.eval("JSON.stringify(window.__NEXAFEED__.getState())")).get("scope") != "all":
        problems.append("068-E feed 즐겨찾기 0개에서 내 게임 범위가 켜짐")
    # 즐겨찾기 변경(전체 해제) 시 내 게임 범위 자동 해제 + 저장값 갱신
    f1.eval('localStorage.setItem("nexa:favs:v1", "[]");')
    f1.eval("__syncCallbacks.forEach(function(cb){ cb.fn(); });")
    st_after = json.loads(f1.eval("JSON.stringify(window.__NEXAFEED__.getState())"))
    if st_after.get("scope") != "all" or f1.eval('localStorage.getItem("nexa:feed:scope:v1")') != "all":
        problems.append(f"068-E feed 즐겨찾기 해제 후 범위 자동 해제 실패: {st_after.get('scope')} / {f1.eval('localStorage.getItem(\"nexa:feed:scope:v1\")')}")
    # 내 게임 바 칩으로 게임 필터 전환 + 소식 없는 게임 안내
    f3 = make_feed_ctx({"nexa:favs:v1": favs_raw})
    f3.eval("window.__NEXAFEED__.pickOneFlowGame('lol')")
    if json.loads(f3.eval("JSON.stringify(window.__NEXAFEED__.getState())")).get("game") != "lol":
        problems.append("068-E feed 내 게임 칩 게임 필터 실패")
    f3.eval("window.__NEXAFEED__.pickOneFlowGame('all')")
    if json.loads(f3.eval("JSON.stringify(window.__NEXAFEED__.getState())")).get("game") != "all":
        problems.append("068-E feed 내 게임 칩 전체 복귀 실패")
    f3.eval("window.__NEXAFEED__.pickOneFlowGame('palworld-mobile')")
    if json.loads(f3.eval("JSON.stringify(window.__NEXAFEED__.getState())")).get("game") != "all":
        problems.append("068-E feed 소식 없는 즐겨찾기 게임 클릭이 다른 게임 필터로 바뀜")
    # 기존 안읽음 토글 보존
    f3.eval("window.__NEXAFEED__.toggleUnread()")
    if json.loads(f3.eval("JSON.stringify(window.__NEXAFEED__.getState())")).get("unreadOnly") is not True:
        problems.append("068-E feed 안 읽은 것만 보기 토글이 깨짐")
    # 오늘 핵심 쿠폰/패치가 feed 화면에 그려짐 (즐겨찾기 silver-palace 포함)
    # 실버 쿠폰은 2026-12-22 00:59 KST 만료 — 만료 전에는 오늘 마감 카드에,
    # 만료 후에는 강등돼 카드에서 빠져야 한다 (실제 현재 시각 기준).
    import datetime as _dt
    _now_kst = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=9)))
    _silver_expiry = _dt.datetime(2026, 12, 22, 0, 59, tzinfo=_dt.timezone(_dt.timedelta(hours=9)))
    f4 = make_feed_ctx({"nexa:favs:v1": json.dumps([{"slug": "silver-palace"}, {"slug": "wuwa"}]), "nexa:feed:scope:v1": "all"})
    _coupon_html = str(f4.eval('__els["of-coupons"].innerHTML'))
    if _now_kst < _silver_expiry:
        if "SILVERPALACE1214" not in _coupon_html:
            problems.append("068-E feed 오늘 마감 쿠폰 카드 누락")
    elif "SILVERPALACE1214" in _coupon_html:
        problems.append("068-E feed 만료된 실버 쿠폰이 오늘 마감 카드에 남음")
    # 명조 4.0 점검은 2026-12-22 12:00 KST 종료 — 종료 전에는 임박 패치 카드에,
    # 종료 후에는 카드에서 빠져야 한다.
    _wuwa_maint_end = _dt.datetime(2026, 12, 22, 12, 0, tzinfo=_dt.timezone(_dt.timedelta(hours=9)))
    _patch_html = str(f4.eval('__els["of-patches"].innerHTML'))
    if _now_kst < _wuwa_maint_end:
        if "명조 4.0" not in _patch_html:
            problems.append("068-E feed 임박 패치 카드 누락")
    elif "명조 4.0" in _patch_html:
        problems.append("068-E feed 종료된 명조 4.0 점검이 임박 패치 카드에 남음")
    if str(f4.eval('__els["of-fav-row"].innerHTML')).count("data-of-game=") != 3:
        problems.append(f"068-E feed 내 게임 바 칩 수 오류: {f4.eval('__els[\"of-fav-row\"].innerHTML')}")

    print(f"[js] 068-E 한 화면 흐름 — {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_home_dark_074e() -> int:
    """074-E 홈 전면 리디자인 회귀 검증.

    1) 검색 패널 로딩/무결과 상태 상호 배타 (검색 모달 버그 수정)
    2) 검색어 입력 전 '인기 게임 / 자주 쓰는 도구' 노출 (헤더 검색창 + 모달)
    3) 검색 색인 URL — 하위 경로에서 스크립트 주소 기준 상대 후보로도 로드
    4) 카테고리 탭 '출시 예정' + 즐겨찾기(★) 우선 정렬
    5) 빌드된 홈: Header + 3섹션 · 게임 14 · 도구 6 · 가이드 4 · 금지 문구 0 · 도구 4종 제외
    """
    problems: list[str] = []
    search_src = (JS / "search.js").read_text(encoding="utf-8")

    # --- 1) viewState / panelVisibility 순수 함수: 로딩과 무결과는 절대 같이 켜지지 않는다 ---
    ctx = quickjs.Context()
    ctx.eval(PRELUDE)
    ctx.eval('document.querySelector = function () { return null; };')
    ctx.eval(search_src)
    for loading in (False, True):
        for query in (False, True):
            for count in (0, 3):
                for error in (False, True):
                    flags = {"loading": loading, "query": query, "count": count, "error": error}
                    state = ctx.eval(f"__MIRSEARCH__.viewState({json.dumps(flags)})")
                    vis = json.loads(ctx.eval(
                        f"JSON.stringify(__MIRSEARCH__.panelVisibility({json.dumps(state)}))"))
                    if vis["status"] and vis["empty"]:
                        problems.append(f"viewState({flags}) = {state}: status·empty 동시 노출")
                    if state == "loading" and (not vis["status"] or vis["empty"]):
                        problems.append(f"로딩 상태 표시 오류: {vis}")
                    if state == "empty" and (not vis["empty"] or vis["status"]):
                        problems.append(f"무결과 상태 표시 오류: {vis}")

    # --- 2) 입력 전 인기 게임/자주 쓰는 도구 + 로딩 중 무결과 숨김 ---
    entries = [
        {"kind": "game", "lang": "ko", "slug": "lol", "cat": "game", "title": "리그 오브 레전드",
         "sub": "증강 비교", "url": "/lol/", "badge": "게임", "keys": "롤 lol"},
        {"kind": "game", "lang": "ko", "slug": "silver-palace", "cat": "game", "title": "실버 팰리스",
         "sub": "캐릭터 도감", "url": "/silver-palace/", "badge": "게임", "keys": "실팰"},
        {"kind": "tool", "lang": "ko", "slug": "lol", "cat": "tool", "title": "증바람 3택 비교기",
         "sub": "리그 오브 레전드", "url": "/lol/#tab-mayhem", "badge": "도구", "keys": "증바람 롤"},
    ]
    setup = f"""
    {PRELUDE}
    document.documentElement.getAttribute = function () {{ return "ko"; }};
    setTimeout = function (fn) {{ fn(); return 1; }};
    clearTimeout = function () {{}};
    window.fetch = function () {{
      return Promise.resolve({{ ok: true, json: function () {{ return Promise.resolve({{ entries: ENTRY_DATA }}); }} }});
    }};
    var ENTRY_DATA = {json.dumps(entries, ensure_ascii=False)};
    var input = __mkEl("q", ""); input.tagName = "INPUT";
    var panel = __mkEl("panel", ""); panel.hidden = true;
    var list = __mkEl("list", "");
    var chips = __mkEl("chips", ""); chips.hidden = true;
    var status = __mkEl("status", ""); status.hidden = true; status.textContent = "검색 목록을 불러오는 중…";
    var empty = __mkEl("empty", ""); empty.hidden = true; empty.textContent = "일치하는 게임·페이지가 없습니다.";
    var clearBtn = __mkEl("clear", ""); clearBtn.hidden = true;
    var filters = __mkEl("filters", ""); filters.hidden = true;
    var root = __mkEl("root", "");
    root.getAttribute = function (k) {{
      if (k === "data-popular") return "롤 증바람";
      if (k === "data-popular-games") return "silver-palace|lol";
      if (k === "data-popular-tools") return "/lol/#tab-mayhem";
      if (k === "data-label-popular-games") return "인기 게임";
      if (k === "data-label-popular-tools") return "자주 쓰는 도구";
      if (k === "data-label-recent") return "최근 검색어";
      if (k === "data-label-popular") return "인기 검색어";
      if (k === "data-label-clear") return "전체 지우기";
      if (k === "data-label-tip") return "초성도 됩니다";
      return null;
    }};
    root.contains = function () {{ return true; }};
    root.querySelector = function (sel) {{
      return {{"[data-search-input]": input, "[data-search-panel]": panel, "[data-search-results]": list,
        "[data-search-chips]": chips, "[data-search-status]": status, "[data-search-empty]": empty,
        "[data-search-clear]": clearBtn, "[data-search-filters]": filters}}[sel] || null;
    }};
    document.querySelectorAll = function (sel) {{ return sel === "[data-search-box]" ? [root] : []; }};
    """
    ctx2 = quickjs.Context()
    ctx2.eval(setup)
    ctx2.eval(search_src)
    for _ in range(30):
        if not ctx2.execute_pending_job():
            break
    ctx2.eval("input.value = ''; input._h.focus();")
    for _ in range(30):
        if not ctx2.execute_pending_job():
            break
    heads = json.loads(ctx2.eval("JSON.stringify(list.children.filter(function(c){return c.className==='quick-group-head'}).map(function(c){return c.textContent}))"))
    if heads != ["인기 게임", "자주 쓰는 도구"]:
        problems.append(f"빈 검색어 그룹 제목 오류: {heads}")
    titles = ctx2.eval("JSON.stringify(list.children.map(function(c){return c.innerHTML || ''}).join('·'))")
    for needle in ("실버 팰리스", "리그 오브 레전드", "증바람 3택 비교기"):
        if needle not in (titles or ""):
            problems.append(f"빈 검색어 인기 목록에 '{needle}' 없음")
    if ctx2.eval("status.hidden") is not True or ctx2.eval("empty.hidden") is not True:
        problems.append(f"빈 검색어 결과에서 로딩/무결과가 켜짐: status={ctx2.eval('status.hidden')} empty={ctx2.eval('empty.hidden')}")
    # 인기 게임은 data-popular-games 순서(실버 팰리스 → 리그 오브 레전드)를 지킨다
    idx_silver = (titles or "").find("실버 팰리스")
    idx_lol = (titles or "").find("리그 오브 레전드")
    if not (0 <= idx_silver <= idx_lol):
        problems.append("인기 게임 정렬 순서가 data-popular-games 와 다름")

    # 로딩 중(색인이 아직 안 옴) — 로딩만 보이고 무결과는 숨김
    ctx3 = quickjs.Context()
    ctx3.eval(setup.replace(
        "window.fetch = function () {\n      return Promise.resolve({ ok: true, json: function () { return Promise.resolve({ entries: ENTRY_DATA }); } });\n    };",
        "window.fetch = function () { return new Promise(function () {}); };"))
    ctx3.eval(search_src)
    ctx3.eval("input.value = '원신'; input._h.input();")
    if ctx3.eval("status.hidden") is not False or ctx3.eval("empty.hidden") is not True:
        problems.append(f"로딩 중 상태 오류: status.hidden={ctx3.eval('status.hidden')} empty.hidden={ctx3.eval('empty.hidden')}")

    # --- 3) 검색 색인 URL — 메타가 없고 하위 경로에서도 스크립트 주소 기준 후보로 로드 ---
    ctx4 = quickjs.Context()
    ctx4.eval(r"""
    var window = globalThis;
    window.localStorage = { getItem: function () { return null; }, setItem: function () {} };
    var __fetchUrls = [];
    window.fetch = function (url) {
      __fetchUrls.push(url);
      if (__fetchUrls.length === 1) {
        return Promise.resolve({ ok: false, status: 404, json: function () { return Promise.resolve({}); } });
      }
      return Promise.resolve({ ok: true, json: function () { return Promise.resolve({ entries: [] }); } });
    };
    var document = {
      documentElement: { getAttribute: function () { return "ko"; } },
      querySelector: function () { return null; },
      querySelectorAll: function (sel) {
        if (sel.indexOf("script") === 0) return [{ getAttribute: function () { return "/goldmir-95.github.io/assets/js/search.js?v=1"; } }];
        return [];
      },
      addEventListener: function () {}
    };
    """)
    ctx4.eval(search_src)
    cands = json.loads(ctx4.eval("JSON.stringify(__MIRSEARCH__.indexCandidates())"))
    if not any(c.endswith("/goldmir-95.github.io/assets/data/search.json") for c in cands):
        problems.append(f"하위 경로 색인 후보 없음: {cands}")
    if "/assets/data/search.json" not in cands:
        problems.append(f"루트 기준 색인 후보 없음: {cands}")
    ctx4.eval("__MIRSEARCH__.load().then(function(){}).catch(function(){});")
    for _ in range(30):
        if not ctx4.execute_pending_job():
            break
    urls = json.loads(ctx4.eval("JSON.stringify(__fetchUrls)"))
    if len(urls) < 2 or not urls[0].startswith("/goldmir-95.github.io/assets/data/") \
            or urls[1] not in cands:
        problems.append(f"색인 후보 순차 재시도 실패: {urls}")

    # --- 4) genre.js: '출시 예정' 탭 + 즐겨찾기 우선 정렬 ---
    genre_src = (JS / "genre.js").read_text(encoding="utf-8")
    ctx5 = quickjs.Context()
    ctx5.eval(r"""
    var window = globalThis;
    var __store = { "nexa:favs:v1": JSON.stringify([{ slug: "zzz-fav", name: "즐겨찾기", url: "/zzz/" }]) };
    window.localStorage = {
      getItem: function (k) { return __store[k] === undefined ? null : __store[k]; },
      setItem: function (k, v) { __store[k] = String(v); }
    };
    window.addEventListener = function () {};
    function __card(slug, genre, state, idx) {
      return {
        hidden: false, _a: { "data-slug": slug, "data-genre": genre, "data-state": state, "data-sort-idx": String(idx) },
        getAttribute: function (k) { return this._a[k] === undefined ? null : this._a[k]; },
        setAttribute: function (k, v) { this._a[k] = String(v); }
      };
    }
    var __cards = [__card("a-game", "rpg", "live", 0), __card("b-game", "roguelike", "live", 1),
                   __card("c-upcoming", "roguelike", "upcoming", 2), __card("zzz-fav", "shooter", "live", 3)];
    function __tab(g) { return { _a: { "data-genre-filter": g, "aria-selected": "false" }, _h: {},
      getAttribute: function (k) { return this._a[k]; }, setAttribute: function (k, v) { this._a[k] = String(v); },
      addEventListener: function (t, fn) { this._h[t] = fn; }, click: function () { if (this._h.click) this._h.click(); },
      scrollIntoView: function () {} }; }
    var __tabs = [__tab("all"), __tab("rpg"), __tab("upcoming")];
    __tabs[0]._a["aria-selected"] = "true";
    var __order = [];
    var __wrap = { appendChild: function (c) { __order.push(c.getAttribute("data-slug")); } };
    var document = {
      documentElement: { getAttribute: function () { return "ko"; } },
      createElement: function () { return { setAttribute: function(){}, parentNode: null }; },
      querySelector: function (sel) { if (sel === "[data-genre-blocks]") return __wrap; return null; },
      querySelectorAll: function (sel) {
        if (sel === "[data-genre-filter]") return __tabs;
        if (sel === "[data-genre-card]") return __cards;
        return [];
      },
      addEventListener: function () {}
    };
    """)
    ctx5.eval(genre_src)
    order = json.loads(ctx5.eval("JSON.stringify(__order.length ? __order : __cards.map(function(c){return c.getAttribute('data-slug')}) )"))
    if not order or order[0] != "zzz-fav":
        problems.append(f"즐겨찾기 우선 정렬 실패: {order}")
    ctx5.eval("__tabs[2].click()")
    shown = json.loads(ctx5.eval("JSON.stringify(__cards.filter(function(c){return !c.hidden}).map(function(c){return c.getAttribute('data-slug')}))"))
    if shown != ["c-upcoming"]:
        problems.append(f"'출시 예정' 탭 결과 오류: {shown}")

    # --- 5) 빌드된 홈 HTML — 3언어 ---
    for code, gone_cta in (("ko", "출시 정보 보기"), ("en", "Release info"), ("zh-hant", "上市資訊")):
        html_path = ROOT / "dist" / code / "index.html"
        if not html_path.exists():
            problems.append(f"/{code}/ dist/index.html 없음 — build.py 먼저 실행")
            continue
        html = html_path.read_text(encoding="utf-8")
        if 'class="nx-top nh-top"' not in html or 'data-theme-fixed="dark"' not in html:
            problems.append(f"/{code}/ 56px 슬림 다크 헤더 누락")
        nav_n = html.count('class="nh-nav-link')
        if nav_n != 3:
            problems.append(f"/{code}/ 핵심 메뉴 3개(nh-nav-link) 개수 오류: {nav_n}")
        if 'class="nh-slash"' not in html:
            problems.append(f"/{code}/ 검색 단축키 '/' 표시 누락")
        sec_n = html.count('class="nh-sec nh-')
        if sec_n != 3:
            problems.append(f"/{code}/ 홈 섹션 {sec_n}개 (기대 3)")
        for anchor in ('id="games"', 'id="tools"', 'id="guides"'):
            if anchor not in html:
                problems.append(f"/{code}/ 섹션 {anchor} 없음")
        for gone in ('id="platform"', 'id="roadmap"', 'id="today"', 'id="popular"', 'id="fresh"', 'id="quick-tools"', 'id="my-games"'):
            if gone in html:
                problems.append(f"/{code}/ 지운 섹션 {gone} 잔존")
        card_n = html.count('class="nh-card"')
        tool_n = html.count('class="nh-tool"')
        guide_n = html.count('class="nh-guide"')
        if card_n != 14:
            problems.append(f"/{code}/ 게임 카드 {card_n}개 (기대 14)")
        if tool_n != 6:
            problems.append(f"/{code}/ 인기 도구 {tool_n}개 (기대 6)")
        if guide_n != 4:
            problems.append(f"/{code}/ 최신 가이드 {guide_n}개 (기대 4)")
        for slug in ("codes", "calendar", "my", "feed"):
            if f'data-slug="{slug}"' in html:
                problems.append(f"/{code}/ 플랫폼 도구 {slug} 가 게임 목록에 남음")
        for banned in ("게임을 바꿔도 같은 자리", "데이터 연동 완료", "게임 상태", "state-chip"):
            if banned in html:
                problems.append(f"/{code}/ 금지 문구/마크업 '{banned}' 잔존")
        soon_n = html.count('class="nh-soon"')
        if soon_n != 3:
            problems.append(f"/{code}/ '예정' 뱃지 {soon_n}개 (기대 3)")
        for slug in ("palworld-mobile", "dednet"):
            m = re.search(r'<article class="nh-card"[^>]*data-slug="' + slug + r'".*?</article>', html, re.S)
            if not m:
                problems.append(f"/{code}/ {slug} 카드 없음")
                continue
            body = m.group(0)
            if 'class="nh-chip"' in body or body.count('class="nh-cta"') != 1 or gone_cta not in body:
                problems.append(f"/{code}/ {slug} 출시 예정 카드가 버튼 1개만 남기는 규칙과 다름")
        if 'data-popular-games=' not in html or 'data-popular-tools=' not in html:
            problems.append(f"/{code}/ 검색창 인기 게임/자주 쓰는 도구 데이터 속성 누락")
        if html.count('data-popular-games=') < 2:
            problems.append(f"/{code}/ 헤더 검색창·검색 모달 모두에 인기 목록 속성이 있어야 함")
        # 게임 카드 내부 텍스트 제한 — 카드 안에 상태/요약 본문이 없다
        card0 = re.search(r'<article class="nh-card".*?</article>', html, re.S)
        if card0 and ("nh-card-summary" in card0.group(0) or "nh-release" in card0.group(0)):
            problems.append(f"/{code}/ 게임 카드에 요약/출시 문장이 남음")

    print(f"[js] 074-E 홈 다크 리디자인 — 검색 상태 배타·인기 목록·색인 경로·즐겨찾기 우선·4섹션 마크업 "
          f"{'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_redeem_deeplink_077() -> int:
    """077 리딤코드 원클릭 자동입력 딥링크 회귀 검증.

    1) 게임별 redeemCodeParam — 원신·스타레일·실버 true, 명조·포켓몬 false
    2) 스타레일 공식 교환 URL 은 언어 경로 없는 https://hsr.hoyoverse.com/gift
    3) NEXA_CODES.redeemUrl() — 지원 게임만 ?code= 를 encodeURIComponent 로 붙임 (미지원·빈 코드는 기본 주소)
    4) 빌드된 /codes/: data-redeem-* 속성 · 1클릭 사용 완료 토스트 · 만료 카드 교환 버튼 없음 · hsr /ko/gift 0
    """
    problems: list[str] = []
    src = (JS / "nexa-shared-data.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(PRELUDE)
    ctx.eval(src)
    got = json.loads(ctx.eval(r'''JSON.stringify({
      games: window.NEXA_CODES.games,
      urls: [
        window.NEXA_CODES.redeemUrl("genshin", "GENSHINGIFT"),
        window.NEXA_CODES.redeemUrl("starrail", "STARRAILGIFT"),
        window.NEXA_CODES.redeemUrl("silver", "SILVERPALACE1214"),
        window.NEXA_CODES.redeemUrl("wuwa", "WUTHERINGGIFT"),
        window.NEXA_CODES.redeemUrl("pokemon", "10M1NTRNR"),
        window.NEXA_CODES.redeemUrl("genshin", " AB CD&"),
        window.NEXA_CODES.redeemUrl("genshin", ""),
        window.NEXA_CODES.redeemUrl("nope", "X")
      ]
    })'''))
    games = got["games"]
    for idx, g in enumerate(("genshin", "starrail", "silver")):
        if games.get(g, {}).get("redeemCodeParam") is not True:
            problems.append(f"{g}.redeemCodeParam 이 true 가 아님")
        if "?code=" not in got["urls"][idx]:
            problems.append(f"{g} redeemUrl 에 ?code= 누락")
    for g, idx in (("wuwa", 3), ("pokemon", 4)):
        if games.get(g, {}).get("redeemCodeParam") is not False:
            problems.append(f"{g}.redeemCodeParam 이 false 가 아님")
        if "?" in got["urls"][idx]:
            problems.append(f"{g} redeemUrl 에 가짜 쿼리 포함: {got['urls'][idx]}")
    if games["starrail"]["redeem"] != "https://hsr.hoyoverse.com/gift":
        problems.append(f"starrail redeem URL 오류: {games['starrail']['redeem']}")
    expected = [
        "https://genshin.hoyoverse.com/ko/gift?code=GENSHINGIFT",
        "https://hsr.hoyoverse.com/gift?code=STARRAILGIFT",
        "https://silverpalace.elementagames.com/special/gift/?code=SILVERPALACE1214",
        "https://wutheringwaves.kurogames.com/",
        "https://pokemonkorea.co.kr/pokemon_champions",
        "https://genshin.hoyoverse.com/ko/gift?code=ABCD%26",
        "https://genshin.hoyoverse.com/ko/gift",
        "",
    ]
    for i, (a, b) in enumerate(zip(got["urls"], expected)):
        if a != b:
            problems.append(f"redeemUrl[{i}] 불일치: {a!r} != {b!r}")

    dist_html = ROOT / "dist" / "codes" / "index.html"
    if not dist_html.is_file():
        problems.append("dist/codes/index.html 이 없습니다 — build.py 를 먼저 실행하세요")
    else:
        html = dist_html.read_text(encoding="utf-8")
        for needle in ("data-redeem-code", "data-redeem-game", "data-redeem-auto",
                       'autoLabel: "바로 교환 ↗"', 'autoLabel: "Redeem ↗"', 'autoLabel: "立即兌換 ↗"',
                       "data-toast-used", "data-toast-undo", ".toast.has-act",
                       "코드를 채워 열었어요", "코드 복사됨"):
            if needle not in html:
                problems.append(f"/codes/ 빌드 결과에 {needle!r} 누락")
        if html.count('class="redeem-link"') != 1:
            problems.append("만료 카드까지 교환 버튼 템플릿이 중복됨")
        if "hsr.hoyoverse.com/ko/gift" in html:
            problems.append("/codes/ 에 404 인 hsr.hoyoverse.com/ko/gift 링크가 남음")

    print(f"[js] 077 리딤코드 원클릭 자동입력 딥링크 — 게임별 ?code= 지원·미지원 분리·원클릭 토스트 "
          f"{'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def main() -> int:
    codes = [
        run_calculator(), run_characters_filter(), run_map_filter(), run_search_filter(),
        run_genre_filter(), run_search_index(), run_hub_personal(), run_search_ui(),
        run_visit_recorder(), run_analytics(),
        run_nexa_sync(), run_shared_data(), run_today(), run_onboarding(),
        run_hub_tools(), run_app(), run_ux_regressions(), run_hub_scroll_restoration(),
        run_home_v2_regressions(), run_home_v3_final_regressions(),
        run_feed_personalization(), run_game_data_v1(), run_pokemon_arc_ux_023a(),
        run_lol_tft_item_names_024a(), run_personal_patterns_045a(), run_arc_hub_050(),
        run_lol_hub_052a(), run_lol_tft_party_062(),
        run_guide_hubs_052b(), run_guide_hubs_060d(),
        run_oneflow_068e(), run_home_dark_074e(), run_redeem_deeplink_077(),
    ]
    if any(codes):
        print("[js] 일부 테스트 실패", file=sys.stderr)
        return 1
    print("[js] 모든 스크립트 동작 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

