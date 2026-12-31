"""196-A — 실버 팰리스 missions.json 별칭 120개(36행) 동기화 · PJ2KEBRAYSRM 만료 전환 패치 검증.

    python3 -m pytest tests/196a/ -v

검사 항목
  1. missions.json 스키마 정합성: 52행 · 13필드 · validate_missions_sheet 통과 · 중복 slug 0 ·
     행 내 중복 별칭(대소문자 무시) 0 · PII 0
  2. PR #346(193-A) 별칭 120개(36행) 1:1 일치 — 기존 별칭 순서 유지, 비별칭 필드 무변경(base source 대비
     스냅샷 해시), TSV 가 저장소에 있으면 36행 × 13열 완전 일치까지 재검증
  3. 통합검색(unified-search.ts) 규칙 이식 적중 검증 — 비번 · 암호 · 패스워드 · 콘도르 보스 등
  4. PJ2KEBRAYSRM 만료 전환 패치(196-A diff·2026-12-30 00:00 KST 적용분) — 219-A 기준선의 현재 SSOT(eb063335)는
     패치 적용 후 상태(ACTIVE 제외 · EXPIRED 최상단 · 12-30 00:00 error 0 · 활성 39/만료 38), diff 는 역적용→재적용 왕복으로 검증
  5. 문서 필수 사실 확인 — docs/196a-missions-json-aliases-sync.md · data/codes/patch-196a-*.md
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import unicodedata

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_missions_sheet as vms  # noqa: E402

MISSIONS = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
FIXTURE = ROOT / "tests" / "196a" / "expected_193a_aliases.json"
TSV = ROOT / "docs" / "193a-missions-aliases-patch.tsv"
TSV_SNAPSHOT = ROOT / "tests" / "196a" / "193a-missions-aliases-patch.tsv"
SSOT_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
PATCH_DIFF = ROOT / "data" / "codes" / "patch-196a-expire-pj2kebraysrm-2026-12-30.diff"
PATCH_DOC = ROOT / "data" / "codes" / "patch-196a-expire-pj2kebraysrm-2026-12-30.md"
# 254-A: 205-A 10M1NTRNR 만료 전환(2027-01-01 00:00 KST)이 추가 적용된 이중 상태.
PATCH_205A_DIFF = ROOT / "data" / "codes" / "patch-205a-expire-10m1ntrnr-2027-01-01.diff"
DOC = ROOT / "docs" / "196a-missions-json-aliases-sync.md"
AUDIT = ROOT / "scripts" / "coupon_audit.py"

BASE_SSOT_SHA = "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf"
PATCHED_SSOT_SHA = "eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b"
PATCHED_BOTH_SSOT_SHA = "2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f"  # 196-A + 205-A
# 261-A(2027-01-01 재점검): TSARITSA·HAPPYNEWYEAR 공식 추가 · QYJW 5종 만료 확정으로 SSOT 가 한 번 더 갱신됨.
SSOT_SHA_261A = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"
PATCH_DIFF_SHA = "1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb"
EXPECTED_TSV_SHA = "aca6ba75be513e9cbf6bd8d6cc673b526f705afd1d53867185f20ca5d5f0dd66"

EXPECTED_FIELDS = set(vms.ALL_COLUMNS)
LOCKBOX_7 = {
    "constabulary-safe",
    "lockbox-north-church",
    "lockbox-central-toroid",
    "lockbox-south-church",
    "lockbox-early-four",
    "safe-code-index",
    "lockbox-first-crown-riverside",
}

PII_PATTERNS = (
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),  # email
    re.compile(r"(?<!\d)01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)"),  # KR mobile
    re.compile(r"(?<!\d)\d{6}[-\s]?[1-4]\d{6}(?!\d)"),  # RRN-like
    re.compile(r"(?<!\d)\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}(?!\d)"),  # card-like
)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sheet() -> dict:
    return json.loads(MISSIONS.read_text(encoding="utf-8"))


def _rows() -> list[dict]:
    return _sheet()["rows"]


def _by_slug() -> dict[str, dict]:
    return {r["slug"]: r for r in _rows()}


def _fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- 1. 스키마 정합성
def test_missions_schema_52_rows_and_validity():
    sheet = _sheet()
    rows = sheet["rows"]
    assert len(rows) == 52
    assert vms.validate_sheet(sheet) == []
    slugs = [r["slug"] for r in rows]
    assert len(slugs) == len(set(slugs)) == 52, "중복 slug"
    assert sum(1 for r in rows if r["status"] == "published") == 52
    for r in rows:
        assert set(r.keys()) == EXPECTED_FIELDS, f"{r['slug']}: 필드 집합 불일치 {set(r) ^ EXPECTED_FIELDS}"
        aliases = r["aliases"]
        assert aliases and all(isinstance(a, str) and a.strip() for a in aliases), r["slug"]
        lowered = [a.strip().lower() for a in aliases]
        assert len(set(lowered)) == len(lowered), f"{r['slug']}: 행 내 별칭 중복(대소문자 무시)"
        assert vms.validate_row(r, 0) == [], r["slug"]


def test_no_pii_in_missions_json():
    raw = MISSIONS.read_text(encoding="utf-8")
    for pat in PII_PATTERNS:
        hits = pat.findall(raw)
        assert not hits, f"PII 패턴 {pat.pattern!r} 적중: {hits[:5]}"


# --------------------------------------------------------------------------- 2. 193-A 별칭 120개 1:1
def test_added_aliases_match_193a_snapshot_without_touching_other_fields():
    fx = _fixture()
    assert fx["total_rows"] == 52 and fx["patched_rows"] == 36 and fx["added_aliases"] == 120
    assert fx["base_commit"] == "870a7dadf58d3035704d613a2ed3777e74f6f070"
    assert fx["tsv_sha256"] == EXPECTED_TSV_SHA

    sheet = _sheet()
    meta = {k: v for k, v in sheet.items() if k != "rows"}
    assert _sha(json.dumps(meta, ensure_ascii=False, sort_keys=True, separators=(",", ":"))) == fx["top_meta_sha256"], (
        "최상위 메타(verified_at·checked_at·sources·status·note) 변경됨"
    )

    def canon(obj) -> str:
        return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    current = _by_slug()
    assert set(current) == set(fx["rows"]), "slug 목록 변경됨"
    added_total = 0
    patched = 0
    for slug, base in fx["rows"].items():
        row = current[slug]
        aliases = row["aliases"]
        n = base["base_alias_count"]
        # 비별칭 필드 무변경(base source 대비)
        non_alias = {k: v for k, v in row.items() if k != "aliases"}
        assert _sha(canon(non_alias)) == base["non_alias_sha256"], f"{slug}: 비별칭 필드 변경됨"
        # 기존 별칭 순서 유지(접두사 동일)
        assert _sha(json.dumps(aliases[:n], ensure_ascii=False)) == base["base_aliases_sha256"], (
            f"{slug}: 기존 별칭 순서/내용 변경됨"
        )
        assert aliases[n:] == base["added"], f"{slug}: 추가 별칭 불일치"
        if base["added"]:
            patched += 1
            added_total += len(base["added"])
            for a in base["added"]:
                assert a.strip() and "\n" not in a and "\t" not in a and "|" not in a
        else:
            assert len(aliases) == n, f"{slug}: 보강 없는 행의 별칭이 바뀜"
    assert patched == 36
    assert added_total == 120
    assert sum(len(r["aliases"]) for r in _rows()) == 620 + 120 == 740


def test_193a_tsv_exact_1_to_1():
    """PR #346(193-A) docs/193a-missions-aliases-patch.tsv 스냅샷(sha256 동일)과 36행 × 13열 1:1 완전 일치."""
    raw = TSV_SNAPSHOT.read_bytes()
    assert _sha_bytes(raw) == EXPECTED_TSV_SHA == _fixture()["tsv_sha256"]
    # PR #346 이 병합되어 저장소에 TSV 가 있으면 스냅샷과 바이트 동일까지 재확인
    if TSV.exists():
        assert _sha_bytes(TSV.read_bytes()) == EXPECTED_TSV_SHA
    records = list(csv.reader(io.StringIO(raw.decode("utf-8")), delimiter="\t"))
    header, recs = records[0], records[1:]
    assert header == list(vms.ALL_COLUMNS)
    assert len(recs) == 36
    tsv_rows = [dict(zip(header, rec)) for rec in recs]
    current = _by_slug()
    fx = _fixture()
    slugs = [r["slug"] for r in tsv_rows]
    assert len(slugs) == len(set(slugs))
    assert set(slugs) == {s for s, v in fx["rows"].items() if v["added"]}
    for tsv_row in tsv_rows:
        row = current[tsv_row["slug"]]
        assert tsv_row["aliases"].split("|") == row["aliases"], f"{tsv_row['slug']}: TSV 와 별칭 불일치"
        # TSV 의 비별칭 열도 현재 행과 동일
        converted = vms.from_sheet_row(tsv_row)
        for col in ("status", "slug", "title", "next_action", "location_or_requirement", "category", "tip"):
            assert converted.get(col) == row.get(col), f"{tsv_row['slug']}: {col} 불일치"
        assert converted.get("steps") == row.get("steps")
        assert str(converted.get("likes")) == str(row.get("likes"))


# --------------------------------------------------------------------------- 3. 통합검색 규칙 적중
def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", str(value)).lower().split())


def _compact(value: str) -> str:
    return "".join(ch for ch in _normalize(value) if ch.isalnum())


def _words(value: str) -> list[str]:
    out = []
    for w in _normalize(value).split(" "):
        c = "".join(ch for ch in w if ch.isalnum())
        if c:
            out.append(c)
    return out


def _clip(text: str, n: int = 120) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def _mission_items() -> list[dict]:
    """unified-search.ts buildSilverPalaceMissionItems 와 같은 색인 필드 구성."""
    items = []
    for r in _rows():
        if r.get("status") != "published":
            continue
        subtitle = _clip(
            " · ".join(x for x in (r.get("category", ""), r.get("location_or_requirement", "")) if x.strip())
            or r.get("next_action", "")
        )
        aliases = [a for a in (list(r.get("aliases") or []) + [r.get("slug", ""), r.get("next_action", "")]) if a]
        items.append({"slug": r["slug"], "title": r["title"], "subtitle": subtitle, "aliases": aliases})
    return items


def _match(item: dict, query: str):
    """unified-search.ts matchPreparedItem 의 1~3단계(비초성 질의) 이식."""
    q = _normalize(query)
    qs = _compact(q)
    tokens = _words(q)
    if not qs:
        return None
    title_squish = _compact(item["title"])
    alias_squishes = [_compact(a) for a in item["aliases"] if _compact(a)]
    sub_squish = _compact(item["subtitle"])
    if title_squish == qs:
        return (1, "exact", "title")
    if qs in alias_squishes:
        return (1, "exact", "alias")
    if title_squish.startswith(qs):
        return (2, "prefix", "title")
    if any(a.startswith(qs) for a in alias_squishes):
        return (2, "prefix", "alias")
    if sub_squish.startswith(qs):
        return (2, "prefix", "subtitle")
    if len(tokens) > 1:
        all_words = _words(item["title"]) + [w for a in item["aliases"] for w in _words(a)]
        if all(any(w == t or w.startswith(t) for w in all_words) for t in tokens):
            return (2, "prefix", "alias")
    if qs in title_squish:
        return (3, "partial", "title")
    if any(qs in a for a in alias_squishes):
        return (3, "partial", "alias")
    if qs in sub_squish:
        return (3, "partial", "subtitle")
    if len(tokens) > 1:
        haystack = " ".join([title_squish, *alias_squishes, sub_squish])
        if all(t in haystack for t in tokens):
            return (3, "partial", "title")
    return None


def _hits(query: str) -> dict[str, tuple]:
    out = {}
    for item in _mission_items():
        m = _match(item, query)
        if m:
            out[item["slug"]] = m
    return out


def test_abbreviation_and_boss_queries_hit():
    # 금고 '비번'·'암호'·'패스워드' — 금고 7행 exact alias (보강 전 0건이던 핵심 0건 검색어)
    for q in ("비번", "암호", "패스워드"):
        hits = _hits(q)
        assert set(hits) == LOCKBOX_7, f"{q}: {sorted(hits)}"
        assert all(hits[s] == (1, "exact", "alias") for s in LOCKBOX_7), q
    # '콘도르 보스' — 보스 별칭 추가로 boss-bloodweeper-vulture 적중
    hits = _hits("콘도르 보스")
    assert "boss-bloodweeper-vulture" in hits
    assert hits["boss-bloodweeper-vulture"][0] == 2 and hits["boss-bloodweeper-vulture"][2] == "alias"
    # 기타 대표 줄임말·표기 변형·단서 문구
    assert "the-peak-airship" in _hits("에버모어 비행선 보스")
    assert "lockbox-north-church" in _hits("노스 처치 쿼터")
    assert "lockbox-central-toroid" in _hits("스패로우 포스트")
    assert _hits("의자").get("lockbox-central-toroid", (0,))[0] == 1
    assert "set-role-matrix" in _hits("투 서브 앤 프로텍트")
    assert {"constabulary-safe", "safe-code-index"} <= set(_hits("금고 번호"))


# --------------------------------------------------------------------------- 4. PJ2KEBRAYSRM 전환 패치
def _audit(data_path: pathlib.Path | None, as_of: str, strict: bool = False) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(AUDIT), "--as-of", as_of, "--json"]
    if data_path is not None:
        cmd += ["--data", str(data_path)]
    if strict:
        cmd += ["--strict"]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=120)


def test_current_ssot_expired_after_2026_12_30_midnight():
    """#384(2026-12-30 00:00 KST)에서 PJ2KEBRAYSRM 이 ACTIVE→EXPIRED 로 전환됐다 — SSOT eb063335 · ACTIVE 제외 · 12-30 00:00 error 0 · 39/38."""
    live_sha = _sha_bytes(SSOT_JS.read_bytes())
    assert live_sha in (PATCHED_SSOT_SHA, PATCHED_BOTH_SSOT_SHA, SSOT_SHA_261A), f"SSOT 가 196-A 적용본(eb063335) 계열/261-A 재점검본과 다름: {live_sha}"
    js = SSOT_JS.read_text(encoding="utf-8")
    active_block = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    expired_block = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
    ten_active = '"code": "10M1NTRNR"' in active_block
    assert '"code": "PJ2KEBRAYSRM"' not in active_block
    dead_lines = [ln for ln in expired_block.splitlines() if '"code": "PJ2KEBRAYSRM"' in ln]
    assert len(dead_lines) == 1
    dead = dead_lines[0]
    assert '"s": "dead"' in dead
    assert '"expireDate": "2026-12-29"' in dead and '"ends": "2026-12-29"' in dead
    assert '"reward": "원석 60 · 모험가의 경험 5"' in dead
    assert '"src": "https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM"' in dead
    assert "2026-12-30 00:00 KST 만료 처리" in dead
    # 2026-12-30 00:00 KST → error 0 · 활성 39 / 만료 38 · strict exit 0 (12-29 23:59 도 error 0)
    r = _audit(None, "2026-12-30 00:00", strict=True)
    assert r.returncode == 0, r.stdout
    report = json.loads(r.stdout)
    assert report["summary"]["errors"] == 0
    if live_sha == SSOT_SHA_261A:
        exp_active, exp_expired = 35, 44  # 261-A 재점검 현행
    else:
        exp_active, exp_expired = (39, 38) if ten_active else (38, 39)
    assert report["dataset"]["active_total"] == exp_active and report["dataset"]["expired_total"] == exp_expired
    assert not any(f.get("rule") == "R3" and "PJ2KEBRAYSRM" in str(f.get("message", "")) for f in report["findings"])
    assert _audit(None, "2026-12-29 23:59", strict=True).returncode == 0


def test_coupon_patch_diff_applies_and_audits_clean_after_expiry(tmp_path):
    """196-A diff 는 무수정 — 현재 SSOT(eb063335)에서 역적용하면 기준본(c02c8470), 다시 적용하면 적용본으로 돌아온다."""
    assert PATCH_DIFF.exists() and PATCH_DOC.exists()
    diff_bytes = PATCH_DIFF.read_bytes()
    assert _sha_bytes(diff_bytes) == PATCH_DIFF_SHA
    live_sha = _sha_bytes(SSOT_JS.read_bytes())
    assert live_sha in (PATCHED_SSOT_SHA, PATCHED_BOTH_SSOT_SHA, SSOT_SHA_261A)

    if live_sha == SSOT_SHA_261A:
        # 261-A(2027-01-01 재점검): 옛 196-A 도는 문맥이 바뀌어 재적용 대상이 아니다.
        # 현재 SSOT 에서 PJ2KEBRAYSRM 만료 전환 결과(ACTIVE 제외 · EXPIRED dead)와 감사 정합만 확인한다.
        live_js = SSOT_JS.read_text(encoding="utf-8")
        active_block = live_js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
        expired_block = live_js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
        assert '"code": "PJ2KEBRAYSRM"' not in active_block
        dead_lines = [ln for ln in expired_block.splitlines() if '"code": "PJ2KEBRAYSRM"' in ln]
        assert len(dead_lines) == 1 and '"s": "dead"' in dead_lines[0]
        for needle in ('"expireDate": "2026-12-29"', '"ends": "2026-12-29"',
                       '"reward": "원석 60 · 모험가의 경험 5"',
                       '"src": "https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM"',
                       "2026-12-30 00:00 KST 만료 처리"):
            assert needle in dead_lines[0], needle
        r = _audit(None, "2026-12-30 00:00")
        report = json.loads(r.stdout)
        assert report["summary"]["errors"] == 0, [f for f in report["findings"] if f.get("level") == "error"]
        assert report["dataset"]["active_total"] == 35 and report["dataset"]["expired_total"] == 44
        assert not any(f.get("rule") == "R3" and "PJ2KEBRAYSRM" in str(f.get("message", "")) for f in report["findings"])
        assert _audit(None, "2026-12-30 00:00", strict=True).returncode == 0
        assert json.loads(_audit(None, "2026-12-29 23:59").stdout)["summary"]["errors"] == 0
        changed_minus = [ln for ln in diff_bytes.decode("utf-8").splitlines() if ln.startswith("-") and not ln.startswith("---")]
        changed_plus = [ln for ln in diff_bytes.decode("utf-8").splitlines() if ln.startswith("+") and not ln.startswith("+++")]
        assert len(changed_minus) == 1 and len(changed_plus) == 1
        return

    # 임시 사본에서 역적용(기준본 복원) → 다시 적용(저장소 site/** 무수정)
    target_dir = tmp_path / "site" / "static" / "js"
    target_dir.mkdir(parents=True)
    shutil.copyfile(SSOT_JS, target_dir / "nexa-shared-data.js")
    subprocess.run(["git", "init", "-q", "."], cwd=tmp_path, check=True)
    copy = target_dir / "nexa-shared-data.js"
    if live_sha == PATCHED_BOTH_SSOT_SHA:
        rev205 = subprocess.run(["git", "apply", "--reverse", str(PATCH_205A_DIFF)], cwd=tmp_path, capture_output=True, text=True)
        assert rev205.returncode == 0, f"205-A 역적용 실패: {rev205.stderr}"
        assert _sha_bytes(copy.read_bytes()) == PATCHED_SSOT_SHA
    rev = subprocess.run(["git", "apply", "--reverse", str(PATCH_DIFF)], cwd=tmp_path, capture_output=True, text=True)
    assert rev.returncode == 0, f"git apply --reverse 실패: {rev.stderr}"
    assert _sha_bytes(copy.read_bytes()) == BASE_SSOT_SHA
    apply = subprocess.run(["git", "apply", str(PATCH_DIFF)], cwd=tmp_path, capture_output=True, text=True)
    assert apply.returncode == 0, f"git apply 실패: {apply.stderr}"
    assert _sha_bytes(copy.read_bytes()) == PATCHED_SSOT_SHA

    # 패치 결과 구조: ACTIVE 에서 빠지고 EXPIRED 에 s=dead 로 들어옴(만료일·보상·src 유지)
    patched_js = copy.read_text(encoding="utf-8")
    active_block = patched_js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    expired_block = patched_js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
    assert '"code": "PJ2KEBRAYSRM"' not in active_block
    dead_lines = [ln for ln in expired_block.splitlines() if '"code": "PJ2KEBRAYSRM"' in ln]
    assert len(dead_lines) == 1
    dead = dead_lines[0]
    assert '"s": "dead"' in dead
    assert '"expireDate": "2026-12-29"' in dead and '"ends": "2026-12-29"' in dead
    assert '"reward": "원석 60 · 모험가의 경험 5"' in dead
    assert '"src": "https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM"' in dead
    assert "2026-12-30 00:00 KST 만료 처리" in dead

    # 시뮬레이션: 2026-12-30 00:00 KST → error 0 · 활성 39 / 만료 38 · strict exit 0
    r = _audit(copy, "2026-12-30 00:00")
    report = json.loads(r.stdout)
    assert report["summary"]["errors"] == 0, [f for f in report["findings"] if f.get("level") == "error"]
    assert report["dataset"]["active_total"] == 39
    assert report["dataset"]["expired_total"] == 38
    assert not any(f.get("rule") == "R3" and "PJ2KEBRAYSRM" in str(f.get("message", "")) for f in report["findings"])
    assert _audit(copy, "2026-12-30 00:00", strict=True).returncode == 0
    # 패치 후 12-29 23:59 은 error 0
    r2 = json.loads(_audit(copy, "2026-12-29 23:59").stdout)
    assert r2["summary"]["errors"] == 0

    # diff 는 정확히 2줄 변경(ACTIVE 1줄 제거 + EXPIRED 1줄 추가)
    changed_minus = [ln for ln in diff_bytes.decode("utf-8").splitlines() if ln.startswith("-") and not ln.startswith("---")]
    changed_plus = [ln for ln in diff_bytes.decode("utf-8").splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    assert len(changed_minus) == 1 and len(changed_plus) == 1


# --------------------------------------------------------------------------- 5. 문서 필수 사실
def test_patch_doc_has_required_facts():
    text = PATCH_DOC.read_text(encoding="utf-8")
    for needle in (
        "2026-12-30 00:00 KST",
        "2026-12-29 23:59",
        '--as-of "2026-12-30 00:00" --strict',
        "git apply",
        "site/static/js/nexa-shared-data.js",
        BASE_SSOT_SHA,
        PATCHED_SSOT_SHA,
        PATCH_DIFF_SHA,
        "R3 genshin:PJ2KEBRAYSRM",
        "39 / 38",
        "error 0",
        "git checkout -- site/static/js/nexa-shared-data.js",
        "g-code2",
        "아직 적용하지 않았습니다",
        "site/**` 무수정",
        "data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff",
    ):
        assert needle in text, f"패치 문서 누락: {needle!r}"


def test_196a_doc_has_required_summary_and_links():
    text = DOC.read_text(encoding="utf-8")
    for needle in (
        "**52**",
        "**36행**",
        "**120개**",
        "**0건**",
        "870a7dadf58d3035704d613a2ed3777e74f6f070",
        EXPECTED_TSV_SHA,
        "57438cf2f44a3e5096f76764ff467d9bc706a823e064422139fd9eed96b0f506",
        "70ce3277e757f64bedb95a45e26ece1da951f240db68944eead29a658f2310af",
        "prebuild",
        "sync-search-data.mjs",
        "PR #349",
        "PR #346",
        "data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.md",
        "data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff",
        "비별칭 필드 변경",
        "가짜 공략",
        "PJ2KEBRAYSRM",
    ):
        assert needle in text, f"196-A 문서 누락: {needle!r}"
