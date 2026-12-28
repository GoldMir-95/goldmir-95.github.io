#!/usr/bin/env python3
"""134-A — 3대 주력 허브(TFT · 실버 팰리스 · LoL 증바람) 외부 링크 전수 감사 + 메타 정규화.

    python3 scripts/audit_core_hub_links.py                  # 실측(HTTP 요청) + 요약 출력
    python3 scripts/audit_core_hub_links.py --dry-run         # 네트워크 요청 없이 URL 추출만
    python3 scripts/audit_core_hub_links.py --dry-run --json  # 추출 결과 JSON
    python3 scripts/audit_core_hub_links.py --hub tft --dry-run
    python3 scripts/audit_core_hub_links.py --write           # reports/134a-core-hub-link-audit.json 저장
    python3 scripts/audit_core_hub_links.py --strict          # 깨진 링크가 있으면 exit 2
    python3 scripts/audit_core_hub_links.py --meta            # 3대 허브 메타 표준 레코드 + 스키마 검증
    python3 scripts/audit_core_hub_links.py --meta --json

설계 원칙
  · 대상은 3대 허브의 데이터·허브 페이지·허브 가이드 문서다(HUB_SOURCE_MANIFEST).
    `data/patch-pipeline.json` 은 해당 허브의 `games.<hub>.source_url` 만 포함한다.
  · URL 은 파일 원문에서 `http(s)://` 를 추출해 공백·불필요 문장부호를 정리하고
    URL 단위로 중복 제거한다(어느 허브·파일에서 왔는지 함께 기록).
  · HTTP 확인은 실제 요청이다(표준 라이브러리 urllib, 리다이렉트 추적·기록).
    분류는 classify_probe() 순수 함수로 분리해 오프라인 테스트가 가능하다.
      ok                2xx 직접 응답
      redirect          3xx → 따라간 최종 응답 2xx (체인 기록)
      bot_blocked       403/429 등 봇 차단(Cloudflare challenge 등) — 깨진 링크 아님
      prefix_dir_denied 403 AmazonS3/CloudFront 디렉터리 목록 비공개 — 아이콘 CDN 접두사
      broken            404/410·DNS·연결 실패·기타 4xx·잘못된 URL — 실제 깨진 링크
      server_error      5xx
      timeout           응답 시간 초과
      invalid_url       URL 문법 오류
  · 기본은 리포트 전용(exit 0). `--strict` 를 줄 때만 broken/server_error/timeout/invalid_url 이
    있으면 exit 2. CI(check_build.py)는 이 스크립트를 호출하지 않는다.
  · `--meta` 는 3대 허브의 흩어진 메타데이터를 data/schemas/core-hub-meta.schema.json 의
    표준 레코드(v1.0)로 투영하고 scripts/patch_pipeline_check.py 의 최소 검증기로 검사한다.
    네트워크를 쓰지 않는다.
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
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

KST = timezone(timedelta(hours=9))
REPORT_REL = "reports/134a-core-hub-link-audit.json"
SCHEMA_REL = "data/schemas/core-hub-meta.schema.json"
DEFAULT_TIMEOUT = 12.0
DEFAULT_WORKERS = 8
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

HUB_ORDER = ("tft", "silver-palace", "lol")
HUB_LABELS = {
    "tft": "TFT",
    "silver-palace": "실버 팰리스",
    "lol": "LoL 증바람",
}
HUB_PATHS = {
    "tft": "/tft/",
    "silver-palace": "/silver-palace/",
    "lol": "/lol/",
}

# 허브별 감사 대상 파일(저장소 루트 기준, * 글롭 허용)과 패치 파이프라인 키.
HUB_SOURCE_MANIFEST: dict[str, dict] = {
    "tft": {
        "files": [
            "data/tft/meta.json",
            "data/tft/README.md",
            "data/tft/sources/*.json",
            "site/extra/tft/index.html",
        ],
        "patch_pipeline": ["tft"],
    },
    "silver-palace": {
        "files": [
            "data/game-data/silver-palace/*.json",
            "site/extra/silver-palace/index.html",
        ],
        # 140-A D-9: 실버 팰리스가 data/patch-pipeline.json 에 등재돼 source_url 도 포함한다.
        "patch_pipeline": ["silver-palace"],
    },
    "lol": {
        "files": [
            "site/extra/lol/index.html",
            "data/guides/lol-aram-mayhem-augment-guide.json",
        ],
        "patch_pipeline": ["lol"],
    },
}

# 파일 원문에서 http(s):// URL 을 추출한다. 공백·따옴표·꺾쇠·닫는 괄호·역슬래시·백틱에서 끊는다.
URL_EXTRACT_RE = re.compile(r"""https?://[^\s"'<>)\]\\`]+""")
# data/schemas/core-hub-meta.schema.json 의 $defs.url 패턴과 같은 규칙.
URL_VALID_RE = re.compile(
    r'^https?://[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?'
    r'(?:\.[A-Za-z0-9-]+)+(?::[0-9]+)?(?:/[^\s"<>]*)?$'
)
DATE_RE = re.compile(r"^(?:19|20)[0-9]{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])$")

CATEGORY_LABELS = {
    "ok": "200 OK(직접)",
    "redirect": "리다이렉트 → 200",
    "bot_blocked": "봇 차단(Cloudflare 등)",
    "prefix_dir_denied": "CDN 디렉터리 접두사(403 목록 비공개)",
    "broken": "깨진 링크",
    "server_error": "서버 오류(5xx)",
    "timeout": "타임아웃",
    "invalid_url": "잘못된 URL",
}
FAIL_CATEGORIES = ("broken", "server_error", "timeout", "invalid_url")


# --------------------------------------------------------------------------- #
# URL 추출(순수 · 오프라인)
# --------------------------------------------------------------------------- #
def _expand_manifest_files(root: Path, hub: str) -> list[str]:
    """허브 매니페스트의 글롭을 실제 상대경로 목록으로 편다(정렬·중복 제거)."""
    spec = HUB_SOURCE_MANIFEST[hub]
    found: list[str] = []
    for pattern in spec["files"]:
        for path in sorted(root.glob(pattern)):
            if path.is_file():
                rel = path.relative_to(root).as_posix()
                if rel not in found:
                    found.append(rel)
    return found


def _strip_url_tail(url: str) -> str:
    return url.rstrip(".,;:")


def extract_urls_from_text(text: str) -> list[str]:
    """텍스트에서 http(s) URL 을 순서대로 뽑아 정리한다(중복은 호출부에서 제거)."""
    out: list[str] = []
    for raw in URL_EXTRACT_RE.findall(text):
        url = _strip_url_tail(raw)
        if "{{" in url or "}}" in url:
            continue
        if url:
            out.append(url)
    return out


def collect_urls(root: Path = ROOT, hubs: tuple[str, ...] = HUB_ORDER) -> dict:
    """허브 데이터/문서에서 외부 URL 을 추출·중복 제거한다.

    반환: {
      "files": {hub: [파일 상대경로...]},
      "urls": [{"url", "hubs", "files"}...]  # hubs/file 순 정렬
      "by_hub": {hub: [url...]}
      "total_unique": int
    }
    """
    files_by_hub: dict[str, list[str]] = {}
    url_hubs: dict[str, set[str]] = {}
    url_files: dict[str, list[str]] = {}
    by_hub: dict[str, list[str]] = {}

    patch_pipeline = None
    pp_path = root / "data" / "patch-pipeline.json"
    if pp_path.is_file():
        try:
            patch_pipeline = json.loads(pp_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            patch_pipeline = None

    for hub in hubs:
        files = _expand_manifest_files(root, hub)
        files_by_hub[hub] = files
        hub_urls: list[str] = []
        seen_hub: set[str] = set()
        for rel in files:
            try:
                text = (root / rel).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for url in extract_urls_from_text(text):
                url_hubs.setdefault(url, set()).add(hub)
                files_for_url = url_files.setdefault(url, [])
                if rel not in files_for_url:
                    files_for_url.append(rel)
                if url not in seen_hub:
                    seen_hub.add(url)
                    hub_urls.append(url)
        # patch-pipeline 레지스트리의 해당 게임 source_url(있을 때만)
        games = (patch_pipeline or {}).get("games", {}) if isinstance(patch_pipeline, dict) else {}
        for key in HUB_SOURCE_MANIFEST[hub].get("patch_pipeline", []):
            entry = games.get(key) if isinstance(games, dict) else None
            src = entry.get("source_url") if isinstance(entry, dict) else None
            if isinstance(src, str) and src.startswith(("http://", "https://")):
                label = f"data/patch-pipeline.json#games.{key}.source_url"
                url_hubs.setdefault(src, set()).add(hub)
                if label not in url_files.setdefault(src, []):
                    url_files[src].append(label)
                if src not in seen_hub:
                    seen_hub.add(src)
                    hub_urls.append(src)
        by_hub[hub] = hub_urls

    urls = []
    for url in sorted(url_hubs):
        hubs_list = [h for h in HUB_ORDER if h in url_hubs[url]]
        urls.append({"url": url, "hubs": hubs_list, "files": url_files.get(url, [])})

    return {
        "files": files_by_hub,
        "urls": urls,
        "by_hub": by_hub,
        "total_unique": len(urls),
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


def probe_url(url: str, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """URL 하나에 실제 GET 요청을 보내 상태·리다이렉트·헤더·본문 일부를 기록한다."""
    chain: list = []
    opener = urllib.request.build_opener(_RedirectRecorder(chain))
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ko,en;q=0.9",
        },
        method="GET",
    )
    result = {
        "url": url,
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
            result["body_snippet"] = resp.read(4096).decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as exc:
        result["status"] = int(exc.code)
        result["final_url"] = exc.geturl() if hasattr(exc, "geturl") else url
        result["headers"] = {k.lower(): v for k, v in (exc.headers or {}).items()}
        try:
            result["body_snippet"] = exc.read(4096).decode("utf-8", errors="ignore")
        except Exception:  # noqa: BLE001 — 본문을 못 읽어도 상태는 남긴다
            result["body_snippet"] = ""
    except (urllib.error.URLError, http.client.HTTPException, ValueError, UnicodeError, OSError) as exc:
        kind = _error_kind(exc)
        result["error"] = kind
        result["error_detail"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    return result


def classify_probe(probe: dict) -> tuple[str, str]:
    """probe 레코드 하나를 (category, reason) 로 분류한다(네트워크 없음·순수 함수).

    category: ok | redirect | bot_blocked | prefix_dir_denied | broken | server_error | timeout | invalid_url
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
    headers = probe.get("headers") or {}
    server = str(headers.get("server") or "").lower()
    via = str(headers.get("via") or "").lower()
    cf_mitigated = str(headers.get("cf-mitigated") or "").lower()
    body = str(probe.get("body_snippet") or "").lower()

    if 200 <= status < 300:
        if chain:
            return "redirect", "redirect_ok"
        return "ok", "http_2xx"
    if 300 <= status < 400:
        # 리다이렉트를 따라가지 못하고 3xx 에서 멈춘 경우(체인 미해결)
        return "redirect", f"redirect_unresolved_{status}"

    if status in (401, 403, 429, 999):
        # AmazonS3/CloudFront 디렉터리 목록 비공개(CDN base 접두사) — 깨진 링크 아님
        if "accessdenied" in body and ("amazons3" in server or "cloudfront" in via or "cloudfront" in str(headers.get("x-cache") or "").lower()):
            return "prefix_dir_denied", "s3_directory_listing_denied"
        if (
            cf_mitigated == "challenge"
            or "challenges.cloudflare.com" in body
            or "just a moment" in body
            or ("cloudflare" in server and ("attention required" in body or "please wait" in body))
        ):
            return "bot_blocked", "cloudflare_challenge"
        if status == 429:
            return "bot_blocked", "rate_limited"
        return "bot_blocked", "access_or_bot_blocked"

    if status in (404, 410):
        return "broken", f"http_{status}"
    if 400 <= status < 500:
        return "broken", f"http_{status}"
    if 500 <= status < 600:
        return "server_error", f"http_{status}"
    return "broken", f"unexpected_status_{status}"


def probe_evidence(probe: dict) -> dict | None:
    """비-200 판정의 근거(서버 헤더·Cloudflare challenge·S3 본문 앞부분)를 요약한다."""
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


def _needs_retry(probe: dict) -> bool:
    """일시 오류(타임아웃·연결 오류·5xx)만 한 번 더 시도한다."""
    if probe.get("error") in ("timeout", "connection_error", "dns_error", "ssl_error"):
        return True
    status = probe.get("status")
    return isinstance(status, int) and 500 <= status < 600


def run_audit(root: Path = ROOT, hubs: tuple[str, ...] = HUB_ORDER, timeout: float = DEFAULT_TIMEOUT,
              workers: int = DEFAULT_WORKERS, progress: bool = False) -> dict:
    """URL 추출 → 실제 HTTP 요청 → 분류 → 리포트 dict."""
    started = datetime.now(KST)
    collected = collect_urls(root=root, hubs=hubs)
    targets = [u["url"] for u in collected["urls"]]
    valid_targets = [u for u in targets if URL_VALID_RE.match(u)]
    invalid_targets = [u for u in targets if not URL_VALID_RE.match(u)]

    probes: dict[str, dict] = {}
    for u in invalid_targets:
        probes[u] = {"url": u, "status": None, "final_url": None, "redirect_chain": [],
                     "headers": {}, "body_snippet": "", "error": "invalid_url",
                     "error_detail": "URL_VALID_RE 불일치"}

    def _check(url: str) -> tuple[str, dict]:
        probe = probe_url(url, timeout=timeout)
        if _needs_retry(probe):
            time.sleep(0.4)
            retry = probe_url(url, timeout=timeout)
            retry["attempts"] = 2
            return url, retry
        probe["attempts"] = 1
        return url, probe

    if valid_targets:
        done = 0
        with ThreadPoolExecutor(max_workers=max(1, int(workers))) as pool:
            for url, probe in pool.map(_check, valid_targets):
                probes[url] = probe
                done += 1
                if progress and (done % 50 == 0 or done == len(valid_targets)):
                    print(f"[audit] {done}/{len(valid_targets)} ...", file=sys.stderr)

    meta_by_url = {u["url"]: u for u in collected["urls"]}
    results = []
    category_counts: dict[str, int] = {k: 0 for k in CATEGORY_LABELS}
    for url in targets:
        probe = probes[url]
        category, reason = classify_probe(probe)
        category_counts[category] = category_counts.get(category, 0) + 1
        info = meta_by_url[url]
        results.append({
            "url": url,
            "hubs": info["hubs"],
            "files": info["files"],
            "category": category,
            "reason": reason,
            "status": probe.get("status"),
            "final_url": probe.get("final_url") if probe.get("final_url") != url else None,
            "redirect_chain": probe.get("redirect_chain") or [],
            "error": probe.get("error"),
            "attempts": probe.get("attempts", 1),
        })

    hub_summary: dict[str, dict] = {}
    for hub in hubs:
        hub_urls = set(collected["by_hub"].get(hub, []))
        counts: dict[str, int] = {k: 0 for k in CATEGORY_LABELS}
        for row in results:
            if hub in row["hubs"] and row["url"] in hub_urls:
                counts[row["category"]] = counts.get(row["category"], 0) + 1
        hub_summary[hub] = {"label": HUB_LABELS.get(hub, hub), "unique_urls": len(hub_urls), **counts}

    non_ok = [
        {
            "url": r["url"], "category": r["category"], "reason": r["reason"],
            "status": r["status"], "hubs": r["hubs"], "final_url": r["final_url"],
            "evidence": probe_evidence(probes[r["url"]]),
        }
        for r in results if r["category"] != "ok"
    ]
    report = {
        "schema_version": "1.0",
        "task": "134-A",
        "generated_at": started.isoformat(timespec="seconds"),
        "generated_at_kst": started.strftime("%Y-%m-%d %H:%M KST"),
        "base_commit": _git_head(root),
        "user_agent": USER_AGENT,
        "timeout_seconds": timeout,
        "scope": {
            "hubs": list(hubs),
            "files": collected["files"],
            "patch_pipeline_source_url_included": True,
            "note": "3대 허브 데이터·허브 HTML·허브 가이드 JSON + data/patch-pipeline.json games.<hub>.source_url 의 http(s):// URL 전수.",
        },
        "summary": {
            "total_unique_urls": collected["total_unique"],
            **category_counts,
            "broken_total": sum(category_counts.get(k, 0) for k in FAIL_CATEGORIES),
        },
        "by_hub": hub_summary,
        "non_ok": non_ok,
        "broken": [r for r in non_ok if r["category"] in FAIL_CATEGORIES],
        "results": results,
    }
    return report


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
# 3대 허브 공통 메타데이터 표준 레코드 (core-hub-meta v1.0)
# --------------------------------------------------------------------------- #
def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _extract_json_block(html: str, script_id: str) -> dict:
    m = re.search(
        r'<script id="' + re.escape(script_id) + r'" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    if not m:
        raise ValueError(f"#{script_id} JSON 블록 없음")
    return json.loads(m.group(1))


class _SourceList:
    """출처 목록(URL 기준 중복 제거)."""

    def __init__(self) -> None:
        self.items: list[dict] = []
        self._seen: dict[str, dict] = {}

    def add(self, url: str | None, name: str | None = None, kind: str | None = None,
            checked_at: str | None = None) -> None:
        if not isinstance(url, str) or not url.startswith(("http://", "https://")):
            return
        if url in self._seen:
            return
        item: dict = {"url": url}
        if name:
            item["name"] = name
        if kind:
            item["kind"] = kind
        if checked_at and DATE_RE.match(checked_at):
            item["checked_at"] = checked_at
        self._seen[url] = item
        self.items.append(item)


def _hub_names(apps: dict, hub: str) -> dict:
    raw = (apps.get("apps", {}).get(hub, {}) or {}).get("name", {}) or {}
    out = {}
    for lang in ("ko", "en", "zh-Hant"):
        if isinstance(raw.get(lang), str) and raw[lang]:
            out[lang] = raw[lang]
    return out


def _normalize_tft(root: Path, apps: dict, patch_pipeline: dict) -> dict:
    meta = _read_json(root / "data" / "tft" / "meta.json")
    pp = (patch_pipeline.get("games", {}) or {}).get("tft", {}) or {}
    # 140-A: 표준 필드 checked_at(없으면 기존 meta_checked) — 두 값은 항상 같아야 한다.
    verified = meta.get("checked_at") or meta.get("meta_checked")
    ddragon_version = meta.get("ddragon_version") or ""
    sources = _SourceList()

    # 140-A D-5: 상위 표준 sources[] 가 있으면 먼저 싣는다(원본 무수정·투영).
    for src in meta.get("sources") or []:
        if isinstance(src, dict):
            sources.add(src.get("url"), src.get("name"), src.get("kind"), src.get("checked_at"))
    opgg = meta.get("opgg") or {}
    sources.add(opgg.get("url"), "OP.GG TFT 메타 트렌드", "stats", verified)
    for deck in meta.get("decks") or []:
        ss = deck.get("stats_source") or {}
        sources.add(ss.get("url"), "OP.GG TFT 메타 트렌드", "stats", verified)
    dd = meta.get("ddragon") or {}
    sources.add(dd.get("champion_base"), f"Data Dragon {ddragon_version} champion 아이콘".strip(), "data-cdn")
    sources.add(dd.get("tft_champion_base"), f"Data Dragon {ddragon_version} tft-champion 아이콘".strip(), "data-cdn")
    sources.add(dd.get("tft_item_base"), f"Data Dragon {ddragon_version} tft-item 아이콘".strip(), "data-cdn")
    # 133-A(PR #248) 시너지 21종 아이콘의 Data Dragon tft-trait base
    sources.add(dd.get("tft_trait_base"), f"Data Dragon {ddragon_version} tft-trait 아이콘".strip(), "data-cdn")
    if pp.get("source_url"):
        sources.add(pp.get("source_url"), "TFT 패치 노트 (공식)", "patch-notes")

    record: dict = {
        "schema_version": "1.0",
        "hub": "tft",
        "hub_path": HUB_PATHS["tft"],
        "name": _hub_names(apps, "tft"),
        "patch_version": meta.get("patch_version"),
        "checked_at": verified,
        "sources": sources.items,
    }
    if meta.get("patch_since"):
        record["patch_since"] = meta["patch_since"]
    if meta.get("updated_at"):
        record["updated_at"] = meta["updated_at"]
    return record


def _normalize_silver_palace(root: Path, apps: dict) -> dict:
    base = root / "data" / "game-data" / "silver-palace"
    meta = _read_json(base / "meta.json")
    characters = _read_json(base / "characters.json")
    bosses = _read_json(base / "bosses.json")
    attributes = _read_json(base / "attributes.json")
    puzzle = _read_json(base / "puzzle-guides.json")
    missions = _read_json(base / "missions.json")
    sources = _SourceList()

    # 140-A D-4: meta.json 대표 sources[] (공식 사이트·위키 보스 가이드)
    for src in meta.get("sources") or []:
        if isinstance(src, dict):
            sources.add(src.get("url"), src.get("name"), src.get("kind"), src.get("checked_at"))
    sources.add(characters.get("source"), "실버 팰리스 공식 사이트 — 캐릭터·역할",
                "official", characters.get("checked_at"))
    sources.add(bosses.get("source"), "Silver Palace Wiki — 보스 가이드",
                "guide", bosses.get("checked_at"))
    sources.add(attributes.get("source"), "Silver Palace Wiki — 보스 가이드",
                "guide", attributes.get("checked_at") or bosses.get("checked_at"))
    for src in puzzle.get("sources") or []:
        sources.add(src.get("url"), src.get("name"), src.get("kind"), src.get("checked_at"))

    # missions.rows[].source_url — URL 별 가장 늦은 verified_at 을 출처 확인일로 둔다.
    mission_dates: dict[str, str] = {}
    for row in missions.get("rows") or []:
        url = row.get("source_url")
        if not isinstance(url, str):
            continue
        v = row.get("verified_at")
        if isinstance(v, str) and DATE_RE.match(v):
            if url not in mission_dates or v > mission_dates[url]:
                mission_dates[url] = v
    for row in missions.get("rows") or []:
        url = row.get("source_url")
        if isinstance(url, str):
            sources.add(url, None, None, mission_dates.get(url))

    record: dict = {
        "schema_version": "1.0",
        "hub": "silver-palace",
        "hub_path": HUB_PATHS["silver-palace"],
        "name": _hub_names(apps, "silver-palace"),
        "patch_version": meta.get("patch_version") or meta.get("game_version"),
        "checked_at": meta.get("checked_at"),
        "sources": sources.items,
    }
    # 허브 상위 updated_at 은 없고, 확장 자료(puzzle-guides)의 updated_at 2026-12-26 은
    # 대표 갱신일이 아니므로 표준 레코드의 updated_at 은 생략한다(문서 §3·§4 D-6).
    # 140-A: 섹션별 확인일을 notes 로 남긴다(191-B: 허브 문구·apps.updated·meta.checked_at 은 2026-12-28 동기화, 섹션별 확인일은 이력 유지).
    section_dates = meta.get("sections_checked_at") or {}
    if section_dates:
        record["notes"] = (
            "대표 확인일 {base}(meta.checked_at) · 섹션별 확인일: {parts} — 허브 문구·apps.updated·meta.checked_at "
            "2026-12-28 동기화(191-B), 섹션별 확인일은 각 섹션 재확인 이력"
        ).format(
            base=meta.get("checked_at"),
            parts=", ".join(f"{k}={v}" for k, v in section_dates.items()),
        )
    return record


def _normalize_lol(root: Path, apps: dict, patch_pipeline: dict) -> dict:
    html = (root / "site" / "extra" / "lol" / "index.html").read_text(encoding="utf-8")
    data = _extract_json_block(html, "lol-data")
    guide = _read_json(root / "data" / "guides" / "lol-aram-mayhem-augment-guide.json")
    pp = (patch_pipeline.get("games", {}) or {}).get("lol", {}) or {}
    checked = data.get("dataChecked") or {}
    sources = _SourceList()

    for src in checked.get("sources") or []:
        sources.add(src.get("url"), src.get("name"), src.get("kind"), src.get("checked_at"))
    for src in guide.get("sources") or []:
        name = src.get("label") or src.get("name")
        sources.add(src.get("url"), name, None, src.get("verified_at"))
    if pp.get("source_url"):
        sources.add(pp.get("source_url"), "LoL 26.24 패치 노트 (공식)", "patch-notes")

    record: dict = {
        "schema_version": "1.0",
        "hub": "lol",
        "hub_path": HUB_PATHS["lol"],
        "name": _hub_names(apps, "lol"),
        # 140-A: 표준 필드 checked_at·patch_version 우선(기존 date·patch 는 UI 호환으로 유지)
        "patch_version": checked.get("patch_version") or checked.get("patch"),
        "checked_at": checked.get("checked_at") or checked.get("date"),
        "sources": sources.items,
    }
    # 허브 #lol-data 자체에는 갱신 시각이 없고, 동반 가이드의 updated_at 2026-12-24 는
    # 별도 문서의 갱신일이라 표준 레코드의 updated_at 으로 쓰지 않는다(문서 §3·§4 D-7).
    return record


def normalize_core_hub_meta(root: Path = ROOT) -> dict[str, dict]:
    """3대 허브의 원본 메타데이터를 표준 레코드(core-hub-meta v1.0)로 투영한다."""
    apps = _read_json(root / "data" / "apps.json")
    pp_path = root / "data" / "patch-pipeline.json"
    patch_pipeline = _read_json(pp_path) if pp_path.is_file() else {}
    return {
        "tft": _normalize_tft(root, apps, patch_pipeline),
        "silver-palace": _normalize_silver_palace(root, apps),
        "lol": _normalize_lol(root, apps, patch_pipeline),
    }


def validate_records(records: dict[str, dict], root: Path = ROOT) -> list[str]:
    """표준 레코드를 스키마로 검증한다(저장소의 최소 스키마 검증기 사용)."""
    import patch_pipeline_check as ppc  # 지역 import — 이 함수를 부를 때만 필요

    schema = _read_json(root / SCHEMA_REL)
    errors: list[str] = []
    for hub, record in records.items():
        for err in ppc.validate_schema(record, schema, schema):
            errors.append(f"{hub}: {err}")
    return errors


# --------------------------------------------------------------------------- #
# 출력·CLI
# --------------------------------------------------------------------------- #
def render_dry_run_text(collected: dict) -> str:
    lines = ["[134-A] dry-run — 네트워크 요청 없이 URL 추출만 수행"]
    for hub in collected["by_hub"]:
        lines.append(f"  - {hub} ({HUB_LABELS.get(hub, hub)}): {len(collected['by_hub'][hub])} URLs · 파일 {len(collected['files'][hub])}개")
    lines.append(f"  = 중복 제거 후 전체 고유 URL: {collected['total_unique']}개")
    return "\n".join(lines)


def render_summary_text(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"[134-A] 3대 허브 외부 링크 전수 감사 — {report['generated_at_kst']}",
        f"  전체 고유 URL {s['total_unique_urls']}개",
        f"  · 200 OK(직접) {s['ok']} · 리다이렉트→200 {s['redirect']} · 봇 차단 {s['bot_blocked']}"
        f" · CDN 디렉터리 접두사(403) {s['prefix_dir_denied']}",
        f"  · 깨진 링크 {s['broken']} · 서버 오류 {s['server_error']} · 타임아웃 {s['timeout']}"
        f" · 잘못된 URL {s['invalid_url']}",
    ]
    for hub, hs in report["by_hub"].items():
        lines.append(
            f"  [{hub}] {hs['unique_urls']}개 — ok {hs['ok']} · redirect {hs['redirect']}"
            f" · bot_blocked {hs['bot_blocked']} · prefix_dir {hs['prefix_dir_denied']}"
            f" · broken {hs['broken']} · 5xx {hs['server_error']} · timeout {hs['timeout']}"
        )
    if report["non_ok"]:
        lines.append(f"  비-200 {len(report['non_ok'])}건:")
        for row in report["non_ok"]:
            lines.append(f"    - [{row['category']}/{row['reason']}] HTTP {row['status']} {row['url']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="134-A 3대 주력 허브 외부 링크 전수 감사")
    parser.add_argument("--hub", choices=[*HUB_ORDER, "all"], default="all", help="대상 허브(기본 all)")
    parser.add_argument("--dry-run", action="store_true", help="네트워크 요청 없이 URL 추출만")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="요청 타임아웃(초)")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="동시 요청 수")
    parser.add_argument("--json", action="store_true", help="결과를 JSON 으로 stdout 에 출력")
    parser.add_argument("--write", action="store_true", help=f"리포트를 {REPORT_REL} 에 저장")
    parser.add_argument("--strict", action="store_true", help="깨진 링크가 있으면 exit 2")
    parser.add_argument("--meta", action="store_true", help="3대 허브 메타 표준 레코드 투영·스키마 검증(오프라인)")
    args = parser.parse_args(argv)

    hubs = HUB_ORDER if args.hub == "all" else (args.hub,)

    if args.meta:
        records = normalize_core_hub_meta(ROOT)
        records = {h: records[h] for h in hubs}
        errors = validate_records(records, ROOT)
        if args.json:
            print(json.dumps({"records": records, "schema_errors": errors}, ensure_ascii=False, indent=2))
        else:
            print(f"[134-A] core-hub-meta v1.0 표준 레코드 — {SCHEMA_REL} 검증 {'OK' if not errors else '실패'}")
            for hub, rec in records.items():
                print(f"  [{hub}] patch {rec.get('patch_version')} · checked {rec.get('checked_at')}"
                      f" · sources {len(rec.get('sources', []))}")
            for e in errors:
                print("  !", e)
        return 0 if not errors else 2

    if args.dry_run:
        collected = collect_urls(ROOT, hubs)
        if args.json:
            payload = {
                "task": "134-A", "mode": "dry-run", "hubs": list(hubs),
                "files": collected["files"], "total_unique": collected["total_unique"],
                "by_hub": {h: len(collected["by_hub"][h]) for h in hubs},
                "urls": collected["urls"],
            }
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(render_dry_run_text(collected))
        return 0

    report = run_audit(ROOT, hubs=hubs, timeout=args.timeout, workers=args.workers, progress=not args.json)
    if args.write:
        out = ROOT / REPORT_REL
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[audit] report written: {REPORT_REL}", file=sys.stderr)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_summary_text(report))
    if args.strict and report["summary"]["broken_total"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
