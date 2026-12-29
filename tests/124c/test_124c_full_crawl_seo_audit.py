"""124-C: 전 페이지(HTML 162+) 내부 링크·중복 title/description·canonical·JSON-LD 자동 크롤링 감사."""
from __future__ import annotations

import json
import re
import sys
import unittest
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from dist_guard import dist_state  # noqa: E402
DIST = ROOT / "dist"
# 211-A: 도메인 하드코딩 폐기 — config.json site_origin 에서 파생.
ORIGIN = str(json.loads((ROOT / "config.json").read_text(encoding="utf-8")).get("site_origin") or "https://goldmir-95.github.io").rstrip("/")


class _PageInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.in_jsonld = False
        self.title_parts: list[str] = []
        self.jsonld_buf: list[str] = []
        self.jsonld_blocks: list[str] = []
        self.meta_desc: str | None = None
        self.is_noindex = False
        self.is_refresh = False
        self.canonical: str | None = None
        self.internal_refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self.in_title = True
        elif t == "meta":
            name = amap.get("name", "").lower()
            http_equiv = amap.get("http-equiv", "").lower()
            content = amap.get("content", "")
            if name == "description" and self.meta_desc is None:
                self.meta_desc = content.strip()
            if name == "robots" and "noindex" in content.lower():
                self.is_noindex = True
            if http_equiv == "refresh":
                self.is_refresh = True
        elif t == "link":
            rel = amap.get("rel", "").lower().split()
            href = amap.get("href", "").strip()
            if "canonical" in rel and href:
                self.canonical = href
            if href and any(r in rel for r in ("stylesheet", "icon", "manifest")):
                self.internal_refs.append(("link", href))
        elif t == "a":
            href = amap.get("href", "").strip()
            if href:
                self.internal_refs.append(("a", href))
        elif t == "img":
            src = amap.get("src", "").strip()
            if src:
                self.internal_refs.append(("img", src))
        elif t == "script":
            stype = amap.get("type", "").lower()
            if stype == "application/ld+json":
                self.in_jsonld = True
                self.jsonld_buf = []
            src = amap.get("src", "").strip()
            if src:
                self.internal_refs.append(("script", src))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
        elif t == "script" and self.in_jsonld:
            self.in_jsonld = False
            self.jsonld_blocks.append("".join(self.jsonld_buf))

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        elif self.in_jsonld:
            self.jsonld_buf.append(data)

    @property
    def title(self) -> str:
        return re.sub(r"\s+", " ", "".join(self.title_parts)).strip()


def _resolve_internal_target(page_rel: str, ref: str) -> Path | None:
    if not ref or ref.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return None
    if ref.startswith("http://") or ref.startswith("https://"):
        if not ref.startswith(ORIGIN + "/"):
            return None
        path = urlparse(ref).path
    elif ref.startswith("//"):
        return None
    else:
        base = "/" + page_rel
        path = urlparse(urljoin(base, ref)).path
    rel_path = path.lstrip("/")
    if not rel_path:
        return DIST / "index.html"
    candidate = DIST / rel_path
    if candidate.is_file():
        return candidate
    if candidate.is_dir() and (candidate / "index.html").is_file():
        return candidate / "index.html"
    if not rel_path.endswith("/") and (DIST / (rel_path + "/index.html")).is_file():
        return DIST / (rel_path + "/index.html")
    return candidate  # does not exist -> broken


class Test124cFullCrawlSeoAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if dist_state(ROOT) != "fresh":
            raise unittest.SkipTest("dist/ not built; run python3 scripts/build.py --clean first")
        cls.html_files = sorted(DIST.rglob("*.html"))
        cls.parsed: dict[str, _PageInspector] = {}
        for f in cls.html_files:
            rel = f.relative_to(DIST).as_posix()
            if rel.startswith("google") and rel.endswith(".html"):
                continue
            p = _PageInspector()
            p.feed(f.read_text(encoding="utf-8", errors="replace"))
            cls.parsed[rel] = p

    def test_zero_broken_internal_links_and_assets(self) -> None:
        broken: list[str] = []
        for rel, p in self.parsed.items():
            for tag, ref in p.internal_refs:
                target = _resolve_internal_target(rel, ref)
                if target is not None and not target.exists():
                    broken.append(f"{rel} <{tag}> -> {ref}")
        self.assertEqual(broken, [], f"Broken internal refs ({len(broken)}): {broken[:15]}")

    def test_zero_duplicate_titles_and_descriptions_on_indexable_pages(self) -> None:
        titles: dict[str, list[str]] = defaultdict(list)
        descs: dict[str, list[str]] = defaultdict(list)
        for rel, p in self.parsed.items():
            if p.is_noindex or p.is_refresh or rel == "404.html":
                continue
            self.assertTrue(p.title, f"Empty <title> on {rel}")
            self.assertTrue(p.meta_desc, f"Empty <meta description> on {rel}")
            titles[p.title].append(rel)
            if p.meta_desc:
                descs[p.meta_desc].append(rel)
        dup_titles = {k: v for k, v in titles.items() if len(v) > 1}
        dup_descs = {k: v for k, v in descs.items() if len(v) > 1}
        self.assertEqual(dup_titles, {}, f"Duplicate <title>: {list(dup_titles.items())[:10]}")
        self.assertEqual(dup_descs, {}, f"Duplicate <meta description>: {list(dup_descs.items())[:10]}")

    def test_canonical_matches_and_jsonld_valid_across_all_html(self) -> None:
        for rel, p in self.parsed.items():
            for raw in p.jsonld_blocks:
                obj = json.loads(raw)
                items = obj if isinstance(obj, list) else [obj]
                for item in items:
                    self.assertIsInstance(item, dict, f"Non-dict JSON-LD on {rel}")
                    self.assertIn("@context", item, f"Missing @context in JSON-LD on {rel}")
                    self.assertTrue("@type" in item or "@graph" in item, f"Missing @type/@graph on {rel}")
            if p.is_noindex or p.is_refresh or rel == "404.html":
                continue
            exp = ORIGIN + "/" + ("" if rel == "index.html" else (rel[:-len("index.html")] if rel.endswith("/index.html") else rel))
            self.assertEqual(p.canonical, exp, f"Canonical mismatch on {rel}")


if __name__ == "__main__":
    unittest.main()
