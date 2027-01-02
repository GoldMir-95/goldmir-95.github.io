"""258-B DS v2 전사 확산 가드: 토큰·악센트·CLS 안전 규칙·AdSense 클린."""
import pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
CSS = (ROOT / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")
HUBS = ["lol", "arc-raiders", "maplestory", "wuwa", "codes", "tft"]


def test_accent_per_game():
    for g in HUBS:
        assert f'html[data-nxs-game="{g}"]' in CSS, g
    for g in HUBS:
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


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(ROOT / "site/static/js/tierq-211b-tft.js")], check=True)
    print("258b OK")


if __name__ == "__main__":
    sys.exit(main())
