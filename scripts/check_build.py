#!/usr/bin/env python3
"""dist/ 결과물 자체 점검 — 멀티게임 구조 대응.

    python3 scripts/check_build.py

확인 항목
  1. registry가 선언한 모든 페이지가 실제 파일로 존재하는지 (누락·잉여)
  2. 모든 HTML의 태그 짝, 남은 자리표시자, canonical·hreflang·OG·JSON-LD·h1
  3. 내부 링크·이미지·스크립트 경로와 #앵커가 실제로 이어지는지
  4. 게임별 화면 요구사항 (캐릭터 카드 수, 계산기 요소·데이터, 지도 핀, 통합 검색)
  5. sitemap.xml·feed.xml·robots.txt·_headers·검색 인덱스
  6. 데이터 파일(JSON) 유효성과 registry 일관성

실패하면 종료 코드 1. GitHub Actions에서 그대로 게이트로 쓸 수 있습니다.
"""
from __future__ import annotations

import html as html_lib
import json
import os
import re
import subprocess
import sys
from datetime import date
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = (os.environ.get("SITE_ORIGIN") or CONFIG["site_origin"]).rstrip("/")
LANGS = CONFIG["languages"]
SLUGS = CONFIG["lang_slugs"]
BASE_SOURCE = os.environ["SITE_BASE_PATH"] if "SITE_BASE_PATH" in os.environ else (CONFIG.get("base_path") or "")
BASE = (BASE_SOURCE or "").strip().rstrip("/")
if BASE and not BASE.startswith("/"):
    BASE = "/" + BASE
if BASE == "/":
    BASE = ""


def strip_base(path: str) -> str:
    """서브패스 접두사를 제거해 dist/ 안의 실제 파일 경로로 바꿉니다."""
    if BASE and path.startswith(BASE):
        return path[len(BASE):]
    return path

sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402  (경로·모듈 규칙을 빌더와 공유)
import tool_content  # noqa: E402  (094-B 도구 본문 원본 대조)

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}
OPTIONAL_CLOSE = {"p", "li", "td", "th", "tr", "option", "thead", "tbody"}

errors: list[str] = []
warnings: list[str] = []
_text_cache: dict[Path, str] = {}


def read(path: Path) -> str:
    if path not in _text_cache:
        _text_cache[path] = path.read_text(encoding="utf-8")
    return _text_cache[path]


class TagChecker(HTMLParser):
    def __init__(self, path: Path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.stack: list[tuple[str, int]] = []
        self.problems: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        self.stack.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.problems.append(f"{self.path}: </{tag}> (line {self.getpos()[0]}) 닫을 태그가 없음")
            return
        if self.stack[-1][0] == tag:
            self.stack.pop()
            return
        for index in range(len(self.stack) - 1, -1, -1):
            name, _line = self.stack[index]
            if name == tag:
                dangling = [t for t, _ in self.stack[index + 1:] if t not in OPTIONAL_CLOSE]
                if dangling:
                    self.problems.append(
                        f"{self.path}: </{tag}> 앞에 닫히지 않은 {dangling} (line {self.getpos()[0]})")
                del self.stack[index:]
                return
        self.problems.append(f"{self.path}: </{tag}> 에 대응하는 시작 태그 없음 (line {self.getpos()[0]})")

    def finish(self) -> list[str]:
        for tag, line in self.stack:
            if tag not in OPTIONAL_CLOSE:
                self.problems.append(f"{self.path}: <{tag}> 가 닫히지 않음 (line {line})")
        return self.problems


def check_html_shell(path: Path, *, require_meta: bool) -> str:
    raw = read(path)
    rel = path.relative_to(DIST).as_posix()
    parser = TagChecker(rel)
    parser.feed(raw)
    errors.extend(parser.finish())

    if re.search(r"\{\{[A-Za-z_]+\}\}", raw):
        errors.append(f"{rel}: 치환되지 않은 자리표시자 {{{{...}}}} 가 남아 있음")
    if "{{" in raw and "{{" in re.sub(r"\{\{[A-Za-z_]+\}\}", "", raw):
        errors.append(f"{rel}: 비정상 자리표시자 흔적")

    if require_meta:
        checks = {
            "title": r"<title>[^<]+</title>",
            "description": r'<meta name="description" content="[^"]+"',
            "canonical": r'<link rel="canonical" href="' + re.escape(ORIGIN) + r"/[^\"]*\"",
            "og:title": r'<meta property="og:title"',
            "og:image": r'<meta property="og:image" content="' + re.escape(ORIGIN) + r"/[^\"]+\"",
            "twitter:image": r'<meta name="twitter:image" content="' + re.escape(ORIGIN) + r"/[^\"]+\"",
            "jsonld": r'<script type="application/ld\+json">',
            "og:image:alt": r'<meta property="og:image:alt" content="[^"]+"',
            "manifest": r'<link rel="manifest" href="' + re.escape(BASE) + r'/manifest\.webmanifest">',
            "rss alternate": r'<link rel="alternate" type="application/rss\+xml"',
        }
        for name, pattern in checks.items():
            if not re.search(pattern, raw):
                errors.append(f"{rel}: {name} 없음")

        for lang in LANGS:
            if f'hreflang="{lang}"' not in raw:
                errors.append(f"{rel}: hreflang {lang} 없음")
        if 'hreflang="x-default"' not in raw:
            errors.append(f"{rel}: hreflang x-default 없음")

        h1_count = len(re.findall(r"<h1[ >]", raw))
        if h1_count != 1:
            errors.append(f"{rel}: h1 개수 {h1_count}")

        desc = re.search(r'<meta name="description" content="([^"]+)"', raw)
        if desc and len(desc.group(1)) > 200:
            errors.append(f"{rel}: meta description {len(desc.group(1))}자 — 200자 이하로 줄일 것 (058-B)")
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
            try:
                json.loads(block)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: JSON-LD 파싱 오류 {exc}")
    else:
        # 220-A: 루트 `/` 는 require_meta=True 로 옮겨 색인 대상 계약을 검사하고,
        # 404.html 과 언어 자동 선택 바로가기(/{game}/)는 기존대로 noindex 를 유지합니다.
        if 'name="robots" content="noindex' not in raw:
            errors.append(f"{rel}: 언어 바로가기/404 페이지에 noindex 가 없음")

    # 내부 링크·에셋·앵커
    check_internal_links(rel, raw)
    return raw


def check_internal_links(rel: str, raw: str) -> None:
    for attr in ("href", "src"):
        for value in re.findall(rf'{attr}="([^"]+)"', raw):
            if value.startswith(("http://", "https://", "mailto:", "data:", "javascript:")):
                continue
            if not value.startswith("/"):
                continue
            clean = value.split("?")[0]
            anchor = clean.split("#")[1] if "#" in clean else ""
            path_part = clean.split("#")[0]
            target = DIST / strip_base(path_part).lstrip("/")
            if path_part.endswith("/") or target.is_dir():
                target = target / "index.html"
            if not target.exists():
                errors.append(f"{rel}: 내부 링크 대상 없음 → {value}")
                continue
            if anchor and target.suffix == ".html":
                if f'id="{anchor}"' not in read(target) and f"id='{anchor}'" not in read(target):
                    errors.append(f"{rel}: 앵커 대상 없음 → {value}")


EXTRA_REQUIRED_META = {
    "title": r"<title>[^<]+</title>",
    "description": r'<meta name="description" content="[^"]+"',
    "og:title": r'<meta property="og:title"',
}

# 089: 애드센스 운영 호스트 가드 — 호스트는 config.json site_origin 에서 파생(P1-5).
ADSENSE_GUARD_TOKEN = f"location.hostname==='{builder.ADSENSE_PROD_HOST}'"
ADSENSE_META_RE = re.compile(r'<meta name="google-adsense-account" content="([^"]+)"\s*/?>')


def check_adsense_host_guard() -> None:
    """089: 모든 빌드 HTML에서 애드센스 스크립트는 운영 호스트 가드 로더 안에만 있고,
    소유권 확인 메타(google-adsense-account)는 정적으로 남아 있는지 확인합니다."""
    ads = CONFIG.get("adsense") or {}
    ads_client = (ads.get("client") or "").strip()
    ads_enabled = bool(ads.get("enabled")) and bool(ads_client)
    for path in sorted(DIST.rglob("*.html")):
        rel = path.relative_to(DIST).as_posix()
        raw = read(path)
        if re.search(r'<script\b[^>]*\bsrc=["\'][^"\']*pagead2\.googlesyndication\.com', raw):
            errors.append(f"{rel}: AdSense 스크립트를 정적 <script src> 로 직접 불러옴 — 운영 호스트 가드 로더만 허용 (089)")
        for block in re.findall(r"<script\b[^>]*>(.*?)</script>", raw, re.S):
            if "adsbygoogle.js" in block and ADSENSE_GUARD_TOKEN not in block:
                errors.append(f"{rel}: AdSense 로더에 운영 호스트 가드(location.hostname)가 없음 (089)")
        if "adsbygoogle.js" in raw:
            meta = ADSENSE_META_RE.search(raw)
            if not meta or (ads_client and meta.group(1) != ads_client):
                errors.append(f"{rel}: google-adsense-account 메타가 없거나 값이 다름 (089)")
        elif ads_enabled and "location.replace(" not in raw and rel not in ("404.html", "index.html") \
                and raw.lstrip().lower().startswith("<!doctype"):
            errors.append(f"{rel}: 애드센스 로더가 없는 페이지 (089)")


def check_extra_apps(site: "builder.Site") -> None:
    """site/extra/ 로 복사되는 독립 허브 앱 — 공통 틀을 안 쓰므로 별도 규칙으로 점검합니다."""
    ads_client = ((CONFIG.get("adsense") or {}).get("client") or "").strip()
    ads_enabled = bool((CONFIG.get("adsense") or {}).get("enabled")) and bool(ads_client)
    for app in site.extra_app_urls():
        rel = site.html_rel(app["url"])
        path = DIST / rel
        if not path.exists():
            errors.append(f"독립 허브 앱 누락: {app['url']} → dist/{rel}")
            continue
        raw = read(path)
        parser = TagChecker(rel)
        parser.feed(raw)
        errors.extend(parser.finish())
        if re.search(r"\{\{[A-Za-z_]+\}\}", raw):
            errors.append(f"{rel}: 치환되지 않은 자리표시자 {{{{...}}}} 가 남아 있음")
        for name, pattern in EXTRA_REQUIRED_META.items():
            if not re.search(pattern, raw):
                errors.append(f"{rel}: {name} 없음")
        canonical = f'<link rel="canonical" href="{ORIGIN}{app["url"]}">'
        if canonical not in raw:
            errors.append(f"{rel}: canonical 불일치 (기대 {ORIGIN}{app['url']})")
        if f'<link rel="alternate" hreflang="{app["lang"]}" href="{ORIGIN}{app["url"]}">' not in raw:
            errors.append(f"{rel}: hreflang {app['lang']} 없음")
        if f'<meta property="og:url" content="{ORIGIN}{app["url"]}">' not in raw:
            errors.append(f"{rel}: og:url 불일치")
        og_image = re.search(r'<meta property="og:image" content="([^"]+)"', raw)
        if not og_image or not og_image.group(1).startswith(ORIGIN + "/"):
            errors.append(f"{rel}: og:image 가 사이트 주소를 가리키지 않음")
        if not re.search(r'<meta name="twitter:image" content="' + re.escape(ORIGIN) + r'/[^"]+"', raw):
            errors.append(f"{rel}: twitter:image 없음 (058-B)")
        for name in ("twitter:title", "twitter:description"):
            if f'<meta name="{name}" content="' not in raw:
                errors.append(f"{rel}: {name} 없음 (066-G)")
        # 070-F: 본체와 같은 공통 메타(OG 이미지 크기·대체텍스트·RSS·manifest)
        for marker, label in (
                ('property="og:image:alt"', "og:image:alt"),
                ('property="og:image:width"', "og:image:width"),
                ('property="og:image:height"', "og:image:height"),
                ('application/rss+xml', "RSS alternate"),
                (f'href="{BASE}/manifest.webmanifest"', "manifest 링크")):
            if marker not in raw:
                errors.append(f"{rel}: {label} 없음 (070-F)")
        desc = re.search(r'<meta name="description" content="([^"]+)"', raw)
        if desc and len(desc.group(1)) > 200:
            errors.append(f"{rel}: meta description {len(desc.group(1))}자 — 200자 이하로 줄일 것 (058-B)")
        if len(re.findall(r"<h1[ >]", raw)) != 1:
            errors.append(f"{rel}: h1 개수 {len(re.findall(r'<h1[ >]', raw))}")
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
            try:
                json.loads(block)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: JSON-LD 파싱 오류 {exc}")
        if not re.findall(r'<script type="application/ld\+json">', raw):
            errors.append(f"{rel}: JSON-LD 없음")
        if ads_enabled and f'pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ads_client}' not in raw:
            errors.append(f"{rel}: 애드센스 스크립트({ads_client})가 없음")
        if ads_enabled:
            loader_ok = any(
                "adsbygoogle.js" in block and ADSENSE_GUARD_TOKEN in block
                for block in re.findall(r"<script\b[^>]*>(.*?)</script>", raw, re.S)
            )
            if not loader_ok:
                errors.append(f"{rel}: 애드센스 운영 호스트 가드 로더({ads_client})가 없음 (089)")
            if not ADSENSE_META_RE.search(raw):
                errors.append(f"{rel}: google-adsense-account 메타 없음 (089)")
        # 같은 도메인의 다른 허브로 가는 링크가 실제로 있는지
        if f'href="{app["url"]}"' not in raw:
            errors.append(f"{rel}: 자기 자신으로 가는 허브 링크 없음")
        if f'href="{BASE}/{app["lang"]}/"' not in raw:
            errors.append(f"{rel}: 허브 홈({BASE}/{app['lang']}/) 링크 없음")
        check_internal_links(rel, raw)
        _ = path


def check_prerender(site: "builder.Site") -> None:
    """정적 사전 렌더링(046-A) — 자리표시자 잔존 0, 섹션 링크가 sitemap URL 과 일치.

    원본(site/extra/<slug>/index.html)에 자리표시자를 둔 허브만 섹션이 있어야 하고,
    없는 허브에는 없어야 합니다(점진 적용·중복 렌더링 방지). 도구 링크는
    data/apps.json tools[] 와 같은 순서·주소여야 하며, #앵커 대상 id 가 실제로
    있어야 합니다.
    """
    for path in DIST.rglob("*.html"):
        if builder.PRERENDER_PLACEHOLDER in read(path):
            errors.append(f"{path.relative_to(DIST).as_posix()}: "
                          f"치환되지 않은 {builder.PRERENDER_PLACEHOLDER} 가 남아 있음")
    sitemap = DIST / "sitemap.xml"
    locs = set(re.findall(r"<loc>([^<]+)</loc>", read(sitemap))) if sitemap.exists() else set()
    for app in site.extra_app_urls():
        slug, lang = app["slug"], app["lang"]
        rel = site.html_rel(app["url"])
        path = DIST / rel
        source = ROOT / "site" / "extra" / slug / "index.html"
        if not path.exists() or not source.exists():
            continue
        raw = read(path)
        sections = raw.count(f'data-prerender-summary="{slug}"')
        if builder.PRERENDER_PLACEHOLDER not in source.read_text(encoding="utf-8"):
            if sections:
                errors.append(f"{rel}: 원본에 자리표시자가 없는데 사전 렌더링 섹션이 있음")
            continue
        if sections != 1:
            errors.append(f"{rel}: 사전 렌더링 섹션 {sections}개 (기대 1개)")
            continue
        match = re.search(
            rf'<section class="prerender-summary[^>]*data-prerender-summary="{re.escape(slug)}"[^>]*>'
            rf"(.*?)</section>", raw, re.S)
        if not match:
            errors.append(f"{rel}: 사전 렌더링 섹션을 읽을 수 없음")
            continue
        section = match.group(1)
        if "<noscript>" not in section:
            errors.append(f"{rel}: 사전 렌더링 섹션에 noscript 안내가 없음")
        desc = ""
        for key in (f"hub.{slug}.desc", f"hub.{slug}.card"):
            if site.P.has(key):
                desc = site.P.get(key, lang)
                break
        if desc and builder.esc(desc) not in section:
            errors.append(f"{rel}: 사전 렌더링 요약 문단이 i18n 과 다름")
        expected_links = []
        for tool in site.app_meta(slug).get("tools") or []:
            href = str(tool.get("href") or "")
            if not href or not tr_safe(tool.get("label"), lang):
                continue
            if href.startswith("#"):
                href = app["url"] + href
            elif not href.startswith(("http://", "https://", "/")):
                href = app["url"] + href.lstrip("/")
            expected_links.append(href)
        links = re.findall(r'<a href="([^"]+)">', section)
        if links != expected_links:
            errors.append(f"{rel}: 사전 렌더링 도구 링크 {links} (기대 {expected_links})")
        for link in links:
            base, _, anchor = link.partition("#")
            if base and ORIGIN + base not in locs:
                errors.append(f"{rel}: 사전 렌더링 링크가 sitemap URL 과 다름 → {link}")
            if anchor and f'id="{anchor}"' not in raw:
                errors.append(f"{rel}: 사전 렌더링 링크 앵커 대상 없음 → {link}")


def expected_pages(site: "builder.Site") -> list[dict]:
    pages = []
    for lang in site.languages:
        pages.append({"lang": lang, "game": None, "page": "hub",
                      "url": site.url(lang, None, "hub")})
        for game in site.games:
            for module in game.modules_active():
                pages.append({"lang": lang, "game": game, "page": module,
                              "url": site.url(lang, game, module)})
        for page_id in builder.STATIC_PAGES:
            pages.append({"lang": lang, "game": None, "page": page_id,
                          "url": site.static_url(lang, page_id)})
        for guide in site.guides:
            pages.append({"lang": lang, "game": None, "page": "guide",
                          "url": site.guide_url(lang, guide)})
    return pages


def check_expected(site: "builder.Site", pages: list[dict]) -> None:
    for page in pages:
        rel = site.html_rel(page["url"])
        path = DIST / rel
        if not path.exists():
            errors.append(f"페이지 누락: {page['url']} → dist/{rel}")
            continue
        raw = read(path)
        canonical = f'<link rel="canonical" href="{ORIGIN}{page["url"]}">'
        if canonical not in raw:
            errors.append(f"{rel}: canonical 불일치 (기대 {ORIGIN}{page['url']})")
        if page["game"] is not None:
            if f'data-game="{page["game"].slug}"' not in raw:
                errors.append(f"{rel}: body[data-game] 불일치")
        if f'data-page="{page["page"]}"' not in raw:
            errors.append(f"{rel}: body[data-page] 불일치")
        if f'data-lang="{page["lang"]}"' not in raw:
            errors.append(f"{rel}: body[data-lang] 불일치")
        expected_lang = builder.HTML_LANGS.get(page["lang"], page["lang"])
        if f'<html lang="{expected_lang}"' not in raw:
            errors.append(f"{rel}: <html lang> 이 {expected_lang} 이 아님")

    produced = {p.relative_to(DIST).as_posix() for p in DIST.rglob("*.html")}
    expected = {site.html_rel(p["url"]) for p in pages}
    expected |= {"index.html", "404.html"}
    for game in site.games:
        expected.add(f"{game.slug}/index.html")
    for app in site.extra_app_urls():
        expected.add(site.html_rel(app["url"]))
    for tool in site.tool_pages_published():
        expected.add(site.html_rel(tool["url"]))
    for rec in getattr(site, "coupon_pages", []) or []:  # 095-B 쿠폰 전용 페이지 3종
        expected.add(rec["html_rel"])
    verification = CONFIG.get("verification") or {}
    if (verification.get("google_html_file") or "").strip():
        expected.add(f"{(verification.get('google_html_file') or '').strip()}.html")
    for extra in sorted(produced - expected):
        warnings.append(f"예상에 없는 HTML: dist/{extra}")


def check_hub(site: "builder.Site") -> None:
    """104-B 홈 — 56px 슬림 헤더 + 4섹션(내 고정 게임 · 게임 · 인기 도구 6 · 가이드 4)."""
    expected_cards = len(site.hub_game_items())
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        cards = raw.count('class="nh-card"')
        if cards != expected_cards:
            errors.append(f"{rel}: 게임 카드 {cards}개 (기대 {expected_cards})")
        if "data-search-box" not in raw or "data-search-input" not in raw:
            errors.append(f"{rel}: 통합 검색 입력이 없음")
        if 'class="nx-top nh-top"' not in raw or "nh-nav-link" not in raw:
            errors.append(f"{rel}: 56px 슬림 고정 헤더가 없음")
        if 'data-theme-fixed="dark"' not in raw or "nexa-home-dark.css" not in raw:
            errors.append(f"{rel}: 다크 고정 테마/스타일시트가 없음")
        for game in site.games:
            if site.url(lang, game, "home") not in raw:
                errors.append(f"{rel}: {game.slug} 카드 링크 없음")
        for app in site.extra_app_urls():
            if app["slug"] in builder.PLATFORM_TOOLS:
                continue
            if f'href="{app["url"]}"' not in raw:
                errors.append(f"{rel}: {app['slug']} 허브 카드 링크 없음")
        for anchor in ('id="my-games"', 'id="games"', 'id="tools"', 'id="guides"'):
            if anchor not in raw:
                errors.append(f"{rel}: 허브 섹션 {anchor} 없음")
        for gone in ('id="platform"', 'id="roadmap"', 'id="today"', 'id="popular"',
                     'id="fresh"', 'id="quick-tools"'):
            if gone in raw:
                errors.append(f"{rel}: 074-E 압축에서 지운 섹션 {gone} 이 남아 있음")
        if "data-genre-filter" not in raw:
            errors.append(f"{rel}: 홈 카테고리 필터가 없음")
        secs = raw.count('class="nh-sec nh-')
        if secs != 4:
            errors.append(f"{rel}: 홈 섹션 {secs}개 (기대 4섹션)")
        if 'data-pinned-section' not in raw or 'data-pinned-list' not in raw:
            errors.append(f"{rel}: 내 고정 게임 섹션 마크업 없음")
        for gone in ("nh-cover-monogram", "nh-soon", "nh-tool--codes", "data-home-codes-tile"):
            if gone in raw:
                errors.append(f"{rel}: 제거 대상이 남아 있음 ({gone})")
        # 도구 4종은 게임 목록에서 완전히 빠져야 한다
        for slug in builder.PLATFORM_TOOLS:
            if f'data-slug="{slug}"' in raw:
                errors.append(f"{rel}: 플랫폼 도구 {slug} 가 게임 목록 카드로 남아 있음")
        # 내부 관리 문구·홍보 섹션 금지
        for banned in ("게임을 바꿔도 같은 자리", "데이터 연동 완료", "게임 상태"):
            if banned in raw:
                errors.append(f"{rel}: 금지 문구 {banned!r} 가 홈에 남아 있음")
        tools = raw.count('class="nh-tool"')
        if tools != len(builder.HUB_POPULAR_TOOLS):
            errors.append(f"{rel}: 인기 도구 {tools}개 (기대 {len(builder.HUB_POPULAR_TOOLS)})")
        guides = raw.count('class="nh-guide"')
        want_guides = min(4, len(site.guides))
        if guides != want_guides:
            errors.append(f"{rel}: 최신 가이드 {guides}개 (기대 {want_guides})")
        genre_cards = raw.count("data-genre-card")
        if genre_cards != expected_cards + len(site.soon_items()):
            errors.append(f"{rel}: 장르 카드 {genre_cards}개 (기대 {expected_cards + len(site.soon_items())})")


def check_genres(site: "builder.Site") -> None:
    """074-E 카테고리 탭 — 전체/오픈월드 RPG/전략·배틀/슈터/출시 예정 · 상단 드롭다운은 그대로."""
    soon = site.soon_items()
    if not site.genre_groups:
        errors.append("data/genres.json: 장르 묶음이 없음")
        return
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        for tab, key in builder.HUB_CATEGORY_TABS:
            if f'data-genre-filter="{tab}"' not in raw:
                errors.append(f"{rel}: 카테고리 탭 {tab} 없음")
            if site.P.get(key, lang) not in raw:
                errors.append(f"{rel}: 카테고리 탭 이름 {key} 가 본문에 없음")
        for group in site.genre_groups:
            if group["id"] == "tools":
                continue
            for item in group["items"]:
                if item["kind"] == "game" and item["slug"] not in builder.PLATFORM_TOOLS:
                    if f'data-slug="{item["slug"]}"' not in raw:
                        errors.append(f"{rel}: 장르 {group['id']} 게임 {item['slug']} 카드 없음")
        # '예정' 뱃지는 출시 예정(비라이브) 게임에만 1개씩
        upcoming = 0
        for item in site.hub_game_items():
            if item["kind"] != "game":
                continue
            live = (site.app_states(item["slug"])[0] == "live"
                    if item["slug"] in builder.EXTRA_APPS
                    else site.game_states(item["game"])[0] == "live")
            if not live:
                upcoming += 1
        badges = raw.count('class="nh-soon"')
        if badges != 0:  # 104-B 내부 상태 배지 삭제
            errors.append(f"{rel}: 예정 뱃지 {badges}개 (기대 0)")
        if soon:
            pass  # 순차 오픈(soon) 카드는 유지 — 게임 카드와 같은 카드 틀을 씁니다
    for app in site.extra_app_urls():
        rel = site.html_rel(app["url"])
        raw = read(DIST / rel)
        if "data-nx-mega" not in raw:
            errors.append(f"{rel}: 상단 '전체 게임' 드롭다운이 없음")
        if "nx-mega-panel" not in raw:
            errors.append(f"{rel}: 드롭다운 패널이 없음")


def check_game_pages(site: "builder.Site") -> None:
    for game in site.games:
        for lang in LANGS:
            home_rel = site.html_rel(site.url(lang, game, "home"))
            home = read(DIST / home_rel)
            if game.title(lang) not in home:
                errors.append(f"{home_rel}: 게임 이름이 본문에 없음")
            if "characters" in game.modules:
                rel = site.html_rel(site.url(lang, game, "characters"))
                raw = read(DIST / rel)
                people = game.characters.get("characters", [])
                count = raw.count("data-char-card")
                if count != len(people):
                    errors.append(f"{rel}: 캐릭터 카드 {count}개 (기대 {len(people)})")
                if "data-char-search" not in raw or "data-status-filter" not in raw:
                    errors.append(f"{rel}: 필터·검색 UI 없음")
                for person in people:
                    if f'id="char-{person["id"]}"' not in raw:
                        errors.append(f"{rel}: 캐릭터 앵커 char-{person['id']} 없음")
                    if tr_safe(person.get("name"), lang) not in raw:
                        errors.append(f"{rel}: 캐릭터 {person['id']} 이름이 본문에 없음")
            if "calculator" in game.modules:
                rel = site.html_rel(site.url(lang, game, "calculator"))
                raw = read(DIST / rel)
                for element in ("out-effective", "out-ttk", "compare-body", "chart",
                                "in-preset", "in-target", "in-k"):
                    if element not in raw:
                        errors.append(f"{rel}: 계산기 요소 누락 → {element}")
                payload = re.search(r"window\.__CALC__ = (\{.*?\});</script>", raw, re.S)
                if not payload:
                    errors.append(f"{rel}: window.__CALC__ 데이터 없음")
                else:
                    try:
                        data = json.loads(payload.group(1))
                        if not data.get("weapons") or not data.get("targets"):
                            errors.append(f"{rel}: __CALC__ 에 무기/목표 데이터 없음")
                        if len(data["weapons"]) != len(game.weapons.get("weapons", [])):
                            errors.append(f"{rel}: __CALC__ 무기 수 불일치")
                    except json.JSONDecodeError as exc:
                        errors.append(f"{rel}: __CALC__ JSON 오류 {exc}")
                if game.weapons.get("sample_mode") and "샘플" not in raw and "Sample" not in raw and "範例" not in raw:
                    errors.append(f"{rel}: 샘플 모드인데 샘플 표기가 없음")
            if "map" in game.modules:
                rel = site.html_rel(site.url(lang, game, "map"))
                raw = read(DIST / rel)
                if "map-pin" not in raw:
                    errors.append(f"{rel}: 지도 핀 마커 없음")
                if "data-progress-bar" not in raw:
                    errors.append(f"{rel}: 진행률 UI 없음")
                storage = f"gmeta:{game.slug}:visited:v1"
                if storage not in raw:
                    errors.append(f"{rel}: 지도 저장 키({storage}) 없음")
                if game.locations.get("sample_mode") and "샘플" not in raw and "Sample" not in raw and "範例" not in raw:
                    errors.append(f"{rel}: 샘플 지도인데 샘플 표기가 없음")


def tr_safe(value, lang: str) -> str:
    if isinstance(value, dict):
        return value.get(lang) or value.get("en") or ""
    return "" if value is None else str(value)


def check_coupon_pages(site: "builder.Site") -> None:
    """095-B: 쿠폰 전용 페이지 3종 파일·/codes/ 자리표시자 치환·내부 링크 검사."""
    records = list(getattr(site, "coupon_pages", []) or [])
    if len(records) != 3:
        errors.append(f"쿠폰 페이지 레코드 {len(records)}개 (기대 3개, 095-B)")
        return
    for rec in records:
        if not (DIST / rec["html_rel"]).exists():
            errors.append(f"쿠폰 페이지 없음: dist/{rec['html_rel']}")
    hub = DIST / "codes" / "index.html"
    if not hub.exists():
        errors.append("dist/codes/index.html 없음 (095-B)")
        return
    raw = read(hub)
    if "<!--CP:GAME-LINKS-->" in raw:
        errors.append("dist/codes/index.html: CP:GAME-LINKS 자리표시자가 치환되지 않음 (095-B)")
    for rec in records:
        if f'data-cp-hub-link="{rec["game"]}"' not in raw:
            errors.append(f"dist/codes/index.html: {rec['game']} 쿠폰 페이지 링크 없음 (095-B)")

def check_sitemap(site: "builder.Site", pages: list[dict]) -> None:
    path = DIST / "sitemap.xml"
    if not path.exists():
        errors.append("sitemap.xml 없음")
        return
    try:
        tree = ElementTree.parse(path)
    except ElementTree.ParseError as exc:
        errors.append(f"sitemap.xml 파싱 오류: {exc}")
        return
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9",
          "x": "http://www.w3.org/1999/xhtml"}
    urls = tree.getroot().findall("s:url", ns)
    extra_apps = [a for a in site.extra_app_urls() if a["sitemap"]]
    tool_pages = site.tool_pages_published()
    coupon_records = list(getattr(site, "coupon_pages", []) or [])  # 095-B
    # 235-A: 색인 가능한 루트 `/`(220-A)도 sitemap 에 들어간다 — 기대 개수에 루트 1개를 더한다.
    root_url = f"{ORIGIN}{BASE}/"
    want = len(pages) + len(extra_apps) + len(tool_pages) + len(coupon_records) + 1
    if len(urls) != want:
        errors.append(f"sitemap.xml: url {len(urls)}개 (기대 {want}개)")
    expected = {ORIGIN + p["url"] for p in pages}
    extra_expected = {ORIGIN + a["url"] for a in extra_apps}
    tool_expected = {ORIGIN + t["url"]: t for t in tool_pages}
    coupon_expected = {r["abs_url"]: r for r in coupon_records}
    seen_locs: set[str] = set()
    for url in urls:
        loc = (url.findtext("s:loc", "", ns) or "").strip()
        if loc in seen_locs:
            errors.append(f"sitemap.xml: loc 중복 → {loc}")
        seen_locs.add(loc)
        if not loc.startswith(ORIGIN + "/"):
            errors.append(f"sitemap.xml: loc 이 운영 오리진({ORIGIN}) 밖 → {loc}")
            continue
        lastmod = (url.findtext("s:lastmod", "", ns) or "").strip()
        if lastmod and (not re.fullmatch(r"\d{4}-\d{2}-\d{2}", lastmod)
                        or lastmod > date.today().isoformat()):
            errors.append(f"sitemap.xml: {loc} lastmod 형식/미래 날짜 → {lastmod}")
        loc_rel = strip_base(loc[len(ORIGIN):]).strip("/")
        loc_file = DIST / loc_rel / "index.html" if loc_rel else DIST / "index.html"
        if loc_file.exists() and 'name="robots" content="noindex' in read(loc_file):
            errors.append(f"sitemap.xml: noindex 페이지가 sitemap 에 있음 → {loc}")
        if loc == root_url:
            # 235-A: 루트 `/` — 자기 canonical 파일·언어별 허브 hreflang(x-default=루트)이 있어야 한다.
            if not (DIST / "index.html").exists():
                errors.append("sitemap.xml: 루트 파일 없음 → dist/index.html")
            root_langs = {a.get("hreflang") for a in url.findall("x:link", ns)}
            if (not root_langs <= set(LANGS) | {"x-default"} or "x-default" not in root_langs
                    or len(url.findall("x:link", ns)) != len(LANGS) + 1):
                errors.append(f"sitemap.xml: 루트 {loc} 의 hreflang 링크 {sorted(root_langs)}")
            continue
        if loc in tool_expected:
            tool = tool_expected[loc]
            rel = strip_base(loc[len(ORIGIN):]).strip("/")
            if not (DIST / rel / "index.html").exists():
                errors.append(f"sitemap.xml: 파일 없음 → {loc}")
            langs = {a.get("hreflang") for a in url.findall("x:link", ns)}
            if langs != {tool["lang"], "x-default"}:
                errors.append(f"sitemap.xml: {loc} 의 hreflang 링크 {sorted(langs)}")
            if (url.findtext("s:lastmod", "", ns) or "") != tool["updated"]:
                errors.append(f"sitemap.xml: {loc} lastmod≠updated (P1-4)")
            continue
        if loc in coupon_expected:
            rec = coupon_expected[loc]
            if not (DIST / rec["html_rel"]).exists():
                errors.append(f"sitemap.xml: 쿠폰 파일 없음 → {loc}")
            langs = {a.get("hreflang") for a in url.findall("x:link", ns)}
            if langs != {rec["lang"], "x-default"}:
                errors.append(f"sitemap.xml: {loc} 의 hreflang 링크 {sorted(langs)}")
            if (url.findtext("s:lastmod", "", ns) or "") != rec["updated"]:
                errors.append(f"sitemap.xml: {loc} lastmod≠updated (095-B)")
            continue
        if loc in extra_expected:
            rel = strip_base(loc[len(ORIGIN):]).strip("/")
            if not (DIST / rel / "index.html").exists():
                errors.append(f"sitemap.xml: 파일 없음 → {loc}")
            alternates = url.findall("x:link", ns)
            langs = {a.get("hreflang") for a in alternates}
            if not langs or not langs <= set(LANGS) | {"x-default"} or "x-default" not in langs:
                errors.append(f"sitemap.xml: {loc} 의 hreflang 링크 {sorted(langs)}")
            # lastmod 는 실제 갱신일을 모르면 생략이 정상(빌드일 날조 금지)
            continue
        if loc not in expected:
            errors.append(f"sitemap.xml: 등록되지 않은 주소 → {loc}")
            continue
        rel = loc[len(ORIGIN):]
        rel = strip_base(rel).strip("/")
        if not (DIST / rel / "index.html").exists():
            errors.append(f"sitemap.xml: 파일 없음 → {loc}")
        alternates = url.findall("x:link", ns)
        if len(alternates) != len(LANGS) + 1:
            errors.append(f"sitemap.xml: {loc} 의 hreflang 링크 {len(alternates)}개")
            # lastmod 는 실제 갱신일을 모르면 생략이 정상(빌드일 날조 금지)


def check_faq_visible() -> None:
    """065-G: FAQPage JSON-LD 질문은 화면에도 같은 문장으로 있어야 합니다.

    062-B에서 화면에 없던 FAQ를 렌더링해 맞췄는데, 검사 없이는 다시
    어긋나도 모릅니다(구조화 데이터가 화면에 없는 내용을 주장하면
    검색엔진 신뢰·리치 결과 자격을 잃습니다). 페이지당 FAQPage는 1개만.
    """
    for path in sorted(DIST.rglob("*.html")):
        raw = read(path)
        if "FAQPage" not in raw:
            continue
        rel = path.relative_to(DIST).as_posix()
        questions: list[str] = []
        faq_nodes = 0
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>',
                                raw, re.S):
            try:
                payload = json.loads(block)
            except ValueError:
                continue  # JSON-LD 파싱 오류는 check_html_shell 쪽에서 잡습니다.
            nodes = payload.get("@graph") if isinstance(payload, dict) else None
            for node in nodes if isinstance(nodes, list) else [payload]:
                if isinstance(node, dict) and node.get("@type") == "FAQPage":
                    faq_nodes += 1
                    questions += [str(e.get("name") or "")
                                  for e in node.get("mainEntity") or []
                                  if isinstance(e, dict)]
        if faq_nodes > 1:
            errors.append(f"{rel}: FAQPage JSON-LD가 {faq_nodes}개 — 1개로 합칠 것")
        visible = html_lib.unescape(re.sub(
            r'<script type="application/ld\+json">.*?</script>', "", raw, flags=re.S))
        for question in questions:
            if question and question not in visible:
                errors.append(f"{rel}: FAQPage 질문이 화면에 없음 → {question[:60]}")


def check_freshness(site: "builder.Site") -> None:
    """065-G: 데이터 신선도 가드 — 오래 방치된 허브·가이드를 경고로 표면화.

    날짜를 오늘로 속이지 않습니다(sitemap lastmod 정직성, 062-B). 대신
    기준일을 넘기면 검사가 실패해 갱신 여부를 결정하게 합니다.
    독립 허브(패치·쿠폰 중심)는 21일, 가이드·출시 전 게임은 45일.
    """
    try:
        today = date.fromisoformat(str(site.build_date)[:10])
    except ValueError:
        return

    def age_days(value: object) -> int | None:
        try:
            return (today - date.fromisoformat(str(value or "")[:10])).days
        except ValueError:
            return None

    for slug, meta in sorted(site.apps_meta.items()):
        age = age_days(meta.get("updated"))
        if age is None:
            warnings.append(f"신선도: data/apps.json {slug} updated 날짜 없음/형식 오류")
        elif age < 0:
            errors.append(f"신선도: data/apps.json {slug} updated가 미래({meta.get('updated')})")
        elif age > 21:
            warnings.append(f"신선도: {slug} 허브가 {age}일째 미갱신"
                            f"(updated {meta.get('updated')}) — 갱신하거나 날짜 근거를 남길 것")
    for guide in site.guides:
        age = age_days(guide.updated_at)
        if age is not None and age > 45:
            warnings.append(f"신선도: 가이드 {guide.slug}가 {age}일째 미갱신"
                            f"(updated {guide.updated_at}) — 출처 재확인 필요")
        verified = [str(s.get("verified_at") or "") for s in guide.sources]
        if verified and max(verified) > str(guide.updated_at)[:10]:
            errors.append(f"신선도: 가이드 {guide.slug} 출처 확인일({max(verified)})이 "
                          f"글 갱신일({guide.updated_at})보다 늦음 — updated_at을 맞출 것")
    for game in site.games:
        age = age_days(game.meta.get("updated_at"))
        if age is not None and age > 45:
            warnings.append(f"신선도: 게임 {game.slug} 메타가 {age}일째 미갱신"
                            f"(updated_at {str(game.meta.get('updated_at'))[:10]})")


def check_seo_uniqueness(site: "builder.Site") -> None:
    """066-G: sitemap 등재 페이지의 title/description 중복·고아·날짜 정합 가드.

    065-G가 관련글 분산과 방치 경고를 맡았고, 여기는 그 다음 구멍입니다:
    중복 메타(검색 결과에서 서로 경쟁), canonical≠og:url, 내부 링크를
    하나도 못 받는 등재 페이지, 미래 lastmod, Article dateModified와
    sitemap lastmod 불일치. 전부 현재 데이터는 통과하는 회귀 방지용입니다.
    """
    sitemap = DIST / "sitemap.xml"
    if not sitemap.exists():
        return  # check_sitemap이 이미 오류를 냅니다.
    try:
        tree = ElementTree.parse(sitemap)
    except ElementTree.ParseError:
        return
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    lastmod: dict[str, str] = {}
    for url in tree.getroot().findall("s:url", ns):
        loc = (url.findtext("s:loc", "", ns) or "").strip()
        mod = (url.findtext("s:lastmod", "", ns) or "").strip()
        if loc:
            lastmod[loc] = mod
        if not mod:
            continue  # 실제 갱신일을 모르면 lastmod 생략이 정상
        try:
            mod_date = date.fromisoformat(mod[:10])
        except ValueError:
            errors.append(f"sitemap.xml: {loc} lastmod 형식 오류 → {mod!r} (066-G)")
            continue
        try:
            build_day = date.fromisoformat(str(site.build_date)[:10])
        except ValueError:
            build_day = None
        if build_day and mod_date > build_day:
            errors.append(f"sitemap.xml: {loc} lastmod가 미래({mod}) (066-G)")

    titles: dict[str, str] = {}
    descs: dict[str, str] = {}
    inbound: dict[str, int] = {loc: 0 for loc in lastmod}
    for path in sorted(DIST.rglob("*.html")):
        raw = read(path)
        rel = path.relative_to(DIST).as_posix()
        canonical_m = re.search(r'<link rel="canonical" href="([^"]+)"', raw)
        canonical = canonical_m.group(1) if canonical_m else ""
        # 내부 링크 수신 수 (자기 페이지 링크 제외)
        for href in re.findall(r'href="(/[^"]*)"', raw):
            target = ORIGIN + href.split("#")[0].split("?")[0]
            if target in inbound and target != canonical:
                inbound[target] += 1
        own_url = ORIGIN + BASE + "/" + ("" if rel == "index.html"
                                         else rel.removesuffix("index.html"))
        if (canonical not in lastmod or canonical != own_url
                or 'name="robots" content="noindex' in raw):
            continue  # canonical 통합 중복 주소(루트·짧은 주소)는 등재 페이지 아님
        title_m = re.search(r"<title>([^<]+)</title>", raw)
        desc_m = re.search(r'<meta name="description" content="([^"]+)"', raw)
        og_url_m = re.search(r'<meta property="og:url" content="([^"]+)"', raw)
        if og_url_m and og_url_m.group(1) != canonical:
            errors.append(f"{rel}: og:url이 canonical과 다름 (066-G)")
        for label, match, seen in (("title", title_m, titles),
                                   ("description", desc_m, descs)):
            if not match:
                continue
            value = html_lib.unescape(match.group(1)).strip()
            if value in seen:
                errors.append(f"{rel}: {label} 중복 — {seen[value]}와 같음 (066-G)")
            else:
                seen[value] = rel
        modified_m = re.search(r'"dateModified":\s*"([^"]+)"', raw)
        # 072-F: dateModified 가 아예 없는 등재 페이지도 오류 — 예전에는
        # 허브·게임·정책 페이지가 sitemap lastmod 만 있고 페이지 자체
        # 신선도 신호가 없어도 통과했습니다.
        if not modified_m:
            errors.append(f"{rel}: JSON-LD dateModified 없음 (072-F)")
        elif lastmod.get(canonical) != modified_m.group(1)[:10]:
            errors.append(
                f"{rel}: Article dateModified({modified_m.group(1)[:10]})와 "
                f"sitemap lastmod({lastmod.get(canonical)}) 불일치 (066-G)")
        # 070-F: 가이드 글은 og:type=article + article:*_time 이 JSON-LD
        # datePublished/dateModified 와 같아야 합니다(신선도 신호 정합).
        if "/guides/" in canonical and not canonical.rstrip("/").endswith("/guides"):
            if 'property="og:type" content="article"' not in raw:
                errors.append(f"{rel}: 가이드 og:type이 article이 아님 (070-F)")
            for meta_name, json_key in (("article:published_time", "datePublished"),
                                        ("article:modified_time", "dateModified")):
                meta_m = re.search(
                    rf'<meta property="{meta_name}" content="([^"]+)"', raw)
                json_m = re.search(rf'"{json_key}":\s*"([^"]+)"', raw)
                if not meta_m:
                    errors.append(f"{rel}: {meta_name} 없음 (070-F)")
                elif json_m and meta_m.group(1)[:10] != json_m.group(1)[:10]:
                    errors.append(
                        f"{rel}: {meta_name}({meta_m.group(1)[:10]})와 "
                        f"JSON-LD {json_key}({json_m.group(1)[:10]}) 불일치 (070-F)")
    for loc, count in sorted(inbound.items()):
        if count == 0:
            errors.append(f"SEO: sitemap 등재 페이지가 내부 링크 0개(고아) → {loc} (066-G)")


def check_seo_071f() -> None:
    """071-F: 공유 alt·설명 상한·가이드 날짜 정합·OG 이미지 실재 가드.

    070-F 가 공통 메타의 '존재'를 봤다면 여기는 '값'을 봅니다: 전 페이지
    og:image:alt 가 "NEXA" 로 같던 것, 설명이 160자 상한(058-B)을 넘던
    10쪽, 가이드 화면 날짜가 <time> 이 아니던 것, 선언한 OG 크기
    (1200x630)와 실제 PNG 가 어긋나도 모르던 것을 회귀 방지합니다.
    """
    import struct
    png_dims: dict[str, tuple[int, int] | None] = {}

    def dims_of(url: str) -> tuple[int, int] | None:
        # 073-F: 타이틀별 카드는 JPEG(사진 PNG 는 3배 무거움)라 둘 다 읽습니다.
        rel = strip_base(url[len(ORIGIN):]) if url.startswith(ORIGIN) else ""
        if rel not in png_dims:
            path = DIST / rel.lstrip("/")
            data = path.read_bytes() if path.exists() else b""
            dims = None
            if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
                dims = struct.unpack(">II", data[16:24])
            elif data[:2] == b"\xff\xd8":  # JPEG SOF0/SOF2
                pos = 2
                while pos + 9 < len(data):
                    if data[pos] != 0xFF:
                        break
                    marker = data[pos + 1]
                    if marker in (0xC0, 0xC2):
                        height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
                        dims = (width, height)
                        break
                    pos += 2 + struct.unpack(">H", data[pos + 2:pos + 4])[0]
            png_dims[rel] = dims
        return png_dims[rel]

    for path in sorted(DIST.rglob("*.html")):
        if path.name.startswith("google"):
            continue
        raw = read(path)
        rel = path.relative_to(DIST).as_posix()
        # alt 기준은 og:title(독립 허브는 <title>보다 짧은 공유 제목).
        title_m = (re.search(r'<meta property="og:title" content="([^"]*)"', raw)
                   or re.search(r"<title>([^<]+)</title>", raw))
        title = html_lib.unescape(title_m.group(1)).strip() if title_m else ""
        for label, pattern in (
                ("og:image:alt", r'<meta property="og:image:alt" content="([^"]*)"'),
                ("twitter:image:alt", r'<meta name="twitter:image:alt" content="([^"]*)"')):
            m = re.search(pattern, raw)
            if not m:
                errors.append(f"{rel}: {label} 없음 (071-F)")
            elif title and html_lib.unescape(m.group(1)).strip() != title:
                errors.append(f"{rel}: {label}가 페이지 제목과 다름 → "
                              f"{html_lib.unescape(m.group(1))[:40]!r} (071-F)")
        desc_m = re.search(r'<meta name="description" content="([^"]+)"', raw)
        if desc_m and len(html_lib.unescape(desc_m.group(1))) > 160:
            errors.append(f"{rel}: meta description "
                          f"{len(html_lib.unescape(desc_m.group(1)))}자 — "
                          f"160자 상한 초과 (071-F)")
        og_m = re.search(r'<meta property="og:image" content="([^"]+)"', raw)
        if og_m:
            dims = dims_of(og_m.group(1))
            if dims is None:
                errors.append(f"{rel}: og:image 파일 없음/이미지 아님 → "
                              f"{og_m.group(1)} (071-F)")
            else:
                for label, actual in (("og:image:width", dims[0]),
                                      ("og:image:height", dims[1])):
                    m = re.search(rf'<meta property="{label}" content="(\d+)"', raw)
                    if m and int(m.group(1)) != actual:
                        errors.append(f"{rel}: {label} 선언 {m.group(1)} ≠ "
                                      f"실제 이미지 {actual} (071-F)")
        canonical_m = re.search(r'<link rel="canonical" href="([^"]+)"', raw)
        canonical = canonical_m.group(1) if canonical_m else ""
        if "/guides/" in canonical and not canonical.rstrip("/").endswith("/guides"):
            if 'property="article:section"' not in raw:
                errors.append(f"{rel}: article:section 없음 (071-F)")
            if 'property="article:tag"' not in raw:
                errors.append(f"{rel}: article:tag 없음 (071-F)")
            for meta_name in ("article:published_time", "article:modified_time"):
                m = re.search(rf'<meta property="{meta_name}" content="([^"]+)"', raw)
                if m and f'<time class="mono" datetime="{m.group(1)[:10]}">' not in raw:
                    errors.append(f"{rel}: 화면 날짜 <time datetime="
                                  f"{m.group(1)[:10]}> 없음 — {meta_name}와 "
                                  f"어긋남 (071-F)")


def check_feed() -> None:
    path = DIST / "feed.xml"
    if not path.exists():
        errors.append("feed.xml 없음")
        return
    try:
        tree = ElementTree.parse(path)
    except ElementTree.ParseError as exc:
        errors.append(f"feed.xml 파싱 오류: {exc}")
        return
    if tree.getroot().tag != "rss":
        errors.append("feed.xml 루트가 rss가 아님")
    items = tree.getroot().findall("./channel/item")
    if not items:
        errors.append("feed.xml 에 item 이 없음")
    # 066-G: RSS 날짜는 RFC 822, 최신순, guid 유일 — 리더 신선도 정렬의 전제.
    atom = {"atom": "http://www.w3.org/2005/Atom"}
    self_link = tree.getroot().find("./channel/atom:link[@rel='self']", atom)
    if self_link is None or not (self_link.get("href") or "").endswith("/feed.xml"):
        errors.append("feed.xml: atom:link rel=self 없음/불일치 (066-G)")

    def rfc822(value: str, label: str):
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            errors.append(f"feed.xml: {label}가 RFC 822 날짜가 아님 → {value!r} (066-G)")
            return None
        if parsed is None or parsed.tzinfo is None:
            errors.append(f"feed.xml: {label}에 시간대가 없음 → {value!r} (066-G)")
            return None
        return parsed

    rfc822((tree.getroot().findtext("./channel/lastBuildDate") or "").strip(),
           "lastBuildDate")
    guids: list[str] = []
    pub_dates = []
    for item in items:
        link = (item.findtext("link") or "").strip()
        if not link.startswith(("http://", "https://")):
            errors.append(f"feed.xml: item link 가 절대 주소가 아님 → {link!r}")
        guid = (item.findtext("guid") or "").strip()
        if not guid:
            errors.append(f"feed.xml: guid 없는 item → {link!r} (066-G)")
        guids.append(guid)
        pub = (item.findtext("pubDate") or "").strip()
        if pub:
            parsed = rfc822(pub, "pubDate")
            if parsed:
                pub_dates.append(parsed)
    if len(guids) != len(set(guids)):
        errors.append("feed.xml: guid 중복 (066-G)")
    if pub_dates != sorted(pub_dates, reverse=True):
        errors.append("feed.xml: item이 최신순이 아님 (066-G)")

    # 073-F: 언어별 피드 — 파일·언어·self 주소·가이드 링크 언어가 맞아야 합니다.
    html_langs = {"ko": "ko", "en": "en", "zh-Hant": "zh-Hant"}
    for lang in LANGS:
        rel = f"{SLUGS[lang]}/feed.xml"
        lang_path = DIST / rel
        if not lang_path.exists():
            errors.append(f"{rel} 없음 (073-F)")
            continue
        try:
            lang_tree = ElementTree.parse(lang_path)
        except ElementTree.ParseError as exc:
            errors.append(f"{rel} 파싱 오류: {exc} (073-F)")
            continue
        channel = lang_tree.getroot().find("./channel")
        if channel is None:
            errors.append(f"{rel}: channel 없음 (073-F)")
            continue
        if (channel.findtext("language") or "").strip() != html_langs.get(lang, lang):
            errors.append(f"{rel}: language 가 {lang} 이 아님 (073-F)")
        self_link = channel.find("./atom:link[@rel='self']", atom)
        expected_self = f"{ORIGIN}{BASE}/{rel}"
        if self_link is None or self_link.get("href") != expected_self:
            errors.append(f"{rel}: atom:link self 가 {expected_self} 가 아님 (073-F)")
        lang_items = channel.findall("./item")
        if not lang_items:
            errors.append(f"{rel}: item 이 없음 (073-F)")
        for item in lang_items:
            link = (item.findtext("link") or "").strip()
            if "/guides/" in link and f"/{SLUGS[lang]}/guides/" not in link:
                errors.append(f"{rel}: 가이드 링크 언어가 다름 → {link} (073-F)")
                break


def check_seo_073f(site: "builder.Site") -> None:
    """073-F: 타이틀별 OG 카드·언어별 RSS 발견 링크·404 복구 동선 가드."""
    def og_of(rel: str) -> str:
        path = DIST / rel
        if not path.exists():
            return ""
        match = re.search(r'<meta property="og:image" content="([^"]+)"', read(path))
        return match.group(1) if match else ""

    for slug in builder.EXTRA_APPS:
        expected = site.og_image_url(slug)
        if og_of(f"{slug}/index.html") != expected:
            errors.append(f"{slug}/index.html: og:image 가 타이틀 카드가 아님 (073-F)")
    for game in site.games:
        for lang in LANGS:
            rel = site.html_rel(site.url(lang, game, "home"))
            if og_of(rel) != site.og_image_url(game.slug):
                errors.append(f"{rel}: og:image 가 타이틀 카드가 아님 (073-F)")
    for guide in site.guides:
        slug = site.guide_game_slug(guide) or ""
        expected = site.og_image_url(slug)
        for lang in LANGS:
            rel = site.html_rel(site.guide_url(lang, guide))
            if og_of(rel) != expected:
                errors.append(f"{rel}: og:image 가 가이드 게임 카드가 아님 (073-F)")
                break
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        if og_of(rel) != site.og_image_url():
            errors.append(f"{rel}: 허브 og:image 는 공용 이미지여야 함 (073-F)")
        if f'href="{site.rss_url(lang)}"' not in raw:
            errors.append(f"{rel}: RSS 발견 링크가 언어판이 아님 (073-F)")
        if raw.count('fetchpriority="high"') != 1:
            errors.append(f"{rel}: fetchpriority=high 가 1개가 아님 (073-F)")
    notfound = read(DIST / "404.html") if (DIST / "404.html").exists() else ""
    for slug in ("lol", "tft", "pokemon", "codes"):
        if f'href="{site.extra_app_href(slug)}"' not in notfound:
            errors.append(f"404.html: 인기 허브 링크 없음 → {slug} (073-F)")
    for lang in LANGS:
        if f'data-notfound-lang="{lang}"' not in notfound:
            errors.append(f"404.html: {lang} 블록 없음 (073-F)")


def check_manifest() -> None:
    """070-F: manifest.webmanifest — 유효 JSON, 시작 주소·아이콘이 실재."""
    path = DIST / "manifest.webmanifest"
    if not path.exists():
        errors.append("manifest.webmanifest 없음 (070-F)")
        return
    try:
        data = json.loads(read(path))
    except json.JSONDecodeError as exc:
        errors.append(f"manifest.webmanifest 파싱 오류: {exc} (070-F)")
        return
    for key in ("name", "short_name", "start_url", "scope", "display",
                "theme_color", "background_color", "icons"):
        if not data.get(key):
            errors.append(f"manifest.webmanifest: {key} 없음 (070-F)")
    start = strip_base(str(data.get("start_url") or ""))
    if start and not (DIST / start.lstrip("/") / "index.html").exists():
        errors.append(f"manifest.webmanifest: start_url 파일 없음 → {start} (070-F)")
    for icon in data.get("icons") or []:
        src = strip_base(str(icon.get("src") or ""))
        if not src or not (DIST / src.lstrip("/")).exists():
            errors.append(f"manifest.webmanifest: 아이콘 파일 없음 → {src} (070-F)")
        if not icon.get("sizes") or not icon.get("type"):
            errors.append(f"manifest.webmanifest: 아이콘 sizes/type 없음 → {src} (070-F)")
    # 073-F: 설치 기준 아이콘(192/512 any + maskable)이 빠지면 회귀입니다.
    icon_kinds = {(str(i.get("sizes")), str(i.get("purpose") or "any"))
                  for i in data.get("icons") or []}
    for kind in (("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")):
        if kind not in icon_kinds:
            errors.append(f"manifest.webmanifest: {kind[0]} {kind[1]} 아이콘 없음 (073-F)")


def check_robots_headers() -> None:
    robots = DIST / "robots.txt"
    if not robots.exists():
        errors.append("robots.txt 없음")
    elif f"Sitemap: {ORIGIN}{BASE}/sitemap.xml" not in read(robots):
        errors.append("robots.txt 에 Sitemap 주소가 없음")
    headers = DIST / "_headers"
    if not headers.exists():
        errors.append("_headers 없음")
    elif "/assets/*" not in read(headers):
        errors.append("_headers 에 /assets/* 캐시 규칙이 없음")
    elif "/sitemap.xml" not in read(headers) or "/robots.txt" not in read(headers):
        errors.append("_headers 에 sitemap.xml·robots.txt 신선도 규칙이 없음")
    redirects = DIST / "_redirects"
    if not redirects.exists():
        errors.append("_redirects 없음 (220-A)")
    else:
        raw = read(redirects)
        if re.search(r"\{\{[A-Za-z_]+\}\}", raw):
            errors.append("_redirects 에 치환되지 않은 자리표시자가 남음 (220-A)")
        for line in raw.splitlines():
            rule = line.strip()
            if not rule or rule.startswith("#"):
                continue
            parts = rule.split()
            if len(parts) < 2 or not parts[0].startswith("/"):
                errors.append(f"_redirects 규칙 형식 오류: {rule!r}")
                continue
            target = parts[1]
            if not target.startswith((f"{ORIGIN}/", "/")) or "{{{" in target:
                errors.append(f"_redirects 대상 주소 오류: {rule!r}")
            rel = target[len(ORIGIN):] if target.startswith(ORIGIN) else target
            if "*" in rel or ":splat" in rel:
                continue
            rel_path = strip_base(rel).lstrip("/")
            exists = (DIST / rel_path / "index.html").is_file() if rel_path.endswith("/") or not rel_path else (DIST / rel_path).is_file()
            if not exists:
                errors.append(f"_redirects 대상이 dist 에 없음: {rule!r}")
        # 독립 허브(/<slug>/)면서 dist/ko/<slug>/ 가 없는 탈은 /ko/<slug>/ 301 이 있어야 합니다.
        for slug in builder.EXTRA_APPS:
            if slug == "ananta":  # /ko/ananta/ 실제 페이지가 있는 이중 허브
                continue
            has_page = (DIST / "ko" / slug / "index.html").is_file()
            if has_page:
                continue
            if f"/ko/{slug}/ {ORIGIN}/{slug}/ 301" not in raw:
                errors.append(f"_redirects 누락: /ko/{slug}/ → /{slug}/ (220-A)")


def check_verification_files() -> None:
    """검색엔진 소유확인 HTML 파일 — dist/ 루트에 정확한 한 줄로 있어야 합니다."""
    verification = CONFIG.get("verification") or {}
    token = (verification.get("google_html_file") or "").strip()
    if not token:
        return
    rel = f"{token}.html"
    path = DIST / rel
    if not path.exists():
        errors.append(f"소유확인 파일 없음 → dist/{rel}")
        return
    body = path.read_bytes().decode("utf-8")
    expected = f"google-site-verification: {rel}"
    if body.rstrip("\r\n") != expected:
        errors.append(f"dist/{rel}: 본문이 다름 → {body!r} (기대 {expected!r})")


def check_search_index(site: "builder.Site") -> None:
    hub = read(DIST / site.html_rel(site.url("ko", None, "hub")))
    match = re.search(r'<meta name="search-index" content="([^"]+)">', hub)
    if not match:
        errors.append("허브에 search-index meta 태그가 없음")
        return
    rel = strip_base(match.group(1)).lstrip("/")
    path = DIST / rel
    if not path.exists():
        errors.append(f"검색 인덱스 파일 없음 → /{rel}")
        return
    try:
        payload = json.loads(read(path))
    except json.JSONDecodeError as exc:
        errors.append(f"{rel} 파싱 오류: {exc}")
        return
    entries = payload.get("entries") or []
    if not entries:
        errors.append(f"{rel} 에 항목이 없음")
    by_lang = {lang: 0 for lang in LANGS}
    seen_urls = set()
    for entry in entries:
        for field in ("lang", "kind", "title", "url", "keys"):
            if not entry.get(field):
                errors.append(f"{rel}: {field} 누락 → {entry}")
        lang = entry.get("lang")
        if lang not in by_lang:
            errors.append(f"{rel}: 알 수 없는 언어 {lang}")
        else:
            by_lang[lang] += 1
        url = entry.get("url", "")
        path_part = strip_base(url.split("#")[0])
        target = DIST / path_part.lstrip("/")
        if path_part.endswith("/"):
            target = target / "index.html"
        if not target.exists():
            errors.append(f"{rel}: 대상 없음 → {url}")
        anchor = url.split("#")[1] if "#" in url else ""
        if anchor and target.exists() and f'id="{anchor}"' not in read(target):
            errors.append(f"{rel}: 앵커 없음 → {url}")
        key = (lang, url)
        if key in seen_urls:
            warnings.append(f"{rel}: 중복 항목 {url} ({lang})")
        seen_urls.add(key)
    for lang, count in by_lang.items():
        if count < 2 + len(site.games):
            errors.append(f"{rel}: {lang} 항목 {count}개 — 너무 적음")
    for game in site.games:
        if not any(game.slug in e.get("url", "") for e in entries):
            errors.append(f"{rel}: {game.slug} 항목 없음")


def check_data(site: "builder.Site") -> None:
    """registry·게임 데이터의 교차 일관성."""
    for game in site.games:
        for lang in LANGS:
            if not tr_safe(game.meta.get("titles"), lang):
                errors.append(f"{game.slug}: titles.{lang} 없음")
        theme = game.theme or {}
        for key in ("accent", "accent_soft", "gradient", "mark"):
            if not theme.get(key):
                errors.append(f"{game.slug}: theme.{key} 없음")
        if theme.get("accent") and not re.fullmatch(r"#[0-9a-fA-F]{6}", theme["accent"]):
            errors.append(f"{game.slug}: theme.accent 형식 오류 {theme['accent']!r}")
        if game.status == "active" and not game.meta.get("facts"):
            warnings.append(f"{game.slug}: active 게임인데 facts 가 없음")
        if game.updates:
            sources = game.updates.get("sources", [])
            if not sources:
                warnings.append(f"{game.slug}: updates.json 에 sources 가 없음")

    raw = read(DIST / site.html_rel(site.url("ko", None, "hub")))
    for game in site.games:
        if game.title("ko") not in raw:
            errors.append(f"ko 허브에 {game.slug} 이름이 없음")
    for game in site.games:
        if "characters" in game.modules:
            chars_page = read(DIST / site.html_rel(site.url("ko", game, "characters")))
            if chars_page.count("data-char-card") != len(game.characters.get("characters", [])):
                errors.append(f"{game.slug}: ko 캐릭터 카드 수 불일치")


def check_track3(site: "builder.Site") -> None:
    """통합 검색·상태 분리·대표 이미지·즐겨찾기 (P0 #01 / P1 #03 #06 #07 #08 #09)."""
    hub_rel = site.html_rel(site.url("ko", None, "hub"))
    hub = read(DIST / hub_rel)

    # --- 검색 색인: 독립 허브까지 14개 타이틀 전부 + 하위 도구 ---
    match = re.search(r'<meta name="search-index" content="([^"]+)">', hub)
    if match:
        path = DIST / strip_base(match.group(1)).lstrip("/")
        if path.exists():
            try:
                entries = json.loads(read(path)).get("entries") or []
            except json.JSONDecodeError:
                entries = []
            urls = {entry.get("url", "") for entry in entries}
            for app in site.extra_app_urls():
                if app["url"] not in urls:
                    errors.append(f"검색 색인에 독립 허브 없음 → {app['url']}")
                tool_urls = [u for u in urls if u.startswith(app["url"] + "#")]
                if not tool_urls:
                    errors.append(f"검색 색인에 {app['slug']} 하위 툴이 없음")
            for entry in entries:
                if not entry.get("cat"):
                    errors.append(f"검색 색인 항목에 카테고리(cat) 없음 → {entry.get('url')}")
                    break
            if not any(entry.get("cat") == "related" for entry in entries):
                pass  # 관련 게임은 검색어에 따라 클라이언트가 붙입니다

    # --- 074-E: 내부 관리용 상태 문구('게임 상태: 정식 출시' 등)는 홈 카드에서 제거 ---
    expected_cards = len(site.hub_game_items())
    for banned in ("게임 상태", "데이터 상태", "데이터 연동 완료"):
        if banned in hub:
            errors.append(f"{hub_rel}: 금지된 내부 관리 문구 {banned!r} 가 남아 있음")
    if hub.count('class="state-chip"') or 'class="state-pair' in hub:
        errors.append(f"{hub_rel}: 상태 칩 마크업이 남아 있음")
    # 도구 4종은 게임 목록에서 빠지고, 2027 출시 예정(데이터 없음) 카드는 버튼 1개만
    for slug in builder.PLATFORM_TOOLS:
        if f'data-slug="{slug}"' in hub:
            errors.append(f"{hub_rel}: 플랫폼 도구 {slug} 가 게임 목록에 남아 있음")
    for item in site.hub_game_items():
        if item["kind"] == "game" and item["slug"] not in builder.EXTRA_APPS:
            game = item["game"]
            open_modules = [m for m in game.modules_active() if m != "home"]
            if not open_modules and game.status != "active":
                card = re.search(r'<article class="nh-card"[^>]*data-slug="' + re.escape(game.slug) + r'".*?</article>', hub, re.S)
                if card:
                    body = card.group(0)
                    if body.count('class="nh-chip"') or body.count('class="nh-cta"') != 1:
                        errors.append(f"{hub_rel}: {game.slug} 카드에 빈 껍데기 링크가 남음 — 버튼 1개만 둘 것")

    # --- 대표 이미지 (P1 #07) — data/apps.json 에 메타가 있는 타이틀과 registry 게임 ---
    covered = ([game.slug for game in site.games]
               + [slug for slug in builder.EXTRA_APPS
                  if slug in site.apps_meta and slug not in builder.PLATFORM_TOOLS])
    for slug in covered:
        cover = site.cover_url(slug)
        if not cover:
            errors.append(f"대표 이미지 없음 → site/static/img/games/{slug}.webp")
            continue
        rel = strip_base(cover).lstrip("/")
        if not (DIST / rel).exists():
            errors.append(f"대표 이미지가 dist에 없음 → {cover}")
        if cover not in hub:
            errors.append(f"{hub_rel}: {slug} 카드에 대표 이미지가 없음")

    # --- 즐겨찾기·카테고리 탭 (P1 #06 #08 #09 → 074-E 홈) ---
    for marker in ("data-fav-toggle", "data-genre-blocks", "data-game-count", "data-genre-filter"):
        if marker not in hub:
            errors.append(f"{hub_rel}: {marker} 없음")
    favs = hub.count('data-fav-toggle="')
    if favs != expected_cards:
        errors.append(f"{hub_rel}: 즐겨찾기 버튼 {favs}개 (게임 카드 {expected_cards}개)")
    for tab, _ in builder.HUB_CATEGORY_TABS:
        if f'data-genre-filter="{tab}"' not in hub:
            errors.append(f"{hub_rel}: 카테고리 탭 {tab} 없음")

    # --- 홈 4섹션 (104-B) ---
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        for key in ("hub.home.pinned_title", "hub.home.games_title",
                    "hub.home.tools_title", "hub.home.guides_title"):
            if site.P.get(key, lang) not in raw:
                errors.append(f"{rel}: 홈 섹션 제목 없음 ({key})")



def check_brand_and_locale(site: "builder.Site") -> None:
    """브랜드 자산 통일(P3 #18)과 en·zh-hant 페이지의 한국어 잔재 0건(P2 #15)."""
    og_url = site.og_image_url()
    # 076: A안 프리즘 넥서스 로고 — 헤더는 테마별 가로 로고(light/dark) 두 장을 모두 담습니다.
    logo_urls = (site.asset_url(builder.BRAND_LOGO_LIGHT_PATH),
                 site.asset_url(builder.BRAND_LOGO_DARK_PATH))
    letter_mark = '<span class="nx-brand-mark" aria-hidden="true">N</span>'
    for path in DIST.rglob("*.html"):
        rel = path.relative_to(DIST).as_posix()
        raw = read(path)
        og_m = re.search(r'<meta property="og:image" content="([^"]+)"', raw)
        if og_m:
            # 073-F: 공용 이미지 또는 등록된 타이틀의 카드만 허용합니다.
            card_slugs = set(builder.EXTRA_APPS) | set(site.by_slug)
            card_m = re.fullmatch(
                re.escape(ORIGIN + BASE) + r"/assets/img/og/([a-z0-9-]+)\.jpg",
                og_m.group(1))
            if og_m.group(1) != og_url and not (
                    card_m and card_m.group(1) in card_slugs):
                errors.append(f"{rel}: og:image 가 공용 이미지/타이틀 카드가 아님"
                              f" → {og_m.group(1)} (073-F)")
        if 'class="nx-brand"' in raw:
            if not all(url in raw for url in logo_urls):
                errors.append(f"{rel}: 상단 로고가 NEXA A안 로고(light/dark)가 아님")
            if 'nexa-mark.svg' in raw:
                errors.append(f"{rel}: 옛 심볼(nexa-mark.svg)이 상단 로고로 남아 있음")
            if letter_mark in raw:
                errors.append(f"{rel}: 글자 로고(N)가 남아 있음")
        icons = re.findall(r'<link rel="icon"[^>]*>', raw)
        if icons and not any(builder.FAVICON_PATH in tag for tag in icons):
            errors.append(f"{rel}: 파비콘이 공용 심볼({builder.FAVICON_PATH})이 아님")

    hangul = re.compile(r"[\uac00-\ud7a3]")
    for lang in LANGS:
        if lang == "ko":
            continue
        folder = DIST / SLUGS[lang]
        if not folder.exists():
            continue
        for path in sorted(folder.rglob("*.html")):
            rel = path.relative_to(DIST).as_posix()
            raw = read(path)
            # 언어 전환기의 '한국어'는 그 언어의 이름이라 원문 그대로 둠니다.
            raw = re.sub(r'<a [^>]*hreflang="ko"[^>]*>한국어</a>', "", raw)
            found = hangul.findall(raw)
            if found:
                errors.append(f"{rel}: {lang} 페이지에 번역되지 않은 한국어가 {len(found)}자 있음")


def validate_today_payload(payload: object, label: str, expected_task_defaults: tuple[str, ...] | list[str]) -> list[str]:
    """'오늘의 NEXA' payload 구조·파싱 실패·필수 데이터 검증.

    정상적인 0건(빈 배열 [])과 파싱 실패(None 또는 형식 깨짐)를 구분합니다.
    """
    issues: list[str] = []
    if not isinstance(payload, dict):
        return [f"{label}: data-today-data JSON 이 객체가 아님"]

    date_val = payload.get("date")
    if not isinstance(date_val, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_val):
        issues.append(f"{label}: today_stats.date 형식 오류 → {date_val!r}")

    # 1) codes: None 이면 파싱 실패, [] 는 유효한 0건
    codes = payload.get("codes")
    if codes is None or not isinstance(codes, list):
        issues.append(f"{label}: today_stats.codes 파싱 실패(None 또는 비배열)")
    else:
        for idx, row in enumerate(codes):
            ok_base = isinstance(row, list) and len(row) == 5 and all(isinstance(v, str) and v.strip() for v in row[:3])
            ok_end = (len(row) >= 4 and isinstance(row[3], str) and (
                row[3] == "" or bool(re.match(r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?)?$", row[3]))
            ))
            ok_status = (len(row) >= 5 and isinstance(row[4], str) and row[4] == "official")
            if not (ok_base and ok_end and ok_status):
                issues.append(f"{label}: today_stats.codes[{idx}] 형식/상태 오류 → {row!r}")
                break

    # 2) events: None 이면 파싱 실패, [] 는 정상적인 '오늘 일정 0건'
    events = payload.get("events")
    if events is None or not isinstance(events, list):
        issues.append(f"{label}: today_stats.events 파싱 실패(None 또는 비배열)")
    else:
        for idx, row in enumerate(events):
            ok_base = isinstance(row, list) and len(row) in (3, 4) and all(isinstance(v, str) and v.strip() for v in row[:3])
            ok_kind = (len(row) == 3) or isinstance(row[3], str)
            if not (ok_base and ok_kind):
                issues.append(f"{label}: today_stats.events[{idx}] 형식 오류 → {row!r}")
                break
            if not re.match(r"^\d{4}-\d{2}-\d{2}", row[1]) or not re.match(r"^\d{4}-\d{2}-\d{2}", row[2]):
                issues.append(f"{label}: today_stats.events[{idx}] 날짜 형식 오류 → {row!r}")
                break

    # 3) news: None 이면 파싱 실패, [] 는 정상적인 '오늘 신규 소식 0건'
    news = payload.get("news")
    if news is None or not isinstance(news, list):
        issues.append(f"{label}: today_stats.news 파싱 실패(None 또는 비배열)")
    else:
        for idx, row in enumerate(news):
            if not (isinstance(row, list) and len(row) == 2 and all(isinstance(v, str) and v.strip() for v in row)):
                issues.append(f"{label}: today_stats.news[{idx}] 형식 오류 → {row!r}")
                break
            if not re.match(r"^\d{4}-\d{2}-\d{2}", row[1]):
                issues.append(f"{label}: today_stats.news[{idx}] 날짜 형식 오류 → {row!r}")
                break

    # 4) tasks & taskDefault: MY NEXA 숙제 파싱 실패 시 None 또는 빈 dict/빈 d·w 로 떨어짐
    tasks = payload.get("tasks")
    task_default = payload.get("taskDefault")
    if not isinstance(task_default, list) or not task_default:
        issues.append(f"{label}: today_stats.taskDefault 가 비어 있거나 배열이 아님")
        task_default = list(expected_task_defaults)
    if tasks is None or not isinstance(tasks, dict) or not tasks:
        issues.append(f"{label}: today_stats.tasks 파싱 실패(None 또는 빈 객체)")
    else:
        for slug in task_default:
            entry = tasks.get(slug)
            if not isinstance(entry, dict):
                issues.append(f"{label}: today_stats.tasks 에 기본 게임 {slug!r} 누락")
                continue
            daily = entry.get("d")
            weekly = entry.get("w")
            if not isinstance(daily, list) or not isinstance(weekly, list):
                issues.append(f"{label}: today_stats.tasks[{slug!r}] d/w 배열 형식 오류")
            elif len(daily) + len(weekly) == 0:
                issues.append(f"{label}: today_stats.tasks[{slug!r}] 숙제 항목 0개 (파싱 실패 의심)")

    return issues


def check_today_stats(site: "builder.Site") -> None:
    """'오늘의 NEXA' 원본 블록 파싱 및 허브 HTML 임베드 정합성 검증."""
    # 원본 소스 블록 마커가 살아 있는지 확인(정상적인 '오늘 일정 0건'과 마커 파손을 구분)
    source_blocks = [
        ("codes", "var ACTIVE = [", "[", builder.SITE / "static" / "js" / "nexa-shared-data.js"),
        ("calendar", "var EVENTS = [", "[", None),
        ("feed", "var ITEMS = [", "[", None),
        ("my", "var TASKS = {", "{", None),
    ]
    for slug, marker, opener, custom_path in source_blocks:
        block = site.extra_js_block(slug, marker, opener=opener, path=custom_path)
        if not block.strip():
            errors.append(f"today_stats 원본 블록 파싱 실패 → {slug} ({marker})")

    live_data = site.today_stats()
    errors.extend(validate_today_payload(live_data, "site.today_stats()", builder.TASK_DEFAULT_GAMES))

    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        path = DIST / rel
        if not path.exists():
            continue
        raw = read(path)
        match = re.search(r'<script type="application/json" data-today-data>(.*?)</script>', raw, re.S)
        if not match:
            # 074-E: 홈은 Header + 3섹션으로 압축되어 '오늘의 NEXA' 섹션이 없습니다.
            # 원본 집계(site.today_stats)는 위에서 계속 검증합니다.
            continue
        try:
            embedded = json.loads(match.group(1).replace("<\\/", "</"))
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}: data-today-data JSON 파싱 오류 → {exc}")
            continue
        errors.extend(validate_today_payload(embedded, rel, builder.TASK_DEFAULT_GAMES))

        expected_counts = site.today_counts(embedded)
        for key in ("codes", "events", "tasks", "news"):
            val_match = re.search(rf'data-today-value="{key}">([^<]+)<', raw)
            if not val_match:
                errors.append(f"{rel}: data-today-value=\"{key}\" 타일 없음")
                continue
            rendered = val_match.group(1).strip()
            exp = expected_counts.get(key)
            if key == "tasks":
                setup_val = site.P.get("hub.today.tasks.setup", lang).strip()
                if exp is None or exp <= 0:
                    errors.append(f"{rel}: 오늘의 NEXA 'tasks' 원본 숙제 집계 실패({exp!r})")
                elif rendered != setup_val:
                    errors.append(f"{rel}: 오늘의 NEXA 'tasks' 신규 초기값({rendered!r}) !== 설정 유도({setup_val!r})")
            elif exp is None or rendered == "—":
                errors.append(f"{rel}: 오늘의 NEXA '{key}' 초기값이 누락 상태({rendered!r})")
            elif rendered != str(exp):
                errors.append(f"{rel}: 오늘의 NEXA '{key}' 표시값({rendered}) !== 계산값({exp})")


def check_game_data(site: "builder.Site") -> None:
    """게임 자료 SSOT(B-2) — 번들이 최신인지, 허브에 자료가 다시 하드코딩되지 않았는지 봅니다.

    · data/game-data/<slug>/ 를 방금 읽은 결과와 dist 번들이 바이트까지 같아야 합니다(손으로 고친 dist 금지).
    · 허브 HTML 은 자료 이름(inline_guard)을 리터럴로 다시 선언하면 안 됩니다 — 선언은 JSON 한 곳에만.
    · 문장 속 숫자(캐릭터 N명·보스 N종 …)가 SSOT 와 다르면 가이드·허브 어느 쪽이든 오류입니다.
    """
    sys.path.insert(0, str(ROOT / "scripts"))
    import game_data  # noqa: E402  (같은 폴더 모듈)

    for slug in game_data.slugs():
        try:
            game = game_data.load(slug)
        except game_data.GameDataError as exc:  # 정합성 오류 -> 그대로 게이트 실패
            errors.extend(str(exc).splitlines()[1:] or [str(exc)])
            continue
        payload = game_data.bundle_payload(game)
        expected_js = game_data.bundle_js(slug, payload)
        expected_json = game_data.bundle_json(payload)
        for name, expected in ((f"{slug}.js", expected_js), (f"{slug}.json", expected_json)):
            path = DIST / "assets" / "data" / "game-data" / name
            if not path.exists():
                errors.append(f"게임 자료 번들 없음: dist/assets/data/game-data/{name} — build.py --clean 으로 다시 빌드하세요")
            elif path.read_text(encoding="utf-8") != expected:
                errors.append(f"게임 자료 번들이 data/game-data/{slug}/ 와 다릅니다: {name} — dist 를 고치지 말고 다시 빌드하세요")

        hub_url, guards = game_data.hub_inline_guards(game)
        if hub_url:
            hub_path = DIST / site.html_rel(hub_url)
            if not hub_path.exists():
                errors.append(f"허브 HTML 없음: {hub_url}")
            else:
                raw = read(hub_path)
                script_src = f"/assets/data/game-data/{slug}.js"
                if script_src not in raw:
                    errors.append(f"{hub_url}: 게임 자료 번들({script_src})을 읽지 않습니다")
                for name in guards:
                    if re.search(rf"\b(?:const|let|var)\s+{re.escape(name)}\s*=\s*[\[{{]", raw):
                        errors.append(
                            f"{hub_url}: {name} 자료가 허브 HTML 에 다시 하드코딩됐습니다 — "
                            f"data/game-data/{slug}/ 의 JSON 만 고치세요(B-2)")

        facts = game_data.facts_of(game)
        checked: dict[str, int] = {}
        for guide in sorted((ROOT / "data" / "guides").glob(f"{slug}-*.json")):
            text = guide.read_text(encoding="utf-8")
            problems, seen = game_data.fact_conflicts(slug, facts, text, f"data/guides/{guide.name}")
            errors.extend(problems)
            for key, count in seen.items():
                checked[key] = checked.get(key, 0) + count
        if hub_url:
            hub_path = DIST / site.html_rel(hub_url)
            if hub_path.exists():
                problems, seen = game_data.fact_conflicts(slug, facts, read(hub_path), hub_url)
                errors.extend(problems)
                for key, count in seen.items():
                    checked[key] = checked.get(key, 0) + count
        if guards and not checked:
            warnings.append(f"{slug}: 사실 숫자를 문장에서 하나도 찾지 못했습니다 — FACT_RULES 를 확인하세요")


def check_hub_snapshots() -> None:
    """Keep fixed snapshot labels distinct from live claims on the game hubs."""
    for path in (ROOT / "site" / "extra").glob("*/index.html"):
        html = path.read_text(encoding="utf-8")
        if re.search(r'>(?:지금 패치|현행 버전|현재 픽업)(?:<| ·)', html):
            errors.append(f"{path.parent.name}: 고정 버전·픽업에는 기준일 또는 버전을 표시하세요")
    for name in ("i18n", "apps"):
        raw = (ROOT / "data" / f"{name}.json").read_text(encoding="utf-8")
        if re.search(r'활성 (?:리딤 )?코드\s*\d+개|\d+ live redeem codes|\d+ 組有效兌換碼', raw):
            errors.append(f"{name}: 활성 코드 개수를 번역문에 고정하지 마세요")


def check_comments_removed(site: "builder.Site") -> None:
    """P1-1: giscus 댓글·GitHub 로그인 유도·GitHub Discussions 안내가 산출물과 공통 소스에서 제거됐는지 확인."""
    needles = ("giscus", "nx-comments", "GitHub Discussions", "GitHub 계정으로 바로", "GitHub에서 토론 열기")
    for path in sorted(DIST.rglob("*.html")):
        raw = read(path)
        rel = path.relative_to(DIST).as_posix()
        hit = next((n for n in needles if n in raw), "")
        if hit:
            errors.append(f"{rel}: 제거 대상 댓글/토론 안내가 남아 있음 → {hit!r} (P1-1)")
    for path in sorted((DIST / "assets").rglob("*.css")) + sorted((DIST / "assets").rglob("*.js")):
        text = read(path)
        hit = next((n for n in ("giscus", ".nx-comments") if n in text), "")
        if hit:
            errors.append(f"{path.relative_to(DIST).as_posix()}: 댓글 전용 스타일/스크립트가 남아 있음 → {hit!r} (P1-1)")
    build_py = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    for token in ("GISCUS", "COMMENTS_THEME_SCRIPT", "comments_section", "extra_comments", "{{COMMENTS}}"):
        if token in build_py:
            errors.append(f"scripts/build.py: 제거 대상 {token} 가 남아 있음 (P1-1)")
    base = (ROOT / "site" / "templates" / "base.html").read_text(encoding="utf-8")
    if "{{COMMENTS}}" in base or "giscus" in base.lower():
        errors.append("site/templates/base.html: 댓글 자리표시자가 남아 있음 (P1-1)")
    i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8")).get("strings") or {}
    leftover = [k for k in i18n if k.startswith("comments.")]
    if leftover:
        errors.append(f"data/i18n.json: 제거 대상 댓글 문구가 남아 있음 → {leftover} (P1-1)")
    css = (ROOT / "site" / "static" / "css" / "nexa-chrome.css").read_text(encoding="utf-8")
    if ".nx-comments" in css or "giscus" in css.lower():
        errors.append("site/static/css/nexa-chrome.css: 댓글 전용 스타일이 남아 있음 (P1-1)")



def check_tool_content(site: "builder.Site", tool: dict, rel: str, raw: str) -> None:
    """094-B: published 도구 본문이 원본 데이터와 같은 건수·예시로 초기 HTML에 있는지 검사."""
    content = tool.get("content") or {}
    renderer = content.get("renderer") or ""
    if not renderer:
        errors.append(f"{rel}: published 도구인데 content 가 없습니다 (094-B)")
        return
    if f'data-tool-content="{renderer}"' not in raw:
        errors.append(f"{rel}: data-tool-content={renderer} 본문 섹션 없음 (094-B)")
    if "/assets/js/tool-pages.js" not in raw or "/assets/css/tool-pages.css" not in raw:
        errors.append(f"{rel}: 도구 전용 JS/CSS(tool-pages) 링크 없음 (094-B)")
    if renderer not in builder.TOOL_CONTENT_RENDERERS:
        return  # 쿠폰 등 외부 렌더러는 등록 모듈이 본문을 책임집니다.
    if renderer in tool_content.DOC_FAQ_RENDERERS:
        check_doc_tool_content(site, tool, rel, raw)
        return
    source = content.get("source") or {}
    source_hub, block = source.get("hub") or tool["hub"], source.get("block") or ""
    src = ROOT / "site" / "extra" / source_hub / "index.html"
    label = f"{rel} 원본(site/extra/{source_hub} {block})"
    try:
        hub_html = src.read_text(encoding="utf-8")
        data = tool_content.extract_json_block(hub_html, block, label)
        if renderer == "tft-item-combiner":
            icons = tool_content.parse_tft_icons(hub_html, label)
            v = tool_content.validate_tft(data, icons, label)
            rows = len(re.findall(r'data-tc-item-row="', raw))
            cells = len(re.findall(r'data-tc-matrix-cell="', raw))
            if rows != len(v["items"]) or cells != len(v["components"]) ** 2:
                errors.append(f"{rel}: TFT 상세 {rows}행·매트릭스 {cells}칸 "
                              f"(기대 {len(v['items'])}행·{len(v['components']) ** 2}칸) (094-B)")
            for needle in ("구인수의 격노검", "곡궁 + 쓸데없이 큰 지팡이", "현재 메타 덱 사용 없음"):
                if needle not in raw:
                    errors.append(f"{rel}: TFT 대표 예시/표기 {needle!r} 없음 (094-B)")
            patch = (data.get("patch") or {})
            if tool["updated"] < str(patch.get("checked") or ""):
                errors.append(f"{rel}: updated({tool['updated']})가 패치 확인일({patch.get('checked')})보다 과거입니다 (094-B)")
            for num in re.findall(r"(\d+)종", tool["title"] + tool["description"]):
                if int(num) not in (len(v["components"]), len(v["items"])):
                    errors.append(f"{rel}: 선언 문구 숫자 {num}종이 원본(재료 {len(v['components'])}·완성템 {len(v['items'])})과 다릅니다 (094-B)")
            if patch.get("currentVersion") and patch["currentVersion"] not in (tool["title"] + tool["description"] + raw):
                errors.append(f"{rel}: 패치 {patch['currentVersion']} 표기 없음 (094-B)")
        elif renderer == "genshin-reactions":
            v = tool_content.validate_genshin(data, label)
            rows = len(re.findall(r'data-tc-reaction-row="', raw))
            res = len(re.findall(r'data-tc-resonance-row="', raw))
            lunar = len(re.findall(r'data-tc-lunar-row="', raw))
            if (rows, res, lunar) != (len(v["reactions"]), len(v["resonance"]), len(v["lunar"])):
                errors.append(f"{rel}: 원신 반응 {rows}·공명 {res}·달빛별빛 {lunar}행 "
                              f"(기대 {len(v['reactions'])}·{len(v['resonance'])}·{len(v['lunar'])}) (094-B)")
            for needle in ("물 부착 → 불 공격 = 증발 1.5배", "열정의 불", "배율 없음"):
                if needle not in raw:
                    errors.append(f"{rel}: 원신 대표 예시/표기 {needle!r} 없음 (094-B)")
            # 허브 정적 달빛·별빛 표가 JSON 원본과 어긋나지 않는지
            for item in v["lunar"]:
                if f"<strong>{item['name']}</strong>" not in hub_html:
                    errors.append(f"{label}: 허브 정적 표에 {item['name']} 없음 — genshin-data 와 불일치 (094-B)")
        elif renderer == "pokemon-type-chart":
            v = tool_content.validate_pokemon(data, label)
            rows = len(re.findall(r'data-tc-defense-row="', raw))
            cells = len(re.findall(r'data-tc-cell="', raw))
            if rows != len(v["names"]) or cells != len(v["names"]) ** 2:
                errors.append(f"{rel}: 포켓몬 방어표 {rows}행·매트릭스 {cells}칸 "
                              f"(기대 {len(v['names'])}행·{len(v['names']) ** 2}칸) (094-B)")
            chart = v["chart"]
            if not (chart["노말"]["격투"] == 2 and chart["노말"]["고스트"] == 0
                    and chart["페어리"]["드래곤"] == 0):
                errors.append(f"{label}: chart 방향(방어 기준) 대표값이 다릅니다 (094-B)")
            for needle in ("물·페어리 방어", "전기·풀·독", "드래곤·땅"):
                if needle not in raw:
                    errors.append(f"{rel}: 포켓몬 대표 예시 {needle!r} 없음 (094-B)")
    except (OSError, tool_content.ToolContentError) as exc:
        errors.append(str(exc))


_DOC_TOOL_SOURCES = {
    "genshin-resin-calculator": ("096a-next-seo-data.md", "096A"),
    "starrail-trailblaze-power-calculator": ("096a-next-seo-data.md", "096A"),
    "wuwa-waveplate-calculator": ("097a-next-seo-data.md", "097A"),
    "pokemon-speed-calculator": ("097a-next-seo-data.md", "097A"),
    "maplestory-boss-crystal-calculator": ("099a-next-seo-data.md", "099A"),
    "lol-aram-augment-tier": ("099a-next-seo-data.md", "099A"),
    "arc-raiders-weapon-loadout-tier": ("100a-next-seo-data.md", "100A"),
    "sts2-card-character-tier": ("100a-next-seo-data.md", "100A"),
    "genshin-pity-calculator": ("101a-next-seo-data.md", "101A"),
    "starrail-warp-calculator": ("101a-next-seo-data.md", "101A"),
    "maplestory-starforce-calculator": ("105b-starforce-convene-data.md", "102A"),
    "wuwa-convene-calculator": ("105b-starforce-convene-data.md", "102A"),
}


def check_doc_tool_content(site: "builder.Site", tool: dict, rel: str, raw: str) -> None:
    """097-B/098-B/099-C: 문서 원본 도구 본문이 원본·허브 계산기 상수와 같은지 검사.

    화면 FAQ·FAQPage JSON-LD·기준일이 원본과 같아야 하고, 도구 JS 는
    분석 이벤트를 보내지 않아야 합니다(GA4 동의 전 전송 0건 유지).
    """
    renderer = (tool.get("content") or {}).get("renderer") or tool["id"]
    doc_name, prefix = _DOC_TOOL_SOURCES[renderer]
    label = f"{rel} 원본(docs/{doc_name} {tool['id']})"
    hub_html = read(ROOT / "site" / "extra" / tool["hub"] / "index.html")
    try:
        doc = (ROOT / "docs" / doc_name).read_text(encoding="utf-8")
        data, faq = tool_content.extract_doc_blocks(
            doc, tool["id"], label, prefix=prefix, doc_name=f"docs/{doc_name}")
        # 208-A: 화면 FAQ·FAQPage JSON-LD 는 site_name 으로 brandify 되므로 기대값도 같은 규칙으로 맞춥니다.
        faq = tool_content.brandify(faq, getattr(site, "site_name", "NEXA"))
        if renderer in tool_content.STAMINA_RENDERERS:
            v = tool_content.validate_stamina(data, faq, tool_id=tool["id"], label=label)
        elif renderer == tool_content.WAVEPLATE_RENDERER:
            v = tool_content.validate_waveplate(data, faq, label=label)
        elif renderer == tool_content.MAPLE_BOSS_RENDERER:
            block = (tool.get("content") or {}).get("source", {}).get("block") or "maple-data"
            mdata = tool_content.extract_json_block(hub_html, block, label)
            v = tool_content.validate_maple_boss(mdata, data, faq, label=label)
        elif renderer == tool_content.LOL_AUG_RENDERER:
            block = (tool.get("content") or {}).get("source", {}).get("block") or "lol-data"
            ldata = tool_content.extract_json_block(hub_html, block, label)
            v = tool_content.validate_lol_aug(ldata, data, faq, label=label)
        elif renderer == tool_content.ARC_RENDERER:
            block = (tool.get("content") or {}).get("source", {}).get("block") or "arc-data"
            adata = tool_content.extract_json_block(hub_html, block, label)
            v = tool_content.validate_arc(adata, data, faq, label=label)
        elif renderer == tool_content.STS2_RENDERER:
            block = (tool.get("content") or {}).get("source", {}).get("block") or "st-data"
            sdata = tool_content.extract_json_block(hub_html, block, label)
            v = tool_content.validate_sts2(sdata, data, faq, label=label)
        elif renderer in tool_content.PITY_RENDERERS:
            v = tool_content.validate_pity(data, faq, tool_id=tool["id"], label=label)
        elif renderer == tool_content.STARFORCE_RENDERER:
            v = tool_content.validate_starforce(data, faq, label=label)
        elif renderer == tool_content.CONVENE_RENDERER:
            v = tool_content.validate_convene(data, faq, label=label)
        else:
            block = (tool.get("content") or {}).get("source", {}).get("block") or "pkm-data"
            pkm = tool_content.extract_json_block(hub_html, block, label)
            v = tool_content.validate_speed(pkm, data, faq, label=label)
    except (OSError, tool_content.ToolContentError) as exc:
        errors.append(str(exc))
        return
    if tool["updated"] < v["checked"]:
        errors.append(f"{rel}: updated({tool['updated']})가 데이터 기준일({v['checked']})보다 과거입니다 (097-B/098-B)")
    if v["checked"] not in raw:
        errors.append(f"{rel}: 데이터 기준일 {v['checked']} 표기 없음 (097-B/098-B)")
    for meta_html in re.findall(r'<p class="tc-meta">(.*?)</p>', raw, re.S):
        if re.search(r"\{\s*'[^']+'\s*:", meta_html) or "{'" in meta_html:
            errors.append(f"{rel}: .tc-meta 에 Python dict 원문이 노출됨 (101-B)")
    if renderer == tool_content.SPEED_RENDERER:
        counts = (("data-tc-speed-row", len(v["mons"])),
                  ("data-tc-ref-row", len(v["reference"])))
    elif renderer == tool_content.MAPLE_BOSS_RENDERER:
        counts = (("data-tc-boss-row", len(v["bosses"])),
                  ("data-tc-example-row", len(v["examples"])))
    elif renderer == tool_content.LOL_AUG_RENDERER:
        counts = (("data-tc-aug-row", len(v["augments"])),
                  ("data-tc-example-row", len(v["examples"])))
    elif renderer == tool_content.ARC_RENDERER:
        counts = (("data-tc-weapon-row", len(v["weapons"])),
                  ("data-tc-example-row", len(v["compare_examples"])),
                  ("data-tc-plan-row", len(v["planner_examples"])))
    elif renderer == tool_content.STARFORCE_RENDERER:
        counts = (("data-tc-example-row", len(v["examples"])),
                  ("data-tc-sf-rate-row", len(v["table_rows"])))
    elif renderer == tool_content.CONVENE_RENDERER:
        counts = (("data-tc-example-row", len(v["examples"])),)
    elif renderer == tool_content.STS2_RENDERER:
        counts = (("data-tc-char-row", len(v["all_chars"])),
                  ("data-tc-card-row", len(v["cards"])),
                  ("data-tc-arche-row", v["arche_count"]))
    elif renderer in tool_content.PITY_RENDERERS:
        counts = (("data-tc-example-rows", 1),)
    else:
        counts = (("data-tc-example-row", len(v["examples"])),
                  ("data-tc-band-row", 6))
        if renderer == tool_content.WAVEPLATE_RENDERER:
            counts += (("data-tc-crystal-row", 5),)
    for attr, want in counts:
        got = len(re.findall(attr + r'="', raw))
        if got != want:
            errors.append(f"{rel}: {attr} {got}건 (기대 {want}건) (097-B/098-B)")
    if raw.count("<details data-tc-faq>") != len(faq):
        errors.append(f"{rel}: 화면 FAQ {raw.count('<details data-tc-faq>')}건 (기대 {len(faq)}건) (097-B/098-B)")
    if "<details>" not in raw:
        errors.append(f"{rel}: 모바일 스크롤 압축용 details 없음 (097-B/098-B)")
    faq_nodes = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
        try:
            parsed = json.loads(block)
        except json.JSONDecodeError:
            continue
        for node in (parsed.get("@graph") if isinstance(parsed, dict) else []) or []:
            if isinstance(node, dict) and node.get("@type") == "FAQPage":
                faq_nodes.append(node)
    if len(faq_nodes) != 1:
        errors.append(f"{rel}: FAQPage JSON-LD {len(faq_nodes)}개 (기대 1개) (097-B/098-B)")
    else:
        pairs = [(e.get("name"), (e.get("acceptedAnswer") or {}).get("text"))
                 for e in faq_nodes[0].get("mainEntity") or []]
        if pairs != [(item["q"], item["a"]) for item in faq]:
            errors.append(f"{rel}: FAQPage JSON-LD 가 원본 FAQ 와 다릅니다 (097-B/098-B)")
    for item in faq:
        if html_lib.escape(item["q"]) not in raw or html_lib.escape(item["a"]) not in raw:
            errors.append(f"{rel}: 화면 FAQ 문장 누락 — {item['q']!r} (097-B/098-B)")
    js = read(ROOT / "site" / "static" / "js" / "tool-pages.js")
    if "gtag" in js or "dataLayer" in js:
        errors.append(f"{rel}: 도구 JS 가 분석 이벤트를 보냅니다 — 동의 전 전송 금지 (098-B)")
    if tool["id"] == "genshin-resin-calculator":
        needles = [f'need * {v["minutes_per"]}', f'value="{v["cap"]}"',
                   'LS.set("gi_resin"', 'LS.set("gi_cap"']
        needles += [f'need / {v["costs"][k]["value"]}' for k in
                    ("domain", "field_boss", "weekly_boss_first3")]
        raw_needles = []
    elif tool["id"] == "starrail-trailblaze-power-calculator":
        needles = [f'var CAP = {v["cap"]}, MIN_PER = {v["minutes_per"]}',
                   'LS.set("sr_plate"']
        needles += [f'need / {v["costs"][k]["value"]}' for k in
                    ("cavern_relic", "echo_of_war_weekly")]
        raw_needles = []
    elif tool["id"] == "wuwa-waveplate-calculator":
        needles = ["calcPlate", f'var need = {v["cap"]} - v;',
                   f'var mins = need * {v["minutes_per"]};',
                   f'Math.floor(need / {v["costs"]["forgery"]["value"]})',
                   f'Math.floor(need / {v["costs"]["boss"]["value"]})',
                   'LS.set("wu_plate"', 'LS.get("wu_plate"',
                   f'{v["crystal_per"]}분에 1개씩 최대 {v["crystal_cap"]}']
        raw_needles = ["보유 180", "6시간 0분", "24시간 0분", "wu_plate",
                       "공식 문서 미확인", "공식 문서 확인"]
    elif tool["id"] == "maplestory-boss-crystal-calculator":
        needles = ['id="maple-data"', "bossDivisor", "computeBoss", "nexa:maple:boss"]
        raw_needles = ["1억 629만 메소", "자쿰 카오스", "공식", "참고", "nexa:maple:boss"]
    elif tool["id"] == "lol-aram-augment-tier":
        needles = ['id="lol-data"', "augments", "augScores", "gradeOf"]
        raw_needles = ["보석 건틀릿 96점 · 양손잡이 96점 공동 1위", "실경기 승률이 아닙니다", "공식", "참고"]
    elif tool["id"] == "arc-raiders-weapon-loadout-tier":
        needles = ['id="arc-data"', "dpsOf", "magDmgOf", "cmpWinner", "AUGS", "SHIELDS"]
        raw_needles = ["Torrente 이론 DPS 106.7", "Bobcat 100.0", "Anvil",
                       "탄약 120발 무게 6.0", "공식", "참고"]
    elif tool["id"] in tool_content.PITY_RENDERERS:
        needles = []
        raw_needles = ["천장 계산기", "픽업 최악", "소프트 천장"]
    elif tool["id"] == "maplestory-starforce-calculator":
        needles = ["calcSF", "nexa:maple:sf", "baseCost", "attemptCost"]
        raw_needles = ["44억 7,841만", "2.52회", "13.4%", "공식 문서 확인",
                       "공식 문서 미확인", "nexa:maple:sf"]
    elif tool["id"] == "wuwa-convene-calculator":
        needles = ['id="tab-guide"']
        raw_needles = ["최대 160뽑", "25,600", "80회 천장", "공식 문서 확인",
                       "공식 문서 미확인", "nexa:wuwa:convene:v1"]
    elif tool["id"] == "sts2-card-character-tier":
        needles = ['id="st-data"', "selectChar", "renderCards", "renderBuilder"]
        raw_needles = ["아이언클래드", "Demon Form", "더 풀", "베타",
                       "v0.111.1", "v0.115.0", "공식", "참고"]
    else:
        needles = ['id="pkm-data"', "s[5]", "speedRank"]
        garchomp = v["by_ko"].get("한카리아스") or {}
        base = garchomp.get("base")
        raw_needles = ["한카리아스", str(v["meta"].get("season", "")),
                       str(v["meta"].get("regulation", "")), "공식 문서 미확인"]
        if base:
            raw_needles += [str(tool_content.pokemon_speed(base, 0, 1.0, v["offset"], v["sp_max"])),
                            str(tool_content.pokemon_speed(base, v["sp_max"], 1.0, v["offset"], v["sp_max"])),
                            str(tool_content.pokemon_speed(base, v["sp_max"], 1.1, v["offset"], v["sp_max"]))]
    for needle in needles:
        if needle not in hub_html:
            errors.append(f"{label}: 허브 계산기 상수 {needle!r} 없음 — 원본과 불일치 (097-B/098-B)")
    for needle in raw_needles:
        if needle and needle not in raw:
            errors.append(f"{rel}: 대표 예시/표기 {needle!r} 없음 (098-B)")


def check_stamina_content(site: "builder.Site", tool: dict, rel: str, raw: str) -> None:
    check_doc_tool_content(site, tool, rel, raw)


def check_tool_pages(site: "builder.Site") -> None:
    """P1-2/P1-4: 독립 도구 URL 선언형 빌더 + 고유 메타·canonical·OG·sitemap·JSON-LD 검증.

    · data/tool-pages.json 스키마와 published 항목의 산출물(메타·구조화 데이터·sitemap·색인·내부링크).
    · 더미 선언을 메모리에서 빌더에 통과시켜(디스크 쓰기 없음) 구조가 실제로 동작하는지도 매 CI 마다 확인.
    """
    manifest = (ROOT / "data" / "tool-pages.json")
    if not manifest.exists():
        errors.append("data/tool-pages.json 이 없습니다 (P1-2)")
        return
    try:
        payload = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"data/tool-pages.json 파싱 오류: {exc}")
        return
    if payload.get("schema_version") != 1 or not isinstance(payload.get("tools"), list):
        errors.append("data/tool-pages.json: schema_version=1 · tools[] 형식이 아닙니다 (P1-2)")

    sitemap = DIST / "sitemap.xml"
    loc_list = re.findall(r"<loc>([^<]+)</loc>", read(sitemap)) if sitemap.exists() else []
    locs = set(loc_list)
    hub_page = read(DIST / site.html_rel(site.url("ko", None, "hub")))
    m = re.search(r'<meta name="search-index" content="([^"]+)">', hub_page)
    index_urls: set[str] = set()
    index_url_list: list[str] = []
    if m:
        ipath = DIST / strip_base(m.group(1)).lstrip("/")
        if ipath.exists():
            try:
                _entries = json.loads(read(ipath)).get("entries") or []
                index_urls = {e.get("url", "") for e in _entries}
                index_url_list = [e.get("url", "") for e in _entries]
            except json.JSONDecodeError:
                pass

    for tool in site.tool_pages_published():
        rel = site.html_rel(tool["url"])
        path = DIST / rel
        if not path.exists():
            errors.append(f"독립 도구 페이지 누락: {tool['url']} → dist/{rel} (P1-2)")
            continue
        raw = read(path)
        canonical = f"{ORIGIN}{tool['url']}"
        title = site.tool_page_title(tool)
        checks = {
            "title": f"<title>{html_lib.escape(title, quote=False)}</title>",
            "canonical": f'<link rel="canonical" href="{canonical}">',
            "og:url": f'<meta property="og:url" content="{canonical}">',
            "description": '<meta name="description" content="',
            # 143-B: og:title 은 소셜 카드용 60자 상한 절단본과 대조합니다.
            "og:title": '<meta property="og:title" content="'
                        + html_lib.escape(title if len(title) <= 60 else title[:59].rstrip() + "…") + '">',
            "og:image": '<meta property="og:image" content="' + ORIGIN + "/",
            "og:image:alt": '<meta property="og:image:alt" content="',
            "twitter:image": '<meta name="twitter:image" content="' + ORIGIN + "/",
            "robots index": 'name="robots" content="index,follow',
        }
        for label, needle in checks.items():
            if needle not in raw:
                errors.append(f"{rel}: {label} 없음/불일치 (P1-4)")
        if len(re.findall(r"<h1[ >]", raw)) != 1:
            errors.append(f"{rel}: h1 개수 {len(re.findall(r'<h1[ >]', raw))} (P1-4)")
        if f'<link rel="alternate" hreflang="{tool["lang"]}" href="{canonical}">' not in raw:
            errors.append(f"{rel}: hreflang {tool['lang']} 없음 (P1-4)")
        if f'<link rel="alternate" hreflang="x-default" href="{canonical}">' not in raw:
            errors.append(f"{rel}: hreflang x-default 없음 (P1-4)")
        if tool["anchor"] and f'href="{site.extra_app_href(tool["hub"])}{tool["anchor"]}"' not in raw:
            errors.append(f"{rel}: 허브 도구 해시 링크 {tool['anchor']} 없음 (P1-3)")
        app_node = None
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
            try:
                data = json.loads(block)
            except json.JSONDecodeError:
                continue
            for node in (data.get("@graph") if isinstance(data, dict) else []) or []:
                if isinstance(node, dict) and node.get("@type") == "WebApplication":
                    app_node = node
        if not app_node:
            errors.append(f"{rel}: WebApplication JSON-LD 없음 (P1-4)")
        elif app_node.get("dateModified") != tool["updated"] or app_node.get("url") != canonical:
            errors.append(f"{rel}: WebApplication dateModified/url 불일치 (P1-4)")
        if canonical not in locs:
            errors.append(f"{rel}: sitemap.xml 에 독립 도구 URL 없음 (P1-4)")
        elif loc_list.count(canonical) != 1:
            errors.append(f"{rel}: sitemap.xml 에 독립 도구 URL {loc_list.count(canonical)}회 (기대 1회) (097-B)")
        if tool["url"] not in index_urls:
            errors.append(f"{rel}: 검색 색인에 독립 도구 URL 없음 (P1-2)")
        elif index_url_list.count(tool["url"]) != 1:
            errors.append(f"{rel}: 검색 색인에 독립 도구 URL {index_url_list.count(tool['url'])}회 (기대 1회) (097-B)")
        hub_rel = site.html_rel(site.extra_app_href(tool["hub"]))
        if f'href="{tool["url"]}"' not in read(DIST / hub_rel):
            errors.append(f"{rel}: 허브({hub_rel})에서 독립 도구 URL 로 가는 내부 링크 없음 (P1-4)")
        check_tool_content(site, tool, rel, raw)

    # 더미(구조) 테스트 — 094-B 이후 published 는 content 필수라 포켓몬 렌더러를 붙인 더미로 검증합니다.
    hub_slug, anchor = "pokemon", "#tab-type"
    if anchor:
        dummy_raw = {
            "id": "p1-structure-check-dummy", "hub": hub_slug, "slug": "p1-structure-check-dummy",
            "anchor": anchor, "status": "published", "lang": "ko",
            "content": {"renderer": "pokemon-type-chart",
                        "source": {"hub": "pokemon", "block": "pkm-data"}},
            "title": {"ko": "P1 구조 검사 더미 도구", "en": "P1 structure check dummy tool"},
            "description": {"ko": "독립 도구 URL 빌더 구조 검사용 더미입니다.", "en": "Dummy for standalone tool URL builder check."},
            "keywords": ["dummy"], "updated": str(site.build_date)[:10], "cat": "tool",
        }
        resolved = site.resolve_tool_pages({"schema_version": 1, "tools": [dummy_raw]}, source="check_build-dummy")
        tool = resolved[0]
        html_out = site.render_tool_page(tool)
        canon = f"{ORIGIN}{tool['url']}"
        if (f'<link rel="canonical" href="{canon}">' not in html_out
                or '<meta property="og:url" content="' + canon + '">' not in html_out
                or '<meta property="og:title" content="' not in html_out
                or '"@type":"WebApplication"' not in html_out
                or f'"dateModified":"{tool["updated"]}"' not in html_out
                or '<meta name="description" content="' not in html_out
                or 'data-tool-content="pokemon-type-chart"' not in html_out):
            errors.append("독립 도구 빌더 더미 테스트 실패 — 고유 메타/canonical/OG/JSON-LD/본문 생성 확인 (P1-2/P1-4/094-B)")
        xml = site.tool_sitemap_entry(tool)
        if (f"<loc>{canon}</loc>" not in xml or f"<lastmod>{tool['updated']}</lastmod>" not in xml
                or f'hreflang="{tool["lang"]}"' not in xml or 'hreflang="x-default"' not in xml):
            errors.append("독립 도구 sitemap 항목 더미 테스트 실패 (P1-4)")
        draft = dict(dummy_raw, status="draft")
        draft_resolved = site.resolve_tool_pages({"schema_version": 1, "tools": [draft]}, source="check_build-draft")
        if draft_resolved[0]["status"] != "draft" or draft_resolved[0]["id"] in {
                t["id"] for t in site.tool_pages_published()}:
            errors.append("draft 독립 도구가 published 로 새는 문제 (P1-2)")


def check_hash_and_favorites_compat(site: "builder.Site") -> None:
    """P1-3: 기존 #해시 도선과 localStorage 즐겨찾기 키 호환이 유지되는지 확인."""
    for slug, meta in site.apps_meta.items():
        source = ROOT / "site" / "extra" / slug / "index.html"
        built = DIST / slug / "index.html"
        if not source.exists() or not built.exists():
            continue
        src_ids = set(re.findall(r'id="(tab-[A-Za-z0-9_-]+)"', source.read_text(encoding="utf-8")))
        dist_ids = set(re.findall(r'id="(tab-[A-Za-z0-9_-]+)"', read(built)))
        missing = sorted(src_ids - dist_ids)
        if missing:
            errors.append(f"dist/{slug}/index.html: 기존 #탭 해시 대상 누락 → {missing[:5]} (P1-3)")
        for tool in meta.get("tools") or []:
            href = str(tool.get("href") or "")
            if href.startswith("#") and href[1:] not in dist_ids:
                errors.append(f"data/apps.json {slug} 도구 링크 {href} 의 앵커 대상이 dist/{slug}/index.html 에 없음 (P1-3)")

    fav_key = "nexa:favs:v1"
    for name in ("hub.js", "genre.js", "onboarding.js", "search.js", "today.js",
                 "nexa-oneflow.js", "nexa-sync.js"):
        js = read(DIST / "assets" / "js" / name)
        if fav_key not in js:
            errors.append(f"dist/assets/js/{name}: 즐겨찾기 저장 키 {fav_key} 호환이 깨짐 (P1-3)")
    for slug in ("codes", "calendar", "feed", "my"):
        if f'href' in read(DIST / slug / "index.html") and fav_key not in read(DIST / slug / "index.html"):
            errors.append(f"dist/{slug}/index.html: 즐겨찾기 저장 키 {fav_key} 를 읽지 않음 (P1-3)")
    hub_js = read(DIST / "assets" / "js" / "hub.js")
    if "function favorites()" not in hub_js or "item.slug" not in hub_js:
        errors.append("dist/assets/js/hub.js: 즐겨찾기 항목 모양({slug}) 호환이 깨짐 (P1-3)")


def main() -> int:
    if not DIST.exists():
        print("dist/가 없습니다. 먼저 python3 scripts/build.py 를 실행하세요.", file=sys.stderr)
        return 1

    site = builder.Site(ORIGIN)
    pages = expected_pages(site)

    for page in pages:
        path = DIST / site.html_rel(page["url"])
        if path.exists():
            check_html_shell(path, require_meta=True)
    for extra in (DIST / "index.html", DIST / "404.html"):
        if not extra.exists():
            errors.append(f"{extra.name} 없음")
        elif extra.name == "index.html":
            # 220-A: 루트 `/` 는 색인 가능한 첫 페이지 — noindex 대신 전체 메타 계약을 검사합니다.
            check_html_shell(extra, require_meta=True)
        else:
            check_html_shell(extra, require_meta=False)
    for game in site.games:
        if game.slug in builder.EXTRA_APPS:
            # 147-A: 이중 허브(예: ANANTA)의 /{slug}/ 는 짧은 주소가 아니라 독립 허브 본편이다 —
            # 계약은 check_extra_apps 가 본다.
            continue
        shortcut = DIST / game.slug / "index.html"
        if not shortcut.exists():
            errors.append(f"/{game.slug}/ 바로가기 페이지 없음")
        else:
            check_html_shell(shortcut, require_meta=False)

    check_expected(site, pages)
    check_extra_apps(site)
    check_adsense_host_guard()
    check_comments_removed(site)
    check_tool_pages(site)
    check_hash_and_favorites_compat(site)
    check_prerender(site)
    check_hub_snapshots()
    check_hub(site)
    check_genres(site)
    check_game_pages(site)
    check_sitemap(site, pages)
    check_coupon_pages(site)
    check_faq_visible()
    check_freshness(site)
    check_seo_uniqueness(site)
    check_seo_071f()
    check_feed()
    check_manifest()
    check_seo_073f(site)
    check_robots_headers()
    check_verification_files()
    check_search_index(site)
    check_track3(site)
    check_today_stats(site)
    check_brand_and_locale(site)
    check_data(site)
    check_game_data(site)
    check_generated_data()
    check_overlay_bundles()
    check_build_i18n_keys()

    print(f"[check] 콘텐츠 페이지 {len(pages)}개 · HTML {len(list(DIST.rglob('*.html')))}개 · "
          f"오류 {len(errors)} · 경고 {len(warnings)}")
    for warning in warnings:
        print(f"  경고: {warning}")
    for error in errors:
        print(f"  오류: {error}", file=sys.stderr)
    return 0 if not errors and not warnings else 1


def check_generated_data() -> None:
    """140-A: 홈 알림 배너 생성 데이터가 dist/data/generated/ 로 노출되고 소비 가능한 모양인지 점검."""
    path = DIST / "data" / "generated" / "home-alerts-banner.json"
    if not path.exists():
        errors.append("홈 알림 배너 산출물 없음: dist/data/generated/home-alerts-banner.json (140-A)")
        return
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"dist/data/generated/home-alerts-banner.json 파싱 오류: {exc} (140-A)")
        return
    if not isinstance(payload, dict) or payload.get("kind") != "nexa-home-alerts-banner":
        errors.append("dist/data/generated/home-alerts-banner.json kind 가 nexa-home-alerts-banner 가 아님 (140-A)")
    elif not isinstance(payload.get("banners"), list):
        errors.append("dist/data/generated/home-alerts-banner.json banners 배열 없음 (140-A)")


def check_overlay_bundles() -> None:
    """253-A: 154-A 매타 파이프라인 후 오버레이 번들 재생성 누락을 빌드 게이트에서 잡는다.

    247-A·251-A 처럼 `data/tft/meta.json`·`data/generated/meta-deltas.json` 등 입력을 갱신하고
    `scripts/build_overlay_bundle.py` 재실행을 잊으면 `tests/154a` 의 커밋 번들 대조가 깨진다(252-A 2 failed).
    `build_overlay_bundle.py --check` 는 읽기·비교만 하는 읽기 전용 검사(파일 쓰기 없음, 외부 의존 없음)라
    CI 워크플로 수정 없이 check_build.py 실행에 편입한다. 불일치 시 오류를 errors 에 기록한다.
    """
    script = ROOT / "scripts" / "build_overlay_bundle.py"
    if not script.is_file():
        errors.append("scripts/build_overlay_bundle.py 없음 — 오버레이 번들 검사 불가 (253-A)")
        return
    try:
        proc = subprocess.run(
            [sys.executable, str(script), "--check"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        errors.append(f"오버레이 번들 --check 실행 실패: {exc} (253-A)")
        return
    if proc.returncode != 0:
        detail = [line.strip() for line in (proc.stderr or "").splitlines() if line.strip()]
        if not detail:
            detail = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
        msg = " / ".join(detail[:4]) if detail else f"exit {proc.returncode}"
        errors.append(
            "오버레이 번들이 최신이 아님 — `python3 scripts/build_overlay_bundle.py` 로 재생성하세요: "
            f"{msg} (253-A)"
        )


def check_build_i18n_keys() -> None:
    """119-C: scripts/build.py 가 참조하는 리터럴 공용 i18n 키가 data/i18n.json(3언어)에 모두 있는지 검사."""
    i18n_path = ROOT / "data" / "i18n.json"
    build_path = ROOT / "scripts" / "build.py"
    try:
        strings = json.loads(i18n_path.read_text(encoding="utf-8")).get("strings") or {}
        src = build_path.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"i18n 키 정합성 검사 실패: {exc}")
        return
    keys: set[str] = set()
    for pat in (
        r'\.P\.get\(\s*["\']([a-z0-9_.-]+)["\']',
        r'\(\s*["\'](search\.empty_cta\.[a-z0-9_.-]+)["\']',
    ):
        for k in re.findall(pat, src):
            if not k.endswith("."):
                keys.add(k)
    missing = sorted(k for k in keys if k not in strings)
    if missing:
        errors.append(f"scripts/build.py 참조 i18n 키 누락({len(missing)}건): {', '.join(missing[:10])} (119-C)")
    for k in sorted(keys & set(strings)):
        entry = strings[k] if isinstance(strings[k], dict) else {}
        for lang in ("ko", "en", "zh-Hant"):
            if not str(entry.get(lang, "")).strip():
                errors.append(f"data/i18n.json 키 {k!r} 언어 {lang} 값 비어 있음 (119-C)")


if __name__ == "__main__":
    raise SystemExit(main())


