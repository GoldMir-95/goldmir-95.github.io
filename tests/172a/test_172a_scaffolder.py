#!/usr/bin/env python3
"""172-A 회귀 테스트 (1/2) — 신규 게임 허브 1-Click 스캐폴더 `scripts/scaffold_new_game_hub.py`.

    python3 -m pytest tests/172a/ -q

검증 층:
  1) CLI 계약 — --slug/--ko/--en (+ 선택 --zh · --out-dir · --dry-run · --force · --date)
  2) 생성물 6종 — game_meta.json(SSOT 초안) · i18n.draft.json(3언어 i18n 키 초안) ·
     registry_entry.draft.json · missions_sheet.draft.tsv(Google Sheets 10열 draft TSV 시드) ·
     SCAFFOLD.md · tests/<slug>/test_<slug>_integrity.py(기본 무결성 테스트 스캐폴드)
  3) 115-A 10열 시트와의 정합 — validate_missions_sheet.SHEET_COLUMNS 와 같은 순서 ·
     from_sheet_row → validate_rows() 통과 · 셀 직렬화 규칙
  4) 안전장치 — 슬러그 검증 ^[a-z0-9-]+$ · 기존 파일 덮어쓰기 차단(--force 없으면 exit != 0, 한 파일도 쓰지 않음) ·
     --force 덮어쓰기 · --dry-run 무쓰기
  5) 생성된 무결성 테스트를 실제로 돌려 통과(unittest · pytest) · 결정론(같은 입력 = 같은 바이트)
  6) 113-A 가드 — 스크립트에 supabase/postgres 참조 0(스냅샷 supa_refs 보호)
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
SCRIPT = SCRIPTS / "scaffold_new_game_hub.py"
DOC = ROOT / "docs" / "172a-game-scaffolder-and-weekly-executive-sql.md"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import validate_missions_sheet as missions  # noqa: E402


def _load_scaffolder():
    spec = importlib.util.spec_from_file_location("scaffold_new_game_hub_172a", str(SCRIPT))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scaffold = _load_scaffolder()

BASE_ARGS = ["--slug", "hades-2", "--ko", "하데스 2", "--en", "Hades II", "--zh", "黑帝斯 II", "--date", "2026-12-27"]
EXPECTED_FILES = [
    "data/games/hades-2/game_meta.json",
    "data/games/hades-2/i18n.draft.json",
    "data/games/hades-2/registry_entry.draft.json",
    "data/games/hades-2/missions_sheet.draft.tsv",
    "data/games/hades-2/SCAFFOLD.md",
    "tests/hades-2/test_hades-2_integrity.py",
]


def run_cli(*extra: str, cwd: pathlib.Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *extra],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )


def all_files(root: pathlib.Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


# ============================================================================ 1. 계약 · 상수
def test_script_and_doc_exist():
    assert SCRIPT.is_file(), "scripts/scaffold_new_game_hub.py 가 없다"
    assert DOC.is_file(), f"문서가 없다: {DOC.relative_to(ROOT)}"


def test_sheet_columns_single_source_is_115a_validator():
    assert scaffold.SHEET_COLUMNS == missions.SHEET_COLUMNS
    assert len(scaffold.SHEET_COLUMNS) == 10
    assert scaffold.SHEET_COLUMNS == (
        "status", "slug", "title", "aliases", "next_action",
        "location_or_requirement", "steps", "game_version", "verified_at", "source_url",
    )


def test_slug_regex_is_exact_contract():
    assert scaffold.SLUG_RE.pattern == r"^[a-z0-9-]+$"
    for good in ("hades-2", "a", "game-2027", "x-y-z", "111", "abc-"):
        assert scaffold.validate_slug(good) == good
    for bad in ("Hades-2", "hades_2", "하데스", "hades 2", "hades/2", "hades.2", "", "  ", "hades\n2"):
        with pytest.raises(scaffold.ScaffoldError):
            scaffold.validate_slug(bad)


def test_script_has_no_supabase_or_postgres_refs():
    """113-A supa_refs 스냅샷(scripts/** 참조 6건)을 건드리지 않는다."""
    text = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"\bsupabase\b|\bpostgres(?:ql)?\b", text, re.I)


# ============================================================================ 2. 생성물 6종
def test_cli_creates_exactly_six_files(tmp_path):
    out = tmp_path / "repo"
    proc = run_cli(*BASE_ARGS, "--out-dir", str(out))
    assert proc.returncode == 0, proc.stderr
    assert "created 6 files" in proc.stdout
    assert all_files(out) == sorted(EXPECTED_FILES)
    # 스캐폴더는 허용 영역 밖(기존 파일)을 만들지 않는다
    assert not (out / "data" / "registry.json").exists()
    assert not (out / "data" / "i18n.json").exists()


def test_game_meta_template(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    meta = json.loads((out / "data/games/hades-2/game_meta.json").read_text(encoding="utf-8"))
    assert meta["schema_version"] == "2.0.0"
    assert meta["slug"] == "hades-2"
    assert meta["status"] == "upcoming"
    assert meta["titles"] == {"ko": "하데스 2", "en": "Hades II", "zh-Hant": "黑帝斯 II"}
    assert meta["title_romanized"] == "Hades II"
    # build.py 가 쓰는 상태 값 — STATE_GAME_VALUES / STATE_DATA_VALUES 안의 값만
    assert meta["states"] == {"game": "upcoming", "data": "preview"}
    assert meta["release_date"] is None
    assert meta["release_date_status"] == "unconfirmed"
    assert meta["developer"] == "" and meta["publisher"] == ""
    assert meta["genres"] == [] and meta["platforms"] == []
    for block in (meta["titles"], meta["tagline"], meta["card"]["summary"], meta["card"]["cta"], meta["status_label"]):
        assert set(block) == {"ko", "en", "zh-Hant"}
        assert all(isinstance(v, str) and v.strip() for v in block.values())
    assert meta["scaffold"]["task"] == "172-A"
    assert meta["scaffold"]["status"] == "draft"
    assert meta["scaffold"]["created_at"] == "2026-12-27"
    assert meta["updated_at"] == "2026-12-27T00:00:00Z"


def test_i18n_draft_keys_in_three_languages(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    draft = json.loads((out / "data/games/hades-2/i18n.draft.json").read_text(encoding="utf-8"))
    assert draft["languages"] == ["ko", "en", "zh-Hant"]
    assert draft["status"] == "draft"
    assert draft["zh_fallback"] is False
    strings = draft["strings"]
    # build.py Game.nav_label 규칙: registry 게임 nav 키는 하이픈 제거 (nav.gta6 · nav.ananta)
    assert "nav.hades2" in strings and "nav.short.hades-2" in strings
    for key in ("home.kicker", "home.title_name", "home.title", "home.sub",
                "meta.game.home.title", "meta.game.home.desc"):
        assert key in strings, f"i18n 키 초안 누락: {key}"
    for key, value in strings.items():
        assert set(value) == {"ko", "en", "zh-Hant"}, key
        assert all(isinstance(v, str) and v.strip() for v in value.values()), key
    assert strings["home.title_name"] == {"ko": "하데스 2", "en": "Hades II", "zh-Hant": "黑帝斯 II"}
    assert strings["nav.hades2"] == strings["nav.short.hades-2"] == {"ko": "하데스 2", "en": "Hades II", "zh-Hant": "黑帝斯 II"}
    assert draft["placement"]["platform_nav_keys"] == ["nav.hades2", "nav.short.hades-2"]
    assert set(draft["placement"]["game_i18n_keys"]) | set(draft["placement"]["platform_nav_keys"]) == set(strings)


def test_i18n_zh_falls_back_to_en_when_omitted(tmp_path):
    out = tmp_path / "repo"
    proc = run_cli("--slug", "hades-2", "--ko", "하데스 2", "--en", "Hades II", "--date", "2026-12-27", "--out-dir", str(out))
    assert proc.returncode == 0, proc.stderr
    assert "--zh 미지정" in proc.stdout
    draft = json.loads((out / "data/games/hades-2/i18n.draft.json").read_text(encoding="utf-8"))
    assert draft["zh_fallback"] is True
    assert "--zh 미지정" in draft["note"]
    # 게임 이름이 들어가는 키는 zh-Hant 를 en 값으로 채운다(고정 문구 키는 번체 번역 유지)
    for key in draft["placement"]["platform_nav_keys"] + ["home.title_name"]:
        assert draft["strings"][key]["zh-Hant"] == draft["strings"][key]["en"], key
    meta = json.loads((out / "data/games/hades-2/game_meta.json").read_text(encoding="utf-8"))
    assert meta["titles"]["zh-Hant"] == "Hades II"


def test_registry_draft_entry(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    draft = json.loads((out / "data/games/hades-2/registry_entry.draft.json").read_text(encoding="utf-8"))
    entry = draft["registry_entry"]
    assert entry["slug"] == "hades-2"
    assert entry["status"] == "upcoming"
    assert entry["data_dir"] == "data/games/hades-2"
    assert entry["modules"] == ["home"]
    assert entry["theme"]["mark"] == "H"
    assert entry["search_keywords"] == ["hades-2", "하데스 2", "Hades II"]
    assert set(entry["theme"]) == {"accent", "accent_soft", "accent_line", "gradient", "mark"}
    assert draft["genres_entry"]["add"] == {"slug": "hades-2"}
    assert draft["cover"]["path"] == "site/static/img/games/hades-2.webp"


def test_sheet_tsv_is_ten_column_draft_seed_compatible_with_115a(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    text = (out / "data/games/hades-2/missions_sheet.draft.tsv").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert len(lines) == 2, "헤더 + draft 1행"
    header = lines[0].split("\t")
    cells = lines[1].split("\t")
    assert header == list(missions.SHEET_COLUMNS) and len(header) == 10
    assert len(cells) == 10
    row = dict(zip(header, cells))
    assert row["status"] == "draft"
    assert row["slug"] == "hades-2-first-mission"
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", row["slug"])
    assert row["verified_at"] == "2026-12-27"
    assert row["title"].startswith("[초안]")
    assert row["steps"].strip() and "TODO" in row["steps"]
    assert "\t" not in row["steps"] and "\n" not in row["steps"]

    # 115-A 변환기로 시트 행 → JSON 행: 필수 열 규칙(validate_rows · category 제외) 통과
    json_row = missions.from_sheet_row(row)
    assert json_row["steps"] == ["TODO: 하데스 2 첫 단계 — 공식 출처로 확인한 내용으로 교체"]
    assert json_row["aliases"] == []
    assert "source_url" not in json_row  # 빈 옵션 셀은 생략
    problems = missions.validate_rows([json_row], require_category=False)
    assert problems == [], problems
    # 왕복: to_sheet_row → 같은 셀
    again = missions.to_sheet_row(json_row)
    for col in missions.SHEET_COLUMNS:
        assert str(again.get(col, "")) == row[col]
    # 10열 밖 category 확장 열이 없으면 115-A 기본 검증(require_category=True)이 잡는다 — 스캐폴드 상태를 고정
    assert missions.validate_rows([json_row], require_category=True) != []


def test_scaffold_md_checklist(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    md = (out / "data/games/hades-2/SCAFFOLD.md").read_text(encoding="utf-8")
    for token in ("10분 온보딩", "data/registry.json", "data/genres.json", "10열",
                  "data/games/hades-2/i18n.draft.json", "pytest tests/hades-2/", "build.py --clean", "check_build.py"):
        assert token in md, f"SCAFFOLD.md 에 {token!r} 누락"


def test_generated_integrity_test_source_compiles(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    src = (out / "tests/hades-2/test_hades-2_integrity.py").read_text(encoding="utf-8")
    compile(src, "test_hades-2_integrity.py", "exec")
    assert "ROOT = Path(__file__).resolve().parents[2]" in src
    assert "SLUG = 'hades-2'" in src
    assert "SHEET_COLUMNS" in src


# ============================================================================ 3. 생성된 무결성 테스트 실행
def test_generated_integrity_test_passes_with_unittest(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    proc = subprocess.run(
        [sys.executable, str(out / "tests/hades-2/test_hades-2_integrity.py")],
        cwd=str(out), capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "OK" in proc.stderr


def test_generated_integrity_test_passes_with_pytest(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(out / "tests/hades-2"), "-q"],
        cwd=str(out), capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "passed" in proc.stdout


# ============================================================================ 4. 안전장치
def test_invalid_slug_exits_nonzero_and_writes_nothing(tmp_path):
    for bad in ("Hades_2", "하데스", "hades 2", "hades/2", "../evil", "hades.2", ""):
        out = tmp_path / f"out-{abs(hash(bad))}"
        proc = run_cli("--slug", bad, "--ko", "하데스", "--en", "Hades", "--out-dir", str(out))
        assert proc.returncode != 0, bad
        assert not out.exists(), f"슬러그 오류인데 파일을 썼다: {bad!r}"


def test_missing_required_args_exits_nonzero(tmp_path):
    out = tmp_path / "out"
    proc = run_cli("--slug", "hades-2", "--ko", "하데스 2", "--out-dir", str(out))
    assert proc.returncode != 0
    assert not out.exists()
    proc = run_cli("--slug", "hades-2", "--ko", "   ", "--en", "Hades II", "--out-dir", str(out))
    assert proc.returncode != 0
    assert not out.exists()


def test_invalid_date_exits_nonzero(tmp_path):
    out = tmp_path / "out"
    proc = run_cli("--slug", "hades-2", "--ko", "하데스 2", "--en", "Hades II", "--date", "2026-13-40", "--out-dir", str(out))
    assert proc.returncode != 0
    assert not out.exists()


def test_overwrite_blocked_without_force(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    before = {rel: (out / rel).read_bytes() for rel in EXPECTED_FILES}
    proc = run_cli("--slug", "hades-2", "--ko", "바뀐 이름", "--en", "Hades II", "--date", "2026-12-28", "--out-dir", str(out))
    assert proc.returncode != 0
    assert "--force" in proc.stderr
    after = {rel: (out / rel).read_bytes() for rel in EXPECTED_FILES}
    assert before == after, "충돌 시 기존 파일이 바뀌었다"


def test_overwrite_force_rewrites(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    proc = run_cli("--slug", "hades-2", "--ko", "바뀐 이름", "--en", "Hades II", "--date", "2026-12-28", "--out-dir", str(out), "--force")
    assert proc.returncode == 0, proc.stderr
    meta = json.loads((out / "data/games/hades-2/game_meta.json").read_text(encoding="utf-8"))
    assert meta["titles"]["ko"] == "바뀐 이름"
    assert meta["scaffold"]["created_at"] == "2026-12-28"


def test_partial_conflict_writes_nothing(tmp_path):
    out = tmp_path / "repo"
    existing = out / "tests/hades-2/test_hades-2_integrity.py"
    existing.parent.mkdir(parents=True)
    existing.write_text("# 손으로 쓴 테스트\n", encoding="utf-8")
    proc = run_cli(*BASE_ARGS, "--out-dir", str(out))
    assert proc.returncode != 0
    assert all_files(out) == ["tests/hades-2/test_hades-2_integrity.py"], "충돌 시 일부라도 쓰면 안 된다"
    assert existing.read_text(encoding="utf-8") == "# 손으로 쓴 테스트\n"


def test_dry_run_writes_nothing(tmp_path):
    out = tmp_path / "repo"
    proc = run_cli(*BASE_ARGS, "--dry-run", "--out-dir", str(out))
    assert proc.returncode == 0, proc.stderr
    assert not out.exists(), "--dry-run 이 파일을 썼다"
    assert proc.stdout.count("would write") == 6
    assert all(rel in proc.stdout for rel in EXPECTED_FILES)


def test_dry_run_still_blocks_on_conflict(tmp_path):
    out = tmp_path / "repo"
    assert run_cli(*BASE_ARGS, "--out-dir", str(out)).returncode == 0
    before = {rel: (out / rel).read_bytes() for rel in EXPECTED_FILES}
    proc = run_cli(*BASE_ARGS, "--dry-run", "--out-dir", str(out))
    assert proc.returncode != 0
    after = {rel: (out / rel).read_bytes() for rel in EXPECTED_FILES}
    assert before == after


# ============================================================================ 5. 결정론 · 기본 out-dir
def test_output_is_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert run_cli(*BASE_ARGS, "--out-dir", str(a)).returncode == 0
    assert run_cli(*BASE_ARGS, "--out-dir", str(b)).returncode == 0
    for rel in EXPECTED_FILES:
        assert (a / rel).read_bytes() == (b / rel).read_bytes(), rel


def test_default_out_dir_is_repo_root():
    args = scaffold.parse_args(["--slug", "x", "--ko", "가", "--en", "Ga"])
    assert pathlib.Path(args.out_dir).resolve() == ROOT.resolve()


def test_module_build_outputs_is_pure():
    outputs = scaffold.build_outputs("hades-2", "하데스 2", "Hades II", "黑帝斯 II", False, "2026-12-27")
    assert sorted(outputs) == sorted(EXPECTED_FILES)
    for rel, text in outputs.items():
        assert isinstance(text, str) and text.strip(), rel
    # 두 번 불러도 같은 텍스트(결정론 · 파일시스템 접근 없음)
    again = scaffold.build_outputs("hades-2", "하데스 2", "Hades II", "黑帝斯 II", False, "2026-12-27")
    assert outputs == again
