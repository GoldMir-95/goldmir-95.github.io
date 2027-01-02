#!/usr/bin/env python3
"""277-A — TIERQ 162 HTML 검색 유입(SEO) 구멍 전수 감사 (읽기 전용).

`scripts/build.py --clean` 이 만든 `dist/` 산출물(전체 HTML + sitemap.xml)만 읽어서
**실제 구글·네이버 검색 유입·클릭(CTR)을 깎아 먹는 결함**을 정량 집계한다.

검사 항목 (브리프 277-A Queue 2)
  T. <title>            누락 · 중복(색인 가능 페이지) · 너무 짧음/너무 김(표시 폭 기준)
  D. <meta description> 누락 · 중복 · 부실(짧음 · 과다 길이 · 문장 중간 잘림)
  C. <link canonical>   누락 · 옛 호스트(goldmir-95.github.io) · 자기 URL 불일치
  G. Open Graph         og:title / og:description / og:image 누락 · 옛 호스트 · og:url 불일치
  H. hreflang           누락 · 옛 호스트 · 대상 페이지 없음 · 비상호참조 · html lang 불일치
  S. sitemap.xml        미등재(색인 가능) · noindex 등재 · 리다이렉트 등재 · 유령 URL · 중복 · 옛 호스트
                        · sitemap↔HTML hreflang 불일치
  L. <h1>               없음 · 2개 이상
  X. 성장 공백(정보)     색인 가능 페이지 고아(내부 링크 0) · ko 전용 페이지만 있는 허브(다국어 공백)
                        · noindex 페이지 중복 설명/위임 canonical(의도된 것인지 기록)

표시 폭(display width): 전각(CJK·한글) 글자 = 2, 그 밖 = 1. 구글 SERP 잘림은 글자 수가 아니라
픽셀 폭에 가깝기 때문에 한·중·영을 같은 자로 재려고 이 단위를 쓴다.
  · 제목   너무 짧음 < 20  ·  너무 김 > 90   (대략 한글 10자 미만 / 45자 초과)
  · 설명   너무 짧음 < 80  ·  너무 김 > 200  (대략 한글 40자 미만 / 100자 초과)

지키는 선
  · 읽기 전용 — dist/·data/ 를 고치지 않는다. 결과는 표준 출력 또는 --out 경로에만 쓴다.
  · 외부 요청 없음 — 실제 색인 수(GSC·네이버)는 로그인이 필요해 다루지 않는다. 로컬 산출물 기준이다.

CLI
    python3 scripts/audit_seo_growth.py                 # 사람용 요약
    python3 scripts/audit_seo_growth.py --json          # 기계용 JSON (schema_version 1)
    python3 scripts/audit_seo_growth.py --markdown      # 문서용 Markdown
    python3 scripts/audit_seo_growth.py --json --out reports/277a-seo-growth.json
    python3 scripts/audit_seo_growth.py --dist /tmp/fixture-dist --json
종료 코드: 치명(error) 0 → 0 · error 있음 → 1 · --fail-on-warnings 면 경고도 1 · dist 없음 → 2
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from html.parser import HTMLParser
from urllib.parse import urlparse

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
DEFAULT_DIST = ROOT / "dist"
CONFIG_PATH = ROOT / "config.json"

TOOL = "audit_seo_growth"
TOOL_VERSION = "277a"
SCHEMA_VERSION = 1

SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9", "xh": "http://www.w3.org/1999/xhtml"}

# 구 자사 호스트(GitHub Pages 시절) — canonical·og·hreflang 에 남으면 색인이 갈린다.
OLD_HOSTS = ("goldmir-95.github.io", "www.goldmir-95.github.io")
VERIFICATION_FILE_RE = re.compile(r"^google[0-9a-f]+\.html$")

# 표시 폭 임계값(전각=2·반각=1)
TITLE_MIN_WIDTH = 20
TITLE_MAX_WIDTH = 90
DESC_MIN_WIDTH = 80
DESC_MAX_WIDTH = 200

# 문장이 끝난 것으로 보는 마지막 글자 — 여기에 없으면 문장 중간에 잘린 설명이다.
TERMINAL_PUNCT = (".", "!", "?", "…", "。", "！", "？", "”", "’", '"', "'", "」", "』", "】", ")", "）", "]")

CHECK_TITLES = {
    "title_missing": "<title> 누락",
    "title_duplicate": "<title> 중복",
    "title_too_short": "<title> 너무 짧음(표시 폭 < 20)",
    "title_too_long": "<title> 너무 김(표시 폭 > 90)",
    "description_missing": "<meta description> 누락",
    "description_duplicate": "<meta description> 중복(색인 가능 페이지)",
    "description_too_short": "<meta description> 부실 — 짧음(표시 폭 < 80)",
    "description_too_long": "<meta description> 과다 길이(표시 폭 > 200)",
    "description_truncated": "<meta description> 문장 중간 잘림(문장부호 없이 끝남)",
    "canonical_missing": "<link rel=canonical> 누락",
    "canonical_old_host": "canonical 옛 호스트(goldmir-95.github.io)",
    "canonical_mismatch": "canonical ≠ 자기 URL",
    "canonical_noindex_delegates": "[정보] noindex 페이지가 다른 URL 로 canonical 위임",
    "og_title_missing": "og:title 누락",
    "og_description_missing": "og:description 누락",
    "og_image_missing": "og:image 누락",
    "og_old_host": "Open Graph 옛 호스트(goldmir-95.github.io)",
    "og_url_mismatch": "og:url ≠ canonical",
    "hreflang_missing": "hreflang 대체 링크 없음",
    "hreflang_old_host": "hreflang 옛 호스트(goldmir-95.github.io)",
    "hreflang_target_missing": "hreflang 대상 페이지가 dist 에 없음",
    "hreflang_lang_mismatch": "html lang ↔ hreflang 자기 언어 불일치",
    "hreflang_not_reciprocal": "hreflang 비상호참조(클러스터 세트 불일치)",
    "hreflang_external_cluster": "[정보] noindex 포털·404 가 자기 URL 이 없는 hreflang 클러스터를 선언",
    "root_hreflang_portal": "[정보] 루트(/) → /ko/·/en/·/zh-hant/ 포털 링크(240-A·241-A 유지 결정)",
    "sitemap_missing_indexable": "sitemap 미등재 — 색인 가능 페이지",
    "sitemap_noindex_entry": "sitemap 에 noindex 페이지 등재",
    "sitemap_redirect_entry": "sitemap 에 리다이렉트 페이지 등재",
    "sitemap_ghost_entry": "sitemap 에 파일 없는 유령 URL 등재",
    "sitemap_duplicate_entry": "sitemap 중복 <loc>",
    "sitemap_old_host": "sitemap 옛 호스트/다른 호스트 <loc>",
    "sitemap_hreflang_mismatch": "sitemap xhtml:link ≠ HTML hreflang",
    "h1_missing": "<h1> 없음",
    "h1_multiple": "<h1> 2개 이상",
    "orphan_page": "색인 가능 페이지인데 내부 링크 0(고아)",
    "multilingual_gap": "[정보] ko 전용(영어·중국어판 없음) 페이지",
    "noindex_page": "[정보] noindex 페이지(의도된 색인 제외)",
    "excluded_verification_file": "[정보] 검색 소유확인 파일 — 페이지 감사 제외",
    "description_duplicate_with_noindex": "[정보] noindex 페이지와 설명 중복(색인 중복 아님)",
}

SEVERITY = {
    "title_missing": "error",
    "title_duplicate": "warning",
    "title_too_short": "warning",
    "title_too_long": "warning",
    "description_missing": "error",
    "description_duplicate": "warning",
    "description_too_short": "warning",
    "description_too_long": "warning",
    "description_truncated": "warning",
    "canonical_missing": "error",
    "canonical_old_host": "error",
    "canonical_mismatch": "error",
    "canonical_noindex_delegates": "info",
    "og_title_missing": "warning",
    "og_description_missing": "warning",
    "og_image_missing": "warning",
    "og_old_host": "error",
    "og_url_mismatch": "warning",
    "hreflang_missing": "warning",
    "hreflang_old_host": "error",
    "hreflang_target_missing": "error",
    "hreflang_lang_mismatch": "warning",
    "hreflang_not_reciprocal": "warning",
    "hreflang_external_cluster": "info",
    "root_hreflang_portal": "info",
    "sitemap_missing_indexable": "error",
    "sitemap_noindex_entry": "error",
    "sitemap_redirect_entry": "error",
    "sitemap_ghost_entry": "error",
    "sitemap_duplicate_entry": "error",
    "sitemap_old_host": "error",
    "sitemap_hreflang_mismatch": "warning",
    "h1_missing": "error",
    "h1_multiple": "error",
    "orphan_page": "warning",
    "multilingual_gap": "info",
    "noindex_page": "info",
    "excluded_verification_file": "info",
    "description_duplicate_with_noindex": "info",
}

# 우선순위 TOP 표의 판단 근거(277-A · 2027-01-02 기준).
#   weight = 검색 유입/클릭 기대 효과(높음 5 · 중간 3 · 낮음 1) — 페이지 수와 곱해 정렬한다.
#   minimal_fix = 이 결함 하나를 고칠 때 최소로 건드려야 하는 파일(기존 파일 수정은 후속 PR).
PRIORITY_RULES = {
    "description_truncated": {
        "weight": 5,
        "impact": "높음 — 구글·네이버 SERP 스니펫이 문장 중간에서 끊겨 클릭률(CTR)이 깎임. 가이드 22 + 허브·정적 7페이지",
        "minimal_fix": "scripts/build.py — Site.meta_description() 단어 중간 절단 금지(가이드 22) + data/i18n.json·site/extra/<hub>/index.html 메타 설명 마무리(7)",
    },
    "description_too_long": {
        "weight": 4,
        "impact": "높음 — 200폭 초과 설명은 SERP 에서 뒤가 잘려 핵심 혜택이 안 보임(가이드 30 + 허브·홈 14, 한국어 100자 초과 다수)",
        "minimal_fix": "scripts/build.py — Site.meta_description(): 언어별 표시 폭(한글 80~100자 · 영문 150~160자) 기준으로 절단",
    },
    "title_too_long": {
        "weight": 4,
        "impact": "중간 — 제목 끝 '· TIERQ' 또는 핵심 단어가 SERP 에서 잘림(영문 게임 허브·계산기 3페이지)",
        "minimal_fix": "data/games/gta-6/i18n.json · data/tool-pages.json (계산기 도구 title)",
    },
    "description_too_short": {
        "weight": 3,
        "impact": "중간 — 스니펫이 빈약해 검색 결과에서 클릭 명분이 약함(zh-Hant 번역 페이지 다수)",
        "minimal_fix": "data/i18n.json · data/guides/*.json (zh-Hant description/summary)",
    },
    "title_too_short": {
        "weight": 3,
        "impact": "중간 — '문의 · TIERQ' 처럼 키워드 없는 제목은 제목만 보고는 무슨 페이지인지 알 수 없음(정적 페이지 9개)",
        "minimal_fix": "data/i18n.json (about·contact·privacy·terms 제목)",
    },
    "hreflang_not_reciprocal": {
        "weight": 3,
        "impact": "중간 — hreflang 세트가 대상 페이지와 달라 검색엔진이 언어 대체를 무시할 수 있음",
        "minimal_fix": "scripts/build.py — hreflang 세트 생성 규칙 통일",
    },
    "hreflang_external_cluster": {
        "weight": 1,
        "impact": "낮음 — 404·noindex 언어 분기 5페이지가 자기 URL 없이 /ko/·/en/·/zh-hant/ 클러스터를 가리킴(noindex 라 색인 영향 없음)",
        "minimal_fix": "scripts/build.py — 404·언어 분기 페이지 hreflang 정리(선택)",
    },
    "multilingual_gap": {
        "weight": 4,
        "impact": "높음(기회) — /lol/·/tft/·/genshin/ 등 트래픽 큰 허브 32페이지가 한국어뿐. en·zh-Hant 검색 유입을 통째로 놓침",
        "minimal_fix": "site/extra/<hub>/index.html + data/i18n.json(허브 번역) — 페이지 단위 별도 차수",
    },
    "description_duplicate_with_noindex": {
        "weight": 2,
        "impact": "낮음 — noindex 언어 분기 페이지가 /en/ 페이지 설명을 그대로 씀(색인 중복은 아님)",
        "minimal_fix": "scripts/build.py — 언어 분기 페이지 전용 설명",
    },
    "orphan_page": {
        "weight": 2,
        "impact": "낮음 — 내부 링크가 없는 색인 가능 페이지",
        "minimal_fix": "scripts/build.py 또는 허브 HTML 내부 링크 추가",
    },
    "canonical_noindex_delegates": {
        "weight": 1,
        "impact": "낮음(의도 추정) — noindex 언어 분기 페이지가 /en/ 으로 canonical 위임(색인 제외 + 대표 URL 지정)",
        "minimal_fix": "변경 불필요(의도 확인만)",
    },
    "root_hreflang_portal": {
        "weight": 1,
        "impact": "낮음(유지 결정) — 240-A·241-A 에서 현행 유지 확정. 재논의 대상 아님",
        "minimal_fix": "변경 없음(240-A 결정 유지)",
    },
    "noindex_page": {
        "weight": 1,
        "impact": "낮음 — 404·언어 분기 4페이지가 noindex,follow 로 색인 제외(의도)",
        "minimal_fix": "변경 없음",
    },
    "excluded_verification_file": {
        "weight": 0,
        "impact": "없음 — 검색 소유확인 HTML 파일은 페이지가 아니라 감사 제외",
        "minimal_fix": "변경 없음",
    },
}


# --------------------------------------------------------------------------- #
# 파싱 유틸
# --------------------------------------------------------------------------- #
def display_width(text: str) -> int:
    """전각(CJK·한글) 글자 = 2, 그 밖 = 1 인 표시 폭."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def norm_space(text: str) -> str:
    return " ".join((text or "").split())


def host_of(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def is_old_host(url: str) -> bool:
    host = host_of(url)
    return host in OLD_HOSTS


class PageParser(HTMLParser):
    """페이지 하나에서 메타데이터만 뽑는 최소 HTML 파서."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str | None = None
        self.titles: list[str] = []
        self.meta_name: dict[str, list[str]] = defaultdict(list)
        self.meta_prop: dict[str, list[str]] = defaultdict(list)
        self.canonicals: list[str] = []
        self.hreflangs: list[tuple[str, str]] = []
        self.meta_refresh: list[str] = []
        self.h1_texts: list[str] = []
        self._in_title = False
        self._title_buf: list[str] = []
        self._in_h1 = False
        self._h1_buf: list[str] = []
        self._noscript_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "noscript":
            self._noscript_depth += 1
            return
        if tag == "html":
            if a.get("lang"):
                self.html_lang = a["lang"].strip()
            return
        if tag == "title":
            self._in_title = True
            self._title_buf = []
            return
        if tag == "h1":
            self._in_h1 = True
            self._h1_buf = []
            return
        if tag == "meta":
            http_equiv = (a.get("http-equiv") or "").strip().lower()
            content = (a.get("content") or "").strip()
            if http_equiv == "refresh" and self._noscript_depth == 0:
                self.meta_refresh.append(content)
            name = (a.get("name") or "").strip().lower()
            prop = (a.get("property") or "").strip().lower()
            if name:
                self.meta_name[name].append(content)
            if prop:
                self.meta_prop[prop].append(content)
            return
        if tag == "link":
            rels = (a.get("rel") or "").lower().split()
            href = (a.get("href") or "").strip()
            if "canonical" in rels and href:
                self.canonicals.append(href)
            if "alternate" in rels and a.get("hreflang") and href:
                self.hreflangs.append((a["hreflang"].strip(), href))
            return

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() in ("noscript", "title", "h1"):
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "noscript" and self._noscript_depth > 0:
            self._noscript_depth -= 1
        elif tag == "title" and self._in_title:
            self._in_title = False
            self.titles.append(norm_space("".join(self._title_buf)))
        elif tag == "h1" and self._in_h1:
            self._in_h1 = False
            self.h1_texts.append(norm_space("".join(self._h1_buf)))

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_buf.append(data)
        if self._in_h1:
            self._h1_buf.append(data)


def rel_from_path(path: pathlib.Path, dist: pathlib.Path) -> str:
    rel = path.relative_to(dist).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


def parse_page(path: pathlib.Path, dist: pathlib.Path) -> dict:
    raw = path.read_text(encoding="utf-8", errors="replace")
    parser = PageParser()
    try:
        parser.feed(raw)
        parser.close()
    except Exception:  # noqa: BLE001 — 깨진 HTML 한 장이 감사 전체를 멈추지 않게
        pass
    rel = rel_from_path(path, dist)
    robots = " ".join(parser.meta_name.get("robots") or []).lower()
    descriptions = parser.meta_name.get("description") or []
    desc = norm_space(descriptions[0]) if descriptions else ""
    title = parser.titles[0] if parser.titles else ""
    canon = parser.canonicals[0].strip() if parser.canonicals else ""
    return {
        "rel": rel,
        "file": path.relative_to(dist).as_posix(),
        "html_lang": parser.html_lang or "",
        "title": title,
        "title_count": len(parser.titles),
        "desc": desc,
        "desc_count": len(descriptions),
        "canonical": canon,
        "canonical_count": len(parser.canonicals),
        "og_title": (parser.meta_prop.get("og:title") or [""])[0].strip(),
        "og_desc": (parser.meta_prop.get("og:description") or [""])[0].strip(),
        "og_image": (parser.meta_prop.get("og:image") or [""])[0].strip(),
        "og_url": (parser.meta_prop.get("og:url") or [""])[0].strip(),
        "og_all": [v for vals in parser.meta_prop.values() for v in vals],
        "hreflang": parser.hreflangs,
        "h1": len(parser.h1_texts),
        "h1_texts": parser.h1_texts,
        "meta_refresh": parser.meta_refresh,
        "robots": robots,
        "noindex": "noindex" in robots,
    }


# --------------------------------------------------------------------------- #
# sitemap
# --------------------------------------------------------------------------- #
def parse_sitemap(path: pathlib.Path) -> dict:
    out = {"exists": path.is_file(), "urls": [], "alternates": {}, "duplicates": [], "errors": []}
    if not path.is_file():
        return out
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        out["errors"].append(f"sitemap XML 파싱 실패: {exc}")
        return out
    root = tree.getroot()
    ns = SITEMAP_NS
    seen: Counter = Counter()
    for url_el in root.findall("sm:url", ns):
        loc_el = url_el.find("sm:loc", ns)
        if loc_el is None or not (loc_el.text or "").strip():
            out["errors"].append("sitemap <url> 에 <loc> 없음")
            continue
        loc = loc_el.text.strip()
        seen[loc] += 1
        alts = {}
        for link in url_el.findall("xh:link", ns):
            lang = (link.get("hreflang") or "").strip()
            href = (link.get("href") or "").strip()
            if lang:
                alts[lang] = href
        out["urls"].append(loc)
        out["alternates"][loc] = alts
    out["duplicates"] = sorted(k for k, v in seen.items() if v > 1)
    return out


# --------------------------------------------------------------------------- #
# 감사 본체
# --------------------------------------------------------------------------- #
def load_origin(cli_origin: str | None) -> str:
    if cli_origin:
        return cli_origin.rstrip("/")
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        origin = str(cfg.get("site_origin") or "").rstrip("/")
        if origin:
            return origin
    except Exception:  # noqa: BLE001
        pass
    return "https://tierq.pages.dev"


def audit(dist: pathlib.Path, origin: str) -> dict:
    origin = origin.rstrip("/")
    checks: dict[str, dict] = {}

    def put(check_id: str, items: list, unit: str = "pages", extra: dict | None = None) -> None:
        unique = sorted(set(items)) if items and isinstance(items[0], str) else list(items)
        entry = {
            "severity": SEVERITY.get(check_id, "info"),
            "title": CHECK_TITLES.get(check_id, check_id),
            "unit": unit,
            "count": len(unique),
            "pages": unique,
        }
        if extra:
            entry.update(extra)
        checks[check_id] = entry

    html_files = sorted(dist.rglob("*.html")) if dist.is_dir() else []
    excluded: list[dict] = []
    page_paths: list[pathlib.Path] = []
    for path in html_files:
        rel = rel_from_path(path, dist)
        if path.parent == dist and VERIFICATION_FILE_RE.match(path.name):
            excluded.append({"path": rel, "reason": "google_site_verification"})
            continue
        page_paths.append(path)

    pages = {rel_from_path(p, dist): parse_page(p, dist) for p in page_paths}
    page_rels = sorted(pages)
    noindex_rels = sorted(r for r in page_rels if pages[r]["noindex"])
    indexable_rels = sorted(r for r in page_rels if not pages[r]["noindex"])

    # ---------------- T. title ----------------
    put("title_missing", [r for r in page_rels if not pages[r]["title"]])
    title_groups: dict[str, list[str]] = defaultdict(list)
    for r in indexable_rels:
        t = pages[r]["title"]
        if t:
            title_groups[t.lower()].append(r)
    put("title_duplicate", [r for v in title_groups.values() if len(v) > 1 for r in v], unit="pages",
        extra={"groups": sorted(v for v in title_groups.values() if len(v) > 1)})
    # 제목·설명 품질 경고는 실제 검색에 나가는 색인 가능 페이지에만 적용한다(404·noindex 포털 제외).
    put("title_too_short", [r for r in indexable_rels if pages[r]["title"] and display_width(pages[r]["title"]) < TITLE_MIN_WIDTH])
    put("title_too_long", [r for r in indexable_rels if pages[r]["title"] and display_width(pages[r]["title"]) > TITLE_MAX_WIDTH])

    # ---------------- D. description ----------------
    put("description_missing", [r for r in page_rels if not pages[r]["desc"]])
    desc_idx_groups: dict[str, list[str]] = defaultdict(list)
    for r in indexable_rels:
        d = pages[r]["desc"]
        if d:
            desc_idx_groups[d].append(r)
    put("description_duplicate", [r for v in desc_idx_groups.values() if len(v) > 1 for r in v], unit="pages",
        extra={"groups": sorted(v for v in desc_idx_groups.values() if len(v) > 1)})
    desc_all_groups: dict[str, list[str]] = defaultdict(list)
    for r in page_rels:
        d = pages[r]["desc"]
        if d:
            desc_all_groups[d].append(r)
    with_noindex = [v for v in desc_all_groups.values() if len(v) > 1 and any(pages[x]["noindex"] for x in v)
                    and any(not pages[x]["noindex"] for x in v)]
    put("description_duplicate_with_noindex", sorted(p for v in with_noindex for p in v), unit="pages",
        extra={"groups": sorted(with_noindex)})
    put("description_too_short", [r for r in indexable_rels if pages[r]["desc"] and display_width(pages[r]["desc"]) < DESC_MIN_WIDTH])
    put("description_too_long", [r for r in indexable_rels if pages[r]["desc"] and display_width(pages[r]["desc"]) > DESC_MAX_WIDTH])
    put("description_truncated", [r for r in indexable_rels if pages[r]["desc"] and not pages[r]["desc"].endswith(TERMINAL_PUNCT)])

    # ---------------- C. canonical ----------------
    put("canonical_missing", [r for r in page_rels if not pages[r]["canonical"]])
    put("canonical_old_host", [r for r in page_rels if pages[r]["canonical"] and is_old_host(pages[r]["canonical"])])
    canon_mismatch = []
    canon_delegates = []
    for r in page_rels:
        canon = pages[r]["canonical"]
        if not canon:
            continue
        expected = origin + r
        if canon.rstrip("/") == expected.rstrip("/"):
            continue
        if pages[r]["noindex"]:
            canon_delegates.append(r)
        else:
            canon_mismatch.append(r)
    put("canonical_mismatch", canon_mismatch,
        extra={"expected": {r: origin + r for r in canon_mismatch},
               "actual": {r: pages[r]["canonical"] for r in canon_mismatch}})
    put("canonical_noindex_delegates", canon_delegates,
        extra={"targets": {r: pages[r]["canonical"] for r in canon_delegates}})

    # ---------------- G. Open Graph ----------------
    put("og_title_missing", [r for r in page_rels if not pages[r]["og_title"]])
    put("og_description_missing", [r for r in page_rels if not pages[r]["og_desc"]])
    put("og_image_missing", [r for r in page_rels if not pages[r]["og_image"]])
    put("og_old_host", [r for r in page_rels if any(is_old_host(v) for v in (pages[r]["og_all"] or []))])
    og_url_mismatch = []
    for r in page_rels:
        ogu = pages[r]["og_url"]
        canon = pages[r]["canonical"]
        if ogu and canon and ogu.rstrip("/") != canon.rstrip("/"):
            og_url_mismatch.append(r)
    put("og_url_mismatch", og_url_mismatch,
        extra={"actual": {r: pages[r]["og_url"] for r in og_url_mismatch},
               "expected": {r: pages[r]["canonical"] for r in og_url_mismatch}})

    # ---------------- H. hreflang ----------------
    href_map: dict[str, dict[str, str]] = {r: dict(pages[r]["hreflang"]) for r in page_rels}
    hreflang_missing = [r for r in indexable_rels if not href_map[r]]
    hreflang_old = [r for r in page_rels if any(is_old_host(h) for _, h in pages[r]["hreflang"])]
    put("hreflang_missing", hreflang_missing)
    put("hreflang_old_host", hreflang_old,
        extra={"links": [{"page": r, "href": u} for r in hreflang_old for _, u in pages[r]["hreflang"] if is_old_host(u)]})
    target_missing_links: list[tuple[str, str, str]] = []
    for r in page_rels:
        for lang, url in pages[r]["hreflang"]:
            target = url[len(origin):] if url.startswith(origin) else None
            if target is None or target not in pages:
                target_missing_links.append((r, lang, url))
    put("hreflang_target_missing", [x[0] for x in target_missing_links],
        extra={"links": [{"page": p, "hreflang": l, "href": u} for p, l, u in target_missing_links]})
    lang_mismatch = []
    for r in indexable_rels:
        if r == "/":
            continue  # 루트는 240-A/241-A 유지 결정 예외(아래 root_hreflang_portal info)
        lang = (pages[r]["html_lang"] or "").lower()
        if not lang or not href_map[r]:
            continue
        self_href = href_map[r].get(lang)
        canon = pages[r]["canonical"]
        if self_href is None or (canon and self_href.rstrip("/") != canon.rstrip("/")):
            # hreflang 키 대소문자 무시 매칭
            alt = next((v for k, v in href_map[r].items() if k.lower() == lang), None)
            if alt is None or (canon and alt.rstrip("/") != canon.rstrip("/")):
                lang_mismatch.append(r)
    put("hreflang_lang_mismatch", lang_mismatch,
        extra={"details": {r: {"html_lang": pages[r]["html_lang"], "self_hreflang": href_map[r].get((pages[r]["html_lang"] or "").lower()) or next((v for k, v in href_map[r].items() if k.lower() == (pages[r]["html_lang"] or "").lower()), None), "canonical": pages[r]["canonical"]} for r in lang_mismatch}})
    nonrecip_links: list[dict] = []
    root_portal: list[str] = []
    external_cluster: list[str] = []
    for r in page_rels:
        S = href_map[r]
        if not S:
            continue
        own_urls = set(u.rstrip("/") for u in S.values())
        if (origin + r).rstrip("/") not in own_urls:
            external_cluster.append(r)  # 404·noindex 언어 분기 페이지 — 자기 URL 이 세트에 없다
        for lang, url in pages[r]["hreflang"]:
            target = url[len(origin):] if url.startswith(origin) else None
            if target is None or target not in pages:
                continue
            # 상호참조 = 대상 페이지도 '같은 (언어→URL) 세트'를 선언해야 한다(자기 자신 포함).
            if href_map[target] != S:
                if r == "/" and target in ("/ko/", "/en/", "/zh-hant/"):
                    root_portal.append(r)
                    continue
                nonrecip_links.append({"page": r, "hreflang": lang, "href": url, "target": target,
                                       "target_hreflang": sorted(href_map[target].items())})
    put("hreflang_not_reciprocal", [x["page"] for x in nonrecip_links],
        extra={"rule": "대상 페이지의 hreflang 세트가 원 페이지와 동일해야 한다", "links": nonrecip_links})
    put("root_hreflang_portal", sorted(set(root_portal)),
        extra={"decision": "docs/240a-root-hreflang-decision.md · 241-A 현행 유지 확정"})
    put("hreflang_external_cluster", external_cluster,
        extra={"note": "자기 URL 이 hreflang 세트에 없는 페이지(404·noindex 언어 분기) — noindex 라 색인 영향 없음"})

    # ko 전용(영어·중국어판 없음) 페이지 = hreflang 이 ko + x-default 뿐인 색인 가능 페이지
    ko_only = [r for r in indexable_rels
               if href_map[r] and set(k.lower() for k in href_map[r]) <= {"ko", "x-default"}]
    put("multilingual_gap", ko_only,
        extra={"note": "영어(en)·중국어(zh-Hant) 대체 페이지 없음 — hreflang 에 ko·x-default 만 있는 페이지"})

    # ---------------- S. sitemap ----------------
    sm = parse_sitemap(dist / "sitemap.xml")
    sm_locs: list[str] = sm["urls"]
    sm_dups: list[str] = sm["duplicates"]
    sm_old: list[str] = []
    sm_ghost: list[str] = []
    sm_noindex: list[str] = []
    sm_redirect: list[str] = []
    sm_hreflang_mismatch: list[str] = []
    loc_to_rel: dict[str, str] = {}
    seen_locs: set[str] = set()
    for loc in sm_locs:
        if loc in seen_locs:
            continue  # 중복 <loc> 는 sitemap_duplicate_entry 로 따로 집계
        seen_locs.add(loc)
        if not loc.startswith(origin + "/") and loc != origin:
            host = host_of(loc)
            if host in OLD_HOSTS or host != host_of(origin):
                sm_old.append(loc)
                continue
        rel = loc[len(origin):] if loc.startswith(origin) else ""
        if rel == "":
            rel = "/"
        loc_to_rel[loc] = rel
        if rel not in pages:
            sm_ghost.append(loc)
            continue
        pg = pages[rel]
        if pg["noindex"]:
            sm_noindex.append(rel)
        if pg["meta_refresh"]:
            sm_redirect.append(rel)
        expected_alts = {k: v for k, v in pg["hreflang"]}
        sm_alts = sm["alternates"].get(loc, {})
        if sm_alts != expected_alts:
            sm_hreflang_mismatch.append(rel)
    sm_rels = set(loc_to_rel.values())
    missing_indexable = [r for r in indexable_rels if r not in sm_rels]
    put("sitemap_missing_indexable", missing_indexable,
        extra={"urls": [origin + r for r in missing_indexable]})
    put("sitemap_noindex_entry", sm_noindex)
    put("sitemap_redirect_entry", sm_redirect)
    put("sitemap_ghost_entry", sm_ghost)
    put("sitemap_duplicate_entry", sm_dups, unit="urls")
    put("sitemap_old_host", sm_old, unit="urls")
    put("sitemap_hreflang_mismatch", sm_hreflang_mismatch)

    # ---------------- L. h1 ----------------
    put("h1_missing", [r for r in page_rels if pages[r]["h1"] == 0])
    put("h1_multiple", [r for r in page_rels if pages[r]["h1"] > 1],
        extra={"counts": {r: pages[r]["h1"] for r in page_rels if pages[r]["h1"] > 1}})

    # ---------------- X. 내부 링크(고아) ----------------
    inbound: Counter = Counter()
    href_re = re.compile(r'href=["\']([^"\'#?]+)')
    for rel in page_rels:
        path = dist / pages[rel]["file"]
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for href in href_re.findall(text):
            h = href.strip()
            if h.startswith(origin):
                h = h[len(origin):] or "/"
            elif h.startswith("http://") or h.startswith("https://") or h.startswith("mailto:") or h.startswith("tel:"):
                continue
            if not h.startswith("/"):
                continue
            if not h.endswith("/") and not h.endswith(".html"):
                h = h + "/"
            if h != rel and h in pages:
                inbound[h] += 1
    put("orphan_page", [r for r in indexable_rels if inbound[r] == 0],
        extra={"noindex_orphans": sorted(r for r in noindex_rels if inbound[r] == 0 and r != "/404.html")})

    # ---------------- 정보성 ----------------
    put("noindex_page", noindex_rels, extra={"robots": {r: pages[r]["robots"] for r in noindex_rels}})
    put("excluded_verification_file", [e["path"] for e in excluded], unit="files")

    # ---------------- 요약 ----------------
    error_ids = [k for k, v in checks.items() if v["severity"] == "error" and v["count"] > 0]
    warning_ids = [k for k, v in checks.items() if v["severity"] == "warning" and v["count"] > 0]
    info_ids = [k for k, v in checks.items() if v["severity"] == "info" and v["count"] > 0]
    errors_total = sum(checks[k]["count"] for k in error_ids)
    warnings_total = sum(checks[k]["count"] for k in warning_ids)
    infos_total = sum(checks[k]["count"] for k in info_ids)
    pages_with_findings = sorted({p for k in error_ids + warning_ids for p in checks[k]["pages"] if isinstance(p, str)})

    # 우선순위 TOP 표
    ranked = []
    for cid, rule in PRIORITY_RULES.items():
        c = checks.get(cid)
        if not c or c["count"] <= 0:
            continue
        ranked.append({
            "id": cid,
            "title": c["title"],
            "severity": c["severity"],
            "unit": c["unit"],
            "pages_affected": c["count"],
            "weight": rule["weight"],
            "score": c["count"] * rule["weight"],
            "expected_impact": rule["impact"],
            "minimal_fix_files": rule["minimal_fix"],
            "examples": c["pages"][:3],
        })
    ranked.sort(key=lambda x: (-x["score"], x["id"]))
    for i, item in enumerate(ranked, 1):
        item["rank"] = i

    clean = sorted(k for k, v in checks.items()
                   if v["count"] == 0 and v["severity"] in ("error", "warning"))

    # 정렬: error → warning → info, important first
    ordered_checks = {}
    for k in sorted(checks, key=lambda x: ({"error": 0, "warning": 1, "info": 2}[checks[x]["severity"]],
                                           -checks[x]["count"], x)):
        ordered_checks[k] = checks[k]

    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "schema_version": SCHEMA_VERSION,
        "site_origin": origin,
        "thresholds": {
            "display_width": "전각(CJK·한글)=2 · 반각=1",
            "title_min_width": TITLE_MIN_WIDTH,
            "title_max_width": TITLE_MAX_WIDTH,
            "description_min_width": DESC_MIN_WIDTH,
            "description_max_width": DESC_MAX_WIDTH,
        },
        "scanned": {
            "html_files": len(html_files),
            "audited_pages": len(page_rels),
            "indexable_pages": len(indexable_rels),
            "noindex_pages": len(noindex_rels),
            "localized_pages": len(page_rels) - len(ko_only),
            "ko_only_pages": len(ko_only),
            "excluded": excluded,
        },
        "summary": {
            "errors": errors_total,
            "warnings": warnings_total,
            "infos": infos_total,
            "error_checks": len(error_ids),
            "warning_checks": len(warning_ids),
            "pages_with_findings": len(pages_with_findings),
            "clean_checks": len(clean),
            "status": "pass" if errors_total == 0 else "fail",
        },
        "sitemap": {
            "exists": sm["exists"],
            "urls": len(sm_locs),
            "duplicates": sm_dups,
            "missing_indexable": checks["sitemap_missing_indexable"]["pages"],
            "noindex_entries": sm_noindex,
            "redirect_entries": sm_redirect,
            "ghost_entries": sm_ghost,
            "old_host_entries": sm_old,
            "hreflang_mismatch": sm_hreflang_mismatch,
            "parse_errors": sm["errors"],
        },
        "hreflang": {
            "ok": checks["hreflang_target_missing"]["count"] == 0 and checks["hreflang_lang_mismatch"]["count"] == 0
                  and checks["hreflang_not_reciprocal"]["count"] == 0,
            "not_reciprocal_links": len(nonrecip_links),
            "not_reciprocal_pages": checks["hreflang_not_reciprocal"]["count"],
            "root_portal_exception": len(root_portal) > 0,
            "external_cluster_pages": len(external_cluster),
            "ko_only_pages": len(ko_only),
        },
        "checks": ordered_checks,
        "priority_targets": ranked,
        "clean_checks": clean,
    }


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def render_text(report: dict) -> str:
    s = report["summary"]
    sc = report["scanned"]
    lines = [
        f"277-A SEO 성장 감사 — {report['site_origin']}",
        f"  HTML {sc['html_files']}개 · 감사 {sc['audited_pages']} · 색인 가능 {sc['indexable_pages']} · noindex {sc['noindex_pages']} · ko 전용 {sc['ko_only_pages']}",
        f"  sitemap {report['sitemap']['urls']} URL · 미등재(색인 가능) {len(report['sitemap']['missing_indexable'])} · noindex 등재 {len(report['sitemap']['noindex_entries'])}",
        f"  결과: errors {s['errors']} · warnings {s['warnings']} · infos {s['infos']} · status {s['status']}",
        "",
        "결함(경고 이상, 건수 순):",
    ]
    for cid, c in report["checks"].items():
        if c["severity"] == "info" or c["count"] == 0:
            continue
        lines.append(f"  [{c['severity']:7}] {cid:28} {c['count']:>3} {c['unit']:6} — {c['title']}")
    lines.append("")
    lines.append("우선순위 TOP:")
    for t in report["priority_targets"][:10]:
        lines.append(f"  {t['rank']:>2}. {t['id']:30} {t['pages_affected']:>3} {t['unit']:6} · {t['expected_impact'][:70]}")
    lines.append("")
    lines.append("통과(0건) 검사: " + ", ".join(report["clean_checks"]))
    return "\n".join(lines)


def render_markdown(report: dict) -> str:
    s = report["summary"]
    sc = report["scanned"]
    lines = [
        f"## 277-A SEO 성장 감사 결과 (`{report['site_origin']}`)",
        "",
        f"- 스캔: HTML **{sc['html_files']}**개 → 감사 **{sc['audited_pages']}** (제외 {len(sc['excluded'])}: 검색 소유확인 파일) "
        f"· 색인 가능 **{sc['indexable_pages']}** · noindex **{sc['noindex_pages']}** · ko 전용 **{sc['ko_only_pages']}**",
        f"- sitemap: **{report['sitemap']['urls']}** URL · 미등재(색인 가능) **{len(report['sitemap']['missing_indexable'])}** "
        f"· noindex 등재 **{len(report['sitemap']['noindex_entries'])}** · 리다이렉트 등재 **{len(report['sitemap']['redirect_entries'])}**",
        f"- 결과: **errors {s['errors']}** · **warnings {s['warnings']}** · infos {s['infos']} · status **{s['status']}**",
        "",
        "### 우선순위 수정 타겟",
        "",
        "| 순위 | 결함 ID | 영향 페이지 | 기대 유입·클릭 효과 | 최소 수정 파일 |",
        "|---:|---|---:|---|---|",
    ]
    for t in report["priority_targets"][:10]:
        lines.append(f"| {t['rank']} | `{t['id']}` | {t['pages_affected']} {t['unit']} | {t['expected_impact']} | {t['minimal_fix_files']} |")
    lines += ["", "### 전체 검사 집계", "", "| 심각도 | 검사 ID | 건수 | 단위 | 제목 |", "|---|---|---:|---|---|"]
    for cid, c in report["checks"].items():
        lines.append(f"| {c['severity']} | `{cid}` | {c['count']} | {c['unit']} | {c['title']} |")
    if report["clean_checks"]:
        lines += ["", "### 통과(0건) 검사", "", ", ".join(f"`{x}`" for x in report["clean_checks"])]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="277-A TIERQ 162 HTML 검색 유입(SEO) 구멍 전수 감사")
    ap.add_argument("--dist", default=str(DEFAULT_DIST), help="빌드 산출물 dist 경로 (기본: 저장소/dist)")
    ap.add_argument("--site-origin", default=None, help="사이트 오리진 (기본: config.json site_origin)")
    ap.add_argument("--json", action="store_true", help="JSON 출력 (schema_version 1)")
    ap.add_argument("--markdown", action="store_true", help="Markdown 출력")
    ap.add_argument("--out", default=None, help="출력 파일 경로(비우면 표준 출력)")
    ap.add_argument("--fail-on-warnings", action="store_true", help="경고가 있어도 종료 코드 1")
    args = ap.parse_args(argv)

    dist = pathlib.Path(args.dist)
    if not dist.is_absolute():
        dist = (pathlib.Path.cwd() / dist).resolve()
    if not dist.is_dir():
        print(f"dist 없음: {dist} — 먼저 python3 scripts/build.py --clean 을 실행하세요.", file=sys.stderr)
        return 2

    origin = load_origin(args.site_origin)
    report = audit(dist, origin)
    if args.json:
        out = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=False)
    elif args.markdown:
        out = render_markdown(report)
    else:
        out = render_text(report)

    if args.out:
        out_path = pathlib.Path(args.out)
        if not out_path.is_absolute():
            out_path = (pathlib.Path.cwd() / out_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out + ("\n" if not out.endswith("\n") else ""), encoding="utf-8")
        print(f"written: {out_path}")
    else:
        print(out)

    if report["summary"]["errors"] > 0:
        return 1
    if args.fail_on_warnings and report["summary"]["warnings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
