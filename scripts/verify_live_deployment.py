#!/usr/bin/env python3
"""NEXA 165-A — 실배포 직후 1-Click 스모크 검증기.

배포 직후 `--url` 하나로 5개 묶음을 10초 안에 일괄 검증한다.

    python3 scripts/verify_live_deployment.py --url https://nexa.example.com
    python3 scripts/verify_live_deployment.py --url https://nexa.example.com --json
    python3 scripts/verify_live_deployment.py --url https://nexa.example.com --budget 10 --timeout 3

검증 항목
--------
① `/api/health` 200 — JSON `ok: true` (시트·Supabase 환경변수 누락이어도 200 JSON 이면 통과)
② `/sitemap.xml` · `/robots.txt` — 200 + XML urlset / User-agent·Sitemap(또는 Disallow: /api/)
③ 3대 허브 핵심 JSON 5종 정상 로드 —
     duo-synergy (`duos`·`champion_reverse_index`) · matchup-counters (`champions`)
     · account-optimizer (`characters`·`vitality`) · patch-digest (비어 있지 않은 JSON)
     · meta.json (`decks` 또는 `sections`/`meta.sections`)
   후보 경로를 순서대로 시도해 처음 성공한 URL 을 기록한다(배포 트랙에 따라 경로가 갈릴 수 있음).
④ `/api/events/search` PII 35+ 차단 — 35+ PII 변형을 POST 해 전부 `pii_blocked: true` ·
   `query_norm: null` · `zero_result_query: null`, 원문 미반향. 정상 검색어 1건은 통과(과차단 0) 확인.
⑤ `/api/overlay/v1/{game}` (tft·lol·silver-palace) — 200 · 본문 50KB(51,200 B) 미만 · ETag 존재 ·
   `If-None-Match` 재요청 304 빈 본문. 지원하지 않는 게임은 404.

예산
----
`--budget`(기본 10초)은 시작 시점부터의 전체 마감 시간이다. 남은 예산을 넘지 않게 요청 타임아웃을
줄이고, 예산이 끝난 뒤의 항목은 실행하지 않고 FAIL(예산 초과)로 표시한다. 외부 라이브러리 없이
표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit

KST = timezone(timedelta(hours=9))
UA = "nexa-live-smoke/1.0 (+https://goldmir-95.github.io/)"

DEFAULT_TIMEOUT = 3.0
DEFAULT_BUDGET = 10.0
OVERLAY_MAX_BYTES = 50 * 1024          # 50KB = 51,200 B (API 계약: < 50KB)
OVERLAY_GAMES = ("tft", "lol", "silver-palace")
PII_WORKERS = 8
MAX_JSON_BYTES = 8 * 1024 * 1024       # 허브 JSON 안전 상한(8MB)

# 3대 허브 핵심 JSON — 키, 후보 경로(순서대로 시도), 허브 표기
HUB_JSON_MANIFEST: tuple[dict, ...] = (
    {"key": "duo-synergy", "hub": "lol",
     "candidates": ("/data/lol/duo-synergy.json",)},
    {"key": "matchup-counters", "hub": "lol",
     "candidates": ("/data/lol/matchup-counters.json",)},
    {"key": "account-optimizer", "hub": "silver-palace",
     "candidates": ("/data/game-data/silver-palace/account-optimizer.json",
                    "/assets/data/game-data/silver-palace/account-optimizer.json",
                    "/data/silver-palace/account-optimizer.json")},
    {"key": "patch-digest", "hub": "lol/tft",
     "candidates": ("/data/generated/patch-digest.json",
                    "/data/lol/patch-digest.json",
                    "/data/tft/patch-digest.json",
                    "/data/patch-digest.json")},
    {"key": "meta.json", "hub": "tft/silver-palace",
     "candidates": ("/data/tft/meta.json",
                    "/data/game-data/silver-palace/meta.json",
                    "/assets/data/game-data/silver-palace.json")},
)

# PII 35+ 변형 — tests/149c/test_149c_nextjs_prod_e2e.py 의 PII_35_CASES 와 같은 목록.
# (이메일·전화·URL·주민번호·카드번호 — Next.js sanitizeQuery 가 전부 차단해야 한다)
PII_CASES: tuple[str, ...] = (
    "user@example.com", "a+b@sub.domain.co.kr", "TEST@GMAIL.COM", "a @ naver . com",
    "원신 문의 foo@daum.net", "x_y@kakao.com", "admin@nexa.io",
    "010-1234-5678", "01012345678", "010 1234 5678", "010.1234.5678",
    "+82-10-9876-5432", "+82 10 1111 2222", "02-123-4567", "031-987-6543",
    "(415) 555-0199", "문의 010-9999-8888",
    "https://evil.example/a?b=1", "http://localhost:3000/api", "www.example.com/login",
    "ftp://files.example.org", "//cdn.example.com/x.js", "javascript:alert(1)",
    "data:text/html,<script>1</script>", "bit.ly/3xYzAb", "naver.com/user/1",
    "900101-1234567", "9001011234567", "020505-3456789", "951212 2345678", "문의 880101-1111111",
    "4111-1111-1111-1111", "4111111111111111", "5500 0000 0000 0004",
    "3528-1234-5678-9012", "결제 4532-0151-1283-0366",
)
PII_CONTROL_QUERY = "리그 오브 레전드"


class Deadline:
    """전체 예산(초)을 추적한다. 남은 예산이 없으면 None."""

    def __init__(self, budget_s: float):
        self.budget_s = float(budget_s)
        self.started = time.monotonic()

    def elapsed(self) -> float:
        return time.monotonic() - self.started

    def remaining(self) -> float:
        return self.budget_s - self.elapsed()

    def expired(self) -> bool:
        return self.remaining() <= 0.02


def normalize_base_url(url: str) -> str:
    """--url 을 scheme://host[/prefix] (끝 슬래시 없음)으로 정규화한다."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError(f"--url 은 http(s)://host 형식이어야 합니다: {url!r}")
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def http_request(url: str, *, method: str = "GET", body: bytes | None = None,
                 headers: dict[str, str] | None = None, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """단일 HTTP 요청. 실패해도 예외를 던지지 않고 결과 dict 로 돌려준다."""
    req_headers = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=body, method=method, headers=req_headers)
    t0 = time.monotonic()

    def _elapsed_ms() -> int:
        return int((time.monotonic() - t0) * 1000)

    try:
        with urllib.request.urlopen(req, timeout=max(0.05, timeout)) as resp:
            data = b""
            if method != "HEAD":
                data = resp.read()
            return {"status": resp.status, "headers": {k: v for k, v in resp.headers.items()},
                    "body": data, "elapsed_ms": _elapsed_ms(), "error": None}
    except urllib.error.HTTPError as exc:
        try:
            data = exc.read()
        except Exception:  # noqa: BLE001 - 본문을 못 읽어도 상태 코드는 남긴다
            data = b""
        hdrs = {k: v for k, v in exc.headers.items()} if exc.headers else {}
        return {"status": exc.code, "headers": hdrs, "body": data,
                "elapsed_ms": _elapsed_ms(), "error": None}
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError, ValueError) as exc:
        return {"status": None, "headers": {}, "body": b"",
                "elapsed_ms": _elapsed_ms(), "error": str(exc)[:200]}


def _header(headers: dict, name: str) -> str | None:
    for k, v in headers.items():
        if k.lower() == name.lower():
            return v
    return None


def _check(cid: str, label: str, ok: bool, *, url: str | None = None, http: int | None = None,
           detail: str = "", elapsed_ms: int | None = None, extra: dict | None = None) -> dict:
    out = {"id": cid, "label": label, "status": "PASS" if ok else "FAIL",
           "url": url, "http": http, "detail": detail}
    if elapsed_ms is not None:
        out["elapsed_ms"] = elapsed_ms
    if extra:
        out["extra"] = extra
    return out


# --------------------------------------------------------------------------- #
# ① /api/health
# --------------------------------------------------------------------------- #
def check_health(base: str, deadline: Deadline, timeout: float) -> dict:
    url = f"{base}/api/health"
    if deadline.expired():
        return _check("health", "① /api/health 200", False, url=url, detail="예산 초과로 실행하지 못함")
    r = http_request(url, timeout=min(timeout, deadline.remaining()))
    if r["error"]:
        return _check("health", "① /api/health 200", False, url=url, detail=f"요청 실패: {r['error']}", elapsed_ms=r["elapsed_ms"])
    ok_status = r["status"] == 200
    body = None
    try:
        body = json.loads(r["body"].decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        body = None
    ok_json = isinstance(body, dict)
    ok_flag = ok_json and body.get("ok") is True
    no_leak = ok_json and body.get("secrets_exposed") not in (True, "true", 1)
    ok = ok_status and ok_flag and no_leak
    detail = f"HTTP {r['status']}"
    if ok_json:
        detail += f" · ok={body.get('ok')} · status={body.get('status')} · mode={body.get('mode')}"
    elif r["status"] == 200:
        detail += " · JSON 파싱 실패"
    if not no_leak:
        detail += " · secrets_exposed=true(비밀키 노출 의심)"
    return _check("health", "① /api/health 200", ok, url=url, http=r["status"], detail=detail,
                  elapsed_ms=r["elapsed_ms"],
                  extra={"ok": body.get("ok") if ok_json else None,
                         "status": body.get("status") if ok_json else None})


# --------------------------------------------------------------------------- #
# ② /sitemap.xml · /robots.txt
# --------------------------------------------------------------------------- #
def check_static(base: str, deadline: Deadline, timeout: float) -> list[dict]:
    results: list[dict] = []
    # sitemap.xml
    url = f"{base}/sitemap.xml"
    if deadline.expired():
        results.append(_check("sitemap", "② /sitemap.xml", False, url=url, detail="예산 초과로 실행하지 못함"))
    else:
        r = http_request(url, timeout=min(timeout, deadline.remaining()))
        text = r["body"].decode("utf-8", errors="replace") if not r["error"] else ""
        ok = (r["status"] == 200 and "<urlset" in text and "</urlset>" in text and len(r["body"]) > 100)
        detail = f"요청 실패: {r['error']}" if r["error"] else f"HTTP {r['status']} · {len(r['body']):,}B · urlset {'있음' if '<urlset' in text else '없음'}"
        results.append(_check("sitemap", "② /sitemap.xml", ok, url=url, http=r["status"], detail=detail, elapsed_ms=r["elapsed_ms"]))
    # robots.txt
    url = f"{base}/robots.txt"
    if deadline.expired():
        results.append(_check("robots", "② /robots.txt", False, url=url, detail="예산 초과로 실행하지 못함"))
    else:
        r = http_request(url, timeout=min(timeout, deadline.remaining()))
        text = r["body"].decode("utf-8", errors="replace") if not r["error"] else ""
        has_ua = "User-agent" in text
        has_api_rule = ("Disallow: /api/" in text) or ("Sitemap:" in text)
        ok = r["status"] == 200 and has_ua and has_api_rule
        detail = f"요청 실패: {r['error']}" if r["error"] else f"HTTP {r['status']} · User-agent {'있음' if has_ua else '없음'} · API/사이트맵 규칙 {'있음' if has_api_rule else '없음'}"
        results.append(_check("robots", "② /robots.txt", ok, url=url, http=r["status"], detail=detail, elapsed_ms=r["elapsed_ms"]))
    return results


# --------------------------------------------------------------------------- #
# ③ 3대 허브 핵심 JSON
# --------------------------------------------------------------------------- #
def validate_hub_doc(key: str, doc) -> tuple[bool, str]:
    """허브 JSON 종류별 최소 형태 검사."""
    if key == "duo-synergy":
        ok = (isinstance(doc, dict) and isinstance(doc.get("duos"), list) and len(doc["duos"]) > 0
              and isinstance(doc.get("champion_reverse_index"), dict) and len(doc["champion_reverse_index"]) > 0)
        return ok, f"duos {len(doc.get('duos') or []) if isinstance(doc, dict) else 0} · 역인덱스 {len(doc.get('champion_reverse_index') or {}) if isinstance(doc, dict) else 0}"
    if key == "matchup-counters":
        ok = (isinstance(doc, dict) and isinstance(doc.get("champions"), list) and len(doc["champions"]) >= 100
              and isinstance(doc.get("counts"), dict))
        return ok, f"챔피언 {len(doc.get('champions') or []) if isinstance(doc, dict) else 0}"
    if key == "account-optimizer":
        ok = (isinstance(doc, dict) and isinstance(doc.get("characters"), list) and len(doc["characters"]) == 20
              and isinstance(doc.get("vitality"), dict))
        return ok, f"캐릭터 {len(doc.get('characters') or []) if isinstance(doc, dict) else 0} · 활력 {'있음' if isinstance(doc, dict) and isinstance(doc.get('vitality'), dict) else '없음'}"
    if key == "patch-digest":
        if isinstance(doc, dict):
            ok = len(doc) > 0 and any(k in doc for k in ("decks", "patches", "digest", "entries", "generated_at", "schema_version", "items", "lol", "tft"))
        else:
            ok = isinstance(doc, list) and len(doc) > 0
        return ok, f"{type(doc).__name__} 키 {len(doc) if hasattr(doc, '__len__') else 0}"
    if key == "meta.json":
        if not isinstance(doc, dict):
            return False, "객체가 아님"
        if isinstance(doc.get("decks"), list):
            return len(doc["decks"]) > 0, f"TFT 덱 {len(doc['decks'])}"
        if isinstance(doc.get("sections"), list):
            return True, f"sections {len(doc['sections'])}"
        if isinstance(doc.get("meta"), dict) and isinstance(doc["meta"].get("sections"), list):
            return True, f"게임 번들 meta.sections {len(doc['meta']['sections'])}"
        return False, "decks/sections/meta.sections 중 어느 것도 없음"
    return isinstance(doc, (dict, list)) and len(doc) > 0, type(doc).__name__


def check_hub_json(base: str, deadline: Deadline, timeout: float) -> list[dict]:
    results: list[dict] = []
    for item in HUB_JSON_MANIFEST:
        key = item["key"]
        label = f"③ 허브 JSON {key} ({item['hub']})"
        if deadline.expired():
            results.append(_check(f"hub_json:{key}", label, False, detail="예산 초과로 실행하지 못함"))
            continue
        attempts: list[str] = []
        passed = False
        chosen_url = None
        for path in item["candidates"]:
            if deadline.expired():
                attempts.append(f"{path} → 예산 초과")
                break
            url = f"{base}{path}"
            r = http_request(url, timeout=min(timeout, deadline.remaining()))
            if r["error"]:
                attempts.append(f"{path} → 요청 실패({r['error']})")
                continue
            if r["status"] != 200:
                attempts.append(f"{path} → HTTP {r['status']}")
                continue
            raw = r["body"]
            if len(raw) > MAX_JSON_BYTES:
                attempts.append(f"{path} → {len(raw):,}B(상한 초과)")
                continue
            head = raw.lstrip()[:32].lower()
            if head.startswith(b"<!doctype") or head.startswith(b"<html"):
                attempts.append(f"{path} → HTML 응답(JSON 아님)")
                continue
            try:
                doc = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError) as exc:
                attempts.append(f"{path} → JSON 파싱 실패({str(exc)[:60]})")
                continue
            shape_ok, shape_detail = validate_hub_doc(key, doc)
            if not shape_ok:
                attempts.append(f"{path} → 형태 불일치({shape_detail})")
                continue
            passed = True
            chosen_url = url
            results.append(_check(f"hub_json:{key}", label, True, url=url, http=200,
                                  detail=f"{len(raw):,}B · {shape_detail}", elapsed_ms=r["elapsed_ms"],
                                  extra={"path": path, "bytes": len(raw)}))
            break
        if not passed:
            results.append(_check(f"hub_json:{key}", label, False, url=chosen_url,
                                  detail="후보 전부 실패 — " + " | ".join(attempts) if attempts else "후보 경로 없음"))
    return results


# --------------------------------------------------------------------------- #
# ④ /api/events/search PII 35+ 차단
# --------------------------------------------------------------------------- #
def _post_search(base: str, query: str, timeout: float) -> dict:
    payload = json.dumps({"query": query, "results": 0}, ensure_ascii=False).encode("utf-8")
    return http_request(f"{base}/api/events/search", method="POST", body=payload,
                        headers={"Content-Type": "application/json"}, timeout=timeout)


def check_events_search_pii(base: str, deadline: Deadline, timeout: float) -> dict:
    cid, label = "events_search_pii", "④ /api/events/search PII 35+ 차단"
    url = f"{base}/api/events/search"
    if deadline.expired():
        return _check(cid, label, False, url=url, detail="예산 초과로 실행하지 못함")
    failures: list[str] = []

    def probe(case: str) -> tuple[str, bool, str]:
        r = _post_search(base, case, min(timeout, max(0.05, deadline.remaining())))
        if r["error"]:
            return case, False, f"요청 실패({r['error']})"
        text = r["body"].decode("utf-8", errors="replace")
        if r["status"] not in (200, 202, 204):
            return case, False, f"HTTP {r['status']}"
        try:
            body = json.loads(text)
        except ValueError:
            return case, False, "JSON 파싱 실패"
        blocked = body.get("pii_blocked") is True
        q_null = body.get("query_norm") is None
        z_null = body.get("zero_result_query") is None
        echoed = len(case) >= 5 and case in text
        ok = blocked and q_null and z_null and not echoed
        why = "" if ok else f"pii_blocked={body.get('pii_blocked')} query_norm={body.get('query_norm')!r} zero_result_query={body.get('zero_result_query')!r} echoed={echoed}"
        return case, ok, why

    cases = list(PII_CASES)
    with ThreadPoolExecutor(max_workers=PII_WORKERS) as pool:
        outcomes = list(pool.map(probe, cases))
    for case, ok, why in outcomes:
        if not ok:
            failures.append(f"{case[:24]}: {why}")
    blocked_count = sum(1 for _, ok, _ in outcomes if ok)

    # 과차단 0 — 정상 검색어는 통과해야 한다
    control_ok = False
    control_detail = ""
    if not deadline.expired():
        r = _post_search(base, PII_CONTROL_QUERY, min(timeout, max(0.05, deadline.remaining())))
        if r["error"]:
            control_detail = f"요청 실패({r['error']})"
        else:
            try:
                body = json.loads(r["body"].decode("utf-8"))
                control_ok = (r["status"] in (200, 202) and body.get("pii_blocked") is False
                              and body.get("query_norm") is not None)
                control_detail = f"HTTP {r['status']} · pii_blocked={body.get('pii_blocked')} · query_norm={'있음' if body.get('query_norm') is not None else '없음'}"
            except ValueError:
                control_detail = f"HTTP {r['status']} · JSON 파싱 실패"
    else:
        control_detail = "예산 초과"
    ok = (len(failures) == 0 and blocked_count == len(cases) and control_ok)
    detail = f"{blocked_count}/{len(cases)} 차단 · 정상 검색어 {'통과' if control_ok else '실패(' + control_detail + ')'}"
    if failures:
        detail += " · 실패 " + "; ".join(failures[:5])
    return _check(cid, label, ok, url=url, http=202 if ok else None, detail=detail,
                  extra={"cases": len(cases), "blocked": blocked_count, "control_ok": control_ok,
                         "failures": failures[:10]})


# --------------------------------------------------------------------------- #
# ⑤ /api/overlay/v1/{game}
# --------------------------------------------------------------------------- #
def check_overlay(base: str, deadline: Deadline, timeout: float) -> list[dict]:
    results: list[dict] = []
    for game in OVERLAY_GAMES:
        cid, label = f"overlay:{game}", f"⑤ /api/overlay/v1/{game} (<50KB · ETag 304)"
        url = f"{base}/api/overlay/v1/{game}"
        if deadline.expired():
            results.append(_check(cid, label, False, url=url, detail="예산 초과로 실행하지 못함"))
            continue
        r = http_request(url, timeout=min(timeout, deadline.remaining()))
        if r["error"]:
            results.append(_check(cid, label, False, url=url, detail=f"요청 실패: {r['error']}", elapsed_ms=r["elapsed_ms"]))
            continue
        size = len(r["body"])
        etag = _header(r["headers"], "ETag")
        problems: list[str] = []
        if r["status"] != 200:
            problems.append(f"HTTP {r['status']}")
        if not (size < OVERLAY_MAX_BYTES):
            problems.append(f"{size:,}B ≥ {OVERLAY_MAX_BYTES:,}B")
        if not etag:
            problems.append("ETag 없음")
        try:
            doc = json.loads(r["body"].decode("utf-8"))
            if not isinstance(doc, dict):
                problems.append("JSON 최상위가 객체 아님")
        except (ValueError, UnicodeDecodeError):
            problems.append("JSON 파싱 실패")
        status304 = None
        body304_len = None
        if etag and not deadline.expired():
            r2 = http_request(url, headers={"If-None-Match": etag},
                              timeout=min(timeout, max(0.05, deadline.remaining())))
            status304 = r2["status"]
            body304_len = len(r2["body"])
            if r2["error"]:
                problems.append(f"304 재요청 실패({r2['error']})")
            elif r2["status"] != 304:
                problems.append(f"If-None-Match 재요청 HTTP {r2['status']} (304 아님)")
            elif body304_len != 0:
                problems.append(f"304 본문 {body304_len}B (빈 본문 아님)")
        elif etag and deadline.expired():
            problems.append("304 재요청 예산 초과")
        ok = not problems
        detail = f"HTTP {r['status']} · {size:,}B · ETag {'있음' if etag else '없음'} · 재요청 {status304}"
        if problems:
            detail += " · " + "; ".join(problems)
        results.append(_check(cid, label, ok, url=url, http=r["status"], detail=detail,
                              elapsed_ms=r["elapsed_ms"],
                              extra={"bytes": size, "max_bytes": OVERLAY_MAX_BYTES,
                                     "etag": etag, "conditional_status": status304}))
    # 지원하지 않는 게임은 404
    cid, label = "overlay:unknown_404", "⑤ /api/overlay/v1/{지원 안 하는 게임} 404"
    url = f"{base}/api/overlay/v1/not-a-game"
    if deadline.expired():
        results.append(_check(cid, label, False, url=url, detail="예산 초과로 실행하지 못함"))
    else:
        r = http_request(url, timeout=min(timeout, max(0.05, deadline.remaining())))
        ok = (r["status"] == 404)
        detail = f"요청 실패: {r['error']}" if r["error"] else f"HTTP {r['status']}"
        results.append(_check(cid, label, ok, url=url, http=r["status"], detail=detail, elapsed_ms=r["elapsed_ms"]))
    return results


# --------------------------------------------------------------------------- #
# 실행·출력
# --------------------------------------------------------------------------- #
def run_checks(base: str, *, timeout: float = DEFAULT_TIMEOUT, budget: float = DEFAULT_BUDGET) -> dict:
    """모든 스모크 항목을 실행하고 결과 문서를 돌려준다."""
    deadline = Deadline(budget)
    checks: list[dict] = []
    checks.append(check_health(base, deadline, timeout))
    checks.extend(check_static(base, deadline, timeout))
    checks.extend(check_hub_json(base, deadline, timeout))
    checks.append(check_events_search_pii(base, deadline, timeout))
    checks.extend(check_overlay(base, deadline, timeout))
    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = len(checks) - passed
    return {
        "ok": failed == 0,
        "url": base,
        "checked_at": datetime.now(KST).isoformat(timespec="seconds"),
        "budget_s": float(budget),
        "elapsed_s": round(deadline.elapsed(), 3),
        "summary": {"total": len(checks), "pass": passed, "fail": failed},
        "checks": checks,
    }


def format_report(result: dict) -> str:
    lines: list[str] = []
    for c in result["checks"]:
        lines.append(f"[{c['status']}] {c['label']} — {c['detail']}")
    s = result["summary"]
    lines.append("")
    lines.append(f"[verify_live_deployment] {s['pass']}/{s['total']} PASS · {result['elapsed_s']:.2f}s "
                 f"(예산 {result['budget_s']:.1f}s) · {result['url']}")
    if not result["ok"]:
        lines.append("  실패 항목: " + ", ".join(c["id"] for c in result["checks"] if c["status"] != "PASS"))
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="165-A 실배포 직후 1-Click 스모크 검증기")
    p.add_argument("--url", required=True, help="검증할 배포 URL (예: https://nexa.example.com)")
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="요청 1건 타임아웃(초, 기본 3.0)")
    p.add_argument("--budget", type=float, default=DEFAULT_BUDGET, help="전체 마감 예산(초, 기본 10.0)")
    p.add_argument("--json", action="store_true", help="결과를 JSON 으로 출력")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.budget <= 0 or args.timeout <= 0:
        print("[verify_live_deployment] --budget/--timeout 은 0보다 커야 합니다", file=sys.stderr)
        return 2
    try:
        base = normalize_base_url(args.url)
    except ValueError as exc:
        print(f"[verify_live_deployment] {exc}", file=sys.stderr)
        return 2
    result = run_checks(base, timeout=args.timeout, budget=args.budget)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_report(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
