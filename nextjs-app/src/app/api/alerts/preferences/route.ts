/**
 * 175-A GET/PUT /api/alerts/preferences — 즐겨찾기 기반 비PII 알림 설정 API.
 *
 * 저장 대상은 **비PII 알림 설정뿐**이다(007_alert_subscriptions.sql).
 *   · 관심 게임(game) · 관심 엔티티 ID(entity_ids) · 패치 알림 토글(patch_alerts) · 쿠폰 알림 토글(coupon_alerts).
 *   · 이메일·전화번호·실명·주소·주민번호·생년월일·IP·User-Agent·토큰은 받지도 저장하지도 않는다.
 *     허용 필드 4개(game · entity_ids · patch_alerts · coupon_alerts) 밖의 키는 전부 400 forbidden_field 로 거부한다.
 *
 * 신원(둘 중 하나 · 정확히 하나의 행)
 *   · Auth JWT   — `Authorization: Bearer <supabase access token>`(또는 Supabase 세션 쿠키)을
 *                  `verifySupabaseAccessToken` 으로 검증한 sub(auth_user_id uuid). 검증 실패 → 401.
 *   · 브라우저 해시 — `x-nexa-browser-hash: <sha256 64 hex 소문자>` 헤더. 원문 브라우저 ID·IP 는 받지 않는다.
 *                  형식 위반 → 400 invalid_browser_hash.
 *   · 둘 다 없으면 400 missing_identity (fail-closed).
 *
 * 계약
 *   · GET  [&game=<hub>] → { ok:true, identity:"auth"|"browser", preferences:[{game, entity_ids, patch_alerts, coupon_alerts, updated_at}] }
 *   · PUT  { game, entity_ids?, patch_alerts?, coupon_alerts? } → 같은 행을 교체(없으면 INSERT) → 200 { ok:true, identity, preference }
 *          entity_ids: 문자열 배열 ≤100 · 각 ^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}$ · PII 금지 · 중복 제거.
 *          patch_alerts·coupon_alerts: 생략 시 true.
 *   · 400 forbidden_field(금지·미지의 필드) · invalid_entity_ids · pii_not_allowed · invalid_game · invalid_toggle ·
 *     missing_game · invalid_json · invalid_body · unreadable_body · invalid_browser_hash · missing_identity
 *   · 401 invalid_token · auth_unconfigured
 *   · 413 payload_too_large
 *   · 503 storage_not_configured · storage_error (fail-closed — 저장 못 하면 성공을 꾸미지 않는다)
 *   · 모든 응답 Cache-Control: no-store + 보안 헤더. 응답에 신원 값(browser_hash·auth_user_id)을 돌려주지 않는다.
 */
import { NextResponse } from "next/server";
import { containsPii } from "@/lib/search";
import { createServiceClient, UUID_RE } from "@/lib/supabase/service";
import { extractAccessToken, verifySupabaseAccessToken } from "@/lib/supabase-auth";
import type { ApiErrorResponse } from "@/lib/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export const ALERT_TABLE = "alert_subscriptions";
export const ALERT_BROWSER_HASH_HEADER = "x-nexa-browser-hash";
export const ALERT_BROWSER_HASH_PATTERN = /^[a-f0-9]{64}$/;
export const ALERT_ENTITY_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}$/;
export const ALERT_MAX_ENTITY_IDS = 100;
export const ALERT_MAX_BODY_BYTES = 4096;

/** 알림 설정이 대상으로 삼는 게임 허브 10종 — 005 gamer_identity_cards 허용 목록과 같은 집합. */
export const ALERT_GAME_SLUGS: readonly string[] = [
  "lol",
  "pokemon",
  "tft",
  "silver-palace",
  "arc-raiders",
  "wuwa",
  "genshin",
  "starrail",
  "maplestory",
  "sts2",
];

export const ALERT_ALLOWED_FIELDS: readonly string[] = ["game", "entity_ids", "patch_alerts", "coupon_alerts"];

/** 문서·테스트용 금지 필드 목록 — 허용 4필드 밖의 모든 키가 여기 해당한다(실제 차단은 허용 목록 화이트리스트). */
export const ALERT_FORBIDDEN_FIELDS: readonly string[] = [
  "email",
  "e_mail",
  "mail",
  "phone",
  "phone_number",
  "tel",
  "real_name",
  "full_name",
  "name",
  "address",
  "home_address",
  "rrn",
  "resident_number",
  "birthdate",
  "birthday",
  "ip",
  "ip_address",
  "user_agent",
  "password",
  "token",
  "access_token",
  "cookie",
  "session",
  "browser_id",
];

export const ALERT_SECURITY_HEADERS: Readonly<Record<string, string>> = {
  "Cache-Control": "no-store",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "DENY",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
  Vary: "Authorization, x-nexa-browser-hash",
};

export function isAlertGameSlug(value: unknown): value is string {
  return typeof value === "string" && ALERT_GAME_SLUGS.includes(value);
}

// --------------------------------------------------------------------------- 신원
type AlertIdentity = { kind: "auth"; auth_user_id: string } | { kind: "browser"; browser_hash: string };

type IdentityResult =
  | { ok: true; identity: AlertIdentity }
  | { ok: false; status: number; error: string };

async function verifyAuthToken(token: string): Promise<IdentityResult> {
  const result = await verifySupabaseAccessToken(token);
  if (!result.ok) {
    return {
      ok: false,
      status: 401,
      error: result.code === "auth_unconfigured" ? "auth_unconfigured" : "invalid_token",
    };
  }
  const sub = typeof result.session?.sub === "string" ? result.session.sub.trim().toLowerCase() : "";
  if (!UUID_RE.test(sub)) return { ok: false, status: 401, error: "invalid_token" };
  return { ok: true, identity: { kind: "auth", auth_user_id: sub } };
}

/**
 * 요청 → 비PII 신원.
 *   1) Authorization 헤더가 있으면 Auth JWT 검증(fail-closed — 실패 시 401).
 *   2) 없으면 x-nexa-browser-hash 헤더 검증(64 hex 소문자).
 *   3) Authorization 헤더가 없고 browser-hash 도 없으면 Supabase 세션 쿠키 토큰만 시도.
 *   4) 아무것도 없으면 400 missing_identity.
 */
async function resolveIdentity(request: Request): Promise<IdentityResult> {
  const authHeader = request.headers.get("authorization");
  const browserHeader = request.headers.get(ALERT_BROWSER_HASH_HEADER);

  if (authHeader !== null) {
    const token = extractAccessToken(request);
    if (token === null) return { ok: false, status: 401, error: "invalid_token" };
    return verifyAuthToken(token);
  }
  if (browserHeader !== null) {
    const value = browserHeader.trim();
    if (!ALERT_BROWSER_HASH_PATTERN.test(value)) return { ok: false, status: 400, error: "invalid_browser_hash" };
    return { ok: true, identity: { kind: "browser", browser_hash: value } };
  }
  const cookieToken = extractAccessToken(request);
  if (cookieToken !== null) return verifyAuthToken(cookieToken);
  return { ok: false, status: 400, error: "missing_identity" };
}

// --------------------------------------------------------------------------- 응답 헬퍼
function jsonResponse(body: unknown, status: number, extra: Record<string, string> = {}): NextResponse {
  return NextResponse.json(body, { status, headers: { ...ALERT_SECURITY_HEADERS, ...extra } });
}

function fail(status: number, error: string, extra: Record<string, string> = {}): NextResponse {
  const body: ApiErrorResponse = { ok: false, error };
  return jsonResponse(body, status, extra);
}

// --------------------------------------------------------------------------- 저장소 (service_role 전용)
interface AlertPreference {
  game: string;
  entity_ids: string[];
  patch_alerts: boolean;
  coupon_alerts: boolean;
  updated_at: string | null;
}

type StoredRow = Record<string, unknown>;

function toPreference(raw: unknown): AlertPreference | null {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) return null;
  const row = raw as StoredRow;
  const game = typeof row.game_slug === "string" && row.game_slug ? row.game_slug : typeof row.game === "string" ? row.game : "";
  if (!game) return null;
  const entityIds = Array.isArray(row.entity_ids)
    ? row.entity_ids.filter((v): v is string => typeof v === "string")
    : [];
  return {
    game,
    entity_ids: entityIds,
    patch_alerts: row.patch_alerts !== false,
    coupon_alerts: row.coupon_alerts !== false,
    updated_at: typeof row.updated_at === "string" ? row.updated_at : null,
  };
}

function identityColumn(identity: AlertIdentity): "auth_user_id" | "browser_hash" {
  return identity.kind === "auth" ? "auth_user_id" : "browser_hash";
}

function identityValue(identity: AlertIdentity): string {
  return identity.kind === "auth" ? identity.auth_user_id : identity.browser_hash;
}

function obtainServiceClient():
  | { ok: true; client: ReturnType<typeof createServiceClient> }
  | { ok: false; error: "storage_not_configured" } {
  try {
    return { ok: true, client: createServiceClient() };
  } catch {
    // 환경변수 누락 — 값을 로그·응답에 남기지 않는다.
    return { ok: false, error: "storage_not_configured" };
  }
}

// --------------------------------------------------------------------------- 입력 검증
type EntityIdsResult = { ok: true; value: string[] } | { ok: false; error: string };

function readEntityIds(value: unknown): EntityIdsResult {
  if (value === undefined || value === null) return { ok: true, value: [] };
  if (!Array.isArray(value)) return { ok: false, error: "invalid_entity_ids" };
  if (value.length > ALERT_MAX_ENTITY_IDS) return { ok: false, error: "invalid_entity_ids" };
  const out: string[] = [];
  const seen = new Set<string>();
  for (const item of value) {
    if (typeof item !== "string") return { ok: false, error: "invalid_entity_ids" };
    const candidate = item.trim();
    if (candidate === "") continue;
    if (containsPii(candidate)) return { ok: false, error: "pii_not_allowed" };
    if (!ALERT_ENTITY_ID_PATTERN.test(candidate)) return { ok: false, error: "invalid_entity_ids" };
    if (seen.has(candidate)) continue;
    seen.add(candidate);
    out.push(candidate);
  }
  if (out.length > ALERT_MAX_ENTITY_IDS) return { ok: false, error: "invalid_entity_ids" };
  return { ok: true, value: out };
}

type ToggleResult = { ok: true; value: boolean } | { ok: false; error: "invalid_toggle" };

function readToggle(value: unknown): ToggleResult {
  if (value === undefined) return { ok: true, value: true };
  if (typeof value !== "boolean") return { ok: false, error: "invalid_toggle" };
  return { ok: true, value };
}

// --------------------------------------------------------------------------- GET
export async function GET(request: Request): Promise<NextResponse> {
  try {
    const identityRes = await resolveIdentity(request);
    if (!identityRes.ok) return fail(identityRes.status, identityRes.error);

    let url: URL;
    try {
      url = new URL(request.url);
    } catch {
      return fail(400, "bad_request");
    }
    const rawGame = url.searchParams.get("game");
    let game: string | null = null;
    if (rawGame !== null && rawGame.trim() !== "") {
      const candidate = rawGame.trim().toLowerCase();
      if (!isAlertGameSlug(candidate)) return fail(400, "invalid_game", { "X-Allowed-Games": ALERT_GAME_SLUGS.join(",") });
      game = candidate;
    }

    const clientRes = obtainServiceClient();
    if (!clientRes.ok) return fail(503, clientRes.error);
    const client = clientRes.client;
    const col = identityColumn(identityRes.identity);
    const val = identityValue(identityRes.identity);

    const base = client
      .from(ALERT_TABLE)
      .select("game_slug,entity_ids,patch_alerts,coupon_alerts,updated_at")
      .eq(col, val);
    const { data, error } = game
      ? await base.eq("game_slug", game).order("game_slug", { ascending: true })
      : await base.order("game_slug", { ascending: true });
    if (error) return fail(503, "storage_error");

    const preferences: AlertPreference[] = [];
    if (Array.isArray(data)) {
      for (const row of data) {
        const pref = toPreference(row);
        if (pref) preferences.push(pref);
      }
    }
    return jsonResponse({ ok: true, identity: identityRes.identity.kind, preferences }, 200);
  } catch {
    return fail(500, "internal_error");
  }
}

// --------------------------------------------------------------------------- PUT
export async function PUT(request: Request): Promise<NextResponse> {
  try {
    const identityRes = await resolveIdentity(request);
    if (!identityRes.ok) return fail(identityRes.status, identityRes.error);

    let rawText: string;
    try {
      rawText = await request.text();
    } catch {
      return fail(400, "unreadable_body");
    }
    if (rawText.length > ALERT_MAX_BODY_BYTES) return fail(413, "payload_too_large");

    let payload: unknown;
    try {
      payload = JSON.parse(rawText);
    } catch {
      return fail(400, "invalid_json");
    }
    if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
      return fail(400, "invalid_body");
    }
    const body = payload as Record<string, unknown>;

    // 허용 4필드 화이트리스트 — email·phone·real_name 등 PII 필드는 물론 미지의 필드도 전부 거부.
    for (const key of Object.keys(body)) {
      if (!ALERT_ALLOWED_FIELDS.includes(key)) return fail(400, "forbidden_field");
    }

    if (!("game" in body)) return fail(400, "missing_game");
    if (typeof body.game !== "string") return fail(400, "invalid_game");
    const game = body.game.trim().toLowerCase();
    if (!isAlertGameSlug(game)) return fail(400, "invalid_game", { "X-Allowed-Games": ALERT_GAME_SLUGS.join(",") });

    const entityIdsRes = readEntityIds(body.entity_ids);
    if (!entityIdsRes.ok) return fail(400, entityIdsRes.error);

    const patchRes = readToggle(body.patch_alerts);
    if (!patchRes.ok) return fail(400, patchRes.error);
    const couponRes = readToggle(body.coupon_alerts);
    if (!couponRes.ok) return fail(400, couponRes.error);

    const clientRes = obtainServiceClient();
    if (!clientRes.ok) return fail(503, clientRes.error);
    const client = clientRes.client;
    const col = identityColumn(identityRes.identity);
    const val = identityValue(identityRes.identity);

    const row: Record<string, unknown> = {
      [col]: val,
      game_slug: game,
      entity_ids: entityIdsRes.value,
      patch_alerts: patchRes.value,
      coupon_alerts: couponRes.value,
    };
    const returning = "game_slug,entity_ids,patch_alerts,coupon_alerts,updated_at";

    // 부분 UNIQUE 인덱스(auth_user_id/game_slug · browser_hash/game_slug)라 PostgREST upsert onConflict 대신
    // 기존 행 확인 → UPDATE 또는 INSERT. INSERT 경합(23505)은 한 번만 UPDATE 로 재시도한다.
    const existing = await client.from(ALERT_TABLE).select("id").eq(col, val).eq("game_slug", game).maybeSingle();
    if (existing.error) return fail(503, "storage_error");

    const existingId =
      existing.data && typeof existing.data === "object" && typeof (existing.data as { id?: unknown }).id === "string"
        ? (existing.data as { id: string }).id
        : null;

    let saved: unknown = null;
    if (existingId !== null) {
      const { data, error } = await client.from(ALERT_TABLE).update(row).eq("id", existingId).select(returning).single();
      if (error) return fail(503, "storage_error");
      saved = data;
    } else {
      const { data, error } = await client.from(ALERT_TABLE).insert(row).select(returning).single();
      if (error) {
        const code = error && typeof error === "object" ? (error as { code?: unknown }).code : null;
        if (code === "23505") {
          const retry = await client
            .from(ALERT_TABLE)
            .update(row)
            .eq(col, val)
            .eq("game_slug", game)
            .select(returning)
            .single();
          if (retry.error) return fail(503, "storage_error");
          saved = retry.data;
        } else {
          return fail(503, "storage_error");
        }
      } else {
        saved = data;
      }
    }

    const preference: AlertPreference = toPreference(saved) ?? {
      game,
      entity_ids: entityIdsRes.value,
      patch_alerts: patchRes.value,
      coupon_alerts: couponRes.value,
      updated_at: null,
    };
    return jsonResponse({ ok: true, identity: identityRes.identity.kind, preference }, 200);
  } catch {
    return fail(500, "internal_error");
  }
}

export function POST(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "GET, PUT" });
}

export function PATCH(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "GET, PUT" });
}

export function DELETE(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "GET, PUT" });
}
