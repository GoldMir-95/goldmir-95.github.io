"""141-C 패키지 2: 전 페이지(HTML 162+) 자동 크롤링 & SEO/h1/JSON-LD/이미지 무결성 감사."""
from __future__ import annotations

import functools
import http.server
import json
import os
import re
import threading
import unittest
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[2]
DIST = Path(os.environ.get("NEXA_DIST_DIR", str(ROOT / "dist")))
# 211-A: 도메인 하드코딩 폐기 — config.json site_origin 에서 파생.
ORIGIN = str(json.loads((ROOT / "config.json").read_text(encoding="utf-8")).get("site_origin") or "https://goldmir-95.github.io").rstrip("/")


class _CrawlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.in_jsonld = False
        self.title_buf: list[str] = []
        self.jsonld_buf: list[str] = []
        self.jsonld_blocks: list[str] = []
        self.meta_desc: str | None = None
        self.is_noindex = False
        self.is_refresh = False
        self.canonical: str | None = None
        self.h1_count = 0
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self.in_title = True
        elif t == "h1":
            self.h1_count += 1
        elif t == "meta":
            name = amap.get("name", "").lower()
            if name == "description" and self.meta_desc is None:
                self.meta_desc = amap.get("content", "").strip()
            if name == "robots" and "noindex" in amap.get("content", "").lower():
                self.is_noindex = True
            if amap.get("http-equiv", "").lower() == "refresh":
                self.is_refresh = True
        elif t == "link":
            rel = amap.get("rel", "").lower().split()
            href = amap.get("href", "").strip()
            if "canonical" in rel and href:
                self.canonical = href
            if href and any(r in rel for r in ("stylesheet", "icon", "manifest")):
                self.refs.append(("link", href))
        elif t == "a":
            href = amap.get("href", "").strip()
            if href:
                self.refs.append(("a", href))
        elif t == "img":
            src = amap.get("src", "").strip()
            if src:
                self.refs.append(("img", src))
        elif t == "script":
            if amap.get("type", "").lower() == "application/ld+json":
                self.in_jsonld = True
                self.jsonld_buf = []
            src = amap.get("src", "").strip()
            if src:
                self.refs.append(("script", src))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
        elif t == "script" and self.in_jsonld:
            self.in_jsonld = False
            self.jsonld_blocks.append("".join(self.jsonld_buf))

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_buf.append(data)
        elif self.in_jsonld:
            self.jsonld_buf.append(data)

    @property
    def title(self) -> str:
        return re.sub(r"\s+", " ", "".join(self.title_buf)).strip()


def _resolve(page_rel: str, ref: str) -> Path | None:
    if not ref or ref.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return None
    if ref.startswith(("http://", "https://")):
        if not ref.startswith(ORIGIN + "/"):
            return None
        path = urlparse(ref).path
    elif ref.startswith("//"):
        return None
    else:
        path = urlparse(urljoin("/" + page_rel, ref)).path
    rel_path = path.lstrip("/")
    if not rel_path:
        return DIST / "index.html"
    cand = DIST / rel_path
    if cand.is_file():
        return cand
    if cand.is_dir() and (cand / "index.html").is_file():
        return cand / "index.html"
    if not rel_path.endswith("/") and (DIST / (rel_path + "/index.html")).is_file():
        return DIST / (rel_path + "/index.html")
    return cand


class Test141cFullCrawl(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html_files = sorted(DIST.rglob("*.html"))
        if len(cls.html_files) < 100:
            raise unittest.SkipTest("dist/ not built")
        cls.parsed: dict[str, _CrawlParser] = {}
        for f in cls.html_files:
            rel = f.relative_to(DIST).as_posix()
            if rel.startswith("google") and rel.endswith(".html"):
                continue
            p = _CrawlParser()
            p.feed(f.read_text(encoding="utf-8", errors="replace"))
            cls.parsed[rel] = p

    def test_zero_broken_links_dup_meta_canonical_h1_and_jsonld(self) -> None:
        broken, bad_h1, bad_can = [], [], []
        titles: dict[str, list[str]] = defaultdict(list)
        descs: dict[str, list[str]] = defaultdict(list)
        jsonld_count = 0

        for rel, p in self.parsed.items():
            for tag, ref in p.refs:
                tgt = _resolve(rel, ref)
                if tgt is not None and not tgt.exists():
                    broken.append(f"{rel} <{tag}> -> {ref}")
            for raw in p.jsonld_blocks:
                json.loads(raw)
                jsonld_count += 1
            if p.is_noindex or p.is_refresh or rel == "404.html":
                continue
            titles[p.title].append(rel)
            descs[p.meta_desc or ""].append(rel)
            if p.h1_count != 1:
                bad_h1.append((rel, p.h1_count))
            exp = ORIGIN + "/" + ("" if rel == "index.html" else (rel[:-len("index.html")] if rel.endswith("/index.html") else rel))
            if p.canonical != exp:
                bad_can.append((rel, p.canonical, exp))

        dup_t = {k: v for k, v in titles.items() if len(v) > 1 or not k}
        dup_d = {k: v for k, v in descs.items() if len(v) > 1 or not k}
        self.assertEqual(broken, [], f"Broken internal links: {broken[:10]}")
        self.assertEqual(dup_t, {}, f"Duplicate/empty titles: {list(dup_t.items())[:5]}")
        self.assertEqual(dup_d, {}, f"Duplicate/empty descriptions: {list(dup_d.items())[:5]}")
        self.assertEqual(bad_can, [], f"Canonical mismatches: {bad_can[:5]}")
        self.assertEqual(bad_h1, [], f"Pages with h1_count != 1: {bad_h1[:10]}")
        self.assertGreater(jsonld_count, 100)

    def test_tft_official_synergy_icons_and_visible_images_loaded(self) -> None:
        from playwright.sync_api import sync_playwright

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DIST)))
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                b = p.chromium.launch()
                page = b.new_page(viewport={"width": 1280, "height": 800})
                for u in ("/ko/", "/tft/", "/silver-palace/", "/lol/", "/pokemon/"):
                    page.goto(f"http://127.0.0.1:{port}{u}", wait_until="networkidle")
                    page.wait_for_timeout(150)
                    broken_local = page.evaluate("""() => {
                        return [...document.querySelectorAll('img')].filter(img => {
                            const r = img.getBoundingClientRect();
                            const isLocal = img.src.startsWith(location.origin) || img.src.startsWith('data:');
                            /* 211-A: naturalWidth===0 만이 실제 깨진 이미지. loading=lazy 로 아직 load 이벤트가
                               안 끝난 이미지는 complete=false 여도 naturalWidth>0 인 경우가 있어 오탐이 난다. */
                            return isLocal && r.width > 0 && r.height > 0 && img.naturalWidth === 0;
                        }).map(i => i.getAttribute('src'));
                    }""")
                    self.assertEqual(broken_local, [], f"Broken local visible imgs on {u}: {broken_local[:10]}")
                b.close()
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
