"""140-D — 140-C 차단 결함 3건(B-1·B-2·B-3) + W-1 수리 회귀 검사.

정적 검사만 돌린다(실브라우저 CLS 판정은 tests/140c/test_140c_freeze_gate.py --strict).
1. B-1 `/my/` CLS — '오늘 핫심' 카드 초기 높이 예약(nx-my-boot) · 머리 스크립트 즐겨찾기 판정(nx-my-nofavs) ·
   정적 dock 선렌더 · '오늘의 숙제' 머리 시각 문구 폭 예약 · 첫 렌더 후 예약 해제
2. B-2 135-A ↔ 140-B 배너 계약 — 쿠폰 카드 code(원클릭 복사) / 이동 카드 href, 서로 배타 · check_guardrails 가드
3. B-3 `/codes/` CLS — 첫 렌더 전 초기 높이 예약(nx-codes-boot) · 첫 렌더 후 해제
4. W-1 `/lol/` @390 — 144-B 패치 배너를 첫 페인트 전 인라인 스크립트가 미리 그리고, nexa-132b.js 가 동작 연결
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_alert_banners as bab  # noqa: E402

MY = ROOT / "site" / "extra" / "my" / "index.html"
CODES = ROOT / "site" / "extra" / "codes" / "index.html"
LOL = ROOT / "site" / "extra" / "lol" / "index.html"
JS = ROOT / "site" / "static" / "js" / "nexa-132b.js"
BANNER = ROOT / "data" / "generated" / "home-alerts-banner.json"


# --------------------------------------------------------------------------- # B-1
def test_b1_my_today_height_reserved_before_first_render():
    html = MY.read_text(encoding="utf-8")
    assert 'class="nx-my-boot"' in html.split("\n")[1]
    # 265-A 기준선 정합: 140-D 당시의 `html.nx-my-boot .of-card.of-today{...}` 예약 규칙은
    # 235-B(커밋 e8a13c89, 2026-12-30)가 `nx-my-boot` 예약을 걷어내고 최종 실측 높이 예약으로 대체했다.
    # (tests/235b/test_235b_feed_my_cls_reserve.py::MyReserve 가 새 계약을 검증한다.)
    assert ".of-card.of-today{min-height:337px" in html
    assert ".of-card.of-today{min-height:302px" in html
    assert "html.nx-of-favs .of-card.of-today{min-height:315px" in html
    assert "html.nx-of-favs .of-card.of-today{min-height:300px" in html
    assert ".of-card.of-today{min-height:315px" in html
    assert ".of-card.of-today{min-height:300px" in html
    # 예약은 235-B 부터 `nx-my-boot` 클래스가 아니라 최종 높이 규칙 + 공통 oneflow 예약(:where)이 맡는다.
    assert "html.nx-my-boot .of-card.of-today" not in html
    assert "#ov-period,#task-period{min-width:274px}" in html


def test_b1_my_no_favs_card_collapsed_pre_paint_and_after_render():
    html = MY.read_text(encoding="utf-8")
    head = html.split("</head>")[0]
    assert "nexa:favs:v1" in head and "nx-my-nofavs" in head  # 첫 페인트 전 판정(머리 인라인 스크립트)
    assert "html.nx-my-nofavs .of-mygames{display:none}" in html
    assert 'classList.toggle("nx-my-nofavs", favs.length === 0)' in html


def test_b1_my_dock_prerendered_and_boot_released_after_first_render():
    html = MY.read_text(encoding="utf-8")
    dock = re.search(r'<nav class="of-dock" id="of-dock" aria-label="빠른 이동">.*?</nav>', html, re.S)
    assert dock is not None
    for href, label in (("/ko/", "홈"), ("/calendar/", "일정"), ("/feed/", "피드"), ("/my/", "MY"), ("/codes/", "코드")):
        assert f'href="{{{{BASE}}}}{href}"' in dock.group(0)
        assert f"<span>{label}</span>" in dock.group(0)
    assert 'href="{{BASE}}/my/" aria-current="page"' in dock.group(0)
    assert 'startTabFromHash();\n  /* 140-D B-1: 첫 렌더 완료' in html
    assert 'document.documentElement.classList.remove("nx-my-boot")' in html


# --------------------------------------------------------------------------- # B-2
def test_b2_banner_cards_coupon_code_else_href_exclusive():
    payload = json.loads(BANNER.read_text(encoding="utf-8"))
    banners = payload["banners"]
    assert banners
    coupons = [b for b in banners if b["type"] in ("coupon_expiring", "coupon_unverified")]
    assert coupons, "쿠폰 배너 카드가 있어야 계약을 검증한다"
    for b in coupons:
        assert b.get("code"), b["id"]
        assert not b.get("href"), f"쿠폰 카드는 code(복사)가 주 동작 — href 금지: {b['id']}"
    for b in banners:
        if b["type"] in ("coupon_expiring", "coupon_unverified"):
            continue
        assert b.get("href"), b["id"]
        assert not b.get("code"), b["id"]
    assert any(b["id"] == "coupon-expiring:genshin:PJ2KEBRAYSRM" and b["code"] == "PJ2KEBRAYSRM" for b in banners)


def test_b2_guardrails_reject_missing_code_and_coupon_href():
    payload = json.loads(BANNER.read_text(encoding="utf-8"))
    assert bab.check_guardrails(payload) == []
    no_code = json.loads(json.dumps(payload))
    cp = next(b for b in no_code["banners"] if b["type"] == "coupon_expiring")
    cp.pop("code")
    assert any("code" in p for p in bab.check_guardrails(no_code))
    with_href = json.loads(json.dumps(payload))
    cp2 = next(b for b in with_href["banners"] if b["type"] == "coupon_expiring")
    cp2["href"] = "/codes/"
    assert any("href" in p for p in bab.check_guardrails(with_href))


def test_b2_banner_js_renders_copy_button_and_polite_toast():
    js = JS.read_text(encoding="utf-8")
    assert 'var code = b.code || b.coupon || b.coupon_code || b.couponCode || "";' in js
    assert 'if (b.code) {' in js and 'main.type = "button"' in js
    assert 'setAttribute("aria-live", "polite")' in js and 'setAttribute("role", "status")' in js
    assert 'copyText(b.code, "쿠폰 코드 복사됐어요")' in js


# --------------------------------------------------------------------------- # B-3
def test_b3_codes_boot_reservation_and_release():
    html = CODES.read_text(encoding="utf-8")
    assert 'class="nx-codes-boot"' in html.split("\n")[1]
    assert "html.nx-codes-boot #co-next{min-height:61px}" in html
    assert "html.nx-codes-boot #panel-active .co-toolbar{min-height:100px}" in html
    assert "html.nx-codes-boot #panel-active .nx-cb{min-height:600px}" in html
    assert "html.nx-codes-boot #co-next{min-height:122px}" in html
    assert "html.nx-codes-boot #panel-active .co-toolbar{min-height:115px}" in html
    assert 'document.documentElement.classList.remove("nx-codes-boot")' in html


# --------------------------------------------------------------------------- # W-1
def test_w1_lol_patch_banner_prerendered_before_first_paint():
    html = LOL.read_text(encoding="utf-8")
    main = html.index('<main class="content" id="main">')
    script = html.index("nexa:patch-banner:lol:", main)
    assert script - main < 2000, "배너 인라인 스크립트는 <main> 바로 뒤(첫 페인트 전)에 있어야 한다"
    seg = html[main:script + 900]
    assert 'd.className="nx144-patch-banner"' in seg and "insertBefore(d,m.firstChild)" in seg
    assert 'class="nx144-pb-ver"' in seg
    js = JS.read_text(encoding="utf-8")
    assert 'existing.querySelectorAll(".nx144-pb-ver")' in js
    assert "bindPatchBanner(existing)" in js
    assert 'lsSet(dismissKey, true)' in js
