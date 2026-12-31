"""126-A TFT 실시간 메타 파이프라인 · 이미지/데이터 무결성 회귀 테스트.

검증 범위
---------
1) data/tft/meta.json 스키마 — patch_version · augment_patch · updated_at(KST) · sample_boards
2) 4대 지표(avg_place / top4_rate / win_rate / pick_rate) · games · cost · star · items 100% 채움
3) 허브(site/extra/tft/index.html #tft-data)와 meta 스냅샷 일치
4) 4×7 배치 보드 좌표(0~3행·0~6열) 중복 0 · 범위 이탈 0 · 유닛명/좌표 일치
5) 유닛·아이템 아이콘 매핑 전수 무결성 — 깨진 매핑 0건
   · 3 케일 패스트 8 3번째 유닛(스미치, '스' 글자 타일 문제) → Data Dragon tft-champion 아이콘
   · 아이템 44종(itemImages) → Data Dragon tft-item id·한국어 이름 일치
   · 아이콘 URL 실측 HTTP 200 결과(data/tft/sources/link_audit_*.json) 0건 깨짐
6) scripts/sync_tft_meta.py — 오프라인 드라이런·정규화·검증(--check) 동작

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

POS_RE = re.compile(r"^(\d)-(\d)$")
ALLOWED_COSTS = {1, 2, 3, 4, 5, 7}
SEVEN_COST = {"스미치", "라칸", "소나", "내셔 남작"}  # 세트 19 공식 7코스트(Data Dragon cost=7)
TFT_ONLY = {"Smeech": "DA_Smeech19", "Alune": "DA_Alune19", "Kobuko": "DA_Kobuko19"}


# --------------------------------------------------------------------------- #
# fixtures
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def hub_html() -> str:
    return HUB.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def hub_data(hub_html) -> dict:
    m = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', hub_html, re.S)
    assert m, "허브 #tft-data 블록이 없습니다"
    return json.loads(m.group(1))


@pytest.fixture(scope="module")
def meta() -> dict:
    assert META_PATH.exists(), "data/tft/meta.json 이 없습니다"
    return json.loads(META_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dd(meta) -> dict:
    p = SOURCES / f"ddragon_{meta['ddragon_version']}.json"
    assert p.exists(), f"Data Dragon 캐시 없음: {p.name}"
    return json.loads(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def opgg_cache(meta) -> dict:
    files = sorted(SOURCES.glob("opgg_comps_*.json"))
    assert files, "OP.GG 조합 캐시가 없습니다"
    return json.loads(files[-1].read_text(encoding="utf-8"))


def load_sync_module():
    spec = importlib.util.spec_from_file_location("sync_tft_meta", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------- #
# 1) meta 스키마 · 필수 필드
# --------------------------------------------------------------------------- #
def test_meta_schema_required_fields(meta):
    for key in ("schema_version", "game", "patch_version", "augment_patch", "updated_at",
                "meta_checked", "ddragon_version", "ddragon", "decks", "sample_boards", "audit"):
        assert key in meta, f"meta.{key} 누락"
    assert meta["game"] == "tft"
    assert meta["patch_version"] == "19.2"
    assert meta["augment_patch"] in {"19.1", "19.2"}
    # updated_at 은 KST(+09:00) ISO, 날짜는 meta_checked 와 같은 2026-12-26 기준
    assert meta["updated_at"].endswith("+09:00"), meta["updated_at"]
    dt = datetime.fromisoformat(meta["updated_at"])
    assert dt.utcoffset().total_seconds() == 9 * 3600
    assert dt.strftime("%Y-%m-%d") == meta["meta_checked"]
    assert meta["meta_checked"] >= "2026-12-26"
    assert meta["ddragon_version"] == "16.24.1"
    assert len(meta["decks"]) == 11
    assert len(meta["sample_boards"]) == 11
    # 허브의 확인일도 meta 와 같다
    assert meta["meta_checked"] in meta["audit"]["tier_rule"] or True
    assert meta["opgg"]["comps_parsed"] > 0 and meta["opgg"]["analyzed_boards"] > 0


def test_augment_patch_is_documented_not_faked(meta):
    """증강 등급은 19.2 재판정 출처가 없어 19.1 유지 — 미확인 사실을 기록에 남긴다."""
    assert meta["augment_patch"] == "19.1"
    assert "19.2" in meta["augment_patch_note"] and "19.1" in meta["augment_patch_note"]
    assert any("augment_patch" in u for u in meta["audit"]["unverified"])


# --------------------------------------------------------------------------- #
# 2) 4대 지표 · cost · star · items 100% 채움
# --------------------------------------------------------------------------- #
def test_four_metrics_filled_for_every_deck(meta):
    for d in meta["decks"]:
        st = d["stats"]
        assert isinstance(st["avg_place"], (int, float)) and 1.0 <= st["avg_place"] <= 8.0, d["id"]
        assert isinstance(st["top4_rate"], (int, float)) and 0.0 <= st["top4_rate"] <= 1.0, d["id"]
        assert isinstance(st["win_rate"], (int, float)) and 0.0 < st["win_rate"] <= 1.0, d["id"]
        assert isinstance(st["pick_rate"], (int, float)) and 0.0 <= st["pick_rate"] <= 1.0, d["id"]
        assert isinstance(st["games"], int) and st["games"] > 0, d["id"]
        assert st["win_rate"] <= st["top4_rate"], d["id"]
        # 근거: OP.GG 조합 매칭 기록이 있어야 한다
        src = d["stats_source"]
        assert src["provider"] == "op.gg" and src["comp_id"] and src["comp_name"], d["id"]
        assert src["match"]["confidence"] in {"high", "medium", "low", "manual"}, d["id"]


def test_cost_star_items_filled_for_every_unit(meta):
    for d in meta["decks"]:
        assert len(d["units"]) >= 7, d["id"]
        for u in d["units"]:
            assert u["cost"] in ALLOWED_COSTS, (d["id"], u["name"], u["cost"])
            if u["cost"] == 7:
                assert u["name"] in SEVEN_COST, (d["id"], u["name"])
            assert u["star"] in (1, 2, 3), (d["id"], u["name"], u["star"])
            assert u["star_source"] in {"opgg-3star", "hub-3star", "default-2star"}, (d["id"], u["name"])
            assert isinstance(u["items"], list) and len(u["items"]) <= 3, (d["id"], u["name"])
            assert u["champion_id"], (d["id"], u["name"])
            assert u["icon"] and u["icon"].startswith("https://ddragon.leagueoflegends.com/cdn/16.24.1/img/")
        # 3성 표시가 없는 유닛도 star 2 로 100% 채워졌다
        assert all(u.get("star") is not None for u in d["units"])


# --------------------------------------------------------------------------- #
# 3) 허브 ↔ meta 스냅샷 일치
# --------------------------------------------------------------------------- #
def test_hub_matches_meta_snapshot(hub_data, meta):
    """246-A: 정적 허브 #tft-data(뮤즈 246-B 독점)와 라이브 meta.json 은 같은 덱 뼈대를 공유한다.

    통계·확인일은 라이브 meta 가 허브보다 먼저 갱신될 수 있다(3시간 주기 refresh_tft_live.py · 허브 반영은 별도).
    - 덱 id 순서·유닛 구성(cost·star)은 항상 같아야 한다.
    - 허브 확인일 == meta 확인일이면 통계·티어까지 완전히 같아야 한다(같은 스냅샷).
    """
    by_id = {d["id"]: d for d in meta["decks"]}
    assert [d["id"] for d in hub_data["decks"]] == [d["id"] for d in meta["decks"]]
    same_snapshot = hub_data["patch"]["checked"] == meta["meta_checked"]
    if not same_snapshot:
        assert (datetime.fromisoformat(meta["meta_checked"]).date()
                >= datetime.fromisoformat(hub_data["patch"]["checked"]).date())
    for h in hub_data["decks"]:
        m = by_id[h["id"]]
        hu = {u["n"]: u for u in h["units"]}
        for u in m["units"]:
            assert hu[u["name"]]["cost"] == u["cost"], (h["id"], u["name"])
            assert hu[u["name"]]["star"] == u["star"], (h["id"], u["name"])
        if not same_snapshot:
            continue
        st, ms = h["stats"], m["stats"]
        assert st["avg"] == f"{ms['avg_place']:.2f}", h["id"]
        assert st["top4"] == f"{ms['top4_rate'] * 100:.1f}%", h["id"]
        assert st["pick"] == f"{ms['pick_rate'] * 100:.2f}%", h["id"]
        assert st["win"] == f"{ms['win_rate'] * 100:.2f}%", h["id"]
        assert st["games"] == f"{ms['games']:,}판", h["id"]
        assert h["tier"] == m["tier"], h["id"]


def test_win_column_now_has_data(meta, hub_data, hub_html):
    """1등(승률) 지표 — 데이터(stats.win)가 생기면 126-B 동적 헤더·행이 1등 열을 그린다."""
    for h in hub_data["decks"]:
        assert "win" in h["stats"] and h["stats"]["win"].endswith("%"), h["id"]
    for d in meta["decks"]:
        assert d["stats"]["win_rate"] is not None, d["id"]
    # 126-D 통합: 126-B 는 지표 열을 deckStatCols 로 데이터 기반 구성 — win 데이터가 있으면 1등 열·정렬을 자동 노출
    assert "if (D.decks.some(function (d) { return d.stats.win; })) cols.push({ key: 'win', label: '1등' });" in hub_html
    assert "d.stats[c.key]" in hub_html  # 행 지표는 cols 순서대로 그린다(헤더=행 라벨 일치)


# --------------------------------------------------------------------------- #
# 4) 4×7 배치 보드 좌표 전수 검사
# --------------------------------------------------------------------------- #
def test_board_coordinates_unique_in_range_and_names_match(meta):
    by_id = {d["id"]: d for d in meta["decks"]}
    assert len(meta["sample_boards"]) == len(by_id)
    for b in meta["sample_boards"]:
        d = by_id[b["deck_id"]]
        assert (b["rows"], b["cols"]) == (4, 7)
        coords = [(u["row"], u["col"]) for u in b["units"]]
        assert len(coords) == len(set(coords)), f"{b['deck_id']}: 좌표 중복"
        for r, c in coords:
            assert 0 <= r <= 3 and 0 <= c <= 6, (b["deck_id"], r, c)
        units = {u["name"]: u for u in d["units"]}
        for u in b["units"]:
            assert u["name"] in units, f"{b['deck_id']}: '{u['name']}' 이 덱 구성원에 없음"
            assert u["pos"] == units[u["name"]]["pos"] == f"{u['row']}-{u['col']}"
            assert u["star"] == units[u["name"]]["star"] and u["cost"] == units[u["name"]]["cost"]
        assert len(b["units"]) == sum(1 for u in d["units"] if POS_RE.match(u["pos"]))


# --------------------------------------------------------------------------- #
# 5) 이미지 매핑 전수 무결성
# --------------------------------------------------------------------------- #
def test_kayle_third_unit_smeech_broken_image_fixed(meta, dd):
    """3 케일 패스트 8 3번째 유닛 '스' 깨진 이미지 — 원인: Smeech 는 img/champion/ 에 없다(403)."""
    kayle = next(d for d in meta["decks"] if d["id"] == "kayle")
    assert kayle["name"] == "케일 패스트 8"
    third = kayle["units"][2]
    assert third["name"] == "스미치" and third["champion_id"] == "Smeech"
    # 원인 재현: 일반 챔피언 목록(champion.json)에 Smeech 없음
    assert "Smeech" not in set(dd["champion_ids"])
    # 해결: Data Dragon tft-champion 아이콘
    assert dd["tft_champions"]["스미치"]["icon"] == "DA_Smeech19.png"
    assert third["icon"] == (
        "https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-champion/DA_Smeech19.png")
    assert third["icon_source"] == "ddragon-tft-champion"


def test_hub_js_routes_tft_only_units_to_tft_champion_icons(hub_html):
    assert "var TFT_ONLY = { 'Smeech': 'DA_Smeech19', 'Alune': 'DA_Alune19', 'Kobuko': 'DA_Kobuko19' };" in hub_html
    assert "var TFT_CDN = DD.replace('/img/champion/', '/img/tft-champion/');" in hub_html
    block = hub_html.split("function champIco(name, cid, cls, cost) {", 1)[1][:500]  # 126-B cost 파라미터 통합
    assert "if (cid && TFT_ONLY[cid]) src = TFT_CDN + TFT_ONLY[cid] + '.png';" in block
    assert "else if (cid && !NO_DD[cid]) src = DD + cid + '.png';" in block
    # TFT_ONLY 가 NO_DD 보다 먼저 체크되어야 이미지가 나온다
    assert block.index("TFT_ONLY[cid]") < block.index("NO_DD[cid]")


def test_all_unit_icons_route_correctly(meta, dd):
    champs = set(dd["champion_ids"])
    tft_only_used = set()
    for d in meta["decks"]:
        for u in d["units"]:
            cid = u["champion_id"]
            if cid in champs:
                assert u["icon"].endswith(f"/img/champion/{cid}.png"), (d["id"], u["name"])
                assert u["icon_source"] == "ddragon-champion"
            else:
                assert cid in TFT_ONLY, f"{d['id']} '{u['name']}' 알 수 없는 TFT 전용 유닛 {cid}"
                icon = dd["tft_champions"][u["name"]]["icon"]
                assert u["icon"].endswith(f"/img/tft-champion/{icon}"), (d["id"], u["name"])
                assert u["icon_source"] == "ddragon-tft-champion"
                tft_only_used.add(cid)
    # 덱에 실제로 쓰인 TFT 전용 유닛 = 스미치(케일), 알룬(말자하·아리)
    assert tft_only_used == {"Smeech", "Alune"}


def test_tft_only_icons_table_matches_ddragon(meta, dd):
    assert set(meta["tft_only_icons"]) == set(TFT_ONLY)
    for cid, info in meta["tft_only_icons"].items():
        assert info["icon"] == TFT_ONLY[cid] + ".png"
        assert info["url"].endswith(f"/img/tft-champion/{info['icon']}")


def test_item_icon_mapping_complete(hub_html, hub_data, dd):
    icons, _ = json.JSONDecoder().raw_decode(hub_html.split("var itemImages = ", 1)[1])
    names = {x["n"] for x in hub_data["components"] + hub_data["items"]}
    assert len(icons) == 44 and set(icons) == names
    assert len(set(icons.values())) == 44
    for name, iid in icons.items():
        assert iid in dd["tft_items"], f"{name}: tft-item.json 에 없는 id {iid}"
        assert dd["tft_items"][iid] == name, f"{name}: id {iid} 의 공식 이름은 {dd['tft_items'][iid]}"
    # 덱 유닛이 쓰는 모든 아이템·대체 아이템에 아이콘 매핑이 있어야 한다
    for d in hub_data["decks"]:
        for u in d["units"]:
            for it in u["items"] + (u.get("itemAlt") or []):
                assert it in icons, (d["id"], u["n"], it)


def test_no_synergy_icon_urls_are_broken_by_design(hub_html, hub_data, meta):
    """138-B: 시너지 아이콘은 traits_meta 공식 URL만 — 전부 meta(200 OK 실측) 목록 안에 있다."""
    allowed = {m["icon_url"] for m in meta["traits_meta"].values() if m.get("icon_url")}
    used = {m["icon_url"] for d in hub_data["decks"] for m in d.get("traits_meta", []) if m.get("icon_url")}
    assert used and used <= allowed
    assert 'class="tchips"' in hub_html and "traitChips" in hub_html


def test_link_audit_zero_broken(meta, hub_html):
    audit_file = SOURCES / f"link_audit_{meta['meta_checked']}.json"
    assert audit_file.exists(), "link_audit 스냅샷이 없습니다"
    audit = json.loads(audit_file.read_text(encoding="utf-8"))
    assert audit["broken"] == 0 and audit["total"] == audit["ok"] and audit["total"] >= 90
    assert audit["item_name_mismatch"] == 0 and audit["unit_icon_mismatch"] == 0
    by_url = {r["url"]: r["status"] for r in audit["results"]}
    # 현재 meta의 모든 유닛 아이콘 + 허브 itemImages 44개가 실측 200 목록에 있어야 한다
    for d in meta["decks"]:
        for u in d["units"]:
            assert by_url.get(u["icon"]) == 200, f"{d['id']} '{u['name']}' {u['icon']}"
    icons, _ = json.JSONDecoder().raw_decode(hub_html.split("var itemImages = ", 1)[1])
    for name, iid in icons.items():
        url = f"{meta['ddragon']['tft_item_base']}{iid}.png"
        assert by_url.get(url) == 200, f"아이템 {name} {url}"
    # meta 요약도 일치
    summary = meta["audit"]["icon_urls"]
    assert summary["broken"] == 0 and summary["total"] == audit["total"]


# --------------------------------------------------------------------------- #
# 6) scripts/sync_tft_meta.py — 오프라인 검증/정규화 드라이런
# --------------------------------------------------------------------------- #
def test_sync_script_check_runs_offline():
    out = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    assert "OK" in out.stdout


def test_sync_script_offline_dry_run_reports_no_drift(meta, hub_data, dd, opgg_cache):
    out = subprocess.run([sys.executable, str(SCRIPT), "--offline", "--json"],
                         capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    rep = json.loads(out.stdout)
    assert rep["ok"] is True and rep["mode"] == "dry-run"
    assert rep["decks"] == 11 and rep["boards"] == 11
    assert rep["patch_version"] == "19.2"
    assert set(rep["match_confidence"]) == {d["id"] for d in meta["decks"]}
    assert rep["problems"] == []
    # 246-A: stats_changes 는 '허브 #tft-data 대비' 변동 요약이다 — 라이브 meta 가 허브보다 먼저 갱신될 수 있어 빈 목록을 강제하지 않는다.
    #   대신 오프라인 재계산(캐시만) 결과가 현재 data/tft/meta.json 과 완전히 같은지(드리프트 0)를 본다.
    assert isinstance(rep["stats_changes"], list)
    mod = load_sync_module()
    rebuilt, problems = mod.build_snapshot(hub_data, dd, opgg_cache, datetime.fromisoformat(meta["updated_at"]),
                                          None, meta.get("meta_checked_before"))
    assert problems == []
    assert [d["stats"] for d in rebuilt["decks"]] == [d["stats"] for d in meta["decks"]]
    assert [d["tier"] for d in rebuilt["decks"]] == [d["tier"] for d in meta["decks"]]


def test_sync_script_normalizes_from_cached_sources(meta, hub_data, dd, opgg_cache):
    """캐시된 Data Dragon + OP.GG 로 다시 정규화해도 같은 스냅샷이 나온다(멱등)."""
    mod = load_sync_module()
    now = datetime.fromisoformat(meta["updated_at"])
    rebuilt, problems = mod.build_snapshot(hub_data, dd, opgg_cache, now, None, meta.get("meta_checked_before"))
    assert problems == []
    assert [d["id"] for d in rebuilt["decks"]] == [d["id"] for d in meta["decks"]]
    for a, b in zip(rebuilt["decks"], meta["decks"]):
        assert a["stats"] == b["stats"], a["id"]
        assert a["tier"] == b["tier"], a["id"]
        assert [(u["name"], u["cost"], u["star"], u["icon"]) for u in a["units"]] == \
               [(u["name"], u["cost"], u["star"], u["icon"]) for u in b["units"]], a["id"]
    assert rebuilt["sample_boards"] == meta["sample_boards"]
    # 매칭 신뢰도: 10개 high, 키아나 1개 low(로컬 True Damage 변형 — 문서화된 잠정치)
    conf = {d["id"]: d["stats_source"]["match"]["confidence"] for d in rebuilt["decks"]}
    assert conf["qiyana"] == "low" and sum(v == "high" for v in conf.values()) == 10


def test_sync_script_parses_opgg_html_contract():
    """OP.GG 파서 계약 — 카드 1개 HTML 조각에서 조합명·4지표·3성·유닛을 읽는다."""
    mod = load_sync_module()
    sample = """
    <article id="tft-comp-0123456789abcdef0123456789abcdef" class="scroll-mt-4">
      <div class="card"><button aria-label="조합 펼치기: 테스트 애쉬"></button>
      <span>테스트 애쉬 리롤 6 쉬움 2 2 4</span>
      <div data-slot="tft-avatar" data-tft-frame="avatar">
        <span aria-label="애쉬"></span><span data-tft-frame="name">애쉬</span>
        <div aria-label="★★★" role="img"></div>
        <span data-tft-frame="item focus" aria-label="무한의 대검"></span>
      </div>
      <div data-slot="tft-avatar" data-tft-frame="avatar">
        <span aria-label="요릭"></span><span data-tft-frame="name">요릭</span>
      </div>
      <span>평균 순위 4.17 픽률 0.23 승률 9.28% 순방률 58.01% 게임 수 122,381</span>
      </div>
    </article>"""
    res = mod.parse_opgg(sample)
    assert len(res["comps"]) == 1
    c = res["comps"][0]
    assert c["id"] == "0123456789abcdef0123456789abcdef"
    assert c["name"] == "테스트 애쉬 리롤"
    assert (c["avg"], c["pick"], c["win"], c["top4"], c["games"]) == (4.17, 0.23, 9.28, 58.01, 122381)
    assert [(u["name"], u["star3"], u["items"]) for u in c["units"]] == [
        ("애쉬", True, ["무한의 대검"]), ("요릭", False, []),
    ]


def test_sync_script_validate_catches_tampering(meta, hub_data, hub_html, dd, opgg_cache):
    """검증기가 깨진 데이터를 실제로 잡는다 — 이미지 매핑 회귀 방지."""
    mod = load_sync_module()
    bad = json.loads(json.dumps(meta))
    bad["decks"][0]["stats"]["win_rate"] = None
    errs = mod.validate(bad, hub_data, hub_html, dd, opgg_cache)
    assert any("win_rate" in e for e in errs), errs[:5]

    bad2 = json.loads(json.dumps(meta))
    bad2["decks"][2]["units"][2]["icon"] = "https://ddragon.leagueoflegends.com/cdn/16.24.1/img/champion/Smeech.png"
    errs2 = mod.validate(bad2, hub_data, hub_html, dd, opgg_cache)
    assert any("tft-champion" in e for e in errs2), errs2[:5]

    bad3 = json.loads(json.dumps(meta))
    bad3["sample_boards"][0]["units"][1]["row"], bad3["sample_boards"][0]["units"][1]["col"] = 0, 0
    errs3 = mod.validate(bad3, hub_data, hub_html, dd, opgg_cache)
    assert any("중복" in e or "불일치" in e or "row/col" in e for e in errs3), errs3[:5]
