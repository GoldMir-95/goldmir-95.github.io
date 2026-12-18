#!/usr/bin/env python3
"""034-C Focused E2E test: Code Center full-scope usage-history reset guard.

Verifies with virtual 2-game used data (genshin + silver) under a 1-game filter (genshin):
  1. Reset button & confirmation dialog explicitly state full-scope reset across all games.
  2. Cancel button and Escape key preserve original nexa:codes:used and UI state untouched.
  3. Storage write failure shows failure notice (no false success) and preserves original state.
  4. Confirming reset clears both games' used records, persists across reload, and preserves
     other personal settings (nexa:favs:v1, nexa:codes:game, nexa:codes:fav, nexa:codes:theme).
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

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[3]
DIST = ROOT / "dist"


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
        raise RuntimeError(f"Clean build failed: {proc.stderr}")


def run_checks(browser: Browser, base_url: str, vp_name: str, viewport: dict[str, int]) -> dict[str, Any]:
    ctx = browser.new_context(viewport=viewport)
    page: Page = ctx.new_page()
    errors: list[str] = []
    checks: list[dict[str, Any]] = []

    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda m: errors.append(m.text)
        if m.type == "error" and "ERR_NAME_NOT_RESOLVED" not in m.text
        else None,
    )

    def rec(name: str, ok: bool, detail: Any = None) -> None:
        entry: dict[str, Any] = {"check": name, "ok": bool(ok)}
        if not ok and detail is not None:
            entry["detail"] = detail
        checks.append(entry)

    try:
        page.goto(base_url + "/codes/", wait_until="domcontentloaded")
        page.wait_for_function("() => Boolean(window.NEXA_CODES && window.NEXA_CODES.getEligibleCodes)")

        # Dynamically pick 1 official-active code from 2 distinct games (genshin & silver)
        two_ids = page.evaluate(
            """() => {
              const rows = window.NEXA_CODES.getEligibleCodes({}, new Date());
              const g1 = rows.find((r) => r.code.g === "genshin");
              const g2 = rows.find((r) => r.code.g === "silver");
              return [
                g1 ? g1.code.g + ":" + g1.code.code : "genshin:MOCK_G",
                g2 ? g2.code.g + ":" + g2.code.code : "silver:MOCK_S",
              ];
            }"""
        )
        initial_used = {two_ids[0]: True, two_ids[1]: True}
        initial_favs = [{"slug": "genshin", "name": "원신"}]

        # Seed 2-game used data + 1-game filter (genshin) + personal settings
        page.evaluate(
            """([used, favs]) => {
              localStorage.clear();
              localStorage.setItem("nexa:codes:used", JSON.stringify(used));
              localStorage.setItem("nexa:favs:v1", JSON.stringify(favs));
              localStorage.setItem("nexa:codes:game", "genshin");
              localStorage.setItem("nexa:codes:fav", "0");
              localStorage.setItem("nexa:codes:theme", "light");
            }""",
            [initial_used, initial_favs],
        )
        page.reload(wait_until="networkidle")
        page.wait_for_selector("#reset-used-btn")

        # 1. Button label & dialog full-scope notice under single-game filter
        btn_text = page.locator("#reset-used-btn").text_content().strip()
        page.locator("#reset-used-btn").click()
        page.wait_for_selector("#reset-dialog:not([hidden])")
        dlg_info = page.evaluate(
            """() => ({
              title: document.getElementById("reset-dialog-title").textContent.trim(),
              desc: document.getElementById("reset-dialog-desc").textContent.trim(),
              overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            })"""
        )
        rec(
            "button_and_dialog_state_full_scope",
            "전체" in btn_text
            and "전체" in dlg_info["title"]
            and "전체 게임" in dlg_info["desc"]
            and "필터" in dlg_info["desc"]
            and "2건" in dlg_info["desc"]
            and dlg_info["overflow"] == 0,
            {"btn": btn_text, "dlg": dlg_info},
        )

        # 2a. Cancel button preserves original storage & UI
        page.locator("#reset-cancel-btn").click()
        after_cancel = page.evaluate(
            """() => ({
              hidden: document.getElementById("reset-dialog").hidden,
              used: JSON.parse(localStorage.getItem("nexa:codes:used") || "{}"),
            })"""
        )
        rec(
            "cancel_preserves_original",
            after_cancel["hidden"] is True and after_cancel["used"] == initial_used,
            after_cancel,
        )

        # 2b. Escape key preserves original storage & UI
        page.locator("#reset-used-btn").click()
        page.wait_for_selector("#reset-dialog:not([hidden])")
        page.keyboard.press("Escape")
        after_esc = page.evaluate(
            """() => ({
              hidden: document.getElementById("reset-dialog").hidden,
              used: JSON.parse(localStorage.getItem("nexa:codes:used") || "{}"),
            })"""
        )
        rec(
            "escape_preserves_original",
            after_esc["hidden"] is True and after_esc["used"] == initial_used,
            after_esc,
        )

        # 3. Storage write failure: NO false success toast & original records preserved
        page.evaluate(
            """() => {
              window.__origSetItem = Storage.prototype.setItem;
              Storage.prototype.setItem = function (k, v) {
                if (k === "nexa:codes:used") throw new DOMException("blocked", "QuotaExceededError");
                return window.__origSetItem.call(this, k, v);
              };
            }"""
        )
        page.locator("#reset-used-btn").click()
        page.wait_for_selector("#reset-dialog:not([hidden])")
        page.locator("#reset-confirm-btn").click()
        page.wait_for_timeout(120)
        after_fail = page.evaluate(
            """() => {
              Storage.prototype.setItem = window.__origSetItem;
              return {
                toast: document.getElementById("toast").textContent.trim(),
                used: JSON.parse(localStorage.getItem("nexa:codes:used") || "{}"),
                railUsed: document.getElementById("rail-used").textContent.trim(),
              };
            }"""
        )
        rec(
            "storage_failure_blocks_false_success",
            "초기화하지 못했습니다" in after_fail["toast"]
            and "초기화했습니다" not in after_fail["toast"]
            and after_fail["used"] == initial_used
            and after_fail["railUsed"] != "0",
            after_fail,
        )

        # 4. Confirm reset clears both games, persists across reload, preserves personal settings
        page.locator("#reset-used-btn").click()
        page.wait_for_selector("#reset-dialog:not([hidden])")
        page.locator("#reset-confirm-btn").click()
        page.wait_for_timeout(120)
        toast_ok = page.locator("#toast").text_content().strip()

        page.reload(wait_until="networkidle")
        page.wait_for_selector("#rail-used")
        after_reload = page.evaluate(
            """() => ({
              used: JSON.parse(localStorage.getItem("nexa:codes:used") || "{}"),
              favs: JSON.parse(localStorage.getItem("nexa:favs:v1") || "[]"),
              game: localStorage.getItem("nexa:codes:game"),
              favOn: localStorage.getItem("nexa:codes:fav"),
              theme: localStorage.getItem("nexa:codes:theme"),
              railUsed: document.getElementById("rail-used").textContent.trim(),
            })"""
        )
        rec(
            "confirm_and_reload_clears_all_used_and_preserves_settings",
            "전체 게임" in toast_ok
            and "초기화했습니다" in toast_ok
            and after_reload["used"] == {}
            and after_reload["railUsed"] == "0"
            and after_reload["favs"] == initial_favs
            and after_reload["game"] == "genshin"
            and after_reload["favOn"] == "0"
            and after_reload["theme"] == "light",
            {"toast": toast_ok, "after_reload": after_reload},
        )

        rec("no_errors", len(errors) == 0, errors)
    finally:
        ctx.close()

    failed = [c for c in checks if not c["ok"]]
    return {
        "viewport": vp_name,
        "passed": len(failed) == 0,
        "checks_total": len(checks),
        "checks_failed": len(failed),
        "failures": failed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="034-C Code Center reset guard focused E2E")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()

    if not args.skip_build:
        run_clean_build()

    server, base_url = start_server(DIST, args.port)
    results = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                for vp_name, vp in [("mobile_390", {"width": 390, "height": 844}), ("desktop_1280", {"width": 1280, "height": 800})]:
                    results.append(run_checks(browser, base_url, vp_name, vp))
            finally:
                browser.close()
    finally:
        server.shutdown()

    failed_vps = [r for r in results if not r["passed"]]
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"[034-C] {status} | {r['viewport']} — {r['checks_total'] - r['checks_failed']}/{r['checks_total']}")
        for f in r["failures"]:
            print(f"  FAIL: {f['check']} — {f.get('detail')}")
    total_c = sum(r["checks_total"] for r in results)
    failed_c = sum(r["checks_failed"] for r in results)
    print(f"[034-C] SUMMARY: {len(results) - len(failed_vps)}/{len(results)} viewports passed, {total_c - failed_c}/{total_c} assertions passed")
    return 0 if not failed_vps else 1


if __name__ == "__main__":
    raise SystemExit(main())
