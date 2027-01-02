"""258-B DS v2 전사 확산 가드: 토큰·악센트·CLS 안전 규칙·AdSense 클린."""
import pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
CSS = (ROOT / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")
HUBS = ["lol", "arc-raiders", "maplestory", "wuwa", "codes", "tft",
        "genshin", "starrail", "pokemon", "silver-palace", "sts2", "ananta"]


def test_accent_per_game():
    for g in HUBS:
        assert f'html[data-nxs-game="{g}"]' in CSS, g
    for g in HUBS:  # 라이트 쌍 누락 금지 (tft 1.53:1 회귀 방지)
        assert f'html[data-theme="light"][data-nxs-game="{g}"]' in CSS, g


def test_cls_safe_no_layout_props_in_spread_block():
    block = CSS.split("258-B Design System v2", 1)[1]
    # 치수를 바꾸는 선언 금지 (CLS 0 유지): width/height/margin/padding/font-size
    assert not re.search(r"(?<![-\w])(width|height|margin|padding|font-size)\s*:", block)


def test_tabular_and_hairline_and_motion():
    block = CSS.split("258-B Design System v2", 1)[1]
    assert "tabular-nums" in block and "inset 0 0 0 1px var(--nx2-hairline)" in block
    assert "prefers-reduced-motion" in block and "150ms" in block


def test_hubs_load_chrome_and_no_adsense():
    for g in HUBS:
        html = (ROOT / f"site/extra/{g}/index.html").read_text(encoding="utf-8")
        assert "nexa-chrome.css" in html, g
        assert "adsbygoogle" not in html and "pagead2" not in html, g


def test_home_card_accent_inheritance_and_no_panel_box():
    block = CSS.split("258-B Design System v2", 1)[1]
    assert ".nh-card[data-slug]" in block and "--nx2-accent: var(--nh-accent" in block
    assert "--nx2-glow: color-mix" in block  # glow 재바인딩 누락 방지
    assert 'body[data-page="hub"] .nh-card[data-slug]:hover' in block
    assert ".nh-card[data-slug=\"" not in block  # slug 열거 금지 (단일 출처)
    assert not re.search(r"(?m)^\.nx-panel[,{ ]", block)  # 탭 래퍼 이중 박스 방지
    assert "var(--nx-shadow-card" in block  # 기존 카드 그림자 보존
    assert '[class*="-chip"]' not in block and '[class*="count"]' not in block


def test_coupon_empty_sections_and_short_notes():
    gi = (ROOT / "site/extra/genshin/index.html").read_text(encoding="utf-8")
    assert "해당 코드가 없습니다" not in gi and "confEl.hidden" in gi
    assert gi.count("shortNote252") >= 3
    for hub in ("starrail", "wuwa"):
        html = (ROOT / f"site/extra/{hub}/index.html").read_text(encoding="utf-8")
        assert 'id="code-soft-label"' in html and "softLabel.hidden" in html, hub
    wu = (ROOT / "site/extra/wuwa/index.html").read_text(encoding="utf-8")
    assert wu.count("shortNote252") >= 4


def test_privacy_no_adsense_wording():
    pages = (ROOT / "data/pages.json").read_text(encoding="utf-8")
    assert "AdSense를 사용할 예정" not in pages and "intended provider" not in pages
    assert "광고를 게재하지 않습니다" in pages


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(ROOT / "site/static/js/tierq-211b-tft.js")], check=True)
    print("258b OK")


if __name__ == "__main__":
    sys.exit(main())
