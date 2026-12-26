/**
 * 144-A — LFG(Duo/파티)·크로스 플랫폼 프로필 입력 안전장치 공용 검증기 (초안).
 *
 * 같은 규칙이 세 곳에 있다(방어층):
 *   1) 이 파일(TS) — Next.js 서버 라우트 입구 검증 · 400/422 응답
 *   2) scripts/lfg_safety_and_cleanup.py — Python 레퍼런스 구현 + 정적 SQL 감사
 *   3) nextjs-app/supabase/migrations/003_lfg_and_profiles.sql — CHECK·트리거·RPC 최종 방어
 *
 * 원칙: PII(실명·전화·이메일·주민번호·카드·계좌·외부 피싱 링크)와 XSS(HTML 태그·javascript:·
 *       data:text/html)는 저장 전에 거부한다. 작성자 식별은 익명 핸들(^[a-z0-9_]{3,24}$)만 쓴다.
 */

export const GAME_SLUGS = [
  "lol", "pokemon", "tft", "silver-palace", "arc-raiders",
  "wuwa", "genshin", "starrail", "maplestory", "sts2",
] as const;
export type GameSlug = (typeof GAME_SLUGS)[number];

export const PLATFORM_TAGS = [
  "steam", "epic", "riot", "xbox", "playstation", "nintendo",
  "battlenet", "kakao", "naver", "discord", "google", "apple",
] as const;
export type PlatformTag = (typeof PLATFORM_TAGS)[number];

export const PURPOSE_TAGS = ["rank-duo", "mayhem-party", "boss-coop", "early-quest", "raid-coop", "other"] as const;
export type PurposeTag = (typeof PURPOSE_TAGS)[number];

export const REPORT_REASONS = ["spam", "abuse", "pii", "scam", "off_topic", "other"] as const;
export type ReportReason = (typeof REPORT_REASONS)[number];

export const VISIBILITIES = ["private", "friends", "public"] as const;
export type Visibility = (typeof VISIBILITIES)[number];

export const TTL_MIN_MINUTES = 30;
export const TTL_DEFAULT_MINUTES = 120;
export const TTL_MAX_MINUTES = 24 * 60;
export const SLOTS_MIN = 2;
export const SLOTS_MAX = 10;
export const REPORT_REMOVE_THRESHOLD = 3;
export const AUTHOR_REMOVED_LIMIT = 2;
export const COOLDOWN_WINDOW_HOURS = 24;

export const HANDLE_RE = /^[a-z0-9_]{3,24}$/;
export const REGION_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

const PII_PATTERNS: Record<string, RegExp> = {
  email: /[^\s@]+@[^\s@]+\.[^\s@]+/,
  phone_kr: /(^|[^0-9])0[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}([^0-9]|$)/,
  phone_intl: /\+?[0-9][0-9\s().-]{7,}[0-9]/,
  rrn: /(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)/,
  card: /(^|[^0-9])([0-9]{4}[-\s]?){3}[0-9]{1,4}([^0-9]|$)/,
  account: /(^|[^0-9])[0-9]([-\s]?[0-9]){9,18}([^0-9]|$)/,
  url: /(https?:\/\/|www\.)/i,
  contact_link: /(discord\.gg\/|discord\.com\/invite|open\.kakao\.com|pf\.kakao\.com|t\.me\/|wa\.me\/|bit\.ly\/|tinyurl\.com\/)/i,
};

const XSS_PATTERNS: Record<string, RegExp> = {
  html_tag: /<\s*\/?\s*[a-zA-Z][^>]*>/,
  script_close: /<\/\s*script/i,
  js_scheme: /javascript\s*:/i,
  data_html: /data\s*:\s*text\/html/i,
  event_handler: /\bon[a-z]{2,}\s*=/i,
};

export type ValidationResult<T> =
  | { ok: true; value: T }
  | { ok: false; code: string; field?: string };

export function scanText(value: unknown): { pii: string[]; xss: string[] } {
  const text = value === null || value === undefined ? "" : String(value);
  return {
    pii: Object.keys(PII_PATTERNS).filter((name) => PII_PATTERNS[name].test(text)),
    xss: Object.keys(XSS_PATTERNS).filter((name) => XSS_PATTERNS[name].test(text)),
  };
}

function scanFailure(value: unknown, field: string): { ok: false; code: string; field: string } | null {
  const hit = scanText(value);
  if (hit.pii.length > 0) return { ok: false, code: `pii_blocked:${hit.pii[0]}`, field };
  if (hit.xss.length > 0) return { ok: false, code: `xss_blocked:${hit.xss[0]}`, field };
  return null;
}

export function normalizeText(value: unknown): string {
  return String(value ?? "")
    .normalize("NFC")
    .replace(/[\u0000-\u001f\u007f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** 익명 핸들만 허용(소문자 스네이크 3~24자). 아니면 null. */
export function validateHandle(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const handle = value.trim().toLowerCase();
  if (!HANDLE_RE.test(handle)) return null;
  const hit = scanText(handle);
  if (hit.pii.length > 0 || hit.xss.length > 0) return null;
  return handle;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function unknownKey(payload: Record<string, unknown>, allowed: readonly string[]): string | null {
  for (const key of Object.keys(payload)) {
    if (!allowed.includes(key)) return key;
  }
  return null;
}

function asInt(value: unknown): number | null {
  if (typeof value === "number" && Number.isInteger(value)) return value;
  if (typeof value === "string" && /^-?\d{1,6}$/.test(value.trim())) return Number(value.trim());
  return null;
}

// ---------------------------------------------------------------------------
// 모집글 입력 (POST /api/lfg) — camelCase JSON 계약
// ---------------------------------------------------------------------------
export interface LfgInput {
  gameSlug: GameSlug;
  serverRegion: string;
  purposeTag: PurposeTag;
  micRequired: boolean;
  slotsTotal: number;
  slotsFilled: number;
  ttlMinutes: number;
}

export interface LfgRow {
  game_slug: GameSlug;
  server_region: string;
  purpose_tag: PurposeTag;
  mic_required: boolean;
  slots_total: number;
  slots_filled: number;
  contact_handle: string;
  expires_at: string;
  status: "open" | "full";
}

const LFG_FIELDS = [
  "gameSlug", "serverRegion", "purposeTag", "micRequired",
  "slotsTotal", "slotsFilled", "ttlMinutes",
] as const;

export function validateLfgInput(input: unknown): ValidationResult<LfgInput> {
  if (!isRecord(input)) return { ok: false, code: "invalid_payload" };
  const extra = unknownKey(input, LFG_FIELDS);
  if (extra) return { ok: false, code: `unknown_field:${extra}`, field: extra };

  for (const field of ["gameSlug", "serverRegion", "purposeTag"] as const) {
    const failure = scanFailure(input[field], field);
    if (failure) return failure;
  }

  const gameSlug = String(input.gameSlug ?? "").trim().toLowerCase();
  if (!(GAME_SLUGS as readonly string[]).includes(gameSlug)) {
    return { ok: false, code: "invalid_game_slug", field: "gameSlug" };
  }

  const serverRegion = String(input.serverRegion ?? "").trim().toLowerCase();
  if (serverRegion.length < 2 || serverRegion.length > 32 || !REGION_RE.test(serverRegion)) {
    return { ok: false, code: "invalid_server_region", field: "serverRegion" };
  }

  const purposeTag = String(input.purposeTag ?? "").trim().toLowerCase();
  if (!(PURPOSE_TAGS as readonly string[]).includes(purposeTag)) {
    return { ok: false, code: "invalid_purpose_tag", field: "purposeTag" };
  }

  const micRaw = input.micRequired ?? false;
  if (typeof micRaw !== "boolean") return { ok: false, code: "invalid_mic_required", field: "micRequired" };

  const slotsTotal = asInt(input.slotsTotal);
  if (slotsTotal === null || slotsTotal < SLOTS_MIN || slotsTotal > SLOTS_MAX) {
    return { ok: false, code: "invalid_slots_total", field: "slotsTotal" };
  }

  const slotsFilled = asInt(input.slotsFilled ?? 1);
  if (slotsFilled === null || slotsFilled < 0) {
    return { ok: false, code: "invalid_slots_filled", field: "slotsFilled" };
  }
  if (slotsFilled > slotsTotal) return { ok: false, code: "slots_filled_exceeds_total", field: "slotsFilled" };

  const ttlMinutes = asInt(input.ttlMinutes ?? TTL_DEFAULT_MINUTES);
  if (ttlMinutes === null) return { ok: false, code: "invalid_ttl", field: "ttlMinutes" };
  if (ttlMinutes < TTL_MIN_MINUTES) return { ok: false, code: "ttl_too_short", field: "ttlMinutes" };
  if (ttlMinutes > TTL_MAX_MINUTES) return { ok: false, code: "ttl_too_long", field: "ttlMinutes" };

  return {
    ok: true,
    value: {
      gameSlug: gameSlug as GameSlug,
      serverRegion,
      purposeTag: purposeTag as PurposeTag,
      micRequired: micRaw,
      slotsTotal,
      slotsFilled,
      ttlMinutes,
    },
  };
}

/** 검증 통과한 입력 + 서버가 확인한 익명 핸들 → lfg_posts INSERT 행(DB snake_case). */
export function buildLfgRow(handle: string, input: LfgInput, now: Date): LfgRow {
  const expires = new Date(now.getTime() + input.ttlMinutes * 60_000);
  return {
    game_slug: input.gameSlug,
    server_region: input.serverRegion,
    purpose_tag: input.purposeTag,
    mic_required: input.micRequired,
    slots_total: input.slotsTotal,
    slots_filled: input.slotsFilled,
    contact_handle: handle,
    expires_at: expires.toISOString(),
    status: input.slotsFilled >= input.slotsTotal ? "full" : "open",
  };
}

// ---------------------------------------------------------------------------
// 신고 입력 (POST /api/lfg/[id]/report)
// ---------------------------------------------------------------------------
export interface ReportInput {
  reason: ReportReason;
}

export function validateReportInput(input: unknown): ValidationResult<ReportInput> {
  if (!isRecord(input)) return { ok: false, code: "invalid_payload" };
  const extra = unknownKey(input, ["reason"]);
  if (extra) return { ok: false, code: `unknown_field:${extra}`, field: extra };
  const reason = String(input.reason ?? "").trim().toLowerCase();
  if (!(REPORT_REASONS as readonly string[]).includes(reason)) {
    return { ok: false, code: "invalid_reason", field: "reason" };
  }
  return { ok: true, value: { reason: reason as ReportReason } };
}

// ---------------------------------------------------------------------------
// 프로필 입력 (POST /api/profile/sync) — 최소 크로스 플랫폼 프로필
//   고정 게임 1 · 즐겨찾기 ≤10 · 일일 루틴 ≤6 · 플랫폼 태그 ≤10. PII 필드 없음.
// ---------------------------------------------------------------------------
export interface ProfileInput {
  handle: string;
  displayName: string;
  pinnedGame: GameSlug | null;
  favoriteGames: GameSlug[];
  dailyRoutine: GameSlug[];
  platformTags: PlatformTag[];
  visibility: Visibility;
  deletionRequestedAt: string | null;
}

const PROFILE_FIELDS = [
  "handle", "displayName", "pinnedGame", "favoriteGames",
  "dailyRoutine", "platformTags", "visibility", "deletionRequestedAt",
] as const;

function slugList<T extends string>(
  value: unknown,
  allowed: readonly T[],
  max: number,
  field: string,
): ValidationResult<T[]> {
  const raw = value ?? [];
  if (!Array.isArray(raw)) return { ok: false, code: `invalid_${field}`, field };
  const out: T[] = [];
  for (const item of raw) {
    if (typeof item !== "string") return { ok: false, code: `invalid_${field}`, field };
    const failure = scanFailure(item, field);
    if (failure) return failure;
    const slug = item.trim().toLowerCase() as T;
    if (!allowed.includes(slug)) return { ok: false, code: `invalid_${field}`, field };
    if (out.includes(slug)) return { ok: false, code: `duplicate_${field}`, field };
    out.push(slug);
  }
  if (out.length > max) return { ok: false, code: `too_many_${field}`, field };
  return { ok: true, value: out };
}

export function validateProfileInput(input: unknown): ValidationResult<ProfileInput> {
  if (!isRecord(input)) return { ok: false, code: "invalid_payload" };
  const extra = unknownKey(input, PROFILE_FIELDS);
  if (extra) return { ok: false, code: `unknown_field:${extra}`, field: extra };

  const handle = validateHandle(input.handle);
  if (handle === null) return { ok: false, code: "invalid_handle", field: "handle" };

  const displayRaw = input.displayName;
  if (typeof displayRaw !== "string") return { ok: false, code: "invalid_display_name", field: "displayName" };
  const displayFailure = scanFailure(displayRaw, "displayName");
  if (displayFailure) return displayFailure;
  const displayName = normalizeText(displayRaw);
  if (displayName.length < 1 || displayName.length > 32) {
    return { ok: false, code: "invalid_display_name", field: "displayName" };
  }

  let pinnedGame: GameSlug | null = null;
  if (input.pinnedGame !== null && input.pinnedGame !== undefined && input.pinnedGame !== "") {
    const slug = String(input.pinnedGame).trim().toLowerCase();
    if (!(GAME_SLUGS as readonly string[]).includes(slug)) {
      return { ok: false, code: "invalid_pinned_game", field: "pinnedGame" };
    }
    pinnedGame = slug as GameSlug;
  }

  const favorites = slugList(input.favoriteGames, GAME_SLUGS, 10, "favorite_games");
  if (!favorites.ok) return favorites;
  const routine = slugList(input.dailyRoutine, GAME_SLUGS, 6, "daily_routine");
  if (!routine.ok) return routine;
  const platforms = slugList(input.platformTags, PLATFORM_TAGS, 10, "platform_tags");
  if (!platforms.ok) return platforms;

  let visibility = String(input.visibility ?? "private").trim().toLowerCase();
  if (!(VISIBILITIES as readonly string[]).includes(visibility)) {
    return { ok: false, code: "invalid_visibility", field: "visibility" };
  }

  let deletionRequestedAt: string | null = null;
  if (input.deletionRequestedAt !== null && input.deletionRequestedAt !== undefined) {
    const parsed = new Date(String(input.deletionRequestedAt));
    if (Number.isNaN(parsed.getTime())) {
      return { ok: false, code: "invalid_deletion_requested_at", field: "deletionRequestedAt" };
    }
    deletionRequestedAt = parsed.toISOString();
    visibility = "private"; // 삭제 요청 → 비공개 강제
  }

  return {
    ok: true,
    value: {
      handle,
      displayName,
      pinnedGame,
      favoriteGames: favorites.value,
      dailyRoutine: routine.value,
      platformTags: platforms.value,
      visibility: visibility as Visibility,
      deletionRequestedAt,
    },
  };
}

/** 프로필 입력 → gamer_profiles UPSERT 행(DB snake_case). */
export function buildProfileRow(profile: ProfileInput) {
  return {
    handle: profile.handle,
    display_name: profile.displayName,
    pinned_game: profile.pinnedGame,
    favorite_games: profile.favoriteGames,
    daily_routine: profile.dailyRoutine,
    platform_tags: profile.platformTags,
    visibility: profile.visibility,
    deletion_requested_at: profile.deletionRequestedAt,
  };
}
