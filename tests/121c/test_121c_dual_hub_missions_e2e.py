"""121-C: 실버 팰리스 · 무한대(ANANTA) 듀얼 허브 동적 라우트 SSR·메타·사이트맵·404 및 시트 Stale 캐시 폴백 E2E 테스트."""
from __future__ import annotations

import csv
import io
import json
import re
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
SP_MISSIONS_PATH = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
ANANTA_META_PATH = ROOT / "data" / "games" / "ananta" / "game_meta.json"
ORIGIN = "https://goldmir-95.github.io"
REQUIRED_10_COLS = (
    "slug",
    "status",
    "category",
    "title",
    "aliases",
    "next_action",
    "location_or_requirement",
    "steps",
    "game_version",
    "verified_at",
)
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def parse_10col_csv(csv_text: str) -> tuple[list[dict], list[str]]:
    """Google Sheets 10열 CSV 파싱 — published 필터, slug 중복/필수값 누락 차단."""
    reader = csv.DictReader(io.StringIO(csv_text))
    errors: list[str] = []
    if not reader.fieldnames or any(c not in reader.fieldnames for c in REQUIRED_10_COLS):
        return [], ["missing_required_columns"]
    seen: set[str] = set()
    published: list[dict] = []
    for idx, raw in enumerate(reader, start=2):
        row = {k: (v or "").strip() for k, v in raw.items()}
        slug = row["slug"]
        status = row["status"].lower()
        if not slug or not SLUG_RE.match(slug):
            errors.append(f"row {idx}: invalid slug {slug!r}")
            continue
        if slug in seen:
            errors.append(f"row {idx}: duplicate slug {slug!r}")
            continue
        seen.add(slug)
        if not row["title"] or not row["next_action"] or not row["steps"]:
            errors.append(f"row {idx}: missing required content for {slug!r}")
            continue
        if status == "published":
            published.append(row)
        elif status != "draft":
            errors.append(f"row {idx}: invalid status {status!r}")
    return published, errors


@dataclass
class MissionSheetCache:
    """5분(300s) TTL + 장애 시 Stale 캐시 & 로컬 SSOT 폴백 시뮬레이터."""

    game: str
    fetcher: Callable[[], str]
    fallback_rows: list[dict] = field(default_factory=list)
    ttl_sec: int = 300
    _rows: list[dict] | None = None
    _fetched_at: float = -1.0

    def get_missions(self, now: float) -> tuple[list[dict], bool, str]:
        """Returns (published_rows, is_stale, source_mode)."""
        if self._rows is not None and (now - self._fetched_at) < self.ttl_sec:
            return self._rows, False, "memory-fresh"
        try:
            csv_text = self.fetcher()
            rows, errs = parse_10col_csv(csv_text)
            if not rows and errs:
                raise RuntimeError(f"invalid sheet payload: {errs[0]}")
            self._rows = rows
            self._fetched_at = now
            return rows, False, "sheet-live"
        except Exception:
            if self._rows is not None:
                return self._rows, True, "memory-stale"
            published_fb = [r for r in self.fallback_rows if str(r.get("status", "")).lower() == "published"]
            return published_fb, True, "ssot-fallback"

    def render_route(self, slug: str, now: float) -> dict:
        """`/silver-palace/missions/[slug]` 및 `/ananta/missions/[slug]` SSR·메타·404 시뮬레이션."""
        rows, is_stale, mode = self.get_missions(now)
        hit = next((r for r in rows if r["slug"] == slug), None)
        if not hit:
            return {
                "status": 404,
                "robots": "noindex, nofollow",
                "canonical": None,
                "is_stale": is_stale,
                "mode": mode,
            }
        canonical = f"{ORIGIN}/{self.game}/missions/{hit['slug']}/"
        steps_raw = hit["steps"]
        steps_list = steps_raw if isinstance(steps_raw, list) else [s.strip() for s in str(steps_raw).split("|") if s.strip()]
        jsonld = {
            "@context": "https://schema.org",
            "@type": "HowTo",
            "name": hit["title"],
            "step": [{"@type": "HowToStep", "text": s} for s in steps_list],
        }
        return {
            "status": 200,
            "robots": "index, follow",
            "title": f"{hit['title']} | NEXA",
            "description": hit["next_action"],
            "canonical": canonical,
            "jsonld": jsonld,
            "is_stale": is_stale,
            "mode": mode,
        }

    def sitemap_urls(self, now: float) -> list[str]:
        rows, _, _ = self.get_missions(now)
        return [f"{ORIGIN}/{self.game}/missions/{r['slug']}/" for r in rows]


def rows_to_10col_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=REQUIRED_10_COLS)
    w.writeheader()
    for r in rows:
        steps = r.get("steps") or []
        aliases = r.get("aliases") or []
        w.writerow({
            "slug": r.get("slug", ""),
            "status": r.get("status", "published"),
            "category": r.get("category", "main"),
            "title": r.get("title", ""),
            "aliases": ",".join(aliases) if isinstance(aliases, list) else str(aliases),
            "next_action": r.get("next_action", ""),
            "location_or_requirement": r.get("location_or_requirement", ""),
            "steps": "|".join(steps) if isinstance(steps, list) else str(steps),
            "game_version": r.get("game_version", "1.0.1"),
            "verified_at": r.get("verified_at", "2026-12-25"),
        })
    return buf.getvalue()


class Test121cDualHubMissionsAndStaleFallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sp_data = json.loads(SP_MISSIONS_PATH.read_text(encoding="utf-8"))
        cls.sp_rows = cls.sp_data["rows"]
        cls.ananta_meta = json.loads(ANANTA_META_PATH.read_text(encoding="utf-8"))
        cls.ananta_rows = [
            {
                "slug": "nova-city-first-patrol",
                "status": "published",
                "category": "main",
                "title": "노바시티 첫 순찰",
                "aliases": ["첫순찰", "nova patrol"],
                "next_action": "중앙 광장 단말기 활성화 후 드론 스캔 완료",
                "location_or_requirement": "노바시티 중앙 광장",
                "steps": ["중앙 광장 이동", "단말기 상호작용", "드론 3기 스캔"],
                "game_version": "pre-launch",
                "verified_at": "2026-12-25",
            },
            {
                "slug": "nova-city-unreleased-draft",
                "status": "draft",
                "category": "side",
                "title": "미공개 초안 임무",
                "aliases": ["초안"],
                "next_action": "검수 대기",
                "location_or_requirement": "미정",
                "steps": ["초안 단계"],
                "game_version": "pre-launch",
                "verified_at": "2026-12-25",
            },
        ]

    def test_silver_palace_ssot_missions_schema_integrity(self) -> None:
        self.assertGreaterEqual(len(self.sp_rows), 50)
        slugs: set[str] = set()
        for r in self.sp_rows:
            slug = r["slug"]
            self.assertRegex(slug, SLUG_RE, f"Invalid slug: {slug}")
            self.assertNotIn(slug, slugs, f"Duplicate slug: {slug}")
            slugs.add(slug)
            self.assertIn(r["status"], ("published", "draft"))
            self.assertTrue(r["title"].strip())
            self.assertTrue(r["next_action"].strip())
            self.assertTrue(r["steps"], f"Empty steps for {slug}")

    def test_dual_hub_dynamic_routes_ssr_metadata_sitemap_and_404(self) -> None:
        self.assertEqual(self.ananta_meta.get("slug", "ananta"), "ananta")
        sp_csv = rows_to_10col_csv(self.sp_rows)
        an_csv = rows_to_10col_csv(self.ananta_rows)

        sp_cache = MissionSheetCache("silver-palace", lambda: sp_csv, fallback_rows=self.sp_rows)
        an_cache = MissionSheetCache("ananta", lambda: an_csv, fallback_rows=self.ananta_rows)

        # Silver Palace published route
        first_pub = next(r for r in self.sp_rows if r["status"] == "published")
        res_sp = sp_cache.render_route(first_pub["slug"], now=0)
        self.assertEqual(res_sp["status"], 200)
        self.assertEqual(res_sp["canonical"], f"{ORIGIN}/silver-palace/missions/{first_pub['slug']}/")
        self.assertEqual(res_sp["jsonld"]["@type"], "HowTo")
        self.assertGreater(len(res_sp["jsonld"]["step"]), 0)

        # ANANTA published vs draft vs unknown 404
        res_an_ok = an_cache.render_route("nova-city-first-patrol", now=0)
        self.assertEqual(res_an_ok["status"], 200)
        self.assertEqual(res_an_ok["canonical"], f"{ORIGIN}/ananta/missions/nova-city-first-patrol/")

        res_an_draft = an_cache.render_route("nova-city-unreleased-draft", now=0)
        self.assertEqual(res_an_draft["status"], 404)
        self.assertIn("noindex", res_an_draft["robots"])

        res_an_404 = an_cache.render_route("nonexistent-mission-slug", now=0)
        self.assertEqual(res_an_404["status"], 404)
        self.assertIn("noindex", res_an_404["robots"])

        # Sitemap contains published only, never draft
        an_sm = an_cache.sitemap_urls(now=10)
        self.assertEqual(an_sm, [f"{ORIGIN}/ananta/missions/nova-city-first-patrol/"])
        self.assertNotIn(f"{ORIGIN}/ananta/missions/nova-city-unreleased-draft/", an_sm)

    def test_sheets_outage_stale_cache_fallback_and_recovery(self) -> None:
        base_csv = rows_to_10col_csv(self.sp_rows)
        updated_rows = [dict(r) for r in self.sp_rows]
        target_slug = updated_rows[0]["slug"]
        updated_rows[0]["title"] = updated_rows[0]["title"] + " (1.0.2 갱신)"
        recovered_csv = rows_to_10col_csv(updated_rows)

        state = {"mode": "ok"}

        def flaky_fetcher() -> str:
            if state["mode"] == "ok":
                return base_csv
            if state["mode"] == "http503":
                raise ConnectionError("503 Service Unavailable")
            if state["mode"] == "corrupt":
                return "bad,header\n1,2\n"
            return recovered_csv

        cache = MissionSheetCache("silver-palace", flaky_fetcher, fallback_rows=self.sp_rows, ttl_sec=300)

        # 1. T=0: fresh live fetch
        r0 = cache.render_route(target_slug, now=0)
        self.assertEqual(r0["status"], 200)
        self.assertFalse(r0["is_stale"])
        self.assertEqual(r0["mode"], "sheet-live")

        # 2. T=120: within 300s TTL -> memory-fresh without hitting Sheets
        state["mode"] = "http503"
        r1 = cache.render_route(target_slug, now=120)
        self.assertEqual(r1["status"], 200)
        self.assertFalse(r1["is_stale"])
        self.assertEqual(r1["mode"], "memory-fresh")

        # 3. T=305: TTL expired + Sheets 503 -> serves memory-stale (no 500 crash!)
        r2 = cache.render_route(target_slug, now=305)
        self.assertEqual(r2["status"], 200)
        self.assertTrue(r2["is_stale"])
        self.assertEqual(r2["mode"], "memory-stale")

        # 4. T=310: Sheets returns corrupted CSV -> still serves memory-stale
        state["mode"] = "corrupt"
        r3 = cache.render_route(target_slug, now=310)
        self.assertEqual(r3["status"], 200)
        self.assertTrue(r3["is_stale"])
        self.assertEqual(r3["mode"], "memory-stale")

        # 5. T=320: Sheets recovers with title updated while slug stays identical
        state["mode"] = "recovered"
        r4 = cache.render_route(target_slug, now=320)
        self.assertEqual(r4["status"], 200)
        self.assertFalse(r4["is_stale"])
        self.assertEqual(r4["mode"], "sheet-live")
        self.assertIn("(1.0.2 갱신)", r4["title"])

    def test_cold_start_outage_falls_back_to_local_ssot(self) -> None:
        def always_down() -> str:
            raise TimeoutError("Google Sheets timeout")

        cache = MissionSheetCache("silver-palace", always_down, fallback_rows=self.sp_rows)
        slug = next(r["slug"] for r in self.sp_rows if r["status"] == "published")
        res = cache.render_route(slug, now=0)
        self.assertEqual(res["status"], 200)
        self.assertTrue(res["is_stale"])
        self.assertEqual(res["mode"], "ssot-fallback")


if __name__ == "__main__":
    unittest.main()
