"""[193-C] Live Vercel cross-audit & Next.js API contract tests.

Offline/CI:
    python3 -m unittest discover -s tests/193c -v

Live opt-in (https://goldmir-95-github-io.vercel.app):
    NEXA_RUN_VERCEL_LIVE=1 python3 -m unittest discover -s tests/193c -v
"""
import json
import os
import pathlib
import re
import unittest
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVIDENCE_PATH = ROOT / "reports/193c-vercel-cross-audit-evidence.json"
REPORT_PATH = ROOT / "docs/193c-vercel-and-regression-audit.md"
VERCEL_BASE = "https://goldmir-95-github-io.vercel.app"


class VercelCrossAudit193CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        cls.report = REPORT_PATH.read_text(encoding="utf-8")

    def test_vercel_live_evidence_verified(self):
        v = self.data["vercel_live"]
        self.assertTrue(self.data["vercel_direct_reachable"])
        self.assertEqual(v["sitemap"]["http"], 200)
        self.assertEqual(v["sitemap"]["total_urls"], 55)
        self.assertEqual(v["sitemap"]["localhost_3000_count"], 0)
        self.assertEqual(v["sitemap"]["silver_missions_count"], 52)
        self.assertEqual(v["robots"]["http"], 200)
        self.assertIn(VERCEL_BASE + "/sitemap.xml", v["robots"]["body"])

        h = v["health"]["body"]
        self.assertEqual(v["health"]["http"], 200)
        self.assertTrue(h["ok"])
        self.assertTrue(h["site"]["url_configured"])
        self.assertEqual(h["site"]["origin"], VERCEL_BASE)
        self.assertIn("NEXT_PUBLIC_SITE_URL", h["env"]["present"])
        self.assertEqual(h["sheets"]["missions"]["cache"]["rows_published"], 52)
        self.assertEqual(h["sheets"]["missions"]["cache"]["last_event"], "upstream_refresh_ok")

    def test_pii_202_contract_and_unified_search_missing_recorded(self):
        pii = self.data["vercel_live"]["pii_events_search"]
        for key in ("email", "phone", "url"):
            self.assertEqual(pii[key]["http"], 202, key)
            self.assertTrue(pii[key]["body"]["pii_blocked"], key)
            self.assertIsNone(pii[key]["body"]["zero_result_query"], key)
            self.assertFalse(pii[key]["body"]["stored"], key)

        sources = self.data["vercel_live"]["search_unified"]["body"]["sources"]
        self.assertEqual(len(sources), 8)
        self.assertTrue(all(s["status"] == "missing" for s in sources))

    def test_static_nextjs_route_contracts(self):
        events_route = (ROOT / "nextjs-app/src/app/api/events/search/route.ts").read_text(encoding="utf-8")
        self.assertIn("pii_blocked: piiBlocked", events_route)
        self.assertIn("status: 202", events_route)

        unified = (ROOT / "nextjs-app/src/lib/unified-search.ts").read_text(encoding="utf-8")
        self.assertIn('sources 상태 "missing"', unified)
        self.assertIn("data/game-data/silver-palace/missions.json", unified)

        self.assertTrue((ROOT / "nextjs-app/src/app/sitemap.ts").exists())
        self.assertTrue((ROOT / "nextjs-app/src/app/robots.ts").exists())

    def test_report_contains_key_findings(self):
        for token in ("LIVE VERIFIED", "localhost:3000", "rows_published: 52", "HTTP 202", "missing", "nextjs-app/"):
            self.assertIn(token, self.report, token)


@unittest.skipUnless(
    os.environ.get("NEXA_RUN_VERCEL_LIVE") == "1",
    "Set NEXA_RUN_VERCEL_LIVE=1 to run live Vercel checks.",
)
class LiveVercelEndpointTests(unittest.TestCase):
    def test_live_sitemap_robots_health_and_pii_202(self):
        with urllib.request.urlopen(VERCEL_BASE + "/sitemap.xml", timeout=20) as resp:
            self.assertEqual(resp.status, 200)
            locs = re.findall(r"<loc>(.*?)</loc>", resp.read().decode("utf-8", errors="replace"))
            self.assertEqual(sum("localhost:3000" in u for u in locs), 0)
            self.assertGreaterEqual(sum("/silver-palace/missions/" in u for u in locs), 52)

        with urllib.request.urlopen(VERCEL_BASE + "/robots.txt", timeout=20) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn(VERCEL_BASE + "/sitemap.xml", resp.read().decode("utf-8", errors="replace"))

        with urllib.request.urlopen(VERCEL_BASE + "/api/health", timeout=20) as resp:
            self.assertEqual(resp.status, 200)
            h = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(h["ok"])
            self.assertTrue(h["site"]["url_configured"])
            self.assertEqual(h["sheets"]["missions"]["cache"]["rows_published"], 52)

        payload = json.dumps({
            "query": "test@example.com",
            "results": 0,
            "lang": "ko",
            "session_id": "00000000-0000-4000-8000-000000000193",
        }).encode("utf-8")
        req = urllib.request.Request(
            VERCEL_BASE + "/api/events/search",
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            self.assertIn(resp.status, (200, 202, 400, 422))
            body = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(body["pii_blocked"])
            self.assertFalse(body["stored"])


if __name__ == "__main__":
    unittest.main()
