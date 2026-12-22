#!/usr/bin/env python3
"""085-A /codes/ 알약·중복 대수술 — 정적 검증 (빌드 후 실행).

- 카운트 1곳 통합: 히어로 KPI(.nx-kpis)·게임별 strip-art(.nx-strip-art)·목록 미터(.co-meter) 제거,
  단일 요약 바(#co-summary)에 #kpi-active / #kpi-unused / #kpi-soon / 점검 시각
- 헤더 칩(#live-chip)은 범위 필터가 켜졌을 때만 표시(renderKpi가 hidden 관리)
- 카드: 상단 gtag·co-badge 2알약 + dday는 플레인 텍스트, co-fresh 1줄 메타(src-tag 2조각 + 기준일),
  co-foot 3액션 유지(사용 완료 · 만료됨 · 바로 교환) — 077~083 계약 보존
- 접힌 details 2개 → 히어로 1개로 통합(#state-counts 포함)
- 레이아웃: 요약 바에 h2 병합, 도구 막대 2행(칩 가로 스크롤 + 미사용만·검색)
- 타입 하한: 085-A 규칙에 12px 미만 폰트 없음
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = (ROOT / "site" / "extra" / "codes" / "index.html").read_text(encoding="utf-8")
DIST = (ROOT / "dist" / "codes" / "index.html").read_text(encoding="utf-8")

passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


# --- 1. 카운트 1곳 통합 ------------------------------------------------------
check("hero KPI block (.nx-kpis) removed", "nx-kpis" not in SRC.split("</style>")[1])
check("game strip-art (.nx-strip-art) removed", "nx-strip-art" not in SRC.split("</style>")[1])
check("list meter block removed", 'class="nx-meter co-meter"' not in SRC and 'id="meter-txt"' not in SRC)
check("single summary bar #co-summary", 'id="co-summary"' in SRC and SRC.count('id="co-summary"') == 1)
check("summary bar holds kpi-active/unused/soon", all(k in SRC for k in ('id="kpi-active"', 'id="kpi-unused"', 'id="kpi-soon"')))
check("hero eyebrow + tabbar meta removed", "nx-eyebrow" not in SRC.split("</style>")[1] and 'class="nx-tabbar-meta' not in SRC)
check("live-chip hidden by default and managed in renderKpi",
      'id="live-chip" hidden' in SRC and "liveChip.hidden = !scopedNow;" in SRC)
check("active-count only shows scope/search (old count sentence gone)",
      'prefix + "활성 "' not in SRC and 'VERIFIED_AT + " 확인"' not in SRC and "검색 결과 \" + activeCardCount(t)" in SRC)
check("renderMeter no longer writes meter-txt", 'document.getElementById("meter-txt")' not in SRC)
check("art-* loop guarded", 'var artEl = document.getElementById("art-" + g);' in SRC)

# --- 2. 카드 알약 압축 --------------------------------------------------------
check("dday styled as plain text (no border/bg)", ".co .co-top .dday {\n    border: 0; background: none; padding: 0; border-radius: 0;" in SRC)
check("dead-expired action de-pilled (subtle underlined)",
      ".co .co-foot .co-expired-btn {\n    border: 0; background: transparent;" in SRC
      and "text-decoration: underline;" in SRC)
check("redeem-link is rectangular CTA (radius 10px)", ".co .co-foot .redeem-link {\n    display: inline-flex; align-items: center; min-height: 44px;\n    border-radius: 10px;" in SRC)
check("src-tag split into two inner spans (date + rest)",
      "function srcTagInner(text)" in SRC and "co-src-a" in SRC and "co-src-b" in SRC)
check("unknown expiry no longer repeats dday text in src-tag", 'info.tier === "unknown" ? "만료일 미공지"' in SRC)
check("next bar meta compact helper", "function whenShort(c, info)" in SRC and "co-next-what" in SRC)
check("co-next-label template renamed (not a badge class)", 'class="co-next-label"' not in SRC and 'class="co-next-cap"' in SRC)

# --- 3. details 통합 · 레이아웃 ------------------------------------------------
hero = SRC.split('<section class="nx-strip codes-hero">')[1].split("</section>")[0]
check("hero holds one merged details with state-counts", hero.count('<details class="co-more">') == 1 and 'id="state-counts"' in hero)
check("list-box details removed", '<summary>자세히 · 상태·만료·집계 기준</summary>' not in SRC)
check("summary bar merges h2 + toolbar-row exists",
      '<h2 class="co-sum-h">리딤 코드</h2>' in SRC and 'class="co-toolbar-row"' in SRC)
check("lede clamp released in codes css",
      "section.nx-strip.codes-hero .nx-lede {\n    display: block; -webkit-line-clamp: unset;" in SRC)

# --- 4. 타입 하한 -------------------------------------------------------------
block = SRC.split("/* ===== 085-A")[1].split("</style>")[0]
small = re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", block)
check("085-A block has no font-size below 12px", bool(small) and min(float(x) for x in small) >= 12)

# --- 5. 보존 계약 -------------------------------------------------------------
check("077 single redeem-link template kept", SRC.count('class="redeem-link"') == 1)
check("077/078/079/083 hooks kept",
      all(k in SRC for k in ('id="co-next"', 'id="co-unused-toggle"', 'id="co-return"', 'id="co-top"',
                             "nexa:codes:reportedExpired", "data-mark-expired=", "redeemCodeParam", "readGameParam")))
check("source and dist aligned", SRC.count("085-A") == DIST.count("085-A") and 'id="co-summary"' in DIST)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
