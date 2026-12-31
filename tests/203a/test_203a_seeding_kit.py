#!/usr/bin/env python3
"""203-A — 커뮤니티 3줄 공략·답변 키트 10선 · 연말 쿠폰 전환 체크리스트 · 0건 검색어 모니터링 한계 검증.

    python3 -m pytest tests/203a/ -v

검사 항목
  1. `docs/203a-community-seeding-kit.md` 구조: 10선 = 실버 팰리스 4(SP-1..4) · LoL 3(LOL-1..3) · TFT 3(TFT-1..3),
     항목마다 '커뮤니티 질문' · '3줄 요약'(정확히 3줄) · '정규 URL' · '근거 [실측]'.
  2. 정규 URL 10개: `https://goldmir-95.github.io/...` 정규 주소만, 서로 중복 0,
     금지 경로(`/missions/` · `/ko/silver-palace` · 404 경로) 0 — 라이브 404 실측 경로를 쓰지 않는다.
  3. 라이브 검증 표: 10행 전부 HTTP 200 · 검증 시각(2026-12-29 10:55 KST) · 404 0건.
  4. 3줄 요약 사실 대조: missions.json(1209·52건·카테고리) · 가이드 3종(초반 루트·리세마라·천장) ·
     LoL `#lol-data`(애쉬 증강 점수·카운터, 징크스 빌드/상황 아이템) ·
     TFT `#tft-data`(재료 역검색·케일→모데 전환 13점·애쉬 배치/posEstimated).
  5. 실버 팰리스 쿠폰: SSOT `ACTIVE`/`EXPIRED`에서 실버 6+1건 상태 그대로(공식 0건 · JPOOH 성공 제보 ·
     SILVERPALACESPB verify · SILVERPALACE1214 12-22 00:59 만료) — 과장·"공식 쿠폰" 표현 0.
  6. 연말 쿠폰 체크리스트: PJ2KEBRAYSRM(2026-12-30 00:00 KST) · 10M1NTRNR(2027-01-01 00:00 KST) ·
     196-A diff 경로·해시·전환 후 39/38·롤백·후속 만료 2건.
  7. 0건 검색어 모니터링 한계: `/api/events/*` 프런트엔드 배선은 205-B 공통 크롬(chrome.js)의
     pageview·search 2종뿐 — 그 밖의 프런트 파일 0건 · 라우트·파이프라인 문서화.
  8. PII 0 · 금지 과장 표현 0.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from collections import Counter

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "203a-community-seeding-kit.md"
MISSIONS = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
GUIDES = ROOT / "data" / "guides"
SSOT = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
LOL_HTML = ROOT / "site" / "extra" / "lol" / "index.html"
TFT_HTML = ROOT / "site" / "extra" / "tft" / "index.html"
PATCH_DIFF = ROOT / "data" / "codes" / "patch-196a-expire-pj2kebraysrm-2026-12-30.diff"
PATCH_DOC = ROOT / "data" / "codes" / "patch-196a-expire-pj2kebraysrm-2026-12-30.md"
CHECKLIST_1229 = ROOT / "data" / "codes" / "coupon-year-end-checklist-2026-12-29.md"
EVENTS_SEARCH_ROUTE = ROOT / "nextjs-app" / "src" / "app" / "api" / "events" / "search" / "route.ts"
EVENTS_PAGEVIEW_ROUTE = ROOT / "nextjs-app" / "src" / "app" / "api" / "events" / "pageview" / "route.ts"
ANALYTICS_SQL = ROOT / "supabase" / "analytics_reports_5.sql"

BASE_COMMIT = "1521db2c30ba4bc7499f8d7cded5d9c5705265ed"
MEASURED_AT = "2026-12-29 10:55 KST"
BASE_SSOT_SHA = "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf"
PATCHED_SSOT_SHA = "eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b"
# 196-A + 205-A(10M1NTRNR, 2027-01-01 전환) 양쪽 적용본 — 경계 이후 상태도 허용한다.
PATCHED_BOTH_SSOT_SHA = "2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f"
# 261-A(2027-01-01 재점검)에서 SSOT 가 한 번 더 갱신됨(TSARITSA·HAPPYNEWYEAR 추가 · QYJW 5종 만료 이동).
SSOT_SHA_261A = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"
PATCH_DIFF_SHA = "1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb"

ALLOWED_ORIGIN = "https://goldmir-95.github.io/"
EXPECTED_URLS = {
    "SP-1": "https://goldmir-95.github.io/ko/guides/silver-palace-beginner-progression-guide/",
    "SP-2": "https://goldmir-95.github.io/silver-palace/#tab-search",
    "SP-3": "https://goldmir-95.github.io/ko/guides/silver-palace-reroll-tier-guide/",
    "SP-4": "https://goldmir-95.github.io/codes/?game=silver",
    "LOL-1": "https://goldmir-95.github.io/lol/#tab-mayhem",
    "LOL-2": "https://goldmir-95.github.io/lol/#champ=ashe/sec-counter",
    "LOL-3": "https://goldmir-95.github.io/lol/#champ=jinx/build-base/sec-build",
    "TFT-1": "https://goldmir-95.github.io/tft/#tab-items&inv=bow1.rod1",
    "TFT-2": "https://goldmir-95.github.io/tft/#tab-decks",
    "TFT-3": "https://goldmir-95.github.io/tft/#deck-ashe",
}
EXPECTED_ORDER = ["SP-1", "SP-2", "SP-3", "SP-4", "LOL-1", "LOL-2", "LOL-3", "TFT-1", "TFT-2", "TFT-3"]

FORBIDDEN_URL_PATTERNS = (
    "/missions/",
    "/ko/silver-palace",
    "/en/silver-palace",
    "/zh-hant/silver-palace",
    "<slug>",
    "{slug}",
    "vercel.app",
)
FORBIDDEN_CLAIMS = (
    re.compile(r"공식\s*승률"),
    re.compile(r"공식\s*티어"),
    re.compile(r"100\s*%\s*(승률|확정|보장)"),
    re.compile(r"리세마라\s*필수"),
    re.compile(r"공식\s*확인\s*쿠폰"),
    re.compile(r"무조건\s*(이긴다|승리|된다|먹힌다)"),
    re.compile(r"최강\s*(덱|챔피언|조합)"),
)
PII_PATTERNS = (
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    re.compile(r"(?<!\d)01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)"),
    re.compile(r"(?<!\d)\d{6}[-\s]?[1-4]\d{6}(?!\d)"),
    re.compile(r"(?<!\d)\d{4}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}(?!\d)"),
)


def _doc() -> str:
    assert DOC.exists(), f"missing {DOC}"
    return DOC.read_text(encoding="utf-8")


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_items(doc: str) -> list[dict]:
    """`### <ID> · <제목>` 섹션을 순서대로 자른다."""
    headers = list(re.finditer(r"^### ((?:SP|LOL|TFT)-\d+) · (.+)$", doc, re.M))
    items = []
    for i, m in enumerate(headers):
        start = m.start()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(doc)
        block = doc[start:end]
        # 다음 상위 절(## ...)이 먼저 나오면 그 앞까지
        nxt = re.search(r"^## ", block, re.M)
        if nxt:
            block = block[: nxt.start()]
        items.append({"id": m.group(1), "title": m.group(2).strip(), "block": block})
    return items


def _item_field(block: str, label: str) -> str:
    m = re.search(r"^- \*\*" + re.escape(label) + r"\*\*:\s*(.+)$", block, re.M)
    assert m, f"missing field {label!r} in block:\n{block[:200]}"
    return m.group(1).strip()


def _summary_lines(block: str) -> list[str]:
    m = re.search(r"^- \*\*3줄 요약\*\*:\n((?:  \d+\. .+\n){1,6})", block, re.M)
    assert m, "missing 3줄 요약 block"
    return [ln.strip() for ln in m.group(1).splitlines() if ln.strip()]


def _item_url(block: str) -> str:
    m = re.search(r"^- \*\*정규 URL\*\*:\s*(https://\S+)\s*$", block, re.M)
    assert m, "missing 정규 URL line"
    return m.group(1)


def _verification_rows(doc: str) -> list[dict]:
    """§5 검증 표의 `| ID | URL | 200 | ... |` 행."""
    rows = []
    for ln in doc.splitlines():
        m = re.match(r"^\|\s*((?:SP|LOL|TFT)-\d+)\s*\|\s*(https://\S+)\s*\|\s*(\d{3})\s*\|\s*([\d,]+)\s*\|\s*(.+?)\s*\|$", ln)
        if m:
            rows.append({"id": m.group(1), "url": m.group(2), "status": int(m.group(3)), "bytes": int(m.group(4).replace(",", "")), "anchor": m.group(5)})
    return rows


def _coupon_block(name: str) -> list[dict]:
    lines = SSOT.read_text(encoding="utf-8").splitlines()
    out, on = [], False
    for ln in lines:
        if ln.strip().startswith(f"var {name} = ["):
            on = True
            continue
        if on:
            if ln.strip() == "];":
                break
            t = ln.strip().rstrip(",")
            if t.startswith("{"):
                out.append(json.loads(t))
    return out


def _json_script(path: pathlib.Path, script_id: str) -> dict:
    h = path.read_text(encoding="utf-8")
    m = re.search(r'<script id="' + re.escape(script_id) + r'" type="application/json">(.*?)</script>', h, re.S)
    assert m, f"{script_id} not found in {path}"
    return json.loads(m.group(1))


# ---------------------------------------------------------------- 구조


def test_doc_exists_header_and_measurement_meta():
    doc = _doc()
    assert doc.startswith("# 203-A — 커뮤니티 자연 유입용 실전 3줄 공략·답변 키트 10선")
    assert BASE_COMMIT in doc
    assert MEASURED_AT in doc
    assert "내부 운영 문서" in doc
    assert "1521db2c" in doc
    assert "`docs/203a-community-seeding-kit.md`" in doc


def test_ten_items_distribution_4_3_3():
    items = _parse_items(_doc())
    ids = [x["id"] for x in items]
    assert ids == EXPECTED_ORDER, ids
    counts = Counter(i.split("-")[0] for i in ids)
    assert counts == {"SP": 4, "LOL": 3, "TFT": 3}, counts
    for it in items:
        b = it["block"]
        assert _item_field(b, "커뮤니티 질문")
        assert _item_field(b, "근거 [실측]")
        lines = _summary_lines(b)
        assert len(lines) == 3, f"{it['id']} summary lines = {len(lines)}"
        assert [ln.split(".")[0] for ln in lines] == ["1", "2", "3"]
        for ln in lines:
            assert len(ln) >= 25, f"{it['id']} summary line too short: {ln}"
            assert "http" not in ln, f"{it['id']} summary line must not embed URL: {ln}"


def test_canonical_urls_are_live_pages_only_and_unique():
    items = _parse_items(_doc())
    urls = {}
    for it in items:
        u = _item_url(it["block"])
        urls[it["id"]] = u
        assert u == EXPECTED_URLS[it["id"]], f"{it['id']}: {u}"
        assert u.startswith(ALLOWED_ORIGIN), u
        for bad in FORBIDDEN_URL_PATTERNS:
            assert bad not in u, f"{it['id']} uses forbidden URL fragment {bad!r}: {u}"
    assert len(set(urls.values())) == 10, "duplicate canonical URLs"
    # 허브 4개 도메인/경로만: 실버 허브는 /silver-palace/ 하나뿐
    assert urls["SP-2"].startswith("https://goldmir-95.github.io/silver-palace/#")


def test_verification_table_is_all_200_and_matches_items():
    doc = _doc()
    items = {x["id"]: x for x in _parse_items(doc)}
    rows = _verification_rows(doc)
    assert len(rows) == 10, f"verification rows = {len(rows)}"
    assert [r["id"] for r in rows] == EXPECTED_ORDER
    for r in rows:
        assert r["status"] == 200, f"{r['id']} HTTP {r['status']}"
        assert r["url"] == EXPECTED_URLS[r["id"]]
        assert r["url"] == _item_url(items[r["id"]]["block"])
        assert r["bytes"] > 10_000
        assert r["anchor"]
    assert "10/10 HTTP 200" in doc
    assert "404 0건" in doc
    assert MEASURED_AT in doc


def test_forbidden_404_paths_are_documented_and_never_used_as_links():
    doc = _doc()
    # §6 금지 경로 문서에 404 실측 경로가 있어야 한다
    assert "/silver-palace/missions/<slug>/" in doc
    assert "/ko/silver-palace/missions/constabulary-safe/" in doc
    assert "/ko/silver-palace/" in doc
    assert "/en/silver-palace/" in doc
    assert "404" in doc
    # '정규 URL' 줄과 검증 표에는 금지 경로 0건
    for it in _parse_items(doc):
        u = _item_url(it["block"])
        for bad in FORBIDDEN_URL_PATTERNS:
            assert bad not in u
    for r in _verification_rows(doc):
        for bad in FORBIDDEN_URL_PATTERNS:
            assert bad not in r["url"]
    # 본문의 http URL(마크다운/코드) 중 금지 경로를 가리키는 절대 URL이 없어야 한다
    abs_urls = re.findall(r"https?://[^\s`|)>]+", doc)
    for u in abs_urls:
        if "goldmir-95.github.io" in u:
            for bad in FORBIDDEN_URL_PATTERNS:
                assert bad not in u, f"absolute forbidden URL leaked: {u}"
    # 금지 표에는 실측 404 표기가 6행 이상
    assert doc.count("| **404** |") >= 6


def test_no_exaggerated_or_false_claims_in_item_blocks():
    doc = _doc()
    for it in _parse_items(doc):
        for rx in FORBIDDEN_CLAIMS:
            m = rx.search(it["block"])
            assert not m, f"{it['id']} forbidden claim: {m.group(0)!r}"
    # 추천임을 밝히는 문구가 LoL/TFT 항목에 있어야 한다(과장 방지)
    items = {x["id"]: x["block"] for x in _parse_items(doc)}
    assert "실경기" in items["LOL-1"] and "NEXA 추천" in items["LOL-1"]
    assert "실경기" in items["LOL-2"] and "NEXA 추천" in items["LOL-2"]
    assert "실경기 표본 아님" in items["LOL-3"] or "실경기 승률·표본 아님" in items["LOL-3"]
    assert "NEXA 추정" in items["TFT-3"]


# ---------------------------------------------------------------- 실버 팰리스 사실 대조


def test_sp1_and_sp3_facts_match_guides():
    doc = _doc()
    items = {x["id"]: x["block"] for x in _parse_items(doc)}
    sp1 = items["SP-1"]
    g1 = (GUIDES / "silver-palace-beginner-progression-guide.json").read_text(encoding="utf-8")
    for tok in ["메인 스토리", "어젠다", "단계 계획 8단계", "추론의 14일", "신시아 2세", "리액터 결정 100개", "오운스 2만", "활력 240", "100스텝"]:
        assert tok in g1, f"guide missing token {tok}"
        assert tok in sp1, f"SP-1 summary/evidence missing token {tok}"
    sp3 = items["SP-3"]
    g3 = (GUIDES / "silver-palace-reroll-tier-guide.json").read_text(encoding="utf-8")
    for tok in ["신시아 2세", "50회", "신데렐라", "2027-01-04 11:59", "그라티아", "틴슬리", "렉스"]:
        assert tok in g3, f"reroll guide missing token {tok}"
        assert tok in sp3, f"SP-3 missing token {tok}"
    g4 = (GUIDES / "silver-palace-gacha-pity-system-guide.json").read_text(encoding="utf-8")
    for tok in ["한정 캐릭터 100회", "한정 모티브 80회", "상시 공연 80회", "초보자 공연 50회"]:
        assert tok in g4, f"gacha guide missing token {tok}"
    assert "한정 캐릭터 100회" in sp3 and "초보자 50회" in sp3
    # 가이드 본문에 남은 만료 쿠폰 문구를 인용하지 말라는 주의가 있어야 한다
    assert "SILVERPALACE1214" in sp3 and "인용하지 말 것" in sp3


def test_sp2_mission_fact_matches_missions_json():
    doc = _doc()
    items = {x["id"]: x["block"] for x in _parse_items(doc)}
    sp2 = items["SP-2"]
    m = json.loads(MISSIONS.read_text(encoding="utf-8"))
    rows = m["rows"]
    assert len(rows) == 52
    row = next(r for r in rows if r["slug"] == "constabulary-safe")
    assert row["status"] == "published"
    assert "1209" in row["title"] and "강당 금고 비밀번호" in row["title"]
    assert "기록 보관소가 세워진 해" in row["next_action"]
    cats = Counter(r["category"] for r in rows)
    assert cats == {"전투": 16, "단서": 13, "육성": 13, "자물쇠": 10}, cats
    for tok in ["1209", "기록 보관소가 세워진 해", "52건", "자물쇠 10", "전투 16", "단서 13", "육성 13"]:
        assert tok in sp2, f"SP-2 missing {tok}"


def test_sp4_silver_coupon_fact_matches_ssot():
    doc = _doc()
    items = {x["id"]: x["block"] for x in _parse_items(doc)}
    sp4 = items["SP-4"]
    active = _coupon_block("ACTIVE")
    expired = _coupon_block("EXPIRED")
    silver_active = [c for c in active if c["g"] == "silver"]
    silver_expired = [c for c in expired if c["g"] == "silver"]
    assert [c["code"] for c in silver_active] == ["JPOOH", "SP1214", "SP777", "SP888", "SILVERGIFT", "SILVERPALACESPB"]
    assert all(c["s"] != "official" for c in silver_active), "silver official count must be 0"
    by = {c["code"]: c for c in silver_active}
    assert by["JPOOH"].get("report") == "success"
    assert by["SILVERPALACESPB"].get("verify") is True
    for code in ("SP1214", "SP777", "SP888", "SILVERGIFT"):
        assert by[code]["s"] == "reported" and not by[code].get("verify")
    assert [c["code"] for c in silver_expired] == ["SILVERPALACE1214"]
    dead = silver_expired[0]
    assert dead["s"] == "dead" and dead.get("expireAt") == "2026-12-22T00:59"
    for code in ["JPOOH", "SP1214", "SP777", "SP888", "SILVERGIFT", "SILVERPALACESPB", "SILVERPALACE1214"]:
        assert code in sp4, f"SP-4 missing {code}"
    assert "공식 확인(`official`) 쿠폰이 0건" in sp4 or "공식 확인" in sp4 and "0건" in sp4
    assert "2026-12-22 00:59" in sp4
    assert "silverpalace.elementagames.com/special/gift/" in sp4
    # "공식 쿠폰"처럼 실버에 공식 확인 코드가 있다고 읽히는 표현 금지
    assert not re.search(r"공식\s*쿠폰", sp4)
    # 코드 센터의 game=silver 파라미터 매핑은 라이브 codes 페이지와 같은 규칙(저장소 site 확인)
    codes_html = (ROOT / "site" / "extra" / "codes" / "index.html").read_text(encoding="utf-8")
    assert '"silver-palace": "silver"' in codes_html and "readGameParam" in codes_html


# ---------------------------------------------------------------- LoL 사실 대조


def test_lol_facts_match_embedded_data():
    doc = _doc()
    items = {x["id"]: x["block"] for x in _parse_items(doc)}
    D = _json_script(LOL_HTML, "lol-data")
    champs = {c["id"]: c for c in D["champs"]}
    ashe = champs["Ashe"]
    assert ashe["augScores"]["보석 건틀릿"] == 96
    assert ashe["augScores"]["양손잡이"] == 96
    assert ashe["augScores"]["지옥의 전도체"] == 92
    assert "보석 건틀릿이면 W·R 한 방" in ashe["mayhemTip"] and "양손잡이면 Q 연사" in ashe["mayhemTip"]
    assert "치명 W 포킹" in ashe["builds"]["jewel"]["label"]
    lol1 = items["LOL-1"]
    for tok in ["보석 건틀릿 96", "양손잡이 96", "지옥의 전도체 92", "26.24", "2026-12-26", "10초 증강 3택 비교기"]:
        assert tok in lol1, f"LOL-1 missing {tok}"

    assert [x["id"] for x in ashe["counters"]["hard"]] == ["Malphite", "Brand", "Lux"]
    assert [x["id"] for x in ashe["counters"]["easy"]] == ["DrMundo", "Sona", "Jayce"]
    lol2 = items["LOL-2"]
    for tok in ["말파이트", "브랜드", "럭스", "문도 박사", "소나", "제이스", "24챔피언 풀", "실경기 승률·표본 아님"]:
        assert tok in lol2, f"LOL-2 missing {tok}"

    jinx = champs["Jinx"]
    assert [i["name"] for i in jinx["builds"]["base"]["items"]] == ["윤 탈 야생화살", "루난의 허리케인", "무한의 대검"]
    assert [i["name"] for i in jinx["builds"]["jewel"]["items"]] == ["기회", "징수의 총", "무한의 대검"]
    assert [i["name"] for i in jinx["builds"]["haste"]["items"]] == ["정수 약탈자", "나보리 명멸검", "도미닉 경의 인사"]
    assert [s["item"]["name"] for s in jinx["situational"]] == ["도미닉 경의 인사", "필멸자의 운명", "수호 천사"]
    assert jinx["runes"]["key"] == "치명적 속도" and jinx["runes"]["pri"] == "정밀" and jinx["runes"]["sec"] == "영감"
    assert jinx["skillOrder"]["order"] == ["Q", "W", "E"]
    assert [s["name"] for s in jinx["startItems"]] == ["도란의 검", "체력 물약"]
    lol3 = items["LOL-3"]
    for tok in ["윤 탈 야생화살", "루난의 허리케인", "무한의 대검", "기회", "징수의 총",
                "정수 약탈자", "나보리 명멸검", "도미닉 경의 인사", "필멸자의 운명", "수호 천사",
                "치명적 속도", "Q→W→E", "도란의 검+체력 물약", "26.24"]:
        assert tok in lol3, f"LOL-3 missing {tok}"


# ---------------------------------------------------------------- TFT 사실 대조


def _tft_decks() -> tuple[dict, dict[str, dict]]:
    D = _json_script(TFT_HTML, "tft-data")
    return D, {d["id"]: d for d in D["decks"]}


def _item_missing(item: dict, inv: dict[str, int]) -> list[str]:
    need: dict[str, int] = {}
    for k in (item["a"], item["b"]):
        need[k] = need.get(k, 0) + 1
    return [k for k, v in need.items() if inv.get(k, 0) < v]


def _deck_fit(D: dict, inv: dict[str, int]) -> list[tuple[int, int, str]]:
    items = {it["n"]: it for it in D["items"]}
    res = []
    for d in D["decks"]:
        total = can = 0
        for u in d["units"]:
            for n in u.get("items", []):
                it = items.get(n)
                if not it:
                    continue
                total += 1
                if not _item_missing(it, inv):
                    can += 1
        if can:
            res.append((can, total, d["id"]))
    res.sort(key=lambda r: (-r[0], {d["id"]: float(d["stats"]["avg"]) for d in D["decks"]}[r[2]], r[2]))
    return res


def _pivot(D: dict, from_id: str) -> list[tuple[int, str, list[str], list[str], list[str]]]:
    by = {d["id"]: d for d in D["decks"]}
    f = by[from_id]

    def core(d: dict) -> list[str]:
        return [u["n"] for u in d["units"] if (u.get("items")) or u.get("star", 0) >= 3 or u["n"] == d["carry"]]

    fcore, funits = core(f), [u["n"] for u in f["units"]]
    fitems: list[str] = []
    for u in f["units"]:
        for n in u.get("items", []):
            if n not in fitems:
                fitems.append(n)
    out = []
    for d in D["decks"]:
        if d["id"] == from_id:
            continue
        c = core(d)
        shared_core = [n for n in c if n in fcore]
        shared_units = [u["n"] for u in d["units"] if u["n"] in funits and u["n"] not in fcore]
        shared_items = []
        for u in d["units"]:
            for n in u.get("items", []):
                if n in fitems and n not in shared_items:
                    shared_items.append(n)
        score = len(shared_core) * 3 + len(shared_units) + len(shared_items)
        if score > 0:
            out.append((score, d["id"], shared_core, shared_units, shared_items))
    out.sort(key=lambda r: (-r[0], {"S": 0, "A": 1}.get(by[r[1]]["tier"], 2), float(by[r[1]]["stats"]["avg"]), r[1]))
    return out


def test_tft_facts_match_embedded_data():
    doc = _doc()
    items = {x["id"]: x["block"] for x in _parse_items(doc)}
    D, by = _tft_decks()
    assert len(D["decks"]) == 11
    comps = {c["k"] for c in D["components"]}
    assert {"bow", "rod", "bf", "tear"} <= comps
    recipe = {it["n"]: (it["a"], it["b"]) for it in D["items"]}
    assert recipe["구인수의 격노검"] == ("bow", "rod")
    assert recipe["쇼진의 창"] == ("bf", "tear")

    fit_bow_rod = _deck_fit(D, {"bow": 1, "rod": 1})
    assert fit_bow_rod == [(1, 9, "draven"), (1, 11, "kayle"), (1, 11, "morde"), (1, 9, "vayne")]
    fit_bf_tear = _deck_fit(D, {"bf": 1, "tear": 1})
    assert fit_bf_tear[:2] == [(2, 9, "jax"), (2, 9, "ahri")]
    tft1 = items["TFT-1"]
    for tok in ["곡궁+지팡이 = 구인수의 격노검", "케일 패스트 8", "베인 패스트 8", "펜타킬 모데카이저 패스트 8",
                "일류 비트 드레이븐 리롤", "B.F.+눈물 = 쇼진의 창", "잭스 슬로우 롤", "아리 패스트 8", "19.2", "11종"]:
        assert tok in tft1, f"TFT-1 missing {tok}"

    pv = _pivot(D, "kayle")
    assert pv[0][0] == 13 and pv[0][1] == "morde"
    assert pv[0][2] == ["케일", "요릭"]
    assert pv[0][3] == ["로크", "올라프"]
    assert sorted(pv[0][4]) == sorted(["구인수의 격노검", "피바라기", "보석 건틀릿", "공허의 지팡이", "가고일 돌갑옷"])
    tft2 = items["TFT-2"]
    for tok in ["13점", "펜타킬 모데카이저 패스트 8", "케일·요릭", "로크·올라프", "구인수의 격노검", "피바라기",
                "보석 건틀릿", "공허의 지팡이", "가고일 돌갑옷", "핵심 유닛 +3", "구성원 +1", "완성 아이템 +1"]:
        assert tok in tft2, f"TFT-2 missing {tok}"
    assert _item_url(tft2).endswith("/tft/#tab-decks")
    assert "서브탭 딥링크 핸들러(099-B)가 없어" in tft2, "TFT sub-tab deep link limitation must be documented"

    ashe = by["ashe"]
    pos = {u["n"]: (u.get("pos"), u.get("posEstimated")) for u in ashe["units"]}
    assert pos["애쉬"] == ("3-0", False)
    assert pos["룰루"] == ("3-1", False)
    assert pos["애니"] == ("0-3", False)
    assert pos["요릭"] == ("1-0", False)
    assert pos["자크"] == ("1-1", False)
    for n in ("타릭", "신드라", "직스"):
        assert pos[n][1] is True, f"{n} must be posEstimated=True"
    assert "애쉬 3-0" in ashe["boardTip"] and "룰루는 바로 옆 3-1" in ashe["boardTip"]
    tft3 = items["TFT-3"]
    for tok in ["애쉬는 3-0", "룰루는 바로 옆 3-1", "애니는 0-3", "요릭 1-0·자크 1-1", "4×7", "NEXA 추정"]:
        assert tok in tft3, f"TFT-3 missing {tok}"


# ---------------------------------------------------------------- 연말 쿠폰 체크리스트


def test_coupon_transition_checklist_complete_and_consistent():
    doc = _doc()
    assert "2026-12-30 00:00 KST" in doc
    assert "2027-01-01 00:00 KST" in doc
    assert "PJ2KEBRAYSRM" in doc and "10M1NTRNR" in doc
    assert PATCH_DIFF.name in doc and PATCH_DOC.name in doc
    assert PATCH_DIFF_SHA in doc and BASE_SSOT_SHA in doc and PATCHED_SSOT_SHA in doc
    assert "활성 39 / 만료 38" in doc
    assert "git apply" in doc and "coupon_audit.py" in doc and "롤백" in doc
    assert "g-code2" in doc and "k-code" in doc
    assert "TSARITSASCALLTOARMS" in doc and "YSUQJBOHAYII" in doc
    assert "오늘(2026-12-29)은 수정 금지" in doc or "오늘은 수정 금지" in doc
    assert "git apply --check" in doc
    # 체크리스트 문서·패치 파일 실재
    assert PATCH_DIFF.exists() and PATCH_DOC.exists() and CHECKLIST_1229.exists()
    assert _sha_bytes(PATCH_DIFF.read_bytes()) == PATCH_DIFF_SHA
    # SSOT가 아직 12-30 이전(무수정)이면 기준 해시 일치 + diff 적용 가능 확인
    ssot_sha = _sha_bytes(SSOT.read_bytes())
    if ssot_sha == BASE_SSOT_SHA:
        import subprocess
        p = subprocess.run(["git", "apply", "--check", str(PATCH_DIFF.relative_to(ROOT))], cwd=ROOT, capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
    else:
        # 12-30 이후 전환 적용 상태라면 적용 후 예상 해시와 같아야 한다(문서 재검증 신호).
        # 2027-01-01 이후 205-A 까지 적용된 상태(PATCHED_BOTH)도 같은 전환의 연장으로 허용한다.
        assert ssot_sha in (BASE_SSOT_SHA, PATCHED_SSOT_SHA, PATCHED_BOTH_SSOT_SHA, SSOT_SHA_261A), \
            f"unexpected SSOT sha after transition: {ssot_sha}"


# ---------------------------------------------------------------- 0건 검색어 모니터링 한계


def test_zero_result_monitoring_limitation_matches_repo():
    doc = _doc()
    assert "/api/events/search" in doc and "/api/events/pageview" in doc
    assert "자동 호출 배선이 0건" in doc or "호출 **0건**" in doc
    assert "GET /api/search/unified" in doc
    assert "PENDING_DATA" in doc
    assert "zero_result_query" in doc
    assert "analytics_reports_5.sql" in doc
    # 라우트·스크립트·SQL 실재
    assert EVENTS_SEARCH_ROUTE.exists() and EVENTS_PAGEVIEW_ROUTE.exists()
    assert "zero_result_query" in EVENTS_SEARCH_ROUTE.read_text(encoding="utf-8")
    assert ANALYTICS_SQL.exists() and "zero_results" in ANALYTICS_SQL.read_text(encoding="utf-8")
    for rel in ("scripts/run_zero_result_curation_pipeline.py", "scripts/curate_zero_results_v2.py",
                "scripts/audit_zero_query_coverage.py", "docs/194a-day1-7-traffic-playbook.md"):
        assert (ROOT / rel).exists(), rel
    # 205-B 배선 이후 현행 상태: 라이브 프런트엔드에서 /api/events 를 쓰는 파일은 공통 크롬
    # chrome.js(원본 site/static/js · 빌드 사본 dist/assets/js) 하나뿐이다. 이 문서 §8 의
    # "자동 호출 배선 0건"은 2026-12-29 작성 시점의 기록이고, 이후 205-B 가 진입 pageview 와
    # 검색 제출 search 2종만 같은 API 로 보내도록 배선했다(입력 중·기타 이벤트는 이 API 로 안 감).
    allowed_event_files = {"site/static/js/chrome.js", "dist/assets/js/chrome.js"}
    hits = []
    for base in ("site", "dist"):
        b = ROOT / base
        if not b.exists():
            continue
        for p in b.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".html", ".js", ".mjs", ".json", ".css", ".txt", ".xml"}:
                try:
                    if "/api/events" in p.read_text(encoding="utf-8", errors="ignore"):
                        hits.append(str(p.relative_to(ROOT)))
                except OSError:
                    pass
    unexpected = sorted(set(hits) - allowed_event_files)
    assert unexpected == [], f"unexpected frontend /api/events wiring appeared: {unexpected[:5]}"
    assert "site/static/js/chrome.js" in hits, "chrome.js 205-B 이벤트 배선이 사라졌다 — tests/203a §8 정합 필요"
    # chrome.js 가 이 API 로 보내는 이벤트는 pageview(진입 1회)와 search(제출 시에만 1회) 두 종류뿐
    chrome = (ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")
    assert re.findall(r'postEvent\("([a-z_]+)"', chrome) == ["pageview", "search"]
    assert chrome.count('postEvent("search"') == 1
    assert 'return base + "/api/events/" + kind;' in chrome
    # 전송 전 가드: opt-out·DNT/GPC(eventsAllowed) 를 통과해야만 보내고, 실패는 조용히 무시한다
    assert "function eventsAllowed()" in chrome
    assert 'if (!eventsAllowed() || typeof fetch !== "function") return false;' in chrome
    assert "nexa:analytics:optout" in chrome and "globalPrivacyControl" in chrome and "doNotTrack" in chrome
    assert "function containsPII(text)" in chrome
    # nextjs-app/src 에서도 이벤트 라우트 디렉터리 밖 호출은 205-B 프런트 배선 컴포넌트 하나뿐이다
    # (analytics-events.ts — pageview·search 2종만 호출, 입력 중 전송 없음 · 동의/opt-out 가드).
    allowed_next_event_files = {"nextjs-app/src/components/analytics-events.ts"}
    nj_hits = []
    events_dir = ROOT / "nextjs-app" / "src" / "app" / "api" / "events"
    for p in (ROOT / "nextjs-app" / "src").rglob("*"):
        if p.is_file() and p.suffix in {".ts", ".tsx", ".js", ".jsx"} and events_dir not in p.parents:
            if "/api/events" in p.read_text(encoding="utf-8", errors="ignore"):
                nj_hits.append(str(p.relative_to(ROOT)))
    nj_unexpected = sorted(set(nj_hits) - allowed_next_event_files)
    assert nj_unexpected == [], f"unexpected nextjs-app /api/events wiring appeared: {nj_unexpected[:5]}"
    events_ts = (ROOT / "nextjs-app" / "src" / "components" / "analytics-events.ts").read_text(encoding="utf-8")
    nj_endpoints = re.findall(r'postEvent\("(/api/events/[a-z]+)"', events_ts)
    assert nj_endpoints == ["/api/events/pageview", "/api/events/search"], nj_endpoints


# ---------------------------------------------------------------- PII · 금지 표현 전체


def test_no_pii_and_no_placeholders_in_doc():
    doc = _doc()
    for rx in PII_PATTERNS:
        m = rx.search(doc)
        assert not m, f"PII-like pattern in doc: {m.group(0)!r}"
    # 미완성 자리표시자(TODO·TBD·XXX) 0
    for bad in ("TODO", "TBD", "FIXME", "XXX"):
        assert bad not in doc, bad
    # 필수 금지 안내 문구
    assert "404" in doc and "Vercel 주소는 쓰지 않는다" in doc
