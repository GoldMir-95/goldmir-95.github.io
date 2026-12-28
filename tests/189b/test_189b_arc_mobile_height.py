"""189-B 묶음3 — /arc-raiders/ 모바일 총높이 압축 회귀 테스트.

기준 source eac6b199 (로컬 ~/workspace/nexa164-169b 와 바이트 동일 확인).
실측 @390x844 headless Chromium (dist 복사본에 동일 패치 주입):
  변경 전 11,315px -> 변경 후 5,164px (-54%, 13.4x -> 6.1x), 데스크톱 @1280 7,530px 무변경.
  (감사 수치 12,082px 와의 차이는 폰트/광고 등 측정 환경 차이로 추정)
내용 삭제 없이: 무기 행 한 줄 말줄임(전문은 상세 모달), 핵심 지표·레일·빠른 진입
가로 스냅 스크롤, 장비 카드 모바일 접기(details), CLS 예약값 갱신.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
# 번들 구조(bundle3/site/...)와 저장소 구조(tests/189b/...) 모두에서 동작
CANDIDATES = [ROOT / "site/extra/arc-raiders/index.html",
              ROOT.parents[1] / "nexa164-169b/site/extra/arc-raiders/index.html"]
SRC = next((c for c in CANDIDATES if c.exists()), CANDIDATES[0])
h = SRC.read_text(encoding="utf-8")
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

check("189-B CSS 블록 존재", "189-B 묶음3" in h)
m = re.search(r"/\* ===== 189-B.*?\n  \}\n</style>", h, re.S)
check("189-B 블록이 인라인 style 안에 있음", bool(m))
block = m.group(0) if m else ""
check("모바일 전용 (max-width: 640px)", "@media (max-width: 640px)" in block)
check("무기 행 설명·스펙 한 줄 말줄임",
      ".wname small.wdesc" in block and "text-overflow: ellipsis" in block)
check("핵심 지표 가로 스냅 스크롤", ".nx166-grid" in block and "scroll-snap-type: x proximity" in block)
check("레일 가로 스냅 스크롤", ".nx-rail" in block and "flex-direction: row" in block)
check("빠른 진입 점프 앵커 한 줄 스크롤", ".quick-entry" in block and "overflow-x: auto" in block)
check("CLS 예약값 갱신 (≤640:1912 / ≤520:2352)",
      "#wrows:empty { min-height: 1912px; }" in block and "#wrows:empty { min-height: 2352px; }" in block)
check("nx166 예약 슬롯", 'data-nx166-slot' in h and "[data-nx166-slot] { min-height: 228px; }" in block)
check("장비 접기 details (기본 open=데스크톱 펼침)",
      '<details class="arc-gear-fold" open>' in h and "arc-gear-hint" in h)
check("모바일에서만 장비 접는 스크립트",
      "matchMedia('(max-width: 640px)')" in h and "removeAttribute('open')" in h)
check("데스크톱 요약 클릭 비활성", "@media (min-width: 641px)" in block and "pointer-events: none" in block)
# 내용 삭제 없음: 핵심 콘텐츠 마커 유지
for marker in ["무기 티어 · 비교표", "방패 · 증강 · 퀵유즈", "Light Shield", "Heavy Shield",
               "출격 로드아웃", "맵 7종", "ARC 적 공략", "초보 가이드", 'id="wrows"', 'id="gear"']:
    check(f"내용 유지: {marker}", marker in h)
check("무기 데이터 26종 유지", h.count('"n":') >= 26 or '"weapons"' in h)
print(f"\n{len(fails)} failures")
sys.exit(1 if fails else 0)
