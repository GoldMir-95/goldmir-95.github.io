#!/usr/bin/env python3
"""029-C Cross-flow E2E regression test: Home -> MY and Home -> Codes in the same browser.

Runs sequential Home -> MY and Home -> Codes journeys inside the same browser context
at 390x844 and 1280x800 across 6 scenarios:
  1. my_previsit       : Passive /my/ pre-visit -> Home -> Codes -> add favorite -> MY auto-reeval
  2. genshin           : Home -> MY (check task) -> Back -> Home -> Codes (copy + used) -> Reload -> Back -> MY codes parity
  3. arc               : Unsupported game (ARC Raiders) across Home, MY tasks/codes, and Codes
  4. mixed             : Mixed favorites (Genshin + ARC) across Home, MY, and Codes
  5. all_done          : Genshin all tasks done + all official codes used (zero vs unsupported distinction)
  6. explicit_my_scope : Explicit MY task game override (wuwa) vs Home favorite (genshin) scope distinction

All expected task/coupon counts and coupon strings are computed dynamically from the built pages
(data-today-data & window.NEXA_CODES) without hardcoded numbers or code strings.
"""

from __future__ import annotations

import argparse
import functools
import json
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[3]
DIST = ROOT / "dist"

VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1280", {"width": 1280, "height": 800}),
]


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


def run_clean_build() -> None:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build.py"), "--clean"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Clean build failed (exit {proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )


def new_ctx(browser: Browser, viewport: dict[str, int]) -> BrowserContext:
    return browser.new_context(
        viewport=viewport,
        permissions=["clipboard-read", "clipboard-write"],
    )


def probe_catalogs(browser: Browser, base_url: str) -> dict[str, Any]:
    """Read dynamic task & official-active coupon counts from built pages."""
    ctx = new_ctx(browser, {"width": 1280, "height": 800})
    try:
        p = ctx.new_page()
        p.goto(base_url + "/ko/", wait_until="domcontentloaded")
        task_counts = p.evaluate(
            """() => {
              const el = document.querySelector("[data-today-data]");
              const data = el ? JSON.parse(el.textContent || "{}") : {};
              const out = {};
              const tasks = data.tasks || {};
              for (const slug of Object.keys(tasks)) {
                const t = tasks[slug];
                const d = Array.isArray(t.d) ? t.d.length : 0;
                const w = Array.isArray(t.w) ? t.w.length : 0;
                out[slug] = d + w;
              }
              return out;
            }"""
        )
        p.goto(base_url + "/codes/", wait_until="domcontentloaded")
        p.wait_for_function("() => Boolean(window.NEXA_CODES && window.NEXA_CODES.summarize)")
        code_info = p.evaluate(
            """() => {
              const now = new Date();
              const all = window.NEXA_CODES.summarize({}, now, "all");
              const genshin = window.NEXA_CODES.summarize({}, now, ["genshin"]);
              const genshinIds = window.NEXA_CODES.getEligibleCodes({}, now)
                .filter((r) => r.code.g === "genshin")
                .map((r) => r.code.g + ":" + r.code.code);
              return {
                allEligible: all.eligible,
                allTotal: all.eligibleTotal,
                genshinEligible: genshin.eligible,
                genshinTotal: genshin.eligibleTotal,
                genshinIds,
              };
            }"""
        )
        return {"tasks": task_counts, "codes": code_info}
    finally:
        ctx.close()


def read_home_tiles(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          function read(key) {
            const tile = document.querySelector('[data-today-tile="' + key + '"]');
            const val = document.querySelector('[data-today-value="' + key + '"]');
            return {
              href: tile ? tile.getAttribute("href") : "",
              state: tile ? tile.getAttribute("data-today-state") : "",
              classes: tile ? tile.className : "",
              text: val ? val.textContent.trim() : "",
            };
          }
          return {
            path: window.location.pathname,
            overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            tasks: read("tasks"),
            codes: read("codes"),
          };
        }"""
    )


def make_recorder(checks: list[dict[str, Any]]):
    def record(
        name: str,
        ok: bool,
        *,
        selector: str = "",
        repro: str = "",
        expected: Any = None,
        actual: Any = None,
    ) -> None:
        entry: dict[str, Any] = {"check": name, "ok": bool(ok)}
        if not ok:
            if selector:
                entry["selector"] = selector
            if repro:
                entry["repro"] = repro
            if expected is not None:
                entry["expected"] = expected
            if actual is not None:
                entry["actual"] = actual
        checks.append(entry)

    return record


def scenario_my_previsit(
    page: Page, base_url: str, cat: dict[str, Any], rec: Any
) -> None:
    """1) Passive /my/ pre-visit -> Home -> Codes -> add Genshin favorite -> MY auto-reeval."""
    page.goto(base_url + "/my/", wait_until="networkidle")
    page.wait_for_selector("#task-body", state="attached")
    my_pre = page.evaluate(
        """() => ({
          overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          setup: (document.querySelector("#task-body [data-task-setup]") || {}).getAttribute
            ? document.querySelector("#task-body [data-task-setup]").getAttribute("data-task-setup")
            : null,
          progress: (document.getElementById("task-progress") || {}).textContent.trim(),
        })"""
    )
    rec(
        "my_previsit_no_favs_setup",
        my_pre["overflow"] == 0 and my_pre["setup"] == "no-favs" and my_pre["progress"] == "0 / 0 완료",
        selector="#task-body [data-task-setup], #task-progress",
        repro="Fresh context -> open /my/ passively",
        expected={"overflow": 0, "setup": "no-favs", "progress": "0 / 0 완료"},
        actual=my_pre,
    )

    page.goto(base_url + "/ko/", wait_until="networkidle")
    page.wait_for_selector('[data-today-tile="tasks"]')
    home1 = read_home_tiles(page)
    rec(
        "home_after_my_previsit_keeps_setup",
        home1["overflow"] == 0
        and home1["tasks"]["state"] == "setup"
        and home1["codes"]["text"] == str(cat["codes"]["allEligible"])
        and home1["codes"]["href"].endswith("#today-all"),
        selector='[data-today-tile="tasks"], [data-today-tile="codes"]',
        repro="Visit /my/ passively -> open /ko/",
        expected={"tasks.state": "setup", "codes.text": str(cat["codes"]["allEligible"]), "codes.href": "...#today-all"},
        actual=home1,
    )

    # Home -> Codes -> Back -> Reload
    page.locator('[data-today-tile="codes"]').click()
    page.wait_for_url("**/codes/#today-all")
    page.wait_for_selector("#kpi-unused")
    c_kpi = page.locator("#kpi-unused").text_content().strip()
    rec(
        "previsit_home_to_codes_all_scope",
        c_kpi == f"{cat['codes']['allEligible']}/{cat['codes']['allTotal']}",
        selector="#kpi-unused",
        repro="From /ko/ after passive /my/ -> click Today codes tile",
        expected=f"{cat['codes']['allEligible']}/{cat['codes']['allTotal']}",
        actual=c_kpi,
    )

    page.go_back(wait_until="domcontentloaded")
    page.wait_for_selector('[data-today-tile="tasks"]')
    page.reload(wait_until="networkidle")
    home2 = read_home_tiles(page)
    rec(
        "previsit_back_reload_still_setup",
        home2["tasks"]["state"] == "setup",
        selector='[data-today-tile="tasks"]',
        repro="Back from /codes/ to /ko/ and reload",
        expected="setup",
        actual=home2["tasks"],
    )

    # Now add Genshin favorite -> MY auto-reevaluates to Genshin tasks
    page.evaluate(
        '() => localStorage.setItem("nexa:favs:v1", JSON.stringify([{slug:"genshin",name:"원신"}]))'
    )
    page.goto(base_url + "/my/#tab-tasks", wait_until="networkidle")
    page.wait_for_selector("#tab-tasks")
    my_after = page.evaluate(
        """() => ({
          selected: document.getElementById("tab-tasks").getAttribute("aria-selected"),
          progress: document.getElementById("task-progress").textContent.trim(),
        })"""
    )
    n_gen = cat["tasks"]["genshin"]
    rec(
        "previsit_add_fav_my_reeval",
        my_after["selected"] == "true" and my_after["progress"] == f"0 / {n_gen} 완료",
        selector="#tab-tasks, #task-progress",
        repro="After passive /my/, set nexa:favs:v1=[genshin] -> open /my/#tab-tasks",
        expected={"selected": "true", "progress": f"0 / {n_gen} 완료"},
        actual=my_after,
    )

    page.goto(base_url + "/ko/", wait_until="networkidle")
    home3 = read_home_tiles(page)
    rec(
        "previsit_home_matches_reeval_genshin",
        home3["tasks"]["text"] == str(n_gen) and home3["tasks"]["state"] == "active",
        selector='[data-today-tile="tasks"]',
        repro="After MY auto-reeval for Genshin -> return to /ko/",
        expected={"text": str(n_gen), "state": "active"},
        actual=home3["tasks"],
    )


def scenario_genshin(
    page: Page, base_url: str, cat: dict[str, Any], rec: Any
) -> None:
    """2) Genshin: Home -> MY (check task) -> Back -> Home -> Codes (copy+used) -> Reload -> Back -> MY codes."""
    n_gen = cat["tasks"]["genshin"]
    c_gen = cat["codes"]["genshinEligible"]
    c_tot = cat["codes"]["genshinTotal"]

    page.goto(base_url + "/ko/", wait_until="domcontentloaded")
    page.evaluate(
        """() => {
          localStorage.clear();
          localStorage.setItem("nexa:onboarded:v1", JSON.stringify({v:1}));
          localStorage.setItem("nexa:favs:v1", JSON.stringify([{slug:"genshin",name:"원신"}]));
          localStorage.setItem("nexa:codes:game", "starrail");
          localStorage.setItem("nexa:codes:fav", "0");
        }"""
    )
    page.reload(wait_until="networkidle")
    home1 = read_home_tiles(page)
    rec(
        "genshin_home_initial_tiles",
        home1["overflow"] == 0
        and home1["tasks"]["text"] == str(n_gen)
        and home1["codes"]["text"] == str(c_gen)
        and home1["codes"]["href"].endswith("#today-favs"),
        selector='[data-today-tile="tasks"], [data-today-tile="codes"]',
        repro="Seed Genshin favorite -> open /ko/",
        expected={"tasks": str(n_gen), "codes": str(c_gen), "href": "...#today-favs"},
        actual=home1,
    )

    # Home -> MY tasks
    page.locator('[data-today-tile="tasks"]').click()
    page.wait_for_url("**/my/#tab-tasks")
    page.wait_for_selector("#task-body input[data-task-kind]")
    first_key = page.locator("#task-body input[data-task-kind]").first.get_attribute("data-task-key")
    page.locator(f'#task-body input[data-task-key="{first_key}"]').check()
    page.wait_for_timeout(150)
    page.reload(wait_until="networkidle")
    my_prog = page.locator("#task-progress").text_content().strip()
    rec(
        "genshin_my_check_task_and_reload",
        my_prog == f"1 / {n_gen} 완료",
        selector="#task-progress",
        repro="Click Today tasks tile -> check 1 task -> reload /my/#tab-tasks",
        expected=f"1 / {n_gen} 완료",
        actual=my_prog,
    )

    # Back to Home -> tasks decremented
    page.go_back(wait_until="domcontentloaded")
    page.wait_for_selector('[data-today-tile="tasks"]')
    page.wait_for_timeout(200)
    home2 = read_home_tiles(page)
    rec(
        "genshin_back_home_tasks_decremented",
        home2["tasks"]["text"] == str(n_gen - 1),
        selector='[data-today-value="tasks"]',
        repro="Check 1 Genshin task in MY -> Back to /ko/",
        expected=str(n_gen - 1),
        actual=home2["tasks"]["text"],
    )

    # Home -> Codes -> Copy (clipboard, not used) -> Used -> Reload -> Back
    page.locator('[data-today-tile="codes"]').click()
    page.wait_for_url("**/codes/#today-favs")
    page.wait_for_selector("#co-list li.co")
    target = page.evaluate(
        """() => {
          const card = Array.from(document.querySelectorAll("#co-list li.co"))
            .find((li) => li.querySelector('[data-state="official_active"]'));
          if (!card) return null;
          return {
            id: card.getAttribute("data-id"),
            code: card.querySelector("[data-copy]").getAttribute("data-copy"),
            usedId: card.querySelector("input[data-used]").getAttribute("data-used"),
          };
        }"""
    )
    page.locator(f'#co-list li.co[data-id="{target["id"]}"] [data-copy]').click()
    page.wait_for_timeout(120)
    clip = page.evaluate("() => navigator.clipboard.readText()")
    used_after_copy = page.evaluate("() => localStorage.getItem('nexa:codes:used')")
    rec(
        "genshin_codes_copy_separated_from_used",
        clip == target["code"] and used_after_copy in (None, "{}"),
        selector=f'#co-list li.co[data-id="{target["id"]}"] [data-copy]',
        repro="From /ko/ click Today codes -> click [data-copy]",
        expected={"clipboard": target["code"], "usedLS": None},
        actual={"clipboard": clip, "usedLS": used_after_copy},
    )

    page.locator(f'#co-list input[data-used="{target["usedId"]}"]').check()
    page.wait_for_timeout(150)
    page.reload(wait_until="networkidle")
    kpi_after = page.locator("#kpi-unused").text_content().strip()
    rec(
        "genshin_codes_used_persists_on_reload",
        kpi_after == f"{c_gen - 1}/{c_tot}",
        selector="#kpi-unused",
        repro="Mark 1 Genshin code used -> reload /codes/#today-favs",
        expected=f"{c_gen - 1}/{c_tot}",
        actual=kpi_after,
    )

    page.go_back(wait_until="domcontentloaded")
    page.wait_for_selector('[data-today-tile="codes"]')
    page.wait_for_timeout(200)
    home3 = read_home_tiles(page)
    rec(
        "genshin_back_home_both_tiles_synced",
        home3["tasks"]["text"] == str(n_gen - 1) and home3["codes"]["text"] == str(c_gen - 1),
        selector='[data-today-value="tasks"], [data-today-value="codes"]',
        repro="Back from /codes/#today-favs to /ko/ after task + code usage",
        expected={"tasks": str(n_gen - 1), "codes": str(c_gen - 1)},
        actual={"tasks": home3["tasks"]["text"], "codes": home3["codes"]["text"]},
    )

    # Cross-check MY codes tab with ★ favorite filter
    page.goto(base_url + "/my/#tab-codes", wait_until="networkidle")
    page.wait_for_selector('#codes-games [data-code-filter="fav"]')
    fav_btn = page.locator('#codes-games [data-code-filter="fav"]')
    if fav_btn.get_attribute("aria-pressed") != "true":
        fav_btn.click()
        page.wait_for_timeout(150)
    my_codes_count = page.locator("#codes-count").text_content().strip()
    rec(
        "genshin_my_codes_fav_parity",
        my_codes_count == f"{c_gen - 1} / {c_tot}",
        selector="#codes-count",
        repro="Open /my/#tab-codes -> enable ★ 내 즐겨찾기 -> compare #codes-count",
        expected=f"{c_gen - 1} / {c_tot}",
        actual=my_codes_count,
    )


def scenario_arc(
    page: Page, base_url: str, cat: dict[str, Any], rec: Any
) -> None:
    """3) ARC Raiders (unsupported by both tasks and codes) across Home -> MY -> Home -> Codes."""
    page.goto(base_url + "/ko/", wait_until="domcontentloaded")
    page.evaluate(
        """() => {
          localStorage.clear();
          localStorage.setItem("nexa:onboarded:v1", JSON.stringify({v:1}));
          localStorage.setItem("nexa:favs:v1", JSON.stringify([{slug:"arc-raiders",name:"아크 레이더스"}]));
        }"""
    )
    page.reload(wait_until="networkidle")
    home1 = read_home_tiles(page)
    rec(
        "arc_home_both_tiles_missing",
        home1["tasks"]["state"] == "missing"
        and "is-missing" in home1["tasks"]["classes"]
        and home1["codes"]["state"] == "missing"
        and "is-missing" in home1["codes"]["classes"],
        selector='[data-today-tile="tasks"], [data-today-tile="codes"]',
        repro="Seed arc-raiders only -> open /ko/",
        expected={"tasks.state": "missing", "codes.state": "missing"},
        actual=home1,
    )

    # Home -> MY tasks & MY codes
    page.locator('[data-today-tile="tasks"]').click()
    page.wait_for_url("**/my/#tab-tasks")
    page.wait_for_selector("#task-body")
    my_arc_task = page.evaluate(
        """() => ({
          setup: (document.querySelector("#task-body [data-task-setup]") || {}).getAttribute
            ? document.querySelector("#task-body [data-task-setup]").getAttribute("data-task-setup")
            : null,
          progress: document.getElementById("task-progress").textContent.trim(),
        })"""
    )
    rec(
        "arc_my_tasks_unsupported",
        my_arc_task["setup"] == "unsupported" and my_arc_task["progress"] == "0 / 0 완료",
        selector="#task-body [data-task-setup], #task-progress",
        repro="ARC only -> click Today tasks tile -> /my/#tab-tasks",
        expected={"setup": "unsupported", "progress": "0 / 0 완료"},
        actual=my_arc_task,
    )

    page.locator("#tab-codes").click()
    page.wait_for_selector('#codes-games [data-code-filter="fav"]')
    fav_btn = page.locator('#codes-games [data-code-filter="fav"]')
    if fav_btn.get_attribute("aria-pressed") != "true":
        fav_btn.click()
        page.wait_for_timeout(150)
    my_arc_code = page.evaluate(
        """() => ({
          count: document.getElementById("codes-count").textContent.trim(),
          emptyHidden: document.getElementById("codes-empty").hidden,
          emptyKind: document.getElementById("codes-empty").getAttribute("data-codes-empty"),
        })"""
    )
    rec(
        "arc_my_codes_unsupported_empty",
        my_arc_code["count"] == "0 / 0"
        and my_arc_code["emptyHidden"] is False
        and my_arc_code["emptyKind"] == "no-data",
        selector="#codes-count, #codes-empty",
        repro="ARC only -> /my/#tab-codes -> enable ★ 내 즐겨찾기",
        expected={"count": "0 / 0", "emptyHidden": False, "emptyKind": "no-data"},
        actual=my_arc_code,
    )

    # Back to Home -> Home -> Codes -> Reload -> Back
    page.goto(base_url + "/ko/", wait_until="networkidle")
    page.locator('[data-today-tile="codes"]').click()
    page.wait_for_url("**/codes/#today-favs")
    page.wait_for_selector("#co-empty")
    codes_arc = page.evaluate(
        """() => ({
          kpiUnused: document.getElementById("kpi-unused").textContent.trim(),
          emptyHidden: document.getElementById("co-empty").hidden,
          emptyText: document.getElementById("co-empty").textContent.trim(),
        })"""
    )
    rec(
        "arc_codes_unsupported_guidance",
        codes_arc["kpiUnused"] == "0/0"
        and codes_arc["emptyHidden"] is False
        and "쿠폰 정보를 제공하는 게임이 없어요" in codes_arc["emptyText"],
        selector="#kpi-unused, #co-empty",
        repro="ARC only -> click Today codes tile -> /codes/#today-favs",
        expected={"kpiUnused": "0/0", "emptyHidden": False, "contains": "쿠폰 정보를 제공하는 게임이 없어요"},
        actual=codes_arc,
    )

    page.reload(wait_until="networkidle")
    page.go_back(wait_until="domcontentloaded")
    page.wait_for_selector('[data-today-tile="codes"]')
    home_back = read_home_tiles(page)
    rec(
        "arc_back_home_keeps_missing",
        home_back["tasks"]["state"] == "missing" and home_back["codes"]["state"] == "missing",
        selector='[data-today-tile="tasks"], [data-today-tile="codes"]',
        repro="ARC only -> reload /codes/#today-favs -> Back to /ko/",
        expected={"tasks.state": "missing", "codes.state": "missing"},
        actual=home_back,
    )


def scenario_mixed(
    page: Page, base_url: str, cat: dict[str, Any], rec: Any
) -> None:
    """4) Mixed favorites (Genshin + ARC) across Home -> MY -> Back -> Home -> Codes -> Back."""
    n_gen = cat["tasks"]["genshin"]
    c_gen = cat["codes"]["genshinEligible"]
    c_tot = cat["codes"]["genshinTotal"]

    page.goto(base_url + "/ko/", wait_until="domcontentloaded")
    page.evaluate(
        """() => {
          localStorage.clear();
          localStorage.setItem("nexa:onboarded:v1", JSON.stringify({v:1}));
          localStorage.setItem("nexa:favs:v1", JSON.stringify([
            {slug:"genshin",name:"원신"},
            {slug:"arc-raiders",name:"아크 레이더스"}
          ]));
        }"""
    )
    page.reload(wait_until="networkidle")
    home1 = read_home_tiles(page)
    rec(
        "mixed_home_tiles_genshin_scope",
        home1["tasks"]["text"] == str(n_gen)
        and home1["tasks"]["state"] == "active"
        and home1["codes"]["text"] == str(c_gen)
        and home1["codes"]["state"] == "active",
        selector='[data-today-tile="tasks"], [data-today-tile="codes"]',
        repro="Seed Genshin + ARC -> open /ko/",
        expected={"tasks": str(n_gen), "codes": str(c_gen)},
        actual=home1,
    )

    page.locator('[data-today-tile="tasks"]').click()
    page.wait_for_url("**/my/#tab-tasks")
    page.wait_for_selector("#task-body input[data-task-kind]")
    my_mixed = page.evaluate(
        """() => ({
          progress: document.getElementById("task-progress").textContent.trim(),
          noteHidden: document.getElementById("task-favs-note").hidden,
          noteText: document.getElementById("task-favs-note").textContent.trim(),
        })"""
    )
    rec(
        "mixed_my_tasks_shows_genshin_and_arc_note",
        my_mixed["progress"] == f"0 / {n_gen} 완료" and my_mixed["noteHidden"] is False,
        selector="#task-progress, #task-favs-note",
        repro="Genshin + ARC -> click Today tasks tile -> /my/#tab-tasks",
        expected={"progress": f"0 / {n_gen} 완료", "noteHidden": False},
        actual=my_mixed,
    )

    first_key = page.locator("#task-body input[data-task-kind]").first.get_attribute("data-task-key")
    page.locator(f'#task-body input[data-task-key="{first_key}"]').check()
    page.wait_for_timeout(150)
    page.go_back(wait_until="domcontentloaded")
    page.wait_for_selector('[data-today-tile="codes"]')
    page.locator('[data-today-tile="codes"]').click()
    page.wait_for_url("**/codes/#today-favs")
    page.wait_for_selector("#co-list li.co")

    first_used = page.evaluate(
        """() => {
          const card = Array.from(document.querySelectorAll("#co-list li.co"))
            .find((li) => li.querySelector('[data-state="official_active"]'));
          return card ? card.querySelector("input[data-used]").getAttribute("data-used") : null;
        }"""
    )
    page.locator(f'#co-list input[data-used="{first_used}"]').check()
    page.wait_for_timeout(150)
    page.reload(wait_until="networkidle")
    page.go_back(wait_until="domcontentloaded")
    page.wait_for_selector('[data-today-tile="tasks"]')
    page.wait_for_timeout(200)
    home_end = read_home_tiles(page)
    rec(
        "mixed_back_home_reflects_both_updates",
        home_end["tasks"]["text"] == str(n_gen - 1) and home_end["codes"]["text"] == str(c_gen - 1),
        selector='[data-today-value="tasks"], [data-today-value="codes"]',
        repro="Genshin + ARC -> check 1 task in MY -> mark 1 code used in Codes -> reload -> Back to /ko/",
        expected={"tasks": str(n_gen - 1), "codes": str(c_gen - 1)},
        actual={"tasks": home_end["tasks"]["text"], "codes": home_end["codes"]["text"]},
    )


def scenario_all_done(
    page: Page, base_url: str, cat: dict[str, Any], rec: Any
) -> None:
    """5) All done (Genshin all tasks + all official codes) vs unsupported distinction."""
    n_gen = cat["tasks"]["genshin"]
    c_tot = cat["codes"]["genshinTotal"]

    page.goto(base_url + "/ko/", wait_until="domcontentloaded")
    page.evaluate(
        """() => {
          localStorage.clear();
          localStorage.setItem("nexa:onboarded:v1", JSON.stringify({v:1}));
          localStorage.setItem("nexa:favs:v1", JSON.stringify([{slug:"genshin",name:"원신"}]));
        }"""
    )
    # Complete all Genshin tasks in MY
    page.goto(base_url + "/my/#tab-tasks", wait_until="networkidle")
    page.wait_for_selector("#task-body input[data-task-kind]")
    keys = page.evaluate(
        """() => Array.from(document.querySelectorAll("#task-body input[data-task-kind]"))
          .map((el) => el.getAttribute("data-task-key"))"""
    )
    for k in keys:
        page.locator(f'#task-body input[data-task-key="{k}"]').check()
    page.wait_for_timeout(150)
    done_note_visible = page.locator("#task-done-note").is_visible()
    rec(
        "all_done_my_tasks_complete",
        done_note_visible and page.locator("#task-progress").text_content().strip() == f"{n_gen} / {n_gen} 완료",
        selector="#task-done-note, #task-progress",
        repro="Check all Genshin tasks in /my/#tab-tasks",
        expected={"doneNoteVisible": True, "progress": f"{n_gen} / {n_gen} 완료"},
        actual={"doneNoteVisible": done_note_visible, "progress": page.locator("#task-progress").text_content().strip()},
    )

    # Mark all Genshin official codes used
    all_used = {cid: True for cid in cat["codes"]["genshinIds"]}
    page.evaluate(
        "(u) => localStorage.setItem('nexa:codes:used', JSON.stringify(u))",
        all_used,
    )
    page.goto(base_url + "/ko/", wait_until="networkidle")
    page.reload(wait_until="networkidle")
    home_done = read_home_tiles(page)
    rec(
        "all_done_home_both_zero_not_missing",
        home_done["tasks"]["state"] == "zero"
        and home_done["tasks"]["text"] == "0"
        and "is-missing" not in home_done["tasks"]["classes"]
        and home_done["codes"]["state"] == "zero"
        and home_done["codes"]["text"] == "0"
        and "is-missing" not in home_done["codes"]["classes"],
        selector='[data-today-tile="tasks"], [data-today-tile="codes"]',
        repro="Complete all Genshin tasks + mark all Genshin official codes used -> reload /ko/",
        expected={"tasks": "zero/0", "codes": "zero/0"},
        actual=home_done,
    )

    # Check Codes page
    page.locator('[data-today-tile="codes"]').click()
    page.wait_for_url("**/codes/#today-favs")
    page.wait_for_selector("#kpi-unused")
    codes_done = page.evaluate(
        """() => ({
          kpiUnused: document.getElementById("kpi-unused").textContent.trim(),
          emptyText: document.getElementById("co-empty").textContent.trim(),
        })"""
    )
    rec(
        "all_done_codes_zero_of_n_not_unsupported",
        codes_done["kpiUnused"] == f"0/{c_tot}"
        and "쿠폰 정보를 제공하는 게임이 없어요" not in codes_done["emptyText"],
        selector="#kpi-unused, #co-empty",
        repro="All Genshin codes used -> click Today codes -> /codes/#today-favs",
        expected={"kpiUnused": f"0/{c_tot}", "notContains": "쿠폰 정보를 제공하는 게임이 없어요"},
        actual=codes_done,
    )

    # Check MY codes tab with ★ favorite filter
    page.goto(base_url + "/my/#tab-codes", wait_until="networkidle")
    page.wait_for_selector('#codes-games [data-code-filter="fav"]')
    fav_btn = page.locator('#codes-games [data-code-filter="fav"]')
    if fav_btn.get_attribute("aria-pressed") != "true":
        fav_btn.click()
        page.wait_for_timeout(150)
    my_codes_done = page.evaluate(
        """() => ({
          count: document.getElementById("codes-count").textContent.trim(),
          emptyHidden: document.getElementById("codes-empty").hidden,
          emptyKind: document.getElementById("codes-empty").getAttribute("data-codes-empty"),
        })"""
    )
    rec(
        "all_done_my_codes_done_not_unsupported",
        my_codes_done["count"] == f"0 / {c_tot}"
        and my_codes_done["emptyHidden"] is False
        and my_codes_done["emptyKind"] == "all-done",
        selector="#codes-count, #codes-empty",
        repro="All Genshin codes used -> /my/#tab-codes -> enable ★ 내 즐겨찾기",
        expected={"count": f"0 / {c_tot}", "emptyHidden": False, "emptyKind": "all-done"},
        actual=my_codes_done,
    )


def scenario_explicit_my_scope(
    page: Page, base_url: str, cat: dict[str, Any], rec: Any
) -> None:
    """6) Explicit MY task game override (wuwa) vs Home favorite (genshin) scope distinction."""
    n_gen = cat["tasks"]["genshin"]
    n_wuwa = cat["tasks"]["wuwa"]
    c_gen = cat["codes"]["genshinEligible"]
    c_tot = cat["codes"]["genshinTotal"]

    page.goto(base_url + "/ko/", wait_until="domcontentloaded")
    page.evaluate(
        """() => {
          localStorage.clear();
          localStorage.setItem("nexa:onboarded:v1", JSON.stringify({v:1}));
          localStorage.setItem("nexa:favs:v1", JSON.stringify([{slug:"genshin",name:"원신"}]));
        }"""
    )

    # Explicitly configure MY tasks to wuwa only (userConfigured: true)
    page.goto(base_url + "/my/#tab-tasks", wait_until="networkidle")
    page.wait_for_selector('#task-games [data-task-game="genshin"]')
    page.locator('#task-games [data-task-game="genshin"]').click()
    page.wait_for_timeout(100)
    page.locator('#task-games [data-task-game="wuwa"]').click()
    page.wait_for_timeout(150)
    page.reload(wait_until="networkidle")

    my_override = page.evaluate(
        """() => {
          const st = JSON.parse(localStorage.getItem("nexa:my:tasks:v1") || "null");
          return {
            progress: document.getElementById("task-progress").textContent.trim(),
            userConfigured: !!(st && st.userConfigured),
            games: st ? st.games : null,
          };
        }"""
    )
    rec(
        "explicit_my_preserves_wuwa_override",
        my_override["userConfigured"] is True
        and my_override["progress"] == f"0 / {n_wuwa} 완료"
        and my_override["games"].get("wuwa") is True
        and my_override["games"].get("genshin") is False,
        selector="#task-progress, localStorage[nexa:my:tasks:v1]",
        repro="Favorite genshin -> /my/#tab-tasks -> toggle genshin OFF, wuwa ON -> reload",
        expected={"userConfigured": True, "progress": f"0 / {n_wuwa} 완료", "wuwa": True, "genshin": False},
        actual=my_override,
    )

    # Home Today stays scoped to Home favorites (genshin), distinct from explicit MY override (wuwa)
    page.goto(base_url + "/ko/", wait_until="networkidle")
    home_scope = read_home_tiles(page)
    rec(
        "explicit_my_vs_home_favorite_scope_distinction",
        home_scope["tasks"]["text"] == str(n_gen)
        and home_scope["codes"]["text"] == str(c_gen),
        selector='[data-today-value="tasks"], [data-today-value="codes"]',
        repro="With explicit MY=wuwa and Home favorite=genshin -> open /ko/",
        expected={"home.tasks(fav scope)": str(n_gen), "home.codes(fav scope)": str(c_gen)},
        actual={"home.tasks": home_scope["tasks"]["text"], "home.codes": home_scope["codes"]["text"]},
    )

    # Home -> Codes follows Home favorite (genshin), while returning to MY still keeps explicit wuwa
    page.locator('[data-today-tile="codes"]').click()
    page.wait_for_url("**/codes/#today-favs")
    page.wait_for_selector("#kpi-unused")
    codes_kpi = page.locator("#kpi-unused").text_content().strip()
    page.goto(base_url + "/my/#tab-tasks", wait_until="networkidle")
    my_still_wuwa = page.locator("#task-progress").text_content().strip()
    rec(
        "explicit_my_survives_home_to_codes_roundtrip",
        codes_kpi == f"{c_gen}/{c_tot}" and my_still_wuwa == f"0 / {n_wuwa} 완료",
        selector="#kpi-unused, #task-progress",
        repro="Home -> Codes (#today-favs) -> /my/#tab-tasks",
        expected={"codes_kpi": f"{c_gen}/{c_tot}", "my_progress": f"0 / {n_wuwa} 완료"},
        actual={"codes_kpi": codes_kpi, "my_progress": my_still_wuwa},
    )


SCENARIO_FUNCS = [
    ("my_previsit", "MY 선방문 연속 흐름", scenario_my_previsit),
    ("genshin", "원신 홈→MY·홈→쿠폰 교차 흐름", scenario_genshin),
    ("arc", "ARC 미지원 교차 흐름", scenario_arc),
    ("mixed", "혼합(원신+ARC) 교차 흐름", scenario_mixed),
    ("all_done", "전부 완료 vs 미지원 구분", scenario_all_done),
    ("explicit_my_scope", "명시적 MY 선택 vs 홈 즐겨찾기 범위 구분", scenario_explicit_my_scope),
]


def run_one(
    browser: Browser,
    base_url: str,
    cat: dict[str, Any],
    vp_name: str,
    viewport: dict[str, int],
    sc_id: str,
    sc_label: str,
    fn: Any,
) -> dict[str, Any]:
    ctx = new_ctx(browser, viewport)
    page = ctx.new_page()
    page_errors: list[str] = []
    console_errors: list[str] = []
    checks: list[dict[str, Any]] = []
    rec = make_recorder(checks)

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error" and "ERR_NAME_NOT_RESOLVED" not in msg.text
        else None,
    )

    try:
        fn(page, base_url, cat, rec)
        rec("no_page_errors", len(page_errors) == 0, expected=[], actual=page_errors)
        rec("no_console_errors", len(console_errors) == 0, expected=[], actual=console_errors)
    except Exception as exc:
        rec(
            "unexpected_exception",
            False,
            repro=f"{vp_name}/{sc_id}",
            expected="no exception",
            actual=repr(exc),
        )
    finally:
        ctx.close()

    failed = [c for c in checks if not c["ok"]]
    return {
        "viewport": vp_name,
        "scenario": sc_id,
        "label": sc_label,
        "passed": len(failed) == 0,
        "checks_total": len(checks),
        "checks_failed": len(failed),
        "failures": failed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="029-C Home -> MY & Home -> Codes cross-flow Playwright E2E")
    parser.add_argument("--skip-build", action="store_true", help="Skip python3 scripts/build.py --clean")
    parser.add_argument("--port", type=int, default=0, help="Local HTTP port (0 = ephemeral free port)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    if not args.skip_build:
        run_clean_build()

    if not (DIST / "ko" / "index.html").exists() or not (DIST / "my" / "index.html").exists() or not (DIST / "codes" / "index.html").exists():
        print("[029-C] ERROR: dist/ pages missing. Run without --skip-build.", file=sys.stderr)
        return 2

    server, base_url = start_server(DIST, args.port)
    results: list[dict[str, Any]] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                cat = probe_catalogs(browser, base_url)
                for vp_name, viewport in VIEWPORTS:
                    for sc_id, sc_label, fn in SCENARIO_FUNCS:
                        results.append(run_one(browser, base_url, cat, vp_name, viewport, sc_id, sc_label, fn))
            finally:
                browser.close()
    finally:
        server.shutdown()

    total_runs = len(results)
    failed_runs = [r for r in results if not r["passed"]]
    total_checks = sum(r["checks_total"] for r in results)
    failed_checks = sum(r["checks_failed"] for r in results)

    if args.json:
        print(
            json.dumps(
                {
                    "summary": {
                        "runs_total": total_runs,
                        "runs_failed": len(failed_runs),
                        "checks_total": total_checks,
                        "checks_failed": failed_checks,
                    },
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for r in results:
            status = "PASS" if r["passed"] else "FAIL"
            print(f"[029-C] {status} | {r['viewport']} | {r['scenario']} ({r['label']}) — {r['checks_total'] - r['checks_failed']}/{r['checks_total']}")
            for f in r["failures"]:
                print(f"  FAIL: {f['check']}")
                if f.get("selector"):
                    print(f"    SELECTOR: {f['selector']}")
                if f.get("repro"):
                    print(f"    REPRO: {f['repro']}")
                if "expected" in f:
                    print(f"    EXPECTED: {f['expected']}")
                if "actual" in f:
                    print(f"    ACTUAL: {f['actual']}")
        print(
            f"[029-C] SUMMARY: {total_runs - len(failed_runs)}/{total_runs} contexts passed, "
            f"{total_checks - failed_checks}/{total_checks} assertions passed"
        )

    return 0 if not failed_runs else 1


if __name__ == "__main__":
    raise SystemExit(main())
