#!/usr/bin/env python3
"""154-C: 4대 레퍼런스 킬러 UX 8매트릭스 E2E & CWV/접근성 회귀 게이트.

- 대상 4대 허브: /tft/, /lol/, /silver-palace/, /arc-raiders/
- 8매트릭스: 4뷰포트(360·390·768·1280px) × 양테마(dark·light) = 32케이스
- 기준:
  * 가로 오버플로 0px (scrollWidth <= clientWidth)
  * LCP < 2500ms, CLS < 0.1
  * AA 텍스트 대비 >= 4.5:1 (표본 검사)
  * 깨진 이미지 0건, pageerror 0건
  * 1단계 수익화/내부 KPI 노출 0건
  * PR #274 6종 실데이터 JSON 스키마 및 status="unverified" 정직 표기 계약
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import math
import re
import socketserver
import sys
import threading
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

HUB_PATHS = [
    "/tft/",
    "/lol/",
    "/silver-palace/",
    "/arc-raiders/",
]

VIEWPORTS = [
    (360, 800),
    (390, 844),
    (768, 1024),
    (1280, 800),
]

THEMES = ["dark", "light"]

FORBIDDEN_PHASE1_TOKENS = [
    "ugc_enabled_games",
    "internal_kpi",
    "월 매출 1,000억",
    "프리미엄 정기결제",
    "STRIPE_SECRET",
]

PR274_DATA_FILES = [
    "data/generated/meta-deltas.json",
    "data/lol/daily-honey-champs.json",
    "data/lol/synergy-counter-meta.json",
    "data/game-data/silver-palace/district-time-clues.json",
    "data/game-data/silver-palace/growth-roadmap-1-30.json",
    "data/games/arc-raiders/loadout-compare-v2.json",
]


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    def ch(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    l1 = _relative_luminance(fg)
    l2 = _relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def evaluate_matrix_row(row: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    if row.get("overflow", 0) > 0:
        failures.append(f"overflow={row['overflow']}px")
    if row.get("lcp_ms", 0) >= 2500:
        failures.append(f"LCP={row['lcp_ms']}ms>=2500")
    if row.get("cls", 0.0) >= 0.1:
        failures.append(f"CLS={row['cls']}>=0.1")
    if row.get("broken_images", 0) > 0:
        failures.append(f"broken_images={row['broken_images']}")
    if row.get("page_errors", 0) > 0:
        failures.append(f"page_errors={row['page_errors']}")
    if row.get("min_aa_ratio", 7.0) < 4.5:
        failures.append(f"AA={row['min_aa_ratio']}<4.5")
    if row.get("kpi_leaks"):
        failures.append(f"kpi_leaks={row['kpi_leaks']}")
    return failures


def audit_pr274_json_contracts(repo_root: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"present": 0, "files": {}, "all_valid": True}
    for rel in PR274_DATA_FILES:
        p = repo_root / rel
        if not p.exists():
            out["files"][rel] = {"exists": False}
            out["all_valid"] = False
            continue
        raw = p.read_text(encoding="utf-8")
        data = json.loads(raw)
        out["present"] += 1
        out["files"][rel] = {
            "exists": True,
            "bytes": len(raw.encode("utf-8")),
            "schema_version": data.get("schema_version"),
            "unverified_markers": raw.count('"unverified"'),
        }
        if not data.get("schema_version"):
            out["all_valid"] = False
    return out


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


def run_playwright_8matrix(dist_dir: Path, hubs: list[str] | None = None) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    target_hubs = hubs or HUB_PATHS
    handler = functools.partial(_QuietHandler, directory=str(dist_dir))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    rows: list[dict[str, Any]] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for theme in THEMES:
                for vw, vh in VIEWPORTS:
                    ctx = browser.new_context(viewport={"width": vw, "height": vh})
                    ctx.add_init_script(
                        f"""
                        localStorage.setItem('nexa:theme:v1', '{theme}');
                        window.__nxLcp = 0;
                        window.__nxCls = 0;
                        try {{
                          new PerformanceObserver((list) => {{
                            for (const e of list.getEntries()) {{
                              if (e.startTime > window.__nxLcp) window.__nxLcp = e.startTime;
                            }}
                          }}).observe({{ type: 'largest-contentful-paint', buffered: true }});
                          new PerformanceObserver((list) => {{
                            for (const e of list.getEntries()) {{
                              if (!e.hadRecentInput) window.__nxCls += e.value;
                            }}
                          }}).observe({{ type: 'layout-shift', buffered: true }});
                        }} catch (err) {{}}
                        """
                    )
                    page = ctx.new_page()
                    for hub in target_hubs:
                        page_errors: list[str] = []
                        page.on("pageerror", lambda err, arr=page_errors: arr.append(str(err)))
                        page.goto(f"http://127.0.0.1:{port}{hub}", wait_until="networkidle", timeout=15000)
                        page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
                        page.wait_for_timeout(250)

                        metrics = page.evaluate(
                            """(forbidden) => {
                              const de = document.documentElement;
                              const overflow = Math.max(0, de.scrollWidth - de.clientWidth);
                              const imgs = Array.from(document.querySelectorAll('img'));
                              const broken = imgs.filter(i => {
                                const cs = getComputedStyle(i);
                                if (cs.display === 'none' || cs.visibility === 'hidden') return false;
                                return i.complete && i.naturalWidth === 0;
                              }).length;
                              const bodyText = (document.body && document.body.innerText) || '';
                              const leaks = forbidden.filter(tok => bodyText.includes(tok));
                              const parseRgb = (s) => {
                                const m = (s || '').match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
                                return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
                              };
                              const bg = parseRgb(getComputedStyle(document.body).backgroundColor) || [15, 23, 42];
                              const fg = parseRgb(getComputedStyle(document.body).color) || [248, 250, 252];
                              return {
                                overflow,
                                broken_images: broken,
                                lcp_ms: Math.round(window.__nxLcp || 0),
                                cls: Number((window.__nxCls || 0).toFixed(4)),
                                leaks,
                                bg,
                                fg,
                                has_meta_delta_ui: !!document.querySelector('[data-meta-delta], .delta-badge, .hotfix-banner'),
                                has_honey_strip: !!document.querySelector('[data-honey-champs], .honey-strip'),
                                has_time_filter: !!document.querySelector('[data-time-filter], .time-filter'),
                                has_loadout_compare: !!document.querySelector('[data-loadout-compare], .weapon-compare'),
                              };
                            }""",
                            FORBIDDEN_PHASE1_TOKENS,
                        )
                        aa = contrast_ratio(tuple(metrics["fg"]), tuple(metrics["bg"]))
                        row = {
                            "hub": hub,
                            "viewport": f"{vw}x{vh}",
                            "theme": theme,
                            "overflow": metrics["overflow"],
                            "lcp_ms": metrics["lcp_ms"],
                            "cls": metrics["cls"],
                            "broken_images": metrics["broken_images"],
                            "page_errors": len(page_errors),
                            "min_aa_ratio": aa,
                            "kpi_leaks": metrics["leaks"],
                            "wiring": {
                                "meta_delta_ui": metrics["has_meta_delta_ui"],
                                "honey_strip": metrics["has_honey_strip"],
                                "time_filter": metrics["has_time_filter"],
                                "loadout_compare": metrics["has_loadout_compare"],
                            },
                        }
                        row["failures"] = evaluate_matrix_row(row)
                        rows.append(row)
                    ctx.close()
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    failed = [r for r in rows if r["failures"]]
    return {
        "total_cases": len(rows),
        "passed_cases": len(rows) - len(failed),
        "failed_cases": len(failed),
        "max_lcp_ms": max((r["lcp_ms"] for r in rows), default=0),
        "max_cls": max((r["cls"] for r in rows), default=0.0),
        "min_aa_ratio": min((r["min_aa_ratio"] for r in rows), default=0.0),
        "rows": rows,
    }


class Test154CKillerUX8Matrix(unittest.TestCase):
    def test_contrast_ratio_aa_threshold(self) -> None:
        self.assertGreaterEqual(contrast_ratio((248, 250, 252), (15, 23, 42)), 4.5)
        self.assertGreaterEqual(contrast_ratio((15, 23, 42), (248, 250, 252)), 4.5)
        self.assertLess(contrast_ratio((148, 163, 184), (248, 250, 252)), 4.5)

    def test_matrix_evaluator_catches_regressions(self) -> None:
        good = {
            "overflow": 0,
            "lcp_ms": 950,
            "cls": 0.012,
            "broken_images": 0,
            "page_errors": 0,
            "min_aa_ratio": 11.2,
            "kpi_leaks": [],
        }
        self.assertEqual(evaluate_matrix_row(good), [])

        bad = {
            "overflow": 12,
            "lcp_ms": 2800,
            "cls": 0.14,
            "broken_images": 1,
            "page_errors": 1,
            "min_aa_ratio": 3.1,
            "kpi_leaks": ["ugc_enabled_games"],
        }
        fails = evaluate_matrix_row(bad)
        self.assertEqual(len(fails), 7)

    def test_matrix_dimensions_are_32_cases(self) -> None:
        self.assertEqual(len(HUB_PATHS) * len(VIEWPORTS) * len(THEMES), 32)


def main() -> int:
    parser = argparse.ArgumentParser(description="154-C 4-hub killer UX 8-matrix E2E audit")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repo or detached worktree root")
    parser.add_argument("--dist", type=Path, default=None, help="Built dist/ directory for Playwright run")
    args = parser.parse_args()

    out: dict[str, Any] = {"pr274_data": audit_pr274_json_contracts(args.root)}
    if args.dist:
        out["matrix"] = run_playwright_8matrix(args.dist)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if args.dist:
        return 0 if out["matrix"]["failed_cases"] == 0 else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
