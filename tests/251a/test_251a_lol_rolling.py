#!/usr/bin/env python3
"""251-A 회귀 테스트 — LoL 메타 일별 스냅샷 롤링 기반 · 기준선 델타 정합.

  1) data/meta-snapshots/lol-2026-12-31.json — 오늘자 일별 스냅샷 (실데이터 기반 · 추측 0)
     · snapshot_date 2026-12-31(기록한 날) · as_of 2026-12-26(데이터 기준일 dataChecked.date)
     · champs 24명이 현재 #lol-data 와 완전 일치 · 평균 등수(avg_place) 같은 원본 없는 값 없음
  2) data/generated/meta-deltas.json — lol.delta_baseline_date "2026-12-26" (직전 스냅샷)
     · 전원 trend "same" · delta 0 (같은 26.24 데이터라 변동 없음 — 지어낸 변동 0건)
  3) scripts/compute_meta_deltas.py 롤링 규칙
     · snapshot_date 를 as_of 보다 먼저 읽는다 · 오늘 이전 날짜 스냅샷 중 최신이 기준
     · 내일(2027-01-01)부터는 2026-12-31 스냅샷이 기준 — 새 데이터가 오면 델타가 자동 산출된다

실행: python3 tests/251a/test_251a_lol_rolling.py   (또는 pytest tests/251a)
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAP_DIR = ROOT / "data" / "meta-snapshots"
LOL_DAILY = SNAP_DIR / "lol-2026-12-31.json"
LOL_BASE = SNAP_DIR / "lol-2026-12-26.json"
DELTAS = ROOT / "data" / "generated" / "meta-deltas.json"
ENGINE = ROOT / "scripts" / "compute_meta_deltas.py"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
TIER_SCORE = {"S+": 3, "S": 2, "A": 1, "B": 0}
KST = timezone(timedelta(hours=9))
CHAMP_KEYS = ["id", "name", "role", "tier", "tier_score", "best_augment", "best_augment_score"]


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_engine():
    spec = importlib.util.spec_from_file_location("compute_meta_deltas_251a", ENGINE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _hub_lol() -> dict:
    html = LOL_HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="lol-data"[^>]*>(.*?)</script>', html, re.S)
    assert m, "site/extra/lol/index.html #lol-data 블록 없음"
    return json.loads(m.group(1))


def _hub_champs(hub: dict) -> list[dict]:
    out = []
    for c in hub["champs"]:
        out.append({
            "id": c["id"],
            "name": c.get("name") or c["id"],
            "role": c.get("role"),
            "tier": c.get("tier"),
            "tier_score": TIER_SCORE.get(c.get("tier"), 0),
            "best_augment": c.get("bestAug"),
            "best_augment_score": (c.get("augScores") or {}).get(c.get("bestAug")),
        })
    return out


# --------------------------------------------------------------------------- #
# 1) 오늘자 LoL 일별 스냅샷
# --------------------------------------------------------------------------- #
def test_daily_snapshot_file_and_header():
    assert LOL_DAILY.exists(), "data/meta-snapshots/lol-2026-12-31.json 없음"
    snap = _read_json(LOL_DAILY)
    hub = _hub_lol()
    checked = hub["dataChecked"]
    assert snap["schema_version"] == "1.0"
    assert snap["game"] == "lol"
    assert snap["kind"] == "daily-snapshot"
    assert snap["snapshot_date"] == "2026-12-31"
    # as_of 는 데이터 기준일 그대로(추측·오늘 날짜로 덮어쓰기 금지)
    assert snap["as_of"] == checked["date"] == "2026-12-26"
    assert snap["patch"] == checked["patch"] == "26.24"
    assert snap["ddragon_version"] == hub["version"] == "16.24.1"
    assert snap["source"] == "site/extra/lol/index.html#lol-data"
    prov = snap["provenance"]
    assert prov["kind"] == "auto-daily-snapshot"
    assert prov["generated_by"] == "scripts/compute_meta_deltas.py"
    assert prov["source_file"] == "site/extra/lol/index.html#lol-data"
    assert "추정 0" in prov["note"] and "delta_baseline_date" in prov["note"]


def test_daily_snapshot_champs_match_hub_exactly():
    snap = _read_json(LOL_DAILY)
    hub = _hub_lol()
    champs = snap["champs"]
    assert len(champs) == len(hub["champs"]) == 24
    assert [c["id"] for c in champs] == [c["id"] for c in hub["champs"]]
    for snap_c, hub_c in zip(champs, _hub_champs(hub)):
        assert list(snap_c.keys()) == CHAMP_KEYS
        assert snap_c == hub_c


def test_daily_snapshot_has_no_fabricated_fields():
    snap = _read_json(LOL_DAILY)
    assert "avg_place" not in snap
    assert all("avg_place" not in c for c in snap["champs"])
    assert all(isinstance(c["best_augment_score"], (int, float)) for c in snap["champs"])


def test_daily_snapshot_equals_previous_snapshot_values():
    """26.24 데이터는 12-26 기준선 스냅샷과 값이 같다 — 스냅샷이 수치를 지어내지 않았다."""
    today = _read_json(LOL_DAILY)
    prev = _read_json(LOL_BASE)
    assert today["champs"] == prev["champs"]
    assert today["patch"] == prev["patch"] and today["ddragon_version"] == prev["ddragon_version"]


def test_daily_snapshot_is_reproducible_from_engine():
    mod = _load_engine()
    cur = mod.load_lol_current()
    name, payload = mod.build_lol_daily_snapshot(cur, "2026-12-31")
    assert name == "lol-2026-12-31.json"
    assert payload == _read_json(LOL_DAILY)


# --------------------------------------------------------------------------- #
# 2) meta-deltas.json — LoL 기준선이 직전 스냅샷을 정직하게 가리킨다
# --------------------------------------------------------------------------- #
def test_meta_deltas_lol_baseline_points_to_previous_snapshot():
    d = _read_json(DELTAS)
    lol = d["games"]["lol"]
    bs = d["baseline_status"]["lol"]
    assert lol["delta_baseline_date"] == "2026-12-26"
    assert bs["delta_baseline_date"] == "2026-12-26"
    assert bs["previous_available"] is True and bs["baseline_required"] is False
    assert bs["previous_source"] == "data/meta-snapshots/lol-2026-12-26.json"
    assert lol["previous_source"] == "data/meta-snapshots/lol-2026-12-26.json"
    assert bs["snapshot_files"] == ["data/meta-snapshots/lol-2026-12-26.json",
                                    "data/meta-snapshots/lol-2026-12-31.json"]
    assert bs["reason"] is None
    assert d["sources"]["previous_lol"] == "data/meta-snapshots/lol-2026-12-26.json"


def test_meta_deltas_lol_items_are_same_with_zero_delta():
    d = _read_json(DELTAS)
    g = d["games"]["lol"]
    assert g["baseline_required"] is False
    assert g["item_count"] == 24
    assert g["trend_counts"] == {"up": 0, "down": 0, "new": 0, "same": 24}
    for it in g["items"]:
        assert it["trend"] == "same"
        assert it["baseline_required"] is False
        assert it["delta_rank"] == 0 and it["rank_before"] == it["derived_rank"]
        assert it["delta_tier"] == 0 and it["tier_before"] == it["tier"]
        # 증바람 평균 등수 통계는 원본에 없다 — 만들지 않는다
        assert it["avg_place"] is None and it["delta_place"] is None
        assert it["changed"] is False and it["changed_fields"] == []
    # LoL 변동으로 잡힌 changed_items 는 0건(지어낸 변동 0건)
    assert all(c["game"] != "lol" for c in d["changed_items"])
    assert "baseline_required" not in d["banner"]["subline"]


def test_engine_cli_check_passes():
    proc = subprocess.run([sys.executable, str(ENGINE), "--check"], cwd=str(ROOT),
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "[check] OK" in proc.stdout


def test_tft_baseline_unchanged():
    d = _read_json(DELTAS)
    assert d["games"]["tft"]["delta_baseline_date"] == "2026-12-26"
    assert d["games"]["tft"]["previous_source"] == "data/meta-snapshots/tft-2026-12-26T1320.json"
    assert d["baseline_status"]["tft"]["snapshot_files"] == [
        "data/meta-snapshots/tft-2026-12-26T1320.json", "data/meta-snapshots/tft-2026-12-31.json"]


# --------------------------------------------------------------------------- #
# 3) 롤링 규칙 — 스냅샷 날짜 · 기준 선택 · 내일의 자동 델타
# --------------------------------------------------------------------------- #
def test_snapshot_date_prefers_snapshot_date_field():
    mod = _load_engine()
    daily = _read_json(LOL_DAILY)
    assert daily["snapshot_date"] == "2026-12-31" and daily["as_of"] == "2026-12-26"
    assert mod.snapshot_date(daily, LOL_DAILY) == "2026-12-31"
    # TFT 기존 스냅샷은 그대로 — snapshot_date 없으면 as_of 앞 10자리
    tft_prev = _read_json(SNAP_DIR / "tft-2026-12-26T1320.json")
    assert mod.snapshot_date(tft_prev, SNAP_DIR / "tft-2026-12-26T1320.json") == "2026-12-26"


def test_find_previous_today_and_tomorrow():
    mod = _load_engine()
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for p in SNAP_DIR.glob("*.json"):
            shutil.copy(p, tmp / p.name)
        saved = mod.SNAPSHOT_DIR
        mod.SNAPSHOT_DIR = tmp
        try:
            prev, path = mod.find_previous("lol", "2026-12-26")
            assert prev["snapshot_date"] == "2026-12-26" and prev["_snapshot_date"] == "2026-12-26"
            assert path.endswith("lol-2026-12-26.json")
            # 내일자 스냅샷이 생기면 그 전날(12-31) 기록이 기준이 된다
            nxt = dict(_read_json(LOL_DAILY))
            nxt["snapshot_date"] = "2027-01-01"
            (tmp / "lol-2027-01-01.json").write_text(json.dumps(nxt, ensure_ascii=False), encoding="utf-8")
            prev2, path2 = mod.find_previous("lol", "2026-12-26")
            assert prev2["snapshot_date"] == "2026-12-31"
            assert prev2["_snapshot_date"] == "2026-12-31"
            assert path2.endswith("lol-2026-12-31.json")
        finally:
            mod.SNAPSHOT_DIR = saved


def test_next_day_new_data_produces_lol_delta():
    """내일 새 패치 데이터가 들어오면 기준(12-31 스냅샷) 대비 델타가 자동 산출된다."""
    mod = _load_engine()
    base = mod.load_lol_current

    def changed():
        d = base()
        d["as_of"] = "2027-01-02"
        for c in d["champs"]:
            if c["id"] == "Brand":
                c["tier"] = "S"
                c["tier_score"] = 2
        return d

    mod.load_lol_current = changed
    try:
        payload = mod.build_payload(datetime(2027, 1, 2, 9, 0, tzinfo=KST))
    finally:
        mod.load_lol_current = base
    g = payload["games"]["lol"]
    # 2027-01-02 실행 — 최신 스냅샷은 12-31 뿐이라 12-31 이 기준(그 전 12-26 이 아님)
    assert g["delta_baseline_date"] == "2026-12-31"
    assert g["previous_source"] == "data/meta-snapshots/lol-2026-12-31.json"
    brand = next(i for i in g["items"] if i["id"] == "Brand")
    assert brand["tier_before"] == "S+" and brand["tier"] == "S"
    assert brand["delta_tier"] == -1 and brand["delta_rank"] < 0
    assert brand["trend"] == "down" and brand["changed"] is True
    assert "tier" in brand["changed_fields"] and "rank" in brand["changed_fields"]
    assert any(c["game"] == "lol" and c["id"] == "Brand" for c in payload["changed_items"])


def test_write_path_saves_today_snapshot():
    """--write 경로: 오늘자 LoL 스냅샷을 저장한 뒤 그 직전 날짜 스냅샷을 기준으로 델타를 만든다."""
    mod = _load_engine()
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for p in SNAP_DIR.glob("*.json"):
            shutil.copy(p, tmp / p.name)
        saved_snap, saved_out = mod.SNAPSHOT_DIR, mod.OUT_PATH
        mod.SNAPSHOT_DIR = tmp
        mod.OUT_PATH = tmp / "meta-deltas.json"
        try:
            # 내일(2027-01-01) --write: 01-01 스냅샷이 새로 생기고 기준은 12-31 이 된다
            rc = mod.main(["--write", "--as-of", "2027-01-01T09:00:00+09:00"])
            assert rc == 0
            assert (tmp / "lol-2027-01-01.json").exists()
            written = _read_json(mod.OUT_PATH)
            assert written["games"]["lol"]["delta_baseline_date"] == "2026-12-31"
            assert written["generated_at"] == "2027-01-01T09:00:00+09:00"
            # 같은 날 다시 --check 해도 기준이 그대로다(결정적)
            rc2 = mod.main(["--check", "--as-of", "2027-01-01T18:00:00+09:00"])
            assert rc2 == 0
        finally:
            mod.SNAPSHOT_DIR, mod.OUT_PATH = saved_snap, saved_out


TESTS = (
    test_daily_snapshot_file_and_header,
    test_daily_snapshot_champs_match_hub_exactly,
    test_daily_snapshot_has_no_fabricated_fields,
    test_daily_snapshot_equals_previous_snapshot_values,
    test_daily_snapshot_is_reproducible_from_engine,
    test_meta_deltas_lol_baseline_points_to_previous_snapshot,
    test_meta_deltas_lol_items_are_same_with_zero_delta,
    test_engine_cli_check_passes,
    test_tft_baseline_unchanged,
    test_snapshot_date_prefers_snapshot_date_field,
    test_find_previous_today_and_tomorrow,
    test_next_day_new_data_produces_lol_delta,
    test_write_path_saves_today_snapshot,
)


def main() -> int:
    passed = failed = 0
    for fn in TESTS:
        try:
            fn()
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__} — {exc}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"ERROR {fn.__name__} — {type(exc).__name__}: {exc}")
        else:
            passed += 1
            print(f"PASS {fn.__name__}")
    print(f"\n[251-A LoL rolling] {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
