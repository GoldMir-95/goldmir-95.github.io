#!/usr/bin/env python3
"""168-A [P0] Next.js API 공통 레이트 리밋 · 보안/캐시 헤더 — 정적 계약 + Node 런타임 실측.

    python3 -m pytest tests/168a/test_168a_api_guards.py -q

검증 층
  1) 정적 계약 — `nextjs-app/src/lib/rate-limit.ts` · `cache-headers.ts` 와 4개 라우트 배선.
     · 정책 표(events_search·reports·tips_read·tips_write·lfg_read·lfg_write·lfg_join) · window 60초
     · 보안 헤더 2종 필수값 · ETag/Cache-Control · 라우트별 enforceRateLimit 호출 · 429 + Retry-After
     · 라우트 export 규칙(HTTP 메서드 + runtime/dynamic 만) · 149-A 의 기존 계약 문자열 보존
  2) Node 런타임(Node ≥22 --experimental-strip-types, 없으면 skip) — 슬라이딩 윈도우 동작,
     IP/브라우저 해시 키(원문 IP 미노출), 429 헤더/본문, ETag·304·헤더 병합.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app"
SRC = APP / "src"
LIB = SRC / "lib"
API = SRC / "app" / "api"
DOC = ROOT / "docs" / "168a-api-ratelimit-cluster-manifest.md"

RATE_LIMIT_TS = LIB / "rate-limit.ts"
CACHE_HEADERS_TS = LIB / "cache-headers.ts"
SEARCH_ROUTE = API / "events" / "search" / "route.ts"
REPORTS_ROUTE = API / "reports" / "route.ts"
TIPS_ROUTE = API / "tips" / "route.ts"
LFG_ROUTE = API / "lfg" / "route.ts"

EXPECTED_POLICIES = {
    "events_search", "reports", "tips_read", "tips_write",
    "lfg_read", "lfg_write", "lfg_join",
}


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def _find_node() -> str | None:
    found = shutil.which("node")
    if found:
        return found
    for candidate in (pathlib.Path("/workspace/tools/node/bin/node"), pathlib.Path("/usr/local/bin/node")):
        if candidate.is_file():
            return str(candidate)
    return None


NODE_BIN = _find_node()

DRIVER = r"""
const [RL, CH] = process.argv.slice(2);
const rl = await import(RL);
const ch = await import(CH);
const checks = [];
function check(name, ok, detail) { checks.push({ name, ok: !!ok, detail: ok ? '' : String(detail === undefined ? '' : detail) }); }
function eq(name, got, want) { check(name, JSON.stringify(got) === JSON.stringify(want), 'got=' + JSON.stringify(got) + ' want=' + JSON.stringify(want)); }
const HEX64 = /^[0-9a-f]{64}$/;

// ---------- 정책 표
eq('policy names', Object.keys(rl.RATE_LIMIT_POLICIES).sort(), ['events_search','lfg_join','lfg_read','lfg_write','reports','tips_read','tips_write']);
let polOk = true;
for (const [name, p] of Object.entries(rl.RATE_LIMIT_POLICIES)) {
  if (p.bucket !== name || !(p.limit > 0) || p.windowSec !== 60) polOk = false;
}
check('policy shape bucket/limit/window60', polOk);
check('MAX_TRACKED_KEYS 5000', rl.MAX_TRACKED_KEYS === 5000);

// ---------- 해시 · IP 정규화
check('sha256Hex hex64', HEX64.test(rl.sha256Hex('a')) && rl.sha256Hex('a') === rl.sha256Hex('a'));
check('hash domain separated', rl.hashRateLimitIdentity('x', 'a') !== rl.hashRateLimitIdentity('x', 'b'));
eq('ipv4 normalize', rl.normalizeClientIp(' 203.0.113.7 '), '203.0.113.7');
eq('ipv6 bracket port', rl.normalizeClientIp('[::1]:443'), '::1');
eq('ipv4 port', rl.normalizeClientIp('1.2.3.4:8080'), '1.2.3.4');
eq('zone id', rl.normalizeClientIp('fe80::1%eth0'), 'fe80::1');
eq('bad ip', rl.normalizeClientIp('999.1.1.1'), null);
eq('not ip', rl.normalizeClientIp('hello'), null);

// ---------- 신원 파생 (원문 IP 미노출)
function req(headers) { return new Request('https://x.test/api/tips?game=tft', { headers }); }
const ipOnly = rl.deriveClientIdentity(req({ 'x-forwarded-for': '203.0.113.7, 10.0.0.1', 'user-agent': 'ua-1' }));
eq('ip_ua kind', ipOnly.kind, 'ip_ua');
check('ip_ua key hex64', HEX64.test(ipOnly.key));
check('ip_ua key hides raw ip', !ipOnly.key.includes('203.0.113.7') && !JSON.stringify(ipOnly).includes('203.0.113'));
check('ip_ua ipHash hex64', HEX64.test(ipOnly.ipHash));
const withBrowser = rl.deriveClientIdentity(req({ 'x-forwarded-for': '203.0.113.7', 'user-agent': 'ua-1', 'x-nexa-browser-id': 'AbCdEf-1234' }));
eq('browser kind', withBrowser.kind, 'browser');
check('browser hash hex64', HEX64.test(withBrowser.browserHash));
check('browser key differs from ip key', withBrowser.key !== ipOnly.key);
const anon = rl.deriveClientIdentity(req({ 'user-agent': 'ua-only' }));
eq('anon kind', anon.kind, 'anon');
check('anon key hex64', HEX64.test(anon.key));
const badBrowser = rl.deriveClientIdentity(req({ 'x-nexa-browser-id': 'x', 'x-real-ip': '198.51.100.5' }));
eq('short browser id ignored → ip_ua', badBrowser.kind, 'ip_ua');

// ---------- 슬라이딩 윈도우
const lim = rl.createSlidingWindowLimiter({ limit: 3, windowSec: 60 });
const c1 = lim.consume('k', 1000);
const c2 = lim.consume('k', 2000);
const c3 = lim.consume('k', 3000);
check('consume 1 allowed remaining 2', c1.allowed && c1.remaining === 2 && c1.total === 1);
check('consume 2 allowed remaining 1', c2.allowed && c2.remaining === 1);
check('consume 3 allowed remaining 0', c3.allowed && c3.remaining === 0 && c3.total === 3);
const c4 = lim.consume('k', 4000);
check('consume 4 blocked', c4.allowed === false && c4.remaining === 0 && c4.total === 3);
eq('blocked retryAfterSec 57', c4.retryAfterSec, 57);
check('blocked resetAfterSec 57', c4.resetAfterSec === 57);
const afterWindow = lim.consume('k', 1000 + 60000 + 1);
check('window slide frees slot', afterWindow.allowed && afterWindow.total === 3 && afterWindow.remaining === 0);

const slide = rl.createSlidingWindowLimiter({ limit: 2, windowSec: 60 });
slide.consume('s', 0);
slide.consume('s', 30000);
check('slide blocked at 45000', slide.consume('s', 45000).allowed === false);
check('slide allowed at 60001', slide.consume('s', 60001).allowed === true);
const chk = slide.check('s', 60001);
check('check reports blocked with total 2', chk.allowed === false && chk.total === 2);
const chkLim = rl.createSlidingWindowLimiter({ limit: 5, windowSec: 60 });
chkLim.check('x', 0); chkLim.check('x', 0); chkLim.check('x', 0);
check('check does not record', chkLim.check('x', 0).total === 0 && chkLim.size() === 0);

const evict = rl.createSlidingWindowLimiter({ limit: 5, windowSec: 60, maxKeys: 2 });
evict.record('a', 1);
evict.record('b', 2);
evict.record('c', 3);
check('maxKeys evicts oldest', evict.size() === 2 && evict.check('a', 4).total === 0 && evict.check('c', 4).total === 1);

// ---------- enforceRateLimit
const r2 = req({ 'x-real-ip': '198.51.100.9', 'user-agent': 'ua-9' });
const lim2 = rl.createSlidingWindowLimiter({ limit: 2, windowSec: 60 });
const o1 = rl.enforceRateLimit(r2, 'reports', { nowMs: 1000, limiter: lim2 });
const o2 = rl.enforceRateLimit(r2, 'reports', { nowMs: 2000, limiter: lim2 });
const o3 = rl.enforceRateLimit(r2, 'reports', { nowMs: 3000, limiter: lim2 });
check('enforce allowed 1/2', o1.allowed && o2.allowed && o1.body === null);
check('enforce allowed has no Retry-After', !('Retry-After' in o1.headers));
check('enforce allowed has X-RateLimit', o1.headers['X-RateLimit-Limit'] === '2' && o1.headers['X-RateLimit-Remaining'] === '1');
check('enforce blocked 3', o3.allowed === false && o3.body && o3.body.error === 'rate_limited' && o3.body.code === 'rate_limited');
check('enforce blocked retry_after_s positive', o3.body.retry_after_s > 0 && o3.decision.retryAfterSec === o3.body.retry_after_s);
eq('enforce blocked Retry-After header', o3.headers['Retry-After'], String(o3.body.retry_after_s));
check('enforce blocked remaining 0', o3.headers['X-RateLimit-Remaining'] === '0');
check('policy reported', o3.policy.limit === 20 && o3.policyName === 'reports' && o3.policy.bucket === 'reports');

const before = rl.getRateLimiter('tips_write');
const b2 = rl.getRateLimiter('tips_write');
check('getRateLimiter cached', before === b2);
rl.enforceRateLimit(r2, 'tips_write', { nowMs: 5000 });
check('default limiter consumed', before.size() === 1);
rl.resetRateLimitersForTests();
check('reset clears default limiters', rl.getRateLimiter('tips_write') !== before);

// ---------- cache-headers
eq('nosniff', ch.SECURITY_HEADERS['X-Content-Type-Options'], 'nosniff');
eq('referrer policy', ch.SECURITY_HEADERS['Referrer-Policy'], 'strict-origin-when-cross-origin');
check('frame deny', ch.SECURITY_HEADERS['X-Frame-Options'] === 'DENY');
check('no-store const', ch.NO_STORE_CACHE_CONTROL === 'no-store' && ch.NO_STORE_HEADERS['Cache-Control'] === 'no-store');
const wrapped = ch.withSecurityHeaders({ 'Cache-Control': 'no-store' });
check('withSecurityHeaders keeps caller + adds security', wrapped['Cache-Control'] === 'no-store' && wrapped['X-Content-Type-Options'] === 'nosniff' && wrapped['Referrer-Policy'] === 'strict-origin-when-cross-origin');
const override = ch.withSecurityHeaders({ 'x-content-type-options': 'custom' });
const keys = Object.keys(override).filter((k) => k.toLowerCase() === 'x-content-type-options');
check('case-insensitive override single key', keys.length === 1 && override[keys[0]] === 'custom');
eq('merge order later wins', ch.mergeHeaderRecords({ A: '1', B: '1' }, { b: '2' }), { A: '1', B: '2' });

eq('cache-control default', ch.buildCacheControl(), 'public, max-age=0');
eq('cache-control full', ch.buildCacheControl({ maxAge: 60, sMaxAge: 300, staleWhileRevalidate: 30, immutable: true }),
  'public, max-age=60, s-maxage=300, stale-while-revalidate=30, immutable');
eq('cache-control private clamp', ch.buildCacheControl({ visibility: 'private', maxAge: -5 }), 'private, max-age=0');

const e1 = ch.computeEtag('{"a":1}');
const e2 = ch.computeEtag('{"a":1}');
const e3 = ch.computeEtag('{"a":2}');
check('etag quoted 27 chars', e1.startsWith('"') && e1.endsWith('"') && e1.length === 29);
check('etag deterministic', e1 === e2);
check('etag differs by payload', e1 !== e3);
eq('normalizeEtag weak', ch.normalizeEtag('W/"abc"'), '"abc"');
check('ifNoneMatch exact', ch.ifNoneMatchMatches(e1, e1));
check('ifNoneMatch weak', ch.ifNoneMatchMatches('W/' + e1, e1));
check('ifNoneMatch list', ch.ifNoneMatchMatches('"zzz", ' + e1, e1));
check('ifNoneMatch star', ch.ifNoneMatchMatches('*', e1));
check('ifNoneMatch mismatch', ch.ifNoneMatchMatches('"zzz"', e1) === false && ch.ifNoneMatchMatches(null, e1) === false);

const cond200 = ch.evaluateConditional({ headers: new Headers() }, '{"ok":true}');
check('conditional 200', cond200.status === 200 && cond200.notModified === false && cond200.headers['ETag'] === cond200.etag);
check('conditional has security headers', cond200.headers['X-Content-Type-Options'] === 'nosniff' && cond200.headers['Cache-Control'] === 'no-store');
const cond304 = ch.evaluateConditional({ headers: new Headers({ 'if-none-match': cond200.etag }) }, '{"ok":true}');
check('conditional 304', cond304.status === 304 && cond304.notModified === true && cond304.headers['ETag'] === cond200.etag);
const condCustom = ch.evaluateConditional({ headers: new Headers() }, 'x', { cacheControl: 'public, max-age=60', extra: { 'X-Extra': '1' } });
check('conditional custom cache + extra', condCustom.headers['Cache-Control'] === 'public, max-age=60' && condCustom.headers['X-Extra'] === '1');
const hdr = ch.apiHeaders({ etag: e1 });
check('apiHeaders default no-store + etag', hdr['Cache-Control'] === 'no-store' && hdr['ETag'] === e1 && hdr['Referrer-Policy'] === 'strict-origin-when-cross-origin');

console.log('RESULT:' + JSON.stringify(checks));
"""


class ApiLibStaticContractTests(unittest.TestCase):
    def test_lib_files_exist(self):
        for path in (RATE_LIMIT_TS, CACHE_HEADERS_TS):
            self.assertTrue(path.is_file(), f"누락: {path.relative_to(ROOT)}")

    def test_rate_limit_exports_and_policies(self):
        text = read(RATE_LIMIT_TS)
        for name in ("RATE_LIMIT_POLICIES", "RateLimitPolicy", "createSlidingWindowLimiter",
                     "enforceRateLimit", "rateLimitHeaders", "rateLimitBody",
                     "deriveClientIdentity", "hashRateLimitIdentity", "getRateLimiter",
                     "resetRateLimitersForTests", "MAX_TRACKED_KEYS"):
            self.assertTrue(name in text, name)
        block = re.search(r"RATE_LIMIT_POLICIES\s*=\s*\{(.*?)\}\s*as const", text, re.S)
        self.assertIsNotNone(block, "RATE_LIMIT_POLICIES 표를 찾지 못했습니다")
        found = re.findall(r"(\w+):\s*\{\s*bucket:\s*\"(\w+)\",\s*limit:\s*(\d+),\s*windowSec:\s*(\d+)\s*\}", block.group(1))
        self.assertEqual({row[0] for row in found}, EXPECTED_POLICIES)
        for key, bucket, limit, window in found:
            self.assertEqual(key, bucket, f"{key} 버킷 이름")
            self.assertGreater(int(limit), 0)
            self.assertEqual(int(window), 60, f"{key} 창은 60초")

    def test_rate_limit_sliding_window_and_retry_after(self):
        text = read(RATE_LIMIT_TS)
        for token in ("Retry-After", "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset",
                      'error: "rate_limited"', 'code: "rate_limited"', "retry_after_s",
                      "createHash(\"sha256\")", "x-forwarded-for", "x-nexa-browser-id",
                      "windowMs", "maxKeys"):
            self.assertIn(token, text, token)
        # 원문 IP·브라우저 ID 를 키에 그대로 쓰지 않는다 — 해시 함수를 거쳐야 한다.
        self.assertIn("hashRateLimitIdentity(ip, \"rate-limit-ip\")", text)
        self.assertIn("hashRateLimitIdentity(browser, \"rate-limit-browser\")", text)
        self.assertNotIn("process.env", text)

    def test_cache_headers_contract(self):
        text = read(CACHE_HEADERS_TS)
        self.assertIn('"X-Content-Type-Options": "nosniff"', text)
        self.assertIn('"Referrer-Policy": "strict-origin-when-cross-origin"', text)
        for name in ("withSecurityHeaders", "mergeHeaderRecords", "buildCacheControl", "computeEtag",
                     "normalizeEtag", "ifNoneMatchMatches", "evaluateConditional", "apiHeaders",
                     "NO_STORE_CACHE_CONTROL"):
            self.assertIn(name, text, name)
        self.assertIn("If-None-Match", text.replace("if-none-match", "If-None-Match").replace("If-None-Match", "If-None-Match"))
        self.assertNotIn("process.env", text)

    def test_new_ts_files_have_no_any_or_ts_ignore(self):
        for path in (RATE_LIMIT_TS, CACHE_HEADERS_TS):
            text = read(path)
            self.assertIsNone(re.search(r":\s*any\b|\bas\s+any\b", text), path.name)
            self.assertNotIn("@ts-ignore", text)
            self.assertNotIn("@ts-expect-error", text)


class ApiRouteWiringTests(unittest.TestCase):
    def _assert_only_http_exports(self, path: pathlib.Path, methods: set[str]) -> None:
        text = read(path)
        exported = re.findall(r"export (?:async )?(?:function|const) (\w+)", text)
        allowed = set(methods) | {"runtime", "dynamic"}
        self.assertEqual(set(exported) - allowed, set(), f"{path.name}: 허용 밖 export {exported}")

    def test_search_route_rate_limit_and_security_headers(self):
        text = read(SEARCH_ROUTE)
        self.assertIn('enforceRateLimit(request, "events_search")', text)
        self.assertIn('fail(429, "rate_limited", limit.headers)', text)
        self.assertIn("withSecurityHeaders(", text)
        self.assertIn('"Cache-Control": "no-store"', text)  # 149-A 계약 보존
        self.assertIn('export const runtime = "nodejs";', text)
        self.assertNotIn("process.env", text)
        self._assert_only_http_exports(SEARCH_ROUTE, {"POST", "GET", "PUT", "DELETE"})

    def test_reports_route_rate_limit(self):
        text = read(REPORTS_ROUTE)
        self.assertIn('enforceRateLimit(request, "reports")', text)
        self.assertIn("rateLimitBody(limit.decision)", text)
        self.assertIn("429", text)
        self.assertIn("withSecurityHeaders(", text)
        self.assertIn('"Cache-Control": "no-store"', text)
        self.assertIn("handleReportsPost", text)
        self._assert_only_http_exports(REPORTS_ROUTE, {"POST", "GET", "PUT", "PATCH", "DELETE"})

    def test_tips_route_rate_limit_read_write(self):
        text = read(TIPS_ROUTE)
        self.assertIn('enforceRateLimit(request, "tips_read")', text)
        self.assertIn('enforceRateLimit(request, "tips_write")', text)
        self.assertIn("rateLimitBody(limit.decision)", text)
        self.assertIn("withSecurityHeaders(", text)
        self.assertIn('"Cache-Control": "no-store"', text)
        self.assertIn("handleTipsCreate", text)
        self.assertIn("handleTipsList", text)
        self._assert_only_http_exports(TIPS_ROUTE, {"GET", "POST", "PUT", "PATCH", "DELETE"})

    def test_lfg_route_rate_limit_read_write_join(self):
        text = read(LFG_ROUTE)
        for policy in ("lfg_read", "lfg_write", "lfg_join"):
            self.assertIn(f'enforceRateLimit(request, "{policy}")', text, policy)
        self.assertIn("rateLimitBody(limit.decision)", text)
        self.assertIn("withSecurityHeaders(", text)
        self.assertIn('"Cache-Control": "no-store"', text)
        for token in ('rpc("lfg_list_visible"', 'rpc("lfg_join_slot"', "validateLfgInput", "429", "409"):
            self.assertIn(token, text, token)  # 144-A 계약 보존
        self._assert_only_http_exports(LFG_ROUTE, {"GET", "POST", "PATCH"})

    def test_all_four_target_routes_exist_and_no_route_is_missing(self):
        for path in (SEARCH_ROUTE, REPORTS_ROUTE, TIPS_ROUTE, LFG_ROUTE):
            self.assertTrue(path.is_file(), f"누락: {path.relative_to(ROOT)}")

    def test_out_of_scope_routes_unmodified_contract(self):
        # 168-A 대상 4개 외 라우트는 건드리지 않는다(미적용 계약 — docs §1.5).
        for rel in ("tips/[id]/helpful/route.ts", "lfg/[id]/report/route.ts", "lfg/[id]/manner/route.ts",
                    "profile/sync/route.ts", "profile/cross-platform/route.ts", "health/route.ts"):
            text = read(API / rel)
            self.assertNotIn("enforceRateLimit(", text, f"대상 밖 라우트에 적용됨: {rel}")


class DocContractTests(unittest.TestCase):
    def test_doc_exists_with_required_sections(self):
        self.assertTrue(DOC.is_file(), "docs/168a-api-ratelimit-cluster-manifest.md 없음")
        text = read(DOC)
        for token in ("RATE_LIMIT_POLICIES", "Retry-After", "X-Content-Type-Options",
                      "Referrer-Policy", "cluster_zero_queries.py", "build_data_manifest.py",
                      "build_data_manifest.write_manifest()", "scripts/build.py",
                      "PII", "74", "missions", "manifest.json", "--check", "미적용"):
            self.assertIn(token, text, token)


@unittest.skipIf(NODE_BIN is None, "Node 가 없어 런타임 실측을 건너뜁니다")
class NodeRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="168a-rl-"))
        cls.tmp = cls.tmp_dir
        shutil.copyfile(RATE_LIMIT_TS, cls.tmp / "rate-limit.ts")
        shutil.copyfile(CACHE_HEADERS_TS, cls.tmp / "cache-headers.ts")
        driver = cls.tmp / "driver.mjs"
        driver.write_text(DRIVER, encoding="utf-8")
        cls.proc = subprocess.run(
            [NODE_BIN, "--experimental-strip-types", "--no-warnings", str(driver),
             str(cls.tmp / "rate-limit.ts"), str(cls.tmp / "cache-headers.ts")],
            capture_output=True, text=True, timeout=120, cwd=str(cls.tmp),
        )
        cls.checks = []
        if cls.proc.returncode == 0:
            line = [ln for ln in cls.proc.stdout.splitlines() if ln.startswith("RESULT:")]
            if line:
                cls.checks = json.loads(line[-1][len("RESULT:"):])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp_dir, ignore_errors=True)

    def test_node_checks_all_pass(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr[-2000:])
        self.assertGreaterEqual(len(self.checks), 50)
        failed = [c for c in self.checks if not c["ok"]]
        self.assertEqual(failed, [], f"실패 체크: {failed[:6]}")

    def test_no_raw_ip_leaks_in_identity(self):
        for name in ("ip_ua key hides raw ip",):
            match = [c for c in self.checks if c["name"] == name]
            self.assertEqual(len(match), 1)
            self.assertTrue(match[0]["ok"], match[0])


if __name__ == "__main__":
    unittest.main()
