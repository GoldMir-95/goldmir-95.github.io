#!/usr/bin/env python3
"""TIERQ 컷오버 직후 라이브 스모크 체크 (읽기 전용 HTTP 점검 · 208-A Queue 2).

    python3 scripts/smoke_tierq_cutover.py
    python3 scripts/smoke_tierq_cutover.py --site-origin https://tierq.pages.dev --api-origin https://tierq-api.vercel.app
    # 컷오버 전 현행 도메인 대상 드라이런(구 빌드는 TIERQ 타이틀·events meta 가 없으므로 플래그 허용):
    python3 scripts/smoke_tierq_cutover.py --site-origin https://goldmir-95.github.io \
        --api-origin https://goldmir-95-github-io.vercel.app --expect-brand NEXA --allow-legacy-meta
    # 선택: 실제 적재 확인용 테스트 페이지뷰 1건 전송(is_test:true · 기본 꺼짐):
    python3 scripts/smoke_tierq_cutover.py --send-test-pageview

안전 설계
  · 기본 실행은 읽기 전용(GET · OPTIONS)뿐입니다. POST 는 `--send-test-pageview` 를 명시했을 때만
    `is_test: true` 본문으로 `/api/events/pageview` 에 1건 보냅니다.
  · 비밀값·토큰을 읽지도 쓰지도 않으며, 응답 본문은 성공 여부 확인에 필요한 필드만 요약합니다.
  · 211-A: Cloudflare 첫 배포 직후 엣지 전파 지연으로 일시적인 HTTP 522 가 돌아오면 3초 대기 후 1회만
    재시도합니다(다른 상태 코드·네트워크 오류는 재시도 없이 그대로 FAIL 로 기록).
  · 점검 항목
      ① 사이트 홈 200 · <title> 브랜드 · canonical 호스트 · <meta name="nexa-search-api"> · <meta name="nexa-events-api">
      ② sitemap.xml 200 · site-origin URL 비중 100%
      ③ 통합검색 GET 200 (+X-Search-Items) · OPTIONS 허용 Origin 204 / 비허용 403 CORS
      ④ 이벤트 pageview OPTIONS 허용 204 / 비허용 403 CORS
      ⑤ (--send-test-pageview 시에만) POST /api/events/pageview is_test:true → 202 + stored:true
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
import uuid

DEFAULT_SITE_ORIGIN = "https://tierq.pages.dev"
DEFAULT_API_ORIGIN = "https://tierq-api.vercel.app"
DEFAULT_EXPECT_BRAND = "TIERQ"
EVIL_ORIGIN = "https://evil.example.com"
USER_AGENT = "tierq-cutover-smoke/1.0 (read-only check)"
# 211-A: Cloudflare 첫 배포 직후 엣지 전파 지연으로 일시적으로 HTTP 522 가 돌아올 수 있다(Origin Timeout).
#        그 경우에만 3초 기다렸다가 1회 재시도한다(그 외 상태·오류는 기존처럼 즉시 반환).
RETRY_STATUSES = frozenset({522})
RETRY_DELAY_SECONDS = 3.0

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
CANONICAL_RE = re.compile(
    r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)["\']'
    r'|<link[^>]+href=["\']([^"\']+)["\'][^>]*rel=["\']canonical["\']',
    re.I,
)
META_RE = re.compile(
    r'<meta[^>]+name=["\'](?P<name>[^"\']+)["\'][^>]*content=["\'](?P<content>[^"\']*)["\']'
    r'|<meta[^>]+content=["\'](?P<content2>[^"\']*)["\'][^>]*name=["\'](?P<name2>[^"\']+)["\']',
    re.I,
)
LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)


def _origin(value: str) -> str:
    return str(value or "").strip().rstrip("/")


def _host(origin: str) -> str:
    m = re.match(r"^https?://([^/]+)", origin)
    return m.group(1).lower() if m else ""


def _request_once(url: str, *, method: str = "GET", headers: dict | None = None,
                  body: bytes | None = None, timeout: float = 20.0):
    """1회 시도 — (status, lower_headers, text, error). HTTP 오류도 예외 없이 상태로 돌려줍니다."""
    h = {
        "User-Agent": USER_AGENT,
        "Accept-Encoding": "identity",
        "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.8",
    }
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            text = raw.decode("utf-8", "replace")
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, text, None
    except urllib.error.HTTPError as exc:
        raw = exc.read() if hasattr(exc, "read") else b""
        text = raw.decode("utf-8", "replace") if raw else ""
        hdrs = {k.lower(): v for k, v in (exc.headers.items() if exc.headers else [])}
        return exc.code, hdrs, text, None
    except Exception as exc:  # noqa: BLE001 - 네트워크 실패를 점검 항목 실패로 기록
        return None, {}, "", f"{type(exc).__name__}: {exc}"


def request(url: str, *, method: str = "GET", headers: dict | None = None,
            body: bytes | None = None, timeout: float = 20.0,
            retry_statuses: frozenset | None = None, retry_delay: float | None = None):
    """(status, lower_headers, text, error) — HTTP 522(엣지 전파 지연)는 3초 대기 후 1회만 재시도."""
    statuses = RETRY_STATUSES if retry_statuses is None else retry_statuses
    delay = RETRY_DELAY_SECONDS if retry_delay is None else retry_delay
    out = _request_once(url, method=method, headers=headers, body=body, timeout=timeout)
    if out[0] in statuses:
        time.sleep(delay)
        out = _request_once(url, method=method, headers=headers, body=body, timeout=timeout)
    return out


class Report:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, cid: str, name: str, level: str, detail: str = "") -> None:
        self.rows.append({"id": cid, "name": name, "level": level, "detail": detail})

    def check(self, cid: str, name: str, cond: bool, detail: str = "") -> bool:
        self.add(cid, name, "PASS" if cond else "FAIL", detail)
        return bool(cond)

    def skip(self, cid: str, name: str, detail: str = "") -> None:
        self.add(cid, name, "SKIP", detail)

    def warn(self, cid: str, name: str, detail: str = "") -> None:
        self.add(cid, name, "WARN", detail)

    def counts(self) -> dict:
        out = {"PASS": 0, "WARN": 0, "SKIP": 0, "FAIL": 0}
        for r in self.rows:
            out[r["level"]] = out.get(r["level"], 0) + 1
        return out


def run_smoke(site_origin: str, api_origin: str, expect_brand: str, *,
              timeout: float = 20.0, send_test_pageview: bool = False,
              allow_legacy_meta: bool = False) -> Report:
    site = _origin(site_origin)
    api = _origin(api_origin)
    rep = Report()

    # ------------------------------------------------------------ ① 사이트 홈
    st, hdrs, text, err = request(f"{site}/", timeout=timeout)
    rep.check("1-http", f"GET {site}/ → HTTP 200", st == 200, err or f"status={st}")
    ctype = hdrs.get("content-type", "")
    rep.check("1-html", "홈 Content-Type text/html", "text/html" in ctype.lower(), ctype)

    m = TITLE_RE.search(text or "")
    title = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    # 220-A: 루트 `/` 타이틀은 기본 언어 허브(i18n meta.hub.title ko)로 한국 브랜드명 '티어큐 — …' 를 씁니다.
    brand_names = (expect_brand, "티어큐") if expect_brand.upper() == "TIERQ" else (expect_brand,)
    brand_ok = bool(title) and any(name in title for name in brand_names)
    rep.check("1-title", f"<title> 에 '{expect_brand}' 포함", brand_ok, title[:120])

    cm = CANONICAL_RE.search(text or "")
    canonical = (cm.group(1) or cm.group(2)) if cm else ""
    site_host = _host(site)
    rep.check("1-canonical", f"canonical 호스트 = {site_host}",
              canonical.startswith(site + "/") or canonical == site
              or _host(canonical) == site_host and bool(site_host),
              canonical or "canonical 없음")

    metas = {}
    for mm in META_RE.finditer(text or ""):
        name = (mm.group("name") or mm.group("name2") or "").strip().lower()
        content = (mm.group("content") if mm.group("content") is not None else mm.group("content2")) or ""
        if name:
            metas.setdefault(name, content.strip())

    want_search_meta = f"{api}/api/search/unified"
    got_search = metas.get("nexa-search-api", "")
    rep.check("1-search-meta", f'<meta name="nexa-search-api"> = {want_search_meta}',
              got_search == want_search_meta, got_search or "meta 없음")

    got_events = metas.get("nexa-events-api", "")
    if not got_events:
        if allow_legacy_meta:
            rep.warn("1-events-meta", '<meta name="nexa-events-api"> 없음',
                     "--allow-legacy-meta: 208-A 이전 빌드(컷오버 전 드라이런)로 허용 · chrome.js 호스트 감지 폴백")
        else:
            rep.check("1-events-meta", f'<meta name="nexa-events-api"> = {api}', False,
                      "meta 없음(208-A 빌드 아님)")
    else:
        rep.check("1-events-meta", f'<meta name="nexa-events-api"> = {api}',
                  got_events == api, got_events)

    # ------------------------------------------------------------ ② sitemap.xml
    st, hdrs, text, err = request(f"{site}/sitemap.xml", timeout=timeout)
    rep.check("2-http", f"GET {site}/sitemap.xml → HTTP 200", st == 200, err or f"status={st}")
    locs = LOC_RE.findall(text or "")
    on_site = [u for u in locs if _host(u) == site_host and bool(site_host)]
    ratio = (len(on_site) / len(locs)) if locs else 0.0
    rep.check("2-urls", "sitemap URL 전부 site-origin 호스트",
              bool(locs) and len(on_site) == len(locs),
              f"{len(on_site)}/{len(locs)} ({ratio * 100:.1f}%) · site={site_host}")

    # ------------------------------------------------------------ ③ 통합검색 API
    search_url = f"{api}/api/search/unified?q=%EC%8B%A4%EB%B2%84"
    st, hdrs, text, err = request(
        search_url, headers={"Origin": site, "Accept": "application/json"}, timeout=timeout)
    ok_200 = st == 200
    body_ok = False
    summary = {}
    if ok_200:
        try:
            data = json.loads(text)
            body_ok = data.get("ok") is True
            summary = {"ok": data.get("ok"), "total": data.get("total"), "count": data.get("count")}
        except json.JSONDecodeError:
            body_ok = False
    items = hdrs.get("x-search-items", "")
    items_ok = items.isdigit() and int(items) > 0
    acao = hdrs.get("access-control-allow-origin", "")
    rep.check("3-search-get", "통합검색 GET 200 · ok:true · X-Search-Items>0 · ACAO",
              ok_200 and body_ok and items_ok and acao == site,
              f"status={st} · items={items or '-'} · acao={acao or '-'} · {summary if summary else (err or '')}")

    st, hdrs, _text, err = request(
        f"{api}/api/search/unified", method="OPTIONS",
        headers={"Origin": site, "Access-Control-Request-Method": "GET"}, timeout=timeout)
    acao = hdrs.get("access-control-allow-origin", "")
    rep.check("3-search-options-ok", "통합검색 OPTIONS 허용 Origin → 204 + ACAO",
              st == 204 and acao == site, f"status={st} · acao={acao or '-'} · {err or ''}")

    st, hdrs, _text, err = request(
        f"{api}/api/search/unified", method="OPTIONS",
        headers={"Origin": EVIL_ORIGIN, "Access-Control-Request-Method": "GET"}, timeout=timeout)
    acao = hdrs.get("access-control-allow-origin", "")
    rep.check("3-search-options-deny", "통합검색 OPTIONS 비허용 Origin → 403 · ACAO 없음",
              st == 403 and not acao, f"status={st} · acao={acao or '-'} · {err or ''}")

    # ------------------------------------------------------------ ④ 이벤트 pageview CORS
    st, hdrs, _text, err = request(
        f"{api}/api/events/pageview", method="OPTIONS",
        headers={"Origin": site, "Access-Control-Request-Method": "POST",
                 "Access-Control-Request-Headers": "Content-Type"}, timeout=timeout)
    acao = hdrs.get("access-control-allow-origin", "")
    rep.check("4-events-options-ok", "이벤트 OPTIONS 허용 Origin → 204 + ACAO",
              st == 204 and acao == site, f"status={st} · acao={acao or '-'} · {err or ''}")

    st, hdrs, _text, err = request(
        f"{api}/api/events/pageview", method="OPTIONS",
        headers={"Origin": EVIL_ORIGIN, "Access-Control-Request-Method": "POST"}, timeout=timeout)
    acao = hdrs.get("access-control-allow-origin", "")
    rep.check("4-events-options-deny", "이벤트 OPTIONS 비허용 Origin → 403 · ACAO 없음",
              st == 403 and not acao, f"status={st} · acao={acao or '-'} · {err or ''}")

    # ------------------------------------------------------------ ⑤ (선택) 테스트 페이지뷰
    if not send_test_pageview:
        rep.skip("5-test-pageview", "POST /api/events/pageview (is_test:true)",
                 "--send-test-pageview 미지정 — 읽기 전용만 수행")
        return rep

    payload = json.dumps({
        "browser_id": str(uuid.uuid4()),
        "path": "/ko/",
        "lang": "ko",
        "device_class": "desktop",
        "referrer_host": site_host or None,
        "is_test": True,
    }).encode("utf-8")
    st, hdrs, text, err = request(
        f"{api}/api/events/pageview", method="POST",
        headers={"Origin": site, "Content-Type": "application/json", "Accept": "application/json"},
        body=payload, timeout=timeout)
    acao = hdrs.get("access-control-allow-origin", "")
    out = {}
    try:
        out = json.loads(text) if text else {}
    except json.JSONDecodeError:
        out = {}
    detail = {
        "status": st, "ok": out.get("ok"), "stored": out.get("stored"),
        "storage": out.get("storage"), "error_code": out.get("error_code"),
        "acao": acao or None,
    }
    rep.check("5-test-pageview", "테스트 pageview is_test:true → 202 · stored:true · ACAO",
              st == 202 and out.get("ok") is True and out.get("stored") is True and acao == site,
              json.dumps(detail, ensure_ascii=False) + (f" · {err}" if err else ""))
    return rep


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="TIERQ 컷오버 라이브 스모크 체크 (읽기 전용 · POST 는 --send-test-pageview 시에만)")
    ap.add_argument("--site-origin", default=DEFAULT_SITE_ORIGIN,
                    help=f"정적 사이트 origin (기본 {DEFAULT_SITE_ORIGIN})")
    ap.add_argument("--api-origin", default=DEFAULT_API_ORIGIN,
                    help=f"API origin (기본 {DEFAULT_API_ORIGIN})")
    ap.add_argument("--expect-brand", default=DEFAULT_EXPECT_BRAND,
                    help=f"<title> 에서 기대하는 브랜드 문구 (기본 {DEFAULT_EXPECT_BRAND}; 컷오버 전 드라이런은 NEXA)")
    ap.add_argument("--timeout", type=float, default=20.0, help="요청 타임아웃 초 (기본 20)")
    ap.add_argument("--allow-legacy-meta", action="store_true",
                    help="<meta name=\"nexa-events-api\"> 없음을 WARN 으로 허용(208-A 이전 빌드 드라이런 전용)")
    ap.add_argument("--send-test-pageview", action="store_true",
                    help="POST /api/events/pageview 에 is_test:true 테스트 1건 전송(기본 꺼짐)")
    ap.add_argument("--json", action="store_true", help="결과를 JSON 으로 출력")
    args = ap.parse_args(argv)

    rep = run_smoke(
        args.site_origin, args.api_origin, args.expect_brand,
        timeout=args.timeout, send_test_pageview=args.send_test_pageview,
        allow_legacy_meta=args.allow_legacy_meta,
    )
    counts = rep.counts()
    if args.json:
        print(json.dumps({
            "site_origin": _origin(args.site_origin),
            "api_origin": _origin(args.api_origin),
            "expect_brand": args.expect_brand,
            "counts": counts,
            "checks": rep.rows,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"[smoke] site={_origin(args.site_origin)} api={_origin(args.api_origin)} "
              f"brand={args.expect_brand} · mode={'READ+TEST-POST' if args.send_test_pageview else 'READ-ONLY'}")
        for row in rep.rows:
            mark = {"PASS": "PASS", "FAIL": "FAIL", "WARN": "WARN", "SKIP": "SKIP"}[row["level"]]
            print(f"{mark} {row['id']} {row['name']}"
                  + (f" — {row['detail']}" if row["detail"] else ""))
        print(f"[smoke] PASS {counts.get('PASS', 0)} · WARN {counts.get('WARN', 0)} · "
              f"SKIP {counts.get('SKIP', 0)} · FAIL {counts.get('FAIL', 0)}")
    return 0 if counts.get("FAIL", 0) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
