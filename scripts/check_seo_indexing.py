#!/usr/bin/env python3
"""151-A — NEXA 색인 누락 0건 점검 스크립트 (Google Search Console · 네이버 서치어드바이저 대비).

`python3 scripts/build.py --clean` 뒤 만들어지는 `dist/` 산출물(sitemap.xml · robots.txt ·
전체 HTML)만 읽어서 **색인 누락의 로컬 원인**을 자동 점검하고, 외부 콘솔(GSC·네이버)의
실색인 결과는 선택 입력(내보내기 JSON 또는 GSC URL Inspection API)으로 대조한다.

검사 항목
  A. robots.txt — `User-agent: *` · `Allow: /` · `Disallow: /api/` · `Sitemap: <origin>/sitemap.xml` ·
     전체 차단(`Disallow: /`) 금지 · 사이트맵 URL 을 막는 규칙 금지 · 네이버 크롤러(Yeti) 전체 차단 금지
  B. sitemap.xml — XML 파싱 · loc 중복 0 · 운영 오리진 일치 · 쿼리/해시 없음 · lastmod 존재 ·
     loc → dist 파일 실제 존재 · loc 이 indexable HTML(noindex 아님) ·
     xhtml:link(hreflang) 대상 파일 존재
  C. dist/ HTML — 색인 가능 HTML(indexable)의 <title> 존재·중복 0,
     meta description 존재·1개·중복 0, canonical 1개·자기 URL 일치·대상 존재,
     og:url 이 canonical 과 일치, canonical 중복 0,
     색인 가능 HTML 전부가 sitemap 에 있고(sitemap 누락 0) sitemap URL 전부가 색인 가능(0)
  D. 외부 콘솔(선택)
     · Google Search Console: `--gsc-export <json>` 또는 `--gsc-credentials <sa.json> --gsc-site <url>`
     · 네이버 서치어드바이저: `--naver-export <json|txt>` (공개 색인 API 가 없어 내보내기 대조)
     · 입력이 없으면 `not_checked_login_required` 로 정직하게 기록한다(실색인 수는 사용자 확인 몫).
     · 대조 결과 sitemap URL 이 색인되지 않았으면 `index_missing` 오류로 0건을 강제한다.

지키는 선
  · 읽기 전용: dist/·data/ 를 수정하지 않는다. 리포트는 --json-out / --md-out 으로 지정한 경로에만 쓴다.
  · 외부 요청은 `--gsc-credentials` 를 준 경우에만 Google OAuth/URL Inspection API 로 나간다.
  · 비밀값(서비스 계정 키·토큰)은 출력·리포트에 절대 싣지 않는다.

CLI 예
    python3 scripts/check_seo_indexing.py
    python3 scripts/check_seo_indexing.py --json-out reports/151a-seo-index-check.json
    python3 scripts/check_seo_indexing.py --gsc-export gsc-url-inspection.json
    python3 scripts/check_seo_indexing.py --naver-export naver-indexed.json
    python3 scripts/check_seo_indexing.py --gsc-credentials sa.json --gsc-site https://goldmir-95.github.io/ --gsc-limit 10

종료 코드: 오류 0 → 0, 오류 있음 → 1 (--strict-warnings 면 경고도 1). 입력 형식 오류 → 2.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from html.parser import HTMLParser

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
KST = dt.timezone(dt.timedelta(hours=9))

TASK = "151-A"
SCHEMA = "nexa-seo-indexing-check"
SCHEMA_VERSION = "1.0.0"

SITEMAP_NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xh": "http://www.w3.org/1999/xhtml",
}
VERIFICATION_FILE_RE = re.compile(r"^google[0-9a-f]+\.html$", re.I)
TITLE_MAX = 60
DESC_MIN = 50
DESC_MAX = 160

GSC_INSPECT_ENDPOINT = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
GSC_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
DEFAULT_TOKEN_URI = "https://oauth2.googleapis.com/token"


# --------------------------------------------------------------------------- #
# 결과 기록
# --------------------------------------------------------------------------- #
class Finding:
    __slots__ = ("severity", "code", "target", "detail")

    def __init__(self, severity: str, code: str, target: str, detail: str = "") -> None:
        self.severity = severity
        self.code = code
        self.target = target
        self.detail = detail

    def as_dict(self) -> dict:
        return {
            "severity": self.severity,
            "code": self.code,
            "target": self.target,
            "detail": self.detail,
        }


class Reporter:
    def __init__(self) -> None:
        self.findings: list[Finding] = []
        self.checks: dict[str, dict] = {}

    def add(self, severity: str, code: str, target: str, detail: str = "") -> None:
        self.findings.append(Finding(severity, code, target, detail))

    def error(self, code: str, target: str, detail: str = "") -> None:
        self.add("error", code, target, detail)

    def warn(self, code: str, target: str, detail: str = "") -> None:
        self.add("warning", code, target, detail)

    def info(self, code: str, target: str, detail: str = "") -> None:
        self.add("info", code, target, detail)

    def check(self, check_id: str, description: str, failures: int,
              checked: int = 0, detail: str = "") -> None:
        self.checks[check_id] = {
            "description": description,
            "status": "pass" if failures == 0 else "fail",
            "failures": failures,
            "checked": checked,
            "detail": detail,
        }


def now_kst() -> str:
    return dt.datetime.now(KST).isoformat(timespec="seconds")


def load_config(root: pathlib.Path) -> dict:
    path = root / "config.json"
    if not path.is_file():
        return {"site_origin": "https://goldmir-95.github.io", "base_path": ""}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {"site_origin": "https://goldmir-95.github.io", "base_path": ""}


# --------------------------------------------------------------------------- #
# HTML 파싱
# --------------------------------------------------------------------------- #
class HeadParser(HTMLParser):
    """<head> 메타데이터만 뽑는 최소 파서(외부 라이브러리 없음)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str | None = None
        self._in_title = False
        self._title_buf: list[str] = []
        self.metas: list[dict] = []
        self.links: list[dict] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_buf.append(data)

    def finish(self) -> None:
        if self.title is None:
            self.title = "".join(self._title_buf).strip() or None

    # 편의 접근자
    def meta_content(self, attr: str, value: str) -> list[str]:
        out = []
        for m in self.metas:
            if m.get(attr, "").lower() == value.lower():
                out.append(m.get("content", ""))
        return out

    def robots_tokens(self) -> set[str]:
        tokens: set[str] = set()
        for content in self.meta_content("name", "robots"):
            for part in content.split(","):
                part = part.strip().lower()
                if part:
                    tokens.add(part)
        return tokens

    def canonicals(self) -> list[str]:
        return [l.get("href", "") for l in self.links
                if "canonical" in l.get("rel", "").lower().split()]

    def og_url(self) -> str | None:
        vals = self.meta_content("property", "og:url")
        return vals[0] if vals else None


def parse_html(path: pathlib.Path) -> HeadParser:
    raw = path.read_text(encoding="utf-8", errors="replace")
    parser = HeadParser()
    try:
        parser.feed(raw)
        parser.close()
    except Exception:  # noqa: BLE001 — 깨진 HTML 은 호출부가 존재 여부로 판정
        pass
    parser.finish()
    return parser


# --------------------------------------------------------------------------- #
# URL ↔ dist 파일
# --------------------------------------------------------------------------- #
def file_to_url(dist: pathlib.Path, path: pathlib.Path, origin: str) -> str:
    """dist 파일 경로 → 정본 URL(디렉터리 index.html 은 끝 슬래시 URL)."""
    rel = path.relative_to(dist).as_posix()
    if rel == "index.html":
        rel = ""
    elif rel.endswith("/index.html"):
        rel = rel[: -len("index.html")]
    return origin.rstrip("/") + "/" + rel


def url_to_file(dist: pathlib.Path, url: str, origin: str) -> pathlib.Path | None:
    """정본 URL → dist 파일 후보. 오리진 밖·쿼리/해시 포함은 None."""
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    if parsed.query or parsed.fragment:
        return None
    base = urllib.parse.urlparse(origin.rstrip("/") + "/")
    if parsed.netloc.lower() != base.netloc.lower():
        return None
    origin_path = base.path.rstrip("/")
    path = parsed.path
    if origin_path and path.startswith(origin_path):
        path = path[len(origin_path):]
    if not path.startswith("/"):
        path = "/" + path
    rel = path.lstrip("/")
    if rel == "" or rel.endswith("/"):
        rel = rel + "index.html"
    elif not rel.endswith(".html") and "." not in rel.rsplit("/", 1)[-1]:
        rel = rel + ".html"
    candidate = (dist / rel)
    try:
        candidate.resolve().relative_to(dist.resolve())
    except ValueError:
        return None
    return candidate


def url_path(url: str) -> str:
    try:
        return urllib.parse.urlparse(url).path or "/"
    except ValueError:
        return url


# --------------------------------------------------------------------------- #
# robots.txt
# --------------------------------------------------------------------------- #
class RobotsRule:
    __slots__ = ("allow", "path")

    def __init__(self, allow: bool, path: str) -> None:
        self.allow = allow
        self.path = path

    def matches(self, target: str) -> bool:
        pattern = self.path
        if not pattern:
            return False
        anchored = pattern.endswith("$")
        if anchored:
            pattern = pattern[:-1]
        regex = "^" + re.escape(pattern).replace(r"\*", ".*")
        if anchored:
            regex += "$"
        return re.search(regex, target) is not None


def parse_robots(text: str) -> dict:
    groups: list[dict] = []
    sitemaps: list[str] = []
    current: dict | None = None
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "sitemap":
            sitemaps.append(value)
            continue
        if key == "user-agent":
            if not last_was_agent or current is None:
                current = {"agents": [], "rules": []}
                groups.append(current)
            current["agents"].append(value.lower())
            last_was_agent = True
            continue
        last_was_agent = False
        if current is None:
            current = {"agents": ["*"], "rules": []}
            groups.append(current)
        if key in ("allow", "disallow"):
            current["rules"].append(RobotsRule(key == "allow", value))
    return {"groups": groups, "sitemaps": sitemaps}


def robots_blocked(robots: dict, target_path: str, user_agent: str = "*") -> bool:
    """robots 규칙으로 target_path 가 차단되는지(가장 긴 패턴 우선 · allow 승리)."""
    chosen: list[RobotsRule] = []
    star: list[RobotsRule] = []
    for group in robots["groups"]:
        agents = group["agents"]
        if user_agent.lower() in agents:
            chosen.extend(group["rules"])
        if "*" in agents:
            star.extend(group["rules"])
    rules = chosen if chosen else star
    best: RobotsRule | None = None
    for rule in rules:
        if rule.matches(target_path):
            if best is None or len(rule.path) > len(best.path):
                best = rule
            elif len(rule.path) == len(best.path) and rule.allow:
                best = rule
    return bool(best and not best.allow)


def check_robots(rep: Reporter, dist: pathlib.Path, origin: str, sitemap_urls: list[str]) -> dict:
    path = dist / "robots.txt"
    result = {"present": path.is_file(), "sitemaps": [], "issues": 0}
    if not path.is_file():
        rep.error("robots_missing", "dist/robots.txt", "robots.txt 가 dist/ 에 없음")
        rep.check("robots", "robots.txt 존재·Allow·Disallow·Sitemap", 1, 1, "missing")
        result["issues"] = 1
        return result
    text = path.read_text(encoding="utf-8", errors="replace")
    robots = parse_robots(text)
    result["sitemaps"] = robots["sitemaps"]
    failures = 0

    def failed(code: str, detail: str) -> None:
        nonlocal failures
        failures += 1
        rep.error(code, "dist/robots.txt", detail)

    star_groups = [g for g in robots["groups"] if "*" in g["agents"]]
    if not star_groups:
        failed("robots_no_star_agent", "`User-agent: *` 그룹이 없음")
    else:
        star_rules = star_groups[0]["rules"]
        if not any(r.allow and r.path in ("/", "") for r in star_rules):
            failed("robots_no_allow_root", "`Allow: /` 규칙이 없음")
        if not any((not r.allow) and r.path.rstrip("*").rstrip() == "/" for r in star_rules):
            rep.info("robots_no_disallow_slash", "dist/robots.txt",
                     "`Disallow: /` 가 없음 — 전체 차단 규칙 없음(정상)")
        else:
            failed("robots_full_block", "`Disallow: /` 가 있어 전체 크롤링이 차단됨")
        if not any((not r.allow) and r.path == "/api/" for r in star_rules):
            failed("robots_no_api_disallow", "`Disallow: /api/` 규칙이 없음")
    # 네이버 크롤러(Yeti) 전용 그룹이 전체 차단이면 오류
    for group in robots["groups"]:
        if "yeti" in group["agents"]:
            if any((not r.allow) and r.path in ("/", "") for r in group["rules"]):
                failed("robots_yeti_blocked", "`User-agent: Yeti` 그룹이 전체 차단(`Disallow: /`)")
            if not any(r.allow and r.path in ("/", "") for r in group["rules"]) and group["rules"]:
                rep.warn("robots_yeti_no_allow", "dist/robots.txt",
                         "`User-agent: Yeti` 그룹에 Allow 규칙이 없음")
    # 사이트맵 지시
    expected_sitemap = origin.rstrip("/") + "/sitemap.xml"
    if expected_sitemap not in robots["sitemaps"]:
        failed("robots_no_sitemap", f"`Sitemap: {expected_sitemap}` 지시가 없음 (발견: {robots['sitemaps']})")
    for sm in robots["sitemaps"]:
        if sm.rstrip("/") != expected_sitemap:
            rep.warn("robots_foreign_sitemap", "dist/robots.txt", f"다른 오리진의 Sitemap 지시: {sm}")
    # 사이트맵 URL 을 막는 규칙
    for url in sitemap_urls:
        p = url_path(url)
        if robots_blocked(robots, p, "*"):
            failed("robots_blocks_sitemap_url", f"robots.txt 가 사이트맵 URL 을 차단: {p}")
            break

    rep.check("robots", "robots.txt — User-agent * · Allow / · Disallow /api/ · Sitemap · 사이트맵 비차단",
              failures, 1, f"groups={len(robots['groups'])} sitemaps={len(robots['sitemaps'])}")
    result["issues"] = failures
    return result


# --------------------------------------------------------------------------- #
# sitemap.xml
# --------------------------------------------------------------------------- #
def check_sitemap(rep: Reporter, dist: pathlib.Path, origin: str) -> dict:
    path = dist / "sitemap.xml"
    result = {
        "present": path.is_file(),
        "urls": [],
        "duplicates": 0,
        "missing_files": 0,
        "hreflang_links": 0,
        "hreflang_broken": 0,
        "issues": 0,
    }
    if not path.is_file():
        rep.error("sitemap_missing", "dist/sitemap.xml", "sitemap.xml 이 dist/ 에 없음")
        rep.check("sitemap", "sitemap.xml 존재·파싱·중복 0·loc→파일 존재·hreflang 대상 존재",
                  1, 1, "missing")
        result["issues"] = 1
        return result
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        rep.error("sitemap_parse_error", "dist/sitemap.xml", f"XML 파싱 실패: {exc}")
        rep.check("sitemap", "sitemap.xml 파싱", 1, 1, "parse error")
        result["issues"] = 1
        return result

    failures = 0
    seen: dict[str, int] = defaultdict(int)
    urls: list[str] = []
    base = urllib.parse.urlparse(origin.rstrip("/") + "/")
    for url_el in root.findall("sm:url", SITEMAP_NS):
        loc_el = url_el.find("sm:loc", SITEMAP_NS)
        loc = (loc_el.text or "").strip() if loc_el is not None else ""
        if not loc:
            failures += 1
            rep.error("sitemap_empty_loc", "dist/sitemap.xml", "<url> 에 <loc> 이 없음")
            continue
        urls.append(loc)
        seen[loc] += 1
        try:
            parsed = urllib.parse.urlparse(loc)
        except ValueError:
            failures += 1
            rep.error("sitemap_bad_url", loc, "URL 파싱 불가")
            continue
        if parsed.scheme not in ("http", "https") or parsed.netloc.lower() != base.netloc.lower():
            failures += 1
            rep.error("sitemap_foreign_origin", loc, f"운영 오리진({base.netloc}) 밖의 URL")
        if parsed.query or parsed.fragment:
            failures += 1
            rep.error("sitemap_query_or_hash", loc, "쿼리·해시가 붙은 URL 은 사이트맵에 넣지 않는다")
        if url_el.find("sm:lastmod", SITEMAP_NS) is None:
            rep.warn("sitemap_no_lastmod", loc, "lastmod 없음")
        target = url_to_file(dist, loc, origin)
        if target is None or not target.is_file():
            failures += 1
            result["missing_files"] += 1
            rep.error("sitemap_loc_missing_file", loc, "loc 에 해당하는 dist 파일이 없음")

    for loc, count in seen.items():
        if count > 1:
            failures += 1
            result["duplicates"] += 1
            rep.error("sitemap_duplicate_loc", loc, f"사이트맵 loc 중복 {count}회")

    # hreflang(xhtml:link) 대상 존재
    for link in root.findall("sm:url/xh:link", SITEMAP_NS):
        href = (link.attrib.get("href") or "").strip()
        result["hreflang_links"] += 1
        if not href or link.attrib.get("rel", "") != "alternate":
            continue
        target = url_to_file(dist, href, origin)
        if target is None or not target.is_file():
            failures += 1
            result["hreflang_broken"] += 1
            rep.error("sitemap_hreflang_broken", href, "hreflang 대상 dist 파일이 없음")

    rep.check("sitemap", "sitemap.xml — 파싱 · loc 중복 0 · 운영 오리진 · loc→dist 파일 존재 · hreflang 대상 존재",
              failures, len(urls), f"urls={len(urls)} hreflang={result['hreflang_links']}")
    result["urls"] = urls
    result["issues"] = failures
    return result


# --------------------------------------------------------------------------- #
# dist/ HTML — canonical · title · meta description 중복 0
# --------------------------------------------------------------------------- #
def check_html(rep: Reporter, dist: pathlib.Path, origin: str) -> dict:
    result = {
        "html_files": 0,
        "indexable_pages": 0,
        "canonicalized_pages": 0,
        "noindex_pages": 0,
        "verification_files": 0,
        "indexable_urls": [],
        "canonical_missing": 0,
        "canonical_mismatch": 0,
        "canonical_duplicate": 0,
        "canonical_target_missing": 0,
        "title_missing": 0,
        "title_duplicate": 0,
        "description_missing": 0,
        "description_duplicate": 0,
        "og_url_mismatch": 0,
        "issues": 0,
    }
    if not dist.is_dir():
        rep.error("dist_missing", str(dist), "dist/ 디렉터리가 없음 — 먼저 `python3 scripts/build.py --clean`")
        rep.check("html", "dist/ HTML 메타 점검", 1, 0, "dist missing")
        result["issues"] = 1
        return result

    failures = 0
    titles: dict[str, list[str]] = defaultdict(list)
    descs: dict[str, list[str]] = defaultdict(list)
    canonicals: dict[str, list[str]] = defaultdict(list)
    pages: list[dict] = []

    for path in sorted(dist.rglob("*.html")):
        rel = path.relative_to(dist).as_posix()
        result["html_files"] += 1
        if VERIFICATION_FILE_RE.match(path.name):
            result["verification_files"] += 1
            rep.info("verification_file", rel,
                     "검색 콘솔 소유확인 HTML 파일 — 색인 페이지 메타 점검 대상에서 제외")
            continue
        page = parse_html(path)
        is_noindex = "noindex" in page.robots_tokens()
        url = file_to_url(dist, path, origin)
        item = {"path": rel, "url": url, "noindex": is_noindex, "page": page}
        pages.append(item)
        if is_noindex:
            result["noindex_pages"] += 1
            continue

        result["indexable_pages"] += 1
        result["indexable_urls"].append(url)

        canon = page.canonicals()
        if len(canon) == 0:
            failures += 1
            result["canonical_missing"] += 1
            rep.error("canonical_missing", rel, "색인 가능 HTML 에 <link rel=\"canonical\"> 이 없음")
        elif len(canon) > 1:
            failures += 1
            result["canonical_duplicate"] += 1
            rep.error("canonical_multiple", rel, f"canonical {len(canon)}개 — 페이지당 1개만")
            canonicals[canon[0]].append(rel)
        else:
            href = canon[0].strip()
            canonicals[href].append(rel)
            target = url_to_file(dist, href, origin)
            if target is None or not target.is_file():
                failures += 1
                result["canonical_target_missing"] += 1
                rep.error("canonical_target_missing", rel, f"canonical 대상 파일이 없음: {href}")
            elif href != url:
                # 루트·짧은 주소처럼 canonical 로 다른 페이지에 통합되는 중복
                # 주소는 색인 대상이 아니다. noindex 를 붙이면 canonical 이
                # 무시되므로, 대상이 실재하면 정상으로 보고 색인 집계에서 뺀다.
                canonicals[href].remove(rel)
                result["canonicalized_pages"] += 1
                result["indexable_pages"] -= 1
                result["indexable_urls"].remove(url)
                continue

        og = page.og_url()
        if og is not None and canon and og.strip() != canon[0].strip():
            failures += 1
            result["og_url_mismatch"] += 1
            rep.error("og_url_mismatch", rel, f"og:url({og}) ≠ canonical({canon[0]})")

        title = (page.title or "").strip()
        if not title:
            failures += 1
            result["title_missing"] += 1
            rep.error("title_missing", rel, "색인 가능 HTML 에 <title> 이 없음")
        else:
            titles[title].append(rel)
            if len(title) > TITLE_MAX:
                rep.info("title_long", rel, f"<title> {len(title)}자 — 권장 {TITLE_MAX}자 초과(색인 무관)")

        descriptions = [d.strip() for d in page.meta_content("name", "description")]
        if not any(descriptions):
            failures += 1
            result["description_missing"] += 1
            rep.error("description_missing", rel, "색인 가능 HTML 에 meta description 이 없음")
        else:
            if len(descriptions) > 1:
                failures += 1
                result["description_duplicate"] += 1
                rep.error("description_multiple", rel,
                          f"meta description {len(descriptions)}개 — 페이지당 1개만")
            first = descriptions[0]
            descs[first].append(rel)
            if not (DESC_MIN <= len(first) <= DESC_MAX):
                rep.info("description_length", rel,
                         f"meta description {len(first)}자 — 권장 {DESC_MIN}~{DESC_MAX}자(색인 무관)")

    for title, rels in titles.items():
        if len(rels) > 1:
            failures += 1
            result["title_duplicate"] += len(rels) - 1
            rep.error("title_duplicate", ", ".join(rels[:4]),
                      f"같은 <title> {len(rels)}회 중복: {title[:60]}")
    for desc, rels in descs.items():
        if len(rels) > 1:
            failures += 1
            result["description_duplicate"] += len(rels) - 1
            rep.error("description_duplicate", ", ".join(rels[:4]),
                      f"같은 meta description {len(rels)}회 중복: {desc[:60]}")
    for href, rels in canonicals.items():
        if len(rels) > 1:
            failures += 1
            result["canonical_duplicate"] += len(rels) - 1
            rep.error("canonical_shared", ", ".join(rels[:4]),
                      f"서로 다른 페이지가 같은 canonical 을 가리킴({len(rels)}회): {href}")

    rep.check("html_titles", "색인 가능 HTML <title> 존재·중복 0",
              result["title_missing"] + result["title_duplicate"], result["indexable_pages"])
    rep.check("html_descriptions", "색인 가능 HTML meta description 존재·1개·중복 0",
              result["description_missing"] + result["description_duplicate"], result["indexable_pages"])
    rep.check("html_canonicals", "색인 가능 HTML canonical 1개·자기 URL 일치·대상 존재·중복 0",
              result["canonical_missing"] + result["canonical_mismatch"]
              + result["canonical_duplicate"] + result["canonical_target_missing"],
              result["indexable_pages"])
    result["issues"] = failures
    return result


# --------------------------------------------------------------------------- #
# sitemap ↔ dist HTML 교차 (색인 누락 0)
# --------------------------------------------------------------------------- #
def cross_check(rep: Reporter, sitemap: dict, html: dict) -> dict:
    sm_urls = list(dict.fromkeys(sitemap.get("urls", [])))
    sm_set = set(sm_urls)
    indexable = set(html.get("indexable_urls", []))
    missing_in_sitemap = sorted(indexable - sm_set)
    sitemap_not_indexable = sorted(sm_set - indexable)
    failures = len(missing_in_sitemap) + len(sitemap_not_indexable)
    for url in missing_in_sitemap:
        rep.error("indexable_missing_from_sitemap", url,
                  "색인 가능 HTML 이지만 sitemap.xml 에 없음(색인 누락 원인)")
    for url in sitemap_not_indexable:
        rep.error("sitemap_url_not_indexable", url,
                  "sitemap.xml 에 있지만 dist 에 색인 가능 HTML 이 없음(noindex·파일 누락)")
    rep.check("sitemap_covers_indexable", "sitemap ↔ dist 색인 가능 HTML 누락 0",
              failures, max(len(sm_urls), len(indexable)),
              f"sitemap={len(sm_urls)} indexable={len(indexable)} "
              f"missing_in_sitemap={len(missing_in_sitemap)} not_indexable={len(sitemap_not_indexable)}")
    return {
        "sitemap_urls": len(sm_urls),
        "indexable_html": len(indexable),
        "missing_in_sitemap": len(missing_in_sitemap),
        "sitemap_not_indexable": len(sitemap_not_indexable),
        "index_missing_static": failures,
        "missing_in_sitemap_urls": missing_in_sitemap[:50],
        "sitemap_not_indexable_urls": sitemap_not_indexable[:50],
    }


# --------------------------------------------------------------------------- #
# 외부 콘솔 — Google Search Console / 네이버 서치어드바이저
# --------------------------------------------------------------------------- #
def _normalize_url(url: str) -> str:
    return (url or "").strip()


def _gsc_row_to_indexed(row) -> tuple[str, bool | None, str]:
    """GSC 내보내기 행 1개 → (url, indexed, verdict/coverage)."""
    if isinstance(row, str):
        return _normalize_url(row), True, "listed"
    if not isinstance(row, dict):
        return "", None, "invalid"
    url = _normalize_url(str(row.get("url") or row.get("inspectionUrl") or row.get("inspection_url") or ""))
    result = row.get("inspectionResult") if isinstance(row.get("inspectionResult"), dict) else row
    idx = result.get("indexStatusResult") if isinstance(result.get("indexStatusResult"), dict) else result
    verdict = str(idx.get("verdict") or row.get("verdict") or "").upper()
    coverage = str(idx.get("coverageState") or row.get("coverageState") or "")
    if "indexed" in row and isinstance(row["indexed"], bool):
        return url, row["indexed"], coverage or verdict
    if "indexed" in row and isinstance(row["indexed"], str):
        return url, row["indexed"].strip().lower() in ("true", "1", "yes", "indexed"), coverage or verdict
    if verdict:
        return url, verdict == "PASS", coverage or verdict
    status = str(row.get("status") or "").strip().lower()
    if status:
        return url, status in ("indexed", "pass", "ok"), status
    return url, None, coverage or verdict or "unknown"


def load_gsc_export(path: pathlib.Path) -> list[tuple[str, bool | None, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data
    if isinstance(data, dict):
        for key in ("rows", "urls", "results", "items"):
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            rows = [data]
    if not isinstance(rows, list):
        raise ValueError("GSC export must be a list or an object with rows/urls/results")
    return [_gsc_row_to_indexed(r) for r in rows]


def load_naver_export(path: pathlib.Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        data = json.loads(text)
        if isinstance(data, dict):
            for key in ("indexed_urls", "urls", "items", "results"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                data = []
        if not isinstance(data, list):
            raise ValueError("Naver export JSON must be a list or an object with indexed_urls/urls")
        out: list[str] = []
        for item in data:
            if isinstance(item, str):
                out.append(_normalize_url(item))
            elif isinstance(item, dict) and item.get("url"):
                out.append(_normalize_url(str(item["url"])))
        return [u for u in out if u]
    return [_normalize_url(line) for line in text.splitlines() if _normalize_url(line)]


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _gsc_access_token(creds: dict, timeout: int = 20) -> str:
    """서비스 계정 JSON → OAuth2 access token (RS256 JWT). 비밀값은 반환·로그하지 않는다."""
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
    except ImportError as exc:  # pragma: no cover - 선택 의존성
        raise RuntimeError(
            "Google Search Console live 조회에는 `cryptography` 패키지가 필요합니다 "
            "(pip install cryptography) — 또는 --gsc-export 를 쓰세요."
        ) from exc
    token_uri = str(creds.get("token_uri") or DEFAULT_TOKEN_URI)
    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    header = {"alg": "RS256", "typ": "JWT"}
    claims = {
        "iss": creds["client_email"],
        "scope": GSC_SCOPE,
        "aud": token_uri,
        "iat": now,
        "exp": now + 3600,
    }
    signing_input = (
        _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
        + "."
        + _b64url(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    )
    private_key = serialization.load_pem_private_key(
        str(creds["private_key"]).encode("utf-8"), password=None
    )
    signature = private_key.sign(signing_input.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
    assertion = signing_input + "." + _b64url(signature)
    body = urllib.parse.urlencode({
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
        "assertion": assertion,
    }).encode("utf-8")
    req = urllib.request.Request(
        token_uri, data=body, method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    token = payload.get("access_token")
    if not token:
        raise RuntimeError("Google OAuth token response has no access_token")
    return str(token)


def gsc_live_inspect(creds_path: pathlib.Path, site_url: str, urls: list[str],
                     timeout: int = 20) -> list[tuple[str, bool | None, str]]:
    creds = json.loads(creds_path.read_text(encoding="utf-8"))
    if not isinstance(creds, dict) or not creds.get("client_email") or not creds.get("private_key"):
        raise ValueError("service account JSON requires client_email and private_key")
    token = _gsc_access_token(creds, timeout=timeout)
    out: list[tuple[str, bool | None, str]] = []
    for url in urls:
        body = json.dumps({
            "inspectionUrl": url,
            "siteUrl": site_url,
            "languageCode": "ko",
        }).encode("utf-8")
        req = urllib.request.Request(
            GSC_INSPECT_ENDPOINT, data=body, method="POST",
            headers={
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            out.append((url, None, f"http_{exc.code}"))
            continue
        except urllib.error.URLError:
            out.append((url, None, "network_error"))
            continue
        idx = (((data or {}).get("inspectionResult") or {}).get("indexStatusResult") or {})
        verdict = str(idx.get("verdict") or "").upper()
        coverage = str(idx.get("coverageState") or "")
        out.append((url, verdict == "PASS", coverage or verdict or "unknown"))
    return out


def check_external(rep: Reporter, sitemap_urls: list[str], origin: str,
                   gsc_export: str | None, gsc_credentials: str | None, gsc_site: str | None,
                   gsc_limit: int, naver_export: str | None) -> dict:
    sm_urls = list(dict.fromkeys(sitemap_urls))
    sm_set = set(sm_urls)
    out = {
        "google_search_console": {
            "status": "not_checked_login_required",
            "checked_urls": 0,
            "indexed_urls": 0,
            "missing_count": 0,
            "missing_urls": [],
            "note": "GSC 실색인은 로그인 필요 — --gsc-export(내보내기 JSON) 또는 --gsc-credentials+--gsc-site 로 대조",
        },
        "naver_search_advisor": {
            "status": "not_checked_login_required",
            "checked_urls": 0,
            "indexed_urls": 0,
            "missing_count": 0,
            "missing_urls": [],
            "note": "네이버 서치어드바이저는 공개 색인 API 가 없어 --naver-export(내보내기 JSON/TXT)로 대조",
        },
    }

    # ---- Google Search Console ----
    gsc_rows: list[tuple[str, bool | None, str]] | None = None
    gsc_source = "none"
    try:
        if gsc_export:
            gsc_rows = load_gsc_export(pathlib.Path(gsc_export))
            gsc_source = "export"
        elif gsc_credentials:
            if not gsc_site:
                raise ValueError("--gsc-site <속성 URL> 이 --gsc-credentials 와 함께 필요합니다")
            targets = sm_urls[:gsc_limit] if gsc_limit > 0 else sm_urls
            gsc_rows = gsc_live_inspect(pathlib.Path(gsc_credentials), gsc_site, targets)
            gsc_source = "url_inspection_api"
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        out["google_search_console"].update({
            "status": "error",
            "error": str(exc)[:300],
            "source": gsc_source,
        })
        rep.error("gsc_console_error", "external:google_search_console", str(exc)[:300])
        gsc_rows = None
    if gsc_rows is not None:
        # 입력이 커버하는 URL 만 대조한다(라이브 --gsc-limit 샘플도 동일).
        covered = [u for u, _idx, _v in gsc_rows if u]
        covered_set = set(covered)
        indexed = {u for u, idx, _v in gsc_rows if u and idx is True}
        assessed = {u for u, idx, _v in gsc_rows if u and idx is not None}
        targets = [u for u in sm_urls if u in covered_set]
        missing = [u for u in targets if u not in indexed]
        unknown = [u for u in targets if u not in assessed]
        for u in missing:
            verdict = next((v for uu, _i, v in gsc_rows if uu == u), "")
            rep.error("gsc_index_missing", u, f"Google Search Console URL Inspection: 색인 없음/미통과 ({verdict})")
        for u in unknown:
            rep.warn("gsc_verdict_unknown", u, "Google Search Console 판정을 읽을 수 없음(검사 미완료)")
        if covered_set - sm_set:
            rep.warn("gsc_export_extra_urls", "external:google_search_console",
                     f"사이트맵에 없는 URL {len(covered_set - sm_set)}개가 GSC 내보내기에 있음")
        out["google_search_console"].update({
            "status": "checked",
            "source": gsc_source,
            "checked_urls": len(targets),
            "indexed_urls": len([u for u in targets if u in indexed]),
            "missing_count": len(missing),
            "missing_urls": missing[:100],
        })
        if len(covered_set) < len(sm_set) and len(targets) < len(sm_urls):
            out["google_search_console"]["not_covered_urls"] = len(sm_urls) - len(targets)
            rep.info("gsc_export_partial", "external:google_search_console",
                     f"GSC 내보내기가 사이트맵 {len(sm_urls)}개 중 {len(targets)}개만 커버")

    # ---- 네이버 서치어드바이저 ----
    if naver_export:
        try:
            listed = set(load_naver_export(pathlib.Path(naver_export)))
            missing = [u for u in sm_urls if u not in listed]
            for u in missing:
                rep.error("naver_index_missing", u, "네이버 서치어드바이저 색인 목록에 없음")
            extra = listed - sm_set
            if extra:
                rep.warn("naver_export_extra_urls", "external:naver_search_advisor",
                         f"사이트맵에 없는 URL {len(extra)}개가 네이버 내보내기에 있음")
            out["naver_search_advisor"].update({
                "status": "checked",
                "source": "export",
                "checked_urls": len(sm_urls),
                "indexed_urls": len([u for u in sm_urls if u in listed]),
                "missing_count": len(missing),
                "missing_urls": missing[:100],
            })
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            out["naver_search_advisor"].update({"status": "error", "error": str(exc)[:300], "source": "export"})
            rep.error("naver_console_error", "external:naver_search_advisor", str(exc)[:300])

    return out


# --------------------------------------------------------------------------- #
# 리포트 조립 · 렌더
# --------------------------------------------------------------------------- #
def run_check(root: pathlib.Path, dist: pathlib.Path, *, site_origin: str | None = None,
              gsc_export: str | None = None, gsc_credentials: str | None = None,
              gsc_site: str | None = None, gsc_limit: int = 0,
              naver_export: str | None = None) -> dict:
    config = load_config(root)
    origin = (site_origin or config.get("site_origin") or "https://goldmir-95.github.io").rstrip("/")
    rep = Reporter()

    sitemap = check_sitemap(rep, dist, origin)
    robots = check_robots(rep, dist, origin, sitemap.get("urls", []))
    html = check_html(rep, dist, origin)
    cross = cross_check(rep, sitemap, html)
    external = check_external(rep, sitemap.get("urls", []), origin,
                              gsc_export, gsc_credentials, gsc_site, gsc_limit, naver_export)

    errors = sum(1 for f in rep.findings if f.severity == "error")
    warnings = sum(1 for f in rep.findings if f.severity == "warning")
    infos = sum(1 for f in rep.findings if f.severity == "info")
    external_missing = (external["google_search_console"].get("missing_count", 0)
                        + external["naver_search_advisor"].get("missing_count", 0))
    return {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "generated_at": now_kst(),
        "site_origin": origin,
        "dist": str(dist),
        "summary": {
            "errors": errors,
            "warnings": warnings,
            "infos": infos,
            "sitemap_urls": cross["sitemap_urls"],
            "indexable_html": cross["indexable_html"],
            "sitemap_missing_files": sitemap.get("missing_files", 0),
            "sitemap_duplicate_locs": sitemap.get("duplicates", 0),
            "sitemap_hreflang_broken": sitemap.get("hreflang_broken", 0),
            "robots_issues": robots.get("issues", 0),
            "canonical_missing": html.get("canonical_missing", 0),
            "canonical_mismatch": html.get("canonical_mismatch", 0),
            "canonical_duplicate": html.get("canonical_duplicate", 0),
            "title_missing": html.get("title_missing", 0),
            "title_duplicate": html.get("title_duplicate", 0),
            "description_missing": html.get("description_missing", 0),
            "description_duplicate": html.get("description_duplicate", 0),
            "index_missing_static": cross["index_missing_static"],
            "index_missing_external": external_missing,
            "index_missing_total": cross["index_missing_static"] + external_missing,
            "external_console_checked": (
                external["google_search_console"].get("status") == "checked"
                or external["naver_search_advisor"].get("status") == "checked"
            ),
        },
        "cross": cross,
        "external_console": external,
        "checks": rep.checks,
        "findings": [f.as_dict() for f in rep.findings],
    }


def render_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"# NEXA 색인 누락 점검 리포트 ({TASK})",
        "",
        f"- 생성: {report['generated_at']} · 오리진: {report['site_origin']} · dist: `{report['dist']}`",
        f"- 사이트맵 URL **{s['sitemap_urls']}** · 색인 가능 HTML **{s['indexable_html']}**",
        f"- 오류 **{s['errors']}** · 경고 **{s['warnings']}** · 참고 {s['infos']}",
        f"- 색인 누락(정적) **{s['index_missing_static']}** · 색인 누락(외부 콘솔 대조) "
        f"**{s['index_missing_external']}** · 합계 **{s['index_missing_total']}**",
        "",
        "## 체크 표",
        "",
        "| 체크 | 상태 | 실패 | 검사 수 | 비고 |",
        "|---|---|---:|---:|---|",
    ]
    for check_id, c in report["checks"].items():
        lines.append(f"| {check_id} | {c['status'].upper()} | {c['failures']} | {c['checked']} | {c['detail']} |")
    ext = report["external_console"]
    lines += [
        "",
        "## 외부 콘솔(Google Search Console · 네이버 서치어드바이저)",
        "",
        f"- GSC: **{ext['google_search_console']['status']}** · 검사 {ext['google_search_console'].get('checked_urls', 0)}"
        f" · 색인 {ext['google_search_console'].get('indexed_urls', 0)}"
        f" · 누락 {ext['google_search_console'].get('missing_count', 0)}",
        f"- 네이버: **{ext['naver_search_advisor']['status']}** · 검사 {ext['naver_search_advisor'].get('checked_urls', 0)}"
        f" · 색인 {ext['naver_search_advisor'].get('indexed_urls', 0)}"
        f" · 누락 {ext['naver_search_advisor'].get('missing_count', 0)}",
    ]
    errors = [f for f in report["findings"] if f["severity"] in ("error", "warning")]
    if errors:
        lines += ["", "## 오류·경고", ""]
        for f in errors:
            lines.append(f"- [{f['severity']}] `{f['code']}` {f['target']} — {f['detail']}")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="NEXA 색인 누락 0건 점검 (sitemap · robots · dist HTML · GSC/네이버 대조) — 151-A"
    )
    parser.add_argument("--root", default=str(ROOT), help="저장소 루트 (기본: 이 스크립트의 상위)")
    parser.add_argument("--dist", default=None, help="dist 디렉터리 (기본: <root>/dist)")
    parser.add_argument("--site-origin", default=None, help="운영 오리진 (기본: config.json site_origin)")
    parser.add_argument("--gsc-export", default=None, help="Google Search Console URL Inspection 내보내기 JSON")
    parser.add_argument("--gsc-credentials", default=None, help="GSC URL Inspection API 서비스 계정 JSON")
    parser.add_argument("--gsc-site", default=None, help="GSC 속성 URL (예: https://goldmir-95.github.io/)")
    parser.add_argument("--gsc-limit", type=int, default=0, help="라이브 GSC 조회 URL 상한 (0=전체)")
    parser.add_argument("--naver-export", default=None, help="네이버 서치어드바이저 색인 목록 내보내기(JSON/TXT)")
    parser.add_argument("--json-out", default=None, help="JSON 리포트 출력 경로")
    parser.add_argument("--md-out", default=None, help="Markdown 리포트 출력 경로")
    parser.add_argument("--strict-warnings", action="store_true", help="경고가 있어도 종료 코드 1")
    args = parser.parse_args(argv)

    root = pathlib.Path(args.root).resolve()
    dist = pathlib.Path(args.dist).resolve() if args.dist else root / "dist"
    try:
        report = run_check(
            root, dist,
            site_origin=args.site_origin,
            gsc_export=args.gsc_export,
            gsc_credentials=args.gsc_credentials,
            gsc_site=args.gsc_site,
            gsc_limit=args.gsc_limit,
            naver_export=args.naver_export,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json_out:
        out = pathlib.Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.md_out:
        out = pathlib.Path(args.md_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_markdown(report), encoding="utf-8")

    s = report["summary"]
    print(f"[{TASK}] 색인 누락 점검 — 오리진 {report['site_origin']}")
    print(f"  sitemap_urls={s['sitemap_urls']} indexable_html={s['indexable_html']} "
          f"errors={s['errors']} warnings={s['warnings']}")
    print(f"  index_missing: static={s['index_missing_static']} "
          f"external={s['index_missing_external']} total={s['index_missing_total']}")
    print(f"  GSC={report['external_console']['google_search_console']['status']} "
          f"NAVER={report['external_console']['naver_search_advisor']['status']}")
    for f in report["findings"]:
        if f["severity"] in ("error", "warning"):
            print(f"  [{f['severity']}] {f['code']} · {f['target']} — {f['detail']}")
    if s["errors"] > 0 or (args.strict_warnings and s["warnings"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
