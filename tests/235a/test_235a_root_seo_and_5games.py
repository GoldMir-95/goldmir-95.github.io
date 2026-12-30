#!/usr/bin/env python3
"""235-A 회귀 테스트 — 루트 `/` SEO 잔여 2건 정리(description 중복·sitemap 누락) · 5대 게임 검색 의도별
Title·Meta·JSON-LD 점검(감사)과 data/** 보강.

    python3 -m pytest tests/235a -v

검증 층
  1) 루트 `/` description 차별화 — 단일 소스 data/seo-related.json `root.description`(3언어) ·
     build.py build_root 가 그 문구를 쓰고 meta.hub.desc 와 같으면 빌드를 멈춘다(중복 재발 가드)
  2) 루트 sitemap 등재 — build.py build_sitemap 이 `<origin>/` + lastmod + hreflang(ko/en/zh-Hant/x-default) 항목을
     만들고, 기존 /ko/·/en/·/zh-hant/ 묶음은 그대로 · check_build 가 루트 1개를 기대 개수에 포함
  3) fresh dist 실측 — 루트 desc ≠ /ko/ desc · 루트 JSON-LD dateModified == sitemap 루트 lastmod ·
     sitemap 156 URL 중복 0 · check_seo_indexing 오류 0(description_duplicate 0 · index_missing_static 0)
  4) 5대 주력 게임(lol·tft·arc-raiders·maplestory·wuwa) 허브 5 + 검색 의도 도구 페이지 7 감사 —
     Title·Meta 길이/고유성 · JSON-LD WebApplication·BreadcrumbList·FAQPage 정합 ·
     data/** 보강(seo-related FAQ → 허브 FAQPage·화면 동일 문장, tool-pages keywords → WebApplication.keywords)
"""
from __future__ import annotations

import collections
import html as html_lib
import importlib.util
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
BUILD = ROOT / "scripts" / "build.py"
CHECK_BUILD = ROOT / "scripts" / "check_build.py"
SEO_RELATED = ROOT / "data" / "seo-related.json"
TOOL_PAGES = ROOT / "data" / "tool-pages.json"
I18N = ROOT / "data" / "i18n.json"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = str(CONFIG["site_origin"]).rstrip("/")
SM_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}

# 5대 주력 게임(232-C 졸업 5/5: TFT·LoL·ARC Raiders·메이플스토리·명조)의 독립 허브
HUBS = ["lol", "tft", "arc-raiders", "maplestory", "wuwa"]
# 게임별 검색 의도 도구 페이지(독립 URL) — data/tool-pages.json published 15종 중 5대 게임 몫 7종
TOOLS = [
    ("lol-aram-augment-tier", "lol", "aram-augment-tier"),
    ("tft-item-combiner", "tft", "item-combiner"),
    ("arc-raiders-weapon-loadout-tier", "arc-raiders", "weapon-loadout-tier"),
    ("maplestory-boss-crystal-calculator", "maplestory", "boss-crystal-calculator"),
    ("maplestory-starforce-calculator", "maplestory", "starforce-calculator"),
    ("wuwa-waveplate-calculator", "wuwa", "waveplate-calculator"),
    ("wuwa-convene-calculator", "wuwa", "convene-calculator"),
]
# seo-related FAQ 를 실제로 쓰는 허브(원본 FAQPage 가 없는 3종) — lol·wuwa 는 원본 FAQPage 가 있어 중복 금지
DATA_FAQ_HUBS = ["tft", "arc-raiders", "maplestory"]
# 235-A data/** 보강: 검색 의도 키워드/별칭(tool-pages.json) → WebApplication JSON-LD keywords·검색 키
INTENT_KEYWORDS = {
    "tft-item-combiner": ["롤토체스 템 조합", "롤체 아이템 조합", "조합 계산기"],
    "lol-aram-augment-tier": ["롤 증강 추천", "아수라장 증강 추천", "증강 3택"],
    "arc-raiders-weapon-loadout-tier": ["아크 무기 티어표", "아크 레이더스 로드아웃 플래너", "아크 탄약 무게"],
    "maplestory-boss-crystal-calculator": ["메이플 보스 결정석", "주간 보스 수익 계산기", "결정석 시세"],
    "maplestory-starforce-calculator": ["메이플 스타포스 비용", "스타포스 22성", "스타캐치"],
    "wuwa-waveplate-calculator": ["명조 웨이브 플레이트", "명조 결정 회복", "명조 플레이트 계산기"],
    "wuwa-convene-calculator": ["명조 픽업 천장", "명조 별의 소리", "명조 픽뚫"],
}
# 235-A data/** 보강: 허브 FAQ 검색 의도 문항(seo-related.json → FAQPage JSON-LD + 화면 FAQ)
INTENT_FAQ = {
    "tft": ["롤토체스 초보는 무엇부터 보면 되나요?", "롤토체스 증강 티어는 어떤 기준인가요?"],
    "arc-raiders": ["아크 레이더스 무기 티어는 어떤 기준인가요?", "로드아웃 플래너에서는 무엇을 확인할 수 있나요?"],
    "maplestory": ["메이플스토리 5차 코강·6차 HEXA 우선순위는 어디서 보나요?",
                   "메이플스토리 스타포스 확률은 어떤 기준인가요?"],
}
# 감사에서 남긴 알려진 한계(둘 다 title 이 브랜드 접미 포함 60자 초과 — 문구 원본이 docs·site/extra 동결 범위라 수정 보류)
KNOWN_LONG_TOOL_TITLES = {"arc-raiders/weapon-loadout-tier": 61, "maplestory/boss-crystal-calculator": 65}
LABEL = {"lol": "리그 오브 레전드", "tft": "전략적 팀 전투", "arc-raiders": "아크 레이더스",
         "maplestory": "메이플스토리", "wuwa": "명조", "pokemon": "포켓몬 챔피언스", "silver-palace": "실버 팰리스"}


def _dist_fresh() -> bool:
    sys.path.insert(0, str(ROOT / "tests"))
    from dist_guard import dist_state  # noqa: PLC0415
    return dist_state(ROOT) == "fresh"


requires_dist = pytest.mark.skipif(not _dist_fresh(), reason="dist/ not built; run python3 scripts/build.py --clean first")


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def _jsonld_nodes(raw: str) -> list[dict]:
    nodes: list[dict] = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
        payload = json.loads(block)
        graph = payload.get("@graph") if isinstance(payload, dict) else None
        nodes.extend(graph if isinstance(graph, list) else [payload])
    return [n for n in nodes if isinstance(n, dict)]


def _meta_description(raw: str) -> str:
    m = re.search(r'<meta name="description" content="([^"]*)"', raw)
    assert m, "meta description 없음"
    return html_lib.unescape(m.group(1))


def _title(raw: str) -> str:
    m = re.search(r"<title>(.*?)</title>", raw, re.S)
    assert m, "title 없음"
    return html_lib.unescape(m.group(1)).strip()


def _visible_text(raw: str) -> str:
    body = re.sub(r"<script\b.*?</script>", " ", raw, flags=re.S)
    return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", body)))


# ---------------------------------------------------------------- 1) 루트 description 데이터·빌더


def test_root_description_data_is_brand_portal_and_differs_from_hub_desc():
    seo = json.loads(_read(SEO_RELATED))
    root = ((seo.get("root") or {}).get("description") or {})
    for lang in CONFIG["languages"]:
        assert str(root.get(lang) or "").strip(), f"root.description.{lang} 비어 있음"
    ko = root["ko"].replace("{brand}", CONFIG["site_name"])
    assert 50 <= len(ko) <= 160, len(ko)
    hub_desc = json.loads(_read(I18N))["strings"]["meta.hub.desc"]["ko"]
    assert ko != hub_desc, "루트 `/` 설명이 /ko/ 허브 설명과 같다"
    for token in ("{brand}", "게임 정보 포털", "14개 게임", "티어표", "계산기", "도감", "지도"):
        assert token in root["ko"], token
    assert "{brand}" in root["en"] and "{brand}" in root["zh-Hant"]


def test_build_root_uses_root_description_and_guards_duplicate():
    src = _read(BUILD)
    assert 'root_entry = (self.seo_related.get("root") or {}).get("description")' in src
    assert 'root_desc = tr(root_entry, root_lang).replace("{brand}", self.site_name).strip()' in src
    assert "루트 `/` 와 /ko/ 설명 중복(235-A)" in src
    # 루트 meta description·og·twitter·JSON-LD description 이 모두 같은 desc 변수를 쓴다
    block = src[src.index("def build_root(self)"):src.index("def build_game_shortcuts(self)")]
    assert block.count("<meta name=\"description\" content=\"{esc(desc)}\">") == 1
    assert block.count("<meta property=\"og:description\" content=\"{esc(desc)}\">") == 1
    assert '"description": desc' in block


# ---------------------------------------------------------------- 2) 루트 sitemap 등재


def test_build_sitemap_includes_root_with_alternates():
    src = _read(BUILD)
    block = src[src.index("def build_sitemap(self)"):src.index("def build_robots(self)")]
    assert 'root_url = f"{self.origin}{self.base_path}/"' in block
    assert "f\"  <url>\\n    <loc>{root_url}</loc>\\n\"" in block
    assert 'hreflang="x-default" href="{root_url}"' in block
    assert "for lang in self.languages" in block
    # 기존 /ko/·/en/·/zh-hant/ 허브 묶음(url_groups) 은 그대로 남아 있다
    assert "for group, lastmod in self.url_groups():" in block
    chk = _read(CHECK_BUILD)
    assert "root_url = f\"{ORIGIN}{BASE}/\"" in chk
    assert "len(pages) + len(extra_apps) + len(tool_pages) + len(coupon_records) + 1" in chk
    assert "if loc == root_url:" in chk


@requires_dist
def test_dist_root_meta_and_jsonld_date_modified():
    raw = _read(DIST / "index.html")
    ko = _read(DIST / "ko" / "index.html")
    desc, ko_desc = _meta_description(raw), _meta_description(ko)
    assert desc != ko_desc, "루트 `/` 와 /ko/ meta description 이 여전히 같다"
    assert 50 <= len(desc) <= 160, len(desc)
    assert CONFIG["site_name"] in desc and "게임 정보 포털" in desc
    assert f'<meta property="og:description" content="{html_lib.escape(desc, quote=True)}">' in raw
    assert 'name="robots" content="index,follow"' in raw
    assert f'<link rel="canonical" href="{ORIGIN}/">' in raw

    root = ET.parse(DIST / "sitemap.xml").getroot()
    entries = root.findall("s:url", SM_NS)
    locs = [(e.findtext("s:loc", "", SM_NS) or "").strip() for e in entries]
    assert len(locs) == 156 and len(set(locs)) == 156, len(locs)
    root_entry = next(e for e in entries if (e.findtext("s:loc", "", SM_NS) or "").strip() == f"{ORIGIN}/")
    root_lastmod = (root_entry.findtext("s:lastmod", "", SM_NS) or "").strip()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", root_lastmod)
    web = next(n for n in _jsonld_nodes(raw) if n.get("@type") == "WebSite")
    assert web.get("dateModified") == root_lastmod, "루트 JSON-LD dateModified ≠ sitemap 루트 lastmod"


@requires_dist
def test_dist_sitemap_root_alternates_and_existing_lang_groups_preserved():
    root = ET.parse(DIST / "sitemap.xml").getroot()
    by_loc = {(e.findtext("s:loc", "", SM_NS) or "").strip(): e for e in root.findall("s:url", SM_NS)}
    root_entry = by_loc[f"{ORIGIN}/"]
    alts = {l.get("hreflang"): l.get("href") for l in root_entry.findall("x:link", SM_NS)}
    assert alts == {
        "ko": f"{ORIGIN}/ko/", "en": f"{ORIGIN}/en/", "zh-Hant": f"{ORIGIN}/zh-hant/",
        "x-default": f"{ORIGIN}/",
    }, alts
    # 기존 /ko/·/en/·/zh-hant/ 묶음의 구조(x-default=/en/, 4개 링크)는 그대로다
    for lang, slug in (("ko", "ko"), ("en", "en"), ("zh-Hant", "zh-hant")):
        e = by_loc[f"{ORIGIN}/{slug}/"]
        links = {l.get("hreflang"): l.get("href") for l in e.findall("x:link", SM_NS)}
        assert links == {
            "ko": f"{ORIGIN}/ko/", "en": f"{ORIGIN}/en/", "zh-Hant": f"{ORIGIN}/zh-hant/",
            "x-default": f"{ORIGIN}/en/",
        }, (lang, links)


@requires_dist
def test_check_seo_indexing_zero_errors_on_fresh_dist():
    spec = importlib.util.spec_from_file_location("check_seo_indexing_235a", ROOT / "scripts" / "check_seo_indexing.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    report = mod.run_check(ROOT, DIST, site_origin=None)
    s = report["summary"]
    errs = [f for f in report["findings"] if f["severity"] == "error"]
    assert errs == [], f"SEO 오류 잔존: {errs[:5]}"
    assert s["description_duplicate"] == 0
    assert s["index_missing_static"] == 0
    assert s["sitemap_urls"] == s["indexable_html"] == 156


# ---------------------------------------------------------------- 3) 5대 게임 data/** 보강


def test_tool_pages_data_has_intent_keywords_and_aliases():
    tools = {t["id"]: t for t in json.loads(_read(TOOL_PAGES))["tools"]}
    for tid, kws in INTENT_KEYWORDS.items():
        t = tools[tid]
        assert t["status"] == "published" and t["hub"] in HUBS
        for kw in kws:
            assert kw in t["keywords"], f"{tid} keywords 누락: {kw}"
        assert len(t["keywords"]) >= 8 and len(t["aliases"]) >= 5, tid
        assert len(set(t["keywords"])) == len(t["keywords"]), f"{tid} keywords 중복"
        assert len(set(t["aliases"])) == len(t["aliases"]), f"{tid} aliases 중복"
    # 5대 게임 몫 7종 외 다른 게임 도구는 건드리지 않는다(235-A 범위 밖)
    assert set(INTENT_KEYWORDS) == {tid for tid, _, _ in TOOLS}


def test_seo_related_faq_has_intent_questions_only_for_3_hubs():
    seo = json.loads(_read(SEO_RELATED))
    faq = seo["faq"]
    for hub in DATA_FAQ_HUBS:
        items = faq[hub]
        qs = [i["q"] for i in items]
        assert len(items) >= 6, (hub, len(items))
        assert len(set(qs)) == len(qs), f"{hub} FAQ 질문 중복"
        for q in INTENT_FAQ[hub]:
            assert q in qs, f"{hub} FAQ 누락: {q}"
        assert all(str(i.get("a") or "").strip() for i in items)
    # 원본 FAQPage 가 있는 허브는 seo-related FAQ 를 두지 않는다(중복 금지 — 061-A 규칙 유지)
    assert "lol" in faq and "wuwa" not in faq
    src_lol = _read(ROOT / "site" / "extra" / "lol" / "index.html")
    assert '"FAQPage"' in src_lol


# ---------------------------------------------------------------- 4) fresh dist — 5대 게임 감사


@requires_dist
def test_five_game_hubs_title_meta_jsonld_audit():
    titles: dict[str, str] = {}
    descs: dict[str, str] = {}
    for hub in HUBS:
        raw = _read(DIST / hub / "index.html")
        title, desc = _title(raw), _meta_description(raw)
        assert 20 <= len(title) <= 60, (hub, len(title), title)
        assert 50 <= len(desc) <= 160, (hub, len(desc))
        titles[title] = hub
        assert desc not in descs, f"{hub} description 이 {descs.get(desc)} 와 중복"
        descs[desc] = hub
        assert f'<link rel="canonical" href="{ORIGIN}/{hub}/">' in raw
        nodes = _jsonld_nodes(raw)
        types = collections.Counter(n.get("@type") for n in nodes)
        for need in ("WebApplication", "BreadcrumbList", "FAQPage"):
            assert types.get(need) == 1, (hub, need, types)
        web = next(n for n in nodes if n.get("@type") == "WebApplication")
        assert web.get("url") == f"{ORIGIN}/{hub}/"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(web.get("dateModified") or "")), hub
        faq = next(n for n in nodes if n.get("@type") == "FAQPage")
        assert len(faq.get("mainEntity") or []) >= 4, hub


@requires_dist
def test_five_game_hubs_faq_visible_matches_jsonld_and_includes_intent():
    for hub in DATA_FAQ_HUBS:
        raw = _read(DIST / hub / "index.html")
        nodes = _jsonld_nodes(raw)
        faq = next(n for n in nodes if n.get("@type") == "FAQPage")
        qs = [e["name"] for e in faq["mainEntity"]]
        visible = _visible_text(raw)
        for q in INTENT_FAQ[hub]:
            assert q in qs, f"{hub} FAQPage 에 검색 의도 문항 누락: {q}"
        # 화면 FAQ 문장 == JSON-LD 문장(단일 원본)
        for e in faq["mainEntity"]:
            assert e["name"] in visible, f"{hub} FAQ 질문이 화면에 없음: {e['name']}"
            assert e["acceptedAnswer"]["text"] in visible, f"{hub} FAQ 답변이 화면에 없음: {e['name']}"


@requires_dist
def test_five_game_tool_pages_title_meta_jsonld_audit():
    tools = {t["id"]: t for t in json.loads(_read(TOOL_PAGES))["tools"]}
    long_titles: dict[str, int] = {}
    seen_titles: dict[str, str] = {}
    for tid, hub, slug in TOOLS:
        rel = f"{hub}/{slug}"
        raw = _read(DIST / rel / "index.html")
        title, desc = _title(raw), _meta_description(raw)
        tool = tools[tid]
        # title = "{data title} · {허브명} · TIERQ"
        assert title == f"{tool['title']['ko']} · {LABEL[hub]} · {CONFIG['site_name']}", (rel, title)
        assert desc == tool["description"]["ko"], rel
        assert 50 <= len(desc) <= 160, (rel, len(desc))
        assert title not in seen_titles, f"{rel} title 이 {seen_titles[title]} 와 중복"
        seen_titles[title] = rel
        if len(title) > 60:
            long_titles[rel] = len(title)
        assert f'<link rel="canonical" href="{ORIGIN}/{rel}/">' in raw
        nodes = _jsonld_nodes(raw)
        types = collections.Counter(n.get("@type") for n in nodes)
        assert types.get("WebApplication") == 1 and types.get("BreadcrumbList") == 1, (rel, types)
        assert types.get("FAQPage", 0) <= 1, rel
        web = next(n for n in nodes if n.get("@type") == "WebApplication")
        assert web.get("name") == tool["title"]["ko"], rel
        assert web.get("description") == tool["description"]["ko"], rel
        assert web.get("url") == f"{ORIGIN}/{rel}/", rel
        # 235-A 보강: data keywords 가 WebApplication.keywords JSON-LD 에 그대로 실린다
        assert web.get("keywords") == ", ".join(tool["keywords"]), rel
        for kw in INTENT_KEYWORDS[tid]:
            assert kw in web.get("keywords", ""), (rel, kw)
    # 60자 초과는 감사에서 기록한 2건뿐(문구 원본이 docs·site/extra 동결 범위라 수정 보류)
    assert long_titles == KNOWN_LONG_TOOL_TITLES, long_titles
