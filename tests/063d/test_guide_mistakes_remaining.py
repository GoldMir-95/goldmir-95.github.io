#!/usr/bin/env python3
"""063-D: 062-D에서 빠진 4허브 가이드에 '자주 하는 실수' 카드 1개·4항목·출처가 있는지 검증."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
# game -> (guide panel id, item marker, source marker after card start)
GAMES = {
 "lol": ("view-guide", '<div class="gd-tip"><b>', 'class="gd-src">출처 —'),
 "pokemon": ("view-guide", '<div class="gd-tip"><b>', 'class="gd-src">출처 —'),
 "arc-raiders": ("view-guide", "<li><strong>", "출처 —"),
 "silver-palace": ("tab-guides", '<div class="sp-gtip"><b>', 'class="sp-gsrc">출처 —'),
}
fails=[]
for g,(panel,item,src) in GAMES.items():
    s=(ROOT/"site/extra"/g/"index.html").read_text(encoding="utf-8")
    marker="<!-- 063-D 자주 하는 실수"
    if s.count(marker)!=1: fails.append(f"{g}: marker {s.count(marker)}"); continue
    start=s.find(f'id="{panel}"'); pos=s.index(marker)
    if not (0<=start<pos): fails.append(f"{g}: card outside guide panel")
    if "실수 점검" not in s[start:pos]: fails.append(f"{g}: header lacks 실수 점검")
    # 카드 구간: 다음 섹션/가이드 그리드 전까지
    ends=[i for i in (s.find("</section>",pos), s.find('<div class="guide-grid"',pos), s.find("<!-- 064-E",pos)) if i>pos]  # 064-E 카드 앞까지
    end=min(ends) if ends else len(s)
    card=s[pos:end]
    if "자주 하는 실수 · 막혔을 때" not in card: fails.append(f"{g}: title missing")
    if card.count(item)!=4: fails.append(f"{g}: items {card.count(item)} != 4")
    if src not in card: fails.append(f"{g}: source missing in card")
    if card.count("<div")!=card.count("</div>"): fails.append(f"{g}: div imbalance")
if fails:
    print("FAIL"); [print(" -",f) for f in fails]; sys.exit(1)
print(f"063-D guide mistakes remaining: {len(GAMES)} hubs OK")
