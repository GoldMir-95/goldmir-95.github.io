#!/usr/bin/env node
/**
 * 246-A TFT 실시간 메타 서버 모듈(nextjs-app/src/lib/tft-live-meta.ts) 동작 검증 하네스.
 *
 *   node --experimental-strip-types tests/246a/tft_live_meta_node_test.mjs
 *
 * Node 22 실험적 타입 스트리핑으로 .ts 를 직접 import 해서 검증한다(외부 의존성 0 · 네트워크 0).
 * 검증 항목
 *   1) 정적 스냅샷 로드 · 계약 필수 필드 · is_live:false / stale_fallback:false / source:"static-snapshot"
 *   2) OP.GG HTML 파서(카드 1개 샘플) — 조합명·4지표·3성·유닛
 *   3) OP.GG 라이브 병합 — 덱 통계 갱신 · tier_counts · deltas · prev_·delta_ 정합
 *   4) 수집 실패 시 폴백 — is_live:false · stale_fallback:true (가짜 수치 0)
 *   5) ?fresh=1 쿨다운 5분 — 쿨다운 중에는 재수집하지 않는다
 *   6) RIOT_API_KEY 존재 시 공격적 어댑터를 먼저 시도(헤더 X-Riot-Token) → 실패/불가 시 OP.GG 폴백
 *   7) 24시간 경과 is_stale · checked_age_min
 */
import assert from "node:assert/strict";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { promises as fs } from "node:fs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..");
const LIB = pathToFileURL(path.join(ROOT, "nextjs-app", "src", "lib", "tft-live-meta.ts")).href;

const mod = await import(LIB);
const {
  loadStaticTftLiveMeta,
  parseOpggHtml,
  mergeOpggLive,
  getTftLiveMeta,
  resetTftMetaCacheForTests,
  withAge,
  isValidTftLiveMetaPayload,
  TFT_META_CACHE_CONTROL,
  TFT_FRESH_COOLDOWN_MS,
  TFT_LIVE_TTL_MS,
  TFT_STALE_AFTER_MIN,
  TFT_META_CORS_ALLOWED_ORIGINS,
} = mod;

let passed = 0;
function ok(name, cond, extra) {
  if (cond) {
    passed += 1;
    console.log(`ok ${name}`);
  } else {
    console.error(`FAIL ${name}`, extra === undefined ? "" : extra);
    process.exitCode = 1;
  }
}

// ---------------------------------------------------------------- 1) 정적 스냅샷
const loaded = await loadStaticTftLiveMeta(path.join(ROOT, "data"));
ok("정적 스냅샷 로드", loaded.payload !== null, loaded.reason);
const snapshot = loaded.payload;
ok("스냅샷 계약 유효", isValidTftLiveMetaPayload(snapshot));
ok("스냅샷 source=static-snapshot", snapshot.source === "static-snapshot");
ok("스냅샷 is_live=false", snapshot.is_live === false);
ok("스냅샷 stale_fallback=false", snapshot.stale_fallback === false);
ok("스냅샷 덱 11개", snapshot.decks.length === 11, snapshot.decks.length);
ok("스냅샷 tier_counts 합 = 덱 수",
  Object.values(snapshot.tier_counts).reduce((a, b) => a + b, 0) === snapshot.decks.length);
for (const key of ["schema_version", "source", "is_live", "stale_fallback", "is_stale", "patch",
  "data_dragon_version", "region_tier", "as_of", "as_of_kst", "checked_age_min", "boards",
  "tier_counts", "decks", "deltas", "meta_checked_note"]) {
  ok(`스냅샷 필수 필드 ${key}`, key in snapshot);
}
for (const key of ["id", "name_ko", "tier", "prev_tier", "avg", "prev_avg", "delta_avg", "delta_rank",
  "games", "pick_rate", "top4_rate", "win_rate", "units", "traits", "items", "confidence", "is_new"]) {
  ok(`덱 필수 필드 ${key}`, key in snapshot.decks[0]);
}
for (const key of ["id", "name_ko", "kind", "summary"]) {
  ok(`델타 필수 필드 ${key}`, snapshot.deltas.every((d) => key in d));
}
ok("CORS 화이트리스트에 tierq.pages.dev", TFT_META_CORS_ALLOWED_ORIGINS.includes("https://tierq.pages.dev"));
ok("CORS 화이트리스트에 tierq-api.vercel.app", TFT_META_CORS_ALLOWED_ORIGINS.includes("https://tierq-api.vercel.app"));
ok("Cache-Control 계약", TFT_META_CACHE_CONTROL === "public, s-maxage=1800, stale-while-revalidate=3600");
ok("쿨다운 5분", TFT_FRESH_COOLDOWN_MS === 5 * 60 * 1000);
ok("TTL 30분", TFT_LIVE_TTL_MS === 30 * 60 * 1000);

// ---------------------------------------------------------------- 2) OP.GG HTML 파서
const sampleHtml = `
<article id="tft-comp-0123456789abcdef0123456789abcdef" class="scroll-mt-4">
  <div class="card"><button aria-label="조합 펼치기: 테스트 애쉬"></button>
  <span>테스트 애쉬 리롤 6 쉬움 2 2 4</span>
  <div data-slot="tft-avatar" data-tft-frame="avatar">
    <span aria-label="애쉬"></span><span data-tft-frame="name">애쉬</span>
    <div aria-label="★★★" role="img"></div>
    <span data-tft-frame="item focus" aria-label="무한의 대검"></span>
  </div>
  <div data-slot="tft-avatar" data-tft-frame="avatar">
    <span aria-label="요릭"></span><span data-tft-frame="name">요릭</span>
  </div>
  <span>평균 순위 4.17 픽률 0.23 승률 9.28% 순방률 58.01% 게임 수 122,381</span>
  </div>
</article>`;
const parsedSample = parseOpggHtml(sampleHtml);
ok("파서 카드 1개", parsedSample.comps.length === 1, parsedSample.comps.length);
const c0 = parsedSample.comps[0];
ok("파서 id", c0.id === "0123456789abcdef0123456789abcdef", c0.id);
ok("파서 조합명", c0.name === "테스트 애쉬 리롤", c0.name);
ok("파서 4지표", c0.avg === 4.17 && c0.pick === 0.23 && c0.win === 9.28 && c0.top4 === 58.01 && c0.games === 122381, JSON.stringify(c0));
ok("파서 유닛·3성·아이템",
  c0.units.length === 2 && c0.units[0].name === "애쉬" && c0.units[0].star3 === true &&
  c0.units[0].items.length === 1 && c0.units[0].items[0] === "무한의 대검" &&
  c0.units[1].name === "요릭" && c0.units[1].star3 === false, JSON.stringify(c0.units));

// ---------------------------------------------------------------- 3) OP.GG 라이브 병합
const opggPath = path.join(ROOT, "data", "tft", "sources", `opgg_comps_${snapshot.as_of.slice(0, 10)}.json`);
let opggRaw = null;
try {
  opggRaw = JSON.parse(await fs.readFile(opggPath, "utf8"));
} catch {
  opggRaw = null;
}
if (opggRaw && Array.isArray(opggRaw.comps)) {
  const nowMs = Date.parse(snapshot.as_of) + 60 * 60 * 1000;
  const parsedLive = {
    patch_label: opggRaw.patch_label,
    analyzed_boards: opggRaw.analyzed_boards,
    comps: opggRaw.comps.map((c) => ({
      id: c.id, name: c.name, avg: c.avg, pick: c.pick, win: c.win, top4: c.top4,
      games: c.games, units: c.units || [],
    })),
  };
  const merged = mergeOpggLive(snapshot, parsedLive, nowMs);
  ok("라이브 병합 성공", merged !== null);
  if (merged) {
    ok("병합 source=opgg-live", merged.source === "opgg-live");
    ok("병합 is_live=true", merged.is_live === true);
    ok("병합 stale_fallback=false", merged.stale_fallback === false);
    ok("병합 is_stale=false", merged.is_stale === false);
    ok("병합 as_of KST +09:00", merged.as_of.endsWith("+09:00"), merged.as_of);
    ok("병합 as_of_kst KST", merged.as_of_kst.endsWith(" KST"), merged.as_of_kst);
    ok("병합 checked_age_min", merged.checked_age_min === 0, merged.checked_age_min);
    ok("병합 boards", merged.boards === opggRaw.analyzed_boards || merged.boards === snapshot.boards, merged.boards);
    ok("병합 덱 11", merged.decks.length === 11);
    ok("병합 tier_counts 합 = 11",
      Object.values(merged.tier_counts).reduce((a, b) => a + b, 0) === 11, JSON.stringify(merged.tier_counts));
    const byId = Object.fromEntries(merged.decks.map((d) => [d.id, d]));
    const srcById = Object.fromEntries(opggRaw.comps.map((c) => [c.id, c]));
    for (const deck of snapshot.decks) {
      const comp = srcById[deck.comp_id];
      if (!comp) continue;
      const live = byId[deck.id];
      ok(`병합 ${deck.id} avg = OP.GG ${comp.avg}`, live.avg === Math.round(comp.avg * 100) / 100, live.avg);
      ok(`병합 ${deck.id} games = OP.GG ${comp.games}`, live.games === comp.games);
      ok(`병합 ${deck.id} tier 규칙`, live.tier === (live.avg < 4.3 ? "S" : "A"));
      ok(`병합 ${deck.id} delta_avg = avg - prev_avg`,
        live.prev_avg === deck.prev_avg &&
        (live.prev_avg === null || live.avg === null || Math.abs(live.delta_avg - (live.avg - live.prev_avg)) <= 0.005),
        JSON.stringify([live.avg, live.prev_avg, live.delta_avg, deck.prev_avg]));
      // 라이브 응답도 정적 스냅샷과 같은 기준(직전 스냅샷)으로 델타를 잇는다.
      ok(`병합 ${deck.id} prev_tier 계승`, live.prev_tier === deck.prev_tier, JSON.stringify([live.prev_tier, deck.prev_tier]));
    }
    ok("병합 deltas 모두 kind 허용값",
      merged.deltas.every((d) => ["avg_up", "avg_down", "tier_up", "tier_down", "new"].includes(d.kind)));
    ok("병합 deltas summary 비어있지 않음", merged.deltas.every((d) => typeof d.summary === "string" && d.summary.length > 0));
    // 스냅샷과 같은 기준이므로 라이브 델타 항목 수는 스냅샷 deltas 와 같아야 한다(수치가 거의 안 바뀐 시점).
    ok("병합 deltas 수 = 스냅샷 deltas 수", merged.deltas.length === snapshot.deltas.length,
      JSON.stringify([merged.deltas.length, snapshot.deltas.length]));
    ok("병합 tier_counts 합 = 스냅샷과 동일 규칙",
      Object.values(merged.tier_counts).reduce((a, b) => a + b, 0) === 11);
  }

  // ---------------------------------------------------------------- 4)~6) getTftLiveMeta 상태기계
  const t0 = Date.parse(snapshot.as_of) + 3600 * 1000;
  const okFetch = async () => new Response("x", { status: 200 });
  const failFetch = async () => { throw new Error("network down"); };

  // 4) 수집 실패 → 정적 폴백 (is_live:false · stale_fallback:true)
  resetTftMetaCacheForTests();
  const failRes = await getTftLiveMeta({
    nowMs: t0,
    env: {},
    staticPayload: snapshot,
    fetchImpl: failFetch,
  });
  ok("실패 폴백 is_live=false", failRes.payload.is_live === false);
  ok("실패 폴백 stale_fallback=true", failRes.payload.stale_fallback === true);
  ok("실패 폴백 source=static-snapshot", failRes.payload.source === "static-snapshot");
  ok("실패 폴백 status=stale-fallback", failRes.status === "stale-fallback", failRes.status);
  ok("실패 폴백 덱 수 유지", failRes.payload.decks.length === snapshot.decks.length);
  ok("실패 폴백에 가짜 수치 0 (avg 가 스냅샷과 동일)",
    failRes.payload.decks.every((d, i) => d.avg === snapshot.decks[i].avg));

  // 5) ?fresh=1 쿨다운 5분 — 방금 실패 시도 후에는 재수집하지 않는다
  let calls = 0;
  const countingFetch = async () => { calls += 1; return new Response("x", { status: 500 }); };
  const coolRes = await getTftLiveMeta({
    fresh: true,
    nowMs: t0 + 60 * 1000,
    env: {},
    staticPayload: snapshot,
    fetchImpl: countingFetch,
  });
  ok("쿨다운 중 ?fresh=1 재수집 안 함", calls === 0, calls);
  ok("쿨다운 남은 초 > 0", coolRes.cooldownRemainingSec > 0, coolRes.cooldownRemainingSec);
  ok("쿨다운 응답은 폴백", coolRes.payload.is_live === false && coolRes.payload.stale_fallback === true);

  // 쿨다운 경과 후 ?fresh=1 → 재수집 시도
  const afterRes = await getTftLiveMeta({
    fresh: true,
    nowMs: t0 + TFT_FRESH_COOLDOWN_MS + 1000,
    env: {},
    staticPayload: snapshot,
    fetchImpl: countingFetch,
  });
  ok("쿨다운 경과 후 ?fresh=1 재수집 시도", calls === 1, calls);
  ok("재수집 실패 시에도 폴백 유지", afterRes.payload.is_live === false && afterRes.payload.stale_fallback === true);

  // 6) RIOT_API_KEY 존재 시 Riot 어댑터 먼저 시도 (X-Riot-Token 헤더)
  resetTftMetaCacheForTests();
  const seen = [];
  const riotFetch = async (url, init) => {
    seen.push({ url: String(url), headers: init && init.headers });
    if (String(url).includes("api.riotgames.com")) return new Response("{}", { status: 401 });
    return new Response(sampleHtml, { status: 200 });
  };
  const riotRes = await getTftLiveMeta({
    nowMs: t0,
    env: { RIOT_API_KEY: "test-key-123" },
    staticPayload: snapshot,
    fetchImpl: riotFetch,
  });
  ok("RIOT_API_KEY 시 Riot 어댑터 먼저 호출", seen.length >= 1 && seen[0].url.includes("api.riotgames.com"), JSON.stringify(seen.map((s) => s.url)));
  ok("Riot 헤더 X-Riot-Token", seen[0].headers && seen[0].headers["X-Riot-Token"] === "test-key-123");
  ok("Riot 실패 시 OP.GG 폴백 호출", seen.length >= 2 && seen[1].url.includes("op.gg"), JSON.stringify(seen.map((s) => s.url)));
  ok("Riot 401 · OP.GG 샘플은 매칭 부족 → 폴백(가짜 수치 0)",
    riotRes.payload.is_live === false && riotRes.payload.stale_fallback === true);

  // RIOT_API_KEY 없으면 Riot 호출 없이 OP.GG 만
  resetTftMetaCacheForTests();
  seen.length = 0;
  await getTftLiveMeta({ nowMs: t0, env: {}, staticPayload: snapshot, fetchImpl: riotFetch });
  ok("RIOT_API_KEY 없으면 Riot 호출 안 함", seen.length === 1 && !seen[0].url.includes("riotgames.com"), JSON.stringify(seen.map((s) => s.url)));
  ok("OP.GG User-Agent 에 Pickle 없음", !String(seen[0].headers["User-Agent"]).toLowerCase().includes("pickle"));
} else {
  ok("opgg 캐시 스냅샷 존재", false, opggPath);
}

// ---------------------------------------------------------------- 7) 경과 시간·지연
const old = Date.parse(snapshot.as_of) + (TFT_STALE_AFTER_MIN + 5) * 60 * 1000;
const aged = withAge(snapshot, old);
ok("24시간 경과 is_stale=true", aged.is_stale === true);
ok("checked_age_min 증가", aged.checked_age_min >= TFT_STALE_AFTER_MIN, aged.checked_age_min);

console.log(`\n${passed} ok · exit=${process.exitCode || 0}`);
