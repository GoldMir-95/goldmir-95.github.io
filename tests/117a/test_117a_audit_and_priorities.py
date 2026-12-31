#!/usr/bin/env python3
"""117-A 회귀 테스트 — 미검증 코드 점검 규칙(`scripts/unverified_code_audit.py`) + 문서/우선순위 스냅샷.

    python3 -m pytest tests/117a/test_117a_audit_and_priorities.py -v
    python3 tests/117a/test_117a_audit_and_priorities.py

검증 범위
  1) 스크립트 단위(합성 fixture) — U1 미검증 · U2 판정 갈림 · U3 공식 출처 부재 · U4 보도/커뮤니티 단독 ·
     U5 D-7 경계(D-7 포함 · D-8 제외 · D-0 · 시각 경과) · U6 중복 · U7 만료 잔존 · U8 만료 목록 상태 ·
     U9 출처 누락 · U10 상태 불일치 · U11 날짜 불일치
  2) 실제 저장소 SSOT(`site/static/js/nexa-shared-data.js`) 실행 결과(2026-12-30 16:00 KST · 229-A 현행화)와
     문서 `<!-- 117A-AUDIT -->` 스냅샷 완전 일치
  3) 문서 필수 섹션 · 미수집 한계 표기 · 10M1NTRNR 미검증 유지 · TOP 20 행 수(20행·순위 1~20) ·
     게임 3종 분포 · `<!-- 117A-PRIORITY -->` 스냅샷 일치
  4) CLI 출력(JSON·Markdown)·exit 정책(기본 0 · --strict 구조 오류만 2) · PR #194 `coupon_audit.py` 와 독립
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import unverified_code_audit as ua  # noqa: E402

SCRIPT = ROOT / "scripts" / "unverified_code_audit.py"
DOC = ROOT / "docs" / "117a-patch-sync-unverified-audit-and-priorities.md"
KST = timezone(timedelta(hours=9))
AS_OF = "2026-12-30 16:00"  # 229-A: 196-A(#384) PJ2KEBRAYSRM 만료 전환(활성 40→39)에 맞춰 기준 시각 현행화


def _ten_active() -> bool:
    """254-A 이중 상태: 205-A 10M1NTRNR 만료 전환 전이면 ACTIVE(True), 전환 후면 EXPIRED(False)."""
    return any(c.get("code") == "10M1NTRNR" for c in ua.load_shared_data()["active"])

GAMES = {"LoL 증바람", "포켓몬 챔피언스", "명조"}


def at(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=KST)


def rec(**kw) -> dict:
    base = {
        "g": "test", "label": "테스트", "code": "CODE1", "reward": "보상 100",
        "s": "reported", "ends": "", "note": "12-25 확인", "src": "https://www.gamesradar.com/codes/",
    }
    base.update(kw)
    return base


def data(active=(), expired=()) -> dict:
    return {
        "file": "fixture", "verified_date": "2026-12-21", "verified_at": "2026-12-21 16:00 KST",
        "active": list(active), "expired": list(expired),
    }


def report_of(active=(), expired=(), as_of="2026-12-25 12:00", d7=7) -> dict:
    return ua.audit(data(active, expired), at(as_of), d7=d7)


def rules(rep: dict) -> list[str]:
    return [f["rule"] for f in rep["findings"]]


# --------------------------------------------------------------------------- #
# 1) 스크립트 단위
# --------------------------------------------------------------------------- #
def test_unverified_and_success_report():
    rep = report_of([
        rec(code="UNV1"),
        rec(code="UNV2", src="https://reddit.com/r/x", note="커뮤니티 제보"),
        rec(code="OK1", report="success", src="https://hoyolab.com/article/1"),
    ])
    unv = [r["code"] for r in rep["lists"]["unverified"]]
    assert unv == ["UNV1", "UNV2"], unv
    assert rep["dataset"]["active_by_state"]["unverified"] == 2
    assert rep["dataset"]["active_by_state"]["user_reported_success"] == 1
    assert [f["code"] for f in rep["findings"] if f["rule"] == "U1"] == ["UNV1", "UNV2"]
    # 성공 제보 JPOOH 형식은 미검증(U1)에서 빠지지만 공식 출처가 없으면 U4(보도·커뮤니티 단독)로는 잡힌다
    assert "U4" in rules(rep)
    assert rep["summary"]["errors"] == 0


def test_verifying_split():
    rep = report_of([rec(code="SPLIT1", verify=True, src="https://gachafeed.moe/x")])
    assert [r["code"] for r in rep["lists"]["verifying_split"]] == ["SPLIT1"]
    assert "U2" in rules(rep)
    assert rep["dataset"]["active_by_state"]["verifying_split"] == 1
    assert rep["lists"]["unverified"] == []


def test_official_source_missing():
    # s=official 이지만 출처가 매체(event)
    bad = report_of([rec(code="OFFBAD", s="official", src="https://www.gamesradar.com/x")])
    assert [r["code"] for r in bad["lists"]["official_source_missing"]] == ["OFFBAD"]
    assert "U3" in rules(bad)
    # 공식 도메인(hoyoverse·hoyolab·kurogames·pokemon-home)은 U3 없음
    good = report_of([
        rec(code="OFF1", s="official", src="https://genshin.hoyoverse.com/ko/gift?code=OFF1"),
        rec(code="OFF2", s="official", src="https://www.hoyolab.com/article/47913275"),
        rec(code="OFF3", s="official", src="https://wutheringwaves.kurogames.com/"),
        rec(code="OFF4", s="official", src="https://champions-news.pokemon-home.com/en/page/887.html"),
    ])
    assert good["lists"]["official_source_missing"] == []
    assert "U3" not in rules(good)
    assert good["dataset"]["active_by_state"]["official_active"] == 4


def test_unofficial_source_only_event_and_community():
    rep = report_of([
        rec(code="EV1", src="https://www.serebii.net/pokemonchampions/serialcode.shtml"),
        rec(code="CM1", src="https://www.reddit.com/r/gachagaming/comments/abc/"),
        rec(code="OF1", s="official", src="https://hsr.hoyoverse.com/gift?code=OF1"),
    ])
    only = {r["code"]: r["source_kind"] for r in rep["lists"]["unofficial_source_only"]}
    assert only == {"EV1": "event", "CM1": "community"}, only
    assert ua.source_kind("https://www.reddit.com/x") == "community"
    assert ua.source_kind("https://game.naver.com/lounge/WutheringWaves/x") == "community"
    assert ua.source_kind("https://www.serebii.net/x") == "event"
    assert ua.source_kind("not-a-url") == "missing"
    assert rep["lists"]["official_source_missing"] == []


def test_expiring_d7_boundaries_and_datetime():
    rep = report_of([
        rec(code="D7", expireDate="2027-01-01", ends="2027-01-01"),
        rec(code="D8", expireDate="2027-01-02", ends="2027-01-02"),
        rec(code="D0", expireDate="2026-12-25", ends="2026-12-25"),
        rec(code="DT_LATER", expireAt="2026-12-25T18:00", ends="2026-12-25T18:00"),
        rec(code="DT_PASSED", expireAt="2026-12-25T10:00", ends="2026-12-25T10:00"),
        rec(code="YESTERDAY", expireDate="2026-12-24", ends="2026-12-24"),
    ], as_of="2026-12-25 12:00")
    exp = {r["code"]: r for r in rep["lists"]["expiring_d7"]}
    assert set(exp) == {"D7", "D0", "DT_LATER"}, exp.keys()
    assert exp["D7"]["dday"] == 7 and exp["D7"]["urgent"] is False
    assert exp["D0"]["dday"] == 0 and exp["D0"]["urgent"] is True
    assert exp["DT_LATER"]["dday"] == 0 and exp["DT_LATER"]["date_only"] is False
    assert "D8" not in exp
    # 지난 코드는 U5 가 아니라 U7(만료 잔존) error
    errs = [f for f in rep["findings"] if f["rule"] == "U7"]
    assert {f["code"] for f in errs} == {"DT_PASSED", "YESTERDAY"}
    assert rep["summary"]["errors"] == 2
    # D-3 이하 D-0 는 warn, D-4~D-7 은 info
    levels = {f["code"]: f["level"] for f in rep["findings"] if f["rule"] == "U5"}
    assert levels["D0"] == "warn" and levels["D7"] == "info"
    # --d7 3 으로 좁히면 D-7 제외
    narrow = report_of([rec(code="D4", expireDate="2026-12-29", ends="2026-12-29"),
                        rec(code="D3", expireDate="2026-12-28", ends="2026-12-28")], d7=3)
    assert [r["code"] for r in narrow["lists"]["expiring_d7"]] == ["D3"]


def test_duplicate_status_mismatch_and_expired_bucket():
    rep = report_of(
        active=[
            rec(code="DUP 1", s="reported"),
            rec(code="DEAD_ACTIVE", s="dead"),
            rec(code="WEIRD", s="unknown"),
            rec(code="BOTH", verify=True, report="success"),
            rec(code="OFFVERIFY", s="official", verify=True, src="https://www.pokemon.com/x"),
            rec(code="DATEDIFF", expireDate="2026-12-31", ends="2026-12-30"),
        ],
        expired=[
            rec(code="dup1", s="dead", expireAt="2026-12-01"),
            rec(code="EXP_BAD", s="reported", expireAt="2026-12-01"),
        ],
    )
    assert {(d["g"], d["code"]) for d in rep["lists"]["duplicates"]} == {("test", "DUP1")}
    assert "U6" in rules(rep)
    assert [d["kind"] for d in rep["lists"]["status_mismatches"]].count("expired_still_active") == 1
    assert any(f["rule"] == "U7" and f["code"] == "DEAD_ACTIVE" for f in rep["findings"])
    assert any(f["rule"] == "U8" and f["code"] == "EXP_BAD" for f in rep["findings"])
    assert any(f["rule"] == "U10" and f["level"] == "error" and f["code"] == "WEIRD" for f in rep["findings"])
    kinds = [d["kind"] for d in rep["lists"]["status_mismatches"]]
    assert "verify_and_success" in kinds and "official_with_verify_or_report" in kinds and "date_conflict" in kinds
    assert "U11" in rules(rep)
    assert rep["dataset"]["active_by_state"]["expired_overdue"] == 1
    assert rep["dataset"]["active_by_state"]["invalid_status"] == 0  # WEIRD 는 s=unknown → U10 error 후 active 분류 없음


def test_missing_source_and_js_parse(tmp_path):
    rep = report_of([rec(code="NOSRC", src=""), rec(code="BADSRC", src="ftp://x")])
    assert {r["code"] for r in rep["lists"]["missing_source"]} == {"NOSRC", "BADSRC"}
    assert rep["summary"]["errors"] == 2
    assert [f["rule"] for f in rep["findings"]].count("U9") == 2

    js = tmp_path / "shared.js"
    js.write_text(
        'var VERIFIED_DATE = "2026-12-21";\nvar VERIFIED_AT = "2026-12-21 16:00 KST";\n'
        'var ACTIVE = [\n'
        '  {"g": "pokemon", "code": "A1", "s": "reported", "ends": "2026-12-31", "src": "https://www.serebii.net/x", "note": "a \\"q\\" b"},\n'
        '];\nvar EXPIRED = [\n'
        '  {"g": "pokemon", "code": "E1", "s": "dead", "expireDate": "2026-11-01", "src": "https://x.example/1"},\n'
        '];\n',
        encoding="utf-8",
    )
    parsed = ua.load_shared_data(js)
    assert parsed["verified_date"] == "2026-12-21" and parsed["verified_at"] == "2026-12-21 16:00 KST"
    assert [c["code"] for c in parsed["active"]] == ["A1"] and [c["code"] for c in parsed["expired"]] == ["E1"]
    assert parsed["active"][0]["note"] == 'a "q" b'


def test_cli_json_md_and_strict(tmp_path):
    out = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--json"],
                         capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stderr
    parsed = json.loads(out.stdout)
    assert parsed["as_of"] == f"{AS_OF} KST" and parsed["summary"]["errors"] == 0

    md = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--md"],
                        capture_output=True, text=True, cwd=str(ROOT))
    assert md.returncode == 0
    if _ten_active():
        assert "만료 임박 (D-7" in md.stdout and "10M1NTRNR" in md.stdout
    else:
        # 254-A: 205-A 만료 전환 후에는 10M1NTRNR 이 D-7 임박·미검증 목록에서 빠진다.
        assert "만료 임박 (D-7" in md.stdout and "10M1NTRNR" not in md.stdout

    strict_ok = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--strict"],
                               capture_output=True, text=True, cwd=str(ROOT))
    assert strict_ok.returncode == 0

    # 구조 오류가 있는 fixture 는 --strict 에서만 exit 2
    bad = tmp_path / "bad.js"
    bad.write_text(
        'var VERIFIED_DATE = "2026-12-21"; var VERIFIED_AT = "2026-12-21 16:00 KST";\n'
        'var ACTIVE = [{"g":"test","code":"DEAD1","s":"dead","src":"https://www.gamesradar.com/x"}];\n'
        'var EXPIRED = [];\n', encoding="utf-8")
    normal = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--data", str(bad)],
                            capture_output=True, text=True, cwd=str(ROOT))
    strict = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--data", str(bad), "--strict"],
                            capture_output=True, text=True, cwd=str(ROOT))
    assert normal.returncode == 0 and strict.returncode == 2
    assert "U7" in normal.stdout


# --------------------------------------------------------------------------- #
# 2) 실제 저장소 SSOT 실행
# --------------------------------------------------------------------------- #
def test_real_shared_data_as_of_2026_12_30():
    data_ = ua.load_shared_data()
    rep = ua.audit(data_, ua.parse_as_of(AS_OF))
    assert rep["as_of"] == "2026-12-30 16:00 KST"
    ds = rep["dataset"]
    # 229-A 현행화: 196-A(#384) PJ2KEBRAYSRM 만료 전환 → 활성 39 / 만료 38 · 공식 확인 14
    # 254-A 이중 상태: 205-A 10M1NTRNR 만료 전환 후에는 활성 38 / 만료 39 · 미검증 17 · warn 46.
    ten_active = any(c.get("code") == "10M1NTRNR" for c in data_["active"])
    if ten_active:
        exp_active, exp_expired = 39, 38
        exp_state = (14, 1, 18, 6, 0)
        exp_summary = {"errors": 0, "warnings": 49, "info": 0}
        exp_unverified, exp_unofficial = 18, 24
    elif len(data_["active"]) == 35:
        # 261-A(2027-01-01 재점검): TSARITSA·HAPPYNEWYEAR 공식 추가 · QYJW 5종 만료 확정 → 활성 35 / 만료 44.
        exp_active, exp_expired = 35, 44
        exp_state = (16, 1, 12, 6, 0)
        exp_summary = {"errors": 0, "warnings": 36, "info": 0}
        exp_unverified, exp_unofficial = 12, 18
    else:
        exp_active, exp_expired = 38, 39
        exp_state = (14, 1, 17, 6, 0)
        exp_summary = {"errors": 0, "warnings": 46, "info": 0}
        exp_unverified, exp_unofficial = 17, 23
    assert ds["active_total"] == exp_active and ds["expired_total"] == exp_expired
    st = ds["active_by_state"]
    assert (st["official_active"], st["user_reported_success"], st["unverified"],
            st["verifying_split"], st["expired_overdue"]) == exp_state, st
    # 만료 전: D-1 이라는 D-3 이하 경계 → U5 가 info 가 아니라 warn(1) 이되어 warnings 49 · info 0
    assert rep["summary"] == exp_summary, rep["summary"]
    assert len(rep["lists"]["unverified"]) == exp_unverified
    assert len(rep["lists"]["verifying_split"]) == 6
    assert rep["lists"]["official_source_missing"] == []
    assert len(rep["lists"]["unofficial_source_only"]) == exp_unofficial
    assert rep["lists"]["duplicates"] == [] and rep["lists"]["missing_source"] == []
    assert rep["lists"]["status_mismatches"] == []

    exp = {r["code"]: r for r in rep["lists"]["expiring_d7"]}
    if ten_active:
        assert set(exp) == {"10M1NTRNR"}, exp.keys()
        p = exp["10M1NTRNR"]
        assert (p["g"], p["dday"], p["s"], p["source_kind"], p["urgent"]) == ("pokemon", 1, "reported", "event", True)

        ten = [r for r in rep["lists"]["unverified"] if r["code"] == "10M1NTRNR"]
        assert len(ten) == 1 and ten[0]["source_kind"] == "event"
        # 공식 승격 금지 — SSOT 원문 확인
        rec_ten = [c for c in data_["active"] if c.get("code") == "10M1NTRNR"][0]
        assert rec_ten.get("s") == "reported" and rec_ten.get("expireDate") == "2026-12-31"
    else:
        # 254-A: 205-A 만료 전환 후 — D-7 임박 빈 목록 · 미검증 목록 제외 · EXPIRED(s=dead)에 유지.
        assert exp == {}, exp.keys()
        assert all(r["code"] != "10M1NTRNR" for r in rep["lists"]["unverified"])
        rec_ten = [c for c in data_["expired"] if c.get("code") == "10M1NTRNR"][0]
        assert rec_ten.get("s") == "dead" and rec_ten.get("expireDate") == "2026-12-31"
    assert rec_ten.get("src") == "https://www.serebii.net/pokemonchampions/serialcode.shtml"

    # 스크립트는 PR #194 의 coupon_audit / coupon_pages 에 의존하지 않는다(문서 언급 제외 — import·호출 없음)
    src = SCRIPT.read_text(encoding="utf-8")
    code_part = src.split('"""')[2]
    assert "import coupon_audit" not in src and "import coupon_pages" not in src
    assert "coupon_pages." not in code_part and "coupon_audit." not in code_part
    assert "check_build" not in code_part  # CI(check_build.py)가 이 스크립트를 호출하지 않는다


# --------------------------------------------------------------------------- #
# 3) 문서 검증
# --------------------------------------------------------------------------- #
def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def _json_block(doc: str, marker: str) -> dict:
    m = re.search(re.escape(marker) + r"\s*```json\s*(\{.*?\})\s*```", doc, re.S)
    assert m, f"{marker} 스냅샷 없음"
    return json.loads(m.group(1))


def test_doc_required_sections_and_limits():
    doc = _doc()
    for heading in (
        "## 1. 열린 PR 변경 파일 교집합 점검",
        "## 2. 3개 게임 최신성 확인 (2026-12-25 17:00 KST)",
        "## 3. 미검증 코드 자동 점검 규칙 — `scripts/unverified_code_audit.py`",
        "## 4. 결과 0건 검색어 TOP 20 기반 신규 가이드·별칭 우선순위",
        "## 5. 변경 파일과 검증",
    ):
        assert heading in doc, heading
    # 미수집 한계 표기
    for needle in (
        "실제 라이브 GA4/Supabase 결과 0건 원문은 아직 수집하지 못했습니다",
        "미수집",
        "실측이 아니라 추정/표본 기반 우선순위",
        "합성 58건",
        "GA4",
        "Supabase",
        "검색어 원문 `q`를 전송하지 않습니다",
        "제안 스키마",
    ):
        assert needle in doc, needle
    # 3개 게임 · 미검증 유지 · PR #194 중복 수정 안 함 · 병합/배포 안 함
    for needle in (
        "LoL 증바람", "포켓몬 챔피언스", "명조",
        "10M1NTRNR", "미검증(제보만) 유지", "D-6",
        "26.24", "16.24.1", "27.1",
        "12-24 18:00 KST", "별의 소리 ×80",
        "PR #194가 이미", "중복 수정 안 함",
        "병합·운영 배포 없음",
        "기존 파일 수정 0",
    ):
        assert needle in doc, needle
    assert "병합했습니다" not in doc and "배포했습니다" not in doc


def test_doc_top20_table_rows():
    doc = _doc()
    sec = doc.split("### 4.3 결과 0건 검색어 TOP 20", 1)[1].split("### 4.4", 1)[0]
    rows = [ln for ln in sec.splitlines() if re.match(r"^\|\s*\d+\s*\|", ln)]
    assert len(rows) == 20, len(rows)
    ranks, terms, games = [], [], []
    for ln in rows:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        assert len(cells) == 10, cells
        ranks.append(int(cells[0]))
        terms.append(cells[1])
        n, empty = int(cells[2]), int(cells[3])
        assert 1 <= empty <= n and cells[4].endswith("%")
        assert cells[6] == "0건 확인", cells
        games.append(cells[5])
    assert ranks == list(range(1, 21)), ranks
    assert set(games) <= GAMES and set(games) == GAMES, set(games)
    counts = {g: games.count(g) for g in GAMES}
    assert counts == {"LoL 증바람": 8, "포켓몬 챔피언스": 6, "명조": 6}, counts
    # 정렬 규칙: empty↓ → n↓ (last 는 표 테이블에 없음)
    ns = [tuple(int(c.strip()) for c in ln.strip("|").split("|")[2:4]) for ln in rows]
    for (n1, e1), (n2, e2) in zip(ns, ns[1:]):
        assert (e1, n1) >= (e2, n2), ((n1, e1), (n2, e2))
    # 112-A 핵심 2건이 포함된다
    assert "보석 건틀릿" in terms and "10m1ntrnr" in terms


def test_doc_snapshots_match():
    doc = _doc()
    # audit 스냅샷 == 실제 실행 결과 (만료 전 SSOT 기준 스냅샷)
    live = ua.audit(ua.load_shared_data(), ua.parse_as_of(AS_OF))
    if _ten_active():
        assert _json_block(doc, "<!-- 117A-AUDIT -->") == live
    else:
        # 254-A: 205-A 만료 전환 후에는 117A-AUDIT 스냅샷(2026-12-30 16:00·만료 전 기록)을 동결 보존하고,
        # 라이브 감사는 만료 후 구조 정합(error 0 · 활성 38 / 만료 39)만 요구한다.
        snap = _json_block(doc, "<!-- 117A-AUDIT -->")
        assert snap["dataset"]["active_total"] == 39 and snap["dataset"]["expired_total"] == 38
        assert live["summary"]["errors"] == 0
        if live["dataset"]["active_total"] == 35:
            # 261-A(2027-01-01 재점검) 현재 기준 — 활성 35 / 만료 44 · 미검증 12.
            assert live["dataset"]["expired_total"] == 44
            assert live["dataset"]["active_by_state"]["unverified"] == 12
        else:
            assert live["dataset"]["active_total"] == 38 and live["dataset"]["expired_total"] == 39
            assert live["dataset"]["active_by_state"]["unverified"] == 17
    # priority 스냅샷
    prio = _json_block(doc, "<!-- 117A-PRIORITY -->")
    top = prio["top20"]
    assert prio["reference_date_kst"] == "2026-12-25"
    assert prio["total_events"] == 58 and prio["terms_total"] == 24
    assert len(top) == 20 and [r["rank"] for r in top] == list(range(1, 21))
    assert all(r["index_hits"] == 0 for r in top)
    assert all(r["empty"] == r["n"] for r in top)
    assert len(prio["outside_top20"]) == 4
    assert {r["term"] for r in top} >= {"보석 건틀릿", "10m1ntrnr", "명조 핫픽스", "포켓몬 챔피언스 쿠폰"}
    # 표의 검색어·순위가 스냅샷과 일치
    sec = doc.split("### 4.3 결과 0건 검색어 TOP 20", 1)[1].split("### 4.4", 1)[0]
    rows = [ln for ln in sec.splitlines() if re.match(r"^\|\s*\d+\s*\|", ln)]
    for ln, r in zip(rows, top):
        cells = [c.strip() for c in ln.strip("|").split("|")]
        assert int(cells[0]) == r["rank"] and cells[1] == r["term"] and cells[5] == r["game"]


def test_doc_audit_section_matches_numbers():
    doc = _doc()
    sec = doc.split("### 3.3 현재 SSOT 실행 결과", 1)[1].split("### 3.4", 1)[0]
    for needle in ("활성 **39** / 만료 기록 **38**", "공식 확인 **14**", "미검증(제보만) **18**",
                   "만료 확인 중 **6**", "**error 0**", "warn **49**", "info **0**",
                   "PJ2KEBRAYSRM", "10M1NTRNR", "**D-1**"):
        assert needle in sec, needle


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in tests:
        try:
            if fn.__code__.co_argcount:
                with tempfile.TemporaryDirectory() as td:
                    fn(Path(td))
            else:
                fn()
            print("PASS", fn.__name__)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("FAIL", fn.__name__, "—", type(exc).__name__, exc)
    print(f"\n{len(tests) - failed} passed · {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
