"""201-B 묶음1: 3줄 복사 URL 404 회귀 — 5대 허브 복사 URL 404 0건.

결함: 실버 팰리스 '3줄 답변 복사'의 바로보기 URL이
/ko/silver-palace/missions/<slug>/ 였으나 정적 배포에 그 하위 페이지가 없어 404.
수정: 실제로 열리는 허브 정규 URL + #tab-search&mission=<slug> 딥링크,
열 때 openTabFromLocation 이 해당 임무를 복원한다.

5대 허브(복사/공유 URL을 만드는 곳): silver-palace·genshin·starrail·wuwa·maplestory.
각 허브의 location.origin 기반 복사 URL이 허브 경로 뒤에 가짜 하위 경로(/...)를
붙이지 않는지, 정규(canonical) 허브 경로가 실제 site/extra 페이지와 일치하는지 본다.

실행: python3 -m unittest discover -s tests/201b -v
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
        """location.pathname 뒤에 '/하위경로'를 붙이는 복사 URL = 404 후보, 0건."""
        bad = []
        for hub in HUBS:
            src = read(f"site/extra/{hub}/index.html")
            for m in re.finditer(r"location\.pathname[^\n;]*", src):
                expr = m.group(0)
                # pathname(.replace(...))? + "/..." 형태만 결함. "?.."/"#.."/변수는 허용.
                if re.search(r'location\.pathname(?:\.replace\([^)]*\))?\s*\+\s*"/', expr):
                    bad.append(f"{hub}: {expr.strip()}")
                if '"/missions/"' in expr:
                    bad.append(f"{hub}: {expr.strip()}")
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

    def test_deep_link_restore(self):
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


if __name__ == "__main__":
    unittest.main()
