#!/usr/bin/env python3
"""272-A — TIERQ 가이드 28편 외부 출처 링크 건강도 전수 감사.

사용:
    python3 scripts/audit_guide_links.py                 # 실측(HEAD→GET) + 요약 텍스트
    python3 scripts/audit_guide_links.py --offline       # 네트워크 없이 URL 추출·구조 검증만
    python3 scripts/audit_guide_links.py --json          # JSON 출력
    python3 scripts/audit_guide_links.py --markdown      # Markdown 리포트 출력
    python3 scripts/audit_guide_links.py --offline --json
    python3 scripts/audit_guide_links.py --out reports/272a-guides-link-audit.json
    python3 scripts/audit_guide_links.py --strict        # 깨진 링크가 있으면 exit 2

설계 원칙
  · 대상은 `data/guides/*.json` 전 가이드(2027-01-02 기준 28편)다.
    각 가이드의 `sources[].url`(대표 출처)과 본문 원문에 남은 `https://` URL 을 모두 추출한다.
  · 자사(내부) 호스트(tierq.pages.dev · goldmir-95.github.io)는 scope="internal" 로 분리해
    외부 링크 감사에서 제외한다. 외부 감사 대상은 scope="external" 만이다.
  · URL 은 앞뒤 공백·문장부호를 정리하고 URL 단위로 중복 제거하며, 어느 가이드의 몇 번째
    출처인지(refs)를 함께 남긴다. 빈 값·http://·형식 오류·placeholder 는 rejected[] 로 따로
    남기고 감사 대상에서 제외한다.
  · HTTP 확인은 제한 병렬(기본 6명)이고 User-Agent 는 일반 브라우저 문자열이다(특정 제품명 없음).
    HEAD 먼저 시도 → 403/405(및 400/501) 또는 리다이렉트(3xx)면 GET 으로 재확인 →
    리다이렉트는 체인을 기록하며 따라간다.
      ok           2xx 직접 응답
      redirect     3xx → 최종 2xx (또는 3xx 미해결 — 깨진 링크 아님, 체인 기록)
      bot_blocked  403/429/401/999 · Cloudflare challenge 등 봇 차단 — 깨진 링크 아님
      broken       404/410 · DNS 실패 · 연결/SSL 실패 · 기타 4xx — 실제 깨진 링크
      server_error 5xx
      timeout      응답 시간 초과
      invalid_url  URL 문법 오류(추출 단계에서 rejected 로 걸러진 항목)
      internal     자사(내부) 링크 — 외부 감사 제외
      unchecked    --offline 모드에서 네트워크 확인 생략
  · 기본은 리포트 전용(exit 0). `--strict` 일 때만 broken/server_error/timeout/invalid_url 이
    있으면 exit 2. CI(check_build.py)는 이 스크립트를 호출하지 않는다.
  · `--offline` 은 네트워크를 전혀 쓰지 않아 CI·테스트에서도 안전하다.
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent

KST = timezone(timedelta(hours=9))
TASK_ID = "272-A"
DEFAULT_GUIDES_DIR = "data/guides"
DEFAULT_TIMEOUT = 12.0
DEFAULT_WORKERS = 6  # 제한 병렬 — 과도한 동시 요청 금지
MAX_WORKERS = 12
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
# 자사 호스트 — 외부 링크 감사에서 제외한다(config.json 의 site_origin 호스트도 동적으로 더한다).
SELF_HOSTS = ("tierq.pages.dev", "goldmir-95.github.io")

# 파일 원문에서 https:// URL 을 추출한다. 공백·따옴표·꺾쇠·닫는 괄호·역슬래시·백틱에서 끊는다.
URL_EXTRACT_RE = re.compile(r"""https?://[^\s"'<>)\]\\`]+""")
# data/schemas/core-hub-meta.schema.json 의 $defs.url 패턴과 같은 규칙.
URL_VALID_RE = re.compile(
    r'^https?://[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?'
    r'(?:\.[A-Za-z0-9-]+)+(?::[0-9]+)?(?:/[^\s"<>]*)?$'
)
DATE_RE = re.compile(r"^(?:19|20)[0-9]{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])$")

CATEGORY_ORDER = (
    "ok",
    "redirect",
    "bot_blocked",
    "broken",
    "server_error",
    "timeout",
    "invalid_url",
    "internal",
    "unchecked",
)
CATEGORY_LABELS = {
    "ok": "정상(2xx 직접)",
    "redirect": "리다이렉트(3xx→2xx)",
    "bot_blocked": "봇 차단(403/429/Cloudflare 등)",
    "broken": "깨진 링크(404/410/DNS/연결 실패)",
    "server_error": "서버 오류(5xx)",
    "timeout": "타임아웃",
    "invalid_url": "잘못된 URL(추출 제외)",
    "internal": "자사(내부) 링크 — 외부 감사 제외",
    "unchecked": "미확인(--offline)",
}
DEAD_CATEGORIES = ("broken",)
FAIL_CATEGORIES = ("broken", "server_error", "timeout", "invalid_url")
FALLBACK_TO_GET_STATUSES = (400, 403, 405, 501)


# --------------------------------------------------------------------------- #
# URL 검증·추출(순수 · 오프라인)
# --------------------------------------------------------------------------- #
def _strip_url_tail(url: str) -> str:
    return url.rstrip(".,;:")


def validate_url(url: object) -> tuple[bool, str, str]:
    """URL 문자열 하나를 검증한다. (ok, reason, 정리된 URL) — 네트워크 없음."""
    if not isinstance(url, str):
        return False, "not_a_string", ""
    u = url.strip()
    if not u:
        return False, "empty", ""
    if "{{" in u or "}}" in u or " " in u or "\t" in u or "\n" in u:
        return False, "placeholder_or_whitespace", u
    if u.startswith("http://"):
        return False, "non_https_scheme", u
    if not u.startswith("https://"):
        return False, "missing_https_scheme", u
    u = _strip_url_tail(u)
    if not URL_VALID_RE.match(u):
        return False, "malformed_url", u
    parts = urlsplit(u)
    host = (parts.hostname or "").lower()
    if not host or "." not in host:
        return False, "malformed_host", u
    return True, "", u


def _self_hosts(root: Path) -> set[str]:
    hosts = {h.lower() for h in SELF_HOSTS}
    cfg = root / "config.json"
    if cfg.is_file():
        try:
            origin = json.loads(cfg.read_text(encoding="utf-8")).get("site_origin")
            host = (urlsplit(origin).hostname or "").lower() if isinstance(origin, str) else ""
            if host:
                hosts.add(host)
        except (ValueError, OSError):
            pass
    return hosts


def is_internal_host(host: str, self_hosts: set[str]) -> bool:
    h = (host or "").lower()
    return any(h == s or h.endswith("." + s) for s in self_hosts)


def discover_guides(guides_dir: Path) -> list[Path]:
    if not guides_dir.is_dir():
        return []
    return sorted(p for p in guides_dir.glob("*.json") if p.is_file())


def extract_urls_from_text(text: str) -> list[str]:
    """텍스트 원문에서 http(s) URL 을 순서대로 뽑아 정리한다(중복 제거는 호출부)."""
    out: list[str] = []
    for raw in URL_EXTRACT_RE.findall(text):
        url = _strip_url_tail(raw)
        if "{{" in url or "}}" in url:
            continue
        if url:
            out.append(url)
    return out


def _max_date(a: str | None, b: str | None) -> str | None:
    vals = [v for v in (a, b) if isinstance(v, str) and DATE_RE.match(v)]
    return max(vals) if vals else (a or b)


def extract_guide_urls(root: Path = ROOT, guides_dir: Path | str | None = None) -> dict:
    """가이드 JSON 전부에서 출처 URL 을 추출·검증·중복 제거한다(네트워크 없음).

    반환:
      {
        "guides_dir": str,
        "guide_count": int,
        "total_source_refs": int,     # sources[] 항목 총수(중복 포함)
        "total_unique": int,          # 검증 통과한 https URL 고유 수(내부 링크 포함)
        "external_unique": int,
        "internal_unique": int,
        "rejected_count": int,
        "rejected": [{"guide","file","raw","reason"}...],
        "guides": [{"slug","file","title","published_at","updated_at",
                    "sources_count","unique_urls","urls":[...]}...],
        "urls": [{"url","scope","host","guides":[slug...],"files":[...],
                  "labels":[...],"verified_at","refs":[...]}...],
        "validation": {"parsed":int,"issues":[...],"guide_files":int},
      }
    """
    root = Path(root)
    if guides_dir is None:
        gdir = root / DEFAULT_GUIDES_DIR
    else:
        gdir = Path(guides_dir)
        if not gdir.is_absolute():
            gdir = root / gdir
    self_hosts = _self_hosts(root)

    files = discover_guides(gdir)
    urls_by_key: dict[str, dict] = {}
    order: list[str] = []
    guides_meta: list[dict] = []
    rejected: list[dict] = []
    issues: list[dict] = []
    parsed = 0
    total_source_refs = 0
    seen_slugs: dict[str, str] = {}

    def _rel(path: Path) -> str:
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return path.as_posix()

    def _add_url(url: str, *, guide_slug: str, file_rel: str, label: str | None,
                 verified_at: str | None, origin: str, index: int | None) -> None:
        if url not in urls_by_key:
            host = (urlsplit(url).hostname or "").lower()
            scope = "internal" if is_internal_host(host, self_hosts) else "external"
            urls_by_key[url] = {
                "url": url,
                "scope": scope,
                "host": host,
                "guides": [],
                "files": [],
                "labels": [],
                "verified_at": None,
                "refs": [],
            }
            order.append(url)
        entry = urls_by_key[url]
        if guide_slug not in entry["guides"]:
            entry["guides"].append(guide_slug)
        if file_rel not in entry["files"]:
            entry["files"].append(file_rel)
        if label and label not in entry["labels"]:
            entry["labels"].append(label)
        if verified_at and DATE_RE.match(verified_at):
            entry["verified_at"] = _max_date(entry["verified_at"], verified_at)
        entry["refs"].append({
            "guide": guide_slug,
            "file": file_rel,
            "label": label,
            "verified_at": verified_at,
            "origin": origin,
            "index": index,
        })

    for path in files:
        file_rel = _rel(path)
        try:
            text = path.read_text(encoding="utf-8")
            data = json.loads(text)
        except (OSError, ValueError) as exc:
            issues.append({"file": file_rel, "issue": f"json_parse_error: {type(exc).__name__}"})
            continue
        if not isinstance(data, dict):
            issues.append({"file": file_rel, "issue": "not_a_json_object"})
            continue
        parsed += 1
        stem = path.stem
        slug = data.get("slug") if isinstance(data.get("slug"), str) else ""
        if not slug:
            issues.append({"file": file_rel, "issue": "missing_slug"})
            slug = stem
        if slug in seen_slugs:
            issues.append({"file": file_rel, "issue": f"duplicate_slug: {slug} (also {seen_slugs[slug]})"})
        seen_slugs[slug] = file_rel
        if slug != stem:
            issues.append({"file": file_rel, "issue": f"slug_filename_mismatch: {slug} != {stem}"})

        title_raw = data.get("title")
        title = ""
        if isinstance(title_raw, dict):
            title = title_raw.get("ko") or title_raw.get("en") or ""
        elif isinstance(title_raw, str):
            title = title_raw
        if not title:
            title = slug
            issues.append({"file": file_rel, "issue": "missing_title"})

        sources = data.get("sources")
        if not isinstance(sources, list):
            issues.append({"file": file_rel, "issue": "sources_not_a_list"})
            sources = []
        elif not sources:
            issues.append({"file": file_rel, "issue": "sources_empty"})

        guide_urls: list[str] = []
        source_urls: set[str] = set()
        source_raws: list[str] = []
        rejected_raws: list[str] = []
        for idx, src in enumerate(sources):
            total_source_refs += 1
            if not isinstance(src, dict):
                rejected.append({"guide": slug, "file": file_rel, "raw": src,
                                 "reason": "source_not_an_object", "index": idx})
                continue
            raw_url = src.get("url")
            if isinstance(raw_url, str):
                source_raws.append(raw_url.strip())
            ok, reason, url = validate_url(raw_url)
            label = src.get("label") if isinstance(src.get("label"), str) else (
                src.get("name") if isinstance(src.get("name"), str) else None)
            if label and not label.strip():
                label = None
            verified_at = src.get("verified_at") if isinstance(src.get("verified_at"), str) else None
            if verified_at and not DATE_RE.match(verified_at):
                issues.append({"file": file_rel, "issue": f"bad_verified_at: sources[{idx}]={verified_at!r}"})
                verified_at = None
            if not ok:
                rejected.append({"guide": slug, "file": file_rel, "raw": raw_url,
                                 "reason": reason, "index": idx})
                if isinstance(raw_url, str):
                    rejected_raws.append(raw_url.strip())
                continue
            source_urls.add(url)
            if url not in guide_urls:
                guide_urls.append(url)
            _add_url(url, guide_slug=slug, file_rel=file_rel, label=label,
                     verified_at=verified_at, origin="sources", index=idx)

        # 본문 원문에 남은 URL(출처 목록 밖)도 놓치지 않는다.
        for raw in extract_urls_from_text(text):
            ok, reason, url = validate_url(raw)
            if not ok:
                # sources[] 에서 이미 본 값(정상·거부 포함)이나 그 조각은 중복 기록하지 않는다.
                if raw in source_raws or raw in source_urls:
                    continue
                if any(raw == sr or raw.startswith(sr) or sr.startswith(raw) for sr in rejected_raws):
                    continue
                rejected.append({"guide": slug, "file": file_rel, "raw": raw,
                                 "reason": reason, "index": None})
                continue
            if url in source_urls:
                continue
            if url not in guide_urls:
                guide_urls.append(url)
            _add_url(url, guide_slug=slug, file_rel=file_rel, label=None,
                     verified_at=None, origin="inline", index=None)

        guides_meta.append({
            "slug": slug,
            "file": file_rel,
            "title": title,
            "published_at": data.get("published_at"),
            "updated_at": data.get("updated_at"),
            "sources_count": len(sources),
            "unique_urls": len(guide_urls),
            "urls": guide_urls,
        })

    urls = [urls_by_key[u] for u in order]
    external_unique = sum(1 for u in urls if u["scope"] == "external")
    internal_unique = len(urls) - external_unique
    return {
        "guides_dir": _rel(gdir) if gdir.exists() else gdir.as_posix(),
        "guide_count": len(guides_meta),
        "total_source_refs": total_source_refs,
        "total_unique": len(urls),
        "external_unique": external_unique,
        "internal_unique": internal_unique,
        "rejected_count": len(rejected),
        "rejected": rejected,
        "guides": guides_meta,
        "urls": urls,
        "validation": {
            "guide_files": len(files),
            "parsed": parsed,
            "issues": issues,
        },
    }


# --------------------------------------------------------------------------- #
# HTTP 실측 + 분류
# --------------------------------------------------------------------------- #
class _RedirectRecorder(urllib.request.HTTPRedirectHandler):
    """리다이렉트 체인을 기록하는 기본 핸들러."""

    def __init__(self, chain: list) -> None:
        self.chain = chain

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        self.chain.append({"status": int(code), "to": str(newurl)})
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _error_kind(exc: BaseException) -> str:
    """예외를 분류용 짧은 이름으로 바꾼다."""
    cur: BaseException | None = exc
    seen: set[int] = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if isinstance(cur, (socket.timeout, TimeoutError)):
            return "timeout"
        if isinstance(cur, socket.gaierror):
            return "dns_error"
        if isinstance(cur, ssl.SSLError):
            return "ssl_error"
        if isinstance(cur, ConnectionError):
            return "connection_error"
        if isinstance(cur, urllib.error.URLError) and isinstance(cur.reason, BaseException):
            cur = cur.reason
            continue
        if isinstance(cur, urllib.error.URLError) and isinstance(cur.reason, str):
            low = cur.reason.lower()
            if "timed out" in low:
                return "timeout"
            if "name or service not known" in low or "nodename" in low or "getaddrinfo" in low:
                return "dns_error"
            return "connection_error"
        cur = cur.__cause__ or cur.__context__
    name = type(exc).__name__.lower()
    if "timeout" in name:
        return "timeout"
    if "invalidurl" in name or "invalid url" in str(exc).lower():
        return "invalid_url"
    return "connection_error"


def _request_once(url: str, method: str, timeout: float) -> dict:
    """URL 하나에 HEAD 또는 GET 요청을 한 번 보내 상태·리다이렉트·헤더·본문 일부를 기록한다."""
    chain: list = []
    opener = urllib.request.build_opener(_RedirectRecorder(chain))
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ko,en;q=0.9",
        },
        method=method,
    )
    result = {
        "url": url,
        "method": method,
        "status": None,
        "final_url": None,
        "redirect_chain": chain,
        "headers": {},
        "body_snippet": "",
        "error": None,
        "error_detail": None,
    }
    try:
        with opener.open(request, timeout=timeout) as resp:
            result["status"] = int(getattr(resp, "status", resp.getcode()))
            result["final_url"] = resp.geturl()
            result["headers"] = {k.lower(): v for k, v in resp.headers.items()}
            if method != "HEAD":
                try:
                    result["body_snippet"] = resp.read(4096).decode("utf-8", errors="ignore")
                except Exception:  # noqa: BLE001 — 본문을 못 읽어도 상태는 남긴다
                    result["body_snippet"] = ""
    except urllib.error.HTTPError as exc:
        result["status"] = int(exc.code)
        result["final_url"] = exc.geturl() if hasattr(exc, "geturl") else url
        result["headers"] = {k.lower(): v for k, v in (exc.headers or {}).items()}
        if method != "HEAD":
            try:
                result["body_snippet"] = exc.read(4096).decode("utf-8", errors="ignore")
            except Exception:  # noqa: BLE001
                result["body_snippet"] = ""
    except (urllib.error.URLError, http.client.HTTPException, ValueError, UnicodeError, OSError) as exc:
        kind = _error_kind(exc)
        result["error"] = kind
        result["error_detail"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    return result


def should_fallback_to_get(probe: dict) -> bool:
    """HEAD 결과가 405/403(및 400/501)이거나 리다이렉트를 보이면 GET 으로 재확인할지 결정한다(순수 함수).

    일부 서버는 HEAD 에만 302(오류 페이지 등)를 돌려주고 GET 은 정상 200 을 준다
    (biztribune.co.kr 사례). 리다이렉트는 GET 으로 최종 목적지를 재확인해 오탐을 막는다.
    """
    if probe.get("method") != "HEAD":
        return False
    if probe.get("error") is not None:
        return False
    status = probe.get("status")
    if status in FALLBACK_TO_GET_STATUSES:
        return True
    if isinstance(status, int) and 300 <= status < 400:
        return True
    return bool(probe.get("redirect_chain"))


def probe_url(url: str, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """HEAD → (405/403/리다이렉트 등이면) GET 순서로 URL 상태를 확인한다."""
    head = _request_once(url, "HEAD", timeout)
    head["head_status"] = head.get("status")
    if should_fallback_to_get(head):
        got = _request_once(url, "GET", timeout)
        got["head_status"] = head.get("status")
        got["methods_tried"] = ["HEAD", "GET"]
        return got
    head["methods_tried"] = ["HEAD"]
    return head


def _needs_retry(probe: dict) -> bool:
    """일시 오류(타임아웃·연결 오류·5xx)만 한 번 더 시도한다."""
    if probe.get("error") in ("timeout", "connection_error", "ssl_error"):
        return True
    status = probe.get("status")
    return isinstance(status, int) and 500 <= status < 600


def _is_cloudflare_challenge(probe: dict) -> bool:
    headers = probe.get("headers") or {}
    server = str(headers.get("server") or "").lower()
    cf_mitigated = str(headers.get("cf-mitigated") or "").lower()
    body = str(probe.get("body_snippet") or "").lower()
    return (
        cf_mitigated == "challenge"
        or "challenges.cloudflare.com" in body
        or "just a moment" in body
        or ("cloudflare" in server and ("attention required" in body or "please wait" in body))
    )


def classify_probe(probe: dict) -> tuple[str, str]:
    """probe 레코드 하나를 (category, reason) 로 분류한다(네트워크 없음 · 순수 함수).

    category: ok | redirect | bot_blocked | broken | server_error | timeout | invalid_url
    """
    err = probe.get("error")
    if err:
        if err == "invalid_url":
            return "invalid_url", "malformed_url"
        if err == "timeout":
            return "timeout", "request_timeout"
        if err in ("dns_error", "ssl_error", "connection_error"):
            return "broken", err
        return "broken", str(err)

    status = probe.get("status")
    if not isinstance(status, int):
        return "broken", "no_status"
    chain = probe.get("redirect_chain") or []

    if 200 <= status < 300:
        if chain:
            return "redirect", "redirect_ok"
        return "ok", "http_2xx"
    if 300 <= status < 400:
        return "redirect", f"redirect_unresolved_{status}"
    if status in (401, 403, 429, 999):
        if _is_cloudflare_challenge(probe):
            return "bot_blocked", "cloudflare_challenge"
        if status == 429:
            return "bot_blocked", "rate_limited"
        if status == 401:
            return "bot_blocked", "http_401_auth_required"
        return "bot_blocked", "access_or_bot_blocked"
    if status in (404, 410):
        return "broken", f"http_{status}"
    if 400 <= status < 500:
        return "broken", f"http_{status}"
    if 500 <= status < 600:
        return "server_error", f"http_{status}"
    return "broken", f"unexpected_status_{status}"


def probe_evidence(probe: dict) -> dict | None:
    """비-200 판정의 근거(서버 헤더·Cloudflare challenge·본문 앞부분)를 요약한다."""
    if not probe:
        return None
    headers = probe.get("headers") or {}
    ev: dict = {}
    if headers.get("server"):
        ev["server"] = str(headers["server"])[:60]
    if headers.get("cf-mitigated"):
        ev["cf_mitigated"] = str(headers["cf-mitigated"])[:60]
    if headers.get("content-type"):
        ev["content_type"] = str(headers["content-type"])[:80]
    body = " ".join(str(probe.get("body_snippet") or "").split())
    if body:
        ev["body_head"] = body[:120]
    if probe.get("error_detail"):
        ev["error_detail"] = str(probe["error_detail"])[:160]
    return ev or None


def _git_head(root: Path) -> str | None:
    """저장소 HEAD SHA(없으면 None)."""
    import subprocess

    try:
        proc = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10)
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


# --------------------------------------------------------------------------- #
# 감사 실행
# --------------------------------------------------------------------------- #
def run_audit(root: Path = ROOT, guides_dir: Path | str | None = None,
              timeout: float = DEFAULT_TIMEOUT, workers: int = DEFAULT_WORKERS,
              offline: bool = False, progress: bool = False) -> dict:
    """가이드 URL 추출 → (오프라인이 아니면) HTTP 확인 → 분류 → 리포트 dict."""
    started = datetime.now(KST)
    collected = extract_guide_urls(root=root, guides_dir=guides_dir)
    workers = max(1, min(int(workers), MAX_WORKERS))

    probes: dict[str, dict] = {}
    if not offline:
        external = [u["url"] for u in collected["urls"] if u["scope"] == "external"]

        def _check(url: str) -> tuple[str, dict]:
            probe = probe_url(url, timeout=timeout)
            attempts = 1
            if _needs_retry(probe):
                time.sleep(0.4)
                probe = probe_url(url, timeout=timeout)
                attempts = 2
            probe["attempts"] = attempts
            return url, probe

        if external:
            done = 0
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for url, probe in pool.map(_check, external):
                    probes[url] = probe
                    done += 1
                    if progress and (done % 25 == 0 or done == len(external)):
                        print(f"[272-A] {done}/{len(external)} 확인 ...", file=sys.stderr)

    category_counts: dict[str, int] = {k: 0 for k in CATEGORY_ORDER}
    results: list[dict] = []
    for info in collected["urls"]:
        url = info["url"]
        if info["scope"] == "internal":
            category, reason = "internal", "self_hosted"
            probe = None
        elif offline:
            category, reason = "unchecked", "offline_no_network"
            probe = None
        else:
            probe = probes.get(url, {})
            category, reason = classify_probe(probe)
        category_counts[category] = category_counts.get(category, 0) + 1
        row = {
            "url": url,
            "scope": info["scope"],
            "host": info["host"],
            "guides": info["guides"],
            "files": info["files"],
            "labels": info["labels"],
            "verified_at": info["verified_at"],
            "category": category,
            "reason": reason,
            "status": probe.get("status") if probe else None,
            "final_url": (probe.get("final_url") if probe and probe.get("final_url") != url else None),
            "redirect_chain": (probe.get("redirect_chain") or []) if probe else [],
            "method": probe.get("method") if probe else None,
            "head_status": probe.get("head_status") if probe else None,
            "attempts": probe.get("attempts", 0) if probe else 0,
            "error": probe.get("error") if probe else None,
            "evidence": probe_evidence(probe) if probe else None,
        }
        results.append(row)

    rejected = collected["rejected"]
    category_counts["invalid_url"] = len(rejected)

    by_guide: dict[str, dict] = {}
    for g in collected["guides"]:
        by_guide[g["slug"]] = {
            "slug": g["slug"],
            "title": g["title"],
            "file": g["file"],
            "sources_count": g["sources_count"],
            "unique_urls": g["unique_urls"],
            **{k: 0 for k in CATEGORY_ORDER},
        }
    row_by_url = {r["url"]: r for r in results}
    for g in collected["guides"]:
        bucket = by_guide[g["slug"]]
        for u in g["urls"]:
            row = row_by_url.get(u)
            if row:
                bucket[row["category"]] = bucket.get(row["category"], 0) + 1

    non_ok = [
        {
            "url": r["url"],
            "category": r["category"],
            "reason": r["reason"],
            "status": r["status"],
            "guides": r["guides"],
            "files": r["files"],
            "labels": r["labels"],
            "final_url": r["final_url"],
            "redirect_chain": r["redirect_chain"],
            "evidence": r["evidence"],
        }
        for r in results if r["category"] not in ("ok", "unchecked", "internal")
    ]
    broken = [r for r in non_ok if r["category"] in DEAD_CATEGORIES]
    bot_blocked = [r for r in non_ok if r["category"] == "bot_blocked"]
    redirects = [r for r in non_ok if r["category"] == "redirect"]

    report = {
        "schema_version": "1.0",
        "task": TASK_ID,
        "mode": "offline" if offline else "live",
        "generated_at": started.isoformat(timespec="seconds"),
        "generated_at_kst": started.strftime("%Y-%m-%d %H:%M KST"),
        "base_commit": _git_head(Path(root)),
        "user_agent": USER_AGENT,
        "timeout_seconds": timeout,
        "workers": workers,
        "scope": {
            "guides_dir": collected["guides_dir"],
            "guide_count": collected["guide_count"],
            "internal_hosts_excluded": sorted(_self_hosts(Path(root))),
            "note": (
                "data/guides/*.json 전 가이드의 sources[].url(대표 출처)과 본문 원문 https:// URL 전수. "
                "자사(내부) 호스트는 scope=internal 로 분리해 외부 감사에서 제외."
            ),
        },
        "summary": {
            "guide_count": collected["guide_count"],
            "total_source_refs": collected["total_source_refs"],
            "total_unique_urls": collected["total_unique"],
            "external_unique_urls": collected["external_unique"],
            "internal_unique_urls": collected["internal_unique"],
            "rejected_invalid_urls": collected["rejected_count"],
            **category_counts,
            "dead_link_total": sum(category_counts.get(k, 0) for k in DEAD_CATEGORIES),
            "failure_total": sum(category_counts.get(k, 0) for k in FAIL_CATEGORIES),
        },
        "validation": collected["validation"],
        "guides": collected["guides"],
        "by_guide": list(by_guide.values()),
        "rejected": rejected,
        "non_ok": non_ok,
        "broken": broken,
        "bot_blocked": bot_blocked,
        "redirects": redirects,
        "results": results,
    }
    return report


# --------------------------------------------------------------------------- #
# 출력·CLI
# --------------------------------------------------------------------------- #
def _counts_line(s: dict) -> str:
    return (
        f"정상 {s.get('ok', 0)} · 리다이렉트 {s.get('redirect', 0)} · 봇 차단 {s.get('bot_blocked', 0)} · "
        f"깨진 링크 {s.get('broken', 0)} · 5xx {s.get('server_error', 0)} · 타임아웃 {s.get('timeout', 0)}"
    )


def render_summary_text(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"[272-A] 가이드 {s['guide_count']}편 외부 출처 링크 건강도 감사 — {report['generated_at_kst']}"
        f" ({report['mode']})",
        f"  출처 항목 {s['total_source_refs']}개 · 고유 URL {s['total_unique_urls']}개"
        f" (외부 {s['external_unique_urls']} · 자사 {s['internal_unique_urls']}) · 잘못된 URL {s['rejected_invalid_urls']}개",
        f"  외부 감사 결과: {_counts_line(s)}",
    ]
    if report["mode"] == "offline":
        lines.append("  --offline: 네트워크 확인 생략(추출·구조 검증만).")
    else:
        lines.append(
            f"  * 깨진 링크 {s['dead_link_total']}건 · 실패(깨짐+5xx+타임아웃+잘못된 URL) {s['failure_total']}건"
            f" · 봇 차단 {s['bot_blocked']}건은 깨진 링크와 별개."
        )
    for row in report["non_ok"]:
        lines.append(
            f"    - [{row['category']}/{row['reason']}] HTTP {row['status']} {row['url']}"
            f"  <- {', '.join(row['guides'][:3])}{' ...' if len(row['guides']) > 3 else ''}"
        )
    for rr in report["rejected"]:
        lines.append(f"    - [invalid_url/{rr['reason']}] {rr['file']} sources[{rr.get('index')}]: {rr['raw']!r}")
    issues = report["validation"].get("issues") or []
    if issues:
        lines.append(f"  구조 검증 이슈 {len(issues)}건:")
        for it in issues[:20]:
            lines.append(f"    - {it['file']}: {it['issue']}")
    return "\n".join(lines)


def _md_escape(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict) -> str:
    s = report["summary"]
    lines: list[str] = []
    lines.append(f"# 272-A 가이드 {s['guide_count']}편 외부 출처 링크 건강도 감사")
    lines.append("")
    lines.append(f"- 실행: {report['generated_at_kst']} ({report['mode']})")
    lines.append(f"- 기준 커밋: `{report['base_commit']}`")
    lines.append(f"- 대상: `{report['scope']['guides_dir']}/*.json` {s['guide_count']}편")
    lines.append(f"- 스크립트: `scripts/audit_guide_links.py` · 요청 방식: HEAD→(403/405·리다이렉트 시) GET · "
                 f"제한 병렬 {report['workers']} · 타임아웃 {report['timeout_seconds']}s")
    lines.append("")
    lines.append("## 요약 집계")
    lines.append("")
    lines.append("| 항목 | 값 |")
    lines.append("|---|---:|")
    lines.append(f"| 가이드 편수 | {s['guide_count']} |")
    lines.append(f"| 출처 항목 총수(sources[] 중복 포함) | {s['total_source_refs']} |")
    lines.append(f"| 고유 URL 수 | {s['total_unique_urls']} |")
    lines.append(f"| ↳ 외부 URL | {s['external_unique_urls']} |")
    lines.append(f"| ↳ 자사(내부) URL — 외부 감사 제외 | {s['internal_unique_urls']} |")
    lines.append(f"| 정상(2xx 직접) | {s['ok']} |")
    lines.append(f"| 리다이렉트(3xx→2xx) | {s['redirect']} |")
    lines.append(f"| 봇 차단(403/429/Cloudflare 등) — **데드링크 아님** | {s['bot_blocked']} |")
    lines.append(f"| 깨진 링크(404/410/DNS/연결 실패) | {s['broken']} |")
    lines.append(f"| 서버 오류(5xx) | {s['server_error']} |")
    lines.append(f"| 타임아웃 | {s['timeout']} |")
    lines.append(f"| 잘못된 URL(추출 제외) | {s['invalid_url']} |")
    lines.append(f"| 미확인(--offline) | {s['unchecked']} |")
    lines.append("")
    lines.append("## 가이드별 집계")
    lines.append("")
    lines.append("| 가이드 | 파일 | 출처 | 고유 URL | 정상 | 리다이렉트 | 봇 차단 | 깨짐 | 5xx | 타임아웃 | 자사 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for b in report["by_guide"]:
        lines.append(
            f"| {_md_escape(b['title'])} | `{b['file']}` | {b['sources_count']} | {b['unique_urls']} | "
            f"{b['ok']} | {b['redirect']} | {b['bot_blocked']} | {b['broken']} | {b['server_error']} | {b['timeout']} | {b['internal']} |"
        )
    lines.append("")
    lines.append("## 비정상 상세")
    lines.append("")
    if report["broken"]:
        lines.append("### 깨진 링크 (실제 조치 필요)")
        lines.append("")
        lines.append("| URL | 상태 | 사유 | 가이드 |")
        lines.append("|---|---:|---|---|")
        for r in report["broken"]:
            lines.append(f"| {r['url']} | {r['status']} | {r['reason']} | {', '.join(r['guides'])} |")
        lines.append("")
    else:
        lines.append("- 깨진 링크(404/410/DNS/연결 실패): **0건**")
        lines.append("")
    if report["bot_blocked"]:
        lines.append("### 봇 차단 (데드링크 아님 — 오탐 방지용 분리)")
        lines.append("")
        lines.append("| URL | 상태 | 사유 | 가이드 수 |")
        lines.append("|---|---:|---|---:|")
        for r in report["bot_blocked"]:
            lines.append(f"| {r['url']} | {r['status']} | {r['reason']} | {len(r['guides'])} |")
        lines.append("")
    if report["redirects"]:
        lines.append("### 리다이렉트 (301/302 → 최종 응답)")
        lines.append("")
        lines.append("| URL | 상태 | 최종 URL | 가이드 수 |")
        lines.append("|---|---:|---|---:|")
        for r in report["redirects"]:
            lines.append(f"| {r['url']} | {r['status']} | {r.get('final_url') or '-'} | {len(r['guides'])} |")
        lines.append("")
    for key, title in (("server_error", "서버 오류(5xx)"), ("timeout", "타임아웃")):
        rows = [r for r in report["non_ok"] if r["category"] == key]
        if rows:
            lines.append(f"### {title}")
            lines.append("")
            lines.append("| URL | 상태 | 사유 | 가이드 |")
            lines.append("|---|---:|---|---|")
            for r in rows:
                lines.append(f"| {r['url']} | {r['status']} | {r['reason']} | {', '.join(r['guides'])} |")
            lines.append("")
    if report["rejected"]:
        lines.append("### 잘못된 URL (추출 제외)")
        lines.append("")
        lines.append("| 파일 | 위치 | 값 | 사유 |")
        lines.append("|---|---|---|---|")
        for rr in report["rejected"]:
            lines.append(f"| `{rr['file']}` | sources[{rr.get('index')}] | `{_md_escape(rr['raw'])}` | {rr['reason']} |")
        lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="272-A — TIERQ 가이드 28편 외부 출처 링크 건강도 전수 감사")
    p.add_argument("--offline", action="store_true",
                   help="네트워크 요청 없이 URL 추출·구조 검증만 수행")
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="리포트를 JSON 으로 출력")
    fmt.add_argument("--markdown", action="store_true", help="리포트를 Markdown 으로 출력")
    p.add_argument("--guides-dir", default=None,
                   help=f"가이드 JSON 디렉터리(기본 {DEFAULT_GUIDES_DIR}, 저장소 루트 기준 상대/절대 경로)")
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="URL 당 타임아웃 초")
    p.add_argument("--workers", type=int, default=DEFAULT_WORKERS,
                   help=f"제한 병렬 수(기본 {DEFAULT_WORKERS}, 최대 {MAX_WORKERS})")
    p.add_argument("--out", default=None, help="JSON 리포트를 파일로도 저장할 경로")
    p.add_argument("--strict", action="store_true",
                   help="깨진 링크·5xx·타임아웃·잘못된 URL 이 있으면 exit 2")
    p.add_argument("--quiet", action="store_true", help="진행 로그(stderr) 끄기")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = ROOT
    gdir = args.guides_dir
    if gdir is not None:
        gp = Path(gdir)
        if not gp.is_absolute():
            gp = root / gp
        if not gp.is_dir():
            print(f"[272-A] 가이드 디렉터리가 없습니다: {gp}", file=sys.stderr)
            return 1

    report = run_audit(
        root=root,
        guides_dir=gdir,
        timeout=args.timeout,
        workers=args.workers,
        offline=args.offline,
        progress=not args.quiet and not args.json,
    )
    if report["summary"]["guide_count"] == 0:
        print(f"[272-A] 가이드 JSON 을 찾지 못했습니다: {report['scope']['guides_dir']}", file=sys.stderr)
        return 1

    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = root / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    elif args.markdown:
        print(render_markdown(report))
    else:
        print(render_summary_text(report))

    if args.strict and report["summary"]["failure_total"] > 0:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
