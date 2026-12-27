/**
 * 149-A nextjs-app 분석 이벤트 수집 — **서버(Route Handler)에서 service_role 키로만 INSERT**.
 *
 * 규칙 출처: packages/nexa-next-migration/src/supabase/env.ts · ingest.ts(141-A) ·
 *            supabase/schema.sql(116-A·122-A) · nextjs-app/supabase/migrations/001_init_production.sql(149-A)
 *
 * · 브라우저는 Supabase 를 직접 호출하지 않는다. anon·authenticated 는 RLS RESTRICTIVE deny 정책으로
 *   select·insert·update·delete 가 전부 차단된다(001_init_production.sql).
 * · search_events · page_views 컬럼은 최소 화이트리스트뿐 — 이메일·전화·IP·User-Agent·주소 컬럼 없다.
 * · page_views 는 append-only — service_role 에도 update·delete 권한이 없다. 그래서 update/delete 헬퍼는 두지 않는다.
 * · SUPABASE_SERVICE_ROLE_KEY 는 서버 런타임에서만 읽고 `NEXT_PUBLIC_` 접두 이름이면 즉시 실패한다.
 * · 환경변수가 없거나 Supabase 가 503·타임아웃·네트워크 오류를 돌려줘도 **예외를 던지지 않는다** —
 *   `{ stored: false, storage: "not_configured" | "error", error_code }` 로 안전 폴백한다(검색 UI 무중단).
 * · 173-A: 비PII 분석 차원 확장(006_analytics_dimensions.sql) — search_events.game_slug(게임 허브 slug) ·
 *   page_views.device_class(기기 분류 4값). User-Agent 원문·IP 는 받지도 저장하지도 않는다.
 */
import { ENV_NAMES, readEnvValue, requireServerRuntime } from "./env";
import type { AnalyticsLang, DeviceClass, PageViewInput, RecordResult, SearchEventInput } from "./types";

export const SEARCH_EVENTS_TABLE = "search_events";
export const PAGE_VIEWS_TABLE = "page_views";
export const SERVICE_ROLE_ENV_NAME = ENV_NAMES.supabaseServiceRoleKey;

/** 001_init_production.sql + 006_analytics_dimensions.sql 의 컬럼 화이트리스트와 같은 이름(추가 컬럼 금지). */
export const SEARCH_EVENT_COLUMNS = [
  "created_at",
  "session_id",
  "query_norm",
  "results",
  "lang",
  "is_test",
  "game_slug",
] as const;

export const PAGE_VIEW_COLUMNS = [
  "created_at",
  "browser_id",
  "path",
  "referrer_host",
  "utm_source",
  "utm_medium",
  "utm_campaign",
  "lang",
  "is_test",
  "device_class",
] as const;

/** 173-A: page_views.device_class 허용값 — 006 CHECK(page_views_device_class_allowed) 와 같다. */
export const DEVICE_CLASSES: readonly DeviceClass[] = ["mobile", "tablet", "desktop", "unknown"];

/** 173-A: 기기 분류값 정규화 — 4값 밖(User-Agent 원문·IP 등)은 null 로 버린다. */
export function normalizeDeviceClass(value: unknown): DeviceClass | null {
  return typeof value === "string" && (DEVICE_CLASSES as readonly string[]).includes(value)
    ? (value as DeviceClass)
    : null;
}

export const PAGE_VIEWS_APPEND_ONLY = true;
export const ANALYTICS_LANGS: readonly AnalyticsLang[] = ["ko", "en", "zh-Hant"];
/** 수집 INSERT 한 번의 상한 — 타임아웃이어도 API 는 202 로 조용히 끝난다. */
export const ANALYTICS_TIMEOUT_MS = 1500;

export interface SupabasePublicConfig {
  url: string | null;
  anonKey: string | null;
}

export interface SupabaseServerConfig {
  url: string;
  serviceRoleKey: string;
}

/** `NEXT_PUBLIC_` 접두 이름은 브라우저 번들에 노출된다 — 비밀값에 붙이면 안 된다. */
export function assertNotPublicEnvName(name: string): void {
  if (name.startsWith("NEXT_PUBLIC_")) {
    throw new Error(`${name}: 149-A guard — secret env names must never use the NEXT_PUBLIC_ prefix`);
  }
}

export function readSupabasePublicConfig(): SupabasePublicConfig {
  return {
    url: readEnvValue(ENV_NAMES.supabaseUrl),
    anonKey: readEnvValue(ENV_NAMES.supabaseAnonKey),
  };
}

/** 서버 전용 — 브라우저 번들에서 호출하면 requireServerRuntime 이 던진다. */
export function readSupabaseServerConfig(): SupabaseServerConfig {
  requireServerRuntime("supabase service_role client");
  assertNotPublicEnvName(SERVICE_ROLE_ENV_NAME);
  const url = readEnvValue(ENV_NAMES.supabaseUrl);
  const serviceRoleKey = readEnvValue(ENV_NAMES.supabaseServiceRoleKey);
  if (!url || !serviceRoleKey) {
    throw new Error("Supabase server env is not configured (NEXT_PUBLIC_SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY)");
  }
  return { url, serviceRoleKey };
}

/** 설정 여부(boolean)와 누락 이름만 — 값은 절대 돌려주지 않는다. */
export function supabaseConfigStatus(): { configured: boolean; missing: string[] } {
  const missing: string[] = [];
  if (readEnvValue(ENV_NAMES.supabaseUrl) === null) missing.push(ENV_NAMES.supabaseUrl);
  if (readEnvValue(ENV_NAMES.supabaseServiceRoleKey) === null) missing.push(ENV_NAMES.supabaseServiceRoleKey);
  return { configured: missing.length === 0, missing };
}

/** 수집 저장소 사용 가능 여부 — URL + service_role 키가 둘 다 있을 때만. */
export function analyticsStorageReady(): boolean {
  return supabaseConfigStatus().configured;
}

/** 브라우저 번들에서 수집 함수가 호출되면 즉시 실패한다. */
export function assertServerSideIngest(): void {
  requireServerRuntime("analytics ingest (service_role)");
}

interface SupabaseInsertResult {
  error: { message?: string } | null;
}

interface SupabaseClientLike {
  from(table: string): {
    insert(row: Record<string, unknown>): PromiseLike<SupabaseInsertResult>;
  };
}

const globalForSupabase = globalThis as unknown as { __nexa149aSupabaseClient?: SupabaseClientLike };

/**
 * service_role 클라이언트 — @supabase/supabase-js 를 서버 런타임에서만 동적 import 한다.
 * 서버 세션 지속(persistSession)은 끈다. 전역 캐시로 요청마다 새로 만들지 않는다.
 */
export async function createServiceRoleClient(): Promise<SupabaseClientLike> {
  assertServerSideIngest();
  // service_role 키 이름은 NEXT_PUBLIC_ 접두를 쓸 수 없다(브라우저 번들 유출 방지).
  assertNotPublicEnvName(SERVICE_ROLE_ENV_NAME);
  const { url, serviceRoleKey } = readSupabaseServerConfig();
  if (globalForSupabase.__nexa149aSupabaseClient) return globalForSupabase.__nexa149aSupabaseClient;
  const mod = (await import("@supabase/supabase-js")) as unknown as {
    createClient(url: string, key: string, options?: Record<string, unknown>): SupabaseClientLike;
  };
  const client = mod.createClient(url, serviceRoleKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  globalForSupabase.__nexa149aSupabaseClient = client;
  return client;
}

function timeoutAfter(ms: number, label: string): { promise: Promise<never>; cancel: () => void } {
  let timer: ReturnType<typeof setTimeout> | null = null;
  const promise = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error(`${label} timeout after ${ms}ms`)), ms);
    const maybeUnref = timer as unknown as { unref?: () => void };
    if (typeof maybeUnref.unref === "function") maybeUnref.unref();
  });
  return {
    promise,
    cancel: () => {
      if (timer !== null) clearTimeout(timer);
    },
  };
}

/** INSERT 프로미스에 상한 시간을 건다 — 느린 Supabase 가 API 응답을 붙잡지 않게. */
export async function withTimeout<T>(value: PromiseLike<T>, ms: number, label: string): Promise<T> {
  const t = timeoutAfter(ms, label);
  try {
    return await Promise.race([Promise.resolve(value), t.promise]);
  } finally {
    t.cancel();
  }
}

function classifyInsertError(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error ?? "");
  if (/timeout|timed out|abort/i.test(message)) return "supabase_timeout";
  const status = message.match(/\b[45]\d\d\b/);
  if (status) return `supabase_http_${status[0]}`;
  return "supabase_error";
}

/** search_events INSERT 1건 — service_role 전용. PII 차단은 DB CHECK·트리거가 마지막 방어선이다. */
export async function insertSearchEvent(input: SearchEventInput): Promise<void> {
  assertServerSideIngest();
  const client = await createServiceRoleClient();
  const { error } = await client.from(SEARCH_EVENTS_TABLE).insert({
    session_id: input.session_id,
    query_norm: input.query_norm,
    results: input.results,
    lang: input.lang ?? "ko",
    is_test: input.is_test ?? false,
    game_slug: input.game_slug ?? null,
  });
  if (error) throw new Error(`search_events insert failed: ${error.message ?? "unknown"}`);
}

/** page_views INSERT 1건 — append-only(update·delete 헬퍼 없음). */
export async function insertPageView(input: PageViewInput): Promise<void> {
  assertServerSideIngest();
  const client = await createServiceRoleClient();
  const { error } = await client.from(PAGE_VIEWS_TABLE).insert({
    browser_id: input.browser_id,
    path: input.path,
    referrer_host: input.referrer_host ?? null,
    utm_source: input.utm_source ?? null,
    utm_medium: input.utm_medium ?? null,
    utm_campaign: input.utm_campaign ?? null,
    lang: input.lang ?? "ko",
    is_test: input.is_test ?? false,
    device_class: normalizeDeviceClass(input.device_class),
  });
  if (error) throw new Error(`page_views insert failed: ${error.message ?? "unknown"}`);
}

/**
 * 검색 이벤트 수집(상위 헬퍼) — Supabase 미설정·오류·타임아웃이어도 **절대 던지지 않는다**.
 * 반환: { stored, storage: "supabase" | "not_configured" | "error", error_code }
 */
export async function recordSearchEvent(input: SearchEventInput): Promise<RecordResult> {
  assertServerSideIngest();
  if (!analyticsStorageReady()) {
    return { stored: false, storage: "not_configured", error_code: null };
  }
  try {
    await withTimeout(insertSearchEvent(input), ANALYTICS_TIMEOUT_MS, "supabase search_events insert");
    return { stored: true, storage: "supabase", error_code: null };
  } catch (error) {
    return { stored: false, storage: "error", error_code: classifyInsertError(error) };
  }
}

/** 페이지 조회 이벤트 수집(상위 헬퍼) — 같은 안전 폴백. */
export async function recordPageView(input: PageViewInput): Promise<RecordResult> {
  assertServerSideIngest();
  if (!analyticsStorageReady()) {
    return { stored: false, storage: "not_configured", error_code: null };
  }
  try {
    await withTimeout(insertPageView(input), ANALYTICS_TIMEOUT_MS, "supabase page_views insert");
    return { stored: true, storage: "supabase", error_code: null };
  } catch (error) {
    return { stored: false, storage: "error", error_code: classifyInsertError(error) };
  }
}
