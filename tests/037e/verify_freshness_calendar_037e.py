#!/usr/bin/env python3
"""037-E ① 신선도 배지 — 캘린더(실제 인라인 스크립트, QuickJS) 검증.

    python3 tests/037e/verify_freshness_calendar_037e.py

107-A 재작성(2026-12-24)
------------------------
2026-12-21 데이터 스냅샷(일정 id·‘확인’ 시각·코드·개수 고정: 24건, 12-21 14:12 확인 등)에
묶여 있던 어서션을, 현재 EVENTS 데이터에서 기대값을 계산하는 방식으로 바꿨습니다.
규칙 자체는 그대로 검증합니다.

확인 항목
  A. 모든 일정 데이터에 확인 시각(checked)이 있고, 기준 일수는 코드 만료 3일(72h) · 그 밖의 일정 7일(168h)
  B. 기준 경과 판정: checked + 기준 일수 정각까지는 신선, 1분 뒤에는 확인 필요
  C. 다가오는 일정 카드에 ‘확인 …’ 기준일 배지가 표시되고, 기준을 넘은 항목은 ‘확인 필요’ 표시
  D. 기준을 넘은 항목은 데이터에 있는 공식 URL만 ‘공식 링크’로 연결, 없으면 ‘공식 링크 없음(확인 필요)’
  E. 공식 링크로 쓰인 URL은 모두 데이터(EVENTS)에 이미 있는 출처 URL — 링크를 지어내지 않음
  F. 지난 일정에는 ‘확인 필요’를 올리지 않음
  G. 안내 패널에 기준 일수·공식 링크 없음 규칙 설명 · staleRule API (3일/7일)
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
DAY_MS = 86_400_000


def now_ms() -> int:
    return int(datetime.datetime.now(tz=KST).timestamp() * 1000)


def kst(y: int, mo: int, d: int, h: int, mi: int = 0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def checked_of(raw: str) -> int | None:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})", raw or "")
    if not m:
        return None
    return kst(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)))


def freshness(ctx) -> list[dict]:
    try:
        raw = ctx.eval("JSON.stringify(window.__NEXACAL__ && window.__NEXACAL__.getFreshness ? window.__NEXACAL__.getFreshness() : null)")
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def row_for(html: str, title: str) -> str:
    for m in re.finditer(r'<li class="ev[^"]*">(.*?)</li>', html, re.S):
        if title in m.group(1):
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

    # ------------------------------------------------------------ A. 기준 데이터
    now = now_ms()
    ctx = H.calendar_ctx(now, {})
    fr = freshness(ctx)
    ok(len(fr) >= 20 and len({f["id"] for f in fr}) == len(fr),
       "[A] 캘린더 일정 전부 freshness 조회(중복 id 없음)", str(len(fr)))
    ok(all(str(f.get("checked", "")).endswith("KST") and checked_of(f.get("checked", "")) is not None for f in fr),
       "[A] 모든 일정에 확인 시각(checked) 존재")
    bad_days = [(f["id"], f["t"], f["days"]) for f in fr if f["days"] != (3 if f["t"] == "code" else 7)]
    ok(not bad_days, "[C] 기준 일수: 코드 만료 3일 · 그 밖의 일정 7일", str(bad_days[:4]))

    # 불변량: stale == now - checked > 기준 일수(정확히 그 순간까지는 아직 신선)
    bad_stale = []
    for f in fr:
        cms = checked_of(f.get("checked", ""))
        if cms is None:
            continue
        expect = (now - cms) > f["days"] * DAY_MS
        if bool(f.get("stale")) != expect:
            bad_stale.append((f["id"], f["stale"], f["days"], f["checked"]))
    ok(not bad_stale, "[B] stale 판정 = 확인 시각에서 기준 일수(72h/168h) 경과 여부", str(bad_stale[:4]))

    # ------------------------------------------------------------ B. 경계 검사
    code_ev = next((f for f in fr if f["t"] == "code" and checked_of(f.get("checked", ""))), None)
    other_ev = next((f for f in fr if f["t"] != "code" and checked_of(f.get("checked", ""))), None)
    ok(code_ev is not None and other_ev is not None, "[B] 경계 검사용 코드·일반 일정 확보",
       str((code_ev and code_ev["id"], other_ev and other_ev["id"])))

    def stale_at(ev: dict, at_ms: int) -> bool | None:
        c = H.calendar_ctx(at_ms, {})
        return next((f["stale"] for f in freshness(c) if f["id"] == ev["id"]), None)

    if code_ev:
        cms = checked_of(code_ev["checked"])
        ok(stale_at(code_ev, cms + 3 * DAY_MS) is False, "[B] 코드 만료: 72시간 직전 정각은 아직 신선", code_ev["id"])
        ok(stale_at(code_ev, cms + 3 * DAY_MS + 60_000) is True, "[B] 코드 만료: 72시간 1분 경과 → 확인 필요", code_ev["id"])
    if other_ev:
        cms = checked_of(other_ev["checked"])
        ok(stale_at(other_ev, cms + 7 * DAY_MS) is False, "[B] 일반 일정: 7일 직전 정각은 아직 신선", other_ev["id"])
        ok(stale_at(other_ev, cms + 7 * DAY_MS + 60_000) is True, "[B] 일반 일정: 7일 1분 경과 → 확인 필요", other_ev["id"])

    # ------------------------------------------------------------ C/D/E. 화면 표시
    # 지금 시각에서 기준을 넘은 ‘다가오는’ 일정을 대상으로 배지·링크를 확인합니다.
    stale_upcoming = [f for f in fr if f["stale"] and not f["past"]]
    up = H.html_of(ctx, "upcoming")
    ok('class="fresh"' in up and "확인 " in up, "[B] 다가오는 일정 카드에 ‘확인 …’ 기준일 배지 표시")
    ok(up.count('data-state="stale"') == len(stale_upcoming),
       "[C] 확인 필요 배지 수 = 기준 경과한 다가오는 일정 수", f"{up.count('data-state=\"stale\"')} vs {len(stale_upcoming)}")

    page = H.page_source("site/extra/calendar/index.html")
    event_srcs = set(re.findall(r'src:\s*"([^"]+)"', page))
    rows = {}
    for m in re.finditer(r'<li class="ev[^"]*">(.*?)</li>', up, re.S):
        title = re.search(r'<p class="ev-title">(.*?)</p>', m.group(1))
        if title:
            rows[title.group(1)] = m.group(0)

    ids = [f["id"] for f in stale_upcoming]
    ok(len(rows) > 0, "[C] 다가오는 일정 카드 렌더")
    styled = re.findall(r'<li class="ev[^"]*is-stale[^"]*">', up)
    ok(len(styled) == len(stale_upcoming), "[C] 기준 경과 일정 li 에 is-stale 클래스", f"{len(styled)} vs {len(stale_upcoming)}")

    for f in stale_upcoming:
        if f["official"]:
            continue
        # 공식 URL이 아니면 링크를 만들지 않고 ‘공식 링크 없음(확인 필요)’만 표시
        bad = [t for t, r in rows.items() if ("공식 링크 없음(확인 필요)" in r) and re.search(r'data-stale="1" href=', r)]
        ok(not bad, "[D] 공식 링크 없음 항목에 링크를 만들지 않음", str(bad[:2]))
        break

    # 공식 링크로 쓰인 URL 은 모두 데이터에 이미 있는 출처 URL 이어야 함
    for m in re.finditer(r'class="mini-btn" data-stale="1" href="([^"]+)"', up):
        href = m.group(1).replace("&amp;", "&")
        ok(href in event_srcs, f"[E] 공식 링크가 데이터의 기존 출처 URL: {href[:70]}")

    off_rows = [r for r in rows.values() if 'data-official="missing"' in r]
    ok(all("공식 링크 없음(확인 필요)" in r and 'data-stale="1" href=' not in r for r in off_rows),
       "[D] 공식 URL이 없는 확인 필요 항목은 ‘공식 링크 없음(확인 필요)’ 정직 표기", str(len(off_rows)))
    ok(all("확인 필요" in r for r in rows.values() if "is-stale" in r), "[C] 기준 경과 항목에 ‘확인 필요’ 표시")

    # ------------------------------------------------------------ F. 지난 일정
    past_html = H.html_of(ctx, "past-list")
    ok(len(past_html) > 0 and 'data-state="stale"' not in past_html and "확인 필요" not in past_html,
       "[F] 지난 일정은 확인 필요를 올리지 않음")

    # ------------------------------------------------------------ G. 안내·API
    ok("신선도" in page and "3일" in page and "7일" in page and "공식 링크 없음(확인 필요)" in page,
       "[G] 안내 패널에 기준 일수·공식 링크 없음 규칙 설명")
    rule = json.loads(ctx.eval("JSON.stringify(window.__NEXACAL__.staleRule)"))
    ok(rule == {"codeDays": 3, "otherDays": 7}, "[G] staleRule API 코드 3일 · 그 밖 7일", str(rule))

    print()
    if problems:
        print(f"[037-E 캘린더 신선도] 실패 {len(problems)}건 / 검사 {checks}건")
        return 1
    print(f"[037-E 캘린더 신선도] 통과 {checks}건 — 기준일 배지·3/7일 경과·공식 링크/없음 정직 표기 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
