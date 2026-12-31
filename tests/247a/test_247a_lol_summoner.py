#!/usr/bin/env python3
"""
247-A 회귀 테스트 — TFT 일별 스냅샷 롤링 · 12-16 가이드 4편 0편 청산 · LoL 전적검색 입구 MVP.

1) Queue 1: 계약 v1.1 `delta_baseline_date` · 오늘자 스냅샷 파일 · 기준 스냅샷은 오늘 이전 최신
   · scripts/refresh_tft_live.py·compute_meta_deltas.py·nextjs-app/src/lib/tft-live-meta.ts · docs/246a 계약 v1.1
2) Queue 2: 4편 updated_at/verified_at 2026-12-31 · 1.0 정정 토큰 · 40% 내성 제거 · docs 228a/229a 분포
   `2026-12-16 0편`·`2026-12-31 4편` · source-labels 번역 완비
3) Queue 3: GET /api/lol/summoner 라우트·riot-lol 모듈 정적 계약 · docs/247a 계약서 토큰 · Node 하네스 실행
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ROOT / "data" / "guides"
SNAP = ROOT / "data" / "meta-snapshots"
DOC_246 = ROOT / "docs" / "246a-tft-live-meta-contract.md"
DOC_247 = ROOT / "docs" / "247a-lol-summoner-api-contract.md"
DOC_247_GUIDE = ROOT / "docs" / "247a-guide-recheck.md"
DOC_228 = ROOT / "docs" / "228a-guide-lastmod-priority.md"
DOC_229 = ROOT / "docs" / "229a-guide-freshness-and-ops-sql.md"
ROUTE = ROOT / "nextjs-app" / "src" / "app" / "api" / "lol" / "summoner" / "route.ts"
LIB = ROOT / "nextjs-app" / "src" / "lib" / "riot-lol.ts"
NODE_TEST = ROOT / "tests" / "247a" / "lol_summoner_node_test.mjs"
REFRESH = ROOT / "scripts" / "refresh_tft_live.py"
DELTAS = ROOT / "scripts" / "compute_meta_deltas.py"
TFT_LIB = ROOT / "nextjs-app" / "src" / "lib" / "tft-live-meta.ts"

UPDATED_GUIDES = [
    "silver-palace-thinking-experiment-guide",
    "silver-palace-party-synergy-guide",
    "silver-palace-reroll-tier-guide",
    "silver-palace-weapons-implements-guide",
]
LANGS = ("ko", "en", "zh-Hant")


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _guide(slug: str) -> dict:
    return json.loads(_read(GUIDES / f"{slug}.json"))


def _blob(node) -> str:
    return json.dumps(node, ensure_ascii=False)


# ============================================================================ Queue 1
class TestQueue1TftRolling:
    def test_snapshot_file_for_today(self):
        snaps = sorted(SNAP.glob("tft-*.json"))
        assert len(snaps) >= 2, [p.name for p in snaps]
        today = json.loads(_read(SNAP / "tft-2026-12-31.json"))
        assert today["schema_version"] == "1.0"
        assert today["game"] == "tft"
        assert today["kind"] == "daily-snapshot"
        assert today["snapshot_date"] == "2026-12-31"
        assert today["source"] == "data/tft/meta.json"
        assert len(today["decks"]) >= 1
        for dk in today["decks"]:
            assert {"id", "name", "tier", "avg_place", "top4_rate", "win_rate", "pick_rate"} <= set(dk)

    def test_live_meta_contract_v11(self):
        live = json.loads(_read(ROOT / "data" / "generated" / "tft-live-meta.json"))
        assert live["schema_version"] == "1.1"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", live["delta_baseline_date"])
        assert live["delta_baseline_date"] == "2026-12-26"
        # 오늘(12-31) 스냅샷이 아니라 그 이전 최신 스냅샷이 기준이다
        assert live["delta_baseline_date"] != today_date()

    def test_deltas_baseline_fields(self):
        d = json.loads(_read(ROOT / "data" / "generated" / "meta-deltas.json"))
        assert d["baseline_status"]["tft"]["delta_baseline_date"] == "2026-12-26"
        # 251-A: LoL 일별 스냅샷 롤링 기반 — lol-2026-12-31.json 적재 후 직전 스냅샷(2026-12-26)이 기준이 된다
        assert d["baseline_status"]["lol"]["delta_baseline_date"] == "2026-12-26"
        assert d["games"]["tft"]["delta_baseline_date"] == "2026-12-26"
        assert d["banner"]["delta_baseline_date"] == "2026-12-26"
        assert d["rules"]["snapshot_baseline"]
        files = d["baseline_status"]["tft"]["snapshot_files"]
        assert any("tft-2026-12-26" in f for f in files) and any("tft-2026-12-31.json" in f for f in files)

    def test_refresh_script_tokens(self):
        src = _read(REFRESH)
        for tok in ('SCHEMA_VERSION = "1.1"', 'SCHEMA_VERSIONS_SUPPORTED = ("1.0", "1.1")',
                    'SNAPSHOT_DIR', 'build_daily_snapshot', 'delta_baseline_date', 'snapshot_date',
                    'os.chmod'):
            assert tok in src, tok
        assert 'SP.snapshot_date' not in src
        assert re.search(r'f"tft-\{[a-z_]+\}\.json"', src), "오늘자 스냅샷 파일명 규칙 없음"

    def test_deltas_script_baseline_rule(self):
        src = _read(DELTAS)
        assert "def find_previous(" in src
        assert "delta_baseline_date" in src
        assert "_snapshot_date" in src

    def test_ts_lib_v11(self):
        src = _read(TFT_LIB)
        for tok in ('TFT_LIVE_META_SCHEMA_VERSION = "1.1"', '"1.0"', "delta_baseline_date",
                    "TFT_DELTA_BASELINE_DATE_RE"):
            assert tok in src, tok

    def test_contract_doc_v11(self):
        doc = _read(DOC_246)
        assert "1.1" in doc and "delta_baseline_date" in doc
        assert "하위 호환" in doc
        assert "tft-YYYY-MM-DD.json" in doc


def today_date() -> str:
    meta = json.loads(_read(ROOT / "data" / "tft" / "meta.json"))
    return str(meta.get("updated_at", ""))[:10]


# ============================================================================ Queue 2
class TestQueue2Guides1216:
    def test_four_guides_updated_2026_12_31(self):
        for slug in UPDATED_GUIDES:
            g = _guide(slug)
            assert g["updated_at"] == "2026-12-31", slug
            assert g["sources"], slug
            for s in g["sources"]:
                assert s["verified_at"] == "2026-12-31", (slug, s["label"])
                assert s["url"].startswith("https://"), (slug, s["url"])

    def test_no_1216_guides_left(self):
        left = []
        for p in sorted(GUIDES.glob("*.json")):
            d = json.loads(_read(p))
            dates = [str(d.get("updated_at"))[:10]] + [str(s.get("verified_at"))[:10] for s in d.get("sources") or []]
            if max(dates) == "2026-12-16":
                left.append(d["slug"])
        assert left == [], left

    def test_distribution_docs(self):
        t228 = _read(DOC_228)
        t229 = _read(DOC_229)
        assert "2026-12-16: 0편" in t228 and "출처 합계 265곳" in t228 and "247-A 갱신" in t228 and "250-A 갱신" in t228
        for tok in ("2026-12-15 0편", "2026-12-16 0편", "2026-12-24 0편", "2026-12-30 21편", "2026-12-31 7편"):
            assert tok in t229, tok
        rows = [ln for ln in t228.splitlines() if re.match(r"^\|\s*\d+\s*\|\s*`", ln)]
        assert len(rows) == 28
        for i, ln in enumerate(rows[24:28], 25):
            assert f"| {i} |" in ln and "2026-12-31" in ln, ln

    def test_thinking_experiment_corrections(self):
        g = _guide("silver-palace-thinking-experiment-guide")
        ko = _blob(g["summary"]) + _blob(g["sections"]) + _blob(g["faq"])
        for needle in ("All Becomes Clear", "4,500", "2,250", "2026-12-14", "2027-01-10",
                       "조수 이력서 모음집", "12-19"):
            assert needle in ko, needle
        for stale in ("2막 2절", "The Constabulary", "8,000"):
            assert stale not in ko, stale
        assert len(g["sources"]) == 14
        assert any("id=378" in s["url"] for s in g["sources"])
        assert any("combat-mechanics" in s["url"] for s in g["sources"])

    def test_party_synergy_corrections(self):
        g = _guide("silver-palace-party-synergy-guide")
        ko = _blob(g["summary"]) + _blob(g["sections"]) + _blob(g["faq"])
        for needle in ("4,500", "2,250", "파티 전체 버프는 없지만", "힐베르트 호텔 전용",
                       "13.6%", "같은 저항을 가집니다", "1→1, 2→3, 3→7, 4부터 14"):
            assert needle in ko, needle
        assert "8,000" not in ko
        assert "40% 내성" not in ko or "40% 내성표" in ko
        urls = [s["url"] for s in g["sources"]]
        assert "https://www.prydwen.gg/silver-palace/guides/team-building-guide" in urls
        assert "https://www.prydwen.gg/silver-palace/guides/team-building" not in urls
        assert "https://silverpalacecodex.com/guides/stun-execution" not in urls
        assert "https://www.silverpalacemeta.com/guides/team-building" in urls
        assert "https://www.silverpalacemeta.com/guides/equipment" in urls
        assert "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220" in urls
        assert "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236" in urls
        assert len(g["sources"]) == 14

    def test_reroll_corrections(self):
        g = _guide("silver-palace-reroll-tier-guide")
        ko = _blob(g["summary"]) + _blob(g["sections"]) + _blob(g["faq"])
        for needle in ("조수 이력서 모음집", "무심한 수수께끼 모음집", "1.63%", "1.8%", "200회 누적",
                       "66번째부터", "80회 확정", "같은 저항"):
            assert needle in ko, needle
        assert "40% 내성" not in ko
        assert "보스의 40% 내성" not in ko
        assert any("id=378" in s["url"] for s in g["sources"])
        assert len(g["sources"]) == 11

    def test_weapons_corrections(self):
        g = _guide("silver-palace-weapons-implements-guide")
        ko = _blob(g["summary"]) + _blob(g["sections"]) + _blob(g["faq"])
        for needle in ("무심한 수수께끼 모음집", "렐런트 테일", "전격 피해 +10%", "정화 피해 +10%",
                       "같은 저항", "21종", "개막 출사표"):
            assert needle in ko, needle
        assert "40% 내성" not in ko or "연소 40% 내성 같은" in ko
        assert "전격 내성 감소" not in ko and "정화 내성 감소" not in ko
        assert any("id=378" in s["url"] for s in g["sources"])
        assert len(g["sources"]) == 13

    def test_source_labels_complete(self):
        labels = json.loads(_read(ROOT / "data" / "source-labels.json"))["labels"]
        missing = []
        for slug in UPDATED_GUIDES:
            for s in _guide(slug)["sources"]:
                ent = labels.get(s["label"])
                if not ent or not ent.get("en") or not ent.get("zh-Hant"):
                    missing.append((slug, s["label"]))
        assert missing == [], missing

    def test_recheck_doc(self):
        doc = _read(DOC_247_GUIDE)
        for slug in UPDATED_GUIDES:
            assert slug in doc, slug
        assert "12-16 잔여 **0편**" in doc or "12-16` 잔여 **0편**" in doc or "0편" in doc
        assert "263곳" in doc


# ============================================================================ Queue 3
class TestQueue3LolSummoner:
    @pytest.fixture(scope="class")
    def route_src(self) -> str:
        return _read(ROUTE)

    @pytest.fixture(scope="class")
    def lib_src(self) -> str:
        return _read(LIB)

    def test_route_exists_and_methods(self, route_src):
        for tok in ('export const runtime = "nodejs"', 'export const dynamic = "force-dynamic"',
                    "export async function GET", "export function OPTIONS",
                    "export function POST", "export function PUT", "export function PATCH", "export function DELETE",
                    "method_not_allowed", "Allow: allow", "GET, OPTIONS"):
            assert tok in route_src, tok
        assert "console." not in route_src

    def test_route_error_codes_and_headers(self, route_src):
        for tok in ("invalid_riot_id", "invalid_region", "origin_not_allowed", "internal_error",
                    "X-LoL-Summoner-Status", "X-LoL-Summoner-Configured", "Retry-After",
                    "X-Riot-Upstream-Status", "LOL_SUMMONER_NO_STORE", "LOL_SUMMONER_CACHE_CONTROL",
                    "not-configured", "cache-hit"):
            assert tok in route_src, tok
        assert "Access-Control-Allow-Origin" in route_src
        assert "Vary" in route_src

    def test_lib_contract(self, lib_src):
        assert 'LOL_SUMMONER_CACHE_CONTROL = "public, s-maxage=300, stale-while-revalidate=600"' in lib_src
        assert "LOL_SUMMONER_TTL_MS = 5 * 60 * 1000" in lib_src
        for tok in ("https://tierq.pages.dev", "https://tierq.vercel.app", "X-Riot-Token",
                    "riot_api_key_missing", "summoner_not_found", "rate_limited", "riot_auth_failed",
                    "upstream_timeout", "upstream_network_error", "upstream_http_error",
                    "accounts/by-riot-id/", "summoners/by-puuid/", "league/v4/entries/by-puuid/",
                    "TIERQ-LoL-Summoner/247A"):
            assert tok in lib_src, tok
        assert "api.riotgames.com" in lib_src
        # CORS 화이트리스트는 정확히 2곳 · 와일드카드 없음
        m = re.search(r"LOL_SUMMONER_CORS_ALLOWED_ORIGINS[^=]*=\s*\[(.*?)\];", lib_src, re.S)
        assert m
        origins = re.findall(r'"(https://[^"]+)"', m.group(1))
        assert origins == ["https://tierq.pages.dev", "https://tierq.vercel.app"]
        assert "*" not in m.group(1)
        # 비밀값·PUUID 를 응답 타입에 넣지 않는다
        assert "puuid:" not in lib_src or "puuid: string" in lib_src.split("export interface LolSummonerPayload")[0]
        payload_iface = lib_src.split("export interface LolSummonerPayload")[1].split("}")[0]
        assert "puuid" not in payload_iface.lower()

    def test_contract_doc(self):
        doc = _read(DOC_247)
        for tok in ("GET /api/lol/summoner", "configured:false", "riot_api_key_missing",
                    "s-maxage=300, stale-while-revalidate=600", "https://tierq.pages.dev",
                    "https://tierq.vercel.app", "summoner_not_found", "rate_limited",
                    "riot_auth_failed", "upstream_timeout", "Account-v1", "Summoner-v4", "League-v4",
                    "origin_not_allowed", "PUUID"):
            assert tok in doc, tok

    def test_node_harness(self):
        node = shutil.which("node") or next(
            (c for c in ("/workspace/tools/node/bin/node", "/workspace/work/168a-node/node-v22.14.0-linux-x64/bin/node") if Path(c).exists()),
            None,
        )
        if not node:
            pytest.skip("node 없음 — Node 하네스는 Node 22 환경에서만 실행")
        proc = subprocess.run([node, "--experimental-strip-types", "--no-warnings", str(NODE_TEST)],
                              capture_output=True, text=True, timeout=120)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "6 passed" in proc.stdout


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
