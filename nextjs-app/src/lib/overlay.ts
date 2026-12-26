/**
 * 146-A: 오버레이 경량 API 공용 상수·순수 함수.
 * 네트워크·파일시스템에 의존하지 않는다(route.ts 와 테스트가 함께 사용).
 */

export const OVERLAY_GAMES: readonly string[] = ["tft", "lol", "silver-palace"];

export type OverlayGame = "tft" | "lol" | "silver-palace";

/** 응답 크기 계약: 비압축·gzip 모두 50KB(51,200 bytes) 미만. */
export const OVERLAY_MAX_RESPONSE_BYTES: number = 50 * 1024;

/** ETag/캐시 계약. */
export const OVERLAY_CACHE_CONTROL: string = "public, max-age=60, stale-while-revalidate=300";
export const OVERLAY_TTL_SEC: number = 60;

export function isOverlayGame(value: string): boolean {
  return OVERLAY_GAMES.includes(value);
}

function stripWeak(tag: string): string {
  const trimmed = tag.trim();
  return trimmed.startsWith("W/") ? trimmed.slice(2) : trimmed;
}

/**
 * RFC 9110 §13.1.2 If-None-Match 평가(GET 은 약한 비교).
 * - "*" 는 항상 일치
 * - 쉼표로 나열된 태그 중 하나라도 현재 ETag 와 같으면 일치
 * - "W/" 접두사는 무시
 */
export function matchesIfNoneMatch(headerValue: string | null, etag: string): boolean {
  if (!headerValue) {
    return false;
  }
  const target = stripWeak(etag);
  for (const part of headerValue.split(",")) {
    const candidate = part.trim();
    if (!candidate) {
      continue;
    }
    if (candidate === "*") {
      return true;
    }
    if (stripWeak(candidate) === target) {
      return true;
    }
  }
  return false;
}

export type OverlayBundle = {
  schema_version: string;
  game_slug: OverlayGame;
  patch_version: string;
  updated_at: string;
  ttl_sec: number;
  etag: string;
  checksum: string;
  data: unknown;
};
