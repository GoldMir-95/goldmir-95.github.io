#!/usr/bin/env python3
"""036-E ① 관심 게임 편집 보호 — QuickJS(실제 MY 인라인 스크립트) 검증.

    python3 tests/036e/verify_fav_edit_036e.py
    NEXA_ROOT=/workspace/work/036e-before python3 tests/036e/verify_fav_edit_036e.py   # 수정 전 실패 재현

확인 항목
  A. 12개 상한 — 새 게임 추가를 막고 상한 안내(토스트·인라인)를 띄우며, 가장 오래된 게임을 조용히 버리지 않음
  B. 삭제 실행 취소 — 전체 스냅샷 덮어쓰기가 아니라 최신 저장값에 그 항목만 병합(다른 탭의 중간 변경 보존)
  C. 연속 삭제 — 되돌리기 스택(개별·순서대로)으로 각각 복구, 원래 순서 복원
  D. 담기 실행 취소 — 방금 담은 게임만 정확히 제거
  E. 마지막 1개(0개)까지 삭제 가능 + 되돌리기 복구
  F. 되돌리기 중 읽기 실패 — 쓰지 않고 재시도 안내, 히스토리 보존
  G. 되돌리기 중 쓰기 실패 — 저장값·상태 유지, 실패 안내, 히스토리 보존
  H. 상한 상태에서 되돌리기 — 막고 안내, 자리가 나면 다시 복구
  I. 옛 slug는 상한·개수에서 제외, 저장값에는 보존
  J. 현재 목록에 없는 slug 토글은 무시(저장값 오염 금지)
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = int(datetime.datetime(2026, 12, 19, 23, 10, tzinfo=KST).timestamp() * 1000)
FAVS = "nexa:favs:v1"


def favs_raw(slugs):
    return json.dumps([{"slug": s} for s in slugs], ensure_ascii=False)


def stored_slugs(ctx):
    raw = H.raw(ctx, FAVS)
    if raw is None:
        return []
    try:
        return [x.get("slug") for x in json.loads(raw) if isinstance(x, dict)]
    except Exception:
        return []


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

    def count_of(ctx):
        return H.text_of(ctx, "fav-count").strip()

    def toast_of(ctx):
        return H.text_of(ctx, "toast")

    twelve = ["lol", "pokemon", "tft", "silver-palace", "ananta", "palworld-mobile",
              "wuwa", "genshin", "starrail", "gta-6", "arc-raiders", "dednet"]

    # ---------------- A. 12개 상한: 조용히 버리지 않고 추가를 막고 안내 ----------------
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(twelve)})
    ok(count_of(ctx) == "12 / 12", "[A] 12개 상태 표시", count_of(ctx))
    ok(H.hidden_of(ctx, "fav-limit-note") is False and "상한" in H.text_of(ctx, "fav-limit-note"),
       "[A] 상한 도달 인라인 안내", H.text_of(ctx, "fav-limit-note"))
    H.click_btn(ctx, {"data-fav-toggle": "maplestory"})
    slugs = stored_slugs(ctx)
    ok(len(slugs) == 12 and "maplestory" not in slugs, "[A] 13번째 게임 추가 차단", str(slugs))
    ok(slugs and slugs[0] == "lol", "[A] 가장 오래된 게임(lol) 조용히 제거되지 않음", str(slugs[:3]))
    ok("최대 12개" in toast_of(ctx) or "상한" in toast_of(ctx), "[A] 상한 안내 토스트", toast_of(ctx))
    ok(count_of(ctx) == "12 / 12", "[A] 차단 후 개수 유지", count_of(ctx))

    # 11개 → 12개는 추가 가능, 상한 안내 숨김 상태였다가 다시 표시
    eleven = twelve[:-1]
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(eleven)})
    ok(H.hidden_of(ctx, "fav-limit-note") is True, "[A] 11개일 때 상한 안내 숨김", str(H.hidden_of(ctx, "fav-limit-note")))
    H.click_btn(ctx, {"data-fav-toggle": "dednet"})
    slugs = stored_slugs(ctx)
    ok(len(slugs) == 12 and slugs[-1] == "dednet", "[A] 11→12 추가 허용", str(slugs[-2:]))
    ok(H.hidden_of(ctx, "fav-limit-note") is False, "[A] 12개가 되면 상한 안내 표시")

    # ---------------- B. 삭제 실행 취소: 최신 저장값에 항목만 병합 ----------------
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(["lol", "pokemon", "tft"])})
    H.click_btn(ctx, {"data-fav-remove": "pokemon"})
    ok(stored_slugs(ctx) == ["lol", "tft"], "[B] 삭제 저장", str(stored_slugs(ctx)))
    ok(H.hidden_of(ctx, "fav-undo") is False, "[B] 되돌리기 영역 표시")
    ok("1건" in H.text_of(ctx, "fav-undo-note"), "[B] 히스토리 1건 표시", H.text_of(ctx, "fav-undo-note"))
    ok("포켓몬" in H.html_of(ctx, "fav-undo-list"), "[B] 되돌리기 목록에 게임 이름", H.html_of(ctx, "fav-undo-list")[:120])
    # 다른 탭이 그사이 genshin을 추가
    H.set_raw(ctx, FAVS, favs_raw(["lol", "tft", "genshin"]))
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    slugs = stored_slugs(ctx)
    ok(set(slugs) == {"lol", "pokemon", "tft", "genshin"} and len(slugs) == 4,
       "[B] 다른 탭의 중간 변경(genshin) 보존 + 삭제 항목 복구", str(slugs))
    ok(slugs == ["lol", "pokemon", "tft", "genshin"], "[B] 원래 위치에 복구", str(slugs))
    ok(H.hidden_of(ctx, "fav-undo") is True, "[B] 복구 후 되돌리기 영역 숨김")
    ok("되돌렸습니다" in toast_of(ctx), "[B] 되돌리기 안내", toast_of(ctx))

    # ---------------- C. 연속 삭제 — 각각·순서대로 되돌리기 ----------------
    base4 = ["lol", "pokemon", "tft", "silver-palace"]
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(base4)})
    H.click_btn(ctx, {"data-fav-remove": "lol"})
    H.click_btn(ctx, {"data-fav-remove": "pokemon"})
    H.click_btn(ctx, {"data-fav-remove": "tft"})
    ok(stored_slugs(ctx) == ["silver-palace"], "[C] 연속 3개 삭제", str(stored_slugs(ctx)))
    ok("3건" in H.text_of(ctx, "fav-undo-note"), "[C] 히스토리 3건", H.text_of(ctx, "fav-undo-note"))
    undo_html = H.html_of(ctx, "fav-undo-list")
    ok(undo_html.count("data-fav-undo-index=") == 3, "[C] 되돌리기 버튼 3개", undo_html[:200])
    # 순서대로(최근 것부터) 되돌리기 → 결국 원래 순서
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(stored_slugs(ctx) == ["tft", "silver-palace"], "[C] 1차 되돌리기: tft를 원래 상대 위치(실팰 앞)로 복구", str(stored_slugs(ctx)))
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(stored_slugs(ctx) == ["pokemon", "tft", "silver-palace"], "[C] 2차 되돌리기: pokemon 복구", str(stored_slugs(ctx)))
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(stored_slugs(ctx) == base4, "[C] 3차 뒤 원래 순서 복원", str(stored_slugs(ctx)))
    ok(H.hidden_of(ctx, "fav-undo") is True, "[C] 모두 되돌리면 히스토리 비움")

    # 개별 항목 되돌리기(가장 오래된 항목부터 되돌리기)
    H.click_btn(ctx, {"data-fav-remove": "lol"})
    H.click_btn(ctx, {"data-fav-remove": "tft"})
    ok(stored_slugs(ctx) == ["pokemon", "silver-palace"], "[C-2] 연속 2개 삭제", str(stored_slugs(ctx)))
    H.click_btn(ctx, {"data-fav-undo-index": "0"})
    ok(stored_slugs(ctx) == ["lol", "pokemon", "silver-palace"], "[C-2] 항목별 되돌리기(가장 오래된 lol만)", str(stored_slugs(ctx)))
    ok("1건" in H.text_of(ctx, "fav-undo-note"), "[C-2] 항목별 되돌리기 후 히스토리 1건", H.text_of(ctx, "fav-undo-note"))
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(stored_slugs(ctx) == base4, "[C-2] 남은 항목도 복구해 원래 순서", str(stored_slugs(ctx)))

    # ---------------- D. 담기 실행 취소 ----------------
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(["lol"])})
    H.click_btn(ctx, {"data-fav-toggle": "tft"})
    ok(stored_slugs(ctx) == ["lol", "tft"], "[D] 게임 담기", str(stored_slugs(ctx)))
    ok("1건" in H.text_of(ctx, "fav-undo-note"), "[D] 담기도 히스토리에 기록", H.text_of(ctx, "fav-undo-note"))
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(stored_slugs(ctx) == ["lol"], "[D] 담기 실행 취소 → 그 게임만 제거", str(stored_slugs(ctx)))
    ok("담기를 되돌렸습니다" in toast_of(ctx), "[D] 담기 되돌리기 안내", toast_of(ctx))

    # ---------------- E. 마지막 1개까지 삭제(0개) + 되돌리기 ----------------
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(["genshin"])})
    H.click_btn(ctx, {"data-fav-remove": "genshin"})
    ok(stored_slugs(ctx) == [], "[E] 마지막 1개 삭제 → 0개", H.raw(ctx, FAVS))
    ok(count_of(ctx) == "0 / 12", "[E] 0 / 12 표시", count_of(ctx))
    ok(H.hidden_of(ctx, "fav-empty") is False and H.hidden_of(ctx, "fav-grid") is True,
       "[E] 0개 빈 상태 표시")
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(stored_slugs(ctx) == ["genshin"], "[E] 0개에서 되돌리기 복구", str(stored_slugs(ctx)))

    # ---------------- F. 되돌리기 중 읽기 실패 ----------------
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(["lol", "pokemon"])})
    H.click_btn(ctx, {"data-fav-remove": "pokemon"})
    before = H.raw(ctx, FAVS)
    ctx.eval(
        "(function(){var g=window.localStorage.getItem; var n=1; window.localStorage.getItem=function(k){"
        "if(n>0&&k==='nexa:favs:v1'){n-=1; throw new Error('blocked');} return g.call(this,k);};})()"
    )
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ctx.eval("window.localStorage.getItem = function(k){ return this._d[k] === undefined ? null : this._d[k]; };")
    ok(H.raw(ctx, FAVS) == before, "[F] 읽기 실패 시 저장값 유지", H.raw(ctx, FAVS))
    ok("다시 시도" in toast_of(ctx), "[F] 읽기 실패 재시도 안내", toast_of(ctx))
    ok("1건" in H.text_of(ctx, "fav-undo-note"), "[F] 히스토리 보존", H.text_of(ctx, "fav-undo-note"))
    # 읽기 복구 후 재시도
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(stored_slugs(ctx) == ["lol", "pokemon"], "[F] 복구 후 재시도 성공", str(stored_slugs(ctx)))

    # ---------------- G. 되돌리기 중 쓰기 실패 ----------------
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(["lol", "pokemon"])})
    H.click_btn(ctx, {"data-fav-remove": "pokemon"})
    before = H.raw(ctx, FAVS)
    ctx.eval("__failSet['nexa:favs:v1'] = true;")
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(H.raw(ctx, FAVS) == before, "[G] 쓰기 실패 시 저장값 유지", H.raw(ctx, FAVS))
    ok("저장하지 못했습니다" in toast_of(ctx), "[G] 쓰기 실패 안내", toast_of(ctx))
    ok(count_of(ctx) == "1 / 12" and "1건" in H.text_of(ctx, "fav-undo-note"),
       "[G] 상태·히스토리 유지", count_of(ctx) + " / " + H.text_of(ctx, "fav-undo-note"))
    ctx.eval("delete __failSet['nexa:favs:v1'];")
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok(stored_slugs(ctx) == ["lol", "pokemon"], "[G] 실패 해제 후 재시도 성공", str(stored_slugs(ctx)))

    # ---------------- H. 상한 도달 상태에서 되돌리기 ----------------
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(twelve)})
    H.click_btn(ctx, {"data-fav-remove": "lol"})
    ok(len(stored_slugs(ctx)) == 11, "[H] 12→11 삭제", str(len(stored_slugs(ctx))))
    # 다른 탭이 maplestory를 담아 다시 12개
    H.set_raw(ctx, FAVS, favs_raw(twelve[1:] + ["maplestory"]))
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok("lol" not in stored_slugs(ctx) and len(stored_slugs(ctx)) == 12,
       "[H] 상한이면 되돌리기 차단(다른 게임 유지)", str(stored_slugs(ctx)))
    ok("상한" in toast_of(ctx) and "되돌릴 수 없" in toast_of(ctx), "[H] 상한 차단 안내", toast_of(ctx))
    ok("1건" in H.text_of(ctx, "fav-undo-note"), "[H] 차단 후 히스토리 보존", H.text_of(ctx, "fav-undo-note"))
    # 다른 탭이 maplestory를 빼면 자리가 나 다시 되돌리기 성공
    H.set_raw(ctx, FAVS, favs_raw(twelve[1:]))
    H.click_btn(ctx, {"data-fav-undo-last": ""})
    ok("lol" in stored_slugs(ctx) and len(stored_slugs(ctx)) == 12, "[H] 자리가 나면 되돌리기 성공", str(stored_slugs(ctx)))

    # ---------------- I. 옛 slug는 상한·개수에서 제외, 저장값에는 보존 ----------------
    old = ["legacy-game", "removed-old", "zenless-zone-zero"]
    ten = ["lol", "pokemon", "tft", "silver-palace", "ananta", "wuwa", "genshin", "starrail", "arc-raiders", "dednet"]
    mixed = ten + old
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(mixed)})
    ok(count_of(ctx) == "10 / 12", "[I] 옛 slug 제외한 개수(10 / 12)", count_of(ctx))
    ok(H.hidden_of(ctx, "fav-limit-note") is True, "[I] 유효 10개면 상한 안내 숨김")
    H.click_btn(ctx, {"data-fav-toggle": "palworld-mobile"})
    H.click_btn(ctx, {"data-fav-toggle": "gta-6"})
    ok(count_of(ctx) == "12 / 12", "[I] 옛 slug가 자리를 차지하지 않아 12개까지 추가 가능", count_of(ctx))
    raw_after = stored_slugs(ctx)
    ok(all(o in raw_after for o in old), "[I] 옛 slug 원본 저장값 보존", str(raw_after))
    ok(len(raw_after) == 15, "[I] 원본 15항목(유효 12 + 옛 3) 보존", str(len(raw_after)))
    H.click_btn(ctx, {"data-fav-toggle": "codes"})
    raw_blocked = stored_slugs(ctx)
    ok("codes" not in raw_blocked and len(raw_blocked) == 15, "[I] 유효 12개 상한 차단 + 원본 보존", str(raw_blocked))
    ok("최대 12개" in toast_of(ctx), "[I] 상한 안내", toast_of(ctx))

    # ---------------- J. 현재 목록에 없는 slug 토글 무시 ----------------
    ctx = H.my_ctx(NOW, {FAVS: favs_raw(["lol"])})
    H.click_btn(ctx, {"data-fav-toggle": "legacy-game"})
    ok(stored_slugs(ctx) == ["lol"], "[J] 옛 slug 담기 시도 무시(저장값 불변)", str(stored_slugs(ctx)))
    ok(stored_slugs(ctx) == ["lol"], "[J] 저장값 유지")

    print(f"\n[036-E 관심 게임 편집 보호] 검사 {checks}건 · 실패 {len(problems)}건")
    if problems:
        print("실패 목록:")
        for p in problems:
            print("  - " + p)
        return 1
    print("[036-E 관심 게임 편집 보호] 모두 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
