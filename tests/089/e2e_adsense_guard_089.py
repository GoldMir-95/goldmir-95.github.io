#!/usr/bin/env python3
"""089 AdSense 운영 호스트 가드 — Playwright E2E.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu python3 tests/089/e2e_adsense_guard_089.py

검증 항목
- 로컬 http://127.0.0.1 · http://localhost · http://[::1] · file: 미리보기에서
  /ko/ /en/ /zh-hant/ /codes/ /lol/ /tft/ /calendar/ /feed/ /my/ /ko/guides/ /ko/gta-6/ /en/ananta/ 를 열면
  pagead2.googlesyndication.com · adsbygoogle 요청 0건 · adsbygoogle <script> 태그 0개 · pageerror 0
  <meta name="google-adsense-account" content="ca-pub-5619557886268899"> 는 정적으로 존재
  /ads.txt HTTP 200 · "google.com, pub-5619557886268899, DIRECT, f08c47fec0942fa0"
- 운영 호스트 https://goldmir-95.github.io 시뮬레이션(로컬 라우트 응답):
  인라인 로더가 <head>에 adsbygoogle.js 스크립트를 넣고 실제 요청이 발생(가드 뒤 동작 확인)
  /ko/ 와 독립 허브 /lol/ 모두.
"""
from __future__ import annotations

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
CLIENT = "ca-pub-5619557886268899"
HOST = "goldmir-95.github.io"
ADS_URL = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"
META_SEL = 'meta[name="google-adsense-account"]'

LOCAL_PAGES = ["/ko/", "/en/", "/zh-hant/", "/codes/", "/lol/", "/tft/", "/calendar/", "/feed/",
               "/my/", "/ko/guides/", "/ko/gta-6/", "/en/ananta/"]

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        return


def start_server(host="127.0.0.1"):
    handler = functools.partial(QuietHandler, directory=str(DIST))
    server = ThreadingHTTPServer((host, 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, port


def stub_route(local_base: str):
    """로컬 서버 외 요청은 빈 스텁으로 응답해 외부 네트워크을 타지 않게 한다."""
    def handler(route):
        url = route.request.url
        if url.startswith(local_base) or url.startswith(("data:", "blob:")):
            route.continue_()
            return
        path = url.split("?", 1)[0].lower()
        if path.endswith(".js"):
            route.fulfill(status=200, content_type="application/javascript", body="")
        elif path.endswith(".css"):
            route.fulfill(status=200, content_type="text/css", body="")
        elif path.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico")):
            route.fulfill(status=200, content_type="image/gif", body=b"")
        else:
            route.fulfill(status=200, content_type="text/html", body="<html><body>external-stub</body></html>")
    return handler


def content_type(path: Path) -> str:
    ext = path.suffix.lower()
    return {
        ".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css",
        ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png",
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".ico": "image/x-icon",
        ".xml": "application/xml", ".txt": "text/plain", ".webmanifest": "application/manifest+json",
        ".woff2": "font/woff2",
    }.get(ext, "application/octet-stream")


def make_host_route(host, ad):
    """호스트 시뮬레이션 라우트 — host 는 dist 파일로 응답하고
    adsbygoogle 요청은 기록만 하고 끊는다."""
    def handler(route, request=None):
        url = route.request.url
        parsed = urlparse(url)
        if parsed.hostname == host:
            local = DIST / parsed.path.lstrip("/")
            if parsed.path.endswith("/"):
                local = local / "index.html"
            if local.is_file():
                route.fulfill(status=200, content_type=content_type(local), body=local.read_bytes())
            else:
                route.fulfill(status=404, body="")
            return
        if is_ad_request(url):
            ad.append(url)
            route.abort()
            return
        route.abort()
    return handler


def is_ad_request(url: str) -> bool:
    return ("googlesyndication.com" in url or "adsbygoogle" in url or "doubleclick.net" in url)


def main() -> int:
    server, port = start_server("127.0.0.1")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================
            # A. 로컬 127.0.0.1 — 요청 0건
            # ============================================================
            base = f"http://127.0.0.1:{port}"
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", stub_route(base))
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            for rel in LOCAL_PAGES:
                errors.clear()
                reqs = []
                listener = lambda r: reqs.append(r.url)  # noqa: E731
                page.on("request", listener)
                resp = page.goto(base + rel, wait_until="load")
                page.wait_for_timeout(250)
                page.remove_listener("request", listener)
                ads = [u for u in reqs if is_ad_request(u)]
                meta = page.locator(META_SEL).get_attribute("content")
                tags = page.evaluate(
                    "document.querySelectorAll('script[src*=\"adsbygoogle\"],script[src*=\"googlesyndication\"]').length")
                host = page.evaluate("location.hostname")
                check(f"127.0.0.1{rel}: HTTP 200 · ads 요청 0 · ads script 태그 0 · meta 있음 · pageerror 0",
                      resp is not None and resp.status == 200 and not ads and tags == 0
                      and meta == CLIENT and not errors and host == "127.0.0.1",
                      f"status={resp.status if resp else None} ads={ads[:2]} tags={tags} meta={meta} "
                      f"errors={errors[:2]} host={host}")

            # 로컬 /ads.txt
            r = ctx.request.get(base + "/ads.txt")
            body = r.text() if r.ok else ""
            check("/ads.txt 200 · 레코드 일치",
                  r.status == 200 and "google.com, pub-5619557886268899, DIRECT, f08c47fec0942fa0" in body,
                  f"{r.status} {body[:80]!r}")
            ctx.close()

            # ============================================================
            # B. localhost — 요청 0건
            # ============================================================
            try:
                lbase = f"http://localhost:{port}"
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                ctx.route("**/*", stub_route(lbase))
                page = ctx.new_page()
                reqs = []
                page.on("request", lambda r: reqs.append(r.url))
                resp = page.goto(lbase + "/ko/", wait_until="load")
                page.wait_for_timeout(250)
                ads = [u for u in reqs if is_ad_request(u)]
                host = page.evaluate("location.hostname")
                meta = page.locator(META_SEL).get_attribute("content")
                check("localhost/ko/: ads 요청 0 · meta 있음",
                      resp is not None and resp.status == 200 and host == "localhost" and not ads and meta == CLIENT,
                      f"host={host} ads={ads[:2]} meta={meta}")
                ctx.close()
            except Exception as exc:  # noqa: BLE001
                check("localhost/ko/: ads 요청 0 · meta 있음", False, repr(exc))

            # ============================================================
            # C. ::1 — 요청 0건 (IPv6 루프백 바인드가 안 되면 라우트로 호스트만 ::1 재현)
            # ============================================================
            try:
                ad6 = []
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                ctx.route("**/*", make_host_route("::1", ad6))
                page = ctx.new_page()
                reqs = []
                page.on("request", lambda r: reqs.append(r.url))
                resp = page.goto("http://[::1]:8099/ko/", wait_until="load")
                page.wait_for_timeout(250)
                ads = [u for u in reqs if is_ad_request(u)]
                host = page.evaluate("location.hostname")
                meta = page.locator(META_SEL).get_attribute("content")
                check("[::1]/ko/: ads 요청 0 · meta 있음",
                      resp is not None and resp.status == 200 and host == "[::1]" and not ads and not ad6
                      and meta == CLIENT, f"host={host} ads={ads[:2]} meta={meta}")
                ctx.close()
            except Exception as exc:  # noqa: BLE001
                check("[::1]/ko/: ads 요청 0 · meta 있음", False, repr(exc))

            # ============================================================
            # D. file:// — 요청 0건
            # ============================================================
            try:
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                ctx.route("**/*", stub_route("file://"))
                page = ctx.new_page()
                reqs = []
                page.on("request", lambda r: reqs.append(r.url))
                page.goto((DIST / "ko" / "index.html").as_uri(), wait_until="load")
                page.wait_for_timeout(250)
                ads = [u for u in reqs if is_ad_request(u)]
                host = page.evaluate("location.hostname")
                meta = page.locator(META_SEL).get_attribute("content")
                check("file://.../dist/ko/index.html: ads 요청 0 · meta 있음",
                      host == "" and not ads and meta == CLIENT, f"host={host} ads={ads[:2]} meta={meta}")
                ctx.close()
            except Exception as exc:  # noqa: BLE001
                check("file://.../dist/ko/index.html: ads 요청 0 · meta 있음", False, repr(exc))

            # ============================================================
            # E. 운영 호스트 시뮬레이션 — 가드 뒤에서 로더 동작
            # ============================================================
            for rel, label in [("/ko/", "홈"), ("/lol/", "독립 허브 LoL"), ("/codes/", "도구 codes")]:
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                ad_reqs = []

                ctx.route("**/*", make_host_route(HOST, ad_reqs))
                page = ctx.new_page()
                page.goto(f"https://{HOST}{rel}", wait_until="load")
                page.wait_for_timeout(600)
                meta = page.locator(META_SEL).get_attribute("content")
                injected = page.evaluate(
                    "(() => { const s = document.head.querySelector('script[src*=\"adsbygoogle.js\"]');"
                    " return s ? s.getAttribute('src') : null; })()")
                expected_src = f"{ADS_URL}?client={CLIENT}"
                check(f"{HOST}{rel}({label}): adsbygoogle.js 요청 발생 · <head> 스크립트 주입 · meta 있음",
                      len(ad_reqs) >= 1 and ad_reqs[0].startswith(ADS_URL) and injected == expected_src
                      and meta == CLIENT,
                      f"ad_reqs={ad_reqs[:1]} injected={injected} meta={meta}")
                ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n[089 e2e] {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
