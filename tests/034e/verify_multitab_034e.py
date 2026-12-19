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
  H. 저장 직전 읽기 실패(read_error): 최초 getItem만 예외 → 쓰기 중단·A의 체크 보존·재시도 안내·
     setTaskDone false, 읽기 복구 후 재시도 시 A와 B의 체크 둘 다 유지
  I. 다른 병합 경로(즐겨찾기·보유 캐릭터·최근 방문·코드 사용)도 read_error 시 기존 저장값 보존
  J. 코드 사용 기록: nexa:codes:used의 두 번째 getItem 호출만 예외 → 단일 읽기로 A·B 모두 유지·
     성공 안내, MY와 코드센터(CODE_DATA.loadUsed()) 사용 기록 일치
  K. 코드 사용 기록: 최초 읽기 실패 → 쓰기·성공 안내 없이 A 보존, 읽기 복구 후 재시도 시 A·B 유지·
     MY와 코드센터 사용 기록 일치
  L. 코드 사용 기록: 기존 배열 형식(["genshin:CODEA"]) 불러오기·병합 유지, MY와 코드센터 일치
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


def my_codes_used(ctx, fallback):
    """MY 메모리 상태의 코드 사용 기록. 훅이 없는 이전 코드는 저장값(fallback)으로 봅니다."""
    raw = ctx.eval('(window.__NEXAMY__ && window.__NEXAMY__.getCodesUsed) ? JSON.stringify(window.__NEXAMY__.getCodesUsed()) : "null"')
    if raw in (None, "null"):
        return fallback
    return json.loads(raw)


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

    # ---------------- H. 저장 직전 읽기 실패(read_error) 보호
    tabH = H.load_my(NOW, {TASKS: base_tasks})
    a_doc3 = json.loads(base_tasks)
    a_doc3.setdefault("dailyDone", {})["genshin:d-comm"] = True
    a_raw = json.dumps(a_doc3, ensure_ascii=False)
    set_raw(tabH, TASKS, a_raw)   # 다른 탭 A가 일일 의뢰를 완료해 저장한 상황
    # B의 nexa:my:tasks:v1 최초 getItem만 예외, 이후 쓰기·되읽기는 허용
    tabH.eval("""
var __origGetItemH = window.localStorage.getItem;
window.__tasksGetThrows = 1;
window.localStorage.getItem = function (k) {
  if (window.__tasksGetThrows > 0 && k === "nexa:my:tasks:v1") {
    window.__tasksGetThrows -= 1;
    throw new Error("blocked");
  }
  return __origGetItemH.call(this, k);
};
""")
    tabH.eval('__myChange({"data-task-kind":"d","data-task-key":"genshin:d-resin"}, true);')
    R.ok(raw_of(tabH, TASKS) == a_raw, "읽기 실패: 원본과 다른 탭 A의 체크 보존(쓰기 중단)", str(raw_of(tabH, TASKS))[:160])
    toast_h = H.txt(tabH, "toast")
    R.ok("다시 시도" in toast_h, "읽기 실패: 재시도 안내 표시", toast_h)
    R.ok("마쳤습니다" not in toast_h, "읽기 실패: 성공 안내 미표시", toast_h)
    # setTaskDone 반환값 직접 확인(최초 getItem 예외를 다시 한 번 무장)
    has_hook = bool(tabH.eval('typeof window.__NEXAMY__ !== "undefined" && !!window.__NEXAMY__.setTaskDone'))
    ret_h = "(no hook)"
    if has_hook:
        tabH.eval("window.__tasksGetThrows = 1;")
        ret_h = str(tabH.eval('String(window.__NEXAMY__.setTaskDone("d", "genshin:d-resin", true))'))
    R.ok(ret_h == "false", "읽기 실패: setTaskDone false 반환", ret_h)
    R.ok(raw_of(tabH, TASKS) == a_raw, "읽기 실패(setTaskDone): 저장값 변경 없음", str(raw_of(tabH, TASKS))[:160])
    # 읽기 복구 후 같은 항목 재시도
    tabH.eval('__myChange({"data-task-kind":"d","data-task-key":"genshin:d-resin"}, true);')
    out_h = doc_of(tabH)
    d_h = out_h.get("dailyDone", {})
    R.ok(d_h.get("genshin:d-comm") is True, "읽기 복구 후 재시도: 다른 탭 A의 체크 유지", str(sorted(d_h.keys())))
    R.ok(d_h.get("genshin:d-resin") is True, "읽기 복구 후 재시도: 현재 탭 B의 체크 저장", str(sorted(d_h.keys())))
    R.ok("마쳤습니다" in H.txt(tabH, "toast"), "읽기 복구 후 재시도: 성공 안내", H.txt(tabH, "toast"))

    # ---------------- I. 다른 다중 탭 병합 경로도 read_error 시 기존 저장값 보존
    favs_a = json.dumps([{"slug": "genshin"}, {"slug": "wuwa"}])
    tabI = H.load_my(NOW, {"nexa:favs:v1": json.dumps([{"slug": "genshin"}])})
    set_raw(tabI, "nexa:favs:v1", favs_a)
    tabI.eval('(function(){var g=window.localStorage.getItem; var n=1; window.localStorage.getItem=function(k){ if(n>0&&k==="nexa:favs:v1"){n-=1; throw new Error("blocked");} return g.call(this,k); };})()')
    tabI.eval('__myClick({"data-fav-toggle":"tft"});')
    R.ok(raw_of(tabI, "nexa:favs:v1") == favs_a, "읽기 실패: 즐겨찾기 기존 저장값 보존", str(raw_of(tabI, "nexa:favs:v1"))[:120])
    R.ok("다시 시도" in H.txt(tabI, "toast"), "읽기 실패: 즐겨찾기 재시도 안내", H.txt(tabI, "toast"))

    roster_a = json.dumps(["detective", "cinderella"])
    tabJ = H.load_my(NOW, {"nexa:sp:roster:v1": json.dumps(["detective"])})
    set_raw(tabJ, "nexa:sp:roster:v1", roster_a)
    tabJ.eval('(function(){var g=window.localStorage.getItem; var n=1; window.localStorage.getItem=function(k){ if(n>0&&k==="nexa:sp:roster:v1"){n-=1; throw new Error("blocked");} return g.call(this,k); };})()')
    tabJ.eval('__myClick({"data-roster-toggle":"gratia"});')
    R.ok(raw_of(tabJ, "nexa:sp:roster:v1") == roster_a, "읽기 실패: 보유 캐릭터 기존 저장값 보존", str(raw_of(tabJ, "nexa:sp:roster:v1"))[:120])

    visited_a_raw = json.dumps([{"slug": "tft", "t": 4}, {"slug": "wuwa", "t": 2}])
    tabK = H.load_my(NOW, {"nexa:visited:v1": json.dumps([{"slug": "wuwa", "t": 2}])})
    set_raw(tabK, "nexa:visited:v1", visited_a_raw)
    tabK.eval('(function(){var g=window.localStorage.getItem; var n=1; window.localStorage.getItem=function(k){ if(n>0&&k==="nexa:visited:v1"){n-=1; throw new Error("blocked");} return g.call(this,k); };})()')
    tabK.eval('__myClick({"data-visit-remove":"wuwa"});')
    R.ok(raw_of(tabK, "nexa:visited:v1") == visited_a_raw, "읽기 실패: 최근 방문 기존 저장값 보존", str(raw_of(tabK, "nexa:visited:v1"))[:120])

    used_a = json.dumps({"genshin:CODEA": True})
    tabL = H.load_my(NOW, {})
    set_raw(tabL, "nexa:codes:used", used_a)
    tabL.eval('(function(){var g=window.localStorage.getItem; var n=1; window.localStorage.getItem=function(k){ if(n>0&&k==="nexa:codes:used"){n-=1; throw new Error("blocked");} return g.call(this,k); };})()')
    tabL.eval('__myChange({"data-used":"wuwa:CODEB"}, true);')
    R.ok(raw_of(tabL, "nexa:codes:used") == used_a, "읽기 실패: 코드 사용 기록 기존 저장값 보존", str(raw_of(tabL, "nexa:codes:used"))[:120])

    # ---------------- J. 코드 사용 기록: 두 번째 getItem만 예외(이중 읽기 제거 확인)
    CODES_USED = "nexa:codes:used"
    tabM = H.load_my(NOW, {})
    set_raw(tabM, CODES_USED, json.dumps({"genshin:CODEA": True}))
    # 이 키의 두 번째 getItem 호출만 예외, 이후 호출은 허용
    tabM.eval("""
var __origGetCodesJ = window.localStorage.getItem;
window.__codesGetCountJ = 0;
window.localStorage.getItem = function (k) {
  if (k === "nexa:codes:used") {
    window.__codesGetCountJ += 1;
    if (window.__codesGetCountJ === 2) throw new Error("blocked");
  }
  return __origGetCodesJ.call(this, k);
};
""")
    tabM.eval('__myChange({"data-used":"wuwa:CODEB"}, true);')
    tabM.eval("window.localStorage.getItem = __origGetCodesJ;")
    used_j = json.loads(raw_of(tabM, CODES_USED))
    R.ok(used_j.get("genshin:CODEA") is True, "코드 사용(두 번째 읽기 예외): 다른 탭 A의 기록 유지", str(used_j))
    R.ok(used_j.get("wuwa:CODEB") is True, "코드 사용(두 번째 읽기 예외): 현재 탭 B의 기록 저장", str(used_j))
    toast_j = H.txt(tabM, "toast")
    R.ok("사용 완료로 기록했습니다" in toast_j, "코드 사용(두 번째 읽기 예외): 성공 안내 표시", toast_j)
    center_j = json.loads(tabM.eval('JSON.stringify(window.NEXA_CODES.loadUsed())'))
    my_j = my_codes_used(tabM, used_j)
    R.ok(my_j == center_j == {"genshin:CODEA": True, "wuwa:CODEB": True}, "코드 사용(두 번째 읽기 예외): MY와 코드센터 사용 기록 일치", "MY=%s center=%s" % (my_j, center_j))

    # ---------------- K. 코드 사용 기록: 최초 읽기 실패 → 쓰기·성공 안내 없이 보존, 재시도 후 병합·일치
    tabN = H.load_my(NOW, {})
    used_k_a = json.dumps({"genshin:CODEA": True})
    set_raw(tabN, CODES_USED, used_k_a)
    tabN.eval('(function(){var g=window.localStorage.getItem; var n=1; window.localStorage.getItem=function(k){ if(n>0&&k==="nexa:codes:used"){n-=1; throw new Error("blocked");} return g.call(this,k); };})()')
    tabN.eval('__myChange({"data-used":"wuwa:CODEB"}, true);')
    R.ok(raw_of(tabN, CODES_USED) == used_k_a, "코드 사용(최초 읽기 실패): 기존 저장값 보존·쓰기 중단", str(raw_of(tabN, CODES_USED))[:120])
    toast_k = H.txt(tabN, "toast")
    R.ok("다시 시도" in toast_k, "코드 사용(최초 읽기 실패): 재시도 안내 표시", toast_k)
    R.ok("사용 완료로 기록했습니다" not in toast_k, "코드 사용(최초 읽기 실패): 성공 안내 미표시", toast_k)
    # 읽기 복구 후 같은 항목 재시도
    tabN.eval('__myChange({"data-used":"wuwa:CODEB"}, true);')
    used_k = json.loads(raw_of(tabN, CODES_USED))
    R.ok(used_k.get("genshin:CODEA") is True and used_k.get("wuwa:CODEB") is True, "코드 사용(재시도): A·B 기록 모두 유지", str(used_k))
    R.ok("사용 완료로 기록했습니다" in H.txt(tabN, "toast"), "코드 사용(재시도): 성공 안내 표시", H.txt(tabN, "toast"))
    center_k = json.loads(tabN.eval('JSON.stringify(window.NEXA_CODES.loadUsed())'))
    my_k = my_codes_used(tabN, used_k)
    R.ok(my_k == center_k == {"genshin:CODEA": True, "wuwa:CODEB": True}, "코드 사용(재시도): MY와 코드센터 사용 기록 일치", "MY=%s center=%s" % (my_k, center_k))

    # ---------------- L. 코드 사용 기록: 기존 배열 형식 유지
    legacy = json.dumps(["genshin:CODEA"])
    tabO = H.load_my(NOW, {CODES_USED: legacy})
    center_o0 = json.loads(tabO.eval('JSON.stringify(window.NEXA_CODES.loadUsed())'))
    my_o0 = my_codes_used(tabO, center_o0)
    R.ok(my_o0 == center_o0 == {"genshin:CODEA": True}, "코드 사용(배열 형식): 불러오기 시 기존 배열 항목 유지", "MY=%s center=%s" % (my_o0, center_o0))
    tabO.eval('__myChange({"data-used":"wuwa:CODEB"}, true);')
    used_o = json.loads(raw_of(tabO, CODES_USED))
    R.ok(used_o.get("genshin:CODEA") is True and used_o.get("wuwa:CODEB") is True, "코드 사용(배열 형식): 기존 항목과 새 항목 모두 유지", str(used_o))
    center_o = json.loads(tabO.eval('JSON.stringify(window.NEXA_CODES.loadUsed())'))
    my_o = my_codes_used(tabO, used_o)
    R.ok(my_o == center_o == {"genshin:CODEA": True, "wuwa:CODEB": True}, "코드 사용(배열 형식): MY와 코드센터 사용 기록 일치", "MY=%s center=%s" % (my_o, center_o))

    return R.finish()


if __name__ == "__main__":
    sys.exit(main())
