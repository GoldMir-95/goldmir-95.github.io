#!/usr/bin/env python3
"""117-B 홈 고정 게임·최근 도구 칩 모바일 접근성/가독성 회귀."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
css = (ROOT/"site/static/css/nexa-home-dark.css").read_text()
tool_css = (ROOT/"site/static/css/tool-pages.css").read_text()
hub = (ROOT/"site/static/js/hub.js").read_text()
build = (ROOT/"scripts/build.py").read_text()
fails=[]
def check(n,ok):
    print(("PASS " if ok else "FAIL ")+n)
    if not ok: fails.append(n)
check("즐겨찾기 키 보존", 'var FAV_KEY = "nexa:favs:v1";' in hub)
check("고정 섹션 제거 라벨 템플릿", "data-label-remove-aria" in build and "hub.fav.remove_label" in build)
check("renderPinned 라벨 사용", 'section.getAttribute("data-label-remove-aria")' in hub)
check("제거 버튼 44x44", "width: 44px; height: 44px" in css.split(".nh-pinned-remove {")[1][:300])
check("링크 우측 여백 46px", "padding: 6px 46px 6px 6px" in css)
check("고정 이름 13.5px", "font-size: 13.5px" in css)
check("제거 버튼 focus-visible", ".nh-pinned-remove:focus-visible" in css)
check("고정 목록 scroll-padding", "scroll-padding-inline: 2px" in css)
check("최근 도구 칩 가독성", "font-size: .95em; line-height: 1.35" in tool_css)
check("최근 도구 칩 44px 유지", "min-height: 44px" in tool_css.split(".tc-recent a {")[1][:200])
dist = ROOT/"dist"
if dist.exists():
    home = (dist/"ko/index.html").read_text(errors="ignore")
    check("dist 홈 고정 섹션 라벨", "data-label-remove-aria" in home and "내 게임에서 제거" in home)
else:
    print("SKIP dist 없음")
print(f"\n[117-B] {'FAIL '+str(len(fails)) if fails else 'all passed'}")
sys.exit(1 if fails else 0)
