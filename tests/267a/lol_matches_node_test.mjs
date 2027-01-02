#!/usr/bin/env node
/**
 * 267-A LoL Match-V5 어댑터(nextjs-app/src/lib/riot-lol-matches.ts) 동작 검증 하네스.
 *
 *   node --experimental-strip-types tests/267a/lol_matches_node_test.mjs
 *
 * Node 22 실험적 타입 스트리핑으로 .ts 를 직접 import 한다(외부 의존성 0 · 네트워크 0 — fetch 는 전부 가짜).
 * 검증 항목
 *   1) clampMatchCount(5~10) · normalizeMatchSummary · aggregateMatchSummaries
 *   2) RIOT_API_KEY 미설정 — fetch 0회 · configured:false · matches [] · reason riot_api_key_missing
 *   3) 정상 조회 — Match-V5 ids → 상세 5판 · URL/헤더 · 요청 참가자 행만 · 승패/KDA/주력 챔피언 · PUUID 미노출
 *   4) 5분 캐시 — 두 번째 호출 fetch 0회 · TTL 경과 후 재조회
 *   5) getLolSummonerWithMatches 미설정 — 247-A not_configured 페이로드 계약 그대로(matches 키 없음)
 *   6) getLolSummonerWithMatches 설정 — summoner + matches + match_summary + match_status
 *   7) 부분 실패(상세 1건 500 → 4판 + note) · Match-V5 429 → 소환사 200 유지 + match_status rate_limited
 */
import assert from "node:assert/strict";
import { register } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

// Next.js 확장자 없는 상대 import(./riot-lol)를 strip-types 에서도 해석한다.
register("./ts-resolve-loader.mjs", import.meta.url);

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..");
const LIB = pathToFileURL(path.join(ROOT, "nextjs-app", "src", "lib", "riot-lol-matches.ts")).href;
const BASE_LIB = pathToFileURL(path.join(ROOT, "nextjs-app", "src", "lib", "riot-lol.ts")).href;

const mod = await import(LIB);
const base = await import(BASE_LIB);
const {
  getLolRecentMatches,
  getLolSummonerWithMatches,
  aggregateMatchSummaries,
  clampMatchCount,
  normalizeMatchSummary,
  resetLolMatchesCacheForTests,
  peekLolMatchesCacheForTests,
  LOL_MATCH_V5_DEFAULT_COUNT,
  LOL_MATCH_V5_MIN_COUNT,
  LOL_MATCH_V5_MAX_COUNT,
  LOL_MATCH_V5_SOURCE,
} = mod;
const { resetLolSummonerCacheForTests, LOL_SUMMONER_TTL_MS } = base;

let passed = 0;
async function check(name, fn) {
  resetLolMatchesCacheForTests();
  resetLolSummonerCacheForTests();
  await fn();
  passed += 1;
  console.log("PASS", name);
}

const ID = { gameName: "Hide on bush", tagLine: "KR1" };
const API_KEY = "RGAPI-test-key-not-real-267a";
const PUUID = "PUUID-SECRET-VALUE-267A";
const ENV = { RIOT_API_KEY: API_KEY };
const ACC = { puuid: PUUID, gameName: "Hide on bush", tagLine: "KR1" };
const SUM = { summonerLevel: 512, profileIconId: 4321, revisionDate: 1798700000000, puuid: PUUID };
const LEAGUE = [
  { queueType: "RANKED_SOLO_5x5", tier: "DIAMOND", rank: "II", leaguePoints: 74, wins: 120, losses: 98, hotStreak: true },
];
const IDS = ["KR_1", "KR_2", "KR_3", "KR_4", "KR_5"];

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
    calls.push({ url: String(url), init });
    for (const [needle, h] of handlers) {
      if (String(url).includes(needle)) return typeof h === "function" ? h(url, init) : h;
    }
    throw new Error("unexpected fetch " + url);
  };
}

function matchDto(matchId, { champion, win, k, d, a, queueId = 420, end = 1_800_000_000_000 }) {
  return {
    metadata: { matchId },
    info: {
      queueId,
      gameDuration: 1800,
      gameEndTimestamp: end,
      participants: [
        // 요청하지 않은 다른 참가자 — 응답에 섞이면 안 된다
        { puuid: "OTHER-PARTICIPANT-PUUID", championName: "Yasuo", win: !win, kills: 9, deaths: 0, assists: 1 },
        { puuid: PUUID, championName: champion, win, kills: k, deaths: d, assists: a },
      ],
    },
  };
}

const MATCHES = {
  KR_1: matchDto("KR_1", { champion: "Ashe", win: true, k: 8, d: 2, a: 10, end: 1_800_001_000_000 }),
  KR_2: matchDto("KR_2", { champion: "Ashe", win: false, k: 2, d: 5, a: 4, end: 1_800_002_000_000 }),
  KR_3: matchDto("KR_3", { champion: "Ziggs", win: true, k: 12, d: 0, a: 6, end: 1_800_003_000_000 }),
  KR_4: matchDto("KR_4", { champion: "Ashe", win: true, k: 5, d: 1, a: 7, end: 1_800_004_000_000 }),
  KR_5: matchDto("KR_5", { champion: "Lux", win: false, k: 1, d: 3, a: 9, end: 1_800_005_000_000 }),
};

function summonerHandlers(detailHandler) {
  const handlers = [
    ["accounts/by-riot-id/", jsonRes(200, ACC)],
    ["summoners/by-puuid/", jsonRes(200, SUM)],
    ["league/v4/entries/by-puuid/", jsonRes(200, LEAGUE)],
    ["matches/by-puuid/", jsonRes(200, IDS)],
  ];
  for (const id of IDS) {
    const h = detailHandler ? detailHandler(id) : undefined;
    handlers.push([`/lol/match/v5/matches/${id}`, h ?? jsonRes(200, MATCHES[id])]);
  }
  return handlers;
}

// --------------------------------------------------------------------------- 1)
await check("1) clampMatchCount(5~10) · normalizeMatchSummary · aggregateMatchSummaries", async () => {
  assert.equal(LOL_MATCH_V5_DEFAULT_COUNT, 10);
  assert.equal(LOL_MATCH_V5_MIN_COUNT, 5);
  assert.equal(LOL_MATCH_V5_MAX_COUNT, 10);
  assert.equal(clampMatchCount(undefined), 10);
  assert.equal(clampMatchCount(0), 5);
  assert.equal(clampMatchCount(3), 5);
  assert.equal(clampMatchCount(7), 7);
  assert.equal(clampMatchCount(99), 10);
  assert.equal(clampMatchCount(Number.NaN), 10);

  const s1 = normalizeMatchSummary(MATCHES.KR_1, PUUID, "KR_1");
  assert.deepEqual(s1, {
    match_id: "KR_1", champion: "Ashe", win: true, kills: 8, deaths: 2, assists: 10,
    kda: 9, queue_id: 420, played_at: "2027-01-15T08:16:40.000Z", duration_min: 30,
  });
  // deaths 0 → KDA = K + A (0으로 나누지 않음)
  const s3 = normalizeMatchSummary(MATCHES.KR_3, PUUID, "KR_3");
  assert.equal(s3.kda, 18);
  // 다른 소환사 puuid 로 찾으면 참가자 행이 없어 null(가짜 생성 금지)
  assert.equal(normalizeMatchSummary(MATCHES.KR_1, "NO-SUCH-PUUID", "KR_1"), null);
  assert.equal(normalizeMatchSummary(null, PUUID, "KR_1"), null);

  assert.equal(aggregateMatchSummaries([]), null);
  const agg = aggregateMatchSummaries(IDS.map((id) => normalizeMatchSummary(MATCHES[id], PUUID, id)));
  assert.equal(agg.games, 5);
  assert.equal(agg.wins, 3);
  assert.equal(agg.losses, 2);
  assert.equal(agg.win_rate, 0.6);
  assert.equal(agg.main_champion, "Ashe");
  assert.deepEqual(agg.champions, [
    { champion: "Ashe", games: 3, wins: 2 },
    { champion: "Ziggs", games: 1, wins: 1 },
    { champion: "Lux", games: 1, wins: 0 },
  ]);
  assert.equal(typeof agg.avg_kda, "number");
});

// --------------------------------------------------------------------------- 2)
await check("2) RIOT_API_KEY 미설정 — fetch 0회 · configured:false 정직 폴백", async () => {
  let calls = 0;
  const out = await getLolRecentMatches({
    riotPuuid: PUUID, region: "kr", env: {},
    fetchImpl: async () => { calls += 1; throw new Error("must not fetch"); },
  });
  assert.equal(calls, 0);
  assert.equal(out.kind, "not_configured");
  assert.equal(out.payload.ok, true);
  assert.equal(out.payload.configured, false);
  assert.equal(out.payload.count, 0);
  assert.deepEqual(out.payload.matches, []);
  assert.equal(out.payload.summary, null);
  assert.equal(out.payload.source, null);
  assert.equal(out.payload.reason, "riot_api_key_missing");
  // 공백 키도 미설정
  const out2 = await getLolRecentMatches({ riotPuuid: PUUID, region: "kr", env: { RIOT_API_KEY: "   " }, fetchImpl: async () => { calls += 1; throw new Error("x"); } });
  assert.equal(calls, 0);
  assert.equal(out2.kind, "not_configured");
});

// --------------------------------------------------------------------------- 3)
await check("3) 정상 조회 — ids→상세 5판 · URL/헤더 · 승패/KDA/주력 챔피언 · PUUID 미노출", async () => {
  const calls = [];
  const f = makeFetch(summonerHandlers(), calls);
  const out = await getLolRecentMatches({
    riotPuuid: PUUID, region: "kr", env: ENV, fetchImpl: f, nowMs: 1_800_000_000_000,
  });
  assert.equal(out.kind, "ok");
  assert.equal(out.cacheHit, false);
  assert.equal(calls.length, 6);
  assert.equal(calls[0].url, `https://asia.api.riotgames.com/lol/match/v5/matches/by-puuid/${PUUID}/ids?start=0&count=10`);
  assert.equal(calls[1].url, "https://asia.api.riotgames.com/lol/match/v5/matches/KR_1");
  for (const c of calls) {
    assert.equal(c.init.headers["X-Riot-Token"], API_KEY);
    assert.ok(String(c.init.headers["User-Agent"]).includes("tierq.pages.dev"));
  }
  const p = out.payload;
  assert.equal(p.ok, true);
  assert.equal(p.configured, true);
  assert.equal(p.region, "kr");
  assert.equal(p.regional_routing, "asia");
  assert.equal(p.source, LOL_MATCH_V5_SOURCE);
  assert.equal(p.count, 5);
  assert.equal(p.matches.length, 5);
  assert.deepEqual(p.matches.map((m) => m.match_id), IDS);
  assert.deepEqual(p.matches.map((m) => m.champion), ["Ashe", "Ashe", "Ziggs", "Ashe", "Lux"]);
  assert.equal(p.summary.main_champion, "Ashe");
  assert.equal(p.summary.wins, 3);
  assert.equal(p.summary.losses, 2);
  const blob = JSON.stringify(p);
  assert.ok(!blob.includes(PUUID), "PUUID 가 응답에 노출됨");
  assert.ok(!blob.includes(API_KEY), "API 키가 응답에 노출됨");
  assert.ok(!blob.includes("Yasuo"), "다른 참가자 챔피언이 섞임");
  assert.equal(p.cache_ttl_sec, 300);
});

// --------------------------------------------------------------------------- 4)
await check("4) 5분 캐시 — 두 번째 호출 fetch 0회 · TTL 경과 후 재조회", async () => {
  const calls = [];
  const f = makeFetch(summonerHandlers(), calls);
  const t0 = 1_800_000_000_000;
  const a = await getLolRecentMatches({ riotPuuid: PUUID, region: "kr", env: ENV, fetchImpl: f, nowMs: t0 });
  assert.equal(a.kind, "ok");
  const b = await getLolRecentMatches({ riotPuuid: PUUID, region: "kr", env: ENV, fetchImpl: f, nowMs: t0 + 60_000 });
  assert.equal(b.kind, "ok");
  assert.equal(b.cacheHit, true);
  assert.equal(calls.length, 6);
  assert.equal(peekLolMatchesCacheForTests().length, 1);
  const c = await getLolRecentMatches({ riotPuuid: PUUID, region: "kr", env: ENV, fetchImpl: f, nowMs: t0 + LOL_SUMMONER_TTL_MS + 1 });
  assert.equal(c.kind, "ok");
  assert.equal(c.cacheHit, false);
  assert.equal(calls.length, 12);
});

// --------------------------------------------------------------------------- 5)
await check("5) getLolSummonerWithMatches 미설정 — 247-A not_configured 계약 그대로", async () => {
  let calls = 0;
  const out = await getLolSummonerWithMatches({
    id: ID, region: "kr", env: {},
    fetchImpl: async () => { calls += 1; throw new Error("must not fetch"); },
  });
  assert.equal(calls, 0);
  assert.equal(out.kind, "not_configured");
  const p = out.payload;
  assert.deepEqual(Object.keys(p).sort(), [
    "account", "configured", "leagues", "note", "ok", "reason", "region", "riot_id", "source", "summoner",
  ].sort());
  assert.equal(p.configured, false);
  assert.equal("matches" in p, false, "미설정 응답에 matches 키가 생기면 안 됨");
  assert.ok(!JSON.stringify(p).includes("PUUID"));
});

// --------------------------------------------------------------------------- 6)
await check("6) getLolSummonerWithMatches 설정 — summoner + matches + match_summary", async () => {
  const calls = [];
  const f = makeFetch(summonerHandlers(), calls);
  const out = await getLolSummonerWithMatches({
    id: ID, region: "kr", env: ENV, fetchImpl: f, nowMs: 1_800_000_000_000,
  });
  assert.equal(out.kind, "ok");
  assert.equal(calls.length, 9); // Account 1 + Summoner 1 + League 1 + ids 1 + 상세 5
  const p = out.payload;
  assert.equal(p.ok, true);
  assert.equal(p.configured, true);
  assert.equal(p.riot_id.display, "Hide on bush#KR1");
  assert.equal(p.summoner.level, 512);
  assert.equal(p.leagues.length, 1);
  assert.equal(p.match_status, "ok");
  assert.equal(p.matches.length, 5);
  assert.equal(p.match_summary.main_champion, "Ashe");
  assert.equal(p.match_summary.games, 5);
  assert.ok(p.match_note.includes("Match-V5"));
  const blob = JSON.stringify(p);
  assert.ok(!blob.includes(PUUID));
  assert.ok(!blob.includes(API_KEY));
});

// --------------------------------------------------------------------------- 7)
await check("7) 부분 실패(상세 1건 500 → 4판) · Match-V5 429 → 소환사 유지 + match_status", async () => {
  let calls = [];
  let f = makeFetch(summonerHandlers((id) => (id === "KR_3" ? jsonRes(500, {}) : undefined)), calls);
  let out = await getLolRecentMatches({ riotPuuid: PUUID, region: "kr", env: ENV, fetchImpl: f, nowMs: 1_800_000_000_000 });
  assert.equal(out.kind, "ok");
  assert.equal(out.payload.matches.length, 4);
  assert.equal(out.payload.count, 4);
  assert.ok(out.payload.matches.every((m) => m.match_id !== "KR_3"));
  assert.ok(out.payload.note.includes("조회 실패") && out.payload.note.includes("제외"));
  assert.equal(out.payload.summary.games, 4);

  // Match-V5 ids 가 429 → 결합 응답은 200 유지, 매치는 빈 목록 + match_status
  resetLolMatchesCacheForTests();
  resetLolSummonerCacheForTests();
  calls = [];
  f = makeFetch([
    ["accounts/by-riot-id/", jsonRes(200, ACC)],
    ["summoners/by-puuid/", jsonRes(200, SUM)],
    ["league/v4/entries/by-puuid/", jsonRes(200, LEAGUE)],
    ["matches/by-puuid/", jsonRes(429, {}, { "retry-after": "9" })],
  ], calls);
  out = await getLolSummonerWithMatches({ id: ID, region: "kr", env: ENV, fetchImpl: f, nowMs: 1_800_000_000_000 });
  assert.equal(out.kind, "ok");
  assert.equal(out.payload.summoner.level, 512);
  assert.equal(out.payload.match_status, "rate_limited");
  assert.deepEqual(out.payload.matches, []);
  assert.equal(out.payload.match_summary, null);
  assert.ok(out.payload.match_note.includes("rate_limited"));
});

// --------------------------------------------------------------------------- 8)
await check("8) matchCount 범위 — 요청 count 를 5~10 으로 고정", async () => {
  const calls = [];
  const f = makeFetch(summonerHandlers(), calls);
  const out = await getLolRecentMatches({
    riotPuuid: PUUID, region: "kr", env: ENV, count: 99, fetchImpl: f, nowMs: 1_800_000_000_000,
  });
  assert.equal(out.kind, "ok");
  assert.equal(calls[0].url.endsWith("?start=0&count=10"), true);
  resetLolMatchesCacheForTests();
  calls.length = 0;
  await getLolRecentMatches({
    riotPuuid: PUUID, region: "kr", env: ENV, count: 1, fetchImpl: f, nowMs: 1_800_000_000_000,
  });
  assert.equal(calls[0].url.endsWith("?start=0&count=5"), true);
});

console.log(`\n[267-A LoL Match-V5 node harness] ${passed} passed`);
