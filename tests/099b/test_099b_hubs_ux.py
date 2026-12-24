"""099-B: 장문 허브 5종 UX-STANDARDS 적용 정적 테스트.

    python3 -m unittest discover -s tests/099b -v

검증: 서브탭(role=group+aria-pressed+data-sub CSS 토글) 구조, 기본 서브탭에서
핵심 카드만 노출되는 매핑, 상세 필터 서랍 기본 접힘, 배지 nowrap 규칙,
상단 탭 ID·앵커·b069~073 ID 보존, data-sub 딥링크 핸들러 존재.
브라우저 폭(360/390/1280) 검수는 tests/verify_ux_standards.py 확장분이 담당한다.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
HUBS = ["codes", "lol", "starrail", "wuwa", "genshin"]
SRC = {n: (ROOT / f"site/extra/{n}/index.html").read_text(encoding="utf-8") for n in HUBS}

# 상단 탭 ID (099-B 이전과 동일해야 함)
TAB_IDS = {
    "codes": ["tab-active", "tab-expired", "tab-howto"],
    "lol": ["tab-mayhem", "tab-solo", "tab-roster", "tab-augments", "tab-lck", "tab-guide"],
    "starrail": ["tab-roster", "tab-guide", "tab-endgame", "tab-codes"],
    "wuwa": ["tab-roster", "tab-guide", "tab-tower", "tab-routine", "tab-codes"],
    "genshin": ["tab-roster", "tab-guide", "tab-reactions", "tab-codes"],
}
# 서브탭 패널: panel id -> (기본 키, 키 목록)
SUBTABS = {
    "lol": {"view-mayhem": ("pick", ["pick", "tier", "tools"]),
            "view-augments": ("find", ["find", "dex"]),
            "view-guide": ("start", ["start", "tips", "tools"])},
    "starrail": {"panel-guide": ("start", ["start", "party", "tips"]),
                 "panel-endgame": ("core", ["core", "memo"]),
                 "panel-codes": ("codes", ["codes", "routine"])},
    "wuwa": {"panel-guide": ("start", ["start", "party", "tips"]),
             "panel-tower": ("builder", ["builder", "guide"]),
             "panel-routine": ("check", ["check", "schedule"]),
             "panel-codes": ("codes", ["codes", "guide"])},
    "genshin": {"panel-guide": ("start", ["start", "party", "tips"]),
                "panel-reactions": ("table", ["table", "builder"]),
                "panel-codes": ("codes", ["codes", "routine"])},
}


class Test099bHubsUx(unittest.TestCase):
    def test_marker_and_badge_nowrap(self):
        for n, s in SRC.items():
            self.assertIn("099-B UX-STANDARDS", s, n)
            self.assertRegex(s, r'\[class\*="badge"\][^{]*\{[^}]*white-space:nowrap', n)
            self.assertIn("word-break:keep-all", s, n)

    def test_top_tabs_preserved(self):
        for n, ids in TAB_IDS.items():
            for tid in ids:
                self.assertIn(f'id="{tid}"', SRC[n], f"{n} {tid}")

    def test_subtab_structure(self):
        for n, panels in SUBTABS.items():
            s = SRC[n]
            for panel, (default, keys) in panels.items():
                self.assertRegex(s, rf'id="{panel}"[^>]*data-sub="{default}"', f"{n} {panel}")
                self.assertIn(f'data-sub-panel="{panel}"', s, f"{n} {panel}")
                self.assertIn('class="nx099b-subtabs" role="group"', s, n)
                for k in keys:
                    pressed = "true" if k == default else "false"
                    self.assertIn(
                        f'data-sub-key="{k}" aria-pressed="{pressed}" '
                        f'onclick="setSub099b(\'{panel}\',\'{k}\')"', s, f"{n} {panel} {k}")
                    # CSS 토글 규칙 존재 (FOUC 0)
                    self.assertIn(f'section[data-sub="{k}"] > [data-099b-sec]:not([data-099b-sec~="{k}"])', s, n)
                # 모든 카드가 최소 하나의 서브탭에 속하고, 기본 서브탭에 보이는 카드가 있다
                secs = re.findall(r'data-099b-sec="([^"]+)"', s)
                self.assertTrue(any(default in sec.split() for sec in secs), f"{n} {panel}")

    def test_every_sec_key_has_button(self):
        for n, panels in SUBTABS.items():
            s = SRC[n]
            button_keys = set(re.findall(r'data-sub-key="([^"]+)"', s))
            for sec in re.findall(r'data-099b-sec="([^"]+)"', s):
                for k in sec.split():
                    self.assertIn(k, button_keys, f"{n} sec {k}")

    def test_filter_drawer_closed_by_default(self):
        for n in ["starrail", "wuwa", "genshin"]:
            s = SRC[n]
            self.assertIn('<details class="nx099b-adv" id="nx099b-adv-filter">'
                          '<summary>상세 필터 ▾</summary>', s, n)
            self.assertNotIn('nx099b-adv" id="nx099b-adv-filter" open', s, n)
            # 첫 필터 행은 서랍 밖에 남는다 (2줄 상한: 검색 + 핵심 칩 1줄)
            first_frow = re.search(r'class="(?:sr|wu|gi)-frow" id="(filter-[^"]+)"', s)
            self.assertLess(first_frow.start(), s.index('<details class="nx099b-adv"'), n)
            # 필터 행 가로 스크롤 1줄
            self.assertRegex(s, r'\.(?:sr|wu|gi)-frow\{flex-wrap:nowrap;overflow-x:auto', n)

    def test_codes_toolbar_and_folds(self):
        s = SRC["codes"]
        self.assertRegex(s, r'\.co-chips\{flex-wrap:nowrap;overflow-x:auto')
        self.assertIn(".co-toolbar-row{flex-wrap:nowrap}", s)
        self.assertEqual(s.count('class="nx099b-fold"'), 2)
        self.assertIn("만료 코드에서 배우는 것 — 자세히 보기", s)
        self.assertIn("입력이 안 될 때 확인 순서 — 자세히 보기", s)
        # SEO 본문 보존
        self.assertIn("방송 코드는 사흘을 넘기지 않습니다", s)

    def test_lol_filter_two_rows_and_b069_073_ids(self):
        s = SRC["lol"]
        self.assertIn(".filter-bar{flex-wrap:nowrap}", s)
        self.assertIn(".filter-bar .chips{flex-wrap:nowrap;flex:none}", s)
        for bid in ["b069-fav-strip", "b070-counter-out", "b071-ally-out",
                    "b072-aug", "b073-anchor-tier", "b073-anchor-situational",
                    "b073-anchor-core"]:
            self.assertIn(f'id="{bid}"', s, bid)

    def test_deep_link_handler(self):
        for n, s in SRC.items():
            self.assertIn("window.setSub099b=setSub099b", s, n)
            self.assertIn("hashchange", s, n)
            self.assertIn("data-099b-sec", s, n) if n != "codes" else None

if __name__ == "__main__":
    unittest.main()
