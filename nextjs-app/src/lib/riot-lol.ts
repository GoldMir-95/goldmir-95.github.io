/**
 * 247-A LoL 전적검색 입구 — Riot 공식 API 서버 모듈 (GET /api/lol/summoner 가 사용).
 *
 * 흐름 (RIOT_API_KEY 가 있을 때만 — 없으면 호출 자체를 하지 않고 configured:false 정직 폴백)
 *   1) Account-v1   GET https://{regional}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}
 *                   → puuid · gameName · tagLine (Riot ID 의 정본 표기)
 *   2) Summoner-v4  GET https://{platform}.api.riotgames.com/lol/summoner/v4/summoners/by-puuid/{puuid}
 *                   → summonerLevel · profileIconId · revisionDate
 *   3) League-v4    GET https://{platform}.api.riotgames.com/lol/league/v4/entries/by-puuid/{puuid}
 *                   → 랭크 큐별 tier · rank · leaguePoints · wins · losses
 *   (regional = platform 을 묶은 라우팅 값: kr/jp1→asia · na1/br1/la1/la2→americas · euw1/eun1/tr1/ru→europe · oc1/ph2/sg2/th2/tw2/vn2→sea)
 *
 * 정직 규칙 (추측·가짜 전적 0건)
 *   · Riot 이 준 값만 옮긴다. 응답에 없는 지표는 만들지 않는다(예: MMR·숨은 레이팅은 Riot 이 주지 않는다).
 *   · puuid 는 서버 조회 키로만 쓴다 — 응답 본문에는 넣지 않는다.
 *   · API 키 값은 응답·오류·로그 어디에도 넣지 않는다.
 *   · 5분 서버 메모리 캐시(TTL 300초 · 인스턴스별 최선 노력) + CDN 은 s-maxage=300, stale-while-revalidate=600.
 */
export const LOL_SUMMONER_CACHE_CONTROL = "public, s-maxage=300, stale-while-revalidate=600";
export const LOL_SUMMONER_NO_STORE = "no-store";
/** 서버 메모리 캐시 TTL — CDN s-maxage=300 과 같은 값. */
export const LOL_SUMMONER_TTL_MS = 5 * 60 * 1000;
/** Riot 호출 타임아웃. */
export const LOL_RIOT_TIMEOUT_MS = 6500;
/** 캐시가 들고 있는 최대 항목 수(초과 시 가장 오래된 항목부터 제거). */
export const LOL_SUMMONER_CACHE_MAX_ENTRIES = 200;

/** 정확한 Origin 화이트리스트 — 와일드카드 금지 (247-A 지시: tierq.pages.dev · tierq.vercel.app). */
export const LOL_SUMMONER_CORS_ALLOWED_ORIGINS: readonly string[] = [
  "https://tierq.pages.dev",
  "https://tierq.vercel.app",
];
export const LOL_SUMMONER_CORS_ALLOW_METHODS = "GET, OPTIONS";
export const LOL_SUMMONER_CORS_ALLOW_HEADERS = "Content-Type";
export const LOL_SUMMONER_CORS_MAX_AGE = "86400";

export const LOL_SUMMONER_SECURITY_HEADERS: Readonly<Record<string, string>> = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "SAMEORIGIN",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Content-Security-Policy": "default-src 'none'; frame-ancestors 'self'",
};

/** 플랫폼(region) → Account-v1 지역(regional) 라우팅 값. 화이트리스트 밖 region 은 400. */
export const LOL_PLATFORM_ROUTING: Readonly<Record<string, string>> = {
  kr: "asia",
  jp1: "asia",
  na1: "americas",
  br1: "americas",
  la1: "americas",
  la2: "americas",
  euw1: "europe",
  eun1: "europe",
  tr1: "europe",
  ru: "europe",
  oc1: "sea",
  ph2: "sea",
  sg2: "sea",
  th2: "sea",
  tw2: "sea",
  vn2: "sea",
};
export const LOL_SUPPORTED_REGIONS: readonly string[] = Object.keys(LOL_PLATFORM_ROUTING);
export const LOL_DEFAULT_REGION = "kr";

export interface LolRiotId {
  gameName: string;
  tagLine: string;
}

/** "Name#TAG" → { gameName, tagLine } · 형식 위반이면 null. */
export function parseRiotId(raw: string | null | undefined): LolRiotId | null {
  if (typeof raw !== "string") return null;
  const trimmed = raw.trim();
  if (trimmed.length === 0 || trimmed.length > 40) return null;
  const hash = trimmed.lastIndexOf("#");
  if (hash <= 0 || hash === trimmed.length - 1) return null;
  const gameName = trimmed.slice(0, hash).trim();
  const tagLine = trimmed.slice(hash + 1).trim();
  if (gameName.length < 1 || gameName.length > 16) return null;
  if (tagLine.length < 1 || tagLine.length > 8) return null;
  if (!/^[A-Za-z0-9]+$/.test(tagLine)) return null;
  // 제어문자·줄바꿈 금지 (Riot ID 게임 이름에 쓸 수 있는 문자만 — 공백 포함 이름은 실제로 존재한다)
  if (/[\u0000-\u001f\u007f]/.test(gameName)) return null;
  return { gameName, tagLine };
}

/** "kr" · "KR " → "kr" (지원 지역만) · 그 밖이면 null. */
export function normalizeRegion(raw: string | null | undefined): string | null {
  if (typeof raw !== "string") return null;
  const region = raw.trim().toLowerCase();
  if (region.length === 0) return LOL_DEFAULT_REGION;
  return Object.prototype.hasOwnProperty.call(LOL_PLATFORM_ROUTING, region) ? region : null;
}

export function riotIdLabel(id: LolRiotId): string {
  return `${id.gameName}#${id.tagLine}`;
}

export interface LolSummonerLeagueEntry {
  queue_type: string;
  tier: string;
  rank: string;
  league_points: number;
  wins: number;
  losses: number;
  hot_streak: boolean;
}

export interface LolSummonerAccount {
  game_name: string;
  tag_line: string;
}

export interface LolSummonerProfile {
  level: number | null;
  profile_icon_id: number | null;
  revision_date: number | null;
}

export interface LolSummonerPayload {
  ok: true;
  configured: true;
  region: string;
  regional_routing: string;
  riot_id: LolRiotId & { display: string };
  account: LolSummonerAccount;
  summoner: LolSummonerProfile;
  leagues: LolSummonerLeagueEntry[];
  source: "riot-api";
  fetched_at: string;
  cache_ttl_sec: number;
  stale_while_revalidate_sec: number;
  note: string;
}

export interface LolSummonerNotConfiguredPayload {
  ok: true;
  configured: false;
  region: string;
  riot_id: LolRiotId & { display: string };
  account: null;
  summoner: null;
  leagues: LolSummonerLeagueEntry[];
  source: null;
  reason: "riot_api_key_missing";
  note: string;
}

export type LolSummonerErrorCode =
  | "invalid_riot_id"
  | "invalid_region"
  | "method_not_allowed"
  | "origin_not_allowed"
  | "summoner_not_found"
  | "rate_limited"
  | "riot_auth_failed"
  | "upstream_timeout"
  | "upstream_network_error"
  | "upstream_http_error"
  | "internal_error";

export interface LolSummonerErrorPayload {
  ok: false;
  configured?: boolean;
  error: LolSummonerErrorCode;
  status?: number;
}

export type LolSummonerOutcome =
  | { kind: "ok"; payload: LolSummonerPayload; cacheHit: boolean; riotPuuid: string }
  | { kind: "not_configured"; payload: LolSummonerNotConfiguredPayload }
  | { kind: "error"; status: number; error: LolSummonerErrorCode; retryAfterSec?: number; riotStatus?: number };

// --------------------------------------------------------------------------- #
// Riot 응답 정규화 (Riot 이 준 필드만 옮긴다 — 없으면 null, 지어내지 않음)
// --------------------------------------------------------------------------- #
function asNumOrNull(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function asStr(v: unknown): string | null {
  return typeof v === "string" && v.length > 0 ? v : null;
}

export function normalizeLeagueEntries(raw: unknown): LolSummonerLeagueEntry[] {
  if (!Array.isArray(raw)) return [];
  const out: LolSummonerLeagueEntry[] = [];
  for (const item of raw) {
    if (item === null || typeof item !== "object") continue;
    const e = item as Record<string, unknown>;
    const queueType = asStr(e.queueType);
    const tier = asStr(e.tier);
    const rank = asStr(e.rank);
    if (!queueType || !tier || !rank) continue;
    out.push({
      queue_type: queueType,
      tier,
      rank,
      league_points: asNumOrNull(e.leaguePoints) ?? 0,
      wins: asNumOrNull(e.wins) ?? 0,
      losses: asNumOrNull(e.losses) ?? 0,
      hot_streak: e.hotStreak === true,
    });
  }
  return out;
}

// --------------------------------------------------------------------------- #
// 서버 메모리 캐시 (TTL 5분 · 인스턴스별)
// --------------------------------------------------------------------------- #
interface CacheEntry {
  payload: LolSummonerPayload;
  fetchedAt: number;
  /** 서버 내부 전용 — Match-V5 조회 키. 응답 payload 에는 넣지 않는다. */
  riotPuuid: string;
}

const summonerCache = new Map<string, CacheEntry>();

function cacheKey(region: string, id: LolRiotId): string {
  return `${region}:${id.gameName.toLowerCase()}#${id.tagLine.toLowerCase()}`;
}

/** 테스트용 캐시 초기화. */
export function resetLolSummonerCacheForTests(): void {
  summonerCache.clear();
}

/** 테스트용 캐시 읽기(읽기 전용 사본). */
export function peekLolSummonerCacheForTests(): Array<{ key: string; fetchedAt: number }> {
  return [...summonerCache.entries()].map(([key, v]) => ({ key, fetchedAt: v.fetchedAt }));
}

function rememberInCache(key: string, entry: CacheEntry): void {
  if (summonerCache.has(key)) summonerCache.delete(key);
  summonerCache.set(key, entry);
  while (summonerCache.size > LOL_SUMMONER_CACHE_MAX_ENTRIES) {
    const oldest = summonerCache.keys().next().value;
    if (oldest === undefined) break;
    summonerCache.delete(oldest);
  }
}

// --------------------------------------------------------------------------- #
// Riot 호출
// --------------------------------------------------------------------------- #
const LOL_USER_AGENT = "TIERQ-LoL-Summoner/247A (https://tierq.pages.dev)";

export async function riotGetJson(
  url: string,
  apiKey: string,
  fetchImpl: typeof fetch,
  timeoutMs: number,
): Promise<{ status: number; body: unknown; retryAfterSec: number | null } | { network: "timeout" | "error" }> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetchImpl(url, {
      method: "GET",
      headers: {
        "X-Riot-Token": apiKey,
        Accept: "application/json",
        "User-Agent": LOL_USER_AGENT,
      },
      signal: controller.signal,
    });
    const retryAfter = res.headers?.get?.("retry-after") ?? null;
    const retryAfterSec = retryAfter !== null && /^\d+$/.test(retryAfter) ? Number(retryAfter) : null;
    let body: unknown = null;
    const text = await res.text().catch(() => "");
    if (text) {
      try {
        body = JSON.parse(text);
      } catch {
        body = null;
      }
    }
    return { status: res.status, body, retryAfterSec };
  } catch (err: unknown) {
    const name = (err as { name?: string } | null)?.name;
    return { network: name === "AbortError" ? "timeout" : "error" };
  } finally {
    clearTimeout(timer);
  }
}

export interface GetLolSummonerOptions {
  id: LolRiotId;
  region: string;
  env: Record<string, string | undefined>;
  nowMs?: number;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
  /** 테스트용 — 메모리 캐시 무시. */
  bypassCache?: boolean;
}

/**
 * LoL 소환사 1명 조회 — Account-v1 → Summoner-v4 → League-v4.
 * RIOT_API_KEY 미설정 시 fetch 를 한 번도 호출하지 않고 configured:false 를 돌려준다(추측 0).
 */
export async function getLolSummoner(opts: GetLolSummonerOptions): Promise<LolSummonerOutcome> {
  const { id, region } = opts;
  const now = opts.nowMs ?? Date.now();
  const display = riotIdLabel(id);
  const regional = LOL_PLATFORM_ROUTING[region];

  const apiKey = (opts.env.RIOT_API_KEY || "").trim();
  if (!apiKey) {
    return {
      kind: "not_configured",
      payload: {
        ok: true,
        configured: false,
        region,
        riot_id: { ...id, display },
        account: null,
        summoner: null,
        leagues: [],
        source: null,
        reason: "riot_api_key_missing",
        note:
          "RIOT_API_KEY 가 설정되지 않아 Riot API 를 호출하지 않았습니다 — 소환사 정보·전적은 제공하지 않습니다(추측 0).",
      },
    };
  }
  if (!regional) {
    return { kind: "error", status: 400, error: "invalid_region" };
  }

  const key = cacheKey(region, id);
  if (!opts.bypassCache) {
    const hit = summonerCache.get(key);
    if (hit && now - hit.fetchedAt >= 0 && now - hit.fetchedAt < LOL_SUMMONER_TTL_MS) {
      return {
        kind: "ok",
        cacheHit: true,
        payload: { ...hit.payload, fetched_at: new Date(hit.fetchedAt).toISOString() },
        riotPuuid: hit.riotPuuid,
      };
    }
    if (hit) summonerCache.delete(key);
  }

  const fetchImpl = opts.fetchImpl ?? fetch;
  const timeoutMs = opts.timeoutMs ?? LOL_RIOT_TIMEOUT_MS;

  const accountUrl =
    `https://${regional}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/` +
    `${encodeURIComponent(id.gameName)}/${encodeURIComponent(id.tagLine)}`;
  const acc = await riotGetJson(accountUrl, apiKey, fetchImpl, timeoutMs);
  if ("network" in acc) {
    return {
      kind: "error",
      status: acc.network === "timeout" ? 504 : 502,
      error: acc.network === "timeout" ? "upstream_timeout" : "upstream_network_error",
    };
  }
  if (acc.status === 404) return { kind: "error", status: 404, error: "summoner_not_found", riotStatus: 404 };
  if (acc.status === 429) {
    return { kind: "error", status: 429, error: "rate_limited", retryAfterSec: acc.retryAfterSec ?? undefined, riotStatus: 429 };
  }
  if (acc.status === 401 || acc.status === 403) {
    return { kind: "error", status: 502, error: "riot_auth_failed", riotStatus: acc.status };
  }
  if (acc.status < 200 || acc.status >= 300) {
    return { kind: "error", status: 502, error: "upstream_http_error", riotStatus: acc.status };
  }
  const accBody = (acc.body ?? {}) as Record<string, unknown>;
  const puuid = asStr(accBody.puuid);
  if (!puuid) {
    return { kind: "error", status: 502, error: "upstream_http_error", riotStatus: acc.status };
  }

  const summonerUrl = `https://${region}.api.riotgames.com/lol/summoner/v4/summoners/by-puuid/${encodeURIComponent(puuid)}`;
  const summonerRes = await riotGetJson(summonerUrl, apiKey, fetchImpl, timeoutMs);
  if ("network" in summonerRes) {
    return {
      kind: "error",
      status: summonerRes.network === "timeout" ? 504 : 502,
      error: summonerRes.network === "timeout" ? "upstream_timeout" : "upstream_network_error",
    };
  }
  if (summonerRes.status === 429) {
    return { kind: "error", status: 429, error: "rate_limited", retryAfterSec: summonerRes.retryAfterSec ?? undefined, riotStatus: 429 };
  }
  if (summonerRes.status === 401 || summonerRes.status === 403) {
    return { kind: "error", status: 502, error: "riot_auth_failed", riotStatus: summonerRes.status };
  }
  if (summonerRes.status < 200 || summonerRes.status >= 300) {
    return { kind: "error", status: 502, error: "upstream_http_error", riotStatus: summonerRes.status };
  }
  const sumBody = (summonerRes.body ?? {}) as Record<string, unknown>;

  // League-v4 는 랭크가 없으면 빈 배열 [] — 오류가 아니다.
  const leagueUrl = `https://${region}.api.riotgames.com/lol/league/v4/entries/by-puuid/${encodeURIComponent(puuid)}`;
  const leagueRes = await riotGetJson(leagueUrl, apiKey, fetchImpl, timeoutMs);
  let leagues: LolSummonerLeagueEntry[] = [];
  let partial = false;
  if ("network" in leagueRes) {
    if (leagueRes.network === "timeout") {
      return { kind: "error", status: 504, error: "upstream_timeout" };
    }
    partial = true;
  } else if (leagueRes.status === 429) {
    return { kind: "error", status: 429, error: "rate_limited", retryAfterSec: leagueRes.retryAfterSec ?? undefined, riotStatus: 429 };
  } else if (leagueRes.status === 401 || leagueRes.status === 403) {
    return { kind: "error", status: 502, error: "riot_auth_failed", riotStatus: leagueRes.status };
  } else if (leagueRes.status >= 200 && leagueRes.status < 300) {
    leagues = normalizeLeagueEntries(leagueRes.body);
  } else {
    partial = true;
  }

  const payload: LolSummonerPayload = {
    ok: true,
    configured: true,
    region,
    regional_routing: regional,
    riot_id: { ...id, display },
    account: {
      game_name: asStr(accBody.gameName) ?? id.gameName,
      tag_line: asStr(accBody.tagLine) ?? id.tagLine,
    },
    summoner: {
      level: asNumOrNull(sumBody.summonerLevel),
      profile_icon_id: asNumOrNull(sumBody.profileIconId),
      revision_date: asNumOrNull(sumBody.revisionDate),
    },
    leagues,
    source: "riot-api",
    fetched_at: new Date(now).toISOString(),
    cache_ttl_sec: Math.round(LOL_SUMMONER_TTL_MS / 1000),
    stale_while_revalidate_sec: 600,
    note: partial
      ? "Riot API 실측 응답 — 다만 League-v4 조회가 일시 실패해 랭크 정보는 비어 있습니다(추측 0)."
      : "Riot API 실측 응답 그대로 — 가공·추정 0. PUUID 는 응답에 넣지 않습니다.",
  };

  rememberInCache(key, { payload, fetchedAt: now, riotPuuid: puuid });
  return { kind: "ok", payload, cacheHit: false, riotPuuid: puuid };
}
