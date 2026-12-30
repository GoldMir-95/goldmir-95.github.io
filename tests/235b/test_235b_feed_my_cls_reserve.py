#!/usr/bin/env python3
"""235-B Queue1-A 회귀 가드 — /feed/·/my/ CLS 슬롯 높이 예약.

232-C 실측: /feed/ 0.5947/0.8116/0.6679 · /my/ 0.0719/0.0668/0.1715.
원인: 본문 끝 JS가 빈 oneflow 슬롯(내 게임·오늘 핵심·도크)을 채우며 패널을 밀어냄.
수리: nexa-oneflow.css 공통 예약 규약(:where() 특이도 0, 페이지 실측값 우선)
      + feed/my 페이지 슬롯 예약 + <head> 즐겨찾기 선행 판정(html.nx-of-favs).
수리 후 실측(CDP Chromium, dist 서빙, 3~5회): feed 1280 A≤0.0282 B≤0.0172 · 390 0,
      my 1280 ≤0.0006 · 390 0.

    python3 -m pytest tests/235b -v   (또는 python3 tests/235b/test_235b_feed_my_cls_reserve.py)
"""
from __future__ import annotations

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
ONEFLOW_CSS = ROOT / "site" / "static" / "css" / "nexa-oneflow.css"
FEED = ROOT / "site" / "extra" / "feed" / "index.html"
MY = ROOT / "site" / "extra" / "my" / "index.html"
CALENDAR = ROOT / "site" / "extra" / "calendar" / "index.html"


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


class CommonReserveConvention(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = read(ONEFLOW_CSS)

    def test_today_scope_dock_reserved(self):
        for token in (
            ":where(.of-today) { min-height: 383px",
            ":where(.of-today) { min-height: 321px",
            ":where(#of-scope) { min-height: 54px",
            ":where(#of-scope) { min-height: 50px",
            ":where(.of-dock) { min-height: 49px",
            ":where(.of-dock) { min-height: 55px",
            ":where(.of-today-line) { min-height: 23.25px",
            ":where(.of-date) { min-width: 104px",
        ):
            self.assertIn(token, self.css)

    def test_mygames_favs_reserve(self):
        self.assertIn(
            "html.nx-of-favs .of-mygames:has(.of-games:empty) { display: block; min-height: 118px",
            self.css,
        )
        self.assertIn(
            "html.nx-of-favs .of-mygames:has(.of-games:empty) { min-height: 52px",
            self.css,
        )

    def test_calendar_page_reserve_still_wins(self):
        # 공통 규약은 :where() 특이도 0 — calendar 230-B 페이지 예약이 그대로 우선해야 한다.
        cal = read(CALENDAR)
        self.assertIn(".of-today{min-height:376px}", cal)
        self.assertIn(".of-dock{min-height:55px}", cal)


class FeedReserve(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read(FEED)

    def test_head_favs_probe_before_body(self):
        head = self.html.split("</head>")[0]
        self.assertIn('localStorage.getItem("nexa:favs:v1")', head)
        self.assertIn('classList.add("nx-of-favs")', head)

    def test_feed_slots_reserved(self):
        for token in (
            ".of-controls{min-height:122px}",
            ".of-controls{min-height:136px}",
            "#of-scope-note{display:block!important;min-height:18px}",
            "#chips-game{min-height:33px}",
            "#chips-type{min-height:36px}",
            "#chips-type{min-width:292px}",
            ".fd-row-sub{min-height:73px}",
            "#rail-next{min-height:118px}",
            "#rail-fav{min-height:25px}",
            "#feed-groups:empty{min-height:480px}",
        ):
            self.assertIn(token, self.html)


class MyReserve(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read(MY)

    def test_head_favs_probe(self):
        head = self.html.split("</head>")[0]
        self.assertIn('classList.add("nx-of-favs")', head)
        self.assertIn('classList.add("nx-my-nofavs")', head)

    def test_today_final_height_not_overreserved(self):
        # 최종 높이 실측값으로 예약하고 해제하지 않는다. 과예약(392/448) 재발 금지.
        for token in (
            ".of-card.of-today{min-height:337px",
            "html.nx-of-favs .of-card.of-today{min-height:315px}",
            ".of-card.of-today{min-height:302px}",
            "html.nx-of-favs .of-card.of-today{min-height:300px}",
            "html.nx-of-favs .of-mygames:has(.of-games:empty){min-height:126px}",
            "html.nx-of-favs .of-mygames:has(.of-games:empty){min-height:161px}",
        ):
            self.assertIn(token, self.html)
        self.assertNotIn("min-height:392px", self.html)
        self.assertNotIn("min-height:448px", self.html)
        self.assertNotIn("#of-coupons:empty,#of-patches:empty{min-height:96px", self.html)

    def test_coupons_patches_hidden_until_filled(self):
        self.assertIn('<div class="of-sub" id="of-coupons" hidden></div>', self.html)
        self.assertIn('<div class="of-sub" id="of-patches" hidden></div>', self.html)


if __name__ == "__main__":
    unittest.main()
