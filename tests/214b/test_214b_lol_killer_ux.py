#!/usr/bin/env python3
"""214-B: LoL 초성 검색 통일·3택 1순위 배지·nexa 본문 문구·보정치 색 정합."""
import re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
tp = (ROOT/"site/static/js/tool-pages.js").read_text(encoding="utf-8")
css = (ROOT/"site/static/css/tool-pages.css").read_text(encoding="utf-8")
lol = (ROOT/"site/extra/lol/index.html").read_text(encoding="utf-8")
fails=[]
def ck(n,c):
    print(("PASS " if c else "FAIL ")+n)
    if not c: fails.append(n)

ck("choseong helper", "function lolChoseong" in tp and "function lolSearchHit" in tp)
ck("filter uses choseong", "lolSearchHit" in tp.split("function lolFilterAugments")[1][:1200])
ck("quick search injected", "data-tc-lol-quick" in tp or "빠른 검색" in tp)
ck("1순위 배지", "1순위 강력 추천" in tp)
ck("미집계 정직 표기", "집계 데이터 없음(기본 등급 참고)" in tp)
ck("확장 로더 전역 계약", "__TIERQ_LOL_AUGMENTS__" in tp)
ck("fetch는 src 있을 때만", "augmentsSrc" in tp)
ck("결과 CLS 예약", "data-tc-lol-result" in css and "min-height" in css)
ck("보정 정보 없음 표기", "보정 정보 없음" in lol)
ck("표본 배지 헬퍼", "b214SampleBadge" in lol and "표본 적음" in lol)

# 본문 nexa: 노출 0 (script/style 제거)
for rel in ["site/extra/my/index.html","site/extra/feed/index.html","site/extra/codes/index.html","site/extra/silver-palace/index.html","site/templates/coupon-page.html"]:
    html=(ROOT/rel).read_text(encoding="utf-8")
    body=re.sub(r"<(script|style)[\s\S]*?</\1>","",html)
    ck(f"본문 nexa: 0 {rel}", "nexa:" not in body)
# 키 자체는 보존
ck("localStorage 키 보존", '"nexa:favs:v1"' in (ROOT/"site/extra/my/index.html").read_text(encoding="utf-8"))

# node: 초성 필터 실동작 (tool-pages 순수 함수 추출 불가 시 정적만)
js = tp.split("/* ------------------------------------------- 099-C")[0]
# 브라우저 전역 의존 제거가 어려우면 099c 테스트로 대체
out=subprocess.run(["node","tests/099c/tool-pages.test.js"],cwd=ROOT,capture_output=True,text=True)
ck("099c tool-pages 테스트", out.returncode==0)
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
