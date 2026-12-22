#!/usr/bin/env python3
"""078 UX 종합 개선 — 정적·단위 검증 (빌드 후 실행).

- /codes/: 상단 ‘다음 미사용 1탭 액션 바’(#co-next), ‘미사용만’ 토글(#co-unused-toggle),
  공식 교환 복귀 배너(#co-return), 모바일 390px 필터 칩 가로 스크롤·44px 터치 타깃
- 게임 허브(원신·스타레일·명조·실버 팰리스): nexa-shared-data.js 로드 + NEXA_CODES.redeemUrl 재사용
  · 자동입력 지원 게임 ‘바로 교환 ↗’, 미지원 게임(명조) ‘복사 후 열기’ + 가짜 ?code= 없음
  · 실버 팰리스는 만료 시(data-coupon-redeem) 딥링크를 숨김
- /calendar/: nextActionMs 정렬·eventCountdownText(유형별 만료/마감/종료/시작)·‘남은 일정’ 용어
- /my/: #codes-helper(항상 보이는 집계 기준 1줄)·동적 점검 시각(NEXA_CODES.verifiedAt)
- /ko/about/ · /en/about/ · /zh-hant/about/: 14개 타이틀 기준 최신화(구버전 ‘아난타만 데이터’ 제거)
- 077 계약 보존: class="redeem-link" 템플릿 1개·토스트 1클릭 사용 완료/되돌리기 유지
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SRC = ROOT / "site" / "extra"

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


codes = (DIST / "codes" / "index.html").read_text(encoding="utf-8")
codes_src = (SRC / "codes" / "index.html").read_text(encoding="utf-8")

# --- /codes/ 078 UX ---------------------------------------------------------
check("codes: next-bar container", 'id="co-next"' in codes and "renderNextBar" in codes)
check("codes: next-bar template uses data-next-bar", 'data-next-bar="1"' in codes)
check("codes: next-bar label '다음 미사용'", "다음 미사용" in codes)
check("codes: all-used empty copy", "모두 사용 완료!" in codes)
check("codes: unused-only toggle", 'id="co-unused-toggle"' in codes and "미사용만" in codes and "unusedOnly" in codes)
check("codes: unused-only persisted key", "nexa:codes:unusedonly" in codes)
check("codes: used cards sorted to bottom", "var ua = isUsedId(a) ? 1 : 0, ub = isUsedId(b) ? 1 : 0;" in codes)
check("codes: used-only hide via matchesUnused", "matchesUnused" in codes)
check("codes: return banner element", 'id="co-return"' in codes and "방금 연" in codes and "사용 완료할까요?" in codes)
check("codes: return banner buttons", 'id="co-return-used"' in codes and 'id="co-return-close"' in codes)
check("codes: return banner session key", "nexa:codes:pending" in codes)
check("codes: redeem click records pending + advances bar",
      "state.lastOpenedId = id;" in codes and "savePending({" in codes)
check("codes: mobile chips horizontal scroll + 44px",
      ".co-chips {" in codes and "overflow-x: auto;" in codes and "min-height: 44px;" in codes)
check("codes: next-bar link reuses redeem attributes",
      'class="co-next-go"' in codes and 'data-redeem-code="' in codes and 'data-redeem-id="' in codes)
check("codes: 077 single redeem-link template kept", codes.count('class="redeem-link"') == 1)
check("codes: 077 toast action kept", "data-toast-used" in codes and "data-toast-undo" in codes)
check("codes: source and dist codes page aligned", codes_src.count("co-next") == codes.count("co-next"))

# --- game hubs --------------------------------------------------------------
hubs = {
    "genshin": ("genshin", "gi-redeem", True),
    "starrail": ("starrail", "sr-redeem", True),
    "wuwa": ("wuwa", "wu-redeem", False),
}
for slug, (game, cls, auto) in hubs.items():
    h = (DIST / slug / "index.html").read_text(encoding="utf-8")
    check(f"{slug}: loads nexa-shared-data.js", "assets/js/nexa-shared-data.js" in h)
    check(f"{slug}: uses NEXA_CODES.redeemUrl", "NEXA_CODES" in h and "C.redeemUrl(" in h and f'"{game}"' in h)
    check(f"{slug}: hub redeem link class {cls}", cls in h and "data-hub-redeem" in h)
    if auto:
        check(f"{slug}: auto label '바로 교환 ↗' + ?code=",
              "바로 교환 ↗" in h and "?code=" in h)
    else:
        check(f"{slug}: manual label '복사 후 열기' + no fake ?code=",
              "복사 후 열기" in h and "?code=" not in h.split("function hubRedeemUrl")[1][:500])

silver = (DIST / "silver-palace" / "index.html").read_text(encoding="utf-8")
check("silver: loads nexa-shared-data.js", "assets/js/nexa-shared-data.js" in silver)
check("silver: uses redeemUrl('silver', ...)", 'redeemUrl("silver"' in silver)
check("silver: coupon redeem links added", silver.count("data-coupon-redeem") >= 4 and "바로 교환 ↗" in silver)
check("silver: expired hides coupon redeem link",
      'card.querySelectorAll("[data-coupon-redeem]")' in silver and 'a.style.display = "none"' in silver)

# --- calendar ---------------------------------------------------------------
cal = (DIST / "calendar" / "index.html").read_text(encoding="utf-8")
check("calendar: nextActionMs sorter", "function nextActionMs" in cal and "nextActionMs(a) - nextActionMs(b)" in cal)
check("calendar: eventCountdownText type nouns", "function eventCountdownText" in cal and '"만료"' in cal and '"마감"' in cal and '"시작"' in cal)
check("calendar: keeps legacy 종료 D-n/오늘 종료", 'return ed === 0 ? "오늘 종료"' in cal and '"종료 D-" + ed' in cal)
check("calendar: next rail direction label", "· 진행 중" in cal or "firstKind" in cal)
check("calendar: range label 남은 일정", "남은 일정 <small" in cal and "남은 일정 " in cal)
check("calendar: game filter 전체 게임 + past-inclusive title", "전체 게임 <small>" in cal and "지난 일정 포함 " in cal)
check("calendar: og description 게임 8종", 'content="게임 8종의' in cal)
check("calendar: upcoming debug hook", "upcoming: function ()" in cal)

# --- my ---------------------------------------------------------------------
my = (DIST / "my" / "index.html").read_text(encoding="utf-8")
check("my: codes-helper always visible", 'id="codes-helper"' in my and "집계 기준:" in my)
check("my: dynamic verified timestamp elements", 'id="my-verified-at"' in my and 'id="codes-verified-at"' in my and 'id="foot-verified-at"' in my)
check("my: renderVerifiedAt uses NEXA verifiedAt", "function renderVerifiedAt" in my and "CODES_VERIFIED_AT" in my)
check("my: stale 2026-12-17 09:20 removed", "2026-12-17 09:20" not in my and "2026-12-17 09:20" not in my)
check("my: helper before details", my.index('id="codes-helper"') < my.index('<summary>코드 상태 · 집계 기준</summary>'))

# --- about (3 languages) ----------------------------------------------------
for lang, needle, old in (
    ("ko", "14개 게임 타이틀", "지금은 아난타(ANANTA)의 데이터가 채워져 있고"),
    ("en", "14 game titles", "ANANTA currently has live data"),
    ("zh-hant", "14 款遊戲", "目前《無限大》已填入資料"),
):
    ab = (DIST / lang / "about" / "index.html").read_text(encoding="utf-8")
    check(f"about/{lang}: current 14-title copy", needle in ab and old not in ab)
    check(f"about/{lang}: mentions shared tools", ("리딤 코드" if lang == "ko" else ("Redeem Code Center" if lang == "en" else "兌換碼")) in ab)
    check(f"about/{lang}: not stale 3-game copy", "팰월드 모바일과 PUBG: DED.NET은 출시 전 확인된 정보만" not in ab and "Palworld Mobile and PUBG: DED.NET collect only" not in ab)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
