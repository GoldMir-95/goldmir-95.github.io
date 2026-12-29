#!/usr/bin/env python3
"""073-F SEO/신선도/공통 UX 회귀 테스트 (dist/ 기준, 빌드 후 실행).

- 타이틀별 OG 카드: 독립 허브·registry 게임·가이드가 공용 한 장이 아닌
  자기 카드(1200×630 JPEG)를 쓰고, 허브·정책은 공용 이미지를 유지
- 언어별 RSS: /ko·/en·/zh-hant/feed.xml 언어·self·가이드 링크 정합,
  루트 /feed.xml 은 기본 언어(en) 호환 유지, 페이지 발견 링크가 언어판
- manifest: 192/512 any + maskable 512 아이콘 실재·실제 크기 일치
- 404: 인기 허브·가이드 복구 링크 + 3개 언어 블록, h1 1개
- 홈: fetchpriority=high 대표 표지 1장만
- calendar/feed/my 원본 무수정(빌드 주입만)
"""
from __future__ import annotations

import json
import pathlib
import re
import struct
import sys
from xml.etree import ElementTree

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
# 211-A: 도메인 하드코딩 폐기 — config.json site_origin 에서 파생(구 도메인·tierq.pages.dev 모두 대응).
_CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = str(_CONFIG.get("site_origin") or "https://goldmir-95.github.io").rstrip("/")
fails: list[str] = []


def check(name: str, cond: bool) -> None:
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


def read(rel: str) -> str:
    path = DIST / rel
    return path.read_text(encoding="utf-8") if path.exists() else ""


def og_image(rel: str) -> str:
    match = re.search(r'<meta property="og:image" content="([^"]+)"', read(rel))
    return match.group(1) if match else ""


def jpeg_dims(path: pathlib.Path):
    data = path.read_bytes() if path.exists() else b""
    if data[:2] != b"\xff\xd8":
        return None
    pos = 2
    while pos + 9 < len(data) and data[pos] == 0xFF:
        if data[pos + 1] in (0xC0, 0xC2):
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        pos += 2 + struct.unpack(">H", data[pos + 2:pos + 4])[0]
    return None


def png_dims(path: pathlib.Path):
    data = path.read_bytes()[:24] if path.exists() else b""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", data[16:24])


# --- 타이틀별 OG 카드 --------------------------------------------------- #
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

extra_slugs = list(builder.EXTRA_APPS)
check("extra hubs use own og card", all(
    og_image(f"{slug}/index.html") == f"{ORIGIN}/assets/img/og/{slug}.jpg"
    for slug in extra_slugs))
check("extra hub og type jpeg", all(
    'property="og:image:type" content="image/jpeg"' in read(f"{slug}/index.html")
    for slug in extra_slugs))
registry_slugs = ["ananta", "dednet", "gta-6", "palworld-mobile"]
check("registry games use own og card", all(
    og_image(f"ko/{slug}/index.html") == f"{ORIGIN}/assets/img/og/{slug}.jpg"
    and og_image(f"{slug}/index.html") == f"{ORIGIN}/assets/img/og/{slug}.jpg"
    for slug in registry_slugs))
check("guide uses game og card",
      og_image("ko/guides/silver-palace-reroll-tier-guide/index.html")
      == f"{ORIGIN}/assets/img/og/silver-palace.jpg"
      and og_image("en/guides/ananta-beginner-guide/index.html")
      == f"{ORIGIN}/assets/img/og/ananta.jpg")
check("hub keeps default og", all(
    og_image(f"{lang}/index.html") == f"{ORIGIN}/assets/img/og-default.png"
    for lang in ("ko", "en", "zh-hant")))
cards = sorted((DIST / "assets/img/og").glob("*.jpg"))
check("og cards 18 files 1200x630", len(cards) == 18 and all(
    jpeg_dims(card) == (1200, 630) for card in cards))
check("og cards light enough (<300KB)", all(
    card.stat().st_size < 300_000 for card in cards))
guide_raw = read("ko/guides/silver-palace-reroll-tier-guide/index.html")
check("article image == og card, publisher logo square",
      f'"image":"{ORIGIN}/assets/img/og/silver-palace.jpg"' in guide_raw
      and f'"logo":{{"@type":"ImageObject","url":"{ORIGIN}/assets/img/apple-touch-icon.png"}}'
      in guide_raw)
sitemap = read("sitemap.xml")
check("sitemap image == og card for hubs",
      f"<image:loc>{ORIGIN}/assets/img/og/lol.jpg</image:loc>" in sitemap
      and "/assets/img/games/lol.webp</image:loc>" not in sitemap)

# --- 언어별 RSS ---------------------------------------------------------- #
atom = {"atom": "http://www.w3.org/2005/Atom"}
for slug, lang in (("ko", "ko"), ("en", "en"), ("zh-hant", "zh-Hant")):
    path = DIST / slug / "feed.xml"
    tree = ElementTree.parse(path) if path.exists() else None
    channel = tree.getroot().find("./channel") if tree else None
    items = channel.findall("./item") if channel is not None else []
    self_link = channel.find("./atom:link[@rel='self']", atom) \
        if channel is not None else None
    check(f"rss {slug} language/self/items",
          channel is not None
          and (channel.findtext("language") or "").strip() == lang
          and self_link is not None
          and self_link.get("href") == f"{ORIGIN}/{slug}/feed.xml"
          and len(items) >= 10
          and all(f"/{slug}/guides/" in (item.findtext("link") or "")
                  for item in items if "/guides/" in (item.findtext("link") or "")))
ko_feed = read("ko/feed.xml")
check("rss ko guide titles localized", "[가이드]" in ko_feed)
root_feed = read("feed.xml")
check("rss root keeps default(en) compat",
      "<language>en</language>" in root_feed
      and f'href="{ORIGIN}/feed.xml" rel="self"' in root_feed
      and "guide-silver-palace-reroll-tier-guide<" in root_feed.replace(
          "</guid>", "<"))
check("rss discovery link per language",
      'href="/ko/feed.xml"' in read("ko/index.html")
      and 'href="/en/feed.xml"' in read("en/index.html")
      and 'href="/zh-hant/feed.xml"' in read("zh-hant/index.html")
      and 'href="/ko/feed.xml"' in read("lol/index.html"))

# --- manifest 아이콘 ----------------------------------------------------- #
manifest = json.loads(read("manifest.webmanifest") or "{}")
icons = {(i.get("sizes"), i.get("purpose")): i.get("src", "")
         for i in manifest.get("icons") or []}
check("manifest 192/512/maskable icons",
      ("192x192", "any") in icons and ("512x512", "any") in icons
      and ("512x512", "maskable") in icons)
check("manifest icon files match declared size", all(
    png_dims(DIST / src.lstrip("/")) == tuple(int(n) for n in sizes.split("x"))
    for (sizes, _purpose), src in icons.items() if sizes != "any"))

# --- 404 복구 동선 ------------------------------------------------------- #
notfound = read("404.html")
check("404 popular hub recovery links", all(
    f'href="/{slug}/"' in notfound
    for slug in ("lol", "tft", "pokemon", "wuwa", "genshin", "codes")))
check("404 guide + registry links",
      'href="/ko/guides/"' in notfound and 'href="/en/ananta/"' in notfound)
check("404 trilingual blocks, single h1",
      all(f'data-notfound-lang="{lang}"' in notfound
          for lang in ("ko", "en", "zh-Hant"))
      and len(re.findall(r"<h1[ >]", notfound)) == 1)
check("404 stays noindex", 'name="robots" content="noindex,follow"' in notfound)

# --- 홈 LCP 힌트 ---------------------------------------------------------- #
for lang in ("ko", "en", "zh-hant"):
    raw = read(f"{lang}/index.html")
    # 211-A: 빌더(cover_img)는 첫 카드만 fetchpriority=high 로 두고 loading 은 기본값(lazy)을 쓴다.
    #        계약의 핵심은 "첫 화면 대표 표지 1장에만 fetchpriority=high + decoding=async" 이다.
    high_tags = re.findall(r'<img[^>]*fetchpriority="high"[^>]*>', raw)
    check(f"home {lang} one fetchpriority cover",
          raw.count('fetchpriority="high"') == 1
          and len(high_tags) == 1
          and 'decoding="async"' in high_tags[0])

# --- calendar/feed/my 원본 무수정 ---------------------------------------- #
for slug in ("calendar", "feed", "my"):
    source = (ROOT / "site/extra" / slug / "index.html").read_text(encoding="utf-8")
    check(f"extra/{slug} source untouched by 073-F",
          "073-F" not in source and f"og/{slug}.jpg" not in source)

print()
if fails:
    print(f"{len(fails)} failures: {fails}")
    raise SystemExit(1)
print("all pass")
