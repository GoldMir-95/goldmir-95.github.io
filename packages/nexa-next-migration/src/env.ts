/**
 * 141-A Next.js 이관 1단계 — 환경변수 이름 단일 목록 (값 없음).
 *
 * · 값은 Vercel Environment Variables 또는 로컬 `.env.local` 에만 둔다.
 * · 비밀값(service_role 키 · DB 비밀번호 · 구글 개인키)은 `NEXT_PUBLIC_` 접두를 쓰지 않는다 —
 *   `NEXT_PUBLIC_` 은 브라우저 번들에 그대로 들어간다.
 * · 이 파일은 이름만 참조하고 값을 로그·응답에 절대 남기지 않는다.
 */
export const ENV_NAMES = {
  googleServiceAccountEmail: "GOOGLE_SERVICE_ACCOUNT_EMAIL",
  googlePrivateKey: "GOOGLE_PRIVATE_KEY",
  googleApplicationCredentials: "GOOGLE_APPLICATION_CREDENTIALS",
  missionsSheetId: "NEXA_MISSIONS_SHEET_ID",
  missionsSheetTab: "NEXA_MISSIONS_SHEET_TAB",
  missionsSheetRange: "NEXA_MISSIONS_SHEET_RANGE",
  anantaSheetId: "NEXA_ANANTA_SHEET_ID",
  anantaSheetTab: "NEXA_ANANTA_SHEET_TAB",
  anantaSheetRange: "NEXA_ANANTA_SHEET_RANGE",
  sheetCacheTtlSeconds: "NEXA_SHEET_CACHE_TTL_SECONDS",
  sheetFetchTimeoutMs: "NEXA_SHEET_FETCH_TIMEOUT_MS",
  supabaseUrl: "NEXT_PUBLIC_SUPABASE_URL",
  supabaseAnonKey: "NEXT_PUBLIC_SUPABASE_ANON_KEY",
  supabaseServiceRoleKey: "SUPABASE_SERVICE_ROLE_KEY",
  supabaseProjectRef: "SUPABASE_PROJECT_REF",
  supabaseAccessToken: "SUPABASE_ACCESS_TOKEN",
  supabaseDbPassword: "SUPABASE_DB_PASSWORD",
  siteUrl: "NEXT_PUBLIC_SITE_URL",
  cloudflareApiToken: "CLOUDFLARE_API_TOKEN",
  cloudflareZoneId: "CLOUDFLARE_ZONE_ID",
} as const;

/** 브라우저 번들에 노출되는 것이 설계상 허용된 이름 (공개 값만). */
export const PUBLIC_ENV_NAMES: readonly string[] = [
  ENV_NAMES.supabaseUrl,
  ENV_NAMES.supabaseAnonKey,
  ENV_NAMES.siteUrl,
];

/** 서버 런타임 전용 이름 — 브라우저 코드에서 읽거나 NEXT_PUBLIC_ 접두로 바꾸면 안 된다. */
export const SERVER_ONLY_ENV_NAMES: readonly string[] = [
  ENV_NAMES.googleServiceAccountEmail,
  ENV_NAMES.googlePrivateKey,
  ENV_NAMES.googleApplicationCredentials,
  ENV_NAMES.missionsSheetId,
  ENV_NAMES.missionsSheetTab,
  ENV_NAMES.missionsSheetRange,
  ENV_NAMES.anantaSheetId,
  ENV_NAMES.anantaSheetTab,
  ENV_NAMES.anantaSheetRange,
  ENV_NAMES.supabaseServiceRoleKey,
  ENV_NAMES.supabaseProjectRef,
  ENV_NAMES.supabaseAccessToken,
  ENV_NAMES.supabaseDbPassword,
  ENV_NAMES.cloudflareApiToken,
  ENV_NAMES.cloudflareZoneId,
];

export function isServerRuntime(): boolean {
  return typeof window === "undefined";
}

/** 브라우저 번들에서 서버 전용 기능이 호출되면 즉시 실패한다(guards). */
export function requireServerRuntime(feature: string): void {
  if (!isServerRuntime()) {
    throw new Error(`${feature}: 141-A guard — server runtime only (browser bundle must not call this)`);
  }
}

/** 값이 비어 있지 않을 때만 trim 해 돌려준다. 로그에 값을 출력하지 않는다. */
export function readEnvValue(name: string): string | null {
  const value = process.env[name];
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed === "" ? null : trimmed;
}
