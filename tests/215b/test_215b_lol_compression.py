"""215-B: LoL 세로 압축·점프바·도감 기본탭·CLS 예약·표본 적음 배지."""
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
LOL = (ROOT/"site/extra/lol/index.html").read_text(encoding="utf-8")
SOLO_JS = (ROOT/"site/static/js/lol-solo.js").read_text(encoding="utf-8")
SOLO_CSS = (ROOT/"site/static/css/lol-solo.css").read_text(encoding="utf-8")
TOOL_CSS = (ROOT/"site/static/css/tool-pages.css").read_text(encoding="utf-8")

def test_compact_scroll_caps_both_grids_mobile():
    assert "#champ-grid{max-height:min(62vh,560px);overflow-y:auto" in LOL
    assert "#b074-all-grid{max-height:min(52vh,440px);overflow-y:auto" in LOL
    # 209-B 빈 상태 예약 유지 (max-height가 빈/채운 상태 동일 캡 -> CLS 유지)
    assert "@media (max-width:700px){#champ-grid:empty{min-height:3380px}}" in LOL
    assert "#b074-all-grid:not(.b209b-filled){min-height:150vh" in LOL

def test_expand_buttons():
    assert LOL.count('data-b215-expand=') == 2
    assert "function toggle215Expand" in LOL
    assert ".b215-expanded{max-height:none" in LOL or "b215-expanded{max-height:none" in LOL

def test_jumpbar_top_on_mobile():
    m = LOL[LOL.index("215-B P0"):]
    assert '#view-mayhem>[data-068d="flow"]{order:1}' in m
    assert "#view-mayhem>.champ-pick{order:2}" in m
    assert "#view-mayhem>.cmp-card{order:3}" in m

def test_augments_default_dex_aug_q_visible():
    assert 'id="view-augments" role="tabpanel" aria-labelledby="tab-mayhem" hidden data-sub="dex"' in LOL
    assert 'data-sub-key="dex" aria-pressed="true"' in LOL
    assert 'id="aug-q"' in LOL
    assert "setSub099b('view-augments', 'dex')" in LOL  # gotoAugRec

def test_cls_reserves():
    assert ".cmp-card .cmp-top{min-height:82px" in LOL
    assert ".cmp-card #slots.slots{min-height:196px" in LOL
    assert '[data-tool-content="lol-aram-augment-tier"] > .nx-cb { min-height: 720px' in TOOL_CSS

def test_low_sample_badge():
    assert "row.low_sample === true" in SOLO_JS
    assert "n < 2000" in SOLO_JS
    assert "표본 적음" in SOLO_JS
    assert "lowSampleBadge(m)" in SOLO_JS
    assert "lowSampleBadge(measuredById[c.id])" in SOLO_JS
    assert "duoHtml(c)" in SOLO_JS
    assert ".lsx-badge.is-low-sample" in SOLO_CSS

def test_no_localstorage_key_change():
    assert "nexa:lol-favs" in SOLO_JS and "nexa:lol-recent" in SOLO_JS
