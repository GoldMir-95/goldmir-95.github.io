#!/usr/bin/env python3
"""260-A: 오버레이 팀 코드 복사 UI · 모바일 경량 메타(meta-light.json) · sync --update-hub 순서 가드.

    python3 -m pytest tests/260a -q
    python3 tests/260a/test_260a_overlay_team_code_and_meta_light.py

검증 범위
  1) 오버레이 UI(overlay-app/ui) — /api/overlay/v1/tft 의 decks[].team_code 1클릭 복사 버튼 + 토스트
     (null·빈 값·형식 불량은 버튼 숨김 · 가짜 코드 0건 · aria-live="polite" · 복사 실패 폴백 안내)
  2) scripts/build.py meta-light.json 생성·복사 — 11덱 team_code 11/11 · 9개 SSOT 필드 원문 동일 ·
     기존 meta.json 대비 경량(용량) · 원본 146KB meta.json 유지
  3) docs/257a-tftacademy-ssot-contract.md §4 — /assets/data/tft/meta-light.json 경로·용도·스키마
  4) scripts/sync_tft_meta.py --update-hub — 허브 반영 뒤 apply_257a_ssot() 재호출(호출 순서 실측)
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
UI_DIR = ROOT / "overlay-app" / "ui"
OVERLAY_HTML = UI_DIR / "index.html"
OVERLAY_CSS = UI_DIR / "overlay.css"
OVERLAY_JS = UI_DIR / "overlay.js"
BUNDLE_TFT = ROOT / "overlay-app" / "api" / "generated" / "tft.json"
META_PATH = ROOT / "data" / "tft" / "meta.json"
BUILD = ROOT / "scripts" / "build.py"
SYNC = ROOT / "scripts" / "sync_tft_meta.py"
DOC = ROOT / "docs" / "257a-tftacademy-ssot-contract.md"
DIST_LIGHT = ROOT / "dist" / "assets" / "data" / "tft" / "meta-light.json"
DIST_META = ROOT / "dist" / "assets" / "data" / "tft" / "meta.json"

SSOT_FIELDS = (
    "playstyle", "difficulty", "when_to_play", "leveling_steps", "early_board",
    "mid_board", "item_alternatives", "positioning_tip", "recommended_augments",
)
TEAM_CODE_RE = re.compile(r"^02[0-9a-f]{30}TFTSet19$")
OVERLAY_SIZE_BUDGET = 40_000


def _load_module(rel: str, name: str):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _meta() -> dict:
    return json.loads(META_PATH.read_text(encoding="utf-8"))


def _node() -> str | None:
    for cand in ("/workspace/tools/node/bin/node", "/workspace/work/node22/bin/node"):
        if pathlib.Path(cand).is_file():
            return cand
    return shutil.which("node")


# --------------------------------------------------------------------------- #
# 1) 오버레이 UI — 팀 코드 복사 버튼 + 토스트
# --------------------------------------------------------------------------- #
def test_overlay_ui_markup_and_style():
    html = OVERLAY_HTML.read_text(encoding="utf-8")
    css = OVERLAY_CSS.read_text(encoding="utf-8")
    js = OVERLAY_JS.read_text(encoding="utf-8")
    # 팀 코드 영역은 기본 숨김 + 토스트는 aria-live polite
    wrap = html[html.index('id="team-code-wrap"'):]
    assert "hidden" in wrap[:200], "team-code-wrap 은 데이터 주입 전까지 숨김"
    assert 'id="team-codes"' in html
    assert 'id="toast" class="toast" role="status" aria-live="polite" hidden' in html
    assert "팀 코드 복사" in html
    # JS: 1클릭 복사 · null/빈 값 숨김 · 클립보드 실패 폴백 안내
    for needle in (
        "TEAM_CODE_RE", "normalizeTeamCodeDecks", "teamCodeListHtml",
        "applyTftPayload", "copyTeamCode", "navigator.clipboard",
        "writeText", "fallbackCopy", "execCommand", "showToast",
        "복사가 막혔어요", "team_code",
        'wrap.hidden = items.length === 0',
        "window.__NEXO_OVERLAY_DATA__",
    ):
        assert needle in js, needle
    # 가짜 코드 0건: 실제 팀 코드 리터럴을 UI 에 하드코딩하지 않는다
    for deck in _meta()["decks"]:
        assert deck["team_code"] not in html + js + css, deck["id"]
    # 저사양·정적 원칙 유지: 외부 URL·폴링·자동 요청 없음
    assert not re.search(r"https?://", html + css + js)
    for banned in ("setInterval", "requestAnimationFrame", "XMLHttpRequest", "WebSocket"):
        assert banned not in js, banned
    assert ".refresh(" not in js
    # 스타일
    for needle in (".team-code{", ".team-code__copy{", ".toast{", ".team-code__value{"):
        assert needle in css, needle
    # 기존 146-B 예산 유지
    total = sum((UI_DIR / f).stat().st_size for f in ("index.html", "overlay.css", "overlay.js"))
    assert total <= OVERLAY_SIZE_BUDGET, total


def test_overlay_team_code_filter_render_js_with_node():
    node = _node()
    if not node:
        return  # Node 없는 환경에서는 소스 가드만
    js = OVERLAY_JS.read_text(encoding="utf-8")
    block = js[js.index("/* ---------- 팀 플래너 코드 복사 (260-A) ----------"):
              js.index('const teamCodeList = $("#team-codes");')]
    bundle = json.loads(BUNDLE_TFT.read_text(encoding="utf-8"))
    meta = _meta()
    harness = "const assert = require('assert');\n" + block + """
const bundle = %s;
const meta = %s;
const items = normalizeTeamCodeDecks(bundle);
assert.strictEqual(items.length, 11);
assert.deepStrictEqual(items.map(d => d.team_code), meta.decks.map(d => d.team_code));
const html11 = teamCodeListHtml(bundle);
assert.strictEqual((html11.match(/class="team-code__copy"/g) || []).length, 11);
assert.strictEqual((html11.match(/data-copy="/g) || []).length, 11);
// null · 빈 문자열 · 형식 불량은 버튼을 그리지 않는다(가짜 코드 0건)
const bad = [
  {id: "a", name: "널 덱", tier: "S", team_code: null, team_code_status: "unverified"},
  {id: "b", name: "빈 덱", team_code: "", team_code_status: "unverified"},
  {id: "c", name: "불량 덱", team_code: "NOT-A-CODE"},
  {id: "d", name: "짧은 덱", team_code: "023f23f041643044242e44443f000000"},
];
assert.strictEqual(normalizeTeamCodeDecks({data: {decks: bad}}).length, 0);
assert.strictEqual(teamCodeListHtml({data: {decks: bad}}), "");
assert.strictEqual(normalizeTeamCodeDecks(null).length, 0);
assert.strictEqual(normalizeTeamCodeDecks({}).length, 0);
// 섞여 있으면 유효 코드만 남는다
const mixed = {data: {decks: [bad[0], bundle.data.decks[0], bad[1]]}};
const mixedItems = normalizeTeamCodeDecks(mixed);
assert.strictEqual(mixedItems.length, 1);
assert.strictEqual(mixedItems[0].team_code, meta.decks[0].team_code);
assert.ok(!teamCodeListHtml(mixed).includes("널 덱"));
// HTML 속성 이스케이프
const xss = [{id: 'x" onclick="evil()', name: '<img src=x onerror=1>', tier: 'S', team_code: meta.decks[0].team_code}];
const xssHtml = teamCodeListHtml(xss);
assert.ok(!xssHtml.includes('<img'));
assert.ok(xssHtml.includes('&lt;img'));
assert.ok(!xssHtml.includes('onclick="evil()'));
console.log('JS_TEAM_CODE_OK');
""" % (json.dumps(bundle, ensure_ascii=False), json.dumps(meta, ensure_ascii=False))
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
        fh.write(harness)
        tmp = pathlib.Path(fh.name)
    try:
        res = subprocess.run([node, str(tmp)], capture_output=True, text=True, timeout=30)
        assert res.returncode == 0, res.stderr
        assert "JS_TEAM_CODE_OK" in res.stdout
    finally:
        tmp.unlink(missing_ok=True)


def test_overlay_team_code_dom_with_playwright():
    """실제 overlay-app/ui/index.html 을 Chromium 으로 열어 주입 → 버튼 렌더/숨김·토스트를 확인."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return  # Playwright 미설치 환경(CI)에서는 소스·노드 가드로 충분
    bundle = json.loads(BUNDLE_TFT.read_text(encoding="utf-8"))
    meta = _meta()
    bad = {"data": {"decks": [
        {"id": "a", "name": "널 덱", "team_code": None, "team_code_status": "unverified"},
        {"id": "b", "name": "빈 덱", "team_code": "", "team_code_status": "unverified"},
    ]}}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(OVERLAY_HTML.as_uri() + "?proto=146b")
            page.wait_for_function("() => window.__NEXO_PROTO__ && window.__NEXO_PROTO__.applyTftPayload")
            # 초기: 데이터 주입 전 → 숨김 · 버튼 0
            assert page.eval_on_selector("#team-code-wrap", "el => el.hidden") is True
            assert page.eval_on_selector("#toast", "el => el.getAttribute('aria-live')") == "polite"
            # null·빈 코드만 주입 → 영역 숨김 · 버튼 0
            assert page.evaluate("d => window.__NEXO_PROTO__.applyTftPayload(d)", bad) == 0
            assert page.eval_on_selector("#team-code-wrap", "el => el.hidden") is True
            assert page.locator(".team-code__copy").count() == 0
            # 실제 번들 주입 → 11개 버튼 렌더
            assert page.evaluate("d => window.__NEXO_PROTO__.applyTftPayload(d)", bundle) == 11
            assert page.eval_on_selector("#team-code-wrap", "el => el.hidden") is False
            assert page.locator(".team-code__copy").count() == 11
            assert page.locator(".team-code__value").first.inner_text() == meta["decks"][0]["team_code"]
            # 1클릭 → 토스트 표시(클립보드 성공 또는 안전한 폴백 안내)
            page.locator(".team-code__copy").first.click()
            page.wait_for_function("() => { const t = document.querySelector('#toast'); return t && !t.hidden && t.textContent.length > 0; }")
            msg = page.locator("#toast").inner_text()
            assert ("복사했어요" in msg) or ("복사가 막혔어요" in msg), msg
            browser.close()
    except Exception as exc:  # 브라우저 실행 불가 환경은 건너뛴다
        if "Executable doesn't exist" in str(exc) or "playwright" in type(exc).__module__.lower():
            return
        raise


# --------------------------------------------------------------------------- #
# 2) build.py meta-light.json
# --------------------------------------------------------------------------- #
def test_build_tft_meta_light_schema_and_lightweight():
    build = _load_module("scripts/build.py", "build_260a_light")
    meta = _meta()
    light = build.build_tft_meta_light(meta)
    assert light["schema_version"] == "1.0" and light["kind"] == "tft-meta-light"
    assert light["game"] == "tft" and light["source"] == "data/tft/meta.json"
    assert light["team_code_set"] == "TFTSet19"
    assert light["augment_patch"] == meta["augment_patch"]
    assert light["counts"] == {"decks": 11, "team_code_verified": 11}
    decks = light["decks"]
    assert len(decks) == 11
    src_by_id = {d["id"]: d for d in meta["decks"]}
    for d in decks:
        src = src_by_id[d["id"]]
        assert TEAM_CODE_RE.fullmatch(d["team_code"]), d["id"]
        assert d["team_code"] == src["team_code"] and d["team_code_status"] == "verified"
        for field in SSOT_FIELDS:
            assert d[field] == src[field], (d["id"], field)
        assert d["units"] and all(set(u) == {"name", "cost", "star", "items"} for u in d["units"])
        assert set(d["stats"]) == {"avg_place", "top4_rate", "win_rate", "pick_rate", "games"}
        # 아이콘 URL·무거운 상세 필드는 싣지 않는다
        blob = json.dumps(d, ensure_ascii=False)
        assert "ddragon" not in blob and "http" not in blob
        assert "traits_meta" not in d and "icon" not in d
    compact = json.dumps(light, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    meta_bytes = META_PATH.stat().st_size
    assert len(compact) < meta_bytes, (len(compact), meta_bytes)
    assert len(compact) < meta_bytes * 0.35, f"경량 아님: {len(compact)}B vs meta {meta_bytes}B"
    # 원본 meta.json 은 그대로 유지된다(같은 파일을 덮어쓰지 않음)
    assert _meta() == meta
    # decks 누락은 ValueError
    try:
        build.build_tft_meta_light({"decks": []})
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("decks 누락인데 ValueError 가 없습니다")


def test_copy_tft_meta_light_json_writes_and_validates(tmp_path):
    build = _load_module("scripts/build.py", "build_260a_light_copy")
    dist = tmp_path / "dist"
    res = build.copy_tft_meta_light_json(ROOT, dist)
    assert res["copied"] is True and res["missing"] is False
    assert res["dist_rel"] == "assets/data/tft/meta-light.json"
    assert res["decks"] == 11 and res["team_code_verified"] == 11
    out = dist / "assets" / "data" / "tft" / "meta-light.json"
    raw = out.read_bytes()
    assert len(raw) == res["bytes"]
    assert len(raw) < META_PATH.stat().st_size
    parsed = json.loads(raw.decode("utf-8"))
    assert parsed["kind"] == "tft-meta-light" and len(parsed["decks"]) == 11
    assert sum(1 for d in parsed["decks"] if TEAM_CODE_RE.fullmatch(d.get("team_code") or "")) == 11
    # 원본 meta.json 은 복사·유지된다(경량 생성이 원본을 바꾸지 않는다)
    assert not (dist / "assets" / "data" / "tft" / "meta.json").exists()
    # 원본 없음 → missing · 빌드 계속
    empty = tmp_path / "empty_root"
    empty.mkdir()
    res_missing = build.copy_tft_meta_light_json(empty, tmp_path / "dist2")
    assert res_missing["copied"] is False and res_missing["missing"] is True
    # 손상 JSON → die()
    bad_root = tmp_path / "bad_root"
    (bad_root / "data" / "tft").mkdir(parents=True)
    (bad_root / "data" / "tft" / "meta.json").write_text("{broken", encoding="utf-8")
    try:
        build.copy_tft_meta_light_json(bad_root, tmp_path / "dist3")
    except SystemExit:
        pass
    else:  # pragma: no cover
        raise AssertionError("손상된 meta.json 인데 빌드가 멈추지 않았습니다")


def test_build_main_wiring_and_fresh_dist_artifact():
    src = BUILD.read_text(encoding="utf-8")
    main_body = src[src.index("def main() -> int:"):]
    assert "copy_tft_meta_light_json(ROOT, DIST)" in main_body
    assert main_body.index("copy_tft_meta_json(ROOT, DIST)") < main_body.index("copy_tft_meta_light_json(ROOT, DIST)")
    if not DIST_LIGHT.is_file():
        return  # fresh dist 는 build.py --clean 뒤에만 존재(259a 와 같은 전제)
    assert DIST_META.is_file() and DIST_META.read_bytes() == META_PATH.read_bytes()
    build = _load_module("scripts/build.py", "build_260a_light_dist")
    expected = json.dumps(build.build_tft_meta_light(_meta()), ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8") + b"\n"
    assert DIST_LIGHT.read_bytes() == expected


# --------------------------------------------------------------------------- #
# 3) 문서 §4 — meta-light 경로·용도·스키마
# --------------------------------------------------------------------------- #
def test_contract_doc_documents_meta_light():
    doc = DOC.read_text(encoding="utf-8")
    assert "/assets/data/tft/meta-light.json" in doc
    assert "https://tierq.pages.dev/assets/data/tft/meta-light.json" in doc
    assert "copy_tft_meta_light_json" in doc and "build_tft_meta_light" in doc
    for needle in ("tft-meta-light", "team_code_verified", "team_code_set",
                   "avg_place", "short_label", "33.9KB", "스키마"):
        assert needle in doc, needle
    for field in SSOT_FIELDS + ("team_code",):
        assert field in doc, field


# --------------------------------------------------------------------------- #
# 4) sync_tft_meta.py --update-hub → apply_257a_ssot 재호출 순서
# --------------------------------------------------------------------------- #
def test_sync_update_hub_reapplies_ssot_after_hub_write(tmp_path):
    sync = _load_module("scripts/sync_tft_meta.py", "sync_tft_meta_260a_order")
    committed = _meta()
    real_hub = ROOT / "site" / "extra" / "tft" / "index.html"

    tmp = tmp_path
    data = tmp / "data"
    (data / "sources").mkdir(parents=True)
    for f in (ROOT / "data" / "tft" / "sources").glob("*.json"):
        shutil.copy2(f, data / "sources" / f.name)
    (data / "meta.json").write_text(json.dumps(committed, ensure_ascii=False, indent=2), encoding="utf-8")
    hub_copy = tmp / "index.html"
    shutil.copy2(real_hub, hub_copy)
    tool_pages = tmp / "tool-pages.json"
    shutil.copy2(ROOT / "data" / "tool-pages.json", tool_pages)
    hub_before = hub_copy.read_bytes()

    old = (sync.HUB, sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH, sync.read_hub)
    orig_read_hub = sync.read_hub
    orig_apply = sync.apply_257a_ssot
    orig_hub_apply = sync.apply_to_hub
    calls: list[tuple[str, str | None]] = []

    def tmp_read_hub(path=None):
        # read_hub 기본 인자(HUB)가 정의 시점에 묶여 있어 tmp 허브로 우회한다.
        return orig_read_hub(path if path is not None else hub_copy)

    def wrapped_ssot(meta, hub_path=None):
        calls.append(("apply_257a_ssot", str(hub_path)))
        return orig_apply(meta, hub_path)

    def wrapped_hub(html_text, hub_data, meta):
        calls.append(("apply_to_hub", None))
        return orig_hub_apply(html_text, hub_data, meta)

    try:
        sync.HUB = hub_copy
        sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH = (
            data, data / "meta.json", data / "sources", tool_pages)
        sync.read_hub = tmp_read_hub
        sync.apply_257a_ssot = wrapped_ssot
        sync.apply_to_hub = wrapped_hub

        args = argparse.Namespace(write=True, update_hub=True, offline=True, json=True, check=False,
                                  with_hub=False, audit_links=False, as_of=committed["updated_at"],
                                  map=None)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sync.cmd_sync(args)
        assert rc == 0, f"rc={rc} out={buf.getvalue()[-1500:]}"
        summary = json.loads(buf.getvalue())
        # 호출 순서: 사전 재적용 → 허브 반영 → 허브 반영 뒤 재적용
        assert [c[0] for c in calls] == ["apply_257a_ssot", "apply_to_hub", "apply_257a_ssot"], calls
        assert calls[2][1] == str(hub_copy)
        assert calls[0][1] == "None"  # 사전 재적용은 기본 HUB(갱신 전) 기준
        assert summary["hub_updated"] is True and summary["meta_written"] is True
        assert summary["ssot_applied"]["reapplied_after_hub"] is True
        assert summary["ssot_applied"]["team_code_verified"] == 11
        assert summary["validation_errors"] == [], summary["validation_errors"]
        # 허브가 실제로 갱신됐고(원본 파일은 무수정), 저장된 meta 에 팀 코드 11/11 · 9필드가 살아 있다
        assert hub_copy.read_bytes() != hub_before
        assert real_hub.read_bytes() == hub_before, "레포 원본 허브가 바뀌면 안 된다"
        written = json.loads((data / "meta.json").read_text(encoding="utf-8"))
        # 재적용이 갱신된 허브를 실제로 봤다는 증거: guide_checked 가 허브 반영 뒤 meta_checked(2026-12-31)로 바뀐다
        assert written["meta_checked"] == "2026-12-31"
        new_block, old_block = written["tftacademy_ssot"], committed["tftacademy_ssot"]
        assert new_block["guide_checked"] == ["2026-12-31"], new_block["guide_checked"]
        assert new_block["guide_checked"] != old_block["guide_checked"]
        for key in old_block:
            if key != "guide_checked":
                assert new_block[key] == old_block[key], key
        for got, want in zip(written["decks"], committed["decks"]):
            assert got["team_code"] == want["team_code"], got["id"]
            assert got["team_code_status"] == "verified"
            for field in SSOT_FIELDS:
                assert got[field] == want[field], (got["id"], field)
    finally:
        sync.HUB, sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH, sync.read_hub = old
        sync.apply_257a_ssot = orig_apply
        sync.apply_to_hub = orig_hub_apply


def test_sync_write_without_update_hub_reapplies_once(tmp_path):
    sync = _load_module("scripts/sync_tft_meta.py", "sync_tft_meta_260a_single")
    committed = _meta()
    tmp = tmp_path
    data = tmp / "data"
    (data / "sources").mkdir(parents=True)
    for f in (ROOT / "data" / "tft" / "sources").glob("*.json"):
        shutil.copy2(f, data / "sources" / f.name)
    (data / "meta.json").write_text(json.dumps(committed, ensure_ascii=False, indent=2), encoding="utf-8")
    old = (sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH)
    orig_apply = sync.apply_257a_ssot
    calls: list[str] = []

    def wrapped_ssot(meta, hub_path=None):
        calls.append("ssot")
        return orig_apply(meta, hub_path if hub_path is not None else sync.HUB)

    try:
        sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH = (
            data, data / "meta.json", data / "sources", tmp / "tool-pages.json")
        sync.apply_257a_ssot = wrapped_ssot
        args = argparse.Namespace(write=True, update_hub=False, offline=True, json=True, check=False,
                                  with_hub=False, audit_links=False, as_of=committed["updated_at"], map=None)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sync.cmd_sync(args)
        assert rc == 0, buf.getvalue()[-1200:]
        summary = json.loads(buf.getvalue())
        assert calls == ["ssot"]
        assert summary["ssot_applied"]["reapplied_after_hub"] is False
        assert summary["ssot_applied"]["team_code_verified"] == 11
        written = json.loads((data / "meta.json").read_text(encoding="utf-8"))
        assert sum(1 for d in written["decks"] if TEAM_CODE_RE.fullmatch(d.get("team_code") or "")) == 11
    finally:
        sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH = old
        sync.apply_257a_ssot = orig_apply


def main() -> None:
    test_overlay_ui_markup_and_style()
    test_overlay_team_code_filter_render_js_with_node()
    test_overlay_team_code_dom_with_playwright()
    test_build_tft_meta_light_schema_and_lightweight()
    with tempfile.TemporaryDirectory() as td:
        test_copy_tft_meta_light_json_writes_and_validates(pathlib.Path(td))
    test_build_main_wiring_and_fresh_dist_artifact()
    test_contract_doc_documents_meta_light()
    with tempfile.TemporaryDirectory() as td:
        test_sync_update_hub_reapplies_ssot_after_hub_write(pathlib.Path(td))
    with tempfile.TemporaryDirectory() as td:
        test_sync_write_without_update_hub_reapplies_once(pathlib.Path(td))
    print("260a ok")


if __name__ == "__main__":
    main()
