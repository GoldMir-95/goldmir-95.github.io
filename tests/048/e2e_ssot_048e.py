#!/usr/bin/env python3
"""048-E Playwright E2E — 빌드된 실제 페이지에서 허브 쿠폰 SSOT·자동 강등 반영·일정 단일화 검증.

    python3 scripts/build.py --clean            # 먼저 빌드 (또는 --build 로 이 스크립트가 실행)
    python3 tests/048/e2e_ssot_048e.py
    python3 tests/048/e2e_ssot_048e.py --build  # 클린 빌드 포함
    python3 tests/048/e2e_ssot_048e.py --root /workspace/work/048e-before  # 수정 전 실패 재현

확인 항목
  1. /genshin/ /wuwa/ /starrail/ 실제 DOM 이 NEXA_CODES.hubCodes 와 같은 목록을 그립니다.
     · NS4DU8AAGXBP 는 /starrail/ 활성 카드에서 빠지고 만료 표에 있습니다.
     • 구 원신 허브 전용 코드(GS73XANALH·GS73XANLRT·AZHG3SKV31LU·2BJ64QRZ7RT8)가 남아 있습니다.
  2. 048 자동 강등(demote_expired_coupons)으로 nexa-shared-data.js 만 바꾼 새 데이터를
     요청 경로에서 내려주면 /genshin/ 화면이 PJ2KEBRAYSRM 을 즉시 만료 목록으로 옮깁니다.
  3. /calendar/ 와 /my/ 가 같은 NEXA_CODES.events(24건)를 읽고, 코드 만료 일정의 start 는
     쿠폰 expireAt/expireDate 에서 파생됩니다.
     쿠폰 expireAt 을 바꾼 공용 데이터를 내려주면 두 화면의 파생 일정 start 도 함께 바뀝니다.
"""
from __future__ import annotations

import argparse
import functools
import json
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

KST = timezone(timedelta(hours=9))


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


def start_server(directory: Path) -> tuple[ThreadingHTTPServer, str]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    args = ap.parse_args()

    root = Path(args.root).resolve()
    dist = root / "dist"
    if args.build:
        proc = subprocess.run([sys.executable, str(root / "scripts" / "build.py"), "--clean"],
                              cwd=str(root), capture_output=True, text=True)
        if proc.returncode != 0:
            print("build 실패:", proc.stderr[-500:])
            return 1
    if not (dist / "index.html").exists():
        print("dist 가 없습니다 — 먼저 scripts/build.py --clean 을 실행하세요")
        return 1

    sys.path.insert(0, str(root / "scripts"))
    import auto_refresh as ar  # noqa: E402

    shared_path = root / "site" / "static" / "js" / "nexa-shared-data.js"
    shared_text = shared_path.read_text(encoding="utf-8")

    passed = failed = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"PASS {name}")
        else:
            failed += 1
            print(f"FAIL {name}" + (f" :: {detail}" if detail else ""))

    server, base = start_server(dist)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            def new_page(route_js: str | None = None):
                ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                if route_js is not None:
                    ctx.route("**/assets/js/nexa-shared-data.js*",
                              lambda route: route.fulfill(status=200, content_type="application/javascript; charset=utf-8", body=route_js))
                page = ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                return ctx, page, errs

            # ---------------------------------------------------- 1) 허브 렌더링
            ctx, page, errs = new_page()
            for slug in ("genshin", "wuwa", "starrail"):
                page.goto(base + f"/{slug}/", wait_until="domcontentloaded")
                page.wait_for_function("() => window.NEXA_CODES && document.getElementById('code-active') && document.getElementById('code-active').children.length > 0")
                data = page.evaluate(
                    "(function () {\n"
                    "  var g = window.NEXA_CODES.hubCodes(%s, new Date());\n"
                    "  function txt(id) { var e = document.getElementById(id); return e ? e.innerText : ''; }\n"
                    "  return {\n"
                    "    active: g.active.map(function (r) { return r.code.code; }),\n"
                    "    soft: g.soft.map(function (r) { return r.code.code; }),\n"
                    "    expired: g.expired.map(function (r) { return r.code.code; }),\n"
                    "    activeText: txt('code-active'), softText: txt('code-soft'), expiredText: txt('code-expired'),\n"
                    "    tab: (document.getElementById('tabcount-codes') || {}).textContent || ''\n"
                    "  };\n"
                    "})()" % json.dumps(slug)
                )
                check(f"/{slug}/ 페이지 오류 없음", not errs, str(errs[:2]))
                check(f"/{slug}/ 활성 카드가 hubCodes.active 와 일치",
                      all(c in data["activeText"] for c in data["active"]), str(data["active"][:5]))
                check(f"/{slug}/ 만료 목록이 hubCodes.expired 와 일치",
                      all(c in data["expiredText"] for c in data["expired"]), str(data["expired"][:5]))
                check(f"/{slug}/ 탭 카운트 = 활성 수", data["tab"].strip() == str(len(data["active"])),
                      f"{data['tab']} vs {len(data['active'])}")
                if slug == "genshin":
                    check("/genshin/ soft 에 GS73XANALH·GS73XANLRT 흡수", "GS73XANALH" in data["softText"] and "GS73XANLRT" in data["softText"])
                    check("/genshin/ 만료에 AZHG3SKV31LU·2BJ64QRZ7RT8", "AZHG3SKV31LU" in data["expiredText"] and "2BJ64QRZ7RT8" in data["expiredText"])
                if slug == "starrail":
                    check("/starrail/ 활성에 NS4DU8AAGXBP 없음", "NS4DU8AAGXBP" not in data["activeText"])
                    check("/starrail/ 만료 표에 NS4DU8AAGXBP", "NS4DU8AAGXBP" in data["expiredText"])
                    check("/starrail/ 10개 활성 표기", "10개 활성" in page.inner_text("#code-count"))
            ctx.close()

            # ---------------------------------------------------- 2) 자동 강등 → 허브 즉시 반영
            demoted, moved = ar.demote_expired_coupons(
                shared_text, datetime(2026, 12, 31, 9, 0, tzinfo=KST))
            check("자동 강등 fixture 에 PJ2KEBRAYSRM 포함", any(e["code"] == "PJ2KEBRAYSRM" for e in moved))
            ctx, page, errs = new_page(route_js=demoted)
            page.goto(base + "/genshin/", wait_until="domcontentloaded")
            page.wait_for_function("() => window.NEXA_CODES && document.getElementById('code-active') && document.getElementById('code-active').children.length > 0")
            after = page.evaluate(
                "(function () {\n"
                "  var a = document.getElementById('code-active').innerText;\n"
                "  var e = document.getElementById('code-expired').innerText;\n"
                "  return { a: a, e: e, tab: document.getElementById('tabcount-codes').textContent };\n"
                "})()"
            )
            check("/genshin/ 자동 강등 후 PJ2KEBRAYSRM 활성에서 제거", "PJ2KEBRAYSRM" not in after["a"])
            check("/genshin/ 자동 강등 후 PJ2KEBRAYSRM 만료 목록에 즉시 등장", "PJ2KEBRAYSRM" in after["e"])
            check("/genshin/ 자동 강등 후 활성 수 10", after["tab"].strip() == "10", after["tab"])
            check("/genshin/ 자동 강등 화면 오류 없음", not errs, str(errs[:2]))
            ctx.close()

            # ---------------------------------------------------- 3) calendar·MY 일정 단일화
            ctx, page, errs = new_page()
            page.goto(base + "/calendar/", wait_until="domcontentloaded")
            page.wait_for_function("() => window.NEXA_CODES && window.__NEXACAL__")
            cal = page.evaluate(
                "(function () {\n"
                "  var evs = window.NEXA_CODES.events, byId = {};\n"
                "  for (var i = 0; i < evs.length; i++) byId[evs[i].id] = evs[i];\n"
                "  return { len: evs.length, p: byId['p-code'] && byId['p-code'].start,\n"
                "    g2: byId['g-code2'] && byId['g-code2'].start, k: byId['k-code'] && byId['k-code'].start,\n"
                "    s: byId['s-code'] && byId['s-code'].start,\n"
                "    auto: byId['code-auto-genshin-TSARITSASCALLTOARMS'] && byId['code-auto-genshin-TSARITSASCALLTOARMS'].start,\n"
                "    fresh: window.__NEXACAL__.getFreshness().length,\n"
                "    body: document.body.innerText };\n"
                "})()"
            )
            check("/calendar/ 공용 일정 24건 파생", cal["len"] == 24 and cal["fresh"] == 24, f"{cal['len']}/{cal['fresh']}")
            check("/calendar/ p-code·g-code2·k-code·s-code start 파생",
                  cal["p"] == "2026-12-22T00:59" and cal["g2"] == "2026-12-30"
                  and cal["k"] == "2026-12-31" and cal["s"] == "2026-12-18T00:59", str(cal))
            check("/calendar/ TSARITSASCALLTOARMS 자동 파생", cal["auto"] == "2027-01-16T00:59", str(cal["auto"]))
            check("/calendar/ 화면에 실버 코드 만료 표시", "SILVERPALACE1214" in cal["body"])
            check("/calendar/ 페이지 오류 없음", not errs, str(errs[:2]))

            page.goto(base + "/my/", wait_until="domcontentloaded")
            page.wait_for_function("() => window.NEXA_CODES && window.__NEXAMY__")
            my = page.evaluate(
                "(function () {\n"
                "  var evs = window.NEXA_CODES.events, byId = {};\n"
                "  for (var i = 0; i < evs.length; i++) byId[evs[i].id] = evs[i];\n"
                "  return { len: evs.length, p: byId['p-code'] && byId['p-code'].start,\n"
                "    list: (document.getElementById('events-list') || {}).innerText || '',\n"
                "    count: (document.getElementById('events-count') || {}).textContent || '' };\n"
                "})()"
            )
            check("/my/ 같은 공용 일정 24건", my["len"] == 24, str(my["len"]))
            check("/my/ p-code start 파생", my["p"] == "2026-12-22T00:59", str(my["p"]))
            check("/my/ 일정 목록에 실버 코드 만료 표시", "SILVERPALACE1214" in my["list"])
            check("/my/ 페이지 오류 없음", not errs, str(errs[:2]))
            ctx.close()

            # ---------------------------------------------------- 4) 쿠폰 만료일 변경 → 두 화면 파생 일정 동반 갱신
            lines = shared_text.split("\n")
            changed = []
            for line in lines:
                if '"code": "SILVERPALACE1214"' in line:
                    line = line.replace('"expireAt": "2026-12-22T00:59"', '"expireAt": "2026-12-23T12:00"')
                    line = line.replace('"ends": "2026-12-22T00:59"', '"ends": "2026-12-23T12:00"')
                changed.append(line)
            modified = "\n".join(changed)
            check("expireAt 변경 fixture 준비", modified != shared_text)
            ctx, page, errs = new_page(route_js=modified)
            page.goto(base + "/calendar/", wait_until="domcontentloaded")
            page.wait_for_function("() => window.NEXA_CODES && window.__NEXACAL__")
            new_p = page.evaluate("(function(){var e=window.NEXA_CODES.events; for(var i=0;i<e.length;i++) if(e[i].id==='p-code') return e[i].start; return null;})()")
            check("/calendar/ 쿠폰 expireAt 변경 → p-code.start 자동 갱신", new_p == "2026-12-23T12:00", str(new_p))
            page.goto(base + "/my/", wait_until="domcontentloaded")
            page.wait_for_function("() => window.NEXA_CODES && window.__NEXAMY__")
            new_p_my = page.evaluate("(function(){var e=window.NEXA_CODES.events; for(var i=0;i<e.length;i++) if(e[i].id==='p-code') return e[i].start; return null;})()")
            check("/my/ 쿠폰 expireAt 변경 → p-code.start 자동 갱신", new_p_my == "2026-12-23T12:00", str(new_p_my))
            ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
