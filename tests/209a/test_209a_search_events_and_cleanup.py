#!/usr/bin/env python3
"""209-A 회귀 테스트 — search_events 경로 규명 · 옛 NEXA 생성기 폐기 가드 · 기준선 테스트 정합.

    python3 -m pytest tests/209a/ -v

검증 범위
  1) search_events 경로 정적 계약 —
       · chrome.js `sendSearchEvent` 는 사용자 제출 액션(Enter keydown · form submit · 제출 버튼 클릭 ·
         추천/인기/교정 칩 클릭 · 검색 결과 클릭)과 공개 훅(`NEXA_ANALYTICS.submitSearch`)에서만 불린다.
       · 211-A: 호출 '개수' 고정 단언을 폐기하고 — 입력 중(input/keyup) 미호출 불변식 + 허용 분기 분류로
         완화했다(#368 칩·결과 클릭 4곳+, 210-B 공개 훅 5곳+ 확장과 충돌하지 않는다).
       · 정적 사이트에는 `[data-search-submit]`·submit 버튼이 없다(클릭 분기는 현재 사문 코드).
       · 클라이언트 payload 키(browser_id·query·results·lang·game_slug)와 라우트 스키마가 맞는다.
  2) Node 22 런타임 하네스 — `/api/events/search` 에 chrome.js 가 보내는 모양 그대로 POST →
     202 · stored:true · recordSearchEvent 입력 확인(browser_id → session_id 대체 · is_test passthrough ·
     results:-1 허용 · 화이트리스트 Origin ACAO).
  3) 옛 NEXA 생성기 폐기 가드 — nexa_mark·make_og·make_brand_assets·make_share_assets·make_game_covers 는
     `--allow-legacy-nexa` 없이 실행하면 exit 1 + DEPRECATED + make_tierq_logo.py 안내. import 는 그대로 가능.
  4) 기준선 드리프트 정합(079 · 070f · 114a) — 빌드된 dist 기준 세 스크립트 테스트가 rc 0 으로 통과.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app"
SRC = APP / "src"
LIB = SRC / "lib"
SEARCH_TS = SRC / "app" / "api" / "events" / "search" / "route.ts"
SEARCH_LIB_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
CHROME_JS = ROOT / "site" / "static" / "js" / "chrome.js"
SEARCH_JS = ROOT / "site" / "static" / "js" / "search.js"
DIST = ROOT / "dist"
NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")

LEGACY_GENERATORS = (
    "nexa_mark.py",
    "make_og.py",
    "make_brand_assets.py",
    "make_share_assets.py",
    "make_game_covers.py",
)
ALLOWED_ORIGINS = [
    "https://goldmir-95.github.io",
    "https://goldmir-95-github-io.vercel.app",
    "http://localhost:3000",
    "https://tierq.pages.dev",
    "https://tierq-api.vercel.app",
]


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if not cand:
            continue
        try:
            ver = subprocess.run([cand, "-p", "process.versions.node"], capture_output=True, text=True, timeout=10)
            if ver.returncode == 0 and int(ver.stdout.strip().split(".")[0]) >= 22:
                return cand
        except Exception:
            continue
    return None


# ============================================================================ 1. 정적 계약
class SearchEventsPathContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chrome = read(CHROME_JS)
        cls.search = read(SEARCH_JS)
        cls.route = read(SEARCH_TS)

    def test_chrome_sendSearchEvent_payload_matches_route_schema(self):
        body = self.chrome.split("function sendSearchEvent(term)", 1)[1].split("\n    }", 1)[0]
        self.assertIn("browser_id: browserId()", body)
        self.assertIn('postEvent("search"', body)
        self.assertIn("query: query", body)
        self.assertIn("results: results >= 0 ? results : -1", body)
        self.assertIn("lang: langOf()", body)
        self.assertIn("game_slug: gameSlug()", body)
        # 라우트는 session_id 가 없으면 browser_id 를 session_id 로 받는다.
        self.assertIn("const sessionCandidate = body.session_id !== undefined ? body.session_id : body.browser_id;", self.route)
        self.assertIn("if (typeof sessionCandidate !== \"string\" || !UUID_PATTERN.test(sessionCandidate))", self.route)
        self.assertIn("const isTest = body.is_test === true;", self.route)

    def test_sendSearchEvent_only_called_from_user_submit_actions(self):
        """211-A: 호출 '개수'(3곳) 고정 대신 허용 분기 불변식을 검증한다.

        #368(칩·결과 클릭=4곳+) · 210-B(공개 훅 submitSearch=5곳+)가 같은 파일을 확장해도 깨지지 않는 대신,
          (1) 입력 중(input/keyup) 핸들러에서는 절대 부르지 않는다
          (2) 호출은 허용된 사용자 제출 액션 분기(제출 버튼·칩·결과 클릭·Enter·form submit)와 공개 훅에서만 한다
        를 지킨다.
        """
        # 주석을 지운 코드만으로 호출 줄을 판별한다(줄 번호·오프셋은 원문 기준 유지).
        clean = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), self.chrome, flags=re.S)
        orig_lines = self.chrome.splitlines()
        clean_lines = clean.splitlines()
        self.assertEqual(len(orig_lines), len(clean_lines))
        offsets, pos = [], 0
        for line in orig_lines:
            offsets.append(pos)
            pos += len(line) + 1
        call_sites = []
        for i, (raw_line, code_line) in enumerate(zip(orig_lines, clean_lines)):
            code = code_line.strip()
            if "sendSearchEvent(" in code and "function sendSearchEvent" not in code and not code.startswith("//"):
                call_sites.append((offsets[i], raw_line.strip()))
        # 최소 3곳(제출 버튼·Enter·form submit)은 반드시 있어야 한다.
        self.assertGreaterEqual(len(call_sites), 3, call_sites)

        def block(start: str, ends: tuple[str, ...]):
            s = self.chrome.find(start)
            if s < 0:
                return None
            e = len(self.chrome)
            for end in ends:
                p = self.chrome.find(end, s + len(start))
                if p >= 0:
                    e = min(e, p)
            return s, e

        click_block = block('on(document, "click"', ('on(document, "input"', 'on(document, "keydown"'))
        input_block = block('on(document, "input"', ('on(document, "keydown"',))
        keydown_block = block('on(document, "keydown"', ('document.addEventListener("submit"',))
        submit_block = block('document.addEventListener("submit"', ("/* 제출 버튼 클릭은",))
        for name, blk in (("click", click_block), ("input", input_block), ("keydown", keydown_block), ("submit", submit_block)):
            self.assertIsNotNone(blk, name)

        # (1) 입력 중 불변식 — input 핸들러는 로컬 trackSearch 만 부른다.
        input_handler = self.chrome[input_block[0]:input_block[1]]
        self.assertIn("trackSearch(", input_handler)
        self.assertNotIn("sendSearchEvent", input_handler)
        # keyup 리스너가 생기더라도 그 안에서는 부르지 않는다.
        for m in re.finditer(r'(?:on\(\s*document\s*,\s*"keyup"|addEventListener\(\s*"keyup")', self.chrome):
            end = len(self.chrome)
            for marker in ('on(document, "', 'document.addEventListener("'):
                p = self.chrome.find(marker, m.end())
                if p >= 0:
                    end = min(end, p)
            self.assertNotIn("sendSearchEvent(", self.chrome[m.start():end])

        # (2) 허용 분기 분류 — 허용 밖에서 부르면 실패.
        allowed: set[str] = set()
        unknown = []
        for off, code in call_sites:
            if click_block[0] <= off < click_block[1]:
                seg = self.chrome[click_block[0]:off]
                anchors = {
                    "submit_click": seg.rfind("data-search-submit"),
                    "chip_click": seg.rfind("data-search-chip"),
                    "result_click": seg.rfind('"a.quick-result"'),
                }
                action, at = max(anchors.items(), key=lambda kv: kv[1])
                if at < 0:
                    unknown.append((code, "click"))
                else:
                    allowed.add(action)
            elif keydown_block[0] <= off < keydown_block[1]:
                seg = self.chrome[keydown_block[0]:off]
                if 'event.key !== "Enter"' in seg or "event.key !== 'Enter'" in seg:
                    allowed.add("enter_keydown")
                else:
                    unknown.append((code, "keydown"))
            elif submit_block[0] <= off < submit_block[1]:
                seg = self.chrome[submit_block[0]:off]
                if "formSearchInput(event.target)" in seg and "sendSearchEvent(input.value" in code:
                    allowed.add("form_submit")
                else:
                    unknown.append((code, "submit"))
            elif "submitSearch" in code:
                allowed.add("public_hook")
            else:
                unknown.append((code, "outside"))
        self.assertEqual(unknown, [], f"허용 밖 분기에서 sendSearchEvent 호출: {unknown}")
        self.assertTrue({"submit_click", "enter_keydown", "form_submit"} <= allowed, allowed)
        # 칩 클릭 분기가 구현돼 있으면 그 분기에서도 호출해야 한다(있는데 빠지면 누락).
        if "var chipBtn = closest(" in self.chrome[click_block[0]:click_block[1]]:
            self.assertIn("chip_click", allowed)
        # form submit 리스너 세부 계약(기존 유지).
        submit_block_text = self.chrome[submit_block[0]:submit_block[1]]
        self.assertIn("formSearchInput(event.target)", submit_block_text)
        self.assertIn("sendSearchEvent(input.value", submit_block_text)

    def test_result_click_branch_records_search_select(self):
        """결과 클릭 분기는 search_select 를 기록한다.

        209-A 시점에는 이 분기에 sendSearchEvent 가 없었으나, 210-B 부터는 결과 클릭도
        허용된 사용자 제출 액션으로 search 이벤트를 1회 보낼 수 있다(입력 중 호출은 금지).
        """
        branch = self.chrome.split('var result = closest(node, "a.quick-result", document.body);', 1)[1].split("return;", 1)[0]
        self.assertIn('record("search_select"', branch)
        if "sendSearchEvent" in branch:
            self.assertIn("sendSearchEvent(input.value", branch)

    def test_no_submit_button_exists_in_static_site(self):
        # chrome.js 의 click 제출 분기는 [data-search-submit]·submit 버튼을 찾지만 실제 마크업은 없다.
        hits = []
        for base in ("site/templates", "site/extra", "scripts/build.py", "dist"):
            p = ROOT / base
            if p.is_file():
                if "data-search-submit" in read(p):
                    hits.append(base)
            elif p.is_dir():
                for f in p.rglob("*"):
                    if f.is_file() and f.suffix in (".html", ".py", ".js") and f.name != "chrome.js" and "data-search-submit" in f.read_text(encoding="utf-8", errors="ignore"):
                        hits.append(str(f.relative_to(ROOT)))
                        if len(hits) > 5:
                            break
        self.assertEqual(hits, [], hits)

    def test_search_js_navigates_on_enter_and_on_result_click_without_api_call(self):
        # search.js 는 Enter 에서 preventDefault 후 결과 페이지로 이동만 한다(이벤트 전송 없음).
        self.assertIn('event.key === "Enter"', self.search)
        enter_block = self.search.split('} else if (event.key === "Enter") {', 1)[1].split("} else if (event.key === \"Escape\")", 1)[0]
        self.assertIn("window.location.href = current[active].url;", enter_block)
        self.assertNotIn("sendSearchEvent", self.search)
        self.assertNotIn("/api/events", self.search)
        # 결과 클릭은 최근 검색어 저장만.
        click_block = self.search.split('list.addEventListener("click"', 1)[1].split("if (chips)", 1)[0]
        self.assertIn("saveRecent(input.value.trim());", click_block)
        self.assertNotIn("sendSearchEvent", click_block)


# ============================================================================ 2. Node 런타임 하네스
NEXT_SERVER_STUB = """export class NextResponse {
  status: number;
  body: unknown;
  headers: Headers;
  constructor(body: unknown, init?: { status?: number; headers?: Record<string, string> | Headers }) {
    this.body = body;
    this.status = init?.status ?? 200;
    this.headers = new Headers(init?.headers ?? {});
  }
  static json(body: unknown, init?: { status?: number; headers?: Record<string, string> }) {
    return new NextResponse(body, init);
  }
  async json() { return this.body; }
}
"""

ANALYTICS_STUB = """export const searchCalls: Array<Record<string, unknown>> = [];
export async function recordPageView(_input: Record<string, unknown>) {
  return { stored: true, storage: "supabase", error_code: null };
}
export async function recordSearchEvent(input: Record<string, unknown>) {
  searchCalls.push(input);
  return { stored: true, storage: "supabase", error_code: null };
}
export function resetCalls() { searchCalls.length = 0; }
"""

ROUTE_HARNESS = r"""
import * as sr from "./search-route.ts";
import { searchCalls, resetCalls } from "./analytics-stub.ts";

let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
const UUID = "11111111-2222-4333-8444-555555555555";
function req(body, origin) {
  const headers = { "content-type": "application/json" };
  if (origin) headers.origin = origin;
  return new Request("https://nexa.test/api/events/search", {
    method: "POST", headers, body: typeof body === "string" ? body : JSON.stringify(body),
  });
}

// 1) chrome.js 가 실제로 보내는 모양 그대로 (browser_id 만 있음 · is_test 없음)
resetCalls();
let r = await sr.POST(req({ browser_id: UUID, query: "루시안", results: 2, lang: "ko", game_slug: "hub" }, "https://goldmir-95.github.io"));
let j = await r.json();
ok("chrome payload → 202 stored true", r.status === 202 && j.ok === true && j.stored === true && j.storage === "supabase", j);
ok("browser_id → session_id 대입", searchCalls.length === 1 && searchCalls[0].session_id === UUID, searchCalls);
ok("query_norm 보존", searchCalls[0].query_norm === "루시안" && searchCalls[0].results === 2, searchCalls[0]);
ok("is_test 미지정 → false", searchCalls[0].is_test === false, searchCalls[0]);
ok("game_slug hub 보존", searchCalls[0].game_slug === "hub", searchCalls[0]);
ok("허용 Origin ACAO echo", r.headers.get("access-control-allow-origin") === "https://goldmir-95.github.io", r.headers.get("access-control-allow-origin"));

// 2) is_test:true 실측 payload (209-A 라이브 검증과 같은 모양)
resetCalls();
r = await sr.POST(req({ browser_id: UUID, query: "tierq selfcheck", results: 3, lang: "ko", is_test: true, game_slug: "hub" }, "https://goldmir-95.github.io"));
j = await r.json();
ok("is_test true passthrough", r.status === 202 && j.stored === true && searchCalls[0].is_test === true, searchCalls[0]);

// 3) 결과 수 모름(-1)도 허용(202 · CHECK results >= -1)
resetCalls();
r = await sr.POST(req({ browser_id: UUID, query: "ㅅㄱㅌ", results: -1, lang: "ko" }));
j = await r.json();
ok("results -1 accepted", r.status === 202 && j.stored === true && searchCalls[0].results === -1, { status: r.status, j });

// 4) browser_id/session_id 없으면 저장하지 않고 202 skipped
resetCalls();
r = await sr.POST(req({ query: "루시안", results: 2, lang: "ko" }));
j = await r.json();
ok("missing id → 202 skipped", r.status === 202 && j.stored === false && j.storage === "skipped" && searchCalls.length === 0, j);

// 5) 화이트리스트 5곳 모두 202 + ACAO (TIERQ 전환 Origin 포함)
for (const origin of __ALLOWED__) {
  resetCalls();
  r = await sr.POST(req({ browser_id: UUID, query: "루시안", results: 2, lang: "ko" }, origin));
  ok("allowed origin POST " + origin, r.status === 202 && r.headers.get("access-control-allow-origin") === origin, r.status);
}

// 6) 비허용 Origin 은 저장은 되지만 ACAO 없음
resetCalls();
r = await sr.POST(req({ browser_id: UUID, query: "루시안", results: 2, lang: "ko" }, "https://evil.example.com"));
ok("disallowed origin no ACAO", r.status === 202 && !r.headers.has("access-control-allow-origin"), r.status);

console.log(JSON.stringify({ suite: "209a_search_events", checks, failures }));
process.exit(failures === 0 ? 0 : 1);
"""


@unittest.skipIf(find_node() is None, "Node 22+ 가 없어 런타임 하네스를 건너뜁니다")
class SearchEventsRouteNodeHarnessTests(unittest.TestCase):
    def test_search_route_runtime_contract(self):
        node = find_node()
        assert node is not None
        with tempfile.TemporaryDirectory(prefix="209a-search-") as td:
            tmp = pathlib.Path(td)
            sr = read(SEARCH_TS)
            sr = sr.replace('from "next/server"', 'from "./next-server-stub.ts"')
            sr = sr.replace('from "@/lib/analytics"', 'from "./analytics-stub.ts"')
            sr = sr.replace('from "@/lib/search"', 'from "./search.ts"')
            sr = sr.replace('from "@/lib/types"', 'from "./types.ts"')
            for spec in ("next/server", "@/lib/analytics", "@/lib/search", "@/lib/types"):
                self.assertNotIn(f'"{spec}"', sr, f"치환 안 된 import {spec}")
            (tmp / "search-route.ts").write_text(sr, encoding="utf-8")
            (tmp / "next-server-stub.ts").write_text(NEXT_SERVER_STUB, encoding="utf-8")
            (tmp / "analytics-stub.ts").write_text(ANALYTICS_STUB, encoding="utf-8")
            (tmp / "search.ts").write_text(read(SEARCH_LIB_TS).replace('from "./types"', 'from "./types.ts"'), encoding="utf-8")
            (tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
            (tmp / "harness.mjs").write_text(ROUTE_HARNESS.replace("__ALLOWED__", json.dumps(ALLOWED_ORIGINS)), encoding="utf-8")
            proc = subprocess.run(
                [node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                capture_output=True, text=True, cwd=str(tmp), timeout=120,
            )
            out = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, out[-4000:])
            summary = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(summary["failures"], 0, out[-4000:])
            self.assertGreaterEqual(summary["checks"], 15)


# ============================================================================ 3. 옛 NEXA 생성기 가드
class LegacyNexaGeneratorGuardTests(unittest.TestCase):
    def test_all_legacy_generators_guarded_and_point_to_tierq(self):
        for name in LEGACY_GENERATORS:
            src = read(ROOT / "scripts" / name)
            self.assertIn("legacy_nexa_guard(", src, name)
            self.assertIn("DEPRECATED", src, name)
            self.assertIn("make_tierq_logo.py", src, name)
            self.assertIn("--allow-legacy-nexa", src, name)
        self.assertTrue((ROOT / "scripts" / "legacy_nexa_guard.py").is_file())
        self.assertTrue((ROOT / "tests" / "208b" / "make_tierq_logo.py").is_file())

    def test_running_without_flag_exits_1_with_guidance(self):
        for name in LEGACY_GENERATORS:
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / name)],
                capture_output=True, text=True, timeout=120, cwd=str(ROOT),
            )
            out = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 1, f"{name}: {out[-800:]}")
            self.assertIn("DEPRECATED", out, name)
            self.assertIn("make_tierq_logo.py", out, name)
            self.assertIn("--allow-legacy-nexa", out, name)

    def test_import_still_works_for_shared_helpers(self):
        code = (
            "import sys; sys.path.insert(0, 'scripts'); "
            "import nexa_mark, make_og; "
            "assert callable(nexa_mark.draw_mark) and callable(make_og.main); print('OK')"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK", proc.stdout)

    def test_guard_helper_flag_contract(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import legacy_nexa_guard as g  # noqa: E402
        finally:
            sys.path.pop(0)
        self.assertTrue(g.legacy_nexa_guard("x.py", ["--allow-legacy-nexa"]))
        with self.assertRaises(SystemExit) as cm:
            g.legacy_nexa_guard("x.py", [])
        self.assertEqual(cm.exception.code, 1)


# ============================================================================ 4. 기준선 테스트 정합
@unittest.skipUnless((DIST / "ko" / "index.html").is_file(), "dist 빌드가 필요합니다(build.py --clean 후 실행)")
class BaselineDriftAlignmentTests(unittest.TestCase):
    def _run(self, rel: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(ROOT / rel)], capture_output=True, text=True, timeout=300, cwd=str(ROOT))

    def test_079_ux_polish_passes(self):
        proc = self._run("tests/079/test_ux_polish_079.py")
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-3000:])
        self.assertIn("0 failed", out)

    def test_070f_seo_freshness_passes(self):
        proc = self._run("tests/070f/test_seo_freshness_070f.py")
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-3000:])
        self.assertIn("all pass", out)

    def test_114a_followup_fixes_passes(self):
        proc = self._run("tests/114a/test_114a_followup_fixes.py")
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-3000:])
        self.assertIn("0 failed", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
