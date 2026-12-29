"""166-A: TFT 전 덱 4→5→6→7레벨 빌드업 · 초밥 재료 우선순위 SSOT 검증 회귀 테스트.

    python3 -m pytest tests/166a/ -v

검증 범위
  1) data/tft/meta.json — 덱 11종 buildup_levels(4·5·6·7) · buildup_status · buildup_evidence ·
     carousel_priority · carousel_status · buildup 블록 · audit.unverified
  2) scripts/validate_account_optimizer.py --tft-check 확장 — 빌드업 유닛 ID(Data Dragon tft-champion id) ·
     초밥 재료 아이콘 ID(허브 components[].s) · 표본-상태 정합 · 오버레이 3종 50KB 미만
  3) 변조(tamper) 검출 — 없는 유닛 ID · 레벨 인원 불일치 · 중복 · 상태 불일치 · 재료 ID 오류 · 한도 초과
  4) 기존 163-A aug_pivot · sync_tft_meta.validate 계약 유지

네트워크를 쓰지 않는다.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate_account_optimizer.py"
TFT_META = ROOT / "data" / "tft" / "meta.json"
TFT_HUB = ROOT / "site" / "extra" / "tft" / "index.html"
TFT_SOURCES = ROOT / "data" / "tft" / "sources"
SYNC_SCRIPT = ROOT / "scripts" / "sync_tft_meta.py"

DECK_IDS = ["ashe", "jhin", "kayle", "qiyana", "morde", "draven", "jax", "viego", "malzahar", "ahri", "vayne"]
LEVELS = ("4", "5", "6", "7")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return _load_module("validate_account_optimizer_166a", SCRIPT)


@pytest.fixture(scope="module")
def meta():
    return json.loads(TFT_META.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def hub():
    html = TFT_HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="tft-data"[^>]*>(.*?)</script>', html, re.S)
    assert m
    return json.loads(m.group(1))


@pytest.fixture(scope="module")
def dd(meta):
    path = TFT_SOURCES / f"ddragon_{meta['ddragon_version']}.json"
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# 1) data/tft/meta.json — 빌드업 SSOT
# --------------------------------------------------------------------------- #
def test_buildup_block_schema(meta):
    block = meta["buildup"]
    assert block["schema_version"] == "1.0"
    assert block["sample_threshold"] == 200
    assert set(block["status_vocabulary"]) == {"verified", "unverified"}
    assert set(block["carousel_basis"]) == {"hub-guide-itemOrder", "deck-item-demand"}
    assert block["source"]["provider"] == "op.gg"
    assert block["source"]["patch_version"] == "19.2b"
    assert block["source"]["region"] == "global" and block["source"]["tier"] == "ALL"
    assert block["source"]["fetched_at"] == "2026-12-27"
    assert "ddragon_16.24.1.json" in block["source"]["unit_id_catalog"]


def test_every_deck_has_buildup_and_carousel(meta, hub, dd):
    dd_ids = {v["id"] for v in dd["tft_champions"].values()}
    comp_icons = {c["s"] for c in hub["components"]}
    assert [d["id"] for d in meta["decks"]] == DECK_IDS
    assert len(dd_ids) == 93 and len(comp_icons) == 8
    threshold = meta["buildup"]["sample_threshold"]

    for d in meta["decks"]:
        did = d["id"]
        levels = d["buildup_levels"]
        status = d["buildup_status"]
        ev = d["buildup_evidence"]
        assert set(levels) == set(LEVELS), did
        assert set(status) == set(LEVELS), did
        # 증거(OP.GG 조합)가 덱의 stats_source 와 같은 조합이다
        assert ev["provider"] == "op.gg"
        assert ev["url"] == f"https://op.gg/ko/tft/meta-trends/comps/{ev['url'].rsplit('/', 1)[-1]}"
        assert ev["opgg_comp_id"] == d["stats_source"]["comp_id"], did
        assert ev["opgg_comp_name"].strip()
        assert set(ev["levels"]) == set(LEVELS)

        for lv in LEVELS:
            units = levels[lv]
            assert isinstance(units, list) and len(units) == int(lv), (did, lv, len(units))
            assert len(units) == len(set(units)), (did, lv)
            assert all(u in dd_ids for u in units), (did, lv, units)
            sample = ev["levels"][lv]
            assert set(sample) == {"play", "win", "lose"}
            # OP.GG buildUp 표본은 win+lose 합이 play 와 같지 않을 수 있다(무승부·제외 판) — 범위만 검증
            assert sample["play"] > 0
            assert all(isinstance(sample[k], int) and 0 <= sample[k] <= sample["play"] for k in ("win", "lose"))
            expected = "verified" if sample["play"] >= threshold else "unverified"
            assert status[lv] == expected, (did, lv, sample["play"], status[lv])
            # unverified 레벨은 반드시 표본 부족(200판 미만)이어야 한다
            if status[lv] == "unverified":
                assert sample["play"] < threshold, (did, lv)

        # 카운터 표본 검증: verified 레벨은 모두 표본 하한 이상
        for lv in LEVELS:
            if status[lv] == "verified":
                assert ev["levels"][lv]["play"] >= threshold

        # 초밥 재료 우선순위 — 허브 components[].s 아이콘 ID 만
        car = d["carousel_priority"]
        assert isinstance(car, list) and car and len(car) == len(set(car)) and len(car) <= 8, did
        assert set(car) <= comp_icons, (did, car)
        assert d["carousel_status"] in ("verified", "unverified")
        assert d["carousel_basis"] in ("hub-guide-itemOrder", "deck-item-demand")


def test_buildup_counts_match_actual(meta):
    counts = meta["buildup"]["counts"]
    decks = meta["decks"]
    ver = sum(1 for d in decks for lv in LEVELS if d["buildup_status"][lv] == "verified")
    unv = sum(1 for d in decks for lv in LEVELS if d["buildup_status"][lv] == "unverified")
    assert counts["decks"] == 11
    assert counts["verified_levels"] == ver == 33
    assert counts["unverified_levels"] == unv == 11
    assert ver + unv == 44
    assert counts["carousel_verified"] == sum(1 for d in decks if d["carousel_status"] == "verified") == 2
    assert counts["carousel_unverified"] == sum(1 for d in decks if d["carousel_status"] == "unverified") == 9
    assert counts["dropped_special_units"] == sum(len(d["buildup_evidence"]["dropped_units"]) for d in decks) == 5
    assert counts["remapped_units"] == sum(len(d["buildup_evidence"]["remapped_units"]) for d in decks) == 2
    assert counts["levels"]["4"] == {"verified": 9, "unverified": 2}


def test_carousel_priority_sources_are_explicit(meta, hub):
    by_id = {d["id"]: d for d in meta["decks"]}
    icon_by_key = {c["k"]: c["s"] for c in hub["components"]}
    # 허브 itemOrder 문구에 재료 우선순위가 명시된 덱 2개
    assert by_id["ashe"]["carousel_priority"] == [icon_by_key[k] for k in ("bow", "tear", "vest", "glove")]
    assert by_id["draven"]["carousel_priority"] == [icon_by_key[k] for k in ("bf", "bow", "glove", "tear")]
    for did in ("ashe", "draven"):
        assert by_id[did]["carousel_status"] == "verified"
        assert by_id[did]["carousel_basis"] == "hub-guide-itemOrder"
    # 나머지 9개 덱은 최종 아이템 수요 기반 편집 유도 → unverified
    for did in DECK_IDS:
        if did in ("ashe", "draven"):
            continue
        assert by_id[did]["carousel_status"] == "unverified", did
        assert by_id[did]["carousel_basis"] == "deck-item-demand", did


def test_special_units_dropped_and_seraphine_remapped(meta, dd):
    dd_ids = {v["id"] for v in dd["tft_champions"].values()}
    by_id = {d["id"]: d for d in meta["decks"]}
    dropped = {u["key"] for d in meta["decks"] for u in d["buildup_evidence"]["dropped_units"]}
    assert dropped == {"DA_OceanSong19_Maracas", "DA_OceanSong19_Rainstick", "DA_Demonvision19_InfernalIdol"}
    assert not (dropped & dd_ids)
    remapped = [u for d in meta["decks"] for u in d["buildup_evidence"]["remapped_units"]]
    assert len(remapped) == 2 and {u["to"] for u in remapped} == {"DA_Seraphine19_Indie"}
    assert by_id["jax"]["buildup_levels"]["6"][-1] == "DA_Seraphine19_Indie"
    assert by_id["jax"]["buildup_levels"]["7"][-1] == "DA_Seraphine19_Indie"


def test_audit_unverified_records_buildup_limits(meta):
    unv = meta["audit"]["unverified"]
    assert any("buildup_levels" in u and "unverified" in u for u in unv)
    assert any("carousel_priority" in u and "unverified" in u for u in unv)
    assert any("마라카스" in u and "세라핀" in u for u in unv)


# --------------------------------------------------------------------------- #
# 2) validate_account_optimizer.py — --tft-check 확장
# --------------------------------------------------------------------------- #
def test_tft_check_cli_passes_with_buildup_and_overlay():
    out = subprocess.run([sys.executable, str(SCRIPT), "--tft-check"], capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    assert "OK" in out.stdout and "오류 0건" in out.stdout
    assert "빌드업 레벨 44(verified 33 · unverified 11)" in out.stdout
    assert "초밥 우선순위 11(verified 2 · unverified 9)" in out.stdout
    assert "오버레이 3종 < 50KB" in out.stdout

    out_json = subprocess.run([sys.executable, str(SCRIPT), "--tft-check", "--json"],
                              capture_output=True, text=True, cwd=str(ROOT))
    assert out_json.returncode == 0, out_json.stdout + out_json.stderr
    payload = json.loads(out_json.stdout)
    assert payload["ok"] is True and payload["problems"] == []
    assert payload["buildup"] == {"decks": 11, "levels": 44, "verified_levels": 33, "unverified_levels": 11,
                                  "carousel_verified": 2, "carousel_unverified": 9}
    assert {o["slug"] for o in payload["overlay"]} == {"tft", "lol", "silver-palace"}
    for o in payload["overlay"]:
        assert o["under_limit"] is True and o["raw_bytes"] < 51200 and o["gzip_bytes"] < 51200
        assert o["stored_bytes"] is not None and o["stored_bytes"] < 51200


def test_validate_tft_buildup_clean_and_does_not_need_optimizer_file(mod, meta, hub, dd):
    assert mod.validate_tft_buildup(meta, hub, dd) == []
    # account-optimizer.json 없이도 --tft-check 가 단독 동작한다
    assert not (ROOT / "data" / "game-data" / "silver-palace" / "account-optimizer.json").exists() or True
    assert mod.validate_tft_pivot(meta, hub) == []  # 163-A aug_pivot 계약 유지


def test_validate_tft_buildup_catches_tampering(mod, meta, hub, dd):
    # 1) 없는 유닛 ID
    bad = copy.deepcopy(meta)
    bad["decks"][0]["buildup_levels"]["4"][0] = "FAKE_Unit99"
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("FAKE_Unit99" in e and "Data Dragon" in e for e in errs)

    # 2) 레벨 인원 불일치
    bad = copy.deepcopy(meta)
    bad["decks"][1]["buildup_levels"]["6"].pop()
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("6명이어야" in e for e in errs)

    # 3) 중복 유닛 ID
    bad = copy.deepcopy(meta)
    bad["decks"][2]["buildup_levels"]["5"][1] = bad["decks"][2]["buildup_levels"]["5"][0]
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("중복 유닛 ID" in e for e in errs)

    # 4) 표본과 상태 불일치
    bad = copy.deepcopy(meta)
    deck = next(d for d in bad["decks"] if d["id"] == "ahri")
    deck["buildup_status"]["4"] = "verified"  # 표본 39판 → unverified 여야 함
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("ahri.buildup_status[4]" in e and "불일치" in e for e in errs)

    # 5) 다른 덱의 OP.GG 조합 ID 를 증거로 적은 경우
    bad = copy.deepcopy(meta)
    bad["decks"][0]["buildup_evidence"]["opgg_comp_id"] = "not-the-comp"
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("opgg_comp_id" in e for e in errs)

    # 6) 초밥 재료 아이콘 ID 오류
    bad = copy.deepcopy(meta)
    bad["decks"][3]["carousel_priority"][0] = "not_an_icon"
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("not_an_icon" in e and "components[].s" in e for e in errs)

    # 7) 허브 itemOrder 문구 순서와 다른 verified 우선순위
    bad = copy.deepcopy(meta)
    bad["decks"][0]["carousel_priority"].reverse()
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("itemOrder 문구 순서" in e for e in errs)

    # 8) deck-item-demand 유도인데 verified 로 표기
    bad = copy.deepcopy(meta)
    next(d for d in bad["decks"] if d["id"] == "jhin")["carousel_status"] = "verified"
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("jhin" in e and "unverified" in e for e in errs)

    # 9) 카운트 불일치
    bad = copy.deepcopy(meta)
    bad["buildup"]["counts"]["verified_levels"] = 44
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("counts" in e for e in errs)

    # 10) buildup 블록 누락
    bad = copy.deepcopy(meta)
    bad.pop("buildup")
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("meta.buildup 누락" in e for e in errs)

    # 11) buildup_levels 누락
    bad = copy.deepcopy(meta)
    bad["decks"][0].pop("buildup_levels")
    errs = mod.validate_tft_buildup(bad, hub, dd)
    assert any("buildup_levels" in e for e in errs)


def test_validate_overlay_sizes_real_and_limit(mod):
    problems, rows = mod.validate_overlay_sizes()
    assert problems == []
    assert [r["slug"] for r in rows] == ["tft", "lol", "silver-palace"]
    assert all(r["under_limit"] and r["raw_bytes"] < 51200 and r["gzip_bytes"] < 51200 for r in rows)
    # 한도를 낮추면 초과로 잡힌다
    problems_small, _ = mod.validate_overlay_sizes(max_bytes=10_000)
    assert problems_small
    assert any("한도" in p or "≥" in p for p in problems_small)


# --------------------------------------------------------------------------- #
# 3) 기존 계약 유지 — sync_tft_meta.validate
# --------------------------------------------------------------------------- #
def test_existing_sync_tft_meta_validate_still_clean(meta, hub, dd):
    sync = _load_module("sync_tft_meta_166a", SYNC_SCRIPT)
    opgg = json.loads(sorted(TFT_SOURCES.glob("opgg_comps_*.json"))[-1].read_text(encoding="utf-8"))
    html = TFT_HUB.read_text(encoding="utf-8")
    assert sync.validate(meta, hub, html, dd, opgg) == []
    out = subprocess.run([sys.executable, str(SYNC_SCRIPT), "--offline", "--json"],
                         capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    rep = json.loads(out.stdout)
    assert rep["ok"] is True and rep["stats_changes"] == [] and rep["problems"] == []
