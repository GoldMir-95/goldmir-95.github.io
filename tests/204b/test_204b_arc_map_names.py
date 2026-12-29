#!/usr/bin/env python3
"""204-B 묶음 B: ARC Raiders 맵 공식 한글명 5건 허브 반영 회귀 테스트.

실행: python3 tests/204b/test_204b_arc_map_names.py
202-A 검수 결과 공식명:
  묻힌 도시→파묻힌 도시, 스페이스포트→우주기지, 푸른 관문→블루 게이트,
  리븐 타이즈→갈라진 물결, 펜돌라 패스→펜돌라 고개.
구명칭은 검색 별칭으로도 남기지 않는다(맵 검색 별칭 메커니즘 없음).
주의: '파묻힌 도시'가 '묻힌 도시'를 부분 문자열로 포함하므로
구명칭 잔존 검사는 앞 글자가 '파'가 아닌 경우만 센다.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "site/extra/arc-raiders/index.html"

# (영문명, 구명칭, 공식명)
MAPS = [
    ("Buried City", "묻힌 도시", "파묻힌 도시"),
    ("Spaceport", "스페이스포트", "우주기지"),
    ("The Blue Gate", "푸른 관문", "블루 게이트"),
    ("Riven Tides", "리븐 타이즈", "갈라진 물결"),
    ("Pendola Pass", "펜돌라 패스", "펜돌라 고개"),
]

fails = []


def chk(cond, msg):
    print(("OK " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


s = HTML.read_text(encoding="utf-8")

for en, old, new in MAPS:
    # maps 데이터의 ko 표시명이 공식명인지
    chk(f'"n":"{en}"' in s, f"{en} 맵 항목 존재")
    m = re.search(r'"n":"' + re.escape(en) + r'"[^}]*?"ko":"([^"]*)"', s)
    chk(m is not None and m.group(1) == new,
        f"{en} ko 표시명 == {new} (실제: {m.group(1) if m else None})")
    # 구명칭 잔존 0 (별칭 포함 전부). '파묻힌' 내부 부분일치는 제외.
    hits = re.findall(r"(?<!파)" + re.escape(old), s)
    chk(len(hits) == 0, f"구명칭 '{old}' 잔존 0 (실제 {len(hits)})")
    # 공식명이 본문 어딘가에 최소 1회
    chk(new in s, f"공식명 '{new}' 존재")

# 본문 언급도 공식명인지 (가이드/팁 문장)
for frag in ["펜돌라 고개는 곤돌라뿐입니다", "펜돌라 고개 전용",
             "갈라진 물결에서는 제거", "펜돌라 고개는 곤돌라"]:
    chk(frag in s, f"본문 표기 '{frag}'")

print(f"\n{'PASS' if not fails else 'FAIL'}: {len(fails)}건 실패")
sys.exit(1 if fails else 0)
