/**
 * 151-A — 크로스 플랫폼 게이머 명함 API (Supabase Auth JWT 세션 기반 · 서버 전용).
 *
 *   GET  /api/profile/cross-platform[?handle=<handle>]   본인 명함 조회(타인 핸들 → 403)
 *   PUT  /api/profile/cross-platform                     본인 명함 UPSERT
 *   POST /api/profile/cross-platform                     PUT 과 동일(별칭)
 *
 * 신원(Auth)
 *   · `Authorization: Bearer <Supabase access token>` (또는 Supabase 세션 쿠키)만 믿는다.
 *   · 144-A 초안의 `x-nexa-handle` 헤더는 **신뢰하지 않는다**(인증 없이 보내면 401).
 *   · 검증 설정(SUPABASE_JWT_SECRET 또는 NEXT_PUBLIC_SUPABASE_URL+JWKS)이 없으면 fail-closed 401.
 *   · 미인증 쓰기 → 401 · 타인 핸들 조회/수정 → 403.
 *   · handle 은 검증된 JWT 에서 파생한 익명 핸들(또는 user_metadata.nexa_handle)만 쓴다.
 *
 * 명함에 담는 것 (스팀 · 라이엇 · 모바일 게임 UID 통합 명함)
 *   · displayName(닉네임) · preferredLangs · timezone
 *   · pinnedGame(고정 게임 1) · favoriteGames(주력 게임 ≤10) · dailyRoutine(일일 루틴 ≤6)
 *   · ownedCharacters(보유 캐릭터 ≤30) · linkedAccounts(스팀·라이엇·모바일 게임 UID ≤10)
 *   · visibility(private/friends/public) · consentVersion · deletionRequestedAt
 *
 * PII 감사 — 담지 않는 것
 *   · 실명·전화번호·이메일·주소·주민번호·생년월일·IP·비밀번호·토큰·OAuth 자격 증명.
 *   · 위 이름의 입력 필드는 422 `pii_field_rejected` 로 거부한다(130-A 프로필 스키마와 같은 목록).
 *   · 자유 텍스트(displayName · 보유 캐릭터 이름)는 이메일·전화·URL·주민번호·카드·긴 숫자열·HTML/XSS
 *     패턴이면 422(`pii_blocked` / `xss_blocked`)로 거부한다.
 *   · JWT 클레임의 email/phone/full_name 등은 세션으로 옮기지 않는다(supabase-auth.ts).
 *   · UID 는 플랫폼별 형식만 검증해 저장한다(steam SteamID64 17자리 · riot RiotID `이름#태그` ·
 *     mobile_game 6~12자리 숫자). 클라이언트는 인증 상태를 스스로 정할 수 없다(서버가 unverified 고정).
 *
 * 저장(운영 DB 미적용 · Draft)
 *   · table public.gamer_identity_cards — `nextjs-app/supabase/migrations/005_gamer_identity_cards.sql`.
 *   · service_role 키는 서버 환경변수 `SUPABASE_SERVICE_ROLE_KEY` 에서만 읽는다(`NEXT_PUBLIC_` 금지).
 *   · 환경변수가 없으면 인증 단계 통과 뒤 503 `storage_not_configured`(401 아님).
 */
import { NextResponse } from "next/server";

import {
  AUTH_ENV_NAMES,
  getSupabaseAuthSession,
  resolveOwnHandle,
  type AuthFailure,
  type AuthSession,
} from "@/lib/supabase-auth";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

// --------------------------------------------------------------------------- //
// 계약 상수
// --------------------------------------------------------------------------- //
export const CARDS_TABLE = "gamer_identity_cards";
export const CARD_COLUMNS =
  "handle, auth_user_id, provider, display_name, preferred_langs, timezone, pinned_game, favorite_games, " +
  "daily_routine, owned_characters, linked_accounts, visibility, consent_version, deletion_requested_at, " +
  "created_at, updated_at";
export const SERVICE_ROLE_ENV_NAME = "SUPABASE_SERVICE_ROLE_KEY";
export const MAX_BODY_BYTES = 16 * 1024;

export const GAME_SLUGS = [
  "lol", "pokemon", "tft", "silver-palace", "arc-raiders",
  "wuwa", "genshin", "starrail", "maplestory", "sts2",
] as const;
export const LINKED_PLATFORMS = ["steam", "riot", "mobile_game"] as const;
export const PREFERRED_LANGS = ["ko", "en", "zh-Hant"] as const;
export const VISIBILITIES = ["private", "friends", "public"] as const;
export const VERIFICATION_STATUSES = ["unverified", "pending", "verified", "failed", "revoked"] as const;

export const MAX_FAVORITE_GAMES = 10;
export const MAX_DAILY_ROUTINE = 6;
export const MAX_OWNED_CHARACTERS = 30;
export const MAX_LINKED_ACCOUNTS = 10;
export const MAX_PREFERRED_LANGS = 3;

export const EMBEDDED_VERIFICATION_STATUS = "unverified";

export const UID_PATTERNS: Record<(typeof LINKED_PLATFORMS)[number], RegExp> = {
  steam: /^\d{17}$/,
  riot: /^[A-Za-z0-9_]{3,16}#[A-Za-z0-9]{2,8}$/,
  mobile_game: /^\d{6,12}$/,
};

const TIMEZONE_PATTERN = /^(?:UTC|[A-Za-z][A-Za-z0-9_+-]*(?:\/[A-Za-z0-9_+-]+)+)$/;
const REGION_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const CONSENT_VERSION_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const ISO_DATETIME_PATTERN = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$/;
const CONTROL_CHAR_PATTERN = /[\u0000-\u001f\u007f]/;

/** 입력으로 받는 필드(허용 목록). */
export const CARD_INPUT_FIELDS = [
  "handle",
  "displayName",
  "preferredLangs",
  "timezone",
  "pinnedGame",
  "favoriteGames",
  "dailyRoutine",
  "ownedCharacters",
  "linkedAccounts",
  "visibility",
  "consentVersion",
  "deletionRequestedAt",
] as const;

/** 130-A 크로스 플랫폼 프로필 스키마의 금지 필드 — 들어오면 422 pii_field_rejected. */
export const FORBIDDEN_PII_FIELDS = [
  "real_name", "full_name", "name", "phone", "phone_number", "tel", "email", "e_mail",
  "address", "home_address", "resident_number", "rrn", "ssn", "social_security_number",
  "birthdate", "birthday", "ip", "ip_address", "password", "password_hash", "token",
  "access_token", "refresh_token", "api_key", "cookie", "session_token", "oauth_token",
] as const;

/** 서버만 정하는 필드 — 클라이언트가 보내면 422 server_managed_field. */
export const SERVER_MANAGED_FIELDS = [
  "provider", "sub", "authUserId", "verificationStatus", "verifiedAt", "createdAt", "updatedAt",
] as const;

const LINKED_ACCOUNT_INPUT_FIELDS = ["platform", "uid", "game", "region", "visibleOnProfile"] as const;
const OWNED_CHARACTER_INPUT_FIELDS = ["game", "name"] as const;

function normalizeFieldName(key: string): string {
  return key.trim().toLowerCase().replace(/[_\-]/g, "");
}

const ALLOWED_FIELD_SET = new Set<string>(CARD_INPUT_FIELDS);
const PII_FIELD_SET = new Set<string>(FORBIDDEN_PII_FIELDS.map(normalizeFieldName));
const SERVER_MANAGED_SET = new Set<string>(SERVER_MANAGED_FIELDS.map(normalizeFieldName));
const GAME_SLUG_SET = new Set<string>(GAME_SLUGS);
const LANG_SET = new Set<string>(PREFERRED_LANGS);
const VISIBILITY_SET = new Set<string>(VISIBILITIES);
const PLATFORM_SET = new Set<string>(LINKED_PLATFORMS);

// --------------------------------------------------------------------------- //
// PII · XSS 패턴 (자유 텍스트 전용)
// --------------------------------------------------------------------------- //
const PII_TEXT_PATTERNS: RegExp[] = [
  /[^\s@]+@[^\s@]+\.[^\s@]+/i,
  /(https?:\/\/|www\.|discord\.gg\/|discord\.com\/invite|open\.kakao\.com|pf\.kakao\.com|t\.me\/|wa\.me\/|bit\.ly\/|tinyurl\.com\/)/i,
  /\+?\d[\d\s().-]{7,}\d/,
  /(^|[^0-9])0\d{1,2}[-.\s]?\d{3,4}[-.\s]?\d{4}([^0-9]|$)/,
  /(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)/,
  /(^|[^0-9])([0-9]{4}[-\s]?){3}[0-9]{1,4}([^0-9]|$)/,
  /(^|[^0-9])[0-9]([-\s]?[0-9]){12,18}([^0-9]|$)/,
];
const XSS_TEXT_PATTERNS: RegExp[] = [
  /<\s*\/?\s*[A-Za-z][^>]*>/,
  /javascript\s*:/i,
  /data\s*:\s*text\/html/i,
  /\bon[a-z]+\s*=/i,
];

export type FreeTextVerdict = "pii" | "xss" | null;

/** 자유 텍스트 1개 → PII·XSS 판정(없으면 null). */
export function scanFreeText(text: string): FreeTextVerdict {
  for (const re of XSS_TEXT_PATTERNS) {
    if (re.test(text)) return "xss";
  }
  for (const re of PII_TEXT_PATTERNS) {
    if (re.test(text)) return "pii";
  }
  return null;
}

// --------------------------------------------------------------------------- //
// 입력 검증 (순수 함수 — 라우트·테스트가 그대로 쓴다)
// --------------------------------------------------------------------------- //
export interface OwnedCharacterCard {
  game: string;
  name: string;
}

export interface LinkedAccountCard {
  platform: (typeof LINKED_PLATFORMS)[number];
  uid: string;
  game: string | null;
  region: string | null;
  visibleOnProfile: boolean;
  verificationStatus: (typeof VERIFICATION_STATUSES)[number];
}

export interface NormalizedCardInput {
  handle: string | null;
  displayName: string;
  preferredLangs: string[];
  timezone: string;
  pinnedGame: string | null;
  favoriteGames: string[];
  dailyRoutine: string[];
  ownedCharacters: OwnedCharacterCard[];
  linkedAccounts: LinkedAccountCard[];
  visibility: (typeof VISIBILITIES)[number];
  consentVersion: string;
  deletionRequestedAt: string | null;
  visibilityForcedPrivate: boolean;
}

export type CardValidation =
  | { ok: true; value: NormalizedCardInput }
  | { ok: false; status: 400 | 422; code: string; field?: string };

function invalid(code: string, field?: string, status: 400 | 422 = 422): CardValidation {
  return { ok: false, status, code, field };
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

function validateGameList(raw: unknown, max: number, code: string, field: string): string[] | CardValidation {
  if (raw === undefined || raw === null) return [];
  if (!Array.isArray(raw)) return invalid(code, field);
  const out: string[] = [];
  for (const item of raw) {
    if (typeof item !== "string") return invalid(code, field);
    const slug = item.trim().toLowerCase();
    if (!GAME_SLUG_SET.has(slug)) return invalid(code, field);
    if (!out.includes(slug)) out.push(slug);
  }
  if (out.length > max) return invalid(code, field);
  return out;
}

/** 본문(JSON 객체) → 정규화된 명함 입력. 실패 시 400/422 코드. */
export function validateCardInput(payload: unknown): CardValidation {
  if (!isPlainObject(payload)) return invalid("invalid_body");

  // 0) 알 수 없는 필드 · PII 필드 · 서버 관리 필드 거부
  for (const key of Object.keys(payload)) {
    const normalized = normalizeFieldName(key);
    if (PII_FIELD_SET.has(normalized)) return invalid("pii_field_rejected", key);
    if (SERVER_MANAGED_SET.has(normalized)) return invalid("server_managed_field", key);
    if (!ALLOWED_FIELD_SET.has(key)) return invalid("unknown_field", key);
  }

  // 1) handle (선택 — 소유권 비교는 라우트에서 먼저 한다)
  let handle: string | null = null;
  if (payload.handle !== undefined && payload.handle !== null) {
    if (typeof payload.handle !== "string") return invalid("invalid_handle", "handle", 400);
    const h = payload.handle.trim().toLowerCase();
    if (h !== "") {
      if (!/^[a-z0-9_]{3,24}$/.test(h)) return invalid("invalid_handle", "handle", 400);
      handle = h;
    }
  }

  // 2) displayName (필수 · 닉네임 1~32자 · PII/XSS 금지)
  if (typeof payload.displayName !== "string") return invalid("invalid_display_name", "displayName");
  const displayName = payload.displayName.trim().replace(/\s+/g, " ");
  if (displayName.length < 1 || displayName.length > 32) {
    return invalid("invalid_display_name", "displayName");
  }
  if (CONTROL_CHAR_PATTERN.test(displayName)) return invalid("invalid_display_name", "displayName");
  const nameVerdict = scanFreeText(displayName);
  if (nameVerdict === "xss") return invalid("xss_blocked_display_name", "displayName", 400);
  if (nameVerdict === "pii") return invalid("pii_blocked_display_name", "displayName", 400);

  // 3) preferredLangs
  let preferredLangs: string[] = ["ko"];
  if (payload.preferredLangs !== undefined && payload.preferredLangs !== null) {
    if (!Array.isArray(payload.preferredLangs) || payload.preferredLangs.length < 1
      || payload.preferredLangs.length > MAX_PREFERRED_LANGS) {
      return invalid("invalid_preferred_langs", "preferredLangs");
    }
    const langs: string[] = [];
    for (const l of payload.preferredLangs) {
      if (typeof l !== "string" || !LANG_SET.has(l)) return invalid("invalid_preferred_langs", "preferredLangs");
      if (!langs.includes(l)) langs.push(l);
    }
    preferredLangs = langs;
  }

  // 4) timezone
  let timezone = "Asia/Seoul";
  if (payload.timezone !== undefined && payload.timezone !== null) {
    if (typeof payload.timezone !== "string" || payload.timezone.length > 64
      || !TIMEZONE_PATTERN.test(payload.timezone)) {
      return invalid("invalid_timezone", "timezone");
    }
    timezone = payload.timezone;
  }

  // 5) pinnedGame
  let pinnedGame: string | null = null;
  if (payload.pinnedGame !== undefined && payload.pinnedGame !== null && payload.pinnedGame !== "") {
    if (typeof payload.pinnedGame !== "string") return invalid("invalid_pinned_game", "pinnedGame");
    const slug = payload.pinnedGame.trim().toLowerCase();
    if (!GAME_SLUG_SET.has(slug)) return invalid("invalid_pinned_game", "pinnedGame");
    pinnedGame = slug;
  }

  // 6) favoriteGames · dailyRoutine
  const favRaw = validateGameList(payload.favoriteGames, MAX_FAVORITE_GAMES, "invalid_favorite_games", "favoriteGames");
  if (!Array.isArray(favRaw)) return favRaw;
  const dailyRaw = validateGameList(payload.dailyRoutine, MAX_DAILY_ROUTINE, "invalid_daily_routine", "dailyRoutine");
  if (!Array.isArray(dailyRaw)) return dailyRaw;

  // 7) ownedCharacters — 보유 캐릭터 [{game, name}] ≤30
  const ownedCharacters: OwnedCharacterCard[] = [];
  if (payload.ownedCharacters !== undefined && payload.ownedCharacters !== null) {
    if (!Array.isArray(payload.ownedCharacters) || payload.ownedCharacters.length > MAX_OWNED_CHARACTERS) {
      return invalid("invalid_owned_characters", "ownedCharacters");
    }
    const seen = new Set<string>();
    for (const rawChar of payload.ownedCharacters) {
      if (!isPlainObject(rawChar)) return invalid("invalid_owned_characters", "ownedCharacters");
      for (const key of Object.keys(rawChar)) {
        if (!(OWNED_CHARACTER_INPUT_FIELDS as readonly string[]).includes(key)) {
          const normalizedKey = normalizeFieldName(key);
          if (PII_FIELD_SET.has(normalizedKey)) return invalid("pii_field_rejected", `ownedCharacters.${key}`);
          return invalid("unknown_field", `ownedCharacters.${key}`);
        }
      }
      if (typeof rawChar.game !== "string") return invalid("invalid_owned_characters", "ownedCharacters");
      const game = rawChar.game.trim().toLowerCase();
      if (!GAME_SLUG_SET.has(game)) return invalid("invalid_owned_characters", "ownedCharacters");
      if (typeof rawChar.name !== "string") return invalid("invalid_owned_characters", "ownedCharacters");
      const name = rawChar.name.trim().replace(/\s+/g, " ");
      if (name.length < 1 || name.length > 32 || CONTROL_CHAR_PATTERN.test(name)) {
        return invalid("invalid_owned_characters", "ownedCharacters");
      }
      const verdict = scanFreeText(name);
      if (verdict === "xss") return invalid("xss_blocked_owned_character", "ownedCharacters", 400);
      if (verdict === "pii") return invalid("pii_blocked_owned_character", "ownedCharacters", 400);
      const dedupeKey = `${game}:${name.toLowerCase()}`;
      if (seen.has(dedupeKey)) continue;
      seen.add(dedupeKey);
      ownedCharacters.push({ game, name });
    }
  }

  // 8) linkedAccounts — 스팀·라이엇·모바일 게임 UID 통합 명함 ≤10
  const linkedAccounts: LinkedAccountCard[] = [];
  if (payload.linkedAccounts !== undefined && payload.linkedAccounts !== null) {
    if (!Array.isArray(payload.linkedAccounts) || payload.linkedAccounts.length > MAX_LINKED_ACCOUNTS) {
      return invalid("invalid_linked_accounts", "linkedAccounts");
    }
    const seen = new Set<string>();
    for (const rawAccount of payload.linkedAccounts) {
      if (!isPlainObject(rawAccount)) return invalid("invalid_linked_accounts", "linkedAccounts");
      for (const key of Object.keys(rawAccount)) {
        if (!(LINKED_ACCOUNT_INPUT_FIELDS as readonly string[]).includes(key)) {
          const normalizedKey = normalizeFieldName(key);
          if (PII_FIELD_SET.has(normalizedKey)) return invalid("pii_field_rejected", `linkedAccounts.${key}`);
          if (SERVER_MANAGED_SET.has(normalizedKey)) {
            return invalid("server_managed_field", `linkedAccounts.${key}`);
          }
          return invalid("unknown_field", `linkedAccounts.${key}`);
        }
      }
      if (typeof rawAccount.platform !== "string") return invalid("invalid_linked_accounts", "linkedAccounts");
      const platform = rawAccount.platform.trim().toLowerCase();
      if (!PLATFORM_SET.has(platform)) return invalid("invalid_linked_accounts", "linkedAccounts");
      const platformTyped = platform as (typeof LINKED_PLATFORMS)[number];

      if (typeof rawAccount.uid !== "string") return invalid("invalid_linked_account_uid", "linkedAccounts");
      const uid = rawAccount.uid.trim();
      if (uid.length < 1 || uid.length > 64 || CONTROL_CHAR_PATTERN.test(uid)
        || !UID_PATTERNS[platformTyped].test(uid)) {
        return invalid("invalid_linked_account_uid", "linkedAccounts");
      }

      let game: string | null = null;
      if (rawAccount.game !== undefined && rawAccount.game !== null && rawAccount.game !== "") {
        if (typeof rawAccount.game !== "string") return invalid("invalid_linked_accounts", "linkedAccounts");
        const slug = rawAccount.game.trim().toLowerCase();
        if (!GAME_SLUG_SET.has(slug)) return invalid("invalid_linked_accounts", "linkedAccounts");
        game = slug;
      }
      // 모바일 게임 UID 는 어느 게임의 UID 인지 반드시 있어야 한다
      if (platformTyped === "mobile_game" && game === null) {
        return invalid("invalid_linked_accounts", "linkedAccounts");
      }

      let region: string | null = null;
      if (rawAccount.region !== undefined && rawAccount.region !== null && rawAccount.region !== "") {
        if (typeof rawAccount.region !== "string") return invalid("invalid_linked_accounts", "linkedAccounts");
        const r = rawAccount.region.trim().toLowerCase();
        if (r.length < 2 || r.length > 32 || !REGION_PATTERN.test(r)) {
          return invalid("invalid_linked_accounts", "linkedAccounts");
        }
        region = r;
      }

      let visibleOnProfile = true;
      if (rawAccount.visibleOnProfile !== undefined) {
        if (typeof rawAccount.visibleOnProfile !== "boolean") {
          return invalid("invalid_linked_accounts", "linkedAccounts");
        }
        visibleOnProfile = rawAccount.visibleOnProfile;
      }

      const dedupeKey = `${platformTyped}:${game ?? ""}`;
      if (seen.has(dedupeKey)) return invalid("duplicate_linked_account", "linkedAccounts");
      seen.add(dedupeKey);
      linkedAccounts.push({
        platform: platformTyped,
        uid,
        game,
        region,
        visibleOnProfile,
        // 클라이언트가 인증 상태를 자가 선언할 수 없다 — 서버가 unverified 로 고정
        verificationStatus: EMBEDDED_VERIFICATION_STATUS,
      });
    }
  }

  // 9) visibility
  let visibility: (typeof VISIBILITIES)[number] = "private";
  if (payload.visibility !== undefined && payload.visibility !== null) {
    if (typeof payload.visibility !== "string" || !VISIBILITY_SET.has(payload.visibility)) {
      return invalid("invalid_visibility", "visibility");
    }
    visibility = payload.visibility as (typeof VISIBILITIES)[number];
  }

  // 10) consentVersion (필수 · YYYY-MM-DD)
  if (typeof payload.consentVersion !== "string" || !CONSENT_VERSION_PATTERN.test(payload.consentVersion.trim())) {
    return invalid("invalid_consent_version", "consentVersion");
  }
  const consentVersion = payload.consentVersion.trim();

  // 11) deletionRequestedAt — 값이 있으면 visibility 는 private 강제
  let deletionRequestedAt: string | null = null;
  if (payload.deletionRequestedAt !== undefined && payload.deletionRequestedAt !== null) {
    if (typeof payload.deletionRequestedAt !== "string"
      || !ISO_DATETIME_PATTERN.test(payload.deletionRequestedAt.trim())) {
      return invalid("invalid_deletion_requested_at", "deletionRequestedAt");
    }
    deletionRequestedAt = payload.deletionRequestedAt.trim();
  }
  let visibilityForcedPrivate = false;
  if (deletionRequestedAt !== null && visibility !== "private") {
    visibility = "private";
    visibilityForcedPrivate = true;
  }

  return {
    ok: true,
    value: {
      handle,
      displayName,
      preferredLangs,
      timezone,
      pinnedGame,
      favoriteGames: favRaw,
      dailyRoutine: dailyRaw,
      ownedCharacters,
      linkedAccounts,
      visibility,
      consentVersion,
      deletionRequestedAt,
      visibilityForcedPrivate,
    },
  };
}

// --------------------------------------------------------------------------- //
// 저장 계층 (Supabase service_role · gamer_identity_cards)
// --------------------------------------------------------------------------- //
interface CardResult {
  data: unknown;
  error: { message?: string } | null;
}

interface CardSelectBuilder {
  eq(column: string, value: string): { maybeSingle(): PromiseLike<CardResult> };
}

interface CardUpsertBuilder {
  select(columns: string): { single(): PromiseLike<CardResult> };
}

interface CardTable {
  select(columns: string): CardSelectBuilder;
  upsert(row: Record<string, unknown>, options: { onConflict: string }): CardUpsertBuilder;
}

export interface CardClient {
  from(table: string): CardTable;
}

function readEnv(name: string): string | null {
  if (typeof process === "undefined" || !process || !process.env) return null;
  const value = process.env[name];
  if (typeof value !== "string") return null;
  const t = value.trim();
  return t === "" ? null : t;
}

/** 저장소 설정 여부(값 없음 — 이름만). */
export function storageConfigStatus(): { configured: boolean; missing: string[] } {
  const missing: string[] = [];
  if (readEnv(AUTH_ENV_NAMES.supabaseUrl) === null) missing.push(AUTH_ENV_NAMES.supabaseUrl);
  if (readEnv(SERVICE_ROLE_ENV_NAME) === null) missing.push(SERVICE_ROLE_ENV_NAME);
  return { configured: missing.length === 0, missing };
}

async function createCardClient(): Promise<CardClient> {
  const url = readEnv(AUTH_ENV_NAMES.supabaseUrl);
  const serviceRoleKey = readEnv(SERVICE_ROLE_ENV_NAME);
  if (!url || !serviceRoleKey) throw new Error("storage_not_configured");
  const mod = (await import("@supabase/supabase-js")) as unknown as {
    createClient(url: string, key: string, options?: Record<string, unknown>): unknown;
  };
  return mod.createClient(url, serviceRoleKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  }) as CardClient;
}

export interface CrossPlatformCard {
  handle: string;
  provider: string;
  displayName: string;
  preferredLangs: string[];
  timezone: string;
  pinnedGame: string | null;
  favoriteGames: string[];
  dailyRoutine: string[];
  ownedCharacters: OwnedCharacterCard[];
  linkedAccounts: LinkedAccountCard[];
  visibility: string;
  consentVersion: string;
  deletionRequestedAt: string | null;
  updatedAt?: string | null;
}

function asStringArray(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((v): v is string => typeof v === "string") : [];
}

/** DB 행(gamer_identity_cards) → 응답 card. */
export function toCardResponse(row: Record<string, unknown>): CrossPlatformCard {
  return {
    handle: String(row.handle ?? ""),
    provider: String(row.provider ?? ""),
    displayName: String(row.display_name ?? ""),
    preferredLangs: asStringArray(row.preferred_langs),
    timezone: String(row.timezone ?? "Asia/Seoul"),
    pinnedGame: (row.pinned_game as string | null) ?? null,
    favoriteGames: asStringArray(row.favorite_games),
    dailyRoutine: asStringArray(row.daily_routine),
    ownedCharacters: Array.isArray(row.owned_characters)
      ? (row.owned_characters as OwnedCharacterCard[])
      : [],
    linkedAccounts: Array.isArray(row.linked_accounts)
      ? (row.linked_accounts as LinkedAccountCard[])
      : [],
    visibility: String(row.visibility ?? "private"),
    consentVersion: String(row.consent_version ?? ""),
    deletionRequestedAt: (row.deletion_requested_at as string | null) ?? null,
    updatedAt: (row.updated_at as string | null) ?? null,
  };
}

/** 검증된 세션 + 정규화 입력 → gamer_identity_cards UPSERT 행. */
export function toCardRow(
  session: AuthSession,
  handle: string,
  card: NormalizedCardInput,
  nowIso: string = new Date().toISOString(),
): Record<string, unknown> {
  return {
    handle,
    auth_user_id: session.sub,
    provider: session.provider,
    display_name: card.displayName,
    preferred_langs: card.preferredLangs,
    timezone: card.timezone,
    pinned_game: card.pinnedGame,
    favorite_games: card.favoriteGames,
    daily_routine: card.dailyRoutine,
    owned_characters: card.ownedCharacters,
    linked_accounts: card.linkedAccounts,
    visibility: card.visibility,
    consent_version: card.consentVersion,
    deletion_requested_at: card.deletionRequestedAt,
    updated_at: nowIso,
  };
}

// --------------------------------------------------------------------------- //
// 응답 헬퍼
// --------------------------------------------------------------------------- //
function json(body: unknown, status = 200): NextResponse {
  return NextResponse.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

function authFailureBody(auth: AuthFailure): Record<string, unknown> {
  return { ok: false, code: auth.code, error: auth.code, reason: auth.reason };
}

// --------------------------------------------------------------------------- //
// GET — 본인 명함 조회 (타인 핸들 → 403)
// --------------------------------------------------------------------------- //
export async function GET(request: Request): Promise<NextResponse> {
  const auth = await getSupabaseAuthSession(request);
  if (!auth.ok) return json(authFailureBody(auth), 401);

  const url = new URL(request.url);
  const owned = resolveOwnHandle(auth.session, url.searchParams.get("handle"));
  if (!owned.ok) {
    return json({ ok: false, code: owned.code, error: owned.code }, owned.status);
  }

  const storage = storageConfigStatus();
  if (!storage.configured) {
    return json({
      ok: false,
      code: "storage_not_configured",
      error: "storage_not_configured",
      missing: storage.missing,
    }, 503);
  }

  try {
    const client = await createCardClient();
    const { data, error } = await client
      .from(CARDS_TABLE)
      .select(CARD_COLUMNS)
      .eq("handle", owned.handle)
      .maybeSingle();
    if (error) return json({ ok: false, code: "query_failed", error: "query_failed" }, 500);
    if (!data) return json({ ok: false, code: "not_found", error: "not_found" }, 404);
    const row = data as Record<string, unknown>;
    if (row.auth_user_id !== undefined && row.auth_user_id !== auth.session.sub) {
      // 핸들 충돌 — 남의 명함은 보여주지도, 덮어쓰지도 않는다
      return json({ ok: false, code: "forbidden", error: "forbidden" }, 403);
    }
    return json({ ok: true, card: toCardResponse(row) }, 200);
  } catch {
    return json({ ok: false, code: "service_unavailable", error: "service_unavailable" }, 503);
  }
}

// --------------------------------------------------------------------------- //
// PUT / POST — 본인 명함 UPSERT (미인증 401 · 타인 핸들 403)
// --------------------------------------------------------------------------- //
async function upsertCard(request: Request): Promise<NextResponse> {
  // 1) 인증 — 헤더 핸들(x-nexa-handle)은 보지 않는다
  const auth = await getSupabaseAuthSession(request);
  if (!auth.ok) return json(authFailureBody(auth), 401);

  // 2) 본문 크기·형식
  let raw: string;
  try {
    raw = await request.text();
  } catch {
    return json({ ok: false, code: "invalid_json", error: "invalid_json" }, 400);
  }
  if (Buffer.byteLength(raw, "utf8") > MAX_BODY_BYTES) {
    return json({ ok: false, code: "payload_too_large", error: "payload_too_large" }, 413);
  }
  let payload: unknown;
  try {
    payload = JSON.parse(raw) as unknown;
  } catch {
    return json({ ok: false, code: "invalid_json", error: "invalid_json" }, 400);
  }
  if (!isPlainObject(payload)) {
    return json({ ok: false, code: "invalid_body", error: "invalid_body" }, 422);
  }

  // 3) 핸들 소유권 — 본문 handle 이 세션 핸들과 다르면 403 (검증보다 먼저)
  if (payload.handle !== undefined && payload.handle !== null && typeof payload.handle !== "string") {
    return json({ ok: false, code: "invalid_handle", error: "invalid_handle" }, 400);
  }
  const offeredHandle = typeof payload.handle === "string" ? payload.handle : null;
  const owned = resolveOwnHandle(auth.session, offeredHandle);
  if (!owned.ok) {
    return json({ ok: false, code: owned.code, error: owned.code }, owned.status);
  }

  // 4) 입력 검증 (PII 필드 거부 · XSS/PII 텍스트 차단 · UID 형식)
  const validation = validateCardInput(payload);
  if (!validation.ok) {
    return json({
      ok: false,
      code: validation.code,
      error: validation.code,
      field: validation.field ?? null,
    }, validation.status);
  }

  // 5) 저장소
  const storage = storageConfigStatus();
  if (!storage.configured) {
    return json({
      ok: false,
      code: "storage_not_configured",
      error: "storage_not_configured",
      missing: storage.missing,
    }, 503);
  }

  try {
    const client = await createCardClient();
    const existing = await client
      .from(CARDS_TABLE)
      .select("handle, auth_user_id")
      .eq("handle", owned.handle)
      .maybeSingle();
    if (existing.error) return json({ ok: false, code: "query_failed", error: "query_failed" }, 500);
    const existingRow = (existing.data ?? null) as Record<string, unknown> | null;
    if (existingRow && existingRow.auth_user_id !== undefined
      && existingRow.auth_user_id !== auth.session.sub) {
      // 다른 인증 사용자의 핸들 — 덮어쓰기 금지
      return json({ ok: false, code: "forbidden", error: "forbidden" }, 403);
    }

    const row = toCardRow(auth.session, owned.handle, validation.value);
    const { data, error } = await client
      .from(CARDS_TABLE)
      .upsert(row, { onConflict: "handle" })
      .select(CARD_COLUMNS)
      .single();
    if (error) return json({ ok: false, code: "upsert_failed", error: "upsert_failed" }, 500);
    return json({
      ok: true,
      card: toCardResponse((data ?? row) as Record<string, unknown>),
      created: existingRow === null,
      visibilityForcedPrivate: validation.value.visibilityForcedPrivate,
    }, 200);
  } catch {
    return json({ ok: false, code: "service_unavailable", error: "service_unavailable" }, 503);
  }
}

export async function PUT(request: Request): Promise<NextResponse> {
  return upsertCard(request);
}

export async function POST(request: Request): Promise<NextResponse> {
  return upsertCard(request);
}
