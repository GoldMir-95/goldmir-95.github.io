"""Run with python tests/verify_tft_items.py."""
import json
from pathlib import Path

page = (Path(__file__).resolve().parents[1] / "site/extra/tft/index.html").read_text(encoding="utf-8")
data = json.loads(page.split('<script id="tft-data" type="application/json">')[1].split("</script>")[0])
icons, _ = json.JSONDecoder().raw_decode(page.split("var itemImages = ")[1])
names = {x["n"] for x in data["components"] + data["items"]}
assert names == set(icons) and len(set(icons.values())) == len(names) == 44
assert "지금 패치" not in page and "next" not in data["patch"]
assert "/game-updates/" in page
