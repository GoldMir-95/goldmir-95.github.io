/**
 * 147-A/148-A POST /api/reports — 0건 검색·오류 "3초 제보" → 시트 draft 대기열 검증.
 *
 *   body: { game, query | title, note? | body?, deviceHash | device_hash }
 *   · 142-B `sheet-draft.js` 계약의 draft 행만 만든다: status "draft"(검수 전 공개 금지) ·
 *     source "zero-search-report" · game · query(≤80) · note(≤200) · deviceHash · createdAt.
 *   · PII(이메일·전화 등) → 422 pii_blocked + 경고 문구(143-B ReportModal 과 같은 문장) — 저장하지 않는다.
 *   · 같은 기기·게임·검색어·메모 10분 내 재제출 → 200 duplicate:true (새 행 없음).
 *   · 실제 시트 append(쓰기 권한)는 운영 연결 전이라 서버 인스턴스 대기열에만 쌓는다(storage 표시).
 *   구현은 `@/lib/ugc-api` 의 handleReportsPost — 이 파일은 HTTP 메서드 배선만 한다.
 *   168-A: POST 앞에 공용 레이트 리밋(reports · 분당 20회)을 두고, 모든 응답에 보안 헤더를 붙인다.
 */
import { NextResponse } from "next/server";

import { withSecurityHeaders } from "@/lib/cache-headers";
import { enforceRateLimit, rateLimitBody } from "@/lib/rate-limit";
import { handleReportsPost, reportsMethodNotAllowed, type ApiResult } from "@/lib/ugc-api";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function respond(outcome: ApiResult): NextResponse {
  return NextResponse.json(outcome.body, {
    status: outcome.status,
    headers: withSecurityHeaders({ "Cache-Control": "no-store", ...(outcome.headers ?? {}) }),
  });
}

export async function POST(request: Request): Promise<NextResponse> {
  const limit = enforceRateLimit(request, "reports");
  if (!limit.allowed) {
    return respond({ status: 429, body: rateLimitBody(limit.decision), headers: limit.headers });
  }
  return respond(await handleReportsPost(request));
}

export function GET(): NextResponse {
  return respond(reportsMethodNotAllowed());
}

export function PUT(): NextResponse {
  return respond(reportsMethodNotAllowed());
}

export function PATCH(): NextResponse {
  return respond(reportsMethodNotAllowed());
}

export function DELETE(): NextResponse {
  return respond(reportsMethodNotAllowed());
}
