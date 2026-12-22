#!/usr/bin/env python3
"""066-G SEO/신선도 회귀 테스트 (오프라인, 065-G와 중복 없음).

- 독립 허브 twitter:title/description 을 og 값으로 채우는 빌드 주입.
- feed.xml 날짜 RFC 822·atom self link 규칙이 빌드/검사에 있다.
- 중복 title/description·고아 페이지·lastmod 정합 가드가 검사에 연결돼 있다.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


sample = ('<head><meta property="og:title" content="제목">'
          '<meta property="og:description" content="설명">'
          '<meta name="twitter:card" content="summary_large_image"></head>')
site = builder.Site("https://goldmir-95.github.io", "")
out = site.extra_social_meta(sample)
check("twitter:title 주입", '<meta name="twitter:title" content="제목">' in out)
check("twitter:description 주입",
      '<meta name="twitter:description" content="설명">' in out)
check("주입 멱등", site.extra_social_meta(out) == out)
check("og 없으면 무변경",
      site.extra_social_meta("<head></head>") == "<head></head>")

# 실제 허브 원본 14종 전부 주입 대상이거나 이미 보유
extra = ROOT / "site" / "extra"
hubs = sorted(extra.glob("*/index.html"))
check(f"독립 허브 {len(hubs)}종 존재", len(hubs) >= 14)
for hub in hubs:
    filled = site.extra_social_meta(hub.read_text(encoding="utf-8"))
    check(f"{hub.parent.name}: twitter 메타 완성",
          'name="twitter:title"' in filled
          and 'name="twitter:description"' in filled)

build_src = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
check("feed RFC 822 포맷", "format_datetime" in build_src and "usegmt=True" in build_src)
check("feed atom self link", 'rel="self"' in build_src and "atom:link" in build_src)
check("extra_social_meta 연결", "self.extra_social_meta(text, top)" in build_src)

check_src = (ROOT / "scripts" / "check_build.py").read_text(encoding="utf-8")
check("중복/고아 가드 연결", "check_seo_uniqueness(site)" in check_src)
check("feed RFC 822 검사", "parsedate_to_datetime" in check_src)
check("허브 twitter 검사", '"twitter:title", "twitter:description"' in check_src)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
