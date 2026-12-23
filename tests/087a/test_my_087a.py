#!/usr/bin/env python3
"""087-A /my/ 5탭·12px 하한·중복 정리 — 정적 검증 (빌드 후 실행).

- 390px 5탭: 좁은 화면에서 탭 패딩만 줄이는 페이지 스코프 규칙(라벨 유지)
- GAME_ORDER: 도구(codes·calendar) 제거 → 게임 14개 · 라벨/상한 안내 일치
- 12px 하한: my/index.html 자체 CSS 에 12px 미만 font-size 없음 + 공용 크롬 11.5px 를 페이지 스코프로 12px 상향
- 중복 정리: 비서 요약 3줄 · 빈 상태 한 줄 · 상단 '내 게임' 타이틀 중복 제거 · 0% / 0/0 완료 반복 제거
- 보존: 080 reportedExpired · 079 44px · 086-B 모바일 H1/of-top 구조 · 068-E 개요 카드 위계
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = (ROOT / "site" / "extra" / "my" / "index.html").read_text(encoding="utf-8")
DIST = (ROOT / "dist" / "my" / "index.html").read_text(encoding="utf-8")
STYLE = SRC.split("<style>")[1].split("</style>")[0]

passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


# --- 1. 390px 5탭 ------------------------------------------------------------
check("좁은 화면 탭 규칙: 페이지 스코프(html[data-nxs-game=\"my\"] .nx-tabbar .nx-tab) · padding 7px 2px · 12px",
      'html[data-nxs-game="my"] .nx-tabbar .nx-tab {' in STYLE
      and "padding: 7px 2px; font-size: 12px;" in STYLE)
check("탭 5개 라벨 유지 (개요·오늘의 숙제·캐릭터·파티·쿠폰·일정·게임 비서)",
      all(s in SRC for s in ('id="tab-overview"', 'id="tab-tasks"', 'id="tab-roster"', 'id="tab-codes"', 'id="tab-advisor"'))
      and all(s in SRC for s in (">개요 ", ">오늘의 숙제 ", ">캐릭터·파티 ", ">쿠폰·일정 ", ">게임 비서 ")))
check("탭 카운터 small 12px 하한 규칙 유지", 'html[data-nxs-game="my"] .nx-tab small,' in STYLE)

# --- 2. GAME_ORDER 도구 혼입 제거 -------------------------------------------
gom = re.search(r"var GAME_ORDER = \[(.*?)\];", SRC, re.S)
order = re.findall(r'"([a-z0-9-]+)"', gom.group(1)) if gom else []
check("GAME_ORDER: 게임 14개만 (도구 codes·calendar·feed·my 없음)",
      len(order) == 14 and "codes" not in order and "calendar" not in order
      and "feed" not in order and "my" not in order)
check("게임 추가 라벨: 14개 · 최대 12개 안내 일치",
      'id="fav-add-head">게임 추가 · 제거 (14개 · 최대 12개)</p>' in SRC)
check("즐겨찾기 상한 표기 0 / 12 · MAX_FAVS 12 유지", "var MAX_FAVS = 12;" in SRC and 'id="fav-count">0 / 12<' in SRC)
check("추가 칩은 짧은 이름(gm.short) + 전체 이름은 title/aria-label", "esc(gm.short)" in SRC and 'esc(gm.name + " — " + chipTitle)' in SRC)
check("GAMES 의 도구 4종은 즐겨찾기 유효성(isKnownFavSlug)용으로만 유지",
      '"feed": { name: "업데이트 피드"' in SRC and '"my": { name: "MY NEXA"' in SRC)

# --- 3. 12px 하한 ------------------------------------------------------------
sizes = [float(x) for x in re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", STYLE)]
check(f"my 자체 CSS 최소 font-size ≥ 12px (최소 {min(sizes)}px, 11.5px {STYLE.count('11.5px')}개)",
      min(sizes) >= 12 and "11.5px" not in STYLE)
check("공용 크롬 11.5px 보조 글자 페이지 스코프 12px 상향",
      all(sel in STYLE for sel in ('html[data-nxs-game="my"] .nx-ch .nx-sp,', 'html[data-nxs-game="my"] .nx-ch small,',
                                   'html[data-nxs-game="my"] .nx-check-head,', 'html[data-nxs-game="my"] .nx-reset,',
                                   'html[data-nxs-game="my"] .nx-meter b,', 'html[data-nxs-game="my"] .nx-mega-count,'))
      and "font-size: 12px; }" in STYLE)
check("작은 <small> 상속 하한 (#codes-others-n 12px)", ".my-more-codes > summary small {" in STYLE
      and "font-size: 12px;" in STYLE.split(".my-more-codes > summary small {")[1].split("}")[0])

# --- 4. 중복·장문 정리 -------------------------------------------------------
check("비서 요약 3줄 목록 (.my-adv-lines li 3줄 · 점검·마감/숙제/초기화)",
      'class="my-adv-lines"' in SRC and STYLE.count(".my-adv-lines") >= 2
      and '>점검·마감</span>' in SRC and '>숙제</span>' in SRC and '>초기화</span>' in SRC)
adv = SRC[SRC.index("function advOverviewLine(snap)"):]
adv = adv[:adv.index("\n  }")]
check("advOverviewLine: 한 문단 join 제거 · 3개 li 반환",
      'top.join' not in adv and adv.count("<li>") == 3 and "my-adv-lines" in adv)
check("상단 빠른바 타이틀 중복 해소: '내 게임 바로가기' (본문 h2 '내 게임' 유지)",
      '<h2 id="of-mygames-title">내 게임 바로가기</h2>' in SRC and "<h2>내 게임</h2>" in SRC)
check("빈 상태 한 줄 압축: 즐겨찾기·최근 방문 문구",
      'id="fav-empty">즐겨찾기 없음 — 아래에서 ☆를 눌러 추가</p>' in SRC
      and 'id="recent-empty">최근 방문 기록 없음</p>' in SRC)
check(".my-empty 패딩 압축(8px 10px) · 선 왼쪽 정렬", "padding: 8px 10px;" in STYLE.split(".my-empty {")[1].split("}")[0]
      and ".my-empty { text-align: left; }" in STYLE)
check("0/0 완료 반복 제거: taskTotals.text 에 '진행률' 없음 · 0일 때 진행률 바 숨김",
      '"진행률 "' not in SRC.split("function taskTotals()")[1].split("function resolveChar")[0]
      and 'bars[bi].hidden = totals.total === 0;' in SRC and "0/0 완료" not in SRC)
check("숙제 없음 요약 한 줄", ': "켠 숙제 없음",' in SRC and '켠 숙제 없음' in SRC)
check("진행률 0% 반복: rail 은 0일 때 '—' · count2 비움",
      'setText("rail-pct", totals.total ? pct + "%" : "—");' in SRC
      and 'setText("rail-count2", totals.total ? totals.done + "/" + totals.total : "");' in SRC)
check("개요 이벤트 행: 날짜 meta 배지 제거 → sub 줄에 병합", '<span class="my-meta mono">' not in SRC
      and 'class="my-when mono"' in SRC)
check("개요 코드 행: '공식 확인' 배지 반복 제거(skipOfficial) · 코드센터 목록은 유지",
      'codeTagHtml(info, c, { skipOfficial: true })' in SRC and 'codeTagHtml(oinfo, oc)' in SRC)
check("D-day·런처 칩·버튼 알약 완화(my-dday radius 7px · launch radius 10px · my-btn radius 12px)",
      "padding: 1px 6px; border-radius: 7px;" in STYLE
      and ".my-launch-list a {\n    display: inline-flex; align-items: center; gap: 6px; padding: 5px 11px;\n    border-radius: 10px;" in STYLE
      and ".my-btn { border-radius: 12px; padding: 8px 15px; }" in STYLE)

# --- 5. 보존 계약 ------------------------------------------------------------
check("080 reportedExpired 동기화 훅 유지", 'codesReported: "nexa:codes:reportedExpired"' in SRC
      and "nexa:codes:reportedExpired" in SRC)
check("079 모바일 44px 터치 타깃 규칙 유지", ".my-launch-list a { min-height: 44px; padding: 8px 12px; }" in STYLE
      and "a.nx-reset { min-height: 44px; display: inline-flex; align-items: center; }" in STYLE)
check("086-B: MY HTML 에 :has(.of-empty) 규칙 없음(oneflow 전역 담당) · H1·of-top 구조 유지",
      ":has(.of-empty)" not in SRC and "<h1>내 <em>게임 대시보드</em></h1>" in SRC and 'id="of-top"' in SRC)
check("068-E 개요 카드 위계(h2 순서) 유지",
      re.findall(r"<h2>([^<]+)</h2>", SRC.split('id="panel-overview"')[1].split("<!-- ============================================================ 숙제 -->")[0])[:6]
      == ["오늘의 숙제", "개인화 게임 비서", "내 게임", "최근 방문", "쿠폰 · 일정", "바로 이동"])
check("of-mygames-title → of-today-title → of-scope 순서 유지",
      SRC.find('id="of-mygames-title"') < SRC.find('id="of-today-title"') < SRC.find('id="of-scope"'))
check("dist 반영: 087-A 블록 · GAME_ORDER 14개 · '내 게임 바로가기'",
      "087-A /my/ 정리" in DIST and "내 게임 바로가기" in DIST and '"sts2"];' in DIST)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
