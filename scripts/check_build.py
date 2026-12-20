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

import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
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
            "jsonld": r'<script type="application/ld\+json">',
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

        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
            try:
                json.loads(block)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: JSON-LD 파싱 오류 {exc}")
    else:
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
        # 같은 도메인의 다른 허브로 가는 링크가 실제로 있는지
        if f'href="{app["url"]}"' not in raw:
            errors.append(f"{rel}: 자기 자신으로 가는 허브 링크 없음")
        if f'href="{BASE}/"' not in raw:
            errors.append(f"{rel}: 허브 홈({BASE}/) 링크 없음")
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
    verification = CONFIG.get("verification") or {}
    if (verification.get("google_html_file") or "").strip():
        expected.add(f"{(verification.get('google_html_file') or '').strip()}.html")
    for extra in sorted(produced - expected):
        warnings.append(f"예상에 없는 HTML: dist/{extra}")


def check_hub(site: "builder.Site") -> None:
    # 허브 게임 그리드는 registry 게임 + site/extra/ 독립 허브를 함께 세운다.
    expected_cards = len(site.games) + len(site.extra_app_urls())
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        cards = raw.count('class="card game-card"')
        if cards != expected_cards:
            errors.append(f"{rel}: 게임 카드 {cards}개 (기대 {expected_cards})")
        if "data-search-box" not in raw or "data-search-input" not in raw:
            errors.append(f"{rel}: 통합 검색 입력이 없음")
        for game in site.games:
            if site.url(lang, game, "home") not in raw:
                errors.append(f"{rel}: {game.slug} 카드 링크 없음")
        for app in site.extra_app_urls():
            if f'href="{app["url"]}"' not in raw:
                errors.append(f"{rel}: {app['slug']} 허브 카드 링크 없음")
        for anchor in ("id=\"games\"", "id=\"tools\"", "id=\"platform\"", "id=\"roadmap\""):
            if anchor not in raw:
                errors.append(f"{rel}: 허브 섹션 {anchor} 없음")
        if "data-nx-mega" not in raw or "data-genre-filter" not in raw:
            errors.append(f"{rel}: 상단 장르 드롭다운/홈 장르 필터가 없음")
        genre_cards = raw.count("data-genre-card")
        if genre_cards != expected_cards + len(site.soon_items()):
            errors.append(f"{rel}: 장르 카드 {genre_cards}개 (기대 {expected_cards + len(site.soon_items())})")


def check_genres(site: "builder.Site") -> None:
    """장르 묶음 — 홈 필터와 상단 드롭다운이 같은 목록을 쓰고, 없는 허브로 링크하지 않는지."""
    soon = site.soon_items()
    if not site.genre_groups:
        errors.append("data/genres.json: 장르 묶음이 없음")
        return
    # 순차 오픈(soon) 게임은 0개일 수 있습니다 — 전 타이틀이 허브로 열리면 그렇게 됩니다.
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        for group in site.genre_groups:
            genre_id = group["id"]
            if f'data-genre-filter="{genre_id}"' not in raw:
                errors.append(f"{rel}: 장르 필터 탭 {genre_id} 없음")
            if f'data-genre-group="{genre_id}"' not in raw:
                errors.append(f"{rel}: 장르 묶음 {genre_id} 없음")
            if site.genre_label(genre_id, lang) not in raw:
                errors.append(f"{rel}: 장르 이름 {genre_id} 가 본문에 없음")
        count = raw.count("game-card--soon")
        if count != len(soon):
            errors.append(f"{rel}: 순차 오픈 카드 {count}개 (기대 {len(soon)})")
        if re.search(r'<a[^>]*game-card--soon', raw):
            errors.append(f"{rel}: 순차 오픈 카드가 링크(<a>)로 나감 — 404 가 생깁니다")
        for item in soon:
            if site.P.get(item["meta"]["name_key"], lang) not in raw:
                errors.append(f"{rel}: 순차 오픈 {item['slug']} 이름이 없음")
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
    if len(urls) != len(pages) + len(extra_apps):
        errors.append(f"sitemap.xml: url {len(urls)}개 (기대 {len(pages) + len(extra_apps)}개)")
    expected = {ORIGIN + p["url"] for p in pages}
    extra_expected = {ORIGIN + a["url"] for a in extra_apps}
    for url in urls:
        loc = (url.findtext("s:loc", "", ns) or "").strip()
        if loc in extra_expected:
            rel = strip_base(loc[len(ORIGIN):]).strip("/")
            if not (DIST / rel / "index.html").exists():
                errors.append(f"sitemap.xml: 파일 없음 → {loc}")
            alternates = url.findall("x:link", ns)
            langs = {a.get("hreflang") for a in alternates}
            if not langs or not langs <= set(LANGS) | {"x-default"} or "x-default" not in langs:
                errors.append(f"sitemap.xml: {loc} 의 hreflang 링크 {sorted(langs)}")
            if not url.findtext("s:lastmod", "", ns):
                errors.append(f"sitemap.xml: {loc} lastmod 없음")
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
        if not url.findtext("s:lastmod", "", ns):
            errors.append(f"sitemap.xml: {loc} lastmod 없음")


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
    for item in items:
        link = (item.findtext("link") or "").strip()
        if not link.startswith(("http://", "https://")):
            errors.append(f"feed.xml: item link 가 절대 주소가 아님 → {link!r}")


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

    # --- 게임 상태 / 데이터 상태가 카드·출시 일정에 같이 ---
    game_state_label = site.P.get("state.label.game", "ko")
    data_state_label = site.P.get("state.label.data", "ko")
    if game_state_label not in hub or data_state_label not in hub:
        errors.append(f"{hub_rel}: 게임 상태·데이터 상태 라벨이 없음")
    expected_cards = len(site.games) + len(site.extra_app_urls())
    rows = re.findall(r'<li class="release-row">(.*?)</li>', hub, re.S)
    # 카드 1장당 상태 칩 2개 + 출시 일정 줄(플랫폼 도구 제외) 당 2개
    expected_chips = (expected_cards + len(rows)) * 2
    if hub.count('class="state-chip"') < expected_chips:
        errors.append(f"{hub_rel}: 상태 칩이 부족함 (카드 {expected_cards}개 + 출시 일정 {len(rows)}줄 = {expected_chips}개)")
    # 플랫폼 도구는 '게임 상태 · 정식 출시' 대신 '도구 · 상시 운영' 으로, 출시 일정 표에서는 제외
    tool_label = site.P.get("state.label.tool", "ko")
    tool_text = site.P.get("state.tool.live", "ko")
    if tool_label not in hub or tool_text not in hub:
        errors.append(f"{hub_rel}: 플랫폼 도구 상태 표기('{tool_label} · {tool_text}')가 없음")
    for slug in builder.PLATFORM_TOOLS:
        if slug not in builder.EXTRA_APPS:
            continue
        href = f'href="{site.extra_app_href(slug)}"'
        for index, row in enumerate(rows):
            if href in row:
                errors.append(f"{hub_rel}: 출시 일정 {index + 1}번째 줄에 플랫폼 도구 {slug} 가 들어감")
    for index, row in enumerate(rows):
        if 'class="state-chip"' not in row:
            errors.append(f"{hub_rel}: 출시 일정 {index + 1}번째 줄에 상태 칩이 없음")

    # --- 대표 이미지 (P1 #07) — data/apps.json 에 메타가 있는 타이틀과 registry 게임 ---
    covered = [game.slug for game in site.games] + [slug for slug in builder.EXTRA_APPS if slug in site.apps_meta]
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

    # --- 즐겨찾기·최근 방문·퀵 패널 접기 (P1 #06 #08 #09) ---
    for marker in ("data-hub-personal", "data-fav-list", "data-recent-list", "data-fav-toggle", "data-quick-expand"):
        if marker not in hub:
            errors.append(f"{hub_rel}: {marker} 없음")
    favs = hub.count("data-fav-toggle=\"")
    if favs < expected_cards:
        errors.append(f"{hub_rel}: 즐겨찾기 버튼 {favs}개 (카드 {expected_cards}개)")
    extras_hidden = hub.count('class="is-extra" hidden')
    expected_hidden = max(0, len(builder.HUB_QUICK_LINKS) - builder.HUB_QUICK_VISIBLE)
    if extras_hidden != expected_hidden:
        errors.append(f"{hub_rel}: 접힌 바로가기 {extras_hidden}개 (기대 {expected_hidden}개)")

    # --- 메인 카피 (P1 #07) ---
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        if site.P.get("hub.title_accent", lang) not in raw:
            errors.append(f"{rel}: 메인 카피가 없음")


def check_brand_and_locale(site: "builder.Site") -> None:
    """브랜드 자산 통일(P3 #18)과 en·zh-hant 페이지의 한국어 잔재 0건(P2 #15)."""
    og_url = site.og_image_url()
    mark_url = site.asset_url(builder.BRAND_MARK_PATH)
    letter_mark = '<span class="nx-brand-mark" aria-hidden="true">N</span>'
    for path in DIST.rglob("*.html"):
        rel = path.relative_to(DIST).as_posix()
        raw = read(path)
        if 'property="og:image"' in raw and og_url not in raw:
            errors.append(f"{rel}: og:image 가 공용 이미지({og_url})가 아님")
        if 'class="nx-brand"' in raw:
            if mark_url not in raw:
                errors.append(f"{rel}: 상단 로고가 NEXA 심볼({mark_url})이 아님")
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
        ("calendar", "var EVENTS = [", "[", builder.SITE / "static" / "js" / "nexa-shared-data.js"),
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
            errors.append(f"{rel}: data-today-data 스크립트 블록 없음")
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


# --------------------------------------------------------------------------- 048-E 쿠폰 SSOT 정합성
# 042-E(#79)·043-E(#85)의 check_coupon_consistency()는 게임 허브 HTML 의 인라인
# `var CODES_* = [` 배열을 읽습니다. 048-E 에서 원신·명조·스타레일 허브는 인라인 목록 없이
# NEXA_CODES.hubCodes() 로 공용 데이터(nexa-shared-data.js)를 그리므로, 같은 이름의 검사를
# 공용 데이터 방식으로 다시 정의합니다. 파이썬은 파일에서 뒤에 정의된 함수를 쓰므로
# #79/#85 가 함께 병합돼도 이 검사가 실행됩니다.
_KST = timezone(timedelta(hours=9))
_HUB_COUPON_SPECS: dict[str, dict] = {
    "genshin": {
        "helpers": ("esc", "codeExpiryNote", "codeUntilText", "renderCodes"),
        "containers": {"code-active": "active", "code-soft": "soft", "code-expired": "expired"},
        "counts": {"tabcount-codes": "active", "rail-code-count": "active개"},
        "rail": ("rail-codes", 4),
    },
    "starrail": {
        "helpers": ("esc", "srCodeTag", "renderCodes"),
        "containers": {"code-active": "active+soft", "code-expired": "expired"},
        "counts": {"tabcount-codes": "active", "code-count": "active개 활성",
                   "rail-code-count": "active개", "code-dead-count": "expired개"},
        "rail": ("rail-codes", 6),
    },
    "wuwa": {
        "helpers": ("esc", "renderCodes"),
        "containers": {"code-active": "active+soft", "code-expired": "expired"},
        "counts": {"tabcount-codes": "active"},
    },
}
_LEGACY_HUB_COUPON_VARS = ("CODES_OK", "CODES_SOFT", "CODES_DEAD", "CODES_ACTIVE", "CODES_EXPIRED")
_coupon_consistency_checked = False


def _extract_js_function(src: str, name: str) -> str | None:
    """`function name(...) { ... }` 한 덩어리를 문자열·주석·정규식 리터럴을 건너뛰며 꺼냅니다."""
    m = re.search(r"function\s+" + re.escape(name) + r"\s*\(", src)
    if not m:
        return None
    start = src.find("{", m.end())
    if start < 0:
        return None
    depth = 0
    j = start
    n = len(src)
    while j < n:
        ch = src[j]
        nxt = src[j + 1] if j + 1 < n else ""
        if ch == "/" and nxt == "/":
            nl = src.find("\n", j)
            j = n if nl < 0 else nl
            continue
        if ch == "/" and nxt == "*":
            end = src.find("*/", j + 2)
            j = n if end < 0 else end + 2
            continue
        if ch in "\"'`":
            quote = ch
            j += 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == quote:
                    j += 1
                    break
                j += 1
            continue
        if ch == "/":
            k = j - 1
            while k >= 0 and src[k] in " \t\r\n":
                k -= 1
            if k < 0 or src[k] in "(=:[,!&|?{};+-*%<>~^":
                j += 1
                in_class = False
                while j < n:
                    if src[j] == "\\":
                        j += 2
                        continue
                    if src[j] == "[":
                        in_class = True
                    elif src[j] == "]":
                        in_class = False
                    elif src[j] == "/" and not in_class:
                        j += 1
                        break
                    elif src[j] == "\n":
                        break
                    j += 1
                continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
        j += 1
    return None


def _coupon_shared_arrays() -> tuple[list[dict], list[dict]]:
    text = read(ROOT / "site" / "static" / "js" / "nexa-shared-data.js")
    arrays: list[list[dict]] = []
    for name in ("ACTIVE", "EXPIRED"):
        m = re.search(r"var\s+" + name + r"\s*=\s*(\[.*?\n\s*\]);", text, re.S)
        if not m:
            errors.append(f"nexa-shared-data.js: {name} 배열을 찾지 못했습니다")
            arrays.append([])
            continue
        try:
            val = json.loads(m.group(1))
        except json.JSONDecodeError as exc:
            errors.append(f"nexa-shared-data.js: {name} JSON 파싱 오류 — {exc}")
            val = []
        arrays.append(val if isinstance(val, list) else [])
    return arrays[0], arrays[1]


def _coupon_exact_ms(c: dict) -> int | None:
    raw = c.get("expireAt") or ""
    ends = c.get("ends")
    if not raw and isinstance(ends, str) and "T" in ends:
        raw = ends
    if not raw or "T" not in str(raw):
        return None
    s = str(raw)
    if not re.search(r"(Z|[+-]\d{2}:?\d{2})$", s):
        s += "+09:00"
    try:
        return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return None


def _coupon_date_only(c: dict) -> str:
    raw = c.get("expireDate") or ""
    if raw:
        return str(raw)[:10]
    ends = c.get("ends")
    if isinstance(ends, str) and ends and "T" not in ends:
        return ends[:10]
    return ""


def _coupon_expiry_boundary_ms(c: dict) -> int | None:
    """활성→만료로 바뀌는 경계 시각(ms). 정확한 시각은 그 시각, 날짜만이면 다음 날 00:00 KST."""
    exact = _coupon_exact_ms(c)
    if exact is not None:
        return exact
    d = _coupon_date_only(c)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        try:
            day = datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=_KST)
        except ValueError:
            return None
        return int((day + timedelta(days=1)).timestamp() * 1000)
    return None


def _coupon_class(c: dict, now_ms: int) -> str:
    """nexa-shared-data.js classifyCodeStatus 와 같은 규칙의 독립 분류(검증 기준값)."""
    if c.get("s") == "dead":
        return "expired"
    boundary = _coupon_expiry_boundary_ms(c)
    if boundary is not None and boundary <= now_ms:
        return "expired"
    if c.get("verify"):
        return "verifying_expiry"
    if c.get("s") == "official":
        return "official_active"
    if c.get("s") == "reported" and (c.get("report") == "success" or c.get("success") is True):
        return "user_reported_success"
    return "unverified"


def _coupon_baseline(active_arr: list[dict], expired_arr: list[dict], now_ms: int) -> dict[str, dict[str, list[str]]]:
    """같은 기준 시각에서 공용 데이터를 직접 분류한 게임별 활성·미확인·만료 집합."""
    groups: dict[str, dict[str, list[str]]] = {}
    seen: set[tuple[str, str]] = set()

    def add(c: dict, bucket: str, status: str) -> None:
        g = str(c.get("g") or "")
        code = str(c.get("code") or "")
        entry = groups.setdefault(g, {"active": [], "soft": [], "expired": []})
        if bucket == "expired":
            entry["expired"].append(code)
        elif status in ("official_active", "verifying_expiry"):
            entry["active"].append(code)
        else:
            entry["soft"].append(code)

    for c in expired_arr:
        key = (str(c.get("g") or ""), str(c.get("code") or ""))
        if key in seen:
            continue
        seen.add(key)
        add(c, "expired", "expired")
    for c in active_arr:
        key = (str(c.get("g") or ""), str(c.get("code") or ""))
        if key in seen:
            continue
        seen.add(key)
        status = _coupon_class(c, now_ms)
        add(c, "expired" if status == "expired" else "active", status)
    return groups


def _coupon_js_context(shared_text: str, helper_src: str, now_iso: str):
    import quickjs  # tests/requirements-dev.txt — CI 의 Build and test 는 설치 후 실행합니다

    ctx = quickjs.Context()
    parts = [
        "var window = globalThis; window.localStorage = {_d:{},"
        "getItem:function(k){return this._d[k]===undefined?null:this._d[k];},"
        "setItem:function(k,v){this._d[k]=String(v);}};",
        shared_text,
        "var _els = {}; var document = { getElementById: function(id){"
        " return _els[id] || (_els[id] = { id: id, innerHTML: '', textContent: '' }); } };",
        "var __RealDate = Date; var __FIXED = __RealDate.parse(" + json.dumps(now_iso) + ");",
        "function __FakeDate(a,b,c,d,e,f,g){"
        " if (!(this instanceof __FakeDate)) return new __RealDate(__FIXED).toString();"
        " if (arguments.length === 0) return new __RealDate(__FIXED);"
        " if (arguments.length === 1) return new __RealDate(a);"
        " if (arguments.length === 2) return new __RealDate(a,b);"
        " if (arguments.length === 3) return new __RealDate(a,b,c);"
        " if (arguments.length === 4) return new __RealDate(a,b,c,d);"
        " if (arguments.length === 5) return new __RealDate(a,b,c,d,e);"
        " if (arguments.length === 6) return new __RealDate(a,b,c,d,e,f);"
        " return new __RealDate(a,b,c,d,e,f,g); }",
        "__FakeDate.prototype = __RealDate.prototype;"
        "__FakeDate.now = function(){ return __FIXED; };"
        "__FakeDate.parse = __RealDate.parse; __FakeDate.UTC = __RealDate.UTC;",
        "Date = __FakeDate;",
        helper_src,
    ]
    ctx.eval("\n".join(parts))
    return ctx


def _coupon_hub_snapshot(slug: str, html: str, shared_text: str, now_iso: str) -> dict:
    """같은 기준 시각(고정 Date)으로 hubCodes() 결과와 renderCodes() 렌더 결과를 실행합니다."""
    spec = _HUB_COUPON_SPECS[slug]
    srcs = []
    for name in spec["helpers"]:
        fn = _extract_js_function(html, name)
        if not fn:
            return {"error": f"허브 스크립트에서 함수 {name}()를 찾지 못했습니다"}
        srcs.append(fn)
    try:
        ctx = _coupon_js_context(shared_text, "\n".join(srcs), now_iso)
        hub = json.loads(ctx.eval(
            "JSON.stringify((function(){"
            " var h = window.NEXA_CODES.hubCodes(" + json.dumps(slug) + ", new Date());"
            " function m(list){ return list.map(function(r){ return r.code.code; }); }"
            " return { active: m(h.active), soft: m(h.soft), expired: m(h.expired) };"
            "})())"))
        els = json.loads(ctx.eval("(renderCodes(), JSON.stringify(_els))"))
    except Exception as exc:  # QuickJS 실행 오류도 빌드 게이트 오류로 보고
        return {"error": f"QuickJS 실행 오류 — {exc}"}
    return {"hub": hub, "els": els}


def _coupon_container_codes(slug: str, container: str, inner: str) -> list[str]:
    if slug == "starrail" and container == "code-expired":
        return re.findall(r'<td class="mono">([A-Z0-9]+)</td>', inner)
    return re.findall(r"<b>([A-Z0-9]+)</b>", inner)


def check_coupon_consistency() -> None:
    """공용 쿠폰 데이터(nexa-shared-data.js)와 게임 허브 표시가 같은지 검증합니다(048-E).

    · 원신·명조·스타레일 허브는 인라인 목록 없이 NEXA_CODES.hubCodes() 로 공용 데이터를 그려야 합니다.
    · 같은 기준 시각에서 공용 ACTIVE·EXPIRED 를 직접 분류한 기대값과 hubCodes() 결과, 그리고
      허브 renderCodes() 가 실제로 그린 목록(활성·미확인·만료)을 비교해 누락·중복·만료 재노출을 검출합니다.
    · 만료 경계 1분 전/후에도 허브 분류가 공용 분류를 따라가는지 확인합니다.
    · 실버 팰리스 허브는 공용 공식 활성 코드 안내 일치·만료 코드 비노출을 확인합니다.
    """
    global _coupon_consistency_checked
    if _coupon_consistency_checked:
        return
    _coupon_consistency_checked = True

    shared_text = read(ROOT / "site" / "static" / "js" / "nexa-shared-data.js")
    active_arr, expired_arr = _coupon_shared_arrays()

    for label, arr in (("ACTIVE", active_arr), ("EXPIRED", expired_arr)):
        counts: dict[tuple[str, str], int] = {}
        for c in arr:
            key = (str(c.get("g") or ""), str(c.get("code") or ""))
            counts[key] = counts.get(key, 0) + 1
        dupes = sorted(f"{g}:{code}" for (g, code), n in counts.items() if n > 1)
        if dupes:
            errors.append(f"nexa-shared-data.js {label} 중복 코드: {', '.join(dupes)}")

    try:
        import quickjs  # noqa: F401
    except ImportError:
        errors.append("check_coupon_consistency: quickjs가 필요합니다 — pip install -r tests/requirements-dev.txt")
        return

    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    def iso_of(ms: int) -> str:
        return datetime.fromtimestamp(ms / 1000, _KST).isoformat()

    def verify_at(slug: str, html: str, at_ms: int, at_label: str) -> tuple[dict, dict] | None:
        spec = _HUB_COUPON_SPECS[slug]
        base = _coupon_baseline(active_arr, expired_arr, at_ms).get(
            slug, {"active": [], "soft": [], "expired": []})
        snap = _coupon_hub_snapshot(slug, html, shared_text, iso_of(at_ms))
        if "error" in snap:
            errors.append(f"{slug} 허브 검증 실패({at_label}): {snap['error']}")
            return None
        hub, els = snap["hub"], snap["els"]
        h_active, h_soft, h_exp = hub["active"], hub["soft"], hub["expired"]
        for label, values in (("활성", h_active), ("미확인", h_soft), ("만료", h_exp)):
            d = sorted({c for c in values if values.count(c) > 1})
            if d:
                errors.append(f"{slug} 허브 {label} 코드 중복({at_label}): {', '.join(d)}")
        for label, got, want in (("활성", h_active, base["active"]), ("미확인", h_soft, base["soft"]),
                                 ("만료", h_exp, base["expired"])):
            gs, ws = set(got), set(want)
            if gs != ws:
                errors.append(
                    f"{slug} 허브 {label} 코드가 공용 분류와 불일치({at_label}) — "
                    f"허브에만 {sorted(gs - ws)} · 공용에만 {sorted(ws - gs)}")
        overlap = sorted((set(h_active) | set(h_soft)) & set(h_exp))
        if overlap:
            errors.append(f"{slug} 허브 활성·만료 양쪽에 같은 코드({at_label}): {', '.join(overlap)}")
        reexposed = sorted((set(h_active) | set(h_soft)) & set(base["expired"]))
        if reexposed:
            errors.append(f"{slug} 허브 활성·미확인 영역에 만료 코드 재노출({at_label}): {', '.join(reexposed)}")

        for container, kind in spec["containers"].items():
            inner = (els.get(container) or {}).get("innerHTML", "") or ""
            rendered = _coupon_container_codes(slug, container, inner)
            rd = sorted({c for c in rendered if rendered.count(c) > 1})
            if rd:
                errors.append(f"{slug} 허브 #{container} 코드 중복 렌더({at_label}): {', '.join(rd)}")
            expected = {
                "active": base["active"],
                "soft": base["soft"],
                "expired": base["expired"],
                "active+soft": base["active"] + base["soft"],
            }[kind]
            rs, es = set(rendered), set(expected)
            if rs != es:
                errors.append(
                    f"{slug} 허브 #{container} 렌더 불일치({at_label}) — "
                    f"화면에만 {sorted(rs - es)} · 누락 {sorted(es - rs)}")
            if kind != "expired":
                leaked = sorted(rs & set(base["expired"]))
                if leaked:
                    errors.append(f"{slug} 허브 #{container} 만료 코드 재노출({at_label}): {', '.join(leaked)}")

        for el_id, pattern in spec["counts"].items():
            got_text = ((els.get(el_id) or {}).get("textContent") or "").strip()
            want_text = {
                "active": str(len(base["active"])),
                "active개": f"{len(base['active'])}개",
                "active개 활성": f"{len(base['active'])}개 활성",
                "expired개": f"{len(base['expired'])}개",
            }[pattern]
            if got_text != want_text:
                errors.append(f"{slug} 허브 카운터 #{el_id} '{got_text}' != 기대 '{want_text}'({at_label})")

        if spec.get("rail"):
            rail_id, limit = spec["rail"]
            inner = (els.get(rail_id) or {}).get("innerHTML", "") or ""
            rendered = _coupon_container_codes(slug, rail_id, inner)
            want_rail = h_active[:limit]
            if rendered != want_rail:
                errors.append(f"{slug} 허브 #{rail_id} 상단 목록 불일치({at_label}) — 화면 {rendered} · 기대 {want_rail}")
        return base, hub

    hub_html: dict[str, str] = {}
    for slug in _HUB_COUPON_SPECS:
        path = ROOT / "site" / "extra" / slug / "index.html"
        if not path.exists():
            errors.append(f"{slug} 허브 파일이 없습니다: site/extra/{slug}/index.html")
            continue
        html = read(path)
        hub_html[slug] = html
        if "assets/js/nexa-shared-data.js" not in html:
            errors.append(f"{slug} 허브: nexa-shared-data.js를 읽지 않습니다(048-E 공용 쿠폰 SSOT)")
        if "NEXA_CODES" not in html or not re.search(r"\.hubCodes\(\s*[\"']" + re.escape(slug) + r"[\"']", html):
            errors.append(f"{slug} 허브: NEXA_CODES.hubCodes(\"{slug}\", …) 호출이 없습니다 — 공용 쿠폰 데이터를 그려야 합니다")
        for var in _LEGACY_HUB_COUPON_VARS:
            if re.search(r"var\s+" + var + r"\s*=\s*\[", html):
                errors.append(f"{slug} 허브: 인라인 쿠폰 목록 var {var} = [ 가 남아 있습니다 — 공용 데이터(nexa-shared-data.js)만 고치세요")

    # 현재 시각 기준: 허브 표시(활성·미확인·만료) = 같은 시각의 공용 분류
    for slug, html in hub_html.items():
        verify_at(slug, html, now_ms, iso_of(now_ms))

    # 만료 경계 1분 전/후: 상태가 공용 분류와 함께 넘어가는지(만료 전후 일치·재노출 없음) 확인
    checked_boundary: dict[str, int] = {}
    for c in active_arr:
        slug = str(c.get("g") or "")
        code = str(c.get("code") or "")
        if slug not in hub_html or c.get("s") == "dead" or checked_boundary.get(slug, 0) >= 2:
            continue
        boundary = _coupon_expiry_boundary_ms(c)
        if boundary is None:
            continue
        checked_boundary[slug] = checked_boundary.get(slug, 0) + 1
        for delta, phase in ((-60_000, "만료 1분 전"), (60_000, "만료 1분 후")):
            at_ms = boundary + delta
            result = verify_at(slug, hub_html[slug], at_ms, f"{code} {phase} {iso_of(at_ms)}")
            if not result:
                continue
            base, hub = result
            hub_active_all = set(hub["active"]) | set(hub["soft"])
            if delta < 0:
                if code not in base["active"] or code not in hub_active_all:
                    errors.append(f"{slug} 허브: {code} 가 {phase}에 활성으로 표시되지 않습니다")
            else:
                if code not in base["expired"] or code in hub_active_all or code not in set(hub["expired"]):
                    errors.append(f"{slug} 허브: {code} 가 {phase}에 만료로 넘어가지 않았습니다(만료 재노출 위험)")

    # 실버 팰리스 허브: 정적 쿠폰 카드가 공용 공식 활성 코드와 일치하고 만료 코드를 싣지 않아야 합니다.
    silver_path = ROOT / "site" / "extra" / "silver-palace" / "index.html"
    if silver_path.exists():
        silver_html = read(silver_path)
        silver_now = _coupon_baseline(active_arr, expired_arr, now_ms).get(
            "silver", {"active": [], "soft": [], "expired": []})
        official_silver = [str(c.get("code")) for c in active_arr
                           if c.get("g") == "silver" and _coupon_class(c, now_ms) == "official_active"]
        missing_silver = [code for code in official_silver if code not in silver_html]
        if missing_silver:
            errors.append(f"silver-palace 허브에 공용 공식 활성 코드 안내 누락: {', '.join(missing_silver)}")
        card = re.search(r"활성 쿠폰\s*</h3>.*?</section>", silver_html, re.S)
        card_text = card.group(0) if card else silver_html
        for code in silver_now["expired"]:
            if re.search(r"(?<![A-Z0-9])" + re.escape(code) + r"(?![A-Z0-9])", card_text):
                errors.append(f"silver-palace 허브 활성 쿠폰 안내에 만료 코드가 남아 있습니다: {code}")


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
        else:
            check_html_shell(extra, require_meta=extra.name == "404.html")
    for game in site.games:
        shortcut = DIST / game.slug / "index.html"
        if not shortcut.exists():
            errors.append(f"/{game.slug}/ 바로가기 페이지 없음")
        else:
            check_html_shell(shortcut, require_meta=False)

    check_expected(site, pages)
    check_coupon_consistency()
    check_extra_apps(site)
    check_prerender(site)
    check_hub_snapshots()
    check_hub(site)
    check_genres(site)
    check_game_pages(site)
    check_sitemap(site, pages)
    check_feed()
    check_robots_headers()
    check_verification_files()
    check_search_index(site)
    check_track3(site)
    check_today_stats(site)
    check_brand_and_locale(site)
    check_data(site)
    check_game_data(site)

    print(f"[check] 콘텐츠 페이지 {len(pages)}개 · HTML {len(list(DIST.rglob('*.html')))}개 · "
          f"오류 {len(errors)} · 경고 {len(warnings)}")
    for warning in warnings:
        print(f"  경고: {warning}")
    for error in errors:
        print(f"  오류: {error}", file=sys.stderr)
    return 0 if not errors and not warnings else 1


if __name__ == "__main__":
    raise SystemExit(main())
