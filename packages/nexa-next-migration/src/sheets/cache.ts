/**
 * 141-A 시트 어댑터 캐시 — 5분(300초) TTL + 인메모리 Stale 폴백.
 *
 * 규칙 출처: scripts/cms_cache_sim.py · docs/120a · docs/127a (TTL 300초 · Stale 폴백 · 운영 로그 4이벤트).
 *   · age = now - fetched_at 이 `age < 300` 이면 신선 → 업스트림 호출 0 (ISR 5분과 같은 창).
 *   · age >= 300 이면 업스트림 시도.
 *       - 성공 → 새 값으로 교체, source = "fresh".
 *       - 실패(타임아웃·5xx·형식 오류) → **직전 정상 스냅샷 유지**, source = "stale",
 *         stale = true, warning = "stale_cache_fallback".
 *       - 캐시가 없는 콜드 스타트 실패 → value = null, source = "empty",
 *         warning = "cold_start_upstream_failure" (예외를 밖으로 던지지 않는다 — 페이지 크래시 방지).
 *   · Stale 폴백 뒤에도 fetched_at 은 그대로 → 다음 조회가 다시 업스트림을 시도한다.
 *   · 동시에 여러 요청이 만료를 만나면 in-flight 프로미스 하나를 공유한다(업스트림 폭주 방지).
 *   · 운영 로그는 127-A `127a-ops-log-v1` 필드 그대로 — 자유 텍스트·원문 검색어 없음.
 */
export type SheetSource = "fresh" | "cache" | "stale" | "empty";

export const TTL_SECONDS = 300;
export const WARN_STALE_FALLBACK = "stale_cache_fallback" as const;
export const WARN_COLD_START_FAILURE = "cold_start_upstream_failure" as const;

export const OPS_LOG_EVENTS = [
  "cache_hit_fresh",
  "upstream_refresh_ok",
  "stale_cache_fallback",
  "cold_start_upstream_failure",
] as const;
export type OpsLogEvent = (typeof OPS_LOG_EVENTS)[number];

export type UpstreamErrorCode =
  | "upstream_timeout"
  | "upstream_5xx"
  | "upstream_invalid_payload"
  | "upstream_error";

export type UpstreamErrorKind = "timeout" | "invalid_payload" | "http" | "unknown";

export class UpstreamError extends Error {
  readonly kind: UpstreamErrorKind;
  readonly status: number | null;

  constructor(kind: UpstreamErrorKind, message: string, status: number | null = null) {
    super(message);
    this.name = "UpstreamError";
    this.kind = kind;
    this.status = status;
  }
}

export interface CacheResult<T> {
  /** 제공할 값. 콜드 스타트 실패면 null. */
  value: T | null;
  source: SheetSource;
  stale: boolean;
  warning: typeof WARN_STALE_FALLBACK | typeof WARN_COLD_START_FAILURE | null;
  error: string | null;
  error_code: UpstreamErrorCode | null;
  upstream_status: number | null;
  upstream_called: boolean;
  upstream_calls: number;
  fetched_at: number | null;
  cache_age: number | null;
}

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

export interface CacheOptions<T> {
  ttlSeconds?: number;
  timeoutMs?: number;
  tab?: string;
  countRows?: (value: T) => number;
  nowMs?: () => number;
}

export function classifyUpstreamError(error: unknown): { code: UpstreamErrorCode; status: number } {
  if (error instanceof UpstreamError) {
    if (error.kind === "timeout") return { code: "upstream_timeout", status: 504 };
    if (error.kind === "invalid_payload") return { code: "upstream_invalid_payload", status: 502 };
    if (error.kind === "http" && error.status !== null) {
      return { code: "upstream_5xx", status: error.status };
    }
    return { code: "upstream_error", status: error.status ?? 500 };
  }
  const name = error instanceof Error ? error.name : "";
  const message = error instanceof Error ? error.message : String(error ?? "");
  if (
    name === "AbortError" ||
    name === "TimeoutError" ||
    /timeout|timed out|aborted/i.test(message)
  ) {
    return { code: "upstream_timeout", status: 504 };
  }
  const statusMatch = message.match(/\b5\d\d\b/);
  if (statusMatch) return { code: "upstream_5xx", status: Number.parseInt(statusMatch[0], 10) };
  return { code: "upstream_error", status: 500 };
}

function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error ?? "unknown upstream error");
}

export class StaleWhileErrorCache<T> {
  private readonly loader: (signal: AbortSignal) => Promise<T>;
  private readonly ttlSeconds: number;
  private readonly timeoutMs: number;
  private readonly tab: string;
  private readonly countRows: (value: T) => number;
  private readonly nowMs: () => number;

  private value: T | null = null;
  private fetchedAt: number | null = null;
  private upstreamCalls = 0;
  private inflight: Promise<{ value: T | null; error: unknown }> | null = null;

  constructor(loader: (signal: AbortSignal) => Promise<T>, options: CacheOptions<T> = {}) {
    this.loader = loader;
    this.ttlSeconds = options.ttlSeconds ?? TTL_SECONDS;
    this.timeoutMs = options.timeoutMs ?? 5000;
    this.tab = options.tab ?? "missions";
    this.countRows = options.countRows ?? (() => 0);
    this.nowMs = options.nowMs ?? (() => Date.now());
    if (this.ttlSeconds <= 0) throw new Error("ttlSeconds 는 1 이상이어야 합니다");
  }

  get upstream_calls(): number {
    return this.upstreamCalls;
  }

  private hasCache(): boolean {
    return this.value !== null && this.fetchedAt !== null;
  }

  private serve(
    now: number,
    base: Pick<CacheResult<T>, "source" | "stale" | "warning" | "error" | "error_code" | "upstream_status">,
  ): CacheResult<T> {
    const age = this.fetchedAt === null ? null : now - this.fetchedAt;
    return {
      value: this.value,
      source: base.source,
      stale: base.stale,
      warning: base.warning,
      error: base.error,
      error_code: base.error_code,
      upstream_status: base.upstream_status,
      upstream_called: false,
      upstream_calls: this.upstreamCalls,
      fetched_at: this.fetchedAt,
      cache_age: age,
    };
  }

  private async loadOnce(): Promise<{ value: T | null; error: unknown }> {
    this.upstreamCalls += 1;
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, this.timeoutMs);
    try {
      const loaded = await this.loader(controller.signal);
      if (loaded === null || loaded === undefined) {
        throw new UpstreamError("invalid_payload", "upstream returned empty payload");
      }
      return { value: loaded, error: null };
    } catch (error) {
      if (timedOut) {
        return { value: null, error: new UpstreamError("timeout", `upstream timeout after ${this.timeoutMs}ms`) };
      }
      return { value: null, error };
    } finally {
      clearTimeout(timer);
    }
  }

  /** now(초) 기준 캐시 조회. 만료면 업스트림 시도(성공 갱신 · 실패 시 직전 스냅샷 유지). */
  async get(nowSeconds?: number): Promise<CacheResult<T>> {
    const now = nowSeconds === undefined ? this.nowMs() / 1000 : nowSeconds;

    if (this.hasCache() && this.fetchedAt !== null && now - this.fetchedAt < this.ttlSeconds) {
      return this.serve(now, {
        source: "cache",
        stale: false,
        warning: null,
        error: null,
        error_code: null,
        upstream_status: null,
      });
    }

    if (this.inflight === null) {
      this.inflight = this.loadOnce().finally(() => {
        this.inflight = null;
      });
    }
    const { value, error } = await this.inflight;

    if (value !== null) {
      // 성공 갱신 — 새 값으로 교체(TTL 반열린 경계: age < ttl 이 신선)
      this.value = value;
      this.fetchedAt = now;
      return {
        value,
        source: "fresh",
        stale: false,
        warning: null,
        error: null,
        error_code: null,
        upstream_status: 200,
        upstream_called: true,
        upstream_calls: this.upstreamCalls,
        fetched_at: now,
        cache_age: 0,
      };
    }

    const { code, status } = classifyUpstreamError(error);
    if (this.hasCache()) {
      // 직전 정상 스냅샷 유지 — fetched_at 은 바꾸지 않는다(다음 조회에서 재시도).
      return {
        value: this.value,
        source: "stale",
        stale: true,
        warning: WARN_STALE_FALLBACK,
        error: errorMessage(error),
        error_code: code,
        upstream_status: status,
        upstream_called: true,
        upstream_calls: this.upstreamCalls,
        fetched_at: this.fetchedAt,
        cache_age: this.fetchedAt === null ? null : now - this.fetchedAt,
      };
    }

    // 콜드 스타트 실패 — 예외를 던지지 않고 빈 값 + 경고 플래그.
    return {
      value: null,
      source: "empty",
      stale: false,
      warning: WARN_COLD_START_FAILURE,
      error: errorMessage(error),
      error_code: code,
      upstream_status: status,
      upstream_called: true,
      upstream_calls: this.upstreamCalls,
      fetched_at: null,
      cache_age: null,
    };
  }

  /** 캐시 조회 결과 → 127-A 운영 로그 1줄. */
  toOpsLogRecord(result: CacheResult<T>, nowIso: string): OpsLogRecord {
    const event: OpsLogEvent =
      result.source === "cache"
        ? "cache_hit_fresh"
        : result.source === "fresh"
          ? "upstream_refresh_ok"
          : result.source === "stale"
            ? WARN_STALE_FALLBACK
            : WARN_COLD_START_FAILURE;
    const rowsServed = result.value === null ? 0 : this.countRows(result.value);
    return {
      ts: nowIso,
      tab: this.tab,
      event,
      cache_age_s: result.cache_age,
      upstream_status: result.upstream_status,
      fallback_used: result.stale,
      error_code: result.error_code,
      rows_served: rowsServed,
    };
  }

  /** 테스트·수동 초기화용. */
  reset(): void {
    this.value = null;
    this.fetchedAt = null;
    this.inflight = null;
  }
}

/** 연결 전 상태를 나타내는 공통 결과 — 업스트림 호출 0. */
export function notConnectedResult<T>(tab: string): CacheResult<T> {
  return {
    value: null,
    source: "empty",
    stale: false,
    warning: null,
    error: `${tab}: not_connected_mock_contract_only`,
    error_code: null,
    upstream_status: null,
    upstream_called: false,
    upstream_calls: 0,
    fetched_at: null,
    cache_age: null,
  };
}

export function isStaleSuccess<T>(result: CacheResult<T>): boolean {
  return result.stale === true && result.value !== null;
}
