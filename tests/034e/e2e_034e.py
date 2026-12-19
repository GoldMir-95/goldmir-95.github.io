#!/usr/bin/env python3
"""업무 034-E Playwright 실측 — 캘린더·피드·MY 3대 과제(다일 일정 · 저장 보호 · 다중 탭 병합).

    python3 tests/034e/e2e_034e.py [dist 경로] [--shots 출력폴더]

선행: python3 scripts/build.py --clean (로컬 dist 빌드; 커밋 전 git restore dist/)
Playwright Chromium 필요(로컬 검증용 — CI의 Build and test에는 포함되지 않음).
수정 전/후 비교: NEXA_ROOT 대신 dist 경로 인자로 수정 전 base dist 를 넘깁니다.

뷰포트 390×844 · 1280×800 각각, 브라우저 시계는 고정 시각(KST)으로 주입:
  A. 캘린더(2026-12-19 20:47) — k-mc·g-quest 가 오늘/중간일/종료일 그룹·월간 달력 칸·선택일 목록에 표시,
     "종료 D-2"·"~12월 21일 10:59" 표기.
  B. 피드(2026-12-24 12:00) — g-quest 카드가 "진행 중 · 종료 D-7"·"~12-31 00:59", 이번 주 탭에도 표시.
  C. MY(2026-12-19 20:47) — 일정 목록·게임 비서에 날짜 범위와 "종료 D-2" 표시.
  D. 저장 보호 — 손상 숙제 값 방문 시 원본 보존 + backup 키 보관; 쓰기 실패 시 성공 안내 없이 실패 안내.
  E. 다중 탭 병합 — 다른 탭이 localStorage 에 체크를 저장한 뒤 현재 탭이 다른 항목을 체크해도 둘 다 남음.
  F. 피드 필터 저장 실패 안내(#feed-save-note).
  G. 다중 탭 저장 직전 읽기 실패 — 최초 getItem만 예외 시 쓰기 중단·A 체크 보존·재시도 안내,
     읽기 복구 후 재시도하면 두 체크 모두 유지.
  + 모든 화면 가로 넘침 0px, 페이지/콘솔 오류 0.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(pathlib.Path(__file__).resolve().parents[2])
DIST = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ROOT / "dist"
SHOTS = None
if "--shots" in sys.argv:
    SHOTS = pathlib.Path(sys.argv[sys.argv.index("--shots") + 1])
    SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 8798
BASE = f"http://127.0.0.1:{PORT}"
VIEWPORTS = [(390, 844), (1280, 800)]
KST = timezone(timedelta(hours=9))

problems: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if not cond:
        line = name + ((": " + str(detail)) if detail else "")
        problems.append(line)
        print("FAIL " + line)


def kst_ms(y: int, mo: int, d: int, h: int, mi: int) -> int:
    return int(datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def wait_server() -> None:
    for _ in range(120):
        try:
            urllib.request.urlopen(f"{BASE}/ko/")
            return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("server not ready")


FAKE_DATE_JS = """
(function () {
  var FIXED = __FIXED__;
  var RealDate = Date;
  function FakeDate(a, b, c, d, e, f, g) {
    if (!(this instanceof FakeDate)) return new RealDate(FIXED).toString();
    if (arguments.length === 0) return new RealDate(FIXED);
    if (arguments.length === 1) return new RealDate(a);
    var args = [a, b];
    for (var i = 2; i < arguments.length; i++) args.push(arguments[i]);
    return new (Function.prototype.bind.apply(RealDate, [null].concat(args)))();
  }
  FakeDate.prototype = RealDate.prototype;
  FakeDate.now = function () { return FIXED; };
  FakeDate.UTC = RealDate.UTC;
  FakeDate.parse = RealDate.parse;
  window.Date = FakeDate;
})();
"""


def attach_errors(pg, bucket: list) -> None:
    def on_console(m):
        if m.type == "error":
            txt = m.text
            loc = (m.location or {}).get("url", "") if isinstance(m.location, dict) else ""
            blob = txt + " " + loc
            if any(x in blob for x in ["giscus", "googlesyndication", "adsbygoogle", "doubleclick", "google-analytics"]):
                return
            bucket.append("console: " + txt + " @ " + loc)
    pg.on("console", on_console)
    pg.on("pageerror", lambda e: bucket.append("pageerror: " + str(e)))


def overflow(pg) -> int:
    return int(pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth"))


def new_ctx(browser, vw, vh, fixed_ms=None, init_script=None):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, locale="ko-KR", timezone_id="Asia/Seoul")
    if fixed_ms is not None:
        ctx.add_init_script(FAKE_DATE_JS.replace("__FIXED__", str(fixed_ms)))
    if init_script:
        ctx.add_init_script(init_script)
    return ctx


def shot(pg, tag: str) -> None:
    if SHOTS:
        pg.screenshot(path=str(SHOTS / f"{tag}.jpg"), type="jpeg", quality=70)


def seeded_tasks_js(games):
    doc = {
        "v": 2, "games": {g: True for g in games}, "region": "asia", "userConfigured": True,
        "dayKeys": {}, "weekKeys": {}, "dailyDone": {}, "weeklyDone": {}
    }
    return "try { if (!localStorage.getItem('nexa:my:tasks:v1')) localStorage.setItem('nexa:my:tasks:v1', %s); } catch (e) {}" % json.dumps(json.dumps(doc))


def run_viewport(browser, vw, vh) -> None:
    tag = f"{vw}x{vh}"
    print(f"\n=== viewport {tag} ===")

    # ---------------- A. 캘린더
    errors: list = []
    ctx = new_ctx(browser, vw, vh, kst_ms(2026, 12, 19, 20, 47))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/calendar/", wait_until="domcontentloaded")
    pg.wait_for_selector("#upcoming .day-group", timeout=15000)
    cal = pg.evaluate("""() => {
      const groups = Array.from(document.querySelectorAll('#upcoming .day-group')).map(g => ({
        head: (g.querySelector('.day-head h3') || {}).textContent || '',
        text: (g.innerText || '').replace(/\\s+/g, ' ')
      }));
      const upcoming = (document.getElementById('upcoming').innerText || '');
      const next = (document.getElementById('next-list').innerText || '');
      return { groups, upcoming, next, overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
    }""")
    g19 = next((g for g in cal["groups"] if g["head"] == "12월 19일"), None)
    g20 = next((g for g in cal["groups"] if g["head"] == "12월 20일"), None)
    g21 = next((g for g in cal["groups"] if g["head"] == "12월 21일"), None)
    g25 = next((g for g in cal["groups"] if g["head"] == "12월 25일"), None)
    g28 = next((g for g in cal["groups"] if g["head"] == "12월 28일"), None)
    check(f"[{tag}] 캘린더 12-19 그룹에 k-mc·g-quest", bool(g19) and "Monthly Challenge" in g19["text"] and "Discord Quest" in g19["text"], g19 and g19["text"][:80])
    check(f"[{tag}] 캘린더 12-20(중간일)에 k-mc", bool(g20) and "Monthly Challenge" in g20["text"])
    check(f"[{tag}] 캘린더 12-21(종료일)에 k-mc", bool(g21) and "Monthly Challenge" in g21["text"])
    check(f"[{tag}] 캘린더 12-25/12-28에 k-gc", bool(g25) and "Global Challenge" in g25["text"] and bool(g28) and "Global Challenge" in g28["text"])
    check(f"[{tag}] 캘린더 종료 D-2 표기", "종료 D-2" in cal["upcoming"], cal["upcoming"][:120])
    check(f"[{tag}] 캘린더 종료 날짜 표기", "~12월 21일 10:59" in cal["upcoming"] and "~12월 31일 00:59" in cal["upcoming"])
    check(f"[{tag}] 캘린더 다음 일정에 종료 D-2·기간", "종료 D-2" in cal["next"] and "12월 21일 10:59" in cal["next"], cal["next"][:160])
    check(f"[{tag}] 캘린더 가로 넘침 0px", cal["overflow"] == 0, cal["overflow"])
    shot(pg, f"cal_list_{tag}")

    pg.click("#tab-month")
    pg.wait_for_selector("#cal-grid .cal-cell", timeout=10000)
    month = pg.evaluate("""() => {
      const cell = (k) => { const e = document.querySelector('#cal-grid .cal-cell[data-key="' + k + '"]'); return e ? e.innerText.replace(/\\s+/g, ' ') : null; };
      return { d19: cell('2026-12-19'), d21: cell('2026-12-21'), d25: cell('2026-12-25'), d28: cell('2026-12-28'), d31: cell('2026-12-31'),
               overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
    }""")
    check(f"[{tag}] 달력 12-19 칸에 k-mc·g-quest 칩", "월간 챌린지 개최" in (month["d19"] or "") and "7.3 Discord Quest" in (month["d19"] or ""), month["d19"])
    check(f"[{tag}] 달력 12-21·12-25·12-28·12-31 칸 칩", "월간 챌린지 개최" in (month["d21"] or "") and "글로벌 챌린지 개최" in (month["d25"] or "") and "글로벌 챌린지 개최" in (month["d28"] or "") and "7.3 Discord Quest" in (month["d31"] or ""))
    check(f"[{tag}] 달력 탭 가로 넘침 0px", month["overflow"] == 0, month["overflow"])
    pg.click('#cal-grid .cal-cell[data-key="2026-12-19"]')
    pg.wait_for_timeout(150)
    picked = pg.evaluate("() => document.getElementById('picked-list').innerText.replace(/\\s+/g, ' ')")
    check(f"[{tag}] 선택일 12-19 목록에 두 일정·종료 날짜", "Monthly Challenge" in picked and "Discord Quest" in picked and "~12월 21일 10:59" in picked, picked[:160])
    shot(pg, f"cal_month_{tag}")
    check(f"[{tag}] 캘린더 콘솔/페이지 오류 0", not errors, "; ".join(errors[:3]))
    ctx.close()

    # ---------------- B. 피드
    errors = []
    ctx = new_ctx(browser, vw, vh, kst_ms(2026, 12, 24, 12, 0))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/feed/", wait_until="domcontentloaded")
    try:
        pg.wait_for_selector('article.fd[data-id="g-quest"]', timeout=6000)
    except Exception:
        pass
    card = pg.evaluate("() => { const e = document.querySelector('article.fd[data-id=\"g-quest\"]'); return e ? e.innerText.replace(/\\s+/g, ' ') : ''; }")
    check(f"[{tag}] 피드 g-quest 진행 중·종료 D-7", "진행 중" in card and "종료 D-7" in card, card[:160])
    check(f"[{tag}] 피드 g-quest 종료일 표시", "~12-31 00:59" in card, card[:200])
    check(f"[{tag}] 피드 옛 ID genshin-quest 없음", pg.locator('article.fd[data-id="genshin-quest"]').count() == 0)
    pg.click("#tab-week")
    pg.wait_for_timeout(200)
    week_has = pg.locator('#feed-groups article.fd[data-id="g-quest"]').count()
    check(f"[{tag}] 피드 이번 주 탭에 g-quest 표시", week_has == 1, week_has)
    check(f"[{tag}] 피드 가로 넘침 0px", overflow(pg) == 0, overflow(pg))
    shot(pg, f"feed_week_{tag}")
    check(f"[{tag}] 피드 콘솔/페이지 오류 0", not errors, "; ".join(errors[:3]))
    ctx.close()

    # ---------------- C. MY 다일 일정
    errors = []
    ctx = new_ctx(browser, vw, vh, kst_ms(2026, 12, 19, 20, 47))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/my/", wait_until="domcontentloaded")
    pg.click("#tab-codes")
    pg.wait_for_selector("#events-list li", timeout=15000)
    my = pg.evaluate("""() => ({
      events: document.getElementById('events-list').innerText.replace(/\\s+/g, ' '),
      strip: document.getElementById('strip-next').innerText.replace(/\\s+/g, ' '),
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
    })""")
    check(f"[{tag}] MY 일정 목록 k-mc 범위·종료 D-2", "12.18 11:00 ~ 12.21 10:59" in my["events"] and "종료 D-2" in my["events"], my["events"][:160])
    check(f"[{tag}] MY 일정 목록 g-quest 범위·종료 D-12", "12.16 13:00 ~ 12.31 00:59" in my["events"] and "종료 D-12" in my["events"], my["events"][:200])
    check(f"[{tag}] MY 스트립에 종료 D-2", "종료 D-2" in my["strip"], my["strip"][:120])
    check(f"[{tag}] MY 가로 넘침 0px", my["overflow"] == 0, my["overflow"])
    pg.click("#tab-advisor")
    pg.wait_for_timeout(200)
    adv = pg.evaluate("() => (document.getElementById('adv-events').innerText || '').replace(/\\s+/g, ' ')")
    check(f"[{tag}] MY 비서 일정에 g-quest 범위·k-mc 진행 중", "12.16 13:00 ~ 12.31 00:59" in adv and "Monthly Challenge" in adv and "종료까지" in adv, adv[:200])
    shot(pg, f"my_events_{tag}")
    check(f"[{tag}] MY 콘솔/페이지 오류 0", not errors, "; ".join(errors[:3]))
    ctx.close()

    # ---------------- D1. 저장 보호: 손상 숙제 값
    errors = []
    corrupt_init = "try { if (location.pathname.indexOf('/my/') === 0) localStorage.setItem('nexa:my:tasks:v1', '{broken-json'); } catch (e) {}"
    ctx = new_ctx(browser, vw, vh, kst_ms(2026, 12, 19, 20, 47), corrupt_init)
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/my/", wait_until="domcontentloaded")
    pg.wait_for_timeout(400)
    st = pg.evaluate("() => ({ raw: localStorage.getItem('nexa:my:tasks:v1'), backup: localStorage.getItem('nexa:my:tasks:v1:backup') })")
    check(f"[{tag}] 손상 숙제 원본 보존", st["raw"] == "{broken-json", str(st["raw"])[:60])
    check(f"[{tag}] 손상 숙제 백업 보관", st["backup"] == "{broken-json", str(st["backup"]))
    check(f"[{tag}] 손상 숙제 화면 정상 렌더", pg.locator("#task-body .nx-check, #task-body .my-task-setup").count() > 0)
    check(f"[{tag}] 손상 숙제 콘솔/페이지 오류 0", not errors, "; ".join(errors[:3]))
    ctx.close()

    # ---------------- D2. 저장 실패 안내
    errors = []
    throw_init = (seeded_tasks_js(["genshin", "wuwa"])
                  + "\ntry { Storage.prototype.setItem = function () { throw new Error('quota'); }; } catch (e) {}")
    ctx = new_ctx(browser, vw, vh, kst_ms(2026, 12, 19, 20, 47), throw_init)
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/my/", wait_until="domcontentloaded")
    pg.click("#tab-tasks")
    pg.wait_for_selector('#task-body input[data-task-key="genshin:d-comm"]', timeout=15000)
    pg.locator('#task-body input[data-task-key="genshin:d-comm"]').first.click()
    pg.wait_for_timeout(150)
    toast = pg.evaluate("() => (document.getElementById('toast').textContent || '').trim()")
    check(f"[{tag}] 쓰기 실패 시 실패 안내", "저장하지 못했습니다" in toast, toast)
    check(f"[{tag}] 쓰기 실패 시 성공 안내 없음", "마쳤습니다" not in toast, toast)
    shot(pg, f"my_savefail_{tag}")
    ctx.close()

    # ---------------- E. 다중 탭 병합 (실브라우저)
    errors = []
    ctx = new_ctx(browser, vw, vh, kst_ms(2026, 12, 19, 20, 47), seeded_tasks_js(["genshin", "wuwa"]))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/my/", wait_until="domcontentloaded")
    pg.click("#tab-tasks")
    pg.wait_for_selector('#task-body input[data-task-key="wuwa:d-plate"]', timeout=15000)
    # 다른 탭 A가 genshin:d-comm 을 체크해 저장한 상황(이 페이지는 storage 이벤트 없이 상태가 옛 값)
    pg.evaluate("""() => {
      const key = 'nexa:my:tasks:v1';
      const doc = JSON.parse(localStorage.getItem(key));
      doc.dailyDone = doc.dailyDone || {};
      doc.dailyDone['genshin:d-comm'] = true;
      localStorage.setItem(key, JSON.stringify(doc));
    }""")
    pg.locator('#task-body input[data-task-key="wuwa:d-plate"]').first.click()
    pg.wait_for_timeout(200)
    merged = pg.evaluate("""() => {
      const doc = JSON.parse(localStorage.getItem('nexa:my:tasks:v1') || '{}');
      return { done: Object.keys(doc.dailyDone || {}) };
    }""")
    check(f"[{tag}] 다중 탭: 다른 탭 A 체크 유지", "genshin:d-comm" in merged["done"], str(merged["done"]))
    check(f"[{tag}] 다중 탭: 현재 탭 B 체크 저장", "wuwa:d-plate" in merged["done"], str(merged["done"]))
    ctx.close()

    # ---------------- G. 다중 탭 저장 직전 읽기 실패(read_error) 보호
    errors = []
    ctx = new_ctx(browser, vw, vh, kst_ms(2026, 12, 19, 20, 47), seeded_tasks_js(["genshin", "wuwa"]))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/my/", wait_until="domcontentloaded")
    pg.click("#tab-tasks")
    pg.wait_for_selector('#task-body input[data-task-key="genshin:d-resin"]', timeout=15000)
    # 다른 탭 A가 genshin:d-comm 을 체크해 저장(이 페이지는 storage 이벤트 없이 옛 메모리 상태)
    pg.evaluate("""() => {
      const key = 'nexa:my:tasks:v1';
      const doc = JSON.parse(localStorage.getItem(key));
      doc.dailyDone = doc.dailyDone || {};
      doc.dailyDone['genshin:d-comm'] = true;
      localStorage.setItem(key, JSON.stringify(doc));
    }""")
    before = pg.evaluate("() => localStorage.getItem('nexa:my:tasks:v1')")
    # B의 nexa:my:tasks:v1 최초 getItem만 예외, 이후 쓰기·되읽기는 허용
    pg.evaluate("""() => {
      const orig = Storage.prototype.getItem;
      let left = 1;
      Storage.prototype.getItem = function (k) {
        if (left > 0 && k === 'nexa:my:tasks:v1') { left -= 1; throw new Error('blocked'); }
        return orig.call(this, k);
      };
    }""")
    pg.locator('#task-body input[data-task-key="genshin:d-resin"]').first.click()
    pg.wait_for_timeout(200)
    after_fail = pg.evaluate("() => localStorage.getItem('nexa:my:tasks:v1')")
    toast = pg.evaluate("() => (document.getElementById('toast').textContent || '').trim()")
    box = pg.evaluate("""() => { const e = document.querySelector('#task-body input[data-task-key="genshin:d-resin"]'); return e ? !!e.checked : null; }""")
    check(f"[{tag}] 읽기 실패: 원본과 A의 체크 보존(쓰기 중단)", after_fail == before and '"genshin:d-comm":true' in (after_fail or ""), str(after_fail)[:120])
    check(f"[{tag}] 읽기 실패: 재시도 안내 표시", "다시 시도" in toast and "마쳤습니다" not in toast, toast)
    check(f"[{tag}] 읽기 실패: 체크박스 되돌림", box is False, str(box))
    shot(pg, f"my_readfail_{tag}")
    # 읽기 복구 후 같은 항목 재시도
    pg.locator('#task-body input[data-task-key="genshin:d-resin"]').first.click()
    pg.wait_for_timeout(200)
    done = pg.evaluate("""() => { const doc = JSON.parse(localStorage.getItem('nexa:my:tasks:v1') || '{}'); return Object.keys(doc.dailyDone || {}); }""")
    toast2 = pg.evaluate("() => (document.getElementById('toast').textContent || '').trim()")
    check(f"[{tag}] 읽기 복구 후 재시도: 두 체크 유지", "genshin:d-comm" in done and "genshin:d-resin" in done, str(done))
    check(f"[{tag}] 읽기 복구 후 재시도: 성공 안내", "마쳤습니다" in toast2, toast2)
    check(f"[{tag}] 읽기 실패 흐름 콘솔/페이지 오류 0", not errors, "; ".join(errors[:3]))
    ctx.close()

    # ---------------- F. 피드 필터 저장 실패 안내
    errors = []
    throw_feed = "try { Storage.prototype.setItem = function () { throw new Error('quota'); }; } catch (e) {}\n"
    ctx = new_ctx(browser, vw, vh, kst_ms(2026, 12, 24, 12, 0), throw_feed)
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/feed/", wait_until="domcontentloaded")
    pg.wait_for_selector("#chips-game .fd-chip", timeout=15000)
    pg.click('#chips-game .fd-chip[data-g="genshin"]')
    pg.wait_for_timeout(150)
    fnote = pg.evaluate("() => { const e = document.getElementById('feed-save-note'); return e ? { hidden: !!e.hidden, text: (e.textContent || '').trim() } : null; }")
    check(f"[{tag}] 피드 필터 저장 실패 안내", bool(fnote) and not fnote["hidden"] and "저장하지 못했습니다" in fnote["text"], str(fnote))
    ctx.close()


def main() -> int:
    proc = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                            cwd=str(DIST), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_server()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for vw, vh in VIEWPORTS:
                try:
                    run_viewport(browser, vw, vh)
                except Exception as exc:  # 수정 전 화면에서는 기대한 요소가 없어 예외가 날 수 있습니다.
                    msg = f"[{vw}x{vh}] 실행 예외: {type(exc).__name__}: {str(exc).splitlines()[0][:160]}"
                    problems.append(msg)
                    print("FAIL " + msg)
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    print("\n[034-E e2e] 실패 %d건" % len(problems))
    for p in problems:
        print("  - " + p)
    if not problems:
        print("[034-E e2e] 모두 통과")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
