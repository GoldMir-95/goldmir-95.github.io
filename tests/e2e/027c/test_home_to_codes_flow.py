#!/usr/bin/env python3
"""027-C E2E regression test: Home Today codes tile -> Code Center scope & copy flow.

Verifies:
  1. Clean build served over local HTTP at 390x844 and 1280x800.
  2. Four isolated browser contexts per viewport: new, genshin, arc (unsupported), mixed.
  3. Saved conflicting /codes/ game filter is overridden by Home Today scope (#today-all / #today-favs)
     without clobbering localStorage for direct /codes/ re-entry.
  4. Two-click copy from Home (click 1: Today codes tile -> click 2: copy button),
     verifying real clipboard text and strict separation from "used" state.
  5. Reload, browser Back to /ko/, and plain /codes/ re-entry behavior.
  6. Clear distinction between unsupported favorite game (ARC) and all-used supported game (Genshin).
  7. Dynamic expected counts & coupon codes computed from window.NEXA_CODES (no hardcoded counts/codes).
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

SCENARIOS = [
    {
        "id": "new",
        "label": "신규 사용자",
        "favs": None,
        "expected_hash": "#today-all",
        "expected_favs_only": False,
        "scope_games": None,  # None => all supported games
        "pre_saved_game": "starrail",
        "pre_saved_fav": "1",
        "supported": True,
    },
    {
        "id": "genshin",
        "label": "원신 관심 게임",
        "favs": [{"slug": "genshin", "name": "원신"}],
        "expected_hash": "#today-favs",
        "expected_favs_only": True,
        "scope_games": ["genshin"],
        "pre_saved_game": "starrail",
        "pre_saved_fav": "0",
        "supported": True,
    },
    {
        "id": "arc",
        "label": "ARC 레이더스 (쿠폰 미지원)",
        "favs": [{"slug": "arc-raiders", "name": "아크 레이더스"}],
        "expected_hash": "#today-favs",
        "expected_favs_only": True,
        "scope_games": ["__none__"],
        "pre_saved_game": "starrail",
        "pre_saved_fav": "0",
        "supported": False,
    },
    {
        "id": "mixed",
        "label": "혼합 관심 게임 (원신 + ARC)",
        "favs": [
            {"slug": "genshin", "name": "원신"},
            {"slug": "arc-raiders", "name": "아크 레이더스"},
        ],
        "expected_hash": "#today-favs",
        "expected_favs_only": True,
        "scope_games": ["genshin"],
        "pre_saved_game": "starrail",
        "pre_saved_fav": "0",
        "supported": True,
    },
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


def new_isolated_context(browser: Browser, viewport: dict[str, int]) -> BrowserContext:
    ctx = browser.new_context(
        viewport=viewport,
        permissions=["clipboard-read", "clipboard-write"],
    )
    return ctx


def compute_expected_from_codes_page(
    page: Page,
    scope_games: list[str] | None,
    used_map: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """Compute expected counts dynamically via window.NEXA_CODES (no hardcoded values)."""
    return page.evaluate(
        """([scopeGames, usedMap]) => {
          const data = window.NEXA_CODES;
          if (!data || typeof data.summarize !== "function") {
            throw new Error("window.NEXA_CODES.summarize unavailable");
          }
          const now = new Date();
          const used = usedMap || {};
          const sum = data.summarize(used, now, scopeGames === null ? "all" : scopeGames);
          const eligibleRows = data.getEligibleCodes(used, now).filter((row) => {
            if (scopeGames === null) return true;
            return scopeGames.indexOf(row.code.g) > -1;
          });
          return {
            active: sum.active,
            eligible: sum.eligible,
            eligibleTotal: sum.eligibleTotal,
            eligibleIds: eligibleRows.map((r) => r.code.g + ":" + r.code.code),
          };
        }""",
        [scope_games, used_map or {}],
    )


def seed_storage(page: Page, base_url: str, scenario: dict[str, Any]) -> None:
    page.goto(base_url + "/ko/", wait_until="domcontentloaded")
    page.evaluate(
        """([favs, preGame, preFav]) => {
          localStorage.clear();
          localStorage.setItem("nexa:onboarded:v1", JSON.stringify({ v: 1 }));
          if (favs !== null) {
            localStorage.setItem("nexa:favs:v1", JSON.stringify(favs));
          }
          localStorage.setItem("nexa:codes:game", preGame);
          localStorage.setItem("nexa:codes:fav", preFav);
        }""",
        [scenario["favs"], scenario["pre_saved_game"], scenario["pre_saved_fav"]],
    )


def run_scenario(
    browser: Browser,
    base_url: str,
    vp_name: str,
    viewport: dict[str, int],
    scenario: dict[str, Any],
) -> dict[str, Any]:
    ctx = new_isolated_context(browser, viewport)
    page = ctx.new_page()
    page_errors: list[str] = []
    console_errors: list[str] = []
    checks: list[dict[str, Any]] = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text)
        if msg.type == "error" and "ERR_NAME_NOT_RESOLVED" not in msg.text
        else None,
    )

    def record(name: str, ok: bool, detail: str = "", repro: str = "") -> None:
        entry: dict[str, Any] = {"check": name, "ok": bool(ok)}
        if detail:
            entry["detail"] = detail
        if not ok and repro:
            entry["repro"] = repro
        checks.append(entry)

    try:
        # 0. Compute dynamic baseline expectations using window.NEXA_CODES on /codes/
        probe = ctx.new_page()
        probe.goto(base_url + "/codes/", wait_until="domcontentloaded")
        probe.wait_for_function("() => Boolean(window.NEXA_CODES && window.NEXA_CODES.summarize)")
        expected = compute_expected_from_codes_page(probe, scenario["scope_games"], {})
        probe.close()

        # 1. Seed storage with conflicting saved filter + scenario favorites, then reload /ko/
        seed_storage(page, base_url, scenario)
        page.reload(wait_until="networkidle")
        page.wait_for_selector('[data-today-tile="codes"]')

        home_overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        record("home_no_overflow", home_overflow == 0, f"overflow={home_overflow}px")

        tile_info = page.evaluate(
            """() => {
              const tile = document.querySelector('[data-today-tile="codes"]');
              const val = document.querySelector('[data-today-value="codes"]');
              return {
                href: tile ? tile.getAttribute("href") : "",
                state: tile ? tile.getAttribute("data-today-state") : "",
                classes: tile ? tile.className : "",
                title: tile ? tile.getAttribute("title") : "",
                text: val ? val.textContent.trim() : "",
              };
            }"""
        )

        record(
            "home_tile_hash",
            tile_info["href"].endswith(scenario["expected_hash"]),
            f"href={tile_info['href']} expected_suffix={scenario['expected_hash']}",
            f"Seed {scenario['id']} favorites -> open /ko/ -> inspect [data-today-tile='codes'] href",
        )

        if scenario["supported"]:
            expected_state = "active" if expected["eligible"] > 0 else "zero"
            record(
                "home_tile_supported_value",
                tile_info["text"] == str(expected["eligible"])
                and tile_info["state"] == expected_state
                and "is-missing" not in tile_info["classes"],
                f"actual={tile_info} expected_val={expected['eligible']} expected_state={expected_state}",
                f"Open /ko/ with {scenario['id']} favorites -> compare Today codes tile with NEXA_CODES.summarize()",
            )
        else:
            record(
                "home_tile_unsupported_missing",
                tile_info["state"] == "missing"
                and "is-missing" in tile_info["classes"]
                and tile_info["text"] != "0",
                f"actual={tile_info}",
                "Open /ko/ with arc-raiders only -> Today codes tile must show missing (not 0)",
            )

        # 2. Click 1: Home Today codes tile -> /codes/#today-*
        page.locator('[data-today-tile="codes"]').click()
        page.wait_for_url(f"**/codes/{scenario['expected_hash']}")
        page.wait_for_selector("#chips-active")
        page.wait_for_timeout(200)

        codes_overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        record("codes_no_overflow", codes_overflow == 0, f"overflow={codes_overflow}px")

        codes_state = page.evaluate(
            """() => {
              const allChip = document.querySelector('#chips-active [data-game="all"]');
              const favChip = document.querySelector('#chips-active [data-fav-filter="1"]');
              const kpiUnused = document.getElementById("kpi-unused");
              const kpiActive = document.getElementById("kpi-active");
              const empty = document.getElementById("co-empty");
              const cards = Array.from(document.querySelectorAll("#co-list li.co"));
              return {
                hash: window.location.hash,
                allPressed: allChip ? allChip.getAttribute("aria-pressed") : null,
                favPressed: favChip ? favChip.getAttribute("aria-pressed") : null,
                kpiUnused: kpiUnused ? kpiUnused.textContent.trim() : "",
                kpiActive: kpiActive ? kpiActive.textContent.trim() : "",
                emptyHidden: empty ? empty.hidden : null,
                emptyText: empty ? empty.textContent.trim() : "",
                cardCount: cards.length,
                cardGames: Array.from(new Set(cards.map((li) => (li.getAttribute("data-id") || "").split(":")[0]))),
                savedGameLS: localStorage.getItem("nexa:codes:game"),
                savedFavLS: localStorage.getItem("nexa:codes:fav"),
              };
            }"""
        )

        record(
            "codes_scope_overrides_saved_filter",
            codes_state["allPressed"] == "true"
            and codes_state["favPressed"] == ("true" if scenario["expected_favs_only"] else "false")
            and codes_state["kpiUnused"] == f"{expected['eligible']}/{expected['eligibleTotal']}"
            and codes_state["kpiActive"] == str(expected["active"]),
            f"actual={codes_state} expected_unused={expected['eligible']}/{expected['eligibleTotal']} expected_active={expected['active']}",
            f"Pre-save nexa:codes:game={scenario['pre_saved_game']} -> click Today codes tile from /ko/ -> verify scope",
        )

        record(
            "codes_scope_preserves_saved_ls_until_explicit_chip",
            codes_state["savedGameLS"] == scenario["pre_saved_game"]
            and codes_state["savedFavLS"] == scenario["pre_saved_fav"],
            f"savedGameLS={codes_state['savedGameLS']} savedFavLS={codes_state['savedFavLS']}",
            "Navigate via #today-* -> localStorage filter keys must remain untouched for direct entry",
        )

        if scenario["scope_games"] is not None:
            allowed = set(scenario["scope_games"])
            bad_games = [g for g in codes_state["cardGames"] if g not in allowed]
            record(
                "codes_cards_within_scope",
                len(bad_games) == 0,
                f"cardGames={codes_state['cardGames']} allowed={sorted(allowed)}",
                f"Cards outside scope rendered: {bad_games}",
            )

        # 3. Unsupported empty guidance vs Click 2 copy & used separation
        if not scenario["supported"]:
            record(
                "unsupported_empty_guidance",
                codes_state["emptyHidden"] is False
                and codes_state["cardCount"] == 0
                and "쿠폰 정보를 제공하는 게임이 없어요" in codes_state["emptyText"],
                f"emptyHidden={codes_state['emptyHidden']} emptyText={codes_state['emptyText']!r}",
                "Open /codes/#today-favs with arc-raiders only -> #co-empty must explain unsupported game",
            )
            # Reload check for unsupported
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#co-empty")
            reload_empty = page.evaluate(
                """() => ({
                  hash: window.location.hash,
                  favPressed: document.querySelector('#chips-active [data-fav-filter="1"]').getAttribute("aria-pressed"),
                  emptyHidden: document.getElementById("co-empty").hidden,
                  emptyText: document.getElementById("co-empty").textContent.trim(),
                })"""
            )
            record(
                "unsupported_reload_preserves_scope",
                reload_empty["hash"] == "#today-favs"
                and reload_empty["favPressed"] == "true"
                and reload_empty["emptyHidden"] is False
                and "쿠폰 정보를 제공하는 게임이 없어요" in reload_empty["emptyText"],
                f"reload_empty={reload_empty}",
                "Reload /codes/#today-favs with arc-raiders -> scope & guidance must persist",
            )
        elif expected["eligible"] > 0:
            # Find first official_active card dynamically (no hardcoded code string)
            target = page.evaluate(
                """() => {
                  const cards = Array.from(document.querySelectorAll("#co-list li.co"));
                  const card = cards.find((li) => li.querySelector('[data-state="official_active"]'));
                  if (!card) return null;
                  const btn = card.querySelector("[data-copy]");
                  const cb = card.querySelector("input[data-used]");
                  return {
                    id: card.getAttribute("data-id"),
                    code: btn ? btn.getAttribute("data-copy") : "",
                    usedId: cb ? cb.getAttribute("data-used") : "",
                  };
                }"""
            )
            record(
                "official_code_card_found",
                bool(target and target["code"] and target["usedId"]),
                f"target={target}",
                "Expected at least one official_active code card in /codes/",
            )

            if target:
                # Click 2: Copy button (2nd click total from Home!)
                copy_btn = page.locator(f'#co-list li.co[data-id="{target["id"]}"] [data-copy]')
                copy_btn.click()
                page.wait_for_timeout(150)

                clip_text = page.evaluate("() => navigator.clipboard.readText()")
                after_copy = page.evaluate(
                    """(id) => {
                      const li = document.querySelector('#co-list li.co[data-id="' + id + '"]');
                      const cb = li ? li.querySelector("input[data-used]") : null;
                      return {
                        usedLS: localStorage.getItem("nexa:codes:used"),
                        hasUsedClass: li ? li.classList.contains("is-used") : null,
                        checked: cb ? cb.checked : null,
                        kpiUnused: document.getElementById("kpi-unused").textContent.trim(),
                      };
                    }""",
                    target["id"],
                )
                record(
                    "two_click_real_clipboard",
                    clip_text == target["code"],
                    f"clipboard={clip_text!r} expected={target['code']!r}",
                    "Click Today codes tile (1) -> click [data-copy] (2) -> read navigator.clipboard.readText()",
                )
                record(
                    "copy_separated_from_used_state",
                    (after_copy["usedLS"] in (None, "{}"))
                    and after_copy["hasUsedClass"] is False
                    and after_copy["checked"] is False
                    and after_copy["kpiUnused"] == f"{expected['eligible']}/{expected['eligibleTotal']}",
                    f"after_copy={after_copy}",
                    "Copying a code must NOT mark nexa:codes:used or decrement unused KPI",
                )

                # Explicit "used" toggle check
                used_cb = page.locator(f'#co-list input[data-used="{target["usedId"]}"]')
                used_cb.check()
                page.wait_for_timeout(150)
                after_used = page.evaluate(
                    """(id) => {
                      const li = document.querySelector('#co-list li.co[data-id="' + id + '"]');
                      const used = JSON.parse(localStorage.getItem("nexa:codes:used") || "{}");
                      return {
                        markedInLS: used[id] === true,
                        hasUsedClass: li ? li.classList.contains("is-used") : null,
                        kpiUnused: document.getElementById("kpi-unused").textContent.trim(),
                      };
                    }""",
                    target["usedId"],
                )
                dec_expected = f"{expected['eligible'] - 1}/{expected['eligibleTotal']}"
                record(
                    "explicit_used_updates_state_and_kpi",
                    after_used["markedInLS"] is True
                    and after_used["hasUsedClass"] is True
                    and after_used["kpiUnused"] == dec_expected,
                    f"after_used={after_used} expected_kpi={dec_expected}",
                    "Check input[data-used] -> verify localStorage, .is-used class, and KPI decrement",
                )

                # 4. Reload /codes/#today-* -> preserves scope AND used state
                page.reload(wait_until="networkidle")
                page.wait_for_selector("#kpi-unused")
                after_reload = page.evaluate(
                    """(id) => {
                      const li = document.querySelector('#co-list li.co[data-id="' + id + '"]');
                      const cb = li ? li.querySelector("input[data-used]") : null;
                      return {
                        hash: window.location.hash,
                        allPressed: document.querySelector('#chips-active [data-game="all"]').getAttribute("aria-pressed"),
                        favPressed: document.querySelector('#chips-active [data-fav-filter="1"]').getAttribute("aria-pressed"),
                        checked: cb ? cb.checked : null,
                        kpiUnused: document.getElementById("kpi-unused").textContent.trim(),
                      };
                    }""",
                    target["usedId"],
                )
                record(
                    "reload_preserves_scope_and_used",
                    after_reload["hash"] == scenario["expected_hash"]
                    and after_reload["allPressed"] == "true"
                    and after_reload["favPressed"] == ("true" if scenario["expected_favs_only"] else "false")
                    and after_reload["checked"] is True
                    and after_reload["kpiUnused"] == dec_expected,
                    f"after_reload={after_reload}",
                    "Reload /codes/#today-* -> verify scope and used checkbox persist",
                )

        # 5. Back navigation to /ko/ -> Today tile reflects updated unused count (or missing for ARC)
        page.go_back(wait_until="domcontentloaded")
        page.wait_for_selector('[data-today-tile="codes"]')
        page.wait_for_timeout(250)
        back_tile = page.evaluate(
            """() => {
              const tile = document.querySelector('[data-today-tile="codes"]');
              const val = document.querySelector('[data-today-value="codes"]');
              return {
                path: window.location.pathname,
                state: tile ? tile.getAttribute("data-today-state") : "",
                classes: tile ? tile.className : "",
                text: val ? val.textContent.trim() : "",
              };
            }"""
        )
        if scenario["supported"] and expected["eligible"] > 0:
            exp_after_back = expected["eligible"] - 1
            exp_back_state = "active" if exp_after_back > 0 else "zero"
            record(
                "back_nav_home_reflects_used_count",
                back_tile["path"].endswith("/ko/")
                and back_tile["text"] == str(exp_after_back)
                and back_tile["state"] == exp_back_state,
                f"back_tile={back_tile} expected={exp_after_back}/{exp_back_state}",
                "Navigate Back from /codes/ to /ko/ -> Today tile must show decremented count",
            )
        elif not scenario["supported"]:
            record(
                "back_nav_home_keeps_missing",
                back_tile["path"].endswith("/ko/")
                and back_tile["state"] == "missing"
                and "is-missing" in back_tile["classes"],
                f"back_tile={back_tile}",
                "Navigate Back from /codes/ to /ko/ with ARC -> Today tile must remain missing",
            )

        # 6. Plain URL direct re-entry (/codes/ without #today-*) restores pre-saved filter
        page.goto(base_url + "/codes/", wait_until="networkidle")
        page.wait_for_selector("#chips-active")
        direct_state = page.evaluate(
            """(preGame) => ({
              hash: window.location.hash,
              savedGamePressed: (document.querySelector('#chips-active [data-game="' + preGame + '"]') || {}).getAttribute
                ? document.querySelector('#chips-active [data-game="' + preGame + '"]').getAttribute("aria-pressed")
                : null,
              favPressed: document.querySelector('#chips-active [data-fav-filter="1"]').getAttribute("aria-pressed"),
            })""",
            scenario["pre_saved_game"],
        )
        record(
            "plain_url_restores_saved_filter",
            direct_state["savedGamePressed"] == "true"
            and direct_state["favPressed"] == ("true" if scenario["pre_saved_fav"] == "1" else "false"),
            f"direct_state={direct_state} expected_game={scenario['pre_saved_game']} expected_fav={scenario['pre_saved_fav']}",
            "Re-enter /codes/ directly (no #today-*) -> previously saved filter must be restored",
        )

        # 7. All-used vs unsupported distinction (run on genshin scenario)
        if scenario["id"] == "genshin" and expected["eligibleIds"]:
            all_used_map = {cid: True for cid in expected["eligibleIds"]}
            page.evaluate(
                "(used) => localStorage.setItem('nexa:codes:used', JSON.stringify(used))",
                all_used_map,
            )
            page.goto(base_url + "/ko/", wait_until="networkidle")
            page.wait_for_selector('[data-today-tile="codes"]')
            all_used_home = page.evaluate(
                """() => {
                  const tile = document.querySelector('[data-today-tile="codes"]');
                  const val = document.querySelector('[data-today-value="codes"]');
                  return {
                    state: tile ? tile.getAttribute("data-today-state") : "",
                    classes: tile ? tile.className : "",
                    text: val ? val.textContent.trim() : "",
                  };
                }"""
            )
            record(
                "all_used_home_shows_zero_not_missing",
                all_used_home["state"] == "zero"
                and all_used_home["text"] == "0"
                and "is-empty" in all_used_home["classes"]
                and "is-missing" not in all_used_home["classes"],
                f"all_used_home={all_used_home}",
                "Mark all Genshin official codes used -> /ko/ Today tile must be state='zero', text='0', NOT 'missing'",
            )

            page.locator('[data-today-tile="codes"]').click()
            page.wait_for_url("**/codes/#today-favs")
            page.wait_for_selector("#kpi-unused")
            all_used_codes = page.evaluate(
                """() => ({
                  kpiUnused: document.getElementById("kpi-unused").textContent.trim(),
                  emptyHidden: document.getElementById("co-empty").hidden,
                  emptyText: document.getElementById("co-empty").textContent.trim(),
                })"""
            )
            record(
                "all_used_codes_distinct_from_unsupported",
                all_used_codes["kpiUnused"] == f"0/{expected['eligibleTotal']}"
                and expected["eligibleTotal"] > 0
                and "쿠폰 정보를 제공하는 게임이 없어요" not in all_used_codes["emptyText"],
                f"all_used_codes={all_used_codes} expected_unused=0/{expected['eligibleTotal']}",
                "All-used Genshin on /codes/#today-favs must show 0/N (N>0) and NOT unsupported-game empty message",
            )

        record("no_page_errors", len(page_errors) == 0, f"page_errors={page_errors}")
        record("no_console_errors", len(console_errors) == 0, f"console_errors={console_errors}")
    finally:
        ctx.close()

    failed = [c for c in checks if not c["ok"]]
    return {
        "viewport": vp_name,
        "scenario": scenario["id"],
        "label": scenario["label"],
        "passed": len(failed) == 0,
        "checks_total": len(checks),
        "checks_failed": len(failed),
        "failures": failed,
        "checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="027-C Home -> Code Center Playwright E2E")
    parser.add_argument("--skip-build", action="store_true", help="Skip python3 scripts/build.py --clean")
    parser.add_argument("--port", type=int, default=0, help="Local HTTP port (0 = ephemeral free port)")
    parser.add_argument("--json", action="store_true", help="Emit full JSON report to stdout")
    args = parser.parse_args()

    if not args.skip_build:
        run_clean_build()

    if not (DIST / "ko" / "index.html").exists() or not (DIST / "codes" / "index.html").exists():
        print("[027-C] ERROR: dist/ko/index.html or dist/codes/index.html missing. Run without --skip-build.", file=sys.stderr)
        return 2

    server, base_url = start_server(DIST, args.port)
    all_results: list[dict[str, Any]] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                for vp_name, viewport in VIEWPORTS:
                    for scenario in SCENARIOS:
                        res = run_scenario(browser, base_url, vp_name, viewport, scenario)
                        all_results.append(res)
            finally:
                browser.close()
    finally:
        server.shutdown()

    total_runs = len(all_results)
    failed_runs = [r for r in all_results if not r["passed"]]
    total_checks = sum(r["checks_total"] for r in all_results)
    total_failed_checks = sum(r["checks_failed"] for r in all_results)

    if args.json:
        print(
            json.dumps(
                {
                    "summary": {
                        "runs_total": total_runs,
                        "runs_failed": len(failed_runs),
                        "checks_total": total_checks,
                        "checks_failed": total_failed_checks,
                    },
                    "results": all_results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for r in all_results:
            status = "PASS" if r["passed"] else "FAIL"
            print(f"[027-C] {status} | {r['viewport']} | {r['scenario']} ({r['label']}) — {r['checks_total'] - r['checks_failed']}/{r['checks_total']}")
            for f in r["failures"]:
                print(f"  FAIL: {f['check']} — {f.get('detail', '')}")
                if f.get("repro"):
                    print(f"  REPRO: {f['repro']}")
        print(
            f"[027-C] SUMMARY: {total_runs - len(failed_runs)}/{total_runs} contexts passed, "
            f"{total_checks - total_failed_checks}/{total_checks} assertions passed"
        )

    return 0 if not failed_runs else 1


if __name__ == "__main__":
    raise SystemExit(main())
