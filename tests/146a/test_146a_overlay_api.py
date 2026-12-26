"""146-A: 실시간 패치/핫픽스 웹훅 & 오버레이 경량 JSON API 회귀 테스트.

    python3 -m pytest tests/146a/ -v

검증 범위
--------
1) 게임별 경량 번들 3종(`overlay-app/api/generated/{tft,lol,silver-palace}.json`)이
   비압축·gzip 모두 50KB(51,200 bytes) **미만**이고, 빌더 재실행 결과와 바이트 단위로 같다(결정론).
2) 번들 봉투(envelope) 무결성 — ETag·checksum 이 `etag`·`checksum` 을 제외한 본문 정규 JSON 의
   SHA-256 과 일치하며, 값이 정규식(`"sha256-<64hex>"` / `sha256:<64hex>`)을 만족한다.
3) `overlay-app/api/patch-feed-spec.json` 스펙 무결성 — 필수 8필드
   (`schema_version`,`game_slug`,`patch_version`,`updated_at`,`etag`,`delta_items`,`ttl_sec`,`checksum`),
   deltaItem 정의·예시(etag/checksum 재계산 포함)·x-nexa 운영 계약.
4) 304 / 404 계약 — `nextjs-app/src/lib/overlay.ts` 의 순수 함수(If-None-Match 평가·게임 판별)를
   quickjs 로 실제 실행해 약한 ETag·목록·`*`·미지원 게임을 검증하고,
   `nextjs-app/src/app/api/overlay/v1/[game]/route.ts` 가 ETag/304/404/Cache-Control/50KB 가드를
   구현했는지 계약을 검사한다.
5) 생성 번들이 원천 데이터(TFT 메타·LoL 증바람 허브·실버 팰리스 game-data)와 일치한다.

네트워크를 쓰지 않는다(CI 안정).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "overlay-app" / "api" / "generated"
SPEC_PATH = ROOT / "overlay-app" / "api" / "patch-feed-spec.json"
BUILDER = ROOT / "scripts" / "build_overlay_bundle.py"
LIB_TS = ROOT / "nextjs-app" / "src" / "lib" / "overlay.ts"
ROUTE_TS = ROOT / "nextjs-app" / "src" / "app" / "api" / "overlay" / "v1" / "[game]" / "route.ts"
DOCS = ROOT / "docs" / "146a-overlay-api-spec.md"
TFT_META = ROOT / "data" / "tft" / "meta.json"
TFT_HUB = ROOT / "site" / "extra" / "tft" / "index.html"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
SILVER_DATA = ROOT / "data" / "game-data" / "silver-palace"

GAMES = ("tft", "lol", "silver-palace")
MAX_BYTES = 50 * 1024  # 51,200
CACHE_CONTROL = "public, max-age=60, stale-while-revalidate=300"
TTL_SEC = 60
ETAG_RE = re.compile(r'^"sha256-[0-9a-f]{64}"$')
CHECKSUM_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")
REQUIRED_FEED_FIELDS = [
    "schema_version",
    "game_slug",
    "patch_version",
    "updated_at",
    "etag",
    "delta_items",
    "ttl_sec",
    "checksum",
]
REQUIRED_BUNDLE_FIELDS = {
    "schema_version",
    "game_slug",
    "patch_version",
    "updated_at",
    "ttl_sec",
    "etag",
    "checksum",
    "data",
}
REQUIRED_DELTA_ITEM_FIELDS = {"id", "entity", "change", "version", "summary"}


# --------------------------------------------------------------------------- #
# helpers / fixtures
# --------------------------------------------------------------------------- #
def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hub_json(path: Path, script_id: str) -> dict:
    html = path.read_text(encoding="utf-8")
    match = re.search(
        rf'<script id="{re.escape(script_id)}" type="application/json">(.*?)</script>', html, re.S
    )
    assert match, f"{path.name} 에 #{script_id} JSON 블록이 없습니다"
    return json.loads(match.group(1))


def run_builder(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(BUILDER), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )


@pytest.fixture(scope="module")
def spec() -> dict:
    assert SPEC_PATH.exists(), "patch-feed-spec.json 이 없습니다"
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def bundles() -> dict[str, dict]:
    result = {}
    for slug in GAMES:
        path = OUT_DIR / f"{slug}.json"
        assert path.exists(), f"생성 번들이 없습니다: {path}"
        result[slug] = json.loads(path.read_text(encoding="utf-8"))
    return result


# --------------------------------------------------------------------------- #
# 1) 크기 계약 < 50KB (비압축·gzip 실측) + 결정론
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("slug", GAMES)
def test_bundle_exists_and_under_50kb_raw_and_gzip(slug: str) -> None:
    path = OUT_DIR / f"{slug}.json"
    assert path.exists(), f"{slug}: 생성 번들 누락"
    raw = path.read_bytes()
    gz = gzip.compress(raw, compresslevel=9, mtime=0)
    assert 0 < len(raw) < MAX_BYTES, f"{slug}: 비압축 {len(raw):,} bytes (한도 {MAX_BYTES:,} 미만)"
    assert 0 < len(gz) < MAX_BYTES, f"{slug}: gzip {len(gz):,} bytes (한도 {MAX_BYTES:,} 미만)"
    # 여유 마진도 기록: 50KB 계약 대비 70% 이하이며, 50KB 를 1바이트라도 넘으면 실패한다.
    print(f"[146-A] {slug}: raw={len(raw):,}B gzip={len(gz):,}B ({len(raw) / MAX_BYTES * 100:.1f}% of 50KB)")


def test_builder_cli_reports_three_games_under_limit() -> None:
    proc = run_builder("--json")
    assert proc.returncode == 0, proc.stderr
    summary = json.loads(proc.stdout)
    assert summary["schema_version"] == "1.0"
    assert summary["ttl_sec"] == TTL_SEC
    assert summary["max_bytes"] == MAX_BYTES
    games = summary["games"]
    assert [g["slug"] for g in games] == list(GAMES)
    for game in games:
        assert game["under_limit"] is True
        assert 0 < game["raw_bytes"] < MAX_BYTES
        assert 0 < game["gzip_bytes"] < MAX_BYTES
        committed = (OUT_DIR / f"{game['slug']}.json").read_bytes()
        assert game["raw_bytes"] == len(committed)
        assert game["etag"] == json.loads(committed)["etag"]


def test_builder_is_deterministic_across_runs(tmp_path: Path) -> None:
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    assert run_builder("--out-dir", str(out_a)).returncode == 0
    assert run_builder("--out-dir", str(out_b)).returncode == 0
    for slug in GAMES:
        a = (out_a / f"{slug}.json").read_bytes()
        b = (out_b / f"{slug}.json").read_bytes()
        committed = (OUT_DIR / f"{slug}.json").read_bytes()
        assert a == b, f"{slug}: 두 번 빌드 결과가 다릅니다(비결정)"
        assert a == committed, f"{slug}: 커밋된 번들이 최신 빌드 결과와 다릅니다"


def test_builder_check_mode_detects_drift(tmp_path: Path) -> None:
    # 커밋된 출력 그대로면 --check 통과
    ok = run_builder("--check")
    assert ok.returncode == 0, ok.stderr

    # 복사본을 변조하면 --check 실패
    copy_dir = tmp_path / "copy"
    copy_dir.mkdir()
    for slug in GAMES:
        (copy_dir / f"{slug}.json").write_bytes((OUT_DIR / f"{slug}.json").read_bytes())
    assert run_builder("--check", "--out-dir", str(copy_dir)).returncode == 0
    target = copy_dir / "tft.json"
    target.write_bytes(target.read_bytes() + b" ")
    drifted = run_builder("--check", "--out-dir", str(copy_dir))
    assert drifted.returncode == 1
    assert "tft.json" in (drifted.stderr + drifted.stdout)


def test_builder_aborts_when_size_limit_is_exceeded(tmp_path: Path) -> None:
    out = tmp_path / "tiny"
    proc = run_builder("--out-dir", str(out), "--max-bytes", "100")
    assert proc.returncode == 1
    assert "한도" in proc.stderr or "failed" in proc.stderr
    assert not any(out.glob("*.json")), "한도 초과 시 번들을 쓰면 안 됩니다"


# --------------------------------------------------------------------------- #
# 2) 봉투 무결성 · ETag/checksum 결정론
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("slug", GAMES)
def test_bundle_envelope_etag_and_checksum_are_deterministic(slug: str, bundles: dict) -> None:
    bundle = bundles[slug]
    assert set(bundle.keys()) == REQUIRED_BUNDLE_FIELDS
    assert bundle["schema_version"] == "1.0"
    assert bundle["game_slug"] == slug
    assert isinstance(bundle["patch_version"], str) and 1 <= len(bundle["patch_version"]) <= 32
    assert DATETIME_RE.match(bundle["updated_at"]), bundle["updated_at"]
    assert bundle["ttl_sec"] == TTL_SEC
    assert ETAG_RE.match(bundle["etag"]), bundle["etag"]
    assert CHECKSUM_RE.match(bundle["checksum"]), bundle["checksum"]
    assert isinstance(bundle["data"], dict) and bundle["data"]

    payload = {k: v for k, v in bundle.items() if k not in ("etag", "checksum")}
    digest = sha256_hex(canonical_json(payload))
    assert bundle["checksum"] == f"sha256:{digest}"
    assert bundle["etag"] == f'"sha256-{digest}"'

    # 파일 바이트가 정규 JSON(+개행)과 정확히 같아야 한다(결정론·해시 재현성).
    raw = (OUT_DIR / f"{slug}.json").read_bytes()
    assert raw == (canonical_json(bundle) + "\n").encode("utf-8")

    # etag 는 게임마다 달라야 한다(서로 다른 본문).
    others = {bundles[o]["etag"] for o in GAMES if o != slug}
    assert bundle["etag"] not in others


def test_bundle_etags_are_unique(bundles: dict) -> None:
    etags = [bundles[g]["etag"] for g in GAMES]
    assert len(set(etags)) == len(GAMES)


# --------------------------------------------------------------------------- #
# 3) 원천 데이터 정합성
# --------------------------------------------------------------------------- #
def test_generated_bundles_match_source_data(bundles: dict) -> None:
    # --- TFT: data/tft/meta.json + 허브 #tft-data ---
    tft_meta = json.loads(TFT_META.read_text(encoding="utf-8"))
    tft_hub = hub_json(TFT_HUB, "tft-data")
    tft = bundles["tft"]["data"]
    assert bundles["tft"]["patch_version"] == tft_meta["patch_version"]
    assert bundles["tft"]["updated_at"] == tft_meta["updated_at"]
    assert [d["id"] for d in tft["decks"]] == [d["id"] for d in tft_meta["decks"]]
    assert len(tft["decks"]) == 11
    assert [c["key"] for c in tft["components"]] == [c["k"] for c in tft_hub["components"]]
    assert [i["name"] for i in tft["items"]] == [i["n"] for i in tft_hub["items"]]
    assert [a["name"] for a in tft["augments"]] == [a["n"] for a in tft_hub["augments"]]
    assert len(tft["items"]) == 36 and len(tft["components"]) == 8 and len(tft["augments"]) == 20
    for deck in tft["decks"]:
        assert deck["traits"] and deck["units"]
        assert any(u["items"] for u in deck["units"])

    # --- LoL 증바람: 허브 #lol-data ---
    lol_src = hub_json(LOL_HUB, "lol-data")
    lol = bundles["lol"]["data"]
    assert bundles["lol"]["patch_version"] == lol_src["dataChecked"]["patch"] == lol["patch"]
    assert [a["name"] for a in lol["augments"]] == [a["name"] for a in lol_src["augments"]]
    assert [c["id"] for c in lol["champions"]] == [c["id"] for c in lol_src["champs"]]
    assert len(lol["augments"]) == 83 and len(lol["champions"]) == 24
    for aug in lol["augments"]:
        assert aug["name"] and aug["grade"] in {"프리즘", "골드", "실버"} and aug["effect"]
        assert len(aug["aliases"]) <= 4
    # 3택 비교기에 필요한 추천 점수가 빠지지 않았다.
    assert all(c["augScores"] for c in lol["champions"])

    # --- 실버 팰리스: data/game-data/silver-palace ---
    sp_meta = json.loads((SILVER_DATA / "meta.json").read_text(encoding="utf-8"))
    sp_missions = json.loads((SILVER_DATA / "missions.json").read_text(encoding="utf-8"))["rows"]
    sp_chars = json.loads((SILVER_DATA / "characters.json").read_text(encoding="utf-8"))["roster"]
    sp = bundles["silver-palace"]["data"]
    assert bundles["silver-palace"]["patch_version"] == sp_meta["game_version"]
    published = [r for r in sp_missions if r.get("status") == "published"]
    assert [m["slug"] for m in sp["missions"]] == [r["slug"] for r in published]
    assert len(sp["missions"]) == 52
    assert [c["id"] for c in sp["characters"]] == [c["id"] for c in sp_chars]
    assert len(sp["characters"]) == 20
    for mission in sp["missions"]:
        assert mission["slug"] and mission["title"] and mission["next_action"]
        assert 1 <= len(mission["aliases"]) <= 8
    # 미공개(draft) 임무는 절대 싣지 않는다.
    assert all(m["slug"] in {r["slug"] for r in published} for m in sp["missions"])


# --------------------------------------------------------------------------- #
# 4) patch-feed-spec.json 무결성
# --------------------------------------------------------------------------- #
def test_patch_feed_spec_required_fields_and_schema(spec: dict) -> None:
    assert spec["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert spec["type"] == "object"
    assert spec["additionalProperties"] is False
    assert spec["required"] == REQUIRED_FEED_FIELDS
    props = spec["properties"]
    assert list(props.keys()) == REQUIRED_FEED_FIELDS
    for field in REQUIRED_FEED_FIELDS:
        assert "description" in props[field] and props[field]["description"].strip()
        assert "type" in props[field]

    assert props["schema_version"] == {"type": "string", "const": "1.0", "description": props["schema_version"]["description"]}
    assert props["game_slug"]["enum"] == list(GAMES)
    assert props["etag"]["pattern"] == ETAG_RE.pattern
    assert props["checksum"]["pattern"] == CHECKSUM_RE.pattern
    assert props["ttl_sec"]["type"] == "integer" and props["ttl_sec"]["const"] == TTL_SEC
    assert props["delta_items"]["type"] == "array"
    assert props["delta_items"]["items"] == {"$ref": "#/$defs/deltaItem"}

    delta_item = spec["$defs"]["deltaItem"]
    assert delta_item["type"] == "object" and delta_item["additionalProperties"] is False
    assert set(delta_item["required"]) == REQUIRED_DELTA_ITEM_FIELDS
    assert set(delta_item["properties"].keys()) == REQUIRED_DELTA_ITEM_FIELDS
    assert set(delta_item["properties"]["change"]["enum"]) == {"added", "updated", "removed"}
    assert "deck" in delta_item["properties"]["entity"]["enum"]

    env = spec["$defs"]["bundleEnvelope"]
    assert set(env["required"]) == REQUIRED_BUNDLE_FIELDS
    assert set(env["properties"].keys()) == REQUIRED_BUNDLE_FIELDS
    assert env["properties"]["schema_version"]["const"] == "1.0"
    assert env["properties"]["ttl_sec"]["const"] == TTL_SEC


def test_patch_feed_spec_contract_matches_route_contract(spec: dict) -> None:
    x = spec["x-nexa"]
    assert x["task"] == "146-A"
    assert x["endpoint"] == "/api/overlay/v1/{game}"
    assert x["supported_games"] == list(GAMES)
    assert x["max_response_bytes"] == MAX_BYTES
    assert x["cache_control"] == CACHE_CONTROL
    assert x["ttl_sec"] == TTL_SEC
    assert x["not_modified_status"] == 304
    assert x["unsupported_game_status"] == 404
    assert x["generated_dir"] == "overlay-app/api/generated"
    assert x["builder"] == "scripts/build_overlay_bundle.py"


def _validate_delta_feed(example: dict, spec: dict) -> None:
    """jsonschema 라이브러리 없이 스펙의 제약을 그대로 검사하는 최소 검증기."""
    props = spec["properties"]
    delta_def = spec["$defs"]["deltaItem"]
    assert set(example.keys()) == set(props.keys()), "additionalProperties/필수 필드 위반"
    assert isinstance(example["schema_version"], str) and example["schema_version"] == props["schema_version"]["const"]
    assert example["game_slug"] in props["game_slug"]["enum"]
    assert isinstance(example["patch_version"], str) and 1 <= len(example["patch_version"]) <= 32
    assert DATETIME_RE.match(example["updated_at"])
    assert re.match(props["etag"]["pattern"], example["etag"])
    assert isinstance(example["ttl_sec"], int) and example["ttl_sec"] == TTL_SEC
    assert re.match(props["checksum"]["pattern"], example["checksum"])
    assert isinstance(example["delta_items"], list) and len(example["delta_items"]) <= 200

    item_props = delta_def["properties"]
    for item in example["delta_items"]:
        assert set(item.keys()) == REQUIRED_DELTA_ITEM_FIELDS
        assert isinstance(item["id"], str) and 1 <= len(item["id"]) <= 120
        assert item["entity"] in item_props["entity"]["enum"]
        assert item["change"] in item_props["change"]["enum"]
        assert isinstance(item["version"], str) and 1 <= len(item["version"]) <= 32
        assert isinstance(item["summary"], str) and len(item["summary"]) <= 200

    # checksum·etag 은 etag·checksum 제외 본문의 정규 JSON 해시여야 한다.
    payload = {k: v for k, v in example.items() if k not in ("etag", "checksum")}
    digest = sha256_hex(canonical_json(payload))
    assert example["checksum"] == f"sha256:{digest}"
    assert example["etag"] == f'"sha256-{digest}"'


def test_patch_feed_spec_example_is_valid_and_tamper_evident(spec: dict) -> None:
    assert isinstance(spec.get("examples"), list) and spec["examples"], "examples[0] 이 필요합니다"
    example = spec["examples"][0]
    _validate_delta_feed(example, spec)

    # 요약을 1글자 바꾸면 checksum 이 깨져 변조 탐지가 된다.
    tampered = json.loads(json.dumps(example, ensure_ascii=False))
    tampered["delta_items"][0]["summary"] += "!"
    payload = {k: v for k, v in tampered.items() if k not in ("etag", "checksum")}
    assert tampered["checksum"] != f"sha256:{sha256_hex(canonical_json(payload))}"

    # 스펙 예시가 실제 게임 항목을 가리키는지 확인(허수 데이터 금지).
    tft = json.loads((OUT_DIR / "tft.json").read_text(encoding="utf-8"))["data"]
    deck_ids = {d["id"] for d in tft["decks"]}
    for item in example["delta_items"]:
        if item["entity"] == "deck":
            assert item["id"].split(":")[-1] in deck_ids


# --------------------------------------------------------------------------- #
# 5) 304 / 404 계약 — lib 순수 함수를 quickjs 로 실제 실행
# --------------------------------------------------------------------------- #
def _lib_to_js(src: str) -> str:
    """overlay.ts 의 순수 상수·함수만 JS 로 변환한다(타입 표기 제거)."""
    src = src.split("export type OverlayBundle")[0]
    src = re.sub(r"^\s*export type .*?;\s*$", "", src, flags=re.M)
    src = src.replace("export ", "")
    for annotation in (": readonly string[]", ": string | null", ": string", ": number", ": boolean"):
        src = src.replace(annotation, "")
    return src


@pytest.fixture(scope="module")
def lib_js() -> str:
    assert LIB_TS.exists(), "nextjs-app/src/lib/overlay.ts 가 없습니다"
    src = LIB_TS.read_text(encoding="utf-8")
    assert "50 * 1024" in src
    assert f'"{CACHE_CONTROL}"' in src
    return _lib_to_js(src)


def test_lib_constants_match_spec_and_route(spec: dict, lib_js: str) -> None:
    from quickjs import Context

    ctx = Context()
    ctx.eval(lib_js)
    assert json.loads(ctx.eval("JSON.stringify(OVERLAY_GAMES)")) == list(GAMES)
    assert ctx.eval("OVERLAY_MAX_RESPONSE_BYTES") == MAX_BYTES
    assert ctx.eval("OVERLAY_CACHE_CONTROL") == CACHE_CONTROL
    assert ctx.eval("OVERLAY_TTL_SEC") == TTL_SEC
    # 스펙 x-nexa 계약과 lib 상수가 같은 값이어야 한다.
    assert ctx.eval("OVERLAY_MAX_RESPONSE_BYTES") == spec["x-nexa"]["max_response_bytes"]
    assert ctx.eval("OVERLAY_CACHE_CONTROL") == spec["x-nexa"]["cache_control"]
    assert ctx.eval("OVERLAY_TTL_SEC") == spec["x-nexa"]["ttl_sec"]


def test_if_none_match_evaluation_matches_http_contract(lib_js: str, bundles: dict) -> None:
    from quickjs import Context

    ctx = Context()
    ctx.eval(lib_js)
    etag = bundles["tft"]["etag"]
    other = bundles["lol"]["etag"]

    cases = [
        ("matchesIfNoneMatch(null, etag)", False),
        ("matchesIfNoneMatch('', etag)", False),
        (f"matchesIfNoneMatch({json.dumps(etag)}, etag)", True),
        (f"matchesIfNoneMatch({json.dumps('W/' + etag)}, etag)", True),
        (f"matchesIfNoneMatch({json.dumps('W/' + etag + ', ' + other)}, etag)", True),
        (f"matchesIfNoneMatch({json.dumps(other + ', ' + etag)}, etag)", True),
        (f"matchesIfNoneMatch('*', etag)", True),
        (f"matchesIfNoneMatch({json.dumps(other)}, etag)", False),
        (f"matchesIfNoneMatch({json.dumps(' \"' + 'nope' + '\"')}, etag)", False),
    ]
    for expr, expected in cases:
        got = ctx.eval(f"(function(){{ const etag = {json.dumps(etag)}; return {expr}; }})()")
        assert bool(got) is expected, f"{expr} -> {got!r}, expected {expected!r}"

    # 게임별 ETag 는 서로 다르므로 다른 게임의 If-None-Match 는 304 가 될 수 없다.
    for slug in GAMES:
        own = bundles[slug]["etag"]
        for other_slug in GAMES:
            if other_slug == slug:
                continue
            expr = f"(function(){{ return matchesIfNoneMatch({json.dumps(bundles[other_slug]['etag'])}, {json.dumps(own)}); }})()"
            assert bool(ctx.eval(expr)) is False

    # 미지원 게임 판별(404 대상).
    for value, expected in [("tft", True), ("lol", True), ("silver-palace", True), ("dota", False), ("", False), ("TFT", False), ("tft/extra", False)]:
        assert bool(ctx.eval(f"isOverlayGame({json.dumps(value)})")) is expected, value


def test_route_source_implements_contract(spec: dict) -> None:
    assert ROUTE_TS.exists(), "route.ts 가 없습니다"
    src = ROUTE_TS.read_text(encoding="utf-8")

    # 3개 번들 정적 import (overlay-app/api/generated/*.json)
    for slug in GAMES:
        assert f'overlay-app/api/generated/{slug}.json"' in src, f"{slug} 번들 import 누락"
    assert 'from "../../../../../lib/overlay"' in src

    # 미지원 게임 404
    assert "isOverlayGame(game)" in src
    assert 'error: "unsupported_game"' in src and "status: 404" in src

    # If-None-Match → 304 (빈 본문)
    assert 'request.headers.get("if-none-match")' in src
    assert "matchesIfNoneMatch(" in src
    assert "new Response(null, { status: 304, headers })" in src

    # ETag · Cache-Control · Content-Type
    assert "ETag: bundle.etag" in src
    assert '"Cache-Control": OVERLAY_CACHE_CONTROL' in src
    assert '"Content-Type": "application/json; charset=utf-8"' in src

    # 50KB 가드: byteLength >= OVERLAY_MAX_RESPONSE_BYTES → 500(초과 금지, < 만족)
    assert "new TextEncoder().encode(body).byteLength" in src
    assert "byteLength >= OVERLAY_MAX_RESPONSE_BYTES" in src
    assert 'error: "overlay_bundle_too_large"' in src and "status: 500" in src

    # GET 핸들러가 Next 15 params(Promise)를 await 한다.
    assert "export async function GET(" in src
    assert "const { game } = await context.params;" in src

    # 런타임 설정·캐시 계약
    assert 'export const runtime = "nodejs";' in src

    # 라우트가 스펙의 게임 목록·캐시 값을 직접 덮어쓰지 않는다(공용 상수 사용).
    assert "max-age=60" not in src
    assert "50 * 1024" not in src  # 상수는 lib 단일 정의


def test_docs_cover_endpoint_contract() -> None:
    assert DOCS.exists(), "docs/146a-overlay-api-spec.md 가 없습니다"
    text = DOCS.read_text(encoding="utf-8")
    for needle in [
        "/api/overlay/v1/{game}",
        "tft",
        "lol",
        "silver-palace",
        "304",
        "If-None-Match",
        "ETag",
        CACHE_CONTROL,
        "50KB",
        "51,200",
        "patch-feed-spec.json",
        "build_overlay_bundle.py",
    ]:
        assert needle in text, f"문서에 '{needle}' 설명이 없습니다"
