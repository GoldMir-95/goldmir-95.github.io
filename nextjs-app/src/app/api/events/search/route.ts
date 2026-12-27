/**
 * 149-A POST /api/events/search — 검색 이벤트 수집(Route Handler · Node 런타임).
 *
 * · 검색어는 **81자·PII 검사(80자 절단 전)** 후에만 query_norm 이 된다. PII·빈 값이면 null.
 * · `zero_result_query` 는 결과 0건이고 안전한 검색어일 때만 값 — **PII 페이로드면 항상 null**
 *   (149-C: PII 35+ 변형 페이로드 직접 전송 시 zero_result_query === null).
 * · 저장은 Supabase service_role INSERT 만(RLS 기본 거부). 미설정·503·타임아웃이어도 이 라우트는
 *   절대 5xx 를 돌려주지 않는다 — `{ ok: true, stored: false, storage: ... }` 로 202 안전 폴백.
 * · 응답·로그에 환경변수 값·비밀키·원문(http) URL 을 남기지 않는다.
 * · 168-A: 공용 레이트 리밋(events_search · 분당 120) 초과 시 429 rate_limited + Retry-After,
 *   모든 응답에 보안 헤더(X-Content-Type-Options·Referrer-Policy 등)를 붙인다.
 */
import { NextResponse } from "next/server";
import { recordSearchEvent } from "@/lib/analytics";
import { withSecurityHeaders } from "@/lib/cache-headers";
import { enforceRateLimit } from "@/lib/rate-limit";
import { sanitizeQuery } from "@/lib/search";
import type { AnalyticsLang, ApiErrorResponse, SearchEventResponse } from "@/lib/types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const MAX_BODY_BYTES = 4096;
const MAX_RESULTS_VALUE = 1_000_000;
const NO_STORE = { "Cache-Control": "no-store" } as const;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const ALLOWED_LANGS: readonly AnalyticsLang[] = ["ko", "en", "zh-Hant"];

function fail(status: number, error: string, extraHeaders: Record<string, string> = {}): NextResponse {
  const body: ApiErrorResponse = { ok: false, error };
  return NextResponse.json(body, { status, headers: withSecurityHeaders({ ...NO_STORE, ...extraHeaders }) });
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

export async function POST(request: Request): Promise<NextResponse> {
  // 168-A: 슬라이딩 윈도우 레이트 리밋 — 초과 시 429 + Retry-After(X-RateLimit-* 동봉).
  const limit = enforceRateLimit(request, "events_search");
  if (!limit.allowed) {
    return fail(429, "rate_limited", limit.headers);
  }
  const okHeaders = withSecurityHeaders({ ...NO_STORE, ...limit.headers });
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
      return NextResponse.json(skipped, { status: 202, headers: okHeaders });
    }

    const sessionCandidate = body.session_id !== undefined ? body.session_id : body.browser_id;
    if (typeof sessionCandidate !== "string" || !UUID_PATTERN.test(sessionCandidate)) {
      const skipped: SearchEventResponse = { ...base, stored: false, storage: "skipped" };
      return NextResponse.json(skipped, { status: 202, headers: okHeaders });
    }

    const record = await recordSearchEvent({
      session_id: sessionCandidate,
      query_norm: queryNorm,
      results,
      lang,
      is_test: isTest,
    });
    const response: SearchEventResponse = {
      ...base,
      stored: record.stored,
      storage: record.storage,
    };
    return NextResponse.json(response, { status: 202, headers: okHeaders });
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
