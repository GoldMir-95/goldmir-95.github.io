/**
 * 147-A/148-A auth-adapter — 세션 핸들 단일 진입점(getSessionHandle).
 *
 * 목적
 *   · 라우트 핸들러·서버 코드가 "누구의 요청인가"를 한 곳에서 묻는다: getSessionHandle(request).
 *   · 운영(NODE_ENV === "production")에서는 Supabase Auth JWT 검증 결과만 신뢰한다.
 *       - Authorization: Bearer <access_token> → SessionVerifier.verify(token) → { userId, handle }
 *       - 검증기가 아직 연결되지 않았으면(기본값 null) **fail closed** — 핸들 없음(미인증).
 *       - x-nexa-handle 헤더는 운영에서 절대 읽지 않는다(무시하고 devHeaderIgnored = true 로 표시).
 *   · 개발/테스트(NODE_ENV !== "production")에서만 x-nexa-handle 헤더를 익명 핸들로 허용한다
 *     (144-A LFG 라우트가 쓰던 초안 방식 — 운영 코드 경로와 완전히 격리).
 *
 * Supabase Auth JWT 로의 교체 (151-A → 153-A 실배선)
 *   153-A: 운영 기본 검증기는 151-A supabase-auth.ts 의 verifySupabaseAccessToken(HS256 / RS256·ES256 JWKS) 이다.
 *   · Bearer 토큰이 있으면 기본 검증기(supabaseJwtVerifier)가 먼저 돌고, 설정 미비·잘못된 서명·만료 → null → 401(fail closed).
 *   · setSessionVerifier(fn) 로 다른 검증기를 주입하면 그것이 최우선이고, setSessionVerifier(null) 이면 기본값으로 돌아간다.
 *   · x-nexa-handle 헤더는 운영(NODE_ENV === "production")에서 절대 읽지 않는다(devHeaderIgnored = true 표시만).
 *
 *   서명 검증 없는 JWT payload 디코딩은 하지 않는다 — 검증되지 않은 값은 신원이 아니다.
 *
 * 이 모듈은 next·@supabase 를 import 하지 않는다(서버 전용 node:crypto 를 쓰는 같은 폴더 supabase-auth.ts 한 곳만 의존).
 * supabase-auth.ts 는 JWT 모양(3분할) 토큰이 들어올 때만 동적으로 불러온다 — 헤더 핸들·비JWT 토큰은 import 없이 fail closed.
 * Node 22 --experimental-strip-types 하네스에서도 그대로 import 해 쓴다.
 */

export const DEV_HANDLE_HEADER = "x-nexa-handle";
export const SESSION_HANDLE_PATTERN = /^[a-z0-9_]{3,24}$/;
export const UNAUTHORIZED_STATUS = 401 as const;
export const PRODUCTION_ENV = "production" as const;

export type SessionSource = "supabase-jwt" | "dev-header" | "none";

export interface SessionIdentity {
  /** 정규화된 익명 핸들(없으면 null). */
  handle: string | null;
  /** JWT sub(사용자 ID) — dev-header·미인증이면 null. */
  userId: string | null;
  source: SessionSource;
  /** 운영 JWT 검증을 통과했는지. dev-header 는 false(개발 전용 초안 신원). */
  authenticated: boolean;
  /** 운영에서 x-nexa-handle 헤더가 왔지만 무시했는지(감사 표시). */
  devHeaderIgnored: boolean;
  /** Authorization: Bearer 토큰이 있었는지. */
  tokenPresent: boolean;
}

export interface HeaderCarrier {
  headers: { get(name: string): string | null };
}

export interface VerifiedSession {
  userId: string;
  handle: string | null;
}

export type SessionVerifier = (
  token: string,
) => VerifiedSession | null | Promise<VerifiedSession | null>;

export type AuthEnvRecord = Readonly<Record<string, string | undefined>>;

export interface AuthAdapterOptions {
  /** 환경변수 소스(기본 process.env). 테스트 주입용. */
  env?: AuthEnvRecord;
  /** JWT 검증기. 미지정이면 setSessionVerifier 로 설정된 검증기(없으면 null = fail closed). */
  verifier?: SessionVerifier | null;
}

let configuredVerifier: SessionVerifier | null = null;

/**
 * 153-A 운영 기본 검증기 — 151-A supabase-auth.ts 의 verifySupabaseAccessToken 을 그대로 쓴다.
 *   · HS256(SUPABASE_JWT_SECRET) / RS256·ES256 JWKS · exp·aud·role·iss·provider 검증 · fail closed.
 *   · 검증 성공 시 JWT sub 를 userId, 익명 핸들을 handle 로 돌려준다(헤더 핸들은 보지 않는다).
 *   · env 를 주면 그 환경 레코드로 검증 설정을 읽는다(기본: process.env).
 *   · JWT 모양(3분할)이 아닌 토큰은 모듈 로드 없이 즉시 null 이다.
 */
export async function supabaseJwtVerifier(
  token: string,
  env?: AuthEnvRecord,
): Promise<VerifiedSession | null> {
  if (typeof token !== "string" || token.split(".").length !== 3) return null;
  try {
    const supabaseAuth = await import("./supabase-auth");
    const result = await supabaseAuth.verifySupabaseAccessToken(token, env ? { env } : {});
    if (!result.ok) return null;
    return { userId: result.session.sub, handle: result.session.handle };
  } catch {
    return null;
  }
}

/** 151-A 검증기로 즉시 교체하는 단일 스위치. null 이면 해제 → 운영 기본 검증기(supabase-auth)로 돌아간다. */
export function setSessionVerifier(verifier: SessionVerifier | null): void {
  configuredVerifier = verifier;
}

export function getSessionVerifier(): SessionVerifier | null {
  return configuredVerifier;
}

/** 요청의 기본 검증기 — 주입(config) → 운영 기본(supabase-auth JWT) → 없음(fail closed). */
function defaultVerifier(env: AuthEnvRecord): SessionVerifier {
  return (token: string) => supabaseJwtVerifier(token, env);
}

function runtimeEnv(): AuthEnvRecord {
  if (typeof process === "undefined" || !process || !process.env) return {};
  return process.env as AuthEnvRecord;
}

function envOf(options: AuthAdapterOptions): AuthEnvRecord {
  return options.env ? options.env : runtimeEnv();
}

/** 운영(production) 여부 — NODE_ENV === "production" 일 때만 참. */
export function isProductionEnv(env: AuthEnvRecord = runtimeEnv()): boolean {
  return env.NODE_ENV === PRODUCTION_ENV;
}

/** x-nexa-handle 개발 헤더 허용 여부 — NODE_ENV !== "production" 에서만 true. */
export function isDevHeaderAllowed(env: AuthEnvRecord = runtimeEnv()): boolean {
  return !isProductionEnv(env);
}

/** 익명 핸들 정규화(trim·소문자·3~24자 [a-z0-9_]). 형식이 아니면 null. */
export function normalizeHandle(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const handle = value.trim().toLowerCase();
  return SESSION_HANDLE_PATTERN.test(handle) ? handle : null;
}

/** JWT claims(또는 user_metadata)에서 핸들을 꺼낸다 — nexa_handle 우선, handle 폴백. */
export function handleFromClaims(claims: unknown): string | null {
  if (claims === null || typeof claims !== "object" || Array.isArray(claims)) return null;
  const record = claims as Record<string, unknown>;
  const direct = normalizeHandle(record.nexa_handle) ?? normalizeHandle(record.handle);
  if (direct) return direct;
  for (const key of ["user_metadata", "app_metadata", "metadata"]) {
    const meta = record[key];
    if (meta !== null && typeof meta === "object" && !Array.isArray(meta)) {
      const nested = meta as Record<string, unknown>;
      const handle = normalizeHandle(nested.nexa_handle) ?? normalizeHandle(nested.handle);
      if (handle) return handle;
    }
  }
  return null;
}

/** Authorization: Bearer <token> 에서 토큰만 꺼낸다. 없거나 형식이 다르면 null. */
export function readBearerToken(request: HeaderCarrier): string | null {
  const raw = request.headers.get("authorization") ?? request.headers.get("Authorization");
  if (typeof raw !== "string") return null;
  const match = /^Bearer\s+(\S+)\s*$/i.exec(raw.trim());
  return match ? match[1] : null;
}

/** 개발 전용 x-nexa-handle 헤더 값을 정규화해 돌려준다(운영에서는 호출하지 않는다). */
export function readDevHeader(request: HeaderCarrier): string | null {
  return normalizeHandle(request.headers.get(DEV_HANDLE_HEADER));
}

function noneIdentity(tokenPresent: boolean, devHeaderIgnored: boolean): SessionIdentity {
  return {
    handle: null,
    userId: null,
    source: "none",
    authenticated: false,
    devHeaderIgnored,
    tokenPresent,
  };
}

/**
 * 요청 1건의 세션 신원을 판정한다.
 *   1) Bearer JWT 가 있고 검증기를 통과하면 → supabase-jwt (운영·개발 공통)
 *   2) NODE_ENV !== "production" 일 때만 x-nexa-handle → dev-header (운영에서는 아예 읽지 않음)
 *   3) 둘 다 없거나 검증 실패 → none(미인증, handle null)
 */
export async function getSessionHandle(
  request: HeaderCarrier,
  options: AuthAdapterOptions = {},
): Promise<SessionIdentity> {
  const env = envOf(options);
  const production = isProductionEnv(env);
  const devHeaderPresent = readDevHeader(request) !== null;
  const token = readBearerToken(request);

  if (token) {
    // 153-A: 주입 검증기(options.verifier) → setSessionVerifier 등록값 → 운영 기본 supabase-auth JWT 검증기.
    //   options.verifier === null 이면 명시적 fail closed(null 유지), undefined 면 등록값 없을 때 기본 검증기로 폴백.
    const configured = options.verifier !== undefined ? options.verifier : configuredVerifier;
    const verifier = configured ?? (options.verifier === undefined ? defaultVerifier(env) : null);
    if (verifier) {
      let verified: VerifiedSession | null = null;
      try {
        verified = await verifier(token);
      } catch {
        verified = null;
      }
      if (verified && typeof verified.userId === "string" && verified.userId.trim() !== "") {
        return {
          handle: normalizeHandle(verified.handle),
          userId: verified.userId.trim(),
          source: "supabase-jwt",
          authenticated: true,
          devHeaderIgnored: production && devHeaderPresent,
          tokenPresent: true,
        };
      }
    }
    // 토큰이 있지만 검증 실패·검증기 미설정 — 운영에서는 여기서 끝(미인증). 개발은 dev 헤더 폴백 허용.
    if (production) return noneIdentity(true, devHeaderPresent);
  }

  if (!production) {
    const devHandle = readDevHeader(request);
    if (devHandle) {
      return {
        handle: devHandle,
        userId: null,
        source: "dev-header",
        authenticated: false,
        devHeaderIgnored: false,
        tokenPresent: token !== null,
      };
    }
  }
  return noneIdentity(token !== null, production && devHeaderPresent);
}

export function hasSessionHandle(identity: SessionIdentity): boolean {
  return identity.handle !== null;
}

/** 401 본문 — 내부 사유·토큰 값을 싣지 않는다. */
export function unauthorizedBody(feature: string): {
  ok: false;
  error: "unauthorized";
  code: "unauthorized";
  feature: string;
} {
  return { ok: false, error: "unauthorized", code: "unauthorized", feature };
}
