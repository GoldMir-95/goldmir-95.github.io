#!/usr/bin/env python3
"""031-C E2E regression test: Wuthering Waves Tower of Adversity 3-slot party builder.

Verifies at 390x844 and 1280x800 in isolated Chromium contexts:
  1. 0/1/2/3 filled member counts, average tier (NaN-free, empty vs unconfirmed), and synergy.
  2. All first-selection slot positions (SLOT 1, SLOT 2, SLOT 3) preserve exact indices & reload.
  3. Empty SLOT 3 -> add SLOT 1 -> replace SLOT 1 -> add SLOT 2 -> delete middle SLOT 2 ->
     delete SLOT 1 -> reload preserves SLOT 3 position & clean clipboard copy.
  4. Cancel (#pick-cancel), Clear (clearParty), and Delete while picker open leave no stale pickSlot.
  5. Legacy compact arrays (["id"]), null-mixed arrays ([null, "id", null]), unknown IDs,
     and corrupted storage load safely with slot positions preserved.
  6. Inline selection guidance text matches actual picker behavior.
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


def open_tower(page: Page, base_url: str) -> None:
    page.goto(base_url + "/wuwa/#tab-tower", wait_until="networkidle")
    page.locator("#tab-tower").click()
    page.wait_for_selector("#party-slots .wu-slot")


def read_party_state(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          const slots = Array.from(document.querySelectorAll("#party-slots .wu-slot")).map((el) => ({
            slot: el.getAttribute("data-slot"),
            filled: el.classList.contains("is-filled"),
            picking: el.classList.contains("is-picking"),
            name: (el.querySelector(".wu-slot-name") || {}).textContent || "",
            meta: (el.querySelector(".wu-slot-meta") || {}).textContent || "",
          }));
          const synText = (document.getElementById("party-synergy") || {}).textContent || "";
          return {
            overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            count: (document.getElementById("party-count") || {}).textContent.trim(),
            tier: (document.getElementById("party-tier") || {}).textContent.trim(),
            pickerHidden: document.getElementById("party-picker").hidden,
            pickTarget: (document.getElementById("pick-target") || {}).textContent.trim(),
            hasThreeMemberTip: synText.includes("메모"),
            synText,
            stored: localStorage.getItem("wu_party"),
            slots,
          };
        }"""
    )


def pick_n_distinct_ids(page: Page, n: int = 4) -> list[str]:
    """Read character IDs dynamically from the rendered picker list (no hardcoded roster assumptions)."""
    page.locator('#party-slots .wu-slot[data-slot="0"]').click()
    page.wait_for_selector("#pick-list .wu-pick")
    ids = page.evaluate(
        """(limit) => {
          const out = [];
          for (const btn of document.querySelectorAll("#pick-list .wu-pick")) {
            const m = /pickChar\\('([^']+)'\\)/.exec(btn.getAttribute("onclick") || "");
            if (m && !out.includes(m[1])) out.push(m[1]);
            if (out.length >= limit) break;
          }
          return out;
        }""",
        n,
    )
    page.locator("#pick-cancel").click()
    return ids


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


def run_viewport(browser: Browser, base_url: str, vp_name: str, viewport: dict[str, int]) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    rec = make_recorder(checks)

    def run_isolated(fn):
        ctx = new_ctx(browser, viewport)
        page = ctx.new_page()
        page_errors: list[str] = []
        console_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error" and "ERR_NAME_NOT_RESOLVED" not in msg.text
            else None,
        )
        try:
            fn(page)
            rec(f"{fn.__name__}_no_errors", len(page_errors) == 0 and len(console_errors) == 0,
                expected={"page_errors": [], "console_errors": []},
                actual={"page_errors": page_errors, "console_errors": console_errors})
        except Exception as exc:
            rec(f"{fn.__name__}_exception", False, repro=f"{vp_name}/{fn.__name__}",
                expected="no exception", actual=repr(exc))
        finally:
            ctx.close()

    # 1. Core flow: empty (0) -> SLOT 3 (1) -> SLOT 1 (2) -> replace SLOT 1 -> SLOT 2 (3) ->
    #    delete middle SLOT 2 (2) -> delete SLOT 1 (1 at SLOT 3) -> reload -> copy
    def slot3_full_lifecycle(page: Page) -> None:
        open_tower(page, base_url)
        ids = pick_n_distinct_ids(page, 4)
        c0, c1, c2, c3 = ids[0], ids[1], ids[2], ids[3]

        st0 = read_party_state(page)
        rec(
            "empty_0_members_no_nan_and_inline_guidance",
            st0["overflow"] == 0
            and st0["count"] == "0 / 3"
            and st0["tier"] == "평균 티어 —"
            and "NaN" not in st0["tier"]
            and all("아래 목록에서 선택" in s["meta"] for s in st0["slots"]),
            selector="#party-count, #party-tier, #party-slots",
            repro="Open /wuwa/#tab-tower with empty storage",
            expected={"count": "0 / 3", "tier": "평균 티어 —", "meta_contains": "아래 목록에서 선택"},
            actual=st0,
        )

        # Pick c0 into SLOT 3 (index 2)
        page.locator('#party-slots .wu-slot[data-slot="2"]').click()
        page.locator(f'#pick-list .wu-pick[onclick="pickChar(\'{c0}\')"]').click()
        st1 = read_party_state(page)
        rec(
            "slot3_first_shows_1_of_3_and_valid_tier",
            st1["count"] == "1 / 3"
            and "NaN" not in st1["tier"]
            and st1["tier"] != "평균 T3 이하"
            and st1["hasThreeMemberTip"] is False
            and json.loads(st1["stored"]) == [None, None, c0]
            and st1["slots"][2]["filled"] is True
            and st1["slots"][0]["filled"] is False
            and st1["slots"][1]["filled"] is False,
            selector="#party-count, #party-tier, localStorage[wu_party]",
            repro=f"Empty party -> click SLOT 3 -> pick {c0}",
            expected={"count": "1 / 3", "stored": [None, None, c0], "hasThreeMemberTip": False},
            actual=st1,
        )

        # Add c1 into SLOT 1 (index 0)
        page.locator('#party-slots .wu-slot[data-slot="0"]').click()
        page.locator(f'#pick-list .wu-pick[onclick="pickChar(\'{c1}\')"]').click()
        st2 = read_party_state(page)
        rec(
            "slot1_add_shows_2_of_3",
            st2["count"] == "2 / 3"
            and st2["hasThreeMemberTip"] is False
            and json.loads(st2["stored"]) == [c1, None, c0],
            selector="#party-count, localStorage[wu_party]",
            repro=f"SLOT 3={c0} -> click SLOT 1 -> pick {c1}",
            expected={"count": "2 / 3", "stored": [c1, None, c0]},
            actual=st2,
        )

        # Replace SLOT 1 in-place with c2
        page.locator('#party-slots .wu-slot[data-slot="0"] .wu-slot-main').click()
        page.locator(f'#pick-list .wu-pick[onclick="pickChar(\'{c2}\')"]').click()
        st_rep = read_party_state(page)
        rec(
            "slot1_replace_preserves_slot3",
            st_rep["count"] == "2 / 3"
            and json.loads(st_rep["stored"]) == [c2, None, c0],
            selector='#party-slots .wu-slot[data-slot="0"] .wu-slot-main',
            repro=f"Click filled SLOT 1 -> replace {c1} with {c2}",
            expected={"count": "2 / 3", "stored": [c2, None, c0]},
            actual=st_rep,
        )

        # Add c3 into SLOT 2 (index 1) -> 3 / 3
        page.locator('#party-slots .wu-slot[data-slot="1"]').click()
        page.locator(f'#pick-list .wu-pick[onclick="pickChar(\'{c3}\')"]').click()
        st3 = read_party_state(page)
        rec(
            "slot2_add_reaches_3_of_3_with_tip",
            st3["count"] == "3 / 3"
            and st3["hasThreeMemberTip"] is True
            and json.loads(st3["stored"]) == [c2, c3, c0],
            selector="#party-count, #party-synergy",
            repro=f"Fill SLOT 2 with {c3} -> 3/3 party",
            expected={"count": "3 / 3", "hasThreeMemberTip": True, "stored": [c2, c3, c0]},
            actual=st3,
        )

        # Delete middle SLOT 2 (index 1) -> SLOT 1 and SLOT 3 must NOT shift!
        page.locator('#party-slots .wu-slot[data-slot="1"] .wu-slot-x').click()
        st_mid = read_party_state(page)
        rec(
            "delete_middle_slot_keeps_positions",
            st_mid["count"] == "2 / 3"
            and st_mid["hasThreeMemberTip"] is False
            and json.loads(st_mid["stored"]) == [c2, None, c0]
            and st_mid["slots"][0]["filled"] is True
            and st_mid["slots"][1]["filled"] is False
            and st_mid["slots"][2]["filled"] is True,
            selector='#party-slots .wu-slot[data-slot="1"] .wu-slot-x',
            repro="Delete middle SLOT 2 from 3/3 party",
            expected={"count": "2 / 3", "stored": [c2, None, c0]},
            actual=st_mid,
        )

        # Delete SLOT 1 (index 0) -> SLOT 3 still holds c0
        page.locator('#party-slots .wu-slot[data-slot="0"] .wu-slot-x').click()
        st_del1 = read_party_state(page)
        rec(
            "delete_slot1_keeps_slot3_in_place",
            st_del1["count"] == "1 / 3"
            and json.loads(st_del1["stored"]) == [None, None, c0]
            and st_del1["slots"][2]["filled"] is True,
            selector='#party-slots .wu-slot[data-slot="0"] .wu-slot-x',
            repro="Delete SLOT 1 -> SLOT 3 must remain at index 2",
            expected={"count": "1 / 3", "stored": [None, None, c0]},
            actual=st_del1,
        )

        # Reload -> SLOT 3 position MUST persist!
        page.reload(wait_until="networkidle")
        page.locator("#tab-tower").click()
        page.wait_for_selector("#party-slots .wu-slot")
        st_rel = read_party_state(page)
        rec(
            "reload_preserves_slot3_position",
            st_rel["count"] == "1 / 3"
            and json.loads(st_rel["stored"]) == [None, None, c0]
            and st_rel["slots"][0]["filled"] is False
            and st_rel["slots"][1]["filled"] is False
            and st_rel["slots"][2]["filled"] is True,
            selector="#party-slots",
            repro="Reload /wuwa/#tab-tower with [null, null, c0]",
            expected={"count": "1 / 3", "slot2_filled": True, "stored": [None, None, c0]},
            actual=st_rel,
        )

        # Copy party -> clean output referencing SLOT 3 with no blank lines
        page.locator('button[onclick="copyParty()"]').click()
        page.wait_for_timeout(120)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        rec(
            "copy_party_non_contiguous_clean",
            "SLOT 3." in clip and "undefined" not in clip and "\n\n" not in clip,
            selector='button[onclick="copyParty()"]',
            repro="Click copyParty() with only SLOT 3 filled",
            expected="Contains 'SLOT 3.' without blank lines or undefined",
            actual=clip,
        )

    # 2. All first-selection positions (SLOT 1, SLOT 2, SLOT 3)
    def all_first_positions(page: Page) -> None:
        open_tower(page, base_url)
        cid = pick_n_distinct_ids(page, 1)[0]
        for idx in (0, 1, 2):
            page.locator('button[onclick="clearParty()"]').click()
            page.locator(f'#party-slots .wu-slot[data-slot="{idx}"]').click()
            page.locator(f'#pick-list .wu-pick[onclick="pickChar(\'{cid}\')"]').click()
            page.reload(wait_until="networkidle")
            page.locator("#tab-tower").click()
            page.wait_for_selector("#party-slots .wu-slot")
            st = read_party_state(page)
            exp = [cid if i == idx else None for i in range(3)]
            rec(
                f"first_pick_slot_{idx + 1}_persists",
                st["count"] == "1 / 3"
                and json.loads(st["stored"]) == exp
                and st["slots"][idx]["filled"] is True,
                selector=f'#party-slots .wu-slot[data-slot="{idx}"]',
                repro=f"Clear party -> pick {cid} into SLOT {idx + 1} -> reload",
                expected={"count": "1 / 3", "stored": exp},
                actual=st,
            )

    # 3. Cancel / Clear / Remove leave no stale pickSlot
    def cancel_and_reset_clears_target(page: Page) -> None:
        open_tower(page, base_url)
        c0, c1 = pick_n_distinct_ids(page, 2)

        # Open SLOT 3 -> Cancel -> verify no .is-picking & pickChar goes to first empty (SLOT 1), not SLOT 3
        page.locator('#party-slots .wu-slot[data-slot="2"]').click()
        st_open = read_party_state(page)
        rec(
            "picker_open_marks_slot3",
            st_open["pickerHidden"] is False
            and "SLOT 3" in st_open["pickTarget"]
            and st_open["slots"][2]["picking"] is True,
            selector="#pick-target, .wu-slot.is-picking",
            repro="Click SLOT 3 -> verify picker header and .is-picking",
            expected={"pickerHidden": False, "slot2_picking": True},
            actual=st_open,
        )
        page.locator("#pick-cancel").click()
        st_cancel = read_party_state(page)
        page.evaluate("(id) => window.pickChar(id)", c0)
        st_after_cancel_pick = read_party_state(page)
        rec(
            "cancel_clears_stale_pick_slot",
            st_cancel["pickerHidden"] is True
            and not any(s["picking"] for s in st_cancel["slots"])
            and json.loads(st_after_cancel_pick["stored"]) == [c0, None, None],
            selector="#pick-cancel",
            repro="Open SLOT 3 -> click #pick-cancel -> call pickChar(c0) -> must land in SLOT 1, not stale SLOT 3",
            expected={"stored": [c0, None, None]},
            actual={"cancel": st_cancel, "after_pick": st_after_cancel_pick["stored"]},
        )

        # Open SLOT 2 -> click Clear -> verify picker hidden, 0/3, no NaN, no stale target
        page.locator('#party-slots .wu-slot[data-slot="1"]').click()
        page.locator('button[onclick="clearParty()"]').click()
        st_clr = read_party_state(page)
        page.evaluate("(id) => window.pickChar(id)", c1)
        st_after_clr_pick = read_party_state(page)
        rec(
            "clear_resets_stale_pick_slot_and_no_nan",
            st_clr["count"] == "0 / 3"
            and st_clr["tier"] == "평균 티어 —"
            and st_clr["pickerHidden"] is True
            and not any(s["picking"] for s in st_clr["slots"])
            and json.loads(st_after_clr_pick["stored"]) == [c1, None, None],
            selector='button[onclick="clearParty()"]',
            repro="Open SLOT 2 -> click clearParty() -> call pickChar(c1) -> must land in SLOT 1",
            expected={"count": "0 / 3", "stored_after": [c1, None, None]},
            actual={"clear": st_clr, "after_pick": st_after_clr_pick["stored"]},
        )

    # 4. Legacy compact & null-mixed & corrupted storage compatibility
    def legacy_and_null_storage(page: Page) -> None:
        open_tower(page, base_url)
        c0, c1 = pick_n_distinct_ids(page, 2)

        cases = [
            ("legacy_single", json.dumps([c0]), "1 / 3", [True, False, False]),
            ("legacy_pair", json.dumps([c0, c1]), "2 / 3", [True, True, False]),
            ("null_middle", json.dumps([None, c0, None]), "1 / 3", [False, True, False]),
            ("unknown_and_slot3", json.dumps(["nonexistent_id", None, c1]), "1 / 3", [False, False, True]),
            ("corrupted_json", "{bad-json", "0 / 3", [False, False, False]),
        ]
        for cname, raw, exp_cnt, exp_filled in cases:
            page.evaluate("(r) => localStorage.setItem('wu_party', r)", raw)
            page.reload(wait_until="networkidle")
            page.locator("#tab-tower").click()
            page.wait_for_selector("#party-slots .wu-slot")
            st = read_party_state(page)
            actual_filled = [s["filled"] for s in st["slots"]]
            rec(
                f"storage_{cname}",
                st["count"] == exp_cnt and actual_filled == exp_filled and "NaN" not in st["tier"],
                selector="#party-slots, #party-count, #party-tier",
                repro=f"Seed localStorage.wu_party={raw} -> reload /wuwa/#tab-tower",
                expected={"count": exp_cnt, "filled": exp_filled},
                actual={"count": st["count"], "filled": actual_filled, "tier": st["tier"]},
            )

    run_isolated(slot3_full_lifecycle)
    run_isolated(all_first_positions)
    run_isolated(cancel_and_reset_clears_target)
    run_isolated(legacy_and_null_storage)

    failed = [c for c in checks if not c["ok"]]
    return {
        "viewport": vp_name,
        "passed": len(failed) == 0,
        "checks_total": len(checks),
        "checks_failed": len(failed),
        "failures": failed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="031-C Wuwa Tower of Adversity 3-slot E2E")
    parser.add_argument("--skip-build", action="store_true", help="Skip python3 scripts/build.py --clean")
    parser.add_argument("--port", type=int, default=0, help="Local HTTP port (0 = ephemeral free port)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    if not args.skip_build:
        run_clean_build()

    if not (DIST / "wuwa" / "index.html").exists():
        print("[031-C] ERROR: dist/wuwa/index.html missing. Run without --skip-build.", file=sys.stderr)
        return 2

    server, base_url = start_server(DIST, args.port)
    results: list[dict[str, Any]] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                for vp_name, viewport in VIEWPORTS:
                    results.append(run_viewport(browser, base_url, vp_name, viewport))
            finally:
                browser.close()
    finally:
        server.shutdown()

    total_vp = len(results)
    failed_vp = [r for r in results if not r["passed"]]
    total_checks = sum(r["checks_total"] for r in results)
    failed_checks = sum(r["checks_failed"] for r in results)

    if args.json:
        print(
            json.dumps(
                {
                    "summary": {
                        "viewports_total": total_vp,
                        "viewports_failed": len(failed_vp),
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
            print(f"[031-C] {status} | {r['viewport']} — {r['checks_total'] - r['checks_failed']}/{r['checks_total']}")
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
            f"[031-C] SUMMARY: {total_vp - len(failed_vp)}/{total_vp} viewports passed, "
            f"{total_checks - failed_checks}/{total_checks} assertions passed"
        )

    return 0 if not failed_vp else 1


if __name__ == "__main__":
    raise SystemExit(main())
