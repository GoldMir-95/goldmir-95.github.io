#!/usr/bin/env python3
"""064-E 가이드 허브 10곳 '시간 없을 때 · 10분 루틴' 카드 검증 (오프라인)."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
HUBS = ["wuwa","genshin","starrail","maplestory","sts2","tft","lol","pokemon","arc-raiders","silver-palace"]
fails = []
for slug in HUBS:
    html = (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")
    if html.count('data-064e="ten-min"') != 1:
        fails.append(f"{slug}: 064-E 마커 {html.count(chr(34)+'064e')}개")
        continue
    i = html.find('data-064e="ten-min"')
    seg = html[i:i+2600]
    for needle in ("시간 없을 때 · 10분 루틴", "이것만 하고 끄기", "1분 ·", "5분 ·", "남은 시간 ·"):
        if needle not in seg:
            fails.append(f"{slug}: 누락 {needle}")
    # 가이드 패널 내부: 실수 카드 뒤, 다음 패널/가이드 그리드 앞
    mistakes = html.find("자주 하는 실수 · 막혔을 때")
    if not (0 < mistakes < i):
        fails.append(f"{slug}: 실수 카드 뒤가 아님")
    if slug == "arc-raiders" and 'href="#guide-ten-min"' not in html:
        fails.append("arc-raiders: 목차 링크 누락")
    # div 균형 (전체 파일)
    if html.count("<div") != html.count("</div>"):
        fails.append(f"{slug}: div 불균형 {html.count('<div')} vs {html.count('</div>')}")
if fails:
    print("\n".join(fails)); sys.exit(1)
print("064-E 10 hubs OK")
