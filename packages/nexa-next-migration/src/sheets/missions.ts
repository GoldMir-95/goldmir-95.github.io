/**
 * 141-A 실버 팰리스 `missions` 시트 로더 — App Router 서버 컴포넌트용 초안.
 *
 *   export const revalidate = 300  → 5분 ISR (라우트 파일 예시: src/app-router/examples/silver-palace-page.example.tsx)
 *   getPublishedMissions() → StaleWhileErrorCache(300초 TTL) → 시트 조회 → parseMissionsSheet → published 만
 *
 * · 시트 ID(NEXA_MISSIONS_SHEET_ID)가 없으면 외부 호출 0 · `not_connected_mock_contract_only` 결과(빈 목록).
 * · 시트가 깨진 응답(구조 오류)을 주면 갱신 실패로 보고 직전 정상 스냅샷을 유지한다(Stale).
 * · draft 행 · 중복 slug 행 · 검증 실패 행은 published 목록에서 빠진다.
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
  readMissionsSheetTarget,
  readSheetAdapterOptions,
  sheetsConnectionStatus,
  type SheetConnectionStatus,
} from "./google-sheets";
import { parseMissionsSheet, type MissionRow } from "./validate";

export const MISSIONS_REVALIDATE_SECONDS = 300;
export const MISSIONS_SHEET_TAB = "missions";
export const MISSIONS_HUB_ROUTE = "/silver-palace/";

export interface MissionSheetSnapshot {
  rows: MissionRow[];
  total_rows: number;
  excluded: {
    draft: number;
    duplicate_slug: number;
    invalid: number;
  };
  problems: string[];
  fetched_at: number;
}

/** 업스트림 1회 조회 → 파싱 → 공개(published) 스냅샷. 구조 오류는 UpstreamError 로 던진다. */
export async function loadMissionsSnapshot(signal?: AbortSignal): Promise<MissionSheetSnapshot> {
  const target = readMissionsSheetTarget();
  if (!target) throw new UpstreamError("invalid_payload", "NEXA_MISSIONS_SHEET_ID is not configured");
  const token = await getGoogleAccessToken();
  const values = await fetchSheetValues(target, { accessToken: token, signal });
  const parsed = parseMissionsSheet(values);
  if (parsed.blocked) {
    throw new UpstreamError("invalid_payload", `missions sheet blocked: ${parsed.structural_errors.join("; ")}`);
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

export function getMissionsSheetConnectionStatus(): SheetConnectionStatus {
  return sheetsConnectionStatus(readMissionsSheetTarget(), "NEXA_MISSIONS_SHEET_ID");
}

export function createMissionsCache(): StaleWhileErrorCache<MissionSheetSnapshot> {
  const options = readSheetAdapterOptions();
  return new StaleWhileErrorCache<MissionSheetSnapshot>(
    (signal) => loadMissionsSnapshot(signal),
    {
      ttlSeconds: options.ttlSeconds,
      timeoutMs: options.timeoutMs,
      tab: MISSIONS_SHEET_TAB,
      countRows: (snapshot) => snapshot.rows.length,
    },
  );
}

let missionsCache: StaleWhileErrorCache<MissionSheetSnapshot> | null = null;

/** 공개 임무 목록 — 5분 TTL 인메모리 캐시 + Stale 폴백. */
export async function getPublishedMissions(nowSeconds?: number): Promise<CacheResult<MissionSheetSnapshot>> {
  if (readMissionsSheetTarget() === null) {
    return notConnectedResult<MissionSheetSnapshot>(MISSIONS_SHEET_TAB);
  }
  if (missionsCache === null) missionsCache = createMissionsCache();
  return missionsCache.get(nowSeconds);
}

/** 캐시 재생성(운영자 수동 초기화·테스트용). */
export function resetMissionsCache(): void {
  missionsCache = null;
}
