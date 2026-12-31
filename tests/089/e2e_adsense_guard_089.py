#!/usr/bin/env python3
"""089 AdSense 가드 E2E → 255-A 무광고 클린 모드 현행화.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu python3 tests/089/e2e_adsense_guard_089.py

255-A(2026-12-31) 전환: TIERQ 는 무광고 클린 모드다. 258-A: 256-A(PR #432)로 /lol/ 유예가 해제돼
162/162 전체 HTML(=/lol/ 포함)이 검사 대상이다.

검증 항목
- 로컬 http://127.0.0.1 · http://localhost · http://[::1] · file: 미리보기에서
  /ko/ /en/ /zh-hant/ /codes/ /tft/ /lol/ /calendar/ /feed/ /my/ /ko/guides/ /ko/gta-6/ /en/ananta/ /maplestory/ /ko/privacy/ 를 열면
  pagead2.googlesyndication.com · adsbygoogle 요청 0건 · 애드센스 <script> 태그 0개 · meta 0개 · pageerror 0
  /ads.txt HTTP 200 · 보류 주석만(게시자 레코드·ca-pub 0 — CI 산출물 검사가 존재를 요구해 보류 파일 유지)
- 운영 호스트(tierq.pages.dev · goldmir-95.github.io) 시뮬레이션에서도
  /ko/ · /codes/ · /tft/ 는 ads 요청 0 · <head> 주입 스크립트 0 · meta 0.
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
META_SEL = 'meta[name="google-adsense-account"]'
TOKENS = ("googlesyndication", "adsbygoogle", "ca-pub-")

LOCAL_PAGES = ["/ko/", "/en/", "/zh-hant/", "/codes/", "/tft/", "/lol/", "/calendar/", "/feed/",
               "/my/", "/ko/guides/", "/ko/gta-6/", "/en/ananta/", "/maplestory/", "/ko/privacy/"]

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
    """로컬 서버 외 요청은 빈 스텁으로 응답해 외부 네트워크를 타지 않게 한다."""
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
    """호스트 시뮬레이션 라우트 — host 는 dist 파일로 응답하고 ads 요청은 기록만 하고 끊는다."""
    def handler(route):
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


def page_signals(page) -> tuple[int, list[str]]:
    tags = page.evaluate(
        "document.querySelectorAll('script[src*=\"adsbygoogle\"],script[src*=\"googlesyndication\"],"
        "ins.adsbygoogle,[data-ad-client],[data-ad-slot]').length")
    body = page.evaluate("document.documentElement.outerHTML")
    return tags, [t for t in TOKENS if t in body]


def main() -> int:
    server, port = start_server("127.0.0.1")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================
            # A. 로컬 127.0.0.1 — 요청 0건 · 태그 0 · meta 0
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
                page.wait_for_timeout(200)
                page.remove_listener("request", listener)
                ads = [u for u in reqs if is_ad_request(u)]
                meta_count = page.locator(META_SEL).count()
                tags, body_tokens = page_signals(page)
                host = page.evaluate("location.hostname")
                check(f"127.0.0.1{rel}: HTTP 200 · ads 요청 0 · script/ins 태그 0 · meta 0 · 토큰 0 · pageerror 0",
                      resp is not None and resp.status == 200 and not ads and tags == 0
                      and meta_count == 0 and not body_tokens and not errors and host == "127.0.0.1",
                      f"status={resp.status if resp else None} ads={ads[:2]} tags={tags} meta={meta_count} "
                      f"tokens={body_tokens} errors={errors[:2]} host={host}")

            r = ctx.request.get(base + "/ads.txt")
            body = r.text() if r.ok else ""
            check("/ads.txt 200 · 보류 주석만(게시자 레코드·ca-pub 0)",
                  r.status == 200 and "보류" in body and "google.com," not in body and "ca-pub-" not in body,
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
                page.wait_for_timeout(200)
                ads = [u for u in reqs if is_ad_request(u)]
                tags, body_tokens = page_signals(page)
                check("localhost/ko/: ads 요청 0 · 태그 0 · 토큰 0",
                      resp is not None and resp.status == 200 and not ads and tags == 0 and not body_tokens,
                      f"ads={ads[:2]} tags={tags} tokens={body_tokens}")
                ctx.close()
            except Exception as exc:  # noqa: BLE001
                check("localhost/ko/: ads 요청 0 · 태그 0 · 토큰 0", False, repr(exc))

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
                page.wait_for_timeout(200)
                ads = [u for u in reqs if is_ad_request(u)]
                tags, body_tokens = page_signals(page)
                check("[::1]/ko/: ads 요청 0 · 태그 0 · 토큰 0",
                      resp is not None and resp.status == 200 and not ads and not ad6 and tags == 0 and not body_tokens,
                      f"ads={ads[:2]} ad6={ad6[:1]} tags={tags} tokens={body_tokens}")
                ctx.close()
            except Exception as exc:  # noqa: BLE001
                check("[::1]/ko/: ads 요청 0 · 태그 0 · 토큰 0", False, repr(exc))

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
                page.wait_for_timeout(200)
                ads = [u for u in reqs if is_ad_request(u)]
                tags, body_tokens = page_signals(page)
                check("file://.../dist/ko/index.html: ads 요청 0 · 태그 0 · 토큰 0",
                      not ads and tags == 0 and not body_tokens, f"ads={ads[:2]} tags={tags} tokens={body_tokens}")
                ctx.close()
            except Exception as exc:  # noqa: BLE001
                check("file://.../dist/ko/index.html: ads 요청 0 · 태그 0 · 토큰 0", False, repr(exc))

            # ============================================================
            # E. 운영 호스트 시뮬레이션 — 클린 모드에서도 요청 0
            # ============================================================
            for host in ("tierq.pages.dev", "goldmir-95.github.io"):
                for rel, label in [("/ko/", "홈"), ("/codes/", "도구 codes"), ("/tft/", "허브 tft"), ("/lol/", "허브 lol")]:
                    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                    ad_reqs = []
                    ctx.route("**/*", make_host_route(host, ad_reqs))
                    page = ctx.new_page()
                    page.goto(f"https://{host}{rel}", wait_until="load")
                    page.wait_for_timeout(400)
                    injected = page.evaluate(
                        "document.head.querySelectorAll('script[src*=\"adsbygoogle.js\"],script[src*=\"googlesyndication\"]').length")
                    meta_count = page.locator(META_SEL).count()
                    tags, body_tokens = page_signals(page)
                    check(f"{host}{rel}({label}): ads 요청 0 · 주입 0 · meta 0 · 토큰 0",
                          not ad_reqs and injected == 0 and meta_count == 0 and tags == 0 and not body_tokens,
                          f"ad_reqs={ad_reqs[:1]} injected={injected} meta={meta_count} tokens={body_tokens}")
                    ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n[089 e2e · 255-A clean mode] {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
