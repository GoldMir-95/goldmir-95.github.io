/**
 * 147-A/148-A POST /api/tips/[id]/helpful — 한줄 팁 "도움이 됐어요" 1회 추천.
 *
 *   400 invalid_tip_id · 401 unauthorized · 503 storage_not_configured · 404 tip_not_found ·
 *   403 ugc_feature_disabled(그 팁의 게임 기준) · 429 rate_limited · 409 already_voted(중복 추천) · 200
 *
 * 중복 추천의 최종 방어는 143-A `game_tip_votes UNIQUE(tip_id, voter_hash)` 이고, 라우트는 같은
 * 신원(해시)으로 1회만 넣는다. 추천자 신원은 세션 핸들의 비가역 SHA-256 만 저장한다.
 */
import { NextResponse } from "next/server";

import { handleTipHelpful, helpfulMethodNotAllowed, type ApiResult } from "@/lib/ugc-api";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function respond(outcome: ApiResult): NextResponse {
  return NextResponse.json(outcome.body, {
    status: outcome.status,
    headers: { "Cache-Control": "no-store", ...(outcome.headers ?? {}) },
  });
}

export async function POST(
  request: Request,
  context: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const { id } = await context.params;
  return respond(await handleTipHelpful(request, id));
}

export function GET(): NextResponse {
  return respond(helpfulMethodNotAllowed());
}

export function PUT(): NextResponse {
  return respond(helpfulMethodNotAllowed());
}

export function PATCH(): NextResponse {
  return respond(helpfulMethodNotAllowed());
}

export function DELETE(): NextResponse {
  return respond(helpfulMethodNotAllowed());
}
