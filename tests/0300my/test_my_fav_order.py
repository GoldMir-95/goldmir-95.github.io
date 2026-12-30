import json, pathlib, subprocess, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/my/index.html").read_text(encoding="utf-8")

class FavOrder(unittest.TestCase):
    def test_ui_present(self):
        for token in ['id="fav-order-note"', 'data-fav-move="-1"', 'data-fav-move="1"',
                      "data-fav-move-slug", "my-fav-rank", "한 칸 앞으로", "한 칸 뒤로",
                      "moveFav: moveFav"]:
            self.assertIn(token, HTML)
        # 끝 항목은 비활성화, 1개 이하에서는 순서 행을 그리지 않음
        self.assertIn("state.favs.length > 1", HTML)
        self.assertIn("i === state.favs.length - 1 ? ' disabled'", HTML)

    def test_move_logic_node(self):
        start = HTML.index("function moveFav(slug, dir)")
        end = HTML.index("/* 실행 취소 — 전체 스냅샷으로 덮어쓰지 않고", start)
        module = HTML[start:end]
        harness = """
var LS = { favs: "nexa:favs:v1" };
var READ_FAIL_MSG = "read fail", SAVE_FAIL_MSG = "save fail";
var KNOWN = { lol: 1, tft: 1, wuwa: 1, genshin: 1 };
var store = {}, toasts = [], state = { favs: [] };
function isKnownFavSlug(s) { return !!KNOWN[s]; }
function readStored(k) {
  if (!(k in store)) return { status: "missing" };
  if (store[k] === "__READ_ERROR__") return { status: "read_error" };
  try { return { status: "ok", value: JSON.parse(store[k]), raw: store[k] }; }
  catch (e) { return { status: "corrupt", raw: store[k] }; }
}
function backupCorrupt() {}
function writeJSON(k, v) { store[k] = JSON.stringify(v); return true; }
function normalizeFavItems(raw) {
  var out = [], seen = {};
  (raw || []).forEach(function (it) {
    if (!it || !it.slug || !KNOWN[it.slug] || seen[it.slug]) return;
    seen[it.slug] = 1; out.push({ slug: String(it.slug) });
  });
  return out;
}
function refreshFavViews() {}
function renderOneFlowMy() {}
function renderFavs() {}
function showToast(m) { toasts.push(m); }
function gameOf(s) { return { name: s.toUpperCase() }; }
function cssAttrVal(v) { return String(v); }
var document = { querySelector: function () { return null; } };
""" + module + """
function slugs() { return JSON.parse(store["nexa:favs:v1"]).map(function (x) { return x && x.slug; }); }
var out = {};
// 옛 slug·중복이 섞여 있어도 유효 항목 둘의 자리만 맞바꾸고 나머지는 원형 유지
store["nexa:favs:v1"] = JSON.stringify([{slug:"lol"},{slug:"old-game"},{slug:"tft"},{slug:"lol"},{slug:"wuwa",name:"명조"}]);
out.moved = moveFav("wuwa", -1);
out.afterMove = slugs();
out.stateFavs = state.favs.map(function (f) { return f.slug; });
// 양 끝에서는 no-op
out.atFront = moveFav("lol", -1);
out.atBack = moveFav("tft", 1);
out.afterEnds = slugs();
// 잘못된 방향·없는 게임
out.badDir = moveFav("lol", 2);
out.missing = moveFav("genshin", 1);
// 손상값·읽기 오류에서는 덮어쓰지 않음
store["nexa:favs:v1"] = "{broken";
out.corrupt = moveFav("lol", 1);
out.corruptKept = store["nexa:favs:v1"];
store["nexa:favs:v1"] = "__READ_ERROR__";
out.readError = moveFav("lol", 1);
out.readErrorKept = store["nexa:favs:v1"];
// 객체가 아닌 저장값도 덮어쓰지 않음
store["nexa:favs:v1"] = JSON.stringify({ lol: true });
out.nonArray = moveFav("lol", 1);
out.nonArrayKept = store["nexa:favs:v1"];
out.toasts = toasts;
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["moved"])
        self.assertEqual(out["afterMove"], ["lol", "old-game", "wuwa", "lol", "tft"])
        self.assertEqual(out["stateFavs"], ["lol", "wuwa", "tft"])
        self.assertFalse(out["atFront"]); self.assertFalse(out["atBack"])
        self.assertEqual(out["afterEnds"], out["afterMove"])
        self.assertFalse(out["badDir"]); self.assertFalse(out["missing"])
        self.assertFalse(out["corrupt"]); self.assertEqual(out["corruptKept"], "{broken")
        self.assertFalse(out["readError"]); self.assertEqual(out["readErrorKept"], "__READ_ERROR__")
        self.assertFalse(out["nonArray"])
        self.assertEqual(json.loads(out["nonArrayKept"]), {"lol": True})

if __name__ == "__main__":
    unittest.main()
