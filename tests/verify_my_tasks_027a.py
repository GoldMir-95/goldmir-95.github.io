#!/usr/bin/env python3
"""업무 027-A 검증 — MY NEXA 숙제 자동 초기화·직접 진입·쿠폰 즐겨찾기 범위.

    python3 tests/verify_my_tasks_027a.py

확인 내용
  1) 신규 방문: 기본 4게임(33개)으로 채우지 않고 '관심 게임 없음' 안내 + 게임 선택/관심 게임 설정 진입
  2) MY 선방문(기존 기본 4게임 autoInit 저장값) 후 원신 등록 → 원신 1개(0/8)로 재평가
  3) 원신만 관심 게임: 0/8, 저장 games 갱신
  4) ARC(미지원): 33개 대체 없이 '숙제 데이터 없음' 안내 + 설정 진입
  5) 혼합(원신+ARC): 원신 8개 + ARC 제외 안내
  6) 명시 선택(userConfigured, wuwa): 관심 게임이 바뀌어도 보존
  7) 전부 끔(userConfigured, 모두 false): 보존, 0/0 '켠 게임 없음'
  8) 지역(europe)·완료 이력(dailyDone): 자동 재평가에서 보존
  9) /my/#tab-tasks 직접 진입: tasks 탭 선택·panel 표시
 10) 쿠폰 ★ 내 즐겨찾기: 상단 숫자·요약 분모·목록이 같은 범위, 전체 수치는 별도 표기
 11) 쿠폰 데이터 없음(미지원) vs 전부 완료(0건) 안내 구분

공용 테스트(verify_codes_b19.py)의 가짜 DOM·QuickJS 실행 틀을 그대로 재사용합니다.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

try:
    import quickjs  # noqa: F401
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: python3 -m pip install -r tests/requirements-dev.txt")

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import verify_codes_b19 as b19  # noqa: E402


def my_script() -> str:
    script = b19.inline_script(ROOT / "site" / "extra" / "my" / "index.html")
    return script.replace("{{BASE}}", "").replace("{{ORIGIN}}", "https://example.com").replace("{{BUILD_ID}}", "test")


MY_JS = my_script()
LEGACY = {
    "v": 2,
    "games": {"silver-palace": True, "genshin": True, "wuwa": True, "starrail": True},
    "region": "asia", "dayKeys": {}, "weekKeys": {}, "dailyDone": {}, "weeklyDone": {},
    "autoInit": True,
}


def fav(slug: str, name: str = "") -> dict:
    return {"slug": slug, "name": name or slug, "url": f"/{slug}/", "color": "#60a5fa", "img": ""}


def run_page(tasks=None, favs=None, used=None, hash_value: str = "", now_ms: int | None = None):
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    ctx = b19.new_page_ctx(now_ms)
    setup = []
    if tasks is not None:
        setup.append("window.localStorage.setItem('nexa:my:tasks:v1', %s);" % json.dumps(json.dumps(tasks, ensure_ascii=False), ensure_ascii=False))
    else:
        setup.append("window.localStorage.removeItem('nexa:my:tasks:v1');")
    if favs is not None:
        setup.append("window.localStorage.setItem('nexa:favs:v1', %s);" % json.dumps(json.dumps(favs, ensure_ascii=False), ensure_ascii=False))
    else:
        setup.append("window.localStorage.removeItem('nexa:favs:v1');")
    if used is not None:
        setup.append("window.localStorage.setItem('nexa:codes:used', %s);" % json.dumps(json.dumps(used, ensure_ascii=False), ensure_ascii=False))
    else:
        setup.append("window.localStorage.removeItem('nexa:codes:used');")
    if hash_value:
        setup.append("window.location.hash = %s;" % json.dumps(hash_value))
    ctx.eval("".join(setup))
    ctx.eval(MY_JS)
    return ctx


def snap(ctx) -> dict:
    raw = ctx.eval(r"""
    (function () {
      function el(id) { return __els[id] || { textContent: "", innerHTML: "", hidden: false, getAttribute: function () { return null; } }; }
      function has(hay, needle) { return String(hay === undefined || hay === null ? "" : hay).indexOf(needle) > -1; }
      var storedTasks = null;
      try { storedTasks = JSON.parse(window.localStorage.getItem("nexa:my:tasks:v1") || "null"); } catch (e) {}
      var body = el("task-body").innerHTML || "";
      var groups = (body.match(/class="my-group"/g) || []).length;
      var checks = (body.match(/data-task-kind=/g) || []).length;
      var m = /data-task-setup="([a-z-]+)"/.exec(body);
      var codeEmpty = el("codes-empty");
      var list = el("codes-list").innerHTML || "";
      return JSON.stringify({
        taskProgress: el("task-progress").textContent,
        kpiTasks: el("kpi-tasks").textContent,
        tabTasks: el("tab-n-tasks").textContent,
        myChip: el("my-chip").textContent,
        taskBody: body,
        groups: groups,
        checks: checks,
        setup: m ? m[1] : null,
        hasGameSelectBtn: has(body, "data-task-focus-games"),
        hasOpenFavsBtn: has(body, "data-task-open-favs") && has(body, "/ko/"),
        gamesHtml: el("task-games").innerHTML || "",
        favsNoteHidden: !!el("task-favs-note").hidden,
        favsNote: el("task-favs-note").textContent || "",
        ovEmpty: (el("ov-empty").hidden ? "" : el("ov-empty").innerHTML || ""),
        ovNext: el("ov-next").innerHTML || "",
        codesCount: el("codes-count").textContent,
        codesSummary: el("codes-summary").innerHTML || "",
        codesStateCounts: el("codes-state-counts").textContent || "",
        tabCodes: el("tab-n-codes").textContent,
        kpiCodes: el("kpi-codes").textContent,
        codesList: list,
        codesListCount: (list.match(/<li class="my-item/g) || []).length,
        codesEmptyHidden: !!codeEmpty.hidden,
        codesEmpty: codeEmpty.innerHTML || "",
        codesEmptyKind: codeEmpty.getAttribute ? codeEmpty.getAttribute("data-codes-empty") : null,
        storedTasks: storedTasks,
        storedFavs: window.localStorage.getItem("nexa:favs:v1"),
        selectedTabs: ["overview", "tasks", "roster", "codes", "advisor"].filter(function (n) { return el("tab-" + n).getAttribute("aria-selected") === "true"; }),
        panelTasksHidden: !!el("panel-tasks").hidden,
        panelCodesHidden: !!el("panel-codes").hidden
      });
    })()
    """)
    return json.loads(raw)


problems: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if not cond:
        problems.append(f"{name}: {detail}")


def fire_chip_click(ctx, attr: str, value: str) -> None:
    ctx.eval(r"""
    (function () {
      var target = {
        tagName: "BUTTON", parentNode: null,
        getAttribute: function (k) { return k === %s ? %s : null; },
        hasAttribute: function () { return false; },
        preventDefault: function () {}
      };
      var hs = __docHandlers.click || [];
      for (var i = 0; i < hs.length; i++) hs[i]({ target: target, preventDefault: function () {} });
    })()
    """ % (json.dumps(attr), json.dumps(value)))


def test_new_visitor() -> None:
    ctx = run_page()
    s = snap(ctx)
    check("신규: task-setup no-favs", s["setup"] == "no-favs" and s["checks"] == 0, s["taskBody"][:120])
    check("신규: 33개 기본값 없음", s["taskProgress"] == "0 / 0 완료" and s["kpiTasks"] == "0/0" and s["tabTasks"] == "0/0", s["taskProgress"])
    check("신규: 설정 진입 버튼", s["hasGameSelectBtn"] and s["hasOpenFavsBtn"], s["taskBody"][:200])
    check("신규: autoInit 저장", (s["storedTasks"] or {}).get("autoInit") is True and (s["storedTasks"] or {}).get("games") == {}, str(s["storedTasks"]))
    check("신규: 개요 안내", "관심 게임" in s["ovEmpty"], s["ovEmpty"])
    check("신규: ov-next 비움", s["ovNext"] == "", s["ovNext"])


def test_my_previsit_then_genshin() -> None:
    # (a) 구형 MY 선방문 저장값(autoInit + 기본 4게임) 뒤 원신 등록
    ctx = run_page(tasks=LEGACY, favs=[fav("genshin", "원신")])
    s = snap(ctx)
    check("선방문 구형: 원신만 재평가", s["groups"] == 1 and s["checks"] == 8 and s["taskProgress"] == "0 / 8 완료", f"{s['groups']} {s['checks']} {s['taskProgress']}")
    check("선방문 구형: 저장 games 갱신", s["storedTasks"]["games"] == {"genshin": True} and s["storedTasks"].get("autoInit") is True, str(s["storedTasks"]))
    check("선방문 구형: 원신 칩 켬", 'data-task-game="genshin" aria-pressed="true"' in s["gamesHtml"], s["gamesHtml"][:300])
    check("선방문 구형: ARC 아님 note 숨김", s["favsNoteHidden"], s["favsNote"])
    # (b) 새 동작의 MY 선방문(autoInit + games {}) 뒤 원신 등록
    fresh = {"v": 2, "games": {}, "region": "asia", "dayKeys": {}, "weekKeys": {}, "dailyDone": {}, "weeklyDone": {}, "autoInit": True}
    ctx = run_page(tasks=fresh, favs=[fav("genshin", "원신")])
    s = snap(ctx)
    check("선방문 신규빈맵: 원신만 재평가", s["checks"] == 8 and s["taskProgress"] == "0 / 8 완료" and s["storedTasks"]["games"] == {"genshin": True}, f"{s['checks']} {s['taskProgress']}")


def test_genshin_only() -> None:
    ctx = run_page(favs=[fav("genshin", "원신")])
    s = snap(ctx)
    check("원신: 0/8", s["checks"] == 8 and s["taskProgress"] == "0 / 8 완료" and s["kpiTasks"] == "0/8" and s["myChip"] == "숙제 0/8", f"{s['checks']} {s['taskProgress']} {s['kpiTasks']} {s['myChip']}")
    check("원신: 저장 games", s["storedTasks"]["games"] == {"genshin": True}, str(s["storedTasks"]))


def test_arc_unsupported() -> None:
    ctx = run_page(favs=[fav("arc-raiders", "아크 레이더스")])
    s = snap(ctx)
    check("ARC: 미지원 안내", s["setup"] == "unsupported" and "아크 레이더스" in s["taskBody"] and s["checks"] == 0, s["taskBody"][:200])
    check("ARC: 33개 대체 없음", s["taskProgress"] == "0 / 0 완료" and s["storedTasks"]["games"] == {}, f"{s['taskProgress']} {s['storedTasks']}")
    check("ARC: 설정 진입 버튼", s["hasGameSelectBtn"] and s["hasOpenFavsBtn"], s["taskBody"][:240])
    check("ARC: 개요 안내도 미지원", "아크 레이더스" in s["ovEmpty"] and "숙제 데이터" in s["ovEmpty"], s["ovEmpty"])
    check("ARC: 목록 비움", s["ovNext"] == "", s["ovNext"])


def test_mixed() -> None:
    ctx = run_page(favs=[fav("genshin", "원신"), fav("arc-raiders", "아크 레이더스")])
    s = snap(ctx)
    check("혼합: 원신만 8개", s["checks"] == 8 and s["taskProgress"] == "0 / 8 완료", f"{s['checks']} {s['taskProgress']}")
    check("혼합: ARC 제외 안내", (not s["favsNoteHidden"]) and "아크 레이더스" in s["favsNote"] and "제외" in s["favsNote"], s["favsNote"])
    check("혼합: 저장 games 원신만", s["storedTasks"]["games"] == {"genshin": True}, str(s["storedTasks"]))


def test_explicit_and_all_off() -> None:
    explicit = {"v": 2, "games": {"wuwa": True}, "region": "asia", "dayKeys": {}, "weekKeys": {}, "dailyDone": {}, "weeklyDone": {}, "userConfigured": True}
    ctx = run_page(tasks=explicit, favs=[fav("genshin", "원신")])
    s = snap(ctx)
    check("명시 선택: wuwa 보존", s["checks"] == 9 and s["taskProgress"] == "0 / 9 완료" and s["storedTasks"]["games"] == {"wuwa": True}, f"{s['checks']} {s['taskProgress']} {s['storedTasks']['games']}")
    off = {"v": 2, "games": {"silver-palace": False, "genshin": False, "wuwa": False, "starrail": False}, "region": "asia", "dayKeys": {}, "weekKeys": {}, "dailyDone": {}, "weeklyDone": {}, "userConfigured": True}
    ctx = run_page(tasks=off, favs=[fav("genshin", "원신")])
    s = snap(ctx)
    check("전부 끔: 보존 + 켠 게임 없음", s["setup"] == "off" and s["checks"] == 0 and s["taskProgress"] == "0 / 0 완료" and s["storedTasks"]["games"] == off["games"], f"{s['setup']} {s['taskProgress']} {s['storedTasks']['games']}")
    # MY에서 게임 칩을 직접 끄면 userConfigured가 설정됨
    ctx = run_page(favs=[fav("genshin", "원신")])
    fire_chip_click(ctx, "data-task-game", "genshin")
    s = snap(ctx)
    check("게임 칩 끔: userConfigured + off", s["storedTasks"].get("userConfigured") is True and s["setup"] == "off" and "autoInit" not in s["storedTasks"], str(s["storedTasks"]))


def test_region_done_preserved() -> None:
    reg = dict(LEGACY)
    reg["region"] = "europe"
    ctx = run_page(tasks=reg, favs=[fav("genshin", "원신")])
    s = snap(ctx)
    check("지역 보존: europe 유지", s["storedTasks"]["region"] == "europe" and s["checks"] == 33 and s["taskProgress"] == "0 / 33 완료", f"{s['storedTasks']['region']} {s['checks']}")
    done = dict(LEGACY)
    done["dailyDone"] = {"silver-palace:d-stamina": True}
    ctx = run_page(tasks=done, favs=[fav("genshin", "원신")])
    s = snap(ctx)
    check("완료 이력 보존: dailyDone + 33개 유지", s["storedTasks"]["dailyDone"].get("silver-palace:d-stamina") is True and s["checks"] == 33 and s["taskProgress"] == "1 / 33 완료", f"{s['storedTasks']['dailyDone']} {s['taskProgress']}")


def test_direct_hash() -> None:
    ctx = run_page(favs=[fav("genshin", "원신")], hash_value="#tab-tasks")
    s = snap(ctx)
    check("직접 진입: tasks 탭 선택", s["selectedTabs"] == ["tasks"] and s["panelTasksHidden"] is False and s["panelCodesHidden"] is True, str(s["selectedTabs"]))
    check("직접 진입: 숙제 목록 렌더", s["checks"] == 8, str(s["checks"]))
    # 일반 진입은 overview
    ctx = run_page(favs=[fav("genshin", "원신")])
    s = snap(ctx)
    check("일반 진입: overview 선택", s["selectedTabs"] == ["overview"] and s["panelTasksHidden"] is True, str(s["selectedTabs"]))


def test_coupon_scope_and_empty_states() -> None:
    ctx = run_page(favs=[fav("genshin", "원신")])
    s0 = snap(ctx)
    allsum = json.loads(ctx.eval('JSON.stringify(window.NEXA_CODES.summarize({}, new Date()))'))
    check("쿠폰 기본: 전체 숫자", s0["codesCount"] == f"{allsum['eligible']} / {allsum['eligibleTotal']}", s0["codesCount"])
    check("쿠폰 기본: 전체 요약", f"공식 확인 기준 미사용 <b>{allsum['eligible']} / {allsum['eligibleTotal']}</b>" in s0["codesSummary"], s0["codesSummary"])

    fire_chip_click(ctx, "data-code-filter", "fav")
    s = snap(ctx)
    scoped = json.loads(ctx.eval('JSON.stringify(window.NEXA_CODES.summarize({}, new Date(), ["genshin"]))'))
    check("쿠폰 ★: 상단 숫자 범위 일치", s["codesCount"] == f"{scoped['eligible']} / {scoped['eligibleTotal']}", s["codesCount"])
    check("쿠폰 ★: 요약 범위 분모", ("내 즐겨찾기" in s["codesSummary"]) and f"범위 분모 <b>{scoped['eligible']} / {scoped['eligibleTotal']}</b>" in s["codesSummary"], s["codesSummary"])
    check("쿠폰 ★: 전체 수치 별도 표기", f"전체 5게임 <b>{allsum['eligible']} / {allsum['eligibleTotal']}</b>" in s["codesSummary"] and "전체 5게임 기준(선택 범위 밖 포함)" in s["codesStateCounts"], s["codesSummary"])
    check("쿠폰 ★: 목록 수 = 분자", s["codesListCount"] == scoped["eligible"] and scoped["eligible"] > 0, f"{s['codesListCount']} vs {scoped['eligible']}")
    check("쿠폰 ★: 탭 숫자는 전체 별도", s["tabCodes"] == f"{allsum['eligible']}/{allsum['eligibleTotal']}" and s["kpiCodes"] == f"{allsum['eligible']}/{allsum['eligibleTotal']}", f"{s['tabCodes']} {s['kpiCodes']}")

    # 데이터 없음(미지원): ARC 관심 게임
    ctx = run_page(favs=[fav("arc-raiders", "아크 레이더스")])
    fire_chip_click(ctx, "data-code-filter", "fav")
    s_arc = snap(ctx)
    check("쿠폰 미지원: no-data 안내", s_arc["codesEmptyHidden"] is False and s_arc["codesEmptyKind"] == "no-data" and "아크 레이더스" in s_arc["codesEmpty"] and "리딤 코드 데이터가 없습니다" in s_arc["codesEmpty"], s_arc["codesEmpty"])
    check("쿠폰 미지원: 0 / 0 + 전체 별도", s_arc["codesCount"] == "0 / 0" and f"전체 5게임 <b>{allsum['eligible']} / {allsum['eligibleTotal']}</b>" in s_arc["codesSummary"], s_arc["codesCount"])

    # 전부 완료(0건): 원신 공식 확인 코드 모두 사용 (2026-12-24: 실버 팰리스 공식 코드 SILVERPALACE1214가 12-22 만료돼 제재 없음)
    ctx = run_page(favs=[fav("genshin", "원신")])
    ids = json.loads(ctx.eval(r"""
    (function () {
      var C = window.NEXA_CODES, now = new Date(), out = [];
      for (var i = 0; i < C.active.length; i++) {
        var c = C.active[i];
        if (c.g === "genshin" && C.classifyCodeStatus(c, now) === "official_active") out.push(C.usedId(c));
      }
      return JSON.stringify(out);
    })()
    """))
    for cid in ids:
        ctx.eval("__fireChange(%s, true)" % json.dumps(cid))
    fire_chip_click(ctx, "data-code-filter", "fav")
    s_done = snap(ctx)
    check("쿠폰 완료: all-done 안내", s_done["codesEmptyHidden"] is False and s_done["codesEmptyKind"] == "all-done" and "모두 사용했습니다" in s_done["codesEmpty"], f"{s_done['codesEmptyKind']} {s_done['codesEmpty']}")
    check("쿠폰 완료: 0 / 분모", s_done["codesCount"] == f"0 / {scoped['eligibleTotal']}" and f"범위 분모 <b>0 / {scoped['eligibleTotal']}</b>" in s_done["codesSummary"], f"{s_done['codesCount']} {s_done['codesSummary']}")
    check("완료 vs 미지원 안내 구분", s_done["codesEmpty"] != s_arc["codesEmpty"] and s_done["codesEmptyKind"] != s_arc["codesEmptyKind"], f"{s_done['codesEmpty']} / {s_arc['codesEmpty']}")


def test_static_source() -> None:
    html = (ROOT / "site" / "extra" / "my" / "index.html").read_text(encoding="utf-8")
    check("정적: 숙제 카드가 게임 선택 카드보다 먼저", html.find('id="task-card"') > -1 and html.find('id="task-card"') < html.find('id="task-games"'), "task-card order")
    check("정적: hashchange + popstate 처리", 'addEventListener("hashchange"' in html and 'addEventListener("popstate"' in html, "hash handlers")
    check("정적: 기본 진입 skipHash 유지", 'window.setTab("overview", true)' in html, "setTab overview")
    check("정적: 첫 체크 항목 스크롤 처리", "function scrollToFirstTaskItem" in html and 'body.querySelector(".nx-check")' in html, "scrollToFirstTaskItem")
    check("정적: :focus-visible 규칙", ".my-chip:focus-visible" in html and "#task-body input:focus-visible" in html, "focus-visible css")


def main() -> int:
    test_new_visitor()
    test_my_previsit_then_genshin()
    test_genshin_only()
    test_arc_unsupported()
    test_mixed()
    test_explicit_and_all_off()
    test_region_done_preserved()
    test_direct_hash()
    test_coupon_scope_and_empty_states()
    test_static_source()
    if problems:
        for p in problems:
            print("실패:", p, file=sys.stderr)
        print(f"[027-A] 실패 {len(problems)}건", file=sys.stderr)
        return 1
    print("[027-A] 모두 통과 — 신규·MY 선방문·원신·ARC(미지원)·혼합·명시 선택·전부 끔·지역/완료 이력 보존·")
    print("        /my/#tab-tasks 직접 진입·쿠폰 ★ 범위 분모 일치·완료 vs 미지원 안내 구분")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
