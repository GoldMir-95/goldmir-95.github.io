#!/usr/bin/env python3
"""036-E ② 삭제 범위 정리 — QuickJS(실제 코드센터·MY 인라인 스크립트) 검증.

    python3 tests/036e/verify_reset_scope_036e.py
    NEXA_ROOT=/workspace/work/036e-before python3 tests/036e/verify_reset_scope_036e.py   # 수정 전 실패 재현

코드센터 ‘전체 기록 초기화’
  A. 클릭만으로 바로 지워지지 않고 확인 모달이 뜨며 지워지는 범위(모든 게임 사용 기록·만료된 코드 과거 기록·
     제공 종료 게임의 이전 기록)와 남는 설정(즐겨찾기·게임 필터·테마)을 명시
  B. 취소/Escape 는 저장값·화면을 그대로 유지, 확인을 눌러야만 전체 사용 기록을 지움
  C. 저장 실패 시 거짓 성공 없이 원본 유지

MY NEXA ‘모두 지우기’
  D. 클릭만으로 바로 지워지지 않고 인라인 확인 단계가 뜸(문구에 지워지는 항목·남는 항목 명시)
  E. 취소/Escape 는 아무것도 지우지 않음
  F. 확인하면 즐겨찾기·최근 방문·MY 숙제·MY 파티 메모만 지우고,
     코드 사용 기록·캘린더 설정·보유 캐릭터·저장 파티·개별 게임 허브 저장값·검색 기록·테마는 남김
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = int(datetime.datetime(2026, 12, 19, 23, 20, tzinfo=KST).timestamp() * 1000)

USED = "nexa:codes:used"
FAVS = "nexa:favs:v1"
CODES_REL = "site/extra/codes/index.html"
MY_REL = "site/extra/my/index.html"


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

    # ================================================================ 코드센터
    used = {"genshin:GCODE1": True, "silver:SILVERPALACE1214": True, "legacy-game:OLD1": True, "oldgame:OLD2": True}
    codes_storage = {
        USED: json.dumps(used),
        FAVS: json.dumps([{"slug": "genshin"}]),
        "nexa:codes:game": "genshin",
        "nexa:codes:theme": "light",
    }
    ctx = H.codes_ctx(NOW, codes_storage)
    # 정적 안내 문구(레일) — 확인 단계·범위·유지 설정 명시
    codes_src = H.page_source(CODES_REL)
    ok("확인을 거친 뒤 초기화" in codes_src and "만료된 코드의 과거 기록 포함" in codes_src and "즐겨찾기·필터·테마는 유지" in codes_src,
       "[A] 코드센터 정적 안내에 확인 단계·전체 범위 명시")
    ok("onclick=\"resetUsed()\"" in codes_src and "id=\"reset-dialog\"" in codes_src,
       "[A] 초기화 버튼이 확인 모달을 여는 경로")

    before_used = H.raw(ctx, USED)
    ctx.eval("window.resetUsed();")
    ok(H.hidden_of(ctx, "reset-dialog") is False, "[A] 초기화 클릭 → 확인 모달 표시")
    desc = H.text_of(ctx, "reset-dialog-desc")
    ok("전체 게임" in desc and "만료된 코드의 과거 기록" in desc, "[A] 지워지는 범위(전체 게임·만료 기록 포함) 명시", desc)
    ok("2건" in desc and "원신" in desc and "실버 팰리스" in desc, "[A] 현재 게임 사용 기록 건수·게임명", desc)
    ok("이전 사용 기록 2건" in desc, "[A] 제공 종료 게임의 이전 기록도 함께 지워짐을 안내", desc)
    ok("legacy-game" not in desc and "oldgame" not in desc, "[A] 옛 slug 원문을 안내 문구에 노출하지 않음", desc)
    ok("필터와 무관하게 전체 게임" in desc and "즐겨찾기·게임 필터·테마" in desc and "유지" in desc,
       "[A] 필터 무관 전체 범위 + 남는 설정 명시", desc)
    ok(H.raw(ctx, USED) == before_used, "[A] 확인 전에는 저장값을 지우지 않음")

    # 취소
    ok(H.click_stub(ctx, "reset-cancel-btn"), "[B] 취소 버튼 핸들러 존재")
    ok(H.hidden_of(ctx, "reset-dialog") is True and H.raw(ctx, USED) == before_used, "[B] 취소 → 모달 닫힘·저장값 유지")

    # Escape
    ctx.eval("window.resetUsed();")
    H.fire_key(ctx, "Escape")
    ok(H.hidden_of(ctx, "reset-dialog") is True and H.raw(ctx, USED) == before_used, "[B] Escape → 모달 닫힘·저장값 유지")

    # 확인 → 전체 사용 기록만 지우고 다른 설정 유지
    ctx.eval("window.resetUsed();")
    ok(H.click_stub(ctx, "reset-confirm-btn"), "[B] 확인 버튼 핸들러 존재")
    ok(H.hidden_of(ctx, "reset-dialog") is True, "[B] 확인 후 모달 닫힘")
    cleared = H.raw(ctx, USED)
    ok(cleared is not None and json.loads(cleared) == {}, "[B] 확인 → 모든 게임 사용 기록(옛 게임 기록 포함) 비움", cleared)
    ok("초기화했습니다" in H.text_of(ctx, "toast"), "[B] 완료 안내", H.text_of(ctx, "toast"))
    ok(H.raw(ctx, FAVS) == codes_storage[FAVS] and H.raw(ctx, "nexa:codes:game") == "genshin" and H.raw(ctx, "nexa:codes:theme") == "light",
       "[B] 즐겨찾기·게임 필터·테마는 유지")

    # 저장 실패 → 거짓 성공 금지·원본 유지
    ctx_f = H.codes_ctx(NOW, codes_storage)
    ctx_f.eval("window.resetUsed(); __failSet['nexa:codes:used'] = true;")
    H.click_stub(ctx_f, "reset-confirm-btn")
    ok(H.raw(ctx_f, USED) == json.dumps(used), "[C] 저장 실패 시 사용 기록 원본 유지", H.raw(ctx_f, USED)[:80])
    ok("초기화하지 못했습니다" in H.text_of(ctx_f, "toast") and "초기화했습니다" not in H.text_of(ctx_f, "toast"),
       "[C] 저장 실패 안내(거짓 성공 없음)", H.text_of(ctx_f, "toast"))

    # ================================================================ MY NEXA 모두 지우기
    tasks_doc = {
        "v": 2, "games": {"genshin": True}, "region": "asia", "userConfigured": True,
        "dailyDone": {"genshin:d-comm": True}, "weeklyDone": {"genshin:w-boss": True},
        "dayKeys": {}, "weekKeys": {}
    }
    my_storage = {
        FAVS: json.dumps([{"slug": "genshin"}, {"slug": "lol"}]),
        "nexa:visited:v1": json.dumps([{"slug": "genshin", "title": "원신", "url": "/genshin/", "t": NOW - 1000}]),
        "nexa:my:tasks:v1": json.dumps(tasks_doc, ensure_ascii=False),
        "nexa:my:party:note:v1": "내 파티 메모",
        "nexa:sp:roster:v1": json.dumps(["detective", "cinderella"]),
        "nexa:sp:party:v1": json.dumps(["detective", "cinderella"]),
        "nexa:codes:used": json.dumps({"genshin:GCODE1": True}),
        "nexa:cal:games": json.dumps({"genshin": True}),
        "nexa:cal:view:v1": json.dumps({"wuwa": False}),
        "nexa:recent-search:v1": json.dumps(["원신"]),
        "nexa:my:theme": "light",
        "gi_party": json.dumps({"a": ["detective"]}),
        "nexa:feed:read:v1": json.dumps({"t-patch": 1}),
    }
    ctxm = H.my_ctx(NOW, my_storage)
    # 방문 시 자동 롤로 정규화될 수 있는 숙제 키는 로드 직후 값을 ‘확인 전’ 기준으로 삼습니다.
    before_tasks = H.raw(ctxm, "nexa:my:tasks:v1")
    before_favs = H.raw(ctxm, FAVS)

    # 정적 문구 — 지워지는 항목·남는 항목을 정확히 안내
    desc_text = H.html_block_text(MY_REL, "wipe-confirm-desc")
    note_text = H.html_block_text(MY_REL, "wipe-all-note")
    for label, txt in (("확인 상자", desc_text), ("버튼 아래 안내", note_text)):
        ok(all(w in txt for w in ("지워지는 항목", "즐겨찾기", "최근 방문", "숙제", "파티 메모", "남는 항목",
                                  "코드 사용", "캘린더 설정", "보유 캐릭터", "저장 파티", "게임 허브 저장값", "검색 기록", "테마")),
           f"[D] MY 모두 지우기 {label}에 지워지는·남는 항목 명시", txt[:160])

    # 클릭만으로는 지워지지 않고 인라인 확인 단계 표시
    H.click_btn(ctxm, {"data-wipe-all": ""})
    ok(H.hidden_of(ctxm, "wipe-confirm") is False, "[D] 모두 지우기 클릭 → 인라인 확인 표시")
    ok(H.raw(ctxm, FAVS) == before_favs and H.raw(ctxm, "nexa:visited:v1") == my_storage["nexa:visited:v1"],
       "[D] 클릭만으로는 지워지지 않음")

    # 취소
    H.click_btn(ctxm, {"data-wipe-cancel": ""})
    ok(H.hidden_of(ctxm, "wipe-confirm") is True, "[E] 취소 → 확인 상자 닫힘")
    ok(H.raw(ctxm, FAVS) == before_favs and H.raw(ctxm, "nexa:my:party:note:v1") == "내 파티 메모" and H.raw(ctxm, "nexa:my:tasks:v1") == before_tasks,
       "[E] 취소 → 아무것도 지우지 않음")

    # Escape
    H.click_btn(ctxm, {"data-wipe-all": ""})
    H.fire_key(ctxm, "Escape")
    ok(H.hidden_of(ctxm, "wipe-confirm") is True and H.raw(ctxm, FAVS) == before_favs, "[E] Escape → 닫힘·유지")

    # 되돌리기 히스토리가 있어도 모두 지우기 후 비워짐
    H.click_btn(ctxm, {"data-fav-remove": "lol"})
    ok("1건" in H.text_of(ctxm, "fav-undo-note"), "[F] 준비: 되돌리기 히스토리 1건")
    H.click_btn(ctxm, {"data-wipe-all": ""})
    H.click_btn(ctxm, {"data-wipe-confirm": ""})
    ok(H.hidden_of(ctxm, "wipe-confirm") is True, "[F] 확인 → 확인 상자 닫힘")
    ok(H.raw(ctxm, FAVS) is None, "[F] 확인 → 즐겨찾기 삭제", str(H.raw(ctxm, FAVS)))
    ok(H.raw(ctxm, "nexa:visited:v1") is None, "[F] 확인 → 최근 방문 삭제")
    ok(H.raw(ctxm, "nexa:my:party:note:v1") is None, "[F] 확인 → MY 파티 메모 삭제")
    tasks_after = H.raw(ctxm, "nexa:my:tasks:v1")
    tdoc = json.loads(tasks_after) if tasks_after else {}
    ok(tdoc.get("dailyDone") == {} and tdoc.get("weeklyDone") == {} and not tdoc.get("games"),
       "[F] 확인 → 숙제 체크·게임 선택 없음", json.dumps(tdoc, ensure_ascii=False)[:160])
    ok(H.text_of(ctxm, "fav-count").strip() == "0 / 12", "[F] 확인 후 즐겨찾기 0 / 12", H.text_of(ctxm, "fav-count"))
    ok(H.hidden_of(ctxm, "fav-undo") is True, "[F] 확인 후 되돌리기 히스토리 비움")
    ok("지웠습니다" in H.text_of(ctxm, "toast"), "[F] 완료 안내", H.text_of(ctxm, "toast"))

    for key, val in [
        ("nexa:sp:roster:v1", my_storage["nexa:sp:roster:v1"]),
        ("nexa:sp:party:v1", my_storage["nexa:sp:party:v1"]),
        ("nexa:codes:used", my_storage["nexa:codes:used"]),
        ("nexa:cal:games", my_storage["nexa:cal:games"]),
        ("nexa:cal:view:v1", my_storage["nexa:cal:view:v1"]),
        ("nexa:recent-search:v1", my_storage["nexa:recent-search:v1"]),
        ("gi_party", my_storage["gi_party"]),
        ("nexa:my:theme", my_storage["nexa:my:theme"]),
        ("nexa:feed:read:v1", my_storage["nexa:feed:read:v1"]),
    ]:
        ok(H.raw(ctxm, key) == val, f"[F] 남는 항목 유지: {key}", str(H.raw(ctxm, key))[:80])

    print(f"\n[036-E 삭제 범위 정리] 검사 {checks}건 · 실패 {len(problems)}건")
    if problems:
        print("실패 목록:")
        for p in problems:
            print("  - " + p)
        return 1
    print("[036-E 삭제 범위 정리] 모두 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
