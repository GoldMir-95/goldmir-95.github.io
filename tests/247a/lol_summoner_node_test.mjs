#!/usr/bin/env node
/**
 * 247-A LoL 전적검색 입구 서버 모듈(nextjs-app/src/lib/riot-lol.ts) 동작 검증 하네스.
 *
 *   node --experimental-strip-types tests/247a/lol_summoner_node_test.mjs
 *
 * Node 22 실험적 타입 스트리핑으로 .ts 를 직접 import 한다(외부 의존성 0 · 네트워크 0 — fetch 는 전부 가짜).
 * 검증 항목
 *   1) parseRiotId · normalizeRegion (Riot ID 형식 · 지역 화이트리스트 · 기본 kr)
 *   2) RIOT_API_KEY 미설정 — fetch 0회 · configured:false · account/summoner null · leagues [] · reason riot_api_key_missing
 *   3) 정상 조회 — Account-v1 → Summoner-v4 → League-v4 URL · 헤더(X-Riot-Token · User-Agent) · 페이로드 · PUUID 미노출
 *   4) 5분 캐시 — 같은 (region, Riot ID) 두 번째 호출은 fetch 0회 · cacheHit true · TTL 지나면 재조회
 *   5) 오류 매핑 — 404 summoner_not_found · 429 rate_limited(+Retry-After) · 401 riot_auth_failed(502)
 *                    · 500 upstream_http_error(502) · 네트워크 오류 502 · 타임아웃 504 · League 실패 partial([])
 *   6) 상수 — Cache-Control · CORS 화이트리스트 정확히 2곳(와일드카드 없음)
 */
import assert from "node:assert/strict";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..");
const LIB = pathToFileURL(path.join(ROOT, "nextjs-app", "src", "lib", "riot-lol.ts")).href;

const mod = await import(LIB);
const {
  getLolSummoner,
  parseRiotId,
  normalizeRegion,
  normalizeLeagueEntries,
  resetLolSummonerCacheForTests,
  peekLolSummonerCacheForTests,
  LOL_SUMMONER_CACHE_CONTROL,
  LOL_SUMMONER_NO_STORE,
  LOL_SUMMONER_TTL_MS,
  LOL_SUMMONER_CORS_ALLOWED_ORIGINS,
  LOL_PLATFORM_ROUTING,
  LOL_SUPPORTED_REGIONS,
  LOL_DEFAULT_REGION,
} = mod;

let passed = 0;
async function check(name, fn) {
  await fn();
  passed += 1;
  console.log("PASS", name);
}

const ID = parseRiotId("Hide on bush#KR1");
const ENV = { RIOT_API_KEY: "RGAPI-test-key-not-real" };

function jsonRes(status, body, headers = {}) {
  const text = body === undefined ? "" : JSON.stringify(body);
  return {
    status,
    headers: { get: (k) => headers[k.toLowerCase()] ?? null },
    text: async () => text,
  };
}

function makeFetch(handlers, calls) {
  return async (url, init) => {
    calls.push({ url, init });
    for (const [needle, h] of handlers) {
      if (String(url).includes(needle)) return typeof h === "function" ? h(url, init) : h;
    }
    throw new Error("unexpected fetch " + url);
  };
}

const ACC = { puuid: "PUUID-SECRET-VALUE", gameName: "Hide on bush", tagLine: "KR1" };
const SUM = { summonerLevel: 512, profileIconId: 4321, revisionDate: 1798700000000, puuid: "PUUID-SECRET-VALUE" };
const LEAGUE = [
  { queueType: "RANKED_SOLO_5x5", tier: "DIAMOND", rank: "II", leaguePoints: 74, wins: 120, losses: 98, hotStreak: true },
  { queueType: "RANKED_FLEX_SR", tier: "PLATINUM", rank: "IV", leaguePoints: 10, wins: 20, losses: 21 },
];

// --------------------------------------------------------------------------- 1)
await check("1) parseRiotId · normalizeRegion", async () => {
  assert.deepEqual(parseRiotId("Hide on bush#KR1"), { gameName: "Hide on bush", tagLine: "KR1" });
  assert.deepEqual(parseRiotId("  name#1234 "), { gameName: "name", tagLine: "1234" });
  for (const bad of [null, undefined, "", "#KR1", "name#", "name", "a".repeat(17) + "#KR1", "name#ABCDEFGHI", "name#KR1!", "na\nme#KR1"]) {
    assert.equal(parseRiotId(bad), null, String(bad));
  }
  assert.equal(normalizeRegion("kr"), "kr");
  assert.equal(normalizeRegion(" KR "), "kr");
  assert.equal(normalizeRegion(""), "kr");
  assert.equal(normalizeRegion("euw1"), "euw1");
  assert.equal(normalizeRegion("xx9"), null);
  assert.equal(LOL_DEFAULT_REGION, "kr");
  assert.equal(LOL_PLATFORM_ROUTING.kr, "asia");
  assert.equal(LOL_PLATFORM_ROUTING.na1, "americas");
  assert.equal(LOL_PLATFORM_ROUTING.euw1, "europe");
  assert.equal(LOL_PLATFORM_ROUTING.oc1, "sea");
  assert.equal(LOL_SUPPORTED_REGIONS.length, 16);
});

// --------------------------------------------------------------------------- 2)
await check("2) RIOT_API_KEY 미설정 — fetch 0회 · configured:false 정직 폴백", async () => {
  resetLolSummonerCacheForTests();
  let calls = 0;
  const out = await getLolSummoner({
    id: ID, region: "kr", env: {}, fetchImpl: async () => { calls += 1; throw new Error("must not fetch"); },
  });
  assert.equal(calls, 0);
  assert.equal(out.kind, "not_configured");
  const p = out.payload;
  assert.equal(p.ok, true);
  assert.equal(p.configured, false);
  assert.equal(p.region, "kr");
  assert.equal(p.riot_id.display, "Hide on bush#KR1");
  assert.equal(p.account, null);
  assert.equal(p.summoner, null);
  assert.deepEqual(p.leagues, []);
  assert.equal(p.source, null);
  assert.equal(p.reason, "riot_api_key_missing");
  assert.ok(!JSON.stringify(p).includes("PUUID"));
  // 공백 키도 미설정
  const out2 = await getLolSummoner({ id: ID, region: "kr", env: { RIOT_API_KEY: "   " }, fetchImpl: async () => { calls += 1; throw new Error("x"); } });
  assert.equal(calls, 0);
  assert.equal(out2.kind, "not_configured");
});

// --------------------------------------------------------------------------- 3)
await check("3) 정상 조회 — 3회 호출 순서 · URL · 헤더 · 페이로드 · PUUID 미노출", async () => {
  resetLolSummonerCacheForTests();
  const calls = [];
  const f = makeFetch([
    ["accounts/by-riot-id/", jsonRes(200, ACC)],
    ["summoners/by-puuid/", jsonRes(200, SUM)],
    ["league/v4/entries/by-puuid/", jsonRes(200, LEAGUE)],
  ], calls);
  const out = await getLolSummoner({ id: ID, region: "kr", env: ENV, fetchImpl: f, nowMs: 1_800_000_000_000 });
  assert.equal(out.kind, "ok");
  assert.equal(out.cacheHit, false);
  assert.equal(calls.length, 3);
  assert.equal(calls[0].url, "https://asia.api.riotgames.com/riot/account/v1/accounts/by-riot-id/Hide%20on%20bush/KR1");
  assert.equal(calls[1].url, "https://kr.api.riotgames.com/lol/summoner/v4/summoners/by-puuid/PUUID-SECRET-VALUE");
  assert.equal(calls[2].url, "https://kr.api.riotgames.com/lol/league/v4/entries/by-puuid/PUUID-SECRET-VALUE");
  for (const c of calls) {
    assert.equal(c.init.headers["X-Riot-Token"], "RGAPI-test-key-not-real");
    assert.ok(String(c.init.headers["User-Agent"]).includes("tierq.pages.dev"));
  }
  const p = out.payload;
  assert.equal(p.ok, true);
  assert.equal(p.configured, true);
  assert.equal(p.region, "kr");
  assert.equal(p.regional_routing, "asia");
  assert.deepEqual(p.riot_id, { gameName: "Hide on bush", tagLine: "KR1", display: "Hide on bush#KR1" });
  assert.deepEqual(p.account, { game_name: "Hide on bush", tag_line: "KR1" });
  assert.deepEqual(p.summoner, { level: 512, profile_icon_id: 4321, revision_date: 1798700000000 });
  assert.equal(p.leagues.length, 2);
  assert.deepEqual(p.leagues[0], { queue_type: "RANKED_SOLO_5x5", tier: "DIAMOND", rank: "II", league_points: 74, wins: 120, losses: 98, hot_streak: true });
  assert.equal(p.leagues[1].hot_streak, false);
  assert.equal(p.source, "riot-api");
  assert.equal(p.cache_ttl_sec, 300);
  assert.equal(p.stale_while_revalidate_sec, 600);
  const blob = JSON.stringify(p);
  assert.ok(!blob.includes("PUUID-SECRET-VALUE"));
  assert.ok(!/"puuid"\s*:/.test(blob));
  assert.deepEqual(Object.keys(p).sort(), ["account", "cache_ttl_sec", "configured", "fetched_at", "leagues", "note", "ok", "region", "regional_routing", "riot_id", "source", "stale_while_revalidate_sec", "summoner"].sort());
  assert.ok(!blob.includes("RGAPI-test-key-not-real"));
});

// --------------------------------------------------------------------------- 4)
await check("4) 5분 캐시 — 두 번째 호출 fetch 0회 · TTL 경과 후 재조회", async () => {
  resetLolSummonerCacheForTests();
  const calls = [];
  const f = makeFetch([
    ["accounts/by-riot-id/", jsonRes(200, ACC)],
    ["summoners/by-puuid/", jsonRes(200, SUM)],
    ["league/v4/entries/by-puuid/", jsonRes(200, LEAGUE)],
  ], calls);
  const t0 = 1_800_000_000_000;
  const a = await getLolSummoner({ id: ID, region: "kr", env: ENV, fetchImpl: f, nowMs: t0 });
  assert.equal(a.kind, "ok");
  const b = await getLolSummoner({ id: parseRiotId("hide on bush#kr1"), region: "kr", env: ENV, fetchImpl: f, nowMs: t0 + 60_000 });
  assert.equal(b.kind, "ok");
  assert.equal(b.cacheHit, true);
  assert.equal(calls.length, 3);
  assert.equal(peekLolSummonerCacheForTests().length, 1);
  // TTL(300초) 경과 → 재조회
  const c = await getLolSummoner({ id: ID, region: "kr", env: ENV, fetchImpl: f, nowMs: t0 + LOL_SUMMONER_TTL_MS + 1 });
  assert.equal(c.cacheHit, false);
  assert.equal(calls.length, 6);
});

// --------------------------------------------------------------------------- 5)
await check("5) 오류 매핑", async () => {
  resetLolSummonerCacheForTests();
  const run = async (handlers, opts = {}) => {
    const calls = [];
    return getLolSummoner({ id: ID, region: "kr", env: ENV, fetchImpl: makeFetch(handlers, calls), ...opts });
  };
  let o = await run([["accounts/by-riot-id/", jsonRes(404, { status: { status_code: 404 } })]]);
  assert.deepEqual([o.kind, o.status, o.error, o.riotStatus], ["error", 404, "summoner_not_found", 404]);

  o = await run([["accounts/by-riot-id/", jsonRes(429, {}, { "retry-after": "17" })]]);
  assert.deepEqual([o.kind, o.status, o.error, o.retryAfterSec], ["error", 429, "rate_limited", 17]);

  o = await run([["accounts/by-riot-id/", jsonRes(403, {})]]);
  assert.deepEqual([o.kind, o.status, o.error], ["error", 502, "riot_auth_failed"]);

  o = await run([["accounts/by-riot-id/", jsonRes(500, {})]]);
  assert.deepEqual([o.kind, o.status, o.error, o.riotStatus], ["error", 502, "upstream_http_error", 500]);

  o = await run([["accounts/by-riot-id/", () => { throw new TypeError("fetch failed"); }]]);
  assert.deepEqual([o.kind, o.status, o.error], ["error", 502, "upstream_network_error"]);

  o = await run([["accounts/by-riot-id/", () => { const e = new Error("aborted"); e.name = "AbortError"; throw e; }]]);
  assert.deepEqual([o.kind, o.status, o.error], ["error", 504, "upstream_timeout"]);

  // 2단계(Summoner-v4) 429 는 Retry-After 를 그대로
  o = await run([
    ["accounts/by-riot-id/", jsonRes(200, ACC)],
    ["summoners/by-puuid/", jsonRes(429, {}, { "retry-after": "3" })],
  ]);
  assert.deepEqual([o.status, o.error, o.retryAfterSec], [429, "rate_limited", 3]);

  // League-v4 만 실패 → 성공 페이로드 + 빈 랭크 목록(partial note)
  resetLolSummonerCacheForTests();
  o = await run([
    ["accounts/by-riot-id/", jsonRes(200, ACC)],
    ["summoners/by-puuid/", jsonRes(200, SUM)],
    ["league/v4/entries/by-puuid/", jsonRes(500, {})],
  ]);
  assert.equal(o.kind, "ok");
  assert.deepEqual(o.payload.leagues, []);
  assert.ok(o.payload.note.includes("비어"));
  // League-v4 타임아웃 → 504
  resetLolSummonerCacheForTests();
  o = await run([
    ["accounts/by-riot-id/", jsonRes(200, ACC)],
    ["summoners/by-puuid/", jsonRes(200, SUM)],
    ["league/v4/entries/by-puuid/", () => { const e = new Error("aborted"); e.name = "AbortError"; throw e; }],
  ]);
  assert.deepEqual([o.kind, o.status, o.error], ["error", 504, "upstream_timeout"]);
  // League-v4 가 빈 배열 → 오류 아님
  resetLolSummonerCacheForTests();
  o = await run([
    ["accounts/by-riot-id/", jsonRes(200, ACC)],
    ["summoners/by-puuid/", jsonRes(200, SUM)],
    ["league/v4/entries/by-puuid/", jsonRes(200, [])],
  ]);
  assert.equal(o.kind, "ok");
  assert.deepEqual(o.payload.leagues, []);
  // normalizeLeagueEntries — 이상한 항목 무시
  assert.deepEqual(normalizeLeagueEntries([null, { queueType: "X" }, { queueType: "Q", tier: "GOLD", rank: "I" }]),
    [{ queue_type: "Q", tier: "GOLD", rank: "I", league_points: 0, wins: 0, losses: 0, hot_streak: false }]);
  assert.deepEqual(normalizeLeagueEntries("nope"), []);
});

// --------------------------------------------------------------------------- 6)
await check("6) 계약 상수 — Cache-Control · CORS 화이트리스트 2곳", async () => {
  assert.equal(LOL_SUMMONER_CACHE_CONTROL, "public, s-maxage=300, stale-while-revalidate=600");
  assert.equal(LOL_SUMMONER_NO_STORE, "no-store");
  assert.deepEqual([...LOL_SUMMONER_CORS_ALLOWED_ORIGINS], ["https://tierq.pages.dev", "https://tierq.vercel.app"]);
  assert.ok(!LOL_SUMMONER_CORS_ALLOWED_ORIGINS.some((o) => o.includes("*")));
});

console.log(`\n[247-A LoL summoner node harness] ${passed} passed`);
