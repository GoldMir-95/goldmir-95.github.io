"""140-B 동결 결함: CLS 예약·AA 토큰·첫 화면·홈 배너 방어 로직 정적/단위 검증."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def contrast(fg, bg):
    def lum(h):
        h = h.lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    a, b = lum(fg), lum(bg)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def test_140b_tft_cls_reserve_and_icons():
    h = read("site/extra/tft/index.html")
    # 2601-A: 현행 기준선 — .tft-subtabs 최소 높이는 모바일 터치 타깃 44px 표준(52px→44px),
    #   .tft-controlbar 는 1024px 이상 84px·기본 56px·720px 이하 128px 예약,
    #   유닛 아이콘 36px 은 .dk-unit 이 아니라 .tft-tablecard .dk-units .ico 에 있다.
    for needle in [".tft-subtabs{min-height:44px;", ".tft-controlbar{min-height:84px;",
                   ".tft-controlbar { min-height: 56px; }",
                   "#deck-rows{min-height:560px}", "aspect-ratio:1/1",
                   ".tft-tablecard .dk-units .ico{width:36px;height:36px"]:
        assert needle in h, needle


def test_140b_my_reserve():
    h = read("site/extra/my/index.html")
    for needle in ["#of-fav-row{min-height:52px}", "#fav-grid{min-height:96px}",
                   "#recent-list{min-height:48px}", "#ov-codes,#ov-events{min-height:48px}"]:
        assert needle in h, needle


def test_140b_contrast_tokens_aa():
    h = read("site/extra/tft/index.html")
    # 다크 골드 배지 / 라이트 골드 배지 / 활성 서브탭 토큰이 분리돼 있고 전부 AA
    assert "--gold-badge-bg:#c8aa6e" in h and "--gold-badge-fg:#17122a" in h
    assert "--gold-badge-bg:#7a5a1a" in h and "--gold-badge-fg:#ffffff" in h
    assert "--subtab-active-bg:#5b2fc4" in h and "--subtab-active-fg:#ffffff" in h
    assert ".tft-patch-badge,html[data-nxs-game=\"tft\"] .dk-star" in h
    assert contrast("#17122a", "#c8aa6e") >= 4.5   # 다크 배지 8.16
    assert contrast("#ffffff", "#7a5a1a") >= 4.5   # 라이트 배지 6.35
    assert contrast("#ffffff", "#5b2fc4") >= 4.5   # 활성 서브탭 7.93


def test_140b_silver_search_top_and_mobile_compress():
    h = read("site/extra/silver-palace/index.html")
    assert h.count('id="search-input"') == 1
    # 검색 입력이 배너(라인업/탭 패널보다 앞)에 있다
    assert h.index('id="search-input"') < h.index('class="lineup"')
    assert 'data-component="MissionSearchTop"' in h
    assert "@media (max-width:480px)" in h and ".sp-banner-lead" in h
    assert "switchTab('search')" in h  # 타이핑 시 결과 탭으로


def test_140b_lol_compare_first():
    h = read("site/extra/lol/index.html")
    assert "#view-mayhem{display:flex;flex-direction:column}" in h
    assert "#view-mayhem>.cmp-card{order:1}" in h
    assert "#view-mayhem>.nx099b-subtabs{order:0}" in h
    assert h.count('data-component="LolAugmentCompare"') == 1


def test_140b_home_banner_defensive():
    js = read("site/static/js/nexa-132b.js")
    css = read("site/static/css/nexa-132b.css")
    for needle in ["../data/generated/home-alerts-banner.json", "HomeAlertBanner",
                   "nexa:home-banner-dismiss:v1", "aria-live", "slice(0, 3)",
                   "24 * 60 * 60 * 1000", "serviceDate"]:
        assert needle in js, needle
    assert ".nx140-banner" in css
    # 순수 헬퍼 단위 검증 (node)
    script = r"""
const fs = require("fs");
const src = fs.readFileSync("site/static/js/nexa-132b.js", "utf8");
global.window = global;
global.document = { documentElement: { getAttribute: () => "" }, readyState: "complete",
  addEventListener: () => {}, querySelector: () => null, querySelectorAll: () => [],
  body: {}, createElement: () => ({ style: {}, setAttribute() {}, appendChild() {} }) };
global.localStorage = { getItem: () => null, setItem: () => {} };
global.location = { hash: "", pathname: "/ko/", search: "", href: "", origin: "" };
global.navigator = {};
eval(src.split("140-B 동결 결함")[1].split("ready(function")[0]
  .replace(/^.*?\(function \(\) \{/s, "").replace(/\}\)\(\);\s*$/, ""));
const n = __NX140B__.normalizeBanner;
const now = 1000000000000;
const out = {
  a: n({ id: "x", title: "쿠폰", code: "ABC", service_date: "2026-12-26" }, 0),
  b: n({ label: "점검", coupon_code: "XYZ", url: "javascript:alert(1)" }, 1),
  c: n({ foo: 1 }, 2),
  d: n(null, 3),
  visFresh: __NX140B__.bannerVisible({ id: "x", serviceDate: "2026-12-26" },
    { x: { t: now - 1000, serviceDate: "2026-12-26" } }, now),
  visOldSameDate: __NX140B__.bannerVisible({ id: "x", serviceDate: "2026-12-26" },
    { x: { t: now - 48 * 3600 * 1000, serviceDate: "2026-12-26" } }, now),
  visOldNewDate: __NX140B__.bannerVisible({ id: "x", serviceDate: "2026-12-27" },
    { x: { t: now - 48 * 3600 * 1000, serviceDate: "2026-12-26" } }, now),
  path: __NX140B__.bannerPath,
};
console.log(JSON.stringify(out));
"""
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["a"]["code"] == "ABC" and out["a"]["serviceDate"] == "2026-12-26"
    assert out["b"]["code"] == "XYZ" and out["b"]["url"] == ""  # 위험 URL 제거
    assert out["c"] is None and out["d"] is None
    assert out["visFresh"] is False and out["visOldSameDate"] is False
    assert out["visOldNewDate"] is True
    assert out["path"].endswith("data/generated/home-alerts-banner.json")
