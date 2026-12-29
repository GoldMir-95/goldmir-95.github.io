"""209-B(C): 5대 주력 허브 복사 피드백(토스트/복사 완료 표시) 일관성.

점검 결과(기준 origin/source 3d03d28):
- 실버: 3줄 답변 복사는 토스트(2.6초)만, 쿠폰은 chrome flash(✓ 1.5초)만.
- LoL: 결과 요약 복사는 note 영구 + 토스트(2.4초), 버튼 완료 표시 없음. 쿠폰 없음.
- TFT: 한 판 메모 복사는 라벨 영구 변경, 토스트 없음, 실패도 성공 표시. 쿠폰 없음.
- ARC: 비교/로드아웃 복사는 상태+토스트(4.2초), 버튼 표시 없음.
  상세 링크는 라벨 영구 변경. 쿠폰 없음.
- 포켓몬: 코드(선물) 복사는 토스트(2.2초)만, 파티/세팅/링크는 라벨 영구 변경.

수정: 허브 인라인 HTML은 건드리지 않고 공용 chrome.js flash
(‘✓ 복사됨’ 1.5초 + aria-live + 원래 라벨 복원)의 대상을 위 버튼들로 확장하고,
nexa-chrome.css is-copied 색을 같은 범위에 적용한다.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHROME_JS = (ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")
CHROME_CSS = (ROOT / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")

# chrome.js COPY_SELECTOR 에 있어야 하는 토큰 (쿠폰 기존 + 209-B 확장)
SELECTOR_TOKENS = [
    # 기존 쿠폰/리딤
    "button.coupon-code", "[data-coupon-copy]", ".sp-redeem", "[data-coupon-redeem]",
    # 실버 3줄 답변 + CopyButton 공통(실버 조합/목록/내용, LoL 결과 링크/요약, 포켓몬 코드)
    '[data-component=\\"CopyButton\\"]', '[aria-label=\\"커뮤니티 3줄 답변 복사\\"]',
    # LoL 빌드/룬/링크 요약 + 솔로 링크 + 제보 내용
    "[data-copy-link]", "[data-copy-build]", "[data-copy-rune]", "[data-lsx-share]",
    'button[onclick^=\\"copyReport(\\"]',
    # TFT 링크/메모
    "#dg-copy", "#b070-memo", 'button[onclick^=\\"m1aShare\\"]',
    # ARC 비교/로드아웃/공유/상세 링크
    "#cmp-copy", "#plan-share", "#m-link", 'button[onclick^=\\"copyPlan(\\"]',
    # 포켓몬 파티/공유/상세/세팅
    "#party-copy", "#party-share", "#party-share-text", "#detail-link", ".build-copy",
    # 공용 생성 칩(쿠폰/덱/제보문)
    ".nx138-coupon", ".nx140-share-copy", ".nx138-sheet-copy", ".nx144-copy",
]

HUBS = ["silver-palace", "lol", "tft", "arc-raiders", "pokemon"]


def test_copy_selector_covers_five_hubs():
    for token in SELECTOR_TOKENS:
        assert token in CHROME_JS, token


def test_flash_is_uniform_1500_and_announced():
    assert 'label.textContent = "✓ 복사됨"' in CHROME_JS
    assert "}, 1500);" in CHROME_JS
    assert 'copyLive.setAttribute("aria-live", "polite")' in CHROME_JS
    # 원래 라벨 복원 (영구 ‘복사됨’ 잔존 방지)
    assert "label.textContent = label._nxCopyOrig" in CHROME_JS


def test_flash_does_not_destroy_child_markup():
    # 아이콘 등 자식 요소가 있는 버튼은 textContent 교체로 마크업을 지우지 않음
    assert "!(node.children && node.children.length)" in CHROME_JS


def test_is_copied_css_covers_same_scope():
    for token in ('[data-component="CopyButton"]',
                  '[aria-label="커뮤니티 3줄 답변 복사"]',
                  "[data-copy-build]", "#b070-memo", "#cmp-copy",
                  "#party-copy", ".build-copy", ".nx138-coupon"):
        assert token in CHROME_CSS, token
    assert ".is-copied" in CHROME_CSS


def _button_tags(html):
    return re.findall(r"<button\b[^>]*>", html)


def test_every_hub_copy_button_matches_a_selector_token():
    """5허브에서 라벨에 ‘복사’가 들어간 버튼은 공용 flash 대상이어야 한다."""
    # 토큰 → 버튼 태그 문자열에서 확인할 부분 문자열
    matchers = [
        'data-component="CopyButton"', 'aria-label="커뮤니티 3줄 답변 복사"',
        "data-copy-link", "data-copy-build", "data-copy-rune", "data-lsx-share",
        'onclick="copyReport(', 'id="dg-copy"', 'id="b070-memo"',
        'onclick="m1aShare', 'id="cmp-copy"', 'id="plan-share"', 'id="m-link"',
        'onclick="copyPlan(', 'id="party-copy"', 'id="party-share"',
        'id="party-share-text"', 'id="detail-link"', 'class="build-copy"',
        "data-coupon-copy", "coupon-code",
    ]
    for hub in HUBS:
        html = (ROOT / f"site/extra/{hub}/index.html").read_text(encoding="utf-8")
        for m in re.finditer(r"(<button\b[^>]*>)([^<]{0,40})", html):
            tag, label = m.group(1), m.group(2)
            if "복사" not in label:
                continue
            assert any(tok in tag for tok in matchers), (hub, tag, label)
