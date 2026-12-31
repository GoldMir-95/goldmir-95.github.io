#!/usr/bin/env python3
"""091-A 운영 트래픽·검색 성과 측정 준비 — 정적·유닛 검증 (빌드 후 실행).

    python3 tests/091a/test_measurement_091a.py

검증 항목
1. 기본 설정은 GA4 비활성 — config·dist 에 GA4 로더/gtag 문자열 0건
2. GA4 호스트 가드 로더 — 운영 호스트(config site_origin)에서만 로드, 로컬·미리보기·테스트·file: 0건,
   옵트아웃·DNT·GPC 존중, send_page_view:false, 정적 <script async src> 0건
3. 독립 허브(14종)·루트 index 에도 같은 규칙으로 GA4/소유확인 메타 주입 (기본 비활성이면 변화 0,
   AdSense 로더 중복 0)
4. 구글·네이버 소유 확인 — 기존 메타/HTML 파일 보존, 빈값·공백만 있는 값은 출력 0, 더미 값으로 동작 확인
5. robots.txt · sitemap.xml · canonical 전수 점검 (dist 전체)
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = CONFIG["site_origin"].rstrip("/")
HOST = builder.origin_hostname(ORIGIN)
BUILD_PY = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
CHROME_JS = (SITE / "static/js/chrome.js").read_text(encoding="utf-8")
BASE_HTML = (SITE / "templates/base.html").read_text(encoding="utf-8")

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def warns_of(fn) -> tuple[str, str]:
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf):
        out = fn()
    return out, buf.getvalue()


# ================================================================== 1. 기본 비활성
analytics_cfg = CONFIG.get("analytics") or {}
check("config.json analytics 기본 비활성(enabled=false · ga4_id=\"\")",
      analytics_cfg.get("enabled") is False and str(analytics_cfg.get("ga4_id") or "").strip() == "",
      str(analytics_cfg))
check("config.json 에 analytics·verification 예시 키가 있음",
      all(k in analytics_cfg for k in ("enabled", "ga4_id", "cloudflare_token"))
      and all(k in (CONFIG.get("verification") or {}) for k in ("google", "naver", "bing", "google_html_file")))

html_files = sorted(DIST.rglob("*.html"))
ga4_leaks = [p.relative_to(DIST).as_posix() for p in html_files
             if any(x in p.read_text(encoding="utf-8")
                    for x in ("googletagmanager.com", "google-analytics.com", "gtag("))]
check(f"기본 dist HTML {len(html_files)}개에 GA4 스크립트·gtag 0건", not ga4_leaks, str(ga4_leaks[:3]))

# 211-A: 소유확인 메타 검증을 config.verification 동적 파생으로 전환 —
#        빈 값 이름은 dist 에 0건이어야 하고, 설정된 토큰은 그 값 그대로의 메타만 허용한다.
VERIFY_NAMES = (("google", "google-site-verification"), ("naver", "naver-site-verification"), ("bing", "msvalidate.01"))
_ver_cfg = CONFIG.get("verification") or {}
expected_verify = {name: str(_ver_cfg.get(key) or "").strip() for key, name in VERIFY_NAMES}
verify_leaks, verify_mismatch = [], []
for p in html_files:
    raw = p.read_text(encoding="utf-8")
    for name, token in expected_verify.items():
        if f'name="{name}"' in raw:
            if not token:
                verify_leaks.append(f"{p.relative_to(DIST)}:{name}")
            elif f'name="{name}" content="{token}"' not in raw:
                verify_mismatch.append(f"{p.relative_to(DIST)}:{name}")
check("dist 소유확인 메타는 config 값 파생(빈 값 이름 0건 · 설정 토큰과 일치)",
      not verify_leaks and not verify_mismatch, str((verify_leaks + verify_mismatch)[:3]))
for name, token in expected_verify.items():
    if token:
        check(f"설정된 소유확인 메타 반영: {name}",
              any(f'name="{name}" content="{token}"' in p.read_text(encoding="utf-8") for p in html_files))
empty_content = [p.relative_to(DIST).as_posix() for p in html_files
                 if re.search(r'<meta name="[^"]*verification[^"]*" content=""', p.read_text(encoding="utf-8"))]
check("dist 에 content=\"\" 인 인증 메타 0건", not empty_content, str(empty_content[:3]))

# ================================================================== 2. GA4 로더 (build.py)
check("build.py: origin_hostname·is_production_hostname·ga4_loader_snippet·ga4_snippet 가 있다",
      "def is_production_hostname(" in BUILD_PY and "def ga4_loader_snippet(" in BUILD_PY
      and "def ga4_snippet(" in BUILD_PY and "ANALYTICS_PROD_HOST = origin_hostname(" in BUILD_PY)

prod_cases = {"goldmir-95.github.io": True, "tierq.pages.dev": True, "gmeta.pages.dev": True, "sub.example.com": True,
              "localhost": False, "127.0.0.1": False, "::1": False, "[::1]": False, "0.0.0.0": False,
              "192.168.0.10": False, "10.0.0.5": False, "example.test": False, "preview.localhost": False,
              "dev.local": False, "devbox": False, "": False, None: False}
bad_host = [h for h, want in prod_cases.items() if builder.is_production_hostname(h) is not want]
check("is_production_hostname: 운영 호스트만 True · 로컬/테스트/IP/단일이름 False", not bad_host, str(bad_host))

site = builder.Site(ORIGIN)
orig_analytics = json.loads(json.dumps(site.config.get("analytics") or {}))
try:
    # 비활성 + ID 있음 → 없음
    site.config["analytics"] = {"enabled": False, "ga4_id": "G-TEST091A", "cloudflare_token": ""}
    check("enabled=false 이면 ga4_id 가 있어도 GA4 로더 없음",
          site.ga4_snippet() == "" and "googletagmanager" not in site.analytics_snippet())
    # 활성 + 빈 ID → 없음
    site.config["analytics"] = {"enabled": True, "ga4_id": "", "cloudflare_token": ""}
    check("enabled=true 라도 ga4_id 가 비면 GA4 로더 없음", site.ga4_snippet() == "")
    # 활성 + 잘못된 ID → 경고 + 없음
    with contextlib.redirect_stderr(io.StringIO()):
        site.config["analytics"] = {"enabled": True, "ga4_id": "not-an-id", "cloudflare_token": ""}
        check("잘못된 ga4_id 형식이면 GA4 로더 없음", site.ga4_snippet() == "")
    # 활성 + 유효 ID(더미) + 운영 호스트 → 호스트 가드 로더
    site.config["analytics"] = {"enabled": True, "ga4_id": "G-TEST091A", "cloudflare_token": ""}
    snippet = site.ga4_snippet()
    check("유효한 더미 GA4 ID — 운영 호스트에서만 실행되는 호스트 가드 로더",
          f"window.__NEXA_ANALYTICS_HOST__='{HOST}'" in snippet
          and "location.protocol==='file:'" in snippet
          and f"location.hostname!=='{HOST}'" in snippet
          and "if(location.protocol==='file:'||location.hostname!==" in snippet)
    check("GA4 로더는 정적 <script async src> 가 아니라 동적 주입(document.head.appendChild)",
          "<script async src=" not in snippet and "document.head.appendChild(s)" in snippet
          and f"https://www.googletagmanager.com/gtag/js?id=G-TEST091A" in snippet)
    check("GA4 로더: gtag.js 전 옵트아웃(nexa:analytics:optout)·DNT·GPC 검사 후 중단",
          "nexa:analytics:optout" in snippet and "doNotTrack==='1'" in snippet
          and "globalPrivacyControl===true" in snippet
          and snippet.index("nexa:analytics:optout") < snippet.index("gtag/js?id="))
    check("GA4 로더: send_page_view:false · 자동 페이지뷰 끄기",
          "window.gtag('config','G-TEST091A',{send_page_view:false})" in snippet)
    # analytics_snippet 에도 합쳐진다 (255-A: 무광고 클린 모드 — 애드센스 로더 없이 GA4 만)
    check("analytics_snippet() 에 GA4 로더만 나오고 애드센스 로더는 0",
          "googletagmanager.com/gtag/js?id=G-TEST091A" in site.analytics_snippet()
          and "adsbygoogle" not in site.analytics_snippet()
          and "googlesyndication" not in site.analytics_snippet())
    # 사이트 운영 호스트가 로컬/테스트면 빌드 단계에서도 넣지 않는다
    for local_host in ("localhost", "127.0.0.1", "::1", "example.test"):
        site.analytics_prod_host = local_host
        out, err = warns_of(site.ga4_snippet)
        check(f"site_origin 호스트가 {local_host!r} 면 GA4 로더를 넣지 않고 경고",
              out == "" and "운영 호스트가 아니라" in err, f"out={out!r} err={err!r}")
    site.analytics_prod_host = HOST
finally:
    site.config["analytics"] = orig_analytics

# chrome.js 정적 확인 — 호스트 게이트·page_location/page_referrer 덮어쓰기·옵트아웃
check("chrome.js: gtag 전달은 __NEXA_ANALYTICS_HOST__ == location.hostname 일 때만",
      "__NEXA_ANALYTICS_HOST__" in CHROME_JS and "function ga4HostAllowed(" in CHROME_JS
      and "location.hostname || location.host" in CHROME_JS)
check("chrome.js: gtag 이벤트에 쿼리·해시를 뺀 page_location 과 빈 page_referrer 를 넘긴다",
      "function cleanPageLocation(" in CHROME_JS and "payload.page_location = loc" in CHROME_JS
      and 'payload.page_referrer = ""' in CHROME_JS)
check("chrome.js: 옵트아웃 키 nexa:analytics:optout · DNT/GPC · __NEXA_PV_SENT__ 유지",
      '"nexa:analytics:optout"' in CHROME_JS and "globalPrivacyControl" in CHROME_JS
      and "window.__NEXA_PV_SENT__" in CHROME_JS)
check("chrome.js: sanitizeForForward 화이트리스트(SAFE_KEYS) 유지 — ref·memo·email 등 차단",
      "var SAFE_KEYS" in CHROME_JS and "sanitizeForForward" in CHROME_JS
      and "ref: 1" not in CHROME_JS and "memo: 1" not in CHROME_JS)

# ================================================================== 3. 독립 허브·루트 주입 (더미 설정, 임시 DIST)
orig_dist = builder.DIST
tmp = Path(tempfile.mkdtemp(prefix="091a-"))
try:
    builder.DIST = tmp
    site2 = builder.Site(ORIGIN)
    site2.config["analytics"] = {"enabled": True, "ga4_id": "G-TEST091A", "cloudflare_token": ""}
    site2.config["verification"] = {"google": "dummy-google-091a", "naver": "dummy-naver-091a",
                                    "bing": "", "google_html_file": "googlee88fcb860325bbc7"}
    site2.validate()
    site2.build_root()
    site2.build_extra()
    site2.copy_static()

    root_html = (tmp / "index.html").read_text(encoding="utf-8")
    check("루트 index.html: 더미 소유확인 메타가 <head> 안에 들어감(빈 bing 은 없음)",
          'name="google-site-verification" content="dummy-google-091a"' in root_html.split("</head>")[0]
          and 'name="naver-site-verification" content="dummy-naver-091a"' in root_html.split("</head>")[0]
          and "msvalidate.01" not in root_html)
    check("루트 index.html: GA4 로더는 넣지 않음(리디렉트 페이지 중복 page_view 방지)",
          "googletagmanager" not in root_html)

    extra_bad = []
    for slug in builder.EXTRA_APPS:
        p = tmp / slug / "index.html"
        raw = p.read_text(encoding="utf-8") if p.exists() else ""
        head = raw.split("</head>")[0]
        if not (p.exists()
                and 'name="google-site-verification" content="dummy-google-091a"' in head
                and 'name="naver-site-verification" content="dummy-naver-091a"' in head
                and "msvalidate.01" not in head):
            extra_bad.append(f"{slug}:verify")
        if raw.count("googletagmanager.com/gtag/js?id=G-TEST091A") != 1:
            extra_bad.append(f"{slug}:ga4")
        if slug != "lol" and any(tok in raw for tok in ("adsbygoogle", "googlesyndication", "google-adsense-account", "ca-pub-")):
            # 255-A: 무광고 클린 모드 — /lol/ 은 뮤즈 251-B 동반 제거 전까지 유예
            extra_bad.append(f"{slug}:adsense")
        if raw.count("window.__NEXA_ANALYTICS_HOST__") != 1:
            extra_bad.append(f"{slug}:host-marker")
        # 092-A: 스니펫이 길어져(동의 배너 포함) 위치 확인은 마커 이후 </body> 존재 여부로 합니다.
        marker = raw.find("window.__NEXA_ANALYTICS_HOST__")
        if "googletagmanager.com/gtag/js" in raw and (marker < 0 or "</body>" not in raw[marker:]):
            extra_bad.append(f"{slug}:position")
    check(f"독립 허브 {len(builder.EXTRA_APPS)}종: 소유확인 메타 + GA4 로더 1회 + 애드센스 0건(255-A)",
          not extra_bad, str(extra_bad[:5]))

    # 기존 소스에 이미 같은 이름의 메타가 있으면 중복 주입하지 않는다
    sample = '<head><meta name="google-site-verification" content="keep-me"></head><body></body>'
    injected = site2.inject_verify_tags(sample)
    check("inject_verify_tags: 기존 메타는 보존하고 같은 이름은 중복 주입하지 않음",
          injected.count('name="google-site-verification"') == 1 and "keep-me" in injected
          and injected.count('name="naver-site-verification"') == 1)
    # 빈값·공백만 있는 값은 절대 출력하지 않는다
    site2.config["verification"] = {"google": "   ", "naver": "", "bing": "\t"}
    check("verify_tags: 공백만 있는 값도 출력 0건", site2.verify_tags() == ""
          and site2.inject_verify_tags(sample) == sample)
finally:
    builder.DIST = orig_dist
    shutil.rmtree(tmp, ignore_errors=True)

# ================================================================== 4. 소유 확인 — 기존 파일/메타
ver_cfg = CONFIG.get("verification") or {}
google_file = str(ver_cfg.get("google_html_file") or "").strip()
if google_file:
    vf = DIST / f"{google_file}.html"
    check(f"기존 Google HTML 소유확인 파일 보존 — dist/{google_file}.html",
          vf.exists()
          and vf.read_text(encoding="utf-8").rstrip("\r\n") == f"google-site-verification: {google_file}.html")
check("base.html <head> 에 {{VERIFY}} 자리표시자 보존", BASE_HTML.count("{{VERIFY}}") == 1
      and "{{VERIFY}}" in BASE_HTML.split("</head>")[0])

# 더미 메타 값 확인(실제 값은 config·PR에 넣지 않음)
site3 = builder.Site(ORIGIN)
site3.config["verification"] = {"google": "dummy-google-091a", "naver": "dummy-naver-091a",
                                "bing": "dummy-bing-091a"}
tags = site3.verify_tags()
check("verify_tags: 구글·네이버·빙 선택형 메타(더미) 출력",
      '<meta name="google-site-verification" content="dummy-google-091a">' in tags
      and '<meta name="naver-site-verification" content="dummy-naver-091a">' in tags
      and '<meta name="msvalidate.01" content="dummy-bing-091a">' in tags)
site3.config["verification"] = {"google": "", "naver": "", "bing": ""}
check("verify_tags: 빈 설정이면 빈 문자열(빈 content 메타 없음)", site3.verify_tags() == "")

# ================================================================== 5. robots · sitemap · canonical 전수
ROBOTS_CASES = []
robots = DIST / "robots.txt"
robots_txt = robots.read_text(encoding="utf-8") if robots.exists() else ""
ROBOTS_CASES.append(("robots.txt 존재 · User-agent: * · Allow: /", robots.exists()
                     and "User-agent: *" in robots_txt and "Allow: /" in robots_txt))
ROBOTS_CASES.append(("robots.txt: 전체 차단 Disallow: / 없음(/api/ 만 허용)",
                     re.search(r"(?m)^Disallow:\s*/(?!api/)", robots_txt) is None))
ROBOTS_CASES.append((f"robots.txt: Sitemap: {ORIGIN}/sitemap.xml",
                     f"Sitemap: {ORIGIN}/sitemap.xml" in robots_txt))
for name, cond in ROBOTS_CASES:
    check(name, cond)

sitemap = DIST / "sitemap.xml"
sm_raw = sitemap.read_text(encoding="utf-8") if sitemap.exists() else ""
locs = re.findall(r"<loc>([^<]+)</loc>", sm_raw)
check("sitemap.xml 존재 · 파싱 가능 · loc 중복 0", sitemap.exists() and len(locs) > 0 and len(locs) == len(set(locs)))
try:
    ET.fromstring(sm_raw)
    parsed_ok = True
except ET.ParseError:
    parsed_ok = False
check("sitemap.xml XML 파싱 오류 0", parsed_ok)

NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "x": "http://www.w3.org/1999/xhtml"}
try:
    tree = ET.fromstring(sm_raw)
    url_nodes = tree.findall("s:url", NS)
except Exception:
    url_nodes = []
nodes_without_lastmod = [u.findtext("s:loc", default="", namespaces=NS) for u in url_nodes
                         if not (u.findtext("s:lastmod", default="", namespaces=NS) or "").strip()]
check("sitemap.xml 모든 url 에 lastmod 있음", not nodes_without_lastmod, str(nodes_without_lastmod[:3]))
hreflang_bad = []
for u in url_nodes:
    loc = u.findtext("s:loc", default="", namespaces=NS)
    alts = [a.get("hreflang") for a in u.findall("x:link", NS)]
    if loc.endswith("/"):
        if not alts or ("x-default" not in alts):
            hreflang_bad.append(loc)
    else:
        if len(alts) < 2:
            hreflang_bad.append(loc)
check("sitemap.xml 모든 url 에 hreflang 대체 링크(단일 언어 x-default 포함)",
      not hreflang_bad, str(hreflang_bad[:3]))

def loc_to_file(loc: str) -> Path | None:
    if not loc.startswith(ORIGIN + "/"):
        return None
    rel = loc[len(ORIGIN):]
    if "?" in rel or "#" in rel:
        return None
    if rel.endswith("/"):
        return DIST / (rel.strip("/") + "/index.html") if rel.strip("/") else DIST / "index.html"
    return DIST / rel.lstrip("/")

sm_missing = []
sm_bad_canonical = []
sm_noindex = []
sm_bad_origin = []
for loc in locs:
    if not loc.startswith(ORIGIN + "/"):
        sm_bad_origin.append(loc)
        continue
    f = loc_to_file(loc)
    if not f or not f.exists():
        sm_missing.append(loc)
        continue
    raw = f.read_text(encoding="utf-8")
    head = raw.split("</head>", 1)[0]
    if "noindex" in head:
        sm_noindex.append(loc)
    cans = re.findall(r'<link rel="canonical" href="([^"]*)"', raw)
    if cans != [loc]:
        sm_bad_canonical.append(f"{loc} -> {cans}")
check("sitemap.xml 모든 loc 가 운영 origin 절대 URL(쿼리·해시 없음)", not sm_bad_origin, str(sm_bad_origin[:3]))
check("sitemap.xml 모든 loc 에 해당하는 dist HTML 존재", not sm_missing, str(sm_missing[:3]))
check("sitemap.xml 등록 페이지는 모두 indexable (noindex 0)", not sm_noindex, str(sm_noindex[:3]))
check("sitemap.xml 모든 loc 와 페이지 canonical 이 정확히 일치", not sm_bad_canonical, str(sm_bad_canonical[:3]))

html_ok = [p for p in html_files if not (google_file and p.name == f"{google_file}.html")]
missing_canonical, multi_canonical, bad_canonical, og_mismatch, canon_noindex = [], [], [], [], []
for p in html_ok:
    rel = p.relative_to(DIST).as_posix()
    raw = p.read_text(encoding="utf-8")
    head = raw.split("</head>", 1)[0]
    cans = re.findall(r'<link rel="canonical" href="([^"]*)"', raw)
    if not cans:
        missing_canonical.append(rel)
    if len(cans) > 1:
        multi_canonical.append(f"{rel}:{len(cans)}")
    for c in cans:
        if (not c.startswith(ORIGIN + "/")) or "?" in c or "#" in c or c != c.strip():
            bad_canonical.append(f"{rel}:{c}")
        if "noindex" in head:
            canon_noindex.append(rel)
    og = re.search(r'<meta property="og:url" content="([^"]*)"', raw)
    if og and cans and og.group(1) != cans[0]:
        og_mismatch.append(f"{rel}:{og.group(1)}!={cans[0]}")
    # canonical 이 실제 파일을 가리키는지
    for c in cans:
        if c.startswith(ORIGIN + "/"):
            target = loc_to_file(c)
            if not target or not target.exists():
                bad_canonical.append(f"{rel}:target-missing:{c}")
check(f"dist HTML {len(html_ok)}개(소유확인 파일 제외) 모두 canonical 1개", not missing_canonical and not multi_canonical,
      f"missing={missing_canonical[:3]} multi={multi_canonical[:3]}")
check("모든 canonical 이 운영 origin 절대 URL(쿼리·해시 없음)이고 대상 파일 존재", not bad_canonical, str(bad_canonical[:3]))
check("모든 canonical 페이지의 og:url == canonical", not og_mismatch, str(og_mismatch[:3]))
check("noindex 페이지(404·바로가기)는 canonical 로 다른 페이지를 가리키되 스스로 noindex 유지",
      len(canon_noindex) > 0, "noindex 페이지가 없음")

# indexable HTML 은 빠짐없이 sitemap 에 있어야 한다.
# 2601-A: 루트 `/` 는 220-A/235-A 부터 index,follow(자기 canonical `/`)이고 sitemap 에도 등재되므로
#   더 이상 제외하지 않고 다른 indexable HTML 과 같은 규칙으로 검사한다(sitemap 156 = indexable 156).
locset = set(locs)
not_in_sitemap = []
for p in html_ok:
    rel = p.relative_to(DIST).as_posix()
    raw = p.read_text(encoding="utf-8")
    head = raw.split("</head>", 1)[0]
    if "noindex" in head:
        continue
    url = ORIGIN + "/" + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)
    if url not in locset:
        not_in_sitemap.append(rel)
check("indexable HTML 은 예외 없이 sitemap.xml 에 등록", not not_in_sitemap, str(not_in_sitemap[:5]))
check("sitemap 페이지 수와 indexable HTML 수 일치",
      len(locs) == sum(1 for p in html_ok
                       if "noindex" not in p.read_text(encoding="utf-8").split("</head>", 1)[0]),
      f"sitemap={len(locs)} indexable={sum(1 for p in html_ok if 'noindex' not in p.read_text(encoding='utf-8').split('</head>', 1)[0])}")

print(f"\n[091-A static] {passed} passed · {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
