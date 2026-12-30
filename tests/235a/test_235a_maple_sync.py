#!/usr/bin/env python3
"""235-A 회귀 테스트 — 메이플 #maple-data 자동 동기화(scripts/sync_maple_data.py) · build 안전 정적 복사.

    python3 -m pytest tests/235a -v

검증 층
  1) 스크립트 계약 — scripts/sync_maple_data.py 존재 · 실제 저장소에서 `--check` PASS(0) ·
     `--check --json` 결과가 data/maplestory/maple-data.json 실물과 일치(patch 1.2.422(5) · bosses 56 · jobs 15)
  2) 읽기 전용 — --check·동기화(무변경 시) 모두 허브 site/extra/maplestory/index.html 과 사본을 바꾸지 않는다
  3) 드리프트 — 임시 사본에서 허브 #maple-data 를 바꾸면 `--check` 가 exit 1 로 잡고, 동기화가
     bosses·jobs·patch·counts 를 허브 값으로 맞추며 extracted_at(KST 오늘)을 갱신한다.
     허브 파일은 그대로(읽기 전용) · 다시 `--check` PASS · 재실행은 무변경(멱등)
  4) 입력 오류 — #maple-data 블록 없음·JSON 깨짐·필수 키 누락 → exit 2
  5) 사본 형태 — 고정 8키만(허브 전용 classes·routine 미복사) · 허브와 bosses·jobs·patch 깊은 동등
  6) build.py `copy_maple_data_json` — JSON 검증 후 dist/assets/data/maplestory/ 로 복사 ·
     파일 부재 시 스킵 · 손상 JSON 은 die(SystemExit) · 메인 빌드 흐름에서 copy_static 뒤에 호출
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "sync_maple_data.py"
BUILD = ROOT / "scripts" / "build.py"
HUB = ROOT / "site" / "extra" / "maplestory" / "index.html"
TARGET = ROOT / "data" / "maplestory" / "maple-data.json"
DIST_COPY = ROOT / "dist" / "assets" / "data" / "maplestory" / "maple-data.json"
KST = dt.timezone(dt.timedelta(hours=9))
SCRIPT_RE = re.compile(r'(<script\s+id="maple-data"\s+type="application/json">)(.*?)(</script>)', re.S)
TARGET_KEYS = ["schema_version", "game", "source", "extracted_at", "note", "patch", "counts", "bosses", "jobs"]


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(ROOT),
                          capture_output=True, text=True, timeout=90)


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _hub_payload(hub_path: pathlib.Path) -> dict:
    m = SCRIPT_RE.search(hub_path.read_text(encoding="utf-8"))
    assert m, f"#maple-data 없음: {hub_path}"
    return json.loads(m.group(2))


def _load_build_module():
    scripts_dir = str(ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import build  # noqa: PLC0415
    return build


# ---------------------------------------------------------------- 1) 스크립트 계약


def test_sync_script_exists_and_matches_documented_cli():
    assert SCRIPT.is_file(), "scripts/sync_maple_data.py 누락"
    src = SCRIPT.read_text(encoding="utf-8")
    for token in ("--check", "--json", "--hub", "--target", "HUB_REL", "TARGET_REL", "maple-data"):
        assert token in src, token
    assert 'HUB_REL = "site/extra/maplestory/index.html"' in src
    assert 'TARGET_REL = "data/maplestory/maple-data.json"' in src


def test_check_passes_on_current_repo_and_reports_counts():
    proc = _run("--check", "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    result = json.loads(proc.stdout.strip().splitlines()[-1])
    assert result["status"] == "ok"
    assert result["diffs"] == []
    assert result["counts"] == {"bosses": 56, "jobs": 15}
    assert result["patch"] == "1.2.422(5)"
    target = json.loads(TARGET.read_text(encoding="utf-8"))
    assert result["patch"] == target["patch"]["current"]
    assert result["counts"] == target["counts"]


# ---------------------------------------------------------------- 2) 읽기 전용


def test_check_and_noop_sync_leave_hub_and_target_untouched():
    hub_before, target_before = _sha(HUB), _sha(TARGET)
    check = _run("--check")
    assert check.returncode == 0, check.stdout + check.stderr
    assert "일치" in check.stdout
    sync = _run()
    assert sync.returncode == 0, sync.stdout + sync.stderr
    assert _sha(HUB) == hub_before, "허브 파일이 바뀌었다 — 허브는 읽기 전용이어야 한다"
    assert _sha(TARGET) == target_before, "이미 일치하면 사본을 다시 쓰지 않는다"


# ---------------------------------------------------------------- 3) 드리프트 → 동기화


def test_drift_detected_then_synced_without_touching_hub(tmp_path: pathlib.Path):
    hub = tmp_path / "hub.html"
    target = tmp_path / "maple-data.json"
    shutil.copyfile(HUB, hub)
    shutil.copyfile(TARGET, target)
    # 목표 사본의 추출일을 과거로 돌려 두어, 갱신 시 KST 오늘로 바뀌는지 본다.
    base = json.loads(target.read_text(encoding="utf-8"))
    base["extracted_at"] = "2020-01-01"
    target.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 허브 #maple-data 변경: 패치 번호·보스 1건 추가·직업 1건 추가
    html = hub.read_text(encoding="utf-8")
    m = SCRIPT_RE.search(html)
    data = json.loads(m.group(2))
    data["patch"]["current"] = "9.9.9(1)"
    data["bosses"].append({"n": "테스트 보스", "d": "노멀", "lv": 1, "v": 1})
    data["jobs"].append({"id": "tester", "n": "테스터", "cls": "전사", "clsId": "war",
                         "stat": "STR", "vcore": ["a"], "hexa": ["b"], "abil": ["c"], "hyper": "d", "note": "e"})
    hub.write_text(html[:m.start(2)] + json.dumps(data, ensure_ascii=False) + html[m.end(2):], encoding="utf-8")
    hub_sha = _sha(hub)

    drift = _run("--hub", str(hub), "--target", str(target), "--check")
    assert drift.returncode == 1, drift.stdout + drift.stderr
    assert "다릅니다" in drift.stdout and "bosses" in drift.stdout and "jobs" in drift.stdout and "patch" in drift.stdout
    assert _sha(hub) == hub_sha, "검사만 했는데 허브가 바뀌었다"
    assert json.loads(target.read_text(encoding="utf-8"))["extracted_at"] == "2020-01-01", "--check 는 사본을 쓰지 않는다"

    today = dt.datetime.now(KST).strftime("%Y-%m-%d")
    updated = _run("--hub", str(hub), "--target", str(target), "--json")
    assert updated.returncode == 0, updated.stdout + updated.stderr
    res = json.loads(updated.stdout.strip().splitlines()[-1])
    assert res["status"] == "updated" and res["extracted_at"] == today
    saved = json.loads(target.read_text(encoding="utf-8"))
    assert saved["patch"]["current"] == "9.9.9(1)"
    assert saved["counts"] == {"bosses": 57, "jobs": 16}
    assert saved["bosses"][-1]["n"] == "테스트 보스" and saved["jobs"][-1]["id"] == "tester"
    assert saved["extracted_at"] == today
    assert saved["schema_version"] == 1 and saved["game"] == "maplestory"
    assert saved["source"] == "site/extra/maplestory/index.html#maple-data"
    assert _sha(hub) == hub_sha, "동기화가 허브 파일을 건드렸다 — 허브는 읽기 전용이다"

    again_check = _run("--hub", str(hub), "--target", str(target), "--check")
    assert again_check.returncode == 0, again_check.stdout + again_check.stderr
    bytes_before = target.read_bytes()
    again_sync = _run("--hub", str(hub), "--target", str(target))
    assert again_sync.returncode == 0
    assert target.read_bytes() == bytes_before, "동기화는 멱등이어야 한다(일치 시 무변경)"


# ---------------------------------------------------------------- 4) 입력 오류


def test_missing_block_and_corrupt_json_exit_2(tmp_path: pathlib.Path):
    target = tmp_path / "maple-data.json"
    shutil.copyfile(TARGET, target)

    no_block = tmp_path / "no-block.html"
    no_block.write_text("<html><body>no data</body></html>", encoding="utf-8")
    proc = _run("--hub", str(no_block), "--target", str(target), "--check")
    assert proc.returncode == 2 and "maple-data" in proc.stderr

    corrupt = tmp_path / "corrupt.html"
    corrupt.write_text('<script id="maple-data" type="application/json">{not json</script>', encoding="utf-8")
    proc = _run("--hub", str(corrupt), "--target", str(target), "--check")
    assert proc.returncode == 2 and "JSON" in proc.stderr

    missing_key = tmp_path / "missing-key.html"
    missing_key.write_text('<script id="maple-data" type="application/json">{"bosses": [], "jobs": []}</script>',
                           encoding="utf-8")
    proc = _run("--hub", str(missing_key), "--target", str(target), "--check")
    assert proc.returncode == 2 and "patch" in proc.stderr

    # 오류일 때 사본은 그대로다
    assert json.loads(target.read_text(encoding="utf-8"))["counts"] == {"bosses": 56, "jobs": 15}


# ---------------------------------------------------------------- 5) 사본 형태


def test_target_shape_and_deep_equivalence_with_hub_ssot():
    target = json.loads(TARGET.read_text(encoding="utf-8"))
    hub = _hub_payload(HUB)
    assert list(target.keys()) == TARGET_KEYS, list(target.keys())
    assert "classes" not in target and "routine" not in target, "허브 전용 키는 사본에 옮기지 않는다"
    assert target["bosses"] == hub["bosses"]
    assert target["jobs"] == hub["jobs"]
    assert target["patch"] == hub["patch"]
    assert target["counts"] == {"bosses": len(hub["bosses"]), "jobs": len(hub["jobs"])}


# ---------------------------------------------------------------- 6) build.py 안전 복사


def test_build_copy_helper_copies_valid_json(tmp_path: pathlib.Path):
    build = _load_build_module()
    root = tmp_path / "repo"
    src = root / "data" / "maplestory" / "maple-data.json"
    src.parent.mkdir(parents=True)
    shutil.copyfile(TARGET, src)
    dist = tmp_path / "dist"
    result = build.copy_maple_data_json(root, dist)
    assert result == {"copied": True, "missing": False, "dist_rel": "assets/data/maplestory/maple-data.json"}
    out = dist / "assets" / "data" / "maplestory" / "maple-data.json"
    assert out.is_file() and out.read_bytes() == src.read_bytes()


def test_build_copy_helper_skips_missing_and_dies_on_corrupt(tmp_path: pathlib.Path):
    build = _load_build_module()
    root = tmp_path / "repo"
    root.mkdir()
    dist = tmp_path / "dist"
    result = build.copy_maple_data_json(root, dist)
    assert result == {"copied": False, "missing": True, "dist_rel": None}
    assert not (dist / "assets" / "data" / "maplestory" / "maple-data.json").exists()

    bad = root / "data" / "maplestory" / "maple-data.json"
    bad.parent.mkdir(parents=True)
    bad.write_text("{broken", encoding="utf-8")
    with pytest.raises(SystemExit):
        build.copy_maple_data_json(root, dist)
    assert not (dist / "assets" / "data" / "maplestory" / "maple-data.json").exists()

    bad.write_text("[]", encoding="utf-8")
    with pytest.raises(SystemExit):
        build.copy_maple_data_json(root, dist)


def test_build_main_calls_copy_after_static_copy():
    src = BUILD.read_text(encoding="utf-8")
    assert "def copy_maple_data_json(" in src
    assert "MAPLE_DATA_DIST_REL = \"assets/data/maplestory/maple-data.json\"" in src
    i_static = src.index("assets = site.copy_static()")
    i_arc = src.index("copy_arc_skill_tree_json(ROOT, DIST)")
    i_maple = src.index("copy_maple_data_json(ROOT, DIST)")
    assert i_static < i_maple and i_arc < i_maple, "copy_static 뒤에 호출해야 assets 가 지워지지 않는다"


def test_dist_copy_matches_when_fresh_dist_present():
    sys.path.insert(0, str(ROOT / "tests"))
    from dist_guard import dist_state  # noqa: PLC0415
    if dist_state(ROOT) != "fresh":
        pytest.skip("dist/ not built; run python3 scripts/build.py --clean first")
    assert DIST_COPY.is_file(), "dist/assets/data/maplestory/maple-data.json 누락"
    assert DIST_COPY.read_bytes() == TARGET.read_bytes()
    assert json.loads(DIST_COPY.read_text(encoding="utf-8"))["counts"] == {"bosses": 56, "jobs": 15}
