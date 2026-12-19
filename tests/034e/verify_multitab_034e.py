#!/usr/bin/env python3
"""업무 034-E 과제③ 검증 — 여러 탭 동시 사용 보호(저장 직전 최신값 재읽기 + 이 탭 변경분만 병합).

    python3 tests/034e/verify_multitab_034e.py
    NEXA_ROOT=<수정 전 저장소 루트> python3 tests/034e/verify_multitab_034e.py   # 실패 재현

두 탭을 같은 localStorage 위에서 흉내 냅니다: 탭 B가 화면을 연 뒤 다른 탭 A가 localStorage에
자기 변경을 저장한 상황(탭 B의 메모리 상태는 아직 옛 값)을 만들고, 탭 B가 자기 항목 하나를 바꿔
저장했을 때 A의 변경이 지워지지 않고 함께 남는지 확인합니다.

  A. MY 숙제 체크리스트: A가 genshin:d-comm 체크 → B가 wuwa:d-plate 체크 → 둘 다 남음
  B. MY 숙제 체크 해제: A가 genshin:d-comm 체크 → B가 기존 항목 체크 해제 → A 유지·해제 반영
  C. MY 숙제 게임 토글: A가 wuwa 켬 → B가 tft 켬 → 셋 다 켜짐
  D. MY 즐겨찾기: A가 starrail 추가 → B가 tft 추가 → 넷 다 남음
  E. MY 보유 캐릭터: A가 cinderella 추가 → B가 gratia 추가 → 셋 다 남음
  F. MY 코드 사용 기록: A가 genshin 코드 사용 → B가 wuwa 코드 사용 → 둘 다 남음
  G. MY 최근 방문 삭제: A가 tft 추가 → B가 wuwa 삭제 → wuwa만 빠지고 tft 포함 나머지 유지
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import harness as H  # noqa: E402

NOW = H.kst_ms(2026, 12, 19, 20, 47)
TASKS = "nexa:my:tasks:v1"


def raw_of(ctx, key: str):
    return ctx.eval("window.localStorage.getItem(%s)" % json.dumps(key))


def set_raw(ctx, key: str, raw: str):
    ctx.eval("window.localStorage._d[%s] = %s;" % (json.dumps(key), json.dumps(raw)))


def doc_of(ctx, key: str = TASKS):
    return json.loads(raw_of(ctx, key))


def main() -> int:
    R = H.Report("과제③ 다중 탭 병합")

    # 탭 A 기준선: 빈 저장소에서 MY 한 번 열어 기본 숙제 문서 생성
    seed = H.load_my(NOW, {})
    base_tasks = raw_of(seed, TASKS)
    doc0 = json.loads(base_tasks)

    # ---------------- A. 체크리스트: 다른 항목 체크 병합
    tabB = H.load_my(NOW, {TASKS: base_tasks})
    a_doc = json.loads(base_tasks)
    a_doc.setdefault("dailyDone", {})["genshin:d-comm"] = True
    set_raw(tabB, TASKS, json.dumps(a_doc, ensure_ascii=False))   # 다른 탭 A가 저장한 것처럼
    tabB.eval('__myChange({"data-task-kind":"d","data-task-key":"wuwa:d-plate"}, true);')
    out = doc_of(tabB)
    d = out.get("dailyDone", {})
    R.ok(d.get("genshin:d-comm") is True, "숙제: 다른 탭 A가 체크한 항목 유지", str(sorted(d.keys())))
    R.ok(d.get("wuwa:d-plate") is True, "숙제: 현재 탭 B가 체크한 항목 저장", str(sorted(d.keys())))
    R.ok("마쳤습니다" in H.txt(tabB, "toast"), "숙제: 저장 성공 안내", H.txt(tabB, "toast"))

    # ---------------- B. 체크 해제: A의 새 체크 유지 + B의 해제 반영
    b_doc = json.loads(base_tasks)
    b_doc.setdefault("weeklyDone", {})["genshin:w-boss"] = True
    tabB2 = H.load_my(NOW, {TASKS: json.dumps(b_doc, ensure_ascii=False)})
    a_doc2 = json.loads(json.dumps(b_doc, ensure_ascii=False))
    a_doc2.setdefault("dailyDone", {})["genshin:d-comm"] = True
    set_raw(tabB2, TASKS, json.dumps(a_doc2, ensure_ascii=False))
    tabB2.eval('__myChange({"data-task-kind":"w","data-task-key":"genshin:w-boss"}, false);')
    out2 = doc_of(tabB2)
    R.ok(out2.get("weeklyDone", {}).get("genshin:w-boss") is None, "숙제 해제: 현재 탭 B의 해제 반영")
    R.ok(out2.get("dailyDone", {}).get("genshin:d-comm") is True, "숙제 해제: 다른 탭 A의 체크 유지")

    # ---------------- C. 숙제 게임 토글 병합
    c_doc = json.loads(base_tasks)
    c_doc["games"] = {"genshin": True}
    c_doc["userConfigured"] = True
    c_doc.pop("autoInit", None)
    tabC = H.load_my(NOW, {TASKS: json.dumps(c_doc, ensure_ascii=False)})
    a_c = json.loads(json.dumps(c_doc, ensure_ascii=False))
    a_c["games"]["wuwa"] = True
    set_raw(tabC, TASKS, json.dumps(a_c, ensure_ascii=False))
    tabC.eval('__myClick({"data-task-game":"tft"});')
    out3 = doc_of(tabC)
    g = out3.get("games", {})
    R.ok(g.get("genshin") is True and g.get("wuwa") is True and g.get("tft") is True, "숙제 게임 토글: A(wuwa) + B(tft) + 기존 genshin 유지", str(g))

    # ---------------- D. 즐겨찾기 병합
    favs0 = json.dumps([{"slug": "genshin"}, {"slug": "wuwa"}])
    tabD = H.load_my(NOW, {"nexa:favs:v1": favs0})
    set_raw(tabD, "nexa:favs:v1", json.dumps([{"slug": "genshin"}, {"slug": "wuwa"}, {"slug": "starrail"}]))
    tabD.eval('__myClick({"data-fav-toggle":"tft"});')
    favs_out = json.loads(raw_of(tabD, "nexa:favs:v1"))
    slugs = [x.get("slug") for x in favs_out]
    R.ok(slugs.count("genshin") == 1 and slugs.count("wuwa") == 1, "즐겨찾기: 기존 항목 중복 없이 유지", str(slugs))
    R.ok("starrail" in slugs, "즐겨찾기: 다른 탭 A가 추가한 항목 유지", str(slugs))
    R.ok("tft" in slugs, "즐겨찾기: 현재 탭 B가 추가한 항목 저장", str(slugs))

    # ---------------- E. 보유 캐릭터 병합
    tabE = H.load_my(NOW, {"nexa:sp:roster:v1": json.dumps(["detective"])})
    set_raw(tabE, "nexa:sp:roster:v1", json.dumps(["detective", "cinderella"]))
    tabE.eval('__myClick({"data-roster-toggle":"gratia"});')
    roster_out = json.loads(raw_of(tabE, "nexa:sp:roster:v1"))
    R.ok("detective" in roster_out and "cinderella" in roster_out, "보유 캐릭터: 기존·다른 탭 A 항목 유지", str(roster_out))
    R.ok("gratia" in roster_out, "보유 캐릭터: 현재 탭 B가 추가한 항목 저장", str(roster_out))

    # ---------------- F. 코드 사용 기록 병합
    tabF = H.load_my(NOW, {})
    set_raw(tabF, "nexa:codes:used", json.dumps({"genshin:CODEA": True}))
    tabF.eval('__myChange({"data-used":"wuwa:CODEB"}, true);')
    used_out = json.loads(raw_of(tabF, "nexa:codes:used"))
    R.ok(used_out.get("genshin:CODEA") is True, "코드 사용: 다른 탭 A가 기록한 항목 유지", str(used_out))
    R.ok(used_out.get("wuwa:CODEB") is True, "코드 사용: 현재 탭 B가 기록한 항목 저장", str(used_out))

    # ---------------- G. 최근 방문 삭제 병합
    visited0 = [{"slug": "genshin", "t": 1}, {"slug": "wuwa", "t": 2}, {"slug": "starrail", "t": 3}]
    tabG = H.load_my(NOW, {"nexa:visited:v1": json.dumps(visited0)})
    visited_a = [{"slug": "tft", "t": 4}] + visited0
    set_raw(tabG, "nexa:visited:v1", json.dumps(visited_a))
    tabG.eval('__myClick({"data-visit-remove":"wuwa"});')
    vis_out = json.loads(raw_of(tabG, "nexa:visited:v1"))
    v_slugs = [x.get("slug") for x in vis_out]
    R.ok("wuwa" not in v_slugs, "최근 방문: 현재 탭 B가 지운 항목 제외", str(v_slugs))
    R.ok("tft" in v_slugs and "genshin" in v_slugs and "starrail" in v_slugs, "최근 방문: 다른 탭 A가 추가한 항목·나머지 유지", str(v_slugs))

    return R.finish()


if __name__ == "__main__":
    sys.exit(main())
