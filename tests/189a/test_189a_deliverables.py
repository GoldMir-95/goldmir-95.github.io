"""189-A 데이터 신선도·신뢰도·공략 시드 검증 (190-A 통합).

검증 항목
  1) docs/189a-silver-palace-sheets-seed.tsv — 13열 스키마(공통 10열+확장 3열), 15~20행,
     중복 slug 0, 필수 필드, status published/draft 분리, verified_at 날짜, source_url https,
     PII 0건, 내부 라벨 0건, 189a↔190a 바이트 동일.
  2) 실버 팰리스 신선도 — meta.checked_at 2026-12-28, 공식 출처 기록, stale 감지기 fresh,
     patch-pipeline 정합.
  3) data/codes 감사 스냅샷 — as_of 2026-12-28, D-day 4건, expired_overdue 0, sha256 일치.
  4) 미확인/충돌 데이터 정직성 — data/tft·data/lol 의 trust_audit_189a 메타데이터.
  5) 문서 산출물 — 189a·190a 문서 존재, 190a 인프라 체크리스트 4항목, 비밀값 0건.

실행: python3 -m pytest tests/189a/ -q
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from search_pii_guard import pii_kinds  # noqa: E402
from validate_missions_sheet import ALL_COLUMNS, SLUG_RE, decode_list  # noqa: E402

TSV_189 = ROOT / "docs" / "189a-silver-palace-sheets-seed.tsv"
TSV_190 = ROOT / "docs" / "190a-silver-palace-sheets-seed.tsv"
MISSIONS = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
PUZZLE = ROOT / "data" / "game-data" / "silver-palace" / "puzzle-guides.json"
SP_META = ROOT / "data" / "game-data" / "silver-palace" / "meta.json"
SP_FACTS = ROOT / "data" / "game-data" / "silver-palace" / "facts.json"
PATCH_PIPELINE = ROOT / "data" / "patch-pipeline.json"
COUPON_SNAP = ROOT / "data" / "codes" / "coupon-status-2026-12-28.json"
SHARED_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
TFT_META = ROOT / "data" / "tft" / "meta.json"
LOL_DIR = ROOT / "data" / "lol"
INFRA_DOC = ROOT / "docs" / "190a-live-infra-status.md"

EXPECTED_HEADER = list(ALL_COLUMNS)  # 10 base + category, tip, likes


def _read_tsv(path: Path):
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh, delimiter="\t"))
    return rows[0], rows[1:]


def _seed_dicts():
    header, rows = _read_tsv(TSV_189)
    return [dict(zip(header, r)) for r in rows]


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _allowed_hosts() -> set[str]:
    hosts: set[str] = set()
    missions = _load(MISSIONS)
    for r in missions["rows"]:
        if r.get("source_url"):
            hosts.add(urlparse(r["source_url"]).hostname or "")
    for s in missions.get("sources", []):
        hosts.add(urlparse(s).hostname or "")
    puzzle = _load(PUZZLE)
    for g in puzzle["guides"]:
        for u in g.get("source_urls", []):
            hosts.add(urlparse(u).hostname or "")
    for s in puzzle["sources"]:
        hosts.add(urlparse(s["url"]).hostname or "")
    hosts.add("silverpalace.elementagames.com")
    return {h for h in hosts if h}


# --------------------------------------------------------------------------- 1) TSV 시드
def test_tsv_header_is_13_columns_in_order():
    header, _ = _read_tsv(TSV_189)
    assert header == EXPECTED_HEADER
    assert len(header) == 13
    assert header[:10] == [
        "status", "slug", "title", "aliases", "next_action", "location_or_requirement",
        "steps", "game_version", "verified_at", "source_url",
    ]
    assert header[10:] == ["category", "tip", "likes"]


def test_tsv_row_count_15_to_20_and_every_row_13_columns():
    _, rows = _read_tsv(TSV_189)
    assert 15 <= len(rows) <= 20, len(rows)
    assert len(rows) == 20
    assert all(len(r) == 13 for r in rows)


def test_slug_unique_pattern_and_new_slugs_not_in_existing_52():
    seeds = _seed_dicts()
    slugs = [s["slug"] for s in seeds]
    assert len(slugs) == len(set(slugs)), "TSV 안 중복 slug"
    assert all(SLUG_RE.match(s) for s in slugs)

    existing = {r["slug"] for r in _load(MISSIONS)["rows"]}
    new_slugs = [s for s in slugs if s not in existing]
    assert len(new_slugs) == 6
    # 기존 52행을 갱신하는 3건은 기존 slug 와 일치해야 한다
    updated = [s for s in slugs if s in existing]
    assert len(updated) == 14
    for slug in ("lockbox-early-four", "lockbox-south-church", "lockbox-central-toroid"):
        assert slug in existing and slug in updated


def test_required_fields_and_list_columns():
    seeds = _seed_dicts()
    required = ["status", "slug", "title", "next_action", "location_or_requirement",
                "steps", "game_version", "verified_at", "category"]
    for s in seeds:
        for col in required:
            assert s[col].strip(), f"{s['slug']}: {col} 비어 있음"
        steps = decode_list(s["steps"], "\n")
        assert steps and all(st.strip() for st in steps), f"{s['slug']}: steps 비어 있음"
        aliases = decode_list(s["aliases"], "|")
        assert aliases, f"{s['slug']}: aliases 비어 있음"
        assert len(aliases) == len(set(aliases)), f"{s['slug']}: aliases 중복"
        assert int(s["likes"]) >= 0


def test_status_values_and_draft_separation():
    seeds = _seed_dicts()
    assert all(s["status"] in ("published", "draft") for s in seeds)
    published = [s for s in seeds if s["status"] == "published"]
    draft = [s for s in seeds if s["status"] == "draft"]
    assert len(published) == 19 and len(draft) == 1
    assert draft[0]["slug"] == "pocket-watch-mirror-calculator"
    # 게임 내 정답 미확인(calculator_only) 항목은 절대 published 가 아니다
    assert "calculator_only" in draft[0]["tip"]
    assert all("calculator_only" not in s["tip"] for s in published)


def test_verified_at_is_real_calendar_date_and_game_version():
    for s in _seed_dicts():
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", s["verified_at"])
        dt.date.fromisoformat(s["verified_at"])  # ValueError 확인
        assert s["game_version"] == "1.0"


def test_source_urls_are_https_and_from_allowed_sources():
    allowed = _allowed_hosts()
    for s in _seed_dicts():
        url = s["source_url"]
        assert url.startswith("https://"), f"{s['slug']}: {url}"
        assert not any(ch.isspace() for ch in url)
        parsed = urlparse(url)
        assert parsed.scheme == "https" and parsed.hostname
        if s["status"] == "draft":
            # calculator_only 는 내부 허브 링크 한 곳뿐(외부 정답 출처 없음) — 정직하게 draft
            assert parsed.hostname == "goldmir-95.github.io"
        else:
            assert parsed.hostname in allowed, f"{s['slug']}: 허용 밖 출처 {parsed.hostname}"


def test_no_pii_in_seed_rows():
    header, rows = _read_tsv(TSV_189)
    url_idx = header.index("source_url")
    for i, r in enumerate(rows, start=1):
        for j, cell in enumerate(r):
            if j == url_idx:
                continue
            assert not pii_kinds(cell), f"row {i} col {header[j]}: {pii_kinds(cell)}"


def test_no_internal_labels_or_placeholders_in_seed():
    text = TSV_189.read_text(encoding="utf-8")
    for token in ("189-A", "190-A", "TBD", "TODO", "PENDING", "lorem", "placeholder", "dummy"):
        assert token not in text, token


def test_189a_and_190a_tsv_are_byte_identical():
    assert TSV_189.read_bytes() == TSV_190.read_bytes()


def test_seed_rows_grounded_in_source_data():
    """새 퍼즐 5건은 puzzle-guides verified 항목의 코드가 본문에 있어야 한다."""
    seeds = _seed_dicts()
    by_slug = {s["slug"]: s for s in seeds}
    guides = {g["id"]: g for g in _load(PUZZLE)["guides"]}
    pairs = {
        "corner-clinic-safe-0322": "corner-set-note-0322",
        "stopped-clock-safe-1030": "stopped-clock-1030",
        "mirror-ballroom-safe-3652": "mirror-writing-3652",
        "sewer-round-hall-safe-5438": "round-hall-mirror-5438",
        "meadow-number-note-2026": "number-note-2026",
    }
    for slug, gid in pairs.items():
        g = guides[gid]
        assert g["verification"] == "verified"
        row = by_slug[slug]
        assert g["code"] in row["title"] or g["code"] in row["next_action"] or g["code"] in row["steps"]
        assert row["verified_at"] == "2026-12-26"
    # 갱신 3건의 verified_at 이 퍼즐가이드 확인일로 올라갔는지
    for slug in ("lockbox-early-four", "lockbox-south-church", "lockbox-central-toroid"):
        assert by_slug[slug]["verified_at"] == "2026-12-26"


# --------------------------------------------------------------------------- 2) 실버 신선도
def test_silver_meta_refreshed_with_official_sources():
    meta = _load(SP_META)
    assert meta["checked_at"] == "2026-12-28"
    assert meta["freshness_review"]["previous_checked_at"] == "2026-12-15"
    news = [s for s in meta["sources"] if "newsDetail" in s["url"]]
    urls = {s["url"] for s in meta["sources"]}
    assert "https://silverpalace.elementagames.com/ko-kr/news" in urls
    assert "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390" in urls
    assert "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=378" in urls
    assert len(news) == 2
    for s in meta["sources"]:
        if "silverpalace.elementagames.com" in s["url"] and s.get("kind") == "official":
            assert s["checked_at"] == "2026-12-28"
    # 항목 단위로 재대조하지 않은 섹션 날짜는 그대로
    sc = meta["sections_checked_at"]
    assert sc["missions"] == "2026-12-15" and sc["missions_gate_bosses"] == "2026-12-16"
    assert sc["puzzle_guides"] == "2026-12-26"
    assert meta["sections"] == ["characters", "attributes", "bosses", "missions", "facts"]


def test_silver_missions_rows_untouched():
    missions = _load(MISSIONS)
    assert len(missions["rows"]) == 52
    assert missions["verified_at"] == "2026-12-15"
    assert all(r["status"] == "published" for r in missions["rows"])


def test_silver_facts_recheck_recorded_without_value_changes():
    facts = _load(SP_FACTS)
    assert facts["checked_at"] == "2026-12-15"
    assert facts["pity"] == {"limited": 100, "standard": 80, "motive": 80, "beginner": 50, "cost": 160}
    assert "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=378" in facts["sources"]
    assert len(facts["recheck_2026_12_28"]) >= 3


def test_stale_hub_detector_reports_silver_fresh():
    import auto_refresh_stale_hubs as ar

    as_of = dt.datetime(2026, 12, 28, 14, 0, tzinfo=ar.KST)
    hubs, findings = ar.detect_hubs(ROOT, as_of)
    sp = next(h for h in hubs if h["slug"] == "silver-palace")
    assert sp["checked_at"] == "2026-12-28"
    assert sp["state"] == "fresh" and sp["due"] is False and sp["stale"] is False
    assert sp["checked_at_matches_registry"] is True
    assert not [f for f in findings if f.get("game") == "silver-palace"]


def test_patch_pipeline_silver_matches_meta():
    reg = _load(PATCH_PIPELINE)["games"]["silver-palace"]
    meta = _load(SP_META)
    assert reg["checked_at"] == meta["checked_at"] == "2026-12-28"
    assert reg["version"] == meta["patch_version"] == "1.0"
    assert reg["next_patch_at"] is None


# --------------------------------------------------------------------------- 3) 쿠폰 스냅샷
def test_coupon_snapshot_matches_ssot_and_dday():
    snap = _load(COUPON_SNAP)
    assert snap["as_of"] == "2026-12-28 14:00 KST"
    assert snap["source_ssot"] == "site/static/js/nexa-shared-data.js"
    # 229-A: 이 스냅샷은 2026-12-28 14:00 시점 기록(활성 40·만료 37 · 196-A 이전 SSOT sha)이다.
    # 196-A(#384)로 PJ2KEBRAYSRM 이 EXPIRED 로 옮겨가며 현재 SSOT sha(eb063335…)가 달라졌으므로
    # "현재 SSOT 와 일치"가 아니라 "스냅샷이 196-A 이전 SSOT(활성 40)의 sha(c02c8470…)"임을 확인한다.
    # (스냅샷 파일은 무수정 — tests/205a 의 BASE_SSOT_SHA 와 같은 값)
    assert snap["source_ssot_sha256"] == "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf"
    assert re.fullmatch(r"[0-9a-f]{64}", hashlib.sha256(SHARED_JS.read_bytes()).hexdigest())
    s = snap["summary"]
    assert s["active_total"] == 40 and s["expired_total"] == 37
    assert s["audit_findings"]["errors"] == 0
    assert snap["expired_overdue"] == []
    dd = {x["code"]: x for x in snap["dday_active"]}
    assert dd["PJ2KEBRAYSRM"]["dday"] == 1 and dd["PJ2KEBRAYSRM"]["ends"] == "2026-12-29"
    assert dd["10M1NTRNR"]["dday"] == 3 and dd["10M1NTRNR"]["ends"] == "2026-12-31"
    assert len(snap["dday_active"]) == 4
    assert len(snap["expired_codes"]) == 37
    # 추측 쿠폰 없음: 모든 코드가 SSOT active/expired 에 실재
    assert len(snap["verifying_split"]) == 6 and len(snap["unverified"]) == 18


def test_coupon_snapshot_has_no_pii():
    text = COUPON_SNAP.read_text(encoding="utf-8")
    # URL 문자열만 PII 패턴(url)에 걸리므로 JSON 값 중 비-URL 문자열만 검사
    snap = _load(COUPON_SNAP)

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("source_url", "src"):
                    continue
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
        elif isinstance(o, str):
            yield o

    for s in walk(snap):
        if s.startswith("http"):
            continue
        assert not pii_kinds(s), pii_kinds(s)


# --------------------------------------------------------------------------- 4) 신뢰성 메타데이터
def test_tft_trust_audit_metadata():
    meta = _load(TFT_META)
    ta = meta["audit"]["trust_audit_189a"]
    # 214-A: 감사 날짜 하드코딩 대신 형식·순서만 동적으로 확인(감사는 meta_checked 이전/당일).
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", ta["audited_at"])
    assert ta["audited_at"] <= meta["meta_checked"]
    assert len(ta["items"]) >= 6
    for item in ta["items"]:
        assert item["status"] in ("unverified", "assumption", "provisional", "editorial")
        assert item["verified_at"] is None
        assert item["source_url"].startswith("https://")
    # 214-A: 건수 하드코딩(8) 제거 — 189-A 감사 스냅샷 counts 는 당시 값이고, 213-C 재동기화(12-29)로
    # 현재 audit.unverified 목록이 줄 수 있다. 현재 목록은 스냅샷 이하이고 비어 있지 않음만 동적으로 확인한다.
    unverified_now = meta["audit"]["unverified"]
    assert all(isinstance(u, str) and u for u in unverified_now)
    assert 0 < len(unverified_now) <= ta["counts"]["unverified_list"]
    assert ta["counts"]["pos_estimated"] == 79 and ta["counts"]["provisional_traits"] == 5
    assert ta["unmerged_buildup_pr305"]["unverified_buildup"] == 11
    assert ta["unmerged_buildup_pr305"]["unverified_carousel"] == 9
    # 기존 8건 문자열은 보존
    assert any("augment_patch" in u for u in meta["audit"]["unverified"])


def test_lol_trust_audit_metadata():
    syn = _load(LOL_DIR / "synergy-counter-meta.json")
    ta = syn["trust_audit_189a"]
    assert ta["verified_at"] is None
    assert ta["counts"]["slots"] == {"verified": 30, "unverified": 36, "derived": 6}
    assert ta["counts"]["vs_comp"]["tank_heavy:verified"] == 19
    assert ta["counts"]["vs_comp"]["poke:unverified"] == 12

    honey = _load(LOL_DIR / "daily-honey-champs.json")
    hta = honey["trust_audit_189a"]
    assert hta["counts"]["today"] == {"verified": 5}
    assert hta["counts"]["ranking_without_status"] == 24

    solo = _load(LOL_DIR / "solo-snapshot.json")
    sta = solo["trust_audit_189a"]
    assert sta["status"] == "official-public-data"
    assert "win_rate" in sta["excluded_fields"]


def test_arc_raiders_conflicts_documented_not_modified():
    audit = (ROOT / "docs" / "189a-data-trust-audit.md").read_text(encoding="utf-8")
    for weapon in ("Bettina", "Hairpin", "Venator", "Torrente", "Arpeggio", "Ferro", "Aphelion", "Jupiter", "Equalizer"):
        assert weapon in audit
    assert "9건" in audit and "verified_with_conflict" in audit
    # data/games/arc-raiders 값은 그대로 (허브와 26/26 일치 · 수정 금지)
    arc = _load(ROOT / "data" / "games" / "arc-raiders" / "loadout-compare-v2.json")
    weapons = {w["name"]: w for w in arc["weapons"]}
    assert weapons["Bettina"]["range"] == 51.3
    assert weapons["Torrente"]["rpm"] == 800.0
    assert weapons["Equalizer"]["rpm"] == 600.0


# --------------------------------------------------------------------------- 5) 문서
def test_docs_exist_and_190a_infra_checklist():
    for rel in (
        "docs/189a-data-trust-audit.md", "docs/189a-silver-palace-freshness.md",
        "docs/189a-coupon-dday-cleanup.md", "docs/189a-silver-palace-sheets-seed-notes.md",
        "docs/190a-data-trust-audit.md", "docs/190a-silver-palace-freshness.md",
        "docs/190a-coupon-dday-cleanup.md", "docs/190a-silver-palace-sheets-seed-notes.md",
        "docs/190a-live-infra-status.md",
    ):
        assert (ROOT / rel).is_file(), rel
    doc = INFRA_DOC.read_text(encoding="utf-8")
    for token in ("Vercel", "Supabase", "Google Sheets", "검색엔진",
                  "https://goldmir-95-github-io.vercel.app", "EjwdzFnLjpEJe562oEyiBHzRPMyz",
                  "lrxavhbqmlkztlobpmma", "1LMmSqZqgjdQPjDAMnxrFzK9cBmh82xRG4gCbNybHGwk",
                  "nexa-sheets-reader@nexa-prod-519104.iam.gserviceaccount.com",
                  "GOOGLE_SERVICE_ACCOUNT_EMAIL", "GOOGLE_PRIVATE_KEY", "NEXA_MISSIONS_SHEET_ID",
                  "NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY",
                  "12/12", "degraded", "credentials_present_live_unverified"):
        assert token in doc, token
    # 미입력 12개 변수 이름도 모두 기록
    for var in ("GOOGLE_APPLICATION_CREDENTIALS", "NEXA_MISSIONS_SHEET_TAB", "NEXA_MISSIONS_SHEET_RANGE",
                "NEXA_ANANTA_SHEET_ID", "NEXA_ANANTA_SHEET_TAB", "NEXA_ANANTA_SHEET_RANGE",
                "NEXA_SHEET_CACHE_TTL_SECONDS", "NEXA_SHEET_FETCH_TIMEOUT_MS", "SUPABASE_JWT_SECRET",
                "SUPABASE_AUTH_JWKS_URL", "NEXA_OVERLAY_WEBHOOK_SECRET", "NEXT_PUBLIC_SITE_URL"):
        assert var in doc, var


def test_infra_doc_has_no_secret_values():
    doc = INFRA_DOC.read_text(encoding="utf-8")
    for marker in ("eyJ", "postgresql://", "postgres://", "-----BEGIN", "service_role_key=", "sb_secret_"):
        assert marker not in doc, marker
    # 긴 무작위 토큰(value) 형태가 없는지: 40자 이상 연속 영숫자/기호 덩어리 금지(URL/ID 예외)
    for m in re.findall(r"[A-Za-z0-9_\-]{48,}", doc):
        assert m in {
            "1LMmSqZqgjdQPjDAMnxrFzK9cBmh82xRG4gCbNybHGwk",
            "nexa-sheets-reader@nexa-prod-519104.iam.gserviceaccount.com",
        } or m.startswith("https"), m
