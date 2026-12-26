/**
 * 151-A — Supabase Auth JWT 세션 검증 헬퍼 (Discord · Google · Kakao OAuth 대비 · 서버 전용).
 *
 * 144-A 프로토타입의 개발용 `x-nexa-handle` 헤더 신원 전달을 대체한다.
 *   · 이 모듈은 **헤더 핸들을 절대 신뢰하지 않는다**(LEGACY_HANDLE_HEADER_TRUSTED = false).
 *   · Supabase Auth 가 발급한 access token(JWT)만 검증한다:
 *       - HS256 : 프로젝트 JWT secret(`SUPABASE_JWT_SECRET`)으로 HMAC-SHA256 검증
 *       - RS256/ES256 : Supabase JWKS(`{NEXT_PUBLIC_SUPABASE_URL}/auth/v1/.well-known/jwks.json`)
 *         공개키로 검증 (비대칭 서명 키로 전환한 프로젝트)
 *   · **fail-closed**: 검증 수단이 하나도 설정돼 있지 않으면 어떤 토큰도 통과시키지 않고
 *     `401 auth_unconfigured` 를 돌려준다. 검증기가 예외·네트워크 오류일 때도 401 이다.
 *   · 허용 provider 는 Discord · Google · Kakao 뿐이다(OAuth 대비). 이메일/익명 세션,
 *     service_role/anon 토큰은 401.
 *   · 세션에는 `sub` · `provider` · 익명 `handle` · (선택) 닉네임 힌트만 담는다.
 *     이메일·전화·실명 등 PII 클레임은 세션으로 옮기지 않는다(SAFE_SESSION_FIELDS).
 *   · 브라우저 번들에서 쓰지 않는다 — `node:crypto` 를 import 하므로 서버(Route Handler) 전용이다.
 */
import {
  createHash,
  createHmac,
  createPublicKey,
  timingSafeEqual,
  verify as cryptoVerify,
} from "node:crypto";
import type { JsonWebKey as NodeJsonWebKey } from "node:crypto";

export const AUTH_PROVIDERS = ["discord", "google", "kakao"] as const;
export type AuthProvider = (typeof AUTH_PROVIDERS)[number];

/** 이 모듈이 읽는 환경변수 이름(값 아님). 비밀값은 `NEXT_PUBLIC_` 접두를 쓰지 않는다. */
export const AUTH_ENV_NAMES = {
  supabaseUrl: "NEXT_PUBLIC_SUPABASE_URL",
  supabaseAnonKey: "NEXT_PUBLIC_SUPABASE_ANON_KEY",
  jwtSecret: "SUPABASE_JWT_SECRET",
  jwksUrl: "SUPABASE_AUTH_JWKS_URL",
} as const;

export const SUPABASE_AUDIENCE = "authenticated";
export const SUPABASE_ROLE = "authenticated";
export const SUPABASE_ISSUER_SUFFIX = "/auth/v1";
export const JWKS_PATH = "/auth/v1/.well-known/jwks.json";

export const CLOCK_SKEW_SECONDS = 30;
export const JWKS_CACHE_TTL_MS = 10 * 60 * 1000;
export const JWKS_FETCH_TIMEOUT_MS = 5000;
export const MAX_TOKEN_LENGTH = 8192;

export const HANDLE_PATTERN = /^[a-z0-9_]{3,24}$/;
export const HANDLE_MIN_LENGTH = 3;
export const HANDLE_MAX_LENGTH = 24;
export const HANDLE_FALLBACK_PREFIX = "u_";
export const HANDLE_HASH_LENGTH = 12;
export const HANDLE_HASH_DOMAIN = "nexa-handle:";

/** 닉네임 힌트로만 쓰는 user_metadata 키 — `name`·`full_name` 같은 실명 키는 읽지 않는다. */
export const NICKNAME_METADATA_KEYS = ["nexa_handle", "preferred_username", "user_name", "nickname"] as const;

/** 세션에 절대 옮기지 않는 PII·자격증명 클레임 키(감사용 목록). */
export const FORBIDDEN_SESSION_CLAIMS = [
  "email",
  "email_verified",
  "phone",
  "phone_number",
  "name",
  "full_name",
  "real_name",
  "address",
  "birthdate",
  "birthday",
  "resident_number",
  "rrn",
  "password",
  "token",
  "access_token",
  "refresh_token",
  "oauth_token",
] as const;

/** AuthSession 에 담기는 필드(허용 목록 — PII 없음). */
export const SAFE_SESSION_FIELDS = ["sub", "provider", "handle", "displayName"] as const;

/** 개발용 핸들 헤더(144-A 프로토타입) — 151-A 부터 신뢰하지 않는다. */
export const LEGACY_HANDLE_HEADER = "x-nexa-handle";
export const LEGACY_HANDLE_HEADER_TRUSTED = false;

export type EnvRecord = Readonly<Record<string, string | undefined>>;

export type AuthFailureCode =
  | "unauthenticated"
  | "auth_unconfigured"
  | "invalid_token"
  | "token_expired"
  | "provider_not_allowed"
  | "anonymous_session";

export interface AuthSession {
  sub: string;
  provider: AuthProvider;
  handle: string;
  displayName: string | null;
}

export interface AuthFailure {
  ok: false;
  status: 401;
  code: AuthFailureCode;
  reason: string;
}

export type AuthResult =
  | { ok: true; status: 200; session: AuthSession }
  | AuthFailure;

export interface AuthConfig {
  supabaseUrl: string | null;
  anonKey: string | null;
  jwtSecret: string | null;
  jwksUrl: string | null;
  issuer: string | null;
  hs256Configured: boolean;
  jwksConfigured: boolean;
  configured: boolean;
  missing: string[];
}

export interface JwtHeader {
  alg?: string;
  typ?: string;
  kid?: string;
}

export interface JwtPayload {
  sub?: unknown;
  aud?: unknown;
  role?: unknown;
  iss?: unknown;
  exp?: unknown;
  iat?: unknown;
  nbf?: unknown;
  is_anonymous?: unknown;
  app_metadata?: unknown;
  user_metadata?: unknown;
  [key: string]: unknown;
}

export interface ParsedJwt {
  header: JwtHeader;
  payload: JwtPayload;
  signingInput: string;
  signature: Buffer;
}

export interface VerifyOptions {
  env?: EnvRecord;
  /** 테스트 주입용 현재 시각(초). 기본: Date.now()/1000 */
  nowSeconds?: number;
  /** JWKS 조회 주입(테스트용). 기본: 전역 fetch */
  fetchJwks?: (url: string, headers: Record<string, string>) => Promise<unknown>;
}

interface JwksCacheEntry {
  url: string;
  keys: JwkKey[];
  fetchedAt: number;
}

export interface JwkKey {
  kty?: string;
  kid?: string;
  alg?: string;
  use?: string;
  n?: string;
  e?: string;
  crv?: string;
  x?: string;
  y?: string;
  [key: string]: unknown;
}

let jwksCache: JwksCacheEntry | null = null;

// --------------------------------------------------------------------------- //
// 환경변수 · 설정
// --------------------------------------------------------------------------- //
function runtimeEnv(): EnvRecord {
  if (typeof process === "undefined" || !process || !process.env) return {};
  return process.env as unknown as EnvRecord;
}

function trimmed(value: string | undefined | null): string | null {
  if (typeof value !== "string") return null;
  const t = value.trim();
  return t === "" ? null : t;
}

/** 환경변수에서 인증 설정을 읽는다(값은 반환하되 로그·응답에 절대 싣지 않는다). */
export function readAuthConfig(env: EnvRecord = runtimeEnv()): AuthConfig {
  const supabaseUrlRaw = trimmed(env[AUTH_ENV_NAMES.supabaseUrl]);
  const supabaseUrl = supabaseUrlRaw ? supabaseUrlRaw.replace(/\/+$/, "") : null;
  const anonKey = trimmed(env[AUTH_ENV_NAMES.supabaseAnonKey]);
  const jwtSecret = trimmed(env[AUTH_ENV_NAMES.jwtSecret]);
  const jwksUrl = trimmed(env[AUTH_ENV_NAMES.jwksUrl])
    ?? (supabaseUrl ? `${supabaseUrl}${JWKS_PATH}` : null);
  const issuer = supabaseUrl ? `${supabaseUrl}${SUPABASE_ISSUER_SUFFIX}` : null;

  const hs256Configured = jwtSecret !== null;
  const jwksConfigured = supabaseUrl !== null && jwksUrl !== null;
  const missing: string[] = [];
  if (!hs256Configured && !jwksConfigured) {
    if (supabaseUrl === null) missing.push(AUTH_ENV_NAMES.supabaseUrl);
    missing.push(AUTH_ENV_NAMES.jwtSecret);
  }
  return {
    supabaseUrl,
    anonKey,
    jwtSecret,
    jwksUrl,
    issuer,
    hs256Configured,
    jwksConfigured,
    configured: hs256Configured || jwksConfigured,
    missing,
  };
}

/** 검증 수단이 하나라도 설정돼 있는가(boolean 만 노출 — 값 아님). */
export function isAuthConfigured(env: EnvRecord = runtimeEnv()): boolean {
  return readAuthConfig(env).configured;
}

// --------------------------------------------------------------------------- //
// JWT 파싱
// --------------------------------------------------------------------------- //
function decodeBase64UrlJson<T>(part: string): T | null {
  try {
    const json = Buffer.from(part, "base64url").toString("utf8");
    const parsed = JSON.parse(json) as unknown;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return null;
    return parsed as T;
  } catch {
    return null;
  }
}

/** JWT 3분할 구조 파싱(서명 검증 전). 형식이 깨졌으면 null. */
export function parseJwt(token: string): ParsedJwt | null {
  if (typeof token !== "string") return null;
  const trimmedToken = token.trim();
  if (trimmedToken === "" || trimmedToken.length > MAX_TOKEN_LENGTH) return null;
  const parts = trimmedToken.split(".");
  if (parts.length !== 3 || parts.some((p) => p === "")) return null;
  const header = decodeBase64UrlJson<JwtHeader>(parts[0]);
  const payload = decodeBase64UrlJson<JwtPayload>(parts[1]);
  if (!header || !payload) return null;
  if (typeof header.alg !== "string" || header.alg === "") return null;
  let signature: Buffer;
  try {
    signature = Buffer.from(parts[2], "base64url");
  } catch {
    return null;
  }
  if (signature.length === 0) return null;
  return { header, payload, signingInput: `${parts[0]}.${parts[1]}`, signature };
}

// --------------------------------------------------------------------------- //
// 서명 검증
// --------------------------------------------------------------------------- //
function verifyHs256(signingInput: string, signature: Buffer, secret: string): boolean {
  const expected = createHmac("sha256", secret).update(signingInput).digest();
  if (expected.length !== signature.length) return false;
  return timingSafeEqual(expected, signature);
}

function jwkCompatible(header: JwtHeader, jwk: JwkKey): boolean {
  const alg = String(header.alg || "").toUpperCase();
  const kty = String(jwk.kty || "");
  if (alg.startsWith("RS") && kty !== "RSA") return false;
  if (alg.startsWith("ES") && kty !== "EC") return false;
  if (typeof jwk.alg === "string" && jwk.alg !== "" && jwk.alg.toUpperCase() !== alg) return false;
  if (typeof jwk.use === "string" && jwk.use !== "" && jwk.use !== "sig") return false;
  if (typeof header.kid === "string" && header.kid !== "" && jwk.kid !== header.kid) return false;
  return true;
}

function verifyWithJwks(parsed: ParsedJwt, jwks: JwkKey[]): boolean {
  const { header, signingInput, signature } = parsed;
  const alg = String(header.alg || "").toUpperCase();
  const candidates = jwks.filter((k) => jwkCompatible(header, k));
  for (const jwk of candidates) {
    try {
      const keyObject = createPublicKey({ key: jwk as unknown as NodeJsonWebKey, format: "jwk" });
      const data = Buffer.from(signingInput, "utf8");
      if (alg === "RS256") {
        if (cryptoVerify("RSA-SHA256", data, keyObject, signature)) return true;
      } else if (alg === "ES256") {
        const ok = cryptoVerify(
          "sha256",
          data,
          { key: keyObject, dsaEncoding: "ieee-p1363" },
          signature,
        );
        if (ok) return true;
      }
    } catch {
      // 키 변환·검증 실패는 다음 후보 키로
      continue;
    }
  }
  return false;
}

async function defaultFetchJwks(url: string, headers: Record<string, string>): Promise<unknown> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), JWKS_FETCH_TIMEOUT_MS);
  try {
    const response = await fetch(url, { headers, signal: controller.signal, cache: "no-store" });
    if (!response.ok) throw new Error(`jwks_http_${response.status}`);
    return (await response.json()) as unknown;
  } finally {
    clearTimeout(timer);
  }
}

function extractJwksKeys(raw: unknown): JwkKey[] | null {
  if (!raw || typeof raw !== "object") return null;
  const keys = (raw as { keys?: unknown }).keys;
  if (!Array.isArray(keys)) return null;
  return keys.filter((k): k is JwkKey => !!k && typeof k === "object") as JwkKey[];
}

async function getJwks(config: AuthConfig, fetcher: VerifyOptions["fetchJwks"]): Promise<JwkKey[] | null> {
  if (!config.jwksUrl) return null;
  const now = Date.now();
  if (jwksCache && jwksCache.url === config.jwksUrl && now - jwksCache.fetchedAt < JWKS_CACHE_TTL_MS) {
    return jwksCache.keys;
  }
  const headers: Record<string, string> = { accept: "application/json" };
  if (config.anonKey) headers.apikey = config.anonKey;
  try {
    const raw = await (fetcher ? fetcher(config.jwksUrl, headers) : defaultFetchJwks(config.jwksUrl, headers));
    const keys = extractJwksKeys(raw);
    if (!keys || keys.length === 0) return null;
    jwksCache = { url: config.jwksUrl, keys, fetchedAt: now };
    return keys;
  } catch {
    return null;
  }
}

/** 테스트용 JWKS 캐시 초기화. */
export function resetJwksCache(): void {
  jwksCache = null;
}

// --------------------------------------------------------------------------- //
// 클레임 · 핸들
// --------------------------------------------------------------------------- //
function fail(code: AuthFailureCode, reason: string): AuthFailure {
  return { ok: false, status: 401, code, reason };
}

/** 익명 핸들 정규화 — 소문자 · `^[a-z0-9_]{3,24}$`. 아니면 null. */
export function sanitizeHandle(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const handle = raw.trim().toLowerCase();
  return HANDLE_PATTERN.test(handle) ? handle : null;
}

/** OAuth 닉네임 힌트(영소문자·숫자·밑줄)를 핸들 형식으로 정규화. 실패하면 null. */
export function nicknameToHandle(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  let s = raw.trim().toLowerCase();
  if (s === "") return null;
  s = s.replace(/[^a-z0-9_]+/g, "_").replace(/_+/g, "_").replace(/^_+|_+$/g, "");
  if (s.length > HANDLE_MAX_LENGTH) s = s.slice(0, HANDLE_MAX_LENGTH).replace(/_+$/g, "");
  if (s.length < HANDLE_MIN_LENGTH) return null;
  return HANDLE_PATTERN.test(s) ? s : null;
}

/** sub → 결정적 익명 핸들(`u_` + sha256 12자). PII 없음(sub 만 해시). */
export function fallbackHandleForSub(sub: string): string {
  const digest = createHash("sha256").update(`${HANDLE_HASH_DOMAIN}${sub}`).digest("hex");
  return `${HANDLE_FALLBACK_PREFIX}${digest.slice(0, HANDLE_HASH_LENGTH)}`;
}

function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

/**
 * 검증된 클레임에서 익명 핸들을 정한다(우선순위 결정적).
 *   1) user_metadata.nexa_handle (이미 핸들 형식)
 *   2) user_metadata.preferred_username / user_name / nickname 정규화
 *   3) `u_` + sha256(sub) 앞 12자 — 항상 같은 값
 */
export function deriveHandleFromClaims(payload: JwtPayload): string {
  const meta = asRecord(payload.user_metadata);
  const explicit = sanitizeHandle(meta.nexa_handle);
  if (explicit) return explicit;
  for (const key of ["preferred_username", "user_name", "nickname"] as const) {
    const raw = meta[key];
    // 이메일·전화·URL·HTML 이 섞인 닉네임은 핸들 재료로 쓰지 않는다(익명 핸들에 PII 흔적 금지)
    if (typeof raw !== "string" || containsContactOrHtml(raw.trim())) continue;
    const candidate = nicknameToHandle(raw);
    if (candidate) return candidate;
  }
  const sub = typeof payload.sub === "string" ? payload.sub : "";
  return fallbackHandleForSub(sub);
}

/** 연락처·URL·HTML 패턴 — 닉네임 힌트에 섞여 들어오면 버린다. */
const CONTACT_OR_HTML_RE = new RegExp(
  [
    "[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}",
    "(https?:\\/\\/|www\\.|discord\\.gg\\/|discord\\.com\\/invite|open\\.kakao\\.com|pf\\.kakao\\.com|t\\.me\\/|wa\\.me\\/)",
    "\\+?\\d[\\d\\s().-]{7,}\\d",
    "\\d{6}[- ]?[1-4]\\d{6}",
    "<[\\s]*\\/?[A-Za-z][^>]*>",
    "javascript[\\s]*:",
  ].join("|"),
  "i",
);

export function containsContactOrHtml(text: string): boolean {
  return CONTACT_OR_HTML_RE.test(text);
}

/** user_metadata 에서 공개 닉네임 힌트만 뽑는다(실명 키 name/full_name 은 읽지 않음). */
export function displayNameHintFromClaims(payload: JwtPayload): string | null {
  const meta = asRecord(payload.user_metadata);
  for (const key of ["preferred_username", "user_name", "nickname"] as const) {
    const raw = meta[key];
    if (typeof raw !== "string") continue;
    const name = raw.trim().replace(/\s+/g, " ");
    if (name.length < 1 || name.length > 32) continue;
    if (containsContactOrHtml(name)) continue;
    return name;
  }
  return null;
}

/** 세션에는 SAFE_SESSION_FIELDS 만 — PII 클레임이 섞여도 세션 밖으로 나가지 않는다. */
export function pickSafeSession(result: { sub: string; provider: AuthProvider; handle: string; displayName: string | null }): AuthSession {
  return {
    sub: result.sub,
    provider: result.provider,
    handle: result.handle,
    displayName: result.displayName,
  };
}

function providerFromClaims(payload: JwtPayload): string | null {
  const app = asRecord(payload.app_metadata);
  const direct = app.provider;
  if (typeof direct === "string" && direct.trim() !== "") return direct.trim().toLowerCase();
  const providers = app.providers;
  if (Array.isArray(providers)) {
    for (const p of providers) {
      if (typeof p === "string" && p.trim() !== "" && (AUTH_PROVIDERS as readonly string[]).includes(p.trim().toLowerCase())) {
        return p.trim().toLowerCase();
      }
    }
  }
  return null;
}

export function isAuthProvider(value: string): value is AuthProvider {
  return (AUTH_PROVIDERS as readonly string[]).includes(value);
}

/** 만료·aud·role·iss·provider·sub 검증 (서명 검증 뒤 호출). */
export function validateJwtClaims(
  payload: JwtPayload,
  config: AuthConfig,
  nowSeconds: number,
): AuthResult {
  const exp = typeof payload.exp === "number" ? payload.exp : Number.NaN;
  if (!Number.isFinite(exp)) return fail("invalid_token", "exp_claim_missing");
  if (nowSeconds > exp + CLOCK_SKEW_SECONDS) return fail("token_expired", "expired");

  if (payload.nbf !== undefined && payload.nbf !== null) {
    const nbf = typeof payload.nbf === "number" ? payload.nbf : Number.NaN;
    if (!Number.isFinite(nbf) || nowSeconds + CLOCK_SKEW_SECONDS < nbf) {
      return fail("invalid_token", "not_yet_valid");
    }
  }

  const sub = typeof payload.sub === "string" ? payload.sub.trim() : "";
  if (sub === "" || sub.length > 64 || !/^[A-Za-z0-9._:-]+$/.test(sub)) {
    return fail("invalid_token", "sub_invalid");
  }

  const aud = payload.aud;
  const audOk = typeof aud === "string"
    ? aud === SUPABASE_AUDIENCE
    : Array.isArray(aud) && aud.filter((a) => a === SUPABASE_AUDIENCE).length > 0;
  if (!audOk) return fail("invalid_token", "invalid_audience");

  if (payload.role !== SUPABASE_ROLE) return fail("invalid_token", "invalid_role");

  if (config.issuer !== null) {
    const iss = typeof payload.iss === "string" ? payload.iss.replace(/\/+$/, "") : "";
    if (iss !== config.issuer) return fail("invalid_token", "invalid_issuer");
  }

  if (payload.is_anonymous === true) return fail("anonymous_session", "anonymous_user");

  const provider = providerFromClaims(payload);
  if (!provider || !isAuthProvider(provider)) {
    return fail("provider_not_allowed", `provider=${provider ?? "unknown"}`);
  }

  const session = pickSafeSession({
    sub,
    provider,
    handle: deriveHandleFromClaims(payload),
    displayName: displayNameHintFromClaims(payload),
  });
  return { ok: true, status: 200, session };
}

// --------------------------------------------------------------------------- //
// 토큰 검증 진입점
// --------------------------------------------------------------------------- //
/**
 * Supabase Auth access token 검증.
 * fail-closed: 설정 없음 → 401 auth_unconfigured · 잘못된 서명/클레임 → 401.
 */
export async function verifySupabaseAccessToken(
  token: string | null | undefined,
  options: VerifyOptions = {},
): Promise<AuthResult> {
  if (typeof token !== "string" || token.trim() === "") {
    return fail("unauthenticated", "missing_token");
  }
  const config = readAuthConfig(options.env ?? runtimeEnv());
  if (!config.configured) {
    return fail("auth_unconfigured", `missing:${config.missing.join(",")}`);
  }
  const parsed = parseJwt(token);
  if (!parsed) return fail("invalid_token", "malformed_jwt");

  const alg = String(parsed.header.alg || "").toUpperCase();
  if (alg === "NONE") return fail("invalid_token", "alg_none_rejected");

  let signatureOk = false;
  if (alg === "HS256") {
    if (config.jwtSecret === null) return fail("invalid_token", "hs256_secret_not_configured");
    signatureOk = verifyHs256(parsed.signingInput, parsed.signature, config.jwtSecret);
  } else if (alg === "RS256" || alg === "ES256") {
    if (!config.jwksConfigured) return fail("invalid_token", "jwks_not_configured");
    const keys = await getJwks(config, options.fetchJwks);
    if (!keys) return fail("invalid_token", "jwks_unavailable");
    signatureOk = verifyWithJwks(parsed, keys);
  } else {
    return fail("invalid_token", `unsupported_alg:${alg}`);
  }
  if (!signatureOk) return fail("invalid_token", "bad_signature");

  const nowSeconds = typeof options.nowSeconds === "number"
    ? options.nowSeconds
    : Math.floor(Date.now() / 1000);
  return validateJwtClaims(parsed.payload, config, nowSeconds);
}

// --------------------------------------------------------------------------- //
// 요청에서 토큰 꺼내기 (Authorization: Bearer 우선 · Supabase 세션 쿠키 폴백)
// --------------------------------------------------------------------------- //
function parseCookieHeader(header: string | null): Record<string, string> {
  const out: Record<string, string> = {};
  if (!header) return out;
  for (const part of header.split(";")) {
    const idx = part.indexOf("=");
    if (idx <= 0) continue;
    const name = part.slice(0, idx).trim();
    let value = part.slice(idx + 1).trim();
    if (value.startsWith('"') && value.endsWith('"') && value.length >= 2) value = value.slice(1, -1);
    try {
      value = decodeURIComponent(value);
    } catch {
      // 이미 디코딩된 값 — 그대로 쓴다
    }
    if (name) out[name] = value;
  }
  return out;
}

function accessTokenFromSupabaseCookies(cookies: Record<string, string>): string | null {
  const chunks: { index: number; value: string }[] = [];
  for (const [name, value] of Object.entries(cookies)) {
    if (!/^sb-.+-auth-token(?:\.\d+)?$/.test(name)) continue;
    const m = name.match(/\.(\d+)$/);
    chunks.push({ index: m ? Number(m[1]) : 0, value });
  }
  if (chunks.length === 0) return null;
  chunks.sort((a, b) => a.index - b.index);
  let joined = chunks.map((c) => c.value).join("");
  if (joined.startsWith("base64-")) {
    try {
      joined = Buffer.from(joined.slice("base64-".length), "base64").toString("utf8");
    } catch {
      return null;
    }
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(joined) as unknown;
    if (typeof parsed === "string") parsed = JSON.parse(parsed) as unknown;
  } catch {
    return null;
  }
  let token: unknown = null;
  if (Array.isArray(parsed)) token = parsed[0];
  else if (parsed && typeof parsed === "object") token = (parsed as { access_token?: unknown }).access_token;
  return typeof token === "string" && token.trim() !== "" ? token.trim() : null;
}

/** Authorization: Bearer → (없으면) Supabase 세션 쿠키의 access_token. */
export function extractAccessToken(request: Request): string | null {
  const authHeader = request.headers.get("authorization");
  if (authHeader) {
    const m = authHeader.match(/^Bearer\s+(.+)$/i);
    if (m && m[1].trim() !== "") return m[1].trim();
  }
  return accessTokenFromSupabaseCookies(parseCookieHeader(request.headers.get("cookie")));
}

/** 요청 → 검증된 세션. 토큰 없음 → 401 unauthenticated (헤더 핸들은 보지 않는다). */
export async function getSupabaseAuthSession(
  request: Request,
  options: VerifyOptions = {},
): Promise<AuthResult> {
  const token = extractAccessToken(request);
  return verifySupabaseAccessToken(token, options);
}

// --------------------------------------------------------------------------- //
// 본인 핸들 확인 (401 은 인증 단계, 403 은 이 단계)
// --------------------------------------------------------------------------- //
export type HandleOwnershipResult =
  | { ok: true; handle: string }
  | { ok: false; status: 400; code: "invalid_handle" }
  | { ok: false; status: 403; code: "forbidden" };

/**
 * 요청한 핸들이 세션 본인 것인지 확인한다.
 *   · 미지정(null/빈 값) → 세션 핸들(본인)
 *   · 형식 오류 → 400 invalid_handle
 *   · 다른 사람 핸들 → 403 forbidden (타인 핸들 접근 차단)
 */
export function resolveOwnHandle(session: AuthSession, requestedHandle: string | null | undefined): HandleOwnershipResult {
  if (requestedHandle === null || requestedHandle === undefined) {
    return { ok: true, handle: session.handle };
  }
  const raw = String(requestedHandle).trim();
  if (raw === "") return { ok: true, handle: session.handle };
  const normalized = raw.toLowerCase();
  if (!HANDLE_PATTERN.test(normalized)) return { ok: false, status: 400, code: "invalid_handle" };
  if (normalized !== session.handle) return { ok: false, status: 403, code: "forbidden" };
  return { ok: true, handle: normalized };
}

export function isOwnHandle(session: AuthSession, handle: string): boolean {
  return sanitizeHandle(handle) === session.handle;
}
