/**
 * 149-A GET /api/health — 시트 캐시 상태 · 환경변수 누락 여부만 반환한다.
 *
 * · 비밀키·자격증명 **값은 절대 반환하지 않는다** — 환경변수는 이름과 설정 여부(boolean)만.
 * · 업스트림(Google Sheets·Supabase) 호출을 하지 않는다 — 인메모리 캐시 상태만 읽는다.
 * · 환경변수가 하나도 없어도 200 JSON 을 돌려준다: status "degraded" · mode "fallback_safe".
 * · 응답은 항상 no-store.
 */
import { NextResponse } from "next/server";
import { ALL_ENV_NAMES, envPresenceReport, readSiteUrl, resolveSiteUrl } from "@/lib/env";
import { getSheetHealthStates } from "@/lib/sheets";
import { analyticsStorageReady, PAGE_VIEWS_TABLE, SEARCH_EVENTS_TABLE, supabaseConfigStatus } from "@/lib/analytics";
import type { HealthResponse } from "@/lib/types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const HEALTH_VERSION = "149-a";

const NO_STORE = { "Cache-Control": "no-store" } as const;

export function GET(): NextResponse {
  try {
    const presence = envPresenceReport(ALL_ENV_NAMES);
    const sheets = getSheetHealthStates();
    const supabase = supabaseConfigStatus();
    const sheetsReady =
      sheets.missions.configured && sheets.missions.credentials_present && sheets.missions.status === "credentials_present_live_unverified";
    const body: HealthResponse = {
      ok: true,
      status: presence.missing.length === 0 ? "ok" : "degraded",
      mode: supabase.configured && sheetsReady ? "production_ready" : "fallback_safe",
      version: HEALTH_VERSION,
      time: new Date().toISOString(),
      env: presence,
      sheets,
      supabase,
      analytics: {
        storage_ready: analyticsStorageReady(),
        search_events_table: SEARCH_EVENTS_TABLE,
        page_views_table: PAGE_VIEWS_TABLE,
      },
      site: { url_configured: readSiteUrl() !== null, origin: resolveSiteUrl() },
    };
    return NextResponse.json(body, { status: 200, headers: NO_STORE });
  } catch {
    return NextResponse.json({ ok: false, error: "health_unavailable" }, { status: 500, headers: NO_STORE });
  }
}
