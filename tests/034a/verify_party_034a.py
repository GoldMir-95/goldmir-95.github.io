#!/usr/bin/env python3
"""업무 034-A 검증 — 실버 팰리스 저장 파티(nexa:sp:party:v1) 보호 & 허브 양방향 호환.

    python3 tests/034a/verify_party_034a.py

기대(034-A) — site/extra/my/index.html
  1) 형식 구분: 허브 목록 [{members|teams, savedAt}] · 구형 단일 문자열 배열 · 구형 단일 객체 ·
     손상(파싱 오류) · 미지원 형식을 구분. 2팀(teams)과 여러 파티는 평탄화하지 않음.
  2) 0 / 1 / 3개 파티: 기존 파티·순서·메타데이터(savedAt, teams, members, 임의 필드)를 손실 없이 보존.
  3) 저장 직전 localStorage 재확인(다른 탭 변경 = stale 차단), 가득 참(3/3)이면 사용자 선택 없이 교체하지 않음.
     불러오기로 명시 선택한 저장본만 덮어쓰기(그 사이 바뀌면 stale 차단).
  4) 손상·미지원·읽기 실패·쓰기 실패(setItem 예외)에서 원본 보존 + 실패 안내, 단순 방문 자동 변환·재작성·삭제 0.
  5) 새로고침(재로드) 후 유지, MY가 쓴 결과가 허브가 읽는 형식(한국어 이름 members/teams + savedAt)과 일치.
  6) '비우기'는 현재 편성(초안)만 비우고 저장된 파티를 지우지 않음. 슬롯 변경만으로는 저장하지 않음.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import time

try:
    import quickjs  # noqa: F401
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: python3 -m pip install -r tests/requirements-dev.txt")

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import verify_codes_b19 as b19  # noqa: E402

PARTY_KEY = "nexa:sp:party:v1"
PARTY_LIMIT = 3

# 실버 팰리스 허브·MY가 함께 쓰는 20명 로스터의 한국어 이름(허브 저장 형식).
ROSTER_NAMES = [
    "탐정", "신데렐라", "신시아 2세", "그라티아", "렉스", "틴슬리", "모르가네", "붉은 장미",
    "알프", "아르고스", "벤담", "퍼소", "로른", "그림", "덜커덩 팀장", "블루텅",
    "구시아", "코델리아", "페시", "수잔",
]
ROSTER_SET = set(ROSTER_NAMES)

MY_JS = b19.inline_script(ROOT / "site" / "extra" / "my" / "index.html").replace(
    "{{BASE}}", "").replace("{{ORIGIN}}", "https://example.com").replace("{{BUILD_ID}}", "test")


def run_page(party_raw=None, get_throws=False, set_throws=False):
    """MY 페이지를 가짜 DOM(QuickJS)에서 실행합니다. party_raw 는 localStorage 에 그대로 넣을 문자열."""
    now_ms = 1797570000000  # 2026-12-18 고정 시각
    ctx = b19.new_page_ctx(now_ms)
    setup = []
    if party_raw is not None:
        setup.append("window.localStorage.setItem(%s, %s);" % (json.dumps(PARTY_KEY), json.dumps(party_raw, ensure_ascii=False)))
    else:
        setup.append("window.localStorage.removeItem(%s);" % json.dumps(PARTY_KEY))
    if get_throws:
        setup.append("window.__origGetItem = window.localStorage.getItem; window.localStorage.getItem = function () { throw new Error('blocked'); };")
    if set_throws:
        setup.append("window.__origSetItem = window.localStorage.setItem; window.localStorage.setItem = function () { throw new Error('quota'); };")
    ctx.eval("".join(setup))
    ctx.eval(MY_JS)
    hydrate_slots(ctx)
    return ctx


def hydrate_slots(ctx) -> None:
    """가짜 DOM은 innerHTML의 <select>를 실제 요소로 만들지 않으므로, 렌더된 HTML의 selected 값을
    party-slot-i 스텁 value 로 옮겨 실제 브라우저의 select 상태를 맞춥니다."""
    html = ctx.eval("String((__els['party-slots'] || {}).innerHTML || '')")
    for i in range(4):
        m = re.search(r'<select id="party-slot-%d"[^>]*>(.*?)</select>' % i, html, re.S)
        val = ""
        if m:
            sm = re.search(r'<option value="([^"]*)" selected>', m.group(1))
            if sm:
                val = sm.group(1)
        ctx.eval("document.getElementById('party-slot-%d').value = %s;" % (i, json.dumps(val)))


def raw_of(ctx) -> str | None:
    return ctx.eval(r"""
    (function () {
      var d = window.localStorage._d;
      return d && Object.prototype.hasOwnProperty.call(d, %s) ? String(d[%s]) : null;
    })()
    """ % (json.dumps(PARTY_KEY), json.dumps(PARTY_KEY)))


def snap(ctx) -> dict:
    return json.loads(ctx.eval(r"""
    (function () {
      function el(id) { return __els[id] || { textContent: "", innerHTML: "", hidden: true, className: "" }; }
      function txt(id) { return String(el(id).textContent || ""); }
      function html(id) { return String(el(id).innerHTML || ""); }
      var d = window.localStorage._d || {};
      return JSON.stringify({
        raw: Object.prototype.hasOwnProperty.call(d, %s) ? String(d[%s]) : null,
        source: txt("party-source"),
        saved: txt("party-saved"),
        count: txt("party-count"),
        warn: txt("party-warn"),
        warnHidden: !!el("party-warn").hidden,
        list: html("party-list"),
        saveBtn: txt("party-save"),
        toast: txt("toast"),
        toastClass: String(el("toast").className || ""),
        slotOptions: [0, 1, 2, 3].map(function (i) { return __els["party-slot-" + i] ? String(__els["party-slot-" + i].value || "") : null; })
      });
    })()
    """ % (json.dumps(PARTY_KEY), json.dumps(PARTY_KEY))))


def fire_click(ctx, attrs: dict) -> None:
    ctx.eval(r"""
    (function (attrs) {
      var target = {
        tagName: "BUTTON", parentNode: null,
        getAttribute: function (k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? String(attrs[k]) : null; },
        hasAttribute: function (k) { return Object.prototype.hasOwnProperty.call(attrs, k); },
        preventDefault: function () {}
      };
      var hs = __docHandlers.click || [];
      for (var i = 0; i < hs.length; i++) hs[i]({ target: target, preventDefault: function () {} });
    })(%s)
    """ % json.dumps(attrs, ensure_ascii=False))


def click_save(ctx):
    fire_click(ctx, {"data-party-save": ""}); hydrate_slots(ctx)

def click_clear(ctx):
    fire_click(ctx, {"data-party-clear": ""}); hydrate_slots(ctx)

def click_reload(ctx):
    fire_click(ctx, {"data-party-reload": ""}); hydrate_slots(ctx)

def click_load(ctx, i):
    fire_click(ctx, {"data-party-load": str(i)}); hydrate_slots(ctx)

def click_delete(ctx, i):
    fire_click(ctx, {"data-party-delete": str(i)}); hydrate_slots(ctx)


def set_slots(ctx, ids) -> None:
    """MY 4개 슬롯 값을 정하고 change 이벤트를 한 번 보냅니다(앱의 onPartySlotChange 실행)."""
    vals = (list(ids) + ["", "", "", ""])[:4]
    ctx.eval(r"""
    (function (vals) {
      for (var i = 0; i < 4; i++) {
        var el = document.getElementById("party-slot-" + i);
        el.value = vals[i] || "";
      }
      var target = {
        getAttribute: function (k) { return k === "data-party-slot" ? "0" : null; },
        hasAttribute: function () { return false; },
        checked: false
      };
      var hs = __docHandlers.change || [];
      for (var h = 0; h < hs.length; h++) hs[h]({ target: target, preventDefault: function () {} });
    })(%s)
    """ % json.dumps(vals, ensure_ascii=False))


def party_of(ctx):
    raw = raw_of(ctx)
    return None if raw is None else json.loads(raw)


problems: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if not cond:
        problems.append(f"{name}: {detail}")


def hub_compatible(entries) -> tuple[bool, str]:
    """허브 loadSavedParties 규칙: 배열(≤3), 각 항목은 members(문자열 배열) 또는 teams(2개 문자열 배열)·savedAt."""
    if not isinstance(entries, list):
        return False, "목록 배열 아님"
    if len(entries) > PARTY_LIMIT:
        return False, f"3개 초과({len(entries)})"
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            return False, f"[{i}] 객체 아님"
        if "savedAt" in e and not isinstance(e["savedAt"], str):
            return False, f"[{i}] savedAt 형식"
        if "teams" in e and isinstance(e["teams"], list):
            if len(e["teams"]) != 2 or not all(isinstance(t, list) and all(n in ROSTER_SET for n in t) for t in e["teams"]):
                return False, f"[{i}] teams 형식/이름"
        elif "members" in e and isinstance(e["members"], list):
            if not all(isinstance(n, str) and n in ROSTER_SET for n in e["members"]):
                return False, f"[{i}] members 이름"
        else:
            return False, f"[{i}] members/teams 없음"
    return True, ""


# ------------------------------------------------------------------ 테스트


def test_empty_visit_and_first_save() -> None:
    # 키 없음: 단순 방문에 아무것도 쓰지 않음
    ctx = run_page(None)
    s = snap(ctx)
    check("키 없음 방문: 저장 0", raw_of(ctx) is None, str(s["raw"]))
    check("키 없음 방문: 상태 문구", "저장된 파티 없음" in s["source"], s["source"])
    check("키 없음 방문: 빈 목록 안내", "저장된 파티가 없습니다" in s["list"], s["list"])
    check("키 없음 방문: 경고 숨김", s["warnHidden"] is True and s["warn"] == "", s["warn"])

    # 0개 파티([]) 방문: 원본 유지
    ctx = run_page("[]")
    s = snap(ctx)
    check("0개 방문: 원본 유지", raw_of(ctx) == "[]", str(raw_of(ctx)))
    check("0개 방문: 저장 0 / 3", "저장 0 / 3" in s["source"], s["source"])

    # 빈 초안 저장 시도 → 저장 안 함
    click_save(ctx)
    s = snap(ctx)
    check("빈 편성 저장: 쓰지 않음", raw_of(ctx) == "[]", str(raw_of(ctx)))
    check("빈 편성 저장: 안내", "먼저 파티를 편성" in s["toast"], s["toast"])

    # 슬롯 변경만으로는 저장하지 않음
    set_slots(ctx, ["detective", "cinderella"])
    check("슬롯 변경만: 저장 안 함", raw_of(ctx) == "[]", str(raw_of(ctx)))
    s = snap(ctx)
    check("슬롯 변경만: 초안 2/4", s["count"] == "2 / 4", s["count"])
    check("슬롯 변경만: 저장 전 표시", "저장 전" in s["saved"], s["saved"])

    # 명시 저장 → 허브 형식 목록
    click_save(ctx)
    entries = party_of(ctx)
    ok, why = hub_compatible(entries)
    check("첫 저장: 허브 호환 형식", ok, f"{why} / {entries}")
    check("첫 저장: 이름 members", entries and entries[0].get("members") == ["탐정", "신데렐라"], str(entries))
    check("첫 저장: savedAt ISO", entries and isinstance(entries[0].get("savedAt"), str) and entries[0]["savedAt"].startswith("2026-12-18"), str(entries))
    s = snap(ctx)
    check("첫 저장: 1 / 3 표시", "저장 1 / 3" in s["source"], s["source"])
    check("첫 저장: 목록 행 1개", s["list"].count("my-party-saved-row") == 1, s["list"])
    check("첫 저장: 성공 안내", "저장했습니다" in s["toast"], s["toast"])

    # 새로고침(재로드): 같은 저장값으로 새 페이지
    ctx2 = run_page(raw_of(ctx))
    s2 = snap(ctx2)
    check("첫 저장 재로드: 초안 복원", s2["count"] == "2 / 4" and s2["slotOptions"][:2] == ["detective", "cinderella"], str(s2["slotOptions"]))
    check("첫 저장 재로드: 저장 1에 있음", "저장 1에 있음" in s2["saved"], s2["saved"])
    check("첫 저장 재로드: 원본 유지", raw_of(ctx2) == raw_of(ctx))


def test_one_party_and_explicit_edit() -> None:
    seeded = json.dumps([{"members": ["탐정", "신데렐라"], "savedAt": "2026-01-01T00:00:00.000Z"}], ensure_ascii=False)
    ctx = run_page(seeded)
    s = snap(ctx)
    check("1개 방문: 원본 유지", raw_of(ctx) == seeded, str(raw_of(ctx)))
    check("1개 방문: 초안=저장 1", s["count"] == "2 / 4" and s["slotOptions"][:2] == ["detective", "cinderella"], str(s["slotOptions"]))
    check("1개 방문: 저장 1에 있음", "저장 1에 있음" in s["saved"], s["saved"])
    check("1개 방문: 목록 1행·이름", s["list"].count("my-party-saved-row") == 1 and "탐정 · 신데렐라" in s["list"], s["list"])

    # 같은 편성 그대로 저장 → 같은 칸의 savedAt만 갱신, 순서 유지
    click_save(ctx)
    entries = party_of(ctx)
    check("1개 같은 편성 저장: 개수 1", len(entries) == 1, str(entries))
    check("1개 같은 편성 저장: savedAt 갱신", entries[0]["savedAt"] != "2026-01-01T00:00:00.000Z", str(entries))
    check("1개 같은 편성 저장: members 유지", entries[0]["members"] == ["탐정", "신데렐라"], str(entries))

    # 불러오기 → 편집 → 덮어쓰기(명시 선택)
    ctx = run_page(seeded)
    click_load(ctx, 0)
    s = snap(ctx)
    check("불러오기: 버튼 문구", s["saveBtn"] == "저장 1에 덮어쓰기", s["saveBtn"])
    check("불러오기: 편집 중 표시", "is-editing" in s["list"] and "편집 중" in s["list"], s["list"])
    check("불러오기: 저장 안 함", raw_of(ctx) == seeded)
    set_slots(ctx, ["detective", "gratia"])
    click_save(ctx)
    entries = party_of(ctx)
    check("덮어쓰기: 1개 유지", len(entries) == 1, str(entries))
    check("덮어쓰기: members 갱신", entries[0]["members"] == ["탐정", "그라티아"], str(entries))
    check("덮어쓰기: 원래 savedAt 보존 아님(갱신)", entries[0]["savedAt"] != "2026-01-01T00:00:00.000Z")
    s = snap(ctx)
    check("덮어쓰기: 버튼 원복", s["saveBtn"] == "파티 저장", s["saveBtn"])

    # 새 편성(다른 서명) 저장 → 앞에 추가(기존 순서·메타 보존)
    ctx = run_page(seeded)
    set_slots(ctx, ["rex", "tinsley"])
    click_save(ctx)
    entries = party_of(ctx)
    check("새 편성 추가: 2개", len(entries) == 2, str(entries))
    check("새 편성 추가: 새것이 앞", entries[0]["members"] == ["렉스", "틴슬리"], str(entries))
    check("새 편성 추가: 기존 파티·savedAt 보존", entries[1] == {"members": ["탐정", "신데렐라"], "savedAt": "2026-01-01T00:00:00.000Z"}, str(entries))


def test_full_list_protects_existing_parties() -> None:
    seeded_entries = [
        {"members": ["탐정", "신데렐라"], "savedAt": "2026-01-01T00:00:00.000Z", "id": "p1", "title": "메인 파티", "note": {"by": "현집"}},
        {"teams": [["렉스", "틴슬리"], ["코델리아", "수잔"]], "savedAt": "2026-01-02T00:00:00.000Z", "memo": "2팀"},
        {"members": ["알프", "아르고스"], "savedAt": "2026-01-03T00:00:00.000Z"},
    ]
    seeded = json.dumps(seeded_entries, ensure_ascii=False)
    ctx = run_page(seeded)
    s = snap(ctx)
    check("3개 방문: 원본 유지", raw_of(ctx) == seeded)
    check("3개 방문: 3 / 3 표시", "저장 3 / 3" in s["source"], s["source"])
    check("3개 방문: 목록 3행", s["list"].count("my-party-saved-row") == 3, s["list"])
    check("3개 방문: 2팀 행 평탄화 없음", "1팀 렉스 · 틴슬리 / 2팀 코델리아 · 수잔" in s["list"] and "허브에서 편집" in s["list"], s["list"])
    check("3개 방문: 2팀 행에 4칸 불러오기 없음", 'data-party-load="1"' not in s["list"], s["list"])
    check("3개 방문: 초안은 첫 1팀(저장 1)", s["slotOptions"][:2] == ["detective", "cinderella"], str(s["slotOptions"]))

    # 가득 찬 상태에서 새 편성 저장 → 교체 금지 + 안내
    set_slots(ctx, ["gratia", "morgane"])
    click_save(ctx)
    s = snap(ctx)
    check("가득 참 저장: 원본 바이트 유지", raw_of(ctx) == seeded, str(raw_of(ctx)))
    check("가득 참 저장: 경고 표시", s["warnHidden"] is False and "가득 찼습니다" in s["warn"], s["warn"])
    check("가득 참 저장: 토스트 안내", "가득 찼습니다" in s["toast"], s["toast"])
    check("가득 참 저장: 초안은 유지", s["count"] == "2 / 4" and s["slotOptions"][:2] == ["gratia", "morgane"], str(s["slotOptions"]))

    # 불러오기로 명시 선택한 저장 3 편집 → 그 칸만 덮어쓰기(다른 칸 메타 보존)
    click_load(ctx, 2)
    check("가득 참 불러오기: 저장 안 함", raw_of(ctx) == seeded)
    set_slots(ctx, ["알프", "argos", "firtho"])
    click_save(ctx)
    entries = party_of(ctx)
    check("명시 편집: 개수 3 유지", len(entries) == 3, str(entries))
    check("명시 편집: 대상 칸만 변경", entries[2]["members"] == ["알프", "아르고스", "퍼소"], str(entries[2]))
    check("명시 편집: 칸 순서 유지", entries[0] == seeded_entries[0] and entries[1] == seeded_entries[1], str(entries))
    check("명시 편집: savedAt 갱신", entries[2]["savedAt"] != "2026-01-03T00:00:00.000Z")
    check("명시 편집: 허브 호환", hub_compatible(entries)[0], hub_compatible(entries)[1])

    # 지우기(사용자 선택) → 그다음 새 편성 저장 가능
    ctx = run_page(raw_of(ctx))
    click_delete(ctx, 1)
    entries = party_of(ctx)
    check("지우기: 2개 남음", len(entries) == 2, str(entries))
    check("지우기: 2팀 항목만 제거", entries[0] == seeded_entries[0] and entries[1]["members"] == ["알프", "아르고스", "퍼소"], str(entries))
    set_slots(ctx, ["gratia", "morgane"])
    click_save(ctx)
    entries = party_of(ctx)
    check("지우기 뒤 저장: 3개", len(entries) == 3, str(entries))
    check("지우기 뒤 저장: 새 파티가 앞", entries[0]["members"] == ["그라티아", "모르가네"], str(entries))
    check("지우기 뒤 저장: 기존 순서 보존", entries[1] == seeded_entries[0] and entries[2]["members"] == ["알프", "아르고스", "퍼소"], str(entries))
    check("지우기 뒤 저장: 허브 호환", hub_compatible(entries)[0], hub_compatible(entries)[1])


def test_stale_recheck_before_write() -> None:
    first = json.dumps([
        {"members": ["탐정", "신데렐라"], "savedAt": "2026-01-01T00:00:00.000Z"},
        {"members": ["알프", "아르고스"], "savedAt": "2026-01-02T00:00:00.000Z"},
    ], ensure_ascii=False)
    ctx = run_page(first)
    # 다른 탭에서 저장본이 바뀐 상황을 흉내
    changed = json.dumps([
        {"members": ["렉스", "틴슬리"], "savedAt": "2026-02-01T00:00:00.000Z"},
        {"members": ["알프", "아르고스"], "savedAt": "2026-01-02T00:00:00.000Z"},
    ], ensure_ascii=False)
    ctx.eval("window.localStorage.setItem(%s, %s);" % (json.dumps(PARTY_KEY), json.dumps(changed, ensure_ascii=False)))

    # 다른 탭 변경을 모른 채 저장: 재확인으로 최신 목록 기준 반영(중복 없이 추가)
    click_save(ctx)
    entries = party_of(ctx)
    check("재확인 저장: 최신 목록에 추가", len(entries) == 3 and entries[1]["members"] == ["렉스", "틴슬리"] and entries[2]["members"] == ["알프", "아르고스"], str(entries))
    check("재확인 저장: 내 편성 포함", entries[0]["members"] == ["탐정", "신데렐라"], str(entries))

    # 편집 중이던 저장본이 다른 탭에서 바뀌면 덮어쓰지 않음(stale)
    ctx = run_page(first)
    click_load(ctx, 0)  # 저장 1 편집 시작
    ctx.eval("window.localStorage.setItem(%s, %s);" % (json.dumps(PARTY_KEY), json.dumps(changed, ensure_ascii=False)))
    set_slots(ctx, ["detective", "gratia"])
    click_save(ctx)
    s = snap(ctx)
    check("편집 중 변경: 쓰지 않음", raw_of(ctx) == changed, str(raw_of(ctx)))
    check("편집 중 변경: stale 안내", "바뀌어 덮어쓰지 않았습니다" in s["warn"] or "바뀌어 덮어쓰지 않았습니다" in s["toast"], s["warn"] + " | " + s["toast"])

    # 지우기도 토큰이 바뀌면 실행하지 않음
    ctx = run_page(first)
    ctx.eval("window.localStorage.setItem(%s, %s);" % (json.dumps(PARTY_KEY), json.dumps(changed, ensure_ascii=False)))
    click_delete(ctx, 0)
    check("지우기 stale: 쓰지 않음", raw_of(ctx) == changed, str(raw_of(ctx)))
    s = snap(ctx)
    check("지우기 stale: 안내", "바뀌어 덮어쓰지 않았습니다" in s["warn"] or "바뀌어" in s["toast"], s["warn"] + " | " + s["toast"])


def test_duo_party_not_flattened() -> None:
    duo = [{"teams": [["렉스", "틴슬리"], ["코델리아", "수잔"]], "savedAt": "2026-01-05T00:00:00.000Z", "memo": "2팀 원본"}]
    seeded = json.dumps(duo, ensure_ascii=False)
    ctx = run_page(seeded)
    s = snap(ctx)
    check("2팀만 방문: 원본 유지", raw_of(ctx) == seeded)
    check("2팀만 방문: 4칸에 평탄화 안 함", s["count"] == "0 / 4" and all(v in ("", None) for v in s["slotOptions"]), str(s["slotOptions"]))
    check("2팀만 방문: 2팀 행 표시", "저장 1 · 2팀" in s["list"] and "1팀 렉스 · 틴슬리 / 2팀 코델리아 · 수잔" in s["list"], s["list"])
    check("2팀만 방문: 불러오기 버튼 없음", "data-party-load" not in s["list"], s["list"])

    # 2팀 항목이 있는 목록에 새 1팀 저장 → 2팀 항목은 필드 그대로 보존
    set_slots(ctx, ["detective", "morgane"])
    click_save(ctx)
    entries = party_of(ctx)
    check("2팀+새 저장: 2개", len(entries) == 2, str(entries))
    check("2팀+새 저장: 새 1팀이 앞", entries[0]["members"] == ["탐정", "모르가네"], str(entries))
    check("2팀+새 저장: 2팀 메타데이터 보존", entries[1] == duo[0], str(entries))
    check("2팀+새 저장: 허브 호환", hub_compatible(entries)[0], hub_compatible(entries)[1])

    # 2팀 인덱스에 불러오기를 강제해도 평탄화하지 않음
    ctx = run_page(seeded)
    click_load(ctx, 0)
    s = snap(ctx)
    check("2팀 불러오기 강제: 초안 변화 없음", s["count"] == "0 / 4" and s["saveBtn"] == "파티 저장", s["count"] + " / " + s["saveBtn"])
    check("2팀 불러오기 강제: 저장값 유지", raw_of(ctx) == seeded)


def test_legacy_formats() -> None:
    # (a) MY 구형 ID 단일 배열
    legacy_ids = json.dumps(["detective", "cinderella", "morgane"])
    ctx = run_page(legacy_ids)
    s = snap(ctx)
    check("구형 ID 배열 방문: 원본 유지(자동 변환 없음)", raw_of(ctx) == legacy_ids, str(raw_of(ctx)))
    check("구형 ID 배열 방문: 3명 초안", s["slotOptions"][:3] == ["detective", "cinderella", "morgane"], str(s["slotOptions"]))
    check("구형 ID 배열 방문: 구형 문구", "구형 단일 파티" in s["source"] and "구형 기록" in s["list"], s["source"] + " | " + s["list"])
    # 명시 저장 시 허브 형식(이름)으로 변환
    click_save(ctx)
    entries = party_of(ctx)
    check("구형 ID 배열 저장: 허브 형식 변환", hub_compatible(entries)[0] and len(entries) == 1, str(entries))
    check("구형 ID 배열 저장: 이름 변환", entries[0]["members"] == ["탐정", "신데렐라", "모르가네"], str(entries))

    # (b) 허브 구형 이름 문자열 배열
    legacy_names = json.dumps(["탐정", "신데렐라"], ensure_ascii=False)
    ctx = run_page(legacy_names)
    s = snap(ctx)
    check("구형 이름 배열 방문: 원본 유지", raw_of(ctx) == legacy_names)
    check("구형 이름 배열 방문: 초안 2명", s["slotOptions"][:2] == ["detective", "cinderella"], str(s["slotOptions"]))
    set_slots(ctx, ["gratia", "argos"])
    click_save(ctx)
    entries = party_of(ctx)
    check("구형 이름 배열 저장: 새 파티 + 구형 유지 변환", len(entries) == 2 and entries[0]["members"] == ["그라티아", "아르고스"] and entries[1]["members"] == ["탐정", "신데렐라"], str(entries))
    check("구형 이름 배열 저장: 허브 호환", hub_compatible(entries)[0], hub_compatible(entries)[1])

    # (c) 구형 단일 객체(slots 필드 + 부가 정보)
    legacy_obj = json.dumps({"slots": ["detective", "cinderella"], "savedAt": "2025-05-05T00:00:00.000Z", "memo": "옛 메모"}, ensure_ascii=False)
    ctx = run_page(legacy_obj)
    s = snap(ctx)
    check("구형 객체 방문: 원본 유지", raw_of(ctx) == legacy_obj)
    check("구형 객체 방문: 2명·구형 문구", s["slotOptions"][:2] == ["detective", "cinderella"] and "구형" in s["source"], s["slotOptions"][:2])
    click_save(ctx)
    entries = party_of(ctx)
    check("구형 객체 저장: 1개", len(entries) == 1, str(entries))
    check("구형 객체 저장: members 이름 변환", entries[0].get("members") == ["탐정", "신데렐라"], str(entries))
    check("구형 객체 저장: savedAt·memo 보존", entries[0].get("savedAt") == "2025-05-05T00:00:00.000Z" and entries[0].get("memo") == "옛 메모", str(entries))
    check("구형 객체 저장: 옛 slots 필드 정리", "slots" not in entries[0], str(entries))
    check("구형 객체 저장: 허브 호환", hub_compatible(entries)[0], hub_compatible(entries)[1])

    # (d) 구형 단일 객체(members 필드 + 부가 정보) 그대로 저장 → 원본 필드 보존
    legacy_obj2 = json.dumps({"members": ["탐정"], "savedAt": "2025-06-06T00:00:00.000Z", "extra": {"a": 1}}, ensure_ascii=False)
    ctx = run_page(legacy_obj2)
    click_save(ctx)
    entries = party_of(ctx)
    check("구형 members 객체 저장: 부가 필드 보존", entries[0].get("extra") == {"a": 1} and entries[0].get("members") == ["탐정"], str(entries))


def test_corrupt_unsupported_protect_original() -> None:
    for label, raw in [
        ("손상 JSON", "{not valid json"),
        ("미지원 문자열", json.dumps("hello")),
        ("미지원 숫자", "123"),
        ("미지원 객체", json.dumps({"foo": 1})),
        ("미지원 혼합 배열", json.dumps([{"members": ["탐정"]}, 42], ensure_ascii=False)),
        ("미지원 teams 길이", json.dumps([{"teams": [["탐정"]]}], ensure_ascii=False)),
    ]:
        ctx = run_page(raw)
        s = snap(ctx)
        check(f"{label} 방문: 원본 보존", raw_of(ctx) == raw, str(raw_of(ctx)))
        expect = "손상" if label == "손상 JSON" else "지원하지 않는 형식"
        check(f"{label} 방문: 안내", s["warnHidden"] is False and expect in s["warn"], s["warn"])
        check(f"{label} 방문: 상태 문구", "원본 보존" in s["source"], s["source"])
        check(f"{label} 방문: 목록 비움 안내", "표시할 수 없습니다" in s["list"], s["list"])
        # 초안을 채워도 저장 차단
        set_slots(ctx, ["detective", "cinderella"])
        click_save(ctx)
        check(f"{label} 저장 시도: 쓰지 않음", raw_of(ctx) == raw, str(raw_of(ctx)))
        s2 = snap(ctx)
        check(f"{label} 저장 시도: 안내", expect in s2["warn"] or expect in s2["toast"], s2["warn"] + " | " + s2["toast"])
        # 지우기·다시 읽기도 원본 보존
        click_delete(ctx, 0)
        check(f"{label} 지우기: 쓰지 않음", raw_of(ctx) == raw)
        click_reload(ctx)
        check(f"{label} 다시 읽기: 원본 보존", raw_of(ctx) == raw)


def test_read_and_write_failures() -> None:
    # 읽기 예외: 저장소 차단
    seeded = json.dumps([{"members": ["탐정", "신데렐라"], "savedAt": "2026-01-01T00:00:00.000Z"}], ensure_ascii=False)
    ctx = run_page(seeded, get_throws=True)
    s = snap(ctx)
    check("읽기 실패: 안내 표시", s["warnHidden"] is False and ("읽지 못" in s["warn"] or "손상" in s["warn"] or "지원" in s["warn"]), s["warn"])
    check("읽기 실패: 원본 보존", raw_of(ctx) == seeded)
    set_slots(ctx, ["detective", "gratia"])
    click_save(ctx)
    check("읽기 실패 저장: 쓰지 않음", raw_of(ctx) == seeded, str(raw_of(ctx)))
    s = snap(ctx)
    check("읽기 실패 저장: 안내", "읽지 못" in s["warn"] or "읽지 못" in s["toast"], s["warn"] + " | " + s["toast"])

    # 쓰기 실패(용량/차단 예외): 원본 보존 + 안내, 복구 후 재시도 성공
    ctx = run_page(seeded, set_throws=True)
    set_slots(ctx, ["detective", "gratia"])
    click_save(ctx)
    s = snap(ctx)
    check("쓰기 실패: 원본 보존", raw_of(ctx) == seeded, str(raw_of(ctx)))
    check("쓰기 실패: 경고 표시", s["warnHidden"] is False and "저장하지 못했습니다" in s["warn"], s["warn"])
    check("쓰기 실패: 토스트 안내", "저장하지 못했습니다" in s["toast"], s["toast"])
    check("쓰기 실패: 초안 유지", s["slotOptions"][:2] == ["detective", "gratia"], str(s["slotOptions"]))
    # 저장 차단 해제 후 재시도
    ctx.eval("window.localStorage.setItem = window.__origSetItem;")
    click_save(ctx)
    entries = party_of(ctx)
    check("쓰기 복구 뒤 재시도: 저장됨", isinstance(entries, list) and len(entries) == 2 and entries[0]["members"] == ["탐정", "그라티아"], str(entries))
    s = snap(ctx)
    check("쓰기 복구 뒤: 경고 해제", s["warnHidden"] is True or s["warn"] == "", s["warn"])


def test_clear_does_not_delete_saved() -> None:
    seeded = json.dumps([{"members": ["탐정", "신데렐라"], "savedAt": "2026-01-01T00:00:00.000Z"}], ensure_ascii=False)
    ctx = run_page(seeded)
    click_clear(ctx)
    s = snap(ctx)
    check("비우기: 저장값 유지", raw_of(ctx) == seeded, str(raw_of(ctx)))
    check("비우기: 초안만 비움", s["count"] == "0 / 4" and s["slotOptions"] == ["", "", "", ""], str(s["slotOptions"]))
    check("비우기: 목록 유지", s["list"].count("my-party-saved-row") == 1, s["list"])
    check("비우기: 안내", "저장된 파티는 그대로" in s["toast"], s["toast"])


def main() -> int:
    for fn in [
        test_empty_visit_and_first_save,
        test_one_party_and_explicit_edit,
        test_full_list_protects_existing_parties,
        test_stale_recheck_before_write,
        test_duo_party_not_flattened,
        test_legacy_formats,
        test_corrupt_unsupported_protect_original,
        test_read_and_write_failures,
        test_clear_does_not_delete_saved,
    ]:
        fn()
    if problems:
        print(f"[034-A] 실패 {len(problems)}건")
        for p in problems:
            print("  -", p)
        return 1
    print("[034-A] 모두 통과 — 0/1/3개·2팀·구형 배열/객체·손상/미지원·읽기/쓰기 실패·가득 참·stale 재확인·비우기·재로드")
    return 0


if __name__ == "__main__":
    sys.exit(main())
