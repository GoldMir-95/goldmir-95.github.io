#!/usr/bin/env python3
"""091-A 측정 준비 — Playwright E2E (모의 빌드: GA4 더미 ID 활성, 제3자 실통신 0).

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \\
    FONTCONFIG_PATH=/workspace/.deblibs/root/etc/fonts \\
    PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright \\
    python3 tests/091a/e2e_measurement_091a.py

검증 항목 (092-A 명시적 동의 모델 반영)
- (임시 빌드) `config.analytics = {enabled:true, ga4_id:"G-TEST091A"}` 으로 빌드한 HTML 에서:
  · 로컬 호스트(127.0.0.1): gtag.js·광고·수집·동의 배너 0건 · gtag/dataLayer 없음 · 로컬 통계만 기록
  · file: 프로토콜: gtag.js 요청 0건
  · 운영 호스트(goldmir-95.github.io, route 로 로컬 파일 서빙):
    - 동의 전: gtag.js 0건 · 선택 배너(#nx-consent) 표시
    - 허용 클릭: gtag.js 1회 · page_view 1회 · page_location 쿼리·해시 제거 · page_referrer 빈 값 · 검색 원문/이메일 0건
    - chrome.js 이중 초기화 → page_view 여전히 1회
    - 리로드(동의 저장) → gtag.js 1회 · page_view 1회
    - 거부 클릭/철회 → consent=denied·optout=1·로컬 통계 삭제 · 리로드 시 gtag.js 0건 · 재허용 가능
    - 독립 허브(/codes/) 에도 운영 호스트에서만 로더 1회 (기본 빌드에서는 0건)
  · DNT·GPC 컨텍스트 → gtag.js 0건 · 배너도 0건
- 모든 외부 요청은 Playwright route 에서 가로채 기록만 하고 abort/모의 응답 (실제 제3자 통신 0)
- 기본 dist(비활성)에는 googletagmanager·nx-consent 문자열 0건
"""
from __future__ import annotations

import json
import mimetypes
import shutil
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

ORIGIN = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["site_origin"].rstrip("/")
HOST = builder.origin_hostname(ORIGIN)
GA4_ID = "G-TEST091A"
GTAG_URL = f"https://www.googletagmanager.com/gtag/js?id={GA4_ID}"

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):  # noqa: D401
        pass


def start_server(directory: Path):
    handler = partial(Quiet, directory=str(directory))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def build_ga4_temp_dist(tmp: Path) -> None:
    orig_dist = builder.DIST
    try:
        builder.DIST = tmp
        site = builder.Site(ORIGIN)
        site.config["analytics"] = {"enabled": True, "ga4_id": GA4_ID, "cloudflare_token": ""}
        site.validate()
        site.build_pages()
        site.build_extra()
        site.copy_static()
    finally:
        builder.DIST = orig_dist


EVENT_JS = """() => {
  const dl = Array.prototype.map.call(window.dataLayer || [], x => {
    const a = Array.prototype.slice.call(x);
    if (a[0] === "js") return ["js"];
    if (a[0] === "set") return ["set", a[1]];
    if (a[0] === "config") return ["config", a[1], {send_page_view: !!(a[2] && a[2].send_page_view)}];
    return ["event", a[1], a[2] || {}];
  });
  return {
    host: window.__NEXA_ANALYTICS_HOST__ || "",
    gtag: typeof window.gtag,
    dataLayerType: typeof window.dataLayer,
    gtagStub: window.__GTAG_STUB_LOADED__ === true,
    events: dl.filter(e => e[0] === "event"),
    configs: dl.filter(e => e[0] === "config"),
    stats: window.NEXA_ANALYTICS ? window.NEXA_ANALYTICS.summary() : null,
    optout: (() => { try { return window.localStorage.getItem("nexa:analytics:optout"); } catch (e) { return null; } })(),
    consent: (() => { try { return window.localStorage.getItem("nexa:analytics:consent"); } catch (e) { return null; } })(),
    banner: !!document.getElementById("nx-consent"),
    launcher: !!document.getElementById("nx-consent-open"),
    analyticsRaw: (() => { try { return window.localStorage.getItem("nexa:analytics:v1"); } catch (e) { return null; } })()
  };
}"""


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="091a-e2e-dist-"))
    server = None
    try:
        build_ga4_temp_dist(tmp)
        # 임시 빌드 확인
        hub_html = (tmp / "ko/index.html").read_text(encoding="utf-8")
        check("임시 빌드 /ko/: GA4 호스트 가드 로더 1회 · 정적 gtag.js 태그 0",
              hub_html.count("googletagmanager.com/gtag/js?id=" + GA4_ID) == 1
              and '<script async src="https://www.googletagmanager.com' not in hub_html
              and f"location.hostname!=='{HOST}'" in hub_html)
        check("임시 빌드 /codes/: GA4 로더 1회 (독립 허브 포함)",
              (tmp / "codes/index.html").read_text(encoding="utf-8").count("googletagmanager.com/gtag/js?id=" + GA4_ID) == 1)
        # 기본 dist 는 비활성
        default_leaks = [p.relative_to(ROOT / "dist").as_posix() for p in (ROOT / "dist").rglob("*.html")
                         if "googletagmanager.com" in p.read_text(encoding="utf-8")]
        check("기본 dist(비활성): googletagmanager 0건", not default_leaks, str(default_leaks[:3]))
        banner_leaks = [p.relative_to(ROOT / "dist").as_posix() for p in (ROOT / "dist").rglob("*.html")
                        if "nx-consent" in p.read_text(encoding="utf-8")]
        check("기본 dist(비활성): 동의 배너·버튼 마크업 0건", not banner_leaks, str(banner_leaks[:3]))

        server, base = start_server(tmp)
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ==============================================================
            # A. 로컬 호스트(127.0.0.1) — 요청 0건, 로컬 통계만
            # ==============================================================
            log: list[str] = []

            def local_route(route):
                url = route.request.url
                if (url.startswith(base) or url.startswith("file:") or url.startswith("data:")
                        or url.startswith("blob:")):
                    route.continue_()
                else:
                    log.append(url)
                    route.abort()

            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", local_route)
            page = ctx.new_page()
            errs: list[str] = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(base + "/ko/?q=secretquery#frag", wait_until="load")
            page.wait_for_timeout(500)
            st = page.evaluate(EVENT_JS)
            check("로컬(127.0.0.1) /ko/: gtag·dataLayer 없음", st["gtag"] == "undefined" and st["dataLayerType"] == "undefined", str(st)[:200])
            check("로컬(127.0.0.1) /ko/: 호스트 마커는 운영 호스트 그대로", st["host"] == HOST)
            check("로컬(127.0.0.1) /ko/: 동의 배너·설정 버튼 0건", st["banner"] is False and st["launcher"] is False)
            check("로컬(127.0.0.1) /ko/: 로컬 통계 pageviews 1 (브라우저 로컬만)",
                  st["stats"] and st["stats"]["pageviews"]["total"] == 1)
            check("로컬(127.0.0.1): 제3자 요청 0건 (gtag.js·광고·수집)",
                  not log, str(log[:3]))
            check("로컬(127.0.0.1): JS 페이지 오류 0", not errs, str(errs[:2]))

            log.clear()
            page.goto(base + "/codes/", wait_until="load")
            page.wait_for_timeout(500)
            st_codes = page.evaluate(EVENT_JS)
            check("로컬(127.0.0.1) /codes/: gtag 없음 · 제3자 요청 0건 · 로컬 통계 누적 2",
                  st_codes["gtag"] == "undefined" and not log
                  and st_codes["stats"]["pageviews"]["total"] == 2, f"log={log[:2]} stats={st_codes['stats']}")
            # 옵트아웃 후 리로드 → 로컬 통계도 늘지 않음
            page.evaluate("window.localStorage.setItem('nexa:analytics:optout', '1')")
            page.goto(base + "/ko/", wait_until="load")
            page.wait_for_timeout(400)
            st_off = page.evaluate(EVENT_JS)
            check("로컬(127.0.0.1): 옵트아웃 후 리로드 → 로컬 통계 증가 0",
                  st_off["stats"] is None or st_off["stats"]["pageviews"]["total"] < 3,
                  str(st_off["stats"]))
            ctx.close()

            # ==============================================================
            # B. file: 프로토콜 — gtag.js 요청 0건
            # ==============================================================
            log.clear()
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", local_route)
            page = ctx.new_page()
            page.goto((tmp / "ko/index.html").as_uri(), wait_until="load")
            page.wait_for_timeout(400)
            st_file = page.evaluate(EVENT_JS)
            check("file: 프로토콜: gtag 없음 · googletagmanager 요청 0건",
                  st_file["gtag"] == "undefined" and not [u for u in log if "googletagmanager" in u], str(log[:2]))
            ctx.close()

            # ==============================================================
            # C. 운영 호스트 시뮬레이션(goldmir-95.github.io) — 로더 1회 · page_view 1회
            # ==============================================================
            prod_log: list[str] = []

            def file_for(rel_path: str) -> Path:
                path = rel_path.split("?", 1)[0].split("#", 1)[0]
                rel = path.lstrip("/")
                if path.endswith("/") or rel == "":
                    rel = rel + "index.html" if rel else "index.html"
                return tmp / rel

            def prod_route(route):
                url = route.request.url
                if url.startswith(ORIGIN + "/"):
                    f = file_for(url[len(ORIGIN):])
                    if f.is_file():
                        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                        route.fulfill(status=200, content_type=ctype, body=f.read_bytes())
                    else:
                        route.fulfill(status=404, content_type="text/plain", body=b"not found")
                elif url.startswith("https://www.googletagmanager.com/gtag/js"):
                    prod_log.append(url)
                    route.fulfill(status=200, content_type="application/javascript",
                                  body="window.__GTAG_STUB_LOADED__ = true;")
                else:
                    prod_log.append(url)
                    route.abort()

            def ga4_js(log_):
                return [u for u in log_ if "googletagmanager.com/gtag/js" in u]

            def collect(log_):
                return [u for u in log_ if ("google-analytics.com" in u or "/g/collect" in u)]

            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", prod_route)
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(ORIGIN + "/ko/?q=secretquery#frag", wait_until="load")
            page.wait_for_timeout(600)
            st = page.evaluate(EVENT_JS)
            check("운영 호스트 /ko/ 동의 전: gtag.js 0건 · gtag/dataLayer 없음",
                  not ga4_js(prod_log) and st["gtag"] == "undefined" and st["dataLayerType"] == "undefined",
                  f"js={ga4_js(prod_log)} st={st['gtag']}/{st['dataLayerType']}")
            check("운영 호스트 /ko/ 동의 전: 하단 선택 배너(#nx-consent) + 허용/거부 버튼 표시",
                  st["banner"] is True and page.locator("#nx-consent-allow").is_visible()
                  and page.locator("#nx-consent-deny").is_visible() and st["consent"] is None)
            check("동의 전: 로컬 통계만 1건(pageviews 1)", st["stats"] and st["stats"]["pageviews"]["total"] == 1)

            # 허용 클릭 → 그 시점에 gtag.js 1회 로드 + page_view 1회 보정
            page.click("#nx-consent-allow")
            page.wait_for_timeout(600)
            st = page.evaluate(EVENT_JS)
            pv = [e for e in st["events"] if e[1] == "page_view"]
            check("허용 클릭: gtag.js 로더 정확히 1회(더미 ID)", ga4_js(prod_log) == [GTAG_URL], str(ga4_js(prod_log)))
            check("허용 클릭: 수집(google-analytics/collect) 요청 0건", not collect(prod_log), str(collect(prod_log)[:2]))
            check("허용 클릭: gtag 스텁 로드 + config(send_page_view:false) 1회",
                  st["gtagStub"] is True and len(st["configs"]) == 1 and st["configs"][0][2]["send_page_view"] is False,
                  str(st["configs"]))
            check("허용 클릭: page_view 정확히 1회 · consent=granted · 배너 닫힘 + 설정 버튼 표시",
                  len(pv) == 1 and st["consent"] == "granted" and st["banner"] is False and st["launcher"] is True,
                  f"pv={len(pv)} st={st['consent']}/{st['banner']}/{st['launcher']}")
            payload = pv[0][2] if pv else {}
            check("page_view: page_location 에 쿼리·해시 없음(전체 URL 유출 0)",
                  payload.get("page_location") == ORIGIN + "/ko/" and "secretquery" not in json.dumps(payload)
                  and "?" not in payload.get("page_location", "?") and "#" not in payload.get("page_location", "#"),
                  str(payload))
            check("page_view: page_referrer 빈 값 · path=/ko/ · lang=ko",
                  payload.get("page_referrer") == "" and payload.get("path") == "/ko/" and payload.get("lang") == "ko",
                  str(payload))
            check("운영 호스트: 로컬 통계 pageviews 1(동의 보정 전송이 중복 기록 0)",
                  st["stats"] and st["stats"]["pageviews"]["total"] == 1)
            check("운영 호스트: JS 페이지 오류 0", not errs, str(errs[:2]))

            # chrome.js 이중 초기화 → page_view 늘 1회
            page.add_script_tag(path=str(tmp / "assets/js/chrome.js"))
            page.wait_for_timeout(400)
            st2 = page.evaluate(EVENT_JS)
            check("chrome.js 이중 초기화: page_view 여전히 1회 · gtag.js 요청 여전히 1회",
                  len([e for e in st2["events"] if e[1] == "page_view"]) == 1 and len(ga4_js(prod_log)) == 1)

            # 검색 원문·이메일 미전송 (모의 전송)
            page.evaluate("window.NEXA_TRACK('search', {q: '비밀검색어 user@example.com', results: 2, lang: 'ko'})")
            st3 = page.evaluate(EVENT_JS)
            search_ev = [e for e in st3["events"] if e[1] == "search"]
            raw = json.dumps(st3["events"], ensure_ascii=False)
            target_ev = [e for e in search_ev if e[2].get("results") == 2]
            check("운영 호스트: 검색 이벤트에 원문 검색어(?q=·수동)·이메일 미전송",
                  len(target_ev) == 1 and "비밀검색어" not in raw and "user@example.com" not in raw
                  and "secretquery" not in raw
                  and all("q" not in e[2] and "has_q" in e[2] and "q_len" in e[2] for e in search_ev),
                  f"n={len(search_ev)} raw={raw[:200]}")

            # 같은 상태로 리로드(동의 저장) → 로드 시점에 gtag.js 1회 + page_view 1회
            prod_log.clear()
            page.goto(ORIGIN + "/ko/", wait_until="load")
            page.wait_for_timeout(600)
            st_r = page.evaluate(EVENT_JS)
            pv_r = [e for e in st_r["events"] if e[1] == "page_view"]
            check("동의 저장 후 리로드: gtag.js 1회 · page_view 1회 · config 1회 · 배너 자동 표시 0",
                  ga4_js(prod_log) == [GTAG_URL] and len(pv_r) == 1 and len(st_r["configs"]) == 1
                  and st_r["banner"] is False and st_r["launcher"] is True,
                  f"js={ga4_js(prod_log)} pv={len(pv_r)}")

            # 설정 버튼 → 거부(철회) 클릭
            page.click("#nx-consent-open")
            page.wait_for_timeout(200)
            check("설정 버튼: 동의 상태 패널(#nx-consent) 다시 열림",
                  page.locator("#nx-consent").is_visible() and page.locator("#nx-consent-allow").is_visible())
            page.click("#nx-consent-deny")
            page.wait_for_timeout(300)
            st_off = page.evaluate(EVENT_JS)
            check("철회(거부) 클릭: consent=denied · optout=1 · 로컬 통계 삭제",
                  st_off["consent"] == "denied" and st_off["optout"] == "1" and st_off["analyticsRaw"] is None,
                  str(st_off)[:160])
            prod_log.clear()
            page.goto(ORIGIN + "/ko/", wait_until="load")
            page.wait_for_timeout(500)
            st_off2 = page.evaluate(EVENT_JS)
            check("철회 후 리로드(운영 호스트): gtag.js 0건 · dataLayer 없음 · 로컬 통계 0건 · 배너 자동 표시 0",
                  not ga4_js(prod_log) and st_off2["gtag"] == "undefined" and st_off2["dataLayerType"] == "undefined"
                  and (st_off2["stats"] is None or st_off2["stats"]["pageviews"]["total"] == 0)
                  and st_off2["banner"] is False and st_off2["launcher"] is True,
                  f"js={ga4_js(prod_log)} stats={st_off2['stats']}")

            # 설정 버튼 → 허용(재동의) → 리로드 1회
            page.click("#nx-consent-open")
            page.wait_for_timeout(150)
            page.click("#nx-consent-allow")
            page.wait_for_timeout(500)
            check("재허용 클릭: gtag.js 1회 로드", len(ga4_js(prod_log)) == 1, str(ga4_js(prod_log)))
            prod_log.clear()
            page.goto(ORIGIN + "/ko/", wait_until="load")
            page.wait_for_timeout(600)
            st_on2 = page.evaluate(EVENT_JS)
            pv2 = [e for e in st_on2["events"] if e[1] == "page_view"]
            check("재허용 후 리로드(운영 호스트): gtag.js 1회 · page_view 1회",
                  ga4_js(prod_log) == [GTAG_URL] and len(pv2) == 1, f"js={ga4_js(prod_log)} pv={len(pv2)}")

            # 독립 허브 /codes/ — 운영 호스트에서 로더 1회 + page_view
            prod_log.clear()
            page.goto(ORIGIN + "/codes/", wait_until="load")
            page.wait_for_timeout(600)
            st_c = page.evaluate(EVENT_JS)
            pv_c = [e for e in st_c["events"] if e[1] == "page_view"]
            check("운영 호스트 /codes/: gtag.js 1회 · page_view 1회 · page_location=/codes/",
                  ga4_js(prod_log) == [GTAG_URL] and len(pv_c) == 1
                  and pv_c[0][2].get("page_location") == ORIGIN + "/codes/",
                  f"js={ga4_js(prod_log)} pv={len(pv_c)} payload={pv_c[:1]}")
            ctx.close()

            # ==============================================================
            # C-2. 첫 방문에서 바로 거부 → gtag.js 0건 · 배너 닫힘(설정 버튼만)
            # ==============================================================
            prod_log.clear()
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", prod_route)
            page = ctx.new_page()
            page.goto(ORIGIN + "/ko/", wait_until="load")
            page.wait_for_timeout(400)
            check("첫 방문 거부 전: 배너 표시 · gtag.js 0건",
                  page.locator("#nx-consent-deny").is_visible() and not ga4_js(prod_log))
            page.click("#nx-consent-deny")
            page.wait_for_timeout(400)
            st_deny = page.evaluate(EVENT_JS)
            check("첫 방문 거부 클릭: gtag.js 0건 · gtag 없음 · consent=denied · optout=1 · 설정 버튼만",
                  not ga4_js(prod_log) and st_deny["gtag"] == "undefined" and st_deny["consent"] == "denied"
                  and st_deny["optout"] == "1" and st_deny["banner"] is False and st_deny["launcher"] is True,
                  f"js={ga4_js(prod_log)} st={st_deny['consent']}/{st_deny['optout']}")
            page.reload(wait_until="load")
            page.wait_for_timeout(400)
            st_deny2 = page.evaluate(EVENT_JS)
            check("거부 후 리로드: gtag.js 0건 · 배너 자동 표시 0 · 설정 버튼 유지",
                  not ga4_js(prod_log) and st_deny2["banner"] is False and st_deny2["launcher"] is True)
            ctx.close()

            # ==============================================================
            # D. DNT · GPC → gtag.js 0건 · 배너도 0건
            # ==============================================================
            for label, init_js in (
                ("DNT", "Object.defineProperty(Navigator.prototype, 'doNotTrack', {get: () => '1', configurable: true});"),
                ("GPC", "Object.defineProperty(Navigator.prototype, 'globalPrivacyControl', {get: () => true, configurable: true});"),
            ):
                prod_log.clear()
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                ctx.add_init_script(init_js)
                ctx.route("**/*", prod_route)
                page = ctx.new_page()
                page.goto(ORIGIN + "/ko/", wait_until="load")
                page.wait_for_timeout(500)
                st_d = page.evaluate(EVENT_JS)
                check(f"{label}(운영 호스트): gtag.js 0건 · dataLayer 없음 · page_view 0 · 배너/버튼 0",
                      not ga4_js(prod_log) and st_d["gtag"] == "undefined" and st_d["dataLayerType"] == "undefined"
                      and st_d["banner"] is False and st_d["launcher"] is False,
                      f"js={ga4_js(prod_log)} st={st_d['gtag']}/{st_d['dataLayerType']}/{st_d['banner']}")
                ctx.close()

            browser.close()
    finally:
        if server:
            server.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n[091-A e2e] {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
