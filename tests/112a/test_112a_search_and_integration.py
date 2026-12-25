#!/usr/bin/env python3
"""112-A — 결과 0건 검색어 TOP 20 · 14일 KST 재검색률 집계 기준 검증 및 PR #189~#194 통합 정합성 회귀 테스트.

    python3 tests/112a/test_112a_search_and_integration.py

검증 범위 (docs/112a-search-metrics-and-pr189-194-audit.md)
  1) 문서 — 112-A 감사 문서의 필수 절·기록(확정 기준·충돌·권장 순서·후속 항목)
  2) 원천 코드 사실 — chrome.js(nexa:analytics:v1) · search.js(normalize/squish) · build.py(검색창 2개)
  3) 14일 KST 창 경계 — [D−13 00:00 KST, D+1 00:00 KST) == UTC [D−14 15:00Z, D 15:00Z), 반열린 경계
  4) 세션 재구성 — chrome.js record() 의 session_start anchor 와 같은 규칙(> 일 때만 새 세션)
  5) 기준 구현 — 정규화·squish 키·PII 제외·results<0 제외·1자 묶음·반올림·TOP 20 정렬·재검색률
  6) 고정 표본 시뮬레이션 — 합성 이벤트 78건 → 문서 `<!-- 112A-SIM -->` 스냅샷과 완전 일치
  7) 통합 스냅샷 — 문서 `<!-- 112A-INTEG -->` JSON + feed 바로가기 배지 실물 줄(1147·1149행) 확인
  8) dist(빌드 후) — 홈 검색창 2개 순서(countResults 주의 ①)·검색 색인 스키마 (dist 없으면 SKIP)

읽기 전용: 어떤 파일도 쓰지 않습니다.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

KST = timezone(timedelta(hours=9))
CHO = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
SQUASH = re.compile(r"[\s\u00a0·,./|(){}'\"’\-_·・:;+]+")
JAMO_ONLY = re.compile(r"^[\u3131-\u314e]+$")
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
PHONE_RE = re.compile(r"\+?\d[\d\s-]{7,}\d")
SESSION_GAP_MS = 30 * 60 * 1000


def normalize_term(value) -> str:
    s = "" if value is None else str(value)
    s = s.lower()
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"[\u1100-\u1112]", lambda m: CHO[ord(m.group(0)) - 0x1100], s)
    s = SQUASH.sub(" ", s)
    return s.strip()


def squish(value) -> str:
    return normalize_term(value).replace(" ", "")


def is_pii(term: str) -> bool:
    return bool(EMAIL_RE.search(term) or PHONE_RE.search(term))


def is_one_char(term: str) -> bool:
    return len(squish(term)) <= 1


def len_bucket(value) -> str:
    n = len("" if value is None else str(value))
    if n == 0:
        return "0"
    if n <= 2:
        return "1-2"
    if n <= 5:
        return "3-5"
    if n <= 10:
        return "6-10"
    if n <= 20:
        return "11-20"
    return "21+"


def pct(num: int, den: int):
    """Percentage rounded half-up to 2 decimals; None when denominator is 0."""
    if not den:
        return None
    q = (Decimal(num) * Decimal(100) / Decimal(den)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{q}%"


def kst_window(d: date):
    """14-day KST window for reference day D: [D-13 00:00 KST, D+1 00:00 KST)."""
    start_kst = datetime(d.year, d.month, d.day, tzinfo=KST) - timedelta(days=13)
    end_kst = datetime(d.year, d.month, d.day, tzinfo=KST) + timedelta(days=1)
    return start_kst, end_kst


def in_window(t_ms: int, d: date) -> bool:
    s, e = kst_window(d)
    return int(s.timestamp() * 1000) <= t_ms < int(e.timestamp() * 1000)


def split_sessions(events):
    """Anchor rule matching chrome.js record(): a new session starts when t - session_start > 30 min."""
    out = []
    start = None
    cur = None
    for ev in sorted(events, key=lambda x: (x["t"], x.get("seq", 0))):
        if start is None or ev["t"] - start > SESSION_GAP_MS:
            start = ev["t"]
            cur = []
            out.append(cur)
        cur.append(ev)
    return out


def ts(s: str) -> int:
    """'YYYY-MM-DD HH:MM:SS.mmm' in KST → epoch ms."""
    fmt = "%Y-%m-%d %H:%M:%S.%f" if "." in s else "%Y-%m-%d %H:%M:%S"
    dt = datetime.strptime(s, fmt).replace(tzinfo=KST)
    return int(dt.timestamp() * 1000)


def fmt_kst(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, tz=KST).strftime("%Y-%m-%d %H:%M:%S")


def analyse(events, d: date):
    seq = 0
    evs = []
    for e in events:
        seq += 1
        evs.append(dict(e, seq=seq))

    out_of_window = [e for e in evs if not in_window(e["t"], d)]
    win = [e for e in evs if in_window(e["t"], d)]
    pii = [e for e in win if is_pii(e["q"])]
    rest = [e for e in win if not is_pii(e["q"])]
    unknown = [e for e in rest if e.get("results", 0) < 0]
    valid = [e for e in rest if e.get("results", 0) >= 0]

    terms = {}
    for e in valid:
        key = squish(e["q"])
        rec = terms.setdefault(key, {"key": key, "display": normalize_term(e["q"]), "events": []})
        rec["events"].append(e)

    summary = {
        "valid_search_events": len(valid),
        "search_events": sum(1 for e in valid if e["e"] == "search"),
        "no_result_events": sum(1 for e in valid if e["e"] == "search_no_result"),
        "unknown_results_events": len(unknown),
        "pii_excluded_events": len(pii),
        "out_of_window_events": len(out_of_window),
        "distinct_terms": len(terms),
    }

    rows = []
    resumed = 0
    zero_terms = 0
    zero_then = 0
    one_char = {"terms": [], "n": 0, "empty": 0}
    for key, rec in terms.items():
        evs_t = rec["events"]
        sess = split_sessions(evs_t)
        n = len(evs_t)
        empty = sum(1 for e in evs_t if e["e"] == "search_no_result")
        last = max(e["t"] for e in evs_t)
        is_research = len(sess) >= 2
        if is_research:
            resumed += 1
        found_later = False
        if empty > 0:
            zero_terms += 1
            first_zero_t = min(e["t"] for e in evs_t if e["e"] == "search_no_result")
            for e in evs_t:
                if e["e"] == "search" and e["t"] >= first_zero_t:
                    found_later = True
            if is_research or found_later:
                zero_then += 1
        if len(key) <= 1:
            one_char["terms"].append(key)
            one_char["n"] += n
            one_char["empty"] += empty
            continue
        flags = []
        if is_research:
            flags.append("재검색")
        if found_later:
            flags.append("해소")
        rows.append({
            "term": rec["display"],
            "key": key,
            "n": n,
            "empty": empty,
            "empty_rate": pct(empty, n),
            "sessions": len(sess),
            "last_kst": fmt_kst(last),
            "zero_recheck": ("·".join(flags) if flags else "없음") if empty > 0 else "-",
            "small": n < 3,
            "last": last,
        })

    top = sorted([r for r in rows if r["empty"] > 0],
                 key=lambda r: (-r["empty"], -r["n"], -r["last"], r["key"]))[:20]
    top20 = []
    for i, r in enumerate(top, 1):
        top20.append({
            "rank": i, "term": r["term"], "key": r["key"], "n": r["n"], "empty": r["empty"],
            "empty_rate": r["empty_rate"], "sessions": r["sessions"], "last_kst": r["last_kst"],
            "zero_recheck": r["zero_recheck"], "small": r["small"],
        })

    summary.update({
        "researched_terms": resumed,
        "zero_terms": zero_terms,
        "zero_then_resolved_or_researched": zero_then,
        "researched_rate": pct(resumed, len(terms)),
        "zero_then_rate": pct(zero_then, zero_terms),
        "sample_zero_result_rate": pct(summary["no_result_events"], summary["valid_search_events"]),
    })
    s, e = kst_window(d)
    snap = {
        "reference_day_kst": d.isoformat(),
        "window_kst": [s.isoformat(), e.isoformat()],
        "window_utc": [s.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                       e.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")],
        "summary": summary,
        "top20": top20,
        "one_char_group": one_char,
        "unknown_terms": sorted({normalize_term(e["q"]) for e in unknown}),
        "pii_excluded_terms": sorted({normalize_term(e["q"]) for e in pii}),
        "out_of_window_terms": sorted({normalize_term(e["q"]) for e in out_of_window}),
        "top20_omitted_zero_terms": len([r for r in rows if r["empty"] > 0]) - len(top20),
    }
    return snap


def fixture_events():
    """Deterministic synthetic local-analytics events (KST local times)."""
    E = []

    def add(e, when, q, results, lang="ko"):
        E.append({"e": e, "t": ts(when), "q": q, "results": results, "lang": lang})

    # 1) 초성 term: exact window start, 30-minute session boundary (exact → same session, +1ms → new session), later resolved
    add("search_no_result", "2026-12-11 00:00:00.000", "ㅅㅂㅍㄹㅅ", 0)
    add("search_no_result", "2026-12-11 00:20:00.000", "ㅅㅂㅍㄹㅅ", 0)
    add("search_no_result", "2026-12-11 00:30:00.000", "ㅅㅂㅍㄹㅅ", 0)
    add("search_no_result", "2026-12-11 00:30:00.001", "ㅅㅂㅍㄹㅅ", 0)   # new session
    add("search", "2026-12-12 09:00:00.000", "ㅅㅂㅍㄹㅅ", 2)             # 해소

    # 2) spacing variants share one squish key, different sessions
    add("search_no_result", "2026-12-13 10:00:00.000", "실버 팰리스", 0)
    add("search_no_result", "2026-12-13 10:10:00.000", "실버팰리스", 0)
    add("search_no_result", "2026-12-13 11:00:00.000", "실버팰리스", 0)

    # 3) 재검색 (same session twice + other session once)
    add("search_no_result", "2026-12-14 08:00:00.000", "시계탑", 0)
    add("search_no_result", "2026-12-14 08:10:00.000", "시계탑", 0)
    add("search_no_result", "2026-12-15 08:00:00.000", "시계탑", 0)
    # out-of-window event for the same term (must not count)
    add("search_no_result", "2026-12-10 23:59:59.999", "시계탑", 0)

    # 4) 표본 적음 (n=1)
    add("search_no_result", "2026-12-16 12:00:00.000", "은색궁전", 0)

    # 5) same session only → 재검색 아님
    add("search_no_result", "2026-12-17 12:00:00.000", "신시아", 0)
    add("search_no_result", "2026-12-17 12:05:00.000", "신시아", 0)

    # 6) 0건 → 같은 세션에서 결과 있음(해소)
    add("search_no_result", "2026-12-18 09:00:00.000", "활력240", 0)
    add("search", "2026-12-18 09:05:00.000", "활력240", 1)

    # 7) 0건 → 다음 세션 결과 있음(재검색·해소)
    add("search_no_result", "2026-12-19 22:00:00.000", "거울시계", 0)
    add("search", "2026-12-20 22:00:00.000", "거울시계", 3)

    # 8) 재검색 with n=2 (<3 → 표본 적음)
    add("search_no_result", "2026-12-20 13:00:00.000", "증강3택", 0)
    add("search_no_result", "2026-12-21 13:00:00.000", "증강3택", 0)

    # 9) last-second of the window included
    add("search_no_result", "2026-12-22 10:00:00.000", "보석건틀릿", 0)
    add("search_no_result", "2026-12-24 23:59:59.000", "보석건틀릿", 0)

    # 10) 초성 term boundary: exact 30m same session, +1ms new session
    add("search_no_result", "2026-12-22 11:00:00.000", "ㅍㅋㅁ", 0)
    add("search_no_result", "2026-12-22 11:30:00.000", "ㅍㅋㅁ", 0)
    add("search_no_result", "2026-12-22 11:30:00.001", "ㅍㅋㅁ", 0)

    # 11) 4배약점 / 10M1NTRNR
    add("search_no_result", "2026-12-23 09:00:00.000", "상성표", 0)
    add("search_no_result", "2026-12-23 09:30:00.001", "상성표", 0)
    add("search_no_result", "2026-12-23 10:00:00.000", "4배약점", 0)
    add("search_no_result", "2026-12-23 11:00:00.000", "10m1ntrnr", 0)   # trackSearch lowercases
    add("search_no_result", "2026-12-23 12:00:00.000", "10m1ntrnr", 0)

    # 12) extra zero-result terms to exceed TOP 20 (some ties)
    extra = [
        ("제로검색01", 5, ["2026-12-15 10:00:00.000"]),
        ("제로검색02", 4, ["2026-12-15 11:00:00.000"]),
        ("제로검색03", 4, ["2026-12-15 12:00:00.000"]),   # tie with 02 → codepoint order 02 before 03
        ("제로검색04", 3, ["2026-12-16 10:00:00.000"]),
        ("제로검색05", 3, ["2026-12-16 11:00:00.000"]),
        ("제로검색06", 3, ["2026-12-16 12:00:00.000"]),
        ("제로검색07", 2, ["2026-12-16 13:00:00.000"]),
        ("제로검색08", 2, ["2026-12-16 14:00:00.000"]),
        ("제로검색09", 2, ["2026-12-16 15:00:00.000"]),
        ("제로검색10", 2, ["2026-12-16 16:00:00.000"]),
        ("제로검색11", 1, ["2026-12-16 17:00:00.000"]),
        ("제로검색12", 1, ["2026-12-16 18:00:00.000"]),
    ]
    for term, cnt, base in extra:
        base_t = ts(base[0])
        for i in range(cnt):
            add("search_no_result", datetime.fromtimestamp((base_t + i * 1000) / 1000, tz=KST).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], term, 0)

    # 12-1) exact tie (empty, n, last equal) → codepoint ascending key order (테스트a before 테스트b)
    add("search_no_result", "2026-12-16 17:00:00.000", "테스트a", 0)
    add("search_no_result", "2026-12-16 17:01:00.000", "테스트a", 0)
    add("search_no_result", "2026-12-16 17:00:00.000", "테스트b", 0)
    add("search_no_result", "2026-12-16 17:01:00.000", "테스트b", 0)

    # 13) normal (result > 0) terms → denominator only
    add("search", "2026-12-12 10:00:00.000", "롤", 3)
    add("search", "2026-12-12 11:00:00.000", "원신", 2)
    add("search", "2026-12-13 10:00:00.000", "명조", 2)
    add("search", "2026-12-14 10:00:00.000", "스타레일", 2)
    add("search", "2026-12-25 00:00:00.000", "명조", 2)   # out of window (end exclusive)

    # 14) results < 0 → unknown (excluded from rates)
    add("search", "2026-12-14 15:00:00.000", "로딩검색", -1)
    add("search", "2026-12-14 15:01:00.000", "로딩검색", -1)

    # 15) PII → excluded
    add("search_no_result", "2026-12-14 20:00:00.000", "test@example.com", 0)
    add("search_no_result", "2026-12-14 20:01:00.000", "010-1234-5678", 0)

    # 16) 1-char → excluded (counted separately)
    add("search_no_result", "2026-12-15 20:00:00.000", "ㅇ", 0)
    add("search_no_result", "2026-12-15 20:01:00.000", "ㅇ", 0)

    # deterministic in original order
    return E


if __name__ == "__main__":
    snap = analyse(fixture_events(), date(2026, 12, 24))
    print(json.dumps(snap, ensure_ascii=False, indent=2))


# ============================================================================ 체크 헬퍼
ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
DOC_PATH = ROOT / "docs/112a-search-metrics-and-pr189-194-audit.md"
DOC_TEXT = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""
CHROME_JS = (ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")
SEARCH_JS = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
BUILD_PY = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
FEED_HTML = (ROOT / "site/extra/feed/index.html").read_text(encoding="utf-8")

passed = 0
failed = 0
skipped = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print("PASS " + name)
    else:
        failed += 1
        print("FAIL " + name + " " + detail)


def skip(name, why):
    global skipped
    skipped += 1
    print("SKIP " + name + " — " + why)


def json_block(text, marker):
    at = text.find(marker)
    if at < 0:
        return None
    start = text.find("```json", at)
    if start < 0:
        return None
    end = text.find("```", start + 7)
    try:
        return json.loads(text[start + 7:end].strip())
    except Exception:
        return None


# ============================================================================ 1. 문서
check("문서 존재", DOC_PATH.exists() and len(DOC_TEXT) > 10000, "len=%d" % len(DOC_TEXT))
check("문서에 충돌 표식 없음", "<<<<<<<" not in DOC_TEXT and ">>>>>>>" not in DOC_TEXT)
for token, label in [
    ("## 1.", "1장"), ("## 2.", "2장"), ("## 3.", "3장"), ("## 4.", "4장"), ("## 5.", "5장"),
    ("결과 0건 검색어", "0건 검색어"), ("TOP 20", "TOP 20"),
    ("14일 KST 재검색률", "14일 KST 재검색률"),
    ("[D−13 00:00:00 KST, D+1 00:00:00 KST)", "KST 반열린 창 경계"),
    ("[D−14 15:00:00Z, D 15:00:00Z)", "UTC 환산 경계"),
    ("확정", "최종 확정 표기"), ("squish", "squish 키"), ("session_start", "세션 anchor"),
    ("anchor", "anchor 규칙"), ("countResults", "countResults 판정"),
    ("results < 0", "results<0 제외"), ("PII", "PII 배제"), ("GA4", "GA4 원천"),
    ("원문", "검색어 원문 미전송"), ("q_len", "q_len 버킷"), ("has_q", "has_q"),
    ("120건", "events 120건 상한"), ("40종", "terms 40종 상한"),
    ("기타(1자)", "1자 묶음"), ("코드포인트", "동률 코드포인트 기준"),
    ("로딩 스켈레톤", "results 주의 ③"), ("오버레이", "홈 오버레이 검색 주의"),
    ("고정 표본", "고정 표본 시뮬레이션"),
    ("#185", "PR #185"), ("#189", "PR #189"), ("#190", "PR #190"), ("#191", "PR #191"),
    ("#192", "PR #192"), ("#193", "PR #193"), ("#194", "PR #194"),
    ("교집합", "파일 교집합"), ("충돌", "충돌"), ("권장 순서", "권장 병합 순서"),
    ("work/112a-merge-check", "임시 워크트리 경로"), ("worktree remove", "워크트리 정리"),
    ("tests/109a/test_109a_readiness.py", "109-A 테스트 파일"), ("109a", "109a 회귀"),
    ("원신 허브", "원신 허브 배지"), ("스타레일 허브", "스타레일 허브 배지"),
    ("7.3", "원신 7.3"), ("4.8", "스타레일 4.8"), ("112-B", "112-B 범위 제외"),
    ("수정 0건", "코드·데이터 수정 0건"),
]:
    check("문서: " + label, token in DOC_TEXT)

# ============================================================================ 2. chrome.js 원천 코드 사실
for token, label in [
    ('var KEY = "nexa:analytics:v1";', "로컬 키 nexa:analytics:v1"),
    ("var MAX_EVENTS = 120;", "events 120건 상한"),
    ("var MAX_TERMS = 40;", "terms 40종 상한"),
    ("var SESSION_GAP = 30 * 60 * 1000;", "세션 30분 상수"),
    ("var SEARCH_IDLE = 800;", "입력 정지 800ms"),
    ("clean(term, 60).toLowerCase()", "trackSearch 1차 정규화(60자·소문자)"),
    ("if (!query || query === lastTerm) return;", "연속 동일 검색어 무시"),
    ("var empty = results === 0;", "0건 판정 results===0"),
    ('record(empty ? "search_no_result" : "search", { q: query, results: results, lang: langOf() });', "검색 이벤트 record"),
    ("var entry = store.searches.terms[query] || { n: 0, empty: 0, last: 0 };", "terms 항목 {n, empty, last}"),
    ('document.querySelector("[data-search-results]")', "첫 [data-search-results] 문서 전체 조회"),
    ('document.querySelector("[data-search-empty]")', "첫 [data-search-empty] 문서 전체 조회"),
    ("if (!list || !list.children) return -1;", "목록 없으면 -1"),
    ("if (empty && empty.hidden === false) return 0;", "empty 표시 중이면 0"),
    ("return list.children.length;", "그 외 목록 자식 수"),
    ("if (!store.session_start || now - store.session_start > SESSION_GAP) {", "세션 시작 anchor(> 일 때만 새 세션)"),
    ("store.session_start = now;", "session_start 갱신"),
    ('if (!clean(value)) { lastTerm = ""; return; }', "입력 비우면 lastTerm 초기화"),
    ('ls.getItem(CONSENT_KEY) === "granted"', "동의 granted 일 때만"),
]:
    check("chrome.js: " + label, token in CHROME_JS)

safe_start = CHROME_JS.find("var SAFE_KEYS = {")
safe_block = CHROME_JS[safe_start:CHROME_JS.find("};", safe_start) + 2]
check("chrome.js: SAFE_KEYS 에 results·lang 포함, q 미포함",
      "results: 1" in safe_block and "lang: 1" in safe_block and not re.search(r"\bq\s*:", safe_block))
check("chrome.js: q → has_q·q_len (원문 미전송)",
      'out["has_" + key]' in CHROME_JS and 'out[key + "_len"] = lenBucket(value);' in CHROME_JS)
check("chrome.js: lenBucket 버킷 경계 2·5·10·20·21+",
      'if (n <= 2) return "1-2";' in CHROME_JS and 'if (n <= 5) return "3-5";' in CHROME_JS
      and 'if (n <= 10) return "6-10";' in CHROME_JS and 'if (n <= 20) return "11-20";' in CHROME_JS
      and 'return "21+";' in CHROME_JS)
check("chrome.js: scrubPII 이메일·전화 패턴",
      r"/[^\s@]+@[^\s@]+\.[^\s@]+/" in CHROME_JS and r"/\+?\d[\d\s-]{7,}\d/" in CHROME_JS)
check("chrome.js: forward 가 page_location 경로만·page_referrer 빈값",
      "payload.page_location = loc;" in CHROME_JS and 'payload.page_referrer = "";' in CHROME_JS)

# ============================================================================ 3. search.js 정규화 규칙
nstart = SEARCH_JS.find("function normalize(value)")
nblock = SEARCH_JS[nstart:SEARCH_JS.find("function squish", nstart)]
check("search.js: normalize 순서 lowercase → NFKC",
      0 <= nblock.find(".toLowerCase()") < nblock.find('.normalize("NFKC")'))
check("search.js: normalize 자모 복원(U+1100~1112 → CHO)",
      ".replace(/[\\u1100-\\u1112]/g" in nblock and "return CHO[ch.charCodeAt(0) - 0x1100];" in nblock)
check("search.js: normalize 구두점→공백(SQUASH)·trim",
      "var SQUASH =" in SEARCH_JS and "SQUASH" in nblock and ".trim()" in nblock)
check("search.js: JAMO_ONLY 초성 전용 정규식",
      r"var JAMO_ONLY = /^[\u3131-\u314e]+$/;" in SEARCH_JS)
check("search.js: squish 공백 제거",
      'function squish(value)' in SEARCH_JS and '.replace(/ /g, "")' in SEARCH_JS)
check("search.js: initials 초성 함수·CHO 표",
      "function initials(text)" in SEARCH_JS and "var CHO = [" in SEARCH_JS)

# ============================================================================ 4. 14일 KST 창 경계
D = date(2026, 12, 24)
s, e = kst_window(D)
check("KST 창: 시작 2026-12-11 00:00:00+09:00", s.isoformat() == "2026-12-11T00:00:00+09:00", s.isoformat())
check("KST 창: 끝 2026-12-25 00:00:00+09:00 (배타)", e.isoformat() == "2026-12-25T00:00:00+09:00", e.isoformat())
check("UTC 환산: [2026-12-10T15:00:00Z, 2026-12-24T15:00:00Z)",
      s.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == "2026-12-10T15:00:00Z"
      and e.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == "2026-12-24T15:00:00Z")
check("창 길이 정확히 14일", int(e.timestamp() * 1000) - int(s.timestamp() * 1000) == 14 * 86400 * 1000)
s_ms, e_ms = int(s.timestamp() * 1000), int(e.timestamp() * 1000)
check("경계: 시작 정각 포함(>=)", in_window(s_ms, D))
check("경계: 시작 1ms 전 제외", not in_window(s_ms - 1, D))
check("경계: 끝 1ms 전 포함", in_window(e_ms - 1, D))
check("경계: 끝 정각 제외(<)", not in_window(e_ms, D))
check("경계: D−13일 00:00:00.000 KST", in_window(ts("2026-12-11 00:00:00.000"), D))
check("경계: D−14일 23:59:59.999 KST 제외", not in_window(ts("2026-12-10 23:59:59.999"), D))
check("경계: D일 23:59:59.999 KST 포함", in_window(ts("2026-12-24 23:59:59.999"), D))
check("경계: D+1일 00:00:00.000 KST 제외", not in_window(ts("2026-12-25 00:00:00.000"), D))
s2, e2 = kst_window(date(2026, 1, 1))
check("다른 기준일 D=2026-01-01 UTC [2025-12-18T15:00Z, 2026-01-01T15:00Z)",
      s2.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == "2025-12-18T15:00:00Z"
      and e2.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == "2026-01-01T15:00:00Z")
check("KST 오프셋 항상 +9시간(DST 없음)", s2.utcoffset() == timedelta(hours=9) and e2.utcoffset() == timedelta(hours=9))

# ============================================================================ 5. 세션 재구성(anchor) 경계
t0 = ts("2026-12-11 00:00:00.000")


def ev(t):
    return {"t": t, "e": "search_no_result", "q": "x", "results": 0}


g = split_sessions([ev(t0), ev(t0 + 20 * 60000), ev(t0 + 30 * 60000)])
check("세션: 시작+30분 정확히는 같은 세션", len(g) == 1 and len(g[0]) == 3, str([len(x) for x in g]))
g = split_sessions([ev(t0), ev(t0 + 30 * 60000 + 1)])
check("세션: 시작+30분+1ms 는 새 세션", len(g) == 2 and [len(x) for x in g] == [1, 1], str([len(x) for x in g]))
g = split_sessions([ev(t0), ev(t0 + 20 * 60000), ev(t0 + 40 * 60000)])
check("세션: 0·20·40분 → 2세션(간격 20분이어도 시작 기준 30분 초과)",
      [len(x) for x in g] == [2, 1], str([len(x) for x in g]))
g = split_sessions([ev(t0 + 5000), ev(t0), ev(t0 + 2000)])
check("세션: 입력 순서와 무관하게 t 정렬", [len(x) for x in g] == [3])
g = split_sessions([ev(t0), ev(t0), ev(t0)])
check("세션: 같은 시각 이벤트는 한 세션", len(g) == 1 and len(g[0]) == 3)


def chrome_sessions(times):
    """chrome.js record(): now - session_start > SESSION_GAP 일 때만 새 세션."""
    n = 0
    start = 0
    for t in times:
        if not start or t - start > SESSION_GAP_MS:
            start = t
            n += 1
    return n


sample = [t0, t0 + 10 * 60000, t0 + 25 * 60000, t0 + 30 * 60000, t0 + 30 * 60000 + 1,
          t0 + 50 * 60000, t0 + 70 * 60000, t0 + 90 * 60000 + 1]
check("세션: split_sessions 수 == chrome.js record() session_start 규칙",
      len(split_sessions([ev(t) for t in sample])) == chrome_sessions(sample) == 3,
      "%d vs %d" % (len(split_sessions([ev(t) for t in sample])), chrome_sessions(sample)))

# ============================================================================ 6. 기준 구현 단위 경계
check("normalize: 소문자·공백 축약", normalize_term("  SILVER   Palace ") == "silver palace")
check("normalize: 구두점→공백", normalize_term("실버,팰리스/팰리스") == "실버 팰리스 팰리스")
check("normalize: 호환 자모 U+3131~ 는 CHO 로 복원", normalize_term("ㅅㅂㅍㄹㅅ") == "ㅅㅂㅍㄹㅅ")
check("normalize: NFKC 전각 영문", normalize_term("ＡＢＣ") == "abc")
check("squish: 띄어쓰기 무시(실버 팰리스 == 실버팰리스)", squish("실버 팰리스") == squish("실버팰리스") == "실버팰리스")
check("초성만 입력은 JAMO_ONLY 로 별도 키 유지", bool(JAMO_ONLY.match(squish("ㅅㅂㅍㄹㅅ"))) and squish("ㅅㅂㅍㄹㅅ") == "ㅅㅂㅍㄹㅅ")
check("동의어는 합치지 않음(실팰 ≠ 실버 팰리스)", squish("실팰") != squish("실버 팰리스"))
check("PII: 이메일·전화 검출", is_pii("test@example.com") and is_pii("a@b.co") and is_pii("010-1234-5678") and is_pii("+82 10 2766 3808"))
check("PII: 일반 검색어는 아님", not is_pii("실버 팰리스") and not is_pii("10m1ntrnr"))
for v, b in [("", "0"), ("a", "1-2"), ("ab", "1-2"), ("abc", "3-5"), ("abcde", "3-5"), ("abcdef", "6-10"),
             ("abcdefghij", "6-10"), ("abcdefghijk", "11-20"), ("a" * 20, "11-20"), ("a" * 21, "21+"), ("a" * 60, "21+")]:
    check("lenBucket: len=%d → %s" % (len(v), b), len_bucket(v) == b, len_bucket(v))
for num, den, want in [(1, 3, "33.33%"), (2, 3, "66.67%"), (1, 2, "50.00%"), (0, 5, "0.00%"),
                       (9, 32, "28.13%"), (10, 28, "35.71%"), (65, 72, "90.28%"), (0, 0, None)]:
    check("pct: %d/%d → %s" % (num, den, want), pct(num, den) == want, str(pct(num, den)))

# ============================================================================ 7. 고정 표본 시뮬레이션 == 문서 스냅샷
E = fixture_events()
check("고정 표본: 합성 이벤트 78건", len(E) == 78, str(len(E)))
SNAP = analyse(E, D)
doc_snap = json_block(DOC_TEXT, "<!-- 112A-SIM -->")
check("문서 <!-- 112A-SIM --> JSON 파싱", isinstance(doc_snap, dict))
if isinstance(doc_snap, dict):
    check("고정 표본: analyse(고정 이벤트) == 문서 112A-SIM 스냅샷(완전 일치)", SNAP == doc_snap,
          "diff keys=" + ",".join(k for k in SNAP if SNAP.get(k) != doc_snap.get(k)))

sm = SNAP["summary"]
check("표본 요약: 유효 검색 이벤트 72 · search 7 · search_no_result 65",
      (sm["valid_search_events"], sm["search_events"], sm["no_result_events"]) == (72, 7, 65), str(sm))
check("표본 요약: results<0 제외 2건", sm["unknown_results_events"] == 2)
check("표본 요약: PII 제외 2건", sm["pii_excluded_events"] == 2)
check("표본 요약: 14일 창 밖 제외 2건", sm["out_of_window_events"] == 2)
check("표본 요약: 검색어 수 32(1자 포함)", sm["distinct_terms"] == 32)
check("표본 지표: 재검색된 검색어 9 / 32 = 28.13%", sm["researched_terms"] == 9 and sm["researched_rate"] == "28.13%")
check("표본 지표: 0건 후 재검색·해소 10 / 0건 검색어 28 = 35.71%",
      sm["zero_terms"] == 28 and sm["zero_then_resolved_or_researched"] == 10 and sm["zero_then_rate"] == "35.71%")
check("표본 지표: 표본 0건 비율 65/72 = 90.28%", sm["sample_zero_result_rate"] == "90.28%")

top = SNAP["top20"]
check("TOP 20: 행 20개", len(top) == 20, str(len(top)))
check("TOP 20: 1위 제로검색01 (empty=5, n=5)", top[0]["term"] == "제로검색01" and top[0]["empty"] == 5 and top[0]["n"] == 5)
check("TOP 20: 2위 ㅅㅂㅍㄹㅅ (empty=4, n=5, sessions=3, 재검색·해소)",
      top[1]["term"] == "ㅅㅂㅍㄹㅅ" and top[1]["empty"] == 4 and top[1]["n"] == 5
      and top[1]["sessions"] == 3 and top[1]["zero_recheck"] == "재검색·해소")
check("TOP 20: 5위 ㅍㅋㅁ · 9위 시계탑 · 10위 실버 팰리스",
      top[4]["term"] == "ㅍㅋㅁ" and top[8]["term"] == "시계탑" and top[9]["term"] == "실버 팰리스")
check("TOP 20: 공백 변형 실버 팰리스/실버팰리스 한 행으로 합산(n=3, sessions=2)",
      top[9]["n"] == 3 and top[9]["sessions"] == 2 and top[9]["zero_recheck"] == "재검색")
check("TOP 20: 동률 4번째 기준 코드포인트 오름차순(테스트a → 테스트b)",
      top[15]["term"] == "테스트a" and top[16]["term"] == "테스트b"
      and top[15]["empty"] == top[16]["empty"] and top[15]["n"] == top[16]["n"]
      and top[15]["last_kst"] == top[16]["last_kst"])
check("TOP 20: 정렬 단조(empty↓, n↓, last↓)",
      all((top[i]["empty"], top[i]["n"], top[i]["last_kst"]) >= (top[i + 1]["empty"], top[i + 1]["n"], top[i + 1]["last_kst"])
          for i in range(len(top) - 1)))
check("TOP 20: n<3 행은 표본 적음 표시", all(r["small"] == (r["n"] < 3) for r in top))
def term_events(term):
    return sorted([e for e in E if in_window(e["t"], D) and not is_pii(e["q"])
                   and squish(e["q"]) == squish(term) and e.get("results", 0) >= 0], key=lambda x: x["t"])


def term_stats(term):
    evs_t = term_events(term)
    return {"n": len(evs_t), "empty": sum(1 for e in evs_t if e["e"] == "search_no_result"),
            "sessions": len(split_sessions(evs_t)),
            "has_search": any(e["e"] == "search" for e in evs_t)}


st_x = term_stats("신시아")
check("같은 세션 반복(신시아): sessions=1 → 재검색 아님",
      st_x["sessions"] == 1 and not st_x["has_search"] and st_x["n"] == 2, str(st_x))
st_h = term_stats("활력240")
check("0건→같은 세션 결과(활력240): sessions=1·has_search → 해소", st_h["sessions"] == 1 and st_h["has_search"], str(st_h))
st_g = term_stats("거울시계")
check("0건→다른 세션 결과(거울시계): sessions=2·has_search → 재검색·해소", st_g["sessions"] == 2 and st_g["has_search"], str(st_g))
check("창 마지막 초 이벤트 포함(보석건틀릿 last 2026-12-24 23:59:59)",
      next(r for r in top if r["term"] == "보석건틀릿")["last_kst"] == "2026-12-24 23:59:59")
check("창 밖 이벤트는 제외(시계탑 n=3 — 12-10 23:59:59.999 미포함)", term_stats("시계탑")["n"] == 3)
check("TOP 20 밖 0건 검색어(활력240·거울시계)는 top20 에 없음", all(r["term"] not in ("활력240", "거울시계") for r in top))
check("TOP 20: 결과 0건 아닌 항목 없음", all(r["empty"] > 0 for r in top))
check("TOP 20 제외: unknown(results<0) 로딩검색", SNAP["unknown_terms"] == ["로딩검색"])
check("TOP 20 제외: PII 검색어 2종", len(SNAP["pii_excluded_terms"]) == 2)
check("1자 검색어는 기타(1자) 묶음(롤·ㅇ)", SNAP["one_char_group"] == {"terms": ["롤", "ㅇ"], "n": 3, "empty": 2})
check("TOP 20 밖 0건 검색어 7개", SNAP["top20_omitted_zero_terms"] == 7)
check("창 밖 검색어: 명조·시계탑", SNAP["out_of_window_terms"] == ["명조", "시계탑"])

# ============================================================================ 8. 통합 스냅샷 <!-- 112A-INTEG -->
INTEG = json_block(DOC_TEXT, "<!-- 112A-INTEG -->")
check("문서 <!-- 112A-INTEG --> JSON 파싱", isinstance(INTEG, dict))
if isinstance(INTEG, dict):
    check("INTEG: source_head", INTEG.get("source_head") == "4a7389f62a09511ebd1393aa850c6cc98f063689")
    prs = INTEG.get("prs") or []
    check("INTEG: PR 10개(185~194)", [p["n"] for p in prs] == list(range(185, 195)), str([p.get("n") for p in prs]))
    check("INTEG: HEAD 40자 hex", all(re.fullmatch(r"[0-9a-f]{40}", p.get("head", "")) for p in prs))
    check("INTEG: 변경 파일 수 [14,5,1,6,9,2,7,4,3,10]", [p.get("files") for p in prs] == [14, 5, 1, 6, 9, 2, 7, 4, 3, 10])
    want_conf = {
        (186, 189): ["site/static/css/style.css", "site/static/css/tool-pages.css", "site/static/js/tool-pages.js"],
        (186, 192): ["site/static/css/tool-pages.css", "site/static/js/tool-pages.js"],
        (188, 189): ["site/static/css/style.css"],
        (189, 192): ["site/static/css/tool-pages.css", "site/static/js/tool-pages.js"],
    }
    got_conf = {(c["a"], c["b"]): c["files"] for c in INTEG.get("pairwise_conflicts") or []}
    check("INTEG: 쌍별 충돌 4쌍(186×189, 186×192, 188×189, 189×192)", got_conf == want_conf, str(got_conf))
    cum = INTEG.get("cumulative") or {}
    a = cum.get("A_with_185_188") or {}
    b = cum.get("B_189_194_only") or {}
    check("INTEG: 누적 A 순서 185→…→194 · 충돌 해소 지점 189, 192",
          a.get("order") == [185, 186, 187, 188, 189, 190, 191, 192, 193, 194] and a.get("conflict_at") == [189, 192])
    check("INTEG: 누적 B 순서 189→…→194 · 충돌 해소 지점 192",
          b.get("order") == [189, 190, 191, 192, 193, 194] and b.get("conflict_at") == [192])
    st = INTEG.get("stale_test_after_merge") or {}
    check("INTEG: 109a stale check 기록(241행, 1종 FAIL)",
          st.get("file") == "tests/109a/test_109a_readiness.py" and st.get("line") == 241 and st.get("pr") == 190)
    fups = INTEG.get("followups") or []
    feed_lines = FEED_HTML.splitlines()
    check("INTEG: 후속 항목 2건(원신 7.3, 스타레일 4.8 — 114-A 반영 결합본, 114-B 갱신)", len(fups) == 2, str(len(fups)))
    ok_f = True
    for f in fups:
        ln = f.get("line", 0)
        if (not (1 <= ln <= len(feed_lines)) or f.get("hub") not in feed_lines[ln - 1]
                or f.get("current_version") not in feed_lines[ln - 1]):
            ok_f = False
    check("feed 바로가기 실물 줄: 1147 원신 허브 7.3 · 1149 스타레일 허브 4.8", ok_f)
    check("feed 실물 확인: 1147행 원신·1149행 스타레일",
          "원신 허브" in feed_lines[1146] and "7.3" in feed_lines[1146]
          and "스타레일 허브" in feed_lines[1148] and "4.8" in feed_lines[1148])

# ============================================================================ 9. dist(빌드 후)
if not DIST.exists():
    skip("dist 검사", "dist/ 없음 — build.py --clean 먼저 실행")
else:
    home = DIST / "ko/index.html"
    h = home.read_text(encoding="utf-8") if home.exists() else ""
    check("dist 홈: [data-search-results] 2개(인라인 → 오버레이 순서)", h.count("data-search-results") == 2
          and 0 <= h.find("q-inline-results") < h.find("q-overlay-results"), "find=%d/%d" % (h.find("q-inline-results"), h.find("q-overlay-results")))
    check("dist 홈: [data-search-empty] 2개", h.count("data-search-empty") == 2)
    sjson = DIST / "assets/data/search.json"
    if not sjson.exists():
        skip("dist 검색 색인", "search.json 없음")
    else:
        sd = json.loads(sjson.read_text(encoding="utf-8"))
        en = sd.get("entries") or []
        check("dist search.json: {generated_at, build_id, entries} · 300+", all(k in sd for k in ("generated_at", "build_id", "entries")) and len(en) > 300, str(len(en)))
        check("dist search.json: 해시 파일 search-<build_id>.json 존재", (DIST / ("assets/data/search-%s.json" % sd["build_id"])).exists())
        check("dist search.json: entry 필수 키 kind·cat·lang·title·url·keys",
              all(all(k in e0 for k in ("kind", "cat", "lang", "title", "url", "keys")) for e0 in en))
        check("dist search.json: 이메일 형태 PII 0건",
              not any(EMAIL_RE.search("%s %s %s" % (e0.get("title", ""), e0.get("keys", ""), e0.get("url", ""))) for e0 in en))
    for cand in ("dist/404.html", "dist/robots.txt", "dist/sitemap.xml"):
        check("dist: " + cand, (ROOT / cand).exists())

print("")
print("[112-A] %d passed · %d failed · %d skipped" % (passed, failed, skipped))
if failed:
    sys.exit(1)
print("[112-A] 통과 — 0건 검색어·14일 KST 재검색률 기준 검증 · PR #189~#194 통합 정합성 OK")
