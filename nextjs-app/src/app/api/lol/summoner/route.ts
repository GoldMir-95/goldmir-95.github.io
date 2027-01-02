/**
 * 247-A GET /api/lol/summoner — TIERQ LoL 전적검색 입구 MVP (Riot 공식 API 프록시).
 *
 * 요청
 *   GET /api/lol/summoner?riotId=Hide%20on%20bush%23KR1&region=kr
 *   · riotId = "게임이름#태그" (URL 에서는 # 을 %23 으로 인코딩 · region 생략 시 kr)
 *   · region = 플랫폼 지역 화이트리스트(kr · jp1 · na1 · br1 · la1 · la2 · euw1 · eun1 · tr1 · ru · oc1 · ph2 · sg2 · th2 · tw2 · vn2)
 *     → Account-v1 지역 라우팅은 서버가 매핑한다(kr/jp1→asia · na1…→americas · euw1…→europe · oc1…→sea)
 *
 * 응답 (계약 전문: docs/247a-lol-summoner-api-contract.md)
 *   · 200 configured:true  { ok, configured:true, region, regional_routing, riot_id, account, summoner, leagues[], source:"riot-api", fetched_at, cache_ttl_sec:300, stale_while_revalidate_sec:600, note }
 *                          267-A: RIOT_API_KEY 활성 시 + matches[] · match_summary · match_status · match_note (최근 5~10판 Match-V5 요약)
 *   · 200 configured:false RIOT_API_KEY 미설정 — Riot API 를 호출하지 않고 account:null · summoner:null · leagues:[] · reason:"riot_api_key_missing"
 *                           (추측·가짜 전적 0건 · Cache-Control: no-store)
 *   · 400 invalid_riot_id / invalid_region
 *   · 404 summoner_not_found · 429 rate_limited (Retry-After) · 502 riot_auth_failed | upstream_* · 504 upstream_timeout
 *   · 405 method_not_allowed (GET·OPTIONS 만) · OPTIONS 화이트리스트 밖 Origin 은 403 origin_not_allowed
 *
 * 캐시
 *   · 성공 응답: Cache-Control: public, s-maxage=300, stale-while-revalidate=600 (5분)
 *   · 서버 메모리 캐시 TTL 5분(인스턴스별 · 최선 노력) — 같은 (region, Riot ID) 반복 조회는 Riot 을 다시 부르지 않는다.
 *   · 오류·미설정 응답: no-store
 * CORS
 *   · 정확한 Origin 화이트리스트 2곳(https://tierq.pages.dev · https://tierq.vercel.app)에만 Access-Control-Allow-Origin · 모든 응답 Vary: Origin
 *   · 와일드카드 금지 · 화이트리스트 밖 Origin 은 ACAO 없음 · OPTIONS 는 403
 * 비밀값
 *   · RIOT_API_KEY 값은 응답·헤더·로그 어디에도 넣지 않는다. PUUID 도 응답에 넣지 않는다(서버 조회 키로만 사용).
 */
import { NextResponse } from "next/server";
import {
  normalizeRegion,
  parseRiotId,
  LOL_DEFAULT_REGION,
  LOL_SUMMONER_CACHE_CONTROL,
  LOL_SUMMONER_CORS_ALLOWED_ORIGINS,
  LOL_SUMMONER_CORS_ALLOW_HEADERS,
  LOL_SUMMONER_CORS_ALLOW_METHODS,
  LOL_SUMMONER_CORS_MAX_AGE,
  LOL_SUMMONER_NO_STORE,
  LOL_SUMMONER_SECURITY_HEADERS,
} from "@/lib/riot-lol";
// 267-A: 키가 있으면 최근 5~10판 Match-V5 요약을 summoner 페이로드에 얹는다.
// 키 미설정 시 getLolSummonerWithMatches 는 247-A not_configured 페이로드를 그대로 돌려준다.
import { getLolSummonerWithMatches } from "@/lib/riot-lol-matches";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** 허용 Origin 에만 Access-Control-Allow-Origin 을 돌려주고 모든 응답에 Vary: Origin 을 붙인다. */
export function lolSummonerCorsHeaders(request: Request): Record<string, string> {
  const origin = request.headers.get("origin");
  if (origin !== null && (LOL_SUMMONER_CORS_ALLOWED_ORIGINS as readonly string[]).includes(origin)) {
    return { "Access-Control-Allow-Origin": origin, Vary: "Origin" };
  }
  return { Vary: "Origin" };
}

function jsonResponse(
  body: unknown,
  status: number,
  extra: Record<string, string> = {},
  cacheControl: string = LOL_SUMMONER_NO_STORE,
): NextResponse {
  return NextResponse.json(body, {
    status,
    headers: { "Cache-Control": cacheControl, ...LOL_SUMMONER_SECURITY_HEADERS, ...extra },
  });
}

function fail(status: number, error: string, extra: Record<string, string> = {}): NextResponse {
  return jsonResponse({ ok: false, error }, status, extra, LOL_SUMMONER_NO_STORE);
}

function methodNotAllowed(allow: string): NextResponse {
  return fail(405, "method_not_allowed", { Allow: allow });
}

export async function GET(request: Request): Promise<NextResponse> {
  const cors = lolSummonerCorsHeaders(request);
  try {
    const url = new URL(request.url);
    const id = parseRiotId(url.searchParams.get("riotId"));
    if (!id) return fail(400, "invalid_riot_id", cors);
    const regionRaw = url.searchParams.get("region");
    const region = normalizeRegion(regionRaw === null ? LOL_DEFAULT_REGION : regionRaw);
    if (!region) return fail(400, "invalid_region", cors);

    const outcome = await getLolSummonerWithMatches({ id, region, env: process.env });
    if (outcome.kind === "not_configured") {
      return jsonResponse(outcome.payload, 200, { ...cors, "X-LoL-Summoner-Status": "not-configured" }, LOL_SUMMONER_NO_STORE);
    }
    if (outcome.kind === "error") {
      const extra: Record<string, string> = { ...cors, "X-LoL-Summoner-Status": "error" };
      if (outcome.retryAfterSec !== undefined) extra["Retry-After"] = String(outcome.retryAfterSec);
      if (outcome.riotStatus !== undefined) extra["X-Riot-Upstream-Status"] = String(outcome.riotStatus);
      return fail(outcome.status, outcome.error, extra);
    }
    return jsonResponse(
      outcome.payload,
      200,
      {
        ...cors,
        "X-LoL-Summoner-Status": outcome.cacheHit ? "cache-hit" : "ok",
        "X-LoL-Summoner-Configured": "1",
      },
      LOL_SUMMONER_CACHE_CONTROL,
    );
  } catch {
    return fail(500, "internal_error", cors);
  }
}

/** CORS preflight — 화이트리스트 Origin 에만 204 + CORS 헤더. 그 밖(또는 Origin 없음)은 403 + ACAO 없음. */
export function OPTIONS(request: Request): NextResponse {
  const origin = request.headers.get("origin");
  if (origin === null || !(LOL_SUMMONER_CORS_ALLOWED_ORIGINS as readonly string[]).includes(origin)) {
    return fail(403, "origin_not_allowed", { Vary: "Origin" });
  }
  return new NextResponse(null, {
    status: 204,
    headers: {
      "Cache-Control": LOL_SUMMONER_NO_STORE,
      ...LOL_SUMMONER_SECURITY_HEADERS,
      "Access-Control-Allow-Origin": origin,
      "Access-Control-Allow-Methods": LOL_SUMMONER_CORS_ALLOW_METHODS,
      "Access-Control-Allow-Headers": LOL_SUMMONER_CORS_ALLOW_HEADERS,
      "Access-Control-Max-Age": LOL_SUMMONER_CORS_MAX_AGE,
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
