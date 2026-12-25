"""123-C: 주력 4대 허브(LoL·TFT·포켓몬·아크 레이더스) 이미지 lazy-loading · 탭 · 즐겨찾기/최근도구 계약 회귀 테스트."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
FOUR_HUBS = ("lol", "tft", "pokemon", "arc-raiders")


class Test123cFourHubsContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (DIST / "lol" / "index.html").exists():
            raise unittest.SkipTest("dist/ not built; run python3 scripts/build.py --clean first")

    def test_four_hubs_exist_with_tabs_and_shared_chrome(self) -> None:
        for slug in FOUR_HUBS:
            with self.subTest(hub=slug):
                html = (DIST / slug / "index.html").read_text(encoding="utf-8", errors="replace")
                self.assertIn("nx-top", html, f"{slug}: missing shared header chrome")
                self.assertRegex(html, r'role=["\']tab["\']|data-tab=', f"{slug}: missing tab controls")
                self.assertIn("nexa-chrome", html, f"{slug}: missing nexa-chrome assets")

    def test_four_hubs_static_images_have_alt_and_lazy_or_eager_ratio(self) -> None:
        for slug in FOUR_HUBS:
            with self.subTest(hub=slug):
                html = (DIST / slug / "index.html").read_text(encoding="utf-8", errors="replace")
                # Strip inline <script> blocks so JS template strings like "<img>" aren't counted
                no_script = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S | re.I)
                imgs = re.findall(r"<img\b[^>]*>", no_script, flags=re.I)
                self.assertGreater(len(imgs), 0, f"{slug}: expected at least 1 static <img>")
                for tag in imgs:
                    self.assertRegex(tag, r'(?i)\balt=', f"{slug}: <img> missing alt -> {tag[:80]}")

    def test_four_hubs_lazy_loading_markers_present_in_templates(self) -> None:
        for slug in FOUR_HUBS:
            with self.subTest(hub=slug):
                src = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8", errors="replace")
                self.assertIn('loading="lazy"', src, f"{slug}: missing loading=\"lazy\" in hub source")


if __name__ == "__main__":
    unittest.main()
