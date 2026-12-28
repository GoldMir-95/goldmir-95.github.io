#!/usr/bin/env python3
"""191-B 묶음1 미출시 빈 방 정리 — 정적 검증 (빌드 후 실행).

upcoming 허브(dednet·palworld-mobile)에서 실데이터 없는 자리표시를 제거:
- '출시 후 열릴 도구' 준비 중 카드 섹션 0
- '아직 모르는 것' 미확인 목록 섹션 0
- 안내 문구의 미래 도구 약속 0, 카드 요약 '공식 DB 준비 중' 0
- 실콘텐츠(확인된 것·타임라인·사실/출처·공식 링크)는 유지
"""
from __future__ import annotations
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
passed = failed = 0

def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1; print(f"PASS {name}")
    else:
        failed += 1; print(f"FAIL {name} {detail}")

def text_of(p: Path) -> str:
    h = p.read_text(encoding="utf-8")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))

BANNED = ["준비 중", "미확인", "출시 후 열릴 도구", "아직 모르는 것",
          "공식 DB 준비 중", "데이터가 공개되는 대로 열립니다",
          "Tools opening at launch", "Still unknown", "database in preparation",
          "上市後開放", "仍未確定", "資料庫籌備中"]
KEEP = {"ko": ["지금까지 확인된 것", "공개·테스트 타임라인", "확인된 사실과 출처", "공식 링크"],
        "en": ["What we know so far", "Confirmed facts and sources"],
        "zh-hant": ["目前已知", "確認事實與來源"]}

for lang in ["ko", "en", "zh-hant"]:
    for slug in ["dednet", "palworld-mobile"]:
        p = ROOT / "dist" / lang / slug / "index.html"
        check(f"{lang}/{slug} exists", p.exists())
        if not p.exists():
            continue
        txt, html = text_of(p), p.read_text(encoding="utf-8")
        for b in BANNED:
            check(f"{lang}/{slug} no '{b}'", b not in txt)
        check(f"{lang}/{slug} no is-planned", "is-planned" not in html)
        check(f"{lang}/{slug} no question-list", "question-list" not in html)
        for k in KEEP[lang]:
            check(f"{lang}/{slug} keeps '{k}'", k in txt)

# 홈 카드·검색 인덱스에도 빈 방 표기 없음
for lang in ["ko", "en", "zh-hant"]:
    txt = text_of(ROOT / "dist" / lang / "index.html")
    for b in ["공식 DB 준비 중", "database in preparation", "資料庫籌備中"]:
        check(f"home {lang} no '{b}'", b not in txt)
search = (ROOT / "dist/assets/data/search.json").read_text(encoding="utf-8")
check("search.json no 공식 DB 준비 중", "공식 DB 준비 중" not in search)

# 소스 가드: 죽은 i18n 키·섹션 코드 재도입 방지
build = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
check("build.py no upcoming.modules", "upcoming.modules" not in build)
check("build.py no upcoming.questions", "upcoming.questions" not in build)
i18n = (ROOT / "data/i18n.json").read_text(encoding="utf-8")
check("i18n no upcoming.modules", "upcoming.modules" not in i18n)
check("i18n no upcoming.questions", "upcoming.questions" not in i18n)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
