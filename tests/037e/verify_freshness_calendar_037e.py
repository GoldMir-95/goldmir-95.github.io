#!/usr/bin/env python3
"""037-E ① 신선도 배지 — 캘린더(실제 인라인 스크립트, QuickJS) 검증.

    python3 tests/037e/verify_freshness_calendar_037e.py
    NEXA_ROOT=/workspace/work/037e-before python3 tests/037e/verify_freshness_calendar_037e.py  # 수정 전 실패 재현

확인 항목
  A. 모든 일정 데이터에 확인 시각(checked)이 있고, 12-20 재확인 6건·12-17 재확인 2건 외에는 12-16 10:00 기준
  B. 카드마다 ‘확인 …’ 기준일 배지가 표시됨
  C. 경과 기준: 코드 만료 일정 3일(72h) · 그 밖의 일정 7일(168h) — 경계 직전/직후
  D. 기준을 넘은 항목은 ‘확인 필요’ + 데이터에 있는 공식 URL만 공식 링크로 연결
  E. 공식 URL이 없는 항목은 ‘공식 링크 없음(확인 필요)’ — 링크를 지어내지 않음
  F. 지난 일정에는 ‘확인 필요’를 올리지 않음
  G. 이번 주 먼저 할 것·출처 목록·안내 문구에 기준일/기준 설명이 반영됨
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "036e"))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))
RECHECKED = {"g-quest", "t-patch"}
RECHECKED_1220 = {"s-code", "s-maint", "s-open", "w-maint", "w-open", "p-code"}
RECHECKED_1220_1450 = {"g-code2", "k-code"}


def ms(y: int, mo: int, d: int, h: int, mi: int = 0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def freshness(ctx):
    try:
        raw = ctx.eval("JSON.stringify(window.__NEXACAL__ && window.__NEXACAL__.getFreshness ? window.__NEXACAL__.getFreshness() : null)")
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def stale_of(fr, eid):
    for f in fr:
        if f.get("id") == eid:
            return f.get("stale")
    return None


def row_html(ctx, title_sub: str) -> str:
    """upcoming HTML에서 제목 조각이 들어간 li.ev 한 건을 통째로 돌려줍니다."""
    html = H.html_of(ctx, "upcoming")
    for m in re.finditer(r'<li class="ev[^"]*">(.*?)</li>', html, re.S):
        if title_sub in m.group(1):
            return m.group(0)
    return ""


def main() -> int:
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if not cond:
            line = msg + ((" — " + str(detail)) if detail else "")
            problems.append(line)
            print("FAIL " + line)
        else:
            print("PASS " + msg)

    # ------------------------------------------------------------ A/B/C/D/E/F
    ctx = H.calendar_ctx(ms(2026, 12, 20, 0, 2), {})
    fr = freshness(ctx)
    ok(len(fr) == 23, "[A] 캘린더 일정 23건 모두 freshness 조회", str(len(fr)))
    ok(len(fr) == 23 and all(f["checked"].endswith("KST") for f in fr), "[A] 모든 일정에 확인 시각(checked) 존재")
    re_ids = {f["id"] for f in fr if f["checked"] == "2026-12-17 09:20 KST"}
    ok(re_ids == RECHECKED, "[A] 12-17 09:20 재확인 2건", str(sorted(re_ids)))
    re1220 = {f["id"] for f in fr if f["checked"] == "2026-12-20 14:04 KST"}
    ok(re1220 == RECHECKED_1220, "[A] 12-20 14:04 재확인 6건(명조 4.0·스타레일 4.8·실버 코드)", str(sorted(re1220)))
    re1450 = {f["id"] for f in fr if f["checked"] == "2026-12-20 14:50 KST"}
    ok(re1450 == RECHECKED_1220_1450, "[A] 12-20 14:50 재확인 2건(원신 PJ2KEBRAYSRM·포켓몬 10M1NTRNR)", str(sorted(re1450)))
    ok(all(f["checked"] == "2026-12-16 10:00 KST" for f in fr if f["id"] not in RECHECKED | RECHECKED_1220 | RECHECKED_1220_1450) and len(fr) == 23,
       "[A] 나머지 13건은 12-16 10:00 기준")

    stale_upcoming = {f["id"] for f in fr if f["stale"] and not f["past"]}
    ok(stale_upcoming == set(), "[B] 12-20 00:02 기준 확인 필요(진행 예정) 0건 — 임박 코드 3건 모두 12-20 재확인",
       str(sorted(stale_upcoming)))
    ok(len(fr) == 23 and all(f["days"] == (3 if f["t"] == "code" else 7) for f in fr),
       "[C] 기준 일수: 코드 만료 3일 · 그 밖의 일정 7일")

    up = H.html_of(ctx, "upcoming")
    ok('class="fresh"' in up and "확인 2026-12-17 09:20" in up and "확인 2026-12-16 10:00" in up,
       "[B] 일정 카드에 ‘확인 …’ 기준일 배지 표시")
    ok(up.count('data-state="stale"') == 0, "[D] 기준 경과 항목에 확인 필요 배지 0건(임박 코드 3건 12-20 재확인)", str(up.count('data-state="stale"')))

    p = row_html(ctx, "SILVERPALACE1214 쿠폰 만료")
    ok("is-stale" not in p and "확인 2026-12-20 14:04" in p and "확인 필요" not in p, "[D] p-code(실버 코드) 12-20 재확인으로 신선 표시")
    ok("공식 링크 없음" not in p, "[D] p-code는 공식 링크가 있으므로 ‘없음’ 표기 없음")

    g2 = row_html(ctx, "PJ2KEBRAYSRM 코드 만료")
    ok("is-stale" not in g2 and "확인 2026-12-20 14:50" in g2 and "공식 링크 없음" not in g2,
       "[D] g-code2(PJ2KEBRAYSRM) 12-20 재확인으로 신선 표시")

    kc = row_html(ctx, "10M1NTRNR 시리얼 코드 만료")
    ok("is-stale" not in kc and "확인 2026-12-20 14:50" in kc and "공식 링크 없음" not in kc,
       "[D] k-code(10M1NTRNR) 12-20 재확인으로 신선 표시")

    fresh_row = row_html(ctx, "명조 4.0 「저물어 가는 고향")
    ok("is-stale" not in fresh_row and "확인 2026-12-20 14:04" in fresh_row and "확인 필요" not in fresh_row,
       "[B] 기준 이내 항목은 확인 배지만, 확인 필요 없음")

    ok('href="https://www.digwow.net/"' in g2 or 'href="https://www.digwow.net/"' in up,
       "[E] 기존 출처(비공식) 링크는 그대로 유지")

    # 지난 일정(g-code1)은 past 목록에 있고 확인 필요 배지를 올리지 않음
    past_html = H.html_of(ctx, "past-list")
    g1 = ""
    for m in re.finditer(r'<li class="ev[^"]*">(.*?)</li>', past_html, re.S):
        if "POYMANSXF877" in m.group(1):
            g1 = m.group(0)
            break
    ok(g1 and "확인 필요" not in g1 and 'data-state="fresh"' in g1, "[F] 지난 일정은 확인 필요를 올리지 않음")

    # 이번 주에 먼저 할 것 — 확인 필요 표시
    wf = H.html_of(ctx, "week-first")
    ok('data-stale="1"' not in wf and "SILVERPALACE1214" in wf, "[G] 이번 주 먼저 할 것 임박 일정 전부 신선(p-code 12-20 재확인)")

    # 일정별 출처 — 확인 시각 표기
    srcs = H.html_of(ctx, "source-list")
    ok("확인 2026-12-17 09:20" in srcs and "확인 2026-12-16 10:00" in srcs, "[G] 일정별 출처에 확인 시각 표기")

    # 정적 안내 문구
    page = H.page_source("site/extra/calendar/index.html")
    ok("신선도(기준일) 표시" in page and "3일" in page and "7일" in page and "공식 링크 없음(확인 필요)" in page,
       "[G] 안내 패널에 기준 일수·공식 링크 없음 규칙 설명")

    # 공식 링크 판별 — 데이터에 있는 공식 도메인만 true
    official_map = {f["id"]: f["official"] for f in fr}
    ok(any(f.get("official") is True for f in fr) and official_map.get("p-code") is True, "[D] p-code 공식 URL 인식")
    for i in ("g-quest", "t-patch", "w-maint", "s-code", "k-mc", "past-p-launch"):
        ok(official_map.get(i) is True, f"[D] {i} 공식 URL 인식")
    for i in ("g-code2", "k-code", "g-maint", "a-release", "s-maint"):
        ok(official_map.get(i) is False, f"[E] {i} 비공식/보도자료 URL은 공식 링크로 쓰지 않음")

    # ------------------------------------------------------------ C. 경계 검사
    # 코드 만료 일정 past-g-code: checked 2026-12-16 10:00 → 72시간 = 2026-12-19 10:00
    before = freshness(H.calendar_ctx(ms(2026, 12, 19, 9, 59), {}))
    at = freshness(H.calendar_ctx(ms(2026, 12, 19, 10, 0), {}))
    after = freshness(H.calendar_ctx(ms(2026, 12, 19, 10, 1), {}))
    ok(stale_of(before, "past-g-code") is False, "[C] 코드 만료: 72시간 직전(71h59m) 신선")
    ok(stale_of(at, "past-g-code") is False, "[C] 코드 만료: 정확히 72시간은 아직 신선")
    ok(stale_of(after, "past-g-code") is True, "[C] 코드 만료: 72시간 1분 경과 → 확인 필요")

    # 일반 일정 p-banner: checked 2026-12-16 10:00 → 168시간 = 2026-12-23 10:00
    b1 = freshness(H.calendar_ctx(ms(2026, 12, 23, 9, 59), {}))
    b2 = freshness(H.calendar_ctx(ms(2026, 12, 23, 10, 1), {}))
    ok(stale_of(b1, "p-banner") is False, "[C] 일반 일정: 7일 직전(167h59m) 신선")
    ok(stale_of(b2, "p-banner") is True, "[C] 일반 일정: 7일 1분 경과 → 확인 필요")

    # 재확인 일정 g-quest: 2026-12-17 09:20 + 7일 = 2026-12-24 09:20
    q1 = freshness(H.calendar_ctx(ms(2026, 12, 24, 9, 19), {}))
    q2 = freshness(H.calendar_ctx(ms(2026, 12, 24, 9, 21), {}))
    ok(stale_of(q1, "g-quest") is False, "[C] 12-17 재확인 일정: 7일 직전 신선")
    ok(stale_of(q2, "g-quest") is True, "[C] 12-17 재확인 일정: 7일 경과 → 확인 필요")

    # 12-24 09:21에는 공식 URL이 있는 g-quest도 확인 필요 + 공식 링크
    ctx_late = H.calendar_ctx(ms(2026, 12, 24, 9, 21), {})
    late_up = H.html_of(ctx_late, "upcoming")
    gq = ""
    for m in re.finditer(r'<li class="ev[^"]*">(.*?)</li>', late_up, re.S):
        if "Discord Quest" in m.group(1):
            gq = m.group(0)
            break
    ok("확인 필요" in gq and 'data-stale="1"' in gq and "genshin.hoyoverse.com" in gq,
       "[D] 7일 경과한 공식 일정은 공식 링크와 함께 확인 필요", gq[:80])

    print()
    if problems:
        print(f"[037-E 캘린더 신선도] 실패 {len(problems)}건 / 검사 {checks}건")
        return 1
    print(f"[037-E 캘린더 신선도] 통과 {checks}건 — 기준일 배지·3/7일 경과·공식 링크/없음 정직 표기 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
