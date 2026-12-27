"""162-A: LoL 듀오 시너지 SSOT · 수집기 · 솔로 역인덱스 · 무결성 테스트.

    python3 -m pytest tests/162a/ -q

검증 범위 (네트워크를 쓰지 않는다)
--------------------------------
1) data/lol/duo-synergy.json
   - 챔피언 ID 173종 일치(존재하지 않는 ID 0건), 한국어 이름·Data Dragon 초상화 URL 정합성
   - 중복 페어(A+B vs B+A·쌍 유형 교차 포함) 0건 · id 규약 일치 · 3개 쌍 유형 포지션 순서
   - 미실측 수치 날조 0건(unverified → 수치 필드 전부 null, tier·source_url null)
   - low_sample 자동 플래그(games < 500) · tier 편집 구간 규칙
   - combo_tags 어휘·one_line_tip·counter_duos 실재 ID
   - champion_reverse_index 173챔피언 · top_duo_partners 최대 3명 · 값이 duos[] 와 동일
2) scripts/sync_lol_duo_synergy.py
   - --check 통과, 손상 문서는 exit 1, --update-solo-reverse-index 재계산 동일성
   - build_dataset() 순수 함수: 최소 표본·최소 픽률 필터, 상위 3명, 대표값(표본 큰 쪽), unverified 분기
   - solo-snapshot.json 챔피언 객체에는 top_duo_partners/duo_win_rate 를 넣지 않는다(기존 low_solo 테스트와 충돌 회피)
3) scripts/build.py
   - copy_lol_duo_synergy_data(): 검증 후 dist 복사 · 없으면 대기 · 손상/부정합이면 빌드 실패
4) scripts/build_overlay_bundle.py — 임시 out-dir 로 <50KB 유지 검증(source 커밋본 불일치는 선존재)
"""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sync_lol_duo_synergy as duo  # noqa: E402

DOC_PATH = ROOT / "data" / "lol" / "duo-synergy.json"
SOLO_PATH = ROOT / "data" / "lol" / "solo-snapshot.json"
SCRIPT_PATH = SCRIPTS / "sync_lol_duo_synergy.py"
BUILD_PY = SCRIPTS / "build.py"
OVERLAY_SCRIPT = SCRIPTS / "build_overlay_bundle.py"
DOCS_MD = ROOT / "docs" / "162a-lol-duo-synergy.md"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def doc() -> dict:
    return json.loads(DOC_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def snapshot() -> dict:
    return json.loads(SOLO_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def builder():
    return _load_module("nexa_build_162a", BUILD_PY)


# --------------------------------------------------------------------------- #
# 1) 문서 무결성
# --------------------------------------------------------------------------- #
def test_document_passes_validator(doc, snapshot) -> None:
    assert duo.validate_document(doc, snapshot) == []


def test_top_level_metadata_and_counts(doc, snapshot) -> None:
    assert doc["schema_version"] == "1.0"
    assert doc["game"] == "lol" and doc["mode"] == "ranked-solo"
    assert doc["kind"] == "duo-synergy-ssot"
    assert doc["patch"] == snapshot["patch"] == "16.24"
    assert doc["ddragon_version"] == snapshot["version"] == "16.24.1"
    assert doc["tier_bracket"] == "emerald_plus"
    assert doc["queue"] == 420 and doc["region"] == "all"
    assert doc["checked_at"] == "2026-12-27"
    assert set(doc["pair_types"]) == {"bot_duo", "jg_mid", "top_jg"}
    assert doc["pair_types"]["bot_duo"]["roles"] == ["BOTTOM", "UTILITY"]
    assert doc["pair_types"]["jg_mid"]["roles"] == ["JUNGLE", "MIDDLE"]
    assert doc["pair_types"]["top_jg"]["roles"] == ["TOP", "JUNGLE"]
    assert doc["source"]["name"] == "LoLalytics"
    assert "ep=build-team" in doc["source"]["api_endpoint"]
    assert "tier=emerald_plus&queue=420&region=all" in doc["source"]["api_endpoint"]

    duos = doc["duos"]
    counts = doc["counts"]
    assert counts["total"] == len(duos) == 432
    assert counts["verified"] == 432 and counts["unverified"] == 0
    assert counts["verified"] + counts["unverified"] == counts["total"]
    assert counts["low_sample"] == sum(1 for d in duos if d["low_sample"]) == 0
    assert counts["by_pair_type"] == {"bot_duo": 144, "jg_mid": 136, "top_jg": 152}
    assert counts["champions_indexed"] == 173
    assert counts["champions_with_3_partners"] == 173
    assert counts["with_counters"] == sum(1 for d in duos if d["counter_duos"]) == 65


def test_champion_ids_match_all_173(doc, snapshot) -> None:
    ids = {c["id"] for c in snapshot["champions"]}
    ko = {c["id"]: c["name"] for c in snapshot["champions"]}
    assert len(ids) == 173
    used: set[str] = set()
    for d in doc["duos"]:
        for key in ("champ_a", "champ_b"):
            cid = d[key]["id"]
            assert cid in ids, f"솔로 스냅샷에 없는 챔피언 ID: {cid} ({d['id']})"
            assert d[key]["ko"] == ko[cid], d["id"]
            used.add(cid)
    assert used <= ids
    # 수록 쌍이 모든 173챔피언을 덮는다
    assert used == ids


def test_no_duplicate_pairs_including_reverse_order(doc) -> None:
    ids: set[str] = set()
    pairs: set[frozenset] = set()
    for d in doc["duos"]:
        assert d["id"] not in ids, f"중복 id: {d['id']}"
        ids.add(d["id"])
        pt = d["pair_type"]
        a, b = d["champ_a"]["id"], d["champ_b"]["id"]
        assert a != b
        assert d["id"] == f"{pt}:{a.lower()}-{b.lower()}"
        role_a, role_b = duo.PAIR_ROLES[pt]
        assert d["champ_a"]["role"] == role_a and d["champ_b"]["role"] == role_b
        key = frozenset((a, b))
        assert key not in pairs, f"중복 페어(A+B/B+A·유형 교차 포함): {d['id']}"
        pairs.add(key)
    # A+B vs B+A 로 같은 쌍이 두 번 나오지 않는다
    assert len(pairs) == len(doc["duos"]) == 432


def test_unverified_never_fabricates_numbers(doc) -> None:
    numeric = ("synergy_score", "duo_win_rate", "synergy_delta", "pick_rate", "games")
    for d in doc["duos"]:
        assert d["status"] in ("verified", "unverified")
        if d["status"] == "unverified":
            for field in numeric + ("gold_diff_15", "tier"):
                assert d[field] is None, f"{d['id']}: unverified 인데 {field}={d[field]!r}"
            assert d["source_url"] is None and d["low_sample"] is False
        else:
            for field in numeric:
                assert d[field] is not None, f"{d['id']}: verified 인데 {field} 가 null"
            assert d["gold_diff_15"] is None  # 출처 미제공 — 만들지 않는다
            assert d["tier"] in ("OP", "1", "2", "3")
            assert isinstance(d["games"], int) and d["games"] > 0
            assert 0 <= d["duo_win_rate"] <= 100
            assert 0 <= d["pick_rate"] <= 100
            assert d["source_url"].startswith("https://lolalytics.com/lol/")
            assert d["patch"] == doc["patch"] and d["tier_bracket"] == "emerald_plus"
    # 이번 수집은 전부 실측 확보(미조회 0)
    assert doc["counts"]["verified"] == len(doc["duos"]) == 432
    assert all(d["status"] == "verified" for d in doc["duos"])


def test_low_sample_rule_and_tier_band(doc) -> None:
    assert duo.is_low_sample(0) is True
    assert duo.is_low_sample(499) is True
    assert duo.is_low_sample(500) is False
    assert duo.is_low_sample(1000) is False
    assert duo.is_low_sample(None) is False
    assert duo.tier_for(None) is None
    assert duo.tier_for(3.0) == "OP" and duo.tier_for(2.99) == "1"
    assert duo.tier_for(2.0) == "1" and duo.tier_for(1.99) == "2"
    assert duo.tier_for(1.0) == "2" and duo.tier_for(0.99) == "3"
    assert duo.tier_for(-1.5) == "3"
    for d in doc["duos"]:
        if d["status"] == "verified":
            assert d["low_sample"] == duo.is_low_sample(d["games"])
            assert d["tier"] == duo.tier_for(d["synergy_delta"])
            assert d["games"] >= 500
        else:
            assert d["low_sample"] is False and d["tier"] is None


def test_data_dragon_icon_urls(doc) -> None:
    version = doc["ddragon_version"]
    for d in doc["duos"]:
        for key in ("champ_a", "champ_b"):
            cid = d[key]["id"]
            assert d[key]["icon_url"] == (
                f"https://ddragon.leagueoflegends.com/cdn/{version}/img/champion/{cid}.png"
            ), d["id"]
    # 173챔피언 전원에 대해 규약에 맞는 초상화 URL 이 문서 어딘가에 있다
    seen = {d["champ_a"]["id"] for d in doc["duos"]} | {d["champ_b"]["id"] for d in doc["duos"]}
    assert len(seen) == 173


def test_editorial_fields_and_counters(doc) -> None:
    ids = {d["id"] for d in doc["duos"]}
    for d in doc["duos"]:
        tags = d["combo_tags"]
        assert 1 <= len(tags) <= 4 and len(set(tags)) == len(tags), d["id"]
        assert all(t in duo.COMBO_TAG_VOCAB for t in tags), d["id"]
        assert isinstance(d["one_line_tip"], str) and len(d["one_line_tip"].strip()) >= 10, d["id"]
        assert isinstance(d["counter_duos"], list) and len(set(d["counter_duos"])) == len(d["counter_duos"])
        for c in d["counter_duos"]:
            assert c in ids, f"{d['id']}: counter_duos 가 없는 쌍 {c}"
            assert c != d["id"]
    assert sum(1 for d in doc["duos"] if d["counter_duos"]) == 65


def test_selection_mix_and_iconic_pairs(doc) -> None:
    duos = {d["id"]: d for d in doc["duos"]}
    for pid in duo.ICONIC_PAIRS:
        assert pid in duos, f"대표 전통 조합 누락: {pid}"
        assert duos[pid]["selection"] == "editorial_iconic"
        assert duos[pid]["status"] == "verified"
    iconic = [d for d in doc["duos"] if d["selection"] == "editorial_iconic"]
    assert len(iconic) == 22
    # 편집 오버라이드는 전부 실제 항목에 적용돼 있다(미사용 키 0)
    for pid in duo.PAIR_OVERRIDES:
        assert pid in duos, f"편집 오버라이드 대상이 문서에 없음: {pid}"
    # 전통 조합도 실측 델타가 낮으면 그대로 낮게 표기(예: jarvaniv-orianna — 추측 보정 없음)
    jo = duos["jg_mid:jarvaniv-orianna"]
    assert jo["duo_win_rate"] == 49.27 and jo["synergy_delta"] == -1.52 and jo["tier"] == "3"


def test_reverse_index_contract(doc, snapshot) -> None:
    ids = {c["id"] for c in snapshot["champions"]}
    ri = doc["champion_reverse_index"]
    assert set(ri) == ids and len(ri) == 173
    by_id = {d["id"]: d for d in doc["duos"]}
    for cid, entry in ri.items():
        assert entry["champ_id"] == cid
        partners = entry["top_duo_partners"]
        assert 1 <= len(partners) <= 3, cid
        assert len(partners) == 3, f"{cid}: 역인덱스 3명 미달"
        assert len({p["champ_id"] for p in partners}) == len(partners)
        for p in partners:
            for key in ("pair_id", "champ_id", "role", "duo_win_rate", "synergy_delta", "games", "status"):
                assert key in p, (cid, key)
            d = by_id[p["pair_id"]]
            assert cid in (d["champ_a"]["id"], d["champ_b"]["id"])
            other = d["champ_b"] if d["champ_a"]["id"] == cid else d["champ_a"]
            assert p["champ_id"] == other["id"] and p["role"] == other["role"]
            for field in ("duo_win_rate", "synergy_delta", "games", "status"):
                assert p[field] == d[field], (cid, p["pair_id"], field)
    # 역인덱스는 duos[] 에서 계산한 값과 완전히 일치한다
    assert ri == duo.build_reverse_index(doc["duos"], snapshot)


# --------------------------------------------------------------------------- #
# 2) 수집기 CLI · 순수 함수
# --------------------------------------------------------------------------- #
def _run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT_PATH), *args], cwd=str(ROOT),
                          capture_output=True, text=True, timeout=120)


def test_cli_check_passes() -> None:
    res = _run_cli("--check")
    assert res.returncode == 0, res.stderr
    assert "[duo-synergy] OK" in res.stdout
    assert "432쌍" in res.stdout and "173챔피언" in res.stdout


def test_cli_check_detects_corruption(tmp_path) -> None:
    doc = json.loads(DOC_PATH.read_text(encoding="utf-8"))
    # 1) 중복 페어
    bad = copy.deepcopy(doc)
    bad["duos"].append(copy.deepcopy(bad["duos"][0]))
    p = tmp_path / "dup.json"
    p.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    res = _run_cli("--check", "--path", str(p))
    assert res.returncode == 1 and "중복" in res.stderr
    # 2) 없는 챔피언 ID
    bad = copy.deepcopy(doc)
    bad["duos"][0]["champ_a"]["id"] = "NotAChampion"
    p2 = tmp_path / "badid.json"
    p2.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    res = _run_cli("--check", "--path", str(p2))
    assert res.returncode == 1 and "없는 챔피언 ID" in res.stderr
    # 3) unverified 인데 수치가 남음
    bad = copy.deepcopy(doc)
    bad["duos"][0]["status"] = "unverified"
    p3 = tmp_path / "fabricated.json"
    p3.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    res = _run_cli("--check", "--path", str(p3))
    assert res.returncode == 1 and "unverified" in res.stderr
    # 4) JSON 파손
    p4 = tmp_path / "broken.json"
    p4.write_text("{broken", encoding="utf-8")
    assert _run_cli("--check", "--path", str(p4)).returncode == 1


def test_cli_update_solo_reverse_index_is_idempotent(tmp_path) -> None:
    doc = json.loads(DOC_PATH.read_text(encoding="utf-8"))
    tmp = tmp_path / "duo.json"
    # 역인덱스를 비운 뒤 재계산 → 원본과 동일해진다
    broken = copy.deepcopy(doc)
    broken["champion_reverse_index"] = {}
    tmp.write_text(json.dumps(broken, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    res = _run_cli("--update-solo-reverse-index", "--path", str(tmp))
    assert res.returncode == 0, res.stderr
    assert "solo-snapshot.json" in res.stdout and "champion_reverse_index" in res.stdout
    updated = json.loads(tmp.read_text(encoding="utf-8"))
    assert updated["champion_reverse_index"] == doc["champion_reverse_index"]
    assert updated["counts"]["champions_with_3_partners"] == 173


def _synthetic_snapshot() -> dict:
    champs = [
        {"id": "Jinx", "numId": "222", "name": "징크스", "tags": ["Marksman"],
         "playRate": {"BOTTOM": 5.0, "JUNGLE": 0, "MIDDLE": 0, "TOP": 0, "UTILITY": 0}},
        {"id": "Thresh", "numId": "412", "name": "쓰레쉬", "tags": ["Support", "Tank"],
         "playRate": {"BOTTOM": 0, "JUNGLE": 0, "MIDDLE": 0, "TOP": 0, "UTILITY": 10.0}},
        {"id": "LeeSin", "numId": "64", "name": "리 신", "tags": ["Fighter", "Assassin"],
         "playRate": {"BOTTOM": 0, "JUNGLE": 4.0, "MIDDLE": 0, "TOP": 0, "UTILITY": 0}},
        {"id": "Ahri", "numId": "103", "name": "아리", "tags": ["Mage", "Assassin"],
         "playRate": {"BOTTOM": 0, "JUNGLE": 0, "MIDDLE": 3.0, "TOP": 0, "UTILITY": 0}},
        {"id": "Darius", "numId": "122", "name": "다리우스", "tags": ["Fighter", "Tank"],
         "playRate": {"BOTTOM": 0, "JUNGLE": 0, "MIDDLE": 0, "TOP": 2.0, "UTILITY": 0}},
        {"id": "Lulu", "numId": "117", "name": "룰루", "tags": ["Support", "Mage"],
         "playRate": {"BOTTOM": 0, "JUNGLE": 0, "MIDDLE": 0, "TOP": 0, "UTILITY": 2.0}},
    ]
    return {"version": "16.24.1", "patch": "16.24", "champion_count": len(champs), "champions": champs}


def _synthetic_responses() -> dict:
    # row = [numId, wr, d1, d2, pr, n]
    return {
        "Jinx": {"lane": "BOTTOM", "team": {"support": [
            [412, 54.5, 2.3, 1.8, 10.0, 5000],   # Thresh — 양쪽 응답에 존재
            [117, 53.0, 1.0, 0.8, 2.0, 1500],    # Lulu
            [999, 55.0, 3.0, 2.0, 5.0, 3000],    # 스냅샷에 없는 ID → 무시
            [222, 54.0, 2.0, 1.0, 5.0, 3000],    # 자기 자신 → 무시
        ]}},
        "Thresh": {"lane": "UTILITY", "team": {"bottom": [
            [222, 54.8, 2.4, 1.9, 8.0, 5500],    # 표본이 더 큼 → 대표값은 Thresh 쪽
        ]}},
        "LeeSin": {"lane": "JUNGLE", "team": {
            "middle": [[103, 55.0, 3.0, 2.0, 2.0, 2000]],
            "top": [[122, 54.0, 2.0, 1.0, 1.5, 1100]],
        }},
        "Ahri": {"lane": "MIDDLE", "team": {"jungle": [
            [64, 55.0, 3.0, 2.0, 2.0, 2000],
            [64, 55.2, 3.1, 2.1, 2.0, 1800],     # 같은 파트너 중복 행(양쪽 아님) — 합집합으로 정리
        ]}},
        "Darius": {"lane": "TOP", "team": {"jungle": [
            [64, 54.0, 2.0, 1.0, 1.5, 1100],
        ]}},
        "Lulu": {"lane": "UTILITY", "team": {"bottom": [
            [222, 53.0, 1.0, 0.7, 3.0, 800],     # games < 1000 → 후보 제외
        ]}},
    }


def test_build_dataset_pure_function_rules() -> None:
    snap = _synthetic_snapshot()
    doc = duo.build_dataset(snap, _synthetic_responses(), checked_at="2026-12-27",
                            generated_at="2026-12-27T00:00:00+09:00",
                            iconic_pairs=("bot_duo:jinx-ahri",), overrides={})
    by_id = {d["id"]: d for d in doc["duos"]}
    # 최소 표본(1000)·최소 픽률(1.0%) 필터와 알 수 없는 ID 제외
    assert "bot_duo:jinx-thresh" in by_id and "bot_duo:jinx-lulu" in by_id
    assert "jg_mid:leesin-ahri" in by_id and "top_jg:darius-leesin" in by_id
    assert "top_jg:darius-leesin" in by_id
    # 표본이 큰 쪽(Thresh 5500 > Jinx 5000)이 대표값
    jt = by_id["bot_duo:jinx-thresh"]
    assert (jt["duo_win_rate"], jt["synergy_delta"], jt["synergy_score"], jt["games"]) == (54.8, 2.4, 1.9, 5500)
    assert jt["source_champion"] == "Thresh" and jt["source_lane"] == "UTILITY"
    assert jt["tier"] == "1" and jt["low_sample"] is False and jt["status"] == "verified"
    assert jt["patch"] == "16.24" and jt["tier_bracket"] == "emerald_plus"
    assert jt["source_url"] == "https://lolalytics.com/lol/thresh/build/?lane=support"
    # Lulu 응답의 800경기 행은 후보에서 빠지고, Jinx 응답에서 온 verified 쌍만 남는다
    jl = by_id["bot_duo:jinx-lulu"]
    assert jl["source_champion"] == "Jinx" and jl["games"] == 1500 and jl["status"] == "verified"
    # 응답에 실측이 없는 대표 조합은 unverified + 수치 전부 null
    un = by_id["bot_duo:jinx-ahri"]
    assert un["status"] == "unverified" and un["tier"] is None and un["source_url"] is None
    for field in ("synergy_score", "duo_win_rate", "synergy_delta", "pick_rate", "games", "gold_diff_15"):
        assert un[field] is None
    assert un["low_sample"] is False
    # 같은 쌍(Ahri 팀.jungle LeeSin / LeeSin 팀.middle Ahri, Darius 팀.jungle LeeSin / LeeSin 팀.top Darius)은
    # 유형별로 한 번씩만 — 중복 0
    keys = [frozenset((d["champ_a"]["id"], d["champ_b"]["id"])) for d in doc["duos"]]
    assert len(keys) == len(set(keys))
    # counts
    assert doc["counts"]["total"] == len(doc["duos"])
    assert doc["counts"]["verified"] + doc["counts"]["unverified"] == len(doc["duos"])
    assert doc["counts"]["unverified"] == 1
    # 역인덱스: 최대 3명, 값이 duos 와 일치
    ri = doc["champion_reverse_index"]
    assert set(ri) == {c["id"] for c in snap["champions"]}
    assert len(ri["Jinx"]["top_duo_partners"]) == 3  # Thresh·Lulu(verified) + Ahri(unverified, 맨 뒤)
    assert ri["Jinx"]["top_duo_partners"][0]["champ_id"] == "Thresh"
    assert ri["Jinx"]["top_duo_partners"][-1]["status"] == "unverified"
    # 합성 문서도 검증기를 통과한다
    assert duo.validate_document(doc, snap) == []


def test_solo_snapshot_not_mutated_for_reverse_index(snapshot) -> None:
    # 기존 tests/lol_solo 의 `assert "win" not in json.dumps(snap["champions"][0])` 보존
    assert "win" not in json.dumps(snapshot["champions"][0])
    assert "top_duo_partners" not in json.dumps(snapshot)
    assert "duo_win_rate" not in json.dumps(snapshot)
    # 역인덱스는 duo-synergy.json 쪽에 있다
    doc = json.loads(DOC_PATH.read_text(encoding="utf-8"))
    assert "champion_reverse_index" in doc


# --------------------------------------------------------------------------- #
# 3) build.py 연동
# --------------------------------------------------------------------------- #
def test_build_copy_pipeline(builder, tmp_path, capsys) -> None:
    root = tmp_path / "root"
    dist = tmp_path / "dist"
    (root / "data" / "lol").mkdir(parents=True)
    (root / "data" / "lol" / "solo-snapshot.json").write_bytes(SOLO_PATH.read_bytes())
    # 파일이 없으면 대기만 하고 실패하지 않는다
    res = builder.copy_lol_duo_synergy_data(root=root, dist=dist)
    assert res == {"copied": [], "waiting": ["data/lol/duo-synergy.json"]}
    assert "LoL 듀오 시너지 데이터 대기" in capsys.readouterr().out
    # 있으면 검증 후 바이트 그대로 복사
    (root / "data" / "lol" / "duo-synergy.json").write_bytes(DOC_PATH.read_bytes())
    res = builder.copy_lol_duo_synergy_data(root=root, dist=dist)
    assert res == {"copied": ["data/lol/duo-synergy.json"], "waiting": []}
    assert (dist / "data/lol/duo-synergy.json").read_bytes() == DOC_PATH.read_bytes()
    assert "LoL 듀오 시너지 복사 — 432쌍 · 역인덱스 173챔피언" in capsys.readouterr().out


def test_build_copy_fails_on_corrupt_or_invalid(builder, tmp_path, capsys) -> None:
    root = tmp_path / "root"
    dist = tmp_path / "dist"
    (root / "data" / "lol").mkdir(parents=True)
    (root / "data" / "lol" / "solo-snapshot.json").write_bytes(SOLO_PATH.read_bytes())
    target = root / "data" / "lol" / "duo-synergy.json"
    # 손상 JSON
    target.write_text("{broken", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        builder.copy_lol_duo_synergy_data(root=root, dist=dist)
    assert exc.value.code == 1
    assert "LoL 듀오 시너지 JSON 검증 실패" in capsys.readouterr().err
    assert not (dist / "data/lol/duo-synergy.json").exists()
    # 정합성 실패(없는 챔피언 ID)
    bad = json.loads(DOC_PATH.read_text(encoding="utf-8"))
    bad["duos"][0]["champ_a"]["id"] = "NotAChampion"
    target.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        builder.copy_lol_duo_synergy_data(root=root, dist=dist)
    assert exc.value.code == 1
    assert "LoL 듀오 시너지 정합성 실패" in capsys.readouterr().err
    assert not (dist / "data/lol/duo-synergy.json").exists()


def test_build_main_wires_copy(builder) -> None:
    source = BUILD_PY.read_text(encoding="utf-8")
    assert "def copy_lol_duo_synergy_data(" in source
    assert "    copy_pr274_meta_data()\n" in source
    assert source.index("    copy_pr274_meta_data()") < source.index("    copy_lol_duo_synergy_data()")
    # 154-A 의 PR #274 6종 목록은 건드리지 않았다
    assert len(builder.PR274_META_DATA_FILES) == 6
    assert "data/lol/duo-synergy.json" not in builder.PR274_META_DATA_FILES


# --------------------------------------------------------------------------- #
# 4) 오버레이 번들 < 50KB (임시 out-dir 로 검증)
# --------------------------------------------------------------------------- #
def test_overlay_bundle_under_50kb_in_temp_dir(tmp_path) -> None:
    mod = _load_module("nexa_overlay_bundle_162a", OVERLAY_SCRIPT)
    outputs = mod.build_outputs(ROOT)
    limit = 50 * 1024
    for slug in ("tft", "lol", "silver-palace"):
        out = outputs[slug]
        assert out["raw_bytes"] < limit and out["gzip_bytes"] < limit, (slug, out["raw_bytes"], out["gzip_bytes"])
    mod.write_outputs(outputs, tmp_path)
    assert mod.check_outputs(outputs, tmp_path) == []
    # CLI --check 도 임시 폴더에서 exit 0
    res = subprocess.run([sys.executable, str(OVERLAY_SCRIPT), "--check", "--out-dir", str(tmp_path), "--json"],
                         cwd=str(ROOT), capture_output=True, text=True, timeout=120)
    assert res.returncode == 0, res.stderr
    summary = json.loads(res.stdout)
    assert summary["check"] == "ok"
    assert all(g["under_limit"] is True for g in summary["games"])


# --------------------------------------------------------------------------- #
# 5) 문서
# --------------------------------------------------------------------------- #
def test_docs_summary_exists() -> None:
    assert DOCS_MD.is_file()
    text = DOCS_MD.read_text(encoding="utf-8")
    for needle in ("162-A", "LoLalytics", "16.24", "duo-synergy.json", "champion_reverse_index",
                   "top_duo_partners", "duo_win_rate", "low_sample", "432", "173", "51,200",
                   "win", "test_snapshot_all_champions"):
        assert needle in text, f"문서에 {needle!r} 가 없습니다"
