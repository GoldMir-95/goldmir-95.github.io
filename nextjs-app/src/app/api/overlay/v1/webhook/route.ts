/**
 * 153-A — POST /api/overlay/v1/webhook (152-A webhook-delta-spec.json · HMAC-SHA256 서명 검증).
 *
 * 라우트 파일은 얇은 래퍼다 — 서명·타임스탬프·스키마·event_id 멱등 검증은
 * nextjs-app/src/lib/overlay-webhook.ts. Next.js Route 파일은 HTTP 메서드와
 * 세그먼트 설정(runtime·dynamic)만 export 한다.
 */
import { handleOverlayWebhook } from "@/lib/overlay-webhook";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request: Request): Promise<Response> {
  return handleOverlayWebhook(request);
}
