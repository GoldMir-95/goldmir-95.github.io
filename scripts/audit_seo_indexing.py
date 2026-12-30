#!/usr/bin/env python3
"""142-A — NEXA 색인 누락 0건 점검 자동화 (로컬 빌드 산출물 기준·읽기 전용).

`python3 scripts/build.py --clean` 뒤 만들어지는 `dist/` 산출물
(sitemap.xml · robots.txt · 전체 HTML)만 읽어서 Google Search Console /
네이버 서치어드바이저 색인 누락의 로컬 원인을 자동 점검한다.

검사 범위
  A. 빌드 산출물 — dist/sitemap.xml · dist/robots.txt · HTML 페이지 수
  B. robots.txt — User-agent:* Allow, `Disallow: /api/` 차단, Sitemap 지시,
     전체 차단(`Disallow: /`) 금지, 사이트맵 URL 을 막는 규칙 금지
  C. sitemap.xml — XML 파싱, loc 중복·도메인·lastmod·쿼리스트링,
     xhtml:link(hreflang) 존재·중복·self·x-default·대상 존재,
     loc→파일 존재, noindex/redirect/404/초안·/api/ URL 유입,
     색인 가능 HTML ⊂ sitemap (누락 0), sitemap URL 의 canonical 일치
  D. HTML — <title> 존재·중복, meta description 존재·1개·중복,
     canonical 1개·자기 URL 일치·대상 존재·/api/ 아님,
     hreflang 중복·self·x-default·상호 참조(reciprocal),
     JSON-LD 파싱·존재·@context·최상위 @type 중복·@id 정의 중복·블록 중복,
     meta refresh 대상 존재
  E. 초안 격리 — data/drafts/*.json 의 draft slug 가 sitemap/dist 에 없음

지키는 선
  · 읽기 전용: dist/·data/ 를 수정하지 않는다. JSON/Markdown 리포트는
    --json-out / --md-out 으로 지정한 경로에만 쓴다.
  · 외부 콘솔(GSC·네이버 서치어드바이저)은 로그인 필요한데 이 스크립트는
    외부 요청을 하지 않는다. 리포트의 external_console 에
    "not_checked_login_required" 로 분리해 기록한다(실색인 수는 사용자 확인).

CLI 예
    python3 scripts/audit_seo_indexing.py
    python3 scripts/audit_seo_indexing.py --json-out reports/142a-seo-index-audit.json
    python3 scripts/audit_seo_indexing.py --strict-warnings
종료 코드: 오류 0 → 0, 오류 있음 → 1 (--strict-warnings 면 경고도 1).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
KST = dt.timezone(dt.timedelta(hours=9))
SITEMAP_NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xh": "http://www.w3.org/1999/xhtml",
    "image": "http://www.google.com/schemas/sitemap-image/1.1",
}
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VERIFICATION_FILE_RE = re.compile(r"^google[0-9a-f]+\.html$")
DEFAULT_MIN_HTML_PAGES = 162
TITLE_MAX = 60
DESC_MIN = 50
DESC_MAX = 160


# --------------------------------------------------------------------------- #
# 공통
# --------------------------------------------------------------------------- #
class Finding:
    """점검 결과 1건. severity: error | warning | info"""
    __slots__ = ("severity", "code", "target", "detail")

    def __init__(self, severity: str, code: str, target: str, detail: str = "") -> None:
        self.severity = severity
        self.code = code
        self.target = target
        self.detail = detail

    def as_dict(self) -> dict:
        return {"severity": self.severity, "code": self.code,
                "target": self.target, "detail": self.detail}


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
        """체크 단위 요약 — failures 0 이면 pass, 아니면 fail."""
        self.checks[check_id] = {
            "description": description,
            "status": "pass" if failures == 0 else "fail",
            "failures": failures,
            "checked": checked,
            "detail": detail,
        }


def load_config(root: pathlib.Path) -> dict:
    path = root / "config.json"
    if not path.is_file():
        return {"site_origin": "https://goldmir-95.github.io", "base_path": "",
                "languages": ["ko", "en", "zh-Hant"], "lang_slugs": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def now_kst() -> str:
    return dt.datetime.now(KST).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# HTML 파싱
# --------------------------------------------------------------------------- #
class PageParser(HTMLParser):
    """HTML <head> 메타데이터만 뽑는 최소 파서(외부 라이브러리 없음)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str | None = None
        self._in_title = False
        self._title_buf: list[str] = []
        self.metas: list[dict] = []
        self.links: list[dict] = []
        self.jsonld_raw: list[str] = []
        self._in_ld = False
        self._ld_buf: list[str] = []
        self.html_lang: str | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        a = {str(k).lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "html":
            self.html_lang = a.get("lang") or None
        elif tag == "title":
            self._in_title = True
            self._title_buf = []
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "script":
            if a.get("type", "").lower() == "application/ld+json":
                self._in_ld = True
                self._ld_buf = []

    def handle_startendtag(self, tag: str, attrs) -> None:
        # <meta ... /> · <link ... /> 는 handle_starttag 로도 들어오지만
        # 파서 구현 차이를 흡수한다.
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title" and self._in_title:
            self._in_title = False
            self.title = "".join(self._title_buf).strip()
        elif tag == "script" and self._in_ld:
            self._in_ld = False
            self.jsonld_raw.append("".join(self._ld_buf))

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_buf.append(data)
        if self._in_ld:
            self._ld_buf.append(data)


def rel_url_from_file(rel_path: str) -> str:
    """dist 기준 상대 파일 경로 → 사이트 루트 기준 URL 경로."""
    rel = rel_path.replace("\\", "/")
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


def file_from_url_path(url_path: str, dist: pathlib.Path) -> pathlib.Path:
    """URL 경로(쿼리 제외) → dist 안의 파일 경로."""
    p = url_path.lstrip("/")
    if p == "" or p.endswith("/"):
        return dist / p / "index.html"
    cand = dist / p
    if cand.is_dir():
        return cand / "index.html"
    return cand


def parse_page(path: pathlib.Path) -> PageParser:
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    parser.close()
    return parser


def top_level_jsonld_nodes(obj) -> list[dict]:
    """JSON-LD 블록 1개 → 최상위 노드 목록(@graph 를 펼침)."""
    if isinstance(obj, list):
        out: list[dict] = []
        for item in obj:
            out.extend(top_level_jsonld_nodes(item))
        return out
    if isinstance(obj, dict):
        graph = obj.get("@graph")
        if isinstance(graph, list):
            return [n for n in graph if isinstance(n, dict)]
        return [obj]
    return []


def collect_node_ids(node, out: list[str]) -> None:
    """@id '정의'(@type 도 함께 있는 노드)만 모은다 — 참조 {"@id": ...} 는 제외."""
    if isinstance(node, dict):
        if "@id" in node and "@type" in node and isinstance(node["@id"], str):
            out.append(node["@id"])
        for v in node.values():
            collect_node_ids(v, out)
    elif isinstance(node, list):
        for v in node:
            collect_node_ids(v, out)


# --------------------------------------------------------------------------- #
# robots.txt
# --------------------------------------------------------------------------- #
def parse_robots(text: str) -> dict:
    """robots.txt 를 간단히 파싱해 그룹·규칙·사이트맵을 돌려준다."""
    groups: list[dict] = []
    sitemaps: list[str] = []
    current: dict | None = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            if current is None or current.get("_has_rules"):
                current = {"agents": [], "rules": [], "_has_rules": False}
                groups.append(current)
            current["agents"].append(value.lower())
        elif key in ("allow", "disallow"):
            if current is None:
                current = {"agents": [], "rules": [], "_has_rules": False}
                groups.append(current)
            current["_has_rules"] = True
            current["rules"].append({"type": key, "path": value})
        elif key == "sitemap":
            sitemaps.append(value)
    for g in groups:
        g.pop("_has_rules", None)
    return {"groups": groups, "sitemaps": sitemaps}


def rule_matches(rule_path: str, url_path: str) -> bool:
    """robots 경로 규칙 매칭(와일드카드 *·$ 지원)."""
    if not rule_path:
        return False
    pattern = re.escape(rule_path)
    pattern = pattern.replace(r"\*", ".*")
    if pattern.endswith(r"\$"):
        pattern = pattern[:-2] + "$"
    return re.match("^" + pattern, url_path) is not None


def robots_blocks(path: str, rules: list[dict]) -> bool:
    """가장 긴 매칭 규칙 우선(Allow·Disallow 길이相同 시 Allow 우선)."""
    best_len = -1
    blocked = False
    for r in rules:
        if rule_matches(r["path"], path):
            length = len(r["path"])
            if length > best_len or (length == best_len and r["type"] == "allow"):
                best_len = length
                blocked = r["type"] == "disallow"
    return blocked


# --------------------------------------------------------------------------- #
# 초안 slug 수집
# --------------------------------------------------------------------------- #
def collect_draft_slugs(root: pathlib.Path) -> dict[str, str]:
    """data/drafts/*.json 어디든 dict 의 slug 값을 모아 {slug: 파일명}."""
    drafts_dir = root / "data" / "drafts"
    out: dict[str, str] = {}
    if not drafts_dir.is_dir():
        return out
    for p in sorted(drafts_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue

        def walk(node):
            if isinstance(node, dict):
                slug = node.get("slug")
                if isinstance(slug, str) and SLUG_RE.fullmatch(slug):
                    out.setdefault(slug, p.name)
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(data)
    return out


# --------------------------------------------------------------------------- #
# 메인 감사
# --------------------------------------------------------------------------- #
def audit_dist(dist_dir: pathlib.Path, root: pathlib.Path | None = None,
               min_html_pages: int = DEFAULT_MIN_HTML_PAGES) -> dict:
    root = root or ROOT
    config = load_config(root)
    origin = str(config.get("site_origin", "https://goldmir-95.github.io")).rstrip("/")
    base_path = str(config.get("base_path", "") or "").rstrip("/")
    site_prefix = origin + base_path
    rep = Reporter()

    report: dict = {
        "schema_version": "1.0.0",
        "kind": "nexa-seo-indexing-audit",
        "generated_at": now_kst(),
        "inputs": {
            "dist": str(dist_dir),
            "repo_root": str(root),
            "site_origin": origin,
            "base_path": base_path,
            "min_html_pages": min_html_pages,
        },
        "external_console": {
            "local_artifacts": {"checked": True, "status": "pending"},
            "google_search_console": {
                "checked": False,
                "status": "not_checked_login_required",
                "note": "실제 색인 생성 수·사이트맵 제출 상태·URL 검사 결과는 Google Search Console 로그인이 필요해 이 스크립트에서 확인하지 않는다 — 사용자 확인 항목.",
            },
            "naver_search_advisor": {
                "checked": False,
                "status": "not_checked_login_required",
                "note": "실제 수집·색인 현황·사이트맵 제출 상태는 네이버 서치어드바이저 로그인이 필요해 이 스크립트에서 확인하지 않는다 — 사용자 확인 항목.",
            },
        },
    }

    # ------------------------------------------------------------------ #
    # A. 필수 산출물
    # ------------------------------------------------------------------ #
    sitemap_path = dist_dir / "sitemap.xml"
    robots_path = dist_dir / "robots.txt"
    required_ok = True
    for name, path in (("sitemap.xml", sitemap_path), ("robots.txt", robots_path)):
        if not path.is_file() or path.stat().st_size == 0:
            required_ok = False
            rep.error("build.missing_artifact", name, f"{path} 가 없거나 비어 있습니다")
    rep.check("build.required_artifacts", "dist/sitemap.xml · dist/robots.txt 존재", 0 if required_ok else 1, 2)

    html_files = sorted(dist_dir.rglob("*.html")) if dist_dir.is_dir() else []
    verification_files: list[str] = []
    page_files: list[pathlib.Path] = []
    for f in html_files:
        rel = f.relative_to(dist_dir).as_posix()
        if VERIFICATION_FILE_RE.fullmatch(rel) and "<html" not in f.read_text(encoding="utf-8", errors="replace").lower():
            verification_files.append(rel)
        else:
            page_files.append(f)

    page_count = len(page_files)
    html_total = len(html_files)
    if html_total < min_html_pages:
        rep.error("build.html_page_count", str(html_total),
                  f"전체 HTML {html_total}개 < 기준 {min_html_pages}개 — 빌드 누락 의심")
    elif html_total != min_html_pages:
        rep.info("build.html_page_count", str(html_total),
                 f"전체 HTML {html_total}개(기준 {min_html_pages}개 이상)")
    rep.check("build.html_page_count", f"빌드 전체 HTML ≥ {min_html_pages}",
              0 if html_total >= min_html_pages else 1, html_total)

    # ------------------------------------------------------------------ #
    # B. robots.txt
    # ------------------------------------------------------------------ #
    robots_text = robots_path.read_text(encoding="utf-8", errors="replace") if robots_path.is_file() else ""
    robots_data = parse_robots(robots_text)
    star_groups = [g for g in robots_data["groups"] if "*" in g["agents"]]
    star_rules = [r for g in star_groups for r in g["rules"]]

    robots_summary: dict = {
        "exists": robots_path.is_file(),
        "has_star_group": bool(star_groups),
        "allow_root": any(r["type"] == "allow" and r["path"] == "/" for r in star_rules),
        "disallow_api": any(r["type"] == "disallow" and r["path"].startswith("/api/") for r in star_rules),
        "blocks_root": any(r["type"] == "disallow" and r["path"] == "/" for r in star_rules),
        "sitemaps": robots_data["sitemaps"],
        "star_rules": star_rules,
    }
    rep.check("robots.star_group", "User-agent: * 그룹 존재", 0 if star_groups else 1, 1)
    if not star_groups:
        rep.error("robots.star_group_missing", "robots.txt", "User-agent: * 그룹이 없습니다")
    rep.check("robots.allow_root", "Allow: / 존재", 0 if robots_summary["allow_root"] else 1, 1)
    if not robots_summary["allow_root"]:
        rep.warn("robots.allow_root_missing", "robots.txt", "Allow: / 규칙이 없습니다")
    # /api/ 차단 — 색인 대상이 아닌 API 경로가 크롤 예산을 쓰지 않도록 차단해야 한다.
    rep.check("robots.disallow_api", "Disallow: /api/ 차단 규칙 존재", 0 if robots_summary["disallow_api"] else 1, 1)
    if not robots_summary["disallow_api"]:
        rep.error("robots.api_not_blocked", "robots.txt",
                  "`Disallow: /api/` 규칙이 없습니다 — /api/ 경로가 크롤 대상이 될 수 있습니다")
    # 전체 차단 금지
    if robots_summary["blocks_root"]:
        rep.error("robots.blocks_root", "robots.txt", "`Disallow: /` 가 사이트 전체 색인을 막습니다")
    rep.check("robots.blocks_root", "전체 차단(Disallow: /) 없음", 1 if robots_summary["blocks_root"] else 0, 1)

    expected_sitemap = f"{site_prefix}/sitemap.xml"
    sitemap_declared = expected_sitemap in robots_data["sitemaps"]
    rep.check("robots.sitemap_directive", "Sitemap 지시가 사이트맵 URL 과 일치",
              0 if sitemap_declared else 1, 1)
    if not sitemap_declared:
        rep.error("robots.sitemap_directive_missing", "robots.txt",
                  f"Sitemap: {expected_sitemap} 지시가 없습니다(현재: {robots_data['sitemaps']})")

    report["robots"] = robots_summary

    # ------------------------------------------------------------------ #
    # C. sitemap.xml
    # ------------------------------------------------------------------ #
    sitemap_summary: dict = {}
    sitemap_entries: list[dict] = []
    sitemap_locs: list[str] = []
    sitemap_url_to_alts: dict[str, dict[str, str]] = {}
    sitemap_ok = False
    if sitemap_path.is_file():
        try:
            tree = ET.parse(sitemap_path)
            root_el = tree.getroot()
            sitemap_ok = root_el.tag.endswith("urlset")
            if not sitemap_ok:
                rep.error("sitemap.root_tag", root_el.tag, "루트가 <urlset> 이 아닙니다")
            for url_el in root_el.findall("sm:url", SITEMAP_NS):
                loc = (url_el.findtext("sm:loc", namespaces=SITEMAP_NS) or "").strip()
                lastmod = (url_el.findtext("sm:lastmod", namespaces=SITEMAP_NS) or "").strip() or None
                alts = []
                for link_el in url_el.findall("xh:link", SITEMAP_NS):
                    alts.append((link_el.attrib.get("hreflang", ""), link_el.attrib.get("href", "")))
                sitemap_entries.append({"loc": loc, "lastmod": lastmod, "alternates": alts})
                sitemap_locs.append(loc)
        except ET.ParseError as exc:
            rep.error("sitemap.xml_parse_error", "sitemap.xml", str(exc))
    else:
        rep.error("sitemap.missing", "sitemap.xml", "sitemap.xml 이 없습니다")

    loc_counts = Counter(sitemap_locs)
    duplicate_locs = sorted(loc for loc, c in loc_counts.items() if c > 1)
    for loc in duplicate_locs:
        rep.error("sitemap.duplicate_loc", loc, f"{loc_counts[loc]}회 중복")
    rep.check("sitemap.unique_locs", "sitemap <loc> 중복 0", len(duplicate_locs), len(sitemap_locs))

    bad_origin = [loc for loc in sitemap_locs if not loc.startswith(site_prefix + "/")]
    for loc in bad_origin:
        rep.error("sitemap.loc_origin", loc or "(빈 loc)", f"{site_prefix}/ 밖의 URL")
    rep.check("sitemap.loc_origin", "sitemap 모든 loc 이 사이트 도메인", len(bad_origin), len(sitemap_locs))

    query_locs = [loc for loc in sitemap_locs if "?" in loc or "#" in loc]
    for loc in query_locs:
        rep.error("sitemap.loc_query", loc, "쿼리스트링/해시 URL 은 사이트맵에 넣지 않습니다")
    rep.check("sitemap.no_query_locs", "sitemap URL 매개변수 0", len(query_locs), len(sitemap_locs))

    bad_lastmod = []
    for e in sitemap_entries:
        if e["lastmod"] is not None and not DATE_RE.fullmatch(e["lastmod"]):
            bad_lastmod.append(e["loc"])
            rep.error("sitemap.lastmod_format", e["loc"], f"lastmod 형식 오류: {e['lastmod']!r}")
    no_lastmod = [e["loc"] for e in sitemap_entries if e["lastmod"] is None]
    for loc in no_lastmod:
        rep.warn("sitemap.lastmod_missing", loc, "lastmod 없음")
    rep.check("sitemap.lastmod_format", "sitemap lastmod YYYY-MM-DD 형식", len(bad_lastmod), len(sitemap_entries))

    # sitemap URL → 파일 존재 · /api/ · 초안
    missing_targets = []
    api_locs = []
    for loc in sitemap_locs:
        parsed = urlparse(loc)
        path = parsed.path
        if base_path and path.startswith(base_path):
            path = path[len(base_path):] or "/"
        if "/api/" in path:
            api_locs.append(loc)
            rep.error("sitemap.api_url", loc, "사이트맵에 /api/ URL 이 있습니다")
        target_file = file_from_url_path(path, dist_dir)
        if not target_file.is_file():
            missing_targets.append(loc)
            rep.error("sitemap.target_missing", loc, f"대상 파일 없음: {target_file}")
    rep.check("sitemap.targets_exist", "sitemap loc → dist 파일 존재", len(missing_targets), len(sitemap_locs))
    rep.check("sitemap.no_api_url", "sitemap 에 /api/ URL 0", len(api_locs), len(sitemap_locs))

    # alternates 검사
    alt_missing = []
    alt_dup = []
    alt_no_self = []
    alt_no_xdefault = []
    alt_bad_href = []
    alt_target_missing = []
    loc_set = set(sitemap_locs)
    for e in sitemap_entries:
        loc = e["loc"]
        alts = e["alternates"]
        if not alts:
            alt_missing.append(loc)
            rep.error("sitemap.alternate_missing", loc, "xhtml:link hreflang 대체 URL 없음")
            continue
        langs = [a[0] for a in alts]
        dup = sorted(k for k, c in Counter(langs).items() if c > 1)
        if dup:
            alt_dup.append(loc)
            rep.error("sitemap.alternate_duplicate", loc, f"hreflang 중복: {dup}")
        hrefs = [a[1] for a in alts]
        if loc not in hrefs:
            alt_no_self.append(loc)
            rep.error("sitemap.alternate_self_missing", loc, "대체 URL 목록에 자기 loc 이 없습니다")
        if "x-default" not in langs:
            alt_no_xdefault.append(loc)
            rep.error("sitemap.alternate_xdefault_missing", loc, "x-default 대체 URL 없음")
        for lang, href in alts:
            if not href.startswith(site_prefix + "/"):
                alt_bad_href.append(loc)
                rep.error("sitemap.alternate_origin", loc, f"{lang} → {href} 가 사이트 도메인 밖")
            elif href not in loc_set:
                alt_target_missing.append(loc)
                rep.error("sitemap.alternate_target_missing", loc, f"{lang} → {href} 가 사이트맵에 없음")
        sitemap_url_to_alts[loc] = dict(alts)
    rep.check("sitemap.alternate_present", "sitemap 모든 URL 에 hreflang 대체 URL", len(alt_missing), len(sitemap_entries))
    rep.check("sitemap.alternate_unique", "sitemap hreflang 중복 0", len(alt_dup), len(sitemap_entries))
    rep.check("sitemap.alternate_self", "sitemap hreflang 에 self 포함", len(alt_no_self), len(sitemap_entries))
    rep.check("sitemap.alternate_xdefault", "sitemap hreflang 에 x-default 포함", len(alt_no_xdefault), len(sitemap_entries))
    rep.check("sitemap.alternate_targets_exist", "sitemap hreflang 대상이 사이트맵 URL", len(alt_target_missing) + len(alt_bad_href),
              len(sitemap_entries))

    # ------------------------------------------------------------------ #
    # D. HTML 페이지
    # ------------------------------------------------------------------ #
    pages: dict[str, dict] = {}
    for f in page_files:
        rel = f.relative_to(dist_dir).as_posix()
        rel_url = rel_url_from_file(rel)
        url = site_prefix + rel_url
        parser = parse_page(f)

        descs = [m for m in parser.metas if m.get("name", "").lower() == "description"]
        robots_meta = [m.get("content", "") for m in parser.metas if m.get("name", "").lower() == "robots"]
        is_noindex = any("noindex" in r.lower() for r in robots_meta)
        refresh_meta = [m for m in parser.metas if m.get("http-equiv", "").lower() == "refresh"]
        refresh_target = None
        if refresh_meta:
            content = refresh_meta[0].get("content", "")
            m = re.search(r"url\s*=\s*['\"]?([^'\"\s;]+)", content, re.I)
            if m:
                refresh_target = urljoin(url, m.group(1))
        canonicals = [l for l in parser.links if "canonical" in l.get("rel", "").lower().split()]
        hreflangs = [(l.get("hreflang", ""), l.get("href", "")) for l in parser.links
                     if "alternate" in l.get("rel", "").lower().split() and l.get("hreflang")]
        # 235-A: 루트 `/`(index.html)의 meta refresh 는 <noscript> 안의 폴백일 뿐이다 — 220-A 이후
        # 루트는 index,follow · 자기 canonical `/` 로 색인 가능한 정본이고 sitemap 에도 등재된다(235-A).
        # 그 밖의 meta refresh 페이지는 지금처럼 언어 루트로 보내는 리디렉트 바로가기로 본다.
        is_root_index = (rel == "index.html" and not is_noindex
                         and any(c.get("href", "").strip() == url for c in canonicals))
        is_redirect = bool(refresh_meta) and not is_root_index
        is_verification = rel in verification_files

        pages[url] = {
            "rel": rel,
            "rel_url": rel_url,
            "url": url,
            "file": f,
            "title": (parser.title or "").strip() if parser.title is not None else None,
            "descriptions": [m.get("content", "").strip() for m in descs],
            "canonicals": [c.get("href", "").strip() for c in canonicals],
            "hreflangs": hreflangs,
            "noindex": is_noindex,
            "robots": robots_meta,
            "refresh": is_redirect,
            "refresh_target": refresh_target,
            "jsonld_raw": parser.jsonld_raw,
            "indexable": (not is_noindex) and (not is_redirect) and (not is_verification),
            "html_lang": parser.html_lang,
        }

    indexable_urls = sorted(u for u, p in pages.items() if p["indexable"])
    noindex_urls = sorted(u for u, p in pages.items() if p["noindex"])
    redirect_urls = sorted(u for u, p in pages.items() if p["refresh"])
    indexable_set = set(indexable_urls)

    # sitemap ↔ 색인 가능 HTML 교차 검사
    sitemap_noindex = sorted(loc for loc in sitemap_locs
                             if loc in pages and (pages[loc]["noindex"] or pages[loc]["refresh"]))
    for loc in sitemap_noindex:
        rep.error("sitemap.noindex_url", loc, "noindex/리디렉트 페이지가 사이트맵에 있습니다")
    rep.check("sitemap.no_noindex_urls", "사이트맵에 noindex/리디렉트 페이지 0", len(sitemap_noindex), len(sitemap_locs))

    sitemap_missing_from_html = [loc for loc in sitemap_locs if loc not in pages]
    for loc in sitemap_missing_from_html:
        rep.error("sitemap.loc_not_html", loc, "사이트맵 URL 이 HTML 페이지로 존재하지 않습니다")

    indexable_not_in_sitemap = sorted(indexable_set - loc_set)
    for url in indexable_not_in_sitemap:
        rep.error("sitemap.indexable_missing", url, "색인 가능한 HTML 이 사이트맵에 없습니다(sitemap 누락)")
    rep.check("sitemap.covers_indexable", "색인 가능 HTML ⊆ sitemap (누락 0)",
              len(sitemap_missing_from_html) + len(indexable_not_in_sitemap), len(indexable_urls))

    # 초안 slug 격리
    draft_slugs = collect_draft_slugs(root)
    sitemap_text = sitemap_path.read_text(encoding="utf-8", errors="replace") if sitemap_path.is_file() else ""
    draft_leaks = []
    for slug, source in sorted(draft_slugs.items()):
        if f"/guides/{slug}/" in sitemap_text:
            draft_leaks.append(slug)
            rep.error("drafts.leaked_to_sitemap", slug, f"초안 slug 가 sitemap 에 있습니다 ({source})")
        if any((dist_dir / lang / "guides" / slug).exists() for lang in ("ko", "en", "zh-hant")):
            draft_leaks.append(slug)
            rep.error("drafts.leaked_to_dist", slug, f"초안 slug 페이지가 빌드에 있습니다 ({source})")
    rep.check("drafts.isolated", "data/drafts 초안 slug 미발행(사이트맵·dist 0)", len(set(draft_leaks)), len(draft_slugs))

    # --- 페이지별 메타 검사 ---
    title_counter: dict[str, list[str]] = defaultdict(list)
    desc_counter: dict[str, list[str]] = defaultdict(list)

    title_missing = 0
    desc_missing = 0
    desc_multiple = 0
    canonical_missing = 0
    canonical_multiple = 0
    canonical_mismatch = 0
    canonical_origin_bad = 0
    canonical_target_missing = 0
    canonical_api = 0
    hreflang_missing = 0
    hreflang_dup = 0
    hreflang_no_self = 0
    hreflang_no_xdefault = 0
    hreflang_bad_origin = 0
    hreflang_target_missing = 0
    refresh_bad = 0
    jsonld_parse_error = 0
    jsonld_missing = 0
    jsonld_context_missing = 0
    jsonld_dup_type = 0
    jsonld_dup_id = 0
    jsonld_dup_block = 0
    title_long = 0
    desc_len_bad = 0

    for url in sorted(pages):
        p = pages[url]
        rel = p["rel"]
        target_pages = indexable_urls if p["indexable"] else sorted(pages)

        # title
        title = p["title"]
        if not title:
            title_missing += 1
            rep.error("html.title_missing", rel, "<title> 이 없거나 비어 있습니다")
        else:
            if len(title) > TITLE_MAX:
                title_long += 1
                rep.warn("html.title_long", rel, f"<title> {len(title)}자 > 권장 {TITLE_MAX}자")
            if p["indexable"]:
                title_counter[title].append(rel)

        # meta description
        descs = p["descriptions"]
        if not descs:
            desc_missing += 1
            rep.error("html.description_missing", rel, '<meta name="description"> 이 없습니다')
        else:
            if len(descs) > 1:
                desc_multiple += 1
                rep.error("html.description_multiple", rel, f"description 메타 {len(descs)}개")
            content = descs[0]
            if not content:
                desc_missing += 1
                rep.error("html.description_empty", rel, "description 내용이 비어 있습니다")
            else:
                if not (DESC_MIN <= len(content) <= DESC_MAX):
                    desc_len_bad += 1
                    rep.warn("html.description_length", rel,
                             f"description {len(content)}자 (권장 {DESC_MIN}~{DESC_MAX}자)")
                if p["indexable"]:
                    desc_counter[content].append(rel)

        # canonical
        canons = p["canonicals"]
        if len(canons) != 1:
            if len(canons) == 0:
                canonical_missing += 1
                rep.error("html.canonical_missing", rel, "canonical 링크가 없습니다")
            else:
                canonical_multiple += 1
                rep.error("html.canonical_multiple", rel, f"canonical 링크 {len(canons)}개")
        else:
            canon = canons[0]
            if "/api/" in canon:
                canonical_api += 1
                rep.error("html.canonical_api", rel, f"canonical 이 /api/ 를 가리킵니다: {canon}")
            if not canon.startswith(site_prefix + "/") and canon != site_prefix + "/":
                canonical_origin_bad += 1
                rep.error("html.canonical_origin", rel, f"canonical 이 사이트 도메인 밖: {canon}")
            if p["indexable"]:
                if canon != url:
                    canonical_mismatch += 1
                    rep.error("html.canonical_mismatch", rel, f"canonical {canon} ≠ 자기 URL {url}")
                if canon.startswith(site_prefix):
                    cpath = urlparse(canon).path
                    if base_path and cpath.startswith(base_path):
                        cpath = cpath[len(base_path):] or "/"
                    if not file_from_url_path(cpath, dist_dir).is_file():
                        canonical_target_missing += 1
                        rep.error("html.canonical_target_missing", rel, f"canonical 대상 파일 없음: {canon}")
            elif p["refresh"]:
                # 바로가기 페이지 — canonical 은 리디렉트 목적지와 같은 파일이어야 한다
                if canon.startswith(site_prefix):
                    cpath = urlparse(canon).path
                    if base_path and cpath.startswith(base_path):
                        cpath = cpath[len(base_path):] or "/"
                    if not file_from_url_path(cpath, dist_dir).is_file():
                        canonical_target_missing += 1
                        rep.error("html.canonical_target_missing", rel, f"canonical 대상 파일 없음: {canon}")

        # hreflang (색인 가능 페이지에만 필수)
        hl = p["hreflangs"]
        if p["indexable"]:
            if not hl:
                hreflang_missing += 1
                rep.error("html.hreflang_missing", rel, "hreflang alternate 링크가 없습니다")
            else:
                hl_langs = [h[0] for h in hl]
                dup = sorted(k for k, c in Counter(hl_langs).items() if c > 1)
                if dup:
                    hreflang_dup += 1
                    rep.error("html.hreflang_duplicate", rel, f"hreflang 중복: {dup}")
                hrefs = [h[1] for h in hl]
                if url not in hrefs:
                    hreflang_no_self += 1
                    rep.error("html.hreflang_self_missing", rel, "hreflang 목록에 자기 URL 이 없습니다")
                if "x-default" not in hl_langs:
                    hreflang_no_xdefault += 1
                    rep.error("html.hreflang_xdefault_missing", rel, "hreflang x-default 가 없습니다")
                for lang, href in hl:
                    if not (href.startswith(site_prefix + "/") or href == site_prefix + "/"):
                        hreflang_bad_origin += 1
                        rep.error("html.hreflang_origin", rel, f"{lang} → {href} 가 사이트 도메인 밖")
                        continue
                    if href not in pages:
                        hreflang_target_missing += 1
                        rep.error("html.hreflang_target_missing", rel, f"{lang} → {href} 대상 페이지 없음")

        # meta refresh 바로가기
        if p["refresh"]:
            target = p["refresh_target"]
            if not target or not (target.startswith(site_prefix + "/") or target == site_prefix + "/"):
                refresh_bad += 1
                rep.error("html.refresh_target_invalid", rel, f"meta refresh 대상이 해석되지 않습니다: {target!r}")
            else:
                tpath = urlparse(target).path
                if base_path and tpath.startswith(base_path):
                    tpath = tpath[len(base_path):] or "/"
                if not file_from_url_path(tpath, dist_dir).is_file():
                    refresh_bad += 1
                    rep.error("html.refresh_target_missing", rel, f"meta refresh 대상 파일 없음: {target}")
            if not p["noindex"]:
                rep.warn("html.redirect_without_noindex", rel, "meta refresh 바로가기인데 noindex 가 없습니다")

        # JSON-LD
        if not p["jsonld_raw"]:
            if p["indexable"]:
                jsonld_missing += 1
                rep.error("html.jsonld_missing", rel, "색인 가능 페이지에 JSON-LD 가 없습니다")
        else:
            seen_blocks: Counter = Counter()
            top_types: list[str] = []
            node_ids: list[str] = []
            for raw in p["jsonld_raw"]:
                compact = " ".join(raw.split())
                seen_blocks[compact] += 1
                try:
                    obj = json.loads(raw)
                except Exception as exc:
                    jsonld_parse_error += 1
                    rep.error("html.jsonld_parse_error", rel, f"JSON-LD 파싱 실패: {str(exc)[:120]}")
                    continue
                if not isinstance(obj, dict) or obj.get("@context") != "https://schema.org":
                    jsonld_context_missing += 1
                    rep.warn("html.jsonld_context", rel,
                             f"@context 가 https://schema.org 가 아닙니다: {obj.get('@context') if isinstance(obj, dict) else type(obj).__name__}")
                for node in top_level_jsonld_nodes(obj):
                    t = node.get("@type")
                    if isinstance(t, str):
                        top_types.append(t)
                    elif isinstance(t, list):
                        top_types.extend(str(x) for x in t)
                    collect_node_ids(node, node_ids)
                # 참조(@id만 있는 dict)를 제외하고 정의 노드의 @id 중복을 본다
            dup_types = sorted(k for k, c in Counter(top_types).items() if c > 1)
            if dup_types:
                jsonld_dup_type += 1
                rep.error("html.jsonld_duplicate_type", rel, f"최상위 @type 중복: {dup_types}")
            dup_ids = sorted(k for k, c in Counter(node_ids).items() if c > 1)
            if dup_ids:
                jsonld_dup_id += 1
                rep.error("html.jsonld_duplicate_id", rel, f"@id 중복 정의: {dup_ids}")
            dup_block = [k for k, c in seen_blocks.items() if c > 1]
            if dup_block:
                jsonld_dup_block += 1
                rep.error("html.jsonld_duplicate_block", rel, f"같은 JSON-LD 블록 {len(dup_block)}종 중복")

    # 중복 title / description
    dup_titles = {t: rels for t, rels in title_counter.items() if len(rels) > 1}
    for t, rels in sorted(dup_titles.items()):
        rep.error("html.title_duplicate", ", ".join(sorted(rels)), f"<title> 중복: {t!r}")
    dup_descs = {d: rels for d, rels in desc_counter.items() if len(rels) > 1}
    for d, rels in sorted(dup_descs.items()):
        rep.error("html.description_duplicate", ", ".join(sorted(rels)), f"description 중복: {d[:60]!r}")

    # hreflang 상호 참조(reciprocal) — 색인 가능 페이지끼리
    non_reciprocal = 0
    root_portal = site_prefix + "/"
    for url in indexable_urls:
        p = pages[url]
        canon = p["canonicals"][0] if len(p["canonicals"]) == 1 else url
        for lang, href in p["hreflangs"]:
            if href not in pages:
                continue
            back = [h for h in pages[href]["hreflangs"] if h[1] == canon]
            if not back:
                # 235-A: 루트 `/`(220-A)는 브랜드 포털 — hreflang 으로 언어별 허브(/ko/·/en/·/zh-hant/)를
                # 가리키지만, 언어 허브 3종의 hreflang 묶음은 220-A 대로 x-default=`/en/` 인 허브끼리의
                # 대칭 묶음이다. 루트 → 언어 허브 링크(역방향은 220-A 디자인상 없음)는 info 로만 기록한다.
                if canon == root_portal and href != canon:
                    rep.info("html.hreflang_root_portal_links", p["rel"],
                             f"루트 포털 → 언어 허브 {lang} {href} (220-A 허브 묶음은 상호 대칭 아님)")
                    continue
                non_reciprocal += 1
                rep.error("html.hreflang_not_reciprocal", p["rel"],
                          f"{lang} → {href} 페이지가 {canon} 을 hreflang 으로 되가리키지 않습니다")
    rep.check("html.hreflang_reciprocal", "hreflang 상호 참조", non_reciprocal, len(indexable_urls))

    # sitemap alternates 와 HTML hreflang 대조(경고)
    alt_mismatch = 0
    for loc in sitemap_locs:
        if loc not in pages or not pages[loc]["indexable"]:
            continue
        sm_alt = sitemap_url_to_alts.get(loc, {})
        html_alt = dict(pages[loc]["hreflangs"])
        if sm_alt != html_alt:
            alt_mismatch += 1
            rep.warn("sitemap.alternate_html_mismatch", loc,
                     f"sitemap alternates ≠ HTML hreflang (sitemap={sorted(sm_alt)} html={sorted(html_alt)})")
    rep.check("sitemap.alternate_matches_html", "sitemap hreflang = HTML hreflang", alt_mismatch, len(sitemap_locs))

    # 요약
    rep.check("html.title_present", "모든 HTML 페이지 <title> 존재", title_missing, page_count)
    rep.check("html.title_unique", "색인 가능 HTML <title> 중복 0", sum(len(v) - 1 for v in dup_titles.values()), len(indexable_urls))
    rep.check("html.description_present", "모든 HTML 페이지 description 1개", desc_missing + desc_multiple, page_count)
    rep.check("html.description_unique", "색인 가능 HTML description 중복 0",
              sum(len(v) - 1 for v in dup_descs.values()), len(indexable_urls))
    rep.check("html.canonical_present", "모든 HTML 페이지 canonical 1개",
              canonical_missing + canonical_multiple, page_count)
    rep.check("html.canonical_self", "색인 가능 HTML canonical = 자기 URL",
              canonical_mismatch + canonical_origin_bad + canonical_target_missing + canonical_api, len(indexable_urls))
    rep.check("html.hreflang", "색인 가능 HTML hreflang(self·x-default·중복 0·대상 존재)",
              hreflang_missing + hreflang_dup + hreflang_no_self + hreflang_no_xdefault + hreflang_bad_origin + hreflang_target_missing,
              len(indexable_urls))
    rep.check("html.redirect_targets", "meta refresh 바로가기 대상 존재",
              refresh_bad, len(redirect_urls))
    rep.check("html.jsonld_parse", "JSON-LD 파싱 성공", jsonld_parse_error, page_count)
    rep.check("html.jsonld_present", "색인 가능 HTML JSON-LD 존재", jsonld_missing, len(indexable_urls))
    rep.check("html.jsonld_unique", "JSON-LD 최상위 @type·@id 정의·블록 중복 0",
              jsonld_dup_type + jsonld_dup_id + jsonld_dup_block, page_count)

    # robots 이 사이트맵 URL 을 막는지
    blocked_by_robots = []
    for loc in sitemap_locs:
        path = urlparse(loc).path
        if star_rules and robots_blocks(path, star_rules):
            blocked_by_robots.append(loc)
            rep.error("robots.blocks_sitemap_url", loc, "robots.txt 규칙이 사이트맵 URL 을 차단합니다")
    rep.check("robots.allows_sitemap_urls", "robots.txt 가 사이트맵 URL 을 차단하지 않음",
              len(blocked_by_robots), len(sitemap_locs))

    severities = Counter(f.severity for f in rep.findings)
    errors = severities.get("error", 0)
    warnings = severities.get("warning", 0)

    # verification 파일 존재 확인(정보)
    for rel in verification_files:
        f = dist_dir / rel
        if f.stat().st_size == 0:
            rep.error("verification.empty_file", rel, "소유확인 HTML 파일이 비어 있습니다")
        else:
            rep.info("verification.file_present", rel, f"{f.stat().st_size}바이트")

    sitemap_summary = {
        "exists": sitemap_path.is_file(),
        "well_formed": sitemap_ok,
        "url_count": len(sitemap_entries),
        "unique_loc_count": len(loc_set),
        "duplicate_locs": duplicate_locs,
        "missing_lastmod": len(no_lastmod),
        "missing_alternates": len(alt_missing),
        "languages_in_alternates": sorted({a[0] for e in sitemap_entries for a in e["alternates"]}),
    }
    report["sitemap"] = sitemap_summary
    report["pages"] = {
        "html_total": html_total,
        "html_pages": page_count,
        "indexable_pages": len(indexable_urls),
        "noindex_pages": len(noindex_urls),
        "redirect_pages": len(redirect_urls),
        "verification_files": verification_files,
        "noindex_urls": noindex_urls,
        "redirect_urls": redirect_urls,
        "sitemap_only_not_indexable": sitemap_noindex,
        "indexable_not_in_sitemap": indexable_not_in_sitemap,
        "draft_slugs_checked": len(draft_slugs),
    }
    report["summary"] = {
        "status": "fail" if errors else "pass",
        "errors": errors,
        "warnings": warnings,
        "info": severities.get("info", 0),
        "checks_total": len(rep.checks),
        "checks_failed": sum(1 for c in rep.checks.values() if c["status"] == "fail"),
        "html_total": html_total,
        "html_pages": page_count,
        "indexable_pages": len(indexable_urls),
        "sitemap_urls": len(sitemap_entries),
        "advisory": {
            "title_over_60": title_long,
            "description_out_of_50_160": desc_len_bad,
            "jsonld_context_warnings": jsonld_context_missing,
        },
    }
    report["checks"] = rep.checks
    report["findings"] = [f.as_dict() for f in rep.findings]
    if errors == 0:
        report["external_console"]["local_artifacts"]["status"] = "verified"
    else:
        report["external_console"]["local_artifacts"]["status"] = "failed"
    return report


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def severity_icon(sev: str) -> str:
    return {"error": "ERROR", "warning": "WARN", "info": "INFO"}.get(sev, sev.upper())


def render_text(report: dict, max_findings: int = 40) -> str:
    s = report["summary"]
    p = report["pages"]
    sm = report["sitemap"]
    lines = [
        f"[142a-seo-audit] status={s['status']} errors={s['errors']} warnings={s['warnings']} "
        f"checks={s['checks_total'] - s['checks_failed']}/{s['checks_total']} pass",
        f"  HTML {p['html_total']} (본문 {p['html_pages']} · 색인 가능 {p['indexable_pages']} · noindex {p['noindex_pages']} "
        f"· redirect {p['redirect_pages']} · verification {len(p['verification_files'])})",
        f"  sitemap {sm['url_count']} URL · lastmod {sm['url_count'] - sm['missing_lastmod']} "
        f"· alternates {sm['url_count'] - sm['missing_alternates']}",
        f"  초안 slug {p['draft_slugs_checked']}개 격리 확인",
        "  external console: GSC/네이버 = not_checked_login_required (사용자 확인 항목)",
    ]
    advisory = s["advisory"]
    if advisory["title_over_60"] or advisory["description_out_of_50_160"]:
        lines.append(f"  advisory: title>60 {advisory['title_over_60']}건 · "
                     f"description(50~160 밖) {advisory['description_out_of_50_160']}건")
    shown = 0
    for f in report["findings"]:
        if f["severity"] == "info":
            continue
        lines.append(f"  [{severity_icon(f['severity'])}] {f['code']} :: {f['target']} :: {f['detail']}")
        shown += 1
        if shown >= max_findings:
            rest = sum(1 for x in report["findings"][shown:] if x["severity"] != "info")
            if rest:
                lines.append(f"  ... 외 {rest}건 (전체는 --json-out 리포트)")
            break
    return "\n".join(lines)


def render_markdown(report: dict) -> str:
    s = report["summary"]
    p = report["pages"]
    sm = report["sitemap"]
    lines = [
        "# NEXA 색인 점검 자동화 리포트 (142-A)",
        "",
        f"- 생성: {report['generated_at']} (KST)",
        f"- 대상: `{report['inputs']['dist']}` · `{report['inputs']['site_origin']}{report['inputs']['base_path']}`",
        f"- 판정: **{s['status'].upper()}** — 오류 {s['errors']} · 경고 {s['warnings']} · 체크 {s['checks_total'] - s['checks_failed']}/{s['checks_total']} 통과",
        "",
        "## 요약",
        "",
        "| 항목 | 값 |",
        "|---|---|",
        f"| 전체 HTML | {p['html_total']} (본문 {p['html_pages']} + 소유확인 {len(p['verification_files'])}) |",
        f"| 색인 가능 HTML | {p['indexable_pages']} |",
        f"| noindex HTML | {p['noindex_pages']} |",
        f"| meta refresh 바로가기 | {p['redirect_pages']} |",
        f"| 사이트맵 URL | {sm['url_count']} |",
        f"| 사이트맵 lastmod 누락 | {sm['missing_lastmod']} |",
        f"| 사이트맵 hreflang 누락 | {sm['missing_alternates']} |",
        f"| 초안 slug 격리 확인 | {p['draft_slugs_checked']}개 |",
        f"| 오류 / 경고 | {s['errors']} / {s['warnings']} |",
        "",
        "## 외부 콘솔 확인 상태",
        "",
        "- Google Search Console: `not_checked_login_required` — "
        "실제 색인 생성 수·사이트맵 제출 상태·URL 검사는 로그인 필요(사용자 확인 항목)",
        "- 네이버 서치어드바이저: `not_checked_login_required` — "
        "실제 수집·색인 현황은 로그인 필요(사용자 확인 항목)",
        f"- 로컬 빌드 산출물 기준: `{report['external_console']['local_artifacts']['status']}`",
        "",
        "## 체크 목록",
        "",
        "| 체크 | 상태 | 실패 | 검사 | 설명 |",
        "|---|---|---|---|---|",
    ]
    for cid, c in report["checks"].items():
        lines.append(f"| `{cid}` | {c['status'].upper()} | {c['failures']} | {c['checked']} | {c['description']} |")
    lines += ["", "## 발견 항목", ""]
    if not report["findings"]:
        lines.append("- 없음")
    else:
        lines += ["| 심각도 | 코드 | 대상 | 상세 |", "|---|---|---|---|"]
        for f in report["findings"]:
            detail = str(f["detail"]).replace("|", "\\|")
            lines.append(f"| {severity_icon(f['severity'])} | `{f['code']}` | `{f['target']}` | {detail} |")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NEXA 색인 누락 0건 점검 자동화 (142-A·로컬 dist 기준)")
    parser.add_argument("--dist", default=str(ROOT / "dist"), help="빌드 산출물 경로 (기본: <repo>/dist)")
    parser.add_argument("--repo-root", default=str(ROOT), help="저장소 루트 (config.json·data/drafts 기준)")
    parser.add_argument("--min-html-pages", type=int, default=DEFAULT_MIN_HTML_PAGES,
                        help=f"최소 HTML 페이지 수 (기본 {DEFAULT_MIN_HTML_PAGES})")
    parser.add_argument("--json-out", default=None, help="JSON 리포트 출력 경로")
    parser.add_argument("--md-out", default=None, help="Markdown 리포트 출력 경로")
    parser.add_argument("--quiet", action="store_true", help="표준출력 요약 생략")
    parser.add_argument("--strict-warnings", action="store_true", help="경고가 있으면 종료 코드 1")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    dist_dir = pathlib.Path(args.dist).resolve()
    root = pathlib.Path(args.repo_root).resolve()
    if not dist_dir.is_dir():
        print(f"[142a-seo-audit] dist 디렉터리 없음: {dist_dir} — 먼저 `python3 scripts/build.py --clean` 를 실행하세요",
              file=sys.stderr)
        return 1
    report = audit_dist(dist_dir, root, min_html_pages=args.min_html_pages)

    if args.json_out:
        out = pathlib.Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.md_out:
        out = pathlib.Path(args.md_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_markdown(report), encoding="utf-8")
    if not args.quiet:
        print(render_text(report))

    s = report["summary"]
    if s["errors"] > 0:
        return 1
    if args.strict_warnings and s["warnings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
