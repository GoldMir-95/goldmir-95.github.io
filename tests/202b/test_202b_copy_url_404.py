"""202-B 묶음1: 3줄 복사 URL 404 회귀 — 5대 주력 허브 복사 URL 404 0건.

결함: 실버 팰리스 '3줄 답변 복사'의 바로보기 URL이
/ko/silver-palace/missions/<slug>/ 였으나 정적 배포에 그 하위 페이지가 없어 404.
수정(201-B PR #355 델타를 202 기준에 맞게 완성): 실제로 열리는 허브 정규 URL
+ #tab-search&mission=<slug> 앵커 딥링크, 열 때 openTabFromLocation 이 복원.

5대 주력 허브(복사/공유 URL을 만드는 곳):
silver-palace·genshin·starrail·wuwa·maplestory.
각 허브의 location.origin 기반 복사 URL이 허브 경로 뒤에 가짜 하위 경로(/...)를
붙이지 않는지, canonical 허브 경로가 실제 site/extra 페이지와 일치하는지,
공유 JS(site/static/js)도 같은 결함이 없는지 본다.
실버 딥링크는 node로 실제 함수를 실행해 전 공개 임무 URL이 허브 정규 경로뿐인지,
복원 로직이 유효 slug만 선택하고 무효 slug는 무시하는지 확정한다.

실행: python3 -m unittest discover -s tests/202b -v
"""
import json
import pathlib
import re
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
HUBS = ["silver-palace", "genshin", "starrail", "wuwa", "maplestory"]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def fake_subpath_exprs(src):
    """location.pathname 뒤에 '/하위경로'를 이어 붙이는 식 = 404 후보."""
    bad = []
    for m in re.finditer(r"location\.pathname[^\n;]*", src):
        expr = m.group(0)
        # pathname(.replace(...))? + "/..." 형태만 결함. "?.."/"#.."/변수는 허용.
        if re.search(r'location\.pathname(?:\.replace\([^)]*\))?\s*\+\s*"/', expr):
            bad.append(expr.strip())
        if '"/missions/"' in expr:
            bad.append(expr.strip())
    return bad


class FiveHubCopyUrlTest(unittest.TestCase):
    def test_canonical_hub_path_actually_exists(self):
        for hub in HUBS:
            with self.subTest(hub=hub):
                self.assertTrue((ROOT / f"site/extra/{hub}/index.html").exists())
                src = read(f"site/extra/{hub}/index.html")
                self.assertIn(
                    f'<link rel="canonical" href="{{{{ORIGIN}}}}{{{{BASE}}}}/{hub}/">',
                    src,
                )

    def test_no_copy_url_appends_fake_subpath(self):
        bad = []
        for hub in HUBS:
            bad += [f"{hub}: {e}" for e in
                    fake_subpath_exprs(read(f"site/extra/{hub}/index.html"))]
        for js in sorted((ROOT / "site/static/js").glob("*.js")):
            bad += [f"{js.name}: {e}" for e in
                    fake_subpath_exprs(js.read_text(encoding="utf-8"))]
        self.assertEqual(bad, [])

    def test_each_hub_has_copy_url_construction(self):
        for hub in HUBS:
            with self.subTest(hub=hub):
                self.assertIn("location.origin", read(f"site/extra/{hub}/index.html"))


class SilverShareUrlTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = read("site/extra/silver-palace/index.html")

    def test_no_fake_missions_path_anywhere(self):
        self.assertNotIn('"/missions/"', self.src)
        self.assertNotIn("/silver-palace/missions/", self.src)

    def test_share_url_is_hub_deep_link(self):
        m = re.search(r"function shareUrlFor\(slug\) \{.*?\n\}", self.src, re.S)
        self.assertIsNotNone(m)
        body = m.group(0)
        self.assertIn('"#tab-search&mission=" + encodeURIComponent(slug)', body)
        self.assertIn('replace(/index\\.html$/, "")', body)

    def test_deep_link_restore_wired(self):
        self.assertIn("mission=([^&]+)", self.src)
        self.assertIn("getPublishedMissions().some(m => m.slug === missionSlug)", self.src)
        self.assertIn("selectedSlug = missionSlug;", self.src)

    @unittest.skipUnless(shutil.which("node"), "node 없음")
    def test_share_url_for_all_published_missions_opens_hub(self):
        fn = re.search(r"function shareUrlFor\(slug\) \{.*?\n\}", self.src, re.S).group(0)
        rows = json.loads(read("data/game-data/silver-palace/missions.json"))["rows"]
        slugs = [r["slug"] for r in rows if r.get("status") == "published"]
        self.assertTrue(slugs)
        cases = [
            "/ko/silver-palace/",
            "/silver-palace/",
            "/silver-palace/index.html",
            "/ko/silver-palace",
        ]
        script = (
            "const cases=%s, slugs=%s;\n%s\n"
            "for (const p of cases) for (const s of slugs) {\n"
            "  global.location={origin:'https://goldmir-95.github.io',pathname:p};\n"
            "  console.log(shareUrlFor(s));\n}\n"
        ) % (json.dumps(cases), json.dumps(slugs), fn)
        out = subprocess.run(
            ["node", "-e", script], capture_output=True, text=True, timeout=30
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        urls = out.stdout.strip().splitlines()
        self.assertEqual(len(urls), len(cases) * len(slugs))
        open_paths = {"/ko/silver-palace/", "/silver-palace/"}
        for url in urls:
            path, _, frag = url.partition("#")
            path = path.removeprefix("https://goldmir-95.github.io")
            # 404 0건: 경로는 실제 허브 정규 경로뿐, 임무는 해시 딥링크로만
            self.assertIn(path, open_paths, url)
            self.assertNotIn("/missions/", url)
            self.assertRegex(frag, r"^tab-search&mission=[^&]+$")

    @unittest.skipUnless(shutil.which("node"), "node 없음")
    def test_deep_link_restore_executes(self):
        """openTabFromLocation 실실행: 유효 slug 복원, 무효 slug 무시."""
        fn = re.search(
            r"function openTabFromLocation\(\) \{.*?\n\}", self.src, re.S
        ).group(0)
        rows = json.loads(read("data/game-data/silver-palace/missions.json"))["rows"]
        slug = next(r["slug"] for r in rows if r.get("status") == "published")
        script = """
let selectedSlug = "", currentQuery = "x", currentFilter = "fav";
let tabs = [], renders = 0;
const els = { "tab-search": {}, "search-input": { value: "x" },
              "clear-search-btn": { hidden: false } };
global.document = {
  getElementById: id => els[id] || null,
  querySelectorAll: () => [{ dataset: { filter: "all" },
    classList: { toggle: (c, on) => { if (!on) throw new Error("filter"); } } }],
};
function switchTab(t) { tabs.push(t); }
function getPublishedMissions() { return [{ slug: %s }]; }
function renderSearchWorkspace() { renders++; }
%s
global.location = { hash: "#tab-search&mission=" + %s, search: "" };
openTabFromLocation();
console.log(JSON.stringify({ selectedSlug, currentQuery, currentFilter,
  input: els["search-input"].value, tabs, renders }));
selectedSlug = ""; tabs = []; renders = 0;
global.location = { hash: "#tab-search&mission=no-such-mission", search: "" };
openTabFromLocation();
console.log(JSON.stringify({ selectedSlug, renders }));
""" % (json.dumps(slug), fn, json.dumps(slug))
        out = subprocess.run(
            ["node", "-e", script], capture_output=True, text=True, timeout=30
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        ok, bad = [json.loads(line) for line in out.stdout.strip().splitlines()]
        self.assertEqual(ok["selectedSlug"], slug)
        self.assertEqual((ok["currentQuery"], ok["currentFilter"], ok["input"]),
                         ("", "all", ""))
        self.assertIn("search", ok["tabs"])
        self.assertEqual(ok["renders"], 1)
        self.assertEqual(bad, {"selectedSlug": "", "renders": 0})


if __name__ == "__main__":
    unittest.main()
