"""185~187-B: 최종 게이트 문서(docs/185-187b-final-gate.md) 정합성.

문서가 주장하는 PR #314 델타(기준 d6fb7c82 → 헤드 f4f0bd8e, 94파일)가
실제 git 델타와 일치하는지, 운영 마커가 소스에 실재하는지, 병합 순서·
충돌 지점·롤백 절차가 빠짐없이 적혔는지를 고정한다. 병합·배포는 하지 않는다.

실행: python3 -m unittest discover -s tests/185_187b -v
"""
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/185-187b-final-gate.md"
BASE = "d6fb7c82"
HEAD = "f4f0bd8e"
MERGE_ORDER = [314, 316, 319, 321, 318, 320, 324, 326, 327, 328, 311]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class FinalGateDocTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = DOC.read_text(encoding="utf-8")

    def test_merge_order_11_in_sequence(self):
        positions = [self.doc.index(f"#{n}") for n in MERGE_ORDER]
        self.assertEqual(positions, sorted(positions), "184-A 병합 순서가 문서에서 어긋남")

    def test_anchors_and_no_dist(self):
        for token in (BASE, HEAD, "94파일", "추가 40", "수정 54"):
            self.assertIn(token, self.doc, token)
        listed = re.findall(r"^- `([AM])` `([^`]+)`$", self.doc, re.M)
        self.assertEqual(len(listed), 94, "델타 목록은 94건이어야 함")
        self.assertEqual(sum(1 for s, _ in listed if s == "A"), 40)
        self.assertEqual(sum(1 for s, _ in listed if s == "M"), 54)
        for _, path in listed:
            self.assertFalse(path.startswith("dist/"), f"dist 커밋 금지 위반: {path}")

    def test_delta_list_matches_git(self):
        listed = re.findall(r"^- `([AM])` `([^`]+)`$", self.doc, re.M)
        try:
            out = subprocess.run(
                ["git", "diff", "--name-status", f"{BASE}...{HEAD}"],
                cwd=ROOT, capture_output=True, text=True, timeout=30,
            )
        except (OSError, subprocess.TimeoutExpired):
            self.skipTest("git 실행 불가")
        if out.returncode != 0:
            self.skipTest(f"기준 SHA 없음: {out.stderr.strip()[:120]}")
        actual = [tuple(line.split("\t")) for line in out.stdout.splitlines()]
        self.assertEqual(listed, actual, "문서 델타 목록이 실제 git 델타와 다름 — 문서 갱신 필요")

    def test_conflict_hotspots_and_rollback(self):
        for token in (
            "site/extra/lol/index.html", "site/extra/tft/index.html",
            "site/templates/base.html", "scripts/build.py",
            "site/extra/pokemon/index.html", "site/extra/arc-raiders/index.html",
            "site/static/js/chrome.js", "data/tft/meta.json", "CHANGELOG.md",
            "git revert", "force push 금지", "5ca217a",
            "NO-GO", "병합·배포 승인이 아니다",
        ):
            self.assertIn(token, self.doc, token)


class OperationalMarkerTest(unittest.TestCase):
    """§4.2 운영 마커가 현재 소스에 실재해야 배포 후 확인이 의미를 가진다."""

    def test_base_asset_markers(self):
        base = read("site/templates/base.html")
        for name in ("168-169b", "170-171b", "172b", "173-174b", "175-176b"):
            self.assertIn(f"nexa-{name}.css?v={{{{BUILD_ID}}}}", base, name)
            self.assertIn(f"nexa-{name}.js?v={{{{BUILD_ID}}}}", base, name)

    def test_cls_and_dimension_markers(self):
        self.assertIn("#arena:empty{min-height:72px}",
                      read("site/extra/pokemon/index.html"))
        self.assertIn("#wrows:empty { min-height: 4162px; }",
                      read("site/extra/arc-raiders/index.html"))
        chrome = read("site/static/js/chrome.js")
        self.assertIn("device_class", chrome)
        self.assertIn("game_slug", chrome)

    def test_genre_marker(self):
        build = read("scripts/build.py")
        self.assertIn("VIDEO_GAME_GENRES", build)
        self.assertIn("어반 오픈 월드 RPG", build)
        self.assertIn('"MOBA"', build)


if __name__ == "__main__":
    unittest.main()
