/**
 * 246-A GET /api/tft/meta — TIERQ TFT 실시간 최신 메타 API (공통 JSON 계약 v1.0).
 *
 * 계약 요약 (전문: docs/246a-tft-live-meta-contract.md)
 *   · 200 본문: schema_version · source · is_live · stale_fallback · is_stale · patch ·
 *     data_dragon_version · region_tier · as_of · as_of_kst · checked_age_min · boards ·
 *     tier_counts · decks[] · deltas[] · meta_checked_note
 *   · 수집: RIOT_API_KEY 가 있으면 공식 Riot TFT API 어댑터를 먼저 시도 → 부재/실패 시
 *     서버사이드 OP.GG 라이브 수집(타임아웃 6.5초) → 모두 실패 시 직전 유효 스냅샷 폴백
 *     (is_live:false · stale_fallback:true). 추측·가짜 수치는 0건.
 *   · 캐시: Cache-Control: public, s-maxage=1800, stale-while-revalidate=3600 (30분)
 *     · ?fresh=1 은 서버 단기 쿨다운 5분이 지난 경우에만 실제 재수집한다(DDoS/차단 방어).
 *       명시적 갱신 응답은 CDN 에 오래 물지 않도록 no-store 로 돌려준다.
 *   · CORS: 정확한 Origin 화이트리스트(tierq.pages.dev · tierq-api.vercel.app · 기존 도메인 · 로컬)만 허용.
 *     와일드카드 금지 · 화이트리스트 밖 Origin 은 ACAO 없음 · OPTIONS preflight 는 403.
 *   · 정적 폴백 파일: /assets/data/tft/live-meta.json (같은 계약 스키마 · source "static-snapshot").
 */
import { NextResponse } from "next/server";
import {
  getTftLiveMeta,
  TFT_META_CACHE_CONTROL,
  TFT_META_CORS_ALLOWED_ORIGINS,
  TFT_META_CORS_ALLOW_HEADERS,
  TFT_META_CORS_ALLOW_METHODS,
  TFT_META_CORS_MAX_AGE,
  TFT_META_NO_STORE,
  TFT_META_SECURITY_HEADERS,
} from "@/lib/tft-live-meta";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** 허용 Origin 에만 Access-Control-Allow-Origin 을 돌려주고 모든 응답에 Vary: Origin 을 붙인다. */
export function tftMetaCorsHeaders(request: Request): Record<string, string> {
  const origin = request.headers.get("origin");
  if (origin !== null && (TFT_META_CORS_ALLOWED_ORIGINS as readonly string[]).includes(origin)) {
    return { "Access-Control-Allow-Origin": origin, Vary: "Origin" };
  }
  return { Vary: "Origin" };
}

function jsonResponse(
  body: unknown,
  status: number,
  extra: Record<string, string> = {},
  cacheControl: string = TFT_META_NO_STORE,
): NextResponse {
  return NextResponse.json(body, {
    status,
    headers: { "Cache-Control": cacheControl, ...TFT_META_SECURITY_HEADERS, ...extra },
  });
}

function fail(status: number, error: string, extra: Record<string, string> = {}): NextResponse {
  return jsonResponse({ ok: false, error }, status, extra, TFT_META_NO_STORE);
}

function methodNotAllowed(allow: string): NextResponse {
  return fail(405, "method_not_allowed", { Allow: allow });
}

export async function GET(request: Request): Promise<NextResponse> {
  const cors = tftMetaCorsHeaders(request);
  try {
    const url = new URL(request.url);
    const freshRaw = url.searchParams.get("fresh");
    const fresh = freshRaw === "1" || freshRaw === "true";

    const result = await getTftLiveMeta({ fresh });
    if (!result.payload) {
      return fail(503, "snapshot_unavailable", cors);
    }
    const extra: Record<string, string> = {
      ...cors,
      "X-TFT-Meta-Status": result.status,
      "X-TFT-Meta-Source": result.payload.source,
      "X-TFT-Meta-Live": result.payload.is_live ? "1" : "0",
    };
    if (result.cooldownRemainingSec > 0) {
      extra["X-TFT-Fresh-Cooldown-Sec"] = String(result.cooldownRemainingSec);
    }
    // ?fresh=1 은 CDN 캐시를 피해 방금 수집한 결과를 그대로 준다(쿨다운 5분은 서버 메모리에서 보호).
    const cacheControl = fresh ? TFT_META_NO_STORE : TFT_META_CACHE_CONTROL;
    return jsonResponse(result.payload, 200, extra, cacheControl);
  } catch {
    return fail(500, "internal_error", cors);
  }
}

/**
 * CORS preflight — 화이트리스트 Origin 에만 204 + CORS 헤더. 그 밖(또는 Origin 없음)은 403 + ACAO 없음.
 */
export function OPTIONS(request: Request): NextResponse {
  const origin = request.headers.get("origin");
  if (origin === null || !(TFT_META_CORS_ALLOWED_ORIGINS as readonly string[]).includes(origin)) {
    return fail(403, "origin_not_allowed", { Vary: "Origin" });
  }
  return new NextResponse(null, {
    status: 204,
    headers: {
      "Cache-Control": TFT_META_NO_STORE,
      ...TFT_META_SECURITY_HEADERS,
      "Access-Control-Allow-Origin": origin,
      "Access-Control-Allow-Methods": TFT_META_CORS_ALLOW_METHODS,
      "Access-Control-Allow-Headers": TFT_META_CORS_ALLOW_HEADERS,
      "Access-Control-Max-Age": TFT_META_CORS_MAX_AGE,
      Vary: "Origin",
    },
  });
}

export function POST(): NextResponse {
  return methodNotAllowed("GET, OPTIONS");
}

export function PUT(): NextResponse {
  return methodNotAllowed("GET, OPTIONS");
}

export function PATCH(): NextResponse {
  return methodNotAllowed("GET, OPTIONS");
}

export function DELETE(): NextResponse {
  return methodNotAllowed("GET, OPTIONS");
}
