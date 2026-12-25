"""122-C: /api/events/search 부하·예외(장애/타임아웃) 복원력 및 PII 차단 정규식 보안 퍼징 테스트."""
from __future__ import annotations

import concurrent.futures
import re
import time
import unittest
from dataclasses import dataclass, field

# PII 차단 정규식 (이메일·전화번호·URL 변형 케이스 -> null 마스킹)
EMAIL_RE = re.compile(
    r"(?i)(?:[a-z0-9._%+-]+\s*@\s*[a-z0-9-]+(?:\s*\.\s*[a-z]{2,})+)"
)
PHONE_RE = re.compile(
    r"(?<!\d)(?:"
    r"(?:\+?82[\s.-]?)?0?1[016789][\s.-]?\d{3,4}[\s.-]?\d{4}"
    r"|0[2-6][1-5]?[\s.-]\d{3,4}[\s.-]\d{4}"
    r"|(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}"
    r")(?!\d)"
)
URL_RE = re.compile(
    r"(?i)(?:"
    r"(?:https?|ftp|javascript|data)\s*:"
    r"|//[a-z0-9.-]+\.[a-z]{2,}"
    r"|\bwww\.[a-z0-9-]+(?:\.[a-z0-9-]+)+"
    r"|\b[a-z0-9-]+\.(?:com|net|org|kr|co\.kr|io|gg|ly|me|tv|xyz|dev|app)/[^\s]*"
    r")"
)
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]+")
MAX_QUERY_LEN = 80


def sanitize_search_query(raw: str | None) -> str | None:
    """검색어 정규화 + PII(이메일·전화번호·URL) 포함 시 None(null) 마스킹 + 80자 제한."""
    if raw is None:
        return None
    cleaned = CONTROL_RE.sub(" ", str(raw)).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return None
    if EMAIL_RE.search(cleaned) or PHONE_RE.search(cleaned) or URL_RE.search(cleaned):
        return None
    return cleaned[:MAX_QUERY_LEN]


@dataclass
class SearchEventApi:
    """/api/events/search 핸들러 시뮬레이터 (장애·타임아웃·페이로드 검증 포함)."""

    mode: str = "ok"  # ok | http500 | timeout | slow
    stored: list[dict] = field(default_factory=list)

    def post(self, payload: dict) -> tuple[int, dict]:
        if not isinstance(payload, dict):
            return 400, {"error": "invalid_json"}
        if len(str(payload)) > 4096:
            return 413, {"error": "payload_too_large"}
        bid = str(payload.get("browser_id") or "").strip()
        if not bid or len(bid) > 128:
            return 400, {"error": "missing_browser_id"}
        rc = payload.get("result_count", 0)
        if not isinstance(rc, int) or rc < 0:
            return 400, {"error": "invalid_result_count"}
        if self.mode == "http500":
            return 503, {"error": "supabase_unavailable"}
        if self.mode == "timeout":
            raise TimeoutError("supabase insert timeout")
        if self.mode == "slow":
            time.sleep(0.35)
        event = {
            "browser_id": bid,
            "query": sanitize_search_query(payload.get("query")),
            "result_count": rc,
            "is_test": bool(payload.get("is_test", False)),
        }
        self.stored.append(event)
        return 202, {"ok": True}


def run_search_with_telemetry(
    query: str,
    corpus: list[str],
    api: SearchEventApi,
    *,
    browser_id: str = "anon-browser-1",
    opt_out: bool = False,
    telemetry_timeout_sec: float = 0.05,
) -> tuple[list[str], bool]:
    """검색은 항상 즉시 결과를 반환하고, 통계 전송 실패/지연은 검색을 막지 않는다."""
    q = query.strip().lower()
    matches = [item for item in corpus if q in item.lower()]
    if opt_out:
        return matches, False

    sent = False
    payload = {"browser_id": browser_id, "query": query, "result_count": len(matches)}
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    fut = pool.submit(api.post, payload)
    try:
        status, _ = fut.result(timeout=telemetry_timeout_sec)
        sent = status in (200, 202)
    except Exception:
        sent = False
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return matches, sent


class Test122cPiiFuzzing(unittest.TestCase):
    def test_pii_email_variants_masked_to_none(self) -> None:
        cases = [
            "user@example.com",
            "player+nexa@sub.domain.co.kr",
            "UPPER.CASE@GMAIL.COM",
            "user @ naver . com",
            "원신 계정 문의 test.user@daum.net 부탁",
            "foo_bar-1@kakao.com",
        ]
        for c in cases:
            with self.subTest(case=c):
                self.assertIsNone(sanitize_search_query(c))

    def test_pii_phone_variants_masked_to_none(self) -> None:
        cases = [
            "010-1234-5678",
            "01012345678",
            "010 1234 5678",
            "010.1234.5678",
            "+82-10-1234-5678",
            "+82 10 9876 5432",
            "02-123-4567",
            "031-987-6543",
            "(415) 555-0199",
            "415-555-0199",
            "실버팰리스 문의 010-9999-8888",
        ]
        for c in cases:
            with self.subTest(case=c):
                self.assertIsNone(sanitize_search_query(c))

    def test_pii_url_and_scheme_variants_masked_to_none(self) -> None:
        cases = [
            "https://evil.example/path?a=1",
            "http://localhost:3000/api/events/search",
            "HTTP://NAVER.COM",
            "www.example.com/login",
            "ftp://files.example.org/dump",
            "//cdn.example.com/payload.js",
            "javascript:alert(1)",
            "data:text/html,<script>alert(1)</script>",
            "bit.ly/3xYzAb",
            "원신 공략 naver.com/user/123",
        ]
        for c in cases:
            with self.subTest(case=c):
                self.assertIsNone(sanitize_search_query(c))

    def test_safe_game_queries_not_false_positive_and_length_clamped(self) -> None:
        safe_cases = [
            "실버 팰리스 1.0.1",
            "원신 5.3 리딤코드",
            "ㅅㅂㅍㄹㅅ",
            "메이플 180 결정석",
            "롤 증바람 3-4",
            "포켓몬 252/252 스피드",
            "스타레일 3.0",
            "명조 2.0",
            "GTA 6",
            "ARC Raiders",
            "슬레이 더 스파이어 2",
        ]
        for c in safe_cases:
            with self.subTest(case=c):
                self.assertEqual(sanitize_search_query(c), c)

        long_q = "원신 " + ("가" * 200)
        out = sanitize_search_query(long_q)
        self.assertIsNotNone(out)
        self.assertEqual(len(out), MAX_QUERY_LEN)
        self.assertEqual(sanitize_search_query("  원신\x00\r\n코드  "), "원신 코드")
        self.assertIsNone(sanitize_search_query("   \t\n  "))


class Test122cSearchEventsLoadAndResilience(unittest.TestCase):
    CORPUS = ["실버 팰리스 자물쇠 퍼즐", "원신 리딤코드", "메이플 보스 결정석", "LoL 증바람 증강"]

    def test_concurrent_burst_100_requests_masks_pii_and_respects_opt_out(self) -> None:
        api = SearchEventApi(mode="ok")

        def worker(i: int) -> tuple[list[str], bool]:
            if i % 10 == 0:
                return run_search_with_telemetry("user@example.com", self.CORPUS, api, browser_id=f"b-{i}")
            if i % 10 == 1:
                return run_search_with_telemetry("원신", self.CORPUS, api, browser_id=f"b-{i}", opt_out=True)
            return run_search_with_telemetry("원신", self.CORPUS, api, browser_id=f"b-{i}")

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(worker, range(100)))

        # 10 opted-out requests must never be sent
        self.assertEqual(len(api.stored), 90)
        # 10 email queries must be stored with query=None
        null_queries = [e for e in api.stored if e["query"] is None]
        self.assertEqual(len(null_queries), 10)
        # All non-email searches returned expected result
        self.assertTrue(all(len(matches) == 1 for idx, (matches, _) in enumerate(results) if idx % 10 != 0))

    def test_search_succeeds_fast_when_stats_server_fails_or_hangs(self) -> None:
        for mode in ("http500", "timeout", "slow"):
            with self.subTest(mode=mode):
                api = SearchEventApi(mode=mode)
                t0 = time.monotonic()
                matches, sent = run_search_with_telemetry(
                    "원신", self.CORPUS, api, telemetry_timeout_sec=0.05
                )
                elapsed = time.monotonic() - t0
                self.assertEqual(matches, ["원신 리딤코드"])
                self.assertFalse(sent)
                self.assertLess(elapsed, 0.18, f"Search blocked too long ({elapsed:.3f}s) in mode={mode}")

    def test_api_rejects_malformed_and_oversized_payloads(self) -> None:
        api = SearchEventApi(mode="ok")
        self.assertEqual(api.post({"query": "원신"})[0], 400)
        self.assertEqual(api.post({"browser_id": "b1", "result_count": -1})[0], 400)
        self.assertEqual(api.post({"browser_id": "b1", "query": "x" * 5000, "result_count": 0})[0], 413)
        self.assertEqual(len(api.stored), 0)


if __name__ == "__main__":
    unittest.main()
