#!/usr/bin/env python3
"""277-A: 무쿠키 성장 이벤트 계측 모듈(tierq-277a-events.js) · 162 HTML SEO 유입 감사(audit_seo_growth.py) 검증.

    python3 -m pytest tests/277a -q
    python3 tests/277a/test_277a_events_and_seo.py
    TZ=UTC python3 scripts/build.py --clean && python3 scripts/audit_seo_growth.py --json

검증 범위
  A. tierq-277a-events.js 정적 규칙 — 쿠키 API 0 · 서드파티 호스트 0 · `fetch(` 리터럴 0(113-A 네트워크 스냅샷 불변)
     · localStorage 키가 nexa:* 네임스페이스를 건드리지 않음 · 파일 크기 상한
  B. JS 실행 검증(런타임: node 우선, 없으면 quickjs, 둘 다 없으면 skip)
     1) 허용 이벤트 8종 · 직접 호출 track() · 미설정 시 네트워크 호출 0 · localStorage 카운트 집계
     2) PII 키/값 제거 · 쿠키 읽기/쓰기 0
     3) 엔드포인트 설정 시 sendBeacon 페이로드 스키마 · 잘못된/빈 엔드포인트 미전송 · sendBeacon 실패 시 POST keepalive 폴백
     4) 프라이빗 모드(localStorage 가 throw)에서도 무에러 · 메모리 카운트 동작
     5) 클릭 위임(data-tq-event/data-tq-prop JSON·축약형) · 미허용 이벤트 무시 · data-tq-skip · 외부 링크 자동 outbound_click
  C. audit_seo_growth.py — --json 스키마 · 현재 dist 기준선 핵심 집계 · --markdown · --out
  D. 합성 fixture dist 로 결함 검출력 검증(누락·옛 호스트·중복·h1 이상·sitemap 문제·리다이렉트 등)
  E. nexa-shared-data.js sha256 불변 · 문서(docs/277a-growth-events-and-seo-audit.md) 근거 커버리지
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS_PATH = ROOT / "site" / "static" / "js" / "tierq-277a-events.js"
SCRIPT = ROOT / "scripts" / "audit_seo_growth.py"
DIST = ROOT / "dist"
DOC = ROOT / "docs" / "277a-growth-events-and-seo-audit.md"
SHARED = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
NEXA_SHARED_SHA = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"

ORIGIN = "https://tierq.pages.dev"
ALLOWED_EVENTS = [
    "quick_copy",
    "share_click",
    "coupon_copy",
    "team_code_copy",
    "summoner_search",
    "calc_use",
    "outbound_click",
    "tab_switch",
]


# =========================================================================== #
# A. JS 정적 규칙
# =========================================================================== #
def test_events_js_file_static_rules():
    assert JS_PATH.is_file(), JS_PATH
    src = JS_PATH.read_text(encoding="utf-8")
    assert len(src.encode("utf-8")) < 20_000, "모듈이 너무 큼(경량 원칙)"
    # 쿠키 API 0
    assert "document.cookie" not in src and ".cookie" not in src
    # 서드파티 트래커/호스트 0
    for banned in ("googletagmanager", "google-analytics", "gtag(", "facebook.net", "doubleclick", "hotjar", "clarity.ms"):
        assert banned not in src.lower(), banned
    # 113-A 네트워크 호출 스냅샷(16콜/9파일) 불변 — 리터럴 `fetch(` 금지
    assert not re.search(r"\bfetch\s*\(", src), "리터럴 fetch( 호출은 113-A 스냅샷을 깬다"
    # 113-A localStorage 키 리터럴(nexa:* 등) 스냅샷 불변
    assert not re.search(r"[\"'](?:nexa:|gmeta:)", src)
    # 허용 이벤트 8종이 파일에 모두 있다
    for ev in ALLOWED_EVENTS:
        assert f'"{ev}"' in src, ev
    # 문서의 공개 계약 문자열
    for needle in ("window.TIERQ_TRACK", "TIERQ_TRACK_ENDPOINT", "data-tq-event", "data-tq-prop", "data-tq-skip",
                   "sendBeacon", "tierq:events:v1", "quick_copy", "outbound_click"):
        assert needle in src, needle


# =========================================================================== #
# B. JS 실행 하네스 (node → quickjs → skip)
# =========================================================================== #
JS_PRELUDE = r"""
var __SCEN = __SCENARIO_JSON__;
var __T = { beacons: [], fetchCalls: 0, lastFetch: null, cookieReads: 0, cookieWrites: 0, listeners: [] };
function __def(obj, key, val) {
  try { delete obj[key]; } catch (e0) {}
  try { Object.defineProperty(obj, key, { value: val, configurable: true, writable: true }); }
  catch (e) { try { obj[key] = val; } catch (e2) {} }
}
var window = globalThis;
__def(window, "TIERQ_TRACK_ENDPOINT", __SCEN.endpoint || "");
var __store = {};
var __lsOk = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
  setItem: function (k, v) { __store[k] = String(v); },
  removeItem: function (k) { delete __store[k]; }
};
var __lsThrow = {
  getItem: function () { throw new Error("SecurityError: storage disabled"); },
  setItem: function () { throw new Error("QuotaExceededError"); },
  removeItem: function () { throw new Error("SecurityError"); }
};
__def(window, "localStorage", __SCEN.storage === "throw" ? __lsThrow : __lsOk);
var __nav = {
  sendBeacon: function (url, data) {
    var text = (typeof data === "string") ? data
      : (data && data.parts && data.parts.length ? String(data.parts[0]) : (data && typeof data.text === "function" ? String(data.text()) : String(data)));
    __T.beacons.push({ url: String(url), data: text, type: (data && data.type) || "" });
    return __SCEN.beaconOk !== false;
  }
};
__def(window, "navigator", __nav);
__def(window, "fetch", function (url, opts) {
  __T.fetchCalls++;
  __T.lastFetch = { url: String(url), opts: opts || null, hasHeaders: !!(opts && opts.headers) };
  return { catch: function () {} };
});
__def(window, "Blob", function (parts, opts) {
  this.parts = parts;
  this.type = (opts && opts.type) || "";
  this.text = function () { return String((parts && parts[0]) || ""); };
});
var __doc = {
  documentElement: { lang: __SCEN.lang || "ko", getAttribute: function (n) { return n === "lang" ? (__SCEN.lang || "ko") : null; } },
  addEventListener: function (type, fn, cap) { __T.listeners.push({ type: type, fn: fn, cap: cap }); }
};
Object.defineProperty(__doc, "cookie", {
  configurable: true,
  get: function () { __T.cookieReads++; return ""; },
  set: function () { __T.cookieWrites++; }
});
__def(window, "document", __doc);
__def(window, "location", {
  pathname: __SCEN.pathname || "/ko/guides/lol-aram-mayhem-augment-guide/",
  hostname: "tierq.pages.dev",
  host: "tierq.pages.dev",
  href: "https://tierq.pages.dev" + (__SCEN.pathname || "/ko/guides/lol-aram-mayhem-augment-guide/")
});
function __mkEl(attrs, parent, tag) {
  return {
    tagName: tag || "BUTTON",
    parentNode: parent || null,
    getAttribute: function (n) { return Object.prototype.hasOwnProperty.call(attrs, n) ? attrs[n] : null; }
  };
}
function __parse(v) { try { return JSON.parse(v); } catch (e) { return null; } }
"""

JS_EPILOGUE = r"""
var __OUT = JSON.stringify(__RESULT);
if (typeof console !== "undefined" && console && console.log) { console.log(__OUT); }
__OUT;
"""


def _run_js(scenario_js: str, scen: dict | None = None):
    """모듈을 새 전역에서 실행하고 시나리오 결과(dict)를 돌려준다.

    node 가 있으면 node(CI), 없으면 quickjs(로컬 개발 환경)로 실제 실행한다.
    """
    src = JS_PATH.read_text(encoding="utf-8")
    prelude = JS_PRELUDE.replace("__SCENARIO_JSON__", json.dumps(scen or {}))
    body = (
        "var __RESULT;\n"
        "try {\n"
        "  var __r = (function () {\n" + scenario_js + "\n  })();\n"
        "  __RESULT = { ok: true, out: __r };\n"
        "} catch (e) { __RESULT = { ok: false, error: String((e && e.stack) || e) }; }\n"
    )
    program = prelude + "\n" + src + "\n" + body + JS_EPILOGUE

    node = shutil.which("node")
    if node:
        proc = subprocess.run([node, "-"], input=program, capture_output=True, text=True, timeout=40)
        assert proc.returncode == 0, f"node 실패 rc={proc.returncode}\n{proc.stderr[-2000:]}"
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        return json.loads(lines[-1])

    try:
        import quickjs  # type: ignore
    except ImportError:
        pytest.skip("node 없음 · quickjs 없음 — JS 실행 검증 skip")
    ctx = quickjs.Context()
    try:
        ctx.set_time_limit(20)
    except Exception:  # noqa: BLE001
        pass
    res = ctx.eval(program)
    return json.loads(res)


def _js_runtime_available() -> bool:
    if shutil.which("node"):
        return True
    try:
        import quickjs  # type: ignore  # noqa: F401
        return True
    except ImportError:
        return False


def test_events_js_core_api_and_zero_network_when_unset():
    out = _run_js(
        r"""
        var T = window.TIERQ_TRACK;
        var r = {};
        r.hasApi = !!(T && typeof T.track === "function" && typeof T.snapshot === "function");
        r.version = T.version;
        r.events = T.events.slice();
        r.trackOk = T.track("quick_copy", { game: "lol", surface: "hub", tier: "S", count: 3, flag: true, nested: { a: 1 }, "bad-key": 1 });
        r.trackBad = T.track("signup", { game: "lol" });
        r.trackBadType = T.track(123, {});
        r.trackShare = T.track("share_click", { surface: "dock" });
        r.snap = T.snapshot();
        r.beacons = __T.beacons.length;
        r.fetchCalls = __T.fetchCalls;
        r.stored = __parse(__store["tierq:events:v1"]);
        r.clean = T.sanitizeProps({
          email: "a@b.com", phone: "010-1234-5678", summoner: "Faker#KR1", user_name: "u", query: "secret",
          code: "ABC123", memo: "mail me a@b.com", url: "https://evil.example/x", token: "tok", ip: "1.2.3.4",
          note: "hello", game: "genshin", surface: "code_card", tier: "S", n: 5, bool: false, weird: null
        });
        r.cleanPiiValue = T.sanitizeProps({ game: "lol", surface: "010-1234-5678" });
        r.cookieReads = __T.cookieReads;
        r.cookieWrites = __T.cookieWrites;
        r.listeners = __T.listeners.length;
        r.listenType = __T.listeners[0] && __T.listeners[0].type;
        r.listenCapture = __T.listeners[0] && __T.listeners[0].cap;
        r.isAllowed = [T.isAllowedEvent("calc_use"), T.isAllowedEvent("nope"), T.isAllowedEvent(" Quick_Copy ")];
        r.reset = T.reset();
        r.snapAfterReset = T.snapshot();
        return r;
        """,
        {},
    )
    assert out["ok"], out
    r = out["out"]
    assert r["hasApi"] is True
    assert r["version"] == "277a"
    assert r["events"] == ALLOWED_EVENTS
    assert r["trackOk"] is True and r["trackBad"] is False and r["trackBadType"] is False and r["trackShare"] is True
    assert r["snap"]["counts"] == {"quick_copy": 1, "share_click": 1}
    assert r["snap"]["total"] == 2
    # 미설정 엔드포인트 → 외부 네트워크 호출 0
    assert r["beacons"] == 0 and r["fetchCalls"] == 0
    assert r["stored"]["counts"] == {"quick_copy": 1, "share_click": 1}
    # PII 키·값·자유 텍스트·객체 제거
    assert r["clean"] == {"game": "genshin", "surface": "code_card", "tier": "S", "n": 5, "bool": False}
    # 값에 전화번호 패턴이 있으면 그 키만 버린다
    assert r["cleanPiiValue"] == {"game": "lol"}
    # 쿠키 0
    assert r["cookieReads"] == 0 and r["cookieWrites"] == 0
    # 클릭 위임 리스너 1개
    assert r["listeners"] == 1 and r["listenType"] == "click" and r["listenCapture"] is True
    assert r["isAllowed"] == [True, False, True]
    assert r["reset"] is True and r["snapAfterReset"]["total"] == 0 and r["snapAfterReset"]["counts"] == {}


def test_events_js_endpoint_beacon_payload_and_fetch_fallback():
    out = _run_js(
        r"""
        var T = window.TIERQ_TRACK;
        var r = {};
        r.endpoint = window.TIERQ_TRACK_ENDPOINT;
        r.track1 = T.track("calc_use", { game: "genshin", surface: "calculator", count: 10, title: "secret", email: "x@y.com" });
        r.beacons1 = __T.beacons.length;
        var b = __T.beacons[0] || {};
        r.beaconUrl = b.url;
        r.beaconType = b.type;
        r.beaconData = b.data;
        r.payload = __parse(b.data);
        r.rawHasAt = (b.data || "").indexOf("@") !== -1;
        window.TIERQ_TRACK_ENDPOINT = "javascript:alert(1)";
        r.trackBadEndpoint = T.track("share_click", { surface: "dock" });
        r.beaconsAfterBad = __T.beacons.length;
        window.TIERQ_TRACK_ENDPOINT = "";
        r.trackEmptyEndpoint = T.track("share_click", { surface: "dock" });
        r.beaconsAfterEmpty = __T.beacons.length;
        window.TIERQ_TRACK_ENDPOINT = "https://tierq.pages.dev/api/events/growth";
        window.navigator.sendBeacon = function () { return false; };
        r.trackFallback = T.track("team_code_copy", { game: "tft", surface: "team_code" });
        r.fetchCalls = __T.fetchCalls;
        r.lastFetch = __T.lastFetch;
        r.snap = T.snapshot();
        r.cookieReads = __T.cookieReads;
        return r;
        """,
        {"endpoint": "https://tierq.pages.dev/api/events/growth"},
    )
    assert out["ok"], out
    r = out["out"]
    assert r["track1"] is True and r["beacons1"] == 1
    assert r["beaconUrl"] == "https://tierq.pages.dev/api/events/growth"
    assert r["beaconType"] == "text/plain;charset=UTF-8"
    p = r["payload"]
    assert p["v"] == 1 and p["e"] == "calc_use"
    assert p["p"] == {"game": "genshin", "surface": "calculator", "count": 10}
    assert p["path"] == "/ko/guides/lol-aram-mayhem-augment-guide/"
    assert p["lang"] == "ko" and isinstance(p["ts"], (int, float))
    assert set(p.keys()) == {"v", "e", "p", "path", "lang", "ts"}
    assert r["rawHasAt"] is False
    # 잘못된 스킴·빈 엔드포인트는 네트워크 0(이벤트 자체는 로컬 카운트)
    assert r["trackBadEndpoint"] is True and r["beaconsAfterBad"] == 1
    assert r["trackEmptyEndpoint"] is True and r["beaconsAfterEmpty"] == 1
    # sendBeacon 실패 → POST keepalive 폴백
    assert r["trackFallback"] is True and r["fetchCalls"] == 1
    lf = r["lastFetch"]
    assert lf["url"] == "https://tierq.pages.dev/api/events/growth"
    o = lf["opts"]
    assert o["method"] == "POST" and o["keepalive"] is True and o["credentials"] == "omit"
    assert o["headers"]["Content-Type"] == "application/json" and lf["hasHeaders"] is True
    fb = json.loads(o["body"])
    assert fb["e"] == "team_code_copy" and fb["p"] == {"game": "tft", "surface": "team_code"}
    assert r["snap"]["counts"] == {"calc_use": 1, "share_click": 2, "team_code_copy": 1}
    assert r["cookieReads"] == 0


def test_events_js_private_mode_storage_no_throw():
    out = _run_js(
        r"""
        var T = window.TIERQ_TRACK;
        var r = {};
        r.track1 = T.track("quick_copy", { game: "lol" });
        r.track2 = T.track("quick_copy", { game: "lol" });
        r.track3 = T.track("summoner_search", { game: "lol", result: "found" });
        r.snap = T.snapshot();
        r.reset = T.reset();
        r.snapReset = T.snapshot();
        return r;
        """,
        {"storage": "throw"},
    )
    assert out["ok"], out
    r = out["out"]
    assert r["track1"] is True and r["track2"] is True and r["track3"] is True
    assert r["snap"]["counts"] == {"quick_copy": 2, "summoner_search": 1}
    assert r["snap"]["total"] == 3
    assert r["reset"] is True and r["snapReset"]["total"] == 0


def test_events_js_click_delegation_and_outbound():
    out = _run_js(
        r"""
        var T = window.TIERQ_TRACK;
        var r = {};
        var listener = __T.listeners[0];
        r.hasListener = !!(listener && typeof listener.fn === "function");
        var fn = listener.fn;
        var btn = __mkEl({ "data-tq-event": "coupon_copy", "data-tq-prop": "{\"game\":\"genshin\",\"surface\":\"code_card\"}" }, __mkEl({}, null, "DIV"), "BUTTON");
        var icon = __mkEl({}, btn, "SPAN");
        fn({ target: icon });
        var btn2 = __mkEl({ "data-tq-event": "share_click", "data-tq-prop": "game=starrail;surface=rail" }, null, "BUTTON");
        fn({ target: btn2 });
        var btn3 = __mkEl({ "data-tq-event": "evil_event", "data-tq-prop": "game=lol" }, null, "BUTTON");
        fn({ target: btn3 });
        var skipWrap = __mkEl({ "data-tq-skip": "" }, null, "DIV");
        var btn4 = __mkEl({ "data-tq-event": "quick_copy" }, skipWrap, "BUTTON");
        fn({ target: btn4 });
        var a = __mkEl({ href: "https://www.youtube.com/watch?v=abc123&x=1" }, null, "A");
        var span = __mkEl({}, a, "SPAN");
        fn({ target: span });
        var a2 = __mkEl({ href: "https://tierq.pages.dev/lol/" }, null, "A");
        fn({ target: a2 });
        var a3 = __mkEl({ href: "https://x.com/intent/post", "data-tq-event": "share_click", "data-tq-prop": "surface=share_x" }, null, "A");
        fn({ target: a3 });
        r.snap = T.snapshot();
        r.beacons = __T.beacons.map(function (b) { return __parse(b.data); });
        r.raw = __T.beacons.map(function (b) { return b.data; });
        r.cookieReads = __T.cookieReads;
        return r;
        """,
        {"endpoint": "https://tierq.pages.dev/api/events/growth"},
    )
    assert out["ok"], out
    r = out["out"]
    assert r["hasListener"] is True
    assert r["snap"]["counts"] == {"coupon_copy": 1, "share_click": 2, "outbound_click": 1}
    assert r["snap"]["total"] == 4
    ps = [b["p"] for b in r["beacons"]]
    assert ps[0] == {"game": "genshin", "surface": "code_card"}
    assert ps[1] == {"game": "starrail", "surface": "rail"}
    assert ps[2] == {"host": "www.youtube.com", "surface": "link"}
    assert ps[3] == {"surface": "share_x"}
    # 외부 링크 URL 경로·쿼리는 전송하지 않는다
    assert "watch" not in r["raw"][2] and "abc123" not in r["raw"][2]
    assert r["cookieReads"] == 0


# =========================================================================== #
# C. audit_seo_growth.py — CLI · JSON 스키마 · 현재 dist 기준선
# =========================================================================== #
def _run_audit(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_audit_cli_json_schema_and_baseline():
    assert DIST.is_dir(), "dist/ 없음 — python3 scripts/build.py --clean 먼저"
    proc = _run_audit("--json")
    assert proc.returncode == 0, proc.stderr[-2000:]
    rep = json.loads(proc.stdout)

    # --- 스키마 ---
    for key in ("tool", "tool_version", "schema_version", "site_origin", "thresholds", "scanned",
                "summary", "sitemap", "hreflang", "checks", "priority_targets", "clean_checks"):
        assert key in rep, key
    assert rep["tool"] == "audit_seo_growth"
    assert rep["tool_version"] == "277a"
    assert rep["schema_version"] == 1
    assert rep["site_origin"] == ORIGIN
    for key in ("html_files", "audited_pages", "indexable_pages", "noindex_pages", "ko_only_pages", "excluded"):
        assert key in rep["scanned"], key
    for key in ("errors", "warnings", "infos", "error_checks", "warning_checks", "pages_with_findings", "clean_checks", "status"):
        assert key in rep["summary"], key
    for cid, c in rep["checks"].items():
        assert set(("severity", "title", "unit", "count", "pages")) <= set(c.keys()), cid
        assert c["severity"] in ("error", "warning", "info"), cid
        assert c["count"] == len(c["pages"]), cid
    for pt in rep["priority_targets"]:
        for key in ("rank", "id", "title", "severity", "pages_affected", "score", "expected_impact", "minimal_fix_files"):
            assert key in pt, key

    # --- 2027-01-02 기준선 (origin/source 15350dbf · TZ=UTC build --clean) ---
    sc = rep["scanned"]
    assert sc["html_files"] == 162
    assert sc["audited_pages"] == 161
    assert sc["indexable_pages"] == 156
    assert sc["noindex_pages"] == 5
    assert sc["ko_only_pages"] == 32
    assert sc["excluded"] == [{"path": "/googlee88fcb860325bbc7.html", "reason": "google_site_verification"}]

    s = rep["summary"]
    assert s["errors"] == 0 and s["error_checks"] == 0, "치명 결함 0 기준선"
    assert s["status"] == "pass"
    assert s["warnings"] == 4 and s["warning_checks"] == 1  # 278-A·279-A 통합 후 기준선
    assert s["infos"] == 57

    # --- sitemap ---
    sm = rep["sitemap"]
    assert sm["exists"] is True and sm["urls"] == 156
    assert sm["duplicates"] == [] and sm["missing_indexable"] == []
    assert sm["noindex_entries"] == [] and sm["redirect_entries"] == []
    assert sm["ghost_entries"] == [] and sm["old_host_entries"] == [] and sm["hreflang_mismatch"] == []
    assert sm["parse_errors"] == []

    # --- 핵심 집계 ---
    c = rep["checks"]
    expect = {
        "description_too_long": 0,
        "description_truncated": 0,
        "title_too_short": 0,
        "description_too_short": 4,
        "title_too_long": 0,
        "multilingual_gap": 32,
        "description_duplicate_with_noindex": 8,
        "canonical_noindex_delegates": 5,
        "hreflang_external_cluster": 5,
        "noindex_page": 5,
        "root_hreflang_portal": 1,
        "excluded_verification_file": 1,
    }
    for cid, n in expect.items():
        assert c[cid]["count"] == n, f"{cid}={c[cid]['count']} != {n}"
    zeros = ("title_missing", "title_duplicate", "description_missing", "description_duplicate",
             "canonical_missing", "canonical_old_host", "canonical_mismatch",
             "og_title_missing", "og_description_missing", "og_image_missing", "og_old_host", "og_url_mismatch",
             "hreflang_missing", "hreflang_old_host", "hreflang_target_missing", "hreflang_lang_mismatch",
             "hreflang_not_reciprocal", "h1_missing", "h1_multiple", "orphan_page",
             "sitemap_missing_indexable", "sitemap_noindex_entry", "sitemap_redirect_entry",
             "sitemap_ghost_entry", "sitemap_duplicate_entry", "sitemap_old_host", "sitemap_hreflang_mismatch")
    for cid in zeros:
        assert c[cid]["count"] == 0, f"{cid} 는 0이어야 한다: {c[cid]['pages'][:5]}"
    assert "hreflang_not_reciprocal" in rep["clean_checks"] and "sitemap_missing_indexable" in rep["clean_checks"]
    assert len(rep["clean_checks"]) == 31
    # 루트 hreflang 포털은 240-A·241-A 유지 결정 예외(info)로 기록
    assert c["root_hreflang_portal"]["pages"] == ["/"]
    assert rep["hreflang"]["root_portal_exception"] is True and rep["hreflang"]["ok"] is True

    # 우선순위 TOP 10: 4번째 줄까지 실제 결함 항목 · 1순위는 설명 과다 길이
    top = rep["priority_targets"]
    assert len(top) >= 8
    assert [t["rank"] for t in top[:8]] == list(range(1, 9))
    assert top[0]["id"] == "multilingual_gap" and top[0]["pages_affected"] == 32
    assert top[1]["id"] == "description_duplicate_with_noindex" and top[1]["pages_affected"] == 8
    assert top[2]["id"] == "description_too_short" and top[2]["pages_affected"] == 4
    assert {t["id"] for t in top[:5]} == {"multilingual_gap", "description_duplicate_with_noindex", "description_too_short", "canonical_noindex_delegates", "hreflang_external_cluster"}


def test_audit_markdown_output():
    proc = _run_audit("--markdown")
    assert proc.returncode == 0, proc.stderr[-1000:]
    md = proc.stdout
    assert "## 277-A SEO 성장 감사 결과" in md
    assert "| 순위 | 결함 ID | 영향 페이지 | 기대 유입·클릭 효과 | 최소 수정 파일 |" in md
    assert "`description_too_long`" in md and "`description_truncated`" in md
    assert "errors 0" in md and "warnings 4" in md
    assert "### 전체 검사 집계" in md
    # 우선순위 표는 최대 10행
    rows = re.findall(r"^\| \d+ \| `", md, re.M)
    assert len(rows) == 8


def test_audit_out_file(tmp_path):
    out_path = tmp_path / "sub" / "report.json"
    proc = _run_audit("--json", "--out", str(out_path))
    assert proc.returncode == 0, proc.stderr[-1000:]
    rep = json.loads(out_path.read_text(encoding="utf-8"))
    assert rep["tool"] == "audit_seo_growth" and rep["summary"]["errors"] == 0
    # 사람용 기본 출력에도 요약이 나온다
    txt = _run_audit()
    assert txt.returncode == 0 and "277-A SEO 성장 감사" in txt.stdout and "통과(0건) 검사" in txt.stdout


# =========================================================================== #
# D. 합성 fixture 로 결함 검출력 검증
# =========================================================================== #
def _page(title=None, desc=None, canonical=None, og=True, hreflang=None, h1=1, robots=None,
          refresh=False, lang="ko", links=()):
    head = [f'<html lang="{lang}">', "<head>", '<meta charset="utf-8">']
    if title is not None:
        head.append(f"<title>{title}</title>")
    if desc is not None:
        head.append(f'<meta name="description" content="{desc}">')
    if robots:
        head.append(f'<meta name="robots" content="{robots}">')
    if refresh:
        head.append('<meta http-equiv="refresh" content="0; url=/">')
    if canonical is not None:
        head.append(f'<link rel="canonical" href="{canonical}">')
    if hreflang:
        for lg, url in hreflang.items():
            head.append(f'<link rel="alternate" hreflang="{lg}" href="{url}">')
    if og:
        head.append('<meta property="og:title" content="OG 제목">')
        head.append('<meta property="og:description" content="OG 설명">')
        head.append(f'<meta property="og:image" content="{ORIGIN}/assets/img/og-default.png">')
        if canonical:
            head.append(f'<meta property="og:url" content="{canonical}">')
    head.append("</head><body>")
    hs = "".join(f"<h1>제목 {i}</h1>" for i in range(h1))
    nav = "".join(f'<a href="{h}">링크</a>' for h in links)
    return "<!DOCTYPE html>" + "".join(head) + hs + nav + "<p>본문</p></body></html>"


def _good_desc(tag: str) -> str:
    return (
        f"{tag} 합성 검사 페이지의 검색 스니펫 설명입니다. 표시 폭 기준을 넘기면서도 과하지 않게 "
        f"문장부호로 끝나도록 작성했습니다. 끝."
    )


DUP_TITLE = "중복 제목 검사용 페이지 — 게임 가이드"
DUP_DESC = _good_desc("중복")


def _title(tag: str) -> str:
    return f"합성 검사용 제목 — 게임 공략 {tag}"


def _write_fixture_dist(base: Path) -> None:
    h = lambda rel: f"{ORIGIN}{rel}"  # noqa: E731
    specs = {
        # rel: (page kwargs, sitemap 제외 여부)
        "/": dict(title=_title("홈"), desc=_good_desc("홈"), canonical=h("/"),
                  hreflang={"ko": h("/"), "x-default": h("/")},
                  links=("/dup1/", "/dup2/", "/bad/", "/short/", "/long/", "/trunc/", "/noindex/", "/redir/")),
        "/dup1/": dict(title=DUP_TITLE, desc=DUP_DESC, canonical=h("/dup1/"),
                       hreflang={"ko": h("/dup1/"), "en": h("/dup2/"), "x-default": h("/dup1/")}, links=("/",)),
        "/dup2/": dict(title=DUP_TITLE, desc=DUP_DESC, canonical=h("/dup2/"),
                       hreflang={"ko": h("/dup2/"), "x-default": h("/dup2/")}),
        "/bad/": dict(title=None, desc=None, canonical="https://goldmir-95.github.io/bad/", og=False, h1=2, hreflang=None),
        "/short/": dict(title="짧음 · TIERQ", desc="짧은 설명.", canonical=h("/short/"),
                        hreflang={"ko": h("/short/"), "en": h("/missing-en/"), "x-default": h("/short/")}),
        "/long/": dict(title="아주 긴 제목 " * 12, desc="긴 설명 " * 40 + "끝.", canonical=h("/long/"),
                       hreflang={"ko": h("/long/"), "x-default": h("/long/")}, lang="en"),
        "/trunc/": dict(title=_title("잘린설명"), desc="This description is cut in the middle of a word and does not end with any punctuation at all so the audit should notice it",
                        canonical=h("/trunc/"), hreflang={"ko": h("/trunc/"), "x-default": h("/trunc/")}),
        "/noindex/": dict(title=_title("노인덱스"), desc=_good_desc("노인덱스"), canonical=h("/noindex/"),
                          robots="noindex,follow", hreflang={"ko": h("/noindex/"), "x-default": h("/noindex/")}),
        "/redir/": dict(title=_title("리다이렉트"), desc=_good_desc("리다이렉트"), canonical=h("/redir/"), refresh=True,
                        hreflang={"ko": h("/redir/"), "x-default": h("/redir/")}),
        "/orphan/": dict(title=_title("고아"), desc=_good_desc("고아"), canonical=h("/orphan/"),
                         hreflang={"ko": h("/orphan/"), "x-default": h("/orphan/")}),
        "/hidden/": dict(title=_title("숨김"), desc=_good_desc("숨김"), canonical=h("/en/"), robots="noindex,follow",
                         hreflang={"ko": h("/ko/"), "x-default": h("/en/")}),
    }
    for rel, kw in specs.items():
        file_rel = "index.html" if rel == "/" else rel.strip("/") + "/index.html"
        p = base / file_rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(_page(**kw), encoding="utf-8")
    (base / "googleabc123.html").write_text("<html><body>google-site-verification</body></html>", encoding="utf-8")

    def url(loc, alts=None):
        alt = "".join(f'<xhtml:link rel="alternate" hreflang="{k}" href="{v}"/>' for k, v in (alts or {}).items())
        return f"<url><loc>{loc}</loc>{alt}</url>"

    sitemap_entries = [
        url(h("/"), None),  # HTML 에는 hreflang 이 있지만 sitemap 에는 없음 → mismatch
        url(h("/")),        # 중복 loc
        url(h("/dup1/"), specs["/dup1/"]["hreflang"]),
        url(h("/dup2/"), specs["/dup2/"]["hreflang"]),
        url(h("/bad/"), {}),
        url(h("/short/"), specs["/short/"]["hreflang"]),
        url(h("/long/"), specs["/long/"]["hreflang"]),
        url(h("/trunc/"), specs["/trunc/"]["hreflang"]),
        url(h("/noindex/"), specs["/noindex/"]["hreflang"]),
        url(h("/redir/"), specs["/redir/"]["hreflang"]),
        url(h("/ghost/")),
        url("https://goldmir-95.github.io/old/"),
    ]
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(sitemap_entries)
        + "\n</urlset>\n"
    )
    (base / "sitemap.xml").write_text(sitemap, encoding="utf-8")


def test_audit_detects_synthetic_defects(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    _write_fixture_dist(dist)
    proc = _run_audit("--dist", str(dist), "--json", "--site-origin", ORIGIN)
    assert proc.returncode == 1, "치명 결함이 있으면 종료 코드 1"
    rep = json.loads(proc.stdout)
    c = rep["checks"]
    sc = rep["scanned"]

    assert sc["html_files"] == 12 and sc["audited_pages"] == 11
    assert sc["excluded"] == [{"path": "/googleabc123.html", "reason": "google_site_verification"}]
    assert sc["noindex_pages"] == 2  # /noindex/, /hidden/
    assert rep["summary"]["status"] == "fail" and rep["summary"]["errors"] > 0

    # T. title
    assert c["title_missing"]["pages"] == ["/bad/"]
    assert sorted(c["title_duplicate"]["pages"]) == ["/dup1/", "/dup2/"]
    assert c["title_too_short"]["pages"] == ["/short/"]
    assert c["title_too_long"]["pages"] == ["/long/"]

    # D. description
    assert c["description_missing"]["pages"] == ["/bad/"]
    assert sorted(c["description_duplicate"]["pages"]) == ["/dup1/", "/dup2/"]
    assert c["description_too_short"]["pages"] == ["/short/"]
    assert c["description_too_long"]["pages"] == ["/long/"]
    assert c["description_truncated"]["pages"] == ["/trunc/"]

    # C. canonical
    assert c["canonical_missing"]["count"] == 0
    assert c["canonical_old_host"]["pages"] == ["/bad/"]
    assert c["canonical_mismatch"]["pages"] == ["/bad/"]
    assert c["canonical_noindex_delegates"]["pages"] == ["/hidden/"]

    # G. OG
    assert c["og_title_missing"]["pages"] == ["/bad/"]
    assert c["og_description_missing"]["pages"] == ["/bad/"]
    assert c["og_image_missing"]["pages"] == ["/bad/"]
    assert c["og_old_host"]["count"] == 0 and c["og_url_mismatch"]["count"] == 0

    # H. hreflang
    assert sorted(c["hreflang_target_missing"]["pages"]) == ["/hidden/", "/short/"]
    assert c["hreflang_lang_mismatch"]["pages"] == ["/long/"]
    assert c["hreflang_not_reciprocal"]["pages"] == ["/dup1/"]
    assert c["hreflang_missing"]["pages"] == ["/bad/"]
    assert c["hreflang_external_cluster"]["pages"] == ["/hidden/"]
    assert "hreflang_not_reciprocal" not in rep["clean_checks"]

    # S. sitemap
    sm = rep["sitemap"]
    assert sm["ghost_entries"] == [f"{ORIGIN}/ghost/"]
    assert sm["old_host_entries"] == ["https://goldmir-95.github.io/old/"]
    assert sm["noindex_entries"] == ["/noindex/"]
    assert sm["redirect_entries"] == ["/redir/"]
    assert sm["duplicates"] == [f"{ORIGIN}/"]
    assert sm["missing_indexable"] == ["/orphan/"]
    # sitemap 중복 loc 는 한 번만 검사한다
    assert sm["hreflang_mismatch"] == ["/"]

    # L. h1
    assert c["h1_multiple"]["pages"] == ["/bad/"]
    assert c["h1_missing"]["count"] == 0

    # X. orphan(색인 가능 + 내부 링크 0) — /orphan/ 만 링크가 없다
    assert c["orphan_page"]["pages"] == ["/orphan/"]
    assert c["noindex_page"]["pages"] == ["/hidden/", "/noindex/"]
    assert c["multilingual_gap"]["count"] > 0


# =========================================================================== #
# E. 불변 확인 · 문서 커버리지
# =========================================================================== #
def test_nexa_shared_data_sha256_unchanged():
    assert hashlib.sha256(SHARED.read_bytes()).hexdigest() == NEXA_SHARED_SHA


def test_doc_covers_events_schema_and_top_findings():
    assert DOC.is_file(), DOC
    text = DOC.read_text(encoding="utf-8")
    for needle in (
        "277-A", "origin/source", "15350dbf",
        "tierq-277a-events.js", "audit_seo_growth.py", "tests/277a/test_277a_events_and_seo.py",
        # §1 이벤트 계약
        "window.TIERQ_TRACK", "TIERQ_TRACK_ENDPOINT", "quick_copy", "share_click", "coupon_copy",
        "team_code_copy", "summoner_search", "calc_use", "outbound_click", "tab_switch",
        "data-tq-event", "data-tq-prop", "sendBeacon", "keepalive", "tierq:events:v1",
        "Vercel", "Supabase", "growth_events", "PII", "쿠키",
        # §2 감사 실측
        "162", "156", "29", "44", "32", "93",
        "description_truncated", "description_too_long", "multilingual_gap",
        "goldmir-95.github.io", "x-default", "sitemap",
        "TOP 10", "최소 수정",
    ):
        assert needle in text, f"문서에 근거 누락: {needle}"


def main() -> None:
    test_events_js_file_static_rules()
    if _js_runtime_available():
        test_events_js_core_api_and_zero_network_when_unset()
        test_events_js_endpoint_beacon_payload_and_fetch_fallback()
        test_events_js_private_mode_storage_no_throw()
        test_events_js_click_delegation_and_outbound()
    else:
        print("JS 런타임(node·quickjs) 없음 — JS 실행 검증 skip")
    if DIST.is_dir():
        test_audit_cli_json_schema_and_baseline()
        test_audit_markdown_output()
    else:
        print("dist/ 없음 — audit CLI 검증 skip (python3 scripts/build.py --clean 먼저)")
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        test_audit_detects_synthetic_defects(Path(td))
    test_nexa_shared_data_sha256_unchanged()
    test_doc_covers_events_schema_and_top_findings()
    print("277a ok")


if __name__ == "__main__":
    main()
