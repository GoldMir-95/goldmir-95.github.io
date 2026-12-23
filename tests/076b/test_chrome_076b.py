"""Sprint1 B — 공통 Header/Drawer/언어전환/Footer 계약 (빌드 후 dist 기준).

실행: python3 scripts/build.py --clean && python3 tests/076b/test_chrome_076b.py
리다이렉트 스텁(루트·게임 바로가기, noindex)은 헤더가 없는 것이 정상이라 제외합니다.
"""
import pathlib, re, sys

root = pathlib.Path(__file__).resolve().parents[2]
dist = root / "dist"
fails = []

def ck(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

pages = [p for p in sorted(dist.rglob("index.html"))
         if "<header" in p.read_text(encoding="utf-8", errors="ignore")]
ck("헤더 있는 페이지 존재", len(pages) > 100)
for p in pages:
    rel = str(p.relative_to(dist))
    s = p.read_text(encoding="utf-8", errors="ignore")
    slug = {"ko": "ko", "en": "en", "zh-hant": "zh-hant"}.get(rel.split("/")[0], "ko")
    foot = re.search(r"<footer.*?</footer>", s, re.S)
    ok = (
        "data-nx-header" in s
        and s.count("data-nx-lang-btn") == 1
        and s.count("data-nx-nav-toggle") == 1
        and 'class="nx-games"' in s
        and "data-nx-footer" in s
        and "chrome.js" in s and "nexa-chrome.css" in s
        and foot is not None
        and all(f"/{slug}/{x}/" in foot.group(0)
                for x in ("guides", "about", "contact", "privacy", "terms"))
    )
    if not ok:
        ck(f"공통 크롬 {rel}", False)
ck("전 페이지 공통 크롬(위 FAIL 없으면 통과)", not fails)

lol = (dist / "lol/index.html").read_text(encoding="utf-8")
lang = re.search(r'<div class="nx-lang".*?</div>', lol, re.S)
ck("/lol/ 언어 전환기 존재", lang is not None)
ck("/lol/ 언어 주소 규칙(ko 유지·타 언어 홈)",
   lang is not None and re.findall(r'href="([^"]*)" hreflang="([^"]*)"', lang.group(0))
   == [("/lol/", "ko"), ("/en/", "en"), ("/zh-hant/", "zh-Hant")])

home = (dist / "ko/index.html").read_text(encoding="utf-8")
ck("홈 핵심 메뉴 3개 유지", home.count('class="nh-nav-link') == 3)
ck("홈 모바일 드로어 존재", home.count("data-nx-nav-toggle") == 1
   and 'class="nx-games"' in home)

css = (root / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")
ck("CSS 계약 섹션·터치 44px", "Sprint1 B" in css and ".nx-lang-btn { min-width: 44px" in css)
js = (root / "site/static/js/chrome.js").read_text(encoding="utf-8")
ck("chrome.js 드로어/언어 키보드 계약", "drawerMq" in js and "ArrowDown" in js)

sys.exit(1 if fails else 0)
