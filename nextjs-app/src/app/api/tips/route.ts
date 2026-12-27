/**
 * 147-A/148-A /api/tips — 한줄 팁 UGC 목록·등록 (Feature Flag `ugc_enabled_games` 게이트).
 *
 *   GET  /api/tips?game=<slug>&limit=<1..50>
 *     400 invalid_game · 404 unknown_game · 403 ugc_feature_disabled · 200
 *   POST /api/tips   body: { game, text | body | tip }
 *     401 unauthorized(세션 없음 — 운영은 x-nexa-handle 무시) · 403 ugc_feature_disabled ·
 *     422 invalid_tip(빈 값·120자 초과·제어문자·XSS·PII·금칙어) · 429 rate_limited(분당 3·일당 10) ·
 *     409 duplicate_tip · 503 storage_not_configured · 201
 *
 * 판정은 150-A feature-flags(단일 헬퍼)만 쓰고, 세션은 147-A auth-adapter(getSessionHandle),
 * 검증·저장은 `@/lib/ugc-api`·`@/lib/ugc-guard` 가 맡는다. 이 파일은 HTTP 메서드 배선만 한다.
 * 168-A: GET 은 tips_read(분당 120) · POST 는 tips_write(분당 30) 레이트 리밋, 모든 응답에 보안 헤더.
 */
import { NextResponse } from "next/server";

import { withSecurityHeaders } from "@/lib/cache-headers";
import { enforceRateLimit, rateLimitBody } from "@/lib/rate-limit";
import {
  handleTipsCreate,
  handleTipsList,
  tipsMethodNotAllowed,
  type ApiResult,
} from "@/lib/ugc-api";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function respond(outcome: ApiResult): NextResponse {
  return NextResponse.json(outcome.body, {
    status: outcome.status,
    headers: withSecurityHeaders({ "Cache-Control": "no-store", ...(outcome.headers ?? {}) }),
  });
}

export async function GET(request: Request): Promise<NextResponse> {
  const limit = enforceRateLimit(request, "tips_read");
  if (!limit.allowed) {
    return respond({ status: 429, body: rateLimitBody(limit.decision), headers: limit.headers });
  }
  return respond(await handleTipsList(request));
}

export async function POST(request: Request): Promise<NextResponse> {
  const limit = enforceRateLimit(request, "tips_write");
  if (!limit.allowed) {
    return respond({ status: 429, body: rateLimitBody(limit.decision), headers: limit.headers });
  }
  return respond(await handleTipsCreate(request));
}

export function PUT(): NextResponse {
  return respond(tipsMethodNotAllowed());
}

export function PATCH(): NextResponse {
  return respond(tipsMethodNotAllowed());
}

export function DELETE(): NextResponse {
  return respond(tipsMethodNotAllowed());
}
