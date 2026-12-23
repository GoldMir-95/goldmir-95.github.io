#!/usr/bin/env python3
"""089 AdSense 운영 호스트 가드 — 정적 검증 (빌드 후 실행).

    python3 tests/089/test_adsense_guard_089.py

검증 항목
- 소스: build.py 로더 스니펫·analytics_snippet·base.html {{ADSENSE_META}}·
  site/extra 14종(운영 호스트 가드 로더 + google-adsense-account 정적 메타, 정적 script src 0).
- dist: 애드센스를 담은 모든 HTML(3개 언어 홈·게임 페이지·가이드·정책·독립 허브 14종)
  - google-adsense-account 메타가 content=ca-pub-5619557886268899 로 정적으로 존재
  - adsbygoogle.js 는 location.hostname==='goldmir-95.github.io' 가드 인라인 로더 안에만 존재
  - <script src="https://pagead2..."> 정적 태그 0건 · 페이지당 adsbygoogle.js 1회
  - 로더는 document.head.appendChild 로 <head>에 스크립트를 넣는다
- ads.txt: google.com, pub-5619557886268899, DIRECT, f08c47fec0942fa0
- check_build.py 게이트에 089 검사가 연결됨
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"
BUILD_PY = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
CHECK_PY = (ROOT / "scripts/check_build.py").read_text(encoding="utf-8")
BASE_HTML = (SITE / "templates/base.html").read_text(encoding="utf-8")
CLIENT = "ca-pub-5619557886268899"
HOST = "goldmir-95.github.io"
GUARD = f"location.hostname==='{HOST}'"
ADS_URL = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"
META_TAG = f'<meta name="google-adsense-account" content="{CLIENT}"'
LOADER_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S)
EXTRA = ["arc-raiders", "calendar", "codes", "feed", "genshin", "lol", "maplestory",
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


def script_blocks(raw):
    return [(m.group(0), m.group(1), m.group(2)) for m in LOADER_RE.finditer(raw)]


def ads_blocks(raw):
    return [(tag, attrs, body) for tag, attrs, body in script_blocks(raw) if "adsbygoogle.js" in (attrs + body)]


# ================================================================== 1. 소스
# P1-5: 운영 호스트 하드코딩을 config.json site_origin 유래로 바꿨지만, 089 가드 자체는 그대로다.
import json as _json
import sys as _sys
_sys.path.insert(0, str(ROOT / "scripts"))
import build as _build  # noqa: E402
_cfg = _json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
_cfg_host = _build.origin_hostname(str(_cfg.get("site_origin") or ""))
check("build.py: ADSENSE_PROD_HOST 는 config.json site_origin 호스트에서 파생(goldmir-95.github.io)",
      "def origin_hostname(" in BUILD_PY and "ADSENSE_PROD_HOST = origin_hostname(" in BUILD_PY
      and _build.ADSENSE_PROD_HOST == HOST and _cfg_host == HOST)
check("build.py: adsense_loader_snippet 함수가 호스트 가드 로더를 만든다",
      "def adsense_loader_snippet(" in BUILD_PY and "location.hostname==='{prod_host}'" in BUILD_PY
      and "document.head.appendChild(s)" in BUILD_PY and "s.async=true" in BUILD_PY)
check("build.py: analytics_snippet 은 정적 <script async src=pagead2...> 대신 로더를 넣는다",
      '<script async src="https://pagead2.googlesyndication.com' not in BUILD_PY
      and "bits.append(adsense_loader_snippet(client, self.adsense_prod_host))" in BUILD_PY)
check("build.py: render_page 에 ADSENSE_META 연결",
      '"ADSENSE_META": self.adsense_account_meta()' in BUILD_PY
      and "def adsense_account_meta(self)" in BUILD_PY)
check("base.html: {{ADSENSE_META}} 자리표시자가 head 안에 1개",
      BASE_HTML.count("{{ADSENSE_META}}") == 1
      and "{{VERIFY}}\n{{ADSENSE_META}}\n</head>" in BASE_HTML
      and "pagead2.googlesyndication.com" not in BASE_HTML)
check("check_build.py: check_adsense_host_guard 게이트 연결",
      "def check_adsense_host_guard(" in CHECK_PY and "check_adsense_host_guard()" in CHECK_PY
      and "ADSENSE_GUARD_TOKEN" in CHECK_PY)

for slug in EXTRA:
    src = (SITE / "extra" / slug / "index.html").read_text(encoding="utf-8")
    blocks = ads_blocks(src)
    static_src = re.search(r'<script\b[^>]*\bsrc=["\'][^"\']*pagead2\.googlesyndication\.com', src)
    ok = (len(blocks) == 1 and GUARD in blocks[0][2] and "document.head.appendChild(s)" in blocks[0][2]
          and f"s.src='{ADS_URL}?client={CLIENT}'" in blocks[0][2]
          and META_TAG in src and not static_src and src.count("adsbygoogle.js") == 1)
    check(f"site/extra/{slug}/index.html: 가드 로더 1 + 정적 메타 + 정적 script src 0", ok)

# ================================================================== 2. dist
html_files = sorted(DIST.rglob("*.html"))
with_ads = [p for p in html_files if "adsbygoogle.js" in p.read_text(encoding="utf-8")]
check(f"dist: HTML {len(html_files)}개 중 애드센스 로더 페이지 {len(with_ads)}개(135-7)", len(with_ads) == 128, len(with_ads))

bad_guard = []
bad_static = []
bad_meta = []
bad_count = []
bad_head = []
for path in with_ads:
    rel = path.relative_to(DIST).as_posix()
    raw = path.read_text(encoding="utf-8")
    blocks = ads_blocks(raw)
    if len(blocks) != 1 or raw.count("adsbygoogle.js") != 1:
        bad_count.append(rel)
        continue
    attrs, body = blocks[0][1], blocks[0][2]
    if attrs.strip() or GUARD not in body or "document.head.appendChild(s)" not in body or f"s.src='{ADS_URL}?client={CLIENT}'" not in body:
        bad_guard.append(rel)
    if re.search(r'<script\b[^>]*\bsrc=["\'][^"\']*(pagead2\.googlesyndication\.com|adsbygoogle\.js)', raw):
        bad_static.append(rel)
    if not re.search(re.escape(META_TAG) + r"\s*/?>", raw):
        bad_meta.append(rel)
    head = raw.split("</head>", 1)[0]
    if META_TAG not in head:
        bad_head.append(rel)

check("dist: 애드센스 페이지마다 adsbygoogle.js 는 가드 인라인 로더 1개뿐(정적 src 0·1회)", not bad_count and not bad_static,
      f"count={bad_count[:3]} static={bad_static[:3]}")
check("dist: 모든 로더가 location.hostname==='goldmir-95.github.io' + document.head.appendChild",
      not bad_guard, bad_guard[:3])
check("dist: 모든 애드센스 페이지에 <meta name=\"google-adsense-account\" content=ca-pub-...> 정적 존재",
      not bad_meta, bad_meta[:3])
check("dist: 메타 태그는 <head> 안에 있음", not bad_head, bad_head[:3])

other_googlesyn = [p.relative_to(DIST).as_posix() for p in html_files
                   if "googlesyndication.com" in p.read_text(encoding="utf-8")
                   and p.read_text(encoding="utf-8").count("pagead2.googlesyndication.com") > 1]
check("dist: pagead2.googlesyndication.com 문자열은 로더 src 1곳뿐", not other_googlesyn, other_googlesyn[:3])

for rel in ["ko/index.html", "en/index.html", "zh-hant/index.html", "codes/index.html", "lol/index.html",
            "tft/index.html", "calendar/index.html", "feed/index.html", "my/index.html", "ko/gta-6/index.html",
            "ko/guides/index.html", "en/guides/index.html", "ko/privacy/index.html"]:
    p = DIST / rel
    if not p.exists():
        check(f"dist/{rel}: 존재", False)
        continue
    raw = p.read_text(encoding="utf-8")
    check(f"dist/{rel}: 메타 + 가드 로더",
          re.search(re.escape(META_TAG) + r"\s*/?>", raw) is not None and len(ads_blocks(raw)) == 1
          and GUARD in ads_blocks(raw)[0][2])

ads_txt = (DIST / "ads.txt").read_text(encoding="utf-8") if (DIST / "ads.txt").exists() else ""
check("dist/ads.txt: google.com, pub-5619557886268899, DIRECT, f08c47fec0942fa0",
      "google.com, pub-5619557886268899, DIRECT, f08c47fec0942fa0" in ads_txt)

print(f"\n[089 static] {passed} passed · {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
