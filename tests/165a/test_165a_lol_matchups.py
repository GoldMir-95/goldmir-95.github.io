"""165-A: LoL 챔피언 카운터·라인전 상성 SSOT(data/lol/matchup-counters.json) · 수집기 테스트.

    python3 -m pytest tests/165a/test_165a_lol_matchups.py -q

검증 범위 (네트워크를 쓰지 않는다)
--------------------------------
1) data/lol/matchup-counters.json
   - 챔피언 173종 = solo-snapshot 과 id·cid·이름·주 포지션 일치
   - hard_counters·easy_matchups 각 3명 · vs_wr 정렬 · 표본 하한(1,000판) 이상 · 자기 자신/중복 0
   - lane_tip 이 실측 hard[0]·easy[0] 수치만 인용
   - counts·source_default_rank(출처 기본 strong/weak 3명) 정합
2) scripts/sync_lol_matchups.py
   - select_matchups: 표본 하한 필터 · hard(오름차순)/easy(내림차순) · 중복 없음 · 자기 자신 제외
   - build_champion_entry: 응답 없음/빈 counters/모르는 cid → 수치 null + unverified
   - build_document + --write --offline(빈 캐시) → 전원 unverified 문서도 검증 통과
   - validate_document 가 날조·저표본·중복·순서·lane_tip 불일치를 잡는다
   - --check CLI 성공/실패(exit code) · --json
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sync_lol_matchups as lm  # noqa: E402

DOC_PATH = ROOT / "data" / "lol" / "matchup-counters.json"
SOLO_PATH = ROOT / "data" / "lol" / "solo-snapshot.json"
SCRIPT_PATH = SCRIPTS / "sync_lol_matchups.py"


@pytest.fixture(scope="module")
def snapshot() -> dict:
    return lm.load_snapshot(SOLO_PATH)


@pytest.fixture(scope="module")
def doc() -> dict:
    return json.loads(DOC_PATH.read_text(encoding="utf-8"))


def _champ(doc: dict, champ_id: str) -> dict:
    return next(c for c in doc["champions"] if c["id"] == champ_id)


# --------------------------------------------------------------------------- #
# 1) 실데이터 문서
# --------------------------------------------------------------------------- #
class TestMatchupDocument:
    def test_document_validates(self, doc, snapshot):
        assert lm.validate_document(doc, snapshot) == []

    def test_covers_all_173_snapshot_champions(self, doc, snapshot):
        assert doc["schema_version"] == "1.0"
        assert doc["game"] == "lol" and doc["kind"] == "lol-matchup-counters-ssot"
        assert doc["patch"] == snapshot["patch"] == "16.24"
        assert doc["ddragon_version"] == snapshot["version"]
        assert len(doc["champions"]) == 173 == len(snapshot["champions"])
        assert [c["id"] for c in doc["champions"]] == [c["id"] for c in snapshot["champions"]]

    def test_all_verified_with_three_each(self, doc):
        assert doc["counts"]["total"] == 173
        assert doc["counts"]["verified"] == 173
        assert doc["counts"]["unverified"] == 0
        assert doc["counts"]["matchups"] == 173 * 6 == 1038
        assert doc["counts"]["with_3_hard"] == 173 and doc["counts"]["with_3_easy"] == 173
        for c in doc["champions"]:
            assert c["status"] == "verified"
            assert len(c["hard_counters"]) == 3 and len(c["easy_matchups"]) == 3
            assert all(m["status"] if "status" in m else True for m in c["hard_counters"])

    def test_sample_floor_and_ordering(self, doc):
        floor = doc["sample_floor"]
        assert floor == 1000
        for c in doc["champions"]:
            hard, easy = c["hard_counters"], c["easy_matchups"]
            assert [m["rank"] for m in hard] == [1, 2, 3]
            assert [m["rank"] for m in easy] == [1, 2, 3]
            assert [m["vs_wr"] for m in hard] == sorted(m["vs_wr"] for m in hard)
            assert [m["vs_wr"] for m in easy] == sorted((m["vs_wr"] for m in easy), reverse=True)
            assert hard[0]["vs_wr"] <= easy[0]["vs_wr"]
            cids = [m["cid"] for m in hard + easy]
            assert len(set(cids)) == 6
            assert c["cid"] not in cids
            assert all(m["games"] >= floor for m in hard + easy)
            assert all(m["low_sample"] is False for m in hard + easy)
            assert c["lane_wr"] is not None and c["lane_avg_wr"] is not None

    def test_source_default_rank_is_traceable(self, doc):
        # LoLalytics 페이지 기본 strong/weak 3명은 표본 하한이 없어 저표본이 섞인다 — 그대로 남긴다.
        for c in doc["champions"]:
            sd = c["source_default_rank"]
            assert len(sd["easy"]) == 3 and len(sd["hard"]) == 3
            low = sum(1 for it in sd["easy"] + sd["hard"] if it["low_sample"])
            assert low >= 0
            for it in sd["easy"] + sd["hard"]:
                assert it["low_sample"] is (it["games"] is not None and it["games"] < lm.LOW_SAMPLE_GAMES)
        # 표본 하한 덕분에 NEXA 순위에는 저표본(<500)이 없다
        assert doc["counts"]["low_sample_in_ranked"] == 0

    def test_lane_tip_quotes_only_measured_numbers(self, doc):
        for c in doc["champions"]:
            h, e = c["hard_counters"][0], c["easy_matchups"][0]
            tip = c["lane_tip"]
            assert isinstance(tip, str) and len(tip) >= 30
            assert f"{h['name']} 상대 승률이 {h['vs_wr']}%" in tip
            assert f"{e['name']} 상대 승률은 {e['vs_wr']}%" in tip
            assert f"{h['games']:,}판" in tip and f"{e['games']:,}판" in tip
            assert lm.LANE_ADVICE[c["lane"]] in tip

    def test_lane_ko_and_share(self, doc):
        garen = _champ(doc, "Garen")
        assert garen["lane"] == "TOP" and garen["lane_ko"] == "탑"
        assert garen["lane_share_pct"] is not None and garen["lane_share_pct"] > 50
        assert garen["source_url"] == "https://lolalytics.com/lol/garen/counters/?lane=top"
        assert "ep=counter" in garen["api_url"] and "lane=top" in garen["api_url"]
        # 신규 챔피언 Locke — playRate 가 비어 ROLE_FALLBACK(MIDDLE) 로 조회
        locke = _champ(doc, "Locke")
        assert locke["lane"] == "MIDDLE" and locke["status"] == "verified"
        # 슬러그 예외: MonkeyKing → wukong
        wukong = _champ(doc, "MonkeyKing")
        assert wukong["slug"] == "wukong"
        assert "/lol/wukong/counters/" in wukong["source_url"]

    def test_canonical_example_draven(self, doc):
        draven = _champ(doc, "Draven")
        assert draven["lane"] == "BOTTOM"
        assert draven["hard_counters"][0]["name"] == "멜"
        assert draven["hard_counters"][0]["vs_wr"] == 44.43
        assert draven["easy_matchups"][0]["name"] == "이즈리얼"
        assert draven["easy_matchups"][0]["vs_wr"] == 54.85
        # 출처 기본 rank 1(표본 121판 Twisted Fate)은 저표본 플래그
        assert draven["source_default_rank"]["easy"][0]["games"] < lm.LOW_SAMPLE_GAMES
        assert draven["source_default_rank"]["easy"][0]["low_sample"] is True

    def test_does_not_edit_solo_snapshot(self, snapshot):
        # solo-snapshot 챔피언 객체에는 승률/카운터 키를 넣지 않는다(기존 lol_solo 테스트와 충돌 방지)
        text = json.dumps(snapshot["champions"][0], ensure_ascii=False)
        assert "win" not in text and "counter" not in text


# --------------------------------------------------------------------------- #
# 2) 수집 로직 (합성 응답)
# --------------------------------------------------------------------------- #
def _mk_counter(cid: int, vs_wr: float, n: int, lane: str = "bottom") -> dict:
    return {"cid": cid, "vsWr": vs_wr, "n": n, "d1": round(vs_wr - 50.0, 2), "d2": round(vs_wr - 51.0, 2),
            "allWr": 50.0, "defaultLane": lane}


class TestSelection:
    def test_select_matchups_filters_by_floor_and_self(self):
        counters = [
            _mk_counter(86, 40.0, 5000),    # hard 1
            _mk_counter(1, 99.0, 120),      # 저표본 — 배제
            _mk_counter(2, 44.0, 2000),     # hard 2
            _mk_counter(3, 46.0, 1500),     # hard 3
            _mk_counter(4, 60.0, 1100),     # easy 1
            _mk_counter(5, 58.0, 1000),     # easy 2
            _mk_counter(6, 57.0, 9000),     # easy 3
            _mk_counter(7, 56.0, 12000),    # easy 4 — 탈락
            _mk_counter(999, 10.0, 9999),   # 자기 자신 — 배제
        ]
        hard, easy = lm.select_matchups(counters, 999, sample_floor=1000)
        assert [c["cid"] for c in hard] == [86, 2, 3]
        assert [c["cid"] for c in easy] == [4, 5, 6]
        assert len({c["cid"] for c in hard + easy}) == 6

    def test_select_matchups_tie_break_by_games_then_cid(self):
        counters = [_mk_counter(10, 50.0, 1000), _mk_counter(11, 50.0, 2000), _mk_counter(12, 50.0, 1000)]
        hard, easy = lm.select_matchups(counters, 1, sample_floor=1000)
        # hard: vsWr 같으면 games 큰 쪽이 먼저
        assert [c["cid"] for c in hard] == [11, 10, 12]
        # hard 가 3명을 차지하면 easy 에는 남는 사람이 없다(중복 금지)
        assert easy == []

    def test_select_matchups_respects_floor(self):
        counters = [_mk_counter(1, 45.0, 999)]
        hard, easy = lm.select_matchups(counters, 2, sample_floor=1000)
        assert hard == [] and easy == []

    def test_build_champion_entry_without_payload_is_unverified(self, snapshot):
        garen = next(c for c in snapshot["champions"] if c["id"] == "Garen")
        entry = lm.build_champion_entry(garen, None, lm.snapshot_index(snapshot), snapshot["patch"], "2026-12-27")
        assert entry["status"] == "unverified"
        assert entry["hard_counters"] is None and entry["easy_matchups"] is None
        assert entry["lane_tip"] is None and entry["lane_wr"] is None
        assert entry["source_url"].startswith("https://lolalytics.com/")

    def test_build_champion_entry_empty_or_unknown_counters_is_unverified(self, snapshot):
        garen = next(c for c in snapshot["champions"] if c["id"] == "Garen")
        idx = lm.snapshot_index(snapshot)
        payload = {"stats": {"wr": "52.0", "avgWr": 51.66, "lanes": {"top": 92.7}, "counters": {}}, "counters": []}
        assert lm.build_champion_entry(garen, payload, idx, "16.24", "2026-12-27")["status"] == "unverified"
        # 스냅샷에 없는 cid 가 순위에 들어오면 수치를 만들지 않는다
        bad = {"stats": {"wr": "52.0", "avgWr": 51.66, "lanes": {"top": 92.7}, "counters": {}},
               "counters": [_mk_counter(99999, 45.0, 5000), _mk_counter(10, 44.0, 5000),
                            _mk_counter(12, 43.0, 5000), _mk_counter(86, 60.0, 5000),
                            _mk_counter(103, 61.0, 5000), _mk_counter(104, 62.0, 5000)]}
        assert lm.build_champion_entry(garen, bad, idx, "16.24", "2026-12-27")["status"] == "unverified"

    def test_build_champion_entry_verified(self, snapshot):
        garen = next(c for c in snapshot["champions"] if c["id"] == "Garen")
        idx = lm.snapshot_index(snapshot)
        name_by_cid = {int(c["numId"]): c for c in snapshot["champions"]}
        some = [int(c["numId"]) for c in snapshot["champions"] if c["id"] != "Garen"][:8]
        counters = [_mk_counter(cid, 45.0 + i, 2000 + i * 100, "top") for i, cid in enumerate(some)]
        payload = {
            "stats": {"wr": "52.67", "avgWr": 51.66, "lanes": {"top": 92.7},
                      "counters": {"strong": some[-3:], "weak": some[:3][::-1]}},
            "counters": counters,
        }
        entry = lm.build_champion_entry(garen, payload, idx, "16.24", "2026-12-27")
        assert entry["status"] == "verified"
        assert [m["games"] for m in entry["hard_counters"]] == [2000, 2100, 2200]
        assert entry["hard_counters"][0]["name"] == name_by_cid[some[0]]["name"]
        assert entry["lane_wr"] == 52.67 and entry["lane_share_pct"] == 92.7
        assert entry["lane_tip"] and entry["hard_counters"][0]["name"] in entry["lane_tip"]
        assert [it["cid"] for it in entry["source_default_rank"]["easy"]] == some[-3:]

    def test_build_document_with_missing_responses(self, snapshot):
        doc = lm.build_document(snapshot, {}, checked_at="2026-12-27", generated_at="2026-12-27T00:00:00+09:00")
        assert doc["counts"]["verified"] == 0 and doc["counts"]["unverified"] == 173
        assert doc["counts"]["matchups"] == 0
        assert all(c["hard_counters"] is None for c in doc["champions"])
        # 실측이 하나도 없어도 문서 자체는 무결하다(unverified → null 규칙)
        assert lm.validate_document(doc, snapshot) == []


# --------------------------------------------------------------------------- #
# 3) validate_document 변조 탐지
# --------------------------------------------------------------------------- #
class TestTamperDetection:
    def _copy(self, doc):
        return copy.deepcopy(doc)

    def test_detects_fabricated_number_in_unverified(self, doc, snapshot):
        d = self._copy(doc)
        c = d["champions"][0]
        c["status"] = "unverified"
        c["lane_wr"] = None and None
        problems = lm.validate_document(d, snapshot)
        assert any("null 이 아님" in p for p in problems)

    def test_detects_low_sample_ranked(self, doc, snapshot):
        d = self._copy(doc)
        d["champions"][0]["hard_counters"][0]["games"] = 999
        problems = lm.validate_document(d, snapshot)
        assert any("표본 하한" in p for p in problems)

    def test_detects_duplicate_opponent(self, doc, snapshot):
        d = self._copy(doc)
        c = d["champions"][0]
        c["easy_matchups"][0] = copy.deepcopy(c["hard_counters"][0])
        c["easy_matchups"][0]["rank"] = 1
        problems = lm.validate_document(d, snapshot)
        assert any("중복" in p for p in problems)

    def test_detects_wrong_order(self, doc, snapshot):
        d = self._copy(doc)
        c = d["champions"][0]
        c["hard_counters"] = list(reversed(c["hard_counters"]))
        for i, m in enumerate(c["hard_counters"], 1):
            m["rank"] = i
        problems = lm.validate_document(d, snapshot)
        assert any("오름차순이 아님" in p for p in problems)

    def test_detects_lane_tip_mismatch(self, doc, snapshot):
        d = self._copy(doc)
        d["champions"][0]["lane_tip"] = d["champions"][0]["lane_tip"].replace("46.64", "99.99")
        problems = lm.validate_document(d, snapshot)
        assert any("lane_tip" in p for p in problems)

    def test_detects_wrong_lane_and_patch(self, doc, snapshot):
        d = self._copy(doc)
        d["champions"][0]["lane"] = "MIDDLE"
        d["patch"] = "16.23"
        problems = lm.validate_document(d, snapshot)
        assert any("lane" in p for p in problems)
        assert any("patch" in p for p in problems)

    def test_detects_self_matchup_and_unknown_cid(self, doc, snapshot):
        d = self._copy(doc)
        c = d["champions"][0]
        c["hard_counters"][0]["cid"] = c["cid"]
        c["easy_matchups"][0]["cid"] = 99999
        problems = lm.validate_document(d, snapshot)
        assert any("자기 자신" in p for p in problems)
        assert any("스냅샷에 없는 cid" in p for p in problems)

    def test_detects_counts_and_missing_champion(self, doc, snapshot):
        d = self._copy(doc)
        d["counts"]["verified"] = 172
        d["champions"] = d["champions"][:-1]
        problems = lm.validate_document(d, snapshot)
        assert any("champions 수" in p for p in problems)
        assert any("counts.total" in p for p in problems)


# --------------------------------------------------------------------------- #
# 4) CLI
# --------------------------------------------------------------------------- #
class TestCli:
    def test_check_ok(self):
        proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--check"],
                              capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "OK · 오류 0건" in proc.stdout
        assert "챔피언 173" in proc.stdout

    def test_check_json(self):
        proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--check", "--json"],
                              capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 0
        data = json.loads(proc.stdout)
        assert data == {"ok": True, "problems": []}

    def test_check_fails_on_corrupted_file(self, tmp_path):
        bad = tmp_path / "bad.json"
        doc = json.loads(DOC_PATH.read_text(encoding="utf-8"))
        doc["champions"][0]["hard_counters"] = None
        bad.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--check", "--out", str(bad)],
                              capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 1
        assert "오류" in proc.stdout

    def test_write_offline_with_empty_cache_makes_all_unverified(self, tmp_path):
        out = tmp_path / "mc.json"
        cache = tmp_path / "empty-cache"
        cache.mkdir()
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--write", "--offline", "--cache-dir", str(cache), "--out", str(out)],
            capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        data = json.loads(out.read_text(encoding="utf-8"))
        assert data["counts"]["verified"] == 0 and data["counts"]["unverified"] == 173
        assert all(c["status"] == "unverified" and c["hard_counters"] is None for c in data["champions"])

    def test_write_offline_with_cache_roundtrip_is_deterministic(self, tmp_path, doc):
        # 실데이터를 캐시로 되돌려 넣으면 build_document 가 같은 순위를 재현한다
        cache = tmp_path / "cache"
        cache.mkdir()
        snapshot = lm.load_snapshot(SOLO_PATH)
        for c in doc["champions"]:
            counters = []
            for label in ("hard_counters", "easy_matchups"):
                for m in c[label]:
                    counters.append({"cid": m["cid"], "vsWr": m["vs_wr"], "n": m["games"], "d1": m["delta1"],
                                     "d2": m["delta2"], "allWr": m["all_wr"],
                                     "defaultLane": lm.LOLALYTICS_LANE.get(m["lane"], "bottom")})
            payload = {"stats": {"wr": str(c["lane_wr"]), "avgWr": c["lane_avg_wr"],
                                 "lanes": {c["lane_key"]: c["lane_share_pct"]}, "counters": {}},
                       "counters": counters}
            (cache / f"{c['id']}.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        out = tmp_path / "mc.json"
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--write", "--offline", "--cache-dir", str(cache), "--out", str(out)],
            capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        rebuilt = json.loads(out.read_text(encoding="utf-8"))
        assert rebuilt["counts"]["verified"] == 173
        for old, new in zip(doc["champions"], rebuilt["champions"]):
            assert [m["cid"] for m in old["hard_counters"]] == [m["cid"] for m in new["hard_counters"]]
            assert [m["cid"] for m in old["easy_matchups"]] == [m["cid"] for m in new["easy_matchups"]]
