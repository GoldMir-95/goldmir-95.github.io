#!/usr/bin/env python3
"""정적 코드 품질·회귀 자동 가드 (0.3초 미만 로컬/CI 실행).

검출 항목:
- [ERROR · 항상 차단]
  1. site/extra/*/index.html 내 중복 id="..." 속성
  2. target="_blank" 링크에 rel="noopener" 누락
  3. site/static/js/*.js 내 프로덕션 console.log( 잔존 (아이콘 번들 제외)
- [WARN · --strict 시 차단]
  4. onerror 핸들러 내 null 가드 없는 this.parentNode. 접근 (PR #240/#284 재발 방지)
  5. grid-template-columns 내 bare 1fr (minmax(0, 1fr) 권장 — 390px 가로 스크롤 방지)

사용법:
  python3 tests/verify_site_quality.py
  python3 tests/verify_site_quality.py --strict
  python3 -m unittest tests/verify_site_quality.py
"""

from __future__ import annotations

import argparse
import re
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def scan_html_text(rel_path: str, text: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Duplicate IDs (HTML body/markup only, skip inside <script> blocks)
    no_script = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.S | re.I)
    ids = re.findall(r'\bid=["\']([^"\']+)["\']', no_script)
    seen: set[str] = set()
    dups = sorted({i for i in ids if i in seen or seen.add(i)})
    if dups:
        errors.append(f"[DUP_ID] {rel_path}: {', '.join(dups[:8])}")

    # 2. target="_blank" without rel="noopener"
    blanks = re.findall(r'<a\b[^>]*target=["\']_blank["\'][^>]*>', no_script, flags=re.I)
    missing_noopener = [a for a in blanks if "noopener" not in a.lower()]
    if missing_noopener:
        errors.append(f"[NO_NOOPENER] {rel_path}: {len(missing_noopener)} link(s) missing rel=noopener")

    # 3. Unguarded onerror parentNode access
    for m in re.finditer(r'onerror=["\']([^"\']*parentNode\.[^"\']*)["\']', text):
        expr = m.group(1)
        if "if(" not in expr and "if (" not in expr and "&&" not in expr and "?." not in expr:
            warnings.append(f"[UNSAFE_ONERROR] {rel_path}: {expr[:80]}")

    # 4. Bare 1fr in grid-template-columns
    bare_1fr = [
        m.group(0)
        for m in re.finditer(r"grid-template-columns\s*:\s*[^;{}]*\b1fr\b", text)
        if "minmax(0" not in m.group(0) and "repeat(" not in m.group(0)
    ]
    if bare_1fr:
        warnings.append(f"[BARE_1FR] {rel_path}: {len(bare_1fr)} rule(s) without minmax(0, 1fr)")

    return errors, warnings


def scan_js_text(rel_path: str, text: str) -> list[str]:
    errors: list[str] = []
    for idx, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("//") or stripped.startswith("*"):
            continue
        if re.search(r"\bconsole\.log\s*\(", stripped):
            errors.append(f"[CONSOLE_LOG] {rel_path}:{idx}: {stripped[:80]}")
    return errors


def run_quality_audit(repo_root: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    for html in sorted(repo_root.glob("site/extra/*/index.html")):
        rel = str(html.relative_to(repo_root))
        e, w = scan_html_text(rel, html.read_text(encoding="utf-8", errors="ignore"))
        errors.extend(e)
        warnings.extend(w)

    for tpl in sorted(repo_root.glob("site/templates/*.html")):
        rel = str(tpl.relative_to(repo_root))
        e, w = scan_html_text(rel, tpl.read_text(encoding="utf-8", errors="ignore"))
        errors.extend(e)
        warnings.extend(w)

    for js in sorted((repo_root / "site/static/js").glob("*.js")):
        if js.name.endswith("-icons.js") or js.name.endswith("-images.js"):
            continue
        rel = str(js.relative_to(repo_root))
        errors.extend(scan_js_text(rel, js.read_text(encoding="utf-8", errors="ignore")))

    return {"errors": errors, "warnings": warnings}


class TestVerifySiteQuality(unittest.TestCase):
    def test_detects_duplicate_id_and_missing_noopener(self) -> None:
        html = '<div id="dup"></div><span id="dup"></span><a href="https://x.com" target="_blank">x</a>'
        e, _ = scan_html_text("sample.html", html)
        self.assertTrue(any("[DUP_ID]" in x for x in e))
        self.assertTrue(any("[NO_NOOPENER]" in x for x in e))

    def test_detects_unsafe_onerror_and_allows_guarded(self) -> None:
        bad = '<img onerror="this.parentNode.outerHTML=foo()">'
        good = '<img onerror="if(this.parentNode&&window.foo){this.parentNode.outerHTML=foo();}">'
        _, w_bad = scan_html_text("bad.html", bad)
        _, w_good = scan_html_text("good.html", good)
        self.assertEqual(len(w_bad), 1)
        self.assertEqual(len(w_good), 0)

    def test_detects_bare_1fr_and_allows_minmax(self) -> None:
        bad = "<style>.a { grid-template-columns: 92px 1fr; }</style>"
        good = "<style>.a { grid-template-columns: 92px minmax(0, 1fr); }</style>"
        _, w_bad = scan_html_text("bad.html", bad)
        _, w_good = scan_html_text("good.html", good)
        self.assertEqual(len(w_bad), 1)
        self.assertEqual(len(w_good), 0)

    def test_detects_console_log_and_ignores_comments(self) -> None:
        js = "// console.log('ok')\nconsole.log('bad');"
        e = scan_js_text("a.js", js)
        self.assertEqual(len(e), 1)


def main() -> int:
    parser = argparse.ArgumentParser(description="NEXA static site quality guard")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    args = parser.parse_args()

    res = run_quality_audit(args.root)
    for err in res["errors"]:
        print(f"ERROR: {err}")
    for warn in res["warnings"]:
        print(f"WARN : {warn}")
    print(f"[quality] 오류 {len(res['errors'])} · 경고 {len(res['warnings'])}")
    if res["errors"] or (args.strict and res["warnings"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
