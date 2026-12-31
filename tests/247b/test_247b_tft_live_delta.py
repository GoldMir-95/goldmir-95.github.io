"""247-B: 246-B(PR #421 병합) 위 라이브 계약 델타 가드.

라이브 API 실측(2026-12-31): deltas[].summary에 덱 이름 없음,
checked_age_min은 캐시 시점 고정, decks 빈 배열이면 LIVE 오표시 위험.
"""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = (ROOT / "site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")

def test_age_prefers_as_of_over_cached_checked_age():
    body = JS.split("function ageMinutes")[1].split("function ageLabel")[0]
    assert body.index("Date.parse(data.as_of)") < body.index("data.checked_age_min")

def test_valid_live_requires_nonempty_decks():
    assert "data.decks.length > 0" in JS

def test_delta_chip_includes_deck_name():
    assert 'd.name_ko + " · " + d.summary' in JS

def test_manual_refresh_uses_fresh_param():
    assert 'API_URL + "?fresh=1"' in JS

def test_frozen_and_forbidden_untouched_markers():
    assert "nexa-shared-data" not in JS

def test_deck_row_stats_live_replacement():
    assert "function liveStatText(deck)" in JS
    assert 'var keys = ["avg", "pick", "win", "top4"]' in JS
    assert "liveStatText: liveStatText" in JS
    # null 지표는 교체하지 않음: isFinite 가드 4종
    for f in ("deck.avg", "deck.pick_rate", "deck.win_rate", "deck.top4_rate"):
        assert f"{f} != null && isFinite({f})" in JS

def main():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print("PASS", fn.__name__)
    print(f"{len(fns)} passed")

if __name__ == "__main__":
    main()
