#!/usr/bin/env python3
"""076-D: /ko/ananta/ 제목 잘림·Android 칩 누락, /lol/ 빠른 이동 스크롤 힌트.

- Android 근거: data/games/ananta/game_meta.json platforms 에 android 항목 존재.
  칩 누락 원인은 build.py _strip_chips 의 platforms[:4] 슬라이스였다.
- 제목 잘림: 900px 이하 .nx-strip-inner 1fr(min-content) 그리드 + 칩 줄 폭.
- LoL 빠른 이동: 스크롤바 숨김 상태라 오른쪽 칩이 잘려 보이던 것에
  페이드+화살표 힌트, 칩 터치 타깃 44px 유지.
빌드 후 dist 기준으로 확인한다 (build --clean 먼저 실행).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
fails = []


def ck(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# 1) Android 칩 근거와 렌더링
meta = json.loads((ROOT / "data/games/ananta/game_meta.json").read_text())
labels = [p["label"] for p in meta["platforms"]]
ck("ananta 데이터에 Android 플랫폼 근거 존재", "Android" in labels)

build_py = (ROOT / "scripts/build.py").read_text()
ck("build.py 플랫폼 칩 4개 슬라이스 제거", 'meta.get("platforms", [])[:4]' not in build_py)

for lang in ("ko", "en", "zh-hant"):
    html = (ROOT / f"dist/{lang}/ananta/index.html").read_text()
    m = re.search(r'<ul class="nx-strip-art">(.*?)</ul>', html, re.S)
    chips = re.findall(r"<li><b>([^<]+)</b>([^<]+)</li>", m.group(1)) if m else []
    chip_labels = [c[1] for c in chips]
    ck(f"{lang} ananta 칩에 플랫폼 전부 표시 {chip_labels}",
       all(lbl in chip_labels for lbl in labels))

# 2) 제목 잘림 CSS
chrome = (ROOT / "site/static/css/nexa-chrome.css").read_text()
block = chrome[chrome.index("076-D 게임 허브"):]
ck("900px 이하 strip 그리드 minmax(0,1fr)",
   "grid-template-columns: minmax(0, 1fr)" in block)
ck("strip 제목 컬럼 min-width:0", ".nx-strip-inner > div { min-width: 0; }" in block)
ck("strip 칩 줄바꿈+폭 상한", "flex-wrap: wrap" in block and "max-width: 420px" in block)
ck("strip 제목 overflow-wrap", "overflow-wrap: break-word" in block)

# 3) LoL 빠른 이동 힌트 + 터치 44px
lol = (ROOT / "site/extra/lol/index.html").read_text()
ck("lol 빠른 이동 래퍼+힌트 CSS", "b076-quick-wrap" in lol and "linear-gradient(90deg,transparent,var(--bg)" in lol)
ck("lol 빠른 이동 래퍼 마크업",
   '<div class="b076-quick-wrap">\n      <nav class="b073-nav" data-073b="quick-nav"' in lol)
css073 = lol[lol.index("073-B:"):lol.index("</style>", lol.index("073-B:"))]
ck("lol 빠른 이동 칩 터치 44px(높이+너비)",
   "min-height:44px" in css073 and "min-width:44px" in css073)
sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)px", css073)]
ck("lol 신규 CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)

dist_lol = (ROOT / "dist/lol/index.html").read_text()
ck("dist lol 빠른 이동 힌트 반영", "b076-quick-wrap" in dist_lol)

print("FAILURES:", fails if fails else "none")
sys.exit(1 if fails else 0)
