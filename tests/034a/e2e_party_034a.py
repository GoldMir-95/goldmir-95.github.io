#!/usr/bin/env python3
"""업무 034-A Playwright 실측 — 실버 팰리스 허브(/silver-palace/) ↔ MY(/my/) 저장 파티 양방향 호환.

    python3 tests/034a/e2e_party_034a.py [dist 경로] [--shots 출력폴더]

선행: python3 scripts/build.py --clean (로컬 dist 빌드; 커밋 전 git restore dist/)
Playwright Chromium 필요(로컬 검증용 — CI의 build-and-test에는 포함되지 않음).

검증(390×844 · 1280×800):
  A. 허브에서 1개/3개(1팀 2 + 2팀 1) 저장 → MY 방문: 목록 표시·2팀 평탄화 없음·저장값 무변형
  B. 가득 찬 상태(3/3)에서 MY 새 편성 저장 차단(원본 보존 + 안내), 허브에서도 그대로
  C. MY에서 저장 1 불러오기 → 수정 → 덮어쓰기: 순서·다른 칸 메타·2팀 보존, 허브에 반영·불러오기 동작
  D. 허브에서 하나 지우기 → MY에서 새 편성 저장(앞에 추가) → 허브에 표시·불러오기 동작
  E. 2팀만 있을 때 MY: 2팀 행 표시·4칸 평탄화 없음, 새 1팀 저장 후 허브에 둘 다 표시
  F. 구형 MY ID 배열: MY 방문 무변형 → 명시 저장 시 허브 형식(이름)으로 변환 → 허브 표시·불러오기
  G. 손상 JSON · 미지원 형식: 방문·저장·새로고침 모두 원본 보존 + 안내
  H. 쓰기 실패(setItem 예외): 원본 보존 + 실패 안내 → 차단 해제 후 재시도 성공 → 새로고침 유지
  + 모든 화면 가로 넘침 0px, 페이지 콘솔 오류 0
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DIST = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ROOT / "dist"
SHOTS = None
if "--shots" in sys.argv:
    SHOTS = pathlib.Path(sys.argv[sys.argv.index("--shots") + 1])
    SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 8796
BASE = f"http://127.0.0.1:{PORT}"
KEY = "nexa:sp:party:v1"
VIEWPORTS = [(390, 844), (1280, 800)]

problems: list[str] = []
results: dict = {}


def check(name: str, cond: bool, detail: str = "") -> None:
    if not cond:
        problems.append(f"{name}: {detail}")


def wait_server():
    for _ in range(120):
        try:
            urllib.request.urlopen(f"{BASE}/ko/")
            return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("server not ready")


def attach_errors(pg, bucket: list):
    def on_console(m):
        if m.type == "error":
            txt = m.text
            loc = (m.location or {}).get("url", "") if isinstance(m.location, dict) else ""
            blob = txt + " " + loc
            # 외부 댓글(giscus)·광고 스크립트의 기존 404/네트워크 오류는 페이지 코드 오류가 아니므로 제외
            if any(x in blob for x in ["giscus", "googlesyndication", "adsbygoogle", "doubleclick", "google-analytics"]):
                return
            bucket.append("console: " + txt + " @ " + loc)
    pg.on("console", on_console)
    pg.on("pageerror", lambda e: bucket.append("pageerror: " + str(e)))


def raw_storage(pg):
    return pg.evaluate("(k) => localStorage.getItem(k)", KEY)


def overflow(pg):
    return pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")


def my_snap(pg):
    return pg.evaluate("""() => {
      const q = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
      const warn = document.getElementById('party-warn');
      const list = document.getElementById('party-list');
      return {
        count: q('party-count'), source: q('party-source'), saved: q('party-saved'),
        saveBtn: q('party-save'),
        warnHidden: warn ? !!warn.hidden : null, warn: warn ? warn.textContent.trim() : null,
        listHtml: list ? list.innerHTML : '',
        rows: list ? list.querySelectorAll('.my-party-saved-row').length : 0,
        loadBtns: list ? list.querySelectorAll('[data-party-load]').length : 0,
        slots: [0,1,2,3].map(i => { const e = document.getElementById('party-slot-' + i); return e ? e.value : null; }),
        toast: q('toast'),
        storage: localStorage.getItem('nexa:sp:party:v1'),
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
      };
    }""")


def hub_snap(pg):
    return pg.evaluate("""() => {
      const note = document.getElementById('squad-save-note');
      return {
        note: note ? note.textContent.trim() : null,
        rows: Array.from(document.querySelectorAll('#squad-saved .squad-saved-row')).map(r => r.textContent.replace(/\\s+/g, ' ').trim()),
        squadSlots: Array.from(document.querySelectorAll('#squad-slots .slot-name')).map(e => e.textContent.trim()),
        storage: localStorage.getItem('nexa:sp:party:v1'),
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
      };
    }""")


def hub_add(pg, name):
    pg.locator(f'button.db-add[aria-label^="{name} "]').first.click()
    pg.wait_for_timeout(50)


def hub_save(pg):
    pg.locator("#squad-save-btn").click()
    pg.wait_for_timeout(100)


def hub_clear_squad(pg):
    pg.evaluate("() => { if (typeof clearSquad === 'function') clearSquad(); }")
    pg.wait_for_timeout(60)


def hub_make_single(pg, names):
    """허브 1팀 모드를 새로 편성해 저장합니다."""
    if pg.locator("#squad-mode-single").get_attribute("aria-pressed") != "true":
        pg.locator("#squad-mode-single").click()
        pg.wait_for_timeout(100)
    hub_clear_squad(pg)
    for n in names:
        hub_add(pg, n)
    hub_save(pg)


def hub_make_duo(pg, team1, team2):
    pg.locator("#squad-mode-duo").click()
    pg.wait_for_timeout(120)
    hub_clear_squad(pg)
    pg.evaluate("() => setActiveTeam(1)")
    pg.wait_for_timeout(80)
    for n in team1:
        hub_add(pg, n)
    pg.evaluate("() => setActiveTeam(2)")
    pg.wait_for_timeout(80)
    for n in team2:
        hub_add(pg, n)
    hub_save(pg)
    pg.wait_for_timeout(80)


def shot(pg, tag):
    if SHOTS:
        pg.screenshot(path=str(SHOTS / f"{tag}.jpg"), type="jpeg", quality=70)


def new_ctx(browser, vw, vh, block_party_write=False):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, locale="ko-KR", timezone_id="Asia/Seoul")
    if block_party_write:
        ctx.add_init_script("""
          (function () {
            window.__origSet = Storage.prototype.setItem;
            Storage.prototype.setItem = function (k, v) {
              if (window.__blockPartyWrite === true && k === 'nexa:sp:party:v1') throw new DOMException('QuotaExceededError', 'QuotaExceededError');
              return window.__origSet.call(this, k, v);
            };
          })();
        """)
    return ctx


def run_viewport(browser, vw, vh):
    tag = f"{vw}x{vh}"
    out = {}
    errs: list = []

    def page_of(ctx):
        pg = ctx.new_page()
        attach_errors(pg, errs)
        return pg

    # ---------------- A/B/C/D: 허브 3개(1팀 2 + 2팀 1) ↔ MY
    ctx = new_ctx(browser, vw, vh)
    pg = page_of(ctx)
    pg.goto(f"{BASE}/silver-palace/#tab-roster", wait_until="networkidle")
    hub_make_single(pg, ["탐정", "신데렐라", "모르가네"])        # 저장 1 (앞으로 추가됨)
    hub_make_single(pg, ["알프", "아르고스"])                     # 저장 1 (앞)
    hub_make_duo(pg, ["렉스", "틴슬리"], ["코델리아", "수잔"])     # 저장 1 · 2팀
    hub3 = hub_snap(pg)
    check(f"{tag} A: 허브 저장 3/3", hub3["note"] == "저장 3/3" and len(hub3["rows"]) == 3, str(hub3))
    check(f"{tag} A: 허브 2팀 행", any("2팀" in r and "렉스" in r for r in hub3["rows"]), str(hub3["rows"]))
    check(f"{tag} A: 허브 넘침 0", hub3["overflow"] == 0, str(hub3["overflow"]))
    shot(pg, f"{tag}-hub-3parties")
    hub3_raw = hub3["storage"]

    pg.goto(f"{BASE}/my/#tab-roster", wait_until="networkidle")
    my_visit = my_snap(pg)
    check(f"{tag} A: MY 방문 저장값 무변형", my_visit["storage"] == hub3_raw)
    check(f"{tag} A: MY 3행 표시", my_visit["rows"] == 3, str(my_visit["rows"]))
    check(f"{tag} A: MY 2팀 평탄화 없음", "1팀 렉스 · 틴슬리 / 2팀 코델리아 · 수잔" in my_visit["listHtml"] and "허브에서 편집" in my_visit["listHtml"], my_visit["listHtml"])
    check(f"{tag} A: MY 2팀 행 불러오기 없음(불러오기 버튼 2개)", my_visit["loadBtns"] == 2, str(my_visit["loadBtns"]))
    check(f"{tag} A: MY 초안=첫 1팀(알프·아르고스)", my_visit["slots"][:2] == ["alf", "argos"] and my_visit["slots"][2] == "", str(my_visit["slots"]))
    check(f"{tag} A: MY 상태 문구 3 / 3", my_visit["source"] and "저장 3 / 3" in my_visit["source"], str(my_visit["source"]))
    check(f"{tag} A: MY 넘침 0", my_visit["overflow"] == 0, str(my_visit["overflow"]))
    shot(pg, f"{tag}-my-hub3")

    # B. 가득 참: 슬롯 변경은 저장하지 않음, 새 편성 저장은 차단
    pg.locator("#party-slot-0").select_option("gratia")
    pg.wait_for_timeout(100)
    after_slot = my_snap(pg)
    check(f"{tag} B: 슬롯 변경만으로 저장 안 함", after_slot["storage"] == hub3_raw, "storage changed")
    check(f"{tag} B: 저장 전 표시", "저장 전" in (after_slot["saved"] or ""), str(after_slot["saved"]))
    pg.locator("[data-party-save]").click()
    pg.wait_for_timeout(150)
    after_full = my_snap(pg)
    check(f"{tag} B: 가득 참 저장 차단(원본 보존)", after_full["storage"] == hub3_raw)
    check(f"{tag} B: 가득 참 경고 표시", after_full["warnHidden"] is False and "가득 찼습니다" in (after_full["warn"] or ""), str(after_full["warn"]))
    check(f"{tag} B: 가득 참 토스트", "가득 찼습니다" in (after_full["toast"] or ""), str(after_full["toast"]))
    check(f"{tag} B: 초안 유지", after_full["slots"][0] == "gratia", str(after_full["slots"]))
    shot(pg, f"{tag}-my-full-blocked")

    # 허브에서도 그대로
    pg.goto(f"{BASE}/silver-palace/#tab-roster", wait_until="networkidle")
    hub_after_block = hub_snap(pg)
    check(f"{tag} B: 허브 3/3 그대로", hub_after_block["storage"] == hub3_raw and hub_after_block["note"] == "저장 3/3", str(hub_after_block))
    pg.goto(f"{BASE}/my/#tab-roster", wait_until="networkidle")

    # C. 저장 2(알프·아르고스, 1팀 중 index 1) 불러오기 → 수정 → 덮어쓰기
    #    (허브 저장 순서상 index 0 = 2팀, index 1 = 알프·아르고스, index 2 = 탐정·신데렐라·모르가네)
    pg.locator('#party-list [data-party-load="1"]').click()
    pg.wait_for_timeout(120)
    editing = my_snap(pg)
    check(f"{tag} C: 불러오기 버튼 문구", editing["saveBtn"] == "저장 2에 덮어쓰기", str(editing["saveBtn"]))
    check(f"{tag} C: 저장 2(알프·아르고스) 초안", editing["slots"][:2] == ["alf", "argos"], str(editing["slots"]))
    check(f"{tag} C: 불러오기만으로 저장 안 함", editing["storage"] == hub3_raw)
    pg.locator("#party-slot-1").select_option("firtho")
    pg.wait_for_timeout(100)
    pg.locator("[data-party-save]").click()
    pg.wait_for_timeout(150)
    after_edit = my_snap(pg)
    entries = json.loads(after_edit["storage"])
    original = json.loads(hub3_raw)
    check(f"{tag} C: 덮어쓰기 3개 유지", len(entries) == 3, str(entries))
    check(f"{tag} C: index 1만 변경(알프·퍼소)", entries[1].get("members") == ["알프", "퍼소"], str(entries[1]))
    check(f"{tag} C: index 1 savedAt 갱신", entries[1].get("savedAt") != original[1].get("savedAt"), str(entries[1]))
    check(f"{tag} C: 다른 칸·2팀 메타 보존", entries[0] == original[0] and entries[2] == original[2], str(entries))
    check(f"{tag} C: MY 버튼 원복", after_edit["saveBtn"] == "파티 저장", str(after_edit["saveBtn"]))
    shot(pg, f"{tag}-my-edited")

    pg.goto(f"{BASE}/silver-palace/#tab-roster", wait_until="networkidle")
    hub_after_edit = hub_snap(pg)
    check(f"{tag} C: 허브에 수정 반영", any("알프" in r and "퍼소" in r for r in hub_after_edit["rows"]), str(hub_after_edit["rows"]))
    check(f"{tag} C: 허브 2팀 행 유지", any("2팀" in r and "렉스" in r for r in hub_after_edit["rows"]), str(hub_after_edit["rows"]))
    # 허브에서 MY가 수정한 저장 2 불러오기 → 편성에 반영
    pg.locator("#squad-saved .squad-saved-load").nth(1).click()
    pg.wait_for_timeout(150)
    hub_loaded = hub_snap(pg)
    check(f"{tag} C: 허브 불러오기 동작(알프·퍼소)", hub_loaded["squadSlots"] == ["알프", "퍼소"], str(hub_loaded["squadSlots"]))
    shot(pg, f"{tag}-hub-after-my-edit")

    # D. 허브에서 2팀 항목 지우기 → MY에서 새 편성 저장 → 허브 표시·불러오기
    pg.goto(f"{BASE}/silver-palace/#tab-roster", wait_until="networkidle")
    pg.locator("#squad-saved .squad-saved-del").nth(2).click()
    pg.wait_for_timeout(120)
    hub2 = hub_snap(pg)
    check(f"{tag} D: 허브 지우기 후 2/3", hub2["note"] == "저장 2/3" and len(hub2["rows"]) == 2, str(hub2["note"]))
    pg.goto(f"{BASE}/my/#tab-roster", wait_until="networkidle")
    my2 = my_snap(pg)
    check(f"{tag} D: MY 2행 표시", my2["rows"] == 2, str(my2["rows"]))
    pg.locator("#party-slot-0").select_option("detective")
    pg.locator("#party-slot-1").select_option("cinderella")
    pg.locator("#party-slot-2").select_option("morgane")
    pg.wait_for_timeout(100)
    pg.locator("[data-party-save]").click()
    pg.wait_for_timeout(150)
    after_add = my_snap(pg)
    entries2 = json.loads(after_add["storage"])
    check(f"{tag} D: MY 새 편성 저장 3개", len(entries2) == 3 and entries2[0].get("members") == ["탐정", "신데렐라", "모르가네"], str(entries2))
    check(f"{tag} D: 기존 2개 순서 보존", entries2[1] == entries[0] and entries2[2] == entries[1], str(entries2))
    pg.goto(f"{BASE}/silver-palace/#tab-roster", wait_until="networkidle")
    hub3b = hub_snap(pg)
    check(f"{tag} D: 허브 3/3·새 파티 표시", hub3b["note"] == "저장 3/3" and any("탐정" in r and "신데렐라" in r and "모르가네" in r for r in hub3b["rows"]), str(hub3b["rows"]))
    pg.locator("#squad-saved .squad-saved-load").nth(0).click()
    pg.wait_for_timeout(150)
    hub_loaded2 = hub_snap(pg)
    check(f"{tag} D: 허브가 MY 저장본 불러오기", hub_loaded2["squadSlots"] == ["탐정", "신데렐라", "모르가네"], str(hub_loaded2["squadSlots"]))
    ctx.close()

    # ---------------- E. 2팀만 있는 경우
    ctx = new_ctx(browser, vw, vh)
    pg = page_of(ctx)
    pg.goto(f"{BASE}/silver-palace/#tab-roster", wait_until="networkidle")
    hub_make_duo(pg, ["렉스", "틴슬리"], ["코델리아", "수잔"])
    duo_before = hub_snap(pg)
    pg.goto(f"{BASE}/my/#tab-roster", wait_until="networkidle")
    my_duo = my_snap(pg)
    check(f"{tag} E: 2팀만 방문 저장값 무변형", my_duo["storage"] == duo_before["storage"])
    check(f"{tag} E: 2팀 평탄화 없음(초안 0/4)", my_duo["slots"] == ["", "", "", ""], str(my_duo["slots"]))
    check(f"{tag} E: 2팀 행 표시", my_duo["rows"] == 1 and "1팀 렉스 · 틴슬리 / 2팀 코델리아 · 수잔" in my_duo["listHtml"], my_duo["listHtml"])
    check(f"{tag} E: 2팀 행 불러오기 버튼 없음", my_duo["loadBtns"] == 0, str(my_duo["loadBtns"]))
    pg.locator("#party-slot-0").select_option("detective")
    pg.locator("#party-slot-1").select_option("morgane")
    pg.wait_for_timeout(100)
    pg.locator("[data-party-save]").click()
    pg.wait_for_timeout(150)
    my_duo_after = my_snap(pg)
    e_entries = json.loads(my_duo_after["storage"])
    e_before_entries = json.loads(duo_before["storage"])
    check(f"{tag} E: 새 1팀 + 2팀 2개", len(e_entries) == 2 and e_entries[0].get("members") == ["탐정", "모르가네"], str(e_entries))
    check(f"{tag} E: 2팀 원본 필드 보존", e_entries[1] == e_before_entries[0], str(e_entries[1]))
    pg.goto(f"{BASE}/silver-palace/#tab-roster", wait_until="networkidle")
    hub_e = hub_snap(pg)
    check(f"{tag} E: 허브 2개(2팀 포함)", hub_e["note"] == "저장 2/3" and any("2팀" in r for r in hub_e["rows"]) and any("탐정" in r and "모르가네" in r for r in hub_e["rows"]), str(hub_e["rows"]))
    ctx.close()

    # ---------------- F. 구형 MY ID 배열
    ctx = new_ctx(browser, vw, vh)
    pg = page_of(ctx)
    pg.goto(f"{BASE}/my/#tab-roster", wait_until="networkidle")
    legacy = json.dumps(["detective", "cinderella", "morgane"])
    pg.evaluate("(v) => localStorage.setItem('nexa:sp:party:v1', v)", legacy)
    pg.reload(wait_until="networkidle")
    my_legacy = my_snap(pg)
    check(f"{tag} F: 구형 방문 원본 유지", my_legacy["storage"] == legacy)
    check(f"{tag} F: 구형 3명 표시", my_legacy["slots"][:3] == ["detective", "cinderella", "morgane"] and my_legacy["rows"] == 1, str(my_legacy["slots"]))
    pg.locator("[data-party-save]").click()
    pg.wait_for_timeout(150)
    my_legacy_after = my_snap(pg)
    f_entries = json.loads(my_legacy_after["storage"])
    check(f"{tag} F: 명시 저장 시 허브 형식 변환", isinstance(f_entries, list) and len(f_entries) == 1 and f_entries[0].get("members") == ["탐정", "신데렐라", "모르가네"], str(f_entries))
    pg.goto(f"{BASE}/silver-palace/#tab-roster", wait_until="networkidle")
    hub_f = hub_snap(pg)
    check(f"{tag} F: 허브에 구형 변환 파티 표시", hub_f["note"] == "저장 1/3" and any("탐정" in r and "신데렐라" in r and "모르가네" in r for r in hub_f["rows"]), str(hub_f["rows"]))
    pg.locator("#squad-saved .squad-saved-load").nth(0).click()
    pg.wait_for_timeout(150)
    hub_f_loaded = hub_snap(pg)
    check(f"{tag} F: 허브 불러오기 동작", hub_f_loaded["squadSlots"] == ["탐정", "신데렐라", "모르가네"], str(hub_f_loaded["squadSlots"]))
    ctx.close()

    # ---------------- G. 손상 · 미지원
    for label, raw in [("손상", "{bad json"), ("미지원", json.dumps({"foo": 1}))]:
        ctx = new_ctx(browser, vw, vh)
        pg = page_of(ctx)
        pg.goto(f"{BASE}/my/#tab-roster", wait_until="networkidle")
        pg.evaluate("(v) => localStorage.setItem('nexa:sp:party:v1', v)", raw)
        pg.reload(wait_until="networkidle")
        g_visit = my_snap(pg)
        check(f"{tag} G[{label}]: 방문 원본 보존", g_visit["storage"] == raw)
        check(f"{tag} G[{label}]: 안내 표시", g_visit["warnHidden"] is False and ("손상" in (g_visit["warn"] or "") if label == "손상" else "지원하지 않는" in (g_visit["warn"] or "")), str(g_visit["warn"]))
        pg.locator("#party-slot-0").select_option("detective")
        pg.wait_for_timeout(80)
        pg.locator("[data-party-save]").click()
        pg.wait_for_timeout(120)
        g_save = my_snap(pg)
        check(f"{tag} G[{label}]: 저장 차단·원본 보존", g_save["storage"] == raw)
        check(f"{tag} G[{label}]: 저장 실패 안내", ("손상" in (g_save["warn"] or "") if label == "손상" else "지원하지 않는" in (g_save["warn"] or "")), str(g_save["warn"]))
        pg.reload(wait_until="networkidle")
        g_reload = my_snap(pg)
        check(f"{tag} G[{label}]: 새로고침 뒤에도 원본 보존", g_reload["storage"] == raw)
        shot(pg, f"{tag}-my-{label}")
        ctx.close()

    # ---------------- H. 쓰기 실패 → 재시도 → 새로고침
    ctx = new_ctx(browser, vw, vh, block_party_write=True)
    pg = page_of(ctx)
    pg.goto(f"{BASE}/my/#tab-roster", wait_until="networkidle")
    one = json.dumps([{"members": ["탐정", "신데렐라"], "savedAt": "2026-01-01T00:00:00.000Z"}], ensure_ascii=False)
    pg.evaluate("(v) => localStorage.setItem('nexa:sp:party:v1', v)", one)
    pg.evaluate("() => { window.__blockPartyWrite = true; }")
    pg.reload(wait_until="networkidle")
    pg.evaluate("() => { window.__blockPartyWrite = true; }")
    pg.locator("#party-slot-1").select_option("gratia")
    pg.wait_for_timeout(100)
    pg.locator("[data-party-save]").click()
    pg.wait_for_timeout(150)
    h_fail = my_snap(pg)
    check(f"{tag} H: 쓰기 실패 원본 보존", h_fail["storage"] == one, str(h_fail["storage"]))
    check(f"{tag} H: 쓰기 실패 경고", h_fail["warnHidden"] is False and "저장하지 못했습니다" in (h_fail["warn"] or ""), str(h_fail["warn"]))
    check(f"{tag} H: 쓰기 실패 토스트", "저장하지 못했습니다" in (h_fail["toast"] or ""), str(h_fail["toast"]))
    check(f"{tag} H: 초안 유지", h_fail["slots"][:2] == ["detective", "gratia"], str(h_fail["slots"]))
    shot(pg, f"{tag}-my-write-failed")
    pg.evaluate("() => { window.__blockPartyWrite = false; }")
    pg.locator("[data-party-save]").click()
    pg.wait_for_timeout(150)
    h_ok = my_snap(pg)
    h_entries = json.loads(h_ok["storage"])
    check(f"{tag} H: 재시도 성공(새 편성 앞에 추가)", len(h_entries) == 2 and h_entries[0].get("members") == ["탐정", "그라티아"], str(h_entries))
    pg.reload(wait_until="networkidle")
    h_reload = my_snap(pg)
    check(f"{tag} H: 새로고침 유지", h_reload["storage"] == h_ok["storage"] and h_reload["rows"] == 2, str(h_reload["rows"]))
    ctx.close()

    check(f"{tag} 콘솔/페이지 오류 0", len(errs) == 0, str(errs[:5]))
    out["errors"] = errs
    return out


def main():
    proc = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                            cwd=str(DIST), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_server()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for vw, vh in VIEWPORTS:
                results[f"{vw}x{vh}"] = run_viewport(browser, vw, vh)
            browser.close()
    finally:
        proc.terminate()
    if problems:
        print(f"[034-A E2E] 실패 {len(problems)}건")
        for p in problems:
            print("  -", p)
        return 1
    print("[034-A E2E] 모두 통과 — 390×844 · 1280×800 양방향(허브↔MY) · 1/3개 · 2팀 · 구형 · 손상/미지원 · 가득 참 · 쓰기 실패/재시도 · 넘침 0px · 오류 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
