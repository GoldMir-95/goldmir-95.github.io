"""127-A 회귀 테스트 — 열린 PR 통합·실데이터 정합성·dist 전환 계획.

    python3 -m pytest tests/127a/test_127a_core_data_and_dist_plan.py -v

검사 항목
  1. 실버 팰리스 임무 검색(초성·별칭·키워드) — 허브 실제 JS(quickjs) 와 파이썬 포팅 대조.
     질의 20종 이상, `ㅅㄱㅅㅎ`(사고 실험) 3건 매칭 · `ㅅㄱㅌ` 0건(기준선 힌트 오타).
  2. 만료 임박(D-7) 쿠폰 D-day 재계산 — 2026-12-26 기준
     `PJ2KEBRAYSRM` D-3 · `10M1NTRNR` D-5, `scripts/coupon_audit.py --as-of` R5/R6 판정.
  3. LoL·TFT 기준일 정합성 — 허브 인라인 JSON ↔ `data/patch-pipeline.json` ↔ `data/apps.json`.
  4. 문서 `docs/127a-integration-sequence-and-data-audit.md` 핵심 섹션(§1~§4) 존재.
  5. (조건부) PR #241/#243 통합 뒤 `data/tft/meta.json` 의 low-confidence 항목 = qiyana 1건.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
from datetime import date

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC_PATH = ROOT / "docs" / "127a-integration-sequence-and-data-audit.md"
SP_HUB = ROOT / "site" / "extra" / "silver-palace" / "index.html"
MISSIONS_PATH = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
SHARED_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
TFT_HUB = ROOT / "site" / "extra" / "tft" / "index.html"
TFT_META = ROOT / "data" / "tft" / "meta.json"
PIPELINE_PATH = ROOT / "data" / "patch-pipeline.json"
APPS_PATH = ROOT / "data" / "apps.json"
COUPON_AUDIT = ROOT / "scripts" / "coupon_audit.py"

AS_OF = date(2026, 12, 26)              # 127-A 기준일 (2026-12-26 KST)
AS_OF_TEXT = "2026-12-26 13:45"
ROWS = json.loads(MISSIONS_PATH.read_text(encoding="utf-8"))["rows"]


# --------------------------------------------------------------------------- #
# 공통 헬퍼
# --------------------------------------------------------------------------- #
def _extract_json_block(html: str, script_id: str) -> dict:
    m = re.search(
        r'<script id="' + re.escape(script_id) + r'" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    assert m, f"#{script_id} JSON 블록 없음"
    return json.loads(m.group(1))


def _dday(expire: str, as_of: date = AS_OF) -> int:
    """만료일(YYYY-MM-DD) − 기준일 일수. D-3 → 3, 당일 → 0, 경과 → 음수."""
    y, m, d = (int(x) for x in expire.split("-"))
    return (date(y, m, d) - as_of).days


def _ssot_coupon_line(code: str) -> str:
    for line in SHARED_JS.read_text(encoding="utf-8").splitlines():
        if f'"code": "{code}"' in line:
            return line
    raise AssertionError(f"SSOT 에 {code} 없음")


def _ssot_expiry(code: str) -> str:
    m = re.search(r'"expireDate": "(\d{4}-\d{2}-\d{2})"', _ssot_coupon_line(code))
    assert m, f"{code}: expireDate 없음"
    return m.group(1)


# --------------------------------------------------------------------------- #
# 1. 실버 팰리스 초성·별칭 검색 — 허브 JS(quickjs) ↔ 파이썬 포팅
# --------------------------------------------------------------------------- #
CHOSEONG = [
    "ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ",
    "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
]


def _norm(text: str) -> str:
    return " ".join(str(text or "").strip().split()).lower()


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", _norm(text))


def _to_choseong(text: str) -> str:
    out = []
    for ch in _compact(text):
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            out.append(CHOSEONG[(code - 0xAC00) // 588])
        else:
            out.append(ch)
    return "".join(out)


def _is_choseong(text: str) -> bool:
    compacted = _compact(text)
    return bool(compacted) and all("ㄱ" <= ch <= "ㅎ" for ch in compacted)


def search_py(missions: list[dict], raw_q: str) -> list[dict]:
    """허브 `searchMissions()` 와 같은 규칙의 파이썬 포팅(순위 1 제목 일치 · 2 제목 포함 · 3 별칭)."""
    nq, cq = _norm(raw_q), _compact(raw_q)
    if not cq:
        return [{"slug": m["slug"], "rank": 1} for m in missions]
    choseong = _is_choseong(cq)
    out: list[dict] = []
    for mission in missions:
        nt, ct = _norm(mission["title"]), _compact(mission["title"])
        if nt == nq or ct == cq:
            out.append({"slug": mission["slug"], "rank": 1})
            continue
        if nt.find(nq) >= 0 or ct.find(cq) >= 0 or (choseong and cq in _to_choseong(mission["title"])):
            out.append({"slug": mission["slug"], "rank": 2})
            continue
        for alias in mission.get("aliases", []):
            if (
                _norm(alias).find(nq) >= 0
                or _compact(alias).find(cq) >= 0
                or (choseong and cq in _to_choseong(alias))
            ):
                out.append({"slug": mission["slug"], "rank": 3})
                break
    return out


def _hub_search_js() -> str:
    html = SP_HUB.read_text(encoding="utf-8")
    start = html.index("const CHOSEONG = [")
    end = html.index("function isChoseongQuery", start)
    end = html.index("\n", end) + 1
    search_start = html.index("function getPublishedMissions()", end)
    search_end = html.index("function isMissionCompleted", search_start)
    return html[start:end] + "\n" + html[search_start:search_end]


def _hub_ctx():
    quickjs = pytest.importorskip("quickjs")
    ctx = quickjs.Context()
    ctx.eval("var sheetRows = " + json.dumps(ROWS, ensure_ascii=False) + ";")
    ctx.eval(_hub_search_js())
    return ctx


def _js_search(ctx, query: str) -> list[tuple[str, int]]:
    raw = ctx.eval(
        "JSON.stringify(searchMissions(getPublishedMissions(), "
        + json.dumps(query, ensure_ascii=False)
        + ").map(x => [x.mission.slug, x.rank]))"
    )
    return sorted((slug, int(rank)) for slug, rank in json.loads(raw))


# (질의, 기대 slug, 분류) — 초성 12 + 키워드·별칭·화면 문구 12 = 24종
SEARCH_LOOKUPS = [
    ("ㅅㄱㅅㅎ", "boss-thought-experiment-10", "초성(사고 실험)"),
    ("ㅅㄷㄹㄹ", "boss-cinderella", "초성"),
    ("ㅋㅅㅌㅂㄹㄹ", "boss-rex", "초성"),
    ("ㄱㄹㄱㅁㅁ", "constabulary-safe", "초성"),
    ("ㅅㄱㅍㅇ", "case-file-clues", "초성"),
    ("ㅇㅂㅁㅇ", "the-peak-airship", "초성"),
    ("ㅈㅇㄷ", "resurrection-mystery", "초성"),
    ("ㅁㄷㅇ", "lockbox-early-four", "초성"),
    ("ㄱㄹㅌ", "boss-glutton", "초성"),
    ("ㅍㄹㄹㄱ", "the-peak-airship", "초성"),
    ("ㅁㅎㄱ", "boss-soulless-knight", "초성"),
    ("ㅂㅁㅂㅎ", "constabulary-safe", "초성"),
    ("사고 실험", "boss-thought-experiment-10", "키워드"),
    ("생각 실험", "boss-thought-experiment-10", "별칭"),
    ("금고", "constabulary-safe", "키워드"),
    ("렉스", "boss-rex", "키워드"),
    ("신데렐라", "boss-cinderella", "키워드"),
    ("글러튼", "boss-glutton", "키워드"),
    ("리프트웨이", "silvernia-movement", "키워드"),
    ("무혼 경", "boss-soulless-knight", "키워드"),
    ("프롤로그", "the-peak-airship", "키워드"),
    ("비밀번호", "constabulary-safe", "키워드"),
    ("자물쇠", "lockpick-quality", "키워드"),
    ("축제 광장", "act1-the-return", "화면 문구"),
]


@pytest.mark.parametrize("query,expected,category", SEARCH_LOOKUPS)
def test_silver_palace_search_js_matches_python_and_expected(query, expected, category):
    ctx = _hub_ctx()
    js_results = _js_search(ctx, query)
    py_results = sorted((r["slug"], int(r["rank"])) for r in search_py(ROWS, query))
    assert js_results == py_results, f"[{category}] JS↔Python 불일치: {query!r} → {js_results} / {py_results}"
    slugs = [s for s, _ in js_results]
    assert expected in slugs, f"[{category}] {query!r} → {slugs}"
    expected_rank = min(r for s, r in js_results if s == expected)
    assert expected_rank == min(r for _, r in js_results), f"[{category}] {query!r}: {expected} 최하위 rank"


def test_silver_palace_choseong_hint_candidate_and_typo():
    ctx = _hub_ctx()
    hits = _js_search(ctx, "ㅅㄱㅅㅎ")
    assert sorted(s for s, _ in hits) == [
        "boss-savage-enforcer",
        "boss-thought-experiment-10",
        "thought-experiment-basics",
    ], hits
    assert len(hits) == 3
    assert _js_search(ctx, "ㅅㄱㅌ") == [], "오타 초성 ㅅㄱㅌ 는 0건이어야 한다(기준선 힌트 결함)"


def test_silver_palace_hint_kbd_matches_when_fixed():
    """기준선(708c247a) 힌트는 ㅅㄱㅌ(0건) — PR #238/#243 에서 ㅅㄱㅅㅎ 로 교체된다."""
    html = SP_HUB.read_text(encoding="utf-8")
    m = re.search(r"초성 검색\s*<kbd>([^<]+)</kbd>", html)
    assert m, "실버 팰리스 초성 검색 힌트 <kbd> 없음"
    hint = m.group(1).strip()
    assert hint in {"ㅅㄱㅅㅎ", "ㅅㄱㅌ"}, hint
    if hint == "ㅅㄱㅅㅎ":
        ctx = _hub_ctx()
        assert len(_js_search(ctx, hint)) == 3, "힌트 ㅅㄱㅅㅎ 가 3건과 매칭돼야 한다"


# --------------------------------------------------------------------------- #
# 2. 만료 임박(D-7) 쿠폰 D-day 재계산 (2026-12-26 기준)
# --------------------------------------------------------------------------- #
def test_dday_formula_boundaries():
    assert _dday("2026-12-29", date(2026, 12, 26)) == 3   # PJ2KEBRAYSRM
    assert _dday("2026-12-31", date(2026, 12, 26)) == 5   # 10M1NTRNR
    assert _dday("2026-12-29", date(2026, 12, 29)) == 0   # 당일 D-0
    assert _dday("2026-12-29", date(2026, 12, 30)) == -1  # 경과
    assert _dday("2026-12-26", date(2026, 12, 26)) == 0
    assert _dday("2027-01-05", date(2026, 12, 26)) == 10  # D-7 밖


def test_ssot_expiring_coupons_dday_2026_12_26():
    assert _ssot_expiry("PJ2KEBRAYSRM") == "2026-12-29"
    assert _ssot_expiry("10M1NTRNR") == "2026-12-31"
    assert _dday(_ssot_expiry("PJ2KEBRAYSRM")) == 3
    assert _dday(_ssot_expiry("10M1NTRNR")) == 5
    assert '"s": "official"' in _ssot_coupon_line("PJ2KEBRAYSRM")
    assert '"s": "reported"' in _ssot_coupon_line("10M1NTRNR")  # 미검증 유지


def test_coupon_audit_r5_r6_at_2026_12_26():
    proc = subprocess.run(
        [sys.executable, str(COUPON_AUDIT), "--as-of", AS_OF_TEXT, "--json"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert proc.returncode == 0, proc.stderr[-800:]
    payload = json.loads(proc.stdout)
    assert payload["as_of"] == f"{AS_OF_TEXT} KST"
    assert payload["summary"]["errors"] == 0

    by_rule_code = {(f.get("rule"), f.get("code")): f for f in payload["findings"] if f.get("code")}
    r5 = by_rule_code.get(("R5", "PJ2KEBRAYSRM"))
    r6 = by_rule_code.get(("R6", "10M1NTRNR"))
    assert r5 is not None and r5["dday"] == 3, "PJ2KEBRAYSRM 은 D-3(R5 긴급) 이어야 한다"
    assert r6 is not None and r6["dday"] == 5, "10M1NTRNR 은 D-5(R6 임박) 이어야 한다"
    assert ("R8", "10M1NTRNR") in by_rule_code, "10M1NTRNR 은 미검증(제보만) 표기를 유지한다"

    calendar = {f.get("id"): f["dday"] for f in payload["findings"] if f.get("rule") == "C1"}
    assert calendar.get("g-code2") == 4   # PJ2KEBRAYSRM 만료(캘린더 12-30)
    assert calendar.get("g-quest") == 5   # 7.3 Discord Quest 12-31 00:59
    assert calendar.get("k-code") == 5    # 10M1NTRNR 만료 12-31
    assert calendar.get("k-gc") == 2      # 글로벌 챌린지 종료 12-28 10:59


# --------------------------------------------------------------------------- #
# 3. LoL·TFT 기준일 정합성 (허브 ↔ patch-pipeline ↔ apps)
# --------------------------------------------------------------------------- #
def test_lol_basis_date_and_registry_consistency():
    lol = _extract_json_block(LOL_HUB.read_text(encoding="utf-8"), "lol-data")
    pipeline = json.loads(PIPELINE_PATH.read_text(encoding="utf-8"))["games"]["lol"]

    # 140-A: LoL 기준일 2026-12-15 → 2026-12-26 동기화(공식 26.24 패치 변동 없음 재확인)
    assert lol["dataChecked"]["date"] == "2026-12-26"
    assert lol["dataChecked"]["checked_at"] == "2026-12-26"
    assert lol["dataChecked"]["patch"] == "26.24"
    assert lol["version"] == "16.24.1"
    assert pipeline["checked_at"] == lol["dataChecked"]["date"]
    assert pipeline["version"] == lol["dataChecked"]["patch"]
    assert pipeline["stale_after_days"] == 14
    assert pipeline["next_patch_at"] == "2027-01-07"

    age = (AS_OF - date(2026, 12, 26)).days
    assert age == 0 and age <= pipeline["stale_after_days"], "LoL 기준일 당일 확인 — 임계(14일) 안"

    # 허브 본문 기준일 표기도 dataChecked.date 와 같은 날이어야 한다
    html = LOL_HUB.read_text(encoding="utf-8")
    assert "KR · 2026-12-26 확인" in html
    assert "데이터 확인 <b>2026-12-26</b>" in html


def test_tft_basis_date_matches_registry_and_apps():
    tft = _extract_json_block(TFT_HUB.read_text(encoding="utf-8"), "tft-data")
    pipeline = json.loads(PIPELINE_PATH.read_text(encoding="utf-8"))["games"]["tft"]
    apps = json.loads(APPS_PATH.read_text(encoding="utf-8"))["apps"]

    checked = tft["patch"]["checked"]
    assert tft["patch"]["currentVersion"] == "19.2" == pipeline["version"]
    assert checked == pipeline["checked_at"], "TFT 허브 확인일 ↔ patch-pipeline.checked_at"
    assert apps["tft"]["updated"] == checked, "apps.json tft.updated ↔ TFT 허브 확인일"
    assert checked in {"2026-12-20", "2026-12-26"}, checked  # 통합(#241/#243) 전 12-20 · 후 12-26


def test_apps_json_basis_dates_match_or_known_baseline_mismatch():
    apps = json.loads(APPS_PATH.read_text(encoding="utf-8"))["apps"]
    pipeline = json.loads(PIPELINE_PATH.read_text(encoding="utf-8"))["games"]
    lol = _extract_json_block(LOL_HUB.read_text(encoding="utf-8"), "lol-data")

    # 패치 파이프라인 레지스트리 ↔ 허브 기준일은 항상 일치한다
    assert pipeline["lol"]["checked_at"] == lol["dataChecked"]["date"]
    assert pipeline["tft"]["checked_at"] == _extract_json_block(
        TFT_HUB.read_text(encoding="utf-8"), "tft-data"
    )["patch"]["checked"]

    # apps.json 불일치는 기준선(708c247a)의 알려진 값 2026-12-20 뿐이다(#238/#243 통합 후 자동 일치)
    for slug, hub_date in (
        ("lol", lol["dataChecked"]["date"]),
        ("arc-raiders", pipeline["arc-raiders"]["checked_at"]),
    ):
        updated = apps[slug]["updated"]
        if updated != hub_date:
            assert updated == "2026-12-20", f"{slug}: apps.updated {updated} ≠ 허브 기준일 {hub_date}"


@pytest.mark.skipif(not TFT_META.exists(), reason="PR #241/#243 통합 전 — data/tft/meta.json 없음")
def test_tft_meta_low_confidence_only_qiyana():
    meta = json.loads(TFT_META.read_text(encoding="utf-8"))
    decks = meta["decks"]
    assert len(decks) == 11
    confs = {d["id"]: d["stats_source"]["match"]["confidence"] for d in decks}
    assert confs["qiyana"] == "low"
    assert [k for k, v in confs.items() if v != "high"] == ["qiyana"]
    q = next(d for d in decks if d["id"] == "qiyana")
    match = q["stats_source"]["match"]
    assert match["roster_overlap"] == "4/8" and match["jaccard"] == 0.364
    assert match["provisional"] is True
    assert q["stats_source"]["comp_name"] == "무법자 키아나 리롤"
    assert any("low" in u and "qiyana" in u for u in meta["audit"]["unverified"])


# --------------------------------------------------------------------------- #
# 4. 문서 핵심 섹션
# --------------------------------------------------------------------------- #
def test_document_exists_and_has_core_sections():
    assert DOC_PATH.exists(), "docs/127a-integration-sequence-and-data-audit.md 없음"
    doc = DOC_PATH.read_text(encoding="utf-8")

    for heading in (
        "## 0. 결과 요약",
        "## 1. 열린 PR 통합 충돌 사전 검증",
        "## 2. TFT 실데이터 정합성",
        "## 3. LoL 증바람 · 실버 팰리스 · 쿠폰 정합성",
        "## 4. 커밋된 `dist/` 정리 전환 계획",
        "### 1.5 확정 병합 시퀀스",
        "### 2.2 `docs/126a-sync-tft-meta.workflow.yml` 운영 활성화 체크리스트",
        "### 4.2 전환 절차",
    ):
        assert heading in doc, heading

    for token in (
        "git merge-tree",            # 충돌 사전 검증 방법
        "0/24",                      # 단독 순차 병합 전수 시뮬레이션
        "PR #243",                   # 통합 PR
        "060659cc", "991d206", "67b5c32",   # #243 커밋 3개(127-B · 128~131-B 포함)
        "충돌 0",                    # #243 ↔ source / #242
        "integ/238-241",
        "ㅅㄱㅅㅎ",                  # 실버 팰리스 초성
        "PJ2KEBRAYSRM", "10M1NTRNR", "D-3", "D-5",
        "2026-12-15", "2027-01-07", "27.1",
        "d6d1e97e", "git rm -r --cached dist", ".gitignore",
        "롤백",
    ):
        assert token in doc, f"문서에 핵심 토큰 누락: {token}"

    assert "병합·운영 배포 없음" in doc
    assert "실행 없음" in doc or "미실행" in doc
