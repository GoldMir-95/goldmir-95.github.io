#!/usr/bin/env python3
"""115-B 실버 팰리스 가림막·3줄 답변 복사·진행률 UX 회귀."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
t = (ROOT/"site/extra/silver-palace/index.html").read_text()
fails=[]
def check(n,ok):
    print(("PASS " if ok else "FAIL ")+n)
    if not ok: fails.append(n)
check("스포일러 aria-pressed", 'aria-pressed="' in t and "toggleSpoiler" in t)
check("스포일러 상태 유지(sp_spoiler)", 'localStorage.getItem("sp_spoiler")' in t and 'setItem("sp_spoiler"' in t)
check("가림 콘텐츠 aria-hidden", t.count('aria-hidden="true"') >= 2 and "spoilerShield ?" in t)
check("blur pointer-events 차단", ".blur { filter: blur(6px); user-select: none; pointer-events: none; }" in t)
check("3줄 답변 복사 라벨", "3줄 답변 복사" in t and 'aria-label="커뮤니티 3줄 답변 복사"' in t)
check("답변 3줄 구성(다음행동/위치/바로보기)", all(s in t for s in ["▶ 다음 행동:","▶ 위치:","▶ 바로보기:"]))
check("copyText 폴백·실패 안내", "execCommand" in t and "복사 실패" in t)
check("진행률 progressbar", 'role="progressbar"' in t and "aria-valuenow" in t)
check("체크리스트 터치 44px", ".step-item {" in t and "min-height: 44px" in t)
check("상세 버튼 터치 44px", ".detail-panel .btn { min-height: 44px; }" in t)
check("reduced-motion 진행바", "prefers-reduced-motion: reduce" in t)
print(f"\n[115-B] {'FAIL '+str(len(fails)) if fails else 'all passed'}")
sys.exit(1 if fails else 0)
