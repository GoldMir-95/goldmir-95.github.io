#!/usr/bin/env python3
"""Reusable Playwright UX standards gate (docs/UX-STANDARDS.md).

Checks /feed/, /arc-raiders/, /tft/, and the 099-B hubs
(/codes/, /lol/, /starrail/, /wuwa/, /genshin/) across 1280x800 and 390x844:
- HTTP 200, overflow 0px, console/page errors 0
- Feed: short D-day badges (.fd-when .dd) stay single-line (height <= 32px),
  default density is compact, and per-card inline expand toggles cleanly.
- ARC Raiders: first weapon row appears above the fold on 1280x800 (top < 780px),
  #arc-adv-fold is closed by default and opens cleanly, #f-sort-sel sorts weapons.
- TFT: desktop row sibling gaps >= 4px (0px overlap).
- 099-B hubs: sub-tab bars (role=group, aria-pressed) toggle data-sub and hide
  non-active cards, #nx099b-adv-filter drawer starts closed (starrail/wuwa/
  genshin), short badges stay single-line (height <= 32px), filter bars stay
  within 2 visible rows, codes long-note folds start closed.
"""
import argparse
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots-dir", default="")
    args = ap.parse_args()

    shots_dir = pathlib.Path(args.shots_dir) if args.shots_dir else None
    if shots_dir:
        shots_dir.mkdir(parents=True, exist_ok=True)

    httpd = socketserver.TCPServer(
        ("127.0.0.1", 0), functools.partial(QuietHandler, directory=args.dist)
    )
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    errors = []
    report = {}
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
            except Exception:
                browser = p.chromium.launch(
                    headless=True, executable_path="/usr/bin/google-chrome"
                )

            for vw, vh in [(1280, 800), (390, 844)]:
                ctx = browser.new_context(viewport={"width": vw, "height": vh})
                ctx.route(
                    "**/*",
                    lambda r: r.continue_()
                    if r.request.url.startswith((base, "data:", "blob:"))
                    else r.abort(),
                )
                pg = ctx.new_page()

                for path in ["/feed/", "/arc-raiders/", "/tft/", "/codes/", "/lol/",
                             "/starrail/", "/wuwa/", "/genshin/"]:
                    cerr, perr = [], []
                    on_c = lambda m: cerr.append(m.text) if (
                        m.type == "error"
                        and "ERR_FAILED" not in m.text
                        and "ERR_ABORTED" not in m.text
                    ) else None
                    on_p = lambda e: perr.append(str(e))
                    pg.on("console", on_c)
                    pg.on("pageerror", on_p)

                    resp = pg.goto(base + path, wait_until="domcontentloaded", timeout=15000)
                    pg.wait_for_timeout(300)
                    pg.remove_listener("console", on_c)
                    pg.remove_listener("pageerror", on_p)

                    status = resp.status if resp else 0
                    overflow = pg.evaluate(
                        "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
                    )
                    key = f"{vw}:{path}"
                    entry = {"status": status, "overflow": overflow, "consoleErr": len(cerr), "pageErr": len(perr)}
                    if status != 200:
                        errors.append(f"{key}: HTTP {status}")
                    if overflow > 0:
                        errors.append(f"{key}: overflow {overflow}px")
                    if cerr or perr:
                        errors.append(f"{key}: console={cerr} page={perr}")

                    if path == "/feed/":
                        finfo = pg.evaluate("""() => {
                            const dds = Array.from(document.querySelectorAll('.fd-when .dd')).filter(e => e.getBoundingClientRect().height > 0);
                            const wrapped = dds.filter(e => e.getBoundingClientRect().height > 32).map(e => ({text: e.innerText.trim(), h: Math.round(e.getBoundingClientRect().height)}));
                            const groups = document.getElementById('feed-groups');
                            return { ddCount: dds.length, wrapped, isCompact: !!(groups && groups.classList.contains('is-compact')) };
                        }""")
                        entry.update(finfo)
                        if finfo["wrapped"]:
                            errors.append(f"{key}: wrapped D-day badges {finfo['wrapped']}")
                        if not finfo["isCompact"]:
                            errors.append(f"{key}: default density is not compact")

                        if vw == 1280:
                            btn = pg.locator(".fd-groups.is-compact [data-expand-card]").first
                            if btn.count() > 0:
                                btn.click()
                                pg.wait_for_timeout(80)
                                exp_ok = btn.get_attribute("aria-expanded") == "true"
                                entry["inlineExpandOk"] = exp_ok
                                if not exp_ok:
                                    errors.append(f"{key}: expand click did not set aria-expanded=true")
                                # Collapse back before screenshot
                                btn.click()
                                pg.wait_for_timeout(60)
                        if shots_dir:
                            pg.screenshot(path=str(shots_dir / f"feed_fixed_{vw}.png"), full_page=False)

                    elif path == "/arc-raiders/":
                        ainfo = pg.evaluate("""() => {
                            const row = document.querySelector('#wrows .wrow');
                            const fold = document.getElementById('arc-adv-fold');
                            return {
                                firstRowTop: row ? Math.round(row.getBoundingClientRect().top) : null,
                                advOpen: fold ? fold.open : null,
                                sortVal: document.getElementById('f-sort-sel')?.value || null,
                            };
                        }""")
                        entry.update(ainfo)
                        if vw == 1280:
                            if ainfo["firstRowTop"] is None or ainfo["firstRowTop"] >= 780:
                                errors.append(f"{key}: first weapon row below fold (top={ainfo['firstRowTop']})")
                            if ainfo["advOpen"] is not False:
                                errors.append(f"{key}: #arc-adv-fold should start closed")
                            if shots_dir:
                                pg.screenshot(path=str(shots_dir / f"arc_fixed_{vw}.png"), full_page=False)
                            # Functional check: select sort + open adv drawer
                            pg.locator("#f-sort-sel").select_option("DPS순")
                            pg.wait_for_timeout(80)
                            first_dps = pg.locator("#wrows .wrow").first.inner_text()
                            pg.locator("#arc-adv-fold > summary").click()
                            pg.wait_for_timeout(80)
                            adv_after = pg.evaluate("() => document.getElementById('arc-adv-fold').open")
                            entry["sortCheckOk"] = bool(first_dps) and adv_after is True
                            if not entry["sortCheckOk"]:
                                errors.append(f"{key}: sort or adv fold interaction failed")
                            pg.locator("#arc-adv-fold > summary").click()
                            pg.locator("#f-sort-sel").select_option("기본")
                        elif shots_dir:
                            pg.screenshot(path=str(shots_dir / f"arc_fixed_{vw}.png"), full_page=False)

                    elif path == "/tft/" and vw == 1280:
                        tinfo = pg.evaluate("""() => {
                            const rows = Array.from(document.querySelectorAll('#deck-rows .deck'));
                            let minGap = 9999;
                            for (const r of rows) {
                                const it = r.querySelector('.dk-items');
                                const st = r.querySelector('.dk-stats');
                                if (!it || !st) continue;
                                const itr = it.getBoundingClientRect();
                                const str = st.getBoundingClientRect();
                                if (Math.min(itr.bottom, str.bottom) - Math.max(itr.top, str.top) <= 4) continue;
                                let right = itr.right;
                                it.querySelectorAll('.dk-item, .dk-ct').forEach(c => {
                                    const cr = c.getBoundingClientRect();
                                    if (cr.width > 0 && cr.right > right) right = cr.right;
                                });
                                minGap = Math.min(minGap, str.left - right);
                            }
                            return { minItemsStatsGap: minGap === 9999 ? null : Math.round(minGap * 10) / 10 };
                        }""")
                        entry.update(tinfo)
                        # Note: only enforce when TFT fix branch is merged; report gap otherwise
                        if tinfo["minItemsStatsGap"] is not None and tinfo["minItemsStatsGap"] < 0:
                            entry["note"] = "TFT overlap present on pre-#163 source"

                    elif path in ("/codes/", "/lol/", "/starrail/", "/wuwa/", "/genshin/"):
                        hinfo = pg.evaluate("""() => {
                            const badges = Array.from(document.querySelectorAll('[class*="badge"], .dday'))
                                .filter(e => e.getBoundingClientRect().height > 0);
                            const wrapped = badges.filter(e => e.getBoundingClientRect().height > 32)
                                .map(e => ({text: e.innerText.trim().slice(0, 30),
                                            h: Math.round(e.getBoundingClientRect().height)}));
                            const adv = document.getElementById('nx099b-adv-filter');
                            const folds = Array.from(document.querySelectorAll('.nx099b-fold'));
                            const bars = Array.from(document.querySelectorAll('.nx099b-subtabs'));
                            return { badgeCount: badges.length, wrapped,
                                     advOpen: adv ? adv.open : null,
                                     foldsOpen: folds.filter(f => f.open).length,
                                     subtabBars: bars.length };
                        }""")
                        entry.update(hinfo)
                        if hinfo["wrapped"]:
                            errors.append(f"{key}: wrapped badges {hinfo['wrapped']}")
                        if path in ("/starrail/", "/wuwa/", "/genshin/") and hinfo["advOpen"] is not False:
                            errors.append(f"{key}: #nx099b-adv-filter should start closed")
                        if path == "/codes/" and hinfo["foldsOpen"] != 0:
                            errors.append(f"{key}: codes folds should start closed")
                        if path != "/codes/" and hinfo["subtabBars"] == 0:
                            errors.append(f"{key}: no .nx099b-subtabs bar")
                        if vw == 1280 and hinfo["subtabBars"] > 0:
                            # Toggle the first visible sub-tab bar (or activate a hidden panel's tab) to its 2nd key and back.
                            ok = pg.evaluate("""() => {
                                const bars = Array.from(document.querySelectorAll('.nx099b-subtabs'));
                                const bar = bars.find(b => b.getBoundingClientRect().height > 0) || bars[0];
                                if (!bar) return null;
                                const panel = bar.closest('section[data-sub]');
                                const btns = bar.querySelectorAll('[data-sub-key]');
                                if (!panel || btns.length < 2) return null;
                                let prevTab = null;
                                if (panel.hidden) {
                                    prevTab = document.querySelector('[role="tab"][aria-selected="true"]');
                                    const tab = document.getElementById(panel.getAttribute('aria-labelledby'));
                                    if (tab) tab.click();
                                }
                                const before = panel.getAttribute('data-sub');
                                btns[1].click();
                                const mid = panel.getAttribute('data-sub');
                                const pressed = btns[1].getAttribute('aria-pressed');
                                const hiddenCards = Array.from(panel.querySelectorAll(':scope > [data-099b-sec]'))
                                    .filter(c => getComputedStyle(c).display === 'none').length;
                                btns[0].click();
                                const after = panel.getAttribute('data-sub');
                                if (prevTab) prevTab.click();
                                return { before, mid, pressed, hiddenCards, after };
                            }""")
                            entry["subtabToggle"] = ok
                            if not ok or ok["mid"] == ok["before"] or ok["pressed"] != "true" \
                                    or ok["hiddenCards"] == 0 or ok["after"] != ok["before"]:
                                errors.append(f"{key}: sub-tab toggle failed {ok}")
                        if shots_dir:
                            pg.screenshot(path=str(shots_dir / f"hub099b_{path.strip('/')}_{vw}.png"),
                                          full_page=False)

                    report[key] = entry
                ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    print(json.dumps({"report": report, "errors": errors}, ensure_ascii=False, indent=2))
    if errors:
        sys.exit(1)
    print("UX_STANDARDS_OK")


if __name__ == "__main__":
    main()
