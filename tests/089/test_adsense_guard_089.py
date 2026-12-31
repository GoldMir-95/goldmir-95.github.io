#!/usr/bin/env python3
"""089 AdSense 운영 호스트 가드 → 255-A 무광고 클린 모드 현행화 (정적 검증 · 빌드 후 실행).

    python3 tests/089/test_adsense_guard_089.py

255-A(2026-12-31) 전환: TIERQ 는 무광고 클린 모드다. 089 가 단언하던 AdSense
로더·소유확인 메타·게시자 ID 는 소스와 빌드 산출물(dist/)에서 모두 제거됐고, ads.txt 는 CI 산출물 검사가
존재를 요구하므로 보류(주석 전용) 파일로만 남긴다.
258-A: 256-A(PR #432)로 `/lol/` 유예도 해제됐다 — 162/162 전체 HTML 이 무광고 클린 모드다(제외 없음).

검증 항목
- 소스: build.py · coupon_pages.py · base.html · coupon-page.html · config.json · site/extra 13종에
  애드센스 토큰(pagead2.googlesyndication.com · google-adsense-account · adsbygoogle · ca-pub-) 0건.
- build.py: adsense_loader_snippet · adsense_account_meta · ADSENSE_PROD_HOST 코드 제거, build_ads_txt 는 보류 주석만.
- base.html: {{ADSENSE_META}} 자리표시자 0개, coupon-page.html: {{CP:ADSENSE_*}} 0개.
- check_build.py: check_no_adsense_clean_mode 게이트 연결.
- dist: 전체 HTML(/lol/ 포함)에서 애드센스 토큰 0건 · dist/ads.txt 는 보류 주석만(게시자 레코드 0).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"
BUILD_PY = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
CHECK_PY = (ROOT / "scripts/check_build.py").read_text(encoding="utf-8")
COUPON_PY = (ROOT / "scripts/coupon_pages.py").read_text(encoding="utf-8")
BASE_HTML = (SITE / "templates/base.html").read_text(encoding="utf-8")
COUPON_HTML = (SITE / "templates/coupon-page.html").read_text(encoding="utf-8")
CONFIG_TEXT = (ROOT / "config.json").read_text(encoding="utf-8")

# 255-A: 무광고 클린 모드에서 금지하는 토큰. check_build.py 의 가드 목록만 예외다.
TOKENS = ("pagead2.googlesyndication.com", "google-adsense-account", "adsbygoogle", "ca-pub-")
EXTRA = ["arc-raiders", "calendar", "codes", "feed", "genshin", "maplestory",
         "my", "pokemon", "silver-palace", "starrail", "sts2", "tft", "wuwa"]

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def tokens_in(text: str) -> list[str]:
    return [t for t in TOKENS if t in text]


# ================================================================== 1. 소스
for label, text in (("build.py", BUILD_PY), ("coupon_pages.py", COUPON_PY),
                    ("base.html", BASE_HTML), ("coupon-page.html", COUPON_HTML),
                    ("config.json", CONFIG_TEXT)):
    found = tokens_in(text)
    check(f"소스/{label}: 애드센스 토큰 0건", not found, str(found))

for slug in EXTRA:
    src = (SITE / "extra" / slug / "index.html").read_text(encoding="utf-8")
    found = tokens_in(src)
    check(f"site/extra/{slug}/index.html: 애드센스 메타·스크립트 0건", not found, str(found))

check("build.py: adsense_loader_snippet·adsense_account_meta·ADSENSE_PROD_HOST 제거 · build_ads_txt 는 보류 주석만",
      all(name not in BUILD_PY for name in (
          "def adsense_loader_snippet", "def adsense_account_meta",
          "ADSENSE_PROD_HOST", "ADSENSE_SCRIPT_URL", "ADSENSE_META", "GOOGLE_ADS_TXT_AUTHORITY"))
      and "def build_ads_txt" in BUILD_PY and "무광고 클린 모드 · 보류" in BUILD_PY
      and "google.com, {publisher}" not in BUILD_PY and "google.com, pub-" not in BUILD_PY)
check("base.html: {{ADSENSE_META}} 자리표시자 0개", "ADSENSE" not in BASE_HTML and "{{ADSENSE_META}}" not in BASE_HTML)
check("coupon-page.html: {{CP:ADSENSE_*}} 자리표시자 0개", "ADSENSE" not in COUPON_HTML)
check("config.json: adsense 보류 상태(enabled=false · client 빈값)",
      re.search(r'"adsense"\s*:\s*\{\s*"client"\s*:\s*""\s*,\s*"enabled"\s*:\s*false\s*\}', CONFIG_TEXT) is not None)
check("check_build.py: check_no_adsense_clean_mode 게이트 연결",
      "def check_no_adsense_clean_mode(" in CHECK_PY and "check_no_adsense_clean_mode()" in CHECK_PY
      and "ADSENSE_CLEAN_EXEMPT" in CHECK_PY)

# ================================================================== 2. dist
# 258-A: 유예 해제 — /lol/ 포함 전체 HTML 을 검사한다(162/162 무광고 클린 모드 · 제외 0).
html_files = sorted(DIST.rglob("*.html"))
bad = [(p.relative_to(DIST).as_posix(), tokens_in(p.read_text(encoding="utf-8")))
       for p in html_files if tokens_in(p.read_text(encoding="utf-8"))]
check(f"dist: HTML {len(html_files)}개 전체(/lol/ 포함) 애드센스 토큰 0건", bool(html_files) and not bad, str(bad[:3]))
ads_txt = (DIST / "ads.txt").read_text(encoding="utf-8") if (DIST / "ads.txt").exists() else ""
check("dist/ads.txt: 보류 주석만 (게시자 레코드·ca-pub·pub-16자리 0)",
      bool(ads_txt) and "보류" in ads_txt
      and not re.search(r"^\s*google\.com\s*,", ads_txt, re.M)
      and "ca-pub-" not in ads_txt and re.search(r"pub-\d{16}", ads_txt) is None, repr(ads_txt[:80]))
check("dist/lol/index.html: 무광고 클린 모드에 포함(존재 · 토큰 0)",
      (DIST / "lol/index.html").exists()
      and not tokens_in((DIST / "lol/index.html").read_text(encoding="utf-8")))

print(f"\n[089 static · 255-A clean mode] {passed} passed · {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
