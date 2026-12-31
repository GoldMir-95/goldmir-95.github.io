#!/usr/bin/env python3
"""124-A 회귀 테스트 — 에버그린 가이드 2차 초안 5편 · GSC/네이버 색인 체크리스트 · config.json 정합성.

    python3 -m pytest tests/124a/ -v

검증 범위
  1) data/drafts/124a-evergreen-guides-v2.json — 스키마·5대 게임·status draft·3언어 제목/메타 길이·
     summary_3lines·target_keywords·sections(H2/핵심 표)·FAQ 3~5문항·FAQPage JSON-LD 변환·
     related_tools·internal_links(실제 빌드 대상·앵커 실재)·source_refs(공식 출처 포함)·unverified 한계
  2) 초안이 빌드에 연결되지 않음 — data/guides/·dist/ 사이트맵·가이드 페이지에 없음
  3) docs/124a-evergreen-v2-and-seo-indexing-checklist.md — 체크리스트 항목·측정값·slug 수록
  4) config.json — 필수 키·3언어·민감값 미기재(GA4 는 배포 시크릿 주입 · 네이버 소유확인은 210-A 공개 값)·소유확인 HTML 파일
  5) dist/sitemap.xml·robots.txt 정합성 — 중복 0·published 전용·canonical/noindex/hreflang/JSON-LD
(4~5는 dist/ 빌드 산출물이 있을 때만 실행하며, 없으면 skip)
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from dist_guard import dist_state  # noqa: E402
DRAFT_PATH = ROOT / "data" / "drafts" / "124a-evergreen-guides-v2.json"
DOC_PATH = ROOT / "docs" / "124a-evergreen-v2-and-seo-indexing-checklist.md"
CONFIG_PATH = ROOT / "config.json"
GUIDES_DIR = ROOT / "data" / "guides"
TOOL_PAGES_PATH = ROOT / "data" / "tool-pages.json"
APPS_PATH = ROOT / "data" / "apps.json"
DIST = ROOT / "dist"
SITEMAP = DIST / "sitemap.xml"
ROBOTS = DIST / "robots.txt"

LANGS = ("ko", "en", "zh-Hant")
EXPECTED_GAMES = ["maplestory", "genshin", "starrail", "wuwa", "silver-palace"]
OFFICIAL_HOSTS = {
    "maplestory": ("nexon.com",),
    "genshin": ("hoyoverse.com", "hoyolab.com"),
    "starrail": ("hoyoverse.com", "hoyolab.com"),
    "wuwa": ("kurogames.com",),
    "silver-palace": ("elementagames.com",),
}
ALLOWED_BLOCK_TYPES = {"p", "h3", "note", "list", "ul", "ol", "table"}
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL_RE = re.compile(r"^https://[^\s]+$")
TAG_RE = re.compile(r"<[^>]+>")

DRAFT = json.loads(DRAFT_PATH.read_text(encoding="utf-8"))
DOC = DOC_PATH.read_text(encoding="utf-8")
GUIDES = DRAFT["guides"]
APPS = json.loads(APPS_PATH.read_text(encoding="utf-8")).get("apps", {})
TOOL_PAGES = json.loads(TOOL_PAGES_PATH.read_text(encoding="utf-8")).get("tools", [])
PUBLISHED_TOOLS = [t for t in TOOL_PAGES if t.get("status") == "published"]
TOOL_URLS = {f"/{t['hub']}/{t['slug']}/" for t in PUBLISHED_TOOLS}
EXISTING_GUIDE_SLUGS = {p.stem for p in GUIDES_DIR.glob("*.json")}
DIST_READY = dist_state(ROOT) == "fresh"   # 148-A: 낡은 커밋 dist(12-18)는 skip — search.json 신선도 가드


def is_localized(value) -> bool:
    return (
        isinstance(value, dict)
        and all(isinstance(value.get(lang), str) and value[lang].strip() for lang in LANGS)
    )


def assert_localized(value, where: str) -> None:
    assert is_localized(value), f"{where}: {{ko,en,zh-Hant}} 3언어 문자열이 필요합니다 — {value!r}"


def faqpage_jsonld(guide: dict, lang: str) -> dict:
    """build.py 의 가이드 FAQPage JSON-LD 와 같은 모양으로 변환합니다."""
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


def source_doc_for_base(base: str) -> Path | None:
    """내부 링크의 원본 HTML 경로(있으면)."""
    m = re.fullmatch(r"/([a-z0-9-]+)/", base)
    if m and m.group(1) in APPS:
        return ROOT / "site" / "extra" / m.group(1) / "index.html"
    return None


def assert_internal_url_resolves(url: str, where: str) -> None:
    assert url.startswith("/") and not url.startswith("//"), f"{where}: 내부 경로가 아닙니다 — {url}"
    base, anchor = split_url(url)
    assert base and " " not in base, f"{where}: 잘못된 URL — {url}"

    valid_bases = set()
    valid_bases.add("/ko/guides/")
    for slug in EXISTING_GUIDE_SLUGS:
        valid_bases.add(f"/ko/guides/{slug}/")
    for slug in APPS:
        valid_bases.add(f"/{slug}/")
    valid_bases.update(TOOL_URLS)

    assert base in valid_bases, f"{where}: 내부 링크 대상이 존재하지 않습니다 — {url}"

    # 초안 slug 는 아직 발행 전이므로 어떤 내부 링크에서도 가리키면 안 된다.
    for guide in GUIDES:
        assert f"/guides/{guide['slug']}/" not in url, f"{where}: 미발행 초안을 링크합니다 — {url}"

    hub_src = source_doc_for_base(base)
    if anchor:
        assert hub_src is not None, f"{where}: 앵커는 허브 링크에만 쓸 수 있습니다 — {url}"
        html = hub_src.read_text(encoding="utf-8")
        assert f'id="{anchor}"' in html, f"{where}: 허브 앵커 #{anchor} 가 {hub_src.name} 에 없습니다"

    if DIST_READY:
        if base.endswith("/"):
            dist_file = DIST / base.lstrip("/") / "index.html"
        else:
            dist_file = DIST / base.lstrip("/")
        assert dist_file.is_file(), f"{where}: 빌드 산출물에 대상이 없습니다 — {url} ({dist_file})"
        if anchor:
            dist_html = dist_file.read_text(encoding="utf-8", errors="replace")
            assert f'id="{anchor}"' in dist_html, f"{where}: 빌드 산출물에 앵커 #{anchor} 가 없습니다 — {url}"


# --------------------------------------------------------------------------- #
# 1. 초안 스키마
# --------------------------------------------------------------------------- #
def test_draft_meta_and_five_games():
    assert DRAFT["schema_version"] == "1.0.0"
    assert DRAFT["kind"] == "nexa-evergreen-guide-drafts-v2"
    assert DRAFT["status"] == "draft"
    assert DRAFT["wired_into_build"] is False
    assert DRAFT["languages"] == list(LANGS)
    assert DATE_RE.fullmatch(DRAFT["reference_date_kst"])
    assert re.fullmatch(r"[0-9a-f]{40}", DRAFT["base_source_commit"])
    assert DRAFT["base_source_commit"] == "95b1014f30880dfbe59691e417007196c70eb476"
    assert len(GUIDES) == 5
    assert [g["game"] for g in GUIDES] == EXPECTED_GAMES
    for g in GUIDES:
        assert g["status"] == "draft"
        assert g["hub"] == g["game"] and g["game"] in APPS
        assert SLUG_RE.fullmatch(g["slug"]), g["slug"]
        assert "draft" not in g["slug"]


def test_slugs_unique_and_not_published():
    slugs = [g["slug"] for g in GUIDES]
    assert len(slugs) == len(set(slugs)) == 5
    for slug in slugs:
        assert slug not in EXISTING_GUIDE_SLUGS, f"기존 발행 가이드 slug 와 충돌: {slug}"
        assert not (GUIDES_DIR / f"{slug}.json").exists()
    # 초안 파일은 build.py·check_build.py 가 읽지 않는다(data/drafts 경로 미참조)
    for script in ("build.py", "check_build.py"):
        text = (ROOT / "scripts" / script).read_text(encoding="utf-8")
        assert "data/drafts" not in text and "124a-evergreen" not in text, script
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

    for g in GUIDES:
        # title — 3언어·길이 제한
        assert_localized(g["title"], f"{g['slug']} title")
        ko, en, zh = (g["title"][l] for l in LANGS)
        assert 6 <= len(ko) <= 40, (g["slug"], "ko title", len(ko))
        assert 10 <= len(en) <= 60, (g["slug"], "en title", len(en))
        assert 4 <= len(zh) <= 30, (g["slug"], "zh-Hant title", len(zh))
        assert ko not in seen_titles, f"초안 제목 중복: {ko}"
        seen_titles.add(ko)
        assert ko not in existing_titles, f"기존 가이드와 제목 중복: {ko}"

        # meta_description — 160자 이내(권장) · 3언어
        assert_localized(g["meta_description"], f"{g['slug']} meta_description")
        for lang in LANGS:
            value = g["meta_description"][lang]
            assert 40 <= len(value) <= 160, (g["slug"], lang, "meta_description", len(value))
            assert "\n" not in value
            assert value not in seen_metas, f"메타 설명 중복: {value}"
            seen_metas.add(value)

        # summary_3lines — 3언어 × 정확히 3줄
        s3 = g["summary_3lines"]
        assert isinstance(s3, dict) and set(s3) == set(LANGS)
        for lang in LANGS:
            lines = s3[lang]
            assert isinstance(lines, list) and len(lines) == 3, (g["slug"], lang, "summary_3lines")
            for line in lines:
                assert isinstance(line, str) and 10 <= len(line) <= 220, (g["slug"], lang, "line", len(line))

        # target_keywords — 3언어 · 4~8개 · 중복 금지
        kw = g["target_keywords"]
        assert isinstance(kw, dict) and set(kw) == set(LANGS)
        for lang in LANGS:
            items = kw[lang]
            assert isinstance(items, list) and 4 <= len(items) <= 8, (g["slug"], lang, "target_keywords")
            assert all(isinstance(k, str) and 2 <= len(k) <= 40 for k in items)
            assert len(items) == len(set(items)), f"키워드 중복: {g['slug']} {lang}"


def test_sections_h2_and_tables():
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
        # 미확인·한계 섹션 필수(초안의 unverified 경계 명시)
        limits = [s for s in sections if s["id"] == "limits"]
        assert limits, f"{g['slug']}: limits 섹션이 필요합니다"
        limits_ko = json.dumps(limits[0], ensure_ascii=False)
        assert "미확인" in limits_ko or "한계" in limits_ko


def test_faq_schema_and_faqpage_jsonld():
    for g in GUIDES:
        faq = g["faq"]
        assert isinstance(faq, list) and 3 <= len(faq) <= 5, f"{g['slug']}: FAQ 3~5문항"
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
        assert f"/{g['game']}/" in urls, f"{g['slug']}: 자기 허브 링크가 internal_links 에 필요"
        if DIST_READY:
            sitemap_urls = set(_sitemap_urls())
            origin = _config()["site_origin"].rstrip("/")
            for url in urls + tool_urls:
                base, _anchor = split_url(url)
                assert f"{origin}{base}" in sitemap_urls, f"{g['slug']}: 사이트맵에 없는 내부 링크 — {url}"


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
    # data/drafts 만 사용 — data/guides/ 에 초안이 직접 섞이지 않았고, 기존 28편 가이드 수 변동 없음
    assert len(list(GUIDES_DIR.glob("*.json"))) == 28
    assert DRAFT_PATH.parent.name == "drafts"
    assert "wired_into_build" in DRAFT and DRAFT["wired_into_build"] is False
    for g in GUIDES:
        assert not (ROOT / "site" / "guides").exists() or not list((ROOT / "site" / "guides").glob(f"*{g['slug']}*"))


# --------------------------------------------------------------------------- #
# 2. 문서(체크리스트) 검증
# --------------------------------------------------------------------------- #
def test_checklist_document_sections_and_values():
    required = [
        "Google Search Console", "네이버 서치어드바이저", "canonical", "noindex", "hreflang",
        "리디렉트", "404", "30일", "sitemap.xml", "robots.txt", "config.json", "GA4",
        "95b1014f30880dfbe59691e417007196c70eb476", "124-A", "155", "Disallow: /api/", "PR #215",
        "status: draft", "무단 병합", "미확인",
    ]
    for token in required:
        assert token in DOC, f"체크리스트 문서에 '{token}' 필요"
    for g in GUIDES:
        assert g["slug"] in DOC, f"문서에 초안 slug 누락: {g['slug']}"
        assert g["title"]["ko"] in DOC, f"문서에 초안 제목 누락: {g['title']['ko']}"
    for item in ("소유확인", "사이트맵 제출", "URL 검사", "페이지 색인", "수집 요청", "색인 현황"):
        assert item in DOC, f"체크리스트 항목 '{item}' 누락"
    assert "로그인 필요" in DOC or "로그인하지 않아" in DOC
    # 민감값(실제 GA4 ID·인증 토큰 값)을 문서에 적지 않는다
    assert not re.search(r"G-[A-Z0-9]{8,}", DOC), "GA4 측정 ID 원문이 문서에 있습니다"
    assert "GA4_MEASUREMENT_ID" in DOC and "NAVER_SITE_VERIFICATION" in DOC


# --------------------------------------------------------------------------- #
# 3. config.json · dist 정합성 (빌드 산출물 필요)
# --------------------------------------------------------------------------- #
def _config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _sitemap_urls() -> list[str]:
    root = ET.parse(SITEMAP).getroot()
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    return [el.text.strip() for el in root.findall(".//s:loc", ns) if el.text]


def test_config_json_schema_and_no_secrets():
    cfg = _config()
    for key in (
        "site_name", "site_origin", "base_path", "contact_email", "default_language", "languages",
        "lang_slugs", "registry_path", "search_index_path", "og_image_path", "analytics", "adsense",
        "verification",
    ):
        assert key in cfg, f"config.json 필수 키 누락: {key}"
    # 208-A/210-A: 플랫폼 브랜드가 NEXA → TIERQ 로 개명됐다(config.json site_name 단일 소스)
    assert cfg["site_name"] == "TIERQ"
    assert cfg["site_origin"].startswith("https://") and not cfg["site_origin"].endswith("/")
    assert cfg["base_path"] == ""
    assert "@" in cfg["contact_email"]
    assert cfg["languages"] == list(LANGS)
    assert cfg["default_language"] in cfg["languages"]
    assert set(cfg["lang_slugs"]) == set(LANGS)
    assert cfg["lang_slugs"] == {"ko": "ko", "en": "en", "zh-Hant": "zh-hant"}
    assert (ROOT / cfg["registry_path"]).is_file()
    assert cfg["search_index_path"].startswith("/")
    assert cfg["og_image_path"].startswith("/")

    analytics = cfg["analytics"]
    assert isinstance(analytics, dict)
    # 저장소 기본값은 꺼짐 — 운영 측정값은 배포 워크플로 시크릿으로만 주입(093-B)
    assert analytics.get("enabled") is False
    assert analytics.get("ga4_id") == ""
    assert analytics.get("cloudflare_token") == ""
    ga4_like = re.findall(r"G-[A-Z0-9]{6,}", json.dumps(cfg))
    assert all(set(m[2:]) <= {"X"} for m in ga4_like), "GA4 측정 ID 원문이 config.json 에 있습니다"

    verification = cfg["verification"]
    assert verification.get("google") == ""
    # 210-A: 네이버 서치어드바이저 소유확인 값은 tierq.pages.dev 용 공개 값(40자 hex)이 config.json 에
    # 들어 있다 — 소유확인 메타는 공개되는 값이라 시크릿이 아니고, 기본 빌드에도 그대로 출력된다.
    naver_v = verification.get("naver", "")
    assert naver_v == "" or re.fullmatch(r"[0-9a-f]{40}", naver_v), "naver 소유확인 값 형식(40자 hex)"
    assert verification.get("bing") == ""
    assert re.fullmatch(r"google[0-9a-f]+", verification.get("google_html_file", "")), "google_html_file 형식"
    # 255-A: 무광고 클린 모드 — 애드센스 게시자 ID 는 제거하고 설정은 보류(비활성·빈값) 상태다
    assert cfg["adsense"].get("client", "") == ""
    assert cfg["adsense"].get("enabled") is False
    # 비밀값스러운 키가 비어 있지 않은 값으로 들어오지 않았는지
    flat = json.dumps(cfg, ensure_ascii=False).lower()
    for bad in ("api_key", "apikey", "password", "secret_key"):
        assert bad not in flat
    # 배포 워크플로가 시크릿을 env 로 주입한다
    workflow = (ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(encoding="utf-8")
    for name in ("NEXA_GA4_ID", "secrets.GA4_MEASUREMENT_ID", "NEXA_NAVER_SITE_VERIFICATION", "secrets.NAVER_SITE_VERIFICATION"):
        assert name in workflow


@pytest.mark.skipif(not DIST_READY, reason="dist/ not built; run python3 scripts/build.py --clean first")
def test_config_matches_build_artifacts():
    cfg = _config()
    origin = cfg["site_origin"]
    # Google HTML 소유확인 파일
    gfile = DIST / f"{cfg['verification']['google_html_file']}.html"
    assert gfile.is_file() and gfile.stat().st_size > 0
    assert f"google-site-verification: {cfg['verification']['google_html_file']}.html" in gfile.read_text(encoding="utf-8")
    # 255-A: 무광고 클린 모드 — ads.txt 는 CI 산출물 검사가 존재를 요구해 보류 주석만 두고, lol/ 을 뺀 dist HTML 에 애드센스 토큰이 없어야 한다
    ads_txt = (DIST / "ads.txt").read_text(encoding="utf-8") if (DIST / "ads.txt").exists() else ""
    assert ads_txt and "보류" in ads_txt and "google.com," not in ads_txt and "ca-pub-" not in ads_txt, ads_txt
    for path in DIST.rglob("*.html"):
        if path.relative_to(DIST).as_posix() == "lol/index.html":
            continue  # 뮤즈 251-B 동반 제거 전까지 유예
        text = path.read_text(encoding="utf-8", errors="replace")
        for tok in ("googlesyndication", "adsbygoogle", "google-adsense-account", "ca-pub-"):
            assert tok not in text, f"무광고 클린 모드 위반({tok}): {path}"
    # 기본 빌드에는 GA4 로더가 없다(시크릿 주입은 source 배포 빌드에서만).
    # 210-A: 네이버 소유확인 메타는 config.json verification.naver 에 공개 값이 있어 기본 빌드에도
    # 포함된다(리디렉트 스텁 4개·소유확인 HTML 파일은 제외). 값이 비어 있으면 메타가 없어야 하고,
    # 값이 있으면 메타 content 가 그 값과 같아야 한다 — 다른 값·임의 주입은 계속 금지.
    naver_token = cfg["verification"].get("naver", "")
    if naver_token:
        root_html = (DIST / "index.html").read_text(encoding="utf-8", errors="replace")
        assert f'<meta name="naver-site-verification" content="{naver_token}">' in root_html, \
            "기본 빌드 루트에 네이버 소유확인 메타 누락"
    for path in DIST.rglob("*.html"):
        text = path.read_text(encoding="utf-8", errors="replace")
        assert "googletagmanager" not in text, f"기본 빌드에 GA4 로더가 있습니다: {path}"
        if naver_token:
            for content in re.findall(r'<meta name="naver-site-verification" content="([^"]*)"', text):
                assert content == naver_token, f"네이버 소유확인 메타 값이 config 와 다릅니다: {path} ({content!r})"
        else:
            assert "naver-site-verification" not in text, f"기본 빌드에 네이버 소유확인 메타가 있습니다: {path}"
        assert "__NEXA_ANALYTICS_CONFIGURED__" not in text, f"기본 빌드에 분석 설정 자리표시자가 있습니다: {path}"


@pytest.mark.skipif(not DIST_READY, reason="dist/ not built; run python3 scripts/build.py --clean first")
def test_robots_txt_and_api_disallow_status():
    cfg = _config()
    robots = ROBOTS.read_text(encoding="utf-8")
    assert "User-agent: *" in robots
    assert re.search(r"(?m)^Allow:\s*/\s*$", robots), "Allow: / 누락"
    assert re.search(rf"(?m)^Sitemap:\s*{re.escape(cfg['site_origin'])}/sitemap\.xml\s*$", robots), "Sitemap 지시문"
    disallows = re.findall(r"(?m)^Disallow:\s*(\S*)\s*$", robots)
    # 소스 빌드에는 Disallow: /api/ 가 아직 없다 — PR #215(120-C)가 추가한다. 이 PR은 robots.txt 를 수정하지 않으므로
    # 현재 상태(있으면 /api/ 만 허용, 없으면 문서에 미반영 사실 기록)를 검증한다.
    assert all(d == "/api/" for d in disallows), f"예상 밖 Disallow: {disallows}"
    if "/api/" not in disallows:
        assert "Disallow: /api/" in DOC and "PR #215" in DOC and "미병합" in DOC


@pytest.mark.skipif(not DIST_READY, reason="dist/ not built; run python3 scripts/build.py --clean first")
def test_sitemap_unique_published_only_and_complete():
    cfg = _config()
    origin = cfg["site_origin"].rstrip("/")
    root = ET.parse(SITEMAP).getroot()
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}
    entries = root.findall(".//s:url", ns)
    urls = [e.findtext("s:loc", "", namespaces=ns).strip() for e in entries]
    assert len(urls) == len(entries) and len(urls) >= 150, f"sitemap URL 수: {len(urls)}"
    assert len(urls) == len(set(urls)), "sitemap 중복 URL"
    assert all(u.startswith(origin + "/") for u in urls), "sitemap 도메인 불일치"
    for e in entries:
        loc = e.findtext("s:loc", "", namespaces=ns).strip()
        lastmod = e.findtext("s:lastmod", "", namespaces=ns)
        assert DATE_RE.fullmatch(lastmod or ""), f"lastmod 형식: {loc}"
        links = e.findall("x:link", ns)
        assert links, f"hreflang 대체 링크 누락: {loc}"
        hrefs = {l.get("href") for l in links}
        assert loc in hrefs, f"hreflang self 링크 누락: {loc}"

        # 대상 파일 존재
        path = loc[len(origin):]
        target = DIST / path.lstrip("/") / "index.html" if path.endswith("/") else DIST / path.lstrip("/")
        assert target.is_file(), f"sitemap 대상 파일 누락: {loc} → {target}"

    # published 전용: 초안·draft·api·404 없음
    for u in urls:
        low = u.lower()
        for bad in ("/draft", "/api/", "404.html"):
            assert bad not in low, f"비공개 URL 이 사이트맵에 있습니다: {u}"
        for g in GUIDES:
            assert g["slug"] not in u, f"미발행 초안이 사이트맵에 있습니다: {u}"

    # 허브 14/14 · 공개 도구 15/15 · 가이드 28×3=84/84
    hub_urls = [f"{origin}/{slug}/" for slug in APPS]
    assert sum(u in urls for u in hub_urls) == len(APPS) == 14
    assert len(PUBLISHED_TOOLS) == 15 and sum(f"{origin}{u}" in urls for u in TOOL_URLS) == 15
    assert len(EXISTING_GUIDE_SLUGS) == 28
    guide_expected = [f"{origin}/{l}/guides/{s}/" for s in EXISTING_GUIDE_SLUGS for l in ("ko", "en", "zh-hant")]
    assert sum(u in urls for u in guide_expected) == 84
    for lang in ("ko", "en", "zh-hant"):
        assert f"{origin}/{lang}/" in urls
        assert f"{origin}/{lang}/guides/" in urls


@pytest.mark.skipif(not DIST_READY, reason="dist/ not built; run python3 scripts/build.py --clean first")
def test_canonical_noindex_hreflang_and_jsonld_in_html():
    origin = _config()["site_origin"].rstrip("/")
    sitemap = set(_sitemap_urls())
    html_files = sorted(DIST.rglob("*.html"))
    assert len(html_files) >= 160

    noindex_pages, indexable_pages = [], []
    ld_count = 0
    for path in html_files:
        rel = path.relative_to(DIST).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")

        # JSON-LD 는 모든 HTML 에서 유효한 JSON 이어야 한다
        for match in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', text, re.S | re.I):
            json.loads(match.group(1))
            ld_count += 1

        if rel.startswith("google") and rel.endswith(".html"):
            continue  # Google 소유확인 HTML(본문 없음)
        if re.search(r'http-equiv=["\']refresh["\']', text, re.I) and rel != "index.html":
            noindex_pages.append(rel)  # 언어 루트로 보내는 리디렉트 페이지
            continue
        # 235-A: 루트 `/`(index.html)의 meta refresh 는 <noscript> 안의 폴백일 뿐 색인 가능한 정본이다
        # (220-A: index,follow · canonical `/`). 리디렉트가 아니므로 색인 집합에 넣어 sitemap 과 대조한다.
        is_noindex = bool(re.search(r'name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', text, re.I))
        if is_noindex:
            noindex_pages.append(rel)
            continue

        indexable_pages.append(rel)
        # canonical 정확히 1개, 자기 URL 과 일치
        canon = re.findall(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)["\']', text, re.I) or \
            re.findall(r'<link[^>]+href=["\']([^"\']+)["\'][^>]*rel=["\']canonical["\']', text, re.I)
        assert len(canon) == 1, f"canonical 은 정확히 1개여야 합니다: {rel} → {canon}"
        expected = origin + "/" + ("" if rel == "index.html" else (rel[:-len("index.html")] if rel.endswith("/index.html") else rel))
        assert canon[0] == expected, f"canonical 불일치: {rel} → {canon[0]} (기대 {expected})"
        # hreflang 링크가 있는 페이지는 alternate 와 self 가 서로 맞는다
        alts = re.findall(r'<link[^>]+rel=["\']alternate["\'][^>]+hreflang=["\']([^"\']+)["\'][^>]+href=["\']([^"\']+)["\']', text, re.I)
        if alts:
            self_link = [href for lang, href in alts if href == expected]
            assert self_link, f"hreflang self 누락: {rel}"

    assert ld_count > 0
    assert len(noindex_pages) >= 1
    assert "404.html" in noindex_pages
    # 색인 가능한 HTML 집합 == sitemap 집합 (noindex·리디렉트·404·소유확인 파일 제외)
    computed = {origin + "/" + ("" if rel == "index.html" else (rel[:-len("index.html")] if rel.endswith("/index.html") else rel))
                for rel in indexable_pages}
    assert computed == sitemap, (
        f"sitemap 과 색인 가능 HTML 불일치: sitemap-only={sorted(sitemap - computed)[:5]}, "
        f"html-only={sorted(computed - sitemap)[:5]}"
    )
    # noindex 페이지는 사이트맵에 없다
    for rel in noindex_pages:
        if rel == "404.html":
            url = origin + "/404.html"
        else:
            url = origin + "/" + rel[: -len("index.html")]
        assert url not in sitemap, f"noindex 페이지가 사이트맵에 있습니다: {url}"
