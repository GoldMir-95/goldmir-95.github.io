#!/usr/bin/env python3
"""114-B 통합 후보 점프 칩·복사/공유 정합성 회귀 (정적 감사)."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
fails = []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok: fails.append(name)
css = (ROOT/"site/static/css/style.css").read_text()
hub = (ROOT/"site/static/js/hub.js").read_text()
app = (ROOT/"site/static/js/app.js").read_text()
tool = (ROOT/"site/static/js/tool-pages.js").read_text()
check("hub aria-current=location (도구 칩과 정합)", 'setAttribute("aria-current", "location")' in hub and '"aria-current", "true"' not in hub)
check("tool aria-current=location 유지", 'setAttribute("aria-current", "location")' in tool)
chip = css.split(".hub-jump-chip {")[1][:400]
check("hub-jump-chip 터치 44px", "min-height: 44px" in chip and "inline-flex" in chip)
check("nh-jump scroll-padding", "scroll-padding-inline: 1rem" in css)
check("guide-toc scroll-padding", "scroll-padding-inline: 4px" in css)
check("guide-toc is-current 스타일", ".guide-toc a.is-current" in css)
check("app.js 가이드 스크롤스파이", ".guide-toc a[href^='#']" in app and "IntersectionObserver" in app)
dist = ROOT/"dist"
if dist.exists():
    home = (dist/"ko/index.html").read_text(errors="ignore")
    m = re.search(r'class="nh-jump".*?</nav>', home, re.S)
    hrefs = re.findall(r'href="#([^"]+)"', m.group(0)) if m else []
    check("홈 nh-jump 앵커 실재", bool(hrefs) and all(f'id="{h}"' in home for h in hrefs))
    tools = [p for p in dist.glob("*/*/index.html") if "data-tool-content" in p.read_text(errors="ignore")]
    check("독립 도구 15종", len(tools) == 15)
    ok = True
    for p in tools:
        t = p.read_text(errors="ignore")
        if len(re.findall(r"<h2", t)) < 3 or "tc-result" not in t: ok = False
    check("도구 15종 점프(h2>=3)·복사공유(tc-result) 전제 충족", ok)
    for slug in ["lol-aram-mayhem-augment-guide","maplestory-weekly-boss-crystal-guide","genshin-starrail-wuwa-stamina-routine-guide"]:
        t = (dist/f"ko/guides/{slug}/index.html").read_text(errors="ignore")
        toc = re.findall(r'guide-toc.*?</aside>', t, re.S)
        links = re.findall(r'href="#([^"]+)"', toc[0]) if toc else []
        check(f"가이드 {slug} 목차 앵커 실재", bool(links) and all(f'id="{h}"' in t for h in links))
else:
    print("SKIP dist 없음")
print(f"\n[114-B] {'FAIL '+str(len(fails)) if fails else 'all passed'}")
sys.exit(1 if fails else 0)
