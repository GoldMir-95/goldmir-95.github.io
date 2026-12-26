/**
 * 141-A 분석 이벤트 수집 — **서버(Edge Function / Route Handler)에서 service_role 키로만 INSERT**.
 *
 * · 브라우저는 Supabase 를 직접 호출하지 않는다. anon·authenticated 는 RLS RESTRICTIVE deny 정책으로
 *   select·insert·update·delete 가 전부 차단된다(supabase/schema.sql).
 * · search_events 컬럼은 최소 화이트리스트(created_at·session_id·query_norm·results·lang·is_test)뿐이며
 *   PII(이메일·전화·URL·주민번호·카드)는 CHECK 제약 + BEFORE 트리거가 거부한다.
 * · page_events 는 append-only — service_role 에도 update·delete grant 가 없다. 그래서 이 모듈에는
 *   update/delete 헬퍼를 두지 않는다.
 */
import { requireServerRuntime } from "../env";
import { SERVICE_ROLE_ENV_NAME, assertNotPublicEnvName, readSupabaseServerConfig } from "./env";

export const SEARCH_EVENTS_TABLE = "search_events";
export const PAGE_EVENTS_TABLE = "page_events";

/** supabase/schema.sql 의 컬럼 화이트리스트와 같은 이름(추가 컬럼 금지). */
export const SEARCH_EVENT_COLUMNS = [
  "created_at",
  "session_id",
  "query_norm",
  "results",
  "lang",
  "is_test",
] as const;

export const PAGE_EVENT_COLUMNS = [
  "created_at",
  "browser_id",
  "path",
  "referrer_host",
  "utm_source",
  "utm_medium",
  "utm_campaign",
  "lang",
  "is_test",
] as const;

export const PAGE_EVENTS_APPEND_ONLY = true;

export type AnalyticsLang = "ko" | "en" | "zh-Hant";

export interface SearchEventInput {
  /** 익명 세션 UUID(30분 anchor). 개인 식별 정보 아님. */
  session_id: string;
  /** 정규화 검색어 1~80자 · PII 금지(클라이언트에서 scripts/search_pii_guard 의 공백 정규화를 거친 값). */
  query_norm: string;
  /** 결과 수. -1 = 목록 없음(unknown). */
  results: number;
  lang?: AnalyticsLang;
  is_test?: boolean;
}

export interface PageEventInput {
  /** 익명 브라우저 UUID(localStorage 익명 ID). */
  browser_id: string;
  /** 정규화 경로: '/' 시작 · 소문자 · 쿼리·해시 없음 · 1~200자. */
  path: string;
  referrer_host?: string | null;
  utm_source?: string | null;
  utm_medium?: string | null;
  utm_campaign?: string | null;
  lang?: AnalyticsLang;
  is_test?: boolean;
}

/** 브라우저 번들에서 수집 함수가 호출되면 즉시 실패한다. */
export function assertServerSideIngest(): void {
  requireServerRuntime("analytics ingest (service_role)");
}

type SupabaseClientLike = {
  from(table: string): {
    insert(row: Record<string, unknown>): PromiseLike<{ error: { message?: string } | null }>;
  };
};

/**
 * service_role 클라이언트 — @supabase/supabase-js 는 Next.js 앱에 설치될 때만 동적 import 한다(초안 미설치).
 * 서버 세션 지속(persistSession)은 끈다.
 */
export async function createServiceRoleClient(): Promise<SupabaseClientLike> {
  assertServerSideIngest();
  // service_role 키 이름은 NEXT_PUBLIC_ 접두를 쓸 수 없다(브라우저 번들 유출 방지).
  assertNotPublicEnvName(SERVICE_ROLE_ENV_NAME);
  const { url, serviceRoleKey } = readSupabaseServerConfig();
  const mod = (await import("@supabase/supabase-js")) as unknown as {
    createClient(url: string, key: string, options?: Record<string, unknown>): SupabaseClientLike;
  };
  return mod.createClient(url, serviceRoleKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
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
  });
  if (error) throw new Error(`search_events insert failed: ${error.message ?? "unknown"}`);
}

/** page_events INSERT 1건 — append-only(update·delete 헬퍼 없음). */
export async function insertPageEvent(input: PageEventInput): Promise<void> {
  assertServerSideIngest();
  const client = await createServiceRoleClient();
  const { error } = await client.from(PAGE_EVENTS_TABLE).insert({
    browser_id: input.browser_id,
    path: input.path,
    referrer_host: input.referrer_host ?? null,
    utm_source: input.utm_source ?? null,
    utm_medium: input.utm_medium ?? null,
    utm_campaign: input.utm_campaign ?? null,
    lang: input.lang ?? "ko",
    is_test: input.is_test ?? false,
  });
  if (error) throw new Error(`page_events insert failed: ${error.message ?? "unknown"}`);
}
