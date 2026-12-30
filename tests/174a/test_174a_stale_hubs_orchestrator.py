"""174-A: `scripts/auto_refresh_stale_hubs.py` — 3대 주력 허브 14일 stale 경계 감지 · 파이프라인 오케스트레이터.

    python3 -m pytest tests/174a/test_174a_stale_hubs_orchestrator.py -q

검증 범위
  · 고정 파이프라인 6단계 순서(요청서 그대로: sync_lol → sync_tft → compute_meta_deltas → build_patch_digest --write
    → build_overlay_bundle → build_data_manifest)와 인자.
  · stale 경계 계산: age < 7 fresh · 7 ≤ age ≤ 14 due_soon(경계 임박) · age > 14 stale · 미래 기준일 future(error).
  · --dry-run 기본: 아무 스크립트도 실행하지 않고 파일을 바꾸지 않는다. --json 은 JSON 하나만.
  · --apply: 존재하지 않는 스크립트는 not_present(날조 금지) · 실패 단계에서 즉시 중단 + 원복 가드(변경 파일 복원·
    새 파일 삭제) · due 허브별 scope 실행 · 실버 팰리스처럼 자동 동기화가 없는 허브만 due 면 manual_required.
  · 실제 저장소 루트에서 `--dry-run --json` 실측: 허브 3종 · 파이프라인 6단계 · present/not_present 정직 표기.

외부 네트워크 0. 자식 스크립트는 전부 임시 폴더의 가짜 스크립트다.
"""
from __future__ import annotations

import importlib.util
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "auto_refresh_stale_hubs.py"
EXPECTED_SCRIPTS = [
    "scripts/sync_lol_meta.py",
    "scripts/sync_tft_meta.py",
    "scripts/compute_meta_deltas.py",
    "scripts/build_patch_digest.py",
    "scripts/build_overlay_bundle.py",
    "scripts/build_data_manifest.py",
]


def _load_module():
    spec = importlib.util.spec_from_file_location("nexa_auto_refresh_174a", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def mod():
    return _load_module()


# --------------------------------------------------------------------------- #
# fixture 저장소 만들기
# --------------------------------------------------------------------------- #
def _write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _make_root(tmp_path: Path, dates: dict[str, str], *, scripts: dict[str, str] | None = None) -> Path:
    """3대 허브 레지스트리·허브 기준일 원본·(선택) 가짜 파이프라인 스크립트를 가진 최소 repo."""
    root = tmp_path / "repo"
    root.mkdir(parents=True, exist_ok=True)
    games = {
        "lol": {"label": "LoL 증바람", "checked_at": dates["lol"], "stale_after_days": 14},
        "tft": {"label": "TFT", "checked_at": dates["tft"], "stale_after_days": 14},
        "arc-raiders": {"label": "아크 레이더스", "checked_at": "2026-12-22", "stale_after_days": 14},
        "silver-palace": {"label": "실버 팰리스", "checked_at": dates["silver-palace"], "stale_after_days": 14},
    }
    _write_json(root / "data" / "patch-pipeline.json", {"schema_version": "1.0.0", "games": games})

    (root / "site" / "extra" / "lol").mkdir(parents=True, exist_ok=True)
    (root / "site" / "extra" / "lol" / "index.html").write_text(
        '<html><head><script id="lol-data" type="application/json">'
        + json.dumps({"dataChecked": {"patch": "26.24", "date": dates["lol"]}})
        + "</script></head><body></body></html>\n", encoding="utf-8")
    (root / "site" / "extra" / "tft").mkdir(parents=True, exist_ok=True)
    (root / "site" / "extra" / "tft" / "index.html").write_text(
        '<html><head><script id="tft-data" type="application/json">'
        + json.dumps({"patch": {"currentVersion": "19.2", "checked": dates["tft"]}})
        + "</script></head><body></body></html>\n", encoding="utf-8")
    _write_json(root / "data" / "game-data" / "silver-palace" / "meta.json",
                {"slug": "silver-palace", "patch_version": "1.0", "checked_at": dates["silver-palace"]})

    # 원복 대상 파일 하나를 미리 두고, 파이프라인이 바꿀 파일도 미리 둔다
    _write_json(root / "data" / "lol" / "solo-snapshot.json", {"old": True})
    _write_json(root / "data" / "tft" / "meta.json", {"old": True})
    _write_json(root / "data" / "generated" / "meta-deltas.json", {"old": True})
    _write_json(root / "overlay-app" / "api" / "generated" / "lol.json", {"old": True})

    for rel, text in (scripts or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def _fake_script(name: str, writes: list[str], *, fail: bool = False, exit_code: int = 3) -> str:
    """실행되면 run-log.txt 에 `name args` 를 남기고 writes 파일을 새로 쓰는 가짜 스크립트."""
    writes_repr = repr(writes)
    fail_line = f"sys.exit({exit_code})" if fail else ""
    return (
        "import pathlib, sys\n"
        "root = pathlib.Path(__file__).resolve().parent.parent\n"
        "with (root / 'run-log.txt').open('a', encoding='utf-8') as fh:\n"
        f"    fh.write('{name} ' + ' '.join(sys.argv[1:]) + '\\n')\n"
        f"for rel in {writes_repr}:\n"
        "    p = root / rel\n"
        "    p.parent.mkdir(parents=True, exist_ok=True)\n"
        f"    p.write_text('{{\"written_by\": \"{name}\"}}' + sys.argv[1:].__str__(), encoding='utf-8')\n"
        f"{fail_line}\n"
    )


ALL_FAKE = {
    "scripts/sync_lol_meta.py": _fake_script("sync_lol_meta", ["data/lol/solo-snapshot.json",
                                                              "site/static/js/lol-solo-data.js"]),
    "scripts/sync_tft_meta.py": _fake_script("sync_tft_meta", ["data/tft/meta.json"]),
    "scripts/compute_meta_deltas.py": _fake_script("compute_meta_deltas", ["data/generated/meta-deltas.json"]),
    "scripts/build_patch_digest.py": _fake_script("build_patch_digest", ["data/generated/patch-digest.json"]),
    "scripts/build_overlay_bundle.py": _fake_script("build_overlay_bundle", ["overlay-app/api/generated/lol.json"]),
    "scripts/build_data_manifest.py": _fake_script("build_data_manifest", ["dist/data/manifest.json"]),
}
DATES_FRESH = {"lol": "2026-12-26", "tft": "2026-12-26", "silver-palace": "2026-12-26"}
DATES_OLD = {"lol": "2026-12-01", "tft": "2026-12-01", "silver-palace": "2026-12-01"}


def _run(mod, capsys, argv: list[str]) -> tuple[int, dict]:
    rc = mod.main(argv)
    out = capsys.readouterr().out
    return rc, json.loads(out)


# --------------------------------------------------------------------------- #
# 1. 고정 계약
# --------------------------------------------------------------------------- #
def test_pipeline_order_and_args_are_fixed(mod):
    assert [s["script"] for s in mod.PIPELINE] == EXPECTED_SCRIPTS
    assert [s["order"] for s in mod.PIPELINE] == [1, 2, 3, 4, 5, 6]
    by_script = {s["script"]: s for s in mod.PIPELINE}
    assert by_script["scripts/build_patch_digest.py"]["args"] == ["--write"]
    assert by_script["scripts/compute_meta_deltas.py"]["args"] == ["--write"]
    assert by_script["scripts/sync_tft_meta.py"]["args"] == ["--write"]
    assert by_script["scripts/sync_lol_meta.py"]["args"] == []
    assert by_script["scripts/build_overlay_bundle.py"]["args"] == []
    assert by_script["scripts/build_data_manifest.py"]["args"] == []
    assert mod.PRIMARY_HUBS == ("lol", "tft", "silver-palace")
    assert mod.DEFAULT_STALE_DAYS == 14


def test_docstring_declares_honest_not_present_and_rollback(mod):
    doc = mod.__doc__ or ""
    assert "not_present" in doc and "원복" in doc
    assert "--dry-run" in doc and "--apply" in doc and "--json" in doc


# --------------------------------------------------------------------------- #
# 2. stale 경계 감지
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "age_days, expected_state, expected_due",
    [
        (0, "fresh", False),
        (6, "fresh", False),
        (7, "due_soon", True),    # 14 - 7 = 7일 경과 → 경계 D-7
        (13, "due_soon", True),
        (14, "due_soon", True),   # 남은 0일 — 아직 stale 은 아니다(age > 14)
        (15, "stale", True),
        (30, "stale", True),
    ],
)
def test_stale_boundary_states(mod, tmp_path, age_days, expected_state, expected_due):
    base = date(2026, 12, 1)
    as_of_date = base + timedelta(days=age_days)
    dates = {"lol": base.isoformat(), "tft": base.isoformat(), "silver-palace": base.isoformat()}
    root = _make_root(tmp_path, dates)
    hubs, findings = mod.detect_hubs(root, mod.parse_as_of(as_of_date.isoformat()))
    lol = next(h for h in hubs if h["slug"] == "lol")
    assert lol["checked_at"] == base.isoformat()
    assert lol["age_days"] == age_days
    assert lol["remaining_days"] == 14 - age_days
    assert lol["state"] == expected_state
    assert lol["due"] is expected_due
    if expected_state == "stale":
        assert lol["stale"] is True
        assert any(f["rule"] == "SH5" for f in findings)
    if expected_state == "due_soon":
        assert any(f["rule"] == "SH6" for f in findings)


def test_future_checked_at_is_error(mod, tmp_path):
    dates = {"lol": "2026-12-28", "tft": "2026-12-26", "silver-palace": "2026-12-26"}
    root = _make_root(tmp_path, dates)
    hubs, findings = mod.detect_hubs(root, mod.parse_as_of("2026-12-27"))
    lol = next(h for h in hubs if h["slug"] == "lol")
    assert lol["state"] == "future"
    assert lol["due"] is False
    assert any(f["rule"] == "SH4" and f["level"] == "error" for f in findings)


def test_hub_checked_at_is_source_of_truth_and_registry_mismatch_warns(mod, tmp_path):
    root = _make_root(tmp_path, {"lol": "2026-12-26", "tft": "2026-12-26", "silver-palace": "2026-12-26"})
    # 레지스트리는 12-10 이라고 우긴다 — 허브 원본(12-26)이 이긴다 + 경고
    reg = json.loads((root / "data" / "patch-pipeline.json").read_text(encoding="utf-8"))
    reg["games"]["lol"]["checked_at"] = "2026-12-10"
    _write_json(root / "data" / "patch-pipeline.json", reg)
    hubs, findings = mod.detect_hubs(root, mod.parse_as_of("2026-12-27"))
    lol = next(h for h in hubs if h["slug"] == "lol")
    assert lol["checked_at"] == "2026-12-26"
    assert lol["checked_at_source"] == "hub"
    assert lol["checked_at_matches_registry"] is False
    assert any(f["rule"] == "SH3" and f.get("game") == "lol" for f in findings)


def test_hub_file_missing_falls_back_to_registry_and_warns(mod, tmp_path):
    root = _make_root(tmp_path, {"lol": "2026-12-26", "tft": "2026-12-26", "silver-palace": "2026-12-26"})
    (root / "site" / "extra" / "lol" / "index.html").unlink()
    hubs, findings = mod.detect_hubs(root, mod.parse_as_of("2026-12-27"))
    lol = next(h for h in hubs if h["slug"] == "lol")
    assert lol["checked_at"] == "2026-12-26"
    assert lol["checked_at_source"] == "registry"
    assert any(f["rule"] == "SH9" for f in findings)


def test_registry_missing_is_error(mod, tmp_path):
    root = _make_root(tmp_path, DATES_FRESH)
    (root / "data" / "patch-pipeline.json").unlink()
    hubs, findings = mod.detect_hubs(root, mod.parse_as_of("2026-12-27"))
    assert any(f["rule"] == "SH1" and f["level"] == "error" for f in findings)
    # 허브 원본이 있으므로 기준일은 읽힌다(레지스트리 없이도 14일 기본)
    assert all(h["checked_at"] for h in hubs)


# --------------------------------------------------------------------------- #
# 3. --dry-run (기본)
# --------------------------------------------------------------------------- #
def test_dry_run_is_default_json_only_and_touches_nothing(mod, tmp_path, capsys):
    root = _make_root(tmp_path, DATES_OLD, scripts=ALL_FAKE)
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    rc, summary = _run(mod, capsys, ["--root", str(root), "--as-of", "2026-12-20 09:00", "--json"])
    assert rc == 0
    assert summary["mode"] == "dry-run"
    assert summary["status"] == "dry_run"
    assert summary["as_of_date"] == "2026-12-20"
    assert [h["slug"] for h in summary["hubs"]] == ["lol", "tft", "silver-palace"]
    assert summary["pipeline_order"] == EXPECTED_SCRIPTS
    assert summary["trigger"]["refresh_needed"] is True
    assert not (root / "run-log.txt").exists(), "dry-run 에서 가짜 스크립트가 실행됐다"
    after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert before == after
    assert all(row["returncode"] is None for row in summary["pipeline"])
    assert all(row["status"] in ("would_run", "not_present") for row in summary["pipeline"])


def test_dry_run_not_due_marks_all_skipped_not_due(mod, tmp_path, capsys):
    root = _make_root(tmp_path, DATES_FRESH, scripts=ALL_FAKE)
    rc, summary = _run(mod, capsys, ["--root", str(root), "--as-of", "2026-12-27", "--json"])
    assert rc == 0
    assert summary["trigger"]["refresh_needed"] is False
    assert all(row["status"] == "skipped_not_due" for row in summary["pipeline"])


def test_json_output_is_single_document(mod, tmp_path, capsys):
    root = _make_root(tmp_path, DATES_OLD, scripts=ALL_FAKE)
    rc = mod.main(["--dry-run", "--root", str(root), "--as-of", "2026-12-20", "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    assert out.lstrip().startswith("{") and out.rstrip().endswith("}")
    parsed = json.loads(out)  # 잡텍스트가 섞이면 실패
    assert parsed["tool"] == "auto_refresh_stale_hubs"


# --------------------------------------------------------------------------- #
# 4. --apply
# --------------------------------------------------------------------------- #
def test_apply_fresh_hub_runs_nothing(mod, tmp_path, capsys):
    root = _make_root(tmp_path, DATES_FRESH, scripts=ALL_FAKE)
    rc, summary = _run(mod, capsys, ["--apply", "--root", str(root), "--as-of", "2026-12-27", "--json"])
    assert rc == 0
    assert summary["status"] == "no_action_needed"
    assert not (root / "run-log.txt").exists()
    assert all(row["status"] == "skipped_not_due" for row in summary["pipeline"])


def test_apply_runs_pipeline_sequentially_in_order(mod, tmp_path, capsys):
    root = _make_root(tmp_path, DATES_OLD, scripts=ALL_FAKE)
    rc, summary = _run(mod, capsys, ["--apply", "--root", str(root), "--as-of", "2026-12-20 09:00", "--json"])
    assert rc == 0
    assert summary["status"] == "applied"
    assert summary["incomplete"] is False
    assert [row["status"] for row in summary["pipeline"]] == ["ran"] * 6
    log = (root / "run-log.txt").read_text(encoding="utf-8").splitlines()
    assert log == [
        "sync_lol_meta ",
        "sync_tft_meta --write",
        "compute_meta_deltas --write",
        "build_patch_digest --write",
        "build_overlay_bundle ",
        "build_data_manifest ",
    ]
    # 산출 파일이 실제로 새로 쓰였다
    assert '"written_by": "sync_lol_meta"' in (root / "data" / "lol" / "solo-snapshot.json").read_text(encoding="utf-8")
    assert (root / "site" / "static" / "js" / "lol-solo-data.js").is_file()
    assert (root / "data" / "generated" / "patch-digest.json").is_file()
    assert (root / "dist" / "data" / "manifest.json").is_file()
    changed = {c["path"]: c["change"] for c in summary["changed_files"]}
    assert changed["data/lol/solo-snapshot.json"] == "modified"
    assert changed["site/static/js/lol-solo-data.js"] == "added"
    assert changed["dist/data/manifest.json"] == "added"
    assert summary["backup"]["restored"] is False
    assert summary["backup"]["files_backed_up"] >= 3


def test_apply_stops_on_failure_and_rolls_back(mod, tmp_path, capsys):
    scripts = dict(ALL_FAKE)
    # 3단계가 파일을 쓴 뒤 실패한다
    scripts["scripts/compute_meta_deltas.py"] = _fake_script(
        "compute_meta_deltas", ["data/generated/meta-deltas.json"], fail=True, exit_code=3)
    root = _make_root(tmp_path, DATES_OLD, scripts=scripts)
    before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    rc, summary = _run(mod, capsys, ["--apply", "--root", str(root), "--as-of", "2026-12-20 09:00", "--json"])
    assert rc == 1
    assert summary["status"] == "rolled_back"
    assert summary["ok"] is False
    steps = summary["pipeline"]
    assert [s["status"] for s in steps] == ["ran", "ran", "failed", "not_run_after_failure",
                                             "not_run_after_failure", "not_run_after_failure"]
    assert steps[2]["returncode"] == 3
    assert steps[2]["error"] == "exit code 3"
    assert summary["backup"]["restored"] is True
    assert any(f["rule"] == "SH11" and f["level"] == "error" for f in summary["findings"])
    # log 는 WATCH_PATHS 밖이므로 남지만(실행 기록), 산출 파일은 실행 전과 바이트 동일해야 한다
    after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
             if p.is_file() and p.name != "run-log.txt"}
    assert after == before, "원복 가드가 실행 전 상태로 되돌리지 못했다"
    assert summary["changed_files"] == []
    # 4~6 단계는 실행되지 않았다
    log = (root / "run-log.txt").read_text(encoding="utf-8").splitlines()
    assert log == ["sync_lol_meta ", "sync_tft_meta --write", "compute_meta_deltas --write"]


def test_apply_not_present_is_honest_and_not_fabricated(mod, tmp_path, capsys):
    scripts = {k: v for k, v in ALL_FAKE.items()
               if k not in ("scripts/build_patch_digest.py", "scripts/build_data_manifest.py")}
    root = _make_root(tmp_path, DATES_OLD, scripts=scripts)
    rc, summary = _run(mod, capsys, ["--apply", "--root", str(root), "--as-of", "2026-12-20", "--json"])
    assert rc == 0
    assert summary["status"] == "applied"
    assert summary["incomplete"] is True
    by_script = {row["script"]: row for row in summary["pipeline"]}
    for missing in ("scripts/build_patch_digest.py", "scripts/build_data_manifest.py"):
        assert by_script[missing]["present"] is False
        assert by_script[missing]["status"] == "not_present"
        assert by_script[missing]["returncode"] is None
        assert not (root / missing).exists(), "없는 스크립트를 만들어내면 안 된다"
    assert not (root / "data" / "generated" / "patch-digest.json").exists()
    assert not (root / "dist" / "data" / "manifest.json").exists()
    assert sum(1 for f in summary["findings"] if f["rule"] == "SH8") == 2
    present_steps = [row["script"] for row in summary["pipeline"] if row["status"] == "ran"]
    assert present_steps == ["scripts/sync_lol_meta.py", "scripts/sync_tft_meta.py",
                             "scripts/compute_meta_deltas.py", "scripts/build_overlay_bundle.py"]


def test_apply_manual_required_when_only_silver_palace_due(mod, tmp_path, capsys):
    # lol·tft 는 신선(12-26), 실버 팰리스만 12-15 → as_of 12-27 에 age 12 = due_soon
    root = _make_root(tmp_path, {"lol": "2026-12-26", "tft": "2026-12-26", "silver-palace": "2026-12-15"},
                      scripts=ALL_FAKE)
    rc, summary = _run(mod, capsys, ["--apply", "--root", str(root), "--as-of", "2026-12-27 21:00", "--json"])
    assert rc == 0
    assert summary["status"] == "manual_required"
    assert summary["trigger"]["manual_hubs"] == ["silver-palace"]
    assert summary["trigger"]["syncable_hubs"] == []
    assert not (root / "run-log.txt").exists(), "동기화 불가 허브만 due 일 때는 전역 단계도 돌리지 않는다"
    by_script = {row["script"]: row for row in summary["pipeline"]}
    assert by_script["scripts/sync_lol_meta.py"]["status"] == "skipped_hub_fresh"
    assert by_script["scripts/sync_tft_meta.py"]["status"] == "skipped_hub_fresh"
    for name in ("scripts/compute_meta_deltas.py", "scripts/build_overlay_bundle.py"):
        assert by_script[name]["status"] == "skipped_no_upstream_refresh"
    assert any(f["rule"] == "SH7" and f.get("game") == "silver-palace" for f in summary["findings"])


def test_apply_runs_only_due_hub_scope_then_global_steps(mod, tmp_path, capsys):
    # lol 만 stale, tft·silver 는 신선
    root = _make_root(tmp_path, {"lol": "2026-12-01", "tft": "2026-12-26", "silver-palace": "2026-12-26"},
                      scripts=ALL_FAKE)
    rc, summary = _run(mod, capsys, ["--apply", "--root", str(root), "--as-of", "2026-12-27", "--json"])
    assert rc == 0
    assert summary["status"] == "applied"
    by_script = {row["script"]: row for row in summary["pipeline"]}
    assert by_script["scripts/sync_lol_meta.py"]["status"] == "ran"
    assert by_script["scripts/sync_tft_meta.py"]["status"] == "skipped_hub_fresh"
    for name in ("scripts/compute_meta_deltas.py", "scripts/build_patch_digest.py",
                 "scripts/build_overlay_bundle.py", "scripts/build_data_manifest.py"):
        assert by_script[name]["status"] == "ran"
    assert (root / "run-log.txt").read_text(encoding="utf-8").splitlines() == [
        "sync_lol_meta ",
        "compute_meta_deltas --write",
        "build_patch_digest --write",
        "build_overlay_bundle ",
        "build_data_manifest ",
    ]


def test_force_runs_all_present_steps_even_when_fresh(mod, tmp_path, capsys):
    root = _make_root(tmp_path, DATES_FRESH, scripts=ALL_FAKE)
    rc, summary = _run(mod, capsys, ["--apply", "--force", "--root", str(root),
                                     "--as-of", "2026-12-27", "--json"])
    assert rc == 0
    assert summary["status"] == "applied"
    assert all(row["status"] == "ran" for row in summary["pipeline"])
    assert summary["trigger"]["force"] is True


# --------------------------------------------------------------------------- #
# 5. 입력 오류 · 실제 저장소 실측
# --------------------------------------------------------------------------- #
def test_invalid_inputs_exit_2(mod, tmp_path, capsys):
    root = _make_root(tmp_path, DATES_FRESH)
    assert mod.main(["--root", str(root), "--as-of", "not-a-date"]) == 2
    capsys.readouterr()
    assert mod.main(["--root", str(root), "--warn-within", "99"]) == 2
    capsys.readouterr()
    assert mod.main(["--root", str(root), "--step-timeout", "0"]) == 2
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        mod.main(["--dry-run", "--apply", "--root", str(root)])
    assert exc.value.code == 2
    capsys.readouterr()


def test_real_repo_dry_run_json_shape(mod, capsys):
    # 238-A: 고정 --as-of "2026-12-27 21:00" 은 데이터 기준일이 갱신되면서(tft 2026-12-29 ·
    # silver-palace 2026-12-28) 기준일보다 과거가 되어 future(SH4 error)로 실패했다.
    # 벽시계 의존을 없애기 위해 실저장소 허브 원본의 가장 늦은 기준일을 as-of 로 쓴다 —
    # 그러면 모든 허브 age ≥ 0 이라 항상 fresh·due_soon·stale 중 하나다.
    hub_dates = [d for slug in mod.PRIMARY_HUBS
                 for d in [mod.parse_ymd(mod.hub_checked_at(slug, mod.ROOT)[0])] if d]
    assert hub_dates, "실저장소 허브 기준일을 읽지 못했습니다"
    as_of = max(hub_dates).isoformat() + " 21:00"
    rc = mod.main(["--dry-run", "--json", "--as-of", as_of])
    out = capsys.readouterr().out
    assert rc == 0
    summary = json.loads(out)
    assert summary["mode"] == "dry-run"
    assert summary["status"] == "dry_run"
    assert [h["slug"] for h in summary["hubs"]] == ["lol", "tft", "silver-palace"]
    assert [row["script"] for row in summary["pipeline"]] == EXPECTED_SCRIPTS
    # present 표기는 실제 파일 존재와 일치해야 한다(없는 스크립트를 있다고 하지 않는다)
    for row in summary["pipeline"]:
        assert row["present"] is (ROOT / row["script"]).is_file()
        if not row["present"]:
            assert row["status"] == "not_present"
    for hub in summary["hubs"]:
        assert hub["checked_at"] is not None
        assert hub["state"] in ("fresh", "due_soon", "stale")
        assert hub["age_days"] == (date.fromisoformat(summary["as_of_date"])
                                   - date.fromisoformat(hub["checked_at"])).days
        assert hub["remaining_days"] == hub["stale_after_days"] - hub["age_days"]
