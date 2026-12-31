#!/usr/bin/env python3
"""114-A 통합 병합 후보 최종 정리 · GA4/sitemap/robots/config 운영 측정 체크리스트 회귀 테스트.

    python3 -m pytest tests/114a_ops/test_114a_ops_checklist.py -v

검증 범위 (읽기 전용 — 어떤 파일도 쓰지 않는다)
  1) 문서(docs/114a-release-and-ops-checklist.md) — 기준 커밋·PR #185~#199 표·병합 순서·
     #196 대체(포함) 관계·알려진 FAIL 3종(tests/109a·112a·113a)·코드/외부 콘솔 분리 표기
  2) config.json 필수 키·형식·저장소 기본 상태(analytics 비활성·소유확인 값 공백·google_html_file)
  3) scripts/build.py 측정 가드 토큰(GA4 호스트 가드·동의/옵트아웃·소유확인 메타·robots·소유확인 HTML)
  4) site/static/js/chrome.js 계측 계약(PII 금지·SAFE_KEYS·Opt-Out/동의/DNT/GPC·이벤트·page_view 1회)
  5) deploy-pages.yml 운영 측정 env·grep 검사
  6) dist/sitemap.xml(유효 XML·155·중복 0·도메인·대상·canonical·noindex·lastmod·hreflang·
     허브 14/도구 15/가이드 28×3 누락 0) · dist/robots.txt
  7) dist/**/*.html canonical·robots meta·GA4 0건(로컬 기본 빌드)·소유확인 메타 0건·Google 파일

dist 가 없으면 6·7 만 skip 한다(빌드 전에도 1~5 는 돈다).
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
DOC_PATH = ROOT / "docs/114a-release-and-ops-checklist.md"
CFG_PATH = ROOT / "config.json"
CHROME_PATH = ROOT / "site/static/js/chrome.js"
BUILD_PATH = ROOT / "scripts/build.py"
DEPLOY_PATH = ROOT / ".github/workflows/deploy-pages.yml"
DIST = ROOT / "dist"

BASELINE = "4a7389f62a09511ebd1393aa850c6cc98f063689"
# 211-A: 도메인 하드코딩 폐기 — config.json site_origin 에서 파생(구 도메인·tierq.pages.dev 모두 대응).
ORIGIN = str(json.loads(CFG_PATH.read_text(encoding="utf-8")).get("site_origin") or "https://goldmir-95.github.io").rstrip("/")
LANGS = ["ko", "en", "zh-hant"]

PR_HEADS = {
    185: "d68e5a2f",
    186: "dee2e9e4",
    187: "bc110c30",
    188: "4b10872b",
    189: "da9a6502",
    190: "22b04989",
    191: "97ac758c",
    192: "6fe0e549",
    193: "06ff8338",
    194: "29beb4fc",
    195: "839d169f",
    196: "760823ee",
    197: "1d80358e",
    198: "3e0846d6",
    199: "8c7070f1",
}

NOINDEX_EXPECTED = {
    "404.html",
    # 220-A: 루트 index.html 은 noindex 를 걷어내고 색인 가능한 첫 페이지(lang=ko · canonical /)로 바꿨습니다.
    "ananta/index.html",
    "dednet/index.html",
    "gta-6/index.html",
    "palworld-mobile/index.html",
}

SM_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}


def _doc() -> str:
    assert DOC_PATH.exists(), "docs/114a-release-and-ops-checklist.md 가 없습니다"
    return DOC_PATH.read_text(encoding="utf-8")


def _cfg() -> dict:
    return json.loads(CFG_PATH.read_text(encoding="utf-8"))


def _sitemap_urls() -> list[str]:
    root = ET.parse(DIST / "sitemap.xml").getroot()
    return [e.find("s:loc", SM_NS).text for e in root.findall("s:url", SM_NS)]


def _html_files() -> list[Path]:
    return sorted(DIST.rglob("*.html"))


# ============================================================================ 1. 문서


def test_doc_exists_and_has_sections():
    doc = _doc()
    assert len(doc) > 8000
    for needle in (
        "# 114-A",
        BASELINE,
        "PR #185~#199",
        "## 3. 통합 병합 후보 최종 정리",
        "### 3.5 알려진 테스트 주의사항",
        "## 4. 운영 측정 체크리스트 최종 점검",
        "## 5. 체크리스트",
        "코드·빌드 검증 완료",
        "외부 콘솔 확인 필요",
    ):
        assert needle in doc, needle


def test_doc_records_pr_185_199_heads():
    doc = _doc()
    for n, head in PR_HEADS.items():
        assert f"| #{n} |" in doc, f"PR #{n} 표 행 누락"
        assert head in doc, f"PR #{n} head {head} 누락"
    for token in ("MERGEABLE", "CLEAN", "Draft"):
        assert token in doc
    assert "#129" in doc  # 114-A 범위 밖 후보 제외 기록


def test_doc_merge_order_and_supersede():
    doc = _doc()
    assert "`#185 → #187 → #195 → #196 → #198 → #197 → #199 → 본 PR(114-A 운영 체크리스트)`" in doc
    # #196 이 #186·#188·#189~#194 를 포함(대체)한다는 결론
    assert "대체" in doc and "#196으로 대체" in doc or "superseded" in doc
    for n in range(186, 195):
        if n == 187:
            continue  # #187 은 #196 미포함(선행 병합)
        assert f"#{n}" in doc
    # 병합 시뮬레이션 최종 tree
    assert "f4fe2b2f289563a1429e37b9eb66adbc1206885b" in doc
    assert "7단계" in doc and "rc 0" in doc


def test_doc_known_test_cautions():
    doc = _doc()
    # ① tests/109a 241~242
    assert "tests/109a/test_109a_readiness.py" in doc
    assert "241~242" in doc
    for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR", "all(tok in json.dumps"):
        assert tok in doc
    # ② tests/112a 2건
    assert "tests/112a/test_112a_search_and_integration.py" in doc
    assert "1147 원신 허브 7.2 · 1149 스타레일 허브 4.7" in doc
    assert "feed 실물 확인: 1147행 원신·1149행 스타레일" in doc
    # ③ tests/113a 4건
    assert "tests/113a/test_113a_migration_map.py" in doc
    assert "dist: search.json 399항목 · build_id 2f70ea7b0e" in doc
    assert "diff=search_build_id,i18n_strings,localstorage_key_literals" in doc
    assert "저장소: i18n 3언어(ko/en/zh-Hant) · 기본 en · 731키" in doc
    assert "저장소: localStorage 키 리터럴 78" in doc
    # FAIL 수치
    for n in ("131 passed · 1 failed", "178 passed · 2 failed", "137 passed · 4 failed"):
        assert n in doc


def test_doc_measurement_findings_and_split():
    doc = _doc()
    for needle in (
        "155",
        "162",
        "161/162",
        "14/14",
        "15/15",
        "84/84",
        "Asia/Seoul",
        "GA4_MEASUREMENT_ID",
        "NAVER_SITE_VERIFICATION",
        "Search Console",
        "네이버 서치어드바이저",
        "실시간(Realtime)",
        "측정 전/미확인",
        "추정 금지",
        "nexa:analytics:consent",
        "nexa:analytics:optout",
        "scrubPII",
        "page_location",
        "page_referrer",
        "search_no_result",
        "tool_complete",
        "googlee88fcb860325bbc7",
        "Disallow",
        "Allow: /",
        "Sitemap: https://goldmir-95.github.io/sitemap.xml",
    ):
        assert needle in doc, needle
    # 마스킹 원칙: 실제 GA4 측정 ID/네이버 인증값 원문을 문서에 쓰지 않는다
    assert not re.search(r"G-[A-Z0-9]{6,}", doc), "GA4 측정 ID 원문이 문서에 적혀 있습니다"
    assert "naver-site-verification\" content=" not in doc


# ============================================================================ 2. config.json


def test_config_required_keys_and_default_state():
    cfg = _cfg()
    assert cfg["site_name"] == "TIERQ"
    assert cfg["site_origin"] == ORIGIN
    assert re.fullmatch(r"https://[a-z0-9.-]+", cfg["site_origin"]), cfg["site_origin"]
    assert not cfg["site_origin"].endswith("/")
    assert cfg["base_path"] == ""
    assert cfg["default_language"] == "en"
    assert cfg["languages"] == ["ko", "en", "zh-Hant"]
    assert set(cfg["lang_slugs"]) == set(cfg["languages"])
    assert all(isinstance(v, str) and v for v in cfg["lang_slugs"].values())
    assert "@" in cfg["contact_email"]
    assert (ROOT / cfg["registry_path"]).exists()
    assert cfg["search_index_path"].startswith("/")
    assert cfg["og_image_path"].startswith("/")

    # 255-A: 무광고 클린 모드 — 광고 설정은 보류(비활성·client 없음)
    ads = cfg["adsense"]
    assert ads["client"] == "" and ads["enabled"] is False

    an = cfg["analytics"]
    assert {"enabled", "ga4_id", "cloudflare_token"} <= set(an)
    # 저장소 기본값은 비활성 — 운영 배포 빌드에서 env(시크릿)로만 켠다
    assert an["enabled"] is False
    assert an["ga4_id"] == "" or re.fullmatch(r"G-[A-Z0-9]{4,}", an["ga4_id"])
    assert an["cloudflare_token"] == ""

    vf = cfg["verification"]
    assert {"google", "naver", "bing", "google_html_file"} <= set(vf)
    # 211-A: 소유확인 값은 config 동적 파생 — google·bing 은 빈값 유지, naver 는 빈값 또는 hex 토큰 허용.
    #        (빈 값이면 메타 미출력, 값이 있으면 그 값 그대로만 출력)
    assert vf["google"] == "" and vf["bing"] == ""
    assert vf["naver"] == "" or re.fullmatch(r"[0-9a-f]{16,64}", str(vf["naver"]).strip())
    assert re.fullmatch(r"[a-z0-9]+", vf["google_html_file"])
    assert vf["google_html_file"] == "googlee88fcb860325bbc7"


# ============================================================================ 3. build.py


def test_build_py_measurement_guards():
    src = BUILD_PATH.read_text(encoding="utf-8")
    for needle in (
        'GA4_SCRIPT_URL = "https://www.googletagmanager.com/gtag/js"',
        'GA4_ID_RE = re.compile(r"G-[A-Z0-9]{4,}")',
        "def ga4_loader_snippet(",
        "def ga4_snippet(",
        "def verify_meta_items(",
        "def verify_tags(",
        "def inject_verify_tags(",
        "def build_sitemap(",
        "def build_robots(",
        "def build_google_verification_file(",
        "__NEXA_ANALYTICS_HOST__",
        "__NEXA_ANALYTICS_CONFIGURED__",
        "nexa:analytics:consent",
        "nexa:analytics:optout",
        "globalPrivacyControl",
        "doNotTrack",
        '"google-site-verification"',
        '"naver-site-verification"',
        '"msvalidate.01"',
        "google-site-verification: {rel}",
        "Sitemap: {self.origin}{self.base_path}/sitemap.xml",
        "send_page_view:false",
        "page_referrer:''",
    ):
        assert needle in src, needle


def test_deploy_workflow_injects_production_measurement():
    wf = DEPLOY_PATH.read_text(encoding="utf-8")
    for needle in (
        "NEXA_ANALYTICS_ENABLED",
        "secrets.GA4_MEASUREMENT_ID",
        "secrets.NAVER_SITE_VERIFICATION",
        "grep -Fq 'naver-site-verification' dist/index.html",
        "grep -Fq '__NEXA_ANALYTICS_CONFIGURED__' dist/ko/index.html",
        "dist/sitemap.xml",
        "dist/robots.txt",
    ):
        assert needle in wf, needle
    # 시크릿 이름만 쓰고 값은 저장소에 없다
    assert "secrets.GA4_MEASUREMENT_ID || ''" in wf


# ============================================================================ 4. chrome.js 계측 계약


def test_chrome_js_measurement_contract():
    js = CHROME_PATH.read_text(encoding="utf-8")
    for needle in (
        'var OPT_OUT_KEY = "nexa:analytics:optout";',
        'var CONSENT_KEY = "nexa:analytics:consent";',
        'nav.doNotTrack === "1" || window.doNotTrack === "1" || nav.globalPrivacyControl === true',
        "function sanitizeForForward(params)",
        "function scrubPII(value)",
        r"/[^\s@]+@[^\s@]+\.[^\s@]+/",
        r"/\+?\d[\d\s-]{7,}\d/",
        'if (key === "q" || key === "title" || key === "label" || key === "item") {',
        'out["has_" + key] = !!clean(value, 160);',
        'out[key + "_len"] = lenBucket(value);',
        'else if (key === "href" || key === "path") {',
        "var SAFE_KEYS = {",
        "function ga4HostAllowed()",
        "function analyticsConsentGranted()",
        'if (ls.getItem(OPT_OUT_KEY) === "1") return false;',
        'return ls.getItem(CONSENT_KEY) === "granted";',
        "function cleanPageLocation()",
        "payload.page_location = loc;",
        'payload.page_referrer = "";',
        'if (name === "page_view" && window.__NEXA_PV_FORWARDED__) return;',
        'record("page_view",',
        'record(empty ? "search_no_result" : "search"',
        'record("search_select",',
        'record("select_game",',
        'record("select_item",',
        'record("favorite_toggle",',
        'record("tool_complete",',
        "trackComplete: function (tool, action)",
        "setEnabled: function (enabled)",
    ):
        assert needle in js, needle
    # SAFE_KEYS 에 원문 식별 필드(q·title·label·item)는 없다
    safe = js[js.index("var SAFE_KEYS = {") : js.index("};", js.index("var SAFE_KEYS = {"))]
    for forbidden in ("q:", "title:", "label:", "item:", "href:", "memo:", "email:"):
        assert forbidden not in safe, forbidden
    # 검색 기록에서 raw q 는 로컬 record 로만 넘어가고, 외부 전송은 sanitize 를 거친다
    assert 'record(empty ? "search_no_result" : "search", { q: query, results: results, lang: langOf() });' in js


# ============================================================================ 6. dist — sitemap / robots


def _need_dist():
    if dist_state(ROOT) != "fresh":
        pytest.skip("dist 없음/낡음 — python3 scripts/build.py --clean 먼저 실행")


def test_robots_txt():
    _need_dist()
    text = (DIST / "robots.txt").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert "User-agent: *" in lines
    assert "Allow: /" in lines
    disallow = [line.strip() for line in lines if line.strip().lower().startswith("disallow")]
    assert disallow in ([], ["Disallow: /api/"])  # 120-C 병합 전/후 모두 허용
    cfg = _cfg()
    assert f"Sitemap: {ORIGIN}/sitemap.xml" in lines
    disallow_block = "Disallow: /api/\n" if disallow else ""
    expected = f"User-agent: *\nAllow: /\n{disallow_block}\nSitemap: {cfg['site_origin']}{cfg['base_path']}/sitemap.xml\n"
    assert text == expected


def test_sitemap_valid_unique_and_domain():
    _need_dist()
    root = ET.parse(DIST / "sitemap.xml").getroot()
    assert root.tag == "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset"
    entries = root.findall("s:url", SM_NS)
    locs = [e.find("s:loc", SM_NS).text for e in entries]
    # 235-A: 220-A 루트 `/` 색인 기준선이 sitemap 에 들어가 155 → 156 URL.
    assert len(locs) == 156
    assert f"{ORIGIN}/" in locs
    assert len(set(locs)) == len(locs), "sitemap 중복 URL"
    assert all(u.startswith(ORIGIN + "/") for u in locs)
    assert all("?" not in u and "#" not in u for u in locs)
    assert all(e.find("s:lastmod", SM_NS) is not None for e in entries)
    assert all(e.findall("x:link", SM_NS) for e in entries)
    # x-default 포함
    assert all(any(l.get("hreflang") == "x-default" for l in e.findall("x:link", SM_NS)) for e in entries)
    # 대상 파일 존재 + canonical 일치 + noindex 아님
    for e, loc in zip(entries, locs):
        rel = loc[len(ORIGIN) + 1 :]
        target = (DIST / "index.html") if rel == "" else (DIST / rel / "index.html" if rel.endswith("/") else DIST / rel)
        assert target.exists(), loc
        html = target.read_text(encoding="utf-8")
        canon = re.search(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', html)
        assert canon and canon.group(1) == loc, loc
        assert not re.search(r'<meta name="robots" content="[^"]*noindex', html), loc


def test_sitemap_covers_hubs_tools_guides():
    _need_dist()
    urls = set(_sitemap_urls())
    # 허브 15 중 ANANTA 는 EXTRA_APPS 예약(147-A 가드)으로 sitemap 미편입 — 등록 허브 14
    hubs = sorted(p.parent.name for p in (ROOT / "site/extra").glob("*/index.html"))
    assert len(hubs) == 15 and "ananta" in hubs
    assert f"{ORIGIN}/ananta/" not in urls
    hubs = [h for h in hubs if h != "ananta"]
    assert len(hubs) == 14
    for h in hubs:
        assert f"{ORIGIN}/{h}/" in urls, f"허브 누락: {h}"
        assert f"{ORIGIN}/{h}/index.html" not in urls
    # 리딤 코드 하위 3
    for slug in ("genshin", "starrail", "wuwa"):
        assert f"{ORIGIN}/codes/{slug}/" in urls
    # 공개 도구 15
    tp = json.loads((ROOT / "data/tool-pages.json").read_text(encoding="utf-8"))
    pub = [t for t in tp["tools"] if t.get("status") == "published"]
    assert len(pub) == 15
    for t in pub:
        assert f"{ORIGIN}/{t['hub']}/{t['slug']}/" in urls, t["id"]
    # 가이드 28 × 3언어 = 84
    guides = sorted(p.stem for p in (ROOT / "data/guides").glob("*.json"))
    assert len(guides) == 28
    for g in guides:
        for lang in LANGS:
            assert f"{ORIGIN}/{lang}/guides/{g}/" in urls, f"{lang}/{g}"
    # 언어별 41
    for lang in LANGS:
        assert sum(1 for u in urls if u.startswith(f"{ORIGIN}/{lang}/")) == 41, lang


# ============================================================================ 7. dist — HTML


def test_html_canonical_robots_ga4_verification():
    _need_dist()
    htmls = _html_files()
    assert len(htmls) == 162
    # 211-A: 소유확인 메타는 config.verification 값에서 파생 — 빈 값 이름은 0건, 설정 토큰은 그 값 그대로만 허용.
    vf = _cfg().get("verification") or {}
    meta_names = {"google": "google-site-verification", "naver": "naver-site-verification", "bing": "msvalidate.01"}
    expected_meta = {k: str(vf.get(k) or "").strip() for k in meta_names}
    noindex = set()
    for h in htmls:
        rel = h.relative_to(DIST).as_posix()
        t = h.read_text(encoding="utf-8")
        if rel == "googlee88fcb860325bbc7.html":
            continue
        canons = re.findall(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', t)
        assert len(canons) == 1, f"canonical {len(canons)}개: {rel}"
        assert canons[0].startswith(ORIGIN + "/") and "?" not in canons[0] and "#" not in canons[0]
        og = re.search(r'<meta property="og:url" content="([^"]+)"', t)
        if og:
            assert og.group(1) == canons[0], rel
        m = re.search(r'<meta name="robots" content="([^"]+)"', t)
        assert m, rel
        if "noindex" in m.group(1):
            noindex.add(rel)
        else:
            assert m.group(1).startswith("index,follow"), rel
        # 로컬 기본 빌드(analytics.enabled=false): GA4 스니펫 0
        assert "googletagmanager" not in t and "gtag(" not in t, rel
        # config.verification 파생: 빈 값이면 태그 0건, 값이 있으면 그 값 그대로의 메타만.
        for key, name in meta_names.items():
            found = re.findall(rf'<meta name="{re.escape(name)}" content="([^"]*)"', t)
            if not expected_meta[key]:
                assert not found, f"{rel}: {name} 이 빈 설정인데 출력됨"
            else:
                assert all(v == expected_meta[key] for v in found), f"{rel}: {name} 값 불일치"
    for key, name in meta_names.items():
        if expected_meta[key]:
            assert any(f'name="{name}" content="{expected_meta[key]}"' in h.read_text(encoding="utf-8") for h in htmls), \
                f"{name} 설정 토큰이 dist 어디에도 없음"
    assert noindex == NOINDEX_EXPECTED
    # Google 소유확인 HTML 파일
    gf = DIST / "googlee88fcb860325bbc7.html"
    assert gf.exists()
    assert gf.read_text(encoding="utf-8") == "google-site-verification: googlee88fcb860325bbc7.html"


def test_noindex_pages_not_in_sitemap():
    _need_dist()
    urls = set(_sitemap_urls())
    for rel in NOINDEX_EXPECTED:
        if rel == "index.html":
            continue
        assert f"{ORIGIN}/{rel}" not in urls
        assert f"{ORIGIN}/{rel.rsplit('/', 1)[0]}/" not in urls


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
