/**
 * 141-A Supabase 환경변수 가드.
 *
 * · 브라우저에는 Project URL 과 anon public key 만 공개될 수 있지만, **브라우저가 Supabase 를 직접 호출하지 않는다.**
 *   (RLS 가 anon·authenticated 를 전면 차단하므로 공개 키로는 읽기도 쓰기도 불가 — 방어 이중화)
 * · SUPABASE_SERVICE_ROLE_KEY 는 서버 런타임에서만 읽는다. `NEXT_PUBLIC_` 접두 이름이면 즉시 실패한다.
 * · 마이그레이션용 SUPABASE_ACCESS_TOKEN · SUPABASE_DB_PASSWORD 는 로컬·CI 일회용이며 앱 런타임에 넣지 않는다.
 */
import { requireServerRuntime } from "../env";

export const SERVICE_ROLE_ENV_NAME = "SUPABASE_SERVICE_ROLE_KEY";

export interface SupabasePublicConfig {
  url: string | null;
  anonKey: string | null;
}

export interface SupabaseServerConfig {
  url: string;
  serviceRoleKey: string;
}

export interface SupabaseMigrationConfig {
  projectRef: string | null;
  accessToken: string | null;
  dbPassword: string | null;
}

/** `NEXT_PUBLIC_` 접두 이름은 브라우저 번들에 노출된다 — 비밀값에 붙이면 안 된다. */
export function assertNotPublicEnvName(name: string): void {
  if (name.startsWith("NEXT_PUBLIC_")) {
    throw new Error(`${name}: 141-A guard — secret env names must never use the NEXT_PUBLIC_ prefix`);
  }
}

export function readSupabasePublicConfig(): SupabasePublicConfig {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL?.trim() || null;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY?.trim() || null;
  return { url, anonKey };
}

/** 서버 전용 — 브라우저 번들에서 호출하면 requireServerRuntime 이 던진다. */
export function readSupabaseServerConfig(): SupabaseServerConfig {
  requireServerRuntime("supabase service_role client");
  assertNotPublicEnvName(SERVICE_ROLE_ENV_NAME);
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL?.trim();
  const serviceRoleKey = process.env.SUPABASE_SERVICE_ROLE_KEY?.trim();
  if (!url || !serviceRoleKey) {
    throw new Error(
      "Supabase server env is not configured (NEXT_PUBLIC_SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY)",
    );
  }
  return { url, serviceRoleKey };
}

/** 마이그레이션 적용용(일회성) — 값의 존재 여부만 보며 출력하지 않는다. */
export function readSupabaseMigrationConfig(): SupabaseMigrationConfig {
  return {
    projectRef: process.env.SUPABASE_PROJECT_REF?.trim() || null,
    accessToken: process.env.SUPABASE_ACCESS_TOKEN?.trim() || null,
    dbPassword: process.env.SUPABASE_DB_PASSWORD?.trim() || null,
  };
}
