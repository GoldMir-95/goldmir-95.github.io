"""143-C: 실환경 전 페이지 SEO 크롤링(깨진 링크·중복 메타·canonical·JSON-LD 0) + CWV(LCP < 2.5s, CLS < 0.1) + GA4 동의 게이트."""
from __future__ import annotations

import functools
import http.server
import json
import os
import re
import sys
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


class _SeoParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_t = False
        self.in_ld = False
        self.t_buf: list[str] = []
        self.ld_buf: list[str] = []
        self.ld_blocks: list[str] = []
        self.desc: str | None = None
        self.canonical: str | None = None
        self.noindex = False
        self.refresh = False
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        a = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self.in_t = True
        elif t == "meta":
            if a.get("name", "").lower() == "description" and self.desc is None:
                self.desc = a.get("content", "").strip()
            if a.get("name", "").lower() == "robots" and "noindex" in a.get("content", "").lower():
                self.noindex = True
            if a.get("http-equiv", "").lower() == "refresh":
                self.refresh = True
        elif t == "link":
            rel = a.get("rel", "").lower().split()
            href = a.get("href", "").strip()
            if "canonical" in rel and href:
                self.canonical = href
            if href and any(r in rel for r in ("stylesheet", "icon", "manifest")):
                self.refs.append(("link", href))
        elif t == "a" and a.get("href"):
            self.refs.append(("a", a["href"].strip()))
        elif t == "img" and a.get("src"):
            self.refs.append(("img", a["src"].strip()))
        elif t == "script":
            if a.get("type", "").lower() == "application/ld+json":
                self.in_ld = True
                self.ld_buf = []
            if a.get("src"):
                self.refs.append(("script", a["src"].strip()))

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_t = False
        elif tag.lower() == "script" and self.in_ld:
            self.in_ld = False
            self.ld_blocks.append("".join(self.ld_buf))

    def handle_data(self, data: str) -> None:
        if self.in_t:
            self.t_buf.append(data)
        elif self.in_ld:
            self.ld_buf.append(data)

    @property
    def title(self) -> str:
        return re.sub(r"\s+", " ", "".join(self.t_buf)).strip()


def _resolve(rel: str, ref: str) -> Path | None:
    if not ref or ref.startswith(("#", "mailto:", "tel:", "javascript:", "data:", "//")):
        return None
    if ref.startswith(("http://", "https://")):
        if not ref.startswith(ORIGIN + "/"):
            return None
        path = urlparse(ref).path
    else:
        path = urlparse(urljoin("/" + rel, ref)).path
    rp = path.lstrip("/")
    if not rp:
        return DIST / "index.html"
    cand = DIST / rp
    if cand.is_file():
        return cand
    if cand.is_dir() and (cand / "index.html").is_file():
        return cand / "index.html"
    if not rp.endswith("/") and (DIST / (rp + "/index.html")).is_file():
        return DIST / (rp + "/index.html")
    return cand


class Test143cSeoCwvAudit(unittest.TestCase):
    def test_full_site_seo_crawl_zero_broken_dup_canonical_jsonld(self) -> None:
        files = sorted(DIST.rglob("*.html"))
        if len(files) < 100:
            self.skipTest("dist/ not built")
        broken, bad_can = [], []
        titles: dict[str, list[str]] = defaultdict(list)
        descs: dict[str, list[str]] = defaultdict(list)
        for f in files:
            rel = f.relative_to(DIST).as_posix()
            if rel.startswith("google") and rel.endswith(".html"):
                continue
            p = _SeoParser()
            p.feed(f.read_text(encoding="utf-8", errors="replace"))
            for tag, ref in p.refs:
                tgt = _resolve(rel, ref)
                if tgt is not None and not tgt.exists():
                    broken.append(f"{rel} <{tag}> -> {ref}")
            for raw in p.ld_blocks:
                json.loads(raw)
            if p.noindex or p.refresh or rel == "404.html":
                continue
            titles[p.title].append(rel)
            descs[p.desc or ""].append(rel)
            exp = ORIGIN + "/" + ("" if rel == "index.html" else (rel[:-len("index.html")] if rel.endswith("/index.html") else rel))
            if p.canonical != exp:
                bad_can.append((rel, p.canonical, exp))
        self.assertEqual(broken, [])
        self.assertEqual({k: v for k, v in titles.items() if len(v) > 1 or not k}, {})
        self.assertEqual({k: v for k, v in descs.items() if len(v) > 1 or not k}, {})
        self.assertEqual(bad_can, [])

    def test_cwv_lcp_under_2_5s_cls_under_0_1_and_ga4_consent_gate(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import build as build_mod

        snippet = build_mod.ga4_loader_snippet("G-NEXA143TEST", "goldmir-95.github.io")
        self.assertIn("window.__NEXA_GA4_LOADED__", snippet)
        self.assertIn("window.__NEXA_PV_FORWARDED__", snippet)

        if not (DIST / "ko" / "index.html").exists():
            self.skipTest("dist/ not built")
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
                for w, h in ((390, 844), (1280, 800)):
                    ctx = b.new_context(viewport={"width": w, "height": h})
                    ctx.add_init_script("""
                        window.__cls = 0; window.__lcp = 0;
                        try {
                          new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({type:'layout-shift', buffered:true});
                          new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = Math.max(window.__lcp, e.startTime); }).observe({type:'largest-contentful-paint', buffered:true});
                        } catch (e) {}
                    """)
                    page = ctx.new_page()
                    for u in ("/ko/", "/lol/", "/pokemon/", "/silver-palace/"):
                        resp = page.goto(f"http://127.0.0.1:{port}{u}", wait_until="domcontentloaded")
                        page.wait_for_timeout(160)
                        m = page.evaluate("({ov: document.documentElement.scrollWidth - document.documentElement.clientWidth, cls: Number((window.__cls||0).toFixed(4)), lcpMs: Math.round(window.__lcp||0)})")
                        self.assertEqual(resp.status, 200)
                        self.assertLessEqual(m["ov"], 0, f"{u}@{w} overflow")
                        self.assertLess(m["cls"], 0.1, f"{u}@{w} CLS={m['cls']}")
                        self.assertLess(m["lcpMs"], 2500, f"{u}@{w} LCP={m['lcpMs']}ms")
                    ctx.close()
                b.close()
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
