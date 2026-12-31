#!/usr/bin/env python3
"""P1 서비스 출시·검색 유입 기반 구축 — 구조 검증 (빌드 후 실행).

    python3 tests/090/test_p1_launch_seo.py

검증 항목
1. giscus 댓글·GitHub 로그인 유도·GitHub Discussions 안내 제거 (소스·산출물)
2. 게임별 도구 독립 URL 선언형 빌더 — 더미 선언으로 페이지·메타·sitemap·JSON-LD·내부링크 생성
3. 기존 #해시 링크와 nexa:favs:v1 즐겨찾기 저장 호환
4. 독립 URL 별 고유 title/description/canonical/OG/JSON-LD/sitemap 적용
5. 브랜드·도메인 공통 설정(config.json) 파생 — site_name 토큰 치환·AdSense 가드 호스트
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = CONFIG["site_origin"].rstrip("/")

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


# ================================================================== 1. P1-1 댓글 제거
NEEDLES = ("giscus", "nx-comments", "GitHub Discussions", "GitHub 계정으로 바로", "GitHub에서 토론 열기")
hits = []
for path in sorted(DIST.rglob("*.html")):
    raw = path.read_text(encoding="utf-8")
    for needle in NEEDLES:
        if needle in raw:
            hits.append(f"{path.relative_to(DIST)}:{needle}")
check("P1-1 dist HTML 에 giscus/GitHub 토론 안내 0건", not hits, str(hits[:5]))
check("P1-1 build.py 에 GISCUS/comments_section/extra_comments 없음",
      all(x not in (ROOT / "scripts/build.py").read_text(encoding="utf-8")
          for x in ("GISCUS", "COMMENTS_THEME_SCRIPT", "comments_section", "extra_comments", "{{COMMENTS}}")))
check("P1-1 base.html 에 {{COMMENTS}} 없음",
      "{{COMMENTS}}" not in (SITE / "templates/base.html").read_text(encoding="utf-8"))
i18n = json.loads((ROOT / "data/i18n.json").read_text(encoding="utf-8"))["strings"]
check("P1-1 data/i18n.json 에 comments.* 키 없음",
      not [k for k in i18n if k.startswith("comments.")])
css = (SITE / "static/css/nexa-chrome.css").read_text(encoding="utf-8")
check("P1-1 nexa-chrome.css 에 .nx-comments/giscus 없음",
      ".nx-comments" not in css and "giscus" not in css.lower())
check("P1-1 기존 GitHub Discussions 데이터는 건드리지 않음(저장소 API 호출 없음)",
      "discussions" not in (ROOT / "scripts/build.py").read_text(encoding="utf-8").lower())

# ================================================================== 2·4. 독립 도구 URL 빌더 (더미)
site = builder.Site(ORIGIN)
dummy_raw = {
    "id": "pokemon-type-calculator-test", "hub": "pokemon", "slug": "type-calculator-test",
    "anchor": "#tab-type", "status": "published", "lang": "ko",
    "title": {"ko": "포켓몬 타입 상성 계산기", "en": "Pokemon type calculator"},
    "description": {"ko": "18개 타입의 약점과 반감을 한 번에 계산하는 독립 도구 페이지(구조 테스트용 더미)."},
    "keywords": ["포켓몬", "타입 상성", "계산기"], "updated": "2026-12-23", "cat": "tool",
    "content": {"renderer": "pokemon-type-chart", "source": {"hub": "pokemon", "block": "pkm-data"}},
}
resolved = site.resolve_tool_pages({"schema_version": 1, "tools": [dummy_raw]}, source="test-090")
tool = resolved[0]
check("P1-2 독립 도구 선언 해석 — URL /pokemon/type-calculator-test/",
      tool["url"] == "/pokemon/type-calculator-test/" and tool["status"] == "published")
draft = site.resolve_tool_pages({"schema_version": 1, "tools": [dict(dummy_raw, status="draft")]}, source="test-090d")
check("P1-2 draft 는 해석만 되고 published 목록에 없음",
      draft[0]["status"] == "draft" and draft[0]["id"] not in {t["id"] for t in site.tool_pages_published()})

# 저장소를 건드리지 않도록 임시 DIST 로 실제 파일 생성 흐름을 검증합니다.
orig_dist = builder.DIST
tmp = Path(tempfile.mkdtemp(prefix="p1-090-"))
try:
    builder.DIST = tmp
    site.tool_pages = resolved
    count = site.build_tool_pages()
    out = tmp / "pokemon/type-calculator-test/index.html"
    check("P1-2 build_tool_pages 가 독립 URL 파일 생성", count == 1 and out.exists())
    html = out.read_text(encoding="utf-8") if out.exists() else ""
    canonical = f"{ORIGIN}/pokemon/type-calculator-test/"
    check("P1-4 고유 title", "<title>포켓몬 타입 상성 계산기 · 포켓몬 챔피언스 · TIERQ</title>" in html)
    check("P1-4 고유 description", '<meta name="description" content="18개 타입의 약점과 반감을' in html)
    check("P1-4 canonical·og:url·og:title·og:image·og:image:alt",
          f'<link rel="canonical" href="{canonical}">' in html
          and f'<meta property="og:url" content="{canonical}">' in html
          and '<meta property="og:title" content="포켓몬 타입 상성 계산기 · 포켓몬 챔피언스 · TIERQ">' in html
          and re.search(r'<meta property="og:image" content="' + re.escape(ORIGIN) + r'/assets/img/og/pokemon\.jpg">', html)
          and '<meta property="og:image:alt" content="포켓몬 타입 상성 계산기 · 포켓몬 챔피언스 · TIERQ">' in html)
    check("P1-4 hreflang ko + x-default, robots index",
          f'<link rel="alternate" hreflang="ko" href="{canonical}">' in html
          and f'<link rel="alternate" hreflang="x-default" href="{canonical}">' in html
          and 'name="robots" content="index,follow' in html)
    check("P1-4 h1 정확히 1개", len(re.findall(r"<h1[ >]", html)) == 1)
    ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    payload = json.loads(ld.group(1)) if ld else {}
    graph = {n.get("@type"): n for n in payload.get("@graph", []) if isinstance(n, dict)}
    check("P1-4 JSON-LD WebApplication + BreadcrumbList",
          graph.get("WebApplication", {}).get("url") == canonical
          and graph.get("WebApplication", {}).get("dateModified") == "2026-12-23"
          and graph.get("WebApplication", {}).get("applicationCategory") == "GameApplication"
          and len(graph.get("BreadcrumbList", {}).get("itemListElement", [])) == 3)
    xml = site.tool_sitemap_entry(tool)
    check("P1-4 sitemap 항목 — loc·lastmod·hreflang·이미지",
          f"<loc>{canonical}</loc>" in xml and "<lastmod>2026-12-23</lastmod>" in xml
          and f'hreflang="ko" href="{canonical}"' in xml and 'hreflang="x-default"' in xml
          and "<image:loc>" in xml)
    links = site.extra_seo_links("pokemon", "ko")
    check("P1-2 허브 관련 링크에 독립 도구 URL 이 들어감(내부 링크 유입)",
          any(href == tool["url"] and label == tool["title"] for href, label in links))
    check("P1-3 독립 도구 페이지가 기존 허브 해시 동선으로 연결",
          'href="/pokemon/#tab-type"' in html)
    # P1-4: 기존 독립 허브 14종 모두 고유 title/description/canonical/og/JSON-LD (dist 기준)
    bad = []
    seen_titles, seen_desc = {}, {}
    for slug in builder.EXTRA_APPS:
        p = DIST / slug / "index.html"
        if not p.exists():
            bad.append(f"{slug}:missing")
            continue
        raw = p.read_text(encoding="utf-8")
        t = re.search(r"<title>([^<]+)</title>", raw)
        d = re.search(r'<meta name="description" content="([^"]+)"', raw)
        if not (t and d and f'<link rel="canonical" href="{ORIGIN}/{slug}/">' in raw
                and '<meta property="og:url" content="' in raw
                and '<script type="application/ld+json">' in raw):
            bad.append(slug)
        if t and d:
            if t.group(1) in seen_titles:
                bad.append(f"dup-title:{slug}")
            seen_titles[t.group(1)] = slug
            if d.group(1) in seen_desc:
                bad.append(f"dup-desc:{slug}")
            seen_desc[d.group(1)] = slug
    check("P1-4 독립 허브 14종 고유 메타·canonical·og:url·JSON-LD", not bad, str(bad[:5]))
finally:
    builder.DIST = orig_dist
    shutil.rmtree(tmp, ignore_errors=True)
    site.tool_pages = [t for t in site.tool_pages if t.get("id") != "pokemon-type-calculator-test"]

# ================================================================== 3. 해시·즐겨찾기 호환
apps = json.loads((ROOT / "data/apps.json").read_text(encoding="utf-8"))["apps"]
bad_anchor = []
for slug, meta in apps.items():
    src = SITE / "extra" / slug / "index.html"
    dist = DIST / slug / "index.html"
    if not src.exists() or not dist.exists():
        continue
    src_ids = set(re.findall(r'id="(tab-[A-Za-z0-9_-]+)"', src.read_text(encoding="utf-8")))
    dist_ids = set(re.findall(r'id="(tab-[A-Za-z0-9_-]+)"', dist.read_text(encoding="utf-8")))
    if src_ids != dist_ids:
        bad_anchor.append(f"{slug}:id-diff")
    for t in meta.get("tools") or []:
        href = str(t.get("href") or "")
        if href.startswith("#") and href[1:] not in dist_ids:
            bad_anchor.append(f"{slug}:{href}")
check("P1-3 data/apps.json 의 모든 #탭 해시가 dist 에서 그대로 열림(대상 id 동일)",
      not bad_anchor, str(bad_anchor[:5]))

# dist 내 모든 내부 해시 링크 대상 확인
bad_links = []
for p in DIST.rglob("*.html"):
    raw = p.read_text(encoding="utf-8")
    for value in re.findall(r'href="(/[^"#]*#[^"]+)"', raw):
        path_part, _, anchor = value.partition("#")
        path_part = path_part.split("?")[0]
        target = (DIST / path_part.strip("/") / "index.html") if path_part.endswith("/") else (DIST / path_part.lstrip("/"))
        if not target.exists():
            target = DIST / (path_part.strip("/") + "/index.html")
        if not target.exists() or f'id="{anchor}"' not in target.read_text(encoding="utf-8"):
            bad_links.append(f"{p.relative_to(DIST)}:{value}")
check("P1-3 dist 내 #해시 링크 대상 모두 존재", not bad_links, str(bad_links[:5]))

fav_files = ["hub.js", "genre.js", "onboarding.js", "search.js", "today.js", "nexa-oneflow.js", "nexa-sync.js"]
check("P1-3 즐겨찾기 저장 키 nexa:favs:v1 유지(공통 JS)",
      all("nexa:favs:v1" in (DIST / "assets/js" / n).read_text(encoding="utf-8") for n in fav_files))
hub_js = (DIST / "assets/js/hub.js").read_text(encoding="utf-8")
check("P1-3 즐겨찾기 항목 모양 [{{slug, name, url, ...}}] 읽기 유지",
      "JSON.parse(raw)" in hub_js and "item && item.slug" in hub_js and 'FAV_KEY = "nexa:favs:v1"' in hub_js)
check("P1-3 탭 간 동기화(nexa-sync.js) 감시 키에 nexa:favs:v1 포함",
      '"nexa:favs:v1"' in (DIST / "assets/js/nexa-sync.js").read_text(encoding="utf-8"))
for slug in ("codes", "calendar", "feed", "my"):
    check(f"P1-3 /{slug}/ 허브가 nexa:favs:v1 공유",
          "nexa:favs:v1" in (DIST / slug / "index.html").read_text(encoding="utf-8"))

# ================================================================== 5. 브랜드·도메인 설정화
# 211-A: 운영 호스트 하드코딩 폐기 — config site_origin 에서 파생한다(구 도메인·tierq.pages.dev 모두 정합).
expected_host = builder.origin_hostname(CONFIG["site_origin"])
check("P1-5 PROD_HOST 가 config site_origin 호스트에서 파생(255-A: ADSENSE_PROD_HOST → PROD_HOST)",
      builder.PROD_HOST == builder.origin_hostname(ORIGIN) == expected_host
      and bool(expected_host), f"{builder.PROD_HOST!r} != {expected_host!r}")
check("P1-5 brandify: 독립 단어 NEXA 만 치환하고 NEXA_CODES 식별자는 보존",
      builder.brandify("NEXA 는 NEXA_CODES 와 nexa-chrome 을 씁니다", "테스트브랜드")
      == "테스트브랜드 는 NEXA_CODES 와 nexa-chrome 을 씁니다")
loaded = builder.Site(ORIGIN)
check("P1-5 site_name 이 TIERQ 로 브랜드 치환(결정적 빌드)",
      loaded.app_label("my", "ko") == "MY TIERQ" and loaded.site_name == "TIERQ")
# TIERQ: site_name 변경이 데이터 문구(i18n)에 반영되고 독립 단어 NEXA 원문이 남지 않는지(메모리 상)
alt = builder.Site(ORIGIN)
check("P1-5 site_name 변경 시 i18n 문구가 새 브랜드로 치환",
      "TIERQ" in alt.P.get("hub.hero.shortcut.my", "ko") or "TIERQ" in alt.P.get("nav.my", "ko"))
check("P1-5 brandify 된 i18n 문구에 독립 단어 NEXA 원문 0건",
      builder.BRAND_WORD_RE.search(json.dumps(alt.platform_payload, ensure_ascii=False)) is None)
check("P1-5 config.json 한 곳에 site_name·site_origin·analytics·adsense 가 있음",
      all(k in CONFIG for k in ("site_name", "site_origin", "analytics", "adsense")))
build_py = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
check("P1-5 build.py 도메인 하드코딩은 DEFAULT_ORIGIN fallback 1곳뿐",
      build_py.count("goldmir-95.github.io") == 1 and 'DEFAULT_ORIGIN = "https://goldmir-95.github.io"' in build_py)
check_html = (SITE / "templates/base.html").read_text(encoding="utf-8")
check("P1-5 base.html 에 도메인·브랜드 리터럴 없음",
      "goldmir-95.github.io" not in check_html and ">NEXA<" not in check_html)

print(f"\n[090 P1] {passed} passed · {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
