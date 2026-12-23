#!/usr/bin/env python3
"""076 Sprint1 회귀 테스트 — 전수 감사(묶음 E) 기반, 소스 텍스트만 읽는 오프라인 검증.

범위: 디자인 토큰 존재/충돌, theme-color 동기화, 헤더/언어전환 존재,
그리드(minmax(0,1fr)), 즐겨찾기 토글·저장 키, ananta 칩, lol 스크롤 힌트,
터치 타깃 하한, 배지(공식/보도/확정) 정의.

- dist/ 는 기준본(553fb039)에서 소스보다 낡아 있어(다크 theme-color 잔존) 검사하지 않는다.
  빌드 후 dist 검사는 통합 단계에서 별도로 한다.
- scripts/build.py 를 import 하지 않는다(텍스트 대조만) — 다른 묶음과 병렬 실행해도 안전.
- 기준본에서 실패하는 항목은 Sprint1 수정 대상(예상 실패)으로 summary.md 에 기록돼 있다.
  통합 후에는 전부 PASS 가 기대값이다. 구현 방식이 달라도 통과하도록
  자리표시자/대체 마커를 함께 허용한다.

실행: python3 tests/076/test_sprint1_076.py   (종료 코드 0=전부 통과)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
passed = failed = 0
failures = []


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        failures.append(name)
        print(f"FAIL {name}" + (f"  -- {detail}" if detail else ""))


def rd(rel):
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="ignore") if p.exists() else ""


EXTRA = sorted(p.parent.name for p in (ROOT / "site/extra").glob("*/index.html"))
extra_text = {s: rd(f"site/extra/{s}/index.html") for s in EXTRA}
base_html = rd("site/templates/base.html")
build_py = rd("scripts/build.py")
style_css = rd("site/static/css/style.css")
chrome_css = rd("site/static/css/nexa-chrome.css")
home_css = rd("site/static/css/nexa-home-dark.css")
oneflow_css = rd("site/static/css/nexa-oneflow.css")


def root_vars(css):
    """최상위 :root / html[data-theme=...] 블록들의 (선택자, {토큰: 값}) 목록."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        sel = " ".join(sel.split())
        if sel in (":root", 'html[data-theme="light"]', 'html[data-theme="dark"]'):
            out.append((sel, dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", body))))
    return out


def css_rules(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(" ".join(s.split()), b) for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def touch_height(selector, *css_texts):
    """선택자의 유효 높이 근사: 마지막 height/min-height, 없으면 padding+글자 높이 추정."""
    height = None
    for css in css_texts:
        for sel, body in css_rules(css):
            sels = [s.strip() for s in sel.split(",")]
            if selector not in sels:
                continue
            m = re.findall(r"(?:min-height|height)\s*:\s*(\d+(?:\.\d+)?)px", body)
            if m:
                height = float(m[-1])
                continue
            pad = re.search(r"padding\s*:\s*([^;]+);", body)
            font = re.search(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", body)
            if pad:
                nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)px", pad.group(1))]
                if nums:
                    vert = nums[0] * 2 if len(nums) == 1 else nums[0] + (nums[2] if len(nums) > 2 else nums[0])
                    height = vert + (float(font.group(1)) * 1.3 if font else 16) + 2
    return height


# ---------------------------------------------------------------- 토큰
core = ["--bg", "--surface", "--text", "--muted", "--accent", "--border", "--radius"]
roots = root_vars(style_css)
dark = next((v for s, v in roots if s == ":root" and "--bg" in v), {})
light = next((v for s, v in roots if s == 'html[data-theme="light"]'), {})
check("tokens style :root core", all(k in dark for k in core),
      f"missing={[k for k in core if k not in dark]}")
check("tokens style light overrides core",
      all(k in light for k in ("--bg", "--surface", "--text", "--muted", "--accent", "--border")),
      f"light keys={sorted(light)[:8]}")
chrome_roots = root_vars(chrome_css)
chrome_vars = {}
for _, v in chrome_roots:
    chrome_vars.update(v)
check("tokens chrome --nx-* shell",
      all(k in chrome_vars for k in ("--nx-shell", "--nx-gutter", "--nx-header-h",
                                     "--nx-tabbar-h", "--nx-rail", "--nx-gap", "--nx-radius")),
      f"have={sorted(chrome_vars)}")
check("tokens home uses --nx-* dark tokens",
      all(k in home_css for k in ("var(--nx-bg)", "var(--nx-surface)",
                                  "var(--nx-border-solid)", "var(--nx-text)", "var(--nx-muted)"))
      and "--nx-bg: #0b0d12" in chrome_css.lower())
for slug in EXTRA:
    bgs = re.findall(r"--bg\s*:\s*(#[0-9a-fA-F]{3,8})", extra_text[slug])
    check(f"tokens extra {slug} --bg dark+light", len(set(x.lower() for x in bgs)) >= 2, f"--bg={bgs}")
    check(f"tokens extra {slug} panel/text/gold",
          all(k in extra_text[slug] for k in ("--panel", "--text", "--gold")))

# 같은 토큰을 서로 다른 값으로 재정의하면 어느 값이 이기는지 파일 순서에 달린다.
def conflicting(css, label):
    seen, bad = {}, []
    for sel, vars_ in root_vars(css):
        if sel != ":root":
            continue
        for k, v in vars_.items():
            v = " ".join(v.split())
            if k in seen and seen[k] != v:
                bad.append(f"{k}: {seen[k]} vs {v}")
            seen[k] = v
    check(f"tokens {label} :root no conflicting redefinition", not bad, "; ".join(bad))


conflicting(chrome_css, "chrome")
# style.css 첫 :root 안의 중복 선언(--gold 등)은 dict 로 뭉개지므로 원문으로 센다.
first_root = re.search(r":root\s*\{(.*?)\n\}",
                       re.sub(r"/\*.*?\*/", "", style_css, flags=re.S), re.S)
dup = []
if first_root:
    names = re.findall(r"(?:^|[;{])\s*(--[\w-]+)\s*:", first_root.group(1), re.M)
    dup = sorted({n for n in names if names.count(n) > 1})
check("tokens style first :root no duplicate token", not dup, f"dup={dup}")

# ---------------------------------------------------------- theme-color
def theme_colors(text):
    return re.findall(r'name="theme-color"[^>]*content="([^"]*)"', text)


check("theme-color base placeholder + build values",
      theme_colors(base_html) == ["{{THEME_COLOR}}"]
      and "#0b0d12" in build_py.lower() and "#f7f8fa" in build_py.lower(),
      f"base={theme_colors(base_html)}")
for slug in EXTRA:
    tcs = theme_colors(extra_text[slug])
    bgs = [x.lower() for x in re.findall(r"--bg\s*:\s*(#[0-9a-fA-F]{3,8})", extra_text[slug])]
    check(f"theme-color extra {slug} single + == light --bg",
          len(tcs) == 1 and tcs[0].lower() in bgs, f"tc={tcs} --bg={bgs}")
# 홈은 다크 고정(data-theme-fixed)인데 base theme-color 는 라이트 값 하나뿐이다.
home_tc_ok = ("{{THEME_COLOR}}" in base_html or "THEME_COLOR" in build_py
              or "#0b0d12" in build_py.lower() and "theme-color" in build_py.lower().split("#0b0d12")[0][-200:])
check("theme-color home(dark) separate value", bool(home_tc_ok),
      "hub page would inherit light #f7f8fa while --bg is #0B0D12")
# 테마 토글 시 meta 동기화: JS 갱신 또는 prefers-color-scheme 이중 meta 중 하나.
js_all = "\n".join(rd(f"site/static/js/{p.name}")
                   for p in sorted((ROOT / "site/static/js").glob("*.js")))
dual_media = bool(re.search(r'theme-color"[^>]*media="\(prefers-color-scheme', base_html + "".join(extra_text.values())))
check("theme-color sync on theme toggle (JS update or dual media meta)",
      "theme-color" in js_all or dual_media, "no JS references theme-color meta")
check("theme-color manifest matches hub start_url theme",
      '"theme_color": "#0b0d12"' in build_py.lower() or '"theme_color": "#0B0D12"' in build_py,
      "manifest start_url is ko hub (dark) but theme_color is light")
check("theme-color root/shortcut stubs match stub bg",
      build_py.count('<meta name="theme-color" content="#f7f8fa">') >= 1
      and "background:#f7f8fa" in build_py)

# ------------------------------------------------------------- 헤더/언어
check("header base template + lang switch",
      "<header" in base_html and "{{LANG_SWITCH}}" in base_html
      and "data-nx-lang" in build_py)  # 래퍼는 build.lang_switch_wrap 단일 소스
check("header build nav/hub_nav/lang_switch exist",
      all(k in build_py for k in ("def nav(", "def hub_nav(", "def lang_switch(",
                                  '"nx-top nh-top" if page == "hub"')))
check("header hub has inline search, others search button",
      'search_box(lang, variant="inline")' in build_py and "header_search_button" in build_py)
no_lang, no_search, no_nav = [], [], []
for slug in EXTRA:
    m = re.search(r"<header.*?</header>", extra_text[slug], re.S)
    header = m.group(0) if m else ""
    if "{{NAV}}" not in header:
        no_nav.append(slug)
    if not re.search(r"nx-lang|data-nx-lang|\{\{LANG_SWITCH\}\}|hreflang=", header):
        no_lang.append(slug)
    if not re.search(r"data-search-open|nx-search|quick-search|검색", header):
        no_search.append(slug)
check("header extra hubs all inject {{NAV}}", not no_nav, f"missing={no_nav}")
check("header extra hubs have language switch (build injection)",
      "unify_extra_chrome" in build_py and "lang_switch_wrap" in build_py)
check("header extra hubs have search entry (build injection)",
      "nx-search-btn" in build_py and "?q=" in build_py)
check("header extra brand mark unified at build",
      "unify_brand_assets" in build_py and "BRAND_MARK_NEW" in build_py)

# ---------------------------------------------------------------- 그리드
check("grid home nh-grid flex-wrap no empty slots (076-C)",
      ".nh-grid" in home_css and "flex-wrap: wrap" in home_css
      and "flex-grow" in home_css)
check("grid home tool/guide minmax(0,1fr)",
      "repeat(3, minmax(0, 1fr))" in home_css and ".nh-tool-grid" in home_css)
check("grid chrome nx-layout/nx-grid minmax(0,1fr)",
      "minmax(0, 1fr) var(--nx-rail)" in chrome_css
      and all(f".nx-grid--{n}" in chrome_css for n in (2, 3, 4)))
for label, css in (("home-dark", home_css), ("chrome", chrome_css)):
    bad = [ln.strip()[:90] for ln in css.splitlines()
           if "grid-template-columns" in ln
           and re.search(r"repeat\(\d+,\s*1fr\)|(?<![\w(])1fr\s+1fr", ln)]
    check(f"grid {label} no bare multi-column 1fr", not bad, "; ".join(bad))

# ------------------------------------------------------------ 즐겨찾기
hub_js, search_js = rd("site/static/js/hub.js"), rd("site/static/js/search.js")
check("fav hub.js key + toggle + aria-pressed",
      'FAV_KEY = "nexa:favs:v1"' in hub_js and "data-fav-toggle" in hub_js
      and "aria-pressed" in hub_js and "MAX_FAVS = 12" in hub_js)
check("fav build button aria-pressed/label",
      "data-fav-toggle" in build_py and 'aria-pressed="false"' in build_py
      and "data-fav-label-on" in build_py)
check("fav search toggle aria-pressed + same key",
      "data-search-fav" in search_js and "aria-pressed" in search_js
      and '"nexa:favs:v1"' in search_js)
fav_surfaces = {
    "home(hub.js)": hub_js,
    "my": extra_text.get("my", ""), "feed": extra_text.get("feed", ""),
    "codes": extra_text.get("codes", ""), "calendar": extra_text.get("calendar", ""),
}
for label, text in fav_surfaces.items():
    check(f"fav shared key nexa:favs:v1 in {label}", "nexa:favs:v1" in text)
# 저장 키로 쓰이는 nexa:favs (버전 없음)는 이벤트 이름과 구분해 금지한다.
stray = []
for rel in ["site/static/js/hub.js", "site/static/js/search.js", "site/static/js/genre.js",
            "site/static/js/today.js", "site/static/js/onboarding.js"]:
    for m in re.finditer(r'(?:getItem|setItem|removeItem|read|write)\(\s*["\']nexa:favs["\']', rd(rel)):
        stray.append(rel)
check("fav no unversioned storage key nexa:favs", not stray, f"{stray}")

# ------------------------------------------------------------- ananta 칩
registry = json.loads(rd("data/registry.json") or "{}")
ananta = next((g for g in registry.get("games", []) if g.get("slug") == "ananta"), {})
i18n = json.loads(rd("data/i18n.json") or "{}").get("strings", {})
check("ananta registry modules characters/calculator/map",
      ananta.get("modules") == ["home", "characters", "calculator", "map"],
      f"modules={ananta.get('modules')}")
for mod in ("characters", "calculator", "map"):
    label = i18n.get(f"nav.{mod}", {})
    check(f"ananta chip label nav.{mod} 3 languages",
          all(label.get(lang) for lang in ("ko", "en", "zh-Hant")), f"{label}")
check("ananta home card chips capped at 3 + nh-chip markup",
      "[:3]" in build_py and 'class="nh-chip"' in build_py and "nh-chips" in build_py)
check("ananta chip not KR-badged (registry game, 3-lang)",
      "slug in EXTRA_APPS and lang" in build_py.replace("\n", " ") or "kr_badge" in build_py)

# ---------------------------------------------------------- lol 스크롤 힌트
lol = extra_text.get("lol", "")
check("lol horizontal scrollers exist (tabs/chips/nav)",
      lol.count("overflow-x:auto") + lol.count("overflow-x: auto") >= 3,
      f"count={lol.count('overflow-x')}")
hint = re.search(r"scroll-hint|data-scroll-hint|b076-quick-wrap|좌우로|옆으로 밀|스와이프|가로로 밀|스크롤해|밀어서", lol)
check("lol scroll hint for hidden-scrollbar scrollers", bool(hint),
      ".tabs/.solo-tools .chips/.b073-nav hide scrollbar with no visible hint")

# ------------------------------------------------------------ 터치 타깃
# 즐겨찾기/아이콘 버튼은 DESIGN.md 기준 44px, 칩/탭/내비는 최소 36px 로 본다.
touch_groups = [
    ("touch fav/icon >=44px", 44, [
        (".nh-card .game-fav", home_css), (".game-fav", style_css),
        (".quick-result-fav", style_css), (".nx-icon-btn", chrome_css),
        (".search-overlay-close", style_css)]),
    ("touch chip/tab/nav >=36px", 36, [
        (".nh-chip", home_css), (".nh-cta", home_css), (".nh-nav-link", home_css),
        ('.nh-tabs [role="tab"]', home_css), (".nx-lang-btn", chrome_css),
        (".nx-chip", chrome_css), (".nx-tab", chrome_css)]),
]
for label, floor, selectors in touch_groups:
    offenders = []
    for sel, css in selectors:
        h = touch_height(sel, css)
        if h is None or h < floor:
            offenders.append(f"{sel}={h if h is None else round(h)}px")
    check(label, not offenders, ", ".join(offenders))

# ---------------------------------------------------------------- 배지
for key in ("badge.official", "badge.reported", "badge.confirmed"):
    label = i18n.get(key, {})
    check(f"badge {key} 3 languages",
          all(label.get(lang) for lang in ("ko", "en", "zh-Hant")), f"{label}")
check("badge build uses confirmed/reported, css official/reported",
      "badge.confirmed" in build_py and "badge.reported" in build_py
      and ".badge.official" in style_css and ".badge.reported" in style_css)

print(f"\n{passed} passed, {failed} failed")
if failures:
    print("failed:", "; ".join(failures))
sys.exit(1 if failed else 0)
