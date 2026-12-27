/**
 * 168-A — Next.js API 공통 보안·캐시 헤더 유틸 (순수 함수 · next/server 비의존).
 *
 * 모든 API JSON 응답에 붙이는 보안 헤더(SECURITY_HEADERS)와 Cache-Control·ETag 계산을 한 곳에 모은다.
 * route.ts 는 `withSecurityHeaders(...)` 로 자기 헤더를 감싸기만 한다.
 *
 *   · 보안 헤더 — X-Content-Type-Options: nosniff · Referrer-Policy: strict-origin-when-cross-origin ·
 *     X-Frame-Options: DENY · Permissions-Policy(카메라·마이크·위치 차단) · X-DNS-Prefetch-Control: off.
 *   · 캐시 — 기본은 no-store(개인·쓰기 응답). 공개 조회 응답은 buildCacheControl() 로 max-age·
 *     s-maxage·stale-while-revalidate 를 만든다.
 *   · ETag — 본문 SHA-256 을 base64url 27자로 줄인 강한 ETag(`"..."`). `If-None-Match` 가
 *     맞으면(약한 비교) 304 · 빈 본문을 고른다(evaluateConditional).
 *   · 헤더 이름은 대소문자를 구분하지 않으므로 mergeHeaderRecords 가 소문자 키로 합친다.
 */
import { createHash } from "node:crypto";

export type HeaderRecord = Record<string, string>;

/** 모든 API JSON 응답에 붙이는 기본 보안 헤더. */
export const SECURITY_HEADERS: Readonly<HeaderRecord> = Object.freeze({
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "DENY",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "X-DNS-Prefetch-Control": "off",
});

export const NO_STORE_CACHE_CONTROL = "no-store";

export const NO_STORE_HEADERS: Readonly<HeaderRecord> = Object.freeze({
  "Cache-Control": NO_STORE_CACHE_CONTROL,
});

/**
 * 헤더 묶음을 순서대로 합친다 — 뒤 묶음이 이기고, 이름 비교는 소문자로 한다.
 * 먼저 나온 이름의 표기(예: X-Content-Type-Options)를 유지한다.
 */
export function mergeHeaderRecords(...groups: ReadonlyArray<HeaderRecord | undefined>): HeaderRecord {
  const merged = new Map<string, { name: string; value: string }>();
  for (const group of groups) {
    if (!group) continue;
    for (const [name, value] of Object.entries(group)) {
      const key = name.toLowerCase();
      const previous = merged.get(key);
      merged.set(key, { name: previous ? previous.name : name, value: String(value) });
    }
  }
  const out: HeaderRecord = {};
  for (const entry of merged.values()) out[entry.name] = entry.value;
  return out;
}

/** 보안 헤더로 감싼다 — 같은 이름의 호출자 헤더가 있으면 호출자 값이 이긴다. */
export function withSecurityHeaders(headers?: HeaderRecord): HeaderRecord {
  return mergeHeaderRecords(SECURITY_HEADERS, headers);
}

// ============================================================================ Cache-Control
export interface CacheControlOptions {
  readonly visibility?: "public" | "private";
  readonly maxAge?: number;
  readonly sMaxAge?: number;
  readonly staleWhileRevalidate?: number;
  readonly immutable?: boolean;
}

function wholeSeconds(value: number, fallback = 0): number {
  if (!Number.isFinite(value)) return fallback;
  return Math.max(0, Math.floor(value));
}

/** `public, max-age=60, s-maxage=300, stale-while-revalidate=60` 형태를 만든다. */
export function buildCacheControl(options: CacheControlOptions = {}): string {
  const visibility = options.visibility ?? "public";
  const parts = [visibility, `max-age=${wholeSeconds(options.maxAge ?? 0)}`];
  if (options.sMaxAge !== undefined) parts.push(`s-maxage=${wholeSeconds(options.sMaxAge)}`);
  if (options.staleWhileRevalidate !== undefined) {
    parts.push(`stale-while-revalidate=${wholeSeconds(options.staleWhileRevalidate)}`);
  }
  if (options.immutable) parts.push("immutable");
  return parts.join(", ");
}

// ============================================================================ ETag · 조건부 응답
/** 본문(문자열 또는 바이트)을 SHA-256 해시한 강한 ETag. */
export function computeEtag(payload: string | Uint8Array): string {
  const digest = createHash("sha256").update(payload).digest("base64url");
  return `"${digest.slice(0, 27)}"`;
}

/** 약한 ETag 표기(W/"...")를 벗겨 비교용 형태로 만든다. */
export function normalizeEtag(tag: string): string {
  const trimmed = tag.trim();
  return trimmed.startsWith("W/") ? trimmed.slice(2) : trimmed;
}

/** If-None-Match 헤더가 ETag 와 맞는지(약한 비교 · `*` 허용). */
export function ifNoneMatchMatches(ifNoneMatch: string | null | undefined, etag: string): boolean {
  if (!ifNoneMatch) return false;
  const target = normalizeEtag(etag);
  for (const part of ifNoneMatch.split(",")) {
    const candidate = normalizeEtag(part);
    if (!candidate) continue;
    if (candidate === "*" || candidate === target) return true;
  }
  return false;
}

export interface HeaderCarrier {
  readonly headers: { get(name: string): string | null };
}

export interface ConditionalHeaderOptions {
  /** 기본 no-store. 공개 조회 응답이면 buildCacheControl(...) 값을 넘긴다. */
  readonly cacheControl?: string;
  /** 기본은 payload 로 계산. 호출자가 이미 만든 ETag 가 있으면 그 값. */
  readonly etag?: string;
  readonly extra?: HeaderRecord;
}

export interface ConditionalHeaderResult {
  readonly status: 200 | 304;
  readonly notModified: boolean;
  readonly etag: string;
  readonly headers: HeaderRecord;
}

/**
 * 조건부 JSON 응답 헤더를 계산한다.
 * If-None-Match 가 맞으면 304 · 빈 본문, 아니면 200 · 본문 전송(호출자가 status 로 분기).
 */
export function evaluateConditional(
  request: HeaderCarrier,
  payload: string | Uint8Array,
  options: ConditionalHeaderOptions = {},
): ConditionalHeaderResult {
  const etag = options.etag ?? computeEtag(payload);
  const cacheControl = options.cacheControl ?? NO_STORE_CACHE_CONTROL;
  const base: HeaderRecord = { "Cache-Control": cacheControl, ETag: etag };
  const headers = withSecurityHeaders(mergeHeaderRecords(base, options.extra));
  const notModified = ifNoneMatchMatches(request.headers.get("if-none-match"), etag);
  return { status: notModified ? 304 : 200, notModified, etag, headers };
}

export interface ApiHeaderOptions {
  /** 기본 no-store. */
  readonly cacheControl?: string;
  /** 있으면 ETag 헤더를 붙인다. */
  readonly etag?: string;
  readonly extra?: HeaderRecord;
}

/** 일반 JSON 응답용 헤더 묶음 — 보안 헤더 + Cache-Control(기본 no-store) + 선택 ETag. */
export function apiHeaders(options: ApiHeaderOptions = {}): HeaderRecord {
  const base: HeaderRecord = { "Cache-Control": options.cacheControl ?? NO_STORE_CACHE_CONTROL };
  if (options.etag) base.ETag = options.etag;
  return withSecurityHeaders(mergeHeaderRecords(base, options.extra));
}
