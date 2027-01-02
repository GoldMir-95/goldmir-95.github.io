/**
 * 267-A LoL 최근 매치 요약 — Riot Match-V5 어댑터 (GET /api/lol/summoner 보강).
 *
 * 흐름 (RIOT_API_KEY 가 있을 때만 — 없으면 호출 0회 · configured:false 정직 폴백)
 *   1) Match-V5 ID 목록  GET https://{regional}.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?start=0&count=10
 *   2) Match-V5 상세     GET https://{regional}.api.riotgames.com/lol/match/v5/matches/{matchId}
 *      → 요청한 소환사(puuid) 참가자 행에서 챔피언 · 승패 · K/D/A · KDA · 큐 · 종료 시각만 옮긴다.
 *
 * 정직 규칙 (추측·가짜 전적 0건)
 *   · Riot 이 준 값만 옮긴다 — 상세 조회에 실패한 경기는 빼고 건수만 note 에 남긴다.
 *   · PUUID·API 키 값은 응답 본문·오류·로그 어디에도 넣지 않는다(서버 조회 키로만 사용).
 *   · KDA = (K + A) / max(1, D) 소수 둘째 자리 반올림(계산식은 응답 값에서 바로 유도).
 *   · 주력 챔피언 = 최다 출전(동률이면 승리 많은 순 · 이름순) — 최소 1판 이상일 때만.
 *   · 5분 서버 메모리 캐시(TTL 300초 · 인스턴스별 최선 노력).
 *
 * 하위 호환 (247-A 계약 유지)
 *   · getLolSummonerWithMatches 는 키 미설정 시 getLolSummoner 의 not_configured 페이로드를
 *     한 글자도 바꾸지 않고 그대로 돌려준다(matches 키 없음 · 가짜 전적 0건).
 *   · 키가 있으면 summoner 페이로드에 matches · match_summary · match_status · match_note 만
 *     더한다(기존 필드·의미 불변). Match-V5 조회가 실패해도 소환사·랭크 응답은 그대로 200 이다.
 */
import {
  getLolSummoner,
  riotGetJson,
  LOL_PLATFORM_ROUTING,
  LOL_RIOT_TIMEOUT_MS,
  LOL_SUMMONER_TTL_MS,
  type GetLolSummonerOptions,
  type LolSummonerErrorCode,
  type LolSummonerNotConfiguredPayload,
  type LolSummonerPayload,
} from "./riot-lol";

/** 최근 매치 요청 범위 — 지시: 최근 5~10판. */
export const LOL_MATCH_V5_DEFAULT_COUNT = 10;
export const LOL_MATCH_V5_MIN_COUNT = 5;
export const LOL_MATCH_V5_MAX_COUNT = 10;
export const LOL_MATCH_V5_SOURCE = "riot-api-match-v5";
export const LOL_MATCH_V5_CACHE_MAX_ENTRIES = 200;

export interface LolMatchSummary {
  match_id: string;
  champion: string;
  win: boolean;
  kills: number;
  deaths: number;
  assists: number;
  kda: number;
  queue_id: number | null;
  played_at: string | null;
  duration_min: number | null;
}

export interface LolMatchChampionStat {
  champion: string;
  games: number;
  wins: number;
}

export interface LolMatchAggregate {
  games: number;
  wins: number;
  losses: number;
  win_rate: number;
  avg_kda: number;
  main_champion: string;
  champions: LolMatchChampionStat[];
}

export interface LolRecentMatchesPayload {
  ok: true;
  configured: true;
  region: string;
  regional_routing: string;
  count: number;
  matches: LolMatchSummary[];
  summary: LolMatchAggregate | null;
  source: typeof LOL_MATCH_V5_SOURCE;
  fetched_at: string;
  cache_ttl_sec: number;
  note: string;
}

export interface LolRecentMatchesNotConfiguredPayload {
  ok: true;
  configured: false;
  region: string;
  count: 0;
  matches: LolMatchSummary[];
  summary: null;
  source: null;
  reason: "riot_api_key_missing";
  note: string;
}

export type LolRecentMatchesOutcome =
  | { kind: "ok"; payload: LolRecentMatchesPayload; cacheHit: boolean }
  | { kind: "not_configured"; payload: LolRecentMatchesNotConfiguredPayload }
  | { kind: "error"; status: number; error: LolSummonerErrorCode; retryAfterSec?: number; riotStatus?: number };

export interface LolSummonerWithMatchesPayload extends LolSummonerPayload {
  matches: LolMatchSummary[];
  match_summary: LolMatchAggregate | null;
  match_status: "ok" | "not_configured" | LolSummonerErrorCode;
  match_note: string;
}

export type LolSummonerWithMatchesOutcome =
  | { kind: "ok"; payload: LolSummonerWithMatchesPayload; cacheHit: boolean }
  | { kind: "not_configured"; payload: LolSummonerNotConfiguredPayload }
  | { kind: "error"; status: number; error: LolSummonerErrorCode; retryAfterSec?: number; riotStatus?: number };

// --------------------------------------------------------------------------- #
// 정규화 — Riot 이 준 필드만 옮긴다(없으면 null · 지어내지 않음)
// --------------------------------------------------------------------------- #
function numOrNull(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function strOrNull(v: unknown): string | null {
  return typeof v === "string" && v.length > 0 ? v : null;
}

function isoFromMs(v: unknown): string | null {
  const ms = numOrNull(v);
  if (ms === null || ms <= 0) return null;
  const d = new Date(ms);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

/** 최근 매치 수 요청을 5~10판 범위로 고정한다(기본 10). */
export function clampMatchCount(count?: number | null): number {
  if (typeof count !== "number" || !Number.isFinite(count)) return LOL_MATCH_V5_DEFAULT_COUNT;
  const n = Math.floor(count);
  return Math.min(LOL_MATCH_V5_MAX_COUNT, Math.max(LOL_MATCH_V5_MIN_COUNT, n));
}

export function normalizeMatchIds(raw: unknown): string[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter((id): id is string => typeof id === "string" && id.length > 0);
}

/**
 * Match-V5 상세 응답 1건 → 요약 1건. 요청한 소환사 참가자 행을 찾지 못하거나
 * 승패·K/D/A·챔피언이 없으면 null(가짜 값 생성 금지).
 */
export function normalizeMatchSummary(
  raw: unknown,
  riotPuuid: string,
  matchId: string,
): LolMatchSummary | null {
  if (raw === null || typeof raw !== "object") return null;
  const info = (raw as Record<string, unknown>).info;
  if (info === null || typeof info !== "object") return null;
  const infoObj = info as Record<string, unknown>;
  const participants = infoObj.participants;
  if (!Array.isArray(participants)) return null;
  let me: Record<string, unknown> | null = null;
  for (const p of participants) {
    if (p !== null && typeof p === "object" && (p as Record<string, unknown>).puuid === riotPuuid) {
      me = p as Record<string, unknown>;
      break;
    }
  }
  if (!me) return null;
  const champion = strOrNull(me.championName);
  const kills = numOrNull(me.kills);
  const deaths = numOrNull(me.deaths);
  const assists = numOrNull(me.assists);
  if (!champion || typeof me.win !== "boolean" || kills === null || deaths === null || assists === null) {
    return null;
  }
  const kda = Math.round(((kills + assists) / Math.max(1, deaths)) * 100) / 100;
  const durationSec = numOrNull(infoObj.gameDuration);
  const queueId = numOrNull(infoObj.queueId);
  return {
    match_id: matchId,
    champion,
    win: me.win,
    kills,
    deaths,
    assists,
    kda,
    queue_id: queueId === null ? null : Math.trunc(queueId),
    played_at: isoFromMs(infoObj.gameEndTimestamp) ?? isoFromMs(infoObj.gameCreation),
    duration_min: durationSec === null ? null : Math.round((durationSec / 60) * 10) / 10,
  };
}

/** 최근 매치 목록 → 승패·평균 KDA·주력 챔피언 집계(0판이면 null). */
export function aggregateMatchSummaries(matches: LolMatchSummary[]): LolMatchAggregate | null {
  if (matches.length === 0) return null;
  const byChampion = new Map<string, { games: number; wins: number }>();
  let wins = 0;
  let kdaSum = 0;
  for (const m of matches) {
    if (m.win) wins += 1;
    kdaSum += m.kda;
    const cur = byChampion.get(m.champion) ?? { games: 0, wins: 0 };
    cur.games += 1;
    if (m.win) cur.wins += 1;
    byChampion.set(m.champion, cur);
  }
  const championStats: LolMatchChampionStat[] = [...byChampion.entries()]
    .map(([champion, s]) => ({ champion, games: s.games, wins: s.wins }))
    .sort((a, b) => b.games - a.games || b.wins - a.wins || a.champion.localeCompare(b.champion));
  const games = matches.length;
  return {
    games,
    wins,
    losses: games - wins,
    win_rate: Math.round((wins / games) * 100) / 100,
    avg_kda: Math.round((kdaSum / games) * 100) / 100,
    main_champion: championStats[0].champion,
    champions: championStats,
  };
}

// --------------------------------------------------------------------------- #
// 서버 메모리 캐시 (TTL 5분 · 인스턴스별)
// --------------------------------------------------------------------------- #
interface MatchCacheEntry {
  payload: LolRecentMatchesPayload;
  fetchedAt: number;
}

const matchesCache = new Map<string, MatchCacheEntry>();

function matchCacheKey(regional: string, riotPuuid: string, count: number): string {
  return `${regional}:${riotPuuid}:${count}`;
}

export function resetLolMatchesCacheForTests(): void {
  matchesCache.clear();
}

export function peekLolMatchesCacheForTests(): Array<{ key: string; fetchedAt: number }> {
  return [...matchesCache.entries()].map(([key, v]) => ({ key, fetchedAt: v.fetchedAt }));
}

function rememberMatchCache(key: string, entry: MatchCacheEntry): void {
  if (matchesCache.has(key)) matchesCache.delete(key);
  matchesCache.set(key, entry);
  while (matchesCache.size > LOL_MATCH_V5_CACHE_MAX_ENTRIES) {
    const oldest = matchesCache.keys().next().value;
    if (oldest === undefined) break;
    matchesCache.delete(oldest);
  }
}

// --------------------------------------------------------------------------- #
// Match-V5 조회
// --------------------------------------------------------------------------- #
export interface GetLolRecentMatchesOptions {
  /** 서버 내부 조회 키 — 응답에 넣지 않는다. */
  riotPuuid: string;
  region: string;
  env: Record<string, string | undefined>;
  count?: number;
  nowMs?: number;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
  bypassCache?: boolean;
}

/**
 * 최근 5~10판 매치 요약 — Match-V5 ID 목록 → 상세(참가자 행) → 요약.
 * RIOT_API_KEY 미설정 시 fetch 0회로 configured:false 를 돌려준다.
 */
export async function getLolRecentMatches(
  opts: GetLolRecentMatchesOptions,
): Promise<LolRecentMatchesOutcome> {
  const now = opts.nowMs ?? Date.now();
  const apiKey = (opts.env.RIOT_API_KEY || "").trim();
  const count = clampMatchCount(opts.count);
  if (!apiKey) {
    return {
      kind: "not_configured",
      payload: {
        ok: true,
        configured: false,
        region: opts.region,
        count: 0,
        matches: [],
        summary: null,
        source: null,
        reason: "riot_api_key_missing",
        note: "RIOT_API_KEY 가 설정되지 않아 Match-V5 를 호출하지 않았습니다 — 최근 매치 요약은 제공하지 않습니다(추측 0).",
      },
    };
  }
  const regional = LOL_PLATFORM_ROUTING[opts.region];
  if (!regional) {
    return { kind: "error", status: 400, error: "invalid_region" };
  }
  const key = matchCacheKey(regional, opts.riotPuuid, count);
  if (!opts.bypassCache) {
    const hit = matchesCache.get(key);
    if (hit && now - hit.fetchedAt >= 0 && now - hit.fetchedAt < LOL_SUMMONER_TTL_MS) {
      return { kind: "ok", cacheHit: true, payload: hit.payload };
    }
    if (hit) matchesCache.delete(key);
  }

  const fetchImpl = opts.fetchImpl ?? fetch;
  const timeoutMs = opts.timeoutMs ?? LOL_RIOT_TIMEOUT_MS;

  const idsUrl =
    `https://${regional}.api.riotgames.com/lol/match/v5/matches/by-puuid/` +
    `${encodeURIComponent(opts.riotPuuid)}/ids?start=0&count=${count}`;
  const idsRes = await riotGetJson(idsUrl, apiKey, fetchImpl, timeoutMs);
  if ("network" in idsRes) {
    return {
      kind: "error",
      status: idsRes.network === "timeout" ? 504 : 502,
      error: idsRes.network === "timeout" ? "upstream_timeout" : "upstream_network_error",
    };
  }
  if (idsRes.status === 429) {
    return { kind: "error", status: 429, error: "rate_limited", retryAfterSec: idsRes.retryAfterSec ?? undefined, riotStatus: 429 };
  }
  if (idsRes.status === 401 || idsRes.status === 403) {
    return { kind: "error", status: 502, error: "riot_auth_failed", riotStatus: idsRes.status };
  }
  if (idsRes.status < 200 || idsRes.status >= 300) {
    return { kind: "error", status: 502, error: "upstream_http_error", riotStatus: idsRes.status };
  }

  const matchIds = normalizeMatchIds(idsRes.body).slice(0, count);
  let detailFailed = 0;
  const results = await Promise.all(
    matchIds.map(async (matchId) => {
      const detailUrl =
        `https://${regional}.api.riotgames.com/lol/match/v5/matches/${encodeURIComponent(matchId)}`;
      const res = await riotGetJson(detailUrl, apiKey, fetchImpl, timeoutMs);
      if ("network" in res || res.status < 200 || res.status >= 300) {
        detailFailed += 1;
        return null;
      }
      const summary = normalizeMatchSummary(res.body, opts.riotPuuid, matchId);
      if (!summary) {
        detailFailed += 1;
        return null;
      }
      return summary;
    }),
  );
  const matches = results.filter((m): m is LolMatchSummary => m !== null);
  const summary = aggregateMatchSummaries(matches);
  const note = detailFailed > 0
    ? `Riot Match-V5 실측 응답 — 최근 ${matchIds.length}판 중 ${matches.length}판 요약(상세 ${detailFailed}건 조회 실패로 제외 · 추측 0). PUUID 는 응답에 넣지 않습니다.`
    : `Riot Match-V5 실측 응답 그대로 — 최근 ${matches.length}판 요약(승패·KDA·주력 챔피언 · 추측 0). PUUID 는 응답에 넣지 않습니다.`;
  const payload: LolRecentMatchesPayload = {
    ok: true,
    configured: true,
    region: opts.region,
    regional_routing: regional,
    count: matches.length,
    matches,
    summary,
    source: LOL_MATCH_V5_SOURCE,
    fetched_at: new Date(now).toISOString(),
    cache_ttl_sec: Math.round(LOL_SUMMONER_TTL_MS / 1000),
    note,
  };
  rememberMatchCache(key, { payload, fetchedAt: now });
  return { kind: "ok", payload, cacheHit: false };
}

// --------------------------------------------------------------------------- #
// /api/lol/summoner 용 결합 어댑터
// --------------------------------------------------------------------------- #
export interface GetLolSummonerWithMatchesOptions extends GetLolSummonerOptions {
  matchCount?: number;
}

/**
 * 소환사 조회(247-A 계약 그대로) + 키가 있을 때만 최근 매치 요약을 얹는다.
 * · not_configured / error 는 getLolSummoner 결과를 그대로 돌려준다(하위 호환 100%).
 * · Match-V5 조회 실패는 소환사 응답을 깨지 않고 match_status·빈 목록으로 정직하게 표시한다.
 */
export async function getLolSummonerWithMatches(
  opts: GetLolSummonerWithMatchesOptions,
): Promise<LolSummonerWithMatchesOutcome> {
  const base = await getLolSummoner(opts);
  if (base.kind === "not_configured") return base;
  if (base.kind === "error") return base;

  const matchesOutcome = await getLolRecentMatches({
    riotPuuid: base.riotPuuid,
    region: opts.region,
    env: opts.env,
    count: opts.matchCount,
    nowMs: opts.nowMs,
    fetchImpl: opts.fetchImpl,
    timeoutMs: opts.timeoutMs,
  });

  if (matchesOutcome.kind === "ok") {
    const payload: LolSummonerWithMatchesPayload = {
      ...base.payload,
      matches: matchesOutcome.payload.matches,
      match_summary: matchesOutcome.payload.summary,
      match_status: "ok",
      match_note: matchesOutcome.payload.note,
    };
    return { kind: "ok", payload, cacheHit: base.cacheHit };
  }

  const status: "not_configured" | LolSummonerErrorCode =
    matchesOutcome.kind === "not_configured" ? "not_configured" : matchesOutcome.error;
  const note = matchesOutcome.kind === "not_configured"
    ? "RIOT_API_KEY 가 설정되지 않아 최근 매치를 조회하지 않았습니다(추측 0)."
    : `Match-V5 조회 실패(${matchesOutcome.error}) — 최근 매치 요약은 표시하지 않습니다(추측 0).`;
  const payload: LolSummonerWithMatchesPayload = {
    ...base.payload,
    matches: [],
    match_summary: null,
    match_status: status,
    match_note: note,
  };
  return { kind: "ok", payload, cacheHit: base.cacheHit };
}
