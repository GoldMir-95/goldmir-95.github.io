"""115-A 회귀 테스트 — 실버 팰리스 missions 10열 시트 스키마 정합성 · 초반 임무 별칭.

    python3 -m pytest tests/115a/test_115a_missions_schema.py -v

검사 항목
  1. 실제 `missions.json` 52행: 10열 전부 존재 · 13필드 손실 없는 왕복 변환 · 필수값 누락 0 ·
     `slug` 중복 0 · `verified_at` ISO 날짜 · `source_url` URL · 상태 분포(published 52 · draft 0)
  2. 합성 샘플: `draft` 는 외부 노출에서 제외되고 `published` 만 통과 · `slug` 중복 차단 ·
     필수값 누락/빈 문자열 차단 · 상태/목록/날짜/URL/확장 열 오류 검출
  3. 초반 임무·화면 문구 별칭 조회: 파이썬 포팅과 허브 실제 JS(quickjs, 있으면)로 대조
  4. CLI 종료 코드(정상 0 · 오류 1)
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
import validate_missions_sheet as vms  # noqa: E402

MISSIONS_PATH = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
HUB_HTML = ROOT / "site" / "extra" / "silver-palace" / "index.html"
SCRIPT = ROOT / "scripts" / "validate_missions_sheet.py"

SHEET = json.loads(MISSIONS_PATH.read_text(encoding="utf-8"))
ROWS = SHEET["rows"]

EXPECTED_10 = (
    "status", "slug", "title", "aliases", "next_action",
    "location_or_requirement", "steps", "game_version", "verified_at", "source_url",
)
REQUIRED_10 = (
    "status", "slug", "title", "next_action",
    "location_or_requirement", "steps", "game_version", "verified_at",
)
EARLY_SLUGS = (
    "constabulary-safe", "the-peak-airship", "case-file-clues", "assistant-red-rose",
    "the-dead-scene", "all-becomes-clear", "resurrection-mystery",
    "boss-vita-et-mors", "boss-rex", "lockbox-early-four", "act1-the-return",
)


def make_row(slug: str = "sample-one", **over) -> dict:
    """검증을 통과하는 최소 합성 행(10열 + 확장 3열)."""
    row = {
        "slug": slug,
        "status": "published",
        "category": "단서",
        "title": "샘플 임무",
        "aliases": ["샘플"],
        "next_action": "다음 행동",
        "location_or_requirement": "샘플 장소",
        "steps": ["단계 1"],
        "game_version": "1.0",
        "verified_at": "2026-12-15",
        "source_url": "https://example.com/missions",
        "tip": "샘플 팁",
        "likes": 0,
    }
    row.update(over)
    return row


def make_sheet(*rows: dict) -> dict:
    return {"verified_at": "2026-12-15", "status": "published", "note": "합성 테스트 시트", "rows": list(rows)}


# --------------------------------------------------------------------------- 1. 실제 데이터
def test_sheet_columns_match_10_column_spec():
    assert vms.SHEET_COLUMNS == EXPECTED_10
    assert vms.EXTRA_COLUMNS == ("category", "tip", "likes")
    assert vms.ALL_COLUMNS == EXPECTED_10 + ("category", "tip", "likes")


def test_real_missions_all_rows_lossless_10_columns():
    assert len(ROWS) == 52
    assert vms.validate_sheet(SHEET) == []
    for index, row in enumerate(ROWS):
        for col in EXPECTED_10:
            assert col in row, f"rows[{index}] {row.get('slug')}: 10열 '{col}' 누락"
        for col in vms.ALL_COLUMNS:
            assert col in row, f"rows[{index}] {row.get('slug')}: 13필드 '{col}' 누락"
        sheet_row = vms.to_sheet_row(row)
        assert list(sheet_row)[:13] == list(vms.ALL_COLUMNS)
        assert all(isinstance(sheet_row[col], str) for col in EXPECTED_10)
        assert vms.from_sheet_row(sheet_row) == row, f"rows[{index}] {row.get('slug')}: 왕복 변환 손실"
        assert vms.validate_row(row, index) == []
    result = vms.summarize(SHEET)
    assert result["ok"] is True
    assert result["rows"] == 52
    assert result["rows_with_all_10_columns"] == 52
    assert result["rows_with_all_13_fields"] == 52
    assert result["roundtrip_lossless"] is True
    assert result["published"] == 52 and result["draft"] == 0
    assert [r["slug"] for r in vms.published_rows(ROWS)] == [r["slug"] for r in ROWS]


def test_real_missions_required_slug_date_url_rules():
    slugs = [r["slug"] for r in ROWS]
    assert len(slugs) == len(set(slugs)) == 52
    for row in ROWS:
        assert vms.SLUG_RE.match(row["slug"]), row["slug"]
        assert vms._is_valid_iso_date(row["verified_at"]), row["slug"]
        assert "source_url" in row and vms._is_valid_url(row["source_url"]), row["slug"]
        assert row["status"] in vms.STATUS_VALUES
        for col in REQUIRED_10:
            if col in ("steps",):
                continue
            assert isinstance(row[col], str) and row[col].strip(), f"{row['slug']}: {col} 빈 값"
        assert row["steps"] and all(isinstance(s, str) and s.strip() for s in row["steps"])
        aliases = row["aliases"]
        assert aliases and all(isinstance(a, str) and a.strip() for a in aliases)
        assert len({a.strip().lower() for a in aliases}) == len(aliases), f"{row['slug']}: 별칭 중복"
        assert isinstance(row["likes"], int) and row["likes"] >= 0


# --------------------------------------------------------------------------- 2. 합성 샘플 검증
def test_draft_rows_filtered_from_public_output():
    published_one = make_row("pub-one")
    draft = make_row("draft-one", status="draft")
    published_two = make_row("pub-two")
    sheet = make_sheet(published_one, draft, published_two)
    assert vms.validate_sheet(sheet) == []
    assert [r["slug"] for r in vms.published_rows(sheet["rows"])] == ["pub-one", "pub-two"]
    assert [r["slug"] for r in vms.draft_rows(sheet["rows"])] == ["draft-one"]
    assert "draft-one" not in [r["slug"] for r in vms.published_rows(sheet["rows"])]
    summary = vms.summarize(sheet)
    assert summary["ok"] is True and summary["published"] == 2 and summary["draft"] == 1


def test_draft_only_sheet_exposes_nothing():
    sheet = make_sheet(make_row("draft-one", status="draft"), make_row("draft-two", status="draft"))
    assert vms.validate_sheet(sheet) == []
    assert vms.published_rows(sheet["rows"]) == []


def test_duplicate_slug_blocked():
    same = make_sheet(make_row("dup-slug"), make_row("dup-slug", title="다른 제목"))
    problems = vms.validate_rows(same["rows"])
    assert any("slug 중복" in p for p in problems), problems

    mixed = make_sheet(make_row("dup-slug"), make_row("dup-slug", status="draft"))
    mixed_problems = vms.validate_rows(mixed["rows"])
    assert any("slug 중복" in p for p in mixed_problems), mixed_problems


@pytest.mark.parametrize("col", REQUIRED_10)
@pytest.mark.parametrize("mode", ["missing", "blank", "spaces"])
def test_required_value_missing_or_blank_blocked(col, mode):
    row = make_row("required-check")
    if mode == "missing":
        del row[col]
    elif mode == "blank":
        row[col] = [] if col == "steps" else ""
    else:
        row[col] = ["   "] if col == "steps" else "   "
    problems = vms.validate_rows([row])
    assert problems, f"{col}/{mode}: 오류가 나야 합니다"
    assert any(col in p for p in problems), (col, mode, problems)


def test_invalid_status_steps_aliases_blocked():
    assert any("status" in p for p in vms.validate_rows([make_row(status="archived")]))
    assert any("steps" in p for p in vms.validate_rows([make_row(steps=[])]))
    assert any("steps" in p for p in vms.validate_rows([make_row(steps="문자열-목록아님")]))
    assert any("steps" in p for p in vms.validate_rows([make_row(steps=["단계", ""])]))
    assert any("aliases" in p for p in vms.validate_rows([make_row(aliases="문자열")]))
    assert any("aliases" in p for p in vms.validate_rows([make_row(aliases=["금고", ""])]))
    assert any("aliases" in p for p in vms.validate_rows([make_row(aliases=["금고", "금고"])]))


@pytest.mark.parametrize("bad_date", [
    "2026-13-40", "2026-02-30", "2026/12/15", "2026-1-5", "2026-12-15T00:00:00", "", "2026-12-15 ",
])
def test_bad_verified_at_blocked(bad_date):
    problems = vms.validate_rows([make_row(verified_at=bad_date)])
    assert any("verified_at" in p for p in problems), (bad_date, problems)


@pytest.mark.parametrize("good_date", ["2026-12-15", "2024-02-29"])
def test_good_verified_at_passes(good_date):
    assert vms.validate_rows([make_row(verified_at=good_date)]) == []


@pytest.mark.parametrize("bad_url", [
    "ftp://example.com/x", "www.example.com/missions", "https://",
    "https://exa mple.com", "", "javascript:alert(1)", "not-a-url",
])
def test_bad_source_url_blocked(bad_url):
    problems = vms.validate_rows([make_row(source_url=bad_url)])
    assert any("source_url" in p for p in problems), (bad_url, problems)


def test_source_url_optional_and_http_ok():
    row = make_row()
    del row["source_url"]
    assert vms.validate_rows([row]) == []
    assert vms.validate_rows([make_row(source_url="http://example.com/a?b=1")]) == []
    assert vms.validate_sheet(make_sheet(row)) == []


def test_extension_columns_rules():
    row = make_row()
    del row["category"]
    assert any("category" in p for p in vms.validate_rows([row]))
    assert vms.validate_rows([row], require_category=False) == []
    assert any("likes" in p for p in vms.validate_rows([make_row(likes=-1)]))
    assert any("likes" in p for p in vms.validate_rows([make_row(likes="0")]))
    assert any("likes" in p for p in vms.validate_rows([make_row(likes=True)]))
    assert any("tip" in p for p in vms.validate_rows([make_row(tip=123)]))


def test_top_level_meta_validation():
    bad = make_sheet(make_row())
    bad["verified_at"] = "2026/12/15"
    assert any("verified_at" in p for p in vms.validate_sheet(bad))
    bad_status = make_sheet(make_row())
    bad_status["status"] = "archived"
    assert any("status" in p for p in vms.validate_sheet(bad_status))
    assert any("rows" in p for p in vms.validate_sheet({"rows": []}))


# --------------------------------------------------------------------------- 3. 직렬화 왕복
def test_serialization_roundtrip_with_separators_and_escapes():
    row = make_row(
        "sep-slug",
        aliases=["금고|비밀번호", "a\\b", "줄\n바꿈", "역슬래시\\"],
        steps=["1단계\n세부", "2단계 | 파이프", "역슬래시\\끝"],
        likes=3,
    )
    sheet_row = vms.to_sheet_row(row)
    assert isinstance(sheet_row["aliases"], str) and "\\|" in sheet_row["aliases"]
    assert isinstance(sheet_row["steps"], str) and "\\n" in sheet_row["steps"]
    assert vms.from_sheet_row(sheet_row) == row
    assert vms.validate_rows([row]) == []
    assert vms.encode_list([], "|") == "" and vms.decode_list("", "|") == []
    assert vms.decode_list(vms.encode_list(["가", "나"], "|"), "|") == ["가", "나"]


def test_sheet_decode_optional_blank_cells_omitted():
    row = make_row()
    del row["source_url"]
    row["aliases"] = []
    sheet_row = vms.to_sheet_row(row)
    assert sheet_row["source_url"] == "" and sheet_row["aliases"] == ""
    decoded = vms.from_sheet_row(sheet_row)
    assert "source_url" not in decoded
    assert decoded.get("aliases", []) == []


def test_unknown_extra_field_preserved_and_not_flagged():
    row = make_row("extra-slug", future_column={"a": [1, 2]})
    assert vms.validate_rows([row]) == []
    back = vms.from_sheet_row(vms.to_sheet_row(row))
    assert back == row
    assert back["future_column"] == {"a": [1, 2]}


# --------------------------------------------------------------------------- 4. 별칭 조회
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
    nq = _norm(raw_q)
    cq = _compact(raw_q)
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
        matched = None
        for alias in mission.get("aliases", []):
            if _norm(alias).find(nq) >= 0 or _compact(alias).find(cq) >= 0 \
                    or (choseong and cq in _to_choseong(alias)):
                matched = alias
                break
        if matched is not None:
            out.append({"slug": mission["slug"], "rank": 3})
    return out


# (검색어, 기대 slug, 분류) — 초반 임무 별칭 보강분(화면 문구·표기 변형·영문·약칭/오타·초성)이 실제로 찾아지는지.
ALIAS_LOOKUPS = [
    ("기록 보관소", "constabulary-safe", "화면 문구"),
    ("강당 금고", "constabulary-safe", "표기 변형"),
    ("리버 콘스터블러리", "constabulary-safe", "표기 변형"),
    ("강변 치안국", "constabulary-safe", "표기 변형"),
    ("constabulary safe", "constabulary-safe", "영문"),
    ("safe code", "constabulary-safe", "영문"),
    ("콘스타불러리", "constabulary-safe", "오타·음차"),
    ("콘스타블러리", "constabulary-safe", "오타·음차"),
    ("에버모어 비행선", "the-peak-airship", "표기 변형"),
    ("더 피크", "the-peak-airship", "표기 변형"),
    ("the peak airship", "the-peak-airship", "영문"),
    ("샹들리에", "the-peak-airship", "기존 별칭"),
    ("사건 파일", "case-file-clues", "화면 문구"),
    ("현장 조사 0/3", "case-file-clues", "화면 문구"),
    ("stats", "case-file-clues", "약칭"),
    ("s.t.a.t.s", "case-file-clues", "약칭"),
    ("은 도난 사건", "assistant-red-rose", "화면 문구"),
    ("미스 메이드 49", "assistant-red-rose", "화면 문구"),
    ("red rose", "assistant-red-rose", "영문"),
    ("assistant red rose", "assistant-red-rose", "영문"),
    ("비 오는 골목", "the-dead-scene", "화면 문구"),
    ("실베르니아", "the-dead-scene", "표기 변형"),
    ("조사 지점 8곳", "the-dead-scene", "화면 문구"),
    ("17:00", "the-dead-scene", "화면 문구"),
    ("모두 밝혀지다", "all-becomes-clear", "표기 변형"),
    ("firtho", "all-becomes-clear", "영문"),
    ("가장 위험한 곳", "all-becomes-clear", "화면 문구"),
    ("다른 사람들이 당신의 죽음을 믿게 하려고", "all-becomes-clear", "화면 문구"),
    ("진엔딩", "resurrection-mystery", "표기 변형"),
    ("진실은 밝혀진다", "resurrection-mystery", "화면 문구"),
    ("비타", "boss-vita-et-mors", "약칭"),
    ("튜토리얼 보스", "boss-vita-et-mors", "표기 변형"),
    ("fulmen", "boss-rex", "영문"),
    ("풀멘", "boss-rex", "오타·음차"),
    ("전격 저항 40%", "boss-rex", "화면 문구"),
    ("초반 금고", "lockbox-early-four", "기존 별칭"),
    ("나선 정원", "lockbox-early-four", "표기 변형"),
    ("early lockbox", "lockbox-early-four", "영문"),
    ("귀환", "act1-the-return", "표기 변형"),
    ("1막 1절", "act1-the-return", "표기 변형"),
    ("축제 광장", "act1-the-return", "화면 문구"),
    ("act i scene i", "act1-the-return", "영문"),
    ("ㅋㅅㅌㅂㄹㄹ", "boss-rex", "초성"),
    ("ㄱㄹㄱㅁㅁ", "constabulary-safe", "초성"),
    ("ㅅㄱㅍㅇ", "case-file-clues", "초성"),
    ("ㅇㅂㅁㅇ", "the-peak-airship", "초성"),
    ("ㅈㅇㄷ", "resurrection-mystery", "초성"),
    ("ㅁㄷㅇ", "lockbox-early-four", "초성"),
]


@pytest.mark.parametrize("query,expected,category", ALIAS_LOOKUPS)
def test_early_alias_lookup_finds_expected_mission(query, expected, category):
    results = search_py(vms.published_rows(ROWS), query)
    slugs = [r["slug"] for r in results]
    assert expected in slugs, f"[{category}] {query!r} → {slugs}"
    min_rank = min(r["rank"] for r in results)
    expected_rank = next(r["rank"] for r in results if r["slug"] == expected)
    assert expected_rank == min_rank, f"[{category}] {query!r}: {expected} rank {expected_rank} > 최소 {min_rank}"


def test_ambigous_shared_alias_finds_both_early_missions():
    results = search_py(vms.published_rows(ROWS), "강변 치안국")
    assert {"constabulary-safe", "lockbox-early-four"} <= {r["slug"] for r in results}


def test_early_alias_augmentation_present_and_clean():
    by_slug = {r["slug"]: r for r in ROWS}
    expected_aliases = {
        "constabulary-safe": [
            "리버 콘스터블러리", "강변 치안국", "치안국", "증거실", "증거 보관실",
            "기록관 메모", "기록 보관소", "강당 금고", "경찰서 금고", "금고 번호",
            "constabulary safe", "safe code", "콘스타불러리", "콘스타블러리",
        ],
        "the-peak-airship": [
            "에버모어 비행선", "더 피크", "피크", "연회장", "환풍구", "시상식",
            "리빌러", "원자로", "실버 키네시스", "실버-키네시스", "사보타주", "the peak airship",
        ],
        "case-file-clues": [
            "사건 파일", "단서 5종", "범죄 현장", "현장 조사 0/3", "녹은 철", "원자로 파편",
            "3mm 자국", "악몽", "전술 강습", "탐정 사무소", "s.t.a.t.s", "stats", "case file clues",
        ],
        "assistant-red-rose": [
            "지원자 3인", "red rose", "assistant red rose", "은 도난 사건", "은 도난",
            "보이스파이프 카페", "보이스파이프", "미스 메이드 49", "알프", "메이드 알프",
            "서기", "애슐리", "증거 3개", "가설", "위층 서재",
        ],
        "the-dead-scene": [
            "비 오는 골목", "어두운 골목", "실베르니아 어두운 골목", "조사 지점 8곳",
            "현장 조사 8곳", "로비 소파", "17:00", "바퀴 자국", "탄 카메라", "원자로 잔여물",
            "실베리움", "발자국", "거리 불량배", "그림의 사망", "그림", "the dead scene", "dead scene",
        ],
        "all-becomes-clear": [
            "모두 밝혀지다", "firtho", "코너 클리닉", "부검", "방화 처리제", "색 반응",
            "와인병", "대체물", "신발 크기", "형광등", "보관함", "가장 위험한 곳",
            "다른 사람들이 당신의 죽음을 믿게 하려고",
        ],
        "resurrection-mystery": [
            "리버사이드 묘지", "묘지 거리", "진엔딩", "진실은 밝혀진다", "실버 업적", "resurrection mystery",
        ],
        "boss-vita-et-mors": [
            "비타", "et mors", "vita", "두 형체", "형제", "스턴 게이지 4,000", "4000",
            "처형", "궁극기", "튜토리얼 보스", "패링 보스",
        ],
        "boss-rex": [
            "렉스 보스", "보스 렉스", "콘스터블러리 보스", "경찰서 렉스", "리버 콘스터블러리 마당",
            "전격 저항", "전격 저항 40%", "풀멘", "fulmen", "스턴 게이지 8,000", "렉스(Rex)",
        ],
        "lockbox-early-four": [
            "지금 바로 열 수 있는 금고", "금고 4곳", "초반 금고 4곳", "펠릭스 금고", "메도우 금고",
            "나선 정원", "메도우 나선 정원", "펠릭스 2층", "창가 방", "강변 치안국",
            "증거 보관실", "치안국", "수식 금고", "early lockbox",
        ],
        "act1-the-return": [
            "act 1 scene 1", "act i scene i", "첫 장면", "축제 광장", "메모아", "술집",
            "바텐더", "늑대인간", "퍼레이드", "로린", "이름 없는 재 사건", "재 사건",
            "1막 1절", "귀환", "the return act 1",
        ],
    }
    assert set(expected_aliases) == set(EARLY_SLUGS)
    for slug, aliases in expected_aliases.items():
        assert slug in by_slug, slug
        current = by_slug[slug]["aliases"]
        assert len(current) >= 12, f"{slug}: 별칭이 보강되지 않았습니다({len(current)})"
        for alias in aliases:
            assert alias in current, f"{slug}: 보강 별칭 {alias!r} 누락"
        assert all(isinstance(a, str) and a.strip() for a in current), slug
        assert len({a.strip().lower() for a in current}) == len(current), f"{slug}: 별칭 중복"
    assert sum(len(r["aliases"]) for r in ROWS) >= 499


# --------------------------------------------------------------------------- 5. 허브 실제 JS 대조
def _hub_search_js() -> str:
    html = HUB_HTML.read_text(encoding="utf-8")
    start = html.index("const CHOSEONG = [")
    end = html.index("function isChoseongQuery", start)
    end = html.index("\n", end) + 1
    search_start = html.index("function getPublishedMissions()", end)
    search_end = html.index("function isMissionCompleted", search_start)
    return html[start:end] + "\n" + html[search_start:search_end]


def test_hub_js_search_matches_python_port():
    _qjs = pytest.importorskip("quickjs")
    code = _hub_search_js()
    ctx = _qjs.Context()
    ctx.eval("var sheetRows = " + json.dumps(ROWS, ensure_ascii=False) + ";")
    ctx.eval(code)
    published = vms.published_rows(ROWS)
    assert len(ROWS) == 52
    for query, expected, _category in ALIAS_LOOKUPS:
        raw = ctx.eval(
            "JSON.stringify(searchMissions(getPublishedMissions(), "
            + json.dumps(query, ensure_ascii=False) + ").map(x => [x.mission.slug, x.rank]))"
        )
        js_results = sorted([list(x) for x in json.loads(raw)])
        py_results = sorted([[r["slug"], r["rank"]] for r in search_py(published, query)])
        assert js_results == py_results, f"JS↔파이썬 포팅 불일치: {query!r}"
        assert any(slug == expected for slug, _rank in js_results), f"{query!r} → {js_results}"


def test_hub_js_published_filter_excludes_draft_and_incomplete():
    _qjs = pytest.importorskip("quickjs")
    code = _hub_search_js()
    synthetic = [
        make_row("pub-one"),
        make_row("draft-one", status="draft"),
        make_row("pub-two"),
        make_row("pub-incomplete", next_action=""),
    ]
    ctx = _qjs.Context()
    ctx.eval("var sheetRows = " + json.dumps(synthetic, ensure_ascii=False) + ";")
    ctx.eval(code)
    got = json.loads(ctx.eval("JSON.stringify(getPublishedMissions().map(x => x.slug))"))
    assert got == ["pub-one", "pub-two"]


# --------------------------------------------------------------------------- 6. CLI
def test_cli_exit_codes_and_json_summary(tmp_path):
    ok = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=ROOT)
    assert ok.returncode == 0, ok.stderr
    assert "정합성 OK" in ok.stdout
    assert "10열 충족 52/52" in ok.stdout

    as_json = subprocess.run([sys.executable, str(SCRIPT), "--json"], capture_output=True, text=True, cwd=ROOT)
    assert as_json.returncode == 0, as_json.stderr
    payload = json.loads(as_json.stdout)
    assert payload["ok"] is True and payload["rows"] == 52 and payload["problems"] == []

    bad_sheet = make_sheet(make_row("dup"), make_row("dup"))
    bad_file = tmp_path / "bad_missions.json"
    bad_file.write_text(json.dumps(bad_sheet, ensure_ascii=False), encoding="utf-8")
    bad = subprocess.run([sys.executable, str(SCRIPT), str(bad_file)], capture_output=True, text=True, cwd=ROOT)
    assert bad.returncode == 1
    assert "slug 중복" in bad.stderr
