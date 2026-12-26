/**
 * 141-A 무한대(ANANTA) `ananta_missions` 시트 로더 — 18열 계약 + `/ananta/missions/[slug]` 소비 구조 초안.
 *
 * 규칙 출처: 120-A 스키마 · 127-A 연결 계약(Python) 을 App Router용 TypeScript 로 옮긴 초안.
 * · 라우트: `/ananta/missions/{slug}` (ko) · `/en/ananta/missions/{slug}` · `/zh-hant/ananta/missions/{slug}`
 *   URL 은 slug 로만 결정된다(제목을 바꿔도 같은 slug 면 URL 불변).
 * · published 만 노출 · draft · 중복 slug · 검증 실패 행 제외 · official_source_url 공식 호스트만.
 * · 5분 ISR(revalidate = 300) + 300초 TTL Stale 캐시 — missions.ts 와 같은 캐시 구현을 쓴다.
 */
import {
  StaleWhileErrorCache,
  notConnectedResult,
  UpstreamError,
  type CacheResult,
} from "./cache";
import {
  fetchSheetValues,
  getGoogleAccessToken,
  readAnantaSheetTarget,
  readSheetAdapterOptions,
  sheetsConnectionStatus,
  type SheetConnectionStatus,
} from "./google-sheets";
import { parseAnantaMissionsSheet, type AnantaMissionRow } from "./validate";

export const ANANTA_MISSIONS_REVALIDATE_SECONDS = 300;
export const ANANTA_MISSIONS_SHEET_TAB = "ananta_missions";
export const ANANTA_MISSION_ROUTE = "/ananta/missions/[slug]";
export const ANANTA_MISSION_ROUTE_PREFIX = "/ananta/missions/";
export const ANANTA_MISSION_LANGS = ["ko", "en", "zh-Hant"] as const;
export type AnantaMissionLang = (typeof ANANTA_MISSION_LANGS)[number];

export const ANANTA_MISSION_LANG_PREFIXES: Readonly<Record<AnantaMissionLang, string>> = {
  ko: "",
  en: "/en",
  "zh-Hant": "/zh-hant",
};

export interface AnantaMissionSnapshot {
  rows: AnantaMissionRow[];
  total_rows: number;
  excluded: {
    draft: number;
    duplicate_slug: number;
    invalid: number;
  };
  problems: string[];
  fetched_at: number;
}

/** slug + 언어 → 정본 경로. URL 은 slug 로만 결정된다. */
export function anantaMissionUrl(slug: string, lang: AnantaMissionLang = "ko"): string {
  return `${ANANTA_MISSION_LANG_PREFIXES[lang]}${ANANTA_MISSION_ROUTE_PREFIX}${slug}`;
}

export interface AnantaMissionPaths {
  params: { slug: string };
  route: typeof ANANTA_MISSION_ROUTE;
  canonical: string;
  alternates: Record<AnantaMissionLang, string>;
}

export function anantaMissionPaths(slug: string): AnantaMissionPaths {
  return {
    params: { slug },
    route: ANANTA_MISSION_ROUTE,
    canonical: anantaMissionUrl(slug, "ko"),
    alternates: {
      ko: anantaMissionUrl(slug, "ko"),
      en: anantaMissionUrl(slug, "en"),
      "zh-Hant": anantaMissionUrl(slug, "zh-Hant"),
    },
  };
}

/** generateStaticParams 용 — published 행의 slug 만 정적 파라미터가 된다. */
export function anantaMissionStaticParams(
  rows: readonly Pick<AnantaMissionRow, "slug">[],
): Array<{ slug: string }> {
  return rows.map((row) => ({ slug: row.slug }));
}

export async function loadAnantaMissionsSnapshot(
  signal?: AbortSignal,
): Promise<AnantaMissionSnapshot> {
  const target = readAnantaSheetTarget();
  if (!target) throw new UpstreamError("invalid_payload", "NEXA_ANANTA_SHEET_ID is not configured");
  const token = await getGoogleAccessToken();
  const values = await fetchSheetValues(target, { accessToken: token, signal });
  const parsed = parseAnantaMissionsSheet(values);
  if (parsed.blocked) {
    throw new UpstreamError(
      "invalid_payload",
      `ananta_missions sheet blocked: ${parsed.structural_errors.join("; ")}`,
    );
  }
  return {
    rows: parsed.published,
    total_rows: parsed.total_rows,
    excluded: {
      draft: parsed.draft_excluded,
      duplicate_slug: parsed.duplicate_slug_excluded,
      invalid: parsed.invalid_excluded,
    },
    problems: parsed.problems,
    fetched_at: Date.now() / 1000,
  };
}

export function getAnantaMissionsSheetConnectionStatus(): SheetConnectionStatus {
  return sheetsConnectionStatus(readAnantaSheetTarget(), "NEXA_ANANTA_SHEET_ID");
}

export function createAnantaMissionsCache(): StaleWhileErrorCache<AnantaMissionSnapshot> {
  const options = readSheetAdapterOptions();
  return new StaleWhileErrorCache<AnantaMissionSnapshot>(
    (signal) => loadAnantaMissionsSnapshot(signal),
    {
      ttlSeconds: options.ttlSeconds,
      timeoutMs: options.timeoutMs,
      tab: ANANTA_MISSIONS_SHEET_TAB,
      countRows: (snapshot) => snapshot.rows.length,
    },
  );
}

let anantaCache: StaleWhileErrorCache<AnantaMissionSnapshot> | null = null;

export async function getPublishedAnantaMissions(
  nowSeconds?: number,
): Promise<CacheResult<AnantaMissionSnapshot>> {
  if (readAnantaSheetTarget() === null) {
    return notConnectedResult<AnantaMissionSnapshot>(ANANTA_MISSIONS_SHEET_TAB);
  }
  if (anantaCache === null) anantaCache = createAnantaMissionsCache();
  return anantaCache.get(nowSeconds);
}

export function resetAnantaMissionsCache(): void {
  anantaCache = null;
}
