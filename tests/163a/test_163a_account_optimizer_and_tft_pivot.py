"""163-A: 실버 팰리스 계정 최적화 추천 엔진 + TFT 증강·재료 복합 피벗 매핑 회귀 테스트.

    python3 -m pytest tests/163a/ -v

검증 범위
---------
1) `data/game-data/silver-palace/account-optimizer.json`
   - 캐릭터 20명 정규화 테이블이 characters.json · attributes.json · facts.json 과 일치(중복 0).
   - 활력 240 구간별(early/mid/end) 루트 합계 == 240(초과 0), 검증된 비용(30·60)만 참조.
2) `scripts/validate_account_optimizer.py`
   - `--check` · `--owned ... --stage ...` · `--tft-check` · `--tft-fit` CLI.
   - 보유 4인 미만 / 정확히 4인 / 다수(20명) / 중복 ID / 알 수 없는 ID 엣지 케이스.
   - 3+1 공명·격파·생존 가중치와 결정론적 정렬(입력 순서 무관·동점 규칙).
   - `build_vitality_route`: 240 이하 가용 활력에서도 초과 0.
3) `data/tft/meta.json` aug_tags · core_augments · aug_pivot
   - 허브 증강 20종 · 재료 8종 · 덱 11종만 참조(없는 ID 0건), 등급 일치, 실버 등급 미보유는 빈 배열.
   - 덱 aug_tags == core_augments 태그 합집합(정합), 참조 무결성 변조(tamper) 검출.
   - 보유 증강 + 재료 아이템 덱 적합도 계산·결정론성.
   - 기존 126-A · 133-A 계약(덱 11 · traits_meta 21 · sync_tft_meta validate) 유지.

네트워크를 쓰지 않는다.
"""
from __future__ import annotations

import copy
import importlib.util
import itertools
import json
import random
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate_account_optimizer.py"
OPT_PATH = ROOT / "data" / "game-data" / "silver-palace" / "account-optimizer.json"
SP_DIR = ROOT / "data" / "game-data" / "silver-palace"
TFT_META = ROOT / "data" / "tft" / "meta.json"
TFT_HUB = ROOT / "site" / "extra" / "tft" / "index.html"
TFT_SOURCES = ROOT / "data" / "tft" / "sources"
SYNC_SCRIPT = ROOT / "scripts" / "sync_tft_meta.py"
OVERLAY_SCRIPT = ROOT / "scripts" / "build_overlay_bundle.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("validate_account_optimizer_163a", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return _load_module()


@pytest.fixture(scope="module")
def data():
    return json.loads(OPT_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def src():
    return {
        "characters": json.loads((SP_DIR / "characters.json").read_text(encoding="utf-8")),
        "attributes": json.loads((SP_DIR / "attributes.json").read_text(encoding="utf-8")),
        "facts": json.loads((SP_DIR / "facts.json").read_text(encoding="utf-8")),
    }


@pytest.fixture(scope="module")
def tft_meta():
    return json.loads(TFT_META.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def tft_hub():
    html = TFT_HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="tft-data"[^>]*>(.*?)</script>', html, re.S)
    assert m
    return json.loads(m.group(1))


# --------------------------------------------------------------------------- #
# 1) account-optimizer.json 스키마 · 캐릭터 ID 무결성
# --------------------------------------------------------------------------- #
def test_check_cli_passes():
    out = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    assert "OK" in out.stdout and "오류 0건" in out.stdout


def test_character_table_matches_source_ssot(data, src, mod):
    assert mod.validate_optimizer_data(data) == []
    assert len(data["characters"]) == 20
    ids = [c["id"] for c in data["characters"]]
    assert len(ids) == len(set(ids)) == 20
    assert ids == [r["id"] for r in src["characters"]["roster"]]

    by_id = {c["id"]: c for c in data["characters"]}
    for r in src["characters"]["roster"]:
        c = by_id[r["id"]]
        for field in ("name", "en", "rarity", "attr", "role", "roleLabel", "obtain"):
            assert c[field] == r[field], (r["id"], field)
        assert c["resonance"]["name"] == src["attributes"]["resonance"][r["attr"]]["name"]
        assert 2 <= len(c["guide_partners"]) <= 3
        assert all(p in by_id for p in c["guide_partners"])
    # 무료·첫 뽑기 확정(알프) 접근성 — 6명 무료 + 알프 1명
    assert sum(1 for c in data["characters"] if c["f2p_access"]) == 7
    assert by_id["alf"]["starter_guaranteed"] is True
    assert data["facts"]["free_obtain_count"] == 6


def test_optimizer_facts_match_source(data, src):
    f = data["facts"]
    assert f["roster_total"] == 20 and f["attribute_count"] == 7 and f["role_count"] == 4
    assert f["vitality_cap"] == src["facts"]["vitality"]["cap"] == 240
    assert f["vitality_recovery_minutes"] == src["facts"]["vitality"]["recovery_minutes"] == 6
    assert f["free_time_cap"] == src["facts"]["vitality"]["free_time_cap"] == 300
    assert f["gate_vitality_cost"] == 30 and f["case_review_vitality_cost"] == 60
    assert f["case_review_weekly_limit"] == 3 and f["case_review_weekly_vitality_budget"] == 180
    assert (f["boss_stun_gauge"], f["stun_per_break_hit"], f["hits_to_break"]) == (8000, 600, 14)


def test_scoring_weights_are_marked_editorial(data):
    s = data["scoring"]
    assert s["status"] == "editorial"
    assert "편집 가중치" in s["note"]
    w = s["weights"]
    assert set(w["role_covered"]) == {"dealer", "breaker", "support", "sustain"}
    assert set(w["resonance"]) == {"all_same_4", "three_plus_one", "two", "one"}
    assert w["resonance"]["three_plus_one"] > w["resonance"]["two"] > w["resonance"]["one"]


def test_validate_catches_optimizer_tampering(data, mod):
    bad = copy.deepcopy(data)
    bad["characters"][0]["id"] = bad["characters"][1]["id"]
    assert any("id 중복" in e or "순서" in e for e in mod.validate_optimizer_data(bad))

    bad = copy.deepcopy(data)
    bad["characters"][0]["attr"] = "unknown-attr"
    assert any("attr" in e or "resonance" in e for e in mod.validate_optimizer_data(bad))

    bad = copy.deepcopy(data)
    bad["vitality"]["stages"]["early"]["route"][0]["count"] = 1
    assert any("합계" in e for e in mod.validate_optimizer_data(bad))

    bad = copy.deepcopy(data)
    bad["vitality"]["stages"]["mid"]["route"].append({"content_id": "bogus", "count": 1})
    assert any("content_id" in e for e in mod.validate_optimizer_data(bad))

    bad = copy.deepcopy(data)
    bad["vitality"]["contents"][0]["cost"] = 35
    assert any("30의 배수" in e for e in mod.validate_optimizer_data(bad))

    bad = copy.deepcopy(data)
    bad["scoring"]["status"] = "verified"
    assert any("editorial" in e for e in mod.validate_optimizer_data(bad))


# --------------------------------------------------------------------------- #
# 2) 계정 최적화 추천 엔진 — 엣지 케이스 · 결정론
# --------------------------------------------------------------------------- #
def test_normalize_owned_dedupes_and_reports_unknown(mod, data):
    valid, unknown, dup = mod.normalize_owned("detective, detective, bogus, TINSLEY, ,bogus", data)
    assert valid == ["detective", "tinsley"]
    assert dup == ["detective"]
    assert unknown == ["bogus"]


def test_under_four_owned_is_safe_and_suggests_free_fill(mod, data):
    reco = mod.recommend_parties("detective,lorin", data)
    assert reco["owned_count"] == 2
    assert reco["parties"] == [] and reco["combination_count"] == 0
    assert "부족" in reco["message"]
    assert len(reco["fill_candidate_ids"]) == 2
    by_id = {c["id"]: c for c in data["characters"]}
    assert all(by_id[cid]["f2p_access"] for cid in reco["fill_candidate_ids"])

    reco0 = mod.recommend_parties("", data)
    assert reco0["owned_count"] == 0 and reco0["parties"] == []
    reco_only_unknown = mod.recommend_parties("bogus,nope", data)
    assert reco_only_unknown["owned_count"] == 0 and reco_only_unknown["unknown_ids"] == ["bogus", "nope"]


def test_exact_four_owned_returns_single_party(mod, data):
    reco = mod.recommend_parties("detective,tinsley,susan,gratia", data)
    assert reco["combination_count"] == 1
    assert len(reco["parties"]) == 1
    p = reco["parties"][0]
    assert p["rank"] == 1
    assert set(p["member_ids"]) == {"detective", "tinsley", "susan", "gratia"}
    assert p["missing_roles"] == []
    assert "모두 충족" in p["missing_role_tip"]
    # 3+1: 탐정·수잔(중력 2) + 틴슬리·그라티아 → 상위 속성 2
    assert p["resonance"]["pattern"] == "two"
    assert p["score"]["total_score"] == sum(v for k, v in p["score"].items() if k != "total_score")


def test_many_owned_returns_top3_optimal_and_deterministic(mod, data):
    all_ids = [c["id"] for c in data["characters"]]
    reco = mod.recommend_parties(all_ids, data)
    assert reco["combination_count"] == sum(1 for _ in itertools.combinations(all_ids, 4)) == 4845
    parties = reco["parties"]
    assert len(parties) == 3
    totals = [p["score"]["total_score"] for p in parties]
    assert totals == sorted(totals, reverse=True)
    for p in parties:
        assert len(p["members"]) == 4 and len(set(p["member_ids"])) == 4
        for key in ("role_score", "resonance_score", "breaker_score", "sustain_score", "synergy_score"):
            assert key in p["score"]
        assert "\n" not in p["missing_role_tip"]

    # 독립 계산으로 TOP 1 이 전체 조합 최대 점수임을 확인
    best = max(mod.score_party(list(c), data)["score"]["total_score"] for c in itertools.combinations(all_ids, 4))
    assert parties[0]["score"]["total_score"] == best

    # 입력 순서·중복과 무관하게 같은 TOP 3(결정론)
    base = [p["member_ids"] for p in parties]
    rng = random.Random(20261227)
    for _ in range(5):
        shuffled = all_ids[:] + ["detective", "bogus"]
        rng.shuffle(shuffled)
        r2 = mod.recommend_parties(shuffled, data)
        assert [p["member_ids"] for p in r2["parties"]] == base
        assert [p["score"]["total_score"] for p in r2["parties"]] == totals
        assert r2["unknown_ids"] == ["bogus"]


def test_three_plus_one_resonance_breaker_sustain_scores(mod, data):
    # 3+1 공명: 정화(alba) 3 + 연소 1
    p_31 = mod.score_party(["tinsley", "cynthia-2", "gucia", "cinderella"], data)
    assert p_31["resonance"]["pattern"] == "three_plus_one"
    assert p_31["resonance"]["attr"] == "alba" and p_31["resonance"]["count"] == 3
    assert p_31["score"]["resonance_score"] == data["scoring"]["weights"]["resonance"]["three_plus_one"]
    # 모두 다른 속성
    p_diff = mod.score_party(["detective", "tinsley", "firtho", "cordelia"], data)
    assert p_diff["resonance"]["pattern"] == "one"
    assert p_diff["score"]["resonance_score"] == data["scoring"]["weights"]["resonance"]["one"]

    # 격파·생존이 있으면 점수가 붙고, 빠지면 0 + 부족 안내
    p_no_breaker = mod.score_party(["detective", "cynthia-2", "firtho", "susan"], data)
    assert p_no_breaker["breaker"]["present"] is False
    assert p_no_breaker["score"]["breaker_score"] == 0
    assert "breaker" in p_no_breaker["missing_roles"]
    p_no_sustain = mod.score_party(["detective", "tinsley", "cynthia-2", "susan"], data)
    assert p_no_sustain["sustain"]["present"] is False
    assert p_no_sustain["score"]["sustain_score"] == 0
    assert "sustain" in p_no_sustain["missing_roles"]

    reco = mod.recommend_parties("detective,alf,bentham,rex", data)
    tip = reco["parties"][0]["missing_role_tip"]
    assert "자리 비었음" in tip and "보충 후보" in tip and "\n" not in tip


def test_owned_cli_json_contract(mod):
    out = subprocess.run(
        [sys.executable, str(SCRIPT), "--owned", "detective,tinsley,susan,gratia", "--stage", "early", "--json"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert out.returncode == 0, out.stdout + out.stderr
    payload = json.loads(out.stdout)
    assert payload["stage"] == "early"
    assert len(payload["recommendation"]["parties"]) == 1
    assert payload["vitality_route"]["total_cost"] == 240


# --------------------------------------------------------------------------- #
# 3) 활력 240 소모 루트
# --------------------------------------------------------------------------- #
def test_vitality_routes_sum_to_240_for_all_stages(data, mod):
    contents = {c["id"]: c for c in data["vitality"]["contents"]}
    assert data["vitality"]["cap"] == 240
    for stage in ("early", "mid", "end"):
        route = mod.build_vitality_route(data, stage)
        assert route["total_cost"] == 240
        assert route["remaining"] == 0
        assert sum(it["subtotal"] for it in route["items"]) == 240
        assert all(it["subtotal"] == it["cost"] * it["count"] for it in route["items"])
        running = 0
        for it in route["items"]:
            assert contents[it["content_id"]]["cost"] == it["cost"]
            assert it["cost"] in (30, 60)
            running += it["subtotal"]
            assert running <= 240
        assert route["daily_100_steps"]["satisfied"] is True  # 240 ≥ 150
        # 주간 사건 회고 한도(3회) 넘지 않음
        case_review = sum(it["count"] for it in route["items"] if it["content_id"] == "case-review")
        assert case_review <= 3


def test_vitality_route_never_exceeds_available(mod, data):
    for stage in ("early", "mid", "end"):
        for avail in (0, 29, 30, 85, 150, 239, 240):
            route = mod.build_vitality_route(data, stage, avail)
            assert route["total_cost"] <= avail
            assert route["remaining"] == avail - route["total_cost"] >= 0
            assert sum(it["subtotal"] for it in route["items"]) == route["total_cost"]
    r0 = mod.build_vitality_route(data, "early", 0)
    assert r0["items"] == [] and r0["total_cost"] == 0
    r150 = mod.build_vitality_route(data, "early", 150)
    assert r150["total_cost"] == 150 and r150["daily_100_steps"]["satisfied"] is True
    r60 = mod.build_vitality_route(data, "early", 60)
    assert r60["total_cost"] == 60 and r60["daily_100_steps"]["satisfied"] is False
    with pytest.raises(ValueError):
        mod.build_vitality_route(data, "unknown", 240)
    with pytest.raises(ValueError):
        mod.build_vitality_route(data, "early", 241)


def test_vitality_stage_routes_are_stage_specific(data):
    stages = data["vitality"]["stages"]
    early_ids = [e["content_id"] for e in stages["early"]["route"]]
    mid_ids = [e["content_id"] for e in stages["mid"]["route"]]
    end_ids = [e["content_id"] for e in stages["end"]["route"]]
    assert early_ids[0] == "combat-training"
    assert "implement-gate" in mid_ids and "case-review" in mid_ids
    assert "hotel-checkin" in end_ids and "case-review" in end_ids
    assert early_ids != mid_ids != end_ids


# --------------------------------------------------------------------------- #
# 4) TFT aug_tags · core_augments · aug_pivot 참조 무결성
# --------------------------------------------------------------------------- #
def test_tft_check_cli_passes():
    out = subprocess.run([sys.executable, str(SCRIPT), "--tft-check"], capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    assert "OK" in out.stdout and "오류 0건" in out.stdout


def test_tft_core_augments_only_reference_existing_catalog(tft_meta, tft_hub, mod):
    assert mod.validate_tft_pivot(tft_meta, tft_hub) == []
    catalog = {a["n"]: a["g"] for a in tft_hub["augments"]}
    assert len(catalog) == 20
    assert set(d["id"] for d in tft_meta["decks"]) == {
        "ashe", "jhin", "kayle", "qiyana", "morde", "draven", "jax", "viego", "malzahar", "ahri", "vayne"}
    pivot = tft_meta["aug_pivot"]
    vocab = set(pivot["tag_vocabulary"])
    assert pivot["grade_status"]["silver"] == "not_in_catalog"
    for d in tft_meta["decks"]:
        core = d["core_augments"]
        assert set(core) == {"prism", "gold", "silver"}
        assert core["silver"] == []  # 실버 증강 데이터 없음 — 날조 0
        assert 1 <= len(core["prism"]) <= 2 and 1 <= len(core["gold"]) <= 2
        names = []
        for grade, ko in (("prism", "프리즘"), ("gold", "골드")):
            for n in core[grade]:
                assert n in catalog, (d["id"], n)
                assert catalog[n] == ko, (d["id"], n, catalog[n])
                names.append(n)
        expected_tags = sorted({t for n in names for t in pivot["augment_tags"][n]})
        assert d["aug_tags"] == expected_tags, d["id"]
        assert d["aug_tags"] and set(d["aug_tags"]) <= vocab
        assert set(pivot["core_evidence"][d["id"]]) == set(names)


def test_tft_pivot_covers_all_hub_augments_components(tft_meta, tft_hub):
    pivot = tft_meta["aug_pivot"]
    vocab = set(pivot["tag_vocabulary"])
    assert set(pivot["augment_tags"]) == {a["n"] for a in tft_hub["augments"]}
    assert set(pivot["component_tags"]) == {c["k"] for c in tft_hub["components"]}
    for tags in list(pivot["augment_tags"].values()) + list(pivot["component_tags"].values()):
        assert tags and set(tags) <= vocab
    # 실버 등급은 허브 카탈로그에 없음 — 등급 목록·audit 기록으로 명시
    assert {a["g"] for a in tft_hub["augments"]} == {"골드", "프리즘"}
    assert any("core_augments" in u and "실버" in u for u in tft_meta["audit"]["unverified"])
    assert any("aug_pivot.weights" in u and "편집" in u for u in tft_meta["audit"]["unverified"])


def test_tft_validate_catches_tampering(tft_meta, tft_hub, mod):
    bad = copy.deepcopy(tft_meta)
    bad["decks"][0]["core_augments"]["prism"].append("없는 증강")
    assert any("없는 증강" in e for e in mod.validate_tft_pivot(bad, tft_hub))

    bad = copy.deepcopy(tft_meta)
    bad["decks"][0]["core_augments"]["prism"] = ["파묻힌 보물 III"]  # 골드 증강을 프리즘에
    assert any("등급 불일치" in e for e in mod.validate_tft_pivot(bad, tft_hub))

    bad = copy.deepcopy(tft_meta)
    bad["decks"][0]["core_augments"]["prism"] = ["프리즘 티켓", "미친 과학", "남작의 소굴"]
    assert any("0~2개" in e for e in mod.validate_tft_pivot(bad, tft_hub))

    bad = copy.deepcopy(tft_meta)
    bad["decks"][0]["core_augments"]["silver"] = ["프리즘 티켓"]
    assert any("silver" in e for e in mod.validate_tft_pivot(bad, tft_hub))

    bad = copy.deepcopy(tft_meta)
    bad["decks"][0]["aug_tags"] = ["made-up-tag"]
    assert any("모르는 태그" in e for e in mod.validate_tft_pivot(bad, tft_hub))

    bad = copy.deepcopy(tft_meta)
    bad["decks"][0]["aug_tags"] = ["item"]
    assert any("태그 합집합" in e for e in mod.validate_tft_pivot(bad, tft_hub))

    bad = copy.deepcopy(tft_meta)
    bad["decks"][0].pop("aug_tags")
    assert any("aug_tags 누락" in e for e in mod.validate_tft_pivot(bad, tft_hub))

    bad = copy.deepcopy(tft_meta)
    bad["aug_pivot"]["augment_tags"]["프리즘 티켓"].append("unknown")
    assert any("모르는 태그" in e for e in mod.validate_tft_pivot(bad, tft_hub))


def test_tft_pivot_fit_weights_and_determinism(tft_meta, tft_hub, mod):
    # 복제 생성 = draven/qiyana/viego/malzahar 코어 증강
    res = mod.score_tft_pivot(tft_meta, tft_hub, "복제 생성", "")
    assert res["augments"] == ["복제 생성"] and not res["unknown_augments"]
    top4 = {r["deck_id"] for r in res["ranked"][:4]}
    assert top4 == {"draven", "qiyana", "viego", "malzahar"}
    w = tft_meta["aug_pivot"]["weights"]
    for r in res["ranked"]:
        if r["deck_id"] in top4:
            assert r["breakdown"]["augment_score"] >= w["core_augment"]

    # 재료 bf(대검) → bf를 쓰는 덱이 그렇지 않은 덱보다 재료 점수가 높다
    res_bf = mod.score_tft_pivot(tft_meta, tft_hub, "", "bf")
    by_deck = {r["deck_id"]: r for r in res_bf["ranked"]}
    assert by_deck["vayne"]["breakdown"]["component_score"] > 0
    assert by_deck["ahri"]["breakdown"]["component_score"] > 0

    # 알 수 없는 증강/재료는 무시하고 보고
    res_bad = mod.score_tft_pivot(tft_meta, tft_hub, "없는 증강,복제 생성", "zzz,bf")
    assert res_bad["unknown_augments"] == ["없는 증강"]
    assert res_bad["unknown_components"] == ["zzz"]
    assert res_bad["augments"] == ["복제 생성"] and res_bad["components"] == ["bf"]

    # 결정론: 반복·입력 순서 무관 + 점수 내림차순
    a = mod.score_tft_pivot(tft_meta, tft_hub, ["복제 생성", "남작의 소굴"], ["bf", "rod"])
    b = mod.score_tft_pivot(tft_meta, tft_hub, ["남작의 소굴", "복제 생성"], ["rod", "bf"])
    assert a == b
    totals = [r["total"] for r in a["ranked"]]
    assert totals == sorted(totals, reverse=True)
    assert len(a["ranked"]) == 11 and [r["rank"] for r in a["ranked"]] == list(range(1, 12))

    out = subprocess.run(
        [sys.executable, str(SCRIPT), "--tft-fit", "--augments", "복제 생성", "--components", "bf", "--json"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert out.returncode == 0, out.stdout + out.stderr
    payload = json.loads(out.stdout)
    assert payload["augments"] == ["복제 생성"] and payload["components"] == ["bf"]
    assert len(payload["ranked"]) == 11


# --------------------------------------------------------------------------- #
# 5) 기존 126-A · 133-A 계약 호환 (메타 확장이 기존 필드를 훼손하지 않음)
# --------------------------------------------------------------------------- #
def test_existing_tft_126a_133a_contract_preserved(tft_meta, tft_hub):
    # 126-A 필수 필드·덱/보드 11
    for key in ("schema_version", "game", "patch_version", "augment_patch", "updated_at",
                "meta_checked", "ddragon_version", "ddragon", "decks", "sample_boards", "audit"):
        assert key in tft_meta
    assert len(tft_meta["decks"]) == 11 and len(tft_meta["sample_boards"]) == 11
    assert tft_meta["patch_version"] == "19.2" and tft_meta["augment_patch"] == "19.1"
    assert tft_meta["meta_checked"] == "2026-12-26"
    for d in tft_meta["decks"]:
        for key in ("id", "name", "tier", "tier_before", "tempo", "carry", "traits", "traits_meta",
                    "stats", "stats_source", "guide_checked", "units"):
            assert key in d, (d.get("id"), key)
        st = d["stats"]
        assert all(st[k] is not None for k in ("avg_place", "top4_rate", "win_rate", "pick_rate", "games"))
        assert [t["name"] for t in d["traits_meta"]] == d["traits"]
    # 133-A traits_meta 전역 21종
    assert isinstance(tft_meta["traits_meta"], dict) and len(tft_meta["traits_meta"]) == 21
    assert set(tft_meta["traits_meta"]) == {t for d in tft_meta["decks"] for t in d["traits"]}
    # 허브 #tft-data 와 덱·통계 일치
    assert [d["id"] for d in tft_hub["decks"]] == [d["id"] for d in tft_meta["decks"]]


def test_existing_sync_tft_meta_validate_still_clean(tft_meta, tft_hub):
    spec = importlib.util.spec_from_file_location("sync_tft_meta_163a", SYNC_SCRIPT)
    sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync)
    dd = json.loads((TFT_SOURCES / f"ddragon_{tft_meta['ddragon_version']}.json").read_text(encoding="utf-8"))
    opgg = json.loads(sorted(TFT_SOURCES.glob("opgg_comps_*.json"))[-1].read_text(encoding="utf-8"))
    html = TFT_HUB.read_text(encoding="utf-8")
    assert sync.validate(tft_meta, tft_hub, html, dd, opgg) == []

    out = subprocess.run([sys.executable, str(SYNC_SCRIPT), "--check"], capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr

    out2 = subprocess.run([sys.executable, str(SYNC_SCRIPT), "--offline", "--json"],
                          capture_output=True, text=True, cwd=str(ROOT))
    assert out2.returncode == 0, out2.stdout + out2.stderr
    rep = json.loads(out2.stdout)
    assert rep["ok"] is True and rep["stats_changes"] == [] and rep["problems"] == []


def test_overlay_bundle_stays_under_50kb_after_meta_extension(tmp_path):
    out_dir = tmp_path / "overlay"
    build = subprocess.run(
        [sys.executable, str(OVERLAY_SCRIPT), "--out-dir", str(out_dir), "--json"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert build.returncode == 0, build.stdout + build.stderr
    summary = json.loads(build.stdout)
    assert {g["slug"] for g in summary["games"]} == {"tft", "lol", "silver-palace"}
    for g in summary["games"]:
        assert g["raw_bytes"] < 50 * 1024 and g["gzip_bytes"] < 50 * 1024 and g["under_limit"] is True
    chk = subprocess.run(
        [sys.executable, str(OVERLAY_SCRIPT), "--out-dir", str(out_dir), "--check"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert chk.returncode == 0, chk.stdout + chk.stderr
