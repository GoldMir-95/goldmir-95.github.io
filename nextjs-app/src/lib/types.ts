/**
 * 149-A nextjs-app 백엔드 공용 타입 — 시트 행 · 캐시 결과 · 검색 · 분석 · 상태 응답.
 *
 * 열 계약 상수(BASE_SHEET_COLUMNS 등)는 src/lib/sheets.ts 에 있고, 이 파일은 타입만 둔다.
 * 값의 출처는 저장소의 Python 검증기·스키마 JSON(115-A · 120-A · 116-A · 122-A · 127-A)이다.
 */

// --------------------------------------------------------------------------- 시트 행
export type SheetStatus = "published" | "draft";
export type SheetKind = "missions" | "ananta_missions";

/** 실버 팰리스 `missions` 행 — 공통 10열 + 확장 3열(category·tip·likes). */
export interface MissionRow {
  status: string;
  slug: string;
  title: string;
  aliases: string[];
  next_action: string;
  location_or_requirement: string;
  steps: string[];
  game_version: string;
  verified_at: string;
  source_url?: string;
  category?: string;
  tip?: string;
  likes?: number;
  [extra: string]: unknown;
}

/** 무한대(ANANTA) `ananta_missions` 행 — 공통 10열 + 확장 8열(18열). */
export interface AnantaMissionRow extends MissionRow {
  region?: string;
  district?: string;
  chapter?: string;
  open_world_elements?: string[];
  official_source_url?: string;
}

export interface SheetParseResult<T> {
  ok: boolean;
  blocked: boolean;
  columns: readonly string[];
  total_rows: number;
  header: string[];
  structural_errors: string[];
  problems: string[];
  published: T[];
  draft_excluded: number;
  duplicate_slug_excluded: number;
  invalid_excluded: number;
  duplicate_slugs: Record<string, number[]>;
}

// --------------------------------------------------------------------------- 캐시 · Stale 폴백
export type SheetSource = "fresh" | "cache" | "stale" | "empty";

export type OpsLogEvent =
  | "cache_hit_fresh"
  | "upstream_refresh_ok"
  | "stale_cache_fallback"
  | "cold_start_upstream_failure";

export type UpstreamErrorCode =
  | "upstream_timeout"
  | "upstream_5xx"
  | "upstream_invalid_payload"
  | "upstream_error";

export type UpstreamErrorKind = "timeout" | "invalid_payload" | "http" | "unknown";

export interface CacheResult<T> {
  /** 제공할 값. 콜드 스타트 실패면 null. */
  value: T | null;
  source: SheetSource;
  stale: boolean;
  warning: "stale_cache_fallback" | "cold_start_upstream_failure" | null;
  error: string | null;
  error_code: UpstreamErrorCode | null;
  upstream_status: number | null;
  upstream_called: boolean;
  upstream_calls: number;
  fetched_at: number | null;
  cache_age: number | null;
}

/** 127-A `127a-ops-log-v1` 운영 로그 1줄 — 원문 검색어·자유 텍스트 없음. */
export interface OpsLogRecord {
  ts: string;
  tab: string;
  event: OpsLogEvent;
  cache_age_s: number | null;
  upstream_status: number | null;
  fallback_used: boolean;
  error_code: UpstreamErrorCode | null;
  rows_served: number;
}

export interface SheetHealthState {
  configured: boolean;
  credentials_present: boolean;
  status: "not_connected_mock_contract_only" | "credentials_present_live_unverified";
  missing: string[];
  cache: {
    initialized: boolean;
    source: SheetSource | "uninitialized";
    fetched_at: number | null;
    cache_age_s: number | null;
    rows_published: number;
    upstream_calls: number;
    last_event: OpsLogEvent | null;
    last_error_code: UpstreamErrorCode | null;
    stale_fallback_used: boolean;
  };
}

// --------------------------------------------------------------------------- 검색
export type SearchKind = "mission" | "ananta-mission";

export type SearchMatch =
  | "chosung_exact"
  | "chosung_prefix"
  | "chosung_word"
  | "exact"
  | "combo_item"
  | "combo_game"
  | "title"
  | "alias"
  | "partial"
  | "desc";

export interface SearchIndexEntry {
  id: string;
  kind: SearchKind;
  slug: string;
  title: string;
  /** 별칭·키워드(alias) 문자열 — 공백 구분. */
  keys: string;
  /** 보조 설명(다음 행동·위치·카테고리 등). */
  sub: string;
  href: string;
  /** 마지막 검증일(YYYY-MM-DD) — 있으면 정렬·표시용. */
  verified_at?: string;
}

export interface SearchHit {
  id: string;
  kind: SearchKind;
  slug: string;
  title: string;
  subtitle: string;
  href: string;
  score: number;
  match: SearchMatch;
  /** 한글 초성 3단계 중 걸린 단계(1 정확 · 2 접두 · 3 단어 통째). 초성이 아니면 null. */
  chosung_stage: 1 | 2 | 3 | null;
}

export interface SearchOutcome {
  /** 공백 정규화된 표시용 검색어(원문 그대로 저장하지 않는다). */
  query: string;
  /** 로그용 정규화 검색어. PII·빈 값이면 null. */
  query_norm: string | null;
  /** PII 가드에 걸렸는지. */
  pii_blocked: boolean;
  /** 결과 0건이고 안전한 검색어일 때만 값, 아니면 null (149-C PII 페이로드 → null). */
  zero_result_query: string | null;
  results: SearchHit[];
  total: number;
}

// --------------------------------------------------------------------------- 분석(이벤트 수집)
export type AnalyticsLang = "ko" | "en" | "zh-Hant";

/** 173-A: 기기 분류 4값 — User-Agent 원문·IP 는 저장하지 않는다(006_analytics_dimensions.sql). */
export type DeviceClass = "mobile" | "tablet" | "desktop" | "unknown";

export interface SearchEventInput {
  /** 익명 세션 UUID(30분 anchor). 개인 식별 정보 아님. */
  session_id: string;
  /** 정규화 검색어 1~80자 · PII 금지. */
  query_norm: string;
  /** 결과 수. -1 = 목록 없음(unknown). */
  results: number;
  lang?: AnalyticsLang;
  is_test?: boolean;
  /** 173-A: 검색이 일어난 게임 허브 slug(`^[a-z0-9-]+$` · 1~40자). 미전달·형식 위반은 null. */
  game_slug?: string | null;
}

export interface PageViewInput {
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
  /** 173-A: 기기 종류 분류값(mobile·tablet·desktop·unknown). 미전달·그 밖의 값은 null. */
  device_class?: DeviceClass | null;
}

export type AnalyticsStorage = "supabase" | "not_configured" | "skipped" | "error";

export interface RecordResult {
  stored: boolean;
  storage: AnalyticsStorage;
  error_code: string | null;
}

// --------------------------------------------------------------------------- API 응답
export interface SearchEventResponse {
  ok: true;
  stored: boolean;
  storage: AnalyticsStorage;
  query_norm: string | null;
  pii_blocked: boolean;
  results: number;
  zero_result_query: string | null;
}

export interface ApiErrorResponse {
  ok: false;
  error: string;
}

export interface HealthResponse {
  ok: true;
  status: "ok" | "degraded";
  mode: "production_ready" | "fallback_safe";
  version: string;
  time: string;
  env: { present: string[]; missing: string[] };
  sheets: {
    missions: SheetHealthState;
    ananta_missions: SheetHealthState;
  };
  supabase: { configured: boolean; missing: string[] };
  analytics: { storage_ready: boolean; search_events_table: string; page_views_table: string };
  site: { url_configured: boolean; origin: string };
}
