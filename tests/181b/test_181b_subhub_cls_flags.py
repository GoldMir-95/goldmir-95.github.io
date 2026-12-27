"""181-B: 서브허브(/pokemon/·/arc-raiders/) CLS 예약 + 2단계(UGC·LFG) 플래그 격리.

181-C 실측: /pokemon/ CLS 0.7193 @768 dark, /arc-raiders/ 0.5431 @768 light.
로컬 재현(느린4G+CPU4x+스크롤): pokemon 0.7136 — arena 채움이 .nx-layout을
+72px 밀어낸 것이 주원인. 해법은 JS가 채우는 빈 컨테이너에 :empty일 때만
최종 높이를 예약하는 것(채워지면 자동 해제, 필터 시 빈 공간 없음).

2단계 게이트(1차 KPI 200명 AND 15%): 플래그 OFF 시 UGC·LFG UI는 DOM 0이어야
한다. 현재 두 페이지(및 site 전체)에 LFG/UGC UI 자체가 없음을 고정한다 —
추가하려면 플래그 OFF에서 DOM에 남지 않는 구조로 넣어야 이 테스트를 통과한다.
포켓몬 '파티'는 팀 빌더(1단계 기능)라 LFG가 아니다.

실행: python3 -m unittest discover -s tests/181b -v
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class PokemonClsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("site/extra/pokemon/index.html")

    def test_empty_container_reservations(self):
        for rule in (
            "#arena:empty{min-height:72px}",
            "@media (max-width:900px){#arena:empty{min-height:76px}}",
            "@media (max-width:600px){#arena:empty{min-height:0}}",
            ".pk-gift-row:empty{min-height:68px}",  # 183-B: :empty 한정으로 교정
            ".pk-cmp-tray:empty{display:block;min-height:38px",
            "#quick-weak:empty{min-height:65px",
            "#rank-rows:empty{min-height:1250px}",
            "@media (max-width:900px){#rank-rows:empty{min-height:1268px}}",
            "@media (max-width:767px){#rank-rows:empty{min-height:1130px}}",
            "html{scrollbar-gutter:stable}",
            ".prerender-summary{content-visibility:visible}",
            "#view-rank .card-head:has(>#rank-title):not(:has(>.nx141-autocalc)){min-height:103px",
        ):
            self.assertIn(rule, self.html, rule)

    def test_tray_not_display_none_when_empty(self):
        # 빈 트레이를 display:none으로 숨기면 채워질 때 38px 시프트가 생긴다
        self.assertNotIn(".pk-cmp-tray:empty{display:none}", self.html)


class ArcClsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("site/extra/arc-raiders/index.html")

    def test_empty_container_reservations(self):
        for rule in (
            ".arc-quickbar { min-height: 54px; }",
            "#owned-strip:empty { min-height: 51px; }",
            "@media (max-width: 520px) { #owned-strip:empty { min-height: 84px; } }",
            "#wrows:empty { min-height: 4162px; }",
            "@media (max-width: 800px) { #wrows:empty { min-height: 2615px; } }",
            "@media (max-width: 520px) { #wrows:empty { min-height: 4664px; } }",
            ".prerender-summary { content-visibility: visible; }",
            # 177-B 기존 예약 유지
            "@media (min-width: 768px) { .arc-quickbar { min-height: 80px; } #owned-strip { min-height: 51px; } }",
            "html { scrollbar-gutter: stable; }",
        ):
            self.assertIn(rule, self.html, rule)


class Stage2FlagIsolationTest(unittest.TestCase):
    """플래그 OFF = UGC·LFG DOM 0. 현재는 UI 자체가 없어 0임을 고정한다."""

    MARKERS = re.compile(
        r"lfg|ugc|looking[-_ ]?for[-_ ]?group|파티\s*모집|파티\s*찾기|구인|모집글",
        re.IGNORECASE,
    )

    def test_no_lfg_ugc_dom_in_subhubs(self):
        for rel in ("site/extra/pokemon/index.html", "site/extra/arc-raiders/index.html"):
            hits = [m.group(0) for m in self.MARKERS.finditer(read(rel))]
            self.assertEqual(hits, [], f"{rel}: {hits}")

    def test_no_lfg_ugc_in_dist_if_built(self):
        for rel in ("dist/pokemon/index.html", "dist/arc-raiders/index.html"):
            path = ROOT / rel
            if not path.exists():
                self.skipTest(f"{rel} 없음 — 먼저 scripts/build.py --clean")
            hits = [m.group(0) for m in self.MARKERS.finditer(path.read_text(encoding="utf-8"))]
            self.assertEqual(hits, [], f"{rel}: {hits}")


if __name__ == "__main__":
    unittest.main()
