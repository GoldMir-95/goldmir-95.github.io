#!/usr/bin/env python3
"""153-A 회귀 테스트 — 통합 회귀 3종 수리 · ANANTA i18n · Auth/매너/웹훅 API · 최종 병합 런북.

    python3 -m pytest tests/153a/ -q

검증 층
  1) ANANTA i18n — data/i18n.json hub.ananta.card·desc 3언어 + 키 수 스냅샷(743) 정합
  2) 회귀 3종 수리 — tests/149a(뮤즈 .tsx 해석·소유권 정합) · tests/113a(#275 SQL 허용 규칙 + localStorage 87 (통합: 147~152-B +2) + i18n 743)
     · tests/122a(pglast 8.9 analytics.sql 4 SelectStmt 정확 검증)
  3) auth-adapter — 151-A supabase-auth.ts verifySupabaseAccessToken 운영 기본 검증기 실배선
  4) /api/lfg/[id]/manner — lfg_manner_vote RPC · 자기 투표 400 · 중복 200 멱등 · 미인증 401 · 저장소 미설정 503
  5) /api/overlay/v1/webhook — HMAC-SHA256 X-Nexa-Signature 상수시간 검증 · ±300초 · event_id 멱등 200/충돌 409
  6) docs/153a-final-merge-runbook.md — close 7건 · #252~#276 25건 · --no-ff 순서 · 검증 명령
  7) Node 22 런타임 하네스(/workspace/tools/node/bin/node 또는 PATH node) — 실동작 스모크(없으면 skip)
"""
from __future__ import annotations

import hashlib
import hmac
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
LIB = APP / "src" / "lib"
API = APP / "src" / "app" / "api"
I18N_PATH = ROOT / "data" / "i18n.json"
RUNBOOK = ROOT / "docs" / "153a-final-merge-runbook.md"
WEBHOOK_SPEC = ROOT / "overlay-app" / "api" / "webhook-delta-spec.json"

AUTH_ADAPTER = LIB / "auth-adapter.ts"
SUPABASE_AUTH = LIB / "supabase-auth.ts"
LFG_MANNER_LIB = LIB / "lfg-manner.ts"
LFG_MANNER_ROUTE = API / "lfg" / "[id]" / "manner" / "route.ts"
WEBHOOK_LIB = LIB / "overlay-webhook.ts"
WEBHOOK_ROUTE = API / "overlay" / "v1" / "webhook" / "route.ts"
MIGRATION_004 = APP / "supabase" / "migrations" / "004_lfg_realtime_and_manner.sql"
TEST_149A = ROOT / "tests" / "149a" / "test_149a_nextjs_backend.py"
TEST_113A = ROOT / "tests" / "113a" / "test_113a_migration_map.py"
TEST_122A = ROOT / "tests" / "122a" / "test_122a_rls_and_5_reports.py"
DOC_113A = ROOT / "docs" / "113a-pr195-196-and-migration-map.md"

NODE_CANDIDATES = [
    "/workspace/tools/node/bin/node",
    shutil.which("node") or "",
    shutil.which("nodejs") or "",
]


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if cand and pathlib.Path(cand).is_file():
            return cand
    return None


NODE_BIN = find_node()


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


# ============================================================================ 1. ANANTA i18n
class AnantaI18nTests(unittest.TestCase):
    def setUp(self):
        self.i18n = json.loads(read(I18N_PATH))
        self.strings = self.i18n["strings"]

    def test_hub_ananta_card_and_desc_in_three_languages(self):
        for key in ("hub.ananta.card", "hub.ananta.desc"):
            self.assertIn(key, self.strings, key)
            for lang in ("ko", "en", "zh-Hant"):
                value = str(self.strings[key].get(lang, "")).strip()
                self.assertTrue(value, f"{key}.{lang} 비어 있음")
        self.assertIn("ANANTA", self.strings["hub.ananta.desc"]["ko"])
        self.assertIn("ANANTA", self.strings["hub.ananta.desc"]["en"])

    def test_ananta_auto_include_condition_i18n_satisfied(self):
        """PR #276 extra_app_contract_missing() 의 i18n 조건: hub.ananta.card 또는 .desc 3언어 키."""
        cond = ("hub.ananta.card" in self.strings) or ("hub.ananta.desc" in self.strings)
        self.assertTrue(cond)
        self.assertEqual(len(self.strings["hub.ananta.card"]), 3)

    def test_i18n_key_count_snapshot_743(self):
        # 153-A: PR #228 741 + hub.ananta.card/desc 2키 = 743. 스냅샷 테스트 3곳이 같은 값을 본다.
        self.assertEqual(len(self.strings), 743)
        for path, token in (
            (ROOT / "tests" / "119a" / "test_119a_data_cms_supabase.py", "len(I18N_STRINGS), 743"),
            (ROOT / "tests" / "120a" / "test_120a_cms_ananta_and_retention.py", "len(I18N_STRINGS), 743"),
            (TEST_113A, "expected_i18n_strings"),
        ):
            self.assertIn(token, read(path), f"{path.name}: i18n 키 수 스냅샷 743 미반영")

    def test_i18n_all_keys_have_three_nonempty_languages(self):
        bad = []
        for key, entry in self.strings.items():
            for lang in ("ko", "en", "zh-Hant"):
                if not str(entry.get(lang, "")).strip():
                    bad.append((key, lang))
        self.assertEqual(bad, [], f"i18n.json 결손: {bad[:10]}")


# ============================================================================ 2. 회귀 3종 수리
class RegressionFixTests(unittest.TestCase):
    def test_149a_muse_owned_consistency_not_absence(self):
        text = read(TEST_149A)
        self.assertIn("def test_muse_owned_paths_consistency", text)
        self.assertNotIn("def test_forbidden_muse_owned_files_absent", text)
        # PR #266 뮤즈 .tsx(./_shell 등) 해석 — .tsx 후보 포함
        self.assertIn('base.with_suffix(".tsx")', text)
        self.assertIn("test_env_example_has_all_18_names_empty", text)
        self.assertIn("test_primary_migration_lives_under_nextjs_app_only", text)
        self.assertIn("004_lfg_realtime_and_manner.sql", text)

    def test_149a_actually_passes(self):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(TEST_149A), "-q"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout[-2500:] + proc.stderr[-1500:])

    def test_113a_sql_allow_rule_and_localstorage_87_and_i18n_743(self):
        text = read(TEST_113A)
        self.assertIn("nextjs-app/supabase/", text)
        self.assertIn("supabase/migrations/", text)
        self.assertIn("analytics_daily_ops.sql", text)
        self.assertIn("005_gamer_identity_cards.sql", text)
        self.assertNotIn("*.sql 파일 4개", text)
        # 156-A/158-A: 113a 의 i18n/localStorage 기준선은 환경 호환(741/743 · 85/87/90)으로 계산된다.
        self.assertIn('computed_migration["i18n_strings"] == expected_i18n_strings', text)
        self.assertIn("len(ls_keys) == expected_localstorage", text)
        self.assertIn('"merged_localstorage_key_literals"', text)
        self.assertIn("expected_merged_localstorage", text)
        # 실제 저장소 SQL 파일: 정본 3 + nextjs-app 허용 접두사만
        sql_files = sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob("*.sql"))
        core = [f for f in sql_files if f.startswith("supabase/") and f.count("/") == 1]
        extra = [f for f in sql_files if f not in core]
        self.assertEqual(core, ["supabase/analytics.sql", "supabase/analytics_reports_5.sql", "supabase/schema.sql"])
        self.assertTrue(all(f.startswith("nextjs-app/supabase/") or f.startswith("supabase/migrations/") for f in extra), extra)
        for required in ("nextjs-app/supabase/analytics_daily_ops.sql",
                         "nextjs-app/supabase/migrations/001_init_production.sql",
                         "nextjs-app/supabase/migrations/003_lfg_and_profiles.sql",
                         "nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql",
                         "nextjs-app/supabase/migrations/005_gamer_identity_cards.sql"):
            self.assertIn(required, extra)
        # 문서 MIGRATION JSON 도 같은 스냅샷
        doc = read(DOC_113A)
        mig_block = doc.split("<!-- 113A-MIGRATION -->", 1)[1]
        mig = json.loads(mig_block.split("```json", 1)[1].split("```", 1)[0])
        self.assertEqual(mig["i18n_strings"], 743)
        self.assertEqual(mig["merged_i18n_strings"], 743)
        self.assertEqual(mig["localstorage_key_literals"], 87)
        self.assertEqual(mig["merged_localstorage_key_literals"], 87)

    def test_122a_pglast_analytics_verified_by_statement_not_literal(self):
        text = read(TEST_122A)
        self.assertNotIn("self.assertEqual(len(pglast.parse_sql(ANALYTICS_SQL)), 3)", text)
        self.assertIn('self.assertEqual(len(analytics_stmts), 4, "analytics.sql = ①②③④ 4개 SELECT")', text)
        self.assertIn("incomplete_browsers", text)
        try:
            import pglast  # type: ignore
        except Exception:
            self.skipTest("pglast 미설치")
        stmts = pglast.parse_sql(read(ROOT / "supabase" / "analytics.sql"))
        self.assertEqual(len(stmts), 4)
        self.assertTrue(all(type(s.stmt).__name__ == "SelectStmt" for s in stmts))

    def test_122a_actually_passes(self):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(TEST_122A), "-q"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout[-2500:] + proc.stderr[-1500:])


# ============================================================================ 3. auth-adapter 실배선 (정적 계약)
class AuthAdapterContractTests(unittest.TestCase):
    def test_default_verifier_wired_to_supabase_auth(self):
        text = read(AUTH_ADAPTER)
        self.assertIn('await import("./supabase-auth")', text)
        self.assertIn("verifySupabaseAccessToken", text)
        self.assertIn("defaultVerifier(env)", text)
        self.assertIn("supabaseJwtVerifier", text)
        self.assertIn("configured ?? (options.verifier === undefined ? defaultVerifier(env) : null)", text)
        # x-nexa-handle 은 !production 블록 안에서만 읽는다(운영 미신뢰 — 기존 격리 유지)
        prod_block = text.split("if (!production) {", 1)[1].split("return noneIdentity", 1)[0]
        self.assertIn("readDevHeader(request)", prod_block)
        self.assertEqual(text.split("if (!production) {", 1)[0].count("readDevHeader(request)"), 1)  # devHeaderPresent 판정만

    def test_supabase_auth_never_trusts_legacy_header(self):
        text = read(SUPABASE_AUTH)
        self.assertIn("LEGACY_HANDLE_HEADER_TRUSTED = false", text)

    def test_env_names_declared_for_new_modules(self):
        env_example = read(APP / ".env.example")
        env_ts = read(LIB / "env.ts")
        for name in ("SUPABASE_JWT_SECRET", "SUPABASE_AUTH_JWKS_URL", "NEXA_OVERLAY_WEBHOOK_SECRET"):
            self.assertIn(f"{name}=\n", env_example, name)
            self.assertIn(f'"{name}"', env_ts, name)
        # src 전체의 환경변수 문자열 리터럴은 .env.example 에 선언돼 있어야 한다(149a 계약)
        declared = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", env_example, re.M))
        literals = set()
        for p in (APP / "src").rglob("*.ts"):
            literals |= set(re.findall(r'"((?:GOOGLE|NEXA|NEXT_PUBLIC|SUPABASE)_[A-Z0-9_]+)"', read(p)))
        self.assertEqual(literals - declared, set())

    def test_no_any_or_ts_ignore_in_new_sources(self):
        for path in (AUTH_ADAPTER, LFG_MANNER_LIB, LFG_MANNER_ROUTE, WEBHOOK_LIB, WEBHOOK_ROUTE):
            text = read(path)
            self.assertIsNone(re.search(r":\s*any\b|\bas\s+any\b", text), f"{path.name}: any")
            self.assertNotIn("@ts-ignore", text)
            self.assertNotIn("@ts-expect-error", text)
            self.assertNotIn('"use client"', text)

    def test_routes_are_thin_wrappers_exporting_only_allowed_names(self):
        for path, handler in ((LFG_MANNER_ROUTE, "handleLfgManner"), (WEBHOOK_ROUTE, "handleOverlayWebhook")):
            text = read(path)
            self.assertIn('export const runtime = "nodejs";', text)
            self.assertIn('export const dynamic = "force-dynamic";', text)
            self.assertRegex(text, r"export async function POST\(")
            self.assertIn(handler, text)
            exported = set(re.findall(r"export (?:async )?(?:function|const) (\w+)", text))
            self.assertEqual(exported - {"POST", "runtime", "dynamic"}, set(), f"{path.name}: {exported}")

    def test_manner_lib_documents_rpc_and_codes(self):
        text = read(LFG_MANNER_LIB)
        for token in ('"lfg_manner_vote"', "p_post_id", "p_voter_handle", "p_target_handle",
                      "self_vote", "duplicate_vote", "storage_not_configured",
                      "getSessionHandle", "unauthorizedBody", "validateHandle"):
            self.assertIn(token, text, token)

    def test_webhook_lib_contract_tokens(self):
        text = read(WEBHOOK_LIB)
        for token in ("createHmac", "timingSafeEqual", "NEXA_OVERLAY_WEBHOOK_SECRET",
                      "x-nexa-signature", "x-nexa-timestamp", "x-nexa-event-id",
                      "TIMESTAMP_TOLERANCE_SEC = 300", "MAX_BODY_BYTES = 65536",
                      "event_id_conflict", "invalid_signature", "stale_timestamp",
                      "event_id_mismatch", "snapshot_required"):
            self.assertIn(token, text, token)
        # 004 SQL 의 RPC 이름과 manner 핸들러 RPC 이름이 같다
        self.assertIn("create or replace function public.lfg_manner_vote(", read(MIGRATION_004))

    def test_webhook_spec_contract_matches_route_constants(self):
        spec = json.loads(read(WEBHOOK_SPEC))
        x = spec["x-nexa"]
        lib = read(WEBHOOK_LIB)
        self.assertEqual(x["transport"]["signature_header"], "X-Nexa-Signature")
        self.assertEqual(x["transport"]["timestamp_header"], "X-Nexa-Timestamp")
        self.assertEqual(x["transport"]["event_id_header"], "X-Nexa-Event-Id")
        self.assertEqual(x["signature"]["secret_env"], "NEXA_OVERLAY_WEBHOOK_SECRET")
        self.assertEqual(x["signature"]["tolerance_sec"], 300)
        self.assertEqual(x["transport"]["max_body_bytes"], 65536)
        for field in ("event_id_conflict", "invalid_signature", "stale_timestamp", "event_id_mismatch"):
            self.assertIn(field, lib)
            self.assertIn(field, json.dumps(x))


# ============================================================================ 4. 런북 문서
class MergeRunbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(RUNBOOK) if RUNBOOK.is_file() else ""

    def test_runbook_exists_and_has_basics(self):
        self.assertTrue(RUNBOOK.is_file(), "docs/153a-final-merge-runbook.md 없음")
        self.assertGreater(len(self.doc), 4000)
        for token in ("7fa6f398", "feat/153a-regressions-ananta-auth-webhooks", "153-A", "source",
                      "Draft", "병합", "운영 배포", "deploy-pages", "승인", "충돌", "theirs"):
            self.assertIn(token, self.doc, token)

    def test_all_25_prs_252_to_276_listed(self):
        for n in range(252, 277):
            self.assertIn(f"#{n}", self.doc, f"PR #{n} 누락")
        self.assertIn("#252~#276", self.doc)

    def test_close_targets_7(self):
        for n in (252, 253, 254, 255, 256, 259, 263):
            self.assertRegex(self.doc, rf"gh pr close {n}\b")
        self.assertIn("close 대상 7건", self.doc)
        self.assertIn("gh pr close", self.doc)

    def test_no_ff_merge_sequence_and_commands(self):
        for token in ("--no-ff", "merge_pr", "integ/", "git merge", "git checkout --theirs",
                      "build.py --clean", "check_build.py", "run_js_tests.py",
                      "pytest tests/153a", "tests/113a", "tests/122a", "tests/149a",
                      "gh pr list", "merge-tree"):
            self.assertIn(token, self.doc, token)
        # 순서: #268 → #266 → #271 … → #276 → #153-A(마지막)
        order = [self.doc.find(f"#{n}") for n in (268, 266, 271, 269, 262, 265, 264, 275, 273, 274, 270, 276)]
        self.assertTrue(all(p >= 0 for p in order))
        seq_block = self.doc.split("### ", 1)[1] if "### " in self.doc else self.doc
        positions = []
        for n in ("268", "266", "271", "269", "262", "265", "264", "275", "273", "274", "270", "276"):
            m = re.search(rf"merge_pr {n}\b", self.doc)
            self.assertIsNotNone(m, f"merge_pr {n} 명령 없음")
            positions.append(m.start())
        self.assertEqual(positions, sorted(positions), "merge_pr 순서가 단계 표와 다르다")
        m153 = re.search(r"merge_pr 153\b", self.doc)
        self.assertIsNotNone(m153, "merge_pr 153 (153-A 마지막) 명령 없음")
        self.assertGreater(m153.start(), max(positions), "153-A 는 마지막에 병합")

    def test_conflict_resolution_and_verification_checklist(self):
        for token in ("tests/113a/test_113a_migration_map.py", "tests/149a/test_149a_nextjs_backend.py",
                      "nextjs-app/src/lib/auth-adapter.ts", "nextjs-app/.env.example",
                      "docs/113a-pr195-196-and-migration-map.md", "data/i18n.json",
                      "nextjs-app/src/lib/supabase-auth.ts", "004_lfg_realtime_and_manner.sql",
                      "webhook-delta-spec.json", "최종 게이트", "롤백"):
            self.assertIn(token, self.doc, token)


# ============================================================================ 5. Node 22 런타임 하네스
DRIVER_TEMPLATE = r"""
import crypto from "node:crypto";
import fs from "node:fs";

const fixture = JSON.parse(fs.readFileSync("./fixture.json", "utf8"));
const adapt = await import("./auth-adapter.ts");
const manner = await import("./lfg-manner.ts");
const webhook = await import("./overlay-webhook.ts");

const checks = [];
function check(name, ok, detail) {
  checks.push({ name, ok: !!ok, detail: ok ? "" : String(detail === undefined ? "" : detail) });
}
function H(map) {
  const lower = {};
  for (const [k, v] of Object.entries(map)) lower[k.toLowerCase()] = v;
  return { headers: { get: (k) => (k.toLowerCase() in lower ? lower[k.toLowerCase()] : null) } };
}
function jsonReq(url, body, headers = {}, method = "POST") {
  const init = { method, headers: { "content-type": "application/json", ...headers } };
  init.body = typeof body === "string" ? body : JSON.stringify(body);
  return new Request(url, init);
}

// ---------- auth-adapter: 운영 기본 검증기(151-A supabase-auth)
const SUPABASE_URL = "https://demo.supabase.co";
const SECRET_JWT = "test-secret-for-hs256-153a-harness-only";
const SUB = "11111111-2222-3333-4444-555555555555";
function b64url(input) { return Buffer.from(input).toString("base64url"); }
function signHs256(payload, secret = SECRET_JWT) {
  const header = { alg: "HS256", typ: "JWT" };
  const signing = b64url(JSON.stringify(header)) + "." + b64url(JSON.stringify(payload));
  return signing + "." + crypto.createHmac("sha256", secret).update(signing).digest("base64url");
}
function jwtPayload(overrides = {}) {
  const now = Math.floor(Date.now() / 1000);
  return {
    aud: "authenticated", role: "authenticated", sub: SUB,
    iss: SUPABASE_URL + "/auth/v1", exp: now + 3600, iat: now,
    app_metadata: { provider: "discord", providers: ["discord"] },
    user_metadata: { nexa_handle: "nexa_player" },
    ...overrides,
  };
}
const AUTH_ENV = { NODE_ENV: "production", NEXT_PUBLIC_SUPABASE_URL: SUPABASE_URL, SUPABASE_JWT_SECRET: SECRET_JWT };

const devOnly = await adapt.getSessionHandle(H({ "x-nexa-handle": "alice_1" }), { env: { NODE_ENV: "production" } });
check("auth prod ignores x-nexa-handle", devOnly.handle === null && devOnly.devHeaderIgnored === true && devOnly.source === "none", JSON.stringify(devOnly));

const devOk = await adapt.getSessionHandle(H({ "x-nexa-handle": "Alice_1" }), { env: { NODE_ENV: "development" } });
check("auth dev x-nexa-handle allowed (dev only)", devOk.handle === "alice_1" && devOk.source === "dev-header", JSON.stringify(devOk));

const goodJwt = signHs256(jwtPayload());
const jwtId = await adapt.getSessionHandle(H({ authorization: `Bearer ${goodJwt}` }), { env: AUTH_ENV });
check("auth prod valid HS256 JWT verified (default verifier)", jwtId.handle === "nexa_player" && jwtId.userId === SUB && jwtId.source === "supabase-jwt" && jwtId.authenticated === true, JSON.stringify(jwtId));

const badSig = signHs256(jwtPayload(), "wrong-secret");
const badId = await adapt.getSessionHandle(H({ authorization: `Bearer ${badSig}` }), { env: AUTH_ENV });
check("auth prod bad signature fails closed 401", badId.handle === null && badId.authenticated === false, JSON.stringify(badId));

const expired = signHs256(jwtPayload({ exp: Math.floor(Date.now() / 1000) - 3600 }));
const expId = await adapt.getSessionHandle(H({ authorization: `Bearer ${expired}` }), { env: AUTH_ENV });
check("auth prod expired JWT fails closed", expId.handle === null, JSON.stringify(expId));

const unconfigured = await adapt.getSessionHandle(H({ authorization: `Bearer ${goodJwt}` }), { env: { NODE_ENV: "production" } });
check("auth prod verifier unconfigured fails closed", unconfigured.handle === null, JSON.stringify(unconfigured));

const both = await adapt.getSessionHandle(H({ authorization: `Bearer ${goodJwt}`, "x-nexa-handle": "alice_1" }), { env: AUTH_ENV });
check("auth prod JWT wins + dev header ignored", both.handle === "nexa_player" && both.devHeaderIgnored === true, JSON.stringify(both));

const notJwt = await adapt.getSessionHandle(H({ authorization: "Bearer tok_abc123" }), { env: AUTH_ENV });
check("auth prod non-JWT token fails closed without supabase-auth load", notJwt.handle === null && notJwt.tokenPresent === true, JSON.stringify(notJwt));

// ---------- /api/lfg/[id]/manner
const POST_ID = "3b1d4c6e-9a44-4f2d-8b11-2f8d1b6e0c11";
const DEVENV = { NODE_ENV: "development" };
const PRODENV = { NODE_ENV: "production" };
const rpcCalls = [];
function fakeClient(result, error = null) {
  return { async rpc(fn, params) { rpcCalls.push({ fn, params }); return { data: result, error }; } };
}
let res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "bob_01" }), POST_ID, { env: PRODENV });
let body = await res.json();
check("manner unauth 401", res.status === 401 && body.error === "unauthorized" && body.code === "unauthorized", res.status + ":" + JSON.stringify(body));

res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "bob_01" }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: PRODENV });
body = await res.json();
check("manner prod dev header ignored 401", res.status === 401 && body.dev_header_ignored === true && body.error === "unauthorized", res.status + ":" + JSON.stringify(body));

res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/not-a-uuid/manner", { targetHandle: "bob_01" }, { "x-nexa-handle": "alice_1" }), "not-a-uuid", { env: DEVENV, client: fakeClient({ ok: true, code: "voted" }) });
body = await res.json();
check("manner invalid post id 400", res.status === 400 && body.code === "invalid_post_id", res.status + ":" + JSON.stringify(body));

rpcCalls.length = 0;
res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "alice_1" }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: DEVENV, client: fakeClient({ ok: true, code: "voted" }) });
body = await res.json();
check("manner self vote 400", res.status === 400 && body.code === "self_vote" && rpcCalls.length === 0, res.status + ":" + JSON.stringify(body));

res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "a@b.co" }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: DEVENV, client: fakeClient({ ok: true, code: "voted" }) });
body = await res.json();
check("manner invalid target handle 400", res.status === 400 && body.code === "invalid_handle", res.status + ":" + JSON.stringify(body));

res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", "{bad", { "x-nexa-handle": "alice_1" }), POST_ID, { env: DEVENV, client: fakeClient({ ok: true, code: "voted" }) });
body = await res.json();
check("manner invalid json 400", res.status === 400 && body.code === "invalid_json", res.status + ":" + JSON.stringify(body));

res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "bob_01", extra: 1 }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: DEVENV, client: fakeClient({ ok: true, code: "voted" }) });
body = await res.json();
check("manner extra body key 400", res.status === 400 && body.code === "invalid_payload", res.status + ":" + JSON.stringify(body));

res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "bob_01" }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: DEVENV, client: null });
body = await res.json();
check("manner storage unconfigured 503", res.status === 503 && body.code === "storage_not_configured", res.status + ":" + JSON.stringify(body));

res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "bob_01" }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: { NODE_ENV: "development" }, client: fakeClient(null, { message: "boom" }) });
body = await res.json();
check("manner rpc error 500", res.status === 500 && body.code === "vote_failed", res.status + ":" + JSON.stringify(body));

rpcCalls.length = 0;
res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "Bob_01" }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: DEVENV, client: fakeClient({ ok: true, duplicate: false, code: "voted", target_received: 1 }) });
body = await res.json();
check("manner vote 200 voted", res.status === 200 && body.ok === true && body.duplicate === false && body.code === "voted" && body.targetReceived === 1, res.status + ":" + JSON.stringify(body));
check("manner rpc name+params", rpcCalls.length === 1 && rpcCalls[0].fn === "lfg_manner_vote" && rpcCalls[0].params.p_post_id === POST_ID && rpcCalls[0].params.p_voter_handle === "alice_1" && rpcCalls[0].params.p_target_handle === "bob_01", JSON.stringify(rpcCalls));

res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "bob_01" }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: DEVENV, client: fakeClient({ ok: true, duplicate: true, code: "duplicate_vote", target_received: 1 }) });
body = await res.json();
check("manner duplicate 200 idempotent", res.status === 200 && body.ok === true && body.duplicate === true && body.code === "duplicate_vote", res.status + ":" + JSON.stringify(body));

for (const [code, status] of [["self_vote", 400], ["not_found", 404], ["not_party_member", 403], ["vote_closed", 409], ["party_not_completed", 409], ["invalid_handle", 400]]) {
  res = await manner.handleLfgManner(jsonReq("https://x.test/api/lfg/" + POST_ID + "/manner", { targetHandle: "bob_01" }, { "x-nexa-handle": "alice_1" }), POST_ID, { env: DEVENV, client: fakeClient({ ok: false, code }) });
  body = await res.json();
  check("manner rpc code " + code + " -> " + status, res.status === status && body.code === code, res.status + ":" + JSON.stringify(body));
}

// ---------- /api/overlay/v1/webhook
const WH_SECRET = "nexa-153a-harness-secret";
const WH_ENV = { NEXA_OVERLAY_WEBHOOK_SECRET: WH_SECRET };
const TS = "1800000000";

// 152-A spec test vector — 서명 함수가 스펙과 바이트 단위로 같다
const tv = fixture.test_vector;
const tvBytes = new TextEncoder().encode(fixture.test_vector_body);
const sigCheck = webhook.verifySignature(tv.secret, tv.timestamp, tv.signature, tvBytes);
check("webhook spec test_vector signature matches", sigCheck.ok === true, JSON.stringify(sigCheck));
const flipped = fixture.test_vector_body.slice(0, -1) + (fixture.test_vector_body.endsWith("}") ? " " : "}");
const sigFlip = webhook.verifySignature(tv.secret, tv.timestamp, tv.signature, new TextEncoder().encode(flipped));
check("webhook spec test_vector tampered body rejected", sigFlip.ok === false && sigFlip.code === "invalid_signature", JSON.stringify(sigFlip));

// 스펙 예시 3건 스키마 검증 + 변조 1건 거부
for (let i = 0; i < fixture.examples.length; i++) {
  const v = webhook.validateWebhookPayload(fixture.examples[i]);
  check("webhook spec example[" + i + "] valid", v.ok === true, v.ok ? "" : JSON.stringify(v.errors));
}
const tampered = JSON.parse(JSON.stringify(fixture.examples[0]));
tampered.event_id = "evt_bad";
const tamperedV = webhook.validateWebhookPayload(tampered);
check("webhook tampered example rejected", tamperedV.ok === false, JSON.stringify(tamperedV));

function eventBody(over = {}) {
  return {
    schema_version: "1.0",
    event_id: "evt_7c0a5f2e-3b1d-4c6e-9a44-2f8d1b6e0c11",
    event_type: "patch",
    game_slug: "tft",
    patch_version: "19.3",
    previous_patch_version: "19.2",
    sequence: 1,
    previous_snapshot_etag: null,
    snapshot_etag: '"sha256-' + "1".repeat(64) + '"',
    occurred_at: "2026-12-26T15:30:00+09:00",
    delta_items: [{ id: "tft:deck:ashe", entity: "deck", change: "updated", version: "19.3", summary: "변경" }],
    ...over,
  };
}
function signReq(bodyObj, { secret = WH_SECRET, ts = TS, eventId = null, sigOverride = null, extraHeaders = {} } = {}) {
  const raw = typeof bodyObj === "string" ? bodyObj : JSON.stringify(bodyObj);
  const bytes = new TextEncoder().encode(raw);
  const sig = sigOverride ?? webhook.computeSignature(secret, ts, bytes);
  const headers = {
    "content-type": "application/json",
    "X-Nexa-Timestamp": ts,
    "X-Nexa-Signature": sig,
    "X-Nexa-Event-Id": eventId ?? (typeof bodyObj === "string" ? "" : bodyObj.event_id),
    ...extraHeaders,
  };
  return new Request("https://x.test/api/overlay/v1/webhook", { method: "POST", headers, body: bytes });
}
const NOW = Number(TS) + 10;
webhook.resetDefaultWebhookStore();

let wres = await webhook.handleOverlayWebhook(signReq(eventBody()), { env: WH_ENV, nowSec: NOW });
let wbody = await wres.json();
check("webhook applied 200 seq1", wres.status === 200 && wbody.ok === true && wbody.applied === true && wbody.sequence === 1 && wbody.event_id === "evt_7c0a5f2e-3b1d-4c6e-9a44-2f8d1b6e0c11", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody()), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook duplicate 200", wres.status === 200 && wbody.ok === true && wbody.duplicate === true, wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ patch_version: "19.4" })), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook same event_id different body conflict 409", wres.status === 409 && wbody.code === "event_id_conflict", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-000000000002", sequence: 2, previous_snapshot_etag: '"sha256-' + "1".repeat(64) + '"', snapshot_etag: '"sha256-' + "2".repeat(64) + '"' }), { sigOverride: "sha256=" + "0".repeat(64) }), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook HMAC mismatch 401 invalid_signature", wres.status === 401 && wbody.code === "invalid_signature", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-000000000003" })), { env: WH_ENV, nowSec: Number(TS) + 301 });
wbody = await wres.json();
check("webhook timestamp expired (+301s) 401 stale_timestamp", wres.status === 401 && wbody.code === "stale_timestamp", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-000000000004" })), { env: WH_ENV, nowSec: Number(TS) - 301 });
wbody = await wres.json();
check("webhook timestamp future (-301s) 401 stale_timestamp", wres.status === 401 && wbody.code === "stale_timestamp", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-000000000005" })), { env: { NEXA_OVERLAY_WEBHOOK_SECRET: "" }, nowSec: NOW });
wbody = await wres.json();
check("webhook secret unconfigured 503", wres.status === 503 && wbody.code === "webhook_not_configured", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-000000000006" }), { eventId: "evt_00000000-0000-4000-8000-0000000000ff" }), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook event_id header mismatch 400", wres.status === 400 && wbody.code === "event_id_mismatch", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-000000000007", schema_version: "2.0" })), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook invalid payload 400", wres.status === 400 && wbody.code === "invalid_payload", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-000000000008", sequence: 5 })), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook sequence gap 202 snapshot_required", wres.status === 202 && wbody.snapshot_required === true && wbody.code === "sequence_gap", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-000000000009", sequence: 2, previous_snapshot_etag: '"sha256-' + "9".repeat(64) + '"', snapshot_etag: '"sha256-' + "2".repeat(64) + '"' })), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook snapshot mismatch 202", wres.status === 202 && wbody.snapshot_required === true && wbody.code === "snapshot_mismatch", wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-00000000000a", sequence: 2, previous_snapshot_etag: '"sha256-' + "1".repeat(64) + '"', snapshot_etag: '"sha256-' + "2".repeat(64) + '"' })), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook applied 200 seq2", wres.status === 200 && wbody.applied === true && wbody.sequence === 2, wres.status + ":" + JSON.stringify(wbody));

wres = await webhook.handleOverlayWebhook(signReq(eventBody({ event_id: "evt_00000000-0000-4000-8000-00000000000b", sequence: 1, previous_snapshot_etag: '"sha256-' + "8".repeat(64) + '"', snapshot_etag: '"sha256-' + "7".repeat(64) + '"' })), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook older sequence 200 stale", wres.status === 200 && wbody.stale === true, wres.status + ":" + JSON.stringify(wbody));

const huge = eventBody({ event_id: "evt_00000000-0000-4000-8000-00000000000c", delta_items: [{ id: "x", entity: "fact", change: "added", version: "1", summary: "a".repeat(70000) }] });
wres = await webhook.handleOverlayWebhook(signReq(huge), { env: WH_ENV, nowSec: NOW });
wbody = await wres.json();
check("webhook body > 65536 413", wres.status === 413 && wbody.code === "payload_too_large", wres.status + ":" + JSON.stringify(wbody));

console.log("RESULT:" + JSON.stringify(checks));
"""


@unittest.skipUnless(NODE_BIN, "Node 미설치 — 런타임 실측 계층 skip (정적 계약 계층은 위에서 통과)")
class NodeRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = pathlib.Path(cls.tmp.name)

        def rewrite_relative(text: str) -> str:
            text = re.sub(r'from "(\.[^"]+)"', lambda m: f'from "{m.group(1)}.ts"', text)
            text = re.sub(r'import\("(\.[^"]+)"\)', lambda m: f'import("{m.group(1)}.ts")', text)
            return text

        (tmp / "auth-adapter.ts").write_text(rewrite_relative(read(AUTH_ADAPTER)), encoding="utf-8")
        (tmp / "supabase-auth.ts").write_text(read(SUPABASE_AUTH), encoding="utf-8")
        (tmp / "lfg").mkdir()
        (tmp / "lfg" / "safety.ts").write_text(read(LIB / "lfg" / "safety.ts"), encoding="utf-8")
        (tmp / "supabase").mkdir()
        service = read(LIB / "supabase" / "service.ts").replace(
            'from "@supabase/supabase-js"', 'from "./supabase-js-stub.ts"'
        )
        (tmp / "supabase" / "service.ts").write_text(service, encoding="utf-8")
        (tmp / "supabase" / "supabase-js-stub.ts").write_text(
            'export function createClient(): never { throw new Error("supabase stub: not configured in harness"); }\n'
            "export type SupabaseClient = unknown;\n",
            encoding="utf-8",
        )
        (tmp / "lfg-manner.ts").write_text(rewrite_relative(read(LFG_MANNER_LIB)), encoding="utf-8")
        (tmp / "overlay-webhook.ts").write_text(read(WEBHOOK_LIB), encoding="utf-8")

        # 152-A spec test vector fixture (Python 이 계산 — Node 서명 함수와 교차검증)
        spec = json.loads(read(WEBHOOK_SPEC))
        tv = spec["x-nexa"]["test_vector"]
        example = spec["examples"][tv["example_index"]]
        canonical = json.dumps(example, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        expected = "sha256=" + hmac.new(
            tv["secret"].encode("utf-8"), (tv["timestamp"] + "." + canonical).encode("utf-8"), hashlib.sha256
        ).hexdigest()
        assert expected == tv["signature"]
        (tmp / "fixture.json").write_text(
            json.dumps(
                {"test_vector": tv, "test_vector_body": canonical, "examples": spec["examples"]},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (tmp / "driver.mjs").write_text(DRIVER_TEMPLATE, encoding="utf-8")
        cls.proc = subprocess.run(
            [NODE_BIN, "--experimental-strip-types", "--no-warnings", str(tmp / "driver.mjs")],
            capture_output=True, text=True, timeout=120, cwd=str(tmp),
        )
        cls.checks = []
        if cls.proc.returncode == 0:
            lines = [line for line in cls.proc.stdout.splitlines() if line.startswith("RESULT:")]
            if lines:
                cls.checks = json.loads(lines[-1][len("RESULT:"):])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_driver_runs_and_all_checks_pass(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr[-3000:] + self.proc.stdout[-1000:])
        self.assertGreaterEqual(len(self.checks), 40, f"체크 수 부족: {len(self.checks)} · stderr={self.proc.stderr[-800:]}")
        failed = [c for c in self.checks if not c["ok"]]
        self.assertEqual(failed, [], f"실패 체크: {failed[:8]}")

    def test_required_checks_present(self):
        names = {c["name"] for c in self.checks}
        for required in (
            "auth prod ignores x-nexa-handle",
            "auth prod valid HS256 JWT verified (default verifier)",
            "auth prod bad signature fails closed 401",
            "manner unauth 401",
            "manner self vote 400",
            "manner duplicate 200 idempotent",
            "manner storage unconfigured 503",
            "webhook spec test_vector signature matches",
            "webhook HMAC mismatch 401 invalid_signature",
            "webhook timestamp expired (+301s) 401 stale_timestamp",
            "webhook duplicate 200",
            "webhook same event_id different body conflict 409",
        ):
            self.assertIn(required, names, required)


if __name__ == "__main__":
    unittest.main(verbosity=2)
