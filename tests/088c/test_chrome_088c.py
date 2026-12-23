#!/usr/bin/env python3
"""088-C 공통 크롬 주입(언어 전환기·정책 5종·검색 ?q= 링크·홈 모바일 Drawer) +
ananta 플랫폼 전체 표시 + manifest 다크 홈 기준 — 정적 검증 (빌드 후 실행).

- build.py: lang_switch_wrap 단일 소스 · extra_lang_urls · unify_extra_chrome ·
  _strip_chips 4개 절단 제거 · ananta 스펙 플랫폼 전체(Android 포함) · HOME_DRAWER_CSS.
- dist 독립 허브 14종: 언어 전환기(ko 유지·타 언어 홈) · 검색 /ko/?q= 링크 ·
  푸터 정책 링크 5종 · 공통 크롬 보조 CSS.
- dist 본체 페이지(3개 언어): 언어 전환기 3링크 · 푸터 정책 5종.
- 홈 3개 언어: 핵심 메뉴 3 유지 · 모바일 드로어(.nx-games + 토글 + 스타일).
- ananta 3개 언어: 스펙 4칸 · 플랫폼 PC·Steam·PS5·iOS·Android 전부 · 086-C 탭 0.
- 회귀 가드: 076e A안 로고 · 086-C(ananta/dednet/palworld-mobile) · 087-C 홈 모노그램/칩 2+N ·
  087-B /lol/ b073-nav 없음 · manifest #0b0d12.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"
BUILD_PY = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
BASE_HTML = (SITE / "templates/base.html").read_text(encoding="utf-8")
CHROME_JS = (SITE / "static/js/chrome.js").read_text(encoding="utf-8")

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def read_dist(rel):
    return (DIST / rel).read_text(encoding="utf-8")


def lang_block(html, count=1):
    blocks = re.findall(r'<div class="nx-lang"[^>]*>.*?</div>', html, re.S)
    return blocks if len(blocks) == count else None


EXTRA = ["arc-raiders", "calendar", "codes", "feed", "genshin", "lol", "maplestory",
         "my", "pokemon", "silver-palace", "starrail", "sts2", "tft", "wuwa"]
LANGS = ["ko", "en", "zh-hant"]
POLICY = ["guides", "about", "contact", "privacy", "terms"]

# ================================================================== 1. build.py / base / js 소스
check("build.py: lang_switch_wrap 단일 소스 · extra_lang_urls · unify_extra_chrome",
      "def lang_switch_wrap(" in BUILD_PY and "def extra_lang_urls(" in BUILD_PY
      and "def unify_extra_chrome(" in BUILD_PY and "self.unify_extra_chrome(text, top" in BUILD_PY)
check("build.py: render_page LANG_SWITCH 는 lang_switch_wrap 결과(래퍼 포함)",
      '"LANG_SWITCH": self.lang_switch_wrap(urls, lang)' in BUILD_PY)
check("base.html: 언어 전환기 래퍼를 템플릿에 중복으로 두지 않고 {{LANG_SWITCH}} 하나만",
      BASE_HTML.count("{{LANG_SWITCH}}") == 1 and 'class="nx-lang"' not in BASE_HTML
      and "data-nx-lang" not in BASE_HTML)
check("build.py: 홈 NAV = hub_nav + nav(드로어) · NAV_TOGGLE 상시",
      '"NAV": (self.hub_nav(lang) + self.nav(lang, page, game)) if page == "hub"' in BUILD_PY
      and '"NAV_TOGGLE": self.nav_toggle_button(lang)' in BUILD_PY)
check("build.py: HOME_DRAWER_CSS 홈 전용 <style>",
      "HOME_DRAWER_CSS" in BUILD_PY and ".nh-top .nx-games { display: none; }" in BUILD_PY
      and ".nh-top .nx-games.is-open" in BUILD_PY and ".nh-top .nh-nav { display: none; }" in BUILD_PY)
check("build.py: EXTRA_CHROME_CSS — 검색 44px 아이콘 버튼·언어 짧은 코드·헤더 폭 보정",
      "EXTRA_CHROME_CSS" in BUILD_PY and ".nx-top .nx-search-label{display:none}" in BUILD_PY
      and ".nx-top .nx-search-btn{" in BUILD_PY and "width:44px;height:44px" in BUILD_PY
      and ".nx-lang-short{display:inline}" in BUILD_PY
      and "@media (max-width:1250px){.nx-top .nx-chip--data{display:none}}" in BUILD_PY)
check("build.py: 독립 허브 검색 링크 = 홈 ?q= 딥링크",
      'nx-search-btn" href="{self.lang_home_url(lang)}?q="' in BUILD_PY)
check("build.py: _strip_chips 플랫폼 4개 절단([:4]) 제거",
      'meta.get("platforms", [])[:4]' not in BUILD_PY)
check("build.py: ananta 스펙 platforms 는 game_meta.platforms 전체 사용",
      'spec.get("id") == "platforms" and game.meta.get("platforms")' in BUILD_PY)
check("build.py: manifest background/theme #0b0d12",
      '"background_color": "#0b0d12"' in BUILD_PY and '"theme_color": "#0b0d12"' in BUILD_PY
      and '"background_color": "#f7f8fa"' not in BUILD_PY and '"theme_color": "#f7f8fa"' not in BUILD_PY)
check("chrome.js: 드로어 링크 클릭 닫기 · 1100px 초과 닫기 · 언어 방향키",
      "drawerMq" in CHROME_JS and "matchMedia(\"(max-width: 1100px)\")" in CHROME_JS
      and "ArrowDown" in CHROME_JS and "node.tagName === \"A\"" in CHROME_JS)

# ================================================================== 2. dist 독립 허브 14종
bad_lang, bad_search, bad_policy, bad_css, bad_header, bad_logo = [], [], [], [], [], []
for slug in EXTRA:
    html = read_dist(f"{slug}/index.html")
    head = html[html.index("<head"):html.index("</head>")]
    header = re.search(r"<header\b.*?</header>", html, re.S).group(0)
    foot = re.search(r"<footer\b.*?</footer>", html, re.S).group(0)
    if "data-nx-header" not in header:
        bad_header.append(slug)
    lb = re.search(r'<div class="nx-lang"[^>]*>.*?</div>', header, re.S)
    links = re.findall(r'href="([^"]+)" hreflang="([^"]+)"', lb.group(0)) if lb else []
    if html.count("data-nx-lang-btn") != 1 or links != [(f"/{slug}/", "ko"), ("/en/", "en"), ("/zh-hant/", "zh-Hant")]:
        bad_lang.append((slug, links))
    m = re.search(r'<a class="nx-search-btn" href="([^"]+)"[^>]*aria-label="([^"]+)"', header)
    if not m or m.group(1) != "/ko/?q=" or not m.group(2):
        bad_search.append(slug)
    if not all(f"/ko/{p}/" in foot for p in POLICY):
        bad_policy.append(slug)
    if "data-nx-footer" not in foot:
        bad_css.append(slug)
    if "nexa-logo-light.png" not in header or "nexa-logo-dark.png" not in header:
        bad_logo.append(slug)
check("독립 허브 14종: 헤더 data-nx-header", not bad_header, str(bad_header))
check("독립 허브 14종: 언어 전환기 단일 주입 (ko 유지·en/zh-hant 홈)", not bad_lang, str(bad_lang))
check("독립 허브 14종: 검색 ?q= 링크(홈 /ko/?q=) + aria-label", not bad_search, str(bad_search))
check("독립 허브 14종: 푸터 정책 링크 5종(가이드·소개·문의·개인정보·약관)", not bad_policy, str(bad_policy))
check("독립 허브 14종: data-nx-footer", not bad_css, str(bad_css))
check("독립 허브 14종: 076e A안 로고(light/dark 이미지) 유지", not bad_logo, str(bad_logo))
check("정책 링크가 비어 있던 허브에 nx-footer-policy 내비 주입",
      'class="nx-footer-policy"' in read_dist("lol/index.html")
      and 'class="nx-footer-policy"' in read_dist("codes/index.html")
      and 'class="nx-footer-policy"' in read_dist("arc-raiders/index.html"))

lol = read_dist("lol/index.html")
lb = re.search(r'<div class="nx-lang"[^>]*>.*?</div>', lol, re.S).group(0)
check("/lol/ 언어 주소 규칙(ko 유지·타 언어 홈)",
      re.findall(r'href="([^"]+)" hreflang="([^"]+)"', lb)
      == [("/lol/", "ko"), ("/en/", "en"), ("/zh-hant/", "zh-Hant")])
check("087-B 보존: /lol/ 에 nav.b073-nav 없음", 'class="b073-nav"' not in lol and "<nav class=\"b073-nav" not in lol)

# ================================================================== 3. dist 본체 페이지 (3언어)
base_pages = ["", "ananta/", "gta-6/", "guides/", "about/", "privacy/", "terms/", "contact/"]
bad_base_lang, bad_base_policy = [], []
for code in LANGS:
    loc = "ko" if code == "ko" else code
    for page in base_pages:
        rel = f"{code}/{page}index.html"
        html = read_dist(rel)
        main = re.sub(r"</?template[^>]*>.*?</template>", "", html, flags=re.S)
        blocks = re.findall(r'<div class="nx-lang"[^>]*>.*?</div>', main, re.S)
        links = re.findall(r'href="([^"]+)" hreflang="([^"]+)"', blocks[0]) if blocks else []
        want = [("ko", f"/ko/{page}"), ("en", f"/en/{page}"), ("zh-Hant", f"/zh-hant/{page}")]
        if len(blocks) != 1 or [(h, l) for l, h in links] != want:
            bad_base_lang.append((rel, links))
        foot = re.search(r"<footer\b.*?</footer>", main, re.S)
        foot = foot.group(0) if foot else ""
        if not all(f"/{loc}/{p}/" in foot for p in POLICY):
            bad_base_policy.append(rel)
check("본체 3언어 페이지: 언어 전환기 1개(3링크)", not bad_base_lang, str(bad_base_lang[:4]))
check("본체 3언어 페이지: 푸터 정책 링크 5종", not bad_base_policy, str(bad_base_policy[:4]))
n404 = read_dist("404.html")
check("404: 언어 전환기 3벌(기본+ko·zh-Hant 템플릿) + 정책 5종",
      n404.count('class="nx-lang"') == 3 and "data-nx-header" not in n404
      and n404.count('<header class="nx-top nh-top">') == 3
      and all(f"/ko/{p}/" in n404 for p in POLICY)
      and all(f"/zh-hant/{p}/" in n404 for p in POLICY))

# ================================================================== 4. 홈 3개 언어 — Drawer · 087-C 보존
for code in LANGS:
    html = read_dist(f"{code}/index.html")
    header = re.search(r"<header\b.*?</header>", html, re.S).group(0)
    check(f"/{code}/ 홈: 핵심 메뉴 3개(nh-nav-link) 유지 · 드로어(.nx-games) · 토글 1개",
          html.count('class="nh-nav-link') == 3 and 'class="nx-games"' in header
          and header.count("data-nx-nav-toggle") == 1 and header.count('class="nx-lang"') == 1)
    check(f"/{code}/ 홈: HOME_DRAWER_CSS <style> 포함",
          ".nh-top .nx-games { display: none; }" in html
          and "max-width: 1100px" in html and ".nh-top .nh-nav { display: none; }" in html)
    check(f"/{code}/ 홈: 087-C 보존 — 모노그램 14 · 대체 커버 이름 0 · 칩 카드당 최대 2 + +N",
          html.count("nh-cover-monogram") == 14 and "nh-cover-fallback-name" not in html
          and max(len(re.findall(r'class="nh-chip"', c))
                  for c in re.findall(r'<article class="nh-card".*?</article>', html, re.S)) <= 2
          and html.count('class="nh-extra"') >= 1)
    check(f"/{code}/ 홈: 076e A안 로고 유지",
          "nexa-logo-light.png" in header and "nexa-logo-dark.png" in header)

# ================================================================== 5. ananta 3개 언어 — Android 포함 플랫폼
meta = json.loads((ROOT / "data/games/ananta/game_meta.json").read_text(encoding="utf-8"))
labels = [p["label"] for p in meta["platforms"]]
check("ananta 데이터: Android 포함 5개 플랫폼", "Android" in labels and len(labels) == 5, str(labels))
for code in LANGS:
    html = read_dist(f"{code}/ananta/index.html")
    body = html[html.index("<main"):html.index("</main>")]
    specs = re.findall(r'<div class="an-spec">(.*?)</div>', body, re.S)
    platform_spec = specs[1] if len(specs) > 1 else ""
    text = re.sub(r"<[^>]+>", " ", platform_spec)
    check(f"/{code}/ ananta: 스펙 4칸 · 플랫폼 스펙에 {', '.join(labels)} 전부 표시",
          len(specs) == 4 and all(lbl in text for lbl in labels),
          f"spec={text.strip()!r}")
    check(f"/{code}/ ananta: Android 명시 노출",
          "Android" in text)
    check(f"/{code}/ ananta: 086-C 회귀 없음 — class=\"nx-tabbar 없음 · nx-seg 6탭 유지",
          'class="nx-tabbar' not in html and body.count('data-nx-tab=') == 6
          and 'class="nx-seg"' in body and 'class="an-specs"' in body)
    check(f"/{code}/ ananta: 076e A안 로고 유지",
          "nexa-logo-light.png" in html and "nexa-logo-dark.png" in html)

# ================================================================== 6. 기타 회귀 가드
for code in LANGS:
    g6 = read_dist(f"{code}/gta-6/index.html")
    check(f"/{code}/ gta-6: 084-A 회귀 없음 — 탭 바 0 · g6-spec 4칸",
          'class="nx-tabbar' not in g6 and g6.count('class="g6-spec"') == 4)
for slug in ("dednet", "palworld-mobile"):
    html = read_dist(f"ko/{slug}/index.html")
    check(f"/ko/{slug}/: 086-C 미출시 허브 유지 — 탭 바 0 · up-spec 4칸",
          'class="nx-tabbar' not in html and html.count('class="up-spec"') == 4)

manifest = json.loads(read_dist("manifest.webmanifest"))
check("manifest: 다크 고정 홈 기준 background/theme #0b0d12",
      manifest.get("background_color") == "#0b0d12" and manifest.get("theme_color") == "#0b0d12")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
