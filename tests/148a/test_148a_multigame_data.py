"""148-A — 6대 계산기·포켓몬·아크 실데이터 무결성 + dist/ 신선도 사전 가드 회귀 테스트.

    python3 -m pytest tests/148a/ -v

네트워크를 쓰지 않는다(CI 안정). 저장소 안의 SSOT 만 대조한다.
  1) 계산기 문서 블록(docs/096a·097a·099a·100a·101a·105b) ↔ data/tool-pages.json ↔ 허브 SSOT
     ↔ scripts/tool_content.py 검증기(별도 복사 없이 원본 그대로 호출)
  2) 원신·스타레일·명조·메이플 천장/재화/확률 상수 · 패치 버전 · 공식 출처 URL
  3) 실버 팰리스 천장/활력 계산기(허브 인라인 + data/game-data/silver-palace/facts.json) ↔ 가이드
  4) 포켓몬 18타입 상성 매트릭스(방어→공격 정본) · 싱글 TOP 10 · 스피드 계산기 종족값 SSOT
  5) 아크 레이더스 #arc-data v2 스키마/무결성(scripts/patch_pipeline_check.py --strict 재사용)
  6) dist/ 추적 해제 대비 신선도 가드(tests/dist_guard.py) · 전환 절차서(docs/148a-...) 핵심 조항
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import tool_content as tc  # noqa: E402
from dist_guard import dist_state, skip_reason  # noqa: E402

DOC_148A = ROOT / "docs" / "148a-dist-gitignore-and-pr-merge-plan.md"
DIST_GUARD = ROOT / "tests" / "dist_guard.py"

# 계산기 문서 블록 10종 — (문서, 마커 prefix)
CALC_SPECS = {
    "genshin-resin-calculator": ("docs/096a-next-seo-data.md", "096A"),
    "starrail-trailblaze-power-calculator": ("docs/096a-next-seo-data.md", "096A"),
    "wuwa-waveplate-calculator": ("docs/097a-next-seo-data.md", "097A"),
    "pokemon-speed-calculator": ("docs/097a-next-seo-data.md", "097A"),
    "maplestory-boss-crystal-calculator": ("docs/099a-next-seo-data.md", "099A"),
    "arc-raiders-weapon-loadout-tier": ("docs/100a-next-seo-data.md", "100A"),
    "genshin-pity-calculator": ("docs/101a-next-seo-data.md", "101A"),
    "starrail-warp-calculator": ("docs/101a-next-seo-data.md", "101A"),
    "maplestory-starforce-calculator": ("docs/105b-starforce-convene-data.md", "102A"),
    "wuwa-convene-calculator": ("docs/105b-starforce-convene-data.md", "102A"),
}

# 공식 출처 호스트(게임별). official:true 인 사실은 이 중 하나를 최소 1개 인용해야 한다.
OFFICIAL_HOSTS = {
    "genshin-resin-calculator": ("hoyoverse.com", "hoyolab.com"),
    "genshin-pity-calculator": ("hoyoverse.com", "hoyolab.com"),
    "starrail-trailblaze-power-calculator": ("hoyoverse.com", "hoyolab.com"),
    "starrail-warp-calculator": ("hoyoverse.com", "hoyolab.com"),
    "wuwa-waveplate-calculator": ("kurogames.com",),
    "wuwa-convene-calculator": ("kurogames.com",),
    "maplestory-boss-crystal-calculator": ("nexon.com",),
    "maplestory-starforce-calculator": ("nexon.com",),
    "pokemon-speed-calculator": (
        "pokemon.com", "pokemon-home.com", "pokemonkorea.co.kr",
        "pokemonchampions.jp", "pokemon-support.com",
    ),
    "arc-raiders-weapon-loadout-tier": ("arcraiders.com",),
}

URL_RE = re.compile(r"^https://[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9-]+)+(?::\d+)?(?:/[^\s\"'<>]*)?$")

# 포켓몬 18타입 상성 — chart[방어타입][공격타입] = 배율(1은 생략). 정본 표 그대로.
POKEMON_TYPES = ["노말", "불꽃", "물", "전기", "풀", "얼음", "격투", "독", "땅", "비행",
                 "에스퍼", "벌레", "바위", "고스트", "드래곤", "악", "강철", "페어리"]
POKEMON_CANONICAL_CHART = {
    "노말": {"격투": 2, "고스트": 0},
    "불꽃": {"불꽃": 0.5, "물": 2, "풀": 0.5, "얼음": 0.5, "땅": 2, "벌레": 0.5, "바위": 2, "강철": 0.5, "페어리": 0.5},
    "물": {"불꽃": 0.5, "물": 0.5, "전기": 2, "풀": 2, "얼음": 0.5, "강철": 0.5},
    "전기": {"전기": 0.5, "땅": 2, "비행": 0.5, "강철": 0.5},
    "풀": {"불꽃": 2, "물": 0.5, "전기": 0.5, "풀": 0.5, "얼음": 2, "독": 2, "땅": 0.5, "비행": 2, "벌레": 2},
    "얼음": {"불꽃": 2, "얼음": 0.5, "격투": 2, "바위": 2, "강철": 2},
    "격투": {"비행": 2, "에스퍼": 2, "벌레": 0.5, "바위": 0.5, "악": 0.5, "페어리": 2},
    "독": {"풀": 0.5, "격투": 0.5, "독": 0.5, "땅": 2, "에스퍼": 2, "벌레": 0.5, "페어리": 0.5},
    "땅": {"물": 2, "전기": 0, "풀": 2, "얼음": 2, "독": 0.5, "바위": 0.5},
    "비행": {"전기": 2, "풀": 0.5, "얼음": 2, "격투": 0.5, "땅": 0, "벌레": 0.5, "바위": 2},
    "에스퍼": {"격투": 0.5, "에스퍼": 0.5, "벌레": 2, "고스트": 2, "악": 2},
    "벌레": {"불꽃": 2, "풀": 0.5, "격투": 0.5, "땅": 0.5, "비행": 2, "바위": 2},
    "바위": {"노말": 0.5, "불꽃": 0.5, "물": 2, "풀": 2, "격투": 2, "독": 0.5, "땅": 2, "비행": 0.5, "강철": 2},
    "고스트": {"노말": 0, "격투": 0, "독": 0.5, "벌레": 0.5, "고스트": 2, "악": 2},
    "드래곤": {"불꽃": 0.5, "물": 0.5, "전기": 0.5, "풀": 0.5, "얼음": 2, "드래곤": 2, "페어리": 2},
    "악": {"격투": 2, "에스퍼": 0, "벌레": 2, "고스트": 0.5, "악": 0.5, "페어리": 2},
    "강철": {"노말": 0.5, "불꽃": 2, "풀": 0.5, "얼음": 0.5, "격투": 2, "독": 0, "땅": 2, "비행": 0.5,
             "에스퍼": 0.5, "벌레": 0.5, "바위": 0.5, "드래곤": 0.5, "강철": 0.5, "페어리": 0.5},
    "페어리": {"격투": 0.5, "독": 2, "벌레": 0.5, "드래곤": 0, "악": 0.5, "강철": 2},
}


# --------------------------------------------------------------------------- #
# 로더·헬퍼
# --------------------------------------------------------------------------- #
def load_block(tool_id: str) -> tuple[dict, list]:
    doc, prefix = CALC_SPECS[tool_id]
    text = (ROOT / doc).read_text(encoding="utf-8")
    return tc.extract_doc_blocks(text, tool_id, tool_id, prefix=prefix, doc_name=doc)


def hub_json(hub: str, block_id: str) -> dict:
    html = (ROOT / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")
    for m in re.finditer(r"<script([^>]*)>(.*?)</script>", html, re.S):
        attrs = m.group(1)
        if "application/json" in attrs and f'id="{block_id}"' in attrs:
            return json.loads(m.group(2))
    raise AssertionError(f"<script id={block_id!r}> JSON 블록이 {hub} 허브에 없습니다")


def hub_html(hub: str) -> str:
    return (ROOT / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")


def fact(data: dict, key: str) -> dict:
    node = (data.get("facts") or {}).get(key)
    assert isinstance(node, dict) and "value" in node, f"facts.{key} 없음"
    return node


def collect_urls(node) -> list[str]:
    out: list[str] = []
    if isinstance(node, dict):
        for v in node.values():
            out += collect_urls(v)
    elif isinstance(node, list):
        for v in node:
            out += collect_urls(v)
    elif isinstance(node, str) and node.startswith("http"):
        out.append(node)
    return out


def is_valid_https(url: str) -> bool:
    if not URL_RE.fullmatch(url) or any(ch.isspace() for ch in url) or "{{" in url:
        return False
    p = urlparse(url)
    return p.scheme == "https" and bool(p.netloc) and "." in p.netloc


def js_obj_to_json(text: str) -> dict:
    """허브 인라인 JS 객체 리터럴(숫자 키)을 JSON 으로 읽는다 — 값은 그대로, 키만 따옴표 처리."""
    return json.loads(re.sub(r"(\d+)\s*:", r'"\1":', text))


# --------------------------------------------------------------------------- #
# 1. 계산기 도구 등록 ↔ 문서 블록 SSOT
# --------------------------------------------------------------------------- #
def test_calculator_tool_pages_registered():
    tools = json.loads((ROOT / "data" / "tool-pages.json").read_text(encoding="utf-8"))["tools"]
    by_id = {t["id"]: t for t in tools}
    for tid in CALC_SPECS:
        data, _faq = load_block(tid)
        tool = by_id.get(tid)
        assert tool is not None, f"{tid}: data/tool-pages.json 에 없음"
        assert tool["status"] == "published", tid
        assert tool["hub"] == data["hub"] and tool["slug"] == data["slug"], tid
        assert f"/{tool['hub']}/{tool['slug']}/" == data.get("url", f"/{tool['hub']}/{tool['slug']}/"), tid
        assert (tool.get("content") or {}).get("renderer") == tid, tid
        assert (tool.get("content") or {}).get("source", {}).get("block"), tid
    # 포켓몬 상성 계산기(별도 도구, #pkm-data SSOT)도 published
    ptype = by_id["pokemon-type-calculator"]
    assert ptype["status"] == "published" and ptype["hub"] == "pokemon"
    assert ptype["content"]["renderer"] == "pokemon-type-chart"
    assert ptype["content"]["source"]["block"] == "pkm-data"


def test_all_ten_calculator_blocks_validate_with_production_validators():
    """빌드가 쓰는 검증기를 그대로 호출해 10종 전부 예외 없이 통과해야 한다."""
    pkm = hub_json("pokemon", "pkm-data")
    maple = hub_json("maplestory", "maple-data")
    arc = hub_json("arc-raiders", "arc-data")

    d, f = load_block("genshin-resin-calculator")
    assert tc.validate_stamina(d, f, tool_id="genshin-resin-calculator", label="gi-resin")["cap"] == 200
    d, f = load_block("starrail-trailblaze-power-calculator")
    assert tc.validate_stamina(d, f, tool_id="starrail-trailblaze-power-calculator", label="sr-tb")["cap"] == 300
    d, f = load_block("wuwa-waveplate-calculator")
    assert tc.validate_waveplate(d, f, label="wuwa-wp")["cap"] == 240
    d, f = load_block("pokemon-speed-calculator")
    v = tc.validate_speed(pkm, d, f, label="pkm-spd")
    assert len(v["mons"]) == 42
    d, f = load_block("maplestory-boss-crystal-calculator")
    assert tc.validate_maple_boss(maple, d, f, label="maple-boss")["bosses"]
    d, f = load_block("genshin-pity-calculator")
    assert len(tc.validate_pity(d, f, tool_id="genshin-pity-calculator", label="gi-pity")["examples"]) >= 3
    d, f = load_block("starrail-warp-calculator")
    assert len(tc.validate_pity(d, f, tool_id="starrail-warp-calculator", label="sr-warp")["examples"]) >= 3
    d, f = load_block("maplestory-starforce-calculator")
    assert len(tc.validate_starforce(d, f, label="maple-sf")["table_rows"]) == 20
    d, f = load_block("wuwa-convene-calculator")
    assert tc.validate_convene(d, f, label="wuwa-cv")["hard"] == 80
    d, f = load_block("arc-raiders-weapon-loadout-tier")
    assert len(tc.validate_arc(arc, d, f, label="arc")["weapons"]) == 26


# --------------------------------------------------------------------------- #
# 2. 원신 · 스타레일 — 재화/천장 상수 · 확률 · 패치 버전
# --------------------------------------------------------------------------- #
def test_genshin_resin_and_pity_integrity():
    resin, _ = load_block("genshin-resin-calculator")
    f = resin["facts"]
    assert fact(resin, "cap")["value"] == 200 and fact(resin, "cap")["official"] is True
    assert fact(resin, "cap_legacy")["value"] == 160
    assert fact(resin, "minutes_per_point")["value"] == 8
    assert fact(resin, "daily_regen")["value"] == 180 and fact(resin, "daily_regen")["official"] is False
    assert fact(resin, "full_from_zero_minutes")["value"] == 1600
    assert fact(resin, "refill_item")["value"] == 60
    assert fact(resin, "primogem_costs")["value"] == [50, 100, 100, 150, 200, 200]
    assert fact(resin, "hard_cap")["value"] == 2000
    assert {k: f["costs"][k]["value"] for k in f["costs"]} == {
        "domain": 20, "ley_line": 20, "field_boss": 40, "weekly_boss_first3": 30,
        "weekly_boss_after": 60, "condensed_craft": 40, "condensed_cap": 5,
    }
    assert resin["checked_at"] == "2026-12-23"
    assert "160→200" in fact(resin, "cap")["note"] and "4.7" in fact(resin, "cap")["note"]

    pity, faq = load_block("genshin-pity-calculator")
    meta = pity["data_meta"]
    assert meta["patch_current"] == "7.3"
    assert meta["hard_pity"] == {"character_event": 90, "weapon_event": 80, "standard": 90, "four_star": 10}
    assert meta["primogems_per_wish"] == 160
    assert pity["checked_at"] == "2026-12-24" and pity["faq_count"] == len(faq) == 7
    g = pity["facts"]
    assert fact(pity, "character_event_5star_base_rate_pct")["value"] == 0.6
    assert fact(pity, "character_event_5star_consolidated_rate_pct")["value"] == 1.6
    assert fact(pity, "character_event_5star_hard_pity")["value"] == 90
    assert fact(pity, "character_event_4star_base_rate_pct")["value"] == 5.1
    assert fact(pity, "character_event_4star_consolidated_rate_pct")["value"] == 13.0
    assert fact(pity, "character_event_4star_hard_pity")["value"] == 10
    assert fact(pity, "character_event_featured_base_pct")["value"] == 50.0
    assert fact(pity, "capturing_radiance_base_rate_pct")["value"] == 0.018
    assert fact(pity, "capturing_radiance_featured_consolidated_pct")["value"] == 55.0
    assert fact(pity, "capturing_radiance_guaranteed_after_consecutive_losses")["value"] == 3
    assert fact(pity, "character_event_featured_consolidated_rate_pct")["value"] == 1.103
    assert fact(pity, "weapon_event_5star_base_rate_pct")["value"] == 0.7
    assert fact(pity, "weapon_event_5star_consolidated_rate_pct")["value"] == 1.85
    assert fact(pity, "weapon_event_5star_hard_pity")["value"] == 80
    assert fact(pity, "weapon_event_featured_pct")["value"] == 75.0
    assert fact(pity, "epitomized_path_max_fate_points")["value"] == 1
    assert fact(pity, "standard_5star_base_rate_pct")["value"] == {"character": 0.3, "weapon": 0.3, "total": 0.6}
    # 공식 확률의 역수(계산값)와 official:false 구분
    assert fact(pity, "wish_cost_primogems")["value"] == 160 and g["wish_cost_primogems"]["official"] is False
    assert fact(pity, "expected_wishes_per_5star")["value"] == 62.5
    assert fact(pity, "expected_wishes_per_featured_5star")["value"] == 90.7
    assert round(100 / 1.6, 1) == 62.5 and round(100 / 1.103, 1) == 90.7
    assert fact(pity, "soft_pity_character_start")["value"] == 74
    assert fact(pity, "soft_pity_weapon_start")["value"] == 63
    assert g["soft_pity_character_start"]["official"] is False and g["soft_pity_weapon_start"]["official"] is False
    # 공식 출처(확률 공시 페이지) 인용
    assert any("genshin.hoyoverse.com/ko/news/public" in u
               for u in fact(pity, "character_event_5star_base_rate_pct")["sources"])
    # 허브 표기 버전 == 문서 패치 버전
    assert "현재 버전은 7.3" in hub_html("genshin")
    assert "7.3" in pity["game_version_context"]


def test_starrail_trailblaze_and_warp_integrity():
    tb, _ = load_block("starrail-trailblaze-power-calculator")
    f = tb["facts"]
    assert fact(tb, "cap")["value"] == 300 and fact(tb, "cap")["official"] is True
    assert "240→300" in fact(tb, "cap")["note"] and "3.0" in fact(tb, "cap")["note"]
    assert fact(tb, "minutes_per_point")["value"] == 6
    assert fact(tb, "daily_regen")["value"] == 240
    assert fact(tb, "full_from_zero_minutes")["value"] == 1800
    assert fact(tb, "reserve_minutes_per_point")["value"] == 18
    assert fact(tb, "reserve_cap")["value"] == 2400
    assert fact(tb, "reserve_withdraw_max")["value"] == 300
    assert fact(tb, "refill_item")["value"] == 60
    assert fact(tb, "primogem_costs")["value"] == [50, 75, 75, 100, 100, 150, 150, 200]
    assert {k: f["costs"][k]["value"] for k in f["costs"]} == {
        "cavern_relic": 40, "planar_ornament": 40, "echo_of_war_weekly": 30,
    }
    assert tb["checked_at"] == "2026-12-23"

    warp, faq = load_block("starrail-warp-calculator")
    meta = warp["data_meta"]
    assert meta["patch_current"] == "4.8"
    assert meta["hard_pity"] == {"character_event": 90, "light_cone_event": 80, "standard": 90,
                                  "departure": 50, "four_star": 10}
    assert meta["stellar_jade_per_warp"] == 160
    assert warp["checked_at"] == "2026-12-24" and warp["faq_count"] == len(faq) == 8
    w = warp["facts"]
    assert fact(warp, "character_event_5star_base_rate_pct")["value"] == 0.6
    assert fact(warp, "character_event_5star_consolidated_rate_pct")["value"] == 1.6
    assert fact(warp, "character_event_5star_hard_pity")["value"] == 90
    assert fact(warp, "character_event_4star_base_rate_pct")["value"] == 5.1
    assert fact(warp, "character_event_4star_consolidated_rate_pct")["value"] == 13.0
    assert fact(warp, "character_event_4star_hard_pity")["value"] == 10
    assert fact(warp, "character_event_featured_pct")["value"] == 50.0
    assert fact(warp, "character_event_featured_consolidated_rate_pct")["value"] == 1.113
    assert fact(warp, "light_cone_event_5star_base_rate_pct")["value"] == 0.8
    assert fact(warp, "light_cone_event_5star_consolidated_rate_pct")["value"] == 1.87
    assert fact(warp, "light_cone_event_5star_hard_pity")["value"] == 80
    assert fact(warp, "light_cone_event_4star_base_rate_pct")["value"] == 6.6
    assert fact(warp, "light_cone_event_4star_consolidated_rate_pct")["value"] == 14.8
    assert fact(warp, "light_cone_event_featured_pct")["value"] == 75.0
    assert fact(warp, "light_cone_event_featured_consolidated_rate_pct")["value"] == 1.534
    assert fact(warp, "departure_warp_hard_pity")["value"] == 50
    assert fact(warp, "standard_5star_base_rate_pct")["value"] == {"character": 0.3, "light_cone": 0.3, "total": 0.6}
    assert fact(warp, "stellar_jade_per_warp")["value"] == 160 and w["stellar_jade_per_warp"]["official"] is False
    assert fact(warp, "expected_warps_per_5star_character")["value"] == 62.5
    assert fact(warp, "expected_warps_per_featured_character")["value"] == 89.9
    assert fact(warp, "soft_pity_character_start")["value"] == 74 and fact(warp, "soft_pity_light_cone_start")["value"] == 66
    assert w["soft_pity_character_start"]["official"] is False
    assert "4.8 버전이 개막" in hub_html("starrail")
    assert "4.8" in warp["game_version_context"]


# --------------------------------------------------------------------------- #
# 3. 명조 — 웨이브플레이트 · 튜닝(천장) / 메이플 — 결정석 · 스타포스
# --------------------------------------------------------------------------- #
def test_wuwa_waveplate_and_convene_integrity():
    wp, _ = load_block("wuwa-waveplate-calculator")
    f = wp["facts"]
    assert fact(wp, "cap")["value"] == 240 and fact(wp, "minutes_per_point")["value"] == 6
    assert fact(wp, "full_from_zero_minutes")["value"] == 1440
    assert fact(wp, "crystal_minutes_per_point")["value"] == 12
    assert fact(wp, "crystal_cap")["value"] == 480
    assert fact(wp, "crystal_full_from_zero_minutes")["value"] == 5760
    assert fact(wp, "crystal_solvent")["value"] == 60
    das = f["daily_activity_spend"]
    assert das["spend"] == 180 and das["points"] == 60 and das["official"] is True
    assert {k: f["costs"][k]["value"] for k in f["costs"]} == {
        "simulation": 40, "forgery": 40, "boss": 60, "weekly": 60, "tacet_field": 60,
    }
    assert fact(wp, "astrite_refill_cumulative")["value"] == [60, 120, 240, 360, 480, 600]
    assert wp["checked_at"] == "2026-12-23"
    assert wp["game_version_context"].startswith("명조 4.0 개막(2026-12-22)")

    cv, faq = load_block("wuwa-convene-calculator")
    meta = cv["data_meta"]
    assert meta["official_source"] == "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
    assert meta["official_published"] == "24.05.22"
    assert meta["official_five_star_base_pct"] == 0.8 and meta["official_five_star_average_pct"] == 1.8
    assert meta["official_hard_pity"] == 80
    assert meta["official_four_star_base_pct"] == 6.0 and meta["official_four_star_average_pct"] == 12.0
    assert meta["official_four_star_guarantee"] == 10 and meta["official_three_star_base_pct"] == 93.2
    assert meta["official_resonator_featured_share_pct"] == 50 and meta["official_weapon_featured_share_pct"] == 100
    assert cv["checked_at"] == "2026-12-24" and len(faq) == 7
    assert fact(cv, "five_star_base_rate")["value"] == 0.8 and fact(cv, "five_star_base_rate")["official"] is True
    assert fact(cv, "five_star_average_rate")["value"] == 1.8
    assert fact(cv, "five_star_hard_pity")["value"] == 80
    assert fact(cv, "four_star_base_average_guarantee")["value"] == {"base_pct": 6.0, "average_pct": 12.0, "guarantee_every": 10}
    assert fact(cv, "three_star_base_rate")["value"] == 93.2
    assert fact(cv, "astrite_per_pull_160")["value"] == 160 and fact(cv, "astrite_per_pull_160")["official"] is False
    assert fact(cv, "soft_pity_start_around_66")["value"] == 66 and fact(cv, "soft_pity_start_around_66")["official"] is False
    assert fact(cv, "expected_average_pulls")["value"] == 55.56 and round(100 / 1.8, 2) == 55.56
    assert fact(cv, "novice_utterance_of_marvels")["value"]["max_convenes"] == 50
    assert fact(cv, "beginner_choice_convene")["value"]["max_convenes"] == 80
    assert "4.0 개막" in hub_html("wuwa") and "명조 4.0 개막(2026-12-22)" in cv["game_version_context"]


def test_maplestory_boss_crystal_and_starforce_integrity():
    maple = hub_json("maplestory", "maple-data")
    patch = maple["patch"]
    assert patch == {"current": "1.2.422(5)", "since": "2026-12-26", "dataBasis": "1.2.421",
                     "checked": "2026-12-23", "source": "https://maplestory.nexon.com/News/Notice/150701"}

    boss, faq = load_block("maplestory-boss-crystal-calculator")
    meta = boss["data_meta"]
    assert meta["patch_current"] == "1.2.422(5)" and meta["patch_current_since"] == "2026-12-26"
    assert meta["hub_data_basis"] == "1.2.421" and meta["hub_checked"] == "2026-12-23"
    assert (meta["boss_total"], meta["weekly_count"], meta["monthly_count"]) == (56, 54, 2)
    assert meta["weekly_counted_top"] == 12 and meta["party_options"] == [1, 2, 4, 6]
    assert (meta["official_price_count"], meta["community_only_price_count"]) == (48, 8)
    assert boss["checked_at"] == "2026-12-24" and len(faq) == 5

    bosses = maple["bosses"]
    assert len(bosses) == 56
    assert sum(1 for b in bosses if b.get("cyc") == "month") == 2
    assert sum(1 for b in bosses if b.get("cyc") != "month") == 54
    hub_prices = {f"{b['n']}|{b['d']}": b["v"] for b in bosses}
    prices = boss["prices"]
    assert prices["checked_at"] == "2026-12-24"
    assert len(prices["official_9_17"]) == 46 and len(prices["official_10_22"]) == 2 and len(prices["community_only"]) == 8
    merged = {**prices["official_9_17"], **prices["official_10_22"], **prices["community_only"]}
    assert merged == hub_prices, "문서 결정석 가격표가 #maple-data 와 다릅니다"
    # 공지로 확인된 가격: 9-17 46종 + 10-22 교체 2종 = 48
    official = {**prices["official_9_17"], **prices["official_10_22"]}
    assert len(official) == 48 and official["카링|익스트림"] == 4845000000 and official["유피테르|하드"] == 5387000000
    assert official["검은 마법사|하드"] == 465000000 and official["검은 마법사|익스트림"] == 5680000000
    # 상위 참고표: 값 내림차순 + 허브 값과 일치
    top = prices["top_reference"]
    assert len(top) >= 5
    assert [t["v"] for t in top] == sorted((t["v"] for t in top), reverse=True)
    for t in top[:5]:
        assert hub_prices[f"{t['boss']}|{t['difficulty']}"] == t["v"]
    assert fact(boss, "weekly_sale_limit_per_mapleid_90")["value"] == 90
    assert fact(boss, "weekly_clear_limit_per_character_12")["value"] == 12
    assert fact(boss, "community_only_prices_count")["value"] == 8

    sf, sfaq = load_block("maplestory-starforce-calculator")
    sm = sf["data_meta"]
    assert sm["patch_current"] == "1.2.422(5)" and sm["patch_current_since"] == "2026-12-26"
    assert sm["hub_data_basis"] == "1.2.421" and sm["hub_checked"] == "2026-12-23"
    assert sm["equipment_levels"] == [140, 150, 160, 200, 250] and sm["max_star_general"] == 30
    assert sm["default_state"] == {"lv": 160, "from": 17, "to": 22, "disc": 0, "starCatch": True,
                                   "shining": False, "destroy30": False, "free": False, "safeguard": False}
    assert sf["checked_at"] == "2026-12-24" and len(sfaq) == 6
    rows = sf["starforce_table"]
    assert [r["from"] for r in rows] == list(range(10, 30)) and [r["to"] for r in rows] == list(range(11, 31))
    for r in rows:
        assert abs(r["success_pct"] + r["maintain_pct"] + r["destroy_pct"] - 100) < 1e-9
        assert r["official"] is (r["from"] >= 15)
    # 공식 표(15~29) == 문서 facts == 허브 인라인 BASE[15..29]
    html = hub_html("maplestory")
    m = re.search(r"var BASE = \[(.*?)\];", html, re.S)
    assert m, "허브 BASE 인라인 스타포스 표를 찾지 못했습니다"
    base = json.loads("[" + m.group(1) + "]")
    assert len(base) == 30
    for r in rows:
        hub_row = base[r["from"]]
        assert [r["success_pct"], r["maintain_pct"], r["destroy_pct"]] == hub_row, r["from"]
        off = fact(sf, "official_rate_table_15_to_29")["value"].get(str(r["from"]))
        if r["from"] >= 15:
            assert off == {"success_pct": r["success_pct"], "maintain_pct": r["maintain_pct"],
                           "destroy_pct": r["destroy_pct"]}, r["from"]
        else:
            assert off is None
    # DIV · STATS 허브 == 문서
    md = re.search(r"var DIV = \{(.*?)\};", html)
    assert md
    hub_div = {int(k): v for k, v in js_obj_to_json("{" + md.group(1) + "}").items()}
    doc_div = {int(k): v for k, v in sf["cost_divisors"].items() if k != "default"}
    assert hub_div == doc_div
    ms = re.search(r"var STATS = (\{.*?\});\n", html, re.S)
    assert ms
    hub_stats = js_obj_to_json(ms.group(1))
    assert hub_stats == sf["stat_table"]
    assert fact(sf, "max_star_30")["value"] == 30 and fact(sf, "star_catch_success_1_05x")["value"] == 1.05


# --------------------------------------------------------------------------- #
# 4. 실버 팰리스 — 공연별 천장 · 활력 계산기(허브 인라인 + game-data facts)
# --------------------------------------------------------------------------- #
def test_silver_palace_pity_and_vitality_calculator_integrity():
    facts = json.loads((ROOT / "data" / "game-data" / "silver-palace" / "facts.json").read_text(encoding="utf-8"))
    meta = json.loads((ROOT / "data" / "game-data" / "silver-palace" / "meta.json").read_text(encoding="utf-8"))
    assert facts["pity"] == {"limited": 100, "standard": 80, "motive": 80, "beginner": 50, "cost": 160}
    assert facts["vitality"] == {"cap": 240, "recovery_minutes": 6, "free_time_cap": 300}
    assert meta["game_version"] == "1.0" and meta["checked_at"] == "2026-12-28"

    html = hub_html("silver-palace")
    assert "실버 팰리스 1.0 공략 허브" in html
    # 천장 계산기 select 옵션 == facts.pity (100/80/80/50), 1회 160 결정
    sel = re.search(r'<select id="pity-banner"[^>]*>(.*?)</select>', html, re.S)
    assert sel
    opts = re.findall(r'<option value="(\d+)">([^<]+)</option>', sel.group(1))
    assert [int(v) for v, _ in opts] == [facts["pity"]["limited"], facts["pity"]["standard"],
                                          facts["pity"]["motive"], facts["pity"]["beginner"]]
    assert ["한정 캐릭터", "상설 공연", "한정 모티브", "초보자 공연"] == [re.split(r"\s*—", lbl.strip())[0] for _, lbl in opts]
    assert "1회 160 결정" in html
    assert "const pulls = Math.floor(crystals / 160) + tickets;" in html
    # 활력 계산기: 상한 240 · 6분당 1 · 0~240 정수 가드
    assert "cur > 240" in html and "const rem = 240 - cur;" in html and "const mins = rem * 6;" in html
    assert "6분당 1씩 회복해 0에서 가득까지 24시간" in html
    # FAQ JSON-LD 와 가이드 문장도 같은 상수
    assert "한정 캐릭터 공연은 100회, 상설 공연과 한정 모티브 공연은 80회, 초보자 공연은 50회" in html
    assert "뽑기 1회에 리액터 결정 160개가 들고" in html
    guide = json.loads((ROOT / "data" / "guides" / "silver-palace-gacha-pity-system-guide.json").read_text(encoding="utf-8"))
    assert "한정 캐릭터 100회·한정 모티브 80회·상시 80회·초보자 50회" in guide["summary"]["ko"]
    assert "5성 기본 확률 0.8%" in guide["summary"]["ko"]
    hosts = {urlparse(s["url"]).netloc for s in guide["sources"]}
    assert "silverpalace.elementagames.com" in hosts
    assert all(is_valid_https(s["url"]) for s in guide["sources"])


# --------------------------------------------------------------------------- #
# 5. 포켓몬 — 18타입 매트릭스 · 싱글 TOP 10 · 스피드 계산기 SSOT
# --------------------------------------------------------------------------- #
def test_pokemon_type_matrix_is_canonical_18x18():
    pkm = hub_json("pokemon", "pkm-data")
    types = [t["ko"] for t in pkm["types"]]
    assert types == POKEMON_TYPES and len(set(types)) == 18
    assert all(re.fullmatch(r"#[0-9A-Fa-f]{6}", t["color"]) for t in pkm["types"])
    chart = pkm["chart"]
    assert list(chart) == POKEMON_TYPES or set(chart) == set(POKEMON_TYPES)
    assert len(chart) == 18
    for defender in POKEMON_TYPES:
        row = chart[defender]
        assert set(row) == set(POKEMON_TYPES), f"{defender} 행 키 불일치"
        assert all(v in (0, 0.5, 1, 2) for v in row.values()), defender
        for attacker in POKEMON_TYPES:
            expected = POKEMON_CANONICAL_CHART.get(defender, {}).get(attacker, 1)
            assert row[attacker] == expected, f"{defender}←{attacker}: {row[attacker]} (정본 {expected})"
    # 0배(무효) 관계 8쌍 · 대표 관계 확인(정본 표 구조)
    zeros = {(d, a) for d in POKEMON_TYPES for a in POKEMON_TYPES if chart[d][a] == 0}
    assert len(zeros) == 8 and zeros == {
        ("노말", "고스트"), ("땅", "전기"), ("비행", "땅"), ("고스트", "격투"),
        ("강철", "독"), ("악", "에스퍼"), ("고스트", "노말"), ("페어리", "드래곤"),
    }


def test_pokemon_singles_top10_and_speed_ssot():
    pkm = hub_json("pokemon", "pkm-data")
    meta = pkm["meta"]
    assert (meta["season"], meta["reg"], meta["regPeriod"]) == ("M-9", "M-D", "2026-12-02 ~ 2027-03-03 10:59")
    assert meta["official"] == "2026-12-15 20:09 KST" and meta["officialCount"] == 284
    mons = pkm["mons"]
    by_key = {m["k"]: m for m in mons}
    assert len(mons) == 42 and len(by_key) == 42
    for m in mons:
        assert len(m["s"]) == 6 and all(isinstance(x, int) and 1 <= x <= 255 for x in m["s"]), m["k"]
        assert 1 <= len(m["t"]) <= 2 and set(m["t"]) <= set(POKEMON_TYPES), m["k"]
    # 싱글 순위(sr) 순서 == singles 배열, TOP 10 은 sr 1..10
    ranked = sorted((m for m in mons if m.get("sr") is not None), key=lambda m: m["sr"])
    assert [m["k"] for m in ranked][:len(pkm["singles"])] == pkm["singles"]
    top10 = pkm["singles"][:10]
    assert len(top10) == 10 and len(set(top10)) == 10
    assert [by_key[k]["sr"] for k in top10] == list(range(1, 11))
    assert top10 == ["primarina", "garchomp", "golisopod", "heatran", "salamence",
                     "latios", "meowscarada", "rillaboom", "dragonite", "hippowdon"]
    assert [by_key[k]["ko"] for k in top10[:3]] == ["누리레느", "한카리아스", "갑주무사"]
    assert all(k in by_key for k in pkm["singles"]) and all(k in by_key for k in pkm["doubles"])
    # 스피드 계산기 문서 == #pkm-data (종족값 s[5] · 시즌 메타) — 검증기가 이미 대조하지만 핵심 수치 고정
    spd, faq = load_block("pokemon-speed-calculator")
    sm = spd["data_meta"]
    assert (sm["season"], sm["regulation"]) == (meta["season"], meta["reg"])
    assert sm["mon_count"] == len(mons) == 42
    assert fact(spd, "battle_level")["value"] == 50 and fact(spd, "base_offset")["value"] == 20
    assert fact(spd, "sp_max_per_stat")["value"] == 32 and fact(spd, "sp_total")["value"] == 66
    assert fact(spd, "alignment_multipliers")["value"] == {"up": 1.1, "neutral": 1.0, "down": 0.9}
    ssot = spd["base_speed_ssot"]
    fastest = max(mons, key=lambda m: m["s"][5])
    slowest = min(mons, key=lambda m: m["s"][5])
    assert (ssot["fastest"]["ko"], ssot["fastest"]["base"]) == (fastest["ko"], fastest["s"][5])
    assert (ssot["slowest"]["ko"], ssot["slowest"]["base"]) == (slowest["ko"], slowest["s"][5])
    # 모든 종족값 s[5] 가 문서 reference/ssot 와 같은 원본임은 검증기가 확인
    assert len(faq) == 5 and spd["checked_at"] == "2026-12-23"
    assert all(is_valid_https(u) for u in collect_urls(pkm["sources"])) and len(pkm["sources"]) == 8


# --------------------------------------------------------------------------- #
# 6. 아크 레이더스 v2 무결성
# --------------------------------------------------------------------------- #
def test_arc_raiders_v2_data_and_schema_integrity():
    arc = hub_json("arc-raiders", "arc-data")
    schema = json.loads((ROOT / "data" / "schemas" / "arc-raiders-v2.schema.json").read_text(encoding="utf-8"))
    assert schema["x-nexa"]["version"] == "128-A"
    assert schema["x-nexa"]["current_counts"] == {"weapons": 26, "arc": 26, "maps": 7, "skills": 0}
    assert schema["required"] == ["weapons", "arc", "maps"] and schema["additionalProperties"] is False
    assert set(arc) == {"weapons", "arc", "maps"}, "v2 필수 3배열 외 키가 생김(skills 등은 출처 확인 뒤에만)"

    weapons, units, maps = arc["weapons"], arc["arc"], arc["maps"]
    assert (len(weapons), len(units), len(maps)) == (26, 26, 7)
    assert len({w["n"] for w in weapons}) == 26 and len({a["n"] for a in units}) == 26 and len({m["n"] for m in maps}) == 7
    req_w = set(schema["$defs"]["weapon"]["required"])
    props_w = set(schema["$defs"]["weapon"]["properties"])
    req_a = set(schema["$defs"]["arc_unit"]["required"])
    props_a = set(schema["$defs"]["arc_unit"]["properties"])
    req_m = set(schema["$defs"]["map"]["required"])
    for w in weapons:
        assert req_w <= set(w) <= props_w, w["n"]   # required ⊆ 키 ⊆ schema 허용 속성(선택 ko 등) · 추 키 0
        assert isinstance(w["range"], (int, float)) or w["range"] is None, w["n"]
        for k in ("dmg", "rpm", "mag", "head"):
            assert isinstance(w[k], str) and re.match(r"\d", w[k]), (w["n"], k, w[k])
        assert isinstance(w["slots"], list) and all(isinstance(x, str) for x in w["slots"])
        assert w["rar"] in {"Common", "Uncommon", "Rare", "Epic", "Legendary"}
        assert w["ammo"] in {"light", "medium", "heavy", "energy", "shotgun", "launcher"}
        assert w["pvp"] in {"S", "A", "B", "C", "✗"} and w["pve"] in {"S", "A", "B", "C"}
    for a in units:
        assert req_a <= set(a) <= props_a, a["n"]
        assert a["cat"] in {"gs", "fs", "gl", "fl", "gg"} and all(isinstance(a[k], str) and a[k] for k in ("k", "weak", "tip", "drop", "xp"))
    for m in maps:
        assert req_m <= set(m) <= req_m | {"file", "coordinates", "poi"}, m["n"]
        assert isinstance(m["rounds"], int) and m["rounds"] >= 0 and "분" in m["dur"]
        assert "coordinates" not in m and "poi" not in m, "좌표·POI 는 출처 확인 전 채우지 않는다"
    # 이중 모드 무기(Dolabra)만 range null — 단일 수치로 접지 않는다
    null_range = [w["n"] for w in weapons if w["range"] is None]
    assert null_range == ["Dolabra"]
    dolabra = next(w for w in weapons if w["n"] == "Dolabra")
    assert "힙" in dolabra["mode"] and "ADS" in dolabra["mode"]
    assert all("힙" not in w["mode"] or "ADS" not in w["mode"] for w in weapons if w["n"] != "Dolabra")

    # 저장소 검증기(--strict)로 허브 #arc-data 를 v2 스키마에 직접 대조
    run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "patch_pipeline_check.py"),
         "--as-of", "2026-12-29 23:00", "--json", "--strict"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert run.returncode == 0, run.stderr[-500:]
    report = json.loads(run.stdout)
    am = report["arc_metadata"]
    assert am["schema_version"] == "128-A" and am["schema_errors"] == 0
    assert am["counts"] == {"weapons": 26, "arc": 26, "maps": 7, "skills": 0}
    assert am["range_missing"] == ["Dolabra"] and am["skills_present"] is False
    assert am["map_poi_present"] is False and am["map_coordinates_present"] is False
    assert {g["id"] for g in am["gaps"]} == {"GAP-ARC-1", "GAP-ARC-2", "GAP-ARC-3"}
    assert report["summary"]["errors"] == 0 and report["summary"]["warnings"] == 0
    arc_game = report["games"]["arc-raiders"]
    assert arc_game["version"] == arc_game["hub_version"] == "2.12.0"
    assert arc_game["checked_at"] == arc_game["hub_checked_at"] == "2026-12-29"
    assert "2.12.0 · 2026-12-29 기준" in hub_html("arc-raiders")


# --------------------------------------------------------------------------- #
# 7. 출처 URL · 날짜 · 공식/비공식 구분 공통 무결성
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("tool_id", sorted(CALC_SPECS))
def test_calculator_block_sources_dates_and_official_flags(tool_id):
    data, faq = load_block(tool_id)
    checked = data["checked_at"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked)
    checked_date = date.fromisoformat(checked)
    assert date(2026, 12, 20) <= checked_date <= date.today(), f"{tool_id}: checked_at {checked}"
    assert 5 <= len(faq) <= 8
    if data.get("faq_count") is not None:
        assert data["faq_count"] == len(faq)

    urls = collect_urls(data) + collect_urls(faq)
    assert len(urls) >= 5, tool_id
    bad = [u for u in urls if not is_valid_https(u)]
    assert not bad, f"{tool_id}: 잘못된 출처 URL {bad[:3]}"
    for fact_key, node in (data.get("facts") or {}).items():
        if not isinstance(node, dict) or not ("value" in node or "official" in node):
            continue
        assert isinstance(node.get("official"), bool), f"{tool_id}: facts.{fact_key}.official 구분 없음"
        sources = node.get("sources") or []
        for u in sources:
            assert is_valid_https(u), f"{tool_id}: facts.{fact_key} URL {u}"
        if node["official"] is True:
            assert sources, f"{tool_id}: facts.{fact_key} official:true 인데 출처 없음"
            hosts = tuple(urlparse(u).netloc for u in sources)
            assert any(h.endswith(dm) for h in hosts for dm in OFFICIAL_HOSTS[tool_id]), \
                f"{tool_id}: facts.{fact_key} official:true 출처가 공식 도메인이 아님 {hosts}"
        else:
            assert str(node.get("basis") or node.get("note") or "").strip(), \
                f"{tool_id}: facts.{fact_key} official:false 인데 basis/note 없음"
    for i, item in enumerate(faq):
        assert str(item.get("q") or "").strip() and str(item.get("a") or "").strip(), f"{tool_id}: faq[{i}]"
        srcs = item.get("sources") or []
        assert srcs and all(is_valid_https(u) for u in srcs), f"{tool_id}: faq[{i}] 출처 URL"
        assert item.get("checked") == checked, f"{tool_id}: faq[{i}] checked {item.get('checked')} != {checked}"
        if "official" in item:
            assert isinstance(item["official"], bool)


# --------------------------------------------------------------------------- #
# 8. dist/ 추적 해제 대비 — 신선도 가드 + 절차서
# --------------------------------------------------------------------------- #
def test_dist_guard_distinguishes_missing_stale_fresh(tmp_path):
    assert dist_state(tmp_path) == "missing"
    assert dist_guard_cli(tmp_path) == 1
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "sitemap.xml").write_text("<urlset/>", encoding="utf-8")
    (tmp_path / "dist" / "robots.txt").write_text("User-agent: *\n", encoding="utf-8")
    # sitemap·robots 는 있으나 고정 이름 search.json 이 없음 → 12-18 커밋 dist 서명(stale)
    assert dist_state(tmp_path) == "stale"
    assert "build.py --clean" in skip_reason(tmp_path)
    assert dist_guard_cli(tmp_path) == 1
    (tmp_path / "dist" / "assets" / "data").mkdir(parents=True)
    (tmp_path / "dist" / "assets" / "data" / "search.json").write_text("{}", encoding="utf-8")
    assert dist_state(tmp_path) == "fresh"
    assert dist_guard_cli(tmp_path) == 0
    (tmp_path / "dist" / "assets" / "data" / "search.json").unlink()
    assert dist_state(tmp_path) == "stale"


def dist_guard_cli(root: Path) -> int:
    return subprocess.run([sys.executable, str(DIST_GUARD), "--root", str(root)],
                          capture_output=True, text=True).returncode


def test_repo_dist_state_reports_fresh_or_skips_cleanly():
    state = dist_state(ROOT)
    assert state in ("fresh", "stale", "missing")
    if state != "fresh":
        pytest.skip(skip_reason(ROOT))


@pytest.mark.parametrize("rel", [
    "tests/124a/test_124a_evergreen_and_seo.py",
    "tests/108b/test_108b_tool_guide_links.py",
    "tests/109b/test_109b_regression_audit.py",
    "tests/114a_ops/test_114a_ops_checklist.py",
    "tests/120c/test_120c_seo_perf_security.py",
    "tests/124c/test_124c_full_crawl_seo_audit.py",
])
def test_dist_dependent_pytest_suites_use_freshness_guard(rel):
    src = (ROOT / rel).read_text(encoding="utf-8")
    assert "from dist_guard import dist_state" in src, f"{rel}: dist_guard 미연결"
    assert "dist_state(ROOT)" in src, rel
    # 예전 존재-only 가드가 남아 stale dist 에서 오탐하지 않도록
    assert 'SITEMAP.exists() and ROBOTS.exists()' not in src, rel
    assert "if not dist.exists():" not in src, rel


def test_dist_gitignore_switch_and_merge_plan_doc():
    assert DOC_148A.is_file()
    text = DOC_148A.read_text(encoding="utf-8")
    assert len(text) > 4000 and "<<<<<<<" not in text and ">>>>>>>" not in text
    for token in (
        "## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.",
        "git rm -r --cached dist", ".gitignore", "chore/dist-untrack",
        "dist/assets/data/search.json", "tests/dist_guard.py", "사전 빌드 가드",
        "tests/124a", "tests/108b", "tests/109b", "tests/114a_ops", "tests/120c", "tests/124c",
        "tests/070f", "tests/072f", "tests/076", "tests/084", "tests/086a",
        "#252", "#253", "#254", "#256", "#255", "#259", "#266", "#267",
        "merge-tree", "롤백", "git revert", "gh pr close",
    ):
        assert token in text, f"docs/148a 절차서에 '{token}' 없음"
    # #256 이 #252·#253 을 포함하고 #266 이 #255·#259 를 대체한다는 중복 정리 결론
    assert "9/9" in text and "5/5" in text and "14/14" in text and "11/11" in text
    assert "#266" in text and ("대체" in text or "supersede" in text.lower())
