/**
 * 168-A — Next.js API 공통 레이트 리밋 유틸 (슬라이딩 윈도우 · IP/브라우저 해시 키 · 순수 모듈).
 *
 * next/server 에 의존하지 않는다 — route.ts 가 이 모듈의 결과를 NextResponse 로 옮기기만 한다.
 * Node 런타임(`runtime = "nodejs"`) 전용이며 `node:crypto` 로만 해시한다.
 *
 * 계약
 *   · 키는 원문 IP·브라우저 ID 를 절대 저장하지 않는다. SHA-256 64-hex 해시만 쓴다.
 *       - 브라우저 ID 헤더(x-nexa-browser-id · x-nexa-device-hash · x-browser-id)가 있으면 그 해시.
 *       - 없으면 클라이언트 IP(x-forwarded-for 첫 값 순서) + User-Agent 해시.
 *       - 둘 다 없으면 User-Agent 해시(anon).
 *   · 슬라이딩 윈도우 — 키마다 최근 windowSec 초 안의 요청 시각(ms) 목록을 유지한다.
 *     창 안의 요청 수가 limit 이상이면 429 이고, `Retry-After`(초) 를 붙인다.
 *   · 정책(RATE_LIMIT_POLICIES)은 라우트별 버킷 이름·limit·windowSec 을 한 곳에서 정한다.
 *   · 메모리 저장(서버 인스턴스 단위) — 인스턴스 간 공유는 외부 저장소로 옮긴다(문서 §4).
 *
 * 라우트 사용례 (route.ts)
 *   const limited = enforceRateLimit(request, "reports");
 *   if (!limited.allowed) {
 *     return respond({ status: 429, body: rateLimitBody(limited.decision), headers: limited.headers });
 *   }
 */
import { createHash } from "node:crypto";

// ============================================================================ 정책
export interface RateLimitPolicy {
  readonly bucket: string;
  readonly limit: number;
  readonly windowSec: number;
}

/** 라우트별 정책 — 버킷 이름이 메모리 저장소의 네임스페이스 역할도 한다. */
export const RATE_LIMIT_POLICIES = {
  events_search: { bucket: "events_search", limit: 120, windowSec: 60 },
  reports: { bucket: "reports", limit: 20, windowSec: 60 },
  tips_read: { bucket: "tips_read", limit: 120, windowSec: 60 },
  tips_write: { bucket: "tips_write", limit: 30, windowSec: 60 },
  lfg_read: { bucket: "lfg_read", limit: 120, windowSec: 60 },
  lfg_write: { bucket: "lfg_write", limit: 30, windowSec: 60 },
  lfg_join: { bucket: "lfg_join", limit: 60, windowSec: 60 },
} as const satisfies Record<string, RateLimitPolicy>;

export type RateLimitPolicyName = keyof typeof RATE_LIMIT_POLICIES;

/** 메모리 저장소 상한 — 넘으면 가장 오래 갱신되지 않은 키부터 버린다(LRU 순서). */
export const MAX_TRACKED_KEYS = 5000;

/** 클라이언트 IP 를 실어 오는 헤더 — 신뢰 경계는 배포 프록시(문서 §4). */
export const IP_HEADER_ORDER = [
  "cf-connecting-ip",
  "x-real-ip",
  "x-forwarded-for",
  "true-client-ip",
] as const;

/** 브라우저/기기 해시를 실어 오는 선택 헤더(클라이언트가 보내면 IP 보다 우선). */
export const BROWSER_ID_HEADERS = [
  "x-nexa-browser-id",
  "x-nexa-device-hash",
  "x-browser-id",
] as const;

export type ClientIdentityKind = "browser" | "ip_ua" | "anon";

export interface ClientIdentity {
  /** 레이트 리밋 버킷 키(해시 64-hex). 원문 IP·브라우저 ID 가 아니다. */
  readonly key: string;
  readonly kind: ClientIdentityKind;
  /** IP 해시(64-hex) 또는 null — 원문 IP 는 어디에도 돌려주지 않는다. */
  readonly ipHash: string | null;
  readonly browserHash: string | null;
}

// ============================================================================ 해시 · 식별
export function sha256Hex(value: string): string {
  return createHash("sha256").update(value, "utf8").digest("hex");
}

/** 도메인 분리 해시 — 같은 값이라도 scope 가 다르면 다른 해시가 된다. */
export function hashRateLimitIdentity(value: string, scope = "rate-limit"): string {
  return sha256Hex(`${scope}\u0000${value}`);
}

const IPV4_RE =
  /^(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])(?:\.(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])){3}$/;
const IPV6_RE = /^[0-9a-fA-F:]{2,45}$/;
const BROWSER_ID_RE = /^[a-z0-9._:-]{8,128}$/;

/** IP 원문을 정규화한다(IPv4 · IPv6 · `[::1]:443` · `1.2.3.4:5678` · zone id 제거). 실패 시 null. */
export function normalizeClientIp(raw: string | null | undefined): string | null {
  if (typeof raw !== "string") return null;
  let value = raw.trim();
  if (!value) return null;
  if (value.startsWith("[")) {
    const end = value.indexOf("]");
    if (end === -1) return null;
    value = value.slice(1, end);
  } else if (/^[0-9.]+:[0-9]+$/.test(value)) {
    value = value.slice(0, value.lastIndexOf(":"));
  }
  if (value.includes("%")) value = value.split("%")[0];
  if (IPV4_RE.test(value)) return value;
  if (value.includes(":") && IPV6_RE.test(value)) return value.toLowerCase();
  return null;
}

/** 요청 헤더에서 클라이언트 IP 를 찾는다(X-Forwarded-For 는 첫 값). 없으면 null. */
export function clientIpFromRequest(request: Request): string | null {
  for (const name of IP_HEADER_ORDER) {
    const raw = request.headers.get(name);
    if (!raw) continue;
    for (const part of raw.split(",")) {
      const ip = normalizeClientIp(part);
      if (ip) return ip;
    }
  }
  return null;
}

/** 클라이언트가 보낸 브라우저/기기 해시 헤더(소문자 정규화). 없으면 null. */
export function browserIdFromRequest(request: Request): string | null {
  for (const name of BROWSER_ID_HEADERS) {
    const raw = request.headers.get(name);
    if (!raw) continue;
    const normalized = raw.trim().toLowerCase();
    if (BROWSER_ID_RE.test(normalized)) return normalized;
  }
  return null;
}

/** 요청 → 해시 키 신원. 원문 IP·브라우저 ID 는 돌려주지 않는다. */
export function deriveClientIdentity(request: Request): ClientIdentity {
  const browser = browserIdFromRequest(request);
  const ip = clientIpFromRequest(request);
  const userAgent = request.headers.get("user-agent") ?? "";
  const ipHash = ip ? hashRateLimitIdentity(ip, "rate-limit-ip") : null;
  const browserHash = browser ? hashRateLimitIdentity(browser, "rate-limit-browser") : null;

  if (browserHash) {
    return {
      key: hashRateLimitIdentity(`browser:${browserHash}`, "rate-limit-key"),
      kind: "browser",
      ipHash,
      browserHash,
    };
  }
  if (ipHash) {
    const uaHash = sha256Hex(userAgent).slice(0, 16);
    return {
      key: hashRateLimitIdentity(`ipua:${ipHash}:${uaHash}`, "rate-limit-key"),
      kind: "ip_ua",
      ipHash,
      browserHash: null,
    };
  }
  return {
    key: hashRateLimitIdentity(`anon:${userAgent}`, "rate-limit-key"),
    kind: "anon",
    ipHash: null,
    browserHash: null,
  };
}

// ============================================================================ 슬라이딩 윈도우
export interface SlidingWindowDecision {
  readonly allowed: boolean;
  readonly limit: number;
  /** 이번 판정 뒤 남은 요청 수(0 이상). */
  readonly remaining: number;
  /** 창 안의 요청 수(소비된 요청 포함). */
  readonly total: number;
  /** 막혔을 때만 1 이상 — 몇 초 뒤에 다시 시도할 수 있는지. 허용이면 0. */
  readonly retryAfterSec: number;
  /** 창이 비워지기 시작할 때까지 남은 초(헤더 X-RateLimit-Reset). */
  readonly resetAfterSec: number;
}

export interface SlidingWindowLimiter {
  /** 소비하지 않고 판정만 한다. */
  check(key: string, nowMs: number): SlidingWindowDecision;
  /** 기록만 한다(limit 초과 여부와 무관). */
  record(key: string, nowMs: number): void;
  /** 판정 → 허용이면 이번 요청을 기록한다(라우트가 쓰는 기본 동작). */
  consume(key: string, nowMs: number): SlidingWindowDecision;
  reset(): void;
  size(): number;
}

export interface SlidingWindowOptions {
  /** 창 안 최대 요청 수. 기본 60. */
  readonly limit?: number;
  /** 슬라이딩 창 길이(초). 기본 60. */
  readonly windowSec?: number;
  /** 메모리 키 상한. 기본 MAX_TRACKED_KEYS. */
  readonly maxKeys?: number;
}

export function createSlidingWindowLimiter(options: SlidingWindowOptions = {}): SlidingWindowLimiter {
  const limit = Math.max(1, Math.floor(options.limit ?? 60));
  const windowSec = Math.max(1, Math.floor(options.windowSec ?? 60));
  const maxKeys = Math.max(1, Math.floor(options.maxKeys ?? MAX_TRACKED_KEYS));
  const windowMs = windowSec * 1000;
  const hits = new Map<string, number[]>();

  function pruneList(list: number[], nowMs: number): number[] {
    const cutoff = nowMs - windowMs;
    let start = 0;
    while (start < list.length && list[start] <= cutoff) start += 1;
    return start === 0 ? list : list.slice(start);
  }

  function read(key: string, nowMs: number): number[] {
    const stored = hits.get(key);
    if (!stored) return [];
    const pruned = pruneList(stored, nowMs);
    if (pruned.length === 0) hits.delete(key);
    else hits.set(key, pruned);
    return pruned;
  }

  function resetAfterSec(list: number[], nowMs: number): number {
    if (list.length === 0) return windowSec;
    return Math.max(1, Math.ceil((list[0] + windowMs - nowMs) / 1000));
  }

  function blockedDecision(count: number, resetSec: number): SlidingWindowDecision {
    return { allowed: false, limit, remaining: 0, total: count, retryAfterSec: resetSec, resetAfterSec: resetSec };
  }

  function store(key: string, list: number[]): void {
    hits.delete(key);
    hits.set(key, list);
    while (hits.size > maxKeys) {
      const oldest = hits.keys().next().value;
      if (oldest === undefined) break;
      hits.delete(oldest);
    }
  }

  return {
    check(key: string, nowMs: number): SlidingWindowDecision {
      const list = read(key, nowMs);
      const resetSec = resetAfterSec(list, nowMs);
      if (list.length >= limit) return blockedDecision(list.length, resetSec);
      return {
        allowed: true,
        limit,
        remaining: Math.max(0, limit - list.length),
        total: list.length,
        retryAfterSec: 0,
        resetAfterSec: resetSec,
      };
    },
    record(key: string, nowMs: number): void {
      const list = read(key, nowMs);
      list.push(nowMs);
      store(key, list);
    },
    consume(key: string, nowMs: number): SlidingWindowDecision {
      const list = read(key, nowMs);
      if (list.length >= limit) return blockedDecision(list.length, resetAfterSec(list, nowMs));
      list.push(nowMs);
      store(key, list);
      return {
        allowed: true,
        limit,
        remaining: Math.max(0, limit - list.length),
        total: list.length,
        retryAfterSec: 0,
        resetAfterSec: resetAfterSec(list, nowMs),
      };
    },
    reset(): void {
      hits.clear();
    },
    size(): number {
      return hits.size;
    },
  };
}

// ============================================================================ 기본 저장소 · 라우트 진입점
const defaultLimiters = new Map<string, SlidingWindowLimiter>();

/** 정책 이름별 기본 리밋터(서버 인스턴스 메모리). */
export function getRateLimiter(policyName: RateLimitPolicyName): SlidingWindowLimiter {
  const existing = defaultLimiters.get(policyName);
  if (existing) return existing;
  const policy = RATE_LIMIT_POLICIES[policyName];
  const limiter = createSlidingWindowLimiter({ limit: policy.limit, windowSec: policy.windowSec });
  defaultLimiters.set(policyName, limiter);
  return limiter;
}

/** 테스트 격리용 — 기본 리밋터를 모두 비운다. */
export function resetRateLimitersForTests(): void {
  defaultLimiters.clear();
}

export interface RateLimitBody {
  readonly ok: false;
  readonly error: "rate_limited";
  readonly code: "rate_limited";
  readonly retry_after_s: number;
}

export interface RateLimitOutcome {
  readonly allowed: boolean;
  readonly policy: RateLimitPolicy;
  readonly policyName: RateLimitPolicyName;
  readonly decision: SlidingWindowDecision;
  /** 응답 헤더 — X-RateLimit-* · 막혔을 때만 Retry-After. Cache-Control 은 라우트가 붙인다. */
  readonly headers: Record<string, string>;
  /** 막혔을 때만 429 응답 본문(허용이면 null). */
  readonly body: RateLimitBody | null;
}

/** 429 응답 헤더 — Retry-After 는 막혔을 때만 붙인다(초). */
export function rateLimitHeaders(decision: SlidingWindowDecision, blocked: boolean): Record<string, string> {
  const headers: Record<string, string> = {
    "X-RateLimit-Limit": String(decision.limit),
    "X-RateLimit-Remaining": String(decision.remaining),
    "X-RateLimit-Reset": String(decision.resetAfterSec),
  };
  if (blocked) headers["Retry-After"] = String(Math.max(1, decision.retryAfterSec));
  return headers;
}

/** 429 응답 본문(라우트 공통 모양). */
export function rateLimitBody(decision: SlidingWindowDecision): RateLimitBody {
  return {
    ok: false,
    error: "rate_limited",
    code: "rate_limited",
    retry_after_s: Math.max(1, decision.retryAfterSec),
  };
}

export interface EnforceRateLimitOptions {
  readonly nowMs?: number;
  /** 테스트 주입용 — 기본은 정책 이름별 저장소. */
  readonly limiter?: SlidingWindowLimiter;
  /** 테스트 주입용 — 기본은 요청 헤더에서 파생. */
  readonly identity?: ClientIdentity;
}

/**
 * 라우트 진입점: 요청 신원을 해시 키로 바꾸고 → 정책 리밋터로 판정·소비한다.
 * 허용이면 `allowed: true` + 헤더(X-RateLimit-*), 막히면 `allowed: false` + 429 본문·Retry-After.
 */
export function enforceRateLimit(
  request: Request,
  policyName: RateLimitPolicyName,
  options: EnforceRateLimitOptions = {},
): RateLimitOutcome {
  const policy = RATE_LIMIT_POLICIES[policyName];
  const limiter = options.limiter ?? getRateLimiter(policyName);
  const nowMs = options.nowMs ?? Date.now();
  const identity = options.identity ?? deriveClientIdentity(request);
  const key = `${policy.bucket}:${identity.key}`;
  const decision = limiter.consume(key, nowMs);
  const blocked = !decision.allowed;
  return {
    allowed: decision.allowed,
    policy,
    policyName,
    decision,
    headers: rateLimitHeaders(decision, blocked),
    body: blocked ? rateLimitBody(decision) : null,
  };
}
