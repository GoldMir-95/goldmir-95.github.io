#!/usr/bin/env python3
"""036-E E2E — 실브라우저(Playwright Chromium, 390×844 · 1280×800) 검증.

    python3 tests/036e/e2e_036e.py [--url http://127.0.0.1:PORT] [--dist path] [--json out.json]
    NEXA_ROOT=/workspace/work/036e-before python3 tests/036e/e2e_036e.py   # 수정 전 실패 재현

빌드 산출물(dist)을 로컬 HTTP 서버로 열어 세 과제를 실제 브라우저에서 확인합니다.
  A. 관심 게임 편집 보호 — 12개 상한 차단·안내, 연속 삭제 되돌리기(개별·순서), 다른 탭 변경 병합 보존,
     마지막 1개까지 삭제(0개)와 되돌리기.
  B. 삭제 범위 — MY ‘모두 지우기’ 인라인 확인·취소·확인, 지워지는 항목과 남는 항목이 문구와 실제 동작 일치.
  C. 옛 즐겨찾기 복구 — MY·피드·캘린더·코드센터에서 삭제된 옛 slug 제외(개수·카드·안내)와 저장값 보존.
가로 넘침 0px · 콘솔/페이지 오류 0(외부 광고·giscus 네트워크 실패 제외)도 확인합니다.
"""
from __future__ import annotations

# 107-A (2026-12-24): SUPERSEDED — MY 탭·레이아웃 재구성(087-A·089·102-B)으로 이 e2e 의 클릭 경로가
#   더 이상 성립하지 않습니다(버튼 위치·탭 구조 변경, 14개 게임·캘린더 7→8 키).
#   같은 보호 규칙은 tests/036e/verify_fav_edit_036e.py · verify_old_slug_036e.py ·
#   verify_reset_scope_036e.py · tests/087a/ 가 검증합니다(모두 통과). 원본 실행이 필요하면 --legacy-run.
import sys as _sys
if "--legacy-run" not in _sys.argv:
    print("[036-E e2e] SUPERSEDED — 107-A: MY 화면 재구성으로 클릭 경로 폐기. "
          "대체: tests/036e/verify_*.py · tests/087a/ (원본 실행: --legacy-run)")
    raise SystemExit(0)

import argparse
import datetime
import functools
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIST = ROOT / "dist"
KST = datetime.timezone(datetime.timedelta(hours=9))
VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1280", {"width": 1280, "height": 800}),
]
FAVS = "nexa:favs:v1"
CAL = "nexa:cal:games"
OLD = ["legacy-game", "removed-old"]
TWELVE = ["lol", "pokemon", "tft", "silver-palace", "ananta", "palworld-mobile",
          "wuwa", "genshin", "starrail", "gta-6", "arc-raiders", "dednet"]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_server(directory: Path, port: int) -> tuple[ThreadingHTTPServer, str]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{actual_port}"


def favs_raw(slugs):
    return json.dumps([{"slug": s} for s in slugs], ensure_ascii=False)


def new_page(browser: Browser, viewport: dict) -> tuple[BrowserContext, Page, list[str]]:
    ctx = browser.new_context(viewport=viewport, timezone_id="Asia/Seoul", locale="ko-KR")
    page = ctx.new_page()
    errors: list[str] = []

    def on_pageerror(e):  # noqa: ANN001
        errors.append("pageerror: " + str(e))

    def on_console(m):  # noqa: ANN001
        if m.type != "error":
            return
        text = m.text
        if any(s in text for s in ("ERR_", "giscus", "adsbygoogle", "googlesyndication", "Failed to load resource")):
            return
        errors.append("console: " + text)

    page.on("pageerror", on_pageerror)
    page.on("console", on_console)
    return ctx, page, errors


def overflow(page: Page) -> int:
    return int(page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))


def seed_and_goto(page: Page, base_url: str, path: str, storage: dict) -> None:
    page.goto(base_url + path, wait_until="domcontentloaded")
    page.evaluate(
        """(data) => {
          try { localStorage.clear(); } catch (e) {}
          for (const [k, v] of Object.entries(data)) {
            localStorage.setItem(k, typeof v === "string" ? v : JSON.stringify(v));
          }
        }""",
        storage,
    )
    page.goto(base_url + path, wait_until="domcontentloaded")
    page.wait_for_timeout(250)


def t(page: Page, sel: str) -> str:
    return str(page.evaluate("(s) => { const e = document.querySelector(s); return e ? (e.textContent || '') : ''; }", sel) or "")


def h(page: Page, sel: str) -> str:
    return str(page.evaluate("(s) => { const e = document.querySelector(s); return e ? (e.innerHTML || '') : ''; }", sel) or "")


def v(page: Page, sel: str) -> bool:
    return bool(page.evaluate(
        "(s) => { const e = document.querySelector(s); if (!e) return false;"
        " const st = getComputedStyle(e); if (e.hidden || st.display === 'none' || st.visibility === 'hidden') return false;"
        " const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; }", sel))


def c(page: Page, sel: str, timeout: int = 1500) -> bool:
    loc = page.locator(sel)
    if loc.count() == 0:
        return False
    try:
        loc.first.click(timeout=timeout)
        page.wait_for_timeout(130)
        return True
    except Exception:
        return False


def ls(page: Page, key: str):
    return page.evaluate("(k) => localStorage.getItem(k)", key)


def ls_slugs(page: Page, key: str = FAVS):
    raw = ls(page, key)
    if not raw:
        return []
    try:
        return [x.get("slug") for x in json.loads(raw) if isinstance(x, dict)]
    except Exception:
        return []


def run_viewport(browser: Browser, base_url: str, vp_name: str, viewport: dict) -> dict:
    out: dict[str, Any] = {"viewport": vp_name, "checks": [], "problems": [], "errors": []}

    def rec(name: str, ok_: bool, detail: Any = None):
        out["checks"].append({"check": name, "ok": bool(ok_)})
        if not ok_:
            out["problems"].append(f"[{vp_name}] {name}" + (f" — {detail}" if detail is not None else ""))

    # ================================================================ A. MY 관심 게임 편집 보호
    ctx, page, errors = new_page(browser, viewport)
    try:
        seed_and_goto(page, base_url, "/my/", {FAVS: favs_raw(TWELVE)})
        rec("A1 12개 상태 표시", t(page, "#fav-count").strip() == "12 / 12",
            t(page, "#fav-count"))
        note_vis = v(page, "#fav-limit-note") if page.locator("#fav-limit-note").count() else False
        rec("A2 상한 도달 인라인 안내 표시", note_vis and "상한" in t(page, "#fav-limit-note"),
            t(page, "#fav-limit-note") if page.locator("#fav-limit-note").count() else "요소 없음")
        c(page, '[data-fav-toggle="maplestory"]')
        page.wait_for_timeout(120)
        slugs = ls_slugs(page)
        rec("A3 13번째 추가 차단 + 가장 오래된 게임 유지",
            len(slugs) == 12 and "maplestory" not in slugs and slugs[0] == "lol", str(slugs))
        toast = t(page, "#toast")
        rec("A4 상한 안내 토스트", "최대 12개" in toast or "상한" in toast, toast)

        # 연속 삭제 → 되돌리기
        c(page, '[data-fav-remove="genshin"]')
        c(page, '[data-fav-remove="lol"]')
        page.wait_for_timeout(120)
        rec("A5 연속 2개 삭제 저장", ls_slugs(page) == [s for s in TWELVE if s not in ("genshin", "lol")], str(ls_slugs(page)))
        undo_vis = v(page, "#fav-undo") if page.locator("#fav-undo").count() else False
        rec("A6 되돌리기 영역·2건 표시",
            undo_vis and "2건" in t(page, "#fav-undo-note")
            and page.locator("#fav-undo-list [data-fav-undo-index]").count() == 2,
            t(page, "#fav-undo-note") if page.locator("#fav-undo-note").count() else "요소 없음")

        # 다른 탭(같은 컨텍스트의 두 번째 페이지)에서 maplestory를 실제 UI로 추가
        page2 = ctx.new_page()
        page2.goto(base_url + "/my/", wait_until="domcontentloaded")
        page2.wait_for_timeout(200)
        c(page2, '[data-fav-toggle="maplestory"]')
        page2.wait_for_timeout(200)
        rec("A7 다른 탭에서 maplestory 추가", "maplestory" in ls_slugs(page2), str(ls_slugs(page2)))
        page.wait_for_timeout(200)
        # 첫 탭에서 마지막 삭제(lol) 되돌리기 → 다른 탭이 담은 maplestory 보존 + lol 복구
        c(page, "#fav-undo-last")
        page.wait_for_timeout(200)
        slugs = ls_slugs(page)
        rec("A8 되돌리기: 다른 탭 변경 보존 + lol 복구",
            "maplestory" in slugs and "lol" in slugs and "genshin" not in slugs and len(slugs) == 12, str(slugs))
        rec("A9 되돌리기 후 1건 남음", "1건" in t(page, "#fav-undo-note"), t(page, "#fav-undo-note"))
        # 12개 상태에서 남은 genshin 되돌리기 → 상한 차단
        c(page, "#fav-undo-list [data-fav-undo-index]")
        page.wait_for_timeout(150)
        rec("A10 상한에서 되돌리기 차단", "genshin" not in ls_slugs(page) and "상한" in t(page, "#toast"),
            t(page, "#toast"))
        # 다른 탭에서 maplestory를 빼고 첫 탭에서 genshin 되돌리기
        c(page2, '[data-fav-toggle="maplestory"]')
        page2.wait_for_timeout(200)
        c(page, "#fav-undo-last")
        page.wait_for_timeout(200)
        slugs = ls_slugs(page)
        rec("A11 자리가 나면 되돌리기 성공(원래 상대 위치)",
            "genshin" in slugs and len(slugs) == 12 and slugs.index("genshin") < slugs.index("starrail"), str(slugs))
        page2.close()
        rec("A12 가로 넘침 없음(MY)", overflow(page) == 0, overflow(page))
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # 마지막 1개 → 0개 삭제 + 되돌리기
    ctx, page, errors = new_page(browser, viewport)
    try:
        seed_and_goto(page, base_url, "/my/", {FAVS: favs_raw(["genshin"])})
        c(page, '[data-fav-remove="genshin"]')
        page.wait_for_timeout(150)
        rec("A13 마지막 1개 삭제 → 0개",
            ls_slugs(page) == [] and t(page, "#fav-count").strip() == "0 / 12"
            and v(page, "#fav-empty"), t(page, "#fav-count"))
        c(page, "#fav-undo-last")
        page.wait_for_timeout(150)
        rec("A14 0개에서 되돌리기 복구", ls_slugs(page) == ["genshin"] and t(page, "#fav-count").strip() == "1 / 12",
            str(ls_slugs(page)))
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # ================================================================ B. MY 모두 지우기 삭제 범위
    ctx, page, errors = new_page(browser, viewport)
    try:
        my_storage = {
            FAVS: favs_raw(["genshin", "lol"]),
            "nexa:visited:v1": json.dumps([{"slug": "genshin", "title": "원신", "url": "/genshin/", "t": 1766100000000}], ensure_ascii=False),
            "nexa:my:tasks:v1": json.dumps({"v": 2, "games": {"genshin": True}, "region": "asia", "userConfigured": True,
                                            "dailyDone": {"genshin:d-comm": True}, "weeklyDone": {}, "dayKeys": {}, "weekKeys": {}}),
            "nexa:my:party:note:v1": "내 파티 메모",
            "nexa:sp:roster:v1": json.dumps(["detective", "cinderella"]),
            "nexa:sp:party:v1": json.dumps(["detective", "cinderella"]),
            "nexa:codes:used": json.dumps({"genshin:GCODE1": True}),
            "nexa:cal:view:v1": json.dumps({"wuwa": False}),
            "nexa:recent-search:v1": json.dumps(["원신"], ensure_ascii=False),
            "gi_party": json.dumps({"a": ["detective"]}),
            "nexa:my:theme": "light",
        }
        seed_and_goto(page, base_url, "/my/", my_storage)
        rec("B1 준비: 즐겨찾기 2개", t(page, "#fav-count").strip() == "2 / 12", t(page, "#fav-count"))
        c(page, "[data-wipe-all]")
        page.wait_for_timeout(120)
        confirm_vis = v(page, "#wipe-confirm") if page.locator("#wipe-confirm").count() else False
        rec("B2 모두 지우기 클릭 → 인라인 확인 표시(즉시 삭제 아님)",
            confirm_vis and len(ls_slugs(page)) == 2, f"confirm={confirm_vis} favs={ls_slugs(page)}")
        desc = t(page, "#wipe-confirm-desc") if page.locator("#wipe-confirm-desc").count() else ""
        rec("B3 확인 문구에 지워지는 항목·남는 항목 명시",
            all(w in desc for w in ("지워지는 항목", "즐겨찾기", "최근 방문", "숙제", "파티 메모",
                                    "남는 항목", "코드 사용", "캘린더 설정", "보유 캐릭터", "저장 파티",
                                    "게임 허브 저장값", "검색 기록", "테마")), desc[:200])
        c(page, "[data-wipe-cancel]")
        page.wait_for_timeout(100)
        rec("B4 취소 → 닫힘·유지",
            not v(page, "#wipe-confirm") and len(ls_slugs(page)) == 2
            and ls(page, "nexa:my:party:note:v1") == "내 파티 메모")
        c(page, "[data-wipe-all]")
        page.wait_for_timeout(100)
        page.keyboard.press("Escape")
        page.wait_for_timeout(100)
        rec("B5 Escape → 닫힘·유지", not v(page, "#wipe-confirm") and len(ls_slugs(page)) == 2)
        c(page, "[data-wipe-all]")
        page.wait_for_timeout(100)
        c(page, "[data-wipe-confirm]")
        page.wait_for_timeout(200)
        rec("B6 확인 → 즐겨찾기·최근 방문·파티 메모 삭제",
            ls(page, FAVS) is None and ls(page, "nexa:visited:v1") is None and ls(page, "nexa:my:party:note:v1") is None,
            f"favs={ls(page, FAVS)} visited={ls(page, 'nexa:visited:v1')} note={ls(page, 'nexa:my:party:note:v1')}")
        tdoc = json.loads(ls(page, "nexa:my:tasks:v1") or "{}")
        rec("B7 확인 → 숙제 체크·게임 선택 없음",
            tdoc.get("dailyDone") == {} and tdoc.get("weeklyDone") == {} and not tdoc.get("games"),
            json.dumps(tdoc, ensure_ascii=False)[:160])
        rec("B8 확인 후 화면 갱신(0 / 12)", t(page, "#fav-count").strip() == "0 / 12",
            t(page, "#fav-count"))
        kept_ok = all(ls(page, k) == v for k, v in [
            ("nexa:sp:roster:v1", my_storage["nexa:sp:roster:v1"]),
            ("nexa:sp:party:v1", my_storage["nexa:sp:party:v1"]),
            ("nexa:codes:used", my_storage["nexa:codes:used"]),
            ("nexa:cal:view:v1", my_storage["nexa:cal:view:v1"]),
            ("nexa:recent-search:v1", my_storage["nexa:recent-search:v1"]),
            ("gi_party", my_storage["gi_party"]),
            ("nexa:my:theme", my_storage["nexa:my:theme"]),
        ])
        rec("B9 남는 항목 보존(코드 기록·캘린더·보유 캐릭터·저장 파티·허브·검색·테마)", kept_ok)
        rec("B10 가로 넘침 없음(MY)", overflow(page) == 0, overflow(page))
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # ================================================================ C. 옛 즐겨찾기 복구
    ctx, page, errors = new_page(browser, viewport)
    try:
        # MY
        raw_old = favs_raw(["genshin", "lol"] + OLD)
        seed_and_goto(page, base_url, "/my/", {
            FAVS: raw_old,
            "nexa:visited:v1": json.dumps([{"slug": "legacy-game", "title": "옛 게임", "url": "/legacy/", "t": 1766100000000},
                                           {"slug": "genshin", "title": "원신", "url": "/genshin/", "t": 1766100000001}], ensure_ascii=False),
        })
        rec("C1 MY 즐겨찾기 개수에서 옛 slug 제외", t(page, "#fav-count").strip() == "2 / 12",
            t(page, "#fav-count"))
        grid = h(page, "#fav-grid")
        rec("C2 MY 카드에 옛 slug 미노출", "legacy-game" not in grid and "zenless-zone-zero" not in grid and "genshin" in grid)
        rec("C3 MY 최근 방문 개수 1", t(page, "#recent-count").strip() == "1",
            t(page, "#recent-count"))
        rec("C4 MY 즐겨찾기 원본 보존", ls(page, FAVS) == raw_old)

        # 피드 — 옛 slug만 남은 경우 미설정으로 복구
        seed_and_goto(page, base_url, "/feed/", {FAVS: favs_raw(OLD)})
        note = t(page, "#favs-note")
        cards = page.locator("#feed-groups article.fd").count()
        rec("C5 피드 옛 slug만 남으면 미설정(전체 일정)", "미설정" in note and "0개" not in note and cards > 0, note + f" / cards={cards}")
        rec("C6 피드 즐겨찾기 원본 보존", ls(page, FAVS) == favs_raw(OLD))
        # 피드 — 피드 미제공 유효 게임(gta-6)
        seed_and_goto(page, base_url, "/feed/", {FAVS: favs_raw(["gta-6"])})
        note = t(page, "#favs-note")
        rail = h(page, "#rail-fav")
        rec("C7 피드 유효 게임(gta-6) 관심 게임 1개", "관심 게임 1개" in note and "GTA 6" in rail, note)
        rec("C8 피드 가로 넘침 없음", overflow(page) == 0, overflow(page))

        # 캘린더 — 옛 slug만 남은 과거 선택
        seed_and_goto(page, base_url, "/calendar/", {CAL: json.dumps({"legacy-game": True})})
        cal_note = t(page, "#view-state-note") if page.locator("#view-state-note").count() else ""
        checked = page.locator("#game-checks input:checked").count()
        rec("C9 캘린더 옛 slug만 남은 과거 선택 → 미설정(7개·전체 안내)",
            "아직 설정하지 않아" in cal_note and checked == 7 and page.locator(".day-group").count() >= 1,
            cal_note + f" / checked={checked}")
        rec("C10 캘린더 과거 저장값 보존", ls(page, CAL) == json.dumps({"legacy-game": True}))
        rec("C11 캘린더 가로 넘침 없음", overflow(page) == 0, overflow(page))

        # 코드센터 — 즐겨찾기 칩·초기화 확인 문구
        seed_and_goto(page, base_url, "/codes/", {
            FAVS: favs_raw(["genshin"] + OLD),
            "nexa:codes:used": json.dumps({"genshin:GCODE1": True, "legacy-game:OLD1": True}),
            "nexa:codes:game": "legacy-game",
        })
        chips = h(page, "#chips-active")
        rec("C12 코드센터 즐겨찾기 칩 숫자 1", "★ 내 즐겨찾기 <small>1</small>" in chips, chips[:160])
        rec("C13 코드센터 옛 게임 필터 무시", "legacy-game" not in t(page, "#active-count"),
            t(page, "#active-count")[:120])
        c(page, "#reset-used-btn")
        page.wait_for_timeout(200)
        dlg = t(page, "#reset-dialog-desc") if v(page, "#reset-dialog") else ""
        rec("C14 코드센터 초기화 확인 문구(범위·옛 기록 비노출)",
            "전체 게임" in dlg and "만료된 코드의 과거 기록" in dlg and "이전 사용 기록 1건" in dlg
            and "legacy-game" not in dlg and "즐겨찾기·게임 필터·테마" in dlg, dlg)
        c(page, "#reset-cancel-btn")
        page.wait_for_timeout(100)
        rec("C15 코드센터 초기화 취소 시 기록 유지",
            page.locator("#reset-dialog").is_hidden() and ls(page, "nexa:codes:used") is not None)
        rec("C16 코드센터 가로 넘침 없음", overflow(page) == 0, overflow(page))
    finally:
        out["errors"].extend(errors)
        ctx.close()

    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None, help="이미 빌드된 사이트 주소(없으면 dist 를 로컬 서버로 엽니다)")
    ap.add_argument("--dist", default=None, help="로컬 서버로 열 dist 경로(기본 저장소/dist)")
    ap.add_argument("--json", default=None, help="결과 JSON 저장 경로")
    args = ap.parse_args()

    server = None
    base_url = args.url
    if not base_url:
        dist = Path(args.dist) if args.dist else DEFAULT_DIST
        if not (dist / "index.html").exists():
            print("dist 가 없습니다. 먼저 python3 scripts/build.py --clean 을 실행하세요.", file=sys.stderr)
            return 2
        server, base_url = start_server(dist, 0)

    results: list[dict] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for name, vp in VIEWPORTS:
                results.append(run_viewport(browser, base_url, name, vp))
            browser.close()
    finally:
        if server:
            server.shutdown()

    total = sum(len(r["checks"]) for r in results)
    failed = sum(len(r["problems"]) for r in results)
    errs = sum(len(r["errors"]) for r in results)
    if args.json:
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    if failed or errs:
        print(f"[036-E e2e] 실패 — 검사 {total}건 · 실패 {failed}건 · 오류 {errs}건")
        for r in results:
            for p in r["problems"]:
                print("  - " + p)
            for e in r["errors"]:
                print("  ! " + e)
        return 1
    print(f"[036-E e2e] 통과 — 2개 뷰포트(390×844 · 1280×800) · 검사 {total}건 · 실패 0 · 콘솔/페이지 오류 0")
    for r in results:
        print(f"  · {r['viewport']}: 검사 {len(r['checks'])}건 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
