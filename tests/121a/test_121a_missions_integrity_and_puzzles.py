"""121-A 회귀 테스트 — 미션 무결성 리포트 · 실버 팰리스 자물쇠/회중시계 퍼즐 확장 · ANANTA 공식 출처.

    python3 -m pytest tests/121a/ -v

검사 항목
  1. scripts/missions_integrity_report.py — 실제 missions.json 통과(52행 · error 0 · warning 0)
  2. 합성 시트 — 중복 slug · 필수값 누락/빈 값 · status 이상치 · 잘못된 URL/날짜 · 빈 aliases 경고 차단
  3. ANANTA 스키마 규칙 — official_source_url 공식 호스트만 · published 필수 · region 필수
  4. CLI 종료 코드(정상 0 · error 1 · --strict 경고 1) · --json/--markdown/--out-dir
  5. puzzle-guides.json 구조 — 출처·검증 등급·0322 문양 표·2026 수식·회중시계 거울 반전(calculator_only)
  6. 초반/자물쇠 별칭 확장 — 620개 · alias_len [4,25] 불변 · 근거 표기 반영
  7. data/games/ananta/*.json 공식 URL 호스트 점검 + 문서 매핑표
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import missions_integrity_report as mir  # noqa: E402

MISSIONS_PATH = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
PUZZLE_PATH = ROOT / "data" / "game-data" / "silver-palace" / "puzzle-guides.json"
HUB_HTML = ROOT / "site" / "extra" / "silver-palace" / "index.html"
DOC_PATH = ROOT / "docs" / "121a-missions-audit-and-ananta-sources.md"
SCRIPT = ROOT / "scripts" / "missions_integrity_report.py"
ANANTA_DIR = ROOT / "data" / "games" / "ananta"
ANANTA_SAMPLE = ROOT / "data" / "schemas" / "ananta-missions.sample.json"

MISSIONS = json.loads(MISSIONS_PATH.read_text(encoding="utf-8"))
ROWS = MISSIONS["rows"]
BY_SLUG = {r["slug"]: r for r in ROWS}
PUZZLE = json.loads(PUZZLE_PATH.read_text(encoding="utf-8"))

REQUIRED_BASE = (
    "status", "slug", "title", "next_action",
    "location_or_requirement", "steps", "game_version", "verified_at",
)


def make_row(slug: str = "sample-one", **over) -> dict:
    row = {
        "slug": slug,
        "status": "published",
        "category": "자물쇠",
        "title": "샘플 임무",
        "aliases": ["샘플"],
        "next_action": "다음 행동",
        "location_or_requirement": "샘플 장소",
        "steps": ["단계 1"],
        "game_version": "1.0",
        "verified_at": "2026-12-26",
        "source_url": "https://example.com/missions",
        "tip": "샘플 팁",
        "likes": 0,
    }
    row.update(over)
    return row


def make_sheet(*rows: dict) -> dict:
    return {
        "verified_at": "2026-12-26",
        "status": "published",
        "note": "합성 테스트 시트",
        "rows": list(rows),
    }


def make_ananta_row(slug: str = "sample-ananta", **over) -> dict:
    row = make_row(
        slug,
        region="nova-city",
        city="노바시티",
        game_version="v1.0-preview",
        official_source_url="https://www.anantagame.com/",
        open_world_elements=["exploration", "layer:ground"],
    )
    row.update(over)
    return row


def make_ananta_sheet(*rows: dict) -> dict:
    return {
        "schema": "ananta-missions",
        "schema_version": "1.0.0",
        "verified_at": "2026-12-26",
        "status": "draft",
        "note": "합성 ANANTA 테스트 시트",
        "rows": list(rows),
    }


def run_scan(sheet: dict, kind: str = "auto") -> dict:
    return mir.scan_sheet(sheet, path="memory://test.json", kind=kind)


def codes(result: dict, severity: str | None = None) -> list[str]:
    return [f["code"] for f in result["findings"] if severity is None or f["severity"] == severity]


# --------------------------------------------------------------------------- 1. 실제 데이터
def test_actual_missions_sheet_passes_report():
    result = run_scan(MISSIONS, "silver-palace")
    assert result["rows"] == 52
    assert result["unique_slugs"] == 52
    assert result["status_counts"] == {"published": 52}
    assert result["empty_aliases_rows"] == 0
    assert result["errors"] == 0 and result["warnings"] == 0
    assert result["findings"] == []


def test_actual_missions_sheet_cli_rc_zero(tmp_path):
    proc = subprocess.run([sys.executable, str(SCRIPT), "--json"], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    # 125-A 해소: 120-A(PR #217) ananta-missions.sample.json 이 있으면 자동 스캔 대상이 2개(52+3행)가 된다
    extra = 1 if ANANTA_SAMPLE.is_file() else 0
    assert payload["totals"] == {"targets": 1 + extra, "rows": 52 + 3 * extra,
                                 "errors": 0, "warnings": 0, "ok": True}
    assert payload["targets"][0]["path"] == "data/game-data/silver-palace/missions.json"
    assert payload["targets"][0]["kind"] == "silver-palace"


def test_actual_missions_json_still_52_rows_and_valid():
    assert len(ROWS) == 52
    assert len({r["slug"] for r in ROWS}) == 52
    for row in ROWS:
        for field in REQUIRED_BASE + ("category",):
            assert field in row and row[field] not in (None, "", []), f"{row['slug']}: {field}"
        assert mir.is_valid_iso_date(row["verified_at"])
        assert mir.is_valid_http_url(row["source_url"])
        assert row["status"] in ("published", "draft")
        assert row["aliases"], f"{row['slug']}: 별칭 비어 있음"


# --------------------------------------------------------------------------- 2. 합성 시트 오류 검출
def test_duplicate_slug_is_error():
    result = run_scan(make_sheet(make_row("dup-slug"), make_row("dup-slug", title="두 번째")))
    assert "duplicate_slug" in codes(result, "error")
    assert result["errors"] == 1 and result["unique_slugs"] == 1


def test_duplicate_slug_across_published_and_draft_is_error():
    sheet = make_sheet(make_row("same-slug", status="published"),
                       make_row("same-slug", status="draft"))
    result = run_scan(sheet)
    assert "duplicate_slug" in codes(result, "error")


@pytest.mark.parametrize("field", REQUIRED_BASE + ("category",))
def test_missing_required_field_is_error(field):
    row = make_row()
    del row[field]
    result = run_scan(make_sheet(row))
    assert "missing_required_field" in codes(result, "error")
    assert result["errors"] >= 1


@pytest.mark.parametrize("field", REQUIRED_BASE + ("category",))
def test_blank_required_field_is_error(field):
    row = make_row(**{field: "   "})
    result = run_scan(make_sheet(row))
    expected = "invalid_steps" if field == "steps" else "missing_required_field"
    assert expected in codes(result, "error")


def test_empty_steps_are_error():
    for bad in ([], "", ["", "단계"], [None]):
        result = run_scan(make_sheet(make_row(steps=bad)))
        assert "invalid_steps" in codes(result, "error"), bad


def test_status_outlier_is_error():
    result = run_scan(make_sheet(make_row(status="review")))
    assert "invalid_status" in codes(result, "error")
    # published / draft 는 통과
    assert run_scan(make_sheet(make_row(status="draft")))["errors"] == 0


@pytest.mark.parametrize("bad", [
    "not-a-url", "ftp://example.com/x", "https://example.com/a b", "https://", "", "   ",
])
def test_invalid_source_url_is_error(bad):
    result = run_scan(make_sheet(make_row(source_url=bad)))
    assert "invalid_source_url" in codes(result, "error")


@pytest.mark.parametrize("bad", ["2026-13-40", "2026/12/26", "26-12-26", "2026-12-26T00:00:00"])
def test_invalid_verified_at_is_error(bad):
    result = run_scan(make_sheet(make_row(verified_at=bad)))
    assert "invalid_verified_at" in codes(result, "error")


def test_sheet_level_bad_date_is_warning():
    sheet = make_sheet(make_row())
    sheet["verified_at"] = "2026-99-99"
    result = run_scan(sheet)
    assert "invalid_sheet_date" in codes(result, "warning")
    assert result["errors"] == 0 and result["warnings"] == 1


def test_invalid_slug_format_is_warning():
    result = run_scan(make_sheet(make_row("Bad Slug!")))
    assert "invalid_slug" in codes(result, "warning")
    assert result["errors"] == 0


# --------------------------------------------------------------------------- 3. aliases 경고
def test_empty_aliases_is_warning_not_error():
    for bad_aliases in ([], None):
        row = make_row()
        row["aliases"] = bad_aliases
        result = run_scan(make_sheet(row))
        assert result["errors"] == 0
        assert "empty_aliases" in codes(result, "warning")
        assert result["empty_aliases_rows"] == 1


def test_missing_aliases_key_is_warning():
    row = make_row()
    del row["aliases"]
    result = run_scan(make_sheet(row))
    assert result["errors"] == 0
    assert codes(result, "warning") == ["empty_aliases"]


def test_alias_wrong_type_is_error_and_duplicate_is_warning():
    assert "invalid_aliases" in codes(run_scan(make_sheet(make_row(aliases="문자열"))), "error")
    assert "invalid_aliases" in codes(run_scan(make_sheet(make_row(aliases=["금고", " "]))), "error")
    dup = run_scan(make_sheet(make_row(aliases=["금고", "금고"])))
    assert "duplicate_alias" in codes(dup, "warning") and dup["errors"] == 0
    case_dup = run_scan(make_sheet(make_row(aliases=["Safe", "safe"])))
    assert "duplicate_alias" in codes(case_dup, "warning")


# --------------------------------------------------------------------------- 4. ANANTA 스키마 규칙
def test_ananta_detect_and_valid_row_passes():
    sheet = make_ananta_sheet(make_ananta_row())
    assert mir.detect_kind(sheet) == "ananta"
    result = run_scan(sheet, "auto")
    assert result["kind"] == "ananta"
    assert result["errors"] == 0 and result["warnings"] == 0


def test_ananta_missing_region_is_error():
    row = make_ananta_row()
    del row["region"]
    result = run_scan(make_ananta_sheet(row))
    assert "missing_required_field" in codes(result, "error")


def test_ananta_published_requires_official_source_url():
    row = make_ananta_row(status="published")
    del row["official_source_url"]
    result = run_scan(make_ananta_sheet(row))
    assert "missing_required_field" in codes(result, "error")
    # draft 는 official_source_url 이 없어도 통과
    draft = make_ananta_row(status="draft")
    del draft["official_source_url"]
    assert run_scan(make_ananta_sheet(draft))["errors"] == 0


@pytest.mark.parametrize("bad_url", [
    "https://anantapedia.com/en/characters/ananta-characters/",
    "https://quartr.com/events/netease-inc-9999-q3-2026_3gmsRewd",
    "https://en.wikipedia.org/wiki/ANANTA",
    "https://ananta.evergamer.com/",
    "https://evil-anantagame.com/",
    "https://www.anantagame.com.evil.example/",
    "not-a-url",
])
def test_ananta_official_source_url_rejects_non_official_host(bad_url):
    row = make_ananta_row(official_source_url=bad_url)
    result = run_scan(make_ananta_sheet(row))
    assert "invalid_official_source_url" in codes(result, "error"), bad_url


@pytest.mark.parametrize("good_url", [
    "https://www.anantagame.com/",
    "https://anantagame.com/",
    "https://news.anantagame.com/post",
    "https://store.steampowered.com/app/4814120/",
    "https://prtimes.jp/main/html/rd/p/000000668.000071247.html",
])
def test_ananta_official_hosts_allowed(good_url):
    assert mir.is_official_source_url(good_url)
    row = make_ananta_row(official_source_url=good_url)
    assert run_scan(make_ananta_sheet(row))["errors"] == 0


@pytest.mark.skipif(not ANANTA_SAMPLE.is_file(), reason="PR #217(120-A) ananta-missions.sample.json 미병합")
def test_ananta_sample_from_pr217_passes_when_present():
    sheet = json.loads(ANANTA_SAMPLE.read_text(encoding="utf-8"))
    result = run_scan(sheet, "auto")
    assert result["kind"] == "ananta"
    assert result["rows"] == 3
    assert result["errors"] == 0 and result["warnings"] == 0
    payload = subprocess.run([sys.executable, str(SCRIPT), "--json"], cwd=ROOT,
                             capture_output=True, text=True)
    assert payload.returncode == 0
    paths = [t["path"] for t in json.loads(payload.stdout)["targets"]]
    assert "data/schemas/ananta-missions.sample.json" in paths


# --------------------------------------------------------------------------- 5. CLI
def _write_sheet(path: pathlib.Path, sheet: dict) -> None:
    path.write_text(json.dumps(sheet, ensure_ascii=False), encoding="utf-8")


def test_cli_exit_codes_and_outputs(tmp_path):
    good = tmp_path / "good.json"
    bad = tmp_path / "bad.json"
    warn = tmp_path / "warn.json"
    _write_sheet(good, make_sheet(make_row("ok-one")))
    _write_sheet(bad, make_sheet(make_row("dup"), make_row("dup")))
    _write_sheet(warn, make_sheet(make_row("warn-one", aliases=[])))

    ok = subprocess.run([sys.executable, str(SCRIPT), "--path", str(good)], cwd=ROOT, capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert "error 0 · warning 0 · OK" in ok.stdout

    err = subprocess.run([sys.executable, str(SCRIPT), "--path", str(bad), "--json"], cwd=ROOT,
                         capture_output=True, text=True)
    assert err.returncode == 1
    payload = json.loads(err.stdout)
    assert payload["totals"]["errors"] == 1 and payload["totals"]["ok"] is False

    w = subprocess.run([sys.executable, str(SCRIPT), "--path", str(warn)], cwd=ROOT, capture_output=True, text=True)
    assert w.returncode == 0
    strict = subprocess.run([sys.executable, str(SCRIPT), "--path", str(warn), "--strict"], cwd=ROOT,
                            capture_output=True, text=True)
    assert strict.returncode == 1

    md = subprocess.run([sys.executable, str(SCRIPT), "--path", str(good), "--markdown"], cwd=ROOT,
                        capture_output=True, text=True)
    assert md.returncode == 0 and "# 미션 시트 무결성 리포트" in md.stdout and "| `" in md.stdout

    out_dir = tmp_path / "out"
    out = subprocess.run([sys.executable, str(SCRIPT), "--path", str(good), "--out-dir", str(out_dir)], cwd=ROOT,
                         capture_output=True, text=True)
    assert out.returncode == 0
    assert (out_dir / "missions-integrity-report.json").is_file()
    assert (out_dir / "missions-integrity-report.md").is_file()
    saved = json.loads((out_dir / "missions-integrity-report.json").read_text(encoding="utf-8"))
    assert saved["totals"]["ok"] is True


def test_cli_unreadable_json_is_error(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SCRIPT), "--path", str(broken)], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 1 and "unreadable" in proc.stdout


# --------------------------------------------------------------------------- 6. 퍼즐 확장
def test_puzzle_guides_structure():
    assert PUZZLE["schema_version"] == "1.0.0"
    assert PUZZLE["game"] == "silver-palace"
    assert mir.is_valid_iso_date(PUZZLE["verified_at"])
    assert set(PUZZLE["verification_levels"]) == {"verified", "calculator_only", "unverified"}

    sources = PUZZLE["sources"]
    source_urls = {s["url"] for s in sources}
    assert len({s["id"] for s in sources}) == len(sources)
    for src in sources:
        assert mir.is_valid_http_url(src["url"]), src["url"]
        assert mir.is_valid_iso_date(src["checked_at"])

    guides = PUZZLE["guides"]
    assert len(guides) >= 6
    assert len({g["id"] for g in guides}) == len(guides)
    for g in guides:
        for field in ("id", "mission_slug", "category", "puzzle_type", "title", "aliases",
                      "location", "code", "verification", "clue", "steps", "source_urls"):
            assert field in g, f"{g.get('id')}: {field}"
        assert g["verification"] in PUZZLE["verification_levels"]
        assert isinstance(g["aliases"], list) and g["aliases"]
        assert len({a.lower() for a in g["aliases"]}) == len(g["aliases"])
        assert isinstance(g["steps"], list) and g["steps"]
        assert g["mission_slug"] is None or g["mission_slug"] in BY_SLUG, g["id"]
        assert g["code"] is None or (isinstance(g["code"], str) and re.fullmatch(r"\d{4}", g["code"])), g["id"]
        assert g["source_urls"], g["id"]
        for url in g["source_urls"]:
            assert url in source_urls, f"{g['id']}: 미등록 출처 {url}"
        if g["verification"] == "verified":
            assert len(set(g["source_urls"])) >= 2, f"{g['id']}: 교차 확인 출처 2곳 이상 필요"
        else:
            assert (g.get("limitations") or "").strip(), f"{g['id']}: 미확인 항목은 한계 명시 필요"


def test_puzzle_guides_linked_to_existing_missions():
    for g in PUZZLE["guides"]:
        if not g["mission_slug"] or not g["code"]:
            continue
        row = BY_SLUG[g["mission_slug"]]
        haystack = json.dumps(row, ensure_ascii=False)
        assert g["code"] in haystack, f"{g['id']}: {g['code']} 가 {g['mission_slug']} 행에 없음"


def test_corner_set_grid_produces_0322():
    guide = next(g for g in PUZZLE["guides"] if g["id"] == "corner-set-note-0322")
    grid = guide["data"]["grid"]
    assert grid["columns"] == ["scales", "trunk", "pocket_watch", "crossed_keys"]
    assert grid["rows"] == {
        "scales": [7, 0, 2, 9],
        "trunk": [7, 1, 2, 1],
        "pocket_watch": [4, 0, 3, 3],
        "crossed_keys": [0, 3, 8, 2],
    }
    digits = []
    for pair in guide["data"]["circled_pairs"]:
        col = grid["columns"].index(pair["column"])
        value = str(grid["rows"][pair["row"]][col])
        assert value == pair["digit"]
        digits.append(value)
    assert "".join(digits) == guide["code"] == guide["data"]["answer"] == "0322"
    # 회중시계 상징이 실제로 등장하는지
    assert any(p["row"] == "pocket_watch" or p["column"] == "pocket_watch" for p in guide["data"]["circled_pairs"])
    assert "회중시계" in guide["title"] or "회중시계" in guide["aliases"]


def test_number_note_2026_rule_matches_examples():
    guide = next(g for g in PUZZLE["guides"] if g["id"] == "number-note-2026")
    for ex in guide["data"]["examples"]:
        a, b = (int(x) for x in ex["expr"].replace("∞", " ").split())
        assert a + b == ex["sum"] and abs(a - b) == ex["diff"]
        assert f"{ex['sum']}{ex['diff']}" == ex["result"]
    assert guide["data"]["examples"][-1]["result"] == guide["code"] == "2026"


def test_pocket_watch_mirror_is_calculator_only_and_matches_hub_js():
    guide = next(g for g in PUZZLE["guides"] if g["id"] == "pocket-watch-mirror")
    assert guide["verification"] == "calculator_only"
    assert guide["code"] is None and guide["mission_slug"] is None
    assert "확인하지 못했습니다" in guide["limitations"] and "정답" in guide["limitations"]
    assert [e for e in guide["data"]["examples"] if e["mirror"] == "3:20"][0]["real"] == "08:40"

    hub = HUB_HTML.read_text(encoding="utf-8")
    assert "function calcWatch(" in hub
    assert "(720 - ((h % 12) * 60 + m)) % 720" in hub

    def mirror(h: int, m: int) -> str:
        total = (720 - ((h % 12) * 60 + m)) % 720
        mh = total // 60 or 12
        return f"{mh:02d}:{total % 60:02d}"

    assert mirror(3, 20) == "08:40"
    assert mirror(8, 40) == "03:20"
    assert mirror(9, 0) == "03:00"
    assert mirror(12, 0) == "12:00"
    for ex in guide["data"]["examples"]:
        h, m = (int(x) for x in ex["mirror"].split(":"))
        assert mirror(h, m) == ex["real"]


def test_verified_guides_cover_lock_and_clock_puzzles():
    by_id = {g["id"]: g for g in PUZZLE["guides"]}
    assert by_id["corner-set-note-0322"]["mission_slug"] == "lockbox-south-church"
    assert by_id["stopped-clock-1030"]["mission_slug"] == "lockbox-central-toroid"
    assert by_id["mirror-writing-3652"]["code"] == "3652"
    assert by_id["round-hall-mirror-5438"]["code"] == "5438"
    assert by_id["number-note-2026"]["code"] == "2026"
    types = {g["puzzle_type"] for g in PUZZLE["guides"]}
    assert {"symbol-grid", "clock", "mirror-writing", "arithmetic", "mirror-clock"} <= types


# --------------------------------------------------------------------------- 7. 별칭 확장
def test_alias_expansion_totals_and_bounds():
    lengths = [len(r["aliases"]) for r in ROWS]
    assert sum(lengths) == 740  # 196-A(#351): 620 + 120 aliases
    assert [min(lengths), max(lengths)] == [5, 33]


def test_alias_expansion_grounded_entries():
    expected = {
        "constabulary-safe": ["black and white", "superintendent rex"],
        "the-peak-airship": ["a fall from the peak", "여왕 아고리아", "퓨리스트", "purist"],
        "case-file-clues": ["old nightmares", "detective's office", "tactical assault"],
        "assistant-red-rose": ["first day on the job", "mystery of the stolen silver"],
        "the-dead-scene": ["walking into the rain", "그림 기자", "grimm"],
        "all-becomes-clear": ["identifying john doe", "corner clinic", "light tube"],
        "resurrection-mystery": ["curious deduction", "the resurrection mystery", "증거판", "부활 미스터리"],
        "boss-vita-et-mors": ["삶과 죽음", "퓨리스트 보스", "스턴 게이지 4000"],
        "boss-rex": ["감독관", "흑과 백의 천칭", "전격 40%", "스턴 8000"],
        "act1-the-return": ["post-golden age", "memoir bar", "coronation"],
        "lockbox-south-church": ["회중시계", "문양이 그려진 종이", "구석에 떨어진 종이", "pattern-sketched note", "corner-set note"],
        "lockbox-central-toroid": ["멈춘 시계", "벽시계", "stopped clock", "time stopped", "1030 금고"],
        "puzzle-types": ["미니 에니그마", "mini enigma", "challenger's lockbox", "silver-kinesis"],
        "lockpick-quality": ["자물쇠 따기", "락픽", "락픽 훅", "텐션 렌치", "lockpick"],
    }
    for slug, aliases in expected.items():
        current = BY_SLUG[slug]["aliases"]
        for alias in aliases:
            assert alias in current, f"{slug}: {alias!r} 없음"
        assert len({a.strip().lower() for a in current}) == len(current), f"{slug}: 별칭 중복"


def test_alias_expansion_does_not_remove_existing_aliases():
    # 115-A 가 넣은 초반 별칭 표본이 그대로 남아 있어야 한다(가산만).
    assert "콘스타블러리" in BY_SLUG["constabulary-safe"]["aliases"]
    assert "에버모어 비행선" in BY_SLUG["the-peak-airship"]["aliases"]
    assert "다른 사람들이 당신의 죽음을 믿게 하려고" in BY_SLUG["all-becomes-clear"]["aliases"]
    assert len(ROWS) == 52


# --------------------------------------------------------------------------- 8. ANANTA 공식 출처 점검
def _walk_urls(node, out: list[tuple[str, str]], prefix: str = "") -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            _walk_urls(v, out, f"{prefix}.{k}" if prefix else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk_urls(v, out, f"{prefix}.{i}")
    elif isinstance(node, str) and node.startswith(("http://", "https://")):
        out.append((prefix, node))


def test_ananta_game_data_files_exist_at_games_path():
    # 지시서의 data/game-data/ananta/ 는 없고 실제 자료는 data/games/ananta/ 에 있다(문서에 명시).
    assert ANANTA_DIR.is_dir()
    assert not (ROOT / "data" / "game-data" / "ananta").exists()
    for name in ("game_meta.json", "locations.json", "characters.json", "home.json", "updates.json"):
        assert (ANANTA_DIR / name).is_file()


def test_ananta_games_data_urls_all_valid():
    invalid: list[tuple[str, str, str]] = []
    total_refs = 0
    unique = set()
    for path in sorted(ANANTA_DIR.glob("*.json")):
        if path.name == "i18n.json" or path.name.endswith("_sample.json"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        refs: list[tuple[str, str]] = []
        _walk_urls(data, refs)
        total_refs += len(refs)
        for pointer, url in refs:
            unique.add(url)
            if not mir.is_valid_http_url(url):
                invalid.append((path.name, pointer, url))
    # 244-A: ananta 허브 사전예약 동기화(공식 카운터 URL·history·editorial 소식)로 참조 57 (고유 21은 그대로)
    assert total_refs == 57
    assert len(unique) == 21
    # 130-B 수정: Steam 뉴스 API 의 외부 게시물 URL(공백·키릴 문자)을 퍼센트 인코딩해 저장 → 잘못된 URL 0.
    assert invalid == [], invalid
    updates = json.loads((ANANTA_DIR / "updates.json").read_text(encoding="utf-8"))
    url = updates["items"][0]["url"]
    assert url.startswith("https://steamstore-a.akamaihd.net/news/externalpost/")
    assert " " not in url and "%20" in url and "%D0" in url


def test_ananta_official_links_types_and_hosts():
    meta = json.loads((ANANTA_DIR / "game_meta.json").read_text(encoding="utf-8"))
    links = meta["official_links"]
    by_type = {link["type"]: link for link in links}
    assert set(by_type) == {"official_site", "steam", "press_release", "investor", "wikipedia"}
    for t in ("official_site", "steam", "press_release"):
        assert mir.is_official_source_url(by_type[t]["url"]), f"{t} 가 공식 호스트 규칙에 안 맞음"
    for t in ("investor", "wikipedia"):
        assert not mir.is_official_source_url(by_type[t]["url"]), f"{t} 는 공식 출처가 아니어야 함"
    # 게임_meta 의 공식 링크 밖에서 쓰이는 제휴/제3자 호스트는 공식 규칙에서 제외
    for host_url in (
        "https://ananta.evergamer.com/",
        "https://anantapedia.com/en/characters/ananta-characters/",
        "https://gamerstogether.cz/en/ananta-characters/",
        "https://www.pocketgamer.biz/ananta-sets-january-2027-launch-date-as-pre-registration-passes-17m/",
    ):
        assert not mir.is_official_source_url(host_url), host_url
    assert mir.OFFICIAL_SOURCE_HOSTS == ("www.anantagame.com", "store.steampowered.com", "prtimes.jp")
    assert mir.OFFICIAL_SOURCE_SUFFIXES == ("anantagame.com",)


def test_doc_contains_integrity_numbers_and_ananta_mapping():
    assert DOC_PATH.is_file(), DOC_PATH
    text = DOC_PATH.read_text(encoding="utf-8")
    for needle in (
        "missions_integrity_report.py",
        "error 0",
        "warning 0",
        "52",
        "620",
        "puzzle-guides.json",
        "corner-set-note-0322",
        "pocket-watch-mirror",
        "data/games/ananta/",
        "data/game-data/ananta/",
        "ananta-missions.schema.json",
        "https://www.anantagame.com/",
        "https://store.steampowered.com/app/4814120/",
        "https://prtimes.jp/main/html/rd/p/000000668.000071247.html",
        "ananta.evergamer.com",
        "items.0.url",
        "calculator_only",
    ):
        assert needle in text, f"문서에 {needle!r} 없음"
