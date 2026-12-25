#!/usr/bin/env python3
"""104-B 홈 4섹션 압축 회귀 — build 후 dist 기준."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
fails = []
def check(name, ok):
    print(("OK " if ok else "FAIL ") + name)
    if not ok: fails.append(name)
for code, pinned, games in (("ko","내 고정 게임","게임"),("en","My pinned games","Games"),("zh-hant","我的固定遊戲","遊戲")):
    h = (ROOT/"dist"/code/"index.html").read_text(encoding="utf-8")
    secs = re.findall(r'class="nh-sec (nh-[a-z]+)"', h)
    check(f"{code} 4섹션 순서", secs == ["nh-pinned","nh-games","nh-tools","nh-guides"])
    # 117-B(PR #206) 이후 data-pinned-section 태그에 data-label-remove-aria 속성이 추가돼
    # 'data-pinned-section hidden' 연속 문자열은 깨진다 — 태그 안에 두 속성/플래그가 모두 있는지로 판정
    pinned_sec = re.search(r'<section[^>]*data-pinned-section[^>]*>', h)
    check(f"{code} 고정 섹션 최상단·기본 숨김", bool(pinned_sec) and " hidden" in pinned_sec.group(0) and pinned in h)
    check(f"{code} 도구6·가이드4", h.count('class="nh-tool"')==6 and h.count('class="nh-guide"')==4)
    check(f"{code} 배지·타일 제거", all(x not in h for x in ("nh-cover-monogram","nh-soon","nh-tool--codes")))
    check(f"{code} 플랫폼 도구 4종 카드 없음", all(f'data-slug="{s}"' not in h for s in ("codes","calendar","my","feed")))
    check(f"{code} 56px 헤더 마크업", 'class="nx-top nh-top"' in h)
css = (ROOT/"site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")
check("헤더 56px", "height: 56px" in css)
check("모바일 탭 가로스크롤 없음", ".nh-tabs { overflow-x: visible; }" in css)
check("고정 칩 가로 스크롤 격리", ".nh-pinned-list" in css and "overflow-x: auto" in css)
js = (ROOT/"site/static/js/hub.js").read_text(encoding="utf-8")
check("hub.js 고정 렌더·키 유지", "renderPinned" in js and 'nexa:favs:v1' in js)
print(f"{'FAIL '+str(len(fails)) if fails else 'ALL OK'}")
sys.exit(1 if fails else 0)
