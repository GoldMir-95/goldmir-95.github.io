"""120-C: SEO · 성능 · 보안 정적 감사 회귀 테스트."""
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from dist_guard import dist_state  # noqa: E402
DIST = ROOT / "dist"
# 211-A: 도메인 하드코딩 폐기 — config.json site_origin 에서 파생.
ORIGIN = str(json.loads((ROOT / "config.json").read_text(encoding="utf-8")).get("site_origin") or "https://goldmir-95.github.io").rstrip("/")


class Test120cSeoPerfSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if dist_state(ROOT) != "fresh":
            raise unittest.SkipTest("dist/ not built; run python3 scripts/build.py --clean first")

    def test_robots_disallows_api_and_declares_sitemap(self) -> None:
        txt = (DIST / "robots.txt").read_text(encoding="utf-8")
        self.assertRegex(txt, r"(?im)^Disallow:\s*/api/\s*$")
        self.assertRegex(txt, rf"(?im)^Sitemap:\s*{re.escape(ORIGIN)}/sitemap\.xml\s*$")

    def test_sitemap_published_only_unique_origin(self) -> None:
        root = ET.fromstring((DIST / "sitemap.xml").read_text(encoding="utf-8"))
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = [el.text.strip() for el in root.findall(".//s:loc", ns) if el.text]
        self.assertGreaterEqual(len(urls), 100)
        self.assertEqual(len(urls), len(set(urls)), "Duplicate URLs in sitemap.xml")
        for u in urls:
            self.assertTrue(u.startswith(ORIGIN + "/"), f"Unexpected origin in sitemap: {u}")
            low = u.lower()
            for bad in ("draft", "/api/", "404.html"):
                self.assertNotIn(bad, low, f"Non-published URL in sitemap: {u}")

    def test_canonical_jsonld_and_noopener_across_dist(self) -> None:
        root = ET.fromstring((DIST / "sitemap.xml").read_text(encoding="utf-8"))
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        sm_set = {el.text.strip() for el in root.findall(".//s:loc", ns) if el.text}

        for f in sorted(DIST.rglob("*.html")):
            rel = f.relative_to(DIST).as_posix()
            if rel.startswith("google") and rel.endswith(".html"):
                continue
            txt = f.read_text(encoding="utf-8", errors="replace")
            if re.search(r'http-equiv=["\']refresh["\']', txt, re.I):
                continue
            is_noindex = bool(re.search(r'name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', txt, re.I))
            exp = ORIGIN + "/" + ("" if rel == "index.html" else (rel[:-len("index.html")] if rel.endswith("/index.html") else rel))
            if is_noindex:
                self.assertNotIn(exp, sm_set, f"noindex page leaked into sitemap: {exp}")
            elif rel != "404.html":
                m = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)["\']', txt, re.I) or \
                    re.search(r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\']canonical["\']', txt, re.I)
                self.assertIsNotNone(m, f"Missing canonical: {rel}")
                self.assertEqual(m.group(1), exp, f"Canonical mismatch on {rel}")
            for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', txt, re.S | re.I):
                json.loads(m.group(1))
            for m in re.finditer(r'<a\b[^>]*target=["\']_blank["\'][^>]*>', txt, re.I):
                self.assertRegex(m.group(0), r'(?i)rel=["\'][^"\']*noopener', f"Missing rel=noopener in {rel}")

    def test_404_case_insensitive_redirect_and_security_headers(self) -> None:
        nf = (DIST / "404.html").read_text(encoding="utf-8")
        self.assertIn("toLowerCase()", nf)
        self.assertIn("location.replace(", nf)
        headers = (DIST / "_headers").read_text(encoding="utf-8")
        for h in ("X-Content-Type-Options: nosniff", "Referrer-Policy:", "X-Frame-Options: SAMEORIGIN"):
            self.assertIn(h, headers)


if __name__ == "__main__":
    unittest.main()
