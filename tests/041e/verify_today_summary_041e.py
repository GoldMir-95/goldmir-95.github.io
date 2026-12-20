#!/usr/bin/env python3
"""041-E ① MY ‘오늘 할 것’ 요약 — 즐겨찾기 게임 기준 오늘 마감 쿠폰·오늘 일정·새 피드 항목 (QuickJS).

    python3 tests/041e/verify_today_summary_041e.py
    NEXA_ROOT=<수정 전 저장소 루트> python3 tests/041e/verify_today_summary_041e.py   # 수정 전 실패 재현

확인 항목
  A. MY 상단 ‘오늘 할 것’ 카드 구조 — 개요 첫 카드, 링크는 /codes/ · /calendar/ · /feed/, 빈 안내·추가 버튼
  B. 피드 항목 id·게임 목록이 feed/index.html ITEMS 와 완전히 같음(매칭 기준 일치)
  C. 관심 게임이 없을 때(미설정) — 다음 행동 안내 + ‘즐겨찾기 게임 추가하기’ 버튼(클릭 시 게임 추가로 포커스)
  D. 오늘 마감 쿠폰 — 24시간 안 마감(official_active·미사용)만, 관심 게임만, 날짜만 공지는 D-0만
  E. 오늘 일정 — 오늘(KST 하루)과 겹치는 일정만, 캘린더에서 감춘 게임 제외
  F. 새로 바뀐 피드 항목 — 관심 게임 안 읽은 항목 수(feed normalizeReadMap 과 같은 규칙)
  G. 0건 줄은 숨김 · 모두 0건이면 카드 자체를 숨김
  H. 캘린더 게임 선택(nexa:cal:games)도 관심 게임 출처(피드와 같은 규칙·중복 제거)
  I. 피드 읽음 연동 — storage 이벤트·pageshow·visibilitychange 직후 수가 즉시 줄고, 손상값은 원본 보존
  J. 임박 배지 문구·색이 캘린더 .ttag--imminent 와 같은 형식(마감 임박 · N시간 · 로즈)
  K. 같은 탭 상태 변경 직후 ‘오늘 할 것’ 즉시 갱신(PR #77 리뷰 회귀)
     — 첫 즐겨찾기 추가(안내→집계)·마지막 게임 삭제·되돌리기·캘린더 선택 유지·쿠폰 사용 체크/해제·모두 지우기·동기화
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / ".." / "036e"))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))


def ms(y: int, mo: int, d: int, h: int, mi: int = 0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def favs_raw(slugs):
    return json.dumps([{"slug": s} for s in slugs], ensure_ascii=False)


def feed_items_from_source(src: str):
    m = re.search(r"var ITEMS = \[(.*?)\n  \];", src, re.S)
    body = m.group(1) if m else ""
    return re.findall(r'\{\s*\n\s*id:\s*"([^"]+)",\s*g:\s*"([^"]+)",', body)


def my_ctx(now, storage, with_sync=True):
    return H.my_ctx(now, storage, with_sync=with_sync)


EMPTY_TODAY = {"state": None, "configured": None, "interest": [], "codes": [], "events": [], "feed": [], "total": 0, "rows": 0}


def today(ctx):
    raw = ctx.eval("window.__NEXA_TODAY__ ? JSON.stringify(window.__NEXA_TODAY__.get()) : ''")
    return json.loads(raw) if raw else dict(EMPTY_TODAY)


def fire_storage(ctx, key="nexa:feed:read:v1"):
    ctx.eval("(window._h_storage || []).forEach(function (h) { h({ key: %s }); })" % json.dumps(key))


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

    my_src = H.page_source("site/extra/my/index.html")
    feed_src = H.page_source("site/extra/feed/index.html")
    cal_src = H.page_source("site/extra/calendar/index.html")

    # ---------------- A. 정적 구조 ----------------
    card_pos = my_src.find('id="today-card"')
    layout_pos = my_src.find('<div class="nx-shell nx-layout">')
    main_pos = my_src.find('<main class="nx-main" id="main">')
    panel_pos = my_src.find('id="panel-overview"')
    ok(card_pos > 0, "[A] #today-card 카드 존재")
    ok(layout_pos < card_pos < main_pos < panel_pos, "[A] MY 본문 맨 위(모든 탭 위·개요 패널보다 앞)에 놓인 띠 카드", (layout_pos, card_pos, main_pos, panel_pos))
    ok("my-today-band" in my_src and ".my-today-band { grid-column: 1 / -1; }" in my_src, "[A] nx-layout 두 열을 모두 차지하는 상단 띠")
    ok('id="today-add-fav"' in my_src and 'data-today-add-fav' in my_src, "[A] 즐겨찾기 추가 버튼(data-today-add-fav)")
    ok("자주 하는 게임을 즐겨찾기에 추가하면 오늘 할 것을 모아드려요" in H.html_block_text("site/extra/my/index.html", "today-empty-msg"),
       "[A] 빈 상태 안내 문구", H.html_block_text("site/extra/my/index.html", "today-empty-msg"))
    fav_empty = H.html_block_text("site/extra/my/index.html", "fav-empty")
    ok("자주 하는 게임을 즐겨찾기에 추가하면 오늘 할 것을 모아드려요" in fav_empty,
       "[A] 기존 내 게임 빈 상태도 다음 행동 중심 문구", fav_empty[:80])
    for href in ("{{BASE}}/codes/", "{{BASE}}/calendar/", "{{BASE}}/feed/"):
        ok(href in my_src[card_pos:card_pos + 4000] or href in my_src[my_src.find("function renderTodaySummary"):my_src.find("function renderTodaySummary") + 6000],
           f"[A] 요약 행 링크 {href}")

    # ---------------- B. 피드 항목 id·게임 목록 일치 ----------------
    feed_items = feed_items_from_source(feed_src)
    ctx = my_ctx(ms(2026, 12, 20, 14, 2), {})
    my_index = json.loads(ctx.eval("window.__NEXA_TODAY__ ? JSON.stringify(window.__NEXA_TODAY__.feedIndex()) : '[]'"))
    my_pairs = [(x["id"], x["g"]) for x in my_index]
    ok(len(feed_items) == 16, "[B] 피드 ITEMS 16건", len(feed_items))
    ok(my_pairs == feed_items, "[B] MY FEED_INDEX == feed ITEMS (id·게임 순서까지 같음)",
       str([p for p in zip(my_pairs, feed_items) if p[0] != p[1]][:3]))

    # ---------------- C. 관심 게임 미설정 → 안내 ----------------
    s = today(ctx)
    ok(s["state"] == "onboarding" and s["configured"] is False, "[C] 즐겨찾기 없음 → onboarding", s["state"])
    ok(H.hidden_of(ctx, "today-card") is False, "[C] 안내 카드 보임(숨김 아님)")
    ok(H.hidden_of(ctx, "today-empty") is False and H.hidden_of(ctx, "today-rows") is True, "[C] 안내 보임·요약 줄 비움")
    # 버튼 클릭 → #fav-add 첫 버튼으로 스크롤·포커스
    ctx.eval(
        """(function(){
          var focused = {focus:0, scroll:0};
          __favStub = { focus: function(){ focused.focus += 1; }, scrollIntoView: function(){ focused.scroll += 1; } };
          __els["fav-add"] = { querySelector: function(){ return __favStub; } };
          window.__favFocus = focused;
        })()"""
    )
    H.click_btn(ctx, {"data-today-add-fav": ""})
    ok(ctx.eval("window.__favFocus.focus") == 1 and ctx.eval("window.__favFocus.scroll") == 1,
       "[C] ‘즐겨찾기 게임 추가하기’ 클릭 → 게임 추가 첫 버튼으로 스크롤·포커스",
       (ctx.eval("window.__favFocus.focus"), ctx.eval("window.__favFocus.scroll")))
    # 빈 배열(명시적 0개)도 미설정과 같은 안내
    ctx2 = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": "[]"})
    ok(today(ctx2)["state"] == "onboarding", "[C] 즐겨찾기 빈 배열도 안내 상태")

    # ---------------- D. 오늘 마감 쿠폰(24시간) ----------------
    # 12-21 02:00 KST — 실버 팰리스 SILVERPALACE1214 (12-22 00:59 만료) → 22.98시간 → 23시간
    c = my_ctx(ms(2026, 12, 21, 2, 0), {"nexa:favs:v1": favs_raw(["silver-palace"])})
    s = today(c)
    ok([x["code"] for x in s["codes"]] == ["SILVERPALACE1214"] and s["codes"][0]["hours"] == 23,
       "[D] 12-21 02:00 실팰 → 오늘 마감 쿠폰 1개(23시간)", s["codes"])
    html = H.html_of(c, "today-rows")
    ok('data-today-row="codes"' in html and 'href="/codes/"' in html, "[D] 쿠폰 줄 → /codes/ 링크")
    ok('class="my-today-tag" data-k="imminent">마감 임박 · 23시간<' in html, "[D] 임박 배지 문구 ‘마감 임박 · 23시간’", html[:300])
    ok("SILVERPALACE1214" in html and "오늘 마감 쿠폰" in html, "[D] 줄 제목·가장 가까운 코드")
    # 24시간 경계 — 12-21 00:58 은 24시간 초과(제외), 00:59 은 정확히 24시간(포함)
    c_out = my_ctx(ms(2026, 12, 21, 0, 58), {"nexa:favs:v1": favs_raw(["silver-palace"])})
    c_in = my_ctx(ms(2026, 12, 21, 0, 59), {"nexa:favs:v1": favs_raw(["silver-palace"])})
    ok(today(c_out)["codes"] == [], "[D] 24시간 초과(12-21 00:58)는 제외", today(c_out)["codes"])
    ok([x["code"] for x in today(c_in)["codes"]] == ["SILVERPALACE1214"], "[D] 정확히 24시간 전(12-21 00:59)은 포함")
    # 사용 완료 코드 제외
    c_used = my_ctx(ms(2026, 12, 21, 2, 0), {"nexa:favs:v1": favs_raw(["silver-palace"]),
                                            "nexa:codes:used": json.dumps({"silver:SILVERPALACE1214": True})})
    ok(today(c_used)["codes"] == [], "[D] 사용 완료 체크한 코드는 제외", today(c_used)["codes"])
    ok('data-today-row="codes"' not in H.html_of(c_used, "today-rows"), "[D] 0건이면 쿠폰 줄 숨김")
    # 관심 밖 게임 코드는 세지 않음 (원신만 즐겨찾기 → 실팰 코드 제외)
    c_other = my_ctx(ms(2026, 12, 21, 2, 0), {"nexa:favs:v1": favs_raw(["genshin"])})
    ok(today(c_other)["codes"] == [], "[D] 관심 게임(원신) 밖 실팰 코드는 제외")
    # 날짜만 공지된 코드(D-0) — 같은 집계 함수를 쓰되 오늘 만료만 포함(스텁으로 분기 검증)
    c_stub = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["silver-palace"])})
    c_stub.eval(
        """(function(){
          var orig = window.NEXA_CODES.getEligibleCodes;
          window.__origEligible = orig;
          window.NEXA_CODES.getEligibleCodes = function () {
            return [
              { code: {g:"silver", label:"실버 팰리스", code:"TODAYONLY"}, info: {expired:false, hours:null, dday:0} },
              { code: {g:"silver", label:"실버 팰리스", code:"TOMORROW"}, info: {expired:false, hours:null, dday:1} }
            ];
          };
          if (window.__NEXA_TODAY__) window.__NEXA_TODAY__.render();
        })()"""
    )
    s_stub = today(c_stub)
    ok([x["code"] for x in s_stub["codes"]] == ["TODAYONLY"], "[D] 날짜만 공지된 코드는 오늘(D-0) 만료만 포함", s_stub["codes"])
    ok("마감 임박 · 오늘" in H.html_of(c_stub, "today-rows"), "[D] 시각 미공지 D-0 배지 ‘마감 임박 · 오늘’")
    c_stub.eval("window.NEXA_CODES.getEligibleCodes = window.__origEligible; if (window.__NEXA_TODAY__) window.__NEXA_TODAY__.render();")

    # ---------------- E. 오늘 일정 ----------------
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"])})
    s = today(c)
    ok([x["id"] for x in s["events"]] == ["g-quest"] and s["events"][0]["running"] is True,
       "[E] 원신 12-20 → 오늘 겹치는 g-quest(진행 중) 1건", s["events"])
    html = H.html_of(c, "today-rows")
    ok('data-today-row="events"' in html and 'href="/calendar/"' in html and "오늘 일정" in html, "[E] 일정 줄 → /calendar/ 링크")
    # 포켓몬: k-mc(12-18 11:00~12-21 10:59) + k-go(12-18 23:59, 이미 지남) → 오늘은 k-mc 만
    c_pk = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["pokemon"])})
    ok([x["id"] for x in today(c_pk)["events"]] == ["k-mc"], "[E] 포켓몬 12-20 → k-mc 만(지난 k-go 제외)", today(c_pk)["events"])
    # 12-22 05:01 명조 — w-maint 진행 중(오늘) → 포함, 다른 날 일정 제외
    c_wu = my_ctx(ms(2026, 12, 22, 6, 0), {"nexa:favs:v1": favs_raw(["wuwa"])})
    ok([x["id"] for x in today(c_wu)["events"]] == ["w-maint"], "[E] 명조 12-22 → w-maint 오늘 일정", today(c_wu)["events"])
    # 캘린더에서 감춘 게임(calGames false)은 오늘 일정에서도 제외
    c_hide = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"]),
                                              "nexa:cal:games": json.dumps({"genshin": False})})
    ok(today(c_hide)["events"] == [], "[E] 캘린더에서 감춘 게임은 오늘 일정에서도 제외", today(c_hide)["events"])
    # 오늘 시작·오늘 마감(단일 날짜) 일정 — 12-16 12:00 원신 g-open(단일 시점)은 12-16 12:00 이전엔 오늘
    c_open = my_ctx(ms(2026, 12, 16, 9, 0), {"nexa:favs:v1": favs_raw(["genshin"])})
    ids_open = [x["id"] for x in today(c_open)["events"]]
    ok("g-open" in ids_open and "g-maint" in ids_open, "[E] 12-16 09:00 원신 → 오늘 시작(g-maint·g-open) 포함", ids_open)

    # ---------------- F. 새로 바뀐 피드 항목 ----------------
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"])})
    ok(today(c)["feed"] == ["g-quest", "g-code1", "g-open"], "[F] 원신 안 읽은 피드 3건", today(c)["feed"])
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"]),
                                        "nexa:feed:read:v1": json.dumps({"g-quest": 1700000000000, "g-code1": True})})
    ok(today(c)["feed"] == ["g-open"], "[F] 읽음(숫자·true) 2건 제외 → 1건", today(c)["feed"])
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"]),
                                        "nexa:feed:read:v1": json.dumps({"g-quest": 0, "g-code1": False, "g-open": "yes"})})
    ok(today(c)["feed"] == ["g-quest", "g-code1", "g-open"], "[F] 0·false·문자열은 읽음으로 보지 않음(feed 와 같은 규칙)", today(c)["feed"])
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"]),
                                        "nexa:feed:read:v1": json.dumps({"unknown-id": 1, "g-quest": 5})})
    ok(today(c)["feed"] == ["g-code1", "g-open"], "[F] 모르는 id 는 무시·아는 id 만 읽음 처리", today(c)["feed"])
    # 관심 밖 게임 피드 항목은 세지 않음
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["tft"])})
    ok(today(c)["feed"] == ["t-patch", "tft-191"], "[F] TFT 만 → TFT 피드 2건", today(c)["feed"])

    # ---------------- G. 0건 줄 숨김 · 모두 0건이면 카드 숨김 ----------------
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"])})
    html = H.html_of(c, "today-rows")
    ok('data-today-row="codes"' not in html, "[G] 0건인 쿠폰 줄은 숨김")
    ok('data-today-row="events"' in html and 'data-today-row="feed"' in html, "[G] 있는 줄만 표시")
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["gta-6"])})
    s = today(c)
    ok(s["state"] == "hidden" and s["total"] == 0, "[G] 모두 0건 → hidden", s)
    ok(H.hidden_of(c, "today-card") is True, "[G] 모두 0건이면 카드 자체를 숨김")
    tattr = c.eval("(__els['today-card'] && __els['today-card'].getAttribute) ? __els['today-card'].getAttribute('data-today-state') : null")
    ok(tattr == "hidden", "[G] data-today-state=hidden", tattr)
    # 마지막 한 줄마저 읽으면 카드가 사라짐 (tft: 피드 2건만 있음)
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["tft"]),
                                        "nexa:feed:read:v1": json.dumps({"t-patch": 1, "tft-191": 1})})
    ok(today(c)["state"] == "hidden" and H.hidden_of(c, "today-card") is True, "[G] 피드까지 다 읽으면 카드 숨김")

    # ---------------- H. 캘린더 게임 선택도 관심 게임 ----------------
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:cal:games": json.dumps({"tft": True})})
    s = today(c)
    ok(s["state"] == "summary" and s["interest"] == ["tft"] and s["feed"] == ["t-patch", "tft-191"],
       "[H] nexa:cal:games true 키 = 관심 게임(피드와 같은 규칙)", s)
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:cal:games": json.dumps({"tft": True, "genshin": True}),
                                        "nexa:favs:v1": favs_raw(["tft"])})
    ok(today(c)["interest"] == ["tft", "genshin"], "[H] 즐겨찾기 ∪ 캘린더 선택 중복 제거", today(c)["interest"])
    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:cal:games": json.dumps({"tft": False})})
    ok(today(c)["state"] == "onboarding", "[H] 캘린더 선택이 모두 false 면 관심 게임 없음")

    # ---------------- I. 피드 읽음 연동(즉시 감소) ----------------
    st = {"nexa:favs:v1": favs_raw(["genshin"])}
    c = H.my_ctx(ms(2026, 12, 20, 14, 2), st, with_sync=True)  # nexa-sync.js 포함(실제 페이지와 같은 경로)
    ok(today(c)["feed"] == ["g-quest", "g-code1", "g-open"], "[I] 초기 3건")
    H.set_raw(c, "nexa:feed:read:v1", json.dumps({"g-quest": 1766000000000}))
    fire_storage(c)
    ok(today(c)["feed"] == ["g-code1", "g-open"], "[I] storage 이벤트 직후 2건으로 즉시 감소", today(c)["feed"])
    ok(H.html_of(c, "today-rows").count("data-today-count=\"2\"") >= 1, "[I] 줄 배지 수도 2건으로 갱신")
    H.set_raw(c, "nexa:feed:read:v1", json.dumps({"g-quest": 1766000000000, "g-code1": 1766000000001}))
    c.eval("__fireWin('pageshow')")
    ok(today(c)["feed"] == ["g-open"], "[I] pageshow(bfcache 복귀) → 1건으로 즉시 감소", today(c)["feed"])
    H.set_raw(c, "nexa:feed:read:v1", json.dumps({"g-quest": 1, "g-code1": 1, "g-open": 1}))
    c.eval("__fireVisibility('visible')")
    ok(today(c)["feed"] == [], "[I] visibilitychange 복귀 → 0건", today(c)["feed"])
    ok('data-today-row="feed"' not in H.html_of(c, "today-rows"), "[I] 0건이 된 피드 줄은 사라짐")
    # 손상된 읽음 값 → 읽음 없음으로 계산하되 원본 키는 그대로
    c = H.my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"]), "nexa:feed:read:v1": "{broken",
                                            "nexa:feed:read:v1:backup": "OLD"}, with_sync=True)
    ok(today(c)["feed"] == ["g-quest", "g-code1", "g-open"], "[I] 손상된 읽음 값은 읽음 없음으로 계산")
    ok(H.raw(c, "nexa:feed:read:v1") == "{broken" and H.raw(c, "nexa:feed:read:v1:backup") == "OLD",
       "[I] MY 는 읽음 키 원본·백업을 건드리지 않음")
    # 없는 NexaSync(폴백 storage 경로)에서도 동작 — 하네스 기본 스텁을 지우고 인라인 스크립트 실행
    c = H.new_ctx(ms(2026, 12, 20, 14, 2), st, shared=True)
    c.eval("window.NexaSync = undefined;")
    c.eval(H.inline_script(H.PAGES["my"]))
    H.set_raw(c, "nexa:feed:read:v1", json.dumps({"g-quest": 1}))
    fire_storage(c)
    ok(today(c)["feed"] == ["g-code1", "g-open"], "[I] NexaSync 없이도 storage 이벤트로 즉시 감소", today(c)["feed"])

    # ---------------- J. 임박 배지 문구·색 일관성 ----------------
    css_my = re.search(r"\.my-today-tag\[data-k=\"imminent\"\]\s*\{([^}]*)\}", my_src)
    css_cal = re.search(r"\.ttag--imminent\s*\{([^}]*)\}", cal_src)
    ok(bool(css_my) and "var(--rose)" in css_my.group(1) and "rgba(255, 143, 156, .55)" in css_my.group(1),
       "[J] MY 임박 배지 = 로즈 테두리·배경", css_my.group(1) if css_my else None)
    ok(bool(css_cal) and "var(--rose)" in css_cal.group(1) and "rgba(255, 143, 156, .55)" in css_cal.group(1),
       "[J] 캘린더 임박 배지 = 같은 로즈 테두리·배경", css_cal.group(1) if css_cal else None)
    ok("html[data-theme=\"light\"] .my-today-tag[data-k=\"imminent\"]" in my_src and "#9e1f36" in my_src,
       "[J] 밝은 테마 임박 배지 색(#9e1f36) = 캘린더와 같은 값")
    ok("html[data-theme=\"light\"] .ttag--imminent" in cal_src and "#9e1f36" in cal_src,
       "[J] 캘린더 밝은 테마 임박 배지 색(#9e1f36)")
    ok('마감 임박 · " + h + "시간' in cal_src or "마감 임박 · " in cal_src, "[J] 캘린더 임박 문구 형식")
    ok('"마감 임박 · " + near.hours + "시간"' in my_src, "[J] MY 임박 문구가 같은 형식(마감 임박 · N시간)")

    # ---------------- K. 같은 탭 상태 변경 직후 ‘오늘 할 것’ 즉시 갱신(PR #77 리뷰 회귀) ----------------
    K_NOW = ms(2026, 12, 21, 2, 0)  # 실팰 SILVERPALACE1214(12-22 00:59 만료)까지 23시간

    def count_text(c):
        return H.text_of(c, "today-count")

    def brief(s):
        return {k: s[k] for k in ("state", "configured", "interest", "total", "rows")}

    # K1. 관심 게임 없음(onboarding) → ‘즐겨찾기 게임 추가하기’로 첫 게임 추가 → 즉시 집계 상태
    c = my_ctx(K_NOW, {}, with_sync=True)
    ok(today(c)["state"] == "onboarding" and H.hidden_of(c, "today-empty") is False,
       "[K] 시작: 즐겨찾기·캘린더 선택 모두 없음 → onboarding 안내", today(c)["state"])
    H.click_btn(c, {"data-fav-toggle": "silver-palace"})
    s = today(c)
    ok(s["state"] == "summary" and s["configured"] is True and s["interest"] == ["silver-palace"],
       "[K] 첫 게임 추가 직후(새로고침·창 전환·타이머 없이) onboarding → summary 즉시 전환", brief(s))
    ok(H.hidden_of(c, "today-empty") is True and H.hidden_of(c, "today-card") is False
       and H.hidden_of(c, "today-rows") is False,
       "[K] 추가 직후 안내 숨김·요약 카드 표시", (H.hidden_of(c, "today-empty"), H.hidden_of(c, "today-card")))
    first_hours = s["codes"][0]["hours"] if s["codes"] else None
    ok([x["code"] for x in s["codes"]] == ["SILVERPALACE1214"] and first_hours == 23,
       "[K] 추가 직후 쿠폰 집계 1개(23시간) 즉시 반영", s["codes"])
    html = H.html_of(c, "today-rows")
    ok('data-today-row="codes"' in html and 'data-today-row="feed"' in html and 'data-today-row="events"' not in html,
       "[K] 추가 직후 줄 = 쿠폰·피드(실팰 오늘 일정 없음) 즉시 렌더", html[:160])
    ok(s["total"] == 3 and count_text(c) == "3개",
       "[K] 추가 직후 상단 합계 3개 = 실제 집계(쿠폰 1+일정 0+피드 2)", (count_text(c), s["total"]))
    ok('data-today-count="1"' in html and 'data-today-count="2"' in html,
       "[K] 추가 직후 줄별 배지 수 즉시 갱신(쿠폰 1·피드 2)")

    # 마지막 게임 삭제 → 즉시 onboarding
    H.click_btn(c, {"data-fav-remove": "silver-palace"})
    s = today(c)
    ok(s["state"] == "onboarding" and s["configured"] is False and s["interest"] == [],
       "[K] 마지막 게임 삭제 직후(같은 탭) 즉시 onboarding", brief(s))
    ok(H.hidden_of(c, "today-empty") is False and H.hidden_of(c, "today-rows") is True,
       "[K] 삭제 직후 안내 표시·요약 줄 비움", (H.hidden_of(c, "today-empty"), H.hidden_of(c, "today-rows")))
    ok(count_text(c) == "—", "[K] 삭제 직후 상단 합계 —", count_text(c))

    # 되돌리기(방금 삭제한 게임 복원) 직후 → 즉시 summary
    H.click_btn(c, {"data-fav-undo-last": ""})
    s = today(c)
    ok(s["state"] == "summary" and s["interest"] == ["silver-palace"]
       and [x["code"] for x in s["codes"]] == ["SILVERPALACE1214"],
       "[K] 되돌리기 직후(같은 탭) 즉시 summary·쿠폰 행 복귀", brief(s))
    ok('data-today-row="codes"' in H.html_of(c, "today-rows") and count_text(c) == "3개" and s["total"] == 3,
       "[K] 되돌리기 직후 쿠폰 줄·합계 일치", (count_text(c), s["total"]))

    # 담기 되돌리기(추가 취소) → 즉시 onboarding
    c = my_ctx(K_NOW, {}, with_sync=True)
    H.click_btn(c, {"data-fav-toggle": "genshin"})
    ok(today(c)["state"] == "summary", "[K] 원신 추가 직후 summary", today(c)["state"])
    H.click_btn(c, {"data-fav-undo-last": ""})
    s = today(c)
    ok(s["state"] == "onboarding" and s["interest"] == [],
       "[K] 담기 되돌리기(추가 취소) 직후 즉시 onboarding", brief(s))

    # K2. 즐겨찾기에서 빼도 캘린더에서 계속 선택된 게임은 관심 게임 유지
    c = my_ctx(K_NOW, {"nexa:favs:v1": favs_raw(["silver-palace"]),
                       "nexa:cal:games": json.dumps({"silver": True})}, with_sync=True)
    ok(today(c)["interest"] == ["silver-palace"], "[K] 시작: 즐겨찾기+캘린더 선택 실팰 → 관심 게임 1개")
    H.click_btn(c, {"data-fav-remove": "silver-palace"})
    s = today(c)
    ok(s["state"] == "summary" and s["interest"] == ["silver-palace"],
       "[K] 즐겨찾기에서 빼도 캘린더 선택 게임은 관심 게임으로 유지", brief(s))
    ok([x["code"] for x in s["codes"]] == ["SILVERPALACE1214"]
       and 'data-today-row="codes"' in H.html_of(c, "today-rows") and H.hidden_of(c, "today-empty") is True,
       "[K] 캘린더 선택 유지 → 쿠폰 요약 유지·안내 아님", s["codes"])

    # K3. 쿠폰 사용 체크·해제 직후 요약 즉시 갱신 (2026-12-21 02:00 KST)
    c = my_ctx(K_NOW, {"nexa:favs:v1": favs_raw(["silver-palace"])}, with_sync=True)
    s0 = today(c)
    ok([x["code"] for x in s0["codes"]] == ["SILVERPALACE1214"] and s0["total"] == 3 and count_text(c) == "3개",
       "[K] 쿠폰 사용 전: 마감 쿠폰 1개(23시간)·합계 3", brief(s0))
    c.eval("__fireChange('silver:SILVERPALACE1214', true)")
    s1 = today(c)
    ok(s1["codes"] == [],
       "[K] 사용 체크 직후(타이머·새로고침 없이) 마감 쿠폰 0개", s1["codes"])
    html1 = H.html_of(c, "today-rows")
    ok('data-today-row="codes"' not in html1 and 'data-today-row="feed"' in html1,
       "[K] 사용 체크 직후 쿠폰 행 즉시 사라지고 피드 행만 남음", html1[:160])
    ok(s1["total"] == 2 and count_text(c) == "2개" and s1["rows"] == 1,
       "[K] 사용 체크 직후 합계 3→2 즉시 반영", (s1["total"], count_text(c), s1["rows"]))
    used = json.loads(H.raw(c, "nexa:codes:used") or "{}")
    ok(used.get("silver:SILVERPALACE1214") is True,
       "[K] 사용 체크 저장값(nexa:codes:used) 일치", used)
    c.eval("__fireChange('silver:SILVERPALACE1214', false)")
    s2 = today(c)
    first_hours2 = s2["codes"][0]["hours"] if s2["codes"] else None
    ok([x["code"] for x in s2["codes"]] == ["SILVERPALACE1214"] and first_hours2 == 23,
       "[K] 사용 해제 직후 마감 쿠폰 1개(23시간) 복귀", s2["codes"])
    ok('data-today-row="codes"' in H.html_of(c, "today-rows") and s2["total"] == 3 and count_text(c) == "3개",
       "[K] 사용 해제 직후 쿠폰 행·합계 2→3 즉시 복귀", (s2["total"], count_text(c)))

    # K4. 그 외 같은 탭·동기화 경로 — 모두 지우기, 캘린더 게임 선택 동기화, 숙제 초기화
    c = my_ctx(K_NOW, {"nexa:favs:v1": favs_raw(["silver-palace"])}, with_sync=True)
    ok(today(c)["state"] == "summary", "[K] 모두 지우기 전: summary")
    H.click_btn(c, {"data-wipe-all": ""})
    H.click_btn(c, {"data-wipe-confirm": ""})
    s = today(c)
    ok(s["state"] == "onboarding" and s["interest"] == [] and H.raw(c, "nexa:favs:v1") is None,
       "[K] MY 기록 모두 지우기 직후 즉시 onboarding", brief(s))
    ok(H.hidden_of(c, "today-empty") is False and H.hidden_of(c, "today-rows") is True,
       "[K] 모두 지우기 직후 안내 표시·요약 줄 비움")

    c = my_ctx(K_NOW, {}, with_sync=True)
    ok(today(c)["state"] == "onboarding", "[K] 캘린더 동기화 전: onboarding")
    H.set_raw(c, "nexa:cal:games", json.dumps({"silver": True}))
    c.eval("window.NexaSync.emit('nexa:cal:games')")
    s = today(c)
    ok(s["state"] == "summary" and s["interest"] == ["silver-palace"]
       and [x["code"] for x in s["codes"]] == ["SILVERPALACE1214"],
       "[K] 캘린더 게임 선택 변경 동기화 직후 즉시 summary", brief(s))

    c = my_ctx(ms(2026, 12, 20, 14, 2), {"nexa:favs:v1": favs_raw(["genshin"])}, with_sync=True)
    ok([x["id"] for x in today(c)["events"]] == ["g-quest"], "[K] 원신 12-20 동기화 전 오늘 일정 g-quest",
       today(c)["events"])
    H.set_raw(c, "nexa:cal:games", json.dumps({"genshin": False}))
    c.eval("window.NexaSync.emit('nexa:cal:games')")
    ok(today(c)["events"] == [], "[K] 캘린더에서 원신 감춤 동기화 직후 오늘 일정 즉시 제거", today(c)["events"])

    c = my_ctx(K_NOW, {"nexa:favs:v1": favs_raw(["silver-palace"])}, with_sync=True)
    H.click_btn(c, {"data-reset-now": ""})
    s = today(c)
    ok(s["state"] == "summary" and [x["code"] for x in s["codes"]] == ["SILVERPALACE1214"],
       "[K] 숙제 초기화(체크 모두 비우기) 뒤에도 요약 유지", brief(s))

    print()
    if problems:
        print(f"[041-E 오늘 할 것 요약] 실패 {len(problems)}건 / 검사 {checks}건")
        return 1
    print(f"[041-E 오늘 할 것 요약] 통과 {checks}건 — 오늘 마감 쿠폰·오늘 일정·새 피드 항목·읽음 즉시 연동·0건 숨김 OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
