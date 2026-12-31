#!/usr/bin/env python3
"""140-A 회귀 테스트 — 정적 v1 최종 마감(스키마 통일 · LoL 기준일 · 배너 빌드 연동 · Next.js 이관 게이트).

    python3 -m pytest tests/140a/ -v
    python3 tests/140a/test_140a_static_v1_freeze_gate.py

검증 범위 (전부 오프라인 — 네트워크 요청 없음)
  1) 패키지 1 — 3허브 core-hub-meta v1.0 표준 필드(checked_at·sources[]·버전) 통일(D-1~D-12)
     · 실버 팰리스 patch-pipeline 등재 · LoL 가이드 game: "lol"
  2) 패키지 2 — LoL 증바람 기준일 2026-12-26 동기화(허브 JSON·본문·연쇄 참조·문서 스냅샷)
  3) 패키지 3 — home-alerts-banner.json 빌드 노출 + 누락/손상 빌드 가드(빈 배너 안전 폴백)
     · 실측 링크 감사 스냅샷(시너지 아이콘 21개 포함 · 깨진 링크 0)
  4) 패키지 4 — scripts/verify_nextjs_migration_ready.py 4개 영역 56개 검사 통과
  5) 문서 docs/140a-static-v1-freeze-data-gate.md 필수 항목
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_core_hub_links as ach  # noqa: E402
import build as builder  # noqa: E402
import patch_pipeline_check as ppc  # noqa: E402
import rls_policy_audit as rpa  # noqa: E402
import search_pii_guard as guard  # noqa: E402
import verify_nextjs_migration_ready as gate  # noqa: E402

TFT_META = ROOT / "data" / "tft" / "meta.json"
SP_DIR = ROOT / "data" / "game-data" / "silver-palace"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
LOL_GUIDE = ROOT / "data" / "guides" / "lol-aram-mayhem-augment-guide.json"
APPS = ROOT / "data" / "apps.json"
TOOL_PAGES = ROOT / "data" / "tool-pages.json"
PATCH_PIPELINE = ROOT / "data" / "patch-pipeline.json"
SCHEMA = ROOT / "data" / "schemas" / "core-hub-meta.schema.json"
BANNER_SRC = ROOT / "data" / "generated" / "home-alerts-banner.json"
AUDIT_REPORT = ROOT / "reports" / "134a-core-hub-link-audit.json"
DOC_140A = ROOT / "docs" / "140a-static-v1-freeze-data-gate.md"
DOC_099A = ROOT / "docs" / "099a-next-seo-data.md"
VERIFY_SCRIPT = ROOT / "scripts" / "verify_nextjs_migration_ready.py"

_CACHE: dict = {}


def _json(path: Path):
    key = str(path)
    if key not in _CACHE:
        _CACHE[key] = json.loads(path.read_text(encoding="utf-8"))
    return _CACHE[key]


def _lol_block() -> dict:
    return ach._extract_json_block(LOL_HUB.read_text(encoding="utf-8"), "lol-data")


# --------------------------------------------------------------------------- #
# 1. 패키지 1 — 스키마 통일 (D-1~D-12)
# --------------------------------------------------------------------------- #
def test_core_hub_meta_records_pass_schema():
    records = ach.normalize_core_hub_meta(ROOT)
    schema = _json(SCHEMA)
    for hub, rec in records.items():
        errors = ppc.validate_schema(rec, schema, schema)
        assert errors == [], f"{hub}: {errors}"
        assert rec["checked_at"] == rec["checked_at"].strip()
        urls = [s["url"] for s in rec["sources"]]
        assert len(urls) == len(set(urls)), f"{hub}: sources URL 중복"
    assert len(records["tft"]["sources"]) == 6
    assert len(records["silver-palace"]["sources"]) >= 15
    assert len(records["lol"]["sources"]) == 6
    # TFT 표준 레코드에 tft-trait base(시너지 아이콘 21종)가 포함된다
    assert any(s["url"].endswith("/img/tft-trait/") for s in records["tft"]["sources"])
    # 실버 레코드 notes 에 섹션별 확인일이 남는다
    assert "sections" not in records["silver-palace"]
    assert "2026-12-16" in records["silver-palace"].get("notes", "")
    assert "2026-12-26" in records["silver-palace"].get("notes", "")


def test_tft_meta_standard_fields():
    meta = _json(TFT_META)
    assert meta["schema_version"] == "1.0"
    # 240-A: 고정 날짜 대신 3자 일치(허브 meta ↔ patch-pipeline ↔ apps) + 형식 검증
    assert meta["checked_at"] == meta["meta_checked"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", meta["checked_at"]) and meta["checked_at"] >= "2026-12-15"
    # 246-A: data/tft/meta.json 은 3시간 라이브 갱신된다 — patch-pipeline(패치 일정 마지막 확인일) · apps(허브 반영일)는
    #   마지막 반영 시점이라 meta_checked 가 그보다 앞서면 안 되고(>=), 패치 버전은 같아야 한다.
    pipe_tft = _json(PATCH_PIPELINE)["games"]["tft"]
    assert meta["checked_at"] >= pipe_tft["checked_at"]
    assert meta["checked_at"] >= str(_json(APPS)["apps"]["tft"]["updated"])[:10]
    assert meta["patch_version"] == pipe_tft["version"]
    assert "updated_at_kst" not in meta  # D-2: 표시 문자열은 파생
    assert re.match(r"^\d{4}-\d{2}-\d{2}T", meta["updated_at"])
    sources = meta["sources"]
    assert isinstance(sources, list) and len(sources) == 6
    urls = [s["url"] for s in sources]
    assert len(urls) == len(set(urls))
    assert meta["opgg"]["url"] in urls
    for key in ("champion_base", "tft_champion_base", "tft_item_base", "tft_trait_base"):
        assert meta["ddragon"][key] in urls
    assert any(u.endswith("teamfight-tactics-patch-19-2/") for u in urls)
    from urllib.parse import urlsplit
    for s in sources:
        assert urlsplit(s["url"]).scheme in ("http", "https")
        assert s["kind"] in schema_kinds()


def schema_kinds() -> set[str]:
    return set(_json(SCHEMA)["$defs"]["source"]["properties"]["kind"]["enum"])


def test_silver_palace_standard_fields():
    meta = _json(SP_DIR / "meta.json")
    assert meta["schema"] == 1 and meta["schema_version"] == "1.0"   # D-3 (숫자 schema 는 로더 호환)
    assert meta["game_version"] == meta["patch_version"] == "1.0"     # D-8
    assert meta["name"]["zh-Hant"] == "白銀之城"                     # D-11
    assert isinstance(meta["sources"], list) and len(meta["sources"]) >= 2   # D-4
    # 240-A: 고정 날짜 대신 3자 일치(허브 meta ↔ patch-pipeline ↔ apps) + 형식 검증
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", meta["checked_at"]) and meta["checked_at"] >= "2026-12-15"
    assert meta["checked_at"] == _json(PATCH_PIPELINE)["games"]["silver-palace"]["checked_at"]
    assert meta["checked_at"] == _json(APPS)["apps"]["silver-palace"]["updated"]
    sc = meta["sections_checked_at"]                                   # D-6
    assert sc["missions"] == "2026-12-15" and sc["missions_gate_bosses"] == "2026-12-16"
    assert sc["puzzle_guides"] == "2026-12-26"

    attrs = _json(SP_DIR / "attributes.json")
    assert attrs["checked_at"] == "2026-12-15"
    facts = _json(SP_DIR / "facts.json")
    assert facts["checked_at"] == "2026-12-15" and facts["sources"]
    missions = _json(SP_DIR / "missions.json")
    assert missions["checked_at"] == missions["verified_at"] == "2026-12-15"
    row_urls = []
    for row in missions["rows"]:
        u = row.get("source_url")
        if u and u not in row_urls:
            row_urls.append(u)
    assert missions["sources"] == row_urls and len(missions["sources"]) == 22
    puzzle = _json(SP_DIR / "puzzle-guides.json")
    assert puzzle["checked_at"] == puzzle["verified_at"] == "2026-12-26"
    assert puzzle["schema_version"] == "1.0.0"


def test_silver_palace_registered_in_patch_pipeline():
    games = _json(PATCH_PIPELINE)["games"]
    assert set(games) == {"lol", "tft", "arc-raiders", "silver-palace"}
    sp = games["silver-palace"]
    assert sp["version"] == "1.0"
    assert sp["checked_at"] == _json(SP_DIR / "meta.json")["checked_at"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", sp["checked_at"]) and sp["checked_at"] >= "2026-12-15"
    assert sp["source_url"] == "https://silverpalace.elementagames.com/ko-kr/news"
    assert sp["next_patch_at"] is None and sp.get("next_patch_note")
    assert sp["stale_after_days"] == 14

    # 240-A: 기준 시각을 고정 날짜 대신 게임 checked_at 최법값에서 파생(상대 날짜)
    latest = max(g["checked_at"] for g in games.values())
    rep = ppc.check(ROOT, ppc.parse_as_of(latest + " 12:00"))
    assert rep["summary"] == {"errors": 0, "warnings": 0, "info": 5}
    assert rep["games"]["silver-palace"]["version"] == "1.0"
    assert rep["games"]["silver-palace"]["hub_version"] == "1.0"
    assert rep["games"]["silver-palace"]["checked_age_days"] == (date.fromisoformat(latest) - date.fromisoformat(sp["checked_at"])).days
    assert rep["games"]["silver-palace"]["stale"] is False
    assert rep["games"]["silver-palace"]["next_patch_unpublished"] is True


def test_lol_guide_game_is_lol():
    guide = _json(LOL_GUIDE)
    assert guide["game"] == "lol"
    # build.py Guide 가 EXTRA_APPS slug("lol")를 허용하고, 표시 라벨 헬퍼가 안전하다
    src = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    assert "self.game not in EXTRA_APPS" in src
    assert "def guide_game_label" in src


# --------------------------------------------------------------------------- #
# 2. 패키지 2 — LoL 증바람 기준일 최신화 (2026-12-15 → 2026-12-26)
# --------------------------------------------------------------------------- #
def test_lol_date_synced_across_hub_and_references():
    lol = _lol_block()
    dc = lol["dataChecked"]
    assert dc["date"] == "2026-12-26"
    assert dc["checked_at"] == "2026-12-26"          # D-1 표준 별칭
    assert dc["patch"] == dc["patch_version"] == "26.24"   # D-8 표준 별칭
    assert lol["version"] == "16.24.1"

    assert _json(APPS)["apps"]["lol"]["updated"] == "2026-12-26"
    tp = _json(TOOL_PAGES)
    assert tp["updated_at"] == "2026-12-26"
    lol_tool = next(t for t in tp["tools"] if t["id"] == "lol-aram-augment-tier")
    assert lol_tool["updated"] == "2026-12-26"
    assert _json(PATCH_PIPELINE)["games"]["lol"]["checked_at"] == "2026-12-26"

    html = LOL_HUB.read_text(encoding="utf-8")
    assert "KR · 2026-12-26 확인" in html
    assert "데이터 확인 <b>2026-12-26</b>" in html
    assert "KR · 2026-12-15 확인" not in html
    assert "데이터 확인 <b>2026-12-15</b>" not in html
    assert "META.checked_at || META.date || '2026-12-26'" in html
    # LCK 순위 스냅샷은 별도 날짜(12-15) 그대로 남는다
    assert "플레이오프 6팀 · 확인 2026-12-15" in html

    doc099 = DOC_099A.read_text(encoding="utf-8")
    assert '"hub_checked": "2026-12-26"' in doc099
    assert '"hub_checked": "2026-12-15"' not in doc099


def test_lol_hub_json_parses_and_date_text_is_consistent():
    lol = _lol_block()
    assert len(lol["augments"]) == 83 and len(lol["champs"]) == 24
    html = LOL_HUB.read_text(encoding="utf-8")
    # dataChecked.date 와 같은 날짜를 쓰는 표시 문구는 모두 12-26 (2026-12-15 QA 주석·LCK 스냅샷 제외)
    visible_old = [m.start() for m in re.finditer("2026-12-15", html)]
    for pos in visible_old:
        ctx = html[max(0, pos - 120):pos + 60]
        assert ("QA 반영" in ctx or "2차 QA" in ctx or "플레이오프 6팀" in ctx
                or "데이터 기준일</b> 2026-12-15" in ctx or "스냅샷 · 공식 순위" in ctx), ctx


# --------------------------------------------------------------------------- #
# 3. 패키지 3 — 배너 빌드 연동 & 링크 감사 스냅샷
# --------------------------------------------------------------------------- #
def test_committed_banner_payload_valid_and_has_lol_recent():
    payload = _json(BANNER_SRC)
    assert builder.validate_home_alerts_banner(payload) is None
    assert payload["kind"] == "nexa-home-alerts-banner"
    assert len(payload["banners"]) == 7
    assert payload["summary"]["updates_recent"] == 3
    recent = {e["game"] for e in payload["sections"]["updates_recent"]}
    assert recent == {"lol", "tft", "wuwa"}
    assert "update-recent:lol:2026-12-26" in {b["id"] for b in payload["banners"]}


def _fake_site():
    site = object.__new__(builder.Site)
    site.warnings = []
    site.build_date = "2026-12-26"
    return site


def test_build_generated_data_copies_valid_bytes(tmp_path, monkeypatch):
    (tmp_path / "data" / "generated").mkdir(parents=True)
    (tmp_path / "data" / "generated" / "home-alerts-banner.json").write_bytes(BANNER_SRC.read_bytes())
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    monkeypatch.setattr(builder, "DIST", tmp_path / "dist")
    site = _fake_site()

    assert site.build_generated_data() == 1
    out = tmp_path / "dist" / "data" / "generated" / "home-alerts-banner.json"
    assert out.is_file()
    assert out.read_bytes() == BANNER_SRC.read_bytes()   # 바이트 그대로(135-A 스냅샷 불변)
    assert site.warnings == []


def test_build_generated_data_missing_uses_empty_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    monkeypatch.setattr(builder, "DIST", tmp_path / "dist")
    site = _fake_site()

    assert site.build_generated_data() == 1
    assert len(site.warnings) == 1 and "home-alerts-banner.json" in site.warnings[0]
    out = json.loads((tmp_path / "dist" / "data" / "generated" / "home-alerts-banner.json").read_text(encoding="utf-8"))
    assert out["kind"] == "nexa-home-alerts-banner"
    assert out["status"] == "fallback-empty"
    assert out["banners"] == []
    assert out["fallback"]["reason"]
    assert builder.validate_home_alerts_banner(out) is None
    assert set(out["sections"]) == {
        "coupons_expiring", "coupons_unverified_expiring", "coupons_expired",
        "patch_upcoming", "patch_overdue", "updates_recent",
    }


@pytest.mark.parametrize("content, reason_part", [
    ("{not json", "파싱"),
    (json.dumps({"kind": "other", "banners": [], "sections": {}}), "kind"),
    (json.dumps({"kind": "nexa-home-alerts-banner", "sections": {}}), "banners"),
    (json.dumps({"kind": "nexa-home-alerts-banner", "banners": [{"title": "no id"}], "sections": {}}), "banners[0]"),
    (json.dumps([1, 2, 3]), "객체"),
])
def test_build_generated_data_corrupt_uses_empty_fallback(tmp_path, monkeypatch, content, reason_part):
    gen = tmp_path / "data" / "generated"
    gen.mkdir(parents=True)
    (gen / "home-alerts-banner.json").write_text(content, encoding="utf-8")
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    monkeypatch.setattr(builder, "DIST", tmp_path / "dist")
    site = _fake_site()

    site.build_generated_data()
    assert len(site.warnings) == 1 and reason_part in site.warnings[0]
    out = json.loads((tmp_path / "dist" / "data" / "generated" / "home-alerts-banner.json").read_text(encoding="utf-8"))
    assert out["status"] == "fallback-empty" and out["banners"] == []
    assert builder.validate_home_alerts_banner(out) is None


def test_build_output_exposed_when_dist_exists():
    dist_banner = ROOT / "dist" / "data" / "generated" / "home-alerts-banner.json"
    if not (ROOT / "dist").exists():
        pytest.skip("dist/ 없음 — build.py --clean 후 검사")
    assert dist_banner.is_file()
    assert dist_banner.read_bytes() == BANNER_SRC.read_bytes()
    assert "def check_generated_data" in (ROOT / "scripts" / "check_build.py").read_text(encoding="utf-8")
    assert "build_generated_data" in (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")


def test_link_audit_report_snapshot_has_zero_broken_and_synergy_icons():
    report = _json(AUDIT_REPORT)
    s = report["summary"]
    assert s["broken_total"] == 0 and s["broken"] == 0
    assert s["server_error"] == 0 and s["timeout"] == 0 and s["invalid_url"] == 0
    assert s["total_unique_urls"] == len(report["results"]) == 472
    assert s["ok"] == 457 and s["redirect"] == 1 and s["bot_blocked"] == 6 and s["prefix_dir_denied"] == 8

    # PR #248 공식 시너지 아이콘 21 URL 전부 리포트에 포함·200 OK
    tft = _json(TFT_META)
    icons = [v["icon_url"] for v in tft["traits_meta"].values() if v.get("icon_url")]
    assert len(icons) == 21
    by = {r["url"]: r for r in report["results"]}
    for url in icons:
        assert url in by, url
        assert by[url]["category"] == "ok" and by[url]["status"] == 200, (url, by[url]["category"])
    assert any(r["url"].endswith("/img/tft-trait/") and r["category"] == "prefix_dir_denied" for r in report["results"])


# --------------------------------------------------------------------------- #
# 4. 패키지 4 — Next.js 이관 사전 게이트
# --------------------------------------------------------------------------- #
def test_verify_gate_all_checks_pass():
    g = gate.run_all()
    assert g.ok is True, g.failures()
    assert [s["key"] for s in g.sections] == ["sheets", "rls", "research_rate_14d", "pii"]
    total = sum(len(s["checks"]) for s in g.sections)
    assert total == 56 and g.failures() == []


def test_verify_gate_cli_json_and_exit_code():
    proc = subprocess.run([sys.executable, str(VERIFY_SCRIPT), "--json"],
                          capture_output=True, text=True, cwd=str(ROOT), timeout=60)
    assert proc.returncode == 0, proc.stderr[-500:]
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True and payload["task"] == "140-A"
    assert payload["counts"] == {
        "sheets": {"total": 14, "passed": 14},
        "rls": {"total": 17, "passed": 17},
        "research_rate_14d": {"total": 16, "passed": 16},
        "pii": {"total": 9, "passed": 9},
    }
    text = subprocess.run([sys.executable, str(VERIFY_SCRIPT)], capture_output=True, text=True, cwd=str(ROOT), timeout=60)
    assert text.returncode == 0 and "READY(GO)" in text.stdout and "56/56" in text.stdout


def test_verify_gate_pii_variants_are_real_and_blocked():
    assert len(gate.PII_VARIANTS) >= 30
    for text, kind in gate.PII_VARIANTS:
        kinds = guard.pii_kinds(text)
        assert kinds, text
        assert guard.sanitize_query(text) is None, text
        assert kind in kinds or (kind == "phone" and any(k.startswith("phone") for k in kinds)), (text, kinds)
    for text in gate.PII_NORMAL_QUERIES:
        assert guard.sanitize_query(text) == text and not guard.contains_pii(text), text


def test_verify_gate_rls_audit_matches_schema_sql():
    audit = rpa.audit_schema((ROOT / "supabase" / "schema.sql").read_text(encoding="utf-8"))
    assert audit["ok"] is True
    assert {"search_events", "page_events"} <= set(audit["tables"])
    for t in ("search_events", "page_events"):
        for role in ("anon", "authenticated"):
            assert audit["matrix"][t][role] == {"select": False, "insert": False, "update": False, "delete": False}
        assert audit["matrix"][t]["service_role"]["insert"] is True


# --------------------------------------------------------------------------- #
# 5. 문서
# --------------------------------------------------------------------------- #
def test_doc_has_required_sections_and_facts():
    assert DOC_140A.is_file()
    text = DOC_140A.read_text(encoding="utf-8")
    for needle in (
        "140-A", "D-1", "D-12", "core-hub-meta v1.0",
        "data/patch-pipeline.json", "silver-palace", "game: \"lol\"",
        "2026-12-26", "verify_nextjs_migration_ready.py",
        "home-alerts-banner.json", "dist/data/generated/home-alerts-banner.json",
        "빈 배너", "build_generated_data",
        "472", "457", "깨진 링크 0", "21/21",
        "56/56", "READY(GO)",
        "PR #252", "PR #253", "dist/**",
    ):
        assert needle in text, f"문서에 '{needle}' 누락"
