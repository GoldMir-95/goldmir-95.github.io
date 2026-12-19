#!/usr/bin/env python3
"""035-E ① 쿠폰 만료 자동 강등 — 페이지를 열어둔 채 만료 시각이 지나도 재계산되는지 검증합니다.

    python3 tests/035e/verify_coupon_timer_035e.py

시나리오 (QuickJS 고정 시각 · 수동 타이머 큐, 실제 코드센터 인라인 스크립트 실행)
  A. 실데이터 — 고정 시각(2026-12-19 22:00 KST)에서 다음 만료 경계(실버 팰리스
     SILVERPALACE1214 · 2026-12-22 00:59 KST)에 타이머가 걸리고, 탭 복귀 이벤트 없이
     시각이 그 경계를 지나면 활성 목록·KPI·탭·칩에서 빠져 만료 목록에 한 번만 남음.
     사용 기록 보존, 다음 경계 타이머 재예약, 새로고침(재로드)에서도 동일.
  B. 합성 코드 — 만료 2초 전 활성 1/만료 0 → 타이머 발화로 활성 0/만료 1(중복 0),
     기한 미정·확인 중 코드는 타이머를 만들지 않고 아주 먼 미래에도 만료되지 않음.
  C. 날짜만 공지된 코드 — 그날이 끝나는 다음 날 00:00 KST(자정) 타이머로 이동.
     자정 1초 전에는 활성 유지.
  D. 화면·JSON-LD·noscript 정합성 — 만료된 코드(REDVELVETFR1 등)가 주요 코드 목록에
     활성처럼 남지 않고, 세 표기가 모두 점검 시점 기준·지금 시각 재판정·만료 코드 탭 이동을
     같은 내용으로 적는지 확인.
"""
from __future__ import annotations

import datetime
import json
import re
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))


def kst_ms(y, mo, d, h=0, mi=0, s=0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, s, tzinfo=KST).timestamp() * 1000)


def run() -> tuple[list[str], int, dict]:
    problems: list[str] = []
    checks = 0
    facts: dict = {}

    def ok(cond: bool, msg: str):
        nonlocal checks
        checks += 1
        if not cond:
            problems.append(msg)

    def jget(ctx, expr: str):
        return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))

    # ------------------------------------------------------------------ A. 실데이터
    now_a = kst_ms(2026, 12, 19, 22, 0)
    ctx = H.codes_ctx(now_a)
    ctx.eval(H.CODES_HELPERS)
    timers = jget(ctx, "__pendingTimers()")
    expected_boundary = kst_ms(2026, 12, 22, 0, 59)  # SILVERPALACE1214 expireAt
    facts["A_initial_timers"] = timers
    ok(len(timers) == 1, f"[A] 초기 만료 타이머가 정확히 1개여야 합니다(실제 {len(timers)}개): {timers}")
    if timers:
        ok(timers[0]["at"] == expected_boundary,
           f"[A] 다음 만료 경계가 SILVERPALACE1214(2026-12-22 00:59 KST)여야 합니다: at={timers[0]['at']} 기대={expected_boundary}")
        ok(timers[0]["delay"] == expected_boundary - now_a,
           f"[A] 타이머 지연이 경계-현재와 달라야 합니다: {timers[0]['delay']} vs {expected_boundary - now_a}")

    before = jget(ctx, """({
      activeCards: __cards("co-list"), deadCards: __cards("co-dead-list"),
      kpiActive: __tabN("kpi-active"), tabActive: __tabN("tab-n-active"), tabExpired: __tabN("tab-n-expired"),
      chipActiveAll: __chip("chips-active", "all"), chipExpiredAll: __chip("chips-expired", "all")
    })""")
    facts["A_before"] = before
    ok(before["activeCards"] == before["kpiActive"] == before["tabActive"] == before["chipActiveAll"],
       f"[A] 초기 활성 카드·KPI·탭·칩 불일치: {before}")
    ok("data-id=\"silver:SILVERPALACE1214\"" in ctx.eval('__html("co-list")'),
       "[A] 만료 전에는 SILVERPALACE1214 가 활성 목록에 있어야 합니다")

    # 사용 기록을 하나 체크해 두고, 탭 복귀 이벤트 없이 시각만 경계 너머로 이동
    ctx.eval("""__fireChange("silver:SILVERPALACE1214", true);""")
    stored_before = ctx.eval("window.localStorage.getItem('nexa:codes:used')")
    ctx.eval(f"__advanceTo({expected_boundary})")
    after = jget(ctx, """({
      activeCards: __cards("co-list"), deadCards: __cards("co-dead-list"),
      kpiActive: __tabN("kpi-active"), kpiUnused: __text("kpi-unused"),
      tabActive: __tabN("tab-n-active"), tabExpired: __tabN("tab-n-expired"),
      chipActiveAll: __chip("chips-active", "all"), chipExpiredAll: __chip("chips-expired", "all"),
      activeHas: __html("co-list").indexOf('data-id="silver:SILVERPALACE1214"') > -1,
      deadOcc: __idCards("co-dead-list", "silver:SILVERPALACE1214"),
      deadUsed: /<li class="co is-used[^"]*"[^>]*data-id="silver:SILVERPALACE1214"/.test(__html("co-dead-list")),
      stored: String(window.localStorage.getItem("nexa:codes:used")),
      timers: __pendingTimers()
    })""")
    facts["A_after_timer"] = {k: v for k, v in after.items() if k != "timers"}
    ok(after["activeHas"] is False, "[A] 타이머 발화 후에도 SILVERPALACE1214 가 활성 목록에 남아 있습니다")
    ok(after["deadOcc"] == 1, f"[A] 만료 목록에 SILVERPALACE1214 가 정확히 1번이어야 합니다(실제 {after['deadOcc']})")
    ok(after["activeCards"] == before["activeCards"] - 1,
       f"[A] 활성 카드 수가 1 줄어야 합니다: {before['activeCards']} → {after['activeCards']}")
    ok(after["deadCards"] == before["deadCards"] + 1,
       f"[A] 만료 카드 수가 1 늘어야 합니다: {before['deadCards']} → {after['deadCards']}")
    ok(after["kpiActive"] == after["activeCards"] == after["tabActive"] == after["chipActiveAll"],
       f"[A] 타이머 후 활성 카드·KPI·탭·칩 불일치: {after}")
    ok(after["tabExpired"] == after["deadCards"] == after["chipExpiredAll"],
       f"[A] 타이머 후 만료 카드·탭·칩 불일치: {after}")
    ok(after["stored"] == stored_before and "silver:SILVERPALACE1214" in after["stored"],
       f"[A] 타이머 재계산이 사용 기록을 보존하지 않았습니다: {after['stored']}")
    ok(after["deadUsed"] is True, "[A] 만료 카드에 사용 기록 표시(is-used)가 유지되지 않았습니다")
    ok(after["deadOcc"] == 1, "[A] 만료 목록 중복")
    ok(len(after["timers"]) == 1 and after["timers"][0]["at"] > expected_boundary,
       f"[A] 다음 만료 경계 타이머가 재예약되지 않았습니다: {after['timers']}")
    if after["timers"]:
        facts["A_next_timer_at"] = after["timers"][0]["at"]
        # 다음 경계는 날짜만 공지된 PJ2KEBRAYSRM(2026-12-30) → 2026-12-31 00:00 KST
        ok(after["timers"][0]["at"] == kst_ms(2026, 12, 31, 0, 0),
           f"[A] 다음 경계가 날짜만 코드(PJ2KEBRAYSRM → 12-31 00:00 KST)여야 합니다: {after['timers'][0]}")

    # 탭 복귀(focus·visibilitychange·pageshow)도 여전히 재계산하고 타이머를 다시 잡음
    ctx.eval(f"__setNow({now_a}); __fireVisibility('visible');")
    back = jget(ctx, """({ activeCards: __cards("co-list"), deadCards: __cards("co-dead-list"), timers: __pendingTimers() })""")
    facts["A_tab_return"] = {k: v for k, v in back.items() if k != "timers"}
    ok(back["activeCards"] == before["activeCards"] and back["deadCards"] == before["deadCards"],
       f"[A] 시각을 되돌린 탭 복귀에서 활성/만료가 다시 계산되지 않았습니다: {back}")
    ok(len(back["timers"]) == 1 and back["timers"][0]["at"] == expected_boundary,
       f"[A] 탭 복귀가 타이머를 다시 예약하지 않았습니다: {back['timers']}")

    # 새로고침 — 경계 이후 시각으로 새 페이지 로드(저장된 사용 기록 유지)
    ctx2 = H.codes_ctx(expected_boundary + 60000, storage={"nexa:codes:used": stored_before})
    ctx2.eval(H.CODES_HELPERS)
    reload = jget(ctx2, """({
      activeHas: __html("co-list").indexOf('data-id="silver:SILVERPALACE1214"') > -1,
      deadOcc: __idCards("co-dead-list", "silver:SILVERPALACE1214"),
      activeCards: __cards("co-list"), tabActive: __tabN("tab-n-active"), kpiActive: __tabN("kpi-active"),
      timers: __pendingTimers()
    })""")
    facts["A_reload"] = {k: v for k, v in reload.items() if k != "timers"}
    ok(reload["activeHas"] is False and reload["deadOcc"] == 1,
       f"[A] 새로고침 후 만료 코드가 만료 목록에만 있어야 합니다: {reload}")
    ok(reload["timers"] and reload["timers"][0]["at"] == kst_ms(2026, 12, 31, 0, 0),
       f"[A] 새로고침 후 다음 경계 타이머가 잘못되었습니다: {reload['timers']}")

    # ------------------------------------------------------------------ B. 합성 코드
    now_b = kst_ms(2026, 12, 19, 12, 0)
    ctxb = H.new_ctx(now_b, shared=True)
    ctxb.eval("""
    (function () {
      var C = window.NEXA_CODES;
      C.active.length = 0; C.expired.length = 0;
      var end = new Date(__FIXED_NOW + 2000).toISOString();
      C.active.push({ g: "starrail", label: "스타레일", code: "E35_SOON", reward: "test", s: "official",
                      expireAt: end, ends: end, note: "t", src: "https://example.com" });
      var far = new Date(__FIXED_NOW + 48 * 3600000).toISOString();
      C.active.push({ g: "starrail", label: "스타레일", code: "E35_CHECK", reward: "test", s: "official",
                      verify: true, expireAt: far, ends: far, note: "t", src: "https://example.com" });
      C.active.push({ g: "starrail", label: "스타레일", code: "E35_UNKNOWN", reward: "test", s: "official",
                      ends: "", note: "t", src: "https://example.com" });
    })();
    """)
    ctxb.eval(H.inline_script(H.PAGES["codes"]))
    ctxb.eval(H.CODES_HELPERS)
    tb = jget(ctxb, "__pendingTimers()")
    facts["B_timers"] = tb
    ok(len(tb) == 1 and tb[0]["delay"] == 2000,
       f"[B] 합성 코드: 만료 2초 전 타이머가 정확히 1개(지연 2000ms)여야 합니다: {tb}")
    ctxb.eval(f"__advanceTo({now_b + 1999})")
    s1 = jget(ctxb, """({ a: __cards("co-list"), d: __cards("co-dead-list"), timers: __pendingTimers() })""")
    ok(s1["a"] == 3 and s1["d"] == 0,
       f"[B] 만료 1ms 전에는 3개 모두 활성이어야 합니다: {s1}")
    ok(len(s1["timers"]) == 1 and s1["timers"][0]["at"] == now_b + 2000,
       f"[B] 2초 만료 타이머가 그대로 예정되어 있어야 합니다: {s1['timers']}")
    ctxb.eval(f"__advanceTo({now_b + 2000})")
    s2 = jget(ctxb, """({
      a: __cards("co-list"), d: __cards("co-dead-list"),
      kpiActive: __tabN("kpi-active"), tabActive: __tabN("tab-n-active"), tabExpired: __tabN("tab-n-expired"),
      chipActiveAll: __chip("chips-active", "all"), chipExpiredAll: __chip("chips-expired", "all"),
      list: __html("co-list"), dead: __html("co-dead-list"), timers: __pendingTimers()
    })""")
    facts["B_after"] = {k: v for k, v in s2.items() if k in ("a", "d", "kpiActive", "tabActive", "tabExpired")}
    ok(s2["a"] == 2 and s2["d"] == 1, f"[B] 2초 경계에서 활성 2·만료 1 이어야 합니다: {s2}")
    ok("E35_SOON" not in s2["list"] and __id_occ(s2["dead"], "starrail:E35_SOON") == 1,
       "[B] 만료 직후 E35_SOON 이 활성에서 빠져 만료 목록에 한 번만 있어야 합니다")
    ok(s2["kpiActive"] == s2["tabActive"] == s2["a"] == s2["chipActiveAll"] == 2,
       f"[B] 만료 후 활성 수치 불일치: a={s2['a']} kpi={s2['kpiActive']} tab={s2['tabActive']} chip={s2['chipActiveAll']}")
    ok(s2["tabExpired"] == s2["chipExpiredAll"] == 1, f"[B] 만료 수치 불일치: {s2['tabExpired']}/{s2['chipExpiredAll']}")
    # 확인 중·기한 미정은 여전히 활성. 확인 중 코드(48h 뒤 만료)의 다음 타이머 1개만 남아야 함
    ok(len(s2["timers"]) == 1 and s2["timers"][0]["at"] == now_b + 48 * 3600000,
       f"[B] 다음 타이머가 확인 중 코드(48h 뒤)여야 합니다: {s2['timers']}")
    ctxb.eval(f"__advanceTo({now_b + 365 * 24 * 3600000})")
    s3 = jget(ctxb, """({ list: __html("co-list"), dead: __html("co-dead-list"), timers: __pendingTimers() })""")
    ok("E35_UNKNOWN" in s3["list"] and "E35_CHECK" in s3["dead"] and "E35_UNKNOWN" not in s3["dead"],
       "[B] 기한 미정 코드는 만료시키지 않고, 확인 중 코드는 기한이 지나면 만료되어야 합니다")
    ok(len(s3["timers"]) == 0, f"[B] 더 만료될 코드가 없으면 타이머가 없어야 합니다: {s3['timers']}")

    # 기한 없는 코드만 있으면 타이머 자체가 없음
    ctxb2 = H.new_ctx(now_b, shared=True)
    ctxb2.eval("""
    (function () {
      var C = window.NEXA_CODES; C.active.length = 0; C.expired.length = 0;
      C.active.push({ g: "silver", label: "실버 팰리스", code: "E35_NODATE", reward: "t", s: "official", ends: "", note: "t", src: "https://example.com" });
      C.active.push({ g: "silver", label: "실버 팰리스", code: "E35_VERIFY", reward: "t", s: "official", verify: true, ends: "", note: "t", src: "https://example.com" });
    })();
    """)
    ctxb2.eval(H.inline_script(H.PAGES["codes"]))
    ctxb2.eval(H.CODES_HELPERS)
    ok(len(jget(ctxb2, "__pendingTimers()")) == 0,
       f"[B] 기한 없는 코드만 있을 때는 타이머가 없어야 합니다: {jget(ctxb2, '__pendingTimers()')}")

    # ------------------------------------------------------------------ C. 날짜만 공지된 코드
    now_c = kst_ms(2026, 12, 19, 23, 59, 0)   # 2026-12-20 00:00 KST까지 60초
    ctxc = H.new_ctx(now_c, shared=True)
    ctxc.eval("""
    (function () {
      var C = window.NEXA_CODES; C.active.length = 0; C.expired.length = 0;
      C.active.push({ g: "genshin", label: "원신", code: "E35_DATEONLY", reward: "t", s: "official",
                      expireDate: "2026-12-19", ends: "2026-12-19", note: "t", src: "https://example.com" });
    })();
    """)
    ctxc.eval(H.inline_script(H.PAGES["codes"]))
    ctxc.eval(H.CODES_HELPERS)
    tc = jget(ctxc, "__pendingTimers()")
    facts["C_timers"] = tc
    ok(len(tc) == 1 and tc[0]["at"] == kst_ms(2026, 12, 20, 0, 0),
       f"[C] 날짜만 코드의 경계는 다음 날 00:00 KST(2026-12-20)여야 합니다: {tc}")
    ctxc.eval(f"__advanceTo({kst_ms(2026, 12, 19, 23, 59, 59)})")
    c1 = jget(ctxc, """({ a: __cards("co-list"), d: __cards("co-dead-list") })""")
    ok(c1["a"] == 1 and c1["d"] == 0, f"[C] 자정 1초 전에는 활성이어야 합니다: {c1}")
    ctxc.eval(f"__advanceTo({kst_ms(2026, 12, 20, 0, 0)})")
    c2 = jget(ctxc, """({ a: __cards("co-list"), d: __cards("co-dead-list"), tabExpired: __tabN("tab-n-expired"), kpiActive: __tabN("kpi-active") })""")
    facts["C_after"] = c2
    ok(c2["a"] == 0 and c2["d"] == 1 and c2["tabExpired"] == 1 and c2["kpiActive"] == 0,
       f"[C] 자정(00:00 KST) 타이머에서 만료로 이동해야 합니다: {c2}")

    # ------------------------------------------------------------------ D. 화면·JSON-LD·noscript
    html = H.PAGES["codes"].read_text(encoding="utf-8")
    ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    faq_text = ""
    for block in ld_blocks:
        data = json.loads(block)
        graph = data.get("@graph", [])
        for node in graph:
            if node.get("@type") == "FAQPage":
                first_q = node["mainEntity"][0]
                faq_text = first_q["acceptedAnswer"]["text"]
    ok(bool(faq_text), "[D] JSON-LD FAQ 답변을 찾지 못했습니다")
    facts["D_faq_head"] = faq_text[:160]
    # 2026-12-19 기준 이미 만료된 REDVELVETFR1 이 ‘확인된 코드’ 나열 문장에 활성처럼 남지 않아야 함
    active_sentence = re.split(r"등(?:이)?\s*(?:있습니다|입니다)\.", faq_text)[0]
    ok("REDVELVETFR1" not in active_sentence,
       f"[D] JSON-LD 가 이미 만료된 REDVELVETFR1 을 확인된 활성 코드처럼 나열합니다: {active_sentence[:220]}")
    ok("SILVERPALACE1214" in active_sentence and "GENSHINGIFT" in active_sentence,
       "[D] JSON-LD 활성 나열에 아직 유효한 코드가 빠졌습니다")
    ok("기한이 지난 코드" in faq_text and "만료 코드 탭" in faq_text and "2026-12-17 09:20" in faq_text,
       "[D] JSON-LD 에 점검 시점·기한 경과 코드의 만료 코드 탭 이동 안내가 없습니다")
    ok(("기한이 지나는 순간" in faq_text) or ("기한이 지나는" in faq_text),
       "[D] JSON-LD 가 기한이 지나는 순간의 자동 재판정을 안내하지 않습니다")

    nos = re.search(r"<noscript>(.*?)</noscript>", html, re.S)
    ok(bool(nos), "[D] noscript 블록을 찾지 못했습니다")
    nos_text = re.sub(r"<[^>]+>", "", nos.group(1)) if nos else ""
    nos_text = re.sub(r"\s+", " ", nos_text)
    facts["D_noscript"] = nos_text[:260]
    # ‘기한이 지난 코드’ 안내 앞(주요 코드 목록)에는 이미 만료된 코드가 없어야 함
    head_part = nos_text.split("기한이 지난 코드")[0] if "기한이 지난 코드" in nos_text else nos_text
    for expired_code in ("REDVELVETFR1", "2026HYFXOXO", "POYMANSXF877"):
        ok(expired_code not in head_part,
           f"[D] noscript 주요 코드 목록에 이미 만료된 {expired_code} 가 남아 있습니다: {head_part[:200]}")
    ok("2026-12-17 09:20" in nos_text, "[D] noscript 에 점검 시점 기준 표기가 없습니다")
    ok("만료" in nos_text and "만료 코드 탭" in nos_text,
       "[D] noscript 에 기한 경과 코드의 만료 코드 탭 이동 안내가 없습니다")

    # 화면 안내 문구 — 타이머 자동 재판정
    screen_note = re.search(r"화면을 열 때[^<]*<b>지금 시각으로 다시 판정</b>[^<]*", html)
    screen_text = re.sub(r"<[^>]+>", "", html)
    ok("기한이 지나는 순간" in screen_text and "타이머" in screen_text,
       "[D] 화면 안내에 기한이 지나는 순간의 타이머 재판정 문구가 없습니다")
    ok("2026-12-17 09:20" in screen_text, "[D] 화면에 점검 시각 표기가 없습니다")

    return problems, checks, facts


def __id_occ(hay: str, uid: str) -> int:
    needle = 'data-id="' + uid + '"'
    n, i = 0, 0
    while True:
        i = hay.find(needle, i)
        if i == -1:
            return n
        n += 1
        i += len(needle)


def main() -> int:
    problems, checks, facts = run()
    if problems:
        print(f"[035-E 쿠폰 만료 타이머] 실패 {len(problems)}건 / 검사 {checks}건")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"[035-E 쿠폰 만료 타이머] 통과 {checks}건 — 고정 시각·타이머로 만료 경계 자동 강등, 날짜만 코드 자정 경계, JSON-LD·noscript 정합성 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
