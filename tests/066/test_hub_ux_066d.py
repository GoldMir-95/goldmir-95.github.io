"""066-D 명조/원신/스타레일 정렬·비교·최근 본 캐릭터·모달 이동 테스트."""
import pathlib, re, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
HUBS = {"wuwa": "wu", "genshin": "gi", "starrail": "sr"}
passed = 0

def check(cond, msg):
    global passed
    assert cond, msg
    passed += 1

HARNESS = r"""
var window = globalThis;
var state = { sort: "tier" };
var TIER_VAL = { "T0": 6, "T0.5": 5.5, "T1": 5, "T2": 4, "NEW": 1 };
var EL = { x: { ko: "속성X" } }, ROLE = { dps: { ko: "메인 딜러" } },
    WP = { sword: "한손검" }, PATH = { hunt: { ko: "수렵" } };
function mk(id, ko, tier, r, ver) { return { id: id, ko: ko, en: id, tier: tier, r: r, ver: ver,
  el: "x", role: "dps", wp: "sword", path: "hunt", w: "무기" + id, set: "세트" + id,
  tg: "목표" + id, team: [ko], b: { w: "무기" + id, set: "세트" + id, tg: "목표" + id,
  team: [ko], lc: "광추" + id, rel: "유물" + id, tm: [ko] } }; }
var ROSTER = [mk("a","가나","T1",5,"1.0"), mk("b","다라","T0",4,"2.0"),
              mk("c","마바","T0",5,"3.0"), mk("d","사아","T2",4,"1.5")];
var BY_ID = {}; ROSTER.forEach(function (c) { BY_ID[c.id] = c; });
var store = {};
var localStorage = { getItem: function (k) { return store[k] || null; },
                     setItem: function (k, v) { store[k] = v; } };
var els = {};
var keyHandler = null;
var document = { getElementById: function (id) {
    if (!els[id]) els[id] = { hidden: true, innerHTML: "", classList: { contains: function () { return true; } } };
    return els[id]; },
  querySelectorAll: function () { return []; },
  addEventListener: function (t, fn) { if (t === "keydown") keyHandler = fn; } };
function esc(s) { return String(s); }
function showToast(m) { globalThis.__toast = m; }
function renderRoster() {}
function visibleRoster() { return ROSTER.slice(); }
var opened = [];
function openChar(id) { opened.push(id); }
__BLOCK__
var D = window.__066D__;
function ids(l) { return l.map(function (c) { return c.id; }).join(","); }
console.assert(ids(D.sortList(ROSTER.slice(), "tier")) === "c,b,a,d", "tier sort");
console.assert(ids(D.sortList(ROSTER.slice(), "name")) === "a,b,c,d", "name sort");
console.assert(ids(D.sortList(ROSTER.slice(), "rarity")) === "c,a,b,d", "rarity sort");
console.assert(ids(D.sortList(ROSTER.slice(), "ver")) === "c,b,d,a", "ver sort");
var r = D.toggleCompareList([], "a"); console.assert(r.list.join() === "a" && !r.error);
r = D.toggleCompareList(["a","b","c"], "d"); console.assert(r.error && r.list.length === 3, "max3");
r = D.toggleCompareList(["a","b"], "a"); console.assert(r.list.join() === "b", "remove");
toggleCompare("a"); toggleCompare("c");
renderCompare();
var html = els["compare-panel"].innerHTML;
console.assert(html.indexOf("캐릭터 비교 2/3") >= 0 && html.indexOf("d66-best") >= 0, "compare panel");
console.assert(html.indexOf("가나") >= 0 && html.indexOf("마바") >= 0, "compare names");
toggleCompare("b"); toggleCompare("d");
console.assert(__toast && __toast.indexOf("최대 3명") >= 0, "toast max");
noteRecent("a"); noteRecent("b"); noteRecent("a");
console.assert(els["recent-strip"].innerHTML.indexOf("최근 본 캐릭터") >= 0, "recent strip");
var recent = JSON.parse(store[Object.keys(store).filter(function(k){return /_recent$/.test(k);})[0]]);
console.assert(recent.join(",") === "a,b", "recent dedup " + recent);
renderModalNav("a");
console.assert(els["char-modal-nav"].innerHTML.indexOf("1 / 4") >= 0, "nav pos");
console.assert(els["char-modal-nav"].innerHTML.indexOf("사아") >= 0, "nav wrap prev");
keyHandler({ key: "ArrowRight", target: { tagName: "DIV" } });
console.assert(opened[opened.length-1] === "b", "arrow next " + opened);
console.log("HARNESS OK");
"""

for hub, p in HUBS.items():
    s = (ROOT / f"site/extra/{hub}/index.html").read_text()
    check(s.count("066-D") >= 3, f"{hub} markers")
    check('data-066d="tools"' in s and 'id="compare-panel"' in s and 'id="recent-strip"' in s, f"{hub} tools html")
    check('id="char-modal-nav"' in s, f"{hub} modal nav")
    check("toggleCompare('" in s or 'toggleCompare(\\' in s, f"{hub} card compare btn")
    check("noteRecent(id); renderModalNav(id);" in s, f"{hub} openChar hook")
    check("renderSortBar(); renderRecent(); renderCompare();" in s, f"{hub} render hook")
    check(s.count('sort: "tier"') == 2, f"{hub} state sort")
    for mode in (["tier", "name", "ver", "rarity"] if hub != "starrail" else ["tier", "name", "rarity"]):
        check(f'data-sort="{mode}"' in s, f"{hub} sort {mode}")
    # 글자 하한: d66 CSS에 11.5px 미만 없음
    css = s[s.find("/* 066-D"):s.find("</style>")]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", css)]
    check(sizes and min(sizes) >= 11.5, f"{hub} font floor {sizes}")
    # div 균형 (도구 블록)
    tools = s[s.find('data-066d="tools"'):s.find('id="roster-grid"')]
    check(tools.count("<div") == tools.count("</div>"), f"{hub} tools div balance")
    # node 하네스: 출하 블록 추출 실행
    block = s[s.find("/* ===== 066-D"):s.find("/* ===== /066-D ===== */")]
    check(len(block) > 2000, f"{hub} block size")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(HARNESS.replace("__BLOCK__", block)); path = f.name
    out = subprocess.run(["node", path], capture_output=True, text=True)
    check(out.returncode == 0 and "HARNESS OK" in out.stdout and "Assertion failed" not in out.stderr,
          f"{hub} harness: {out.stdout} {out.stderr}")

print(f"{passed} passed")
