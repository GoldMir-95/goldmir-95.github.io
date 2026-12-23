#!/usr/bin/env python3
"""092-A — 네이버 소유확인 메타가 루트(index.html) 언어 리디렉트 스크립트보다 먼저 출력되는지 더미값으로 검증.

    python3 tests/092a/test_meta_order_092a.py

- 실제 인증값은 쓰지 않습니다(더미 `dummy-google-092a`·`dummy-naver-092a`만, 임시 DIST).
- 검증:
  1) 루트 index.html: naver-site-verification 메타가 `<head>` 안에 있고, 언어 리디렉트 `<script>`(location.replace)보다
     앞선 위치(바이트 오프셋)에 출력된다 · 정확히 1회 · 구글 메타도 함께, 빈 bing 값은 없음.
  2) base 템플릿 페이지(/ko/): 소유확인 메타가 `<head>` 안(닫기 전)에 1회씩 출력된다.
  3) 독립 허브(/codes/): `<head>` 안(닫기 전)에 1회.
  4) 기본 config(빈 값): 산출물 어디에도 인증 메타 0건 · content=""인 인증 메타 0건.
  5) 기존 메타가 이미 있으면 보존하고 중복 주입하지 않는다.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

ORIGIN = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["site_origin"].rstrip("/")
DUMMY = {"google": "dummy-google-092a", "naver": "dummy-naver-092a", "bing": "",
         "google_html_file": "googlee88fcb860325bbc7"}
NAVER = f'<meta name="naver-site-verification" content="{DUMMY["naver"]}">'
GOOGLE = f'<meta name="google-site-verification" content="{DUMMY["google"]}">'

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


# ================================================================= 1. 기본값(빈 값) 산출물
cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ver = cfg.get("verification") or {}
check("기본 config verification.google·naver 는 빈 값(실제 값 미입력)", not str(ver.get("google") or "").strip()
      and not str(ver.get("naver") or "").strip())
dist = ROOT / "dist"
if dist.exists():
    bad = []
    for p in dist.rglob("*.html"):
        t = p.read_text(encoding="utf-8")
        for name in ("google-site-verification", "naver-site-verification", "msvalidate.01"):
            if f'name="{name}"' in t:
                bad.append(f"{p.relative_to(dist).as_posix()}:{name}")
        if any(f'name="{n}" content=""' in t for n in ("google-site-verification", "naver-site-verification", "msvalidate.01")):
            bad.append(f"{p.relative_to(dist).as_posix()}:empty-content")
    check("기본 dist(빈 값): 인증 메타·빈 content 메타 0건", not bad, str(bad[:3]))
else:
    check("dist 존재(먼저 build.py 실행)", False)

# ================================================================= 2. 더미값 임시 빌드
orig_dist = builder.DIST
tmp = Path(tempfile.mkdtemp(prefix="092a-meta-"))
try:
    builder.DIST = tmp
    site = builder.Site(ORIGIN)
    site.config["verification"] = dict(DUMMY)
    site.validate()
    site.build_root()
    site.build_pages()
    site.build_extra()
    site.copy_static()

    root_html = (tmp / "index.html").read_text(encoding="utf-8")
    head_end = root_html.find("</head>")
    pos_meta = root_html.find(NAVER)
    pos_google = root_html.find(GOOGLE)
    pos_redirect = root_html.find("location.replace(")
    pos_script = root_html.rfind("<script>")
    check("루트 index.html: naver-site-verification 메타 정확히 1회 출력",
          root_html.count("naver-site-verification") == 1 and pos_meta != -1, f"count={root_html.count('naver-site-verification')}")
    check("루트 index.html: naver 메타가 <head> 안에 있다", 0 < pos_meta < head_end, f"meta={pos_meta} head_end={head_end}")
    check("루트 index.html: naver 메타가 언어 리디렉트 스크립트(location.replace)보다 먼저 출력",
          pos_redirect != -1 and pos_meta < pos_redirect and pos_meta < pos_script,
          f"meta={pos_meta} redirect={pos_redirect} script={pos_script}")
    check("루트 index.html: 언어 리디렉트 스크립트는 </head> 뒤(본문)에 있다", pos_redirect > head_end and pos_script > head_end)
    check("루트 index.html: google 메타도 함께, 빈 bing(msvalidate.01)은 없음",
          pos_google != -1 and pos_google < pos_redirect and "msvalidate.01" not in root_html and GOOGLE in root_html)
    check("루트 index.html: 메타 순서 google → naver (둘 다 <head> 끝, 리디렉트 앞)",
          pos_google < pos_meta < head_end)

    hub = (tmp / "ko/index.html").read_text(encoding="utf-8")
    hub_head_end = hub.find("</head>")
    check("base 템플릿 /ko/: naver·google 메타가 각 1회, <head> 안(닫기 전)에 출력",
          hub.count("naver-site-verification") == 1 and hub.count("google-site-verification") == 1
          and 0 < hub.find(NAVER) < hub_head_end and 0 < hub.find(GOOGLE) < hub_head_end
          and "msvalidate.01" not in hub, f"naver={hub.find(NAVER)} head_end={hub_head_end}")

    extra = (tmp / "codes/index.html").read_text(encoding="utf-8")
    extra_head_end = extra.find("</head>")
    check("독립 허브 /codes/: naver 메타 1회, <head> 안(닫기 전)에 출력",
          extra.count("naver-site-verification") == 1 and 0 < extra.find(NAVER) < extra_head_end,
          f"naver={extra.find(NAVER)} head_end={extra_head_end}")

    # 기존 메타가 있으면 보존 + 중복 0
    sample = '<head><meta name="naver-site-verification" content="keep-me"></head><body></body>'
    injected = site.inject_verify_tags(sample)
    check("기존 naver 메타 보존 · 중복 주입 0",
          injected.count("naver-site-verification") == 1 and "keep-me" in injected and NAVER not in injected)
    # 빈 값·공백만 있는 값은 출력하지 않음
    site.config["verification"] = {"google": "  ", "naver": "", "bing": "\t"}
    check("공백만 있는 값은 메타 0건", site.verify_tags() == "" and site.inject_verify_tags(sample) == sample)
finally:
    builder.DIST = orig_dist
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n[092-A meta order] {passed} passed · {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
