"""257-B: Design System v2 토큰 + /tft/ 덱 가이드 9대 기능 UI 검증.

계약: docs/257a-tftacademy-ssot-contract.md §1-B.
null/[] 필드는 날조하지 않고 숨기며, team_code 는 verified 덱만 복사 가능하다.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
JS = (ROOT / "site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")
CHROME = (ROOT / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/tierq-257b-tft.css").read_text(encoding="utf-8")
META = json.loads((ROOT / "data/tft/meta.json").read_text(encoding="utf-8"))


def test_design_system_v2_tokens():
    for token in ("--nx2-surface-1", "--nx2-surface-2", "--nx2-surface-3",
                  "--nx2-hairline", "--nx2-tier-s-bg", "--nx2-tier-a-bg",
                  "--nx2-tier-b-bg", "--nx2-seg-h"):
        assert token in CHROME, token
    assert "tabular-nums" in CHROME
    assert ".nx2-segment" in CHROME and ".nx2-tier--s" in CHROME
    assert "prefers-reduced-motion" in CHROME.split("257-B Design System v2")[1]


def _lum(hex_color):
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _ratio(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_tier_badge_aa_contrast():
    pairs = re.findall(r"--nx2-tier-[sab]-bg:\s*(#[0-9a-f]{6});\s*--nx2-tier-[sab]-ink:\s*(#[0-9a-f]{6})", CHROME)
    assert len(pairs) == 6, pairs  # dark 3 + light 3
    for bg, ink in pairs:
        assert _ratio(bg, ink) >= 4.5, (bg, ink, _ratio(bg, ink))


def test_patch_label_19_2b_and_augment_19_1():
    assert '<span class="tft-patch-badge">패치 19.2b</span>' in PAGE
    assert "패치 19.2 ·" not in PAGE
    assert "추천 증강 <small>19.1 기준</small>" in PAGE
    assert META["augment_patch"] == "19.1"


def test_team_code_copy_ui():
    assert 'data-t257-copy' in PAGE and 'id="t257-toast"' in PAGE
    assert 'aria-live="polite"' in PAGE.split('id="t257-toast"')[1][:80]
    # 44px 터치 + 고정 자리 예약
    assert "width: 44px; min-width: 44px; height: 44px; min-height: 44px" in CSS
    # verified 만 복사, null/미검증은 가짜 코드 없이 비활성
    assert "team_code_status === 'verified'" in PAGE
    assert "팀 코드 없음 (검증 불가)" in PAGE
    assert "챔피언만 담긴 코드" in PAGE
    assert "/assets/data/tft/meta.json" in JS
    assert "/assets/data/tft/live-meta.json" in JS  # graceful fallback
    assert "markUnavailable" in JS


def test_meta_contract_consumption_no_fabrication():
    for field in ("difficulty", "when_to_play", "mid_board", "early_board",
                  "leveling_steps", "item_alternatives", "positioning_tip",
                  "recommended_augments", "tier_before"):
        assert field in PAGE or field in JS, field
    # 264-A: 1차 출처가 확인된 덱은 조건부 UI(난이도·언제·초반/중반 보드)가 점등되고,
    # 출처가 없는 덱(qiyana 등)만 null 로 남는다(날조 0).
    assert any(d["difficulty"] and d["difficulty"].get("level") for d in META["decks"])
    assert any(d["when_to_play"] for d in META["decks"])
    assert any(d["mid_board"] for d in META["decks"])
    assert any(d["early_board"] and d["early_board"].get("units") for d in META["decks"])
    assert all(d["difficulty"] is None or (
        isinstance(d["difficulty"], dict) and set(d["difficulty"]) == {"level", "reason"}
        and d["difficulty"]["level"] in ("쉬움", "보통", "어려움")) for d in META["decks"])
    assert all(d["when_to_play"] is None or isinstance(d["when_to_play"], str) for d in META["decks"])
    assert all(d["mid_board"] is None or set(d["mid_board"]) == {"summary", "units"} for d in META["decks"])
    # null 자리는 여전히 숨기는 조건부 렌더다
    assert "if (d.mid_board) tabs.push" in PAGE
    assert "d.when_to_play" in PAGE and "언제 가나요?" in PAGE
    assert "배치 핵심" in PAGE
    assert "Array.isArray(eb.units)" in PAGE


def test_board_tabs_timeline_items_augments():
    for label in ("초반", "최종", "최종 배치 4×7"):
        assert label in PAGE, label
    assert "nx2-segment t257-boardtabs" in PAGE
    assert "빌드업 · 레벨링 타임라인" in PAGE and "t257-timeline" in PAGE
    assert "data-t257-item" in PAGE and "data-t257-tip" in PAGE  # 조합식·효과 툴팁
    assert "대체 아이템" in PAGE
    for grade in ("실버", "골드", "프리즘"):
        assert grade in PAGE, grade
    assert "그 외 추천" in PAGE  # 등급 출처 없는 증강에 등급을 지어내지 않음


def test_multi_filter():
    assert 'id="deck-item-select"' in PAGE and "보유 아이템" in PAGE
    assert "state.deckItem" in PAGE and "setDeckItem" in PAGE
    # 기존 운영·시너지·초성·즐겨찾기 필터 유지
    for marker in ("tempo-filters", "trait-select", "deck-q", "deck-fav-only", "choseongT"):
        assert marker in PAGE, marker


def test_cls_and_mobile_guards():
    assert "min-height: 196px" in CSS  # 보드 패널 예약
    assert "min-height: 58px" in CSS   # 아이템 툴팁 예약
    assert "@media (max-width: 560px)" in CSS
    assert "prefers-reduced-motion" in CSS
    assert PAGE.count("assets/css/tierq-257b-tft.css") == 1


def test_no_ads_no_competitor_brand():
    for bad in ("adsbygoogle", "googlesyndication", "TFTAcademy", "tftacademy.com"):
        assert bad not in PAGE and bad not in JS and bad not in CSS, bad


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음 — JS 순수 로직 검사 생략")
def test_js_pure_logic_node():
    script = """
const m = require(process.argv[1]);
const api = m.t257b;
if (!api) throw new Error('t257b export missing');
const good = {team_code_status:'verified', team_code:'023f23f041643044242e44443f000000TFTSet19'};
if (!api.validTeamCode(good)) throw new Error('verified code rejected');
if (api.validTeamCode({team_code_status:'unverified', team_code:good.team_code})) throw new Error('unverified accepted');
if (api.validTeamCode({team_code_status:'verified', team_code:null})) throw new Error('null accepted');
if (api.validTeamCode({team_code_status:'verified', team_code:'02zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzTFTSet19'})) throw new Error('fake accepted');
const page = {decks:[{id:'ashe'},{id:'jhin'}]};
const meta = {decks:[{id:'ashe', team_code:good.team_code, team_code_status:'verified', difficulty:null, when_to_play:null, mid_board:null},
                     {id:'jhin', team_code:null, team_code_status:'unverified'}]};
if (api.mergeMeta(page, meta) !== 2) throw new Error('merge count');
if (page.decks[0].team_code !== good.team_code) throw new Error('code lost');
if (page.decks[1].team_code !== null) throw new Error('null code filled');
api.markUnavailable(page);
console.log('257b node ok');
"""
    out = subprocess.run(
        ["node", "-e", script, str(ROOT / "site/static/js/tierq-211b-tft.js")],
        capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert "257b node ok" in out.stdout
