#!/usr/bin/env python3
"""062-D: 가이드 '자주 하는 실수 · 막혔을 때' 카드가 6허브 가이드 패널 안에 1개씩 있는지 검증."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
GAMES = ["wuwa", "genshin", "starrail", "maplestory", "sts2", "tft"]
fails = []

for g in GAMES:
    s = (ROOT / "site/extra" / g / "index.html").read_text(encoding="utf-8")
    marker = "<!-- 062-D 자주 하는 실수"
    if s.count(marker) != 1:
        fails.append(f"{g}: marker count {s.count(marker)}")
        continue
    start = max(s.find('id="panel-guide"'), s.find('id="view-guide"'))
    end = s.index("</section>", start)
    pos = s.index(marker)
    if not (start < pos < end):
        fails.append(f"{g}: card outside guide panel")
    nxt = s.find("<!-- 064-E", pos)  # 064-E 10분 루틴 카드 앞까지가 실수 카드 구간
    card = s[pos:min(end, nxt) if nxt > pos else end]
    if "<h2>자주 하는 실수 · 막혔을 때</h2>" not in card:
        fails.append(f"{g}: h2 missing")
    items = card.count("<tr><td><strong>") + card.count('<div class="tip"><b>') \
        + card.count('<div class="st-tip"><b>') + card.count('<div class="gd-tip"><b>')
    if items != 4:
        fails.append(f"{g}: symptom items {items} != 4")
    if "실수 점검" not in s[start:pos]:
        fails.append(f"{g}: guide header does not mention 실수 점검")
    # 카드 내부 태그 균형 (div)
    if card.count("<div") != card.count("</div>"):
        fails.append(f"{g}: div imbalance {card.count('<div')} vs {card.count('</div>')}")

if fails:
    print("FAIL"); [print(" -", f) for f in fails]; sys.exit(1)
print(f"062-D guide mistakes: {len(GAMES)} hubs OK")
