"""133-A TFT 시너지(특성) 아이콘·짧은 라벨 SSOT 및 데이터 신뢰도 마감 회귀 테스트.

    python3 -m pytest tests/133a/ -v

검증 범위
---------
1) `data/tft/meta.json` `traits_meta`(전역) 가 11개 덱 + 허브 #tft-data 가 쓰는 시너지 전체(21종)를
   빠짐없이 덮고, 각 항목이 Data Dragon 16.24.1 `tft-trait.json` 공식 id·아이콘과 일치한다.
2) 각 덱 `traits_meta[]` 가 `traits[]` 와 같은 순서·길이이며
   `name / id / icon_url / count / count_source / short_label / provisional` 을 채운다.
   - `short_label` 은 1글자 배지가 아니라 `4전쟁기계`·`3비치 팝` 같은 식별 가능한 라벨이거나,
     개수를 모르면 시너지 이름 그대로(폴백).
   - 개수는 매칭된 OP.GG 조합 특성 표기('4 전쟁기계')와 정확히 같다.
   - Data Dragon 에 없는 시너지는 `icon_url=null` + `icon_source='none'` (가짜 URL 금지).
3) `qiyana`(low, provisional) 는 traits_meta 전 항목이 provisional=True, 나머지 덱은 False.
4) `augment_patch` 19.1 유지 + `augment_patch_note` / `audit.unverified` 일관성.
5) 아이콘 URL 전수 실측(`link_audit_2026-12-26.json`) — 유닛·아이템·시너지 전부 200 OK.
6) `scripts/sync_tft_meta.py --check` / `--offline --json` 통과 및 변조(tamper) 검출.

네트워크를 쓰지 않는다(CI 안정). 실측 HTTP 상태는 캐시된 link_audit 파일로 검증한다.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HUB = ROOT / "site" / "extra" / "tft" / "index.html"
META_PATH = ROOT / "data" / "tft" / "meta.json"
SOURCES = ROOT / "data" / "tft" / "sources"
SCRIPT = ROOT / "scripts" / "sync_tft_meta.py"

TRAIT_BASE = "https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-trait/"
TRAIT_COUNT_RE = re.compile(r"^(\d+)\s+(.+)$")


# --------------------------------------------------------------------------- #
# fixtures
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def meta() -> dict:
    assert META_PATH.exists(), "data/tft/meta.json 이 없습니다"
    return json.loads(META_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def hub_data() -> dict:
    html = HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', html, re.S)
    assert m, "허브 #tft-data 블록이 없습니다"
    return json.loads(m.group(1))


@pytest.fixture(scope="module")
def dd(meta) -> dict:
    p = SOURCES / f"ddragon_{meta['ddragon_version']}.json"
    assert p.exists(), f"Data Dragon 캐시 없음: {p.name}"
    return json.loads(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def opgg_cache() -> dict:
    files = sorted(SOURCES.glob("opgg_comps_*.json"))
    assert files, "OP.GG 조합 캐시가 없습니다"
    return json.loads(files[-1].read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def link_audit(meta) -> dict:
    p = SOURCES / f"link_audit_{meta['meta_checked']}.json"
    assert p.exists(), f"link_audit 스냅샷이 없습니다: {p.name}"
    return json.loads(p.read_text(encoding="utf-8"))


def load_sync_module():
    spec = importlib.util.spec_from_file_location("sync_tft_meta", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def comp_trait_counts(comp: dict | None) -> dict[str, int]:
    out: dict[str, int] = {}
    for raw in (comp or {}).get("traits") or []:
        m = TRAIT_COUNT_RE.match(str(raw).strip())
        if m and m.group(2).strip() not in out:
            out[m.group(2).strip()] = int(m.group(1))
    return out


# --------------------------------------------------------------------------- #
# 1) traits_meta(전역) — 덱·허브 시너지 전체를 공식 아이콘과 함께 덮는다
# --------------------------------------------------------------------------- #
def test_traits_meta_covers_all_deck_and_hub_traits(meta, hub_data, dd):
    deck_traits: list[str] = []
    for d in meta["decks"]:
        for t in d["traits"]:
            if t not in deck_traits:
                deck_traits.append(t)
    hub_traits = []
    for h in hub_data["decks"]:
        for t in h["traits"]:
            if t not in hub_traits:
                hub_traits.append(t)

    catalog = meta["traits_meta"]
    assert isinstance(catalog, dict) and len(catalog) == 21, len(catalog)
    assert list(catalog) == deck_traits, "traits_meta 순서/구성이 덱 시너지 첫 등장 순서와 다름"
    assert set(catalog) == set(hub_traits), "허브 #tft-data 시너지와 meta.traits_meta 집합이 다름"

    dd_traits = dd["tft_traits"]
    for name, entry in catalog.items():
        assert entry["name"] == name
        assert name in dd_traits, f"'{name}' 이 Data Dragon tft-trait.json 에 없음"
        assert entry["id"] == dd_traits[name]["id"]
        assert entry["icon"] == dd_traits[name]["icon"]
        assert entry["icon_url"] == TRAIT_BASE + dd_traits[name]["icon"]
        assert entry["icon_source"] == "ddragon-tft-trait"
        assert entry["icon_url"].startswith(meta["ddragon"]["tft_trait_base"])
        expected_decks = [d["id"] for d in meta["decks"] if name in d["traits"]]
        assert entry["decks"] == expected_decks, name

    # 허브 ↔ meta 덱 시너지 목록 자체도 어긋나지 않는다(UI는 133-B 담당 — 데이터는 동일해야 함)
    by_id = {d["id"]: d for d in meta["decks"]}
    for h in hub_data["decks"]:
        assert h["traits"] == by_id[h["id"]]["traits"], h["id"]


def test_traits_meta_audit_summary(meta):
    t = meta["audit"]["traits"]
    assert t["total"] == 21 and t["icon_urls"] == 21
    assert t["unmatched"] == []
    assert "tft-trait.json" in t["source"]


# --------------------------------------------------------------------------- #
# 2) 덱별 traits_meta — 아이콘·개수·짧은 라벨
# --------------------------------------------------------------------------- #
def test_every_deck_traits_meta_aligned_with_traits(meta):
    for d in meta["decks"]:
        tm = d["traits_meta"]
        assert isinstance(tm, list), d["id"]
        assert [t["name"] for t in tm] == d["traits"], d["id"]
        assert len(tm) == len(d["traits"])
        for t in tm:
            for key in ("name", "id", "icon", "icon_url", "icon_source", "count", "count_source",
                        "short_label", "provisional"):
                assert key in t, (d["id"], t.get("name"), key)
            assert t["icon_url"] and t["icon_url"].startswith(TRAIT_BASE) and t["icon_url"].endswith(".png")
            assert t["icon_source"] == "ddragon-tft-trait"
            # 짧은 라벨은 1글자 배지가 아니다 — 시너지 이름 전체를 포함해 식별 가능
            label = t["short_label"]
            assert len(label.replace(" ", "")) >= 2, (d["id"], t["name"], label)
            assert t["name"] in label, (d["id"], t["name"], label)
            assert label != t["name"][0], (d["id"], label)
            # 같은 덱 안에서 라벨이 겹치지 않는다
        assert len({t["short_label"] for t in tm}) == len(tm), d["id"]


def test_short_label_and_count_rule(meta):
    for d in meta["decks"]:
        for t in d["traits_meta"]:
            if t["count"] is None:
                assert t["count_source"] == "none", (d["id"], t["name"])
                assert t["short_label"] == t["name"], (d["id"], t["name"], t["short_label"])
            else:
                assert isinstance(t["count"], int) and 1 <= t["count"] <= 12, (d["id"], t["name"], t["count"])
                assert t["count_source"] == "opgg-comp", (d["id"], t["name"])
                assert t["short_label"] == f"{t['count']}{t['name']}", (d["id"], t["name"], t["short_label"])


def test_trait_counts_match_matched_opgg_comp(meta, opgg_cache):
    comps = {c["id"]: c for c in opgg_cache["comps"]}
    for d in meta["decks"]:
        comp = comps.get(d["stats_source"].get("comp_id"))
        assert comp is not None, d["id"]
        counts = comp_trait_counts(comp)
        for t in d["traits_meta"]:
            if t["name"] in counts:
                assert t["count"] == counts[t["name"]], (d["id"], t["name"], t["count"], counts[t["name"]])
                assert t["short_label"] == f"{counts[t['name']]}{t['name']}"
            else:
                # OP.GG 조합에 표기가 없는 로컬 특성 — 개수를 지어내지 않는다
                assert t["count"] is None, (d["id"], t["name"], t["count"])
                assert t["count_source"] == "none"
                assert t["short_label"] == t["name"]


def test_ashe_and_vayne_examples_match_brief(meta):
    by_id = {d["id"]: d for d in meta["decks"]}
    ashe = {t["name"]: t for t in by_id["ashe"]["traits_meta"]}
    assert ashe["전쟁기계"]["short_label"] == "4전쟁기계"
    assert ashe["비치 팝"]["short_label"] == "4비치 팝"
    vayne = {t["name"]: t for t in by_id["vayne"]["traits_meta"]}
    assert vayne["비치 팝"]["short_label"] == "3비치 팝"
    assert vayne["전쟁기계"]["short_label"] == "4전쟁기계"
    assert ashe["전쟁기계"]["icon_url"] == TRAIT_BASE + "DA_Juggernaut19.png"


def test_local_traits_without_comp_count_fall_back_to_name(meta):
    # 212-A: viego '안무가' 는 2026-12-29 OP.GG 라이브 재확인으로 count=2 로 갱신됐다 — 표기가 없는 로컬 특성만 폴백한다.
    by_id = {d["id"]: d for d in meta["decks"]}
    for deck_id, trait_name in (("qiyana", "일류 비트"),):
        t = next(x for x in by_id[deck_id]["traits_meta"] if x["name"] == trait_name)
        assert t["count"] is None and t["count_source"] == "none"
        assert t["short_label"] == trait_name
        # 개수는 미확인이어도 공식 아이콘은 그대로 쓴다
        assert t["icon_url"].startswith(TRAIT_BASE)
        assert any(deck_id in u and trait_name in u for u in meta["audit"]["unverified"])
    viego = {t["name"]: t for t in by_id["viego"]["traits_meta"]}
    assert viego["안무가"]["count"] == 2 and viego["안무가"]["count_source"] == "opgg-comp"
    assert viego["안무가"]["short_label"] == "2안무가"


# --------------------------------------------------------------------------- #
# 3) 신뢰도 low(provisional) — qiyana 만
# --------------------------------------------------------------------------- #
def test_qiyana_is_only_provisional_and_traits_flagged(meta):
    conf = {d["id"]: d["stats_source"]["match"]["confidence"] for d in meta["decks"]}
    assert conf["qiyana"] == "low"
    assert [k for k, v in conf.items() if v != "high"] == ["qiyana"]
    q = next(d for d in meta["decks"] if d["id"] == "qiyana")
    assert q["stats_source"]["match"]["provisional"] is True
    assert q["stats_source"]["comp_name"] == "무법자 키아나 리롤"
    assert all(t["provisional"] is True for t in q["traits_meta"])
    for d in meta["decks"]:
        if d["id"] == "qiyana":
            continue
        assert d["stats_source"]["match"]["provisional"] is False
        assert all(t["provisional"] is False for t in d["traits_meta"]), d["id"]
    assert any("low" in u and "qiyana" in u for u in meta["audit"]["unverified"])


# --------------------------------------------------------------------------- #
# 4) augment_patch 표기 일관성
# --------------------------------------------------------------------------- #
def test_augment_patch_note_consistent(meta):
    assert meta["patch_version"] == "19.2"
    assert meta["augment_patch"] == "19.1"
    note = meta["augment_patch_note"]
    assert "19.1" in note and "19.2" in note and "출처" in note
    assert any("augment_patch" in u and "19.1" in u for u in meta["audit"]["unverified"])
    # 허브 표시 문구에도 19.1 기준 표기가 남아 있다
    hub_html = HUB.read_text(encoding="utf-8")
    assert meta["augment_patch"] in hub_html


# --------------------------------------------------------------------------- #
# 5) 아이콘 전수 HTTP 200 실측 (link_audit 캐시)
# --------------------------------------------------------------------------- #
def test_link_audit_includes_trait_icons_all_200(meta, link_audit):
    assert link_audit["broken"] == 0 and link_audit["total"] == link_audit["ok"]
    assert link_audit["item_name_mismatch"] == 0 and link_audit["unit_icon_mismatch"] == 0
    assert link_audit["trait_icon_mismatch"] == 0
    assert link_audit["trait_total"] == 21 and link_audit["trait_ok"] == 21 and link_audit["trait_broken"] == 0
    assert link_audit["trait_unmatched"] == []
    assert link_audit["total"] == link_audit["trait_total"] + (link_audit["total"] - link_audit["trait_total"])
    assert link_audit["total"] >= 120  # 유닛 55 + 아이템 44 + 시너지 21

    by_url = {r["url"]: r for r in link_audit["results"]}
    for name, entry in meta["traits_meta"].items():
        r = by_url.get(entry["icon_url"])
        assert r is not None, f"link_audit 에 시너지 '{name}' URL 없음: {entry['icon_url']}"
        assert r["status"] == 200, (name, r["status"])
        assert r["kind"] == "ddragon-tft-trait"
        assert name in r["used_by"]

    summary = meta["audit"]["icon_urls"]
    assert summary["broken"] == 0 and summary["total"] == link_audit["total"]
    assert summary["trait_icons"] == {"total": 21, "ok": 21, "broken": 0, "unmatched": []}
    assert "21/21" in summary["synergy_icons"]


# --------------------------------------------------------------------------- #
# 6) 매핑·검증기 — 없는 시너지에 가짜 URL 금지, 변조 검출
# --------------------------------------------------------------------------- #
def test_sync_never_fabricates_trait_icon_when_ddragon_missing(meta, dd):
    mod = load_sync_module()
    assert mod.trait_icon_url("없는 시너지", dd) == (None, "none")
    assert mod.trait_icon_url("전쟁기계", dd) == (TRAIT_BASE + "DA_Juggernaut19.png", "ddragon-tft-trait")

    entries = mod.build_traits_meta(["없는 시너지", "전쟁기계"], {"traits": ["4 전쟁기계"]}, "high", dd)
    assert entries[0]["icon_url"] is None and entries[0]["icon_source"] == "none"
    assert entries[0]["id"] is None and entries[0]["icon"] is None
    assert entries[0]["count"] is None and entries[0]["short_label"] == "없는 시너지"
    assert entries[1]["short_label"] == "4전쟁기계" and entries[1]["icon_url"].startswith(TRAIT_BASE)

    # 개수 표기가 깨진 OP.GG 특성은 버린다
    assert mod.trait_counts_from_comp({"traits": ["4 전쟁기계", "4 전쟁기계", "R&D", "2 R&amp;B"]}) == {
        "전쟁기계": 4, "R&B": 2,
    }


def test_validate_catches_trait_tampering(meta, hub_data, dd, opgg_cache):
    mod = load_sync_module()
    hub_html = HUB.read_text(encoding="utf-8")
    # 246-A: 라이브 meta 는 허브 #tft-data(뮤즈 246-B 독점)보다 먼저 갱신될 수 있다 — 허브 일치 검사는 check_hub=True 에서만.
    assert mod.validate(meta, hub_data, hub_html, dd, opgg_cache, check_hub=False) == []

    # 1) 가짜 시너지 아이콘 URL
    bad = json.loads(json.dumps(meta))
    bad["decks"][0]["traits_meta"][0]["icon_url"] = TRAIT_BASE + "DA_FakeTrait.png"
    errs = mod.validate(bad, hub_data, hub_html, dd, opgg_cache)
    assert any("tft-trait" in e or "Data Dragon" in e for e in errs), errs[:5]

    # 2) 1글자 short_label
    bad = json.loads(json.dumps(meta))
    bad["decks"][0]["traits_meta"][0]["short_label"] = "전"
    errs = mod.validate(bad, hub_data, hub_html, dd, opgg_cache)
    assert any("1글자" in e or "short_label" in e for e in errs), errs[:5]

    # 3) OP.GG 조합과 다른 개수
    bad = json.loads(json.dumps(meta))
    bad["decks"][0]["traits_meta"][0]["count"] = 9
    errs = mod.validate(bad, hub_data, hub_html, dd, opgg_cache)
    assert any("count" in e for e in errs), errs[:5]

    # 4) traits_meta 누락 / 전역 표에서 시너지 제거
    bad = json.loads(json.dumps(meta))
    bad["decks"][0].pop("traits_meta")
    errs = mod.validate(bad, hub_data, hub_html, dd, opgg_cache)
    assert any("traits_meta" in e for e in errs), errs[:5]

    bad = json.loads(json.dumps(meta))
    bad["traits_meta"].pop("EDM")
    errs = mod.validate(bad, hub_data, hub_html, dd, opgg_cache)
    assert any("traits_meta" in e for e in errs), errs[:5]

    # 5) provisional 불일치
    bad = json.loads(json.dumps(meta))
    bad["decks"][0]["traits_meta"][0]["provisional"] = True
    errs = mod.validate(bad, hub_data, hub_html, dd, opgg_cache)
    assert any("provisional" in e for e in errs), errs[:5]


# --------------------------------------------------------------------------- #
# 7) CLI — --check / --offline --json
# --------------------------------------------------------------------------- #
def test_sync_script_check_runs_offline():
    out = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    assert "OK" in out.stdout and "오류 0건" in out.stdout


def test_sync_script_offline_json_has_traits_and_no_drift(meta, hub_data, dd, opgg_cache):
    out = subprocess.run([sys.executable, str(SCRIPT), "--offline", "--json"],
                         capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    rep = json.loads(out.stdout)
    assert rep["ok"] is True and rep["mode"] == "dry-run"
    assert rep["decks"] == 11 and rep["boards"] == 11
    assert rep["patch_version"] == "19.2" and rep["augment_patch"] == "19.1"
    assert isinstance(rep["stats_changes"], list)  # 246-A: 허브 대비 변동 요약 — 비어 있지 않을 수 있다(허브는 별도 반영)
    assert rep["problems"] == [] and rep["validation_errors"] == []
    # 246-A: 오프라인 재계산(캐시만) 결과가 현재 meta.json 과 같아야 한다(드리프트 0).
    mod = load_sync_module()
    rebuilt, problems = mod.build_snapshot(hub_data, dd, opgg_cache, datetime.fromisoformat(meta["updated_at"]),
                                          None, meta.get("meta_checked_before"))
    assert problems == []
    assert [d["stats"] for d in rebuilt["decks"]] == [d["stats"] for d in meta["decks"]]


def test_offline_rebuild_reproduces_traits_meta(meta, hub_data, dd, opgg_cache):
    """캐시만으로 다시 정규화해도 traits_meta 가 현재 meta.json 과 같다(멱등·SSOT)."""
    mod = load_sync_module()
    from datetime import datetime
    now = datetime.fromisoformat(meta["updated_at"])
    rebuilt, problems = mod.build_snapshot(hub_data, dd, opgg_cache, now, None, meta.get("meta_checked"))
    assert problems == []
    assert rebuilt["traits_meta"] == meta["traits_meta"]
    for a, b in zip(rebuilt["decks"], meta["decks"]):
        assert a["traits_meta"] == b["traits_meta"], a["id"]
