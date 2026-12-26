/**
 * 144-A — 크로스 플랫폼 게이머 프로필 동기화 API 초안 (운영 미노출 · KPI 게이트 PENDING).
 *
 *   GET  /api/profile/sync?handle=   본인 프로필 조회(초안은 본인만 — 타인 조회는 visibility 공개 경로 별도)
 *   POST /api/profile/sync           최소 프로필 UPSERT (gamer_profiles.handle 기준)
 *        body: { handle, displayName, pinnedGame, favoriteGames, dailyRoutine, platformTags,
 *                visibility, deletionRequestedAt }
 *
 * 담는 것: 고정 게임 1 · 즐겨찾기 게임 ≤10 · 일일 루틴 순서 ≤6 · 플랫폼 태그 ≤10 · 공개 범위.
 * 담지 않는 것: 실명·전화·이메일·계좌·주소·주민번호·비밀번호·토큰 — 스키마에 컬럼 자체가 없고
 *   알 수 없는 필드는 400(unknown_field)으로 거부한다. 자유 텍스트는 display_name 뿐(PII/XSS 차단).
 *   헤더 x-nexa-handle 은 본인 핸들 확인용(초안 한정 — 운영에서는 Supabase Auth 세션으로 대체).
 */
import { NextResponse } from "next/server";

import { buildProfileRow, validateHandle, validateProfileInput } from "@/lib/lfg/safety";
import { createServiceClient } from "@/lib/supabase/service";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const PROFILE_COLUMNS =
  "handle, display_name, pinned_game, favorite_games, daily_routine, platform_tags, visibility, deletion_requested_at, created_at, updated_at";

function json(body: unknown, status = 200) {
  return NextResponse.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

function toPublicProfile(row: Record<string, unknown>) {
  return {
    handle: row.handle,
    displayName: row.display_name,
    pinnedGame: row.pinned_game,
    favoriteGames: row.favorite_games,
    dailyRoutine: row.daily_routine,
    platformTags: row.platform_tags,
    visibility: row.visibility,
    deletionRequestedAt: row.deletion_requested_at,
    updatedAt: row.updated_at,
  };
}

export async function GET(request: Request) {
  const owner = validateHandle(request.headers.get("x-nexa-handle"));
  if (!owner) return json({ ok: false, code: "invalid_handle" }, 400);

  const url = new URL(request.url);
  const requested = url.searchParams.get("handle");
  const handle = requested ? validateHandle(requested) : owner;
  if (!handle) return json({ ok: false, code: "invalid_handle" }, 400);
  // 초안: 비공개 원칙 — 본인 프로필만 조회한다. 타인 공개 프로필(visibility=public)은 별도 경로·검토 후.
  if (handle !== owner) return json({ ok: false, code: "forbidden" }, 403);

  try {
    const supabase = createServiceClient();
    const { data, error } = await supabase
      .from("gamer_profiles")
      .select(PROFILE_COLUMNS)
      .eq("handle", handle)
      .maybeSingle();
    if (error) return json({ ok: false, code: "query_failed" }, 500);
    if (!data) return json({ ok: false, code: "not_found" }, 404);
    return json({ ok: true, profile: toPublicProfile(data as Record<string, unknown>) });
  } catch {
    return json({ ok: false, code: "service_unavailable" }, 503);
  }
}

export async function POST(request: Request) {
  const owner = validateHandle(request.headers.get("x-nexa-handle"));
  if (!owner) return json({ ok: false, code: "invalid_handle" }, 400);

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return json({ ok: false, code: "invalid_json" }, 400);
  }
  const parsed = validateProfileInput(payload);
  if (!parsed.ok) {
    const status = parsed.code.startsWith("pii_blocked") || parsed.code.startsWith("xss_blocked") ? 400 : 422;
    return json({ ok: false, code: parsed.code, field: parsed.field }, status);
  }
  // 남의 프로필을 덮어쓸 수 없다 — 헤더 핸들과 본문 핸들이 같아야 한다.
  if (parsed.value.handle !== owner) return json({ ok: false, code: "handle_mismatch" }, 403);

  try {
    const supabase = createServiceClient();
    const row = buildProfileRow(parsed.value);
    const { data, error } = await supabase
      .from("gamer_profiles")
      .upsert(row, { onConflict: "handle" })
      .select(PROFILE_COLUMNS)
      .single();
    if (error) return json({ ok: false, code: "upsert_failed" }, 500);
    return json({ ok: true, profile: toPublicProfile(data as Record<string, unknown>) }, 200);
  } catch {
    return json({ ok: false, code: "service_unavailable" }, 503);
  }
}
