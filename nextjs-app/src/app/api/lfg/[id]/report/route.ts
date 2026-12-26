/**
 * 144-A — LFG 모집글 신고 API 초안 (운영 미노출 · KPI 게이트 PENDING).
 *
 *   POST /api/lfg/[id]/report   body: { reason }   헤더: x-nexa-handle(신고자 익명 핸들, 초안 한정)
 *
 * 안전 규칙(DB 함수 lfg_report_post + 트리거가 최종 강제):
 *   · 같은 신고자는 같은 글을 1번만 신고할 수 있다(UNIQUE post_id, reporter_handle) → 중복은 200 duplicate:true
 *   · 자기 글 신고 거부 → 403 self_report
 *   · 서로 다른 신고자 3명 이상 누적 → status=removed 자동 숨김(autoRemoved:true)
 *   · 만료·removed·closed 글 신고 → 409 post_closed
 *   · 없는 글 → 404 not_found
 */
import { NextResponse } from "next/server";

import { validateHandle, validateReportInput } from "@/lib/lfg/safety";
import { UUID_RE, createServiceClient } from "@/lib/supabase/service";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function json(body: unknown, status = 200) {
  return NextResponse.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

interface ReportRpcResult {
  ok: boolean;
  code?: string;
  duplicate?: boolean;
  report_count?: number;
  status?: string;
  auto_removed?: boolean;
}

export async function POST(
  request: Request,
  ctx: { params: Promise<{ id: string }> },
) {
  const { id } = await ctx.params;
  if (!UUID_RE.test(id)) return json({ ok: false, code: "invalid_post_id" }, 400);

  const reporter = validateHandle(request.headers.get("x-nexa-handle"));
  if (!reporter) return json({ ok: false, code: "invalid_handle" }, 400);

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return json({ ok: false, code: "invalid_json" }, 400);
  }
  const parsed = validateReportInput(payload);
  if (!parsed.ok) return json({ ok: false, code: parsed.code, field: parsed.field }, 400);

  try {
    const supabase = createServiceClient();
    const { data, error } = await supabase.rpc("lfg_report_post", {
      p_post_id: id,
      p_reporter_handle: reporter,
      p_reason: parsed.value.reason,
    });
    if (error) return json({ ok: false, code: "report_failed" }, 500);

    const result = (data ?? {}) as ReportRpcResult;
    switch (result.code) {
      case "not_found":
        return json({ ok: false, code: "not_found" }, 404);
      case "self_report":
        return json({ ok: false, code: "self_report" }, 403);
      case "invalid_handle":
      case "invalid_reason":
        return json({ ok: false, code: result.code }, 400);
      case "post_closed":
        return json({ ok: false, code: "post_closed", status: result.status }, 409);
      case "duplicate_report":
        return json(
          { ok: true, duplicate: true, reportCount: result.report_count, status: result.status },
          200,
        );
      default:
        return json(
          {
            ok: true,
            duplicate: false,
            reportCount: result.report_count,
            status: result.status,
            autoRemoved: result.auto_removed === true,
          },
          result.auto_removed ? 200 : 201,
        );
    }
  } catch {
    return json({ ok: false, code: "service_unavailable" }, 503);
  }
}
