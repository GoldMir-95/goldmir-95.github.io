/**
 * 149-A nextjs-app 환경변수 이름 단일 목록 (값 없음) · 런타임 가드 · 사이트 오리진.
 *
 * 규칙 출처: packages/nexa-next-migration/src/env.ts(141-A) · docs/141a-nextjs-supabase-sheets-runbook.md
 * · 값은 Vercel Environment Variables 또는 로컬 `.env.local` 에만 둔다.
 * · 비밀값(service_role 키 · 구글 개인키)은 `NEXT_PUBLIC_` 접두를 쓰지 않는다 —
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
  supabaseJwtSecret: "SUPABASE_JWT_SECRET",
  supabaseAuthJwksUrl: "SUPABASE_AUTH_JWKS_URL",
  overlayWebhookSecret: "NEXA_OVERLAY_WEBHOOK_SECRET",
  siteUrl: "NEXT_PUBLIC_SITE_URL",
} as const;

export type EnvName = (typeof ENV_NAMES)[keyof typeof ENV_NAMES];

/** 모든 환경변수 이름(이름만 · 값 아님). */
export const ALL_ENV_NAMES: readonly EnvName[] = Object.values(ENV_NAMES);

/** 브라우저 번들에 노출되는 것이 설계상 허용된 이름 (공개 값만). */
export const PUBLIC_ENV_NAMES: readonly EnvName[] = [
  ENV_NAMES.supabaseUrl,
  ENV_NAMES.supabaseAnonKey,
  ENV_NAMES.siteUrl,
];

/** 서버 런타임 전용 이름 — 브라우저 코드에서 읽거나 NEXT_PUBLIC_ 접두로 바꾸면 안 된다. */
export const SERVER_ONLY_ENV_NAMES: readonly EnvName[] = [
  ENV_NAMES.googleServiceAccountEmail,
  ENV_NAMES.googlePrivateKey,
  ENV_NAMES.googleApplicationCredentials,
  ENV_NAMES.missionsSheetId,
  ENV_NAMES.missionsSheetTab,
  ENV_NAMES.missionsSheetRange,
  ENV_NAMES.anantaSheetId,
  ENV_NAMES.anantaSheetTab,
  ENV_NAMES.anantaSheetRange,
  ENV_NAMES.sheetCacheTtlSeconds,
  ENV_NAMES.sheetFetchTimeoutMs,
  ENV_NAMES.supabaseServiceRoleKey,
  ENV_NAMES.supabaseJwtSecret,
  ENV_NAMES.supabaseAuthJwksUrl,
  ENV_NAMES.overlayWebhookSecret,
];

export function isServerRuntime(): boolean {
  return typeof window === "undefined";
}

/** 브라우저 번들에서 서버 전용 기능이 호출되면 즉시 실패한다(guards). */
export function requireServerRuntime(feature: string): void {
  if (!isServerRuntime()) {
    throw new Error(`${feature}: 149-A guard — server runtime only (browser bundle must not call this)`);
  }
}

/** 값이 비어 있지 않을 때만 trim 해 돌려준다. 로그에 값을 출력하지 않는다. */
export function readEnvValue(name: string): string | null {
  const value = process.env[name];
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed === "" ? null : trimmed;
}

/** 이름별 설정 여부(boolean)만 돌려준다 — 값은 절대 반환하지 않는다. */
export function envPresenceReport(names: readonly string[] = ALL_ENV_NAMES): {
  present: string[];
  missing: string[];
} {
  const present: string[] = [];
  const missing: string[] = [];
  for (const name of names) {
    if (readEnvValue(name) === null) missing.push(name);
    else present.push(name);
  }
  return { present, missing };
}

export const DEFAULT_SITE_URL = "https://goldmir-95.github.io";

/**
 * 149-A 사이트 정본 오리진 — NEXT_PUBLIC_SITE_URL(공개 값) 하나만 쓰고,
 * 비어 있으면 정적 사이트 기본 호스트로 안전하게 폴백한다(빌드·기동 시 throw 없음).
 */
export function readSiteUrl(): string | null {
  const value = readEnvValue(ENV_NAMES.siteUrl);
  if (!value) return null;
  return value.replace(/\/+$/, "");
}

/** sitemap · robots · canonical 공용 — 항상 끝 슬래시 없는 절대 오리진. */
export function resolveSiteUrl(): string {
  return readSiteUrl() ?? DEFAULT_SITE_URL;
}

/**
 * 분석 리포트의 '운영 도메인' 정규화 목록 — 지금은 정적 사이트 호스트 하나.
 * 독립 도메인으로 옮기면 이 배열과 supabase/analytics_reports_5.sql 의 own_hosts 를 함께 갱신한다.
 */
export const OWN_HOSTS: readonly string[] = ["goldmir-95.github.io"];
