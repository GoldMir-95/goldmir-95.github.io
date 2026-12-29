/**
 * 149-A POST /api/events/search — 검색 이벤트 수집(Route Handler · Node 런타임).
 *
 * · 검색어는 **81자·PII 검사(80자 절단 전)** 후에만 query_norm 이 된다. PII·빈 값이면 null.
 * · `zero_result_query` 는 결과 0건이고 안전한 검색어일 때만 값 — **PII 페이로드면 항상 null**
 *   (149-C: PII 35+ 변형 페이로드 직접 전송 시 zero_result_query === null).
 * · 저장은 Supabase service_role INSERT 만(RLS 기본 거부). 미설정·503·타임아웃이어도 이 라우트는
 *   절대 5xx 를 돌려주지 않는다 — `{ ok: true, stored: false, storage: ... }` 로 202 안전 폴백.
 * · 응답·로그에 환경변수 값·비밀키·원문(http) URL 을 남기지 않는다.
 * · 173-A: 선택 필드 `game_slug`(게임 허브 slug) — 화이트리스트 `^[a-z0-9-]+$` · 1~40자만 저장하고,
 *   미전달·비문자열·형식 위반·PII 형태(예: 숫자·하이픈만으로 된 `010-1234-5678`)는 null 로 저장한다
 *   (006_analytics_dimensions.sql CHECK 와 같은 정규식 + search.ts PII 가드 한 번 더).
 *   형식이 잘못돼도 검색 이벤트 자체는 그대로 저장한다 — 게임 차원만 비운다(202 계약 유지).
 * · 204-A CORS: GitHub Pages(goldmir-95.github.io)에서 Vercel 이벤트 API 로 익명 통계를 보낼 수 있도록
 *   **정확한 Origin 화이트리스트 3곳**에만 Access-Control-Allow-Origin 을 돌려준다(`*` 금지).
 *   화이트리스트 밖 Origin 은 OPTIONS preflight 를 403 으로 막고, POST 응답에는 ACAO 를 붙이지 않는다.
 *   모든 POST 응답(200/202/4xx/5xx)에 화이트리스트 Origin 일 때만 ACAO + Vary: Origin 을 합친다.
 */
import { NextResponse } from "next/server";
import { recordSearchEvent } from "@/lib/analytics";
import { containsPii, sanitizeQuery } from "@/lib/search";
import type { AnalyticsLang, ApiErrorResponse, SearchEventResponse } from "@/lib/types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const MAX_BODY_BYTES = 4096;
const MAX_RESULTS_VALUE = 1_000_000;
const NO_STORE = { "Cache-Control": "no-store" } as const;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const ALLOWED_LANGS: readonly AnalyticsLang[] = ["ko", "en", "zh-Hant"];
/** 173-A: 게임 허브 slug 화이트리스트 — search_events_game_slug_format CHECK 와 같은 규칙. */
const GAME_SLUG_PATTERN = /^[a-z0-9-]+$/;
/** 173-A: game_slug 길이 상한(1~40자). */
const MAX_GAME_SLUG_LEN = 40;

// ============================================================================ 204-A CORS
/** 204-A: 익명 통계를 받을 수 있는 정확한 Origin 화이트리스트 — 와일드카드 금지. */
const CORS_ALLOWED_ORIGINS: readonly string[] = [
  "https://goldmir-95.github.io",
  "https://goldmir-95-github-io.vercel.app",
  "http://localhost:3000",
  // TIERQ 전환 준비(병행 유지) — Cloudflare Pages(tierq.pages.dev) → Vercel(tierq-api.vercel.app).
  "https://tierq.pages.dev",
  "https://tierq-api.vercel.app",
];
const CORS_ALLOW_METHODS = "POST, OPTIONS";
const CORS_ALLOW_HEADERS = "Content-Type";
const CORS_MAX_AGE = "86400";

/** 204-A: Origin 헤더가 화이트리스트에 정확히 일치할 때만 그 Origin 을 돌려준다(그 밖은 null). */
function allowedEventOrigin(h: Headers): string | null {
  const origin = h.get("origin");
  if (origin === null) return null;
  return (CORS_ALLOWED_ORIGINS as readonly string[]).includes(origin) ? origin : null;
}

/** 204-A: 허용 Origin 에만 ACAO, 모든 응답에 Vary: Origin. 비허용 Origin 이면 ACAO 를 붙이지 않는다. */
function corsHeaders(request: Request): Record<string, string> {
  const origin = allowedEventOrigin(request.headers);
  if (origin === null) return { Vary: "Origin" };
  return { "Access-Control-Allow-Origin": origin, Vary: "Origin" };
}

/** 204-A: POST 의 모든 응답(성공·오류 포함)에 CORS 헤더를 합친다. */
function withCors(request: Request, response: NextResponse): NextResponse {
  const headers = corsHeaders(request);
  const target = response.headers as unknown as { set?: (name: string, value: string) => void; [name: string]: unknown };
  for (const [name, value] of Object.entries(headers)) {
    if (typeof target.set === "function") target.set(name, value);
    else target[name] = value;
  }
  return response;
}

function fail(status: number, error: string, extraHeaders: Record<string, string> = {}): NextResponse {
  const body: ApiErrorResponse = { ok: false, error };
  return NextResponse.json(body, { status, headers: { ...NO_STORE, ...extraHeaders } });
}

function readLang(value: unknown): AnalyticsLang {
  return typeof value === "string" && (ALLOWED_LANGS as readonly string[]).includes(value)
    ? (value as AnalyticsLang)
    : "ko";
}

function readInt(value: unknown, fallback: number): number | null {
  if (value === undefined || value === null) return fallback;
  if (typeof value !== "number" || !Number.isInteger(value)) return null;
  return value;
}

/**
 * 173-A: 선택 필드 game_slug → 저장 가능한 게임 허브 slug 또는 null.
 * 앞뒤 공백만 trim 하고, `^[a-z0-9-]+$` · 1~40자에 맞지 않으면 null(400 으로 검색 이벤트를 막지 않는다).
 * 숫자·하이픈만으로 된 전화번호(`010-1234-5678`)는 정규식을 통과하므로 containsPii 로 한 번 더 거른다.
 */
function readGameSlug(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const candidate = value.trim();
  if (candidate.length < 1 || candidate.length > MAX_GAME_SLUG_LEN) return null;
  if (!GAME_SLUG_PATTERN.test(candidate)) return null;
  if (containsPii(candidate)) return null;
  return candidate;
}

export async function POST(request: Request): Promise<NextResponse> {
  return withCors(request, await handlePost(request));
}

async function handlePost(request: Request): Promise<NextResponse> {
  try {
    let rawText: string;
    try {
      rawText = await request.text();
    } catch {
      return fail(400, "unreadable_body");
    }
    if (rawText.length > MAX_BODY_BYTES) return fail(413, "payload_too_large");

    let payload: unknown;
    try {
      payload = JSON.parse(rawText);
    } catch {
      return fail(400, "invalid_json");
    }
    if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
      return fail(400, "invalid_body");
    }
    const body = payload as Record<string, unknown>;

    const rawQuery = body.query;
    if (typeof rawQuery !== "string") return fail(400, "missing_query");

    const rawResults = body.results !== undefined ? body.results : body.result_count;
    const results = readInt(rawResults, -1);
    if (results === null || results < -1 || results > MAX_RESULTS_VALUE) {
      return fail(400, "invalid_results");
    }

    const lang = readLang(body.lang);
    const isTest = body.is_test === true;
    // 173-A: 선택 게임 차원 — 없거나 형식이 틀리면 null(검색 이벤트는 그대로 저장).
    const gameSlug = readGameSlug(body.game_slug);

    // 로그용 정규화 — PII·빈 값이면 null (원문은 저장하지 않는다).
    const queryNorm = sanitizeQuery(rawQuery);
    const piiBlocked = rawQuery.trim() !== "" && queryNorm === null;
    // 결과 0건이고 안전한 검색어일 때만 남긴다. PII 로 걸렸으면 언제나 null.
    const zeroResultQuery = !piiBlocked && queryNorm !== null && results === 0 ? queryNorm : null;

    const base = {
      ok: true as const,
      query_norm: queryNorm,
      pii_blocked: piiBlocked,
      results,
      zero_result_query: zeroResultQuery,
    };

    if (queryNorm === null) {
      const skipped: SearchEventResponse = { ...base, stored: false, storage: "skipped" };
      return NextResponse.json(skipped, { status: 202, headers: NO_STORE });
    }

    const sessionCandidate = body.session_id !== undefined ? body.session_id : body.browser_id;
    if (typeof sessionCandidate !== "string" || !UUID_PATTERN.test(sessionCandidate)) {
      const skipped: SearchEventResponse = { ...base, stored: false, storage: "skipped" };
      return NextResponse.json(skipped, { status: 202, headers: NO_STORE });
    }

    const record = await recordSearchEvent({
      session_id: sessionCandidate,
      query_norm: queryNorm,
      results,
      lang,
      is_test: isTest,
      game_slug: gameSlug,
    });
    const response: SearchEventResponse = {
      ...base,
      stored: record.stored,
      storage: record.storage,
    };
    return NextResponse.json(response, { status: 202, headers: NO_STORE });
  } catch {
    return fail(500, "internal_error");
  }
}

export function GET(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "POST" });
}

export function PUT(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "POST" });
}

export function DELETE(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "POST" });
}

/**
 * 204-A: CORS preflight — 화이트리스트 Origin 에만 204 No Content + CORS 헤더를 돌려준다.
 * 그 밖의 Origin(또는 Origin 없음)은 403 + ACAO 없음. GET/PUT/DELETE 405 계약은 그대로다.
 */
function OPTIONS(request: Request): NextResponse {
  const origin = allowedEventOrigin(request.headers);
  if (origin === null) return fail(403, "origin_not_allowed", { Vary: "Origin" });
  return new NextResponse(null, {
    status: 204,
    headers: {
      "Access-Control-Allow-Origin": origin,
      "Access-Control-Allow-Methods": CORS_ALLOW_METHODS,
      "Access-Control-Allow-Headers": CORS_ALLOW_HEADERS,
      "Access-Control-Max-Age": CORS_MAX_AGE,
      Vary: "Origin",
    },
  });
}

export { OPTIONS };
