"""193-A — 검색 별칭 감사(TSV·문서) · 연말 쿠폰 체크리스트 · SEO CTR 점검팩 정적 검증."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_missions_sheet as vms  # noqa: E402

DOC_ALIAS = ROOT / "docs" / "193a-sheets-search-quality.md"
TSV_ALIAS = ROOT / "docs" / "193a-missions-aliases-patch.tsv"
DOC_COUPON = ROOT / "data" / "codes" / "coupon-year-end-checklist-2026-12-28.md"
DOC_SEO = ROOT / "docs" / "193a-seo-ctr-pack.md"
SNAP_SEO = ROOT / "tests" / "193a" / "seo_top30_snapshot.json"
MISSIONS = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
SSOT_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"

# 같은 게임 데이터의 다른 행·표준 한국어 동의어/표기 변형에서만 온 추가 별칭(행 원문에 문자열이 없는 것).
# 값 = (등급, 근거) — A 는 행 원문 substring 으로 자동 통과하므로 여기 없음.
ALLOWED_NON_LITERAL = {
    ("constabulary-safe", "비번"): ("B", "비밀번호의 표준 줄임말"),
    ("constabulary-safe", "암호"): ("B", "비밀번호의 표준 동의어"),
    ("constabulary-safe", "패스워드"): ("B", "비밀번호의 표준 동의어"),
    ("the-peak-airship", "에버모어 비행선 보스"): ("B", "title '에버모어 비행선' + steps '보스전' 조합"),
    ("boss-resist-stun-table", "내성"): ("B", "저항의 동의어(다른 보스 행들이 쓰는 표기)"),
    ("boss-resist-stun-table", "보스 내성"): ("B", "저항의 동의어(다른 보스 행들이 쓰는 표기)"),
    ("lockbox-north-church", "비번"): ("B", "비밀번호의 표준 줄임말"),
    ("lockbox-north-church", "암호"): ("B", "비밀번호의 표준 동의어"),
    ("lockbox-north-church", "패스워드"): ("B", "비밀번호의 표준 동의어"),
    ("lockbox-central-toroid", "비번"): ("B", "비밀번호의 표준 줄임말"),
    ("lockbox-central-toroid", "암호"): ("B", "비밀번호의 표준 동의어"),
    ("lockbox-central-toroid", "패스워드"): ("B", "비밀번호의 표준 동의어"),
    ("lockbox-south-church", "비번"): ("B", "비밀번호의 표준 줄임말"),
    ("lockbox-south-church", "암호"): ("B", "비밀번호의 표준 동의어"),
    ("lockbox-south-church", "패스워드"): ("B", "비밀번호의 표준 동의어"),
    ("lockbox-early-four", "비번"): ("B", "비밀번호의 표준 줄임말"),
    ("lockbox-early-four", "암호"): ("B", "비밀번호의 표준 동의어"),
    ("lockbox-early-four", "패스워드"): ("B", "비밀번호의 표준 동의어"),
    ("safe-code-index", "비번"): ("B", "비밀번호의 표준 줄임말(별칭 '비밀번호 목록')"),
    ("safe-code-index", "암호"): ("B", "비밀번호의 표준 동의어"),
    ("safe-code-index", "패스워드"): ("B", "비밀번호의 표준 동의어"),
    ("safe-code-index", "금고 번호"): ("C", "row 01 constabulary-safe 별칭 '금고 번호'"),
    ("safe-code-index", "구역별 금고"): ("B", "next_action '구역 이름으로 찾아' + title '금고 코드' 조합"),
    ("story-18-scenes", "스토리 순서"): ("B", "title '스토리 18장 구성' 의 표기 변형"),
    ("boss-trio", "무법 3인방"): ("C", "row 10 boss-resist-stun-table steps '무법 3인방'"),
    ("boss-manager-director", "슈퍼바이저"): ("C", "row 10 boss-resist-stun-table steps '매니저&슈퍼바이저'"),
    ("boss-soulless-knight", "소울리스 로드"): ("C", "row 10 boss-resist-stun-table steps '소울리스 로드'"),
    ("boss-soulless-knight", "소울리스"): ("C", "row 10 boss-resist-stun-table steps '소울리스 로드'"),
    ("boss-medallion-knight", "알바"): ("B", "location '정화(Alba)' 의 음차 표기"),
    ("boss-bloodweeper-vulture", "보스"): ("B", "category 전투 정예 행의 지칭(다른 보스 행에 있는 '보스' 별칭)"),
    ("boss-redback-spider", "보스"): ("B", "category 전투 정예 행의 지칭(다른 보스 행에 있는 '보스' 별칭)"),
    ("boss-quarterback", "보스"): ("B", "category 전투 정예 행의 지칭(다른 보스 행에 있는 '보스' 별칭)"),
    ("boss-tenacity-playbook", "테너시티 표"): ("B", "title '테너시티 등급별 팀 짜기' 검색어 결합"),
    ("boss-thought-experiment-10", "리드 앤 치프"): ("B", "title '리드&치프' 의 표기 변형('앤' 풀어쓰기)"),
    ("implement-enhance-budget", "강화 비용"): ("B", "title '강화' + next_action '20만 오운스' 비용 문구"),
    ("implement-enhance-budget", "강화 재료"): ("B", "title '강화' + next_action '조각 하나당 5만' 재료 문구"),
    ("silvernia-district-index", "구역별 결정"): ("B", "title '실버니아 12구역 결정 순위' 표기 변형"),
    ("lockbox-first-crown-riverside", "비번"): ("B", "비밀번호의 표준 줄임말(title '금고')"),
    ("lockbox-first-crown-riverside", "패스워드"): ("B", "비밀번호의 표준 동의어(title '금고')"),
}


def _compact(value: str) -> str:
    return re.sub(r"[^\w]+", "", value.lower())


def _row_text(row: dict) -> str:
    parts = [
        row.get("title") or "",
        row.get("next_action") or "",
        row.get("location_or_requirement") or "",
        row.get("tip") or "",
        row.get("category") or "",
        " ".join(row.get("aliases") or []),
        " ".join(row.get("steps") or []),
    ]
    return _compact(" ".join(parts))


def _missions() -> list[dict]:
    return json.loads(MISSIONS.read_text(encoding="utf-8"))["rows"]


def _tsv() -> tuple[list[str], list[dict]]:
    text = TSV_ALIAS.read_text(encoding="utf-8")
    records = list(csv.reader(io.StringIO(text), delimiter="\t"))
    header = records[0]
    rows = [dict(zip(header, rec)) for rec in records[1:]]
    return header, rows


# --------------------------------------------------------------------------- 1. 검색 별칭 감사
def test_alias_docs_exist_and_cover_all_52_rows():
    assert DOC_ALIAS.exists() and TSV_ALIAS.exists()
    doc = DOC_ALIAS.read_text(encoding="utf-8")
    rows = _missions()
    assert len(rows) == 52
    for row in rows:
        assert f"`{row['slug']}`" in doc, f"slug missing in audit doc: {row['slug']}"
        assert row["title"] in doc, f"title missing in audit doc: {row['slug']}"
    # 요약 실측 숫자
    for needle in ("**52행 전수**", "**36행**", "**120개**", "**296건**",
                   "**132건** → 후 **12건**", "**95건** → 후 **3건**", "**151건** → 후 **244건**"):
        assert needle in doc, f"summary number missing: {needle}"


def _base_alias_count(slug: str, base_aliases: list[str], new_aliases: list[str]) -> int:
    # PR #351(196-A) 병합 후 missions.json 에 이미 120개 별칭이 반영된 경우 스냅샷의 반영 전 길이를 사용
    if new_aliases == base_aliases:
        snap_path = ROOT / "tests" / "196a" / "expected_193a_aliases.json"
        if snap_path.is_file():
            snap = json.loads(snap_path.read_text(encoding="utf-8"))
            entry = snap.get("rows", {}).get(slug)
            if entry and "base_alias_count" in entry:
                return int(entry["base_alias_count"])
    return len(base_aliases)


def test_alias_tsv_header_and_roundtrip_matches_sheet_contract():
    header, tsv_rows = _tsv()
    assert header == list(vms.ALL_COLUMNS)
    assert len(tsv_rows) == 36
    orig = {r["slug"]: r for r in _missions()}
    seen = set()
    added_total = 0
    for rec in tsv_rows:
        slug = rec["slug"]
        assert slug not in seen, f"duplicate slug in TSV: {slug}"
        seen.add(slug)
        assert slug in orig, f"TSV slug not in missions.json: {slug}"
        row = vms.from_sheet_row(rec)
        problems = vms.validate_row(row, 0)
        assert not problems, f"{slug}: {problems}"
        base = orig[slug]
        # aliases 외 모든 필드는 원본과 동일(패치는 aliases 만 바꾼다)
        for col in ("status", "slug", "title", "next_action", "location_or_requirement",
                    "steps", "game_version", "verified_at", "source_url", "category", "tip"):
            assert row.get(col) == base.get(col), f"{slug}: changed non-alias field {col}"
        assert str(row.get("likes")) == str(base.get("likes")), f"{slug}: likes changed"
        # aliases 는 기존 목록의 순서를 유지한 상위집합(중복 0)
        new_aliases = row["aliases"]
        base_aliases = base.get("aliases") or []
        base_n = _base_alias_count(slug, base_aliases, new_aliases)
        assert new_aliases[:base_n] == base_aliases[:base_n], f"{slug}: existing aliases changed"
        assert len(set(new_aliases)) == len(new_aliases), f"{slug}: duplicate aliases"
        assert all(isinstance(a, str) and a.strip() for a in new_aliases)
        added = new_aliases[base_n:]
        assert added, f"{slug}: TSV row without additions"
        added_total += len(added)
    assert added_total == 120
    # TSV 에 없는 16행은 원본 그대로
    assert len(orig) - len(seen) == 16


def test_every_added_alias_is_grounded_in_row_text_or_documented_variant():
    _, tsv_rows = _tsv()
    orig = {r["slug"]: r for r in _missions()}
    for rec in tsv_rows:
        slug = rec["slug"]
        base = orig[slug]
        row = vms.from_sheet_row(rec)
        base_aliases = base.get("aliases") or []
        base_n = _base_alias_count(slug, base_aliases, row["aliases"])
        added = row["aliases"][base_n:]
        pre_sync_base = dict(base, aliases=base_aliases[:base_n])
        hay = _row_text(pre_sync_base)
        for alias in added:
            if _compact(alias) in hay:
                continue  # A 등급: 행 원문 문자열
            key = (slug, alias)
            assert key in ALLOWED_NON_LITERAL, f"ungrounded alias {slug!r}:{alias!r}"
            grade, _ = ALLOWED_NON_LITERAL[key]
            assert grade in ("B", "C")
        # 허용 목록에 있는 항목은 실제로 추가된 경우에만 존재해야 한다(유령 허용 0)
    all_added = set()
    for rec in tsv_rows:
        slug = rec["slug"]
        base_aliases = orig[slug].get("aliases") or []
        row = vms.from_sheet_row(rec)
        base_n = _base_alias_count(slug, base_aliases, row["aliases"])
        for alias in row["aliases"][base_n:]:
            all_added.add((slug, alias))
    for key in ALLOWED_NON_LITERAL:
        assert key in all_added, f"stale allowlist entry: {key}"


def test_no_fabricated_strategy_or_new_rows():
    doc = DOC_ALIAS.read_text(encoding="utf-8")
    assert "가짜 공략·미확인 정답·추측 별칭 0건" in doc
    assert "운영 데이터 반영 없음" in doc
    assert "data/game-data/**`·`site/**`·운영 Google Sheets 무수정" in doc
    # TSV 는 36 기존 행만 다룬다(신규 slug 0)
    _, tsv_rows = _tsv()
    slugs = {r["slug"] for r in _missions()}
    assert all(r["slug"] in slugs for r in tsv_rows)
    # 추가 별칭에는 구분자/줄바꿈이 없다
    for rec in tsv_rows:
        row = vms.from_sheet_row(rec)
        for a in row["aliases"]:
            assert "\n" not in a and "\t" not in a and "|" not in a


# --------------------------------------------------------------------------- 2. 연말 쿠폰 체크리스트
def test_coupon_checklist_doc_exists_with_required_facts():
    assert DOC_COUPON.exists(), f"missing: {DOC_COUPON}"
    text = DOC_COUPON.read_text(encoding="utf-8")
    for needle in (
        "2026-12-28 18:10 KST",
        "**40건 / 37건**",
        "error 0",
        "PJ2KEBRAYSRM",
        "10M1NTRNR",
        "D-1",
        "D-3",
        "2026-12-30 00:00",
        "2027-01-01 00:00",
        "공식 승격 0건",
        "허위 쿠폰 추가 0건",
        "15/15",
        "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf",
        "site/**` 는 193-A 수정 금지",
        "실행하지 않았습니다",
    ):
        assert needle in text, f"coupon checklist missing: {needle!r}"


def test_coupon_checklist_numbers_match_current_ssot_when_unchanged():
    """SSOT(nexa-shared-data.js)가 문서 기록 해시 그대로일 때만 실측 수치를 재검증한다.

    이후 운영 쿠폰 갱신으로 SSOT 가 바뀌면 이 스냅샷 테스트는 skip 한다(문서는 2026-12-28 기준 기록).
    """
    import pytest

    text = DOC_COUPON.read_text(encoding="utf-8")
    recorded = "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf"
    current = hashlib.sha256(SSOT_JS.read_bytes()).hexdigest()
    if current != recorded:
        pytest.skip("SSOT(nexa-shared-data.js)가 이후 갱신됨 — 2026-12-28 18:10 스냅샷 수치는 문서 기록으로만 유지")

    import coupon_audit as ca
    import coupon_pages as cp

    now = ca.parse_as_of("2026-12-28 18:10")
    data = cp.load_shared_data()
    report = ca.audit_coupons(data, now)
    assert report["summary"]["errors"] == 0
    assert report["dataset"]["active_total"] == 40
    assert report["dataset"]["expired_total"] == 37
    d3 = [(x["code"], x["dday"]) for x in report["lists"]["expiring_d3"]]
    assert ("PJ2KEBRAYSRM", 1) in d3
    assert ("10M1NTRNR", 3) in d3
    assert report["lists"]["expiring_d7"] == []
    assert report["lists"]["expired_overdue"] == []
    # official 15건은 모두 공식 도메인 출처
    off = [c for c in data["active"] if c.get("s") == "official"]
    assert len(off) == 15
    assert all(cp.is_official_code_url(c.get("src", "")) for c in off)
    # 12-30 00:00 미정리 시 R3 error 1건(PJ2KEBRAYSRM) 확인
    r2 = ca.audit_coupons(data, ca.parse_as_of("2026-12-30 00:00"))
    assert r2["summary"]["errors"] == 1
    assert any(f.get("rule") == "R3" and "PJ2KEBRAYSRM" in str(f.get("message", "")) for f in r2["findings"])
    # 2027-01-01 00:00 미정리 시 R3 error 2건
    r3 = ca.audit_coupons(data, ca.parse_as_of("2027-01-01 00:00"))
    assert r3["summary"]["errors"] == 2


# --------------------------------------------------------------------------- 3. SEO CTR 점검팩
LIMITS = {
    "ko": dict(tmin=18, tmax=52, dmin=80, dmax=158),
    "en": dict(tmin=20, tmax=60, dmin=110, dmax=158),
    "zh-Hant": dict(tmin=8, tmax=40, dmin=70, dmax=140),
}


def test_seo_doc_and_snapshot_cover_top30_with_canonical_origin():
    assert DOC_SEO.exists() and SNAP_SEO.exists()
    doc = DOC_SEO.read_text(encoding="utf-8")
    snap = json.loads(SNAP_SEO.read_text(encoding="utf-8"))
    rows = snap["rows"]
    assert len(rows) == 30
    assert [r["rank"] for r in rows] == list(range(1, 31))
    for r in rows:
        assert r["url"] == "https://goldmir-95.github.io" + r["path"]
        assert r["canonical"] == r["url"] and r["canonical_ok"] is True
        assert r["url"] in doc, f"url missing in doc: {r['url']}"
        assert r["path"] in doc
        # 길이 라벨이 실제 title/desc 길이와 일치
        assert r["title_len"] == len(r["title"])
        assert r["desc_len"] == len(r["desc"])
        assert r["proposal_title_len"] == len(r["proposal_title"])
        assert r["proposal_desc_len"] == len(r["proposal_desc"])


def test_seo_proposals_respect_length_and_completion_limits():
    rows = json.loads(SNAP_SEO.read_text(encoding="utf-8"))["rows"]
    for r in rows:
        lim = LIMITS[r["locale"]]
        assert lim["tmin"] <= r["proposal_title_len"] <= lim["tmax"], (r["rank"], "title", r["proposal_title_len"])
        assert lim["dmin"] <= r["proposal_desc_len"] <= lim["dmax"], (r["rank"], "desc", r["proposal_desc_len"])
        assert not r["proposal_desc"].endswith("…")
    # 현재 meta description 이 잘린 행은 제안 description 이 더 완결(… 없음)이어야 한다
    for r in rows:
        if "desc_truncated_ellipsis" in r["flags"]:
            assert not r["proposal_desc"].endswith("…")
            assert r["proposal_desc_len"] <= 158


def test_seo_doc_has_manual_index_list_30_rows_and_findings():
    doc = DOC_SEO.read_text(encoding="utf-8")
    snap = json.loads(SNAP_SEO.read_text(encoding="utf-8"))
    # 수동 색인 표 30행(URL + GSC/네이버 체크박스 2개)
    manual_rows = [ln for ln in doc.splitlines() if ln.startswith("| ") and "https://goldmir-95.github.io/" in ln and "☐ | ☐" in ln]
    assert len(manual_rows) == 30, len(manual_rows)
    for r in snap["rows"]:
        assert any(r["url"] in ln for ln in manual_rows), r["url"]
    # 핵심 발견 숫자 = 스냅샷 flag_counts 와 일치
    fc = snap["flag_counts"]
    assert fc == {"title>60": 1, "desc_truncated_ellipsis": 11, "desc=160cap": 4, "title<25(ko)": 12, "desc<110(en)": 2}
    for needle in ("**12건**", "**1건**", "**11건**", "**2건**", "155 URL", "55 URL"):
        assert needle in doc, needle
    # 실패·만료·호스트 이원화 같은 핵심 발견 문구
    assert "SILVERPALACE1214" in doc and "EXPIRED" in doc
    assert "canonical" in doc and "30/30" in doc
    assert "vercel.app" in doc and "goldmir-95.github.io" in doc
    # 수동 색인을 실행하지 않았음을 명시
    assert "실행하지 않았습니다" in doc
    assert "☐" in doc
