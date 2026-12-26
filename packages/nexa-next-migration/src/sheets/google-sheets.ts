/**
 * 141-A Google Sheets 실연결 어댑터 초안 — Google Sheets API v4 values.get (읽기 전용).
 *
 * · 필요한 값은 시트 ID·탭·범위와 서비스 계정 자격증명뿐이며 **모두 서버 전용 환경변수**다.
 * · 값은 로그·오류 메시지·응답에 절대 남기지 않는다(connectionStatus 는 환경변수 이름의 존재 여부만 본다).
 * · 실제 연결 검증은 아직 못 했다 — 자격증명·시트 ID 없이 `not_connected_mock_contract_only` 로 표시한다.
 * · 이 모듈을 import 해도 환경변수가 없으면 외부 호출은 0 이다(loaders 가 대상 없음을 먼저 확인).
 */
import { ENV_NAMES, requireServerRuntime } from "../env";
import { UpstreamError } from "./cache";

export const SHEETS_API_BASE = "https://sheets.googleapis.com/v4/spreadsheets";
export const SHEETS_READONLY_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly";
export const DEFAULT_SHEET_TIMEOUT_MS = 5000;
export const DEFAULT_SHEET_CACHE_TTL_SECONDS = 300;

export interface SheetTarget {
  sheetId: string;
  tab: string;
  range: string;
}

export type SheetConnectionState =
  | "not_connected_mock_contract_only"
  | "credentials_present_live_unverified";

export interface SheetConnectionStatus {
  status: SheetConnectionState;
  live_fetch_attempted: false;
  missing: string[];
}

function trimOrNull(value: string | undefined): string | null {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed === "" ? null : trimmed;
}

/** 실버 팰리스 `missions` 시트 대상. 시트 ID 가 없으면 null(연결 전). */
export function readMissionsSheetTarget(): SheetTarget | null {
  const sheetId = trimOrNull(process.env.NEXA_MISSIONS_SHEET_ID);
  if (!sheetId) return null;
  const tab = trimOrNull(process.env.NEXA_MISSIONS_SHEET_TAB) ?? "missions";
  const range = trimOrNull(process.env.NEXA_MISSIONS_SHEET_RANGE) ?? `${tab}!A1:M`;
  return { sheetId, tab, range };
}

/** ANANTA `ananta_missions` 시트 대상(공통 10열 + 확장 8열 = 18열 → A1:R). */
export function readAnantaSheetTarget(): SheetTarget | null {
  const sheetId = trimOrNull(process.env.NEXA_ANANTA_SHEET_ID);
  if (!sheetId) return null;
  const tab = trimOrNull(process.env.NEXA_ANANTA_SHEET_TAB) ?? "ananta_missions";
  const range = trimOrNull(process.env.NEXA_ANANTA_SHEET_RANGE) ?? `${tab}!A1:R`;
  return { sheetId, tab, range };
}

/** 캐시 TTL(기본 300초 = 5분 ISR 과 동일) · 업스트림 타임아웃(기본 5000ms). */
export function readSheetAdapterOptions(): { ttlSeconds: number; timeoutMs: number } {
  const ttl = Number.parseInt(process.env.NEXA_SHEET_CACHE_TTL_SECONDS ?? "", 10);
  const timeout = Number.parseInt(process.env.NEXA_SHEET_FETCH_TIMEOUT_MS ?? "", 10);
  return {
    ttlSeconds: Number.isFinite(ttl) && ttl > 0 ? ttl : DEFAULT_SHEET_CACHE_TTL_SECONDS,
    timeoutMs: Number.isFinite(timeout) && timeout > 0 ? timeout : DEFAULT_SHEET_TIMEOUT_MS,
  };
}

/** 환경변수의 존재 여부만 확인한다 — 값은 읽어서 출력하지 않는다. */
export function sheetsConnectionStatus(
  target: SheetTarget | null,
  sheetIdVar: string,
): SheetConnectionStatus {
  const hasServiceAccount =
    Boolean(trimOrNull(process.env.GOOGLE_SERVICE_ACCOUNT_EMAIL)) &&
    Boolean(trimOrNull(process.env.GOOGLE_PRIVATE_KEY));
  const hasCredentialsFile = Boolean(trimOrNull(process.env.GOOGLE_APPLICATION_CREDENTIALS));
  const hasCredentials = hasServiceAccount || hasCredentialsFile;
  const missing: string[] = [];
  if (!target) missing.push(sheetIdVar);
  if (!hasCredentials) {
    missing.push(ENV_NAMES.googleServiceAccountEmail, ENV_NAMES.googlePrivateKey);
  }
  return {
    status: missing.length === 0 ? "credentials_present_live_unverified" : "not_connected_mock_contract_only",
    live_fetch_attempted: false,
    missing,
  };
}

export interface GoogleServiceAccountCredentials {
  client_email: string;
  private_key: string;
}

/** 서비스 계정 자격증명 — 환경변수(이메일 + 개인키)에서만 만든다. 파일 경로는 라이브러리가 읽는다. */
export function readGoogleCredentialsFromEnv(): GoogleServiceAccountCredentials | null {
  const email = trimOrNull(process.env.GOOGLE_SERVICE_ACCOUNT_EMAIL);
  const rawKey = process.env.GOOGLE_PRIVATE_KEY;
  if (!email || !rawKey) return null;
  // Vercel 환경변수에는 줄바꿈이 `\n` 문자열로 들어가므로 실제 줄바꿈으로 되돌린다.
  const privateKey = rawKey.includes("\\n") ? rawKey.replaceAll("\\n", "\n") : rawKey;
  return { client_email: email, private_key: privateKey };
}

/** OAuth2 액세스 토큰 — google-auth-library 는 Next.js 앱에 설치될 때만 동적 import 한다(초안 미설치). */
export async function getGoogleAccessToken(): Promise<string> {
  requireServerRuntime("google sheets access token");
  const credentials = readGoogleCredentialsFromEnv();
  const authModule = (await import("google-auth-library")) as unknown as {
    GoogleAuth: new (options: {
      credentials?: GoogleServiceAccountCredentials;
      scopes?: string[];
    }) => {
      getClient(): Promise<{ getAccessToken(): Promise<{ token?: string | null } | null> }>;
    };
  };
  const auth = credentials
    ? new authModule.GoogleAuth({ credentials, scopes: [SHEETS_READONLY_SCOPE] })
    : new authModule.GoogleAuth({ scopes: [SHEETS_READONLY_SCOPE] });
  const client = await auth.getClient();
  const token = await client.getAccessToken();
  if (!token || !token.token) {
    throw new UpstreamError("unknown", "google access token unavailable");
  }
  return token.token;
}

export type SheetValues = string[][];

export interface FetchSheetValuesInit {
  fetchImpl?: typeof fetch;
  accessToken?: string;
  signal?: AbortSignal;
}

/**
 * Google Sheets API v4 `values.get` — ROWS · FORMATTED_VALUE(셀 문자열 그대로) 조회.
 * 비 2xx 는 UpstreamError("http", status) 로 던져 캐시가 Stale 폴백·오류 분류를 하게 한다.
 */
export async function fetchSheetValues(
  target: SheetTarget,
  init: FetchSheetValuesInit = {},
): Promise<SheetValues> {
  requireServerRuntime("google sheets fetch");
  const fetchFn = init.fetchImpl ?? fetch;
  const accessToken = init.accessToken ?? (await getGoogleAccessToken());
  const url =
    `${SHEETS_API_BASE}/${encodeURIComponent(target.sheetId)}/values/` +
    `${encodeURIComponent(target.range)}?majorDimension=ROWS&valueRenderOption=FORMATTED_VALUE`;

  const response = await fetchFn(url, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      Accept: "application/json",
    },
    signal: init.signal,
    cache: "no-store",
  });

  if (!response.ok) {
    throw new UpstreamError("http", `sheets upstream status ${response.status}`, response.status);
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new UpstreamError("invalid_payload", "sheets response is not valid JSON");
  }
  if (payload === null || typeof payload !== "object") {
    throw new UpstreamError("invalid_payload", "sheets response is not an object");
  }
  const values = (payload as { values?: unknown }).values;
  if (values === undefined) return []; // 빈 시트 — 헤더 없음 → 파서가 빈 응답으로 차단
  if (!Array.isArray(values)) {
    throw new UpstreamError("invalid_payload", "sheets response values is not an array");
  }
  return values.map((row) =>
    Array.isArray(row) ? row.map((cell) => (cell === null || cell === undefined ? "" : String(cell))) : [String(row)],
  );
}
