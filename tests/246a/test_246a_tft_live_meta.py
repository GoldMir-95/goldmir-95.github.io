"""246-A TFT 실시간 메타 파이프라인 회귀 테스트.

    python3 -m pytest tests/246a -q

검증 층
  1) docs/246a-tft-live-meta-contract.md · docs/246a-tft-live-cron.workflow.yml — 계약·폴백·캐시·Riot 가이드·3시간 cron
  2) data/generated/tft-live-meta.json — 공통 JSON 계약 v1.0 스키마 · 정적 폴백 플래그
  3) meta.json ↔ tft-live-meta.json ↔ meta-deltas.json 정합 (수치·델타·kind · 추측 0건)
  4) scripts/refresh_tft_live.py — 원자성(실패 시 기존 파일 무훼손) · 계약 검증 · build-only · --check-payload
  5) scripts/build.py — dist/assets/data/tft/live-meta.json · meta-deltas.json 정적 복사 + build_date KST
  6) nextjs-app GET /api/tft/meta — CORS · 캐시 · ?fresh=1 쿨다운 · 폴백(is_live:false) · Riot 우선
  7) Node 하네스(tests/246a/tft_live_meta_node_test.mjs) — 서버 모듈 실제 거동(Node 있을 때만)

네트워크를 쓰지 않는다.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LIVE_PATH = ROOT / "data" / "generated" / "tft-live-meta.json"
DELTAS_PATH = ROOT / "data" / "generated" / "meta-deltas.json"
META_PATH = ROOT / "data" / "tft" / "meta.json"
REFRESH = ROOT / "scripts" / "refresh_tft_live.py"
BUILD = ROOT / "scripts" / "build.py"
SYNC = ROOT / "scripts" / "sync_tft_meta.py"
DOC = ROOT / "docs" / "246a-tft-live-meta-contract.md"
WORKFLOW_DOC = ROOT / "docs" / "246a-tft-live-cron.workflow.yml"
ROUTE = ROOT / "nextjs-app" / "src" / "app" / "api" / "tft" / "meta" / "route.ts"
LIB = ROOT / "nextjs-app" / "src" / "lib" / "tft-live-meta.ts"
NODE_TEST = ROOT / "tests" / "246a" / "tft_live_meta_node_test.mjs"
KST = timezone(timedelta(hours=9))

REQUIRED_TOP = ("schema_version", "source", "is_live", "stale_fallback", "is_stale", "patch",
                "data_dragon_version", "region_tier", "as_of", "as_of_kst", "checked_age_min",
                "boards", "tier_counts", "decks", "deltas", "meta_checked_note")
REQUIRED_DECK = ("id", "name_ko", "tier", "prev_tier", "avg", "prev_avg", "delta_avg", "delta_rank",
                 "games", "pick_rate", "top4_rate", "win_rate", "units", "traits", "items",
                 "confidence", "is_new")
REQUIRED_DELTA = ("id", "name_ko", "kind", "summary")


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def refresh_mod():
    return load_module(REFRESH, "refresh_tft_live_246a")


@pytest.fixture(scope="module")
def live() -> dict:
    assert LIVE_PATH.exists(), "data/generated/tft-live-meta.json 이 없습니다"
    return json.loads(LIVE_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def meta() -> dict:
    return json.loads(META_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def deltas() -> dict:
    return json.loads(DELTAS_PATH.read_text(encoding="utf-8"))


# ============================================================================ 1) 문서
def test_contract_doc_covers_schema_fallback_cache_riot():
    text = DOC.read_text(encoding="utf-8")
    for token in (
        "schema_version", "riot-api", "opgg-live", "static-snapshot", "is_live", "stale_fallback",
        "is_stale", "patch", "data_dragon_version", "region_tier", "as_of", "as_of_kst",
        "checked_age_min", "boards", "tier_counts", "decks", "deltas", "meta_checked_note",
        "id", "name_ko", "tier", "prev_tier", "avg", "prev_avg", "delta_avg", "delta_rank",
        "games", "pick_rate", "top4_rate", "win_rate", "units", "traits", "items", "confidence",
        "is_new", "kind", "summary", "avg_up", "avg_down", "tier_up", "tier_down", "new",
        "s-maxage=1800, stale-while-revalidate=3600", "?fresh=1", "5분", "tierq.pages.dev",
        "tierq-api.vercel.app", "RIOT_API_KEY", "Vercel", "Environment Variables",
        "/assets/data/tft/live-meta.json", "refresh_tft_live.py", "0 */3 * * *",
        # 247-A 계약 v1.1
        "delta_baseline_date", "schema_version", "\"1.1\"", "v1.0", "tft-YYYY-MM-DD.json",
    ):
        assert token in text, f"계약 문서 누락 토큰: {token}"
    # 비밀값·실제 키 없음
    assert re.search(r"RGAPI-[0-9a-f-]{20,}", text) is None


def test_workflow_doc_is_3h_cron_and_never_updates_hub():
    text = WORKFLOW_DOC.read_text(encoding="utf-8")
    assert 'cron: "0 */3 * * *"' in text
    assert "scripts/refresh_tft_live.py" in text
    assert "workflow_dispatch" in text
    assert "ref: source" in text
    assert "TFT_LIVE_AUTOMERGE" in text
    # 실행 라인(--update-hub 를 실제로 호출하는 줄)이 없어야 한다 — 언급은 주석("절대 미사용")뿐
    run_lines = [ln.strip() for ln in text.splitlines()
                 if "--update-hub" in ln and not ln.lstrip().startswith("#")]
    assert run_lines == [], run_lines
    assert "git add -A -- data/tft data/generated/tft-live-meta.json data/generated/meta-deltas.json data/meta-snapshots" in text
    assert "dist/" not in "\n".join(ln for ln in text.splitlines()
                                    if ln.strip().startswith("git add"))


# ============================================================================ 2) 계약 스키마
def test_live_meta_matches_contract_schema(refresh_mod, live):
    assert refresh_mod.validate_live_meta_payload(live) == []
    for key in REQUIRED_TOP:
        assert key in live, key
    assert live["schema_version"] == "1.1"
    assert "delta_baseline_date" in live
    assert live["delta_baseline_date"] is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", live["delta_baseline_date"])
    assert live["source"] == "static-snapshot"
    assert live["is_live"] is False
    assert live["stale_fallback"] is False
    assert live["is_stale"] is False
    assert live["region_tier"] == "KR/PL+"
    assert live["patch"] == "19.2b"
    assert live["data_dragon_version"] == "16.24.1"
    assert live["as_of"].endswith("+09:00")
    assert live["as_of_kst"].endswith("KST")
    assert isinstance(live["boards"], int) and live["boards"] > 0
    assert live["tier_counts"] == {"S": 4, "A": 7}
    assert len(live["decks"]) == 11
    for deck in live["decks"]:
        for key in REQUIRED_DECK:
            assert key in deck, (deck.get("id"), key)
    for d in live["deltas"]:
        for key in REQUIRED_DELTA:
            assert key in d
    assert "미제공 지표는 null" in live["meta_checked_note"]


def test_live_meta_rates_are_0_1_decimals_or_null(live):
    for deck in live["decks"]:
        for key in ("pick_rate", "top4_rate", "win_rate"):
            v = deck[key]
            assert v is None or (isinstance(v, (int, float)) and 0.0 <= v <= 1.0), (deck["id"], key, v)
        if deck["win_rate"] is not None and deck["top4_rate"] is not None:
            assert deck["win_rate"] <= deck["top4_rate"], deck["id"]
        # 미제공 지표는 null — 0 으로 지어내지 않는다
        assert deck["avg"] is not None and deck["games"] is not None


# ============================================================================ 3) 정합
def test_live_meta_matches_meta_and_deltas(live, meta, deltas):
    assert live["as_of"] == meta["updated_at"]
    assert live["patch"] == meta["opgg"]["patch_label"]
    assert live["boards"] == meta["opgg"]["analyzed_boards"]
    assert [d["id"] for d in live["decks"]] == [d["id"] for d in meta["decks"]]
    tft_delta = {it["id"]: it for it in deltas["games"]["tft"]["items"]}
    for deck, m in zip(live["decks"], meta["decks"]):
        st = m["stats"]
        it = tft_delta[m["id"]]
        assert deck["name_ko"] == m["name"]
        assert deck["tier"] == m["tier"]
        assert deck["avg"] == st["avg_place"]
        assert deck["games"] == st["games"]
        assert deck["pick_rate"] == st["pick_rate"]
        assert deck["top4_rate"] == st["top4_rate"]
        assert deck["win_rate"] == st["win_rate"]
        assert deck["prev_avg"] == it["avg_place_before"]
        assert deck["prev_tier"] == it["tier_before"]
        assert deck["delta_avg"] == it["delta_place"]
        assert deck["delta_rank"] == it["delta_rank"]
        assert deck["confidence"] == m["stats_source"]["match"]["confidence"]
        assert deck["units"] == [u["name"] for u in m["units"]]
        assert deck["traits"] == list(m["traits"])
        expected_items = []
        for u in m["units"]:
            for name in u["items"]:
                if name not in expected_items:
                    expected_items.append(name)
        assert deck["items"] == expected_items
    # tier_counts = 실제 덱 tier 집계
    counts: dict[str, int] = {}
    for d in live["decks"]:
        counts[d["tier"]] = counts.get(d["tier"], 0) + 1
    assert live["tier_counts"] == counts
    # deltas[] = meta-deltas 의 changed 항목 전부 · kind 규칙
    changed = [it for it in deltas["games"]["tft"]["items"] if it.get("changed")]
    assert [d["id"] for d in live["deltas"]] == [it["id"] for it in changed]
    for d in live["deltas"]:
        it = tft_delta[d["id"]]
        if it["tier_before"] and it["tier_before"] != it["tier"]:
            score = {"S": 2, "A": 1}
            want = "tier_up" if score[it["tier"]] > score[it["tier_before"]] else "tier_down"
        elif it["delta_place"] and it["delta_place"] != 0:
            want = "avg_up" if it["delta_place"] < 0 else "avg_down"
        elif it["delta_rank"]:
            want = "avg_up" if it["delta_rank"] > 0 else "avg_down"
        else:
            want = None
        if want is not None:
            assert d["kind"] == want, (d["id"], d["kind"], want)
        assert d["summary"] == it["summary"]
        assert d["name_ko"] == it["name"]


def test_delta_avg_consistency(live):
    for deck in live["decks"]:
        if deck["avg"] is not None and deck["prev_avg"] is not None:
            assert abs(deck["delta_avg"] - (deck["avg"] - deck["prev_avg"])) <= 0.005, deck["id"]


# ============================================================================ 4) refresh 원자성
@pytest.fixture()
def tmp_refresh(refresh_mod, tmp_path):
    """refresh 모듈의 경로를 임시 디렉터리 복사본으로 바꿔 격리한다."""
    meta_p = tmp_path / "meta.json"
    deltas_p = tmp_path / "meta-deltas.json"
    live_p = tmp_path / "tft-live-meta.json"
    meta_p.write_bytes(META_PATH.read_bytes())
    deltas_p.write_bytes(DELTAS_PATH.read_bytes())
    live_p.write_bytes(LIVE_PATH.read_bytes())
    snap_dir = tmp_path / "meta-snapshots"
    snap_dir.mkdir()
    saved = (refresh_mod.META_PATH, refresh_mod.DELTAS_PATH, refresh_mod.LIVE_PATH, refresh_mod.SNAPSHOT_DIR)
    refresh_mod.META_PATH, refresh_mod.DELTAS_PATH, refresh_mod.LIVE_PATH = meta_p, deltas_p, live_p
    refresh_mod.SNAPSHOT_DIR = snap_dir
    try:
        yield refresh_mod, meta_p, deltas_p, live_p
    finally:
        refresh_mod.META_PATH, refresh_mod.DELTAS_PATH, refresh_mod.LIVE_PATH, refresh_mod.SNAPSHOT_DIR = saved


def test_refresh_build_only_rewrites_live_meta_atomically(tmp_refresh):
    mod, meta_p, deltas_p, live_p = tmp_refresh
    now = datetime(2026, 12, 31, 15, 0, tzinfo=KST)
    summary = mod.refresh(build_only=True, now=now)
    assert summary["ok"] is True
    payload = json.loads(live_p.read_text(encoding="utf-8"))
    assert mod.validate_live_meta_payload(payload) == []
    assert payload["checked_age_min"] == round((now - datetime.fromisoformat(payload["as_of"])).total_seconds() / 60)
    assert summary["source"] == "static-snapshot" and summary["is_live"] is False
    # 247-A: 계약 v1.1 — delta_baseline_date 는 직전 스냅샷 날짜, 오늘자 일별 스냅샷이 자동 저장된다
    assert payload["schema_version"] == "1.1"
    assert payload["delta_baseline_date"] is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", payload["delta_baseline_date"])
    assert summary["delta_baseline_date"] == payload["delta_baseline_date"]
    day = payload["as_of"][:10]
    snap_files = [p.name for p in mod.SNAPSHOT_DIR.iterdir() if p.name.endswith(".json")]
    assert f"tft-{day}.json" in snap_files, snap_files
    snap = json.loads((mod.SNAPSHOT_DIR / f"tft-{day}.json").read_text(encoding="utf-8"))
    assert snap["kind"] == "daily-snapshot" and snap["snapshot_date"] == day
    assert len(snap["decks"]) == 11
    # 임시 파일이 남지 않는다
    assert [p.name for p in mod.SNAPSHOT_DIR.iterdir() if p.name.endswith(".tmp")] == []
    assert [p.name for p in live_p.parent.iterdir() if p.name.endswith(".tmp")] == []


def test_refresh_validation_failure_keeps_previous_files(tmp_refresh):
    mod, meta_p, deltas_p, live_p = tmp_refresh
    before_meta, before_deltas, before_live = meta_p.read_bytes(), deltas_p.read_bytes(), live_p.read_bytes()
    # meta 를 망가뜨려 계약 검증 실패 유도(tier 값 오염)
    bad = json.loads(meta_p.read_text(encoding="utf-8"))
    bad["decks"][0]["tier"] = "Z"
    meta_p.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    broken_bytes = meta_p.read_bytes()
    with pytest.raises(mod.RefreshError):
        mod.refresh(build_only=True)
    # 실패 시 시작 직전 상태로 복원(우리가 망가뜨린 meta 그대로 · live/deltas 는 원본 유지)
    assert meta_p.read_bytes() == broken_bytes
    assert deltas_p.read_bytes() == before_deltas
    assert live_p.read_bytes() == before_live
    assert before_meta != broken_bytes
    # 247-A: 실패 시 오늘자 스냅샷도 시작 전 상태로 돌아간다(없었으면 지운다)
    assert list(mod.SNAPSHOT_DIR.glob("tft-*.json")) == []


def test_refresh_restores_files_when_sync_or_deltas_fail(tmp_refresh):
    mod, meta_p, deltas_p, live_p = tmp_refresh
    before_meta, before_deltas, before_live = meta_p.read_bytes(), deltas_p.read_bytes(), live_p.read_bytes()

    calls = {"n": 0}

    def fake_run(cmd, cwd=None):
        calls["n"] += 1
        if "--write" in cmd and str(cmd[1]).endswith("sync_tft_meta.py"):
            # sync 성공 흉내 — meta.json 을 일부러 바꿔 둔다(원복 대상 증명)
            payload = json.loads(meta_p.read_text(encoding="utf-8"))
            payload["updated_at"] = "2026-12-31T15:00:00+09:00"
            meta_p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"patch_version": "19.2", "decks": 11}), "")
        # compute_meta_deltas 실패
        return subprocess.CompletedProcess(cmd, 1, "", "boom")

    with pytest.raises(mod.RefreshError) as exc:
        mod.refresh(offline=True, run=fake_run)
    assert "compute_meta_deltas" in str(exc.value)
    assert calls["n"] == 2
    assert meta_p.read_bytes() == before_meta, "sync 가 바꾼 meta.json 이 원복되지 않았다"
    assert deltas_p.read_bytes() == before_deltas
    assert live_p.read_bytes() == before_live
    assert list(mod.SNAPSHOT_DIR.glob("tft-*.json")) == [], "실패 시 오늘자 스냅샷도 원복돼야 한다"


def test_refresh_sync_failure_restores(tmp_refresh):
    mod, meta_p, deltas_p, live_p = tmp_refresh
    before = (meta_p.read_bytes(), deltas_p.read_bytes(), live_p.read_bytes())

    def fail_run(cmd, cwd=None):
        return subprocess.CompletedProcess(cmd, 2, "", "network down")

    with pytest.raises(mod.RefreshError):
        mod.refresh(run=fail_run)
    assert (meta_p.read_bytes(), deltas_p.read_bytes(), live_p.read_bytes()) == before


def test_refresh_check_payload_cli_passes():
    proc = subprocess.run([sys.executable, str(REFRESH), "--check-payload"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "OK" in proc.stdout and "오류 0건" in proc.stdout


def test_refresh_script_never_updates_hub():
    text = REFRESH.read_text(encoding="utf-8")
    assert '"--update-hub"' not in text


def test_sync_check_passes_and_with_hub_is_opt_in():
    ok = subprocess.run([sys.executable, str(SYNC), "--check"], cwd=str(ROOT),
                        capture_output=True, text=True, timeout=60)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert "오류 0건" in ok.stdout
    # --with-hub 는 허브 #tft-data 와의 일치까지 본다(허브가 뒤처져 있으면 실패해도 정상)
    hub = subprocess.run([sys.executable, str(SYNC), "--check", "--with-hub"], cwd=str(ROOT),
                         capture_output=True, text=True, timeout=60)
    assert "허브" in (hub.stdout + hub.stderr)


# ============================================================================ 5) build.py
def test_build_copies_tft_live_meta_and_deltas_to_dist(tmp_path):
    build = load_module(BUILD, "build_246a")
    dist = tmp_path / "dist"
    dist.mkdir()
    res = build.copy_tft_live_meta_json(ROOT, dist)
    assert res["copied"] == ["assets/data/tft/live-meta.json", "assets/data/tft/meta-deltas.json"]
    assert res["missing"] == []
    assert (dist / "assets" / "data" / "tft" / "live-meta.json").read_bytes() == LIVE_PATH.read_bytes()
    assert (dist / "assets" / "data" / "tft" / "meta-deltas.json").read_bytes() == DELTAS_PATH.read_bytes()


def test_build_date_defaults_to_kst():
    text = BUILD.read_text(encoding="utf-8")
    m = re.search(r"self\.build_date = os\.environ\.get\(\"BUILD_DATE\"\) or datetime\.now\(\s*timezone\(timedelta\(hours=9\)\)\)\.strftime\(\"%Y-%m-%d\"\)", text)
    assert m, "build_date 기본값이 KST(UTC+9) 로 바뀌지 않았습니다"
    assert 'datetime.now(timezone.utc).strftime("%Y-%m-%d")' not in text


def test_build_called_copy_tft_live_in_main():
    text = BUILD.read_text(encoding="utf-8")
    main_body = text[text.index("def main() -> int:"):]
    assert "copy_tft_live_meta_json(ROOT, DIST)" in main_body
    assert main_body.index("copy_maple_data_json(ROOT, DIST)") < main_body.index("copy_tft_live_meta_json(ROOT, DIST)")


# ============================================================================ 6) API 라우트 · 서버 모듈 정적 계약
def test_route_exposes_get_options_cors_and_cache_contract():
    route = ROUTE.read_text(encoding="utf-8")
    for token in (
        'export const runtime = "nodejs"', 'export const dynamic = "force-dynamic"',
        "export async function GET", "export function OPTIONS",
        "export function POST", "export function PUT", "export function PATCH", "export function DELETE",
        "method_not_allowed", "origin_not_allowed", "snapshot_unavailable",
        "TFT_META_CACHE_CONTROL", "url.searchParams.get(\"fresh\")",
        "Access-Control-Allow-Origin", "Vary: \"Origin\"",
        "X-TFT-Meta-Status", "X-TFT-Meta-Source", "X-TFT-Meta-Live",
        "no-store",
    ):
        assert token in route, f"route.ts 누락: {token}"
    code = "\n".join(ln for ln in route.splitlines() if not ln.lstrip().startswith(("*", "//", "/*")))
    assert "console." not in code
    assert "writeFile" not in code


def test_lib_contract_constants_and_fallback_policy():
    lib = LIB.read_text(encoding="utf-8")
    for token in (
        'TFT_META_CACHE_CONTROL = "public, s-maxage=1800, stale-while-revalidate=3600"',
        "TFT_LIVE_TTL_MS = 30 * 60 * 1000",
        "TFT_FRESH_COOLDOWN_MS = 5 * 60 * 1000",
        "TFT_COLLECT_TIMEOUT_MS = 6500",
        "TFT_STALE_AFTER_MIN = 24 * 60",
        'TFT_OPGG_URL = "https://op.gg/ko/tft/meta-trends/comps"',
        'TFT_REGION_TIER = "KR/PL+"',
        "https://tierq.pages.dev", "https://tierq-api.vercel.app",
        "process.env", "env.RIOT_API_KEY", "X-Riot-Token",
        'source: "opgg-live"', 'source: "static-snapshot"',
        "is_live: true", "is_live: false", "stale_fallback",
        "TFT_LIVE_META_REL = \"generated/tft-live-meta.json\"",
        ".generated-search-data",
        "TFT_LIVE_META_SCHEMA_VERSION = \"1.1\"",
        "delta_baseline_date", "TFT_LIVE_META_SCHEMA_VERSIONS",
    ):
        assert token in lib, f"tft-live-meta.ts 누락: {token}"
    # 유닛 테스트식 네트워크 호출은 허용(collectFrom*) — 라우트 본체·모듈에 console 로깅 없음
    code = "\n".join(ln for ln in lib.splitlines() if not ln.lstrip().startswith(("*", "//", "/*")))
    assert "console." not in code


def test_next_config_and_prebuild_include_live_meta_snapshot():
    cfg = (ROOT / "nextjs-app" / "next.config.ts").read_text(encoding="utf-8")
    assert '"/api/tft/meta": ["./.generated-search-data/**/*"]' in cfg
    assert '"/api/search/unified": ["./.generated-search-data/**/*"]' in cfg
    sync = (ROOT / "nextjs-app" / "scripts" / "sync-search-data.mjs").read_text(encoding="utf-8")
    assert 'TFT_LIVE_META_EXTRA_FILE = "generated/tft-live-meta.json"' in sync
    assert "tft_live_meta_file" in sync


# ============================================================================ 7) Node 하네스
def _find_node() -> str | None:
    for cand in (shutil.which("node"), "/workspace/work/168a-node/node-v22.14.0-linux-x64/bin/node",
                 "/workspace/tools/node/bin/node"):
        if cand and Path(cand).is_file():
            return cand
    return None


def test_node_harness_runs_server_module():
    node = _find_node()
    if not node:
        pytest.skip("node 없음 — Node 하네스는 Node 22 환경에서만 실행")
    proc = subprocess.run([node, "--experimental-strip-types", "--no-warnings", str(NODE_TEST)],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert "FAIL" not in proc.stdout
    assert " ok · exit=0" in proc.stdout


def test_nexa_shared_data_frozen_sha256():
    """2027-01-01 00:00 KST 만료 패치(10M1NTRNR) 전에는 동결본, 이후에는 205-A 적용본 — 이중 상태 허용.

    254-A: 자정 경계 전/후 어느 SSOT 상태에서도 통과하도록 상태별 sha256 을 짝지어 확인한다.
      · 만료 전(ACTIVE 에 10M1NTRNR reported) → eb063335… (196-A 적용본)
      · 만료 후(EXPIRED 로 이동 · s=dead)   → 2f7f2d18… (196-A+205-A 적용본)
    """
    p = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    js = p.read_text(encoding="utf-8")
    active = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    ten_active = '"code": "10M1NTRNR"' in active
    # 261-A(2027-01-01 재점검): 205-A 적용본(2f7f2d18)에 이어 SSOT 가 한 번 더 갱신(2768cc82 — TSARITSA·HAPPYNEWYEAR 추가 · QYJW 5종 만료 이동).
    allowed = (("eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b",
                "2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f") if ten_active
               else ("2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f",
                     "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"))
    assert digest in allowed, f"{digest} (10M1NTRNR {'ACTIVE' if ten_active else 'EXPIRED'})"
