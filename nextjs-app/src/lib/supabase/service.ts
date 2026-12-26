import { createClient, type SupabaseClient } from "@supabase/supabase-js";

/**
 * 144-A — service_role 서버 클라이언트 (초안).
 *
 * 이 모듈은 Route Handler / Server Action 같은 **서버 코드에서만** import 한다.
 *   · anon / authenticated 키는 쓰지 않는다 — lfg_posts · gamer_profiles · lfg_reports · user_blocks 는
 *     기본 거부 RLS(RESTRICTIVE deny) + anon/authenticated 권한 회수라 클라이언트 직접 접근이 불가하다.
 *   · SUPABASE_SERVICE_ROLE_KEY 는 서버 전용 환경변수다(NEXT_PUBLIC_ 접두사 금지 — 번들 노출 금지).
 *   · 실제 Supabase 프로젝트 연결·적용 전 승인이 필요하다(운영 미노출).
 */
export function createServiceClient(): SupabaseClient {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) {
    throw new Error("supabase service env missing: NEXT_PUBLIC_SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY");
  }
  return createClient(url, key, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
}

/** UUID v1~v8 형식(대문자 허용). Postgres uuid 파싱 전에 라우트 입구에서 먼저 거른다. */
export const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
