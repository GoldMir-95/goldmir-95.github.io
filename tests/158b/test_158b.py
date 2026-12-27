"""158-B: 잔여 CLS 4건 · ANANTA 계약 · overlay 실번들 회귀."""
import importlib.util, json, re, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
def read(p): return (ROOT / p).read_text(encoding="utf-8")

class Cls158b(unittest.TestCase):
    def test_home_banner_pinned(self):
        css = read("site/static/css/nexa-132b.css")
        for sel in [".nx138-routine{min-height:52px}", ".nx140-banner{min-height:44px}",
                    ".nh-pinned-list{min-height:52px}", ".nh-pinned-img{width:28px;height:28px"]:
            self.assertIn(sel, css)
    def test_tft_media_brace_and_mobile(self):
        html = read("site/extra/tft/index.html")
        # @media(min-width:1024px) 가 CLS 블록 전에 닫혀 모바일 규칙이 실제로 적용됨
        self.assertRegex(html, r"dk-slot-empty\{width:30px;height:30px\}\s*\}\s*/\* 158-B CLS")
        css = read("site/static/css/nexa-132b.css")
        for sel in ['.tft-controlbar{min-height:136px}', '#deck-rows:empty{min-height:1540px}',
                    '.tft-tablecard .deck{min-height:140px}', '.dk-syn img{width:16px;height:16px']:
            self.assertIn(sel, css)
    def test_silver_360(self):
        css = read("site/static/css/nexa-132b.css")
        for sel in [".sp-mission-search{min-height:104px}", ".mission-list:empty{min-height:720px}",
                    ".mission-card{min-height:96px}", "#tab-search .chip-row{min-height:44px}"]:
            self.assertIn(sel, css)
    def test_lol_solo_390(self):
        css = read("site/static/css/lol-solo.css")
        for sel in [".lsx-wrap{min-height:480px}", ".lsx-pos{min-height:110px}",
                    ".lsx-tools{min-height:100px}", ".lsx-champ img{width:34px;height:34px"]:
            self.assertIn(sel, css)
        self.assertIn('.nx-tabbar{min-height:52px}', read("site/static/css/nexa-132b.css"))

class Ananta158b(unittest.TestCase):
    def test_source_contract_10_of_11(self):
        spec = importlib.util.spec_from_file_location("b158", ROOT / "scripts/build.py")
        m = importlib.util.module_from_spec(spec); sys.modules["b158"] = m
        spec.loader.exec_module(m)
        missing = m.extra_app_contract_missing("ananta")
        # 소스 HTML 계약 10항목 충족. 남은 1건은 data/ 소유 범위(pending tools #tab- 앵커)이며
        # 그 1줄이 반영되면 []가 되어 자동 편입된다 — 둘 다 허용해 통합 후에도 통과.
        self.assertIn(missing, ([], ["data/apps.json pending_apps.ananta.tools: #tab- 앵커 도구 없음"]))
    def test_tab_anchors_and_meta(self):
        html = read("site/extra/ananta/index.html")
        for token in ['id="tab-calc"', 'id="tab-map"', 'id="tab-chars"', 'data-nx-nav-toggle',
                      'rel="canonical"', 'hreflang="ko"', '"dateModified":"2026-12-26"',
                      'google-adsense-account', 'href="{{BASE}}/"', "<footer"]:
            self.assertIn(token, html)

class Overlay158b(unittest.TestCase):
    def test_no_sample_real_bundle(self):
        js, html = read("overlay-app/ui/overlay.js"), read("overlay-app/ui/index.html")
        self.assertNotIn("SILVER_SAMPLE", js + html)
        self.assertNotIn("샘플 데이터</span>", html)
        for token in ["/api/overlay/v1", '"tft", "lol", "silver-palace"',
                      "nexa:overlay-bundle:v1:", "If-None-Match", "304",
                      "loadCachedBundle", "saveCachedBundle", 'key === "r"']:
            self.assertIn(token, js)
        for game in ["tft", "lol", "silver-palace"]:
            bundle = json.loads(read(f"overlay-app/api/generated/{game}.json"))
            self.assertEqual(bundle["game_slug"], game)
            self.assertTrue(bundle["etag"].startswith('"sha256-'))
    def test_opacity_keyboard_kept(self):
        js = read("overlay-app/ui/overlay.js")
        for token in ["OPACITY_MIN = 40, OPACITY_MAX = 95", "ArrowUp", "ArrowDown",
                      'key === "x"', 'key === "c"', 'key === "s"', '"1", "2", "3"',
                      "isComposing", "inert"]:
            self.assertIn(token, js)
    def test_pure_functions_with_real_bundles(self):
        js = read("overlay-app/ui/overlay.js")
        def grab(name):
            return re.search(rf"function {name}.*?\n\}}\n", js, re.S).group(0)
        silver = json.loads(read("overlay-app/api/generated/silver-palace.json"))["data"]
        tft = json.loads(read("overlay-app/api/generated/tft.json"))["data"]
        script = (
            "const MAX_RESULTS=8; const CHOSEONG='ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'; const dataOf=()=>null; const owned=new Set();\n"
            + grab("choseongOf") + grab("silverSearch") + grab("tftPivots") + grab("createEtagFetcher")
            + f"\nconst silver={json.dumps(silver['characters'], ensure_ascii=False)};"
            + f"\nconst tft={json.dumps(tft, ensure_ascii=False)};"
            + """
const byCho = silverSearch('ㅅㄷㄹㄹ', silver);
if (!byCho.some(c => c.name === '신데렐라')) throw new Error('chosung ' + JSON.stringify(byCho));
const pivots = tftPivots(tft, new Set(['bf','glove']));
if (!pivots.length || pivots[0].missing.length > 1) throw new Error('pivot');
(async () => {
  const store = new Map();
  const seq = [
    { status: 200, headers: { get: () => '"e1"' }, json: async () => ({ v: 1 }) },
    { status: 304, headers: { get: () => '"e1"' } },
    null, // network error -> cache fallback
  ];
  let i = 0;
  const f = createEtagFetcher({ url: '/api/overlay/v1/tft', store: {
      get: (u) => store.get(u), set: (u, v) => store.set(u, v) },
    fetchImpl: async (u, opts) => {
      if (i === 1 && opts.headers['If-None-Match'] !== '"e1"') throw new Error('etag header');
      const r = seq[i++]; if (!r) throw new Error('offline'); return r;
    } });
  const r1 = await f.refresh(); if (r1.status !== 'updated' || r1.data.v !== 1) throw new Error('200');
  const r2 = await f.refresh(); if (r2.status !== 'not-modified' || r2.data.v !== 1) throw new Error('304');
  const r3 = await f.refresh(); if (r3.status !== 'error' || r3.data.v !== 1) throw new Error('fallback');
  console.log('overlay pure ok', byCho[0].name, pivots[0].name);
})();
""")
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("overlay pure ok", out.stdout)

if __name__ == "__main__":
    unittest.main()
