#!/usr/bin/env python3
"""109-A — 통합 배포 전 점검 · 운영 측정·검색 품질 준비 읽기 전용 회귀 테스트.

    python3 tests/109a/test_109a_readiness.py

검증 범위 (docs/109a-integration-and-measurement-readiness.md)
  1) config.json 측정·소유확인 상태 — GA4 기본 비활성, 소유확인 메타 빈값, Google HTML 파일 토큰
  2) GA4 로더 게이트 — 호스트 가드·DNT/GPC·동의(consent) 전 0·허용 시 1회 로드·page_view 1회
  3) chrome.js 검색 이벤트·프라이버시 — search/search_no_result, q 원문 미전송(has_q·q_len), PII 제거,
     page_location 정제·page_referrer 빈 값, 저장 한계(120건·40종·세션 30분)
  4) 검색 인덱스(search.json) 스키마·문서 기준(14일 KST 창·정규화·중복 제거·PII·미구현 항목 기록)
  5) 운영팩 대조 — missions 10열 스키마·published 필터(있음), Google Sheets 연동·300초 캐시(미구현),
     대소문자 404 리다이렉트(미구현) 를 현재 코드 사실대로 고정
  6) dist(빌드 후) — 기본 빌드 GA4/배너 0건, 소유확인 파일·메타, 404 페이지, 검색 인덱스 (dist 없으면 SKIP)

읽기 전용: 어떤 파일도 쓰지 않습니다.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SITE = ROOT / "site"
DOC = ROOT / "docs/109a-integration-and-measurement-readiness.md"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
BUILD_PY = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
CHROME_JS = (SITE / "static/js/chrome.js").read_text(encoding="utf-8")
SEARCH_JS = (SITE / "static/js/search.js").read_text(encoding="utf-8")
GAME_DATA_PY = (ROOT / "scripts/game_data.py").read_text(encoding="utf-8")
SP_HTML = (SITE / "extra/silver-palace/index.html").read_text(encoding="utf-8")
MISSIONS = json.loads((ROOT / "data/game-data/silver-palace/missions.json").read_text(encoding="utf-8"))
DOC_TEXT = DOC.read_text(encoding="utf-8") if DOC.exists() else ""

passed = failed = skipped = 0
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def skip(name: str, why: str) -> None:
    global skipped
    skipped += 1
    print(f"SKIP {name} — {why}")


# ================================================================== 1. 문서·기준
check("문서 존재", DOC.exists() and len(DOC_TEXT) > 8000, f"exists={DOC.exists()} len={len(DOC_TEXT)}")
for token, label in [
    ("#185", "PR #185"), ("#186", "PR #186"), ("#187", "PR #187"), ("#188", "PR #188"),
    ("feat/107a-coupons-seo-legacy-tests", "107-A 브랜치"), ("feat/107b-mobile-ux", "107-B 브랜치"),
    ("feat/108a-pr-check-and-coupon-refresh", "108-A 브랜치"), ("feat/108b-tool-guide-hub-links", "108-B 브랜치"),
    ("교집합", "파일 교집합 절"), ("scripts/build.py", "공유 파일 build.py"),
    ("site/static/css/style.css", "공유 파일 style.css"), ("site/static/css/tool-pages.css", "공유 파일 tool-pages.css"),
    ("충돌 0", "충돌 0 기록"), ("권장 순서", "권장 병합 순서"),
    ("4중 순차", "4중 순차 병합"), ("git worktree remove", "임시 워크트리 정리 기록"),
]:
    check(f"문서: {label}", token in DOC_TEXT)

# ================================================================== 2. config.json 상태
an = CONFIG.get("analytics") or {}
ver = CONFIG.get("verification") or {}
ads = CONFIG.get("adsense") or {}
check("config analytics.enabled=false (기본 비활성)", an.get("enabled") is False, repr(an.get("enabled")))
check("config analytics.ga4_id 빈값", str(an.get("ga4_id") or "").strip() == "", repr(an.get("ga4_id")))
check("config analytics.cloudflare_token 빈값", str(an.get("cloudflare_token") or "").strip() == "")
check("config verification.google 빈값", str(ver.get("google") or "").strip() == "")
# 211-A: 네이버 소유확인은 빈값 또는 실제 토큰(소문자 hex) — config 값을 그대로 신뢰하지 않고 형식으로 파생 검증.
_naver_token = str(ver.get("naver") or "").strip()
check("config verification.naver 형식(빈값 또는 토큰)",
      _naver_token == "" or re.fullmatch(r"[0-9a-f]{16,64}", _naver_token) is not None, repr(_naver_token))
check("config verification.bing 빈값", str(ver.get("bing") or "").strip() == "")
check("config verification.google_html_file 토큰", ver.get("google_html_file") == "googlee88fcb860325bbc7", repr(ver.get("google_html_file")))
check("config adsense 보류(255-A 무광고 클린 모드: 비활성·client 빈값)", ads.get("enabled") is False and str(ads.get("client", "")) == "")
# 211-A: site_origin 하드코딩 폐기 — https 호스트 형식(끝슬래시 없음)이면 통과.
_site_origin = str(CONFIG.get("site_origin") or "")
check("config site_origin 운영 호스트(https 형식)",
      re.fullmatch(r"https://[a-z0-9.-]+", _site_origin) is not None, repr(_site_origin))
check("config search_index_path 고정 주소", CONFIG.get("search_index_path") == "/assets/data/search.json")

# ================================================================== 3. GA4 로더 게이트 (build.py)
check("GA4: 스크립트 URL·ID 정규식 상수", "GA4_SCRIPT_URL" in BUILD_PY and "GA4_ID_RE" in BUILD_PY and "G-[A-Z0-9]{4,}" in BUILD_PY)
check("GA4: 로더 호스트 가드(file·hostname 불일치 즉시 종료)",
      "location.protocol==='file:'||location.hostname!=='__HOST__'" in BUILD_PY)
check("GA4: DNT·GPC 게이트", "doNotTrack==='1'" in BUILD_PY and "globalPrivacyControl===true" in BUILD_PY)
check("GA4: 동의 키 상수", 'GA4_CONSENT_KEY = "nexa:analytics:consent"' in BUILD_PY and 'GA4_OPTOUT_KEY = "nexa:analytics:optout"' in BUILD_PY)
check("GA4: granted 일 때만 로더 실행", "if(state()==='granted')load();" in BUILD_PY)
check("GA4: send_page_view:false · page_referrer 빈값 · page_location 경로만",
      "send_page_view:false" in BUILD_PY and "page_referrer:''" in BUILD_PY
      and "page_location:location.origin+location.pathname" in BUILD_PY)
check("GA4: 로더 1회 가드(__NEXA_GA4_LOADED__)", "if(window.__NEXA_GA4_LOADED__)return;" in BUILD_PY)
check("GA4: page_view 1회 가드(__NEXA_PV_FORWARDED__)", "__NEXA_PV_FORWARDED__" in BUILD_PY)
for eid in ("nx-consent", "nx-consent-allow", "nx-consent-deny", "nx-consent-open", "nx-consent-close"):
    check(f"GA4: 동의 배너 요소 {eid}", f"'{eid}'" in BUILD_PY)
check("GA4: ga4_snippet 비활성/비운영 호스트 차단",
      'if not (ga4_enabled and ga4):' in BUILD_PY and "if not is_production_hostname(host):" in BUILD_PY)
check("GA4: is_production_hostname 로컬·테스트·IP 제외",
      "def is_production_hostname" in BUILD_PY and '"localhost", "0.0.0.0", "::", "::1"' in BUILD_PY
      and "ipaddress.ip_address(name)" in BUILD_PY and "NON_PROD_HOST_SUFFIXES" in BUILD_PY)

# 소유확인 메타
check("소유확인: 3종 메타 이름", all(n in BUILD_PY for n in ("google-site-verification", "naver-site-verification", "msvalidate.01")))
check("소유확인: VERIFY_META_NAMES 표", "VERIFY_META_NAMES" in BUILD_PY)
check("소유확인: 빈값·공백만 값은 미출력(.strip)", "verify_meta_items" in BUILD_PY and ".strip()" in BUILD_PY and "if value:" in BUILD_PY)
check("소유확인: 루트·독립 허브 <head> 주입", "def inject_verify_tags" in BUILD_PY and '</head>' in BUILD_PY)
check("소유확인: Google HTML 파일 생성 코드", "google_html_file" in BUILD_PY and "google-site-verification: " in BUILD_PY)

# ================================================================== 4. chrome.js 검색 이벤트·프라이버시
check("chrome: 동의·옵트아웃 키", 'CONSENT_KEY = "nexa:analytics:consent"' in CHROME_JS and 'OPT_OUT_KEY = "nexa:analytics:optout"' in CHROME_JS)
check("chrome: consent·호스트·경로 정제 함수", all(f in CHROME_JS for f in ("function analyticsConsentGranted", "function ga4HostAllowed", "function cleanPageLocation", "function forward")))
check("chrome: forward 가 page_location·page_referrer 를 payload 에 덮어씀",
      "payload.page_location = loc;" in CHROME_JS and 'payload.page_referrer = "";' in CHROME_JS)
safe_block = CHROME_JS[CHROME_JS.find("var SAFE_KEYS = {"):CHROME_JS.find("};", CHROME_JS.find("var SAFE_KEYS = {")) + 2]
check("chrome: SAFE_KEYS 에 results·lang 포함, q 미포함",
      "results: 1" in safe_block and "lang: 1" in safe_block and not re.search(r"\bq\s*:", safe_block))
check("chrome: sanitizeForForward q→has_q·q_len 버킷",
      'if (key === "q" || key === "title" || key === "label" || key === "item")' in CHROME_JS
      and 'out["has_" + key]' in CHROME_JS and 'out[key + "_len"] = lenBucket(value);' in CHROME_JS)
check("chrome: scrubPII 이메일·전화번호 패턴",
      r"/[^\s@]+@[^\s@]+\.[^\s@]+/" in CHROME_JS and r"/\+?\d[\d\s-]{7,}\d/" in CHROME_JS)
check("chrome: 검색 이벤트 이름 search·search_no_result",
      'record(empty ? "search_no_result" : "search"' in CHROME_JS)
check("chrome: trackSearch 1차 정규화(clean(term,60).toLowerCase())", "clean(term, 60).toLowerCase()" in CHROME_JS)
check("chrome: 검색 이벤트 로컬 필드 {q, results, lang}",
      'record(empty ? "search_no_result" : "search", { q: query, results: results, lang: langOf() });' in CHROME_JS)
check("chrome: searches.terms 항목 {n, empty, last}",
      "var entry = store.searches.terms[query] || { n: 0, empty: 0, last: 0 };" in CHROME_JS)
check("chrome: 저장 한계 상수(120건·40종·세션 30분·정지 800ms)",
      "var MAX_EVENTS = 120;" in CHROME_JS and "var MAX_TERMS = 40;" in CHROME_JS
      and "var SESSION_GAP = 30 * 60 * 1000;" in CHROME_JS and "var SEARCH_IDLE = 800;" in CHROME_JS)
check("chrome: countResults 이 문서 첫 [data-search-results] 를 읽음(문서 주의 ① 고정)",
      'document.querySelector("[data-search-results]")' in CHROME_JS
      and 'document.querySelector("[data-search-empty]")' in CHROME_JS)
check("chrome: 목록 없으면 -1 반환(문서 주의 ② 고정)", "if (!list || !list.children) return -1;" in CHROME_JS)

# search.js 정규화 규칙 (집계 2차 정규화 기준)
check("search.js: normalize(lowercase·NFKC·자모 복원·구두점→공백·trim)",
      ".toLowerCase()" in SEARCH_JS and '.normalize("NFKC")' in SEARCH_JS
      and "var JAMO_ONLY" in SEARCH_JS and "var SQUASH" in SEARCH_JS and "function normalize(value)" in SEARCH_JS)
check("search.js: squish 공백 무시·initials 초성", "function squish(value)" in SEARCH_JS and "function initials(text)" in SEARCH_JS)

# ================================================================== 5. 문서 기준 (측정·검색 품질)
for token, label in [
    ("091-measurement.md", "091 문서 참조"), ("092-privacy-and-integration.md", "092 문서 참조"),
    ("동의 전 미전송", "동의 전 미전송"), ("동의 후 1회 집계", "동의 후 1회 집계"),
    ("호스트 가드", "호스트 가드"), ("소유확인 메타 유지", "소유확인 메타 유지"),
    ("Asia/Seoul", "GA4 속성 시간대"), ("향상된 측정", "향상된 측정 끄기"),
    ("naver-site-verification", "네이버 메타"), ("google-site-verification", "구글 메타"),
    ("sitemap.xml", "사이트맵 제출"),
    ("14일", "14일 창"), ("KST", "KST 경계"), ("재검색률", "재검색률 정의"),
    ("[D−13 00:00:00 KST, D+1 00:00:00 KST)", "KST 반열린 창 경계"),
    ("[D−14 15:00:00Z, D 15:00:00Z)", "UTC 환산 경계"),
    ("정규화", "검색어 정규화"), ("중복 제거", "중복 제거"), ("PII", "PII 배제"),
    ("has_q", "GA4 has_q"), ("q_len", "GA4 q_len"), ("원문", "검색어 원문 미전송"),
    ("nexa:analytics:v1", "로컬 통계 키"), ("searches.terms", "terms 스키마"),
    ("120건", "events 120건 상한"), ("40종", "terms 40종 상한"),
    ("산출 불가", "자동 산출 불가 명시"), ("search.json", "검색 인덱스 파일"),
    ("entries", "entries 스키마"), ("keys", "keys 필드"), ("첫 번째", "results 판정 주의 ①"),
    ("-1", "results 판정 주의 ②"), ("측정 전", "수치 추정 금지(측정 전)"),
    ("미구현", "미구현 사실 표기"), ("대소문자", "대소문자 404 항목"), ("/Ko/", "/Ko/ 실측 표기"),
    ("missions", "missions 항목"), ("10열", "missions 10열"), ("300초", "300초 캐시 항목"),
    ("Stale", "Stale 폴백 항목"), ("sheets.googleapis.com", "Sheets API 미구현 근거"),
    ("수정 0건", "코드·데이터 수정 0건 명시"),
    ("결과 0건 검색어", "0건 검색어"), ("TOP 20", "TOP 20 양식"),
]:
    check(f"문서 기준: {label}", token in DOC_TEXT)

# ================================================================== 6. 운영팩 — missions 스키마·필터
rows = MISSIONS.get("rows") or []
OPS_COLS = ("status", "slug", "title", "aliases", "next_action", "location_or_requirement",
            "steps", "game_version", "verified_at", "source_url")
check("missions: 행 존재(52행)", len(rows) == 52, f"rows={len(rows)}")
check("missions: 10열 모두 전 행에 채워짐",
      all(all(k in r and r[k] not in ("", None, [], {}) for k in OPS_COLS) for r in rows))
check("missions: 상태 값 published|draft, 전 행 published",
      all(r.get("status") in ("published", "draft") for r in rows) and all(r.get("status") == "published" for r in rows))
slugs = [r.get("slug") for r in rows]
check("missions: slug 중복 0", len(slugs) == len(set(slugs)))
check("game_data.py: 상태 값·slug·필수값·steps 검사(빌드 fail-fast)",
      'MISSION_STATUS_VALUES = ("published", "draft")' in GAME_DATA_PY
      and "raise GameDataError(slug, problems)" in GAME_DATA_PY
      and 'for field in ("category", "title"):' in GAME_DATA_PY
      and "steps 가 비어 있습니다" in GAME_DATA_PY and "slug 중복" in GAME_DATA_PY)
check("silver-palace: getPublishedMissions published 만·필수 6필드·slug 중복 제거",
      "function getPublishedMissions()" in SP_HTML and 'if (r.status !== "published") return false;' in SP_HTML
      and "if (!r.slug || !r.title || !r.next_action || !r.location_or_requirement || !r.game_version || !r.verified_at) return false;" in SP_HTML
      and "if (seen.has(r.slug)) return false;" in SP_HTML)
check("운영팩: Google Sheets 실시간 조회 미구현(코드 0건)",
      "sheets.googleapis.com" not in BUILD_PY and "sheets.googleapis.com" not in SP_HTML
      and "googleapis" not in SP_HTML)

# ================================================================== 7. dist (빌드 후)
if not DIST.exists():
    for name in ("dist 기본 빌드 GA4 0건", "dist 소유확인 파일", "dist 404 페이지", "dist 검색 인덱스", "dist robots/sitemap"):
        skip(name, "dist/ 없음 — build.py --clean 먼저 실행")
else:
    html_files = sorted(DIST.rglob("*.html"))
    html_texts = {p: p.read_text(encoding="utf-8", errors="ignore") for p in html_files}
    check("dist: HTML 162개", len(html_files) == 162, f"html={len(html_files)}")
    check("dist 기본 빌드: googletagmanager 0건", not any("googletagmanager" in t for t in html_texts.values()))
    check("dist 기본 빌드: nx-consent 0건", not any("nx-consent" in t for t in html_texts.values()))
    gsv = [p for p, t in html_texts.items() if "google-site-verification" in t]
    _google_token = str(ver.get("google") or "").strip()
    _naver_token = str(ver.get("naver") or "").strip()
    if _google_token:
        check("dist 기본 빌드: google-site-verification 메타가 config 토큰으로 반영",
              any(f'name="google-site-verification" content="{_google_token}"' in t for t in html_texts.values()))
    else:
        check("dist 기본 빌드: google-site-verification 은 소유확인 파일 1곳뿐",
              len(gsv) == 1 and gsv[0].name == "googlee88fcb860325bbc7.html", str([p.name for p in gsv]))
    if _naver_token:
        _nmeta = [p for p, t in html_texts.items() if f'name="naver-site-verification" content="{_naver_token}"' in t]
        check("dist 기본 빌드: naver-site-verification 메타가 config 토큰으로 반영", len(_nmeta) >= 1, f"pages={len(_nmeta)}")
        check("dist 기본 빌드: msvalidate.01 0건(bing 빈값)",
              not any("msvalidate.01" in t for t in html_texts.values()))
    else:
        check("dist 기본 빌드: naver-site-verification·msvalidate.01 0건",
              not any("naver-site-verification" in t or "msvalidate.01" in t for t in html_texts.values()))
    gfile = DIST / "googlee88fcb860325bbc7.html"
    check("dist: Google 소유확인 HTML 파일 내용",
          gfile.exists() and gfile.read_text(encoding="utf-8").strip() == "google-site-verification: googlee88fcb860325bbc7.html")
    p404 = DIST / "404.html"
    t404 = p404.read_text(encoding="utf-8") if p404.exists() else ""
    check("dist 404: noindex·복구 동선(nf-page)", "noindex" in t404 and "nf-page" in t404)
    check("dist 404: 대소문자 소문자 리다이렉트 구현(120-C)",
          "location.replace" in t404 and "toLowerCase" in t404)
    check("dist 404: 언어 블록은 소문자 접두사(/ko/·/zh-hant/)만 비교",
          'path.indexOf("/ko/") === 0' in t404 and 'path.indexOf("/zh-hant/") === 0' in t404)
    check("dist: robots.txt·sitemap.xml 존재", (DIST / "robots.txt").exists() and (DIST / "sitemap.xml").exists())

    sjson = DIST / "assets/data/search.json"
    if not sjson.exists():
        skip("dist 검색 인덱스", "search.json 없음")
    else:
        sd = json.loads(sjson.read_text(encoding="utf-8"))
        entries = sd.get("entries") or []
        check("dist search.json: {generated_at, build_id, entries}", all(k in sd for k in ("generated_at", "build_id", "entries")) and len(entries) > 300)
        check("dist search.json: 해시 파일 search-<build_id>.json 존재",
              (DIST / f"assets/data/search-{sd['build_id']}.json").exists())
        check("dist search.json: entry 필수 키 kind·cat·lang·title·url·keys",
              all(all(k in e for k in ("kind", "cat", "lang", "title", "url", "keys")) for e in entries))
        check("dist search.json: url 은 사이트 내부 경로(/…)",
              all(str(e.get("url", "")).startswith("/") for e in entries))
        check("dist search.json: lang 은 ko·en·zh-Hant 중 하나",
              all(e.get("lang") in ("ko", "en", "zh-Hant") for e in entries))
        check("dist search.json: title·keys·url 에 이메일 형태 PII 없음",
              not any(EMAIL_RE.search(f"{e.get('title', '')} {e.get('keys', '')} {e.get('url', '')}") for e in entries))
        check("dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 이 110-A 로 반영됨",
              all(tok in json.dumps(entries, ensure_ascii=False) for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR")))

# ================================================================== 8. 091·092 문서 대조
d091 = (ROOT / "docs/091-measurement.md").read_text(encoding="utf-8")
d092 = (ROOT / "docs/092-privacy-and-integration.md").read_text(encoding="utf-8")
check("091 문서: Asia/Seoul·동의 키·기본 비활성 기록", "Asia/Seoul" in d091 and "nexa:analytics:consent" in d091 and "기본 비활성" in d091)
check("092 문서: 동의/거부/철회 표 기록", "nexa:analytics:consent" in d092 and "철회" in d092)

print(f"\n[109-A readiness] {passed} passed · {failed} failed · {skipped} skipped")
if failed:
    sys.exit(1)
print("[109-A readiness] 통과 — 통합 점검·측정/검색 품질 준비 기준·운영팩 대조 OK")
