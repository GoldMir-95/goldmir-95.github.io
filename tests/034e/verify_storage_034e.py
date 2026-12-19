#!/usr/bin/env python3
"""업무 034-E 과제② 검증 — 저장 데이터 보호(손상 백업·방문 시 덮어쓰기 금지) 및 저장 성공/실패 안내.

    python3 tests/034e/verify_storage_034e.py
    NEXA_ROOT=<수정 전 저장소 루트> python3 tests/034e/verify_storage_034e.py   # 실패 재현

검증(실제 페이지 인라인 스크립트 · 고정 시각 2026-12-19 20:47 KST):
  A. MY — 손상된 숙제(JSON 파싱 오류·객체가 아닌 JSON) 값은 방문만으로 덮어쓰지 않고
     원본 키 그대로 + 백업 키(key:backup)에 원본 문자열 보관. 최근 방문·즐겨찾기·보유 캐릭터·
     코드 사용 기록·캘린더 게임·파티 기록도 손상 시 백업한다.
  B. MY — 쓰기 실패(setItem 예외)에서 숙제 체크 성공 안내("항목을 마쳤습니다")가 뜨지 않고
     실패 안내가 뜬다. 성공 시에만 저장됐다고 안내하고 실제 저장값도 확인된다.
  C. 캘린더 — 손상된 보기 필터는 백업·원본 보존. 필터 저장 실패 시 #cal-save-note 실패 안내.
  D. 피드 — 손상된 필터/관심 저장값은 백업·원본 보존. 필터 저장 실패 시 #feed-save-note 실패 안내.
  E. MY 손상 숙제에서 사용자가 직접 체크하면 백업은 남긴 채 새 값으로 저장된다(명시 행동).
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import harness as H  # noqa: E402

NOW = H.kst_ms(2026, 12, 19, 20, 47)
BROKEN = "{broken-json"


def backup_of(ctx, key: str):
    return ctx.eval("window.localStorage.getItem(%s)" % json.dumps(key + ":backup"))


def raw_of(ctx, key: str):
    return ctx.eval("window.localStorage.getItem(%s)" % json.dumps(key))


def main() -> int:
    R = H.Report("과제② 저장 데이터 보호")
    tasks_key = "nexa:my:tasks:v1"

    # ---------------- A. MY 손상 숙제 보호
    my = H.load_my(NOW, {tasks_key: BROKEN})
    R.ok(raw_of(my, tasks_key) == BROKEN, "MY 손상 숙제: 방문만으로 원본 키 덮어쓰지 않음", str(raw_of(my, tasks_key))[:80])
    R.ok(backup_of(my, tasks_key) == BROKEN, "MY 손상 숙제: 백업 키에 원본 문자열 보관", str(backup_of(my, tasks_key)))
    # 화면은 기본값으로 정상 동작(체크박스 렌더)
    R.ok("nx-check" in H.html_of(my, "task-body") or "my-task-setup" in H.html_of(my, "task-body"), "MY 손상 숙제: 화면은 기본값으로 표시")
    # 손상 상태에서 사용자가 직접 체크하면 명시 행동으로 저장(백업 유지)
    my.eval('__myChange({"data-task-kind":"d","data-task-key":"genshin:d-comm"}, true);')
    saved = raw_of(my, tasks_key)
    try:
        doc = json.loads(saved)
    except Exception:
        doc = None
    R.ok(isinstance(doc, dict) and (doc.get("dailyDone") or {}).get("genshin:d-comm") is True, "MY 손상 숙제: 사용자 체크 시 새 값 저장", str(saved)[:120])
    R.ok(backup_of(my, tasks_key) == BROKEN, "MY 손상 숙제: 명시 저장 뒤에도 백업 원본 유지")

    # 모양이 다른 JSON(배열)도 손상으로 백업하고 방문 시 유지
    my_shape = H.load_my(NOW, {tasks_key: "[]"})
    R.ok(raw_of(my_shape, tasks_key) == "[]", "MY 손상 숙제(배열 JSON): 방문만으로 덮어쓰지 않음", str(raw_of(my_shape, tasks_key))[:60])
    R.ok(backup_of(my_shape, tasks_key) == "[]", "MY 손상 숙제(배열 JSON): 백업 보관", str(backup_of(my_shape, tasks_key)))

    # 다른 MY 키들도 손상 시 백업·원본 보존
    other_keys = {
        "nexa:visited:v1": BROKEN,
        "nexa:favs:v1": BROKEN,
        "nexa:sp:roster:v1": BROKEN,
        "nexa:codes:used": BROKEN,
        "nexa:cal:games": BROKEN,
        "nexa:sp:party:v1": BROKEN,
    }
    my_other = H.load_my(NOW, other_keys)
    for k, v in other_keys.items():
        R.ok(backup_of(my_other, k) == v, f"MY 손상 키 백업: {k}", str(backup_of(my_other, k)))
        R.ok(raw_of(my_other, k) == v, f"MY 손상 키 원본 보존(방문): {k}", str(raw_of(my_other, k))[:60])

    # ---------------- B. MY 저장 실패 안내 / 성공 안내
    my_fail = H.load_my(NOW, {})
    my_fail.eval("window.localStorage._setThrows = true;")
    my_fail.eval('__myChange({"data-task-kind":"d","data-task-key":"genshin:d-comm"}, true);')
    toast = H.txt(my_fail, "toast")
    R.ok("저장하지 못했습니다" in toast, "MY 쓰기 실패: 저장 실패 안내 표시", toast)
    R.ok("마쳤습니다" not in toast, "MY 쓰기 실패: 성공 안내('마쳤습니다') 미표시", toast)
    my_fail.eval('__myClick({"data-recent-clear": ""});')
    R.ok("지웠습니다" not in H.txt(my_fail, "toast") and "지우지 못했습니다" in H.txt(my_fail, "toast") or "저장하지 못했습니다" in H.txt(my_fail, "toast"), "MY 쓰기 실패: 최근 방문 삭제 성공 안내 미표시", H.txt(my_fail, "toast"))

    my_ok = H.load_my(NOW, {})
    my_ok.eval('__myChange({"data-task-kind":"d","data-task-key":"genshin:d-comm"}, true);')
    toast_ok = H.txt(my_ok, "toast")
    R.ok("마쳤습니다" in toast_ok, "MY 저장 성공: 확인 뒤 성공 안내", toast_ok)
    ok_doc = json.loads(raw_of(my_ok, tasks_key))
    R.ok((ok_doc.get("dailyDone") or {}).get("genshin:d-comm") is True, "MY 저장 성공: localStorage 실제 반영")

    # ---------------- C. 캘린더
    view_key = "nexa:cal:view:v1"
    cal = H.load_calendar(NOW, {view_key: BROKEN})
    R.ok(raw_of(cal, view_key) == BROKEN, "캘린더 손상 보기 필터: 원본 보존", str(raw_of(cal, view_key)))
    R.ok(backup_of(cal, view_key) == BROKEN, "캘린더 손상 보기 필터: 백업 보관", str(backup_of(cal, view_key)))
    cal.eval("window.localStorage._setThrows = true;")
    cal.eval('__calToggle("genshin");')
    note = H.txt(cal, "cal-save-note")
    R.ok("저장하지 못했습니다" in note, "캘린더 필터 저장 실패: 실패 안내 표시", note)
    R.ok(raw_of(cal, view_key) == BROKEN, "캘린더 필터 저장 실패: 원본 유지")
    cal2 = H.load_calendar(NOW, {})
    cal2.eval('__calToggle("starrail");')
    note2 = H.txt(cal2, "cal-save-note")
    R.ok(note2 == "", "캘린더 필터 저장 성공: 실패 안내 없음", note2)
    R.ok(raw_of(cal2, view_key) == '{"starrail":false}', "캘린더 필터 저장 성공: 실제 값 기록", str(raw_of(cal2, view_key)))

    favs_key = "nexa:favs:v1"
    cal3 = H.load_calendar(NOW, {favs_key: BROKEN})
    cal3.eval('window.addCheckedToFavs();')
    R.ok(backup_of(cal3, favs_key) == BROKEN, "캘린더 즐겨찾기 추가 중 손상 값: 백업 보관", str(backup_of(cal3, favs_key)))
    R.ok(raw_of(cal3, favs_key) == BROKEN, "캘린더 즐겨찾기 추가 중 손상 값: 원본 보존")
    R.ok("읽을 수 없어" in H.txt(cal3, "fav-sync-note"), "캘린더 즐겨찾기 추가 중 손상 값: 성공 안내 대신 실패 안내", H.txt(cal3, "fav-sync-note"))

    # ---------------- D. 피드
    filters_key = "nexa:feed:filters:v1"
    feed = H.load_feed(NOW, {filters_key: BROKEN, "nexa:favs:v1": BROKEN, "nexa:cal:games": BROKEN})
    R.ok(raw_of(feed, filters_key) == BROKEN, "피드 손상 필터: 원본 보존")
    R.ok(backup_of(feed, filters_key) == BROKEN, "피드 손상 필터: 백업 보관", str(backup_of(feed, filters_key)))
    R.ok(backup_of(feed, "nexa:favs:v1") == BROKEN, "피드 손상 즐겨찾기: 백업 보관")
    R.ok(backup_of(feed, "nexa:cal:games") == BROKEN, "피드 손상 캘린더 값: 백업 보관")
    R.ok(raw_of(feed, "nexa:favs:v1") == BROKEN, "피드 손상 즐겨찾기: 원본 보존")
    feed.eval("window.localStorage._setThrows = true;")
    feed.eval('window.__NEXAFEED__.setGame("genshin");')
    fnote = H.txt(feed, "feed-save-note")
    R.ok("저장하지 못했습니다" in fnote, "피드 필터 저장 실패: 실패 안내 표시", fnote)
    feed2 = H.load_feed(NOW, {})
    feed2.eval('window.__NEXAFEED__.setGame("genshin");')
    R.ok(H.txt(feed2, "feed-save-note") == "", "피드 필터 저장 성공: 실패 안내 없음", H.txt(feed2, "feed-save-note"))
    R.ok("genshin" in (raw_of(feed2, filters_key) or ""), "피드 필터 저장 성공: 실제 값 기록", str(raw_of(feed2, filters_key)))

    # ---------------- E. 공통 chrome.js 범위 밖 참고(문서화용 — 여기선 검사만)
    chrome = (H.ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")
    R.ok("nexa:analytics:v1" in chrome and "nexa:visited:v1" in chrome, "공통 chrome.js가 최근 방문·로컬 분석 키를 다룸(범위 밖 — 이슈 요청으로 기재)")

    return R.finish()


if __name__ == "__main__":
    sys.exit(main())
