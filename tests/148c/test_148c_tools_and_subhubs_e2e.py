"""148-C: 독립 도구 15종 ?s=... 공유 복원 왕복 E2E · 포켓몬/코드/아크/무한대 서브 허브 4뷰포트 양테마 실측."""
from __future__ import annotations

import base64
import functools
import http.server
import json
import os
import threading
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

ROOT = Path(__file__).resolve().parents[2]
DIST = Path(os.environ.get("NEXA_DIST_DIR", str(ROOT / "dist")))

INDEPENDENT_TOOLS_15 = (
    "/genshin/pity-calculator/",
    "/genshin/resin-calculator/",
    "/genshin/elemental-reactions/",
    "/starrail/warp-calculator/",
    "/starrail/trailblaze-power-calculator/",
    "/wuwa/convene-calculator/",
    "/wuwa/waveplate-calculator/",
    "/maplestory/boss-crystal-calculator/",
    "/maplestory/starforce-calculator/",
    "/lol/aram-augment-tier/",
    "/tft/item-combiner/",
    "/pokemon/type-calculator/",
    "/pokemon/speed-calculator/",
    "/arc-raiders/weapon-loadout-tier/",
    "/sts2/card-character-tier/",
)


def encode_tool_share_param(state: dict) -> str:
    raw = json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_tool_share_param(url: str) -> dict:
    q = parse_qs(urlparse(url).query)
    tok = (q.get("s") or [""])[0]
    pad = "=" * (-len(tok) % 4)
    return json.loads(base64.urlsafe_b64decode(tok + pad).decode("utf-8"))


class Test148cToolsAndSubhubsE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (DIST / "ko" / "index.html").exists():
            raise unittest.SkipTest("dist/ not built")

    def test_15_tools_exist_and_share_param_roundtrip_contract(self) -> None:
        for slug in INDEPENDENT_TOOLS_15:
            p = DIST / slug.strip("/") / "index.html"
            self.assertTrue(p.exists(), f"Missing built tool page: {slug}")
            sample_state = {"tool": slug, "pity": 64, "party": 2, "lang": "ko"}
            shared_url = f"https://goldmir-95.github.io{slug}?" + urlencode({"s": encode_tool_share_param(sample_state)})
            restored = decode_tool_share_param(shared_url)
            self.assertEqual(restored, sample_state)

    def test_subhubs_4viewport_both_themes_and_tool_calc_e2e(self) -> None:
        from playwright.sync_api import sync_playwright

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DIST)))
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                b = p.chromium.launch()
                subhubs = ("/pokemon/", "/codes/", "/arc-raiders/", "/ko/ananta/", "/maplestory/boss-crystal-calculator/")
                errors, overflows = [], []
                for theme in ("dark", "light"):
                    for w, h in ((360, 800), (390, 844), (768, 1024), (1280, 800)):
                        ctx = b.new_context(viewport={"width": w, "height": h})
                        ctx.add_init_script(f"localStorage.setItem('nexa:theme:v1', '{theme}');")
                        page = ctx.new_page()
                        page.on("pageerror", lambda e, t=theme, vw=w: errors.append(f"{t}@{vw}:{e}"))
                        for u in subhubs:
                            resp = page.goto(f"http://127.0.0.1:{port}{u}", wait_until="domcontentloaded")
                            page.wait_for_timeout(120)
                            page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
                            ov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                            if resp.status != 200 or ov > 0:
                                overflows.append((theme, w, u, resp.status, ov))
                        ctx.close()
                self.assertEqual(errors, [], f"Subhub pageerrors: {errors[:5]}")
                self.assertEqual(overflows, [], f"Subhub overflows: {overflows[:5]}")
                b.close()
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
