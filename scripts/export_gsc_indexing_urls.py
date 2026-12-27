#!/usr/bin/env python3
"""180-A — GSC · 네이버 서치어드바이저 수동 색인 요청 우선순위 추출기 (읽기 전용).

`scripts/build.py --clean` 뒤의 `dist/` 산출물(sitemap.xml · 전체 HTML)과
`data/` 의 공개 허브 14종(`data/apps.json`) · 공개 도구 15종(`data/tool-pages.json`) ·
게임 허브(`data/registry.json`) · 가이드(`data/guides/`) · 정적 페이지(`data/pages.json`)를
합쳐 Google Search Console(URL 검사 → 색인 요청)과 네이버 서치어드바이저(웹페이지 수집 요청)에
**수동으로 색인을 요청할 우선순위 목록**을 TSV / JSON 으로 출력한다.

우선순위 (점수 = 허브 가중치 + 페이지 유형 + 신선도 + 언어, 클수록 먼저)
  · 허브 가중치 — 3대 주력 허브(LoL · TFT · 실버 팰리스) 120 · 출시 임박 신작(ananta) 95 ·
    대형 가챠/인기 허브 88 · 그 밖의 게임 허브 74~82 · 도구 허브(codes·calendar·feed·my) 48~70 ·
    upcoming 게임 허브 35~50. 표에 없는 허브는 30.
  · 페이지 유형 — 허브 25 · 도구 20 · 게임 홈 15 · 게임 하위/허브 하위 12 · 가이드 8 ·
    가이드 목록 4 · 언어 홈 5 · 정적 페이지 2.
  · 신선도(`lastmod` 기준, `--as-of` 날짜와의 차이 age_days) — 3일 이내 +30 · 7일 이내 +22 ·
    14일 이내 +14 · 30일 이내 +6 · 그 밖/미상 0.
  · 언어 — ko +3 · en +2 · zh-hant +1 (같은 내용이면 한국어를 먼저).
  · 동점이면 최신 `lastmod` → 유형 → 경로 사전순.
  · 순위 구간 — 1~20위 `P1`, 21~50위 `P2`, 51위 이하 `P3` (하루에 다 못 넣을 때 위 구간부터).

제외 규칙 (우선순위 목록에서 빠지고 `excluded[]` 에 사유가 남는다)
  · `not_found_404` — `/404.html` · `/404/`
  · `draft` — `data/tool-pages.json` status=draft · `data/apps.json pending_apps` ·
    `data/drafts/*.json` 의 초안 slug · `data/guides/*.json` 의 status 가 draft 인 가이드
  · `unverified` — 위 데이터의 status 가 `unverified` 인 페이지
  · `noindex_meta` — dist HTML 의 `<meta name="robots" content="noindex…">` 페이지
    (루트 `/`, 404, 아직 공개 전인 독립 허브 셸 등)
  · `missing_in_dist` — sitemap/data 가 공개로 선언했지만 dist 에 HTML 이 없는 경로
    (커밋된 dist 가 오래돼 재빌드가 필요한 경우 — `scripts/build.py --clean` 후 다시 실행).
    색인 요청 대상에서 뺀다.

canonical 검증
  · 색인 요청 목록에 들어가는 모든 URL(제외되지 않은 페이지)에 대해 dist HTML 의
    `<link rel="canonical" href>` 가 ① 정확히 1개이고 ② 자기 URL 과 같고
    ③ 도메인(`config.json site_origin` 의 host·scheme)이 같은지 확인한다.
  · 어긋나면 `canonical_issues[]` 에 기록하고 경고로 센다. 기본은 경고(exit 0),
    `--strict` 면 경고가 하나라도 있을 때 종료 코드 1.

CLI
    python3 scripts/export_gsc_indexing_urls.py                       # TSV → 표준 출력
    python3 scripts/export_gsc_indexing_urls.py --format json --out reports/180a-indexing.json
    python3 scripts/export_gsc_indexing_urls.py --limit 50 --out reports/180a-top50.tsv
    python3 scripts/export_gsc_indexing_urls.py --strict              # 경고 있으면 exit 1

종료 코드: 0 정상 · 1 `--strict` 경고/오류 있음 · 2 입력 오류(dist/sitemap 없음 등).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urlparse

TASK = "180-A"
SCHEMA = "nexa-gsc-indexing-priority"
SCHEMA_VERSION = "1.0.0"
KST = dt.timezone(dt.timedelta(hours=9))

ROOT = pathlib.Path(__file__).resolve().parent.parent

SITEMAP_NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xh": "http://www.w3.org/1999/xhtml",
    "image": "http://www.google.com/schemas/sitemap-image/1.1",
}

#: 3대 주력 허브 (134-A·174-A 와 같은 기준).
FLAGSHIP_HUBS: tuple[str, ...] = ("lol", "tft", "silver-palace")

#: 허브 가중치 — 3대 주력 → 출시 임박 신작 → 인기 허브 → 도구 허브 → upcoming 순.
HUB_WEIGHTS: dict[str, int] = {
    "lol": 120,
    "tft": 120,
    "silver-palace": 120,
    "ananta": 95,  # 2027-01-15 출시 예정 신작
    "genshin": 88,
    "starrail": 88,
    "wuwa": 88,
    "pokemon": 82,
    "maplestory": 82,
    "arc-raiders": 80,
    "sts2": 74,
    "codes": 70,
    "calendar": 60,
    "feed": 54,
    "gta-6": 50,
    "my": 48,
    "palworld-mobile": 40,
    "dednet": 35,
}
DEFAULT_HUB_WEIGHT = 30

#: 페이지 유형 가중치.
TYPE_BONUS: dict[str, int] = {
    "hub": 25,
    "tool": 20,
    "game_home": 15,
    "game_module": 12,
    "subhub": 12,
    "guide": 8,
    "lang_home": 5,
    "guide_index": 4,
    "static": 2,
    "other": 0,
    "root": 0,
}
TYPE_LABELS: dict[str, str] = {
    "hub": "허브",
    "tool": "도구",
    "game_home": "게임 홈",
    "game_module": "게임 하위",
    "subhub": "허브 하위",
    "guide": "가이드",
    "guide_index": "가이드 목록",
    "lang_home": "언어 홈",
    "static": "정적",
    "other": "기타",
    "root": "루트",
}

#: 신선도 보너스 — (최대 age_days, 보너스). age 0 = 기준일当日 갱신.
FRESHNESS_TIERS: tuple[tuple[int, int], ...] = ((3, 30), (7, 22), (14, 14), (30, 6))
LOCALE_BONUS: dict[str, int] = {"ko": 3, "en": 2, "zh-hant": 1}

#: 순위 구간 — (라벨, 최대 순위).
PRIORITY_BANDS: tuple[tuple[str, int], ...] = (("P1", 20), ("P2", 50))

#: 색인 요청을 보낼 콘솔 — 같은 URL 이 두 콘솔 모두의 수동 요청 목록이 된다.
CONSOLES: tuple[str, ...] = ("gsc", "naver")
CONSOLE_LABELS: dict[str, str] = {
    "gsc": "Google Search Console (URL 검사 → 색인 요청)",
    "naver": "네이버 서치어드바이저 (웹페이지 수집 요청)",
}

TSV_COLUMNS: tuple[str, ...] = (
    "rank",
    "priority",
    "score",
    "url",
    "page_type",
    "hub",
    "locale",
    "lastmod",
    "age_days",
    "canonical",
    "consoles",
    "reason",
)

#: 신규 페이지 신호로 볼 age_days 상한 (이 안이면 `new`).
NEW_AGE_DAYS = 3

DRAFT_STATUSES = {"draft", "outline-draft", "proposed", "unverified", "pending"}
VERIFICATION_FILE_RE = re.compile(r"^google[0-9a-f]+\.html$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# --------------------------------------------------------------------------- #
# HTML · sitemap 파싱
# --------------------------------------------------------------------------- #
class HeadParser(HTMLParser):
    """`<head>` 안의 robots · canonical · title 만 읽는 최소 파서."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.noindex = False
        self.robots: str | None = None
        self.canonicals: list[str] = []
        self.hreflangs: list[tuple[str, str]] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta" and (d.get("name") or "").lower() == "robots":
            self.robots = d.get("content") or ""
            if "noindex" in self.robots.lower():
                self.noindex = True
        elif tag == "link":
            rel = (d.get("rel") or "").lower().split()
            if "canonical" in rel:
                self.canonicals.append(d.get("href") or "")
            if "alternate" in rel and d.get("hreflang"):
                self.hreflangs.append((d.get("hreflang"), d.get("href") or ""))
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title and len(self.title) < 200:
            self.title += data.strip()


def parse_html_file(path: pathlib.Path) -> dict:
    """HTML 파일 1장 → {noindex, robots, canonicals, title, hreflangs}."""
    text = path.read_text(encoding="utf-8", errors="ignore")
    parser = HeadParser()
    try:
        parser.feed(text)
        parser.close()
    except Exception:  # pragma: no cover — 깨진 HTML 방어
        pass
    return {
        "noindex": parser.noindex,
        "robots": parser.robots,
        "canonicals": parser.canonicals,
        "title": parser.title,
        "hreflangs": parser.hreflangs,
    }


def parse_sitemap(sitemap_path: pathlib.Path) -> list[dict]:
    """dist/sitemap.xml → [{loc, lastmod, alternates}] (문서 순서 유지)."""
    root = ET.parse(sitemap_path).getroot()
    out: list[dict] = []
    for node in root.findall("sm:url", SITEMAP_NS):
        loc = (node.findtext("sm:loc", "", SITEMAP_NS) or "").strip()
        if not loc:
            continue
        lastmod = (node.findtext("sm:lastmod", "", SITEMAP_NS) or "").strip() or None
        alts = []
        for link in node.findall("xh:link", SITEMAP_NS):
            alts.append({"hreflang": link.get("hreflang"), "href": link.get("href")})
        out.append({"loc": loc, "lastmod": lastmod, "alternates": alts})
    return out


# --------------------------------------------------------------------------- #
# 작은 도우미
# --------------------------------------------------------------------------- #
def _load_json(path: pathlib.Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _norm_path(path: str) -> str:
    """URL 경로 정규화 — 앞 `/`, 디렉터리는 끝 `/`."""
    if not path.startswith("/"):
        path = "/" + path
    if path != "/" and "." not in path.rsplit("/", 1)[-1] and not path.endswith("/"):
        path += "/"
    return path


def url_to_dist_rel(url_path: str) -> str:
    """URL 경로 → dist 안 상대 파일 경로. `/lol/` → `lol/index.html`."""
    p = url_path.strip("/")
    if p == "":
        return "index.html"
    if url_path.endswith("/"):
        return f"{p}/index.html"
    return p


def dist_file_for(dist_dir: pathlib.Path, url_path: str) -> pathlib.Path | None:
    rel = url_to_dist_rel(url_path)
    cand = dist_dir / rel
    return cand if cand.is_file() else None


def _date(value) -> dt.date | None:
    if not isinstance(value, str):
        return None
    m = DATE_RE.match(value.strip()[:10])
    if not m:
        return None
    try:
        return dt.date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _as_of_date(value: str | None) -> dt.date:
    if not value:
        return dt.datetime.now(KST).date()
    d = _date(value)
    if d is None:
        raise ValueError(f"--as-of 는 YYYY-MM-DD 형식이어야 합니다: {value!r}")
    return d


def age_days(lastmod: str | None, as_of: dt.date) -> int | None:
    d = _date(lastmod)
    if d is None:
        return None
    return (as_of - d).days


def freshness_bonus(age: int | None) -> int:
    if age is None:
        return 0
    effective = max(age, 0)  # 미래 날짜(시계 오차)는 0일로 본다
    for limit, bonus in FRESHNESS_TIERS:
        if effective <= limit:
            return bonus
    return 0


def priority_label(rank: int) -> str:
    for label, max_rank in PRIORITY_BANDS:
        if rank <= max_rank:
            return label
    return "P3"


def _freshness_text(age: int | None) -> str:
    if age is None:
        return "lastmod 없음"
    if age < 0:
        return "미래 날짜"
    if age <= NEW_AGE_DAYS:
        return f"최근 갱신(D-{age})"
    if age <= 14:
        return f"2주 내 갱신(D-{age})"
    if age <= 30:
        return f"30일 내 갱신(D-{age})"
    return f"오래된 페이지(D-{age})"


# --------------------------------------------------------------------------- #
# data/** 공개 선언 읽기
# --------------------------------------------------------------------------- #
def load_public_declarations(repo_root: pathlib.Path) -> dict:
    """data/** 의 공개 허브·도구·게임·가이드·정적 페이지 + draft/unverified 선언."""
    data = repo_root / "data"
    apps_raw = _load_json(data / "apps.json") or {}
    tools_raw = _load_json(data / "tool-pages.json") or {}
    registry_raw = _load_json(data / "registry.json") or {}
    pages_raw = _load_json(data / "pages.json") or {}

    apps = apps_raw.get("apps") if isinstance(apps_raw, dict) else None
    apps = apps if isinstance(apps, dict) else {}
    pending_apps = apps_raw.get("pending_apps") if isinstance(apps_raw, dict) else None
    pending_apps = pending_apps if isinstance(pending_apps, dict) else {}

    tools_list = tools_raw.get("tools") if isinstance(tools_raw, dict) else []
    tools_list = tools_list if isinstance(tools_list, list) else []

    games = registry_raw.get("games") if isinstance(registry_raw, dict) else []
    games = games if isinstance(games, list) else []

    pages = pages_raw.get("pages") if isinstance(pages_raw, dict) else {}
    pages = pages if isinstance(pages, dict) else {}

    guides: dict[str, dict] = {}
    guides_dir = data / "guides"
    if guides_dir.is_dir():
        for path in sorted(guides_dir.glob("*.json")):
            g = _load_json(path)
            if isinstance(g, dict) and isinstance(g.get("slug"), str):
                guides[g["slug"]] = g

    # --- draft / unverified 선언 -------------------------------------------
    draft_paths: dict[str, str] = {}  # path(정규화) → 사유 텍스트
    unverified_paths: dict[str, str] = {}

    for slug, meta in pending_apps.items():
        draft_paths[_norm_path(f"/{slug}/")] = "data/apps.json pending_apps"

    for t in tools_list:
        if not isinstance(t, dict):
            continue
        hub = str(t.get("hub") or "").strip()
        slug = str(t.get("slug") or t.get("id") or "").strip()
        if not hub or not slug:
            continue
        status = str(t.get("status") or "draft").strip()
        path = _norm_path(f"/{hub}/{slug}/")
        if status == "unverified":
            unverified_paths[path] = "data/tool-pages.json status=unverified"
        elif status != "published":
            draft_paths[path] = f"data/tool-pages.json status={status}"

    for guide_slug, g in guides.items():
        status = str(g.get("status") or "published").strip()
        if status in ("draft", "unverified"):
            target = draft_paths if status == "draft" else unverified_paths
            for entry in (target,):
                entry[f"/guides/{guide_slug}/"] = f"data/guides/{guide_slug}.json status={status}"

    games_status: dict[str, str] = {}
    for g in games:
        if isinstance(g, dict) and g.get("slug"):
            games_status[str(g["slug"])] = str(g.get("status") or "active").strip()

    # data/drafts/*.json — 초안 slug (dict 어디든 slug + status 가 draft 계열)
    drafts_dir = data / "drafts"
    draft_slugs: dict[str, str] = {}
    if drafts_dir.is_dir():
        for path in sorted(drafts_dir.glob("*.json")):
            payload = _load_json(path)
            if payload is None:
                continue

            def walk(node, file_status: str | None = None):
                if isinstance(node, dict):
                    st = node.get("status")
                    own_status = file_status if not isinstance(st, str) else st
                    if isinstance(node.get("slug"), str) and node["slug"].strip():
                        s = str(node["status"]) if isinstance(node.get("status"), str) else (file_status or "")
                        if s.strip() in DRAFT_STATUSES or s.strip().startswith("draft"):
                            draft_slugs[node["slug"].strip()] = f"data/drafts/{path.name} status={s or 'draft'}"
                    for v in node.values():
                        walk(v, own_status)
                elif isinstance(node, list):
                    for v in node:
                        walk(v, file_status)

            walk(payload)

    return {
        "apps": apps,
        "pending_apps": pending_apps,
        "tools": tools_list,
        "games": games,
        "games_status": games_status,
        "pages": pages,
        "guides": guides,
        "draft_paths": draft_paths,
        "unverified_paths": unverified_paths,
        "draft_slugs": draft_slugs,
    }


def _guide_hub(guide: dict, hub_slugs: set[str]) -> str | None:
    """가이드 JSON → 허브 slug (game → slug 접두 → tags 순)."""
    game = guide.get("game")
    if isinstance(game, str) and game in hub_slugs:
        return game
    slug = str(guide.get("slug") or "")
    first = slug.split("-", 1)[0]
    if first in hub_slugs:
        return first
    for tag in guide.get("tags") or []:
        if isinstance(tag, str) and tag in hub_slugs:
            return tag
    return None


# --------------------------------------------------------------------------- #
# 후보 수집
# --------------------------------------------------------------------------- #
def _new_record(url: str, path: str, source: str) -> dict:
    return {
        "url": url,
        "path": path,
        "sources": [source],
        "lastmod": None,
        "lastmod_source": None,
        "in_sitemap": source == "sitemap",
        "in_dist": source == "dist",
        "dist_file": None,
        "html": None,
        "declared_status": None,
        "declared_status_source": None,
        "declared_by": [source] if source.startswith("data:") else [],
    }


def collect_candidates(
    repo_root: pathlib.Path,
    dist_dir: pathlib.Path,
    decl: dict,
    sitemap_path: pathlib.Path | None = None,
) -> tuple[dict[str, dict], dict]:
    """sitemap · dist HTML · data 공개 선언을 합쳐 {url: record} 와 입력 요약을 만든다."""
    cfg = _load_json(repo_root / "config.json") or {}
    origin = str(cfg.get("site_origin") or "https://goldmir-95.github.io").rstrip("/")
    base_path = str(cfg.get("base_path") or "").rstrip("/")
    lang_slugs: dict[str, str] = cfg.get("lang_slugs") or {"ko": "ko", "en": "en", "zh-Hant": "zh-hant"}
    lang_by_slug = {str(v): str(k) for k, v in lang_slugs.items()}

    def abs_url(path: str) -> str:
        return f"{origin}{base_path}{path}"

    def rel_path(path: str) -> str:
        """base_path 를 뗀 사이트 내 경로."""
        p = path
        if base_path and p.startswith(base_path):
            p = p[len(base_path):] or "/"
        return _norm_path(p)

    records: dict[str, dict] = {}
    info: dict = {
        "origin": origin,
        "base_path": base_path,
        "language_slugs": lang_slugs,
        "sitemap_urls": 0,
        "dist_html_files": 0,
        "dist_candidate_pages": 0,
        "verification_files_skipped": 0,
        "data_hubs": 0,
        "data_tools_published": 0,
        "data_tools_draft": 0,
        "data_games": 0,
        "data_guides": 0,
        "data_pages": 0,
    }

    # 1) sitemap -----------------------------------------------------------
    sitemap_path = sitemap_path or (dist_dir / "sitemap.xml")
    sitemap_entries = parse_sitemap(sitemap_path) if sitemap_path.is_file() else []
    for entry in sitemap_entries:
        loc = entry["loc"]
        parsed = urlparse(loc)
        path = rel_path(parsed.path or "/")
        rec = records.get(loc)
        if rec is None:
            rec = _new_record(loc, path, "sitemap")
            records[loc] = rec
        else:
            if "sitemap" not in rec["sources"]:
                rec["sources"].append("sitemap")
            rec["in_sitemap"] = True
        if entry.get("lastmod"):
            rec["lastmod"] = entry["lastmod"]
            rec["lastmod_source"] = "sitemap"
    info["sitemap_urls"] = len(sitemap_entries)

    # 2) dist HTML ---------------------------------------------------------
    if dist_dir.is_dir():
        for path in sorted(dist_dir.rglob("*.html")):
            rel = path.relative_to(dist_dir).as_posix()
            name = path.name
            if rel.count("/") == 0 and VERIFICATION_FILE_RE.match(name):
                info["verification_files_skipped"] += 1
                continue
            info["dist_html_files"] += 1
            if rel == "index.html":
                url_path = "/"
            elif rel.endswith("/index.html"):
                url_path = "/" + rel[: -len("index.html")]
            else:
                url_path = "/" + rel
            url = abs_url(url_path)
            rec = records.get(url)
            if rec is None:
                rec = _new_record(url, url_path, "dist")
                records[url] = rec
            else:
                if "dist" not in rec["sources"]:
                    rec["sources"].append("dist")
            rec["in_dist"] = True
            rec["dist_file"] = path
            rec["html"] = parse_html_file(path)
            info["dist_candidate_pages"] += 1
    else:
        info["dist_candidate_pages"] = 0

    # 3) data/** 공개 선언 ---------------------------------------------------
    def add_data(url_path: str, source: str, *, lastmod: str | None = None,
                 status: str | None = None, status_source: str | None = None) -> None:
        url_path = rel_path(url_path)
        url = abs_url(url_path)
        rec = records.get(url)
        if rec is None:
            rec = _new_record(url, url_path, f"data:{source}")
            records[url] = rec
        else:
            if f"data:{source}" not in rec["sources"]:
                rec["sources"].append(f"data:{source}")
            if f"data:{source}" not in rec["declared_by"]:
                rec["declared_by"].append(f"data:{source}")
        if lastmod and not rec["lastmod"]:
            rec["lastmod"] = lastmod
            rec["lastmod_source"] = f"data:{source}"
        if status and not rec["declared_status"]:
            rec["declared_status"] = status
            rec["declared_status_source"] = status_source or f"data:{source}"

    for slug, meta in decl["apps"].items():
        updated = meta.get("updated") if isinstance(meta, dict) else None
        add_data(f"/{slug}/", "apps", lastmod=updated if isinstance(updated, str) else None,
                 status="published", status_source="data/apps.json apps")
        info["data_hubs"] += 1

    for t in decl["tools"]:
        if not isinstance(t, dict):
            continue
        hub = str(t.get("hub") or "").strip()
        slug = str(t.get("slug") or t.get("id") or "").strip()
        if not hub or not slug:
            continue
        status = str(t.get("status") or "draft").strip()
        updated = str(t.get("updated") or "").strip()[:10] or None
        add_data(f"/{hub}/{slug}/", "tool-pages", lastmod=updated, status=status,
                 status_source="data/tool-pages.json status")
        if status == "published":
            info["data_tools_published"] += 1
        else:
            info["data_tools_draft"] += 1

    registry = _load_json(repo_root / "data" / "registry.json") or {}
    default_lang = str(cfg.get("default_language") or "en")
    module_paths = {
        "characters": "characters/",
        "calculator": "tools/calculator/",
        "map": "map/",
    }
    for g in registry.get("games", []) if isinstance(registry, dict) else []:
        if not isinstance(g, dict) or not g.get("slug"):
            continue
        slug = str(g["slug"])
        status = str(g.get("status") or "active")
        gm = _load_json(repo_root / "data" / "games" / slug / "game_meta.json") or {}
        updated = str(gm.get("updated_at") or "")[:10] or None
        for lang_key, lang_slug in lang_slugs.items():
            add_data(f"/{lang_slug}/{slug}/", "registry", lastmod=updated,
                     status=status, status_source="data/registry.json status")
            for module in g.get("modules") or []:
                if module in module_paths:
                    add_data(f"/{lang_slug}/{slug}/{module_paths[module]}", "registry",
                             lastmod=updated, status=status,
                             status_source="data/registry.json status")
        info["data_games"] += 1

    for slug, g in decl["guides"].items():
        status = str(g.get("status") or "published").strip()
        updated = str(g.get("updated_at") or "").strip()[:10] or None
        for lang_key, lang_slug in lang_slugs.items():
            add_data(f"/{lang_slug}/guides/{slug}/", "guides", lastmod=updated,
                     status=status, status_source="data/guides status")
        info["data_guides"] += 1

    for page_id, meta in decl["pages"].items():
        updated = meta.get("updated_at") if isinstance(meta, dict) else None
        for lang_key, lang_slug in lang_slugs.items():
            add_data(f"/{lang_slug}/{page_id}/", "pages",
                     lastmod=updated if isinstance(updated, str) else None,
                     status="published", status_source="data/pages.json")
        info["data_pages"] += 1

    info["lang_by_slug"] = lang_by_slug
    info["default_language"] = default_lang

    # 4) data 가 draft/unverified 로 선언한 경로도 후보로 올려 제외 사유를 남긴다.
    for path, why in decl["draft_paths"].items():
        add_data(path, "status", status="draft", status_source=why)
    for path, why in decl["unverified_paths"].items():
        add_data(path, "status", status="unverified", status_source=why)

    return records, info


# --------------------------------------------------------------------------- #
# 유형 분류 · 제외 판정 · canonical 검증
# --------------------------------------------------------------------------- #
def classify_path(record: dict, ctx: dict) -> tuple[str, str | None, str | None]:
    """경로 → (page_type, hub, locale)."""
    path = record["path"]
    segs = [s for s in path.strip("/").split("/") if s]
    apps = ctx["apps"]
    tools = ctx["tools"]
    registry_games = ctx["registry_games"]
    guide_hub = ctx["guide_hub"]
    static_pages = ctx["static_pages"]
    lang_by_slug = ctx["lang_by_slug"]

    if path == "/":
        return "root", None, None
    if len(segs) == 1:
        s = segs[0]
        if s in apps:
            return "hub", s, "ko"
        return "other", None, None
    if len(segs) == 2 and segs[0] in apps:
        if (segs[0], segs[1]) in tools:
            lang = tools[(segs[0], segs[1])].get("lang") or "ko"
            return "tool", segs[0], lang
        return "subhub", segs[0], "ko"
    first = segs[0]
    if first in lang_by_slug:
        locale = lang_by_slug[first]
        if len(segs) == 1:
            return "lang_home", None, locale
        second = segs[1]
        if second == "guides":
            if len(segs) == 2:
                return "guide_index", None, locale
            return "guide", guide_hub.get(segs[2]), locale
        if second in registry_games:
            if len(segs) == 2:
                return "game_home", second, locale
            return "game_module", second, locale
        if second in static_pages:
            return "static", None, locale
        return "other", None, locale
    # 언어 접두가 없는 그 밖의 주소(예: /lol/ 하위)
    if first in apps:
        return "subhub", first, "ko"
    return "other", None, None


def exclude_reason(record: dict, decl: dict, ctx: dict) -> tuple[str | None, str]:
    """제외 사유 (reason, detail). 제외하지 않으면 (None, "")."""
    path = record["path"]
    html = record.get("html") or {}

    # 1) 404
    if path in ("/404.html", "/404/", "/404"):
        return "not_found_404", "404 페이지"

    # 2) 데이터 선언 draft / unverified (경로 직접 + slug 매칭)
    for key, val in decl["draft_paths"].items():
        if path == key or path.startswith(key):
            return "draft", val
    for key, val in decl["unverified_paths"].items():
        if path == key or path.startswith(key):
            return "unverified", val

    segs = [s for s in path.strip("/").split("/") if s]
    for seg in segs:
        if seg in decl["draft_slugs"]:
            return "draft", decl["draft_slugs"][seg]

    # guides/game-data 파일 status 가 draft/unverified
    if record.get("declared_status") in ("draft", "unverified"):
        return record["declared_status"], record.get("declared_status_source") or "data status"

    # 3) HTML noindex
    if html.get("noindex"):
        return "noindex_meta", f"meta robots: {html.get('robots')}"

    # 4) dist 에 HTML 이 없음
    if not record.get("in_dist"):
        if record.get("in_sitemap"):
            return "missing_in_dist", "sitemap 에 있으나 dist HTML 없음 — 재빌드 필요"
        return "missing_in_dist", "data 가 공개로 선언했으나 dist HTML 없음 — 재빌드 필요"

    return None, ""


def canonical_check(record: dict, origin: str) -> tuple[str, list[dict]]:
    """canonical 자기참조·도메인 검증 → (status, issues)."""
    html = record.get("html") or {}
    canonicals: list[str] = list(html.get("canonicals") or [])
    url = record["url"]
    origin_parsed = urlparse(origin)
    issues: list[dict] = []

    if not record.get("in_dist"):
        return "unchecked", issues
    if len(canonicals) == 0:
        issues.append({"code": "canonical_missing", "severity": "warning",
                       "url": url, "detail": "<link rel=\"canonical\"> 없음"})
        return "missing", issues
    if len(canonicals) > 1:
        issues.append({"code": "canonical_multiple", "severity": "warning",
                       "url": url, "detail": f"canonical {len(canonicals)}개: {canonicals}"})
    href = canonicals[0].strip()
    parsed = urlparse(href)
    if href != url:
        issues.append({"code": "canonical_mismatch", "severity": "warning",
                       "url": url, "detail": f"자기참조 아님: canonical={href}"})
    if (parsed.scheme, parsed.netloc) != (origin_parsed.scheme, origin_parsed.netloc):
        issues.append({"code": "canonical_domain_mismatch", "severity": "warning",
                       "url": url, "detail": f"도메인 불일치: canonical host={parsed.netloc} "
                                             f"(기대 {origin_parsed.netloc})"})
    if len(canonicals) > 1 or href != url or (
        (parsed.scheme, parsed.netloc) != (origin_parsed.scheme, origin_parsed.netloc)
    ):
        return "mismatch", issues
    return "ok", issues


# --------------------------------------------------------------------------- #
# 핵심 빌더
# --------------------------------------------------------------------------- #
def build_priority_report(
    repo_root: pathlib.Path | str | None = None,
    dist_dir: pathlib.Path | str | None = None,
    *,
    limit: int = 0,
    as_of: str | None = None,
    sitemap_path: pathlib.Path | str | None = None,
) -> dict:
    """우선순위 리포트(dict)를 만든다. 테스트가 직접 호출한다."""
    repo_root = pathlib.Path(repo_root) if repo_root else ROOT
    dist_dir = pathlib.Path(dist_dir) if dist_dir else repo_root / "dist"
    as_of_date = _as_of_date(as_of)

    sp = pathlib.Path(sitemap_path) if sitemap_path is not None else dist_dir / "sitemap.xml"
    if not sp.is_file():
        raise FileNotFoundError(f"sitemap 없음: {sp}")
    if not dist_dir.is_dir():
        raise FileNotFoundError(f"dist 디렉터리 없음: {dist_dir}")

    decl = load_public_declarations(repo_root)
    records, info = collect_candidates(repo_root, dist_dir, decl, sitemap_path=sp)
    origin = info["origin"]
    hub_slugs = set(decl["apps"].keys()) | set(decl["games_status"].keys())
    ctx = {
        "apps": set(decl["apps"].keys()),
        "tools": {
            (str(t.get("hub")), str(t.get("slug") or t.get("id"))): t
            for t in decl["tools"] if isinstance(t, dict)
        },
        "registry_games": set(decl["games_status"].keys()),
        "guide_hub": {slug: _guide_hub(g, hub_slugs) for slug, g in decl["guides"].items()},
        "static_pages": set(decl["pages"].keys()),
        "lang_by_slug": info["lang_by_slug"],
    }

    issues: list[dict] = []
    excluded: list[dict] = []
    rows: list[dict] = []
    canonical_issues: list[dict] = []

    # sitemap 도메인 불일치
    origin_host = urlparse(origin).netloc
    for rec in records.values():
        if rec["in_sitemap"] and urlparse(rec["url"]).netloc != origin_host:
            issues.append({"code": "sitemap_domain_mismatch", "severity": "warning",
                           "url": rec["url"], "detail": f"sitemap URL host 가 site_origin({origin_host}) 과 다름"})

    for url, rec in records.items():
        page_type, hub, locale = classify_path(rec, ctx)
        rec["page_type"] = page_type
        rec["hub"] = hub
        rec["locale"] = locale

        reason, detail = exclude_reason(rec, decl, ctx)
        if reason:
            excluded.append({"url": url, "path": rec["path"], "reason": reason, "detail": detail,
                             "page_type": page_type, "hub": hub,
                             "in_sitemap": rec["in_sitemap"], "in_dist": rec["in_dist"],
                             "sources": list(rec["sources"])})
            if reason == "missing_in_dist":
                severity = "warning" if rec["in_sitemap"] else "info"
                issues.append({"code": "data_public_missing_in_dist" if not rec["in_sitemap"] else "sitemap_url_missing_in_dist",
                               "severity": severity, "url": url, "detail": detail})
            elif reason == "noindex_meta" and rec["in_sitemap"]:
                issues.append({"code": "sitemap_includes_noindex", "severity": "warning",
                               "url": url, "detail": "sitemap 에 있으나 noindex 페이지"})
            elif reason in ("draft", "unverified") and (
                rec["in_sitemap"] or (rec["in_dist"] and not (rec.get("html") or {}).get("noindex"))
            ):
                # noindex 셸(예: 공개 전 허브 자리표시자)은 색인 노출이 아니므로 경고하지 않는다.
                issues.append({"code": f"{reason}_page_public", "severity": "warning",
                               "url": url, "detail": detail})
            continue

        # canonical 검증 — 색인 요청 목록에 들어가는 모든 URL
        cstatus, cissues = canonical_check(rec, origin)
        for issue in cissues:
            canonical_issues.append(issue)
            issues.append(issue)
        rec["canonical_status"] = cstatus

        age = age_days(rec["lastmod"], as_of_date)
        hub_weight = HUB_WEIGHTS.get(hub, DEFAULT_HUB_WEIGHT) if hub else DEFAULT_HUB_WEIGHT
        type_bonus = TYPE_BONUS.get(page_type, 0)
        fresh_bonus = freshness_bonus(age)
        loc_bonus = LOCALE_BONUS.get(locale or "", 0)
        score = hub_weight + type_bonus + fresh_bonus + loc_bonus

        reasons = []
        if hub in FLAGSHIP_HUBS:
            reasons.append(f"주력 허브({hub})")
        elif hub:
            reasons.append(f"허브({hub})")
        else:
            reasons.append("공통 페이지")
        reasons.append(TYPE_LABELS.get(page_type, page_type))
        reasons.append(_freshness_text(age))
        if locale:
            reasons.append(locale)

        rows.append({
            "url": url,
            "path": rec["path"],
            "page_type": page_type,
            "type_label": TYPE_LABELS.get(page_type, page_type),
            "hub": hub,
            "locale": locale,
            "lastmod": rec["lastmod"],
            "lastmod_source": rec["lastmod_source"],
            "age_days": age,
            "is_new": age is not None and 0 <= age <= NEW_AGE_DAYS,
            "hub_weight": hub_weight,
            "type_bonus": type_bonus,
            "freshness_bonus": fresh_bonus,
            "locale_bonus": loc_bonus,
            "score": score,
            "canonical": cstatus,
            "canonical_href": (rec.get("html") or {}).get("canonicals", [None])[0]
            if (rec.get("html") or {}).get("canonicals") else None,
            "in_sitemap": rec["in_sitemap"],
            "in_dist": rec["in_dist"],
            "sources": list(rec["sources"]),
            "consoles": list(CONSOLES),
            "reason": " · ".join(reasons),
        })

    rows.sort(key=lambda r: (
        -r["score"],
        -( _date(r["lastmod"]).toordinal() if _date(r["lastmod"]) else 0 ),
        -r["type_bonus"],
        r["path"],
    ))
    total_ranked = len(rows)
    for idx, row in enumerate(rows, 1):
        row["rank"] = idx
        row["priority"] = priority_label(idx)

    if limit and limit > 0:
        rows = rows[:limit]

    # 경고 외 정보용 집계
    by_type: dict[str, int] = {}
    by_hub: dict[str, int] = {}
    for r in rows:
        by_type[r["page_type"]] = by_type.get(r["page_type"], 0) + 1
        key = r["hub"] or "-"
        by_hub[key] = by_hub.get(key, 0) + 1

    excl_counts: dict[str, int] = {}
    for e in excluded:
        excl_counts[e["reason"]] = excl_counts.get(e["reason"], 0) + 1

    warn = sum(1 for i in issues if i["severity"] == "warning")
    errors = sum(1 for i in issues if i["severity"] == "error")
    infos = sum(1 for i in issues if i["severity"] == "info")

    report = {
        "schema_version": SCHEMA_VERSION,
        "kind": SCHEMA,
        "task": TASK,
        "generated_at": dt.datetime.now(KST).replace(microsecond=0).isoformat(),
        "as_of": as_of_date.isoformat(),
        "site_origin": origin,
        "inputs": {
            "repo_root": str(repo_root),
            "dist_dir": str(dist_dir),
            "sitemap": str(sitemap_path) if sitemap_path else str(dist_dir / "sitemap.xml"),
            **info,
        },
        "priority_rules": {
            "score": "hub_weight + type_bonus + freshness_bonus + locale_bonus",
            "hub_weights": HUB_WEIGHTS,
            "default_hub_weight": DEFAULT_HUB_WEIGHT,
            "flagship_hubs": list(FLAGSHIP_HUBS),
            "type_bonus": TYPE_BONUS,
            "freshness_tiers": [{"max_age_days": d, "bonus": b} for d, b in FRESHNESS_TIERS],
            "locale_bonus": LOCALE_BONUS,
            "new_age_days": NEW_AGE_DAYS,
            "priority_bands": [{"label": l, "max_rank": m} for l, m in PRIORITY_BANDS],
            "tie_break": ["lastmod desc", "type_bonus desc", "path asc"],
        },
        "consoles": [{"id": c, "label": CONSOLE_LABELS[c]} for c in CONSOLES],
        "summary": {
            "candidates": len(records),
            "eligible": total_ranked,
            "returned": len(rows),
            "limit": limit,
            "excluded": len(excluded),
            "excluded_by_reason": excl_counts,
            "canonical_checked": sum(1 for r in rows if r["canonical"] != "unchecked"),
            "canonical_ok": sum(1 for r in rows if r["canonical"] == "ok"),
            "canonical_issue_urls": len({i["url"] for i in canonical_issues}),
            "warnings": warn,
            "errors": errors,
            "infos": infos,
            "by_type": by_type,
            "by_hub": by_hub,
        },
        "urls": rows,
        "excluded": excluded,
        "canonical_issues": canonical_issues,
        "issues": sorted(issues, key=lambda i: ({"error": 0, "warning": 1, "info": 2}.get(i["severity"], 3), i["code"], i.get("url", ""))),
    }
    return report


# --------------------------------------------------------------------------- #
# 렌더
# --------------------------------------------------------------------------- #
def render_tsv(report: dict) -> str:
    """우선순위 목록 → TSV (헤더 1줄 + 행, RFC 4180 탭 구분)."""
    buf = io.StringIO()
    writer = csv.writer(buf, dialect="excel-tab", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(list(TSV_COLUMNS))
    for row in report.get("urls") or []:
        writer.writerow([
            row.get("rank", ""),
            row.get("priority", ""),
            row.get("score", ""),
            row.get("url", ""),
            row.get("page_type", ""),
            row.get("hub") or "",
            row.get("locale") or "",
            row.get("lastmod") or "",
            "" if row.get("age_days") is None else row.get("age_days"),
            row.get("canonical", ""),
            ";".join(row.get("consoles") or []),
            row.get("reason", ""),
        ])
    return buf.getvalue()


def render_summary(report: dict) -> str:
    s = report["summary"]
    i = report["inputs"]
    lines = [
        f"[180-A] 색인 요청 우선순위 — 후보 {s['candidates']} · 요청 가능 {s['eligible']} · 출력 {s['returned']}"
        f" (limit {s['limit'] or '없음'}) · 제외 {s['excluded']} {s['excluded_by_reason']}",
        f"        sitemap {i['sitemap_urls']} · dist HTML {i['dist_html_files']} · data 허브 {i['data_hubs']}"
        f" · 공개 도구 {i['data_tools_published']} (draft {i['data_tools_draft']}) · 게임 {i['data_games']}"
        f" · 가이드 {i['data_guides']} · 정적 {i['data_pages']}",
        f"        canonical 검증 {s['canonical_checked']} · 정상 {s['canonical_ok']} · 문제 URL {s['canonical_issue_urls']}"
        f" · 경고 {s['warnings']} · 오류 {s['errors']} · 정보 {s['infos']}",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="180-A GSC·네이버 서치어드바이저 수동 색인 요청 우선순위 추출기 (읽기 전용)"
    )
    p.add_argument("--repo-root", default=str(ROOT), help="저장소 루트 (기본: 이 스크립트의 상위)")
    p.add_argument("--dist", default=None, help="dist 디렉터리 (기본: <repo>/dist)")
    p.add_argument("--sitemap", default=None, help="sitemap.xml 경로 (기본: <dist>/sitemap.xml)")
    p.add_argument("--format", choices=("tsv", "json"), default="tsv", help="출력 형식 (기본 tsv)")
    p.add_argument("--out", default=None, help="출력 파일 경로 (없으면 표준 출력)")
    p.add_argument("--limit", type=int, default=0, help="최대 행 수 (0 = 전체)")
    p.add_argument("--as-of", default=None, help="신선도 기준일 YYYY-MM-DD (기본: 오늘 KST)")
    p.add_argument("--strict", action="store_true", help="경고가 하나라도 있으면 종료 코드 1")
    p.add_argument("--quiet", action="store_true", help="표준 오류 요약 생략")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = pathlib.Path(args.repo_root)
    dist_dir = pathlib.Path(args.dist) if args.dist else repo_root / "dist"
    if args.limit < 0:
        print("[180-A] --limit 은 0 이상이어야 합니다", file=sys.stderr)
        return 2
    try:
        report = build_priority_report(
            repo_root, dist_dir, limit=args.limit, as_of=args.as_of, sitemap_path=args.sitemap
        )
    except (FileNotFoundError, ValueError, ET.ParseError) as exc:
        print(f"[180-A] 입력 오류: {exc}", file=sys.stderr)
        return 2

    text = (json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            if args.format == "json" else render_tsv(report))
    if args.out:
        out_path = pathlib.Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)

    if not args.quiet:
        print(render_summary(report), file=sys.stderr)

    if args.strict and (report["summary"]["warnings"] or report["summary"]["errors"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
