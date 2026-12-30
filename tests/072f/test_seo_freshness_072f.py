#!/usr/bin/env python3
"""072-F SEO/신선도/자동화 회귀 테스트 (dist/ 기준, 빌드 후 실행).

- sitemap 등재 128 URL 전부 JSON-LD dateModified 존재 + lastmod 와 일치
  (이전: 독립 허브·게임·가이드 목록·정책 페이지에 dateModified 자체가 없음)
- 독립 허브 14종: WebApplication dateModified + 화면 <time> 갱신일 일치
- 가이드 목록·정책 페이지: BreadcrumbList 존재
- auto_refresh: 허브 갱신일(apps.json updated) 21일 방치·미래·누락 경고,
  fingerprint 안정 키, 카테고리 라벨
- 원본 미수정: calendar/feed/my 등 extra 원본에 072-F 흔적 없음
"""
from __future__ import annotations
import importlib.util
import json
import pathlib
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
KST = timezone(timedelta(hours=9))
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


sitemap = (DIST / "sitemap.xml").read_text(encoding="utf-8")
entries = re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", sitemap)
check("sitemap urls >= 128", len(entries) >= 128)
bad = []
for loc, mod in entries:
    rel = loc.split("/", 3)[3] if loc.count("/") >= 3 else ""
    page = DIST / rel / "index.html"
    raw = page.read_text(encoding="utf-8") if page.exists() else ""
    dm = re.findall(r'"dateModified":\s*"([^"]+)"', raw)
    if not dm or dm[0][:10] != mod[:10]:
        bad.append((loc, dm[:1], mod))
check("all sitemap pages dateModified == lastmod", not bad)
if bad:
    print("  bad:", bad[:5])

apps = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
# 220-A: 허브 dateModified·화면 <time>·sitemap lastmod 는 세 곳이 같은 값이어야 하고,
# apps.json updated(선언값)보다 실제 데이터 기준일이 더 최신이면 그 날짜(patch-pipeline checked_at ·
# data checked_at/updated)를 반영한다 — 선언값 이전으로 되돌아가는 것만 금지.
hub_lastmod = {loc.rstrip("/").split("/")[-1]: mod
               for loc, mod in entries if loc.rstrip("/").count("/") == 3}
bad_hub = []
for slug, meta in sorted(apps.items()):
    raw = (DIST / slug / "index.html").read_text(encoding="utf-8")
    dm = re.findall(r'"dateModified":"([^"]+)"', raw)
    visible = re.findall(r'데이터 갱신일 <time datetime="([^"]+)">', raw)
    expected = max(meta["updated"], hub_lastmod.get(slug, meta["updated"]))
    if dm != [hub_lastmod.get(slug)] or visible != [hub_lastmod.get(slug)] \
            or hub_lastmod.get(slug, "") < meta["updated"] or expected != hub_lastmod.get(slug):
        bad_hub.append((slug, dm, visible, meta["updated"], hub_lastmod.get(slug)))
check("extra hubs dateModified + visible <time> == sitemap lastmod (>= apps.json updated)",
      not bad_hub)
if bad_hub:
    print("  bad:", bad_hub[:5])

for rel in ("ko/guides", "en/guides", "zh-hant/guides",
            "ko/about", "en/contact", "zh-hant/privacy", "ko/terms"):
    raw = (DIST / rel / "index.html").read_text(encoding="utf-8")
    check(f"{rel} BreadcrumbList + dateModified",
          '"BreadcrumbList"' in raw and '"dateModified"' in raw)

# auto_refresh 허브 갱신일 경고 (오프라인, 임시 apps.json)
spec = importlib.util.spec_from_file_location(
    "auto_refresh", ROOT / "scripts" / "auto_refresh.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
now = datetime(2026, 12, 22, 6, 0, tzinfo=KST)
with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp) / "apps.json"
    path.write_text(json.dumps({"apps": {
        "fresh": {"updated": "2026-12-20"},
        "stale": {"updated": "2026-11-01"},
        "future": {"updated": "2027-01-01"},
        "missing": {},
    }}), encoding="utf-8")
    warns = mod.hub_updated_warnings(now, path)
    keys = {w["key"] for w in warns}
    check("hub-updated stale/future/missing only",
          keys == {"hub-updated:stale:2026-11-01",
                   "hub-updated:future:future:2027-01-01",
                   "hub-updated:missing:missing"})
    check("hub-updated category + label",
          all(w["category"] == "hub-updated" for w in warns)
          and mod.CATEGORY_LABELS.get("hub-updated"))
    check("hub-updated fingerprint stable",
          mod.fingerprint(warns) == mod.fingerprint(list(reversed(warns))))
    # 실제 데이터(현재 날짜 기준): 갱신일이 미래이거나 누락된 허브가 없어야 함
    # (오래된 허브의 stale 경고는 데이터 노후에 따라 정상 발생하므로 제외)
    today = datetime.now(KST)
    check("real apps.json no future/missing hub-updated warning today",
          all(w["key"].split(":")[2] not in ("missing", "future")
              for w in mod.hub_updated_warnings(today)))

for slug in ("calendar", "feed", "my", "lol", "codes"):
    src = (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")
    check(f"extra/{slug} source untouched by 072-F", "072-F" not in src)

print(f"\n{len(fails)} failures" if fails else "\nall pass")
sys.exit(1 if fails else 0)
