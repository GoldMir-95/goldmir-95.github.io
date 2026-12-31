#!/usr/bin/env python3
"""220-A 회귀 테스트 — 루트 `/` 색인 기준선 · `/ko/<허브>/` 301 · sitemap lastmod 신선도 · i18n 2.12.0.

    python3 -m pytest tests/220a -v

검증 층
  1) 루트 `/` — noindex 제거(index,follow) · lang="ko" · canonical `https://tierq.pages.dev/` ·
     og:url == canonical · hreflang ko/en/zh-Hant/x-default · JSON-LD WebSite
  2) `_redirects` — site/_redirects 원본 + dist/_redirects 복사 · 모든 /ko/<허브>/ 301 대상이 dist 에 실재 ·
     실제 페이지가 없는 독립 허브 전수 커버 · 치환되지 않은 자리표시자 0
  3) sitemap lastmod — 선언값(apps.json updated / game_meta.updated_at)만 보지 않고
     실제 데이터 기준일(patch-pipeline checked_at · data checked_at/updated)을 반영.
     extra 허브 JSON-LD dateModified · 화면 <time> · sitemap lastmod 세 값이 일치.
  4) data/i18n.json `hub.arc-raiders.release` 3언어 2.12.0 (2.11.0 잔존 0)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "tests"))
from dist_guard import dist_state  # noqa: E402

CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = str(CONFIG["site_origin"]).rstrip("/")
LANGS = CONFIG["languages"]
SM_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _sitemap() -> dict[str, str]:
    root = ET.parse(DIST / "sitemap.xml").getroot()
    return {(e.find("s:loc", SM_NS).text or "").strip(): (e.find("s:lastmod", SM_NS).text or "").strip()
            for e in root.findall("s:url", SM_NS)}


# 229-A: 고정 날짜 기대값(2026-12-29·12-30) 대신 데이터 기준일에서 허브 lastmod 기대값을 파생한다.
# 규칙은 scripts/build.py::extra_hub_updated 와 같다: max(data/apps.json updated, patch-pipeline checked_at,
# data/<허브>/*.json 의 기준일 키) 를 빌드일(UTC 오늘, BUILD_DATE 우선) 이하로 고정한다.
FRESH_DATE_KEYS = ("updated_at", "updated", "checked_at", "patch_checked_at", "data_checked",
                   "meta_checked", "verified_at", "generated_at", "as_of_date",
                   "source_ssot_verified_date")
FRESH_DATA_DIRS = {
    "lol": ("data/lol",),
    "tft": ("data/tft",),
    "arc-raiders": ("data/games/arc-raiders",),
    "silver-palace": ("data/game-data/silver-palace",),
    "codes": ("data/codes",),
}


def _scan_fresh_dates(payload: object, out: list[str]) -> None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key in FRESH_DATE_KEYS and not isinstance(value, (dict, list)):
                m = re.match(r"^\d{4}-\d{2}-\d{2}", str(value or "").strip())
                if m:
                    out.append(m.group(0))
            _scan_fresh_dates(value, out)
    elif isinstance(payload, list):
        for item in payload:
            _scan_fresh_dates(item, out)


# 246-A: scripts/build.py build_date 가 UTC → KST(UTC+9) 로 바뀌었다. 이 기대값 계산도 같은 타임존을 쓴다.
#   (066-G DateModified↔sitemap lastmod 타임존 불일치 영구 해소 · BUILD_DATE 환경변수는 그대로 최우선)
BUILD_DATE_KST_OFFSET = dt.timezone(dt.timedelta(hours=9))


def _expected_hub_lastmod(slug: str, apps: dict, pipeline: dict) -> str:
    build_date = os.environ.get("BUILD_DATE") or dt.datetime.now(BUILD_DATE_KST_OFFSET).strftime("%Y-%m-%d")
    dates = [str(apps[slug]["updated"])[:10]]
    pipe = pipeline.get(slug) or {}
    if pipe.get("checked_at"):
        dates.append(str(pipe["checked_at"])[:10])
    for rel in FRESH_DATA_DIRS.get(slug, ()):
        base = ROOT / rel
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            _scan_fresh_dates(payload, dates)
    dates = [d for d in dates if DATE_RE.fullmatch(d)]
    return min(max(dates), build_date)


class Test220ARootIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if dist_state(ROOT) != "fresh":
            raise unittest.SkipTest("dist/ not built; run python3 scripts/build.py --clean first")
        cls.html = read(DIST / "index.html")

    def test_root_indexable_lang_ko(self) -> None:
        self.assertIn('<html lang="ko">', self.html)
        self.assertNotIn("noindex", self.html)
        m = re.search(r'<meta name="robots" content="([^"]+)"', self.html)
        self.assertIsNotNone(m)
        self.assertTrue(m.group(1).startswith("index,follow"), m.group(1))
        self.assertEqual(len(re.findall(r"<h1[ >]", self.html)), 1)
        self.assertIn("<title>", self.html)

    def test_root_canonical_og_url(self) -> None:
        canonical = f"{ORIGIN}/"
        self.assertIn(f'<link rel="canonical" href="{canonical}">', self.html)
        self.assertIn(f'<meta property="og:url" content="{canonical}">', self.html)
        self.assertEqual(len(re.findall(r'rel="canonical"', self.html)), 1)

    def test_root_hreflang_4(self) -> None:
        for lang in LANGS:
            self.assertIn(f'<link rel="alternate" hreflang="{lang}" href="{ORIGIN}/', self.html)
        self.assertIn(f'<link rel="alternate" hreflang="x-default" href="{ORIGIN}/">', self.html)
        self.assertIn(f'hreflang="ko" href="{ORIGIN}/ko/"', self.html)
        self.assertIn(f'hreflang="en" href="{ORIGIN}/en/"', self.html)
        self.assertIn(f'hreflang="zh-Hant" href="{ORIGIN}/zh-hant/"', self.html)

    def test_root_jsonld_website(self) -> None:
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', self.html, re.S)
        self.assertTrue(blocks, "루트 JSON-LD 없음")
        payload = json.loads(blocks[0])
        nodes = payload.get("@graph") or [payload]
        site = next((n for n in nodes if isinstance(n, dict) and n.get("@type") == "WebSite"), None)
        self.assertIsNotNone(site, "WebSite JSON-LD 없음")
        self.assertEqual(site.get("url"), f"{ORIGIN}/")
        self.assertEqual(site.get("inLanguage"), "ko")


class Test220ARedirects(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if dist_state(ROOT) != "fresh":
            raise unittest.SkipTest("dist/ not built; run python3 scripts/build.py --clean first")
        cls.src = ROOT / "site" / "_redirects"
        cls.dist = DIST / "_redirects"
        cls.text = read(cls.dist) if cls.dist.is_file() else ""
        cls.rules = [line.split() for line in cls.text.splitlines()
                     if line.strip() and not line.strip().startswith("#")]

    def test_source_and_dist_redirects_exist(self) -> None:
        self.assertTrue(self.src.is_file(), "site/_redirects 원본 없음")
        self.assertTrue(self.dist.is_file(), "dist/_redirects 복사본 없음")
        self.assertNotIn("{{", self.text)

    def test_every_rule_301_and_target_exists(self) -> None:
        self.assertGreaterEqual(len(self.rules), 28)
        for parts in self.rules:
            self.assertGreaterEqual(len(parts), 3, parts)
            self.assertEqual(parts[2], "301", parts)
            self.assertTrue(parts[0].startswith("/ko/"), parts)
            target = parts[1]
            self.assertTrue(target.startswith(ORIGIN + "/"), parts)
            rel = target[len(ORIGIN):]
            if ":splat" in rel or "*" in rel:
                continue
            rel_path = rel.lstrip("/")
            self.assertTrue((DIST / rel_path / "index.html").is_file() or (DIST / rel_path).is_file(), parts)

    def test_covers_every_extra_hub_without_ko_page(self) -> None:
        # 실제 페이지가 dist/ko/<slug>/ 에 있는 허브(이중 허브)는 제외
        hubs = sorted(p.parent.name for p in (ROOT / "site" / "extra").glob("*/index.html"))
        self.assertEqual(len(hubs), 15)
        by_from = {parts[0]: parts[1] for parts in self.rules}
        covered = 0
        for slug in hubs:
            if (DIST / "ko" / slug / "index.html").is_file():
                continue
            self.assertEqual(by_from.get(f"/ko/{slug}/"), f"{ORIGIN}/{slug}/", slug)
            self.assertEqual(by_from.get(f"/ko/{slug}"), f"{ORIGIN}/{slug}/", slug)
            covered += 1
        self.assertGreaterEqual(covered, 14)

    def test_alias_and_codes_splat(self) -> None:
        by_from = {parts[0]: parts[1] for parts in self.rules}
        self.assertEqual(by_from.get("/ko/wuthering-waves/"), f"{ORIGIN}/wuwa/")
        self.assertEqual(by_from.get("/ko/codes/*"), f"{ORIGIN}/codes/:splat")


class Test220ASitemapFreshness(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if dist_state(ROOT) != "fresh":
            raise unittest.SkipTest("dist/ not built; run python3 scripts/build.py --clean first")
        cls.map = _sitemap()
        cls.apps = json.loads(read(ROOT / "data" / "apps.json"))["apps"]
        cls.pipeline = json.loads(read(ROOT / "data" / "patch-pipeline.json"))["games"]

    def test_all_lastmod_valid_dates(self) -> None:
        # 235-A: 220-A 루트 `/` 색인 기준선이 sitemap 에도 들어가 155 → 156 URL(루트 1개 추가).
        self.assertEqual(len(self.map), 156)
        self.assertIn(f"{ORIGIN}/", self.map)
        for loc, mod in self.map.items():
            self.assertRegex(mod, DATE_RE, loc)

    def test_extra_hub_lastmod_reflects_data_freshness(self) -> None:
        for slug in ("lol", "tft", "arc-raiders", "codes", "silver-palace"):
            loc = f"{ORIGIN}/{slug}/"
            mod = self.map.get(loc)
            self.assertIsNotNone(mod, loc)
            self.assertGreaterEqual(mod, self.apps[slug]["updated"], slug)
            pipe = self.pipeline.get(slug) or {}
            checked = str(pipe.get("checked_at") or "")[:10]
            if checked:
                self.assertGreaterEqual(mod, checked, f"{slug}: patch-pipeline checked_at")
        # 229-A: 날짜 고정 기대값 대신 데이터 기준일에서 파생한 값과 같아야 한다
        # (lol 은 222-A synergy-counter-meta.json generated_at 12-30 · tft 12-29 · arc-raiders verified_at 12-30).
        for slug in ("lol", "tft", "arc-raiders", "codes", "silver-palace"):
            self.assertEqual(self.map[f"{ORIGIN}/{slug}/"],
                             _expected_hub_lastmod(slug, self.apps, self.pipeline), slug)

    def test_hub_lastmod_matches_jsonld(self) -> None:
        for lang in LANGS:
            slug = {"ko": "ko", "en": "en", "zh-Hant": "zh-hant"}[lang]
            raw = read(DIST / slug / "index.html")
            dm = re.search(r'"dateModified":\s*"([^"]+)"', raw)
            self.assertIsNotNone(dm, lang)
            self.assertEqual(dm.group(1)[:10], self.map[f"{ORIGIN}/{slug}/"], lang)

    def test_extra_hub_date_modified_and_time_match_sitemap(self) -> None:
        for slug in self.apps:
            raw = read(DIST / slug / "index.html")
            dm = re.findall(r'"dateModified":"([^"]+)"', raw)
            visible = re.findall(r'데이터 갱신일 <time datetime="([^"]+)">', raw)
            self.assertEqual(dm, [self.map[f"{ORIGIN}/{slug}/"]], slug)
            self.assertEqual(visible, [self.map[f"{ORIGIN}/{slug}/"]], slug)

    def test_not_everything_is_build_date(self) -> None:
        mods = set(self.map.values())
        self.assertGreater(len(mods), 3, "lastmod 가 한 날짜로 뭉침")
        # 12-15 이전(lastmod 낡음) 74/155을 넘기지 않고, 12-27 이후(최신 3일)이 5건→9건 이상이어야 한다.
        before = sum(1 for m in self.map.values() if m < "2026-12-16")
        self.assertLessEqual(before, 74)
        recent = sum(1 for m in self.map.values() if m >= "2026-12-27")
        self.assertGreaterEqual(recent, 9, f"12-27 이후 {recent}건")


class Test220AI18nArcRelease(unittest.TestCase):
    def test_arc_release_2_12_0_all_langs(self) -> None:
        strings = json.loads(read(ROOT / "data" / "i18n.json"))["strings"]
        entry = strings["hub.arc-raiders.release"]
        for lang in LANGS:
            self.assertIn("2.12.0", entry[lang], lang)
            self.assertNotIn("2.11.0", entry[lang], lang)


if __name__ == "__main__":
    unittest.main()
