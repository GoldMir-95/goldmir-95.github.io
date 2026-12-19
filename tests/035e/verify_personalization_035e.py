#!/usr/bin/env python3
"""035-E ② 개인화 기본값 정리 — 관심 게임 ‘미설정’과 ‘명시적 0개’를 구분하고,
미설정이면 전체 일정을 보여 주는지 검증합니다.

    python3 tests/035e/verify_personalization_035e.py

시나리오 (QuickJS 고정 시각 · 실제 피드/캘린더 인라인 스크립트 실행)
  A. 피드
    1) 저장 키 없음(미설정): interestSummary.unset=true · configured=false ·
       안내 “관심 게임 미설정 — 전체 게임 업데이트”, 레일 숫자 “전체”, 전체 일정 표시
       (저장된 필터 favOnly=true 여도 전체 일정).
    2) 명시적 0개(nexa:favs:v1=[] 또는 nexa:cal:games 모두 false): unset=false · configured=true ·
       안내 “0개 (모두 해제한 상태)”, 레일 숫자 “0개” — 미설정과 문구가 다름. 전체 타임라인은 그대로.
    3) 즐겨찾기 1개: unset=false · total=1 · 안내 “관심 게임 1개”.
    4) 보기 필터 키(nexa:cal:view:v1)만 있음: 미설정으로 간주(전체).
    5) 손상된 즐겨찾기: 백업 키(key:backup) 보관 · 원본 보존 · 미설정으로 전체 일정.
    6) 다른 탭에서 즐겨찾기가 생기고 사라지면 미설정↔설정 문구가 즉시 바뀜.
  B. 캘린더
    1) 저장 키 없음(미설정): viewMode=unset · 7개 체크 · 전체 일정 표시 ·
       상태 안내 “아직 설정하지 않아 전체 게임 일정”.
    2) 명시적 0개(과거 nexa:cal:games 모두 false / 새 보기 필터 모두 false):
       viewMode=none · 0개 체크 · 일정 없음 안내 “모든 게임을 해제한 상태”.
    3) 과거 부분 지도 {genshin:true}: 기존 동작(7개 체크) 유지, viewMode=all.
    4) 미설정에서 하나 해제 → subset, 다시 켜면 all(더 이상 unset 아님).
    5) 명시적 0개에서 ‘전체 보기’ → all · 7개 체크 · 안내 숨김.
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = int(datetime.datetime(2026, 12, 19, 22, 0, tzinfo=KST).timestamp() * 1000)
CAL_KEYS = ["genshin", "starrail", "wuwa", "silver", "pokemon", "tft", "ananta"]
FAVS = "nexa:favs:v1"
CAL = "nexa:cal:games"
VIEW = "nexa:cal:view:v1"


def jget(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))


def run() -> tuple[list[str], int, dict]:
    problems: list[str] = []
    checks = 0
    facts: dict = {}

    def ok(cond: bool, msg: str):
        nonlocal checks
        checks += 1
        if not cond:
            problems.append(msg)

    # ================================================================ A. 피드
    def item_count(ctx):
        return int(ctx.eval("String(window.__NEXAFEED__.filtered().length)"))

    def feed_snap(ctx):
        n = item_count(ctx)
        return jget(ctx, """({
          sum: window.__NEXAFEED__.interestSummary(),
          state: { favOnly: window.__NEXAFEED__.getState().favOnly },
          filtered: window.__NEXAFEED__.filtered().length,
          noteHtml: String(__els["favs-note"].innerHTML),
          noteText: String(__els["favs-note"].textContent),
          rail: String(__els["rail-fav"].innerHTML),
          railNote: String(__els["rail-fav-note"].textContent),
          railCount: String(__els["rail-fav-count"].textContent),
          toggleDisabled: !!__els["favs-toggle"].disabled,
          groupsHtml: String(__els["feed-groups"].innerHTML),
          cards: (String(__els["feed-groups"].innerHTML).match(/<article class="fd/g) || []).length
        })""")

    # A-1. 저장 키 없음 (미설정)
    c1 = H.feed_ctx(NOW, {})
    s1 = feed_snap(c1)
    total_items = s1["filtered"]
    facts["A_unset"] = {k: s1[k] for k in ("filtered", "cards", "noteText", "railNote", "railCount", "toggleDisabled")}
    facts["A_unset"]["sum_unset"] = s1["sum"].get("unset")
    facts["A_unset"]["sum_configured"] = s1["sum"].get("configured")
    ok(s1["sum"].get("unset") is True and s1["sum"].get("configured") is False,
       f"[A-1] 저장 키가 없으면 미설정(unset=true, configured=false)이어야 합니다: {s1['sum']}")
    ok(s1["sum"]["total"] == 0 and s1["sum"]["favCount"] == 0 and s1["sum"]["calCount"] == 0,
       f"[A-1] 미설정 집계 total/fav/cal 은 0이어야 합니다: {s1['sum']}")
    ok("미설정" in s1["noteHtml"] and "전체 게임" in s1["noteHtml"] and "/ko/#my-games" in s1["noteHtml"] and "/my/" in s1["noteHtml"],
       f"[A-1] 미설정 안내 문구/링크 오류: {s1['noteHtml'][:220]}")
    ok("전체" in s1["railCount"], f"[A-1] 미설정 레일 숫자는 ‘전체’여야 합니다: {s1['railCount']!r}")
    ok("전체 게임" in s1["railNote"], f"[A-1] 미설정 레일 안내 오류: {s1['railNote']}")
    ok("/my/" in s1["rail"], f"[A-1] 미설정 레일 설정 링크(/my/) 누락: {s1['rail'][:160]}")
    ok(s1["toggleDisabled"] is True, "[A-1] 미설정에서 ‘내 관심 게임만 보기’는 비활성이어야 합니다")
    ok(s1["filtered"] == total_items and s1["cards"] == total_items and total_items > 0,
       f"[A-1] 미설정이면 전체 일정이 보여야 합니다: filtered={s1['filtered']} cards={s1['cards']}")
    # 전체 게임이 섞여 있는지(특정 게임만 남지 않음)
    ok(s1["groupsHtml"].count('data-g="genshin"') > 0 and s1["groupsHtml"].count('data-g="wuwa"') > 0
       and s1["groupsHtml"].count('data-g="lol"') > 0,
       "[A-1] 미설정 전체 일정에 여러 게임이 포함되어야 합니다")
    c1.eval("window.__NEXAFEED__.toggleFavs()")
    ok(c1.eval("window.__NEXAFEED__.getState().favOnly") is False,
       "[A-1] 미설정에서 toggleFavs 가 favOnly 를 켰습니다")

    # A-1b. 미설정 + 저장된 필터 favOnly=true → 전체 일정
    c1b = H.feed_ctx(NOW, {"nexa:feed:filters:v1": json.dumps({"tab": "all", "game": "all", "type": "all", "q": "", "favOnly": True})})
    s1b = feed_snap(c1b)
    ok(s1b["filtered"] == total_items,
       f"[A-1b] 미설정에서 저장된 관심 게임 필터가 일정을 숨겼습니다: {s1b['filtered']} / {total_items}")
    ok(s1b["sum"].get("unset") is True, "[A-1b] 미설정 플래그 누락")

    # A-2. 명시적 0개 — nexa:favs:v1 = []
    c2 = H.feed_ctx(NOW, {FAVS: "[]"})
    s2 = feed_snap(c2)
    facts["A_zero_favs"] = {k: s2[k] for k in ("filtered", "noteText", "railNote", "railCount", "toggleDisabled")}
    facts["A_zero_favs"]["sum_unset"] = s2["sum"].get("unset")
    ok(s2["sum"].get("unset") is False and s2["sum"].get("configured") is True,
       f"[A-2] favs=[] 는 명시적 0개(unset=false, configured=true)여야 합니다: {s2['sum']}")
    ok("0개" in s2["noteHtml"] and "모두 해제" in s2["noteHtml"] and "미설정" not in s2["noteHtml"],
       f"[A-2] 명시적 0개 안내 문구 오류: {s2['noteHtml'][:220]}")
    ok(s2["railCount"].strip() == "0개", f"[A-2] 명시적 0개 레일 숫자는 ‘0개’여야 합니다: {s2['railCount']!r}")
    ok("모두 해제" in s2["railNote"] and "아직 설정하지 않" not in s2["railNote"],
       f"[A-2] 명시적 0개 레일 안내 오류: {s2['railNote']}")
    ok(s2["toggleDisabled"] is True, "[A-2] 0개에서 토글은 비활성이어야 합니다")
    ok(s2["noteHtml"] != s1["noteHtml"], "[A-2] 미설정과 0개 설정의 안내 문구가 구분되지 않습니다")

    # A-2b. 명시적 0개 — 과거 캘린더 저장값 모두 false
    cal_zero = json.dumps({k: False for k in CAL_KEYS})
    c2b = H.feed_ctx(NOW, {CAL: cal_zero})
    s2b = feed_snap(c2b)
    ok(s2b["sum"].get("unset") is False and s2b["sum"]["total"] == 0,
       f"[A-2b] 캘린더 모두 false 는 명시적 0개여야 합니다: {s2b['sum']}")
    ok("모두 해제" in s2b["noteHtml"], f"[A-2b] 0개 안내 문구 오류: {s2b['noteHtml'][:200]}")

    # A-2c. 빈 캘린더 객체 {} — 키는 있으나 선택 0 (기존 계약 유지 + 명시적 0)
    c2c = H.feed_ctx(NOW, {CAL: "{}"})
    s2c = feed_snap(c2c)
    ok(s2c["sum"]["total"] == 0 and s2c["sum"].get("unset") is False,
       f"[A-2c] 빈 캘린더 객체는 total 0 · 명시적 상태여야 합니다: {s2c['sum']}")

    # A-3. 즐겨찾기 1개
    c3 = H.feed_ctx(NOW, {FAVS: json.dumps([{"slug": "genshin"}])})
    s3 = feed_snap(c3)
    facts["A_one"] = {"filtered": s3["filtered"], "noteText": s3["noteText"], "unset": s3["sum"].get("unset")}
    ok(s3["sum"].get("unset") is False and s3["sum"]["total"] == 1 and s3["sum"]["favCount"] == 1,
       f"[A-3] 즐겨찾기 1개 집계 오류: {s3['sum']}")
    ok("관심 게임 1개" in s3["noteText"] and "즐겨찾기 1" in s3["noteText"],
       f"[A-3] 즐겨찾기 1개 안내 오류: {s3['noteText']}")

    # A-4. 보기 필터 키만 있음 → 미설정(전체)
    c4 = H.feed_ctx(NOW, {VIEW: json.dumps({"wuwa": False, "starrail": False})})
    s4 = feed_snap(c4)
    facts["A_view_only"] = {"unset": s4["sum"].get("unset"), "filtered": s4["filtered"], "noteText": s4["noteText"]}
    ok(s4["sum"].get("unset") is True and s4["sum"]["total"] == 0,
       f"[A-4] 보기 필터 키만 있으면 미설정(관심 0·unset)이어야 합니다: {s4['sum']}")
    ok(s4["filtered"] == total_items and "전체 게임" in s4["noteHtml"],
       f"[A-4] 보기 필터만 있을 때 전체 일정이 보여야 합니다: {s4['filtered']}/{total_items}")

    # A-5. 손상된 즐겨찾기 → 백업·원본 보존·미설정
    c5 = H.feed_ctx(NOW, {FAVS: "{broken-json"})
    s5 = feed_snap(c5)
    backup = c5.eval(f"window.localStorage.getItem({json.dumps(FAVS + ':backup')})")
    raw5 = c5.eval(f"window.localStorage.getItem({json.dumps(FAVS)})")
    facts["A_corrupt"] = {"unset": s5["sum"].get("unset"), "backup": backup, "raw": raw5, "filtered": s5["filtered"]}
    ok(backup == "{broken-json", f"[A-5] 손상된 즐겨찾기 원본을 백업 키에 보관해야 합니다: {backup!r}")
    ok(raw5 == "{broken-json", f"[A-5] 손상된 즐겨찾기 원본 키를 변형했습니다: {raw5!r}")
    ok(s5["sum"].get("unset") is True and s5["filtered"] == total_items,
       f"[A-5] 손상된 값만 있으면 미설정(전체 일정)이어야 합니다: {s5['sum']} filtered={s5['filtered']}")

    # A-6. 다른 탭에서 즐겨찾기 변화 → 미설정↔설정 즉시 반영
    c6 = H.feed_ctx(NOW, {}, with_sync=True)
    c6.eval(f"window.localStorage.setItem({json.dumps(FAVS)}, JSON.stringify([{{slug:'wuwa'}}])); window.NexaSync.emit({json.dumps(FAVS)});")
    s6a = feed_snap(c6)
    ok(s6a["sum"].get("unset") is False and s6a["sum"]["total"] == 1 and "관심 게임 1개" in s6a["noteText"],
       f"[A-6] 즐겨찾기 추가 동기화 오류: {s6a['sum']} / {s6a['noteText']}")
    c6.eval(f"window.localStorage.removeItem({json.dumps(FAVS)}); window.NexaSync.emit({json.dumps(FAVS)});")
    s6b = feed_snap(c6)
    ok(s6b["sum"].get("unset") is True and "미설정" in s6b["noteHtml"] and s6b["filtered"] == total_items,
       f"[A-6] 즐겨찾기 삭제 후 미설정 복귀 오류: {s6b['sum']} / {s6b['noteHtml'][:160]}")

    # ================================================================ B. 캘린더
    def cal_snap(ctx):
        return jget(ctx, """({
          view: (window.__NEXACAL__ && window.__NEXACAL__.getViewState) ? window.__NEXACAL__.getViewState() : null,
          checked: __calChecked(),
          noteHidden: !!document.getElementById("view-state-note").hidden,
          noteText: String(document.getElementById("view-state-note").textContent),
          upcoming: String(document.getElementById("upcoming").innerHTML),
          listCount: String(document.getElementById("list-count").textContent),
          viewRaw: window.localStorage.getItem("nexa:cal:view:v1"),
          calRaw: window.localStorage.getItem("nexa:cal:games")
        })""")

    def vw(snap):
        return snap["view"] if isinstance(snap["view"], dict) else {}

    # B-1. 저장 키 없음 (미설정)
    k1 = H.calendar_ctx(NOW, {})
    b1 = cal_snap(k1)
    facts["B_unset"] = {"mode": vw(b1).get("mode"), "checked": len(b1["checked"]),
                        "note": b1["noteText"], "listCount": b1["listCount"]}
    ok(isinstance(b1["view"], dict) and vw(b1).get("mode") == "unset",
       f"[B-1] 저장 키가 없으면 viewMode=unset 이어야 합니다: {b1['view']}")
    ok(len(b1["checked"]) == 7 and set(vw(b1).get("games", [])) == set(CAL_KEYS),
       f"[B-1] 미설정이면 7개 게임 모두 보여야 합니다: checked={b1['checked']}")
    ok(b1["noteHidden"] is False and "아직 설정하지 않아 전체 게임" in b1["noteText"],
       f"[B-1] 미설정 상태 안내 오류: hidden={b1['noteHidden']} text={b1['noteText']!r}")
    ok('class="day-group"' in b1["upcoming"] and b1["upcoming"].count('class="day-group"') >= 2,
       f"[B-1] 미설정이면 전체 일정이 보여야 합니다: {b1['upcoming'][:120]}")
    ok(b1["viewRaw"] is None and b1["calRaw"] is None,
       f"[B-1] 방문만으로 저장값을 쓰면 안 됩니다: view={b1['viewRaw']} cal={b1['calRaw']}")
    ok("7개 게임" in b1["listCount"], f"[B-1] 목록 요약에 7개 게임이 보여야 합니다: {b1['listCount']}")

    # B-2. 명시적 0개 — 과거 nexa:cal:games 모두 false
    k2 = H.calendar_ctx(NOW, {CAL: cal_zero})
    b2 = cal_snap(k2)
    facts["B_zero_legacy"] = {"mode": b2["view"]["mode"] if b2["view"] else None, "checked": len(b2["checked"]),
                              "note": b2["noteText"], "listCount": b2["listCount"]}
    ok(isinstance(b2["view"], dict) and vw(b2).get("mode") == "none",
       f"[B-2] 과거 모두 false 지도는 viewMode=none 이어야 합니다: {b2['view']}")
    ok(len(b2["checked"]) == 0 and vw(b2).get("games") == [],
       f"[B-2] 명시적 0개면 보이는 게임이 없어야 합니다: {b2['checked']} {b2['view']}")
    ok(b2["noteHidden"] is False and "모든 게임을 해제한 상태" in b2["noteText"],
       f"[B-2] 명시적 0개 안내 오류: hidden={b2['noteHidden']} text={b2['noteText']!r}")
    ok("모든 게임을 해제한 상태" in b2["upcoming"] and 'class="day-group"' not in b2["upcoming"],
       f"[B-2] 명시적 0개면 일정이 비어 있고 전용 안내가 나와야 합니다: {b2['upcoming'][:200]}")
    ok("0개 게임" in b2["listCount"], f"[B-2] 목록 요약이 0개 게임이어야 합니다: {b2['listCount']}")
    ok(k2.eval(f"window.localStorage.getItem({json.dumps(CAL)})") == cal_zero,
       "[B-2] 과거 저장값은 읽기 전용으로 보존해야 합니다 (변형됨)")

    # B-2b. 명시적 0개 — 새 보기 필터 모두 false
    k2b = H.calendar_ctx(NOW, {VIEW: cal_zero})
    b2b = cal_snap(k2b)
    ok(vw(b2b).get("mode") == "none" and len(b2b["checked"]) == 0 and "모든 게임을 해제한 상태" in b2b["noteText"],
       f"[B-2b] 새 보기 필터 모두 false → none 오류: {b2b['view']} {b2b['noteText']}")

    # B-3. 과거 부분 지도 {genshin:true} — 기존 회귀 동작(7개 체크) 유지, mode=all
    k3 = H.calendar_ctx(NOW, {CAL: json.dumps({"genshin": True})})
    b3 = cal_snap(k3)
    facts["B_legacy_partial"] = {"mode": b3["view"]["mode"] if b3["view"] else None, "checked": len(b3["checked"])}
    ok(len(b3["checked"]) == 7, f"[B-3] 과거 부분 지도는 기존처럼 7개 체크여야 합니다: {b3['checked']}")
    ok(vw(b3).get("mode") == "all", f"[B-3] 과거 부분 지도(7개 표시)는 all 이어야 합니다: {b3['view']}")
    ok(b3["noteHidden"] is True, f"[B-3] 전체 표시 상태에서는 미설정/0개 안내를 숨겨야 합니다: {b3['noteText']}")

    # B-4. 미설정에서 하나 해제 → subset, 다시 켜면 all (더 이상 unset 아님)
    k4 = H.calendar_ctx(NOW, {})
    k4.eval('__calToggle("wuwa")')
    b4a = cal_snap(k4)
    ok(vw(b4a).get("mode") == "subset" and b4a["noteHidden"] is True,
       f"[B-4] 하나 해제 뒤 subset·안내 숨김 오류: {b4a['view']} hidden={b4a['noteHidden']}")
    k4.eval('__calToggle("wuwa")')
    b4b = cal_snap(k4)
    ok(vw(b4b).get("mode") == "all" and len(b4b["checked"]) == 7 and b4b["noteHidden"] is True,
       f"[B-4] 다시 전체로 켜면 all·안내 숨김이어야 합니다: {b4b['view']} checked={len(b4b['checked'])}")
    ok(b4b["viewRaw"] == "{}", f"[B-4] 전체로 켰을 때 보기 필터 저장값은 {{}} 여야 합니다: {b4b['viewRaw']}")
    ok(b4b["calRaw"] is None, "[B-4] 보기 필터 조작이 과거 nexa:cal:games 를 쓰면 안 됩니다")

    # B-5. 명시적 0개에서 전체 보기 → all
    k5 = H.calendar_ctx(NOW, {CAL: cal_zero})
    k5.eval("window.resetGames()")
    b5 = cal_snap(k5)
    ok(vw(b5).get("mode") == "all" and len(b5["checked"]) == 7 and b5["noteHidden"] is True,
       f"[B-5] 전체 보기 뒤 all·7개·안내 숨김 오류: {b5['view']} checked={len(b5['checked'])} note={b5['noteText']!r}")
    ok(b5["calRaw"] == cal_zero, "[B-5] 전체 보기가 과거 저장값을 변형했습니다")

    return problems, checks, facts


def main() -> int:
    problems, checks, facts = run()
    if problems:
        print(f"[035-E 개인화 기본값] 실패 {len(problems)}건 / 검사 {checks}건")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"[035-E 개인화 기본값] 통과 {checks}건 — 피드 미설정/명시적 0개 구분·전체 일정 표시, 캘린더 viewMode unset/none 구분 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
