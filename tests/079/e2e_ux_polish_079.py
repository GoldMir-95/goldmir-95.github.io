#!/usr/bin/env python3
"""079 UX 2차 개선 + 만료 제보·만료 확정 — Playwright E2E (로컬 dist, 1280×800 · 390×844).

    python3 tests/079/e2e_ux_polish_079.py [--dist dist] [--shots 폴더]

검증 항목
- /codes/ ?game=<id> 딥링크(원신·스타레일·명조·실버 팰리스) · 칩 전환 시 history.replaceState · 전체 선택 시 파라미터 제거
- 게임 칩 실시간 ‘미사용’ 뱃지(data-unused): 사용 완료 체크/토스트 사용 완료/되돌리기 때 즉시 감소·복귀
- 코드 복사 버튼·카드 본문 클릭: ‘✓ 복사됨’ + 1.5초 뒤 ‘복사’ 복귀 + 클립보드 일치
- ‘사용 완료’와 ‘만료됨’ 분리: 만료됨 클릭 → 로컬 nexa:codes:reportedExpired 저장 · 활성 목록/다음 미사용 바/미사용 수치 제외 ·
  토스트 되돌리기 + GitHub 이슈 제보 링크(제목·본문 코드명 자동) · 만료 탭 ‘만료됨 · 내가 제보’ 하단 정렬 + 되돌리기 · 새로고침 유지 · 복귀 배너 만료됨
- 원신 AZHGG7H2ZQZS · 2BJ64QRZ7RT8 만료 확정: 활성 목록·다음 미사용·원신 허브에서 제외, 만료 코드 탭에 존재
- /calendar/: 구글 캘린더 1클릭 추가 URL 형식(action=TEMPLATE&text&dates&details) · 시각 일정 ctz=Asia/Seoul · 종일/기간 처리 ·
  카드 ‘캘린더 추가 +’(남은 일정만) · 다음 일정 레일 ‘캘린더 +’ · 지난 일정 카드에는 없음
- PC 단축키: 홈(/ko/·/en/·/zh-hant/) ‘/’ 검색 포커스 · 검색 결과 Esc 닫기 · Esc 두 번째 검색어 지우기 ·
  도구(/codes/·/my/·/feed/·/genshin/) ‘/’ 검색 포커스 · /codes/ Esc로 검색어 지우고 목록 복귀 · 입력 중 ‘/’는 글자로 입력
- 390px: /en/ 카테고리 탭 가로 넘침 0 · /codes/·/calendar/·/my/ 터치 타깃 44px · 오버플로 0 · 깨진 이미지 0 · JS 오류 0
- 074-E 다크 홈 · 076 로고 · 077 ?code= · 078 #co-next/#co-return 보존
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = [("1280x800", {"width": 1280, "height": 800}), ("390x844", {"width": 390, "height": 844})]
ISSUE_PREFIX = "https://github.com/GoldMir-95/goldmir-95.github.io/issues/new?"

passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def make_route(base: str):
    def route_handler(route):
        url = route.request.url
        if url.startswith(base) or url.startswith("data:") or url.startswith("blob:"):
            route.continue_()
            return
        path = url.split("?", 1)[0].lower()
        if path.endswith(".js"):
            route.fulfill(status=200, content_type="application/javascript", body="")
        elif path.endswith(".css"):
            route.fulfill(status=200, content_type="text/css", body="")
        elif path.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico")):
            route.fulfill(status=200, content_type="image/gif", body=b"")
        else:
            route.fulfill(status=200, content_type="text/html",
                          body="<html><body>external-stub</body></html>")
    return route_handler


def page_health(page) -> dict:
    return page.evaluate("""() => ({
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length
    })""")


def parse_google_link(href: str) -> dict:
    u = urlparse(href)
    return {
        "host": u.netloc, "path": u.path, "q": parse_qs(u.query),
        "action": (parse_qs(u.query).get("action") or [""])[0],
        "text": (parse_qs(u.query).get("text") or [""])[0],
        "dates": (parse_qs(u.query).get("dates") or [""])[0],
        "details": (parse_qs(u.query).get("details") or [""])[0],
        "location": (parse_qs(u.query).get("location") or [""])[0],
        "ctz": (parse_qs(u.query).get("ctz") or [""])[0],
    }


def valid_google_link(g: dict) -> bool:
    if g["host"] != "calendar.google.com" or g["path"] != "/calendar/render":
        return False
    if g["action"] != "TEMPLATE" or not g["text"].startswith("[게임] ") or not g["location"]:
        return False
    if "TIERQ 게임 캘린더" not in g["details"]:
        return False
    if "T" in g["dates"]:
        return bool(re.match(r"^\d{8}T\d{6}/\d{8}T\d{6}$", g["dates"])) and g["ctz"] == "Asia/Seoul"
    return bool(re.match(r"^\d{8}/\d{8}$", g["dates"])) and g["ctz"] == ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    dist = Path(args.dist).resolve()
    shots = Path(args.shots).resolve() if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    server, base = start_server(dist)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            route_handler = make_route(base)

            # ================================================================
            # A. /codes/ ?game= 딥링크 · 주소 동기화
            # ================================================================
            print("\n=== A. /codes/ ?game= deep link ===")
            for g in ("genshin", "starrail", "wuwa", "silver"):
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(f"{base}/codes/?game={g}", wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                page.wait_for_timeout(300)
                st = page.evaluate("""() => ({
                  pressed: [...document.querySelectorAll('#chips-active [data-game]')].filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.game),
                  games: [...new Set([...document.querySelectorAll('#co-list li.co .gtag')].map(x => x.dataset.g))],
                  n: document.querySelectorAll('#co-list li.co').length,
                  search: location.search, saved: localStorage.getItem('nexa:codes:game'),
                  activeCount: (() => { const C = window.NEXA_CODES; return C.summarize({}, new Date(), '""" + g + """').active; })()
                })""")
                check(f"A {g}: ?game= opens that game tab", st["pressed"] == [g] and st["games"] == [g] and st["n"] > 0)
                check(f"A {g}: list count matches active count", st["n"] == st["activeCount"])
                check(f"A {g}: URL keeps ?game={g} and does not overwrite saved filter", st["search"] == f"?game={g}" and st["saved"] is None)
                check(f"A {g}: no JS errors", len(errs) == 0)
                ctx.close()

            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page.goto(f"{base}/codes/?game=genshin", wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(250)
            page.locator('#chips-active [data-game="starrail"]').click()
            page.wait_for_timeout(250)
            after_chip = page.evaluate("() => ({search: location.search, saved: localStorage.getItem('nexa:codes:game'), pressed: document.querySelector('#chips-active [data-game=starrail]').getAttribute('aria-pressed')})")
            check("A chip switch syncs ?game=starrail + saves", after_chip["search"] == "?game=starrail" and after_chip["saved"] == "starrail" and after_chip["pressed"] == "true")
            page.locator("#tab-expired").click()
            page.wait_for_timeout(200)
            check("A tab switch keeps ?game=starrail + adds #tab-expired",
                  page.evaluate("() => location.search + location.hash") == "?game=starrail#tab-expired")
            page.locator("#tab-active").click()
            page.wait_for_timeout(200)
            page.locator('#chips-active [data-game="all"]').click()
            page.wait_for_timeout(250)
            check("A all chip removes game param cleanly",
                  "game=" not in page.evaluate("() => location.search") and page.evaluate("() => localStorage.getItem('nexa:codes:game')") == "all")
            page.goto(f"{base}/codes/?game=silver-palace", wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(200)
            check("A alias ?game=silver-palace maps to silver",
                  page.evaluate("() => document.querySelector('#chips-active [data-game=silver]').getAttribute('aria-pressed')") == "true")
            page.goto(f"{base}/codes/?game=nope", wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(200)
            check("A invalid ?game= is ignored (falls back to all)",
                  page.evaluate("() => document.querySelector('#chips-active [data-game=all]').getAttribute('aria-pressed')") == "true")
            ctx.close()

            # ================================================================
            # B. 게임 칩 미사용 뱃지 실시간 반응 + 복사 피드백
            # ================================================================
            print("\n=== B. chip unused badge + copy feedback ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"{base}/codes/?game=genshin", wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(300)
            before = page.evaluate("""() => {
              const chip = document.querySelector('#chips-active [data-game=genshin]');
              const badge = chip.querySelector('.co-chip-unused');
              const cb = document.querySelector('#co-list li.co input[data-used]');
              return { unused: Number(badge.dataset.unused), hidden: badge.hidden, text: badge.textContent,
                       small: Number(chip.querySelector('small').textContent),
                       usedId: cb.getAttribute('data-used'), kpi: document.getElementById('kpi-unused').textContent,
                       next: (document.querySelector('#co-next .co-next-code') || {}).textContent };
            }""")
            check("B genshin chip data-unused equals active count (no used yet)", before["unused"] == before["small"] and before["hidden"] is True)
            page.locator(f'#co-list li.co input[data-used="{before["usedId"]}"]').check()
            page.wait_for_timeout(250)
            after_check = page.evaluate("""() => {
              const chip = document.querySelector('#chips-active [data-game=genshin]');
              const badge = chip.querySelector('.co-chip-unused');
              return { unused: Number(badge.dataset.unused), hidden: badge.hidden, text: badge.textContent,
                       kpi: document.getElementById('kpi-unused').textContent };
            }""")
            check("B checking 사용 완료 decrements chip 미사용 badge live",
                  after_check["unused"] == before["unused"] - 1 and after_check["hidden"] is False
                  and after_check["text"] == f"미사용 {before['unused'] - 1}")
            check("B KPI 공식 확인 미사용 also updates", after_check["kpi"] != before["kpi"])
            page.locator(f'#co-list li.co input[data-used="{before["usedId"]}"]').uncheck()
            page.wait_for_timeout(250)
            reverted = page.evaluate("""() => {
              const badge = document.querySelector('#chips-active [data-game=genshin] .co-chip-unused');
              return { unused: Number(badge.dataset.unused), hidden: badge.hidden };
            }""")
            check("B unchecking restores badge", reverted["unused"] == before["unused"] and reverted["hidden"] is True)

            # 토스트 사용 완료 / 되돌리기 → 뱃지 즉시 반응
            bar = page.evaluate("""() => { const a = document.querySelector('#co-next .co-next-go');
              return { game: a.dataset.redeemGame, code: a.dataset.redeemCode, id: a.dataset.redeemId }; }""")
            with ctx.expect_page(timeout=8000) as pinfo:
                page.locator("#co-next .co-next-go").click()
            popup = pinfo.value
            popup.wait_for_load_state("domcontentloaded")
            popup.close()
            page.wait_for_timeout(200)
            page.locator("#toast [data-toast-used]").click()
            page.wait_for_timeout(250)
            toast_used = page.evaluate("""(id) => {
              const badge = document.querySelector('#chips-active [data-game=genshin] .co-chip-unused');
              const raw = localStorage.getItem('nexa:codes:used') || '{}';
              let used = {}; try { used = JSON.parse(raw); } catch (e) {}
              return { unused: Number(badge.dataset.unused), hidden: badge.hidden, stored: used[id] === true };
            }""", bar["id"])
            check("B toast 사용 완료 marks used + decrements chip badge live",
                  toast_used["stored"] and toast_used["hidden"] is False and toast_used["unused"] == before["unused"] - 1)
            page.locator("#toast [data-toast-undo]").click()
            page.wait_for_timeout(250)
            toast_undo = page.evaluate("""() => {
              const badge = document.querySelector('#chips-active [data-game=genshin] .co-chip-unused');
              const raw = localStorage.getItem('nexa:codes:used') || '{}';
              let used = {}; try { used = JSON.parse(raw); } catch (e) {}
              return { unused: Number(badge.dataset.unused), hidden: badge.hidden, stored: !!used[document.querySelector('#co-next .co-next-code').dataset.nextCode] };
            }""")
            check("B toast 되돌리기 restores chip badge live", toast_undo["unused"] == before["unused"] and toast_undo["hidden"] is True)

            # 복사 피드백
            btn = page.locator("#co-list li.co .code-btn").first
            code0 = btn.get_attribute("data-copy")
            btn.click()
            page.wait_for_timeout(120)
            cp1 = page.evaluate("""() => { const b = document.querySelector('#co-list li.co .code-btn');
              return { cp: b.querySelector('.cp').textContent, cls: b.className }; }""")
            clip = page.evaluate("() => navigator.clipboard.readText()")
            check("B copy button shows ✓ 복사됨 + is-copied + clipboard", cp1["cp"] == "✓ 복사됨" and "is-copied" in cp1["cls"] and clip == code0)
            page.wait_for_timeout(1600)
            cp2 = page.evaluate("""() => { const b = document.querySelector('#co-list li.co .code-btn');
              return { cp: b.querySelector('.cp').textContent, cls: b.className }; }""")
            check("B copy feedback resets after 1.5s", cp2["cp"] == "복사" and "is-copied" not in cp2["cls"])
            # 카드 본문 클릭 복사
            card = page.locator("#co-list li.co").nth(1)
            code1 = card.locator(".code-btn").get_attribute("data-copy")
            card.locator(".co-data").click()
            page.wait_for_timeout(150)
            cp_card = page.evaluate("() => document.querySelectorAll('#co-list li.co .code-btn')[1].querySelector('.cp').textContent")
            clip_card = page.evaluate("() => navigator.clipboard.readText()")
            check("B card body click copies code + feedback", cp_card == "✓ 복사됨" and clip_card == code1)
            check("B no JS errors in codes flows", len(errs) == 0)
            if errs:
                print("errors:", errs[:3])
            ctx.close()

            # ================================================================
            # C. ‘만료됨’ 제보 (사용 완료와 분리) + 두 코드 만료 확정
            # ================================================================
            print("\n=== C. reported expired vs used ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"{base}/codes/", wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(350)
            initial = page.evaluate("""() => ({
              activeN: document.querySelectorAll('#co-list li.co').length,
              activeIds: [...document.querySelectorAll('#co-list li.co')].map(li => li.dataset.id),
              genshinChip: document.querySelector('#chips-active [data-game=genshin] small').textContent,
              genshinUnused: document.querySelector('#chips-active [data-game=genshin] .co-chip-unused').dataset.unused,
              kpiActive: document.getElementById('kpi-active').textContent,
              nextCode: document.querySelector('#co-next .co-next-code').textContent.trim(),
              nextId: document.querySelector('#co-next .co-next-go').dataset.redeemId
            })""")
            check("C two user-confirmed expired codes are not active",
                  "genshin:AZHGG7H2ZQZS" not in initial["activeIds"] and "genshin:2BJ64QRZ7RT8" not in initial["activeIds"])
            check("C expired tab lists both codes", page.evaluate("""() => !!document.querySelector('#co-dead-list [data-id="genshin:AZHGG7H2ZQZS"]') && !!document.querySelector('#co-dead-list [data-id="genshin:2BJ64QRZ7RT8"]')"""))
            check("C active list count = 40 (42 - 2 expired)",
                  initial["activeN"] == 40 and initial["kpiActive"] == "40" and initial["genshinChip"] == "21")

            # 다음 미사용 바의 코드를 ‘만료됨’으로 제보
            target_id = initial["nextId"]
            target_code = initial["nextCode"]
            page.locator(f'#co-list li.co[data-id="{target_id}"] [data-mark-expired]').click()
            page.wait_for_timeout(400)
            after = page.evaluate("""(id) => {
              const t = document.getElementById('toast');
              const issue = t.querySelector('[data-toast-issue]');
              const dead = [...document.querySelectorAll('#co-dead-list li.co')].find(li => li.dataset.id === id);
              const raw = localStorage.getItem('nexa:codes:reportedExpired') || '{}';
              let rep = {}; try { rep = JSON.parse(raw); } catch (e) {}
              const group = dead ? dead.closest('details.dead-group') : null;
              return {
                activeHas: !!document.querySelector('#co-list li.co[data-id="' + id + '"]'),
                activeN: document.querySelectorAll('#co-list li.co').length,
                genshinChip: document.querySelector('#chips-active [data-game=genshin] small').textContent,
                genshinUnused: document.querySelector('#chips-active [data-game=genshin] .co-chip-unused').dataset.unused,
                kpiActive: document.getElementById('kpi-active').textContent,
                nextCode: (() => { const el = document.querySelector('#co-next .co-next-code'); return el ? el.textContent.trim() : ''; })(),
                rep: rep, usedRaw: localStorage.getItem('nexa:codes:used'),
                toastText: t.textContent, undoBtn: !!t.querySelector('[data-toast-undo-expired]'),
                issueHref: issue ? issue.getAttribute('href') : null,
                deadFound: !!dead, deadReported: dead ? dead.classList.contains('is-reported-expired') : false,
                deadText: dead ? dead.innerText.replace(/\\s+/g, ' ') : '',
                deadRestore: dead ? !!dead.querySelector('[data-restore-expired]') : false,
                groupOpen: group ? group.open === true : false,
                groupIds: dead ? [...dead.closest('details').querySelectorAll('li.co')].map(li => li.dataset.id) : []
              };
            }""", target_id)
            check("C marking 만료됨 removes card from active list + counts",
                  after["activeHas"] is False and after["activeN"] == 39 and after["kpiActive"] == "39"
                  and after["genshinChip"] == "20" and after["genshinUnused"] == "20")
            check("C 다음 미사용 bar advances past expired code", after["nextCode"] != target_code)
            check("C localStorage nexa:codes:reportedExpired saved (not used key)",
                  after["rep"].get(target_id) is True and (after["usedRaw"] in (None, "{}")))
            check("C toast shows 되돌리기 + GitHub issue link",
                  after["undoBtn"] and after["issueHref"] is not None and after["issueHref"].startswith(ISSUE_PREFIX))
            if after["issueHref"]:
                q = parse_qs(urlparse(after["issueHref"]).query)
                title = (q.get("title") or [""])[0]
                body = (q.get("body") or [""])[0]
                check("C GitHub issue title/body prefilled with code name",
                      target_code in title and "만료 제보" in title and target_code in body and "게임:" in body and "2026-12-22" in body)
            check("C expired tab has 만료됨 · 내가 제보 + 되돌리기, group auto-open, sorted bottom in its game group",
                  after["deadFound"] and after["deadReported"] and "만료됨 · 내가 제보" in after["deadText"]
                  and after["deadRestore"] and after["groupOpen"] is True
                  and after["groupIds"] and after["groupIds"][-1] == target_id)

            # 새로고침 유지
            page.reload(wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(300)
            persisted = page.evaluate("""(id) => ({
              activeHas: !!document.querySelector('#co-list li.co[data-id="' + id + '"]'),
              activeN: document.querySelectorAll('#co-list li.co').length,
              ls: localStorage.getItem('nexa:codes:reportedExpired')
            })""", target_id)
            check("C reported expired persists after reload", persisted["activeHas"] is False and persisted["activeN"] == 39 and target_id.split(":")[1] in persisted["ls"])

            # 만료 탭에서 되돌리기
            page.locator("#tab-expired").click()
            page.wait_for_timeout(250)
            page.locator(f'#co-dead-list li.co[data-id="{target_id}"] [data-restore-expired]').click()
            page.wait_for_timeout(300)
            restored = page.evaluate("""(id) => ({
              activeHas: !!document.querySelector('#co-list li.co[data-id="' + id + '"]'),
              deadHas: !!document.querySelector('#co-dead-list li.co[data-id="' + id + '"]'),
              ls: localStorage.getItem('nexa:codes:reportedExpired')
            })""", target_id)
            check("C 되돌리기 restores code to active list + clears local report",
                  restored["activeHas"] and not restored["deadHas"] and restored["ls"].strip() in ("{}", ""))

            # 토스트 되돌리기 경로
            page.locator("#tab-active").click()
            page.wait_for_timeout(200)
            page.locator(f'#co-list li.co[data-id="{target_id}"] [data-mark-expired]').click()
            page.wait_for_timeout(300)
            page.locator("#toast [data-toast-undo-expired]").click()
            page.wait_for_timeout(300)
            check("C toast 되돌리기 restores active list",
                  page.evaluate("""(id) => !!document.querySelector('#co-list li.co[data-id="' + id + '"]')""", target_id) is True)

            # 복귀 배너 만료됨 버튼
            bar = page.evaluate("""() => { const a = document.querySelector('#co-next .co-next-go');
              return { id: a.dataset.redeemId, code: a.dataset.redeemCode }; }""")
            with ctx.expect_page(timeout=8000) as pinfo:
                page.locator("#co-next .co-next-go").click()
            popup = pinfo.value
            popup.wait_for_load_state("domcontentloaded")
            popup.close()
            page.wait_for_timeout(200)
            page.evaluate("() => window.dispatchEvent(new Event('focus'))")
            page.wait_for_timeout(250)
            banner = page.evaluate("""() => ({ on: document.getElementById('co-return').classList.contains('is-on'),
              hasExpired: !!document.getElementById('co-return-expired'),
              usedLabel: document.getElementById('co-return-used').textContent.trim(),
              expiredLabel: document.getElementById('co-return-expired').textContent.trim() })""")
            check("C return banner offers distinct 사용 완료 / 만료됨",
                  banner["on"] and banner["hasExpired"] and banner["usedLabel"] == "사용 완료" and banner["expiredLabel"] == "만료됨")
            page.locator("#co-return-expired").click()
            page.wait_for_timeout(350)
            banner_after = page.evaluate("""(id) => ({
              bannerOn: document.getElementById('co-return').classList.contains('is-on'),
              activeHas: !!document.querySelector('#co-list li.co[data-id="' + id + '"]'),
              ls: localStorage.getItem('nexa:codes:reportedExpired') || '',
              undo: !!document.querySelector('#toast [data-toast-undo-expired]'),
              issue: !!document.querySelector('#toast [data-toast-issue]')
            })""", bar["id"])
            check("C return banner 만료됨 hides code + saves + toast undo/issue",
                  (not banner_after["bannerOn"]) and (not banner_after["activeHas"])
                  and bar["code"] in banner_after["ls"] and banner_after["undo"] and banner_after["issue"])

            # 사용 완료와 만료됨은 저장 키가 분리됨
            used_ls = page.evaluate("() => localStorage.getItem('nexa:codes:used') || '{}'")
            check("C reported expired never touches nexa:codes:used", bar["code"] not in used_ls)
            check("C no JS errors in reported-expired flow", len(errs) == 0)
            if errs:
                print("errors:", errs[:3])
            ctx.close()

            # ================================================================
            # D. /calendar/ 구글 캘린더 1클릭 추가
            # ================================================================
            print("\n=== D. /calendar/ google calendar links ===")
            for vname, vp in VIEWPORTS:
                ctx = browser.new_context(viewport=vp)
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(f"{base}/calendar/", wait_until="domcontentloaded")
                page.wait_for_selector("#upcoming .day-group", timeout=10000)
                page.wait_for_timeout(350)
                cal_state = page.evaluate("""() => ({
                  up: [...document.querySelectorAll('#upcoming .ev-gcal')].map(a => ({href: a.href, text: a.textContent.trim(), aria: a.getAttribute('aria-label') || ''})),
                  next: [...document.querySelectorAll('#next-list .next-gcal')].map(a => ({href: a.href, text: a.textContent.trim()})),
                  past: document.querySelectorAll('#past-list .ev-gcal, #past-list .next-gcal').length,
                  nextN: document.querySelectorAll('#next-list li').length
                })""")
                check(f"[{vname}] calendar upcoming cards have 캘린더 추가 + links", len(cal_state["up"]) > 0 and all(x["text"] == "캘린더 추가 +" and x["aria"].startswith("구글 캘린더에 추가 +") for x in cal_state["up"]))
                parsed = [parse_google_link(x["href"]) for x in cal_state["up"]]
                check(f"[{vname}] every upcoming link is valid TEMPLATE URL format", all(valid_google_link(g) for g in parsed))
                check(f"[{vname}] has both timed (ctz=Asia/Seoul) and all-day links",
                      any("T" in g["dates"] and g["ctz"] == "Asia/Seoul" for g in parsed) and any("T" not in g["dates"] for g in parsed))
                check(f"[{vname}] next-list rail has 캘린더 + links with valid URL",
                      len(cal_state["next"]) == cal_state["nextN"] and len(cal_state["next"]) > 0
                      and all(x["text"] == "캘린더 +" and valid_google_link(parse_google_link(x["href"])) for x in cal_state["next"]))
                check(f"[{vname}] past events have no calendar-add link", cal_state["past"] == 0)
                health = page_health(page)
                check(f"[{vname}] calendar overflow 0 / broken 0 / errors 0",
                      health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                if vp["width"] <= 480:
                    tg = page.evaluate("""() => {
                      function minH(sel) { const els = [...document.querySelectorAll(sel)].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
                        return els.length ? Math.min(...els.map(e => Math.round(e.getBoundingClientRect().height * 10) / 10)) : null; }
                      return { gcal: minH('a.ev-gcal'), alarm: minH('.cal-export-alarm'), expBtn: minH('.cal-export button'), tab: minH('.nx-tab'), brand: minH('.nx-brand') };
                    }""")
                    check(f"[{vname}] calendar touch targets >= 44px", all(v is not None and v >= 44 for v in tg.values()))
                if shots and vname == "1280x800":
                    page.screenshot(path=str(shots / f"local-calendar-{vname}.jpg"), type="jpeg", quality=90)
                ctx.close()

            # ================================================================
            # E. PC 키보드 단축키
            # ================================================================
            print("\n=== E. keyboard shortcuts ===")
            for path in ("/ko/", "/en/", "/zh-hant/"):
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(base + path, wait_until="domcontentloaded")
                page.wait_for_timeout(600)
                page.keyboard.press("/")
                page.wait_for_timeout(150)
                active = page.evaluate("() => document.activeElement && document.activeElement.getAttribute('data-search-input') !== null ? document.activeElement.id : ''")
                check(f"E {path}: '/' focuses header search input", active == "q-inline")
                page.keyboard.type("genshin")
                page.wait_for_timeout(550)
                open1 = page.evaluate("() => { const p = document.querySelector('.quick-search--inline [data-search-panel]'); return p ? !p.hidden : null; }")
                check(f"E {path}: typing opens results panel", open1 is True)
                page.keyboard.press("Escape")
                page.wait_for_timeout(200)
                after1 = page.evaluate("() => { const p = document.querySelector('.quick-search--inline [data-search-panel]'); const i = document.getElementById('q-inline'); return { hidden: p.hidden, val: i.value }; }")
                check(f"E {path}: Esc closes results panel (keeps query)", after1["hidden"] is True and after1["val"] == "genshin")
                page.keyboard.press("Escape")
                page.wait_for_timeout(200)
                after2 = page.evaluate("() => { const p = document.querySelector('.quick-search--inline [data-search-panel]'); const i = document.getElementById('q-inline'); return { hidden: p.hidden, val: i.value }; }")
                check(f"E {path}: second Esc clears query", after2["hidden"] is True and after2["val"] == "")
                check(f"E {path}: no JS errors", len(errs) == 0)
                ctx.close()

            # 도구 페이지 '/' + Esc, 입력 중 '/'는 글자로 입력
            for path, expected in (("/codes/", "co-q"), ("/my/", "my-launch-q"), ("/feed/", "feed-q"), ("/genshin/", "roster-q")):
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(base + path, wait_until="domcontentloaded")
                page.wait_for_timeout(750)
                page.keyboard.press("/")
                page.wait_for_timeout(180)
                active = page.evaluate("() => document.activeElement ? document.activeElement.id : ''")
                check(f"E {path}: '/' focuses #{expected}", active == expected)
                page.keyboard.press("/")
                page.wait_for_timeout(100)
                typed = page.evaluate("() => document.activeElement ? document.activeElement.value : ''")
                check(f"E {path}: '/' typed inside input is not hijacked", typed == "/")
                if path == "/codes/":
                    page.keyboard.press("Backspace")
                    page.keyboard.type("GEN")
                    page.wait_for_timeout(300)
                    filtered = page.evaluate("() => document.querySelectorAll('#co-list li.co').length")
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(300)
                    cleared = page.evaluate("() => ({ val: document.getElementById('co-q').value, n: document.querySelectorAll('#co-list li.co').length })")
                    check("E /codes/: Esc clears search and restores full list", cleared["val"] == "" and cleared["n"] > filtered and cleared["n"] == 40)
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(150)
                    check("E /codes/: Esc on empty search blurs input", page.evaluate("() => document.activeElement.id") != "co-q")
                check(f"E {path}: no JS errors", len(errs) == 0)
                ctx.close()

            # ================================================================
            # F. 모바일 390px 마감 + 회귀 (074-E / 076 / 077 / 078)
            # ================================================================
            print("\n=== F. 390px polish + regressions ===")
            for lang in ("en", "ko", "zh-hant"):
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(f"{base}/{lang}/", wait_until="domcontentloaded")
                page.wait_for_timeout(600)
                tabs = page.evaluate("""() => {
                  const t = document.querySelector('.nh-tabs');
                  const tr = t.getBoundingClientRect();
                  const kids = [...t.children].filter(b => b.getBoundingClientRect().width > 1);
                  return { diff: t.scrollWidth - t.clientWidth, count: kids.length,
                           lastRight: Math.round(kids[kids.length - 1].getBoundingClientRect().right),
                           boxRight: Math.round(tr.right),
                           texts: kids.map(b => b.textContent.replace(/\\d+$/, '').trim()) };
                }""")
                check(f"F /{lang}/ 390px category tabs fit one line (overflow 0)", tabs["diff"] == 0 and tabs["count"] == 5 and tabs["lastRight"] <= tabs["boxRight"] + 1)
                if lang == "en":
                    check("F /en/ tabs keep English labels", all(x in tabs["texts"] for x in ("All", "Open-world RPG", "Strategy · Battle", "Shooter", "Upcoming")))
                health = page_health(page)
                theme = page.evaluate("""() => ({ fixed: document.documentElement.getAttribute('data-theme-fixed'),
                  page: document.body.getAttribute('data-page'), logo: !!document.querySelector('.nx-brand-logo'),
                  bg: getComputedStyle(document.body).backgroundColor })""")
                check(f"F /{lang}/ home keeps 074-E dark fixed (#0B0D12) + 076 logo",
                      theme["fixed"] == "dark" and theme["page"] == "hub" and theme["logo"] and theme["bg"] == "rgb(11, 13, 18)")
                check(f"F /{lang}/ 390px overflow 0 / broken 0 / errors 0", health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                if shots and lang == "en":
                    page.screenshot(path=str(shots / f"local-en-390x844.jpg"), type="jpeg", quality=90)
                ctx.close()

            # /codes/ 390
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"{base}/codes/", wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(350)
            codes_m = page.evaluate("""() => {
              function minH(sel) { const els = [...document.querySelectorAll(sel)].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
                return els.length ? Math.min(...els.map(e => Math.round(e.getBoundingClientRect().height * 10) / 10)) : null; }
              const chips = document.getElementById('chips-active');
              return {
                chip: minH('#chips-active .co-chip'), toggle: minH('#co-unused-toggle'), used: minH('.used-toggle'),
                expiredBtn: minH('.co-expired-btn'), redeem: minH('#co-list .redeem-link'), codeBtn: minH('#co-list .code-btn'),
                nextGo: minH('.co-next-go'), brand: minH('.nx-brand'), q: minH('#co-q'),
                chipsScroll: chips.scrollWidth > chips.clientWidth,
                hasNext: !!document.getElementById('co-next'), hasReturn: !!document.getElementById('co-return'),
                redeemLinkTemplate: (document.querySelector('#co-list .redeem-link') || {}).href || ''
              };
            }""")
            check("F /codes/ 390px touch targets >= 44px", all(codes_m[k] is not None and codes_m[k] >= 44 for k in ("chip", "toggle", "used", "expiredBtn", "redeem", "codeBtn", "nextGo", "brand")))
            check("F /codes/ 390px chips scroll horizontally + 078/077 intact", codes_m["chipsScroll"] and codes_m["hasNext"] and codes_m["hasReturn"] and "?code=" in codes_m["redeemLinkTemplate"])
            health = page_health(page)
            check("F /codes/ 390px overflow 0 / broken 0 / errors 0", health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
            if shots:
                page.screenshot(path=str(shots / "local-codes-390x844.jpg"), type="jpeg", quality=90)
            ctx.close()

            # /my/ 390
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"{base}/my/", wait_until="domcontentloaded")
            page.wait_for_timeout(700)
            my_m = page.evaluate("""() => {
              function minH(sel) { const els = [...document.querySelectorAll(sel)].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
                return els.length ? Math.min(...els.map(e => Math.round(e.getBoundingClientRect().height * 10) / 10)) : null; }
              return { launch: minH('.my-launch-list a'), resetLink: minH('a.nx-reset'), resetBtn: minH('button.nx-reset'), brand: minH('.nx-brand'), q: minH('#my-launch-q') };
            }""")
            check("F /my/ 390px touch targets >= 44px", all(v is not None and v >= 44 for v in my_m.values()))
            health = page_health(page)
            check("F /my/ 390px overflow 0 / broken 0 / errors 0", health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
            ctx.close()

            # 원신 허브: 두 만료 코드가 활성 교환 링크로 노출되지 않음
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"{base}/genshin/", wait_until="domcontentloaded")
            page.wait_for_timeout(750)
            hub = page.evaluate("""() => ({
              active: [...document.querySelectorAll('.gi-redeem')].map(a => a.dataset.redeemCode),
              azh: !!document.querySelector('[data-redeem-code="AZHGG7H2ZQZS"]'),
              twob: !!document.querySelector('[data-redeem-code="2BJ64QRZ7RT8"]')
            })""")
            check("F genshin hub: two expired codes are not active redeem links", (not hub["azh"]) and (not hub["twob"]) and "AZHGG7H2ZQZS" not in hub["active"] and "2BJ64QRZ7RT8" not in hub["active"])
            health = page_health(page)
            check("F genshin hub: overflow 0 / broken 0 / errors 0", health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
            ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
