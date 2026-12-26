/**
 * 146-A: 오버레이 경량 JSON API — GET /api/overlay/v1/{game}
 *
 * 지원 게임: tft · lol · silver-palace (그 외 404)
 * 계약
 *   - 응답 크기 < 50KB (51,200 bytes) — 비압축·gzip 모두. 초과 시 500(overlay_bundle_too_large).
 *   - ETag 헤더 + If-None-Match 일치 시 304 Not Modified(빈 본문).
 *   - Cache-Control: 공용 상수 OVERLAY_CACHE_CONTROL (60초 캐시 + 300초 stale-while-revalidate)
 *
 * 번들은 `python3 scripts/build_overlay_bundle.py` 가 overlay-app/api/generated/ 에 결정론적으로 생성한다.
 * tsconfig 에 `resolveJsonModule: true` 가 필요하다(Next.js 기본 템플릿에 포함).
 */
import tftBundle from "../../../../../../../overlay-app/api/generated/tft.json";
import lolBundle from "../../../../../../../overlay-app/api/generated/lol.json";
import silverPalaceBundle from "../../../../../../../overlay-app/api/generated/silver-palace.json";
import {
  OVERLAY_CACHE_CONTROL,
  OVERLAY_GAMES,
  OVERLAY_MAX_RESPONSE_BYTES,
  isOverlayGame,
  matchesIfNoneMatch,
} from "../../../../../lib/overlay";
import type { OverlayBundle, OverlayGame } from "../../../../../lib/overlay";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const BUNDLES: Record<OverlayGame, OverlayBundle> = {
  tft: tftBundle as unknown as OverlayBundle,
  lol: lolBundle as unknown as OverlayBundle,
  "silver-palace": silverPalaceBundle as unknown as OverlayBundle,
};

export async function GET(
  request: Request,
  context: { params: Promise<{ game: string }> },
): Promise<Response> {
  const { game } = await context.params;

  if (!isOverlayGame(game)) {
    return Response.json(
      { error: "unsupported_game", supported_games: OVERLAY_GAMES },
      { status: 404, headers: { "Cache-Control": "no-store" } },
    );
  }

  const bundle = BUNDLES[game as OverlayGame];
  const body = JSON.stringify(bundle);
  const byteLength = new TextEncoder().encode(body).byteLength;

  if (byteLength >= OVERLAY_MAX_RESPONSE_BYTES) {
    return Response.json(
      { error: "overlay_bundle_too_large", bytes: byteLength, max_bytes: OVERLAY_MAX_RESPONSE_BYTES },
      { status: 500, headers: { "Cache-Control": "no-store" } },
    );
  }

  const headers: Record<string, string> = {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": OVERLAY_CACHE_CONTROL,
    ETag: bundle.etag,
    "X-Overlay-Bytes": String(byteLength),
    "X-Content-Type-Options": "nosniff",
  };

  if (matchesIfNoneMatch(request.headers.get("if-none-match"), bundle.etag)) {
    return new Response(null, { status: 304, headers });
  }

  headers["Content-Length"] = String(byteLength);
  return new Response(body, { status: 200, headers });
}
