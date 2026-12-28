"""190-A (189-A 통합) 산출물 검증.

190차 지시서는 189-A 산출물에 190a 명칭의 사본과 `docs/190a-live-infra-status.md`
(인프라 4종 체크리스트)를 함께 요구한다. 189-A 검증은 `tests/189a/` 가 맡고,
여기서는 190a 사본·인프라 문서·통합 표기만 확인한다.

실행: python3 -m pytest tests/190a/ -q
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"

PAIRS = [
    ("189a-silver-palace-sheets-seed.tsv", "190a-silver-palace-sheets-seed.tsv"),
    ("189a-silver-palace-freshness.md", "190a-silver-palace-freshness.md"),
    ("189a-coupon-dday-cleanup.md", "190a-coupon-dday-cleanup.md"),
    ("189a-data-trust-audit.md", "190a-data-trust-audit.md"),
    ("189a-silver-palace-sheets-seed-notes.md", "190a-silver-palace-sheets-seed-notes.md"),
]


def test_190a_files_exist():
    for _, b in PAIRS:
        assert (DOCS / b).is_file(), b
    assert (DOCS / "190a-live-infra-status.md").is_file()


def test_190a_tsv_is_identical_20_rows_13_cols():
    a = (DOCS / PAIRS[0][0]).read_bytes()
    b = (DOCS / PAIRS[0][1]).read_bytes()
    assert a == b
    with (DOCS / PAIRS[0][1]).open(encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh, delimiter="\t"))
    assert len(rows) == 21
    assert all(len(r) == 13 for r in rows)
    assert rows[0][0] == "status" and rows[0][-1] == "likes"


def test_190a_md_copies_match_189a_body():
    for a, b in PAIRS[1:]:
        body_a = (DOCS / a).read_text(encoding="utf-8")
        body_b = (DOCS / b).read_text(encoding="utf-8")
        assert "190-A 통합 사본" in body_b
        assert body_b.endswith(body_a)


def test_190a_infra_status_has_four_checklist_items_and_no_secret():
    doc = (DOCS / "190a-live-infra-status.md").read_text(encoding="utf-8")
    assert "①" in doc and "②" in doc and "③" in doc and "④" in doc
    for token in ("Vercel", "Supabase", "Google Sheets", "검색엔진"):
        assert token in doc
    assert "비밀값" in doc
    assert "eyJ" not in doc and "postgresql://" not in doc


def test_190a_infra_health_values_match_recorded_snapshot_if_present():
    """저장된 health 스냅샷이 없어도 문서의 핵심 값은 고정 검증."""
    doc = (DOCS / "190a-live-infra-status.md").read_text(encoding="utf-8")
    json_block_ok = (
        "ok: true" in doc and 'status: "degraded"' in doc
        and "supabase.configured: true" in doc
        and "analytics.storage_ready: true" in doc
        and "sheets.missions.configured: true" in doc
    )
    assert json_block_ok
