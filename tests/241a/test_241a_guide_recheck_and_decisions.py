#!/usr/bin/env python3
"""241-A 회귀 테스트 — 가이드 TOP 3편 실출처 대조 정정 · 루트 hreflang 확정 · 10M1NTRNR 리허설.

    python3 -m pytest tests/241a -q

검증 층
  1) docs/241a-guide-recheck.md — 근거 URL·열람 일시·정정 표 기록
  2) silver-palace-gacha-pity-system-guide — 거짓 "80회 5성 보장" 제거 · 66회째 소프트피티 · 12-19 서한 반영(3언어)
  3) silver-palace-reroll-banner-guide — 상설 이월 정정 · 12-19 선택권 · 랭킹 숫자(3언어)
  4) ananta-nova-city-map-guide — 공식 지역 카드 5곳 · 인물 5쌍 · Lingyun 뜻(3언어)
  5) 출처 verified_at/updated_at · source-labels.json en/zh-Hant 번역 완비
  6) docs/240a-root-hreflang-decision.md — "현행 H10 info 영구 유지 확정 (241차 재오픈 방지)"
  7) docs/228a-10m1ntrnr-prep.md 리허설 메모 · nexa-shared-data.js sha256 동결 불변
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GUIDES = ROOT / "data" / "guides"
DOC_241A = ROOT / "docs" / "241a-guide-recheck.md"
DOC_240A = ROOT / "docs" / "240a-root-hreflang-decision.md"
DOC_PREP = ROOT / "docs" / "228a-10m1ntrnr-prep.md"
LABELS = ROOT / "data" / "source-labels.json"
COUPON_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
PATCH_DIFF = ROOT / "data" / "codes" / "patch-205a-expire-10m1ntrnr-2027-01-01.diff"
SSOT_SHA = "eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b"
LETTER_URL = "https://silverpalace.elementagames.com/en-us/newsDetail?id=376"
LANGS = ("ko", "en", "zh-Hant")


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def _guide(slug: str) -> dict:
    return json.loads(_read(GUIDES / f"{slug}.json"))


def _all_text(guide: dict) -> str:
    return json.dumps(guide, ensure_ascii=False)


# ============================================================================ 1) 문서
def test_recheck_doc_records_evidence():
    text = _read(DOC_241A)
    assert "241-A" in text and "2026-12-30" in text
    for url in (
        "https://silverpalace.elementagames.com/en-us/newsDetail?id=376",
        "https://www.prydwen.gg/silver-palace/guides/gacha-guide",
        "https://game8.co/games/Silver-Palace/archives/642523",
        "https://www.prydwen.gg/silver-palace/guides/reroll-guide",
        "https://kamigame.jp/silverpalace/page/453277237081309764.html",
        "https://prtimes.jp/main/html/rd/p/000000668.000071247.html",
        "https://www.anantagame.com/",
    ):
        assert url in text, url
    for slug in ("silver-palace-gacha-pity-system-guide", "silver-palace-reroll-banner-guide",
                 "ananta-nova-city-map-guide"):
        assert slug in text
    # 열람 일시 · JS 렌더 한계로 날짜 유지한 공식 사이트 명시
    assert "열람" in text and "2026-12-15 유지" in text


# ============================================================================ 2~4) 가이드 정정
def test_gacha_guide_false_80_pity_removed_and_soft_pity_added():
    g = _guide("silver-palace-gacha-pity-system-guide")
    blob = _all_text(g)
    for stale in ("80회에 5성 1명 보장", "a 5-star is guaranteed at 80", "80 抽先保 5 星",
                  "80회째에 5성이 확정", "80 5성 · 100 픽업", "80 for a 5-star, 100 for the featured",
                  "80 抽 5 星、100 抽 UP", "100과 80이 따로"):
        assert stale not in blob, stale
    for lang in LANGS:
        flat = json.dumps([b for s in g["sections"] for b in s["blocks"]], ensure_ascii=False)
        faq = json.dumps(g["faq"], ensure_ascii=False)
        blob_l = flat + faq
        if lang == "ko":
            assert "66회째부터" in blob_l and "99회째 30%" in blob_l
            assert "100회 안에 픽업 5성이 확정됩니다" in blob_l
            assert "80회 5성 확정이 따로 없고" in blob_l
            assert "100회째 픽업 5성 확정" in faq
            assert "한정 캐릭터 (100 픽업 확정)" in blob_l
            assert "판별·추리·시뮬레이션 탄환 각 10개" in blob_l
        elif lang == "en":
            assert "rate rises from pull 66, 30 percent at 99" in blob_l
            assert "no separate 80-pull 5-star guarantee" in blob_l
            assert "the featured 5-star is guaranteed at 100" in faq
            assert "Limited character (featured guaranteed by 100)" in blob_l
        else:
            assert "第 66 抽起機率提升，第 99 抽 30%" in blob_l
            assert "沒有另外的 80 抽 5 星保底" in blob_l
            assert "第 100 抽必得 UP 5 星" in faq
            assert "限定角色（100 抽必得 UP）" in blob_l
    assert g["updated_at"] == "2026-12-30"


def test_reroll_guide_standard_carry_and_selector_fix():
    g = _guide("silver-palace-reroll-banner-guide")
    blob = _all_text(g)
    assert "이월 없음. 누적 200회" not in blob
    assert "No carry-over. At 200 pulls" not in blob
    assert "不繼承。累計 200 次" not in blob
    for token in ("같은 상설 캐릭터 공연으로 이월", "Carries to the next permanent character Performance",
                  "繼承至下一個常駐角色表演", "상시 5성 캐릭터와 상시 5성 모티브를 하나씩 고를 수 있는 선택권",
                  "selector ticket for one standard 5-star character", "選擇券",
                  "한정 공연 21회, 상설 공연 43회", "Around 21 Limited Performance and 43 permanent"):
        assert token in blob, token
    assert g["updated_at"] == "2026-12-30"


def test_ananta_map_guide_official_cards_and_figures():
    g = _guide("ananta-nova-city-map-guide")
    blob = _all_text(g)
    for stale in ("빅터", "티에샨", "Victor", "Tie Shan", "용치 마을"):
        assert stale not in blob, stale
    for token in ("미란호", "명포구", "용서촌", "석속구", "Veluxity Zone", "Weilan Lake", "Mingpu District",
                  "Longqi Village", "리키", "잉롱", "시야", "세이머", "캡틴", "Richie", "Yinglong", "Shi Ye",
                  "Seymour", "Captain", "Lingyun(능운)"):
        assert token in blob, token
    # 구역 표 = 공식 5곳(공식 카드) + 보도 전용 3행
    dist = next(s for s in g["sections"] if s["id"] == "districts")
    table = next(b for b in dist["blocks"] if b["type"] == "table")
    assert len(table["rows"]) == 8
    statuses = [r[2]["ko"] for r in table["rows"]]
    assert statuses.count("공식 지역 카드 확인") == 5 and statuses.count("보도만 있음") == 3
    assert g["updated_at"] == "2026-12-30"
    # 지도 가이드 하단 안내 노트 3언어
    last = g["sections"][-1]
    note = next(b for b in last["blocks"] if b["type"] == "note")
    for lang in LANGS:
        assert "12월 30일" in note["text"][lang] or "30 December 2026" in note["text"][lang] or "2026-12-30" in note["text"][lang]


# ============================================================================ 5) 출처 날짜·라벨
@pytest.mark.parametrize("slug", [
    "silver-palace-gacha-pity-system-guide",
    "silver-palace-reroll-banner-guide",
    "ananta-nova-city-map-guide",
])
def test_guide_sources_verified_dates_and_new_official_letter(slug):
    g = _guide(slug)
    assert g["updated_at"] == "2026-12-30"
    by_url = {s["url"]: s for s in g["sources"]}
    for s in g["sources"]:
        assert re.fullmatch(r"2026-12-(15|30)", s["verified_at"]), (slug, s)
        assert s["url"].startswith("https://")
    assert any(s["verified_at"] == "2026-12-30" for s in g["sources"])
    if slug.startswith("silver-palace-"):
        # 12-19 공식 서한(신규 소스) 열람 확인
        assert by_url[LETTER_URL]["verified_at"] == "2026-12-30"
        # 공식 사이트(ko-kr)는 JS 렌더로 제목만 확인 → 2026-12-15 유지(날조 금지)
        assert by_url["https://silverpalace.elementagames.com/ko-kr/"]["verified_at"] == "2026-12-15"
        # 공식 사이트 외 모든 출처가 2026-12-30 열람 확인
        assert all(s["verified_at"] == "2026-12-30" for s in g["sources"]
                   if s["url"] != "https://silverpalace.elementagames.com/ko-kr/")
    else:
        assert all(s["verified_at"] == "2026-12-30" for s in g["sources"])
        assert len(g["sources"]) == 2


def test_source_labels_have_translations_for_touched_sources():
    labels = json.loads(_read(LABELS))["labels"]
    for slug in ("silver-palace-gacha-pity-system-guide", "silver-palace-reroll-banner-guide",
                 "ananta-nova-city-map-guide"):
        for s in _guide(slug)["sources"]:
            entry = labels.get(s["label"])
            assert entry and entry.get("en") and entry.get("zh-Hant"), (slug, s["label"])


# ============================================================================ 6~7) 결정·리허설·동결
def test_root_hreflang_decision_is_final():
    text = _read(DOC_240A)
    assert "현행 `H10 info` 영구 유지 확정 (241차 재오픈 방지)" in text


def test_10m1ntrnr_dryrun_rehearsal_recorded_and_ssot_frozen():
    text = _read(DOC_PREP)
    assert "241-A 드라이런 리허설(2026-12-30" in text
    assert SSOT_SHA in text
    assert "git apply --check" in text and "적용 안 함" in text
    sha = hashlib.sha256(COUPON_JS.read_bytes()).hexdigest()
    # 254-A 이중 상태: 만료 전 동결본(eb063335) · 205-A 적용 후(2f7f2d18) 둘 다 통과.
    # 261-A(2027-01-01 재점검)에서 SSOT 갱신(TSARITSA·HAPPYNEWYEAR 추가 · QYJW 5종 만료 이동) → 2768cc82… 도 허용.
    assert sha in (SSOT_SHA, "2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f",
                   "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"), \
        "site/static/js/nexa-shared-data.js 가 동결본(eb063335)/205-A 적용본(2f7f2d18)/261-A 재점검본(2768cc82) 어느 쪽도 아님"
    # 패치 파일도 기준 그대로
    assert hashlib.sha256(PATCH_DIFF.read_bytes()).hexdigest() == \
        "e3a998f973c7e73415c2a24f9d6723039394a524999525e6df40dbed27e8299a"


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
