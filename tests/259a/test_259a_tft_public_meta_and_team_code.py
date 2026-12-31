#!/usr/bin/env python3
"""259-A: TFT meta.json 공개 노출 · 오버레이/live-meta team_code · noteDateMs 2027 ISO 파싱 가드.

    python3 -m pytest tests/259a -q
    python3 tests/259a/test_259a_tft_public_meta_and_team_code.py

검증 범위
  1) build.py `copy_tft_meta_json` — data/tft/meta.json → dist/assets/data/tft/meta.json 안전 복사
     (fresh dist 산출물 존재 · 전 11덱 team_code 11/11 · 9개 SSOT 필드 그대로)
  2) 오버레이 번들 `tft.json` — 덱 11개 team_code·team_code_status 11/11 · 비압축·gzip < 50KB · --check
  3) `data/generated/tft-live-meta.json` — 덱 11개 team_code 11/11 · schema_version 1.1 · delta_baseline_date 유지
  4) `scripts/refresh_tft_live.py` 생성부·검증기 — team_code 전달 · 형식 오류 거부
  5) `nextjs-app/src/lib/tft-live-meta.ts` — team_code 타입·검증(부가 필드)
  6) `docs/257a-tftacademy-ssot-contract.md` — 공개 fetch URL 명시
  7) `noteDateMs`(codes 허브·쿠폰 페이지 템플릿) / `coupon_pages.note_date_ms` — ISO 2027-01-01 인식 · 무회귀
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
META_PATH = ROOT / "data" / "tft" / "meta.json"
LIVE_PATH = ROOT / "data" / "generated" / "tft-live-meta.json"
DIST_META_PATH = ROOT / "dist" / "assets" / "data" / "tft" / "meta.json"
BUNDLE_DIR = ROOT / "overlay-app" / "api" / "generated"
BUILD = ROOT / "scripts" / "build.py"
REFRESH = ROOT / "scripts" / "refresh_tft_live.py"
NEXT_LIB = ROOT / "nextjs-app" / "src" / "lib" / "tft-live-meta.ts"
DOC = ROOT / "docs" / "257a-tftacademy-ssot-contract.md"
CODES_HTML = ROOT / "site" / "extra" / "codes" / "index.html"
COUPON_TEMPLATE = ROOT / "site" / "templates" / "coupon-page.html"
PUBLIC_URL = "https://tierq.pages.dev/assets/data/tft/meta.json"

SSOT_FIELDS = (
    "playstyle",
    "difficulty",
    "when_to_play",
    "leveling_steps",
    "early_board",
    "mid_board",
    "item_alternatives",
    "positioning_tip",
    "recommended_augments",
)
TEAM_CODE_RE = re.compile(r"^02[0-9a-f]{30}TFTSet19$")
MAX_BUNDLE_BYTES = 50 * 1024


def _load_module(rel: str, name: str):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _meta() -> dict:
    return json.loads(META_PATH.read_text(encoding="utf-8"))


def _live() -> dict:
    return json.loads(LIVE_PATH.read_text(encoding="utf-8"))


def _node() -> str | None:
    for cand in ("/workspace/tools/node/bin/node", "/workspace/work/node22/bin/node"):
        if pathlib.Path(cand).is_file():
            return cand
    import shutil
    return shutil.which("node")


# --------------------------------------------------------------------------- #
# 1) Queue 1 — 공개 정적 경로 dist/assets/data/tft/meta.json
# --------------------------------------------------------------------------- #
def test_copy_tft_meta_json_pattern_and_wiring():
    src = BUILD.read_text(encoding="utf-8")
    assert "def copy_tft_meta_json(" in src
    main_body = src[src.index("def main() -> int:"):]
    assert "copy_tft_meta_json(ROOT, DIST)" in main_body
    # copy_static() 이 dist/assets 를 다시 쓰므로 그 뒤(copy_tft_live_meta_json 다음)에 호출한다.
    assert main_body.index("copy_tft_live_meta_json(ROOT, DIST)") < main_body.index("copy_tft_meta_json(ROOT, DIST)")


def test_copy_tft_meta_json_copies_and_validates(tmp_path):
    build = _load_module("scripts/build.py", "build_259a_copy")
    dist = tmp_path / "dist"
    dist.mkdir()
    res = build.copy_tft_meta_json(ROOT, dist)
    assert res == {"copied": True, "missing": False, "dist_rel": "assets/data/tft/meta.json"}
    out = dist / "assets" / "data" / "tft" / "meta.json"
    assert out.read_bytes() == META_PATH.read_bytes()
    # 원본이 없으면 빌드를 멈추지 않고 missing 으로 남긴다.
    empty = tmp_path / "empty_root"
    empty.mkdir()
    res_missing = build.copy_tft_meta_json(empty, tmp_path / "dist2")
    assert res_missing["copied"] is False and res_missing["missing"] is True
    # 손상된 JSON 이면 die() 로 멈춘다.
    bad_root = tmp_path / "bad_root"
    (bad_root / "data" / "tft").mkdir(parents=True)
    (bad_root / "data" / "tft" / "meta.json").write_text("{broken", encoding="utf-8")
    try:
        build.copy_tft_meta_json(bad_root, tmp_path / "dist3")
    except SystemExit:
        pass
    else:  # pragma: no cover
        raise AssertionError("손상된 meta.json 인데 빌드가 멈추지 않았습니다")


def test_fresh_dist_meta_json_public_artifact():
    meta = _meta()
    assert DIST_META_PATH.is_file(), (
        "fresh dist/assets/data/tft/meta.json 이 없습니다 — python3 scripts/build.py --clean 먼저 실행"
    )
    assert DIST_META_PATH.read_bytes() == META_PATH.read_bytes()
    dist_meta = json.loads(DIST_META_PATH.read_text(encoding="utf-8"))
    decks = dist_meta.get("decks") or []
    assert len(decks) == 11
    assert sum(1 for d in decks if isinstance(d.get("team_code"), str) and TEAM_CODE_RE.fullmatch(d["team_code"])) == 11
    assert all(d.get("team_code_status") == "verified" for d in decks)
    for d in decks:
        for field in SSOT_FIELDS:
            assert field in d, (d.get("id"), field)
    # 메타 SSOT 와 같은 값(복사본이지 재가공이 아니다)
    assert [d["team_code"] for d in decks] == [d["team_code"] for d in meta["decks"]]


# --------------------------------------------------------------------------- #
# 2) Queue 2 — 오버레이 번들 team_code
# --------------------------------------------------------------------------- #
def test_overlay_tft_bundle_has_team_code_all_11_and_under_50kb():
    meta = _meta()
    res = subprocess.run([sys.executable, "scripts/build_overlay_bundle.py", "--check"],
                         cwd=ROOT, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    sizes = {}
    for slug in ("tft", "lol", "silver-palace"):
        raw = (BUNDLE_DIR / f"{slug}.json").read_bytes()
        gz = len(gzip.compress(raw, compresslevel=9, mtime=0))
        assert len(raw) < MAX_BUNDLE_BYTES, (slug, len(raw))
        assert gz < MAX_BUNDLE_BYTES, (slug, gz)
        sizes[slug] = len(raw)
    bundle = json.loads((BUNDLE_DIR / "tft.json").read_text(encoding="utf-8"))
    decks = bundle["data"]["decks"]
    assert len(decks) == 11
    assert sum(1 for d in decks if isinstance(d.get("team_code"), str) and TEAM_CODE_RE.fullmatch(d["team_code"])) == 11
    assert all(d.get("team_code_status") == "verified" for d in decks)
    assert [d["team_code"] for d in decks] == [d["team_code"] for d in meta["decks"]]
    assert sizes["tft"] < MAX_BUNDLE_BYTES


# --------------------------------------------------------------------------- #
# 3) Queue 2 — live-meta.json team_code (계약 무회귀)
# --------------------------------------------------------------------------- #
def test_live_meta_has_team_code_all_11_without_schema_regression():
    refresh_mod = _load_module("scripts/refresh_tft_live.py", "refresh_259a_guard")
    meta = _meta()
    live = _live()
    assert refresh_mod.validate_live_meta_payload(live) == []
    assert live["schema_version"] == "1.1"
    assert "delta_baseline_date" in live
    decks = live["decks"]
    assert len(decks) == 11
    assert sum(1 for d in decks if isinstance(d.get("team_code"), str) and TEAM_CODE_RE.fullmatch(d["team_code"])) == 11
    assert all(d.get("team_code_status") == "verified" for d in decks)
    assert [d["team_code"] for d in decks] == [d["team_code"] for d in meta["decks"]]
    # 계약 필수 키·tier_counts 는 그대로
    for d in decks:
        for key in refresh_mod.REQUIRED_DECK_KEYS:
            assert key in d, (d.get("id"), key)
    assert live["tier_counts"] == {"S": 4, "A": 7}


def test_refresh_build_payload_passes_team_code_and_rejects_bad_format():
    refresh_mod = _load_module("scripts/refresh_tft_live.py", "refresh_259a_payload")
    meta = _meta()
    deltas = json.loads((ROOT / "data" / "generated" / "meta-deltas.json").read_text(encoding="utf-8"))
    now = refresh_mod._parse_iso(meta["updated_at"])
    payload = refresh_mod.build_live_meta_payload(meta, deltas, now=now)
    assert refresh_mod.validate_live_meta_payload(payload) == []
    assert sum(1 for d in payload["decks"] if d.get("team_code")) == 11
    # 형식이 깨진 team_code 는 검증기가 거부한다
    bad = json.loads(json.dumps(payload))
    bad["decks"][0]["team_code"] = "NOT-A-CODE"
    errs = refresh_mod.validate_live_meta_payload(bad)
    assert any("team_code" in e for e in errs), errs


def test_nextjs_live_meta_lib_types_and_validation_are_additive():
    src = NEXT_LIB.read_text(encoding="utf-8")
    assert "team_code?: string | null;" in src
    assert 'team_code_status?: "verified" | "unverified" | null;' in src
    assert "deck.team_code" in src


# --------------------------------------------------------------------------- #
# 4) 문서 — 공개 fetch URL
# --------------------------------------------------------------------------- #
def test_contract_doc_states_public_fetch_url():
    text = DOC.read_text(encoding="utf-8")
    assert PUBLIC_URL in text
    assert "assets/data/tft/meta.json" in text
    assert "copy_tft_meta_json" in text


# --------------------------------------------------------------------------- #
# 5) Queue 3 — noteDateMs / note_date_ms 2027 ISO 인식
# --------------------------------------------------------------------------- #
def test_coupon_pages_note_date_ms_recognizes_iso_2027_and_keeps_old_rules():
    cp = _load_module("scripts/coupon_pages.py", "coupon_pages_259a")
    data = cp.load_shared_data()
    verified = cp.parse_verified_at(data["verified_at"])
    ref = verified.timestamp() * 1000.0
    KST = verified.tzinfo

    def ymd(ms):
        from datetime import datetime
        return datetime.fromtimestamp(ms / 1000.0, tz=KST).strftime("%Y-%m-%d") if ms is not None else None

    assert ymd(cp.note_date_ms("2027-01-01 확인", ref)) == "2027-01-01"
    assert ymd(cp.note_date_ms("(2027-01-01) 신규 공개", ref)) == "2027-01-01"
    assert ymd(cp.note_date_ms("1-01 확인", ref)) == "2027-01-01"
    assert ymd(cp.note_date_ms("12-16 공식 X 게시", ref)) == "2026-12-16"
    assert ymd(cp.note_date_ms("2026-12-24 확인", ref)) == "2026-12-24"
    # 만료 기한·범위는 기준일로 쓰지 않는다(기존 규칙 유지)
    assert cp.note_date_ms("2027-02-12 만료", ref) is None
    assert cp.note_date_ms("기간은 12-16~12-21 입니다", ref) is None


def test_note_date_ms_js_sources_carry_iso_2027_support():
    for path in (CODES_HTML, COUPON_TEMPLATE):
        src = path.read_text(encoding="utf-8")
        start = src.index("function noteDateMs(c)")
        end = src.index("function codeBasis(c)", start)
        fn = src[start:end]
        assert r"(\d{4})-(\d{2})-(\d{2})" in fn, path
        assert "refMs" in fn, path


def test_note_date_ms_js_matches_python_on_2027_samples():
    node = _node()
    if not node:
        return  # Node 없는 환경에서는 소스 가드만
    cp = _load_module("scripts/coupon_pages.py", "coupon_pages_259a_js")
    data = cp.load_shared_data()
    verified = cp.parse_verified_at(data["verified_at"])
    ref = verified.timestamp() * 1000.0
    html = CODES_HTML.read_text(encoding="utf-8")
    code = html[html.index("  function pad2(n)"):html.index("  function codeBasis(c)")]
    notes = ["2027-01-01 확인", "(2027-01-01)", "1-01 확인", "12-16 공식 X 게시", "2027-02-12 만료", "12-16~12-21"]
    harness = (
        "var VERIFIED_AT = %s; var STALE_DAYS = 7;" % json.dumps(data["verified_at"])
        + code
        + "\nvar notes = %s;\nconsole.log(JSON.stringify(notes.map(function(n){return noteDateMs({note:n});})));\n"
        % json.dumps(notes, ensure_ascii=False)
    )
    tmp = ROOT / "tmp_259a_nd_harness.js"
    try:
        tmp.write_text(harness, encoding="utf-8")
        res = subprocess.run([node, str(tmp)], capture_output=True, text=True, timeout=30)
        assert res.returncode == 0, res.stderr
        js_out = json.loads(res.stdout)
    finally:
        if tmp.exists():
            tmp.unlink()
    for note, js_ms in zip(notes, js_out):
        py_ms = cp.note_date_ms(note, ref)
        if py_ms is None:
            assert js_ms is None, (note, js_ms)
        else:
            assert js_ms is not None and abs(js_ms - py_ms) <= 1, (note, js_ms, py_ms)


def main() -> None:
    import tempfile
    test_copy_tft_meta_json_pattern_and_wiring()
    with tempfile.TemporaryDirectory() as td:
        test_copy_tft_meta_json_copies_and_validates(pathlib.Path(td))
    test_fresh_dist_meta_json_public_artifact()
    test_overlay_tft_bundle_has_team_code_all_11_and_under_50kb()
    test_live_meta_has_team_code_all_11_without_schema_regression()
    test_refresh_build_payload_passes_team_code_and_rejects_bad_format()
    test_nextjs_live_meta_lib_types_and_validation_are_additive()
    test_contract_doc_states_public_fetch_url()
    test_coupon_pages_note_date_ms_recognizes_iso_2027_and_keeps_old_rules()
    test_note_date_ms_js_sources_carry_iso_2027_support()
    test_note_date_ms_js_matches_python_on_2027_samples()
    print("259a ok")


if __name__ == "__main__":
    main()
