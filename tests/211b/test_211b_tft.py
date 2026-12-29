"""211-B TFT 계약 테스트: 보유 재료 클릭 -> 메타 덱 추천·전환 가이드 + 4x7 미니보드·코스트 테두리.

실제 통합 표면(묶음 A/B/C 통합 후) 기준:
- 마운트: #view-decks 안, #deck-rows보다 앞(첫 화면)에 id="tierq-211b-tft" (구 tierq-211b-tft-tool 금지)
- 에셋: site/static/js/tierq-211b-tft.js · site/static/css/tierq-211b-tft.css 를 페이지가 각 1회 참조
- 결과 영역: JS가 렌더하는 .tq211-summary[data-tq211-summary] aria-live="polite" + [data-tq211-results]
- 재료 버튼: .tq211-comp-main(aria-pressed 토글) + .tq211-step button(개수 ±), 터치 높이 44px 이상
- 추천 카드: 자체 4x7 미니보드(.tq211-board/.tq211-brow 7열/.tq211-bcell) + .tq211-cost-* 테두리
- 전환 가이드: 덱 데이터 early/itemOrder(+lv)를 실제로 사용
- 날조 방지: 근거 개수 표기, 기준일·배치 추정 표기 유지, 미확인·경쟁 브랜드 전면 표기 금지
TIERQ 브랜드 항목은 210-A 범위라 xfail(사유 명시). pytest 없이도
`python3 tests/211b/test_211b_tft.py` 로 직접 실행할 수 있다(xfail은 예상 실패로 집계).
"""
import json
import re
from pathlib import Path

try:
    import pytest
except ImportError:  # pytest 없는 로컬/CI 환경에서도 파일 자체는 읽혀야 한다
    pytest = None

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
DATA = json.loads(PAGE.split('<script id="tft-data" type="application/json">')[1].split("</script>")[0])
JS211 = (ROOT / "site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")
CSS211 = (ROOT / "site/static/css/tierq-211b-tft.css").read_text(encoding="utf-8")
CODE211 = PAGE + JS211
STYLE211 = PAGE + CSS211


def _xfail(reason):
    """210-A 범위 항목: pytest가 있으면 xfail, 없으면 직접 러너가 읽는 표식만 남긴다."""
    def deco(fn):
        fn._211b_xfail_reason = reason
        if pytest is not None:
            return pytest.mark.xfail(reason=reason, strict=False)(fn)
        return fn
    return deco


def _visible_text():
    vis = re.sub(r"<!--.*?-->", "", PAGE, flags=re.S)
    vis = re.sub(r"<script.*?</script>", "", vis, flags=re.S)
    vis = re.sub(r"<style.*?</style>", "", vis, flags=re.S)
    return re.sub(r"<[^>]+>", " ", vis)


def _css_rules(selector):
    return re.findall(re.escape(selector) + r"[^{]*\{([^}]*)\}", STYLE211)


def _min_px(rules, prop):
    vals = [int(v) for rule in rules for v in re.findall(prop + r"\s*:\s*(\d+)px", rule)]
    return vals


# ---------- 데이터 무결성 (회귀 방지) ----------

def test_data_decks_items_components():
    assert len(DATA["decks"]) >= 11
    assert len(DATA["items"]) == 36 and len({i["n"] for i in DATA["items"]}) == 36
    assert len(DATA["components"]) == 8
    pairs = {tuple(sorted((i["a"], i["b"]))) for i in DATA["items"]}
    assert len(pairs) == 36  # 재료 8종 조합 전부, 중복 없음


def test_data_deck_items_map_to_components():
    """재료->덱 추천의 전제: 덱 완성템 이름이 전부 items에 있어 재료로 역산 가능."""
    names = {i["n"] for i in DATA["items"]}
    for deck in DATA["decks"]:
        for unit in deck["units"]:
            for item in unit.get("items", []) + unit.get("itemAlt", []):
                assert item in names, (deck["name"], unit["n"], item)


def test_data_board_positions_and_costs():
    """4x7 미니보드 전제: 전 유닛 pos(행0-3·열0-6, 덱 내 중복 없음)+cost 보유."""
    for deck in DATA["decks"]:
        poss = [u["pos"] for u in deck["units"]]
        assert len(poss) == len(set(poss)), deck["name"]
        for unit in deck["units"]:
            row, col = unit["pos"].split("-")
            assert 0 <= int(row) <= 3 and 0 <= int(col) <= 6, (deck["name"], unit)
            assert unit.get("cost") in (1, 2, 3, 4, 5, 7), (deck["name"], unit)


def test_data_stats_and_guide_fields():
    """추천 근거·전환 가이드 재료: 표본(games)·평균 등수·early/plan/itemOrder 존재."""
    for deck in DATA["decks"]:
        assert deck["stats"]["games"] and deck["stats"]["avg"], deck["name"]
        assert deck.get("early") and deck.get("plan") and deck.get("itemOrder"), deck["name"]
    assert DATA["patch"]["checked"] and DATA["patch"]["currentVersion"]


# ---------- 211-B 신규 계약 (실제 표면) ----------

def test_mount_on_first_screen():
    """재료 진입점이 기본 탭(메타 덱) 첫 화면, 덱 표보다 앞에 정확히 1개 있어야 한다."""
    assert PAGE.count('id="tierq-211b-tft"') == 1
    assert 'id="tierq-211b-tft-tool"' not in PAGE  # 묶음 C 구 마운트 id 잔존 금지
    mount = PAGE.find('id="tierq-211b-tft"')
    assert PAGE.find('id="view-decks"') < mount < PAGE.find('id="deck-rows"')
    assert 'id="tierq-211b-tft-anchor"' in PAGE
    # CLS 예약: 마운트 min-height 규칙이 통일된 id를 가리킨다
    assert re.search(r"#tierq-211b-tft\s*\{[^}]*min-height:\s*\d+px", PAGE)


def test_result_region_live():
    """결과 요약은 JS 렌더 표면에서 aria-live로 알려지고, 결과 목록 영역이 따로 있다."""
    assert 'class="tq211-summary" data-tq211-summary role="status" aria-live="polite"' in JS211
    assert 'class="tq211-results" data-tq211-results' in JS211
    assert 'data-tierq-211b", "tft-material-decks"' in JS211


def test_implementation_marker():
    """신규 JS/CSS 에셋을 페이지가 각 정확히 1회 참조하고, 파일이 비어 있지 않다."""
    assert PAGE.count("assets/js/tierq-211b-tft.js") == 1
    assert PAGE.count("assets/css/tierq-211b-tft.css") == 1
    assert len(JS211) > 10000 and len(CSS211) > 5000
    assert 'MOUNT_ID = "tierq-211b-tft"' in JS211
    assert "211-B" in PAGE


def test_material_buttons_44px():
    """재료 메인 버튼과 개수 ± 버튼 모두 터치 높이 44px 이상(모바일 규칙 포함)."""
    assert "tq211-comp-main" in JS211 and "tq211-step" in JS211
    main_h = _min_px(_css_rules(".tq211-comp-main"), "min-height")
    assert main_h and min(main_h) >= 44, main_h
    step_h = _min_px(_css_rules(".tq211-step button"), "min-height")
    assert step_h and min(step_h) >= 44, step_h
    # 초기화·더보기·상세 버튼도 44px
    for sel in (".tq211-reset", ".tq211-more", ".tq211-open"):
        vals = _min_px(_css_rules(sel), "min-height")
        assert vals and min(vals) >= 44, (sel, vals)


def test_material_buttons_pressed_state():
    """재료 선택 상태가 aria-pressed로 노출·갱신돼야 한다."""
    assert 'class="tq211-comp-main" data-tq211-toggle=' in JS211
    assert 'aria-pressed="false"' in JS211
    assert 'setAttribute("aria-pressed", n > 0 ? "true" : "false")' in JS211


def test_recommendation_uses_miniboard_with_cost():
    """추천 카드가 자체 4행x7열 미니보드와 코스트 테두리(1~5·7)를 쓴다."""
    assert "tq211-board" in JS211 and "tq211-brow" in JS211 and "tq211-bcell" in JS211
    assert "for (var r = 0; r < 4; r++)" in JS211
    assert "for (var c = 0; c < 7; c++)" in JS211
    assert re.search(r"\.tq211-brow\s*\{[^}]*repeat\(7,", CSS211)
    assert "tq211-cost-" in JS211  # costClass()
    for cost in (1, 2, 3, 4, 5, 7):
        assert f".tq211-cost-{cost}" in CSS211
    assert "테두리 = 코스트" in JS211  # 범례로 의미 전달


def test_transition_guide_fields_used():
    """전환 가이드가 덱 데이터(early/itemOrder/plan 중 2개 이상)를 실제로 쓴다."""
    used = [f for f in ("early", "itemOrder", "plan", "boardTip") if f"d.{f}" in JS211]
    assert len(used) >= 2, used
    assert "전환 가이드" in JS211 and "초반" in JS211 and "아이템 순서" in JS211


def test_recommendation_shows_evidence_counts():
    """날조 방지: 추천 근거(지금 완성 n/m개·재료 겹침·1개 더면)가 수치로 드러나야 한다."""
    assert re.search(r"지금 완성.*craftableCount.*/.*totalItems.*개", JS211)
    assert re.search(r"재료 겹침.*overlap.*/.*demandTotal.*개", JS211)
    assert "재료 1개 더면" in JS211
    # 동시 완성 최대 개수(정확 탐색) 규칙이 화면 문구로도 설명된다
    assert "겹쳐 쓰지 않고 동시에 완성할 수 있는 개수" in JS211


def test_honesty_labels_kept():
    """기준일·표본·배치 추정 표기 유지, 미확인 표기 금지."""
    assert DATA["patch"]["checked"] in PAGE
    assert "분석 보드" in PAGE or "표본" in PAGE
    assert "배치 추정" in PAGE
    assert "미확인" not in _visible_text()


def test_no_competitor_brand_front():
    vis = _visible_text()
    for brand in ("lolchess", "MetaTFT", "OP.GG", "op.gg", "PS순", "tactics.tools"):
        assert brand not in vis, brand


@_xfail("TFT 페이지 TIERQ 브랜드 전면 반영은 210-A 범위 — 211-B에서는 구 브랜드 잔존을 고치지 않는다")
def test_tierq_brand_on_tft_page():
    """208/209 TIERQ 리브랜드가 TFT 페이지에도 반영돼야 한다(구 브랜드 잔존 금지)."""
    assert "TIERQ" in PAGE
    assert 'content="NEXA"' not in PAGE  # og:site_name
    assert "NEXA 홈" not in PAGE and ">NEXA<" not in PAGE


if __name__ == "__main__":
    passed = xfailed = 0
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        reason = getattr(fn, "_211b_xfail_reason", None)
        try:
            fn()
        except AssertionError:
            if reason:
                xfailed += 1
                print(f"XFAIL {name}: {reason}")
                continue
            raise
        if reason:
            print(f"XPASS {name} (xfail 사유 해소 — 표식 제거 필요): {reason}")
        passed += 1
        print(f"PASS {name}")
    print(f"211b: {passed} passed, {xfailed} xfailed")
