/**
 * 175-A GET /api/search/unified?q=...&game=...&limit=... — 3대 허브 + 도구 15종 통합 초성 검색 API.
 *
 * 계약
 *   · q      필수. 정규화(제어문자 정리 → 80자 상한 → PII 12패턴 차단) 후 초성·띄어쓰기 무시 3단계 랭킹.
 *   · game   선택. UNIFIED_GAME_FILTERS(lol·tft·silver-palace·codes·tools + 도구/쿠폰 하위 허브) 또는 all.
 *   · limit  선택. 1~50 정수, 기본 20.
 *   · 응답 200: { ok:true, schema_version, query, game, limit, total, count, took_ms, results[], groups[], sources[] }.
 *   · 400: missing_query · query_too_long · pii_not_allowed · invalid_game · invalid_limit.
 *   · 429: rate_limited + Retry-After(분당 30회 · 일당 3000회, 버킷 키는 IP 의 SHA-256 해시 · 메모리 전용).
 *   · 모든 응답: Cache-Control · X-Content-Type-Options · Referrer-Policy · X-Frame-Options ·
 *     Permissions-Policy · Content-Security-Policy. 200 만 public 캐시(30초 + SWR 120초), 나머지는 no-store.
 *
 * PII 미저장
 *   · 검색어를 DB·파일·로그 어디에도 쓰지 않는다(analytics 호출 없음 · console 없음 · 파일 쓰기 없음).
 *   · PII 로 판정된 q 는 400 pii_not_allowed 로 거부하고 응답 본문에 원문을 돌려주지 않는다.
 *   · 레이트 리밋 버킷 키는 IP 원문이 아니라 즉시 SHA-256 해시한 값이며 프로세스 메모리에만 존재한다.
 */
import { NextResponse } from "next/server";
import { createHash } from "node:crypto";
import {
  getUnifiedSearchIndex,
  isUnifiedGameFilter,
  parseUnifiedQuery,
  registerBundledUnifiedRawFiles,
  searchUnifiedIndex,
  UNIFIED_DEFAULT_LIMIT,
  UNIFIED_GAME_FILTERS,
  UNIFIED_MAX_LIMIT,
  UNIFIED_MAX_QUERY_LEN,
  UNIFIED_SEARCH_SCHEMA_VERSION,
} from "@/lib/unified-search";
import { BUNDLED_UNIFIED_RAW_FILES } from "@/lib/unified-search-bundled";
import type { ApiErrorResponse } from "@/lib/types";

registerBundledUnifiedRawFiles(BUNDLED_UNIFIED_RAW_FILES);

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export const UNIFIED_RATE_LIMIT_PER_MINUTE = 30;
export const UNIFIED_RATE_LIMIT_PER_DAY = 3000;
export const UNIFIED_RATE_WINDOW_SECONDS = 60;
export const UNIFIED_RATE_DAY_SECONDS = 86400;
export const UNIFIED_SEARCH_CACHE_CONTROL = "public, max-age=30, stale-while-revalidate=120";
export const UNIFIED_SEARCH_NO_STORE = "no-store";

/** 모든 응답에 붙는 보안 헤더(next.config 의 /api/* 헤더와 같은 값 + API 전용 CSP). */
export const UNIFIED_SECURITY_HEADERS: Readonly<Record<string, string>> = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "SAMEORIGIN",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Content-Security-Policy": "default-src 'none'; frame-ancestors 'self'",
};

// --------------------------------------------------------------------------- 207-A CORS
/** 207-A: 정적 검색 UI(GitHub Pages)가 이 통합검색을 부를 수 있는 정확한 Origin 화이트리스트 — 와일드카드 금지. */
export const UNIFIED_CORS_ALLOWED_ORIGINS: readonly string[] = [
  "https://goldmir-95.github.io",
  "https://goldmir-95-github-io.vercel.app",
  "http://localhost:3000",
  // TIERQ 전환 준비(병행 유지) — Cloudflare Pages(tierq.pages.dev) → Vercel(tierq-api.vercel.app).
  "https://tierq.pages.dev",
  "https://tierq-api.vercel.app",
];
export const UNIFIED_CORS_ALLOW_METHODS = "GET, OPTIONS";
export const UNIFIED_CORS_ALLOW_HEADERS = "Content-Type";
export const UNIFIED_CORS_MAX_AGE = "86400";

/** 207-A: 허용 Origin 에만 Access-Control-Allow-Origin 을 돌려주고 모든 응답에 Vary: Origin 을 붙인다(그 밖은 ACAO 없음). */
function unifiedCorsHeaders(request: Request): Record<string, string> {
  const origin = request.headers.get("origin");
  if (origin !== null && (UNIFIED_CORS_ALLOWED_ORIGINS as readonly string[]).includes(origin)) {
    return { "Access-Control-Allow-Origin": origin, Vary: "Origin" };
  }
  return { Vary: "Origin" };
}

// --------------------------------------------------------------------------- 레이트 리밋(메모리 전용 · IP 원문 미저장)
const rateBuckets = new Map<string, number[]>();
const RATE_KEY_PREFIX = "nexa-unified-search-rate:v1:";
const RATE_KEY_SALT = "unified-search-rate";

/** 테스트용 레이트 리밋 버킷 초기화. */
export function resetUnifiedSearchRateLimiterForTests(): void {
  rateBuckets.clear();
}

function rateKey(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for") ?? "";
  const first = forwarded.split(",")[0]?.trim() || "";
  const real = (request.headers.get("x-real-ip") ?? "").trim();
  const seed = first || real || "anonymous";
  return createHash("sha256").update(`${RATE_KEY_PREFIX}${RATE_KEY_SALT}:${seed}`).digest("hex");
}

interface RateDecision {
  allowed: boolean;
  reason: "rate_limit_minute" | "rate_limit_day" | null;
  retryAfterSec: number;
  remainingMinute: number;
  remainingDay: number;
}

function checkAndRecordRate(key: string, nowSec: number): RateDecision {
  if (rateBuckets.size > 5000) {
    // 메모리 상한 — 오래된 버킷 정리(하루 창 밖).
    for (const [k, list] of rateBuckets) {
      const last = list.length > 0 ? list[list.length - 1] : 0;
      if (last <= nowSec - UNIFIED_RATE_DAY_SECONDS) rateBuckets.delete(k);
    }
  }
  const stored = rateBuckets.get(key) ?? [];
  const dayList = stored.filter((t) => t > nowSec - UNIFIED_RATE_DAY_SECONDS);
  const minuteList = dayList.filter((t) => t > nowSec - UNIFIED_RATE_WINDOW_SECONDS);

  if (minuteList.length >= UNIFIED_RATE_LIMIT_PER_MINUTE) {
    const oldest = minuteList[0] ?? nowSec;
    return {
      allowed: false,
      reason: "rate_limit_minute",
      retryAfterSec: Math.max(1, Math.ceil(oldest + UNIFIED_RATE_WINDOW_SECONDS - nowSec)),
      remainingMinute: 0,
      remainingDay: Math.max(0, UNIFIED_RATE_LIMIT_PER_DAY - dayList.length),
    };
  }
  if (dayList.length >= UNIFIED_RATE_LIMIT_PER_DAY) {
    const oldest = dayList[0] ?? nowSec;
    return {
      allowed: false,
      reason: "rate_limit_day",
      retryAfterSec: Math.max(1, Math.ceil(oldest + UNIFIED_RATE_DAY_SECONDS - nowSec)),
      remainingMinute: Math.max(0, UNIFIED_RATE_LIMIT_PER_MINUTE - minuteList.length),
      remainingDay: 0,
    };
  }
  const next = [...dayList, nowSec].sort((a, b) => a - b);
  rateBuckets.set(key, next);
  return {
    allowed: true,
    reason: null,
    retryAfterSec: 0,
    remainingMinute: Math.max(0, UNIFIED_RATE_LIMIT_PER_MINUTE - minuteList.length - 1),
    remainingDay: Math.max(0, UNIFIED_RATE_LIMIT_PER_DAY - next.length),
  };
}

// --------------------------------------------------------------------------- 응답 헬퍼
function jsonResponse(
  body: unknown,
  status: number,
  extra: Record<string, string> = {},
  cacheControl: string = UNIFIED_SEARCH_NO_STORE,
): NextResponse {
  return NextResponse.json(body, {
    status,
    headers: { "Cache-Control": cacheControl, ...UNIFIED_SECURITY_HEADERS, ...extra },
  });
}

function fail(status: number, error: string, extra: Record<string, string> = {}, bodyExtra: Record<string, unknown> = {}): NextResponse {
  const body: ApiErrorResponse & Record<string, unknown> = { ok: false, error, ...bodyExtra };
  return jsonResponse(body, status, extra, UNIFIED_SEARCH_NO_STORE);
}

function methodNotAllowed(allow: string): NextResponse {
  return fail(405, "method_not_allowed", { Allow: allow });
}

// --------------------------------------------------------------------------- GET
export async function GET(request: Request): Promise<NextResponse> {
  const cors = unifiedCorsHeaders(request);
  try {
    // 1) 레이트 리밋 — q 파싱보다 먼저(과도한 질의·탐색 보호). 모든 통과 요청을 센다.
    const nowSec = Math.floor(Date.now() / 1000);
    const decision = checkAndRecordRate(rateKey(request), nowSec);
    const rateHeaders: Record<string, string> = {
      ...cors,
      "X-RateLimit-Limit": String(UNIFIED_RATE_LIMIT_PER_MINUTE),
      "X-RateLimit-Remaining": String(decision.remainingMinute),
      "X-RateLimit-Window": String(UNIFIED_RATE_WINDOW_SECONDS),
    };
    if (!decision.allowed) {
      return fail(
        429,
        "rate_limited",
        { ...rateHeaders, "X-RateLimit-Remaining": "0", "Retry-After": String(decision.retryAfterSec) },
        { reason: decision.reason, retry_after_s: decision.retryAfterSec },
      );
    }

    // 2) URL · q 파싱
    let url: URL;
    try {
      url = new URL(request.url);
    } catch {
      return fail(400, "bad_request", rateHeaders);
    }
    const parsed = parseUnifiedQuery(url.searchParams.get("q"));
    if (!parsed.ok) {
      const extra: Record<string, unknown> = {};
      if (parsed.error === "query_too_long") extra.max_query_len = UNIFIED_MAX_QUERY_LEN;
      return fail(400, parsed.error, rateHeaders, extra);
    }

    // 3) game 필터
    const rawGame = url.searchParams.get("game");
    let game: string | null = null;
    if (rawGame !== null && rawGame.trim() !== "") {
      const candidate = rawGame.trim().toLowerCase();
      if (candidate !== "all") {
        if (!isUnifiedGameFilter(candidate)) {
          return fail(400, "invalid_game", rateHeaders, { allowed_games: [...UNIFIED_GAME_FILTERS] });
        }
        game = candidate;
      }
    }

    // 4) limit
    const rawLimit = url.searchParams.get("limit");
    let limit = UNIFIED_DEFAULT_LIMIT;
    if (rawLimit !== null && rawLimit !== "") {
      if (!/^[0-9]{1,3}$/.test(rawLimit)) {
        return fail(400, "invalid_limit", rateHeaders, { min: 1, max: UNIFIED_MAX_LIMIT });
      }
      const value = Number(rawLimit);
      if (!Number.isInteger(value) || value < 1 || value > UNIFIED_MAX_LIMIT) {
        return fail(400, "invalid_limit", rateHeaders, { min: 1, max: UNIFIED_MAX_LIMIT });
      }
      limit = value;
    }

    // 5) 검색 — data/** 실제 파일만 읽는다(없으면 정직한 빈 배열 + sources 상태).
    const startedAt = performance.now();
    const loaded = await getUnifiedSearchIndex();
    const result = searchUnifiedIndex(loaded.index, parsed.query, { game, limit });
    const tookMs = Math.round((performance.now() - startedAt) * 100) / 100;

    return jsonResponse(
      {
        ok: true,
        schema_version: UNIFIED_SEARCH_SCHEMA_VERSION,
        query: result.query,
        game,
        limit,
        total: result.total,
        count: result.results.length,
        took_ms: tookMs,
        results: result.results,
        groups: result.groups,
        sources: loaded.sources.map((s) => ({ key: s.key, status: s.status, count: s.count })),
      },
      200,
      {
        ...rateHeaders,
        "X-Search-Took-Ms": String(tookMs),
        "X-Search-Items": String(loaded.item_count),
      },
      UNIFIED_SEARCH_CACHE_CONTROL,
    );
  } catch {
    // 내부 오류 세부·검색어를 밖으로 내보내지 않는다.
    return fail(500, "internal_error", cors);
  }
}

export function POST(): NextResponse {
  return methodNotAllowed("GET");
}

export function PUT(): NextResponse {
  return methodNotAllowed("GET");
}

export function PATCH(): NextResponse {
  return methodNotAllowed("GET");
}

export function DELETE(): NextResponse {
  return methodNotAllowed("GET");
}

/**
 * 207-A: CORS preflight — 화이트리스트 Origin 에만 204 No Content + CORS 헤더를 돌려준다.
 * 그 밖의 Origin(또는 Origin 없음)은 403 + ACAO 없음. GET 본문·레이트 리밋 계약은 그대로다.
 */
export function OPTIONS(request: Request): NextResponse {
  const origin = request.headers.get("origin");
  if (origin === null || !(UNIFIED_CORS_ALLOWED_ORIGINS as readonly string[]).includes(origin)) {
    return fail(403, "origin_not_allowed", { Vary: "Origin" });
  }
  return new NextResponse(null, {
    status: 204,
    headers: {
      "Cache-Control": UNIFIED_SEARCH_NO_STORE,
      ...UNIFIED_SECURITY_HEADERS,
      "Access-Control-Allow-Origin": origin,
      "Access-Control-Allow-Methods": UNIFIED_CORS_ALLOW_METHODS,
      "Access-Control-Allow-Headers": UNIFIED_CORS_ALLOW_HEADERS,
      "Access-Control-Max-Age": UNIFIED_CORS_MAX_AGE,
      Vary: "Origin",
    },
  });
}
