/**
 * 153-A — POST /api/lfg/[id]/manner (파티 완료 후 매너 투표 · 152-A 004 lfg_manner_vote RPC).
 *
 * 라우트 파일은 얇은 래퍼다 — 검증·인증·RPC 매핑은 nextjs-app/src/lib/lfg-manner.ts.
 * Next.js Route 파일은 HTTP 메서드와 세그먼트 설정(runtime·dynamic)만 export 한다.
 */
import { handleLfgManner } from "@/lib/lfg-manner";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(
  request: Request,
  ctx: { params: Promise<{ id: string }> },
): Promise<Response> {
  const { id } = await ctx.params;
  return handleLfgManner(request, id);
}
