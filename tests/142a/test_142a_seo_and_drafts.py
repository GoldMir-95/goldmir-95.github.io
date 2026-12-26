#!/usr/bin/env python3
"""142-A 회귀 테스트 — SEO 색인 점검 자동화 · 0건 검색어 큐레이션 파이프라인 어댑터 · 에버그린 FAQ 초안 5편.

    python3 -m pytest tests/142a/ -v

검증 범위
  1) data/drafts/142a-evergreen-faq-drafts.json — 스키마·5편·status draft·auto_publish false·
     3언어 제목/메타 길이·summary_3lines·target_keywords·sections(H2·표·limits)·FAQ 5문항·
     FAQPage JSON-LD 변환·related_tools·internal_links(실제 빌드·앵커 실재)·source_refs(공식 포함)·
     unverified 한계 · 124-A·기존 발행 가이드·118-A 초안과 slug/제목 중복 없음 · 빌드 미연결.
  2) scripts/audit_seo_indexing.py — 현재 dist 오류 0(빌드 산출물이 있을 때) + 합성 dist 로
     오류 탐지(robots /api/ 차단 누락·전체 차단, sitemap 중복/noindex/누락/쿼리, title·description·
     canonical·hreflang·JSON-LD·리디렉트·초안 유출) + 외부 콘솔 미확인 분리.
  3) scripts/run_zero_result_curation_pipeline.py — SQL ⑤ 출력 모양 합성 입력(테스트 내 생성,
     저장소에 실측 로그로 남기지 않음)으로 큐레이터 호출·draft 전용 가드레일·원본 불변·PII 비노출·
     합성 표본(data/drafts) 입력 거부·필수 열 누락 거부.
  4) docs/142a-seo-and-evergreen-pack.md — 로컬 검증 완료 / 외부 콘솔 사용자 확인 필요 구분·런북·
     초안 slug·제목 수록.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import audit_seo_indexing as audit  # noqa: E402
import run_zero_result_curation_pipeline as pipeline  # noqa: E402

DRAFT_PATH = ROOT / "data" / "drafts" / "142a-evergreen-faq-drafts.json"
DRAFT_124A = ROOT / "data" / "drafts" / "124a-evergreen-guides-v2.json"
DRAFT_118A = ROOT / "data" / "drafts" / "118a-zero-result-aliases.json"
DOC_PATH = ROOT / "docs" / "142a-seo-and-evergreen-pack.md"
GUIDES_DIR = ROOT / "data" / "guides"
APPS_PATH = ROOT / "data" / "apps.json"
TOOL_PAGES_PATH = ROOT / "data" / "tool-pages.json"
DIST = ROOT / "dist"
SITEMAP = DIST / "sitemap.xml"
ROBOTS = DIST / "robots.txt"

LANGS = ("ko", "en", "zh-Hant")
BATCH_COMMIT = "7fa6f398cd7eceee0bdc5ee1da67885fb737236d"
ALLOWED_BLOCK_TYPES = {"p", "h3", "note", "list", "ul", "ol", "table"}
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL_RE = re.compile(r"^https://[^\s]+$")
TAG_RE = re.compile(r"<[^>]+>")

OFFICIAL_HOSTS = {
    "starrail": ("hoyoverse.com",),
    "pokemon": ("pokemon-home.com", "pokemonkorea.co.kr", "pokemon.com"),
    "tft": ("leagueoflegends.com", "riotgames.com"),
    "genshin": ("hoyoverse.com",),
    "codes": ("elementagames.com", "hoyoverse.com", "pokemonkorea.co.kr", "kurogames.com"),
}
EXPECTED_GAMES = ["starrail", "pokemon", "tft", "genshin", "codes"]

DRAFT = json.loads(DRAFT_PATH.read_text(encoding="utf-8"))
DOC = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.is_file() else ""
GUIDES = DRAFT["guides"]
APPS = json.loads(APPS_PATH.read_text(encoding="utf-8")).get("apps", {})
TOOL_PAGES = json.loads(TOOL_PAGES_PATH.read_text(encoding="utf-8")).get("tools", [])
PUBLISHED_TOOLS = [t for t in TOOL_PAGES if t.get("status") == "published"]
TOOL_URLS = {f"/{t['hub']}/{t['slug']}/" for t in PUBLISHED_TOOLS}
EXISTING_GUIDE_SLUGS = {p.stem for p in GUIDES_DIR.glob("*.json")}
DIST_READY = SITEMAP.exists() and ROBOTS.exists()


def is_localized(value) -> bool:
    return (
        isinstance(value, dict)
        and all(isinstance(value.get(lang), str) and value[lang].strip() for lang in LANGS)
    )


def assert_localized(value, where: str) -> None:
    assert is_localized(value), f"{where}: {{ko,en,zh-Hant}} 3언어 문자열이 필요합니다 — {value!r}"


def faqpage_jsonld(guide: dict, lang: str) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["q"][lang],
                "acceptedAnswer": {"@type": "Answer", "text": item["a"][lang]},
            }
            for item in guide["faq"]
        ],
    }


def split_url(url: str) -> tuple[str, str]:
    if "#" in url:
        base, anchor = url.split("#", 1)
        return base, anchor
    return url, ""


def _sitemap_urls() -> list[str]:
    import xml.etree.ElementTree as ET

    root = ET.parse(SITEMAP).getroot()
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    return [el.text.strip() for el in root.findall(".//s:loc", ns) if el.text]


def _config() -> dict:
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def hub_source_doc(hub: str) -> Path | None:
    p = ROOT / "site" / "extra" / hub / "index.html"
    return p if p.is_file() else None


def assert_internal_url_resolves(url: str, where: str) -> None:
    assert url.startswith("/"), f"{where}: 내부 URL 은 / 로 시작해야 합니다 — {url}"
    base, anchor = split_url(url)
    assert base.endswith("/"), f"{where}: 경로 URL 은 / 로 끝나야 합니다 — {url}"
    cfg = _config()
    origin = cfg["site_origin"].rstrip("/")
    if DIST_READY:
        dist_file = DIST / base.lstrip("/") / "index.html"
        assert dist_file.is_file(), f"{where}: 빌드 산출물에 대상이 없습니다 — {url}"
        sitemap_urls = set(_sitemap_urls())
        assert f"{origin}{base}" in sitemap_urls, f"{where}: 사이트맵에 없는 내부 링크 — {url}"
        if anchor:
            html = dist_file.read_text(encoding="utf-8", errors="replace")
            assert f'id="{anchor}"' in html, f"{where}: 빌드 산출물에 앵커 #{anchor} 가 없습니다 — {url}"
    if anchor:
        # 앵커는 허브(/<hub>/) 안에만 쓴다
        parts = [p for p in base.split("/") if p]
        hub = parts[0] if parts else ""
        src = hub_source_doc(hub)
        assert src is not None, f"{where}: 앵커 대상 허브 소스가 없습니다 — {url}"
        assert f'id="{anchor}"' in src.read_text(encoding="utf-8"), f"{where}: 허브 앵커 #{anchor} 없음 — {url}"
    # 미발행 초안 slug 링크 금지
    for g in GUIDES:
        assert f"/guides/{g['slug']}/" not in url, f"{where}: 미발행 초안을 링크합니다 — {url}"


# --------------------------------------------------------------------------- #
# 1. 초안 스키마
# --------------------------------------------------------------------------- #
def test_draft_meta_and_five_games():
    assert DRAFT["schema_version"] == "1.0.0"
    assert DRAFT["kind"] == "nexa-evergreen-faq-drafts"
    assert DRAFT["batch"] == "142-A"
    assert DRAFT["status"] == "draft"
    assert DRAFT["auto_publish"] is False
    assert DRAFT["wired_into_build"] is False
    assert DRAFT["languages"] == list(LANGS)
    assert DATE_RE.fullmatch(DRAFT["reference_date_kst"])
    assert DRAFT["base_source_commit"] == BATCH_COMMIT
    assert len(GUIDES) == 5
    assert [g["game"] for g in GUIDES] == EXPECTED_GAMES
    for g in GUIDES:
        assert g["status"] == "draft"
        assert g["auto_publish"] is False
        assert g["hub"] == g["game"] and g["game"] in APPS
        assert SLUG_RE.fullmatch(g["slug"]), g["slug"]
        assert "draft" not in g["slug"]


def test_slugs_unique_and_not_overlapping_existing_or_prior_drafts():
    slugs = [g["slug"] for g in GUIDES]
    assert len(slugs) == len(set(slugs)) == 5
    prior = json.loads(DRAFT_124A.read_text(encoding="utf-8"))
    prior_slugs = {g["slug"] for g in prior["guides"]}
    prior118 = json.loads(DRAFT_118A.read_text(encoding="utf-8"))
    prior118_slugs = {g["slug"] for g in prior118.get("guide_drafts", []) if g.get("slug")}
    for slug in slugs:
        assert slug not in EXISTING_GUIDE_SLUGS, f"기존 발행 가이드 slug 와 충돌: {slug}"
        assert slug not in prior_slugs, f"124-A 초안 slug 와 충돌: {slug}"
        assert slug not in prior118_slugs, f"118-A 초안 slug 와 충돌: {slug}"
        assert not (GUIDES_DIR / f"{slug}.json").exists()
    # build.py · check_build.py 는 초안 경로를 읽지 않는다
    for script in ("build.py", "check_build.py"):
        text = (ROOT / "scripts" / script).read_text(encoding="utf-8")
        assert "data/drafts" not in text and "142a-evergreen" not in text, script
    if DIST_READY:
        sitemap_text = SITEMAP.read_text(encoding="utf-8")
        for slug in slugs:
            assert slug not in sitemap_text, f"미발행 초안이 사이트맵에 있습니다: {slug}"
            assert not any(DIST.glob(f"*/guides/{slug}")), f"미발행 초안 페이지가 빌드에 있습니다: {slug}"


def test_titles_meta_summary_keywords():
    seen_titles = set()
    seen_metas = set()
    existing_titles = set()
    for path in GUIDES_DIR.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        existing_titles.add((data.get("title") or {}).get("ko"))
    prior = json.loads(DRAFT_124A.read_text(encoding="utf-8"))
    prior_titles = {g["title"]["ko"] for g in prior["guides"]}

    for g in GUIDES:
        assert_localized(g["title"], f"{g['slug']} title")
        ko, en, zh = (g["title"][l] for l in LANGS)
        assert 6 <= len(ko) <= 40, (g["slug"], "ko title", len(ko))
        assert 10 <= len(en) <= 60, (g["slug"], "en title", len(en))
        assert 4 <= len(zh) <= 30, (g["slug"], "zh-Hant title", len(zh))
        assert ko not in seen_titles, f"초안 제목 중복: {ko}"
        seen_titles.add(ko)
        assert ko not in existing_titles, f"기존 가이드와 제목 중복: {ko}"
        assert ko not in prior_titles, f"124-A 초안과 제목 중복: {ko}"

        assert_localized(g["meta_description"], f"{g['slug']} meta_description")
        for lang in LANGS:
            value = g["meta_description"][lang]
            assert 40 <= len(value) <= 160, (g["slug"], lang, "meta_description", len(value))
            assert "\n" not in value
            assert value not in seen_metas, f"메타 설명 중복: {value}"
            seen_metas.add(value)

        s3 = g["summary_3lines"]
        assert isinstance(s3, dict) and set(s3) == set(LANGS)
        for lang in LANGS:
            lines = s3[lang]
            assert isinstance(lines, list) and len(lines) == 3, (g["slug"], lang, "summary_3lines")
            for line in lines:
                assert isinstance(line, str) and 10 <= len(line) <= 220, (g["slug"], lang, "line", len(line))

        kw = g["target_keywords"]
        assert isinstance(kw, dict) and set(kw) == set(LANGS)
        for lang in LANGS:
            items = kw[lang]
            assert isinstance(items, list) and 4 <= len(items) <= 8, (g["slug"], lang, "target_keywords")
            assert all(isinstance(k, str) and 2 <= len(k) <= 40 for k in items)
            assert len(items) == len(set(items)), f"키워드 중복: {g['slug']} {lang}"


def test_sections_h2_tables_and_limits():
    for g in GUIDES:
        sections = g["sections"]
        assert isinstance(sections, list) and len(sections) >= 4, g["slug"]
        ids = set()
        table_count = 0
        for si, sec in enumerate(sections):
            where = f"{g['slug']} sections[{si}]"
            assert SLUG_RE.fullmatch(sec.get("id", "")), f"{where}: id"
            assert sec["id"] not in ids, f"{where}: section id 중복"
            ids.add(sec["id"])
            assert_localized(sec.get("title"), f"{where} title (H2)")
            blocks = sec.get("blocks")
            assert isinstance(blocks, list) and blocks, f"{where}: blocks 비어 있음"
            for bi, block in enumerate(blocks):
                bw = f"{where} blocks[{bi}]"
                assert block.get("type") in ALLOWED_BLOCK_TYPES, f"{bw}: 알 수 없는 type {block.get('type')!r}"
                if block["type"] in ("p", "h3", "note"):
                    assert_localized(block.get("text"), f"{bw} text")
                    assert TAG_RE.search(block["text"]["ko"]) is None, f"{bw}: HTML 태그 금지"
                elif block["type"] in ("list", "ul", "ol"):
                    items = block.get("items")
                    assert isinstance(items, list) and items, f"{bw}: items"
                    for ii, item in enumerate(items):
                        assert_localized(item, f"{bw} items[{ii}]")
                elif block["type"] == "table":
                    table_count += 1
                    head, rows = block.get("head"), block.get("rows")
                    assert isinstance(head, list) and len(head) >= 2, f"{bw}: table head"
                    assert isinstance(rows, list) and len(rows) >= 3, f"{bw}: table rows(>=3)"
                    for ci, cell in enumerate(head):
                        assert_localized(cell, f"{bw} head[{ci}]")
                    for ri, row in enumerate(rows):
                        assert len(row) == len(head), f"{bw} row[{ri}]: 열 수 불일치"
                        for ci, cell in enumerate(row):
                            assert_localized(cell, f"{bw} row[{ri}][{ci}]")
                            assert TAG_RE.search(cell["ko"]) is None
        assert table_count >= 1, f"{g['slug']}: 핵심 표(table)가 최소 1개 필요합니다"
        limits = [s for s in sections if s["id"] == "limits"]
        assert limits, f"{g['slug']}: limits 섹션이 필요합니다"
        limits_ko = json.dumps(limits[0], ensure_ascii=False)
        assert "미확인" in limits_ko or "한계" in limits_ko


def test_faq_schema_and_faqpage_jsonld():
    for g in GUIDES:
        faq = g["faq"]
        assert isinstance(faq, list) and len(faq) == 5, f"{g['slug']}: FAQ 5문항"
        questions_ko = []
        for i, item in enumerate(faq):
            assert_localized(item.get("q"), f"{g['slug']} faq[{i}] q")
            assert_localized(item.get("a"), f"{g['slug']} faq[{i}] a")
            assert TAG_RE.search(item["q"]["ko"]) is None
            assert TAG_RE.search(item["a"]["ko"]) is None
            questions_ko.append(item["q"]["ko"])
        assert len(questions_ko) == len(set(questions_ko)), f"{g['slug']}: FAQ 질문 중복"
        for lang in LANGS:
            node = faqpage_jsonld(g, lang)
            assert node["@context"] == "https://schema.org"
            assert node["@type"] == "FAQPage"
            assert len(node["mainEntity"]) == len(faq)
            for idx, entry in enumerate(node["mainEntity"]):
                assert entry["@type"] == "Question"
                assert entry["name"] == faq[idx]["q"][lang]
                assert entry["acceptedAnswer"]["@type"] == "Answer"
                assert entry["acceptedAnswer"]["text"] == faq[idx]["a"][lang]
            roundtrip = json.loads(json.dumps(node, ensure_ascii=False))
            assert roundtrip == node
            assert "mainEntity" in json.dumps(roundtrip, ensure_ascii=False)


def test_related_tools_and_internal_links():
    for g in GUIDES:
        tools = g["related_tools"]
        assert isinstance(tools, list) and len(tools) >= 2, f"{g['slug']}: related_tools(>=2)"
        tool_ids, tool_urls = [], []
        for i, tool in enumerate(tools):
            where = f"{g['slug']} related_tools[{i}]"
            assert isinstance(tool.get("id"), str) and tool["id"]
            assert_localized(tool.get("label"), f"{where} label")
            assert_internal_url_resolves(tool["url"], where)
            tool_ids.append(tool["id"])
            tool_urls.append(tool["url"])
        assert len(tool_ids) == len(set(tool_ids))
        assert len(tool_urls) == len(set(tool_urls))

        links = g["internal_links"]
        assert isinstance(links, list) and len(links) >= 4, f"{g['slug']}: internal_links(>=4)"
        urls = []
        for i, link in enumerate(links):
            where = f"{g['slug']} internal_links[{i}]"
            assert_localized(link.get("label"), f"{where} label")
            assert_internal_url_resolves(link["url"], where)
            urls.append(link["url"])
        assert len(urls) == len(set(urls)), f"{g['slug']}: internal_links URL 중복"
        assert f"/{g['hub']}/" in urls, f"{g['slug']}: 자기 허브 링크가 internal_links 에 필요"


def test_source_refs_and_unverified():
    for g in GUIDES:
        refs = g["source_refs"]
        assert isinstance(refs, list) and len(refs) >= 3, f"{g['slug']}: source_refs(>=3)"
        urls = set()
        kinds = set()
        has_official = False
        for i, ref in enumerate(refs):
            where = f"{g['slug']} source_refs[{i}]"
            assert URL_RE.fullmatch(ref.get("url", "")), f"{where}: https URL"
            assert ref["url"] not in urls, f"{where}: URL 중복"
            urls.add(ref["url"])
            assert isinstance(ref.get("label"), str) and ref["label"].strip()
            assert ref.get("kind") in {"official", "community", "internal"}, f"{where}: kind"
            kinds.add(ref["kind"])
            assert DATE_RE.fullmatch(ref.get("verified_at", "")), f"{where}: verified_at"
            if ref["kind"] == "official":
                has_official = True
                host = re.sub(r"^https://([^/]+).*", r"\1", ref["url"]).lower()
                assert any(host.endswith(d) for d in OFFICIAL_HOSTS[g["game"]]), (
                    f"{where}: {g['game']} 공식 호스트가 아닙니다 — {ref['url']}"
                )
        assert has_official, f"{g['slug']}: 공식 출처가 최소 1개 필요"
        assert "community" in kinds or "internal" in kinds

        unverified = g.get("unverified")
        assert isinstance(unverified, list) and len(unverified) >= 1, f"{g['slug']}: unverified 한계 명시"
        for i, item in enumerate(unverified):
            assert item.get("status") == "unverified", f"{g['slug']} unverified[{i}]"
            assert_localized(item.get("note"), f"{g['slug']} unverified[{i}] note")


def test_draft_is_document_only_and_not_referenced():
    assert len(list(GUIDES_DIR.glob("*.json"))) == 28
    assert DRAFT_PATH.parent.name == "drafts"
    assert DRAFT["wired_into_build"] is False
    for g in GUIDES:
        assert not (ROOT / "site" / "guides").exists() or not list((ROOT / "site" / "guides").glob(f"*{g['slug']}*"))


# --------------------------------------------------------------------------- #
# 2. 문서 검증
# --------------------------------------------------------------------------- #
def test_pack_document_sections_and_values():
    assert DOC_PATH.is_file(), "docs/142a-seo-and-evergreen-pack.md 가 필요합니다"
    required = [
        "142-A", "audit_seo_indexing.py", "run_zero_result_curation_pipeline.py",
        "zero_result_curator.py", "supabase/analytics_reports_5.sql", "analytics_reports_5.sql",
        "Google Search Console", "네이버 서치어드바이저", "로컬 산출물 기준 검증 완료",
        "사용자 확인 필요", "not_checked_login_required", "Disallow: /api/", "sitemap.xml", "robots.txt",
        "canonical", "hreflang", "JSON-LD", "noindex", "status: draft", "auto_publish: false",
        "Draft PR", "무단 병합", "미확인", "BATCH_COMMIT_PLACEHOLDER",
    ]
    required = [t.replace("BATCH_COMMIT_PLACEHOLDER", BATCH_COMMIT) for t in required]
    for token in required:
        assert token in DOC, f"문서에 '{token}' 필요"
    for g in GUIDES:
        assert g["slug"] in DOC, f"문서에 초안 slug 누락: {g['slug']}"
        assert g["title"]["ko"] in DOC, f"문서에 초안 제목 누락: {g['title']['ko']}"
    # 실측 로그·가짜 수치를 만들지 않는다는 경계
    assert "실측" in DOC and ("합성" in DOC or "가짜" in DOC)
    # 민감값 원문 금지
    assert not re.search(r"G-[A-Z0-9]{8,}", DOC), "GA4 측정 ID 원문이 문서에 있습니다"
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", DOC), "이메일 원문이 문서에 있습니다"


# --------------------------------------------------------------------------- #
# 3. audit_seo_indexing.py
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not DIST_READY, reason="dist 빌드 산출물이 없으면 skip (build.py --clean 먼저 실행)")
def test_audit_current_dist_has_zero_errors():
    report = audit.audit_dist(DIST, ROOT, min_html_pages=162)
    s = report["summary"]
    assert s["errors"] == 0, json.dumps([f for f in report["findings"] if f["severity"] == "error"], ensure_ascii=False)[:2000]
    assert s["status"] == "pass"
    assert s["checks_failed"] == 0
    assert s["html_total"] >= 162
    assert s["indexable_pages"] >= 150
    assert s["sitemap_urls"] >= 150
    assert report["pages"]["indexable_not_in_sitemap"] == []
    assert report["pages"]["sitemap_only_not_indexable"] == []
    assert report["robots"]["disallow_api"] is True
    assert report["robots"]["blocks_root"] is False
    assert report["external_console"]["local_artifacts"]["status"] == "verified"
    assert report["external_console"]["google_search_console"]["status"] == "not_checked_login_required"
    assert report["external_console"]["naver_search_advisor"]["status"] == "not_checked_login_required"
    # 체크 목록에 핵심 항목 존재
    for cid in (
        "robots.disallow_api", "sitemap.unique_locs", "sitemap.targets_exist", "sitemap.no_noindex_urls",
        "sitemap.covers_indexable", "html.title_present", "html.description_present", "html.canonical_self",
        "html.hreflang", "html.hreflang_reciprocal", "html.jsonld_parse", "html.jsonld_unique",
        "html.redirect_targets", "drafts.isolated",
    ):
        assert cid in report["checks"], cid
        assert report["checks"][cid]["status"] == "pass", (cid, report["checks"][cid])


def test_audit_cli_writes_json_report(tmp_path):
    if not DIST_READY:
        pytest.skip("dist 없음")
    out = tmp_path / "audit.json"
    assert audit.main(["--dist", str(DIST), "--repo-root", str(ROOT), "--json-out", str(out), "--quiet"]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["kind"] == "nexa-seo-indexing-audit"
    assert data["summary"]["status"] == "pass"
    assert data["external_console"]["google_search_console"]["checked"] is False


def _write_fake_dist(base: Path):
    """합성 dist — 일부러 다양한 색인 오류를 심는다(테스트 전용)."""
    origin = "https://example.test"
    base.mkdir(parents=True, exist_ok=True)
    (base / "config.json").write_text(json.dumps({
        "site_name": "TEST", "site_origin": origin, "base_path": "", "languages": list(LANGS),
    }), encoding="utf-8")
    (base / "data" / "drafts").mkdir(parents=True)
    (base / "data" / "drafts" / "x.json").write_text(json.dumps(
        {"guides": [{"slug": "draft-only-guide", "title": "draft"}]}), encoding="utf-8")

    def page(title, desc, canonical, hreflangs, extra_head="", body="<main>x</main>", ld="[]"):
        head = []
        if title is not None:
            head.append(f"<title>{title}</title>")
        if desc is not None:
            head.append(f'<meta name="description" content="{desc}">')
        if canonical is not None:
            head.append(f'<link rel="canonical" href="{canonical}">')
        for lang, href in hreflangs:
            head.append(f'<link rel="alternate" hreflang="{lang}" href="{href}">')
        if ld is not None:
            head.append(f'<script type="application/ld+json">{ld}</script>')
        return ("<!doctype html><html lang=\"ko\"><head>" + "".join(head) + extra_head +
                f"</head><body>{body}</body></html>")

    desc_a = "A" * 70
    good_ld = json.dumps({"@context": "https://schema.org", "@type": "WebPage", "name": "A"})
    d = base / "dist"
    # a/ — 정상
    (d / "a").mkdir(parents=True)
    (d / "a" / "index.html").write_text(page(
        "Page A", desc_a, f"{origin}/a/", [("ko", f"{origin}/a/"), ("x-default", f"{origin}/a/")], ld=good_ld
    ), encoding="utf-8")
    # a2/ — title·description 중복
    (d / "a2").mkdir(parents=True)
    (d / "a2" / "index.html").write_text(page(
        "Page A", desc_a, f"{origin}/a2/", [("ko", f"{origin}/a2/"), ("x-default", f"{origin}/a2/")], ld=good_ld
    ), encoding="utf-8")
    # c/ — hreflang 이 a/ 를 가리키는데 a/ 는 되가리키지 않음(비상호) + canonical 불일치
    (d / "c").mkdir(parents=True)
    (d / "c" / "index.html").write_text(page(
        "Page C", "C" * 70, f"{origin}/somewhere-else/",
        [("ko", f"{origin}/a/"), ("x-default", f"{origin}/c/")], ld=good_ld
    ), encoding="utf-8")
    # b/ — noindex + title/desc/canonical/hreflang 없음 + JSON-LD 파싱 오류 + 중복 type + 중복 블록
    (d / "b").mkdir(parents=True)
    dup_ld = json.dumps({"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": "B1"}, {"@type": "WebPage", "name": "B2"}]})
    (d / "b" / "index.html").write_text(page(
        None, None, None, [],
        extra_head='<meta name="robots" content="noindex,follow">',
        ld=None,
    ).replace("</head>",
              f'<script type="application/ld+json">{{broken json</script>'
              f'<script type="application/ld+json">{dup_ld}</script>'
              f'<script type="application/ld+json">{dup_ld}</script></head>'), encoding="utf-8")
    # redirect/ — meta refresh 대상 없음 + noindex 없음
    (d / "redirect").mkdir(parents=True)
    (d / "redirect" / "index.html").write_text(page(
        "Redirect", "R" * 70, f"{origin}/a/", [("ko", f"{origin}/redirect/"), ("x-default", f"{origin}/redirect/")],
        extra_head='<meta http-equiv="refresh" content="0; url=/missing/">', ld=good_ld
    ), encoding="utf-8")
    # 초안 slug 페이지가 빌드에 존재
    (d / "ko" / "guides" / "draft-only-guide").mkdir(parents=True)
    (d / "ko" / "guides" / "draft-only-guide" / "index.html").write_text(page(
        "Draft leak", "D" * 70, f"{origin}/ko/guides/draft-only-guide/",
        [("ko", f"{origin}/ko/guides/draft-only-guide/"), ("x-default", f"{origin}/ko/guides/draft-only-guide/")],
        ld=good_ld), encoding="utf-8")
    # noalt/ — 색인 가능하지만 hreflang 이 없음
    (d / "noalt").mkdir(parents=True)
    (d / "noalt" / "index.html").write_text(page(
        "Page NoAlt", "N" * 70, f"{origin}/noalt/", [], ld=good_ld), encoding="utf-8")
    # Google 소유확인 파일
    (d / "googleabc123.html").write_text("google-site-verification: googleabc123.html\n", encoding="utf-8")

    sitemap = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url><loc>{origin}/a/</loc><lastmod>2026-12-26</lastmod>
    <xhtml:link rel="alternate" hreflang="ko" href="{origin}/a/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{origin}/a/"/>
  </url>
  <url><loc>{origin}/a/</loc></url>
  <url><loc>{origin}/b/</loc></url>
  <url><loc>{origin}/c/</loc><lastmod>bad-date</lastmod>
    <xhtml:link rel="alternate" hreflang="ko" href="{origin}/a/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{origin}/c/"/>
  </url>
  <url><loc>{origin}/missing-target/</loc>
    <xhtml:link rel="alternate" hreflang="ko" href="{origin}/missing-target/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{origin}/missing-target/"/>
  </url>
  <url><loc>{origin}/d/?x=1</loc></url>
  <url><loc>{origin}/api/thing</loc></url>
  <url><loc>{origin}/ko/guides/draft-only-guide/</loc>
    <xhtml:link rel="alternate" hreflang="ko" href="{origin}/ko/guides/draft-only-guide/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{origin}/ko/guides/draft-only-guide/"/>
  </url>
  <url><loc>{origin}/a2/</loc>
    <xhtml:link rel="alternate" hreflang="ko" href="{origin}/a2/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{origin}/a2/"/>
  </url>
  <url><loc>{origin}/noalt/</loc>
    <xhtml:link rel="alternate" hreflang="ko" href="{origin}/noalt/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{origin}/noalt/"/>
  </url>
  <url><loc>{origin}/redirect/</loc>
    <xhtml:link rel="alternate" hreflang="ko" href="{origin}/redirect/"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="{origin}/redirect/"/>
  </url>
</urlset>"""
    (d / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (d / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    return d


def test_audit_detects_synthetic_failures(tmp_path):
    root = tmp_path / "repo"
    dist = _write_fake_dist(root)
    report = audit.audit_dist(dist, root, min_html_pages=50)
    codes = {f["code"] for f in report["findings"] if f["severity"] == "error"}
    expected = {
        "build.html_page_count",
        "robots.api_not_blocked",
        "robots.blocks_root",
        "robots.sitemap_directive_missing",
        "robots.blocks_sitemap_url",
        "sitemap.duplicate_loc",
        "sitemap.lastmod_format",
        "sitemap.target_missing",
        "sitemap.api_url",
        "sitemap.noindex_url",
        "sitemap.alternate_missing",
        "sitemap.loc_query",
        "drafts.leaked_to_sitemap",
        "drafts.leaked_to_dist",
        "html.title_missing",
        "html.title_duplicate",
        "html.description_missing",
        "html.description_duplicate",
        "html.canonical_missing",
        "html.canonical_mismatch",
        "html.hreflang_missing",
        "html.hreflang_not_reciprocal",
        "html.refresh_target_missing",
        "html.jsonld_parse_error",
        "html.jsonld_duplicate_type",
        "html.jsonld_duplicate_block",
    }
    missing = expected - codes
    assert not missing, f"합성 dist 에서 탐지돼야 할 오류 코드가 없습니다: {sorted(missing)}"
    assert report["summary"]["status"] == "fail"
    assert report["summary"]["errors"] > 0
    assert report["external_console"]["local_artifacts"]["status"] == "failed"
    # info/경고 구분 — noindex·redirect 카운트
    assert report["pages"]["noindex_pages"] >= 1
    assert report["pages"]["redirect_pages"] == 1


def test_audit_cli_fails_on_missing_dist(tmp_path):
    rc = audit.main(["--dist", str(tmp_path / "nope"), "--repo-root", str(ROOT), "--quiet"])
    assert rc == 1


def test_robots_rule_matching():
    rules = [{"type": "allow", "path": "/"}, {"type": "disallow", "path": "/api/"}]
    assert audit.robots_blocks("/api/search", rules) is True
    assert audit.robots_blocks("/ko/guides/x/", rules) is False
    assert audit.robots_blocks("/apix/", rules) is False


# --------------------------------------------------------------------------- #
# 4. run_zero_result_curation_pipeline.py
# --------------------------------------------------------------------------- #
def _sql_csv(path: Path, rows: list[dict]) -> Path:
    cols = ["rank", "query_norm", "n", "zero_results", "zero_rate_pct", "last_kst", "zero_then_researched"]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return path


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_pipeline_runs_curator_on_sql_shaped_csv(tmp_path):
    # 테스트 전용 합성 입력 — 실제 라이브 로그가 아니다(저장소에 남기지 않음)
    csv_path = _sql_csv(tmp_path / "zero-top20.csv", [
        {"rank": 1, "query_norm": "142a테스트검색어가나다", "n": 3, "zero_results": 3,
         "zero_rate_pct": "100.00", "last_kst": "2026-12-26 09:12:00", "zero_then_researched": "false"},
        {"rank": 2, "query_norm": "다른합성검색어", "n": 2, "zero_results": 2,
         "zero_rate_pct": "100.00", "last_kst": "2026-12-26 08:40:00", "zero_then_researched": "true"},
        {"rank": 3, "query_norm": "contact test@example.com", "n": 1, "zero_results": 1,
         "zero_rate_pct": "100.00", "last_kst": "2026-12-25 22:10:00", "zero_then_researched": "false"},
    ])
    out_dir = tmp_path / "out"
    apps = ROOT / "data" / "apps.json"
    guides_before = {p.name: _file_sha(p) for p in sorted(GUIDES_DIR.glob("*.json"))}
    apps_before = _file_sha(apps)

    rc = pipeline.main([
        "--input", str(csv_path), "--out-dir", str(out_dir), "--run-id", "t1",
        "--as-of", "2026-12-26T16:00:00+09:00", "--report-date", "2026-12-26",
        "--repo-root", str(ROOT),
    ])
    assert rc == 0

    out_json = out_dir / "t1-curation.json"
    out_md = out_dir / "t1-curation.md"
    manifest_path = out_dir / "t1-run.json"
    assert out_json.is_file() and out_md.is_file() and manifest_path.is_file()

    result = json.loads(out_json.read_text(encoding="utf-8"))
    assert result["status"] == "draft"
    assert result["auto_publish"] is False
    assert result["generated_at"] == "2026-12-26T16:00:00+09:00"
    # term ← query_norm, zero_count ← zero_results 매핑 확인
    all_items = [it for items in result["queues"].values() for it in items]
    terms = {it.get("term") for it in all_items}
    assert "142a테스트검색어가나다" in terms
    assert "다른합성검색어" in terms
    for it in all_items:
        assert it.get("term_key") is not None
    # PII 행은 마스킹되어 큐에서 제외
    assert result["summary"]["dropped_pii_rows"] == 1
    assert "[PII:email]" in json.dumps(result["excluded"]["dropped_pii"], ensure_ascii=False)
    assert "test@example.com" not in out_json.read_text(encoding="utf-8")
    assert "test@example.com" not in out_md.read_text(encoding="utf-8")
    # 실행 큐 항목은 전부 draft·auto_publish=false
    for name in ("alias_add", "faq_add", "new_guide_draft"):
        for it in result["queues"][name]:
            assert it["status"] == "draft"
            assert it["auto_publish"] is False

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["kind"] == "nexa-zero-result-curation-pipeline-run"
    assert manifest["status"] == "draft" and manifest["auto_publish"] is False
    assert manifest["guardrail_check"] == {"passed": True, "problems": []}
    assert manifest["readonly_sources_unchanged"] is True
    assert set(manifest["mapping"]["unmapped_sql_columns"]) == {
        "n", "zero_rate_pct", "last_kst", "zero_then_researched"}
    assert manifest["mapping"]["term"] == "query_norm"
    assert manifest["mapping"]["zero_count"] == "zero_results"
    # 매니페스트에 검색어 원문·PII 비노출
    manifest_text = manifest_path.read_text(encoding="utf-8")
    assert "142a테스트검색어가나다" not in manifest_text
    assert "test@example.com" not in manifest_text
    # 원본 파일 불변
    assert _file_sha(apps) == apps_before
    assert {p.name: _file_sha(p) for p in sorted(GUIDES_DIR.glob("*.json"))} == guides_before


def test_pipeline_json_input_and_dry_run(tmp_path, capsys):
    rows = [
        {"rank": 1, "query_norm": "합성json검색어", "n": 2, "zero_results": 2,
         "zero_rate_pct": 100.0, "last_kst": "2026-12-26 09:00:00", "zero_then_researched": False},
    ]
    json_path = tmp_path / "export.json"
    json_path.write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
    rc = pipeline.main(["--input", str(json_path), "--dry-run", "--json", "--repo-root", str(ROOT)])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "validated"
    assert out["validation"]["rows"] == 1
    assert out["validation"]["read_by_curator"] == ["query_norm", "zero_results", "rank"]


def test_pipeline_rejects_draft_samples_and_bad_inputs(tmp_path, capsys):
    # 118-A 합성 표본(data/drafts)은 운영 입력으로 거부
    rc = pipeline.main(["--input", str(DRAFT_118A), "--dry-run", "--repo-root", str(ROOT)])
    assert rc == 2
    assert "합성 표본" in capsys.readouterr().err

    # 필수 열 누락
    bad = tmp_path / "bad.csv"
    bad.write_text("term,empty\nabc,1\n", encoding="utf-8")
    rc = pipeline.main(["--input", str(bad), "--dry-run", "--repo-root", str(ROOT)])
    assert rc == 2
    assert "필수 열 누락" in capsys.readouterr().err

    # zero_results 가 0 이하인 행
    zero = _sql_csv(tmp_path / "zero.csv", [
        {"rank": 1, "query_norm": "합성검색어", "n": 1, "zero_results": 0,
         "zero_rate_pct": "0.00", "last_kst": "2026-12-26 09:00:00", "zero_then_researched": "false"},
    ])
    rc = pipeline.main(["--input", str(zero), "--dry-run", "--repo-root", str(ROOT)])
    assert rc == 2


def test_pipeline_refuses_to_overwrite_existing_outputs(tmp_path):
    csv_path = _sql_csv(tmp_path / "zero-top20.csv", [
        {"rank": 1, "query_norm": "합성검색어가나", "n": 1, "zero_results": 1,
         "zero_rate_pct": "100.00", "last_kst": "2026-12-26 09:00:00", "zero_then_researched": "false"},
    ])
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "dup-run-run.json").write_text("existing", encoding="utf-8")
    rc = pipeline.main([
        "--input", str(csv_path), "--out-dir", str(out_dir), "--run-id", "dup-run",
        "--repo-root", str(ROOT),
    ])
    assert rc == 2
    assert (out_dir / "dup-run-run.json").read_text(encoding="utf-8") == "existing"


def test_pipeline_empty_input_is_noop(tmp_path, capsys):
    empty = _sql_csv(tmp_path / "empty.csv", [])
    rc = pipeline.main(["--input", str(empty), "--repo-root", str(ROOT)])
    assert rc == 0
    assert "0행" in capsys.readouterr().out
