"""100-B: 로비 그리드 동일폭 + 메이플·실버 허브 UX 5원칙 테스트.

    python3 -m unittest discover -s tests/100b -v
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CSS = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")
MAPLE = (ROOT / "site/extra/maplestory/index.html").read_text(encoding="utf-8")
SILVER = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")


def block(css, selector):
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert m, selector
    return m.group(1)


class TestLobbyGrid(unittest.TestCase):
    def test_grid_columns(self):
        self.assertIn("display: grid", block(CSS, ".nh-grid"))
        self.assertIn("grid-template-columns: repeat(4, minmax(0, 1fr))",
                      block(CSS, ".nh-grid"))
        self.assertIn("@media (max-width: 1080px)", CSS)
        self.assertIn("grid-template-columns: repeat(3, minmax(0, 1fr))", CSS)
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr))", CSS)
        # flex-wrap 마지막 줄 확장 제거
        self.assertNotIn(".nh-grid > .nh-card { flex:", CSS)
        self.assertNotIn("flex-basis: calc(25%", CSS)

    def test_thumb_16_9_no_cap(self):
        thumb = block(CSS, ".nh-thumb")
        self.assertIn("aspect-ratio: 16 / 9", thumb)
        self.assertNotIn("max-height", thumb)

    def test_badge_backdrop_on_bright_cover(self):
        scrim = block(CSS, ".nh-thumb::after")
        self.assertIn("linear-gradient(0deg, rgba(5, 8, 14, 0.55)", scrim)
        self.assertIn("pointer-events: none", scrim)
        fav = block(CSS, ".nh-card .game-fav::before")
        self.assertIn("background: rgba(5, 8, 14, 0.78)", fav)
        self.assertIn("border: 1px solid rgba(255, 255, 255, 0.55)", fav)
        soon = block(CSS, ".nh-soon")
        self.assertIn("background: rgba(5, 8, 14, 0.82)", soon)
        self.assertIn("border: 1px solid rgba(255, 209, 102, 0.9)", soon)
        self.assertIn("white-space: nowrap", soon)
        self.assertIn("word-break: keep-all", soon)


class HubMixin:
    html = ""
    panels = {}  # panel id -> [sub keys]

    def test_subtabs(self):
        for panel, keys in self.panels.items():
            self.assertIn(f'id="{panel}"', self.html)
            self.assertIn(f'data-sub-panel="{panel}"', self.html)
            self.assertIn('role="group"', self.html)
            for key in keys:
                self.assertIn(f'data-sub-key="{key}"', self.html)
                self.assertIn(f'data-100b-sec="{key}"', self.html)
                self.assertIn(f'section[data-sub="{key}"]', self.html)
            # 첫 서브탭만 aria-pressed=true (패널별)
            seg = self.html[self.html.index(f'data-sub-panel="{panel}"'):]
            seg = seg[:seg.index("</div>")]
            self.assertEqual(seg.count('aria-pressed="true"'), 1, panel)
            self.assertEqual(seg.count('aria-pressed="false"'),
                             len(keys) - 1, panel)
        self.assertIn("window.setSub100b", self.html)
        self.assertIn("aria-pressed", self.html)

    def test_badge_nowrap_and_filter_two_lines(self):
        self.assertIn('[class*="badge"]', self.html)
        self.assertRegex(self.html,
                         r'\[class\*="badge"\][^{]*\{[^}]*white-space:nowrap'
                         r'[^}]*word-break:keep-all[^}]*flex-shrink:0')
        self.assertRegex(self.html,
                         r'\.filters[^{]*\{[^}]*flex-wrap:nowrap'
                         r'[^}]*overflow-x:auto')
        self.assertIn('class="nx100b-adv"', self.html)
        self.assertIn("상세", self.html)


class TestMaple(HubMixin, unittest.TestCase):
    html = MAPLE
    panels = {
        "view-jobs": ["dex", "hexa"],
        "view-guide": ["start", "build", "tips"],
        "view-boss": ["calc", "rules"],
        "view-starforce": ["calc", "table", "method"],
    }

    def test_preserved_hooks(self):
        for hook in ['id="maple-data"', 'id="tab-boss"', "bossDivisor",
                     "computeBoss", "nexa:maple:boss",
                     "<!--PRERENDER:SUMMARY-->", "{{NAV}}"]:
            self.assertIn(hook, MAPLE)
        data = re.search(r'<script id="maple-data"[^>]*>(.*?)</script>',
                         MAPLE, re.S).group(1)
        parsed = json.loads(data)
        self.assertTrue(parsed)

    def test_sf_options_in_details(self):
        self.assertIn('id="nx100b-sf-adv"', MAPLE)
        self.assertLess(MAPLE.index('id="nx100b-sf-adv"'),
                        MAPLE.index('id="sf-opts"'))


class TestSilver(HubMixin, unittest.TestCase):
    html = SILVER
    panels = {
        "tab-combat": ["core", "boss", "stun"],
        "tab-routine": ["calc", "coupon"],
        "tab-board": ["start", "gate", "grow"],
    }

    def test_preserved_markers(self):
        for marker in ["{{NAV}}", "{{ORIGIN}}", "{{BASE}}", "{{BUILD_ID}}",
                       'id="db-search"', 'id="db-sort"',
                       'data-filter-group="attr"',
                       'data-filter-group="role"',
                       'data-filter-group="rarity"',
                       'data-filter-group="owned"']:
            self.assertIn(marker, SILVER)

    def test_roster_detail_filter_drawer(self):
        # 속성 행은 보이고 역할·등급·보유는 details 서랍 안 (필터 2줄 상한)
        attr = SILVER.index('data-filter-group="attr"')
        adv = SILVER.index('id="nx100b-db-adv"')
        role = SILVER.index('data-filter-group="role"')
        owned = SILVER.index('data-filter-group="owned"')
        close = SILVER.index("</details>", adv)
        self.assertLess(attr, adv)
        self.assertLess(adv, role)
        self.assertLess(owned, close)
        self.assertIn("상세 필터", SILVER[adv:role])


if __name__ == "__main__":
    unittest.main()
