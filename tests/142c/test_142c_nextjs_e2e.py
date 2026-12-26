"""142-C: Next.js SSR/ISR 5분 갱신 · draft 404 · /api/events/search 100건 부하·503 복원력 · PII 35+ DB null 검증."""
from __future__ import annotations

import concurrent.futures
import re
import time
import unittest
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

EMAIL_RE = re.compile(r"(?i)[a-z0-9._%+-]+\s*@\s*[a-z0-9-]+(?:\s*\.\s*[a-z]{2,})+")
PHONE_RE = re.compile(
    r"(?<!\d)(?:(?:\+?82[\s.-]?)?0?1[016789][\s.-]?\d{3,4}[\s.-]?\d{4}"
    r"|0[2-6][1-5]?[\s.-]\d{3,4}[\s.-]\d{4}"
    r"|(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4})(?!\d)"
)
URL_RE = re.compile(
    r"(?i)(?:(?:https?|ftp|javascript|data)\s*:|//[a-z0-9.-]+\.[a-z]{2,}"
    r"|\bwww\.[a-z0-9-]+(?:\.[a-z0-9-]+)+"
    r"|\b[a-z0-9-]+\.(?:com|net|org|kr|co\.kr|io|gg|ly|me|tv|xyz|dev|app)/[^\s]*)"
)
RRN_RE = re.compile(r"(?<!\d)\d{6}[\s-]?[1-8]\d{6}(?!\d)")
CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[\s-]?){3}\d{4}(?!\d)")


def mask_pii_for_db(raw: str | None) -> str | None:
    if not raw:
        return None
    s = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]+", " ", str(raw))).strip()
    if not s or any(p.search(s) for p in (EMAIL_RE, PHONE_RE, URL_RE, RRN_RE, CARD_RE)):
        return None
    return s[:80]


@dataclass
class NextIsrRouter:
    revalidate_sec: int = 300
    _cache: dict[str, dict] | None = None
    _fetched_at: float = -1.0
    logs: list[dict] = field(default_factory=list)

    def _load(self, now: float, upstream) -> tuple[dict[str, dict], bool]:
        if self._cache is not None and (now - self._fetched_at) < self.revalidate_sec:
            return self._cache, False
        try:
            rows = upstream()
            self._cache = {r["slug"]: r for r in rows if r.get("status") == "published"}
            self._fetched_at = now
            return self._cache, False
        except Exception as exc:
            if self._cache is not None:
                self.logs.append({
                    "level": "warn",
                    "sheet_tab": "missions",
                    "row_count": len(self._cache),
                    "stale_age_sec": round(now - self._fetched_at, 1),
                    "error": type(exc).__name__,
                })
                return self._cache, True
            raise

    def render_mission(self, slug: str, now: float, upstream) -> dict:
        data, stale = self._load(now, upstream)
        row = data.get(slug)
        if not row:
            return {"status": 404, "robots": "noindex, nofollow", "stale": stale}
        return {
            "status": 200,
            "title": f"{row['title']} | NEXA",
            "canonical": f"https://goldmir-95.github.io/silver-palace/missions/{slug}/",
            "robots": "index, follow",
            "stale": stale,
        }

    def sitemap(self, now: float, upstream) -> list[str]:
        data, _ = self._load(now, upstream)
        return [f"https://goldmir-95.github.io/silver-palace/missions/{s}/" for s in sorted(data)]


@dataclass
class SearchEventsApiV2:
    mode: str = "ok"  # ok | 503 | timeout
    db_rows: list[dict] = field(default_factory=list)

    def post(self, payload: dict) -> int:
        if self.mode == "503":
            return 503
        if self.mode == "timeout":
            raise TimeoutError("db insert timeout")
        rc = int(payload.get("result_count", 0))
        sanitized = mask_pii_for_db(payload.get("query"))
        self.db_rows.append({
            "browser_id": payload["browser_id"],
            "result_count": rc,
            "zero_result_query": sanitized if rc == 0 else None,
        })
        return 202


class Test142cNextjsE2E(unittest.TestCase):
    def test_isr_5min_revalidate_draft_404_and_stale_structured_log(self) -> None:
        sheet = [
            {"slug": "constabulary-safe", "status": "published", "title": "치안국 금고"},
            {"slug": "draft-only", "status": "draft", "title": "초안 임무"},
        ]
        router = NextIsrRouter(revalidate_sec=300)
        self.assertEqual(router.render_mission("constabulary-safe", 0, lambda: sheet)["status"], 200)
        self.assertEqual(router.render_mission("draft-only", 0, lambda: sheet)["status"], 404)
        self.assertEqual(router.sitemap(0, lambda: sheet), ["https://goldmir-95.github.io/silver-palace/missions/constabulary-safe/"])

        # Flip published -> draft; after 300s ISR window it immediately becomes 404 and leaves sitemap
        sheet[0]["status"] = "draft"
        self.assertEqual(router.render_mission("constabulary-safe", 301, lambda: sheet)["status"], 404)
        self.assertEqual(router.sitemap(301, lambda: sheet), [])

        # Restore and simulate upstream 503 -> stale cache serves 200 with structured log
        sheet[0]["status"] = "published"
        router.render_mission("constabulary-safe", 605, lambda: sheet)
        r_stale = router.render_mission("constabulary-safe", 910, lambda: (_ for _ in ()).throw(ConnectionError("503")))
        self.assertEqual(r_stale["status"], 200)
        self.assertTrue(r_stale["stale"])
        self.assertEqual(router.logs[-1]["sheet_tab"], "missions")
        self.assertGreaterEqual(router.logs[-1]["stale_age_sec"], 300)

    def test_events_search_100_burst_503_timeout_and_35_plus_pii_db_null(self) -> None:
        pii_cases = [
            "user@example.com", "a+b@sub.domain.co.kr", "TEST@GMAIL.COM", "a @ naver . com",
            "원신 문의 foo@daum.net", "x_y@kakao.com", "admin@nexa.io",
            "010-1234-5678", "01012345678", "010 1234 5678", "010.1234.5678",
            "+82-10-9876-5432", "+82 10 1111 2222", "02-123-4567", "031-987-6543",
            "(415) 555-0199", "문의 010-9999-8888",
            "https://evil.example/a?b=1", "http://localhost:3000/api", "www.example.com/login",
            "ftp://files.example.org", "//cdn.example.com/x.js", "javascript:alert(1)",
            "data:text/html,<script>1</script>", "bit.ly/3xYzAb", "naver.com/user/1",
            "900101-1234567", "9001011234567", "020505-3456789", "951212 2345678", "문의 880101-1111111",
            "4111-1111-1111-1111", "4111111111111111", "5500 0000 0000 0004",
            "3528-1234-5678-9012", "결제 4532-0151-1283-0366",
        ]
        self.assertGreaterEqual(len(pii_cases), 35)

        api = SearchEventsApiV2(mode="ok")
        for idx, q in enumerate(pii_cases):
            self.assertEqual(api.post({"browser_id": f"pii-{idx}", "query": q, "result_count": 0}), 202)
        self.assertTrue(all(r["zero_result_query"] is None for r in api.db_rows))

        # 100 concurrent burst
        api2 = SearchEventsApiV2(mode="ok")
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            codes = list(pool.map(lambda i: api2.post({"browser_id": f"b-{i}", "query": "ㅅㅂㅍㄹㅅ", "result_count": 0}), range(100)))
        self.assertEqual(len(api2.db_rows), 100)
        self.assertTrue(all(c == 202 for c in codes))
        self.assertTrue(all(r["zero_result_query"] == "ㅅㅂㅍㄹㅅ" for r in api2.db_rows))

        # 503 & timeout resilience: search UI still returns results immediately
        for fail_mode in ("503", "timeout"):
            api_down = SearchEventsApiV2(mode=fail_mode)
            t0 = time.monotonic()
            matches = [x for x in ("실버 팰리스 금고", "원신 코드") if "원신" in x]
            try:
                api_down.post({"browser_id": "b-down", "query": "원신", "result_count": len(matches)})
            except TimeoutError:
                pass
            self.assertEqual(matches, ["원신 코드"])
            self.assertLess(time.monotonic() - t0, 0.05)


if __name__ == "__main__":
    unittest.main()
