#!/usr/bin/env python3
"""M1-F 명조: 쿠폰 화면·파티 공유·필터/이미지·기준일 정적 검증."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
s = (ROOT/"site/extra/wuwa/index.html").read_text(encoding="utf-8")
icons = (ROOT/"site/static/js/wuwa-icons.js").read_text(encoding="utf-8")
fails=[]
def check(name, cond):
    print(("PASS " if cond else "FAIL ")+name)
    if not cond: fails.append(name)

# 21 쿠폰: 요약·단계·만료 접기·note 표시, 독립 페이지 파일 없음
check("code summary", 'id="code-summary"' in s and "확인일 <b>2026-12-21</b>" in s)
check("code steps", 'class="m1f-steps"' in s and "기타 설정 → 교환 코드" in s)
check("expired collapsed", '<details class="m1f-expired">' in s)
check("active note rendered", "c.note" in s.split("function renderCodes")[1].split("window.copyCode")[0])
check("no independent codes page", not (ROOT/"site/extra/wuwa/codes").exists())

# 22 공유: 결과 공유·메모 제외·미리보기 비저장
check("share button", 'onclick="shareParty()"' in s and "navigator.share" in s)
share = s.split("function partyShareText")[1].split("window.copyParty")[0]
check("share excludes memo/owned", "wu_memo" not in share and "owned" not in share)
check("preview guard", "if (sharedPreview) return true;" in s)
init = s.split("function initQuick065")[1].split("function boot")[0]
check("link load does not save", "saveParty()" not in init and "sharedPreview = true" in init)
check("save/dismiss explicit", "saveSharedParty" in s and "dismissSharedParty" in s)

# 23 이미지/필터: 방랑자 공유 아이콘, 로스터 전원 아이콘 매핑 가능, 0건 칩 비활성
check("rover icon mapping", 'icons["rover-spectro"]' in s)
keys = set(re.findall(r'^"([^"]+)":', icons, re.M))
ids = re.findall(r'\{ id: "([^"]+)"', s)
check("all roster icon-mappable", all(i in keys or i.startswith("rover-") for i in ids) and "rover-spectro" in keys)
check("zero facet disabled", s.count("disabled = n === 0") == 1 and "disabled = wn === 0" in s)

# 24 기준일: 공식 대조일·3.8 티어 명시·근거 없는 천장 수치 제거·환산 표기
check("basis line", "4.0 공식 업데이트 내용 2026-12-24 대조" in s and "티어·도감은 3.8 기준" in s)
check("no unverified pity number", "천장(80회)" not in s)
check("derived date labelled", "4주 주기 환산" in s)
check("official update link", "store.steampowered.com/news/app/3513350/view/690901838557349891" in s)

print(f"\n{15-len(fails)}/15 passed" if not fails else f"\nFAILED: {fails}")
sys.exit(1 if fails else 0)
