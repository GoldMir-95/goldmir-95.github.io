/**
 * 144-A — 목적 기반 파티 모집(Duo/LFG) API 초안 (운영 미노출 · KPI 게이트 PENDING).
 *
 *   GET   /api/lfg   공개 목록 — DB 함수 lfg_list_visible (만료 · removed · 신고 3명 이상 · 차단 양방향 제외)
 *   POST  /api/lfg   모집글 생성 — PII/XSS 차단 · TTL 30분~24시간 · 악성 유저 쿨다운 429 · service_role INSERT
 *   PATCH /api/lfg   한 자리 참여 — DB 함수 lfg_join_slot (slots_filled 비교 후 교체) · 동시 선점 시 409
 *
 * 신뢰 경계(초안 한정): 작성자·조회자 핸들은 x-nexa-handle 헤더로 받는다.
 *   운영에서는 이 헤더를 신뢰하지 않고 Supabase Auth 세션(JWT → 핸들 매핑)으로 대체한다.
 *   anon/authenticated 키로는 DB 에 직접 쓰지 못한다 — 이 라우트가 서버에서 service_role 로만 쓴다.
 * 168-A: GET lfg_read(120/분) · POST lfg_write(30/분) · PATCH lfg_join(60/분) 레이트 리밋,
 *   모든 응답에 보안 헤더를 붙인다.
 */
import { NextResponse } from "next/server";

import { withSecurityHeaders } from "@/lib/cache-headers";
import { enforceRateLimit, rateLimitBody } from "@/lib/rate-limit";
import {
  AUTHOR_REMOVED_LIMIT,
  COOLDOWN_WINDOW_HOURS,
  GAME_SLUGS,
  buildLfgRow,
  validateHandle,
  validateLfgInput,
} from "@/lib/lfg/safety";
import { createServiceClient } from "@/lib/supabase/service";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const PUBLIC_COLUMNS =
  "id, game_slug, server_region, purpose_tag, mic_required, slots_total, slots_filled, contact_handle, expires_at, status, created_at";

function json(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return NextResponse.json(body, {
    status,
    headers: withSecurityHeaders({ "Cache-Control": "no-store", ...headers }),
  });
}

/** 초안 한정: 클라이언트 헤더의 익명 핸들(운영에서는 Supabase Auth 세션으로 대체). */
function viewerHandle(request: Request): string | null {
  return validateHandle(request.headers.get("x-nexa-handle"));
}

function toPublicPost(row: Record<string, unknown>) {
  return {
    id: row.id,
    gameSlug: row.game_slug,
    serverRegion: row.server_region,
    purposeTag: row.purpose_tag,
    micRequired: row.mic_required,
    slotsTotal: row.slots_total,
    slotsFilled: row.slots_filled,
    contactHandle: row.contact_handle,
    expiresAt: row.expires_at,
    status: row.status,
    createdAt: row.created_at,
  };
}

export async function GET(request: Request) {
  const limit = enforceRateLimit(request, "lfg_read");
  if (!limit.allowed) return json(rateLimitBody(limit.decision), 429, limit.headers);
  const url = new URL(request.url);
  const game = url.searchParams.get("game");
  if (game && !(GAME_SLUGS as readonly string[]).includes(game)) {
    return json({ ok: false, code: "invalid_game_slug" }, 400);
  }
  const viewer = viewerHandle(request) ?? "";

  try {
    const supabase = createServiceClient();
    const { data, error } = await supabase.rpc("lfg_list_visible", {
      p_viewer_handle: viewer,
      p_game_slug: game ?? null,
    });
    if (error) return json({ ok: false, code: "query_failed" }, 500);
    const rows = Array.isArray(data) ? data : [];
    return json({ ok: true, posts: rows.map((row) => toPublicPost(row as Record<string, unknown>)) });
  } catch {
    return json({ ok: false, code: "service_unavailable" }, 503);
  }
}

export async function POST(request: Request) {
  const limit = enforceRateLimit(request, "lfg_write");
  if (!limit.allowed) return json(rateLimitBody(limit.decision), 429, limit.headers);
  const handle = viewerHandle(request);
  if (!handle) return json({ ok: false, code: "invalid_handle" }, 400);

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return json({ ok: false, code: "invalid_json" }, 400);
  }

  const parsed = validateLfgInput(payload);
  if (!parsed.ok) {
    const status = parsed.code.startsWith("pii_blocked") || parsed.code.startsWith("xss_blocked") ? 400 : 422;
    return json({ ok: false, code: parsed.code, field: parsed.field }, status);
  }

  try {
    const supabase = createServiceClient();

    // 악성 유저 쿨다운: 최근 24시간 내 신고 3명 이상으로 자동 숨김(removed)된 글 2건 이상 → 24시간 작성 제한
    const since = new Date(Date.now() - COOLDOWN_WINDOW_HOURS * 3600_000).toISOString();
    const { count, error: cooldownError } = await supabase
      .from("lfg_posts")
      .select("id", { count: "exact", head: true })
      .eq("contact_handle", handle)
      .eq("status", "removed")
      .gte("created_at", since);
    if (cooldownError) return json({ ok: false, code: "cooldown_check_failed" }, 500);
    if ((count ?? 0) >= AUTHOR_REMOVED_LIMIT) {
      return json({ ok: false, code: "cooldown" }, 429);
    }

    const row = buildLfgRow(handle, parsed.value, new Date());
    const { data, error } = await supabase
      .from("lfg_posts")
      .insert({ ...row, report_count: 0 })
      .select(PUBLIC_COLUMNS)
      .single();
    if (error) return json({ ok: false, code: "insert_failed" }, 500);
    return json({ ok: true, post: toPublicPost(data as Record<string, unknown>) }, 201);
  } catch {
    return json({ ok: false, code: "service_unavailable" }, 503);
  }
}

export async function PATCH(request: Request) {
  const limit = enforceRateLimit(request, "lfg_join");
  if (!limit.allowed) return json(rateLimitBody(limit.decision), 429, limit.headers);
  const handle = viewerHandle(request);
  if (!handle) return json({ ok: false, code: "invalid_handle" }, 400);

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return json({ ok: false, code: "invalid_json" }, 400);
  }
  if (typeof payload !== "object" || payload === null) {
    return json({ ok: false, code: "invalid_payload" }, 400);
  }
  const body = payload as Record<string, unknown>;
  const id = typeof body.id === "string" ? body.id : "";
  const expectedFilled = body.expectedFilled;
  const allowedKeys = ["id", "expectedFilled"];
  if (Object.keys(body).some((key) => !allowedKeys.includes(key))) {
    return json({ ok: false, code: "invalid_payload" }, 400);
  }
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(id)) {
    return json({ ok: false, code: "invalid_post_id" }, 400);
  }
  if (typeof expectedFilled !== "number" || !Number.isInteger(expectedFilled) || expectedFilled < 0) {
    return json({ ok: false, code: "invalid_expected_filled" }, 400);
  }

  try {
    const supabase = createServiceClient();
    const { data, error } = await supabase.rpc("lfg_join_slot", {
      p_post_id: id,
      p_expected_filled: expectedFilled,
      p_viewer_handle: handle,
    });
    if (error) return json({ ok: false, code: "join_failed" }, 500);
    const row = Array.isArray(data) ? data[0] : data;
    // 0행 = 다른 요청이 먼저 선점 · 마감 · 만료 · 차단 · 자기 글 — 클라이언트는 409 후 목록을 다시 읽는다.
    if (!row) return json({ ok: false, code: "conflict" }, 409);
    return json({ ok: true, post: toPublicPost(row as Record<string, unknown>) });
  } catch {
    return json({ ok: false, code: "service_unavailable" }, 503);
  }
}
