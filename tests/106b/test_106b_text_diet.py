#!/usr/bin/env python3
"""106-B 텍스트 다이어트 회귀 — 가이드 카드 제목 상한(data/guides → dist)."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
fails = []


def check(name, ok, detail=""):
    print(("OK " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))
    if not ok:
        fails.append(name)


# 1) 원본 JSON: 세 언어 제목 상한 + 부제/버전 꼬리 제거
LIMITS = {"ko": 20, "en": 42, "zh-Hant": 17}
guides = sorted((ROOT / "data" / "guides").glob("*.json"))
check("guides >= 25", len(guides) >= 25, f"{len(guides)}종")
for path in guides:
    d = json.loads(path.read_text(encoding="utf-8"))
    t = d["title"]
    for lang, cap in LIMITS.items():
        v = t.get(lang, "")
        check(f"{path.stem} {lang} <= {cap}", 0 < len(v) <= cap, f"{len(v)}자: {v}")
        check(f"{path.stem} {lang} no tail", " — " not in v and "(1.0" not in v and "（1.0" not in v, v)

# 2) 홈(ko/en/zh) 최신 가이드 카드 제목이 모두 기준 내 1줄급인지
for code, lang in (("ko", "ko"), ("en", "en"), ("zh-hant", "zh-Hant")):
    h = (ROOT / "dist" / code / "index.html").read_text(encoding="utf-8")
    titles = [re.sub(r"<[^>]+>", "", m) for m in re.findall(r'<span class="nh-guide-title">(.*?)</span>', h)]
    titles = [t.replace("&amp;", "&").strip() for t in titles]
    check(f"home {code} guide cards == 4", len(titles) == 4, f"{len(titles)}개")
    for t in titles:
        check(f"home {code} title <= {LIMITS[lang]}", len(t) <= LIMITS[lang], f"{len(t)}자: {t}")

# 3) 가이드 페이지 H1도 짧은 제목 그대로인지(대표 1편)
g = (ROOT / "dist" / "ko" / "guides" / "silver-palace-weapons-implements-guide" / "index.html").read_text(encoding="utf-8")
check("guide H1 short", "<h1>실버 팰리스 무기·임플리먼트 우선순위</h1>" in g)

if fails:
    print(f"{len(fails)} failed")
    sys.exit(1)
print("106-B text diet OK")
