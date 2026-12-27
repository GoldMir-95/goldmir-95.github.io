#!/usr/bin/env python3
"""NEXA 실서비스 런칭 1일차 스모크 체커 (160-A).

실배포 도메인을 넣고 실행하면 7개 경로를 병렬로 확인한다 (기본 예산 10초):
    /robots.txt  /sitemap.xml  /api/health  /ko/  /silver-palace/  /tft/  /lol/

무엇을 보는가
-------------
· HTTP 200 (리다이렉트 추적 후 최종 상태)
· /robots.txt   : User-agent · Sitemap(http URL) · 전체 차단 Disallow:/ 금지
· /sitemap.xml  : XML 파싱 · <urlset> · <loc> http(s) URL 1개 이상
· /api/health   : JSON · ok=true · status(ok|degraded) · mode(production_ready|fallback_safe) ·
                  env.present/missing 형식 · 비밀값·PII 미노출
· HTML 4 허브   : <title> · meta description · canonical · og:url(=canonical) · og:title ·
                  og:image · <html lang> · JSON-LD(파싱 성공 + schema.org @context) · PII 미노출
· PII 미노출    : 이메일(사이트 공개 제보 연락처 goldmir100@gmail.com 만 허용) · 휴대폰·유선 전화 ·
                  주민등록번호 · 카드번호 · JWT · 비밀키 패턴

사용 예
-------
  python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://goldmir-95.github.io
  python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://<도메인> --timeout 10 --json
  python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url http://127.0.0.1:8000 --timeout 2 --json

종료 코드: 0 = 전부 통과 · 1 = 하나 이상 실패 · 2 = 사용법/URL 오류
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

DEFAULT_TIMEOUT = 10.0
DEFAULT_UA = "NEXA-Day1-Smoke/160A (+https://goldmir-95.github.io)"
MAX_BODY_BYTES = 2_000_000

PATHS = ["/robots.txt", "/sitemap.xml", "/api/health", "/ko/", "/silver-palace/", "/tft/", "/lol/"]
HTML_PATHS = ("/ko/", "/silver-palace/", "/tft/", "/lol/")

# 사이트 제보 모달에 공개된 운영 연락처 — 이 주소 하나만 허용한다 (그 외 이메일은 PII 노출).
ALLOWED_PUBLIC_EMAILS = frozenset({"goldmir100@gmail.com"})

# PII·비밀값 패턴. (이름, 정규식, 알려진 공개값 허용 여부)
PII_PATTERNS = (
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("phone_kr", re.compile(r"(?<!\d)01[016789][-\s]?\d{3,4}[-\s]?\d{4}(?!\d)")),
    ("phone_tel", re.compile(r"(?<!\d)0\d{1,2}[-\s]\d{3,4}[-\s]\d{4}(?!\d)")),
    ("rrn", re.compile(r"(?<!\d)\d{6}[-\s]\d{7}(?!\d)")),
    ("card", re.compile(r"(?<!\d)\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}(?!\d)")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{8,}")),
    ("secret", re.compile(r"(?:sb_secret_[A-Za-z0-9_-]{8,}|sk_live_[A-Za-z0-9]{8,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")),
)


def _mask(value: str) -> str:
    """리포트에 PII 원문을 다시 싣지 않는다."""
    v = str(value)
    if len(v) <= 4:
        return "*" * len(v)
    return v[:2] + "*" * max(2, len(v) - 4) + v[-2:]


def scan_pii(text: str, allowed_emails: frozenset[str] = ALLOWED_PUBLIC_EMAILS) -> list[dict]:
    """텍스트에서 PII·비밀값 패턴을 찾아 [{kind, masked}] 로 돌려준다 (최대 8건)."""
    hits: list[dict] = []
    allowed = {e.lower() for e in allowed_emails}
    for kind, rx in PII_PATTERNS:
        for m in rx.finditer(text or ""):
            val = m.group(0)
            if kind == "email" and val.lower() in allowed:
                continue
            hits.append({"kind": kind, "masked": _mask(val)})
            if len(hits) >= 8:
                return hits
    return hits


def _normalize_base(url: str) -> str | None:
    u = (url or "").strip()
    parts = urlsplit(u)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    path = parts.path.rstrip("/")
    return f"{parts.scheme}://{parts.netloc}{path}"


def _fetch(url: str, timeout: float, ua: str = DEFAULT_UA) -> dict:
    """GET 1건. 예외를 삼키고 상태·본문·오류를 dict 로 돌려준다."""
    req = urllib.request.Request(
        url, headers={"User-Agent": ua, "Accept": "*/*", "Cache-Control": "no-cache"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_BODY_BYTES + 1)
            truncated = len(raw) > MAX_BODY_BYTES
            raw = raw[:MAX_BODY_BYTES]
            charset = resp.headers.get_content_charset() or "utf-8"
            body = raw.decode(charset, errors="replace")
            return {
                "ok": True, "status": int(resp.status),
                "content_type": resp.headers.get("Content-Type", ""),
                "final_url": resp.geturl(), "body": body, "bytes": len(raw),
                "truncated": truncated, "error": None,
                "elapsed_ms": int((time.monotonic() - t0) * 1000),
            }
    except urllib.error.HTTPError as exc:
        return {
            "ok": False, "status": int(exc.code), "content_type": exc.headers.get("Content-Type", "") if exc.headers else "",
            "final_url": url, "body": "", "bytes": 0, "truncated": False,
            "error": f"HTTP {exc.code}", "elapsed_ms": int((time.monotonic() - t0) * 1000),
        }
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return {
            "ok": False, "status": None, "content_type": "", "final_url": url, "body": "", "bytes": 0,
            "truncated": False, "error": f"요청 실패: {reason}",
            "elapsed_ms": int((time.monotonic() - t0) * 1000),
        }


def check_robots(res: dict) -> list[str]:
    errs: list[str] = []
    text = res.get("body") or ""
    if not re.search(r"(?im)^\s*user-agent\s*:", text):
        errs.append("robots.txt: User-agent 지시문 없음")
    if not re.search(r"(?im)^\s*sitemap\s*:\s*https?://\S+", text):
        errs.append("robots.txt: Sitemap: https://... 줄 없음")
    if re.search(r"(?im)^\s*disallow\s*:\s*/\s*$", text):
        errs.append("robots.txt: 전체 차단(Disallow: /) 규칙이 있음")
    return errs


def check_sitemap(res: dict) -> list[str]:
    errs: list[str] = []
    try:
        root = ET.fromstring(res.get("body") or "")
    except ET.ParseError as exc:
        return [f"sitemap.xml: XML 파싱 실패 ({exc})"]
    tag = root.tag.split("}")[-1]
    if tag != "urlset":
        errs.append(f"sitemap.xml: 루트 태그가 urlset 이 아님 ({tag})")
    locs = [(el.text or "").strip() for el in root.iter() if isinstance(el.tag, str) and el.tag.split("}")[-1] == "loc"]
    locs = [u for u in locs if u]
    if not locs:
        errs.append("sitemap.xml: <loc> URL 이 없음")
    bad = [u for u in locs if not re.match(r"^https?://", u)]
    if bad:
        errs.append(f"sitemap.xml: 절대 http(s) URL 이 아닌 <loc> {len(bad)}건")
    return errs


def check_health(res: dict) -> list[str]:
    errs: list[str] = []
    try:
        data = json.loads(res.get("body") or "")
    except json.JSONDecodeError as exc:
        return [f"api/health: JSON 파싱 실패 ({exc})"]
    if not isinstance(data, dict):
        return ["api/health: JSON 객체가 아님"]
    if data.get("ok") is not True:
        errs.append(f"api/health: ok 가 true 가 아님 ({data.get('ok')!r})")
    if data.get("status") not in ("ok", "degraded"):
        errs.append(f"api/health: status 값 이상 ({data.get('status')!r})")
    if data.get("mode") not in ("production_ready", "fallback_safe"):
        errs.append(f"api/health: mode 값 이상 ({data.get('mode')!r})")
    env = data.get("env")
    if not isinstance(env, dict) or not isinstance(env.get("present"), list) or not isinstance(env.get("missing"), list):
        errs.append("api/health: env.present / env.missing 목록 형식 오류")
    elif any(not isinstance(x, str) or "=" in x or " " in x for x in env["present"] + env["missing"]):
        errs.append("api/health: env 목록에 환경변수 이름이 아닌 값이 섞임")
    return errs


def _parse_json_ld(html: str) -> tuple[list[dict], list[str]]:
    errs: list[str] = []
    blocks = re.findall(
        r'<script[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I)
    if not blocks:
        return [], ["JSON-LD(application/ld+json) 블록 없음"]
    parsed: list[dict] = []
    for i, block in enumerate(blocks):
        try:
            obj = json.loads(block.strip())
        except json.JSONDecodeError as exc:
            errs.append(f"JSON-LD 블록 {i + 1} 파싱 실패 ({exc})")
            continue
        if not isinstance(obj, dict):
            errs.append(f"JSON-LD 블록 {i + 1} 이 객체가 아님")
            continue
        ctx = obj.get("@context")
        if not ctx or "schema.org" not in str(ctx):
            errs.append(f"JSON-LD 블록 {i + 1}: schema.org @context 없음")
            continue
        graph = obj.get("@graph")
        if not (obj.get("@type") or (isinstance(graph, list) and graph)):
            errs.append(f"JSON-LD 블록 {i + 1}: @type/@graph 없음")
            continue
        parsed.append(obj)
    return parsed, errs


def _attr(content: str, pattern: str) -> str | None:
    m = re.search(pattern, content, re.S | re.I)
    if not m:
        return None
    for g in m.groups():
        if g is not None:
            return g.strip()
    return None


def check_html(res: dict, path: str, base: str) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []
    html = res.get("body") or ""

    title = _attr(html, r"<title[^>]*>(.*?)</title>")
    if not title:
        errs.append("title 없음/비어 있음")

    desc = _attr(html, r'<meta[^>]*name\s*=\s*["\']description["\'][^>]*content\s*=\s*["\']([^"\']*)["\']')
    if desc is None:
        desc = _attr(html, r'<meta[^>]*content\s*=\s*["\']([^"\']*)["\'][^>]*name\s*=\s*["\']description["\']')
    if not desc:
        errs.append("meta description 없음/비어 있음")

    canonical = _attr(html, r'<link[^>]*rel\s*=\s*["\']canonical["\'][^>]*href\s*=\s*["\']([^"\']+)["\']')
    if canonical is None:
        canonical = _attr(html, r'<link[^>]*href\s*=\s*["\']([^"\']+)["\'][^>]*rel\s*=\s*["\']canonical["\']')
    if not canonical:
        errs.append("canonical 링크 없음")
    else:
        cparts = urlsplit(canonical)
        if cparts.scheme not in ("http", "https") or not cparts.netloc:
            errs.append(f"canonical 이 절대 URL 이 아님 ({canonical})")
        elif cparts.path.rstrip("/") != path.rstrip("/") and cparts.path != path:
            errs.append(f"canonical 경로 불일치 ({cparts.path} != {path})")
        bparts = urlsplit(base)
        if cparts.netloc and cparts.netloc != bparts.netloc:
            warns.append(f"canonical 호스트({cparts.netloc})가 대상 호스트({bparts.netloc})와 다름")

    og_url = _attr(html, r'<meta[^>]*property\s*=\s*["\']og:url["\'][^>]*content\s*=\s*["\']([^"\']+)["\']')
    if not og_url:
        errs.append("og:url 없음")
    elif canonical and og_url != canonical:
        errs.append("og:url != canonical")

    if not _attr(html, r'<meta[^>]*property\s*=\s*["\']og:title["\'][^>]*content\s*=\s*["\']([^"\']+)["\']'):
        errs.append("og:title 없음")
    if not _attr(html, r'<meta[^>]*property\s*=\s*["\']og:image["\'][^>]*content\s*=\s*["\']([^"\']+)["\']'):
        errs.append("og:image 없음")

    lang = _attr(html, r"<html[^>]*\blang\s*=\s*[\"']([^\"']+)[\"']")
    if not lang:
        errs.append("<html lang> 없음")

    _parsed, ld_errs = _parse_json_ld(html)
    errs.extend(ld_errs)
    return errs, warns


def run_checks(base: str, timeout: float, ua: str = DEFAULT_UA) -> dict:
    """7개 경로를 병렬 점검하고 리포트 dict 를 돌려준다."""
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    t0 = time.monotonic()
    deadline = t0 + timeout

    def one(path: str) -> dict:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return {"path": path, "ok": False, "status": None, "elapsed_ms": 0, "bytes": 0,
                    "errors": [f"시간 예산({timeout}s) 소진 — 요청 미시작"], "warnings": [], "pii_hits": []}
        url = urljoin(base + "/", path.lstrip("/"))
        res = _fetch(url, timeout=remaining, ua=ua)
        entry = {
            "path": path, "status": res["status"], "elapsed_ms": res["elapsed_ms"], "bytes": res["bytes"],
            "errors": [], "warnings": [], "pii_hits": [],
        }
        if res["status"] != 200:
            entry["errors"].append(res["error"] or f"HTTP {res['status']}")
        elif path == "/robots.txt":
            entry["errors"].extend(check_robots(res))
        elif path == "/sitemap.xml":
            entry["errors"].extend(check_sitemap(res))
        elif path == "/api/health":
            entry["errors"].extend(check_health(res))
        elif path in HTML_PATHS:
            errs, warns = check_html(res, path, base)
            entry["errors"].extend(errs)
            entry["warnings"].extend(warns)
        if res["status"] == 200:
            hits = scan_pii(res.get("body") or "")
            if hits:
                entry["pii_hits"] = hits
                kinds = ", ".join(sorted({h["kind"] for h in hits}))
                entry["errors"].append(f"PII/비밀값 노출 의심 패턴 {len(hits)}건 ({kinds})")
            if res.get("truncated"):
                entry["warnings"].append(f"본문이 {MAX_BODY_BYTES}바이트에서 잘려 pii/구조 검사가 부분적임")
        entry["ok"] = res["status"] == 200 and not entry["errors"]
        return entry

    with ThreadPoolExecutor(max_workers=len(PATHS)) as ex:
        checks = list(ex.map(one, PATHS))

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    passed = sum(1 for c in checks if c["ok"])
    return {
        "ok": passed == len(checks),
        "url": base,
        "started_at": started_at,
        "elapsed_ms": elapsed_ms,
        "timeout_sec": timeout,
        "summary": {"total": len(checks), "passed": passed, "failed": len(checks) - passed},
        "checks": checks,
    }


def format_text(report: dict) -> str:
    verdict = "PASS" if report["ok"] else "FAIL"
    s = report["summary"]
    lines = [f"[day1] {report['url']} — {verdict} ({s['passed']}/{s['total']}) · "
             f"{report['elapsed_ms'] / 1000:.2f}s / 예산 {report['timeout_sec']:g}s"]
    for c in report["checks"]:
        mark = "✓" if c["ok"] else "✗"
        status = c["status"] if c["status"] is not None else "ERR"
        lines.append(f"  {mark} {c['path']} {status} ({c['elapsed_ms'] / 1000:.2f}s)")
        for e in c["errors"]:
            lines.append(f"      - {e}")
        for w in c["warnings"]:
            lines.append(f"      · {w}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="NEXA 런칭 1일차 스모크 체커 — 7개 경로 HTTP 200·메타태그·JSON-LD·PII 미노출 (160-A)")
    ap.add_argument("--url", required=True, help="실배포 도메인 (예: https://goldmir-95.github.io)")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT,
                    help="전체 점검 시간 예산(초). 기본 10 — 7개 경로를 병렬로 요청한다")
    ap.add_argument("--json", action="store_true", help="기계 판독용 JSON 리포트 출력")
    ap.add_argument("--user-agent", default=DEFAULT_UA, help="요청 User-Agent")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    base = _normalize_base(args.url)
    if not base:
        print(f"[day1] ERROR: --url 이 http(s) URL 이 아닙니다: {args.url!r}", file=sys.stderr)
        return 2
    if args.timeout <= 0:
        print("[day1] ERROR: --timeout 은 0보다 커야 합니다", file=sys.stderr)
        return 2
    report = run_checks(base, args.timeout, args.user_agent)
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(format_text(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
