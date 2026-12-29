"""209-B: apple-touch / PWA / OG / SVG faces match the TIERQ tile."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "site" / "static" / "img"

def test_icon_specs():
    for name, size in (("apple-touch-icon.png", (180, 180)),
                       ("icon-192.png", (192, 192)),
                       ("icon-512.png", (512, 512)),
                       ("icon-maskable-512.png", (512, 512)),
                       ("og-default.png", (1200, 630))):
        with Image.open(IMG / name) as im:
            assert im.size == size, (name, im.size)

def test_apple_touch_opaque_and_tile_colors():
    with Image.open(IMG / "apple-touch-icon.png") as im:
        assert im.mode == "RGB"  # iOS composites transparency on black
        px = im.convert("RGB")
        # tile gradient corners: cyan-ish top-left, violet-ish bottom-right
        assert px.getpixel((34, 20))[2] > 180
        assert px.getpixel((150, 160))[0] > 100

def test_svg_faces_tierq():
    for name in ("favicon.svg", "nexa-mark.svg"):
        text = (IMG / name).read_text(encoding="utf-8")
        assert 'aria-label="TIERQ"' in text and "<title>TIERQ</title>" in text
        assert "NEXA" not in text
        assert "#22D3EE" in text and "#8B5CF6" in text

def test_regen_script_covers_faces():
    script = (ROOT / "tests/208b/make_tierq_logo.py").read_text(encoding="utf-8")
    for token in ("apple-touch-icon", "icon-maskable-512", "og-default",
                  "favicon.svg", "nexa-mark.svg"):
        assert token in script

def test_ananta_hub_has_icon_link():
    # unify_brand_assets only replaces an existing favicon.svg link;
    # ananta had none, so its head shipped without favicon/apple-touch.
    html = (ROOT / "site/extra/ananta/index.html").read_text(encoding="utf-8")
    assert 'rel="icon" href="{{BASE}}/assets/img/favicon.svg"' in html
