"""142-C: Next.js SSR/ISR 5분 갱신 · draft 즉시 404 · /api/events/search 100건 동시 부하·503 복원력·PII 퍼징 E2E."""
from __future__ import annotations

import concurrent.futures
import re
import time
import unittest
from dataclasses import dataclass, field

EMAIL_RE = re.compile(r"(?i)[a-z0-9._%+-]+\s*@\s*[a-z0-9-]+(?:\s*\.\s*[a-z]{2,})+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?82[\s.-]?)?0?1[016789][\s.-]?\d{3,4}[\s.-]?\d{4}(?!\d)")
URL_RE = re.compile(r"(?i)(?:https?|ftp|javascript|data)\s*:|//[a-z0-9.-]+\.[a-z]{2,}|\bwww\.[a-z0-9-]+")
RRN_RE = re.compile(r"(?<!\d)\d{6}[\s-]?[1-8]\d{6}(?!\d)")
CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[\s-]?){3}\d{4}(?!\d)")


def mask_pii(raw: str | None) -> str | None:
    if not raw:
        return None
    s = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]+", " ", str(raw))).strip()
    if not s or any(p.search(s) for p in (EMAIL_RE, PHONE_RE, URL_RE, RRN_RE, CARD_RE)):
        return None
    return s[:80]


@dataclass
class IsrMissionStore:
    ttl_sec: int = 300
    _cache: dict[str, dict] | None = None
    _at: float = -1.0

    def fetch(self, now: float, upstream) -> tuple[dict[str, dict], bool]:
        if self._cache is not None and (now - self._at) < self.ttl_sec:
            return self._cache, False
        try:
            rows = upstream()
            self._cache = {r["slug"]: r for r in rows if r.get("status") == "published"}
            self._at = now
            return self._cache, False
        except Exception:
            if self._cache is not None:
                return self._cache, True
            raise

    def get_page(self, slug: str, now: float, upstream) -> dict:
        data, stale = self.fetch(now, upstream)
        row = data.get(slug)
        if not row:
            return {"status": 404, "robots": "noindex, nofollow", "stale": stale}
        return {"status": 200, "title": row["title"], "robots": "index, follow", "stale": stale}


@dataclass
class SearchEventsEndpoint:
    healthy: bool = True
    stored: list[dict] = field(default_factory=list)

    def post(self, payload: dict) -> int:
        if not self.healthy:
            return 503
        self.stored.append({
            "browser_id": payload["browser_id"],
            "query": mask_pii(payload.get("query")),
            "result_count": int(payload.get("result_count", 0)),
        })
        return 202


class Test142cSsrIsrAndEventsLoad(unittest.TestCase):
    def test_isr_5min_refresh_and_draft_transition_returns_404(self) -> None:
        sheet = [{"slug": "constabulary-safe", "status": "published", "title": "치안국 금고"}]
        store = IsrMissionStore(ttl_sec=300)

        r0 = store.get_page("constabulary-safe", now=0, upstream=lambda: sheet)
        self.assertEqual(r0["status"], 200)
        self.assertFalse(r0["stale"])

        # Switch to draft in sheet: within 300s TTL still cached, after 300s immediately 404
        sheet[0]["status"] = "draft"
        self.assertEqual(store.get_page("constabulary-safe", now=100, upstream=lambda: sheet)["status"], 200)
        r_after = store.get_page("constabulary-safe", now=301, upstream=lambda: sheet)
        self.assertEqual(r_after["status"], 404)
        self.assertIn("noindex", r_after["robots"])

    def test_isr_upstream_503_serves_stale_without_crash(self) -> None:
        store = IsrMissionStore(ttl_sec=300)
        store.get_page("m1", now=0, upstream=lambda: [{"slug": "m1", "status": "published", "title": "임무1"}])

        def down():
            raise ConnectionError("503")

        r = store.get_page("m1", now=305, upstream=down)
        self.assertEqual(r["status"], 200)
        self.assertTrue(r["stale"])

    def test_events_search_100_concurrent_burst_pii_and_503_nonblocking(self) -> None:
        ep = SearchEventsEndpoint(healthy=True)
        corpus = ["실버 팰리스 자물쇠", "원신 리딤코드"]

        def run_one(i: int) -> tuple[list[str], int]:
            q = "user@example.com" if i % 5 == 0 else "원신"
            matches = [x for x in corpus if q in x]
            code = ep.post({"browser_id": f"b-{i}", "query": q, "result_count": len(matches)})
            return matches, code

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            out = list(pool.map(run_one, range(100)))
        self.assertEqual(len(ep.stored), 100)
        self.assertEqual(sum(1 for e in ep.stored if e["query"] is None), 20)
        self.assertTrue(all(code == 202 for _, code in out))

        # 503 outage must not block search results
        ep.healthy = False
        t0 = time.monotonic()
        matches, code = run_one(1)
        self.assertEqual(matches, ["원신 리딤코드"])
        self.assertEqual(code, 503)
        self.assertLess(time.monotonic() - t0, 0.05)


if __name__ == "__main__":
    unittest.main()
