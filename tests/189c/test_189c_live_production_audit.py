#!/usr/bin/env python3
"""189-C: 라이브 프로덕션 정합성 · 404 소문자 리다이렉트 · Next.js Vercel 배포 계약 게이트."""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
NEXT_ROOT = ROOT / "nextjs-app"
NEXT_SRC = NEXT_ROOT / "src"

CANONICAL_HUB_SOURCES = (
    "site/extra/silver-palace/index.html",
    "site/extra/lol/index.html",
    "site/extra/tft/index.html",
    "site/extra/pokemon/index.html",
    "site/extra/arc-raiders/index.html",
    "site/extra/codes/index.html",
)

REQUIRED_VERCEL_ENDPOINTS = (
    "src/app/api/health/route.ts",
    "src/app/api/search/unified/route.ts",
    "src/app/api/events/search/route.ts",
    "src/app/sitemap.ts",
    "src/app/robots.ts",
)

FORBIDDEN_VISIBLE_DEV_LABELS = (
    re.compile(r"\b164-B\b"),
    re.compile(r"\bSSOT\b"),
    re.compile(r"검증\s*PENDING"),
    re.compile(r"내부\s*KPI\s*200명"),
    re.compile(r"전환율\s*목표\s*15%"),
)

IMPORT_RE = re.compile(r"""(?:from|import)\s*['"]([^'"]+)['"]""")


class Test189CLiveProductionAndVercelReadiness(unittest.TestCase):
    """오프라인 기본 실행(네트워크 의존 0) + NEXA_RUN_LIVE_AUDIT=1 시 라이브 스모크 실행."""

    def test_canonical_hubs_and_404_lowercase_redirect_contract(self) -> None:
        cfg = (ROOT / "config.json").read_text(encoding="utf-8")
        self.assertIn("https://goldmir-95.github.io", cfg)
        for rel in CANONICAL_HUB_SOURCES:
            path = ROOT / rel
            self.assertTrue(path.exists(), f"Missing canonical hub source: {rel}")

        build_py = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
        self.assertIn("path.toLowerCase()", build_py)
        self.assertIn("location.replace(lower + location.search + location.hash)", build_py)

    def test_visible_dom_exposes_zero_internal_dev_or_kpi_labels(self) -> None:
        hub_files = sorted((ROOT / "site/extra").glob("*/index.html"))
        self.assertGreaterEqual(len(hub_files), 10)
        for html_file in hub_files:
            raw = html_file.read_text(encoding="utf-8")
            visible = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)
            visible = re.sub(r"<script\b[^>]*>.*?</script>", "", visible, flags=re.DOTALL | re.IGNORECASE)
            visible = re.sub(r"<style\b[^>]*>.*?</style>", "", visible, flags=re.DOTALL | re.IGNORECASE)
            for pat in FORBIDDEN_VISIBLE_DEV_LABELS:
                self.assertIsNone(
                    pat.search(visible),
                    f"Forbidden internal label {pat.pattern} exposed in visible DOM of {html_file}",
                )

    def test_nextjs_required_endpoints_and_security_guards(self) -> None:
        for rel in REQUIRED_VERCEL_ENDPOINTS:
            path = NEXT_ROOT / rel
            self.assertTrue(path.exists(), f"Missing required Vercel endpoint: nextjs-app/{rel}")

        health = (NEXT_ROOT / "src/app/api/health/route.ts").read_text(encoding="utf-8")
        self.assertIn("envPresenceReport", health)
        self.assertIn("no-store", health)

        unified = (NEXT_ROOT / "src/app/api/search/unified/route.ts").read_text(encoding="utf-8")
        self.assertIn("429", unified)
        self.assertIn("Retry-After", unified)
        self.assertIn("Content-Security-Policy", unified)
        self.assertIn("405", unified)

        ev_search = (NEXT_ROOT / "src/app/api/events/search/route.ts").read_text(encoding="utf-8")
        self.assertIn("containsPii", ev_search)
        self.assertIn("sanitizeQuery", ev_search)
        self.assertIn("400", ev_search)
        self.assertIn("405", ev_search)

        sitemap = (NEXT_ROOT / "src/app/sitemap.ts").read_text(encoding="utf-8")
        self.assertIn("resolveSiteUrl", sitemap)
        self.assertIn("getPublishedMissions", sitemap)
        self.assertIn("revalidate = 300", sitemap)

        robots = (NEXT_ROOT / "src/app/robots.ts").read_text(encoding="utf-8")
        self.assertIn("resolveSiteUrl", robots)
        self.assertIn("/sitemap.xml", robots)

    def test_nextjs_zero_prototypes_imports_and_all_aliases_resolve(self) -> None:
        ts_files = sorted(list(NEXT_SRC.rglob("*.ts")) + list(NEXT_SRC.rglob("*.tsx")))
        self.assertGreaterEqual(len(ts_files), 60)

        proto_hits: list[tuple[str, str]] = []
        missing_aliases: list[tuple[str, str]] = []
        for f in ts_files:
            txt = f.read_text(encoding="utf-8")
            for m in IMPORT_RE.finditer(txt):
                spec = m.group(1)
                if "prototypes/" in spec or spec.startswith("prototypes"):
                    proto_hits.append((str(f.relative_to(ROOT)), spec))
                if spec.startswith("@/"):
                    base = NEXT_SRC / spec[2:]
                    cands = (
                        base,
                        base.with_suffix(".ts"),
                        base.with_suffix(".tsx"),
                        base.with_suffix(".json"),
                        base / "index.ts",
                        base / "index.tsx",
                    )
                    if not any(c.is_file() for c in cands):
                        missing_aliases.append((str(f.relative_to(ROOT)), spec))

        self.assertEqual(proto_hits, [], f"Forbidden prototypes/ imports: {proto_hits}")
        self.assertEqual(missing_aliases, [], f"Unresolved @/ imports: {missing_aliases}")

    def test_nextjs_env_separation_and_example_sync(self) -> None:
        env_example = (NEXT_ROOT / ".env.example").read_text(encoding="utf-8")
        ex_keys = set(re.findall(r"^([A-Z][A-Z0-9_]+)=", env_example, re.M))
        env_ts = (NEXT_SRC / "lib/env.ts").read_text(encoding="utf-8")
        ts_vals = set(re.findall(r':\s*"([A-Z][A-Z0-9_]+)"', env_ts))
        self.assertEqual(ex_keys, ts_vals, f".env.example vs env.ts drift: {ex_keys ^ ts_vals}")

        pub_m = re.search(r"PUBLIC_ENV_NAMES.*?=\s*\[(.*?)\];", env_ts, re.S)
        srv_m = re.search(r"SERVER_ONLY_ENV_NAMES.*?=\s*\[(.*?)\];", env_ts, re.S)
        self.assertIsNotNone(pub_m)
        self.assertIsNotNone(srv_m)
        pub_names = set(re.findall(r"ENV_NAMES\.(\w+)", pub_m.group(1)))
        srv_names = set(re.findall(r"ENV_NAMES\.(\w+)", srv_m.group(1)))
        self.assertEqual(pub_names & srv_names, set(), "PUBLIC/SERVER env overlap forbidden")
        self.assertEqual(pub_names, {"supabaseUrl", "supabaseAnonKey", "siteUrl"})

    @unittest.skipUnless(os.environ.get("NEXA_RUN_LIVE_AUDIT") == "1", "Set NEXA_RUN_LIVE_AUDIT=1 to run live HTTP smoke")
    def test_live_canonical_paths_http_200(self) -> None:
        base = "https://goldmir-95.github.io"
        for p in ("/ko/", "/silver-palace/", "/lol/", "/tft/", "/pokemon/", "/arc-raiders/", "/codes/", "/sitemap.xml", "/robots.txt"):
            res = subprocess.run(
                ["curl", "-sS", "--max-time", "10", "-o", "/dev/null", "-w", "%{http_code}", f"{base}{p}"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.stdout.strip(), "200", f"Live path {p} returned {res.stdout.strip()}")


if __name__ == "__main__":
    unittest.main()
