#!/usr/bin/env python3
"""235-B Queue1-B: /sts2/·/starrail/ CLS 청산 회귀 테스트.

232-C 감사: /sts2/ 1280 간헐 0.0671(FIGURE.st-hero-shot), /starrail/ 1280 0.0552
(DIV.d69-check). 원인은 JS 주입 전 빈 슬롯·정적 문구와 JS 문구의 크기 차이.
예약값은 로컬 실측 최종 크기와 같아야 한다(빈 공간 과다 금지):
- sts2 #hero-chars 198px(행 95×2+gap 8, 1280·390 동일), .st-chips 96/46px
- starrail .d69-check 열 폭 고정(align-self:stretch, 372px), #phase-dday 19px,
  #hero-faces 44px, 히어로 코드 버튼·체크 문구는 정적 HTML = JS 최종 상태
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STS2 = (ROOT / "site/extra/sts2/index.html").read_text(encoding="utf-8")
SR = (ROOT / "site/extra/starrail/index.html").read_text(encoding="utf-8")
passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {extra}")


# --- sts2: 빈 슬롯 예약 = 최종 높이 ---
check("sts2 hero-chars reserved 198px",
      re.search(r"\.e70-hero-chars \{[^}]*min-height: 198px", STS2) is not None)
check("sts2 chips reserved 96px desktop",
      re.search(r"\.st-chips \{ min-height: 96px; \}", STS2) is not None)
check("sts2 chips reserved 46px mobile",
      re.search(r"@media \(max-width: 900px\) \{ \.st-chips \{ min-height: 46px; \} \}",
                STS2) is not None)

# --- starrail: 폭 고정 + 빈 슬롯 예약 ---
check("starrail d69-check stretch (width fixed to column)",
      re.search(r"\.d69-check \{ align-self: stretch;", SR) is not None)
check("starrail dday reserved 19px",
      re.search(r"\.d71-dday \{[^}]*min-height: 19px", SR) is not None)
check("starrail hero-faces reserved 44px",
      re.search(r"\.sr-hero-faces \{[^}]*min-height: 44px", SR) is not None)

# --- starrail: 정적 HTML = JS 최종 상태 (첫 페인트 = 주입 후) ---
# 252-B: SSOT 활성(공식 확인) 첫 3개·개수와 정적 HTML 이 같아야 한다.
codes = ["STARRAILZZZERO", "STARRAILGIFT", "OMEGA", "CREATIONNYMPH", "FAREWELL", "IFYOUAREREADINGTHIS"]
static_hero = re.findall(r'class="sr-hero-code" onclick="copyCode\(\'([A-Z0-9]+)\'\)"', SR)
check("starrail static hero codes == SSOT active first 3",
      static_hero == codes[:3], f"static={static_hero} active={codes[:3]}")
m = re.search(r'id="quick-code-count">(\d+)<', SR)
check("starrail static quick-code-count == SSOT active length",
      m is not None and int(m.group(1)) == len(codes),
      f"static={m.group(1) if m else None} active={len(codes)}")
check("starrail static dday text prefilled",
      re.search(r'id="phase-dday"[^>]*>4\.8 개막 · 엘렌·아스트라 야오 합류<', SR) is not None)
# JS "open" 단계 체크 문구와 정적 문구가 같아야 카드 높이가 안 바뀐다
open_checks = SR.split('sub2: "open"', 1)[1].split("checks: {", 1)[1].split("} };", 1)[0]
for key in ("power", "mail", "code", "party"):
    js = re.search(rf'{key}: \["([^"]+)", "([^"]+)"\]', open_checks)
    html_t = re.search(rf'id="check-{key}-t">([^<]+)<', SR)
    html_s = re.search(rf'id="check-{key}-s">([^<]+)<', SR)
    check(f"starrail static check-{key} == JS open phase",
          bool(js and html_t and html_s)
          and html_t.group(1) == js.group(1) and html_s.group(1) == js.group(2),
          f"js={js.groups() if js else None} "
          f"html={(html_t.group(1), html_s.group(1)) if html_t and html_s else None}")

print(f"\n{passed} passed, {failed} failed")


def test_sts2_starrail_cls_reserve():
    assert failed == 0


if __name__ == "__main__":
    raise SystemExit(1 if failed else 0)
