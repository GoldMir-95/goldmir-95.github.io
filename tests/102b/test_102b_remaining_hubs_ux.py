"""102-B: 남은 허브 4종(pokemon·sts2·calendar·my) UX-STANDARDS 적용 정적 테스트.

    python3 -m unittest discover -s tests/102b -v

검증: 서브탭(role=group+aria-pressed+data-sub CSS 토글) 구조와 기본 서브탭
핵심 카드 매핑, 상세 필터 서랍 기본 접힘, 필터 바 2줄 상한(1줄 가로 스크롤
행 + 서랍), 배지 nowrap 규칙, 보호 계약(pokemon #pkm-data·#tab-type·#tab-rank·
speedRank s[5] / sts2 #st-data·#tab-cards·selectChar·renderCards·renderBuilder·
nexa:sts2:deck / calendar·my localStorage nexa:*:v1 키) 보존, 딥링크 핸들러.
브라우저 폭(390/1280) 실측은 별도 검수(verify_ux_standards 확장 시)에서 담당한다.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
HUBS = ["pokemon", "sts2", "calendar", "my"]
SRC = {n: (ROOT / f"site/extra/{n}/index.html").read_text(encoding="utf-8") for n in HUBS}

# 서브탭 패널: panel id -> (기본 키, 키 목록, 카드별 sec 순서)
SUBTABS = {
    "pokemon": {
        "view-rank": ("rank", ["rank", "trend"], ["rank", "trend", "trend"]),
        "view-type": ("calc", ["calc", "land"], ["calc", "calc", "land"]),
        "view-stat": ("table", ["table", "meta"],
                      ["table", "table", "meta", "meta", "meta", "meta"]),
        "view-team": ("teams", ["teams", "check"],
                      ["teams", "check", "teams", "check"]),
        "view-guide": ("start", ["start", "party", "tips"],
                       ["start", "start", "party", "tips", "tips", "tips"]),
    },
    "sts2": {
        "view-cards": ("cards", ["cards", "extra"],
                       ["cards", "cards", "extra", "cards", "extra", "extra"]),
        "view-guide": ("start", ["start", "deck", "tips"],
                       ["start", "start", "deck", "deck", "tips", "tips"]),
        "view-builds": ("arch", ["arch", "builder", "coop"],
                        ["arch", "builder", "builder", "coop"]),
        "view-patch": ("patch", ["patch", "content", "tips"],
                       ["patch", "patch", "content", "content",
                        "content", "content", "tips", "tips"]),
    },
    "calendar": {
        "panel-list": ("list", ["list", "week"], ["list", "week", "week"]),
        "panel-month": ("month", ["month", "guide"], ["month", "guide"]),
        "panel-info": ("tz", ["tz", "src"], ["tz", "src"]),
    },
    "my": {
        "panel-overview": ("today", ["today", "mine", "codes"],
                           ["today", "today", "mine", "mine", "codes", "codes"]),
        "panel-tasks": ("tasks", ["tasks", "setup"], ["tasks", "setup", "setup"]),
        "panel-roster": ("roster", ["roster", "party"], ["roster", "party", "party"]),
        "panel-codes": ("codes", ["codes", "sched"], ["codes", "sched"]),
        "panel-advisor": ("now", ["now", "plan"], ["now", "now", "now", "plan", "plan"]),
    },
}

# calendar·my localStorage 키 (102-B 이전과 동일해야 함)
LS_KEYS = {
    "calendar": ["nexa:cal:range:v1", "nexa:cal:view:v1", "nexa:favs:v1"],
    "my": ["nexa:codes:used:v1", "nexa:favs:v1", "nexa:my:party:note:v1",
           "nexa:my:scope:v1", "nexa:my:tasks:left:v1", "nexa:my:tasks:v1",
           "nexa:sp:party:v1", "nexa:sp:roster:v1", "nexa:sp:squad2:v1",
           "nexa:tasks:done:v1", "nexa:visited:v1"],
}


def panel_segment(src, panel, panels):
    m = re.search(rf'id="{panel}"[^>]*>', src)
    ends = [src.find("</main>", m.end())]
    for other in panels:
        if other == panel:
            continue
        om = re.search(rf'id="{other}"', src)
        if om and om.start() > m.end():
            ends.append(om.start())
    return src[m.end():min(e for e in ends if e != -1)]


class Test102bRemainingHubsUx(unittest.TestCase):
    def test_marker_and_badge_nowrap(self):
        for n, s in SRC.items():
            self.assertIn("102-B UX-STANDARDS", s, n)
            self.assertRegex(s, r'\[class\*="badge"\][^{]*\{[^}]*white-space:nowrap', n)
            self.assertIn("word-break:keep-all", s, n)
            self.assertIn("flex-shrink:0", s, n)

    def test_subtab_structure_and_card_mapping(self):
        for n, panels in SUBTABS.items():
            s = SRC[n]
            self.assertEqual(s.count('class="nx102b-subtabs" role="group"'),
                             len(panels), n)
            for panel, (default, keys, secs) in panels.items():
                self.assertRegex(s, rf'id="{panel}"[^>]*data-sub="{default}"',
                                 f"{n} {panel}")
                self.assertIn(f'data-sub-panel="{panel}"', s, f"{n} {panel}")
                for k in keys:
                    pressed = "true" if k == default else "false"
                    self.assertIn(
                        f'data-sub-key="{k}" aria-pressed="{pressed}" '
                        f'onclick="setSub102b(\'{panel}\',\'{k}\')"', s,
                        f"{n} {panel} {k}")
                    self.assertIn(
                        f'[data-sub="{k}"] > [data-102b-sec]:not([data-102b-sec~="{k}"])',
                        s, f"{n} css {k}")
                seg = panel_segment(s, panel, panels)
                got = re.findall(r'data-102b-sec="([^"]+)"', seg)
                self.assertEqual(got, secs, f"{n} {panel} card mapping")
                # 기본 서브탭에 핵심 카드가 최소 1장 보인다 (첫 화면 핵심 노출)
                self.assertIn(default, secs, f"{n} {panel}")

    def test_every_sec_key_has_button(self):
        for n, panels in SUBTABS.items():
            s = SRC[n]
            button_keys = set(re.findall(r'data-sub-key="([^"]+)"', s))
            for sec in re.findall(r'data-102b-sec="([^"]+)"', s):
                for k in sec.split():
                    self.assertIn(k, button_keys, f"{n} sec {k}")

    def test_adv_drawer_closed_by_default(self):
        for n, s in SRC.items():
            self.assertIn('<details class="nx102b-adv" id="nx102b-adv-filter">'
                          '<summary>', s, n)
            self.assertNotIn('nx102b-adv" id="nx102b-adv-filter" open', s, n)
        # 서랍 안 세부 필터: pokemon 타입 칩 / sts2 유형·코스트 /
        # calendar 날짜 점프·내보내기 / my 게임 칩
        self.assertLess(SRC["pokemon"].index('id="nx102b-adv-filter"'),
                        SRC["pokemon"].index('id="type-chips"'))
        sts = SRC["sts2"]
        self.assertLess(sts.index('id="nx102b-adv-filter"'), sts.index('id="type-filters"'))
        self.assertLess(sts.index('id="type-filters"'), sts.index('id="cost-filters"'))
        cal = SRC["calendar"]
        self.assertLess(cal.index('id="nx102b-adv-filter"'), cal.index('class="cal-jump"'))
        self.assertLess(cal.index('class="cal-jump"'), cal.index('class="cal-export"'))
        self.assertLess(SRC["my"].index('id="nx102b-adv-filter"'),
                        SRC["my"].index('id="codes-games"'))

    def test_filter_bars_two_rows_max(self):
        # pokemon: 검색·정렬 1줄 스크롤 + 상세 서랍 (타입 칩은 서랍 안 1줄)
        self.assertRegex(SRC["pokemon"], r'\.pk-tools\{flex-wrap:nowrap;overflow-x:auto')
        self.assertRegex(SRC["pokemon"], r'\.type-chips\{flex-wrap:nowrap;overflow-x:auto')
        # sts2: (검색+티어) 1줄 + (상세 서랍+정렬) 1줄
        self.assertEqual(SRC["sts2"].count('class="nx102b-filter-row"'), 2)
        self.assertRegex(SRC["sts2"],
                         r'\.nx102b-filter-row\{display:flex;flex-wrap:nowrap')
        # calendar: 게임 필터 1줄 + 도구바 1줄
        self.assertRegex(SRC["calendar"], r'\.cal-filter\{flex-wrap:nowrap;overflow-x:auto')
        self.assertRegex(SRC["calendar"], r'\.cal-tools\{flex-direction:row;flex-wrap:nowrap')
        # my: 칩 행·보기 세그먼트 1줄 스크롤
        self.assertRegex(SRC["my"], r'\.my-chips,\.my-adv-chips\{flex-wrap:nowrap;overflow-x:auto')
        self.assertRegex(SRC["my"], r'\.of-seg-row\{flex-wrap:nowrap;overflow-x:auto')

    def test_protected_contracts_preserved(self):
        pk = SRC["pokemon"]
        for token in ['id="pkm-data"', 'id="tab-type"', 'id="tab-rank"',
                      "function speedRank(m){return 1+D.mons.filter(x=>x.s[5]>m.s[5]).length;}"]:
            self.assertIn(token, pk, token)
        st = SRC["sts2"]
        for token in ['id="st-data"', 'id="tab-cards"', "selectChar", "renderCards",
                      "renderBuilder", "nexa:sts2:deck"]:
            self.assertIn(token, st, token)
        for n, keys in LS_KEYS.items():
            for k in keys:
                self.assertIn(k, SRC[n], f"{n} {k}")

    def test_deep_link_handler(self):
        for n, s in SRC.items():
            self.assertIn("window.setSub102b=setSub102b", s, n)
            self.assertIn("hashchange", s, n)
            self.assertIn("data-102b-sec", s, n)
            # 기존 탭 해시(#tab-...)와 충돌하지 않게 sub- 접두/쿼리만 쓴다
            self.assertIn("seg.indexOf('sub-')===0", s, n)


if __name__ == "__main__":
    unittest.main()
