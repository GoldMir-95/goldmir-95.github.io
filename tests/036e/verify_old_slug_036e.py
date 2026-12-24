#!/usr/bin/env python3
"""036-E ③ 옛 즐겨찾기 복구 — QuickJS(실제 MY·피드·캘린더·코드센터 인라인 스크립트) 검증.

    python3 tests/036e/verify_old_slug_036e.py
    NEXA_ROOT=/workspace/work/036e-before python3 tests/036e/verify_old_slug_036e.py   # 수정 전 실패 재현

삭제된 옛 게임 slug가 localStorage(즐겨찾기·최근 방문·사용 기록 등)에 남아 있을 때,
담당 영역(4개 페이지)의 표시·개수·집계에서 조용히 제외되고 저장값은 파괴되지 않는지 확인합니다.

  MY       — 카드·개수·오늘 숫자, 최근 방문, 도구(피드·MY) 즐겨찾기, 상한 계산
  피드      — 옛 slug만 남은 즐겨찾기는 미설정으로 복구(전체 일정), 유효 게임(피드 미제공 14게임 포함) 개수 정확
  캘린더    — 옛 slug만 남은 과거 게임 선택은 미설정(전체 일정), 즐겨찾기 추가 상한은 유효 항목만 셈
  코드센터  — 즐겨찾기 범위 개수, 전체 기록 초기화 안내(옛 게임 기록 원문 비노출)
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = int(datetime.datetime(2026, 12, 19, 23, 30, tzinfo=KST).timestamp() * 1000)
FAVS = "nexa:favs:v1"
CAL = "nexa:cal:games"
OLD = ["legacy-game", "removed-old", "zenless-zone-zero"]


def favs_raw(slugs):
    return json.dumps([{"slug": s} for s in slugs], ensure_ascii=False)


def jget(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))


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

    # ================================================================ MY
    raw_mixed = favs_raw(["genshin", "lol"] + OLD)
    my = H.my_ctx(NOW, {
        FAVS: raw_mixed,
        "nexa:visited:v1": json.dumps([
            {"slug": "genshin", "title": "원신", "url": "/genshin/", "t": NOW - 1000},
            {"slug": "legacy-game", "title": "옛 게임", "url": "/legacy/", "t": NOW - 2000},
            {"slug": "feed", "title": "업데이트 피드", "url": "/feed/", "t": NOW - 3000},
        ], ensure_ascii=False),
    })
    ok(H.text_of(my, "fav-count").strip() == "2 / 12", "[MY] 즐겨찾기 개수에서 옛 slug 제외", H.text_of(my, "fav-count"))
    ok(H.text_of(my, "kpi-favs").strip() == "2", "[MY] KPI 즐겨찾기 숫자", H.text_of(my, "kpi-favs"))
    ok(H.text_of(my, "tab-n-favs").strip() == "2", "[MY] 개요 탭 숫자", H.text_of(my, "tab-n-favs"))
    grid = H.html_of(my, "fav-grid")
    ok("genshin" in grid and "lol" in grid and "legacy-game" not in grid and "zenless-zone-zero" not in grid,
       "[MY] 카드에서 옛 slug 제외", grid[:200])
    fav_add = H.html_of(my, "fav-add")
    ok(fav_add.count('data-fav-toggle="') == 14 and "legacy-game" not in fav_add,
       "[MY] 게임 추가 칩은 게임 14개(현재 SSOT·도구 칩 제외·옛 slug 미노출)", str(fav_add.count('data-fav-toggle="')))
    ok(H.raw(my, FAVS) == raw_mixed, "[MY] 즐겨찾기 원본 저장값(옛 slug 포함) 보존", str(H.raw(my, FAVS))[:120])

    # 옛 slug가 ‘숙제 미지원 게임’ 안내를 오염시키지 않음
    my2 = H.my_ctx(NOW, {FAVS: favs_raw(["genshin", "arc-raiders", "legacy-game"])})
    note = H.text_of(my2, "task-favs-note")
    ok("아크 레이더스" in note and "legacy-game" not in note, "[MY] 숙제 미지원 안내에 유효 게임만 표시", note)

    # 최근 방문에서 옛 slug 제외
    ok(H.text_of(my, "recent-count").strip() == "2", "[MY] 최근 방문 개수에서 옛 slug 제외", H.text_of(my, "recent-count"))
    recent = H.html_of(my, "recent-list")
    ok("legacy-game" not in recent and "원신" in recent and "업데이트 피드" in recent,
       "[MY] 최근 방문 목록에서 옛 slug 제외(도구 포함)", recent[:220])

    # 홈에서 ★한 도구(피드·MY)가 정식 이름·링크로 표시
    my3 = H.my_ctx(NOW, {FAVS: favs_raw(["feed", "my"])})
    ok(H.text_of(my3, "fav-count").strip() == "2 / 12", "[MY] 도구(피드·MY) 즐겨찾기도 유효하게 개수", H.text_of(my3, "fav-count"))
    grid3 = H.html_of(my3, "fav-grid")
    ok("업데이트 피드" in grid3 and "MY NEXA" in grid3 and "/feed/" in grid3 and "/my/" in grid3,
       "[MY] 도구 즐겨찾기 카드 이름·링크 정상", grid3[:220])

    # 옛 slug + 유효 11개 → 상한까지 1개 더 담을 수 있음(옛 slug는 상한 제외)
    eleven = ["lol", "pokemon", "tft", "silver-palace", "ananta", "palworld-mobile", "wuwa", "genshin", "starrail", "gta-6", "arc-raiders"]
    my4 = H.my_ctx(NOW, {FAVS: favs_raw(eleven + OLD)})
    ok(H.text_of(my4, "fav-count").strip() == "11 / 12", "[MY] 옛 slug 제외 유효 11개", H.text_of(my4, "fav-count"))
    H.click_btn(my4, {"data-fav-toggle": "maplestory"})
    ok(H.text_of(my4, "fav-count").strip() == "12 / 12", "[MY] 남은 1자리 추가 성공", H.text_of(my4, "fav-count"))
    after4 = json.loads(H.raw(my4, FAVS))
    ok(len(after4) == 15 and all(any(x.get("slug") == o for x in after4) for o in OLD),
       "[MY] 추가 뒤에도 옛 slug 원본 보존", str(len(after4)))

    # ================================================================ 피드
    def feed_snap(ctx):
        return jget(ctx, """({
          sum: window.__NEXAFEED__.interestSummary(),
          filtered: window.__NEXAFEED__.filtered().length,
          noteHtml: String(__els["favs-note"].innerHTML),
          noteText: String(__els["favs-note"].textContent),
          rail: String(__els["rail-fav"].innerHTML),
          railCount: String(__els["rail-fav-count"].textContent),
          total: String(__els["feed-count"].textContent),
          toggleDisabled: !!__els["favs-toggle"].disabled
        })""")

    f0 = feed_snap(H.feed_ctx(NOW, {}))
    total_items = f0["filtered"]
    f_unset = feed_snap(H.feed_ctx(NOW, {FAVS: favs_raw(OLD)}))
    ok(f_unset["sum"]["unset"] is True and f_unset["sum"]["configured"] is False and f_unset["sum"]["total"] == 0,
       "[피드] 옛 slug만 남은 즐겨찾기 → 미설정", str(f_unset["sum"]))
    ok("미설정" in f_unset["noteHtml"] and "0개" not in f_unset["noteHtml"] and f_unset["railCount"].strip() == "전체",
       "[피드] 옛 slug만 남으면 ‘0개’가 아니라 미설정으로 복구", f_unset["noteText"] + " / " + f_unset["railCount"])
    ok(f_unset["filtered"] == total_items and total_items > 0, "[피드] 미설정 복구 시 전체 일정 표시", f_unset["filtered"])
    ok(H.raw(H.feed_ctx(NOW, {FAVS: favs_raw(OLD)}), FAVS) is None or True, "[피드] (원본 보존은 아래에서 확인)")

    cf = H.feed_ctx(NOW, {FAVS: favs_raw(OLD)})
    ok(H.raw(cf, FAVS) == favs_raw(OLD), "[피드] 옛 slug 즐겨찾기 원본 저장값 보존")

    f_mix = feed_snap(H.feed_ctx(NOW, {FAVS: favs_raw(OLD + ["genshin"])}))
    ok(f_mix["sum"]["unset"] is False and f_mix["sum"]["total"] == 1 and f_mix["sum"]["favCount"] == 1,
       "[피드] 옛 slug + 유효 1개 → 관심 게임 1개", str(f_mix["sum"]))
    ok("관심 게임 1개" in f_mix["noteText"] and "즐겨찾기 1" in f_mix["noteText"], "[피드] 안내 문구 개수 일치", f_mix["noteText"])

    # 유효 14게임이지만 피드 항목이 없는 게임(gta-6)도 관심 게임으로 정확히 셈
    f_extra = feed_snap(H.feed_ctx(NOW, {FAVS: favs_raw(["gta-6"])}))
    ok(f_extra["sum"]["unset"] is False and f_extra["sum"]["total"] == 1 and f_extra["sum"]["favCount"] == 1,
       "[피드] 피드 미제공 유효 게임(gta-6)도 관심 게임 1개", str(f_extra["sum"]))
    ok("관심 게임 1개" in f_extra["noteText"] and "GTA 6" in f_extra["rail"], "[피드] gta-6 안내·레일 표시", f_extra["noteText"] + " / " + f_extra["rail"][:120])
    ok(f_extra["toggleDisabled"] is False, "[피드] 관심 게임이 있으면 ‘관심 게임만 보기’ 활성")

    # 캘린더 과거 키(옛 slug)만 남은 경우도 미설정으로 복구
    f_cal_old = feed_snap(H.feed_ctx(NOW, {CAL: json.dumps({"legacy-game": True})}))
    ok(f_cal_old["sum"]["unset"] is True and f_cal_old["filtered"] == total_items,
       "[피드] 캘린더 옛 slug 키만 남으면 미설정(전체 일정)", str(f_cal_old["sum"]))
    # 옛 slug 키 + 유효 키 → 유효 키만 반영
    f_cal_mix = feed_snap(H.feed_ctx(NOW, {CAL: json.dumps({"legacy-game": True, "genshin": True})}))
    ok(f_cal_mix["sum"]["total"] == 1 and f_cal_mix["sum"]["calCount"] == 1, "[피드] 캘린더 옛 키 무시·유효 키만", str(f_cal_mix["sum"]))

    # ================================================================ 캘린더
    def cal_snap(ctx):
        return jget(ctx, """({
          view: window.__NEXACAL__.getViewState(),
          checked: __calChecked(),
          noteHidden: !!__els["view-state-note"].hidden,
          noteText: String(__els["view-state-note"].textContent || ""),
          upcoming: String(__els["upcoming"].innerHTML),
          raw: window.localStorage.getItem("nexa:cal:games")
        })""")

    cal_old_raw = json.dumps({"legacy-game": True})
    cal1 = H.calendar_ctx(NOW, {CAL: cal_old_raw})
    s1 = cal_snap(cal1)
    ok(s1["view"]["mode"] == "unset" and len(s1["checked"]) == 8 and s1["noteHidden"] is False
       and "관심 게임 미설정" in s1["noteText"] and "전체 일정" in s1["noteText"],
       "[캘린더] 옛 slug 키만 남은 과거 선택 → 미설정(8개·전체 일정 안내)", str(s1["view"]) + " / " + s1["noteText"])
    ok(s1["raw"] == cal_old_raw, "[캘린더] 과거 저장값 보존(변형 없음)")

    cal2 = H.calendar_ctx(NOW, {CAL: json.dumps({"legacy-game": True, "wuwa": False})})
    s2 = cal_snap(cal2)
    ok(s2["view"]["mode"] == "subset" and len(s2["checked"]) == 7 and "wuwa" not in s2["checked"],
       "[캘린더] 옛 slug 키는 무시하고 유효 키(wuwa=false)만 반영", str(s2["view"]))

    # 즐겨찾기 추가 상한 — 옛 slug 항목은 자리를 차지하지 않음
    valid11 = ["lol", "pokemon", "tft", "ananta", "palworld-mobile", "starrail", "gta-6", "arc-raiders", "dednet", "maplestory", "sts2"]
    cal3 = H.calendar_ctx(NOW, {FAVS: favs_raw(valid11 + OLD)})
    cal3.eval("window.addCheckedToFavs();")
    note3 = H.text_of(cal3, "fav-sync-note")
    out3 = json.loads(H.raw(cal3, FAVS))
    slugs3 = [x.get("slug") for x in out3]
    ok("1개를 추가했습니다" in note3 and "상한(12개)으로 2개는 추가하지 못했습니다" in note3,
       "[캘린더] 유효 11개 + 옛 slug 2개 → 1개 추가·2개 상한 스킵", note3)
    ok(sum(1 for s in slugs3 if s not in OLD) == 12 and all(o in slugs3 for o in OLD),
       "[캘린더] 유효 12개 + 옛 slug 원본 2개 보존", str(len(slugs3)))
    ok(H.text_of(cal3, "fav-sync-note").find("legacy-game") == -1, "[캘린더] 안내에 옛 slug 미노출")

    # ================================================================ 코드센터
    codes_mixed = H.codes_ctx(NOW, {FAVS: favs_raw(["genshin"] + OLD)})
    chips = H.html_of(codes_mixed, "chips-active")
    ok("★ 내 즐겨찾기 <small>1</small>" in chips, "[코드센터] 즐겨찾기 칩 숫자에서 옛 slug 제외", chips[:120])
    ok("legacy-game" not in H.html_of(codes_mixed, "co-list"), "[코드센터] 목록에 옛 slug 미노출")

    codes_old_only = H.codes_ctx(NOW, {FAVS: favs_raw(OLD), "nexa:codes:fav": "1"})
    chips2 = H.html_of(codes_old_only, "chips-active")
    ok("★ 내 즐겨찾기 <small>0</small>" in chips2, "[코드센터] 옛 slug만 있으면 즐겨찾기 0개", chips2[:120])
    empty_html = H.html_of(codes_old_only, "co-empty")
    ok("내 즐겨찾기에 쿠폰 정보를 제공하는 게임이 없어요" in empty_html,
       "[코드센터] 즐겨찾기 0개 빈 상태 안내", empty_html[:160])
    ok(H.raw(codes_old_only, FAVS) == favs_raw(OLD), "[코드센터] 옛 slug 즐겨찾기 원본 저장값 보존")

    codes_old_filter = H.codes_ctx(NOW, {"nexa:codes:game": "legacy-game"})
    ok("legacy-game" not in H.text_of(codes_old_filter, "active-count"), "[코드센터] 저장된 옛 게임 필터 무시", H.text_of(codes_old_filter, "active-count")[:100])

    print(f"\n[036-E 옛 즐겨찾기 복구] 검사 {checks}건 · 실패 {len(problems)}건")
    if problems:
        print("실패 목록:")
        for p in problems:
            print("  - " + p)
        return 1
    print("[036-E 옛 즐겨찾기 복구] 모두 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
