/**
 * 147-A/148-A UGC·제보 공용 가드 (순수 함수 · 외부 의존성 0).
 *
 * 레퍼런스 구현과 같은 규칙(방어층 2/3):
 *   · 143-A `scripts/ugc_moderation_guard.py` — 한줄 팁 정규화·길이 120·제어문자·XSS(NFKC)·
 *     PII·금칙어(단어 경계)·해시 신원·슬라이딩 윈도우 레이트 리밋(분당 3 · 일당 10).
 *   · 116-A `scripts/search_pii_guard.py` — PII 패턴 8종(이메일·URL·전화 3종·주민번호·카드·긴 숫자열).
 *   · 142-B `prototypes/community-gate/sheet-draft.js` — 제보 draft 행 계약
 *     { status: "draft", source: "zero-search-report", game, query, note, deviceHash, createdAt }
 *     · 검색어 80자 · 메모 200자 · 같은 기기 중복 제안 방지.
 *   · 143-B `nextjs-app/src/components/ReportModal.tsx` — PII 경고 문구.
 *
 * 원문 IP·브라우저 ID·이메일은 어디에도 저장하지 않는다. 신원은 hashIdentity() 가 만든
 * 비가역 SHA-256 64-hex 만 쓴다. 저장 전 검사가 목적이므로 실패 시 원문을 돌려주지 않는다.
 */
import { createHash } from "node:crypto";

// --------------------------------------------------------------------------- 상수 (143-A · 142-B 와 같은 값)
export const MAX_TIP_LEN = 120;
export const MIN_TIP_LEN = 1;
export const RATE_LIMIT_PER_MINUTE = 3;
export const RATE_LIMIT_PER_DAY = 10;
export const MINUTE_WINDOW_SECONDS = 60;
export const DAY_WINDOW_SECONDS = 86400;

export const MAX_REPORT_QUERY_LEN = 80;
export const MAX_REPORT_NOTE_LEN = 200;
export const REPORT_DRAFT_STATUS = "draft";
export const REPORT_DRAFT_SOURCE = "zero-search-report";

/** 143-B ReportModal.tsx 와 같은 문구 — 제보 폼의 PII 경고. */
export const PII_WARNING_TEXT =
  "이메일·전화번호 같은 개인정보는 넣을 수 없어요. 지우고 다시 시도해 주세요.";

export const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

/** 제보·팁이 대상으로 삼을 수 있는 게임 slug — 150-A feature-flags 의 게임 집합 + 미출시 허브 4종. */
export const KNOWN_GAME_SLUGS: readonly string[] = [
  "lol", "pokemon", "tft", "silver-palace", "arc-raiders",
  "wuwa", "genshin", "starrail", "maplestory", "sts2",
  "ananta", "gta-6", "palworld-mobile", "dednet",
];

/** 비속어·스팸/광고/거래 유도 금칙어 — 143-A BANNED_WORDS 와 같은 목록(소문자·NFKC 비교). */
export const BANNED_WORDS: readonly string[] = [
  "시발", "씨발", "시봘", "씨봘", "ㅆㅂ", "병신", "빙신", "개새끼", "개색끼",
  "좆", "좇", "ㅈㄴ", "지랄", "미친놈", "미친년", "꺼져", "죽어라",
  "fuck", "fucking", "shit", "bitch", "asshole", "bastard", "slut", "whore",
  "nigger", "faggot", "retard", "cunt", "dickhead",
  "광고", "홍보", "스팸", "도박", "베팅", "먹튀", "대리게임", "대리작업",
  "계정판매", "계정구매", "계정거래", "현금거래", "리셀", "장터", "카톡",
  "텔레그램", "오픈채팅", "비트코인", "코인판", "선물하기",
  "casino", "gambling", "betting", "crypto", "free nitro", "discord.gg",
  "t.me", "bit.ly", "onlyfans",
];

// --------------------------------------------------------------------------- 정규식 (Python 레퍼런스와 같은 식)
const WS_RE = /\s+/g;
const CONTROL_RE = /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/;
const HTML_TAG_RE = /<[^>]*>/;
const ANGLE_RE = /[<>]/;
const SCRIPT_SCHEME_RE = /(?:javascript|vbscript|data)\s*:/i;
const EVENT_HANDLER_RE =
  /(^|[^a-z0-9])on(?:click|dblclick|load|error|mouseover|mouseout|mousemove|mousedown|mouseup|focus|blur|input|change|submit|keydown|keyup|keypress|pointerdown|pointerover|pointerup|touchstart|touchmove|touchend|scroll|wheel|animationstart|animationend|transitionend|toggle|contextmenu|copy|cut|paste|drag|drop)[a-z]*\s*=/i;

const EMAIL_RE = /[^\s@]+@[^\s@]+\.[^\s@]+/;
const URL_RE = /(?:https?:\/\/|www\.)/i;
const PHONE_RE = /(?<![0-9])\+?[0-9](?:[-.\s()]{0,2}[0-9]){8,}/;
const PHONE_KR_RE = /(?<![0-9])0[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?![0-9])/;
const PHONE_KR_REP_RE = /(?<![0-9])1[5-9][0-9]{2}[-.\s]?[0-9]{4}(?![0-9])/;
const RRN_RE = /(?<![0-9])[0-9]{6}[- ]?[0-9]{7}(?![0-9])/;
const CARD_RE = /(?<![0-9])(?:[0-9]{4}[- ]?){3}[0-9]{1,4}(?![0-9])/;
const LONG_DIGITS_RE = /(?<![0-9])[0-9](?:[- ]?[0-9]){12,18}(?![0-9])/;
const DATE_RE = /(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])/g;
const DEVICE_HASH_RE = /^[a-f0-9]{16,64}$/;
const DECIMAL_INT_RE = /^[0-9]{1,12}$/;

const WORD_CHAR = "가-힣ㄱ-ㅎㅏ-ㅣa-z0-9";
const HANGUL_RE = /[가-힣]/;

/** 143-A `_banned_regex` 이식 — 한글 3자 이상은 조사·합성어로 붙어도, 그 외는 단어 경계로만. */
function bannedRegex(word: string): RegExp {
  const prefix = `(?<![${WORD_CHAR}])`;
  const escaped = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  if (HANGUL_RE.test(word) && word.length >= 3) return new RegExp(prefix + escaped, "i");
  return new RegExp(prefix + escaped + `(?![${WORD_CHAR}])`, "i");
}

const BANNED_RES: ReadonlyArray<readonly [string, RegExp]> = BANNED_WORDS.map(
  (word) => [word, bannedRegex(word)] as const,
);

// --------------------------------------------------------------------------- 정규화 · 개별 검사
/** 공백류 연속을 1칸으로, 앞뒤 trim. 비면 null. */
export function normalizeSpace(value: unknown): string | null {
  if (value === null || value === undefined) return null;
  const text = String(value).replace(WS_RE, " ").trim();
  return text === "" ? null : text;
}

export function normalizeTip(text: unknown): string | null {
  return normalizeSpace(text);
}

/** 게임 slug 정규화 — trim·소문자, 패턴 통과 시 slug, 아니면 null. */
export function normalizeSlug(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const slug = value.trim().toLowerCase();
  return SLUG_PATTERN.test(slug) ? slug : null;
}

export function isKnownGameSlug(value: unknown): boolean {
  const slug = normalizeSlug(value);
  return slug !== null && KNOWN_GAME_SLUGS.indexOf(slug) !== -1;
}

export function controlCharKinds(text: unknown): string[] {
  if (text === null || text === undefined) return [];
  return CONTROL_RE.test(String(text)) ? ["control_char"] : [];
}

/** XSS 패턴 이름 목록 — 검사용 사본에만 NFKC(전각 ＜script＞ 등). */
export function xssKinds(text: unknown): string[] {
  if (text === null || text === undefined) return [];
  const probe = String(text).normalize("NFKC");
  const found: string[] = [];
  if (HTML_TAG_RE.test(probe)) found.push("html_tag");
  if (ANGLE_RE.test(probe) && found.indexOf("html_tag") === -1) found.push("angle_bracket");
  if (SCRIPT_SCHEME_RE.test(probe)) found.push("script_scheme");
  if (EVENT_HANDLER_RE.test(probe)) found.push("event_handler");
  return found;
}

/** PII 패턴 이름 목록 — 116-A `pii_kinds` 와 같은 순서·같은 식. 날짜는 전화 검사에서만 지운다. */
export function piiKinds(text: unknown): string[] {
  if (text === null || text === undefined) return [];
  const probe = String(text).normalize("NFKC");
  if (probe === "") return [];
  const phoneProbe = probe.replace(DATE_RE, " ");
  const found: string[] = [];
  if (EMAIL_RE.test(probe)) found.push("email");
  if (URL_RE.test(probe)) found.push("url");
  if (PHONE_RE.test(phoneProbe)) found.push("phone");
  if (PHONE_KR_RE.test(phoneProbe)) found.push("phone_kr");
  if (PHONE_KR_REP_RE.test(phoneProbe)) found.push("phone_kr_rep");
  if (RRN_RE.test(probe)) found.push("rrn");
  if (CARD_RE.test(probe)) found.push("card");
  if (LONG_DIGITS_RE.test(probe)) found.push("long_id");
  return found;
}

export function bannedWordsIn(text: unknown): string[] {
  if (text === null || text === undefined) return [];
  const probe = String(text).normalize("NFKC").toLowerCase();
  if (probe === "") return [];
  const found: string[] = [];
  for (const [word, rx] of BANNED_RES) {
    if (rx.test(probe)) found.push(word);
  }
  return found;
}

export interface TipValidation {
  ok: boolean;
  value: string | null;
  reason: string | null;
  violations: string[];
}

/**
 * 한줄 팁 본문 검증 — reason 우선순위: empty → too_long → control_chars → xss → pii → banned_word.
 * 실패 시 value 는 null(저장하지 않는다). 성공 시 정규화된 본문.
 */
export function validateTip(text: unknown): TipValidation {
  const clean = normalizeTip(text);
  if (clean === null) return { ok: false, value: null, reason: "empty", violations: ["empty"] };
  if (clean.length < MIN_TIP_LEN || clean.length > MAX_TIP_LEN) {
    return {
      ok: false,
      value: null,
      reason: clean.length > MAX_TIP_LEN ? "too_long" : "empty",
      violations: [`len:${clean.length}/${MAX_TIP_LEN}`],
    };
  }
  const ctrl = controlCharKinds(text);
  if (ctrl.length > 0) return { ok: false, value: null, reason: "control_chars", violations: ctrl };
  const xs = xssKinds(clean);
  if (xs.length > 0) {
    return { ok: false, value: null, reason: "xss", violations: xs.map((k) => `xss:${k}`) };
  }
  const pii = piiKinds(clean);
  if (pii.length > 0) {
    return { ok: false, value: null, reason: "pii", violations: pii.map((k) => `pii:${k}`) };
  }
  const banned = bannedWordsIn(clean);
  if (banned.length > 0) {
    return { ok: false, value: null, reason: "banned_word", violations: banned.map((w) => `banned:${w}`) };
  }
  return { ok: true, value: clean, reason: null, violations: [] };
}

// --------------------------------------------------------------------------- 3초 제보 → 시트 draft 행 (142-B 계약)
export interface ReportDraft {
  status: "draft";
  source: "zero-search-report";
  game: string;
  query: string;
  note: string;
  deviceHash: string;
  createdAt: string;
}

export type ReportDraftResult =
  | { ok: true; draft: ReportDraft }
  | { ok: false; code: string; field?: string; warning?: string };

function asRecord(value: unknown): Record<string, unknown> | null {
  if (value === null || typeof value !== "object" || Array.isArray(value)) return null;
  return value as Record<string, unknown>;
}

function firstString(record: Record<string, unknown>, keys: readonly string[]): string {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === "string") return value;
  }
  return "";
}

/**
 * 제보 payload → 시트 draft 행. 입력은 ReportModal(143-B)의 {title, body} 또는
 * 142-B draft 계약의 {game, query, note, deviceHash} 둘 다 받는다(동의어: query←title, note←body).
 * 검증 순서: 본문 → game → deviceHash → query(빈 값·80자) → note(200자) → PII(경고) → XSS.
 */
export function buildReportDraft(input: unknown, nowMs: number): ReportDraftResult {
  const record = asRecord(input);
  if (!record) return { ok: false, code: "invalid_body" };

  const game = normalizeSlug(firstString(record, ["game", "gameSlug", "game_slug"]));
  if (game === null || KNOWN_GAME_SLUGS.indexOf(game) === -1) {
    return { ok: false, code: "invalid_game", field: "game" };
  }

  const deviceHashRaw = firstString(record, ["deviceHash", "device_hash"]).trim().toLowerCase();
  if (!DEVICE_HASH_RE.test(deviceHashRaw)) {
    return { ok: false, code: "invalid_device_hash", field: "deviceHash" };
  }

  const query = normalizeSpace(firstString(record, ["query", "title", "term"]));
  if (query === null) return { ok: false, code: "empty_query", field: "query" };
  if (query.length > MAX_REPORT_QUERY_LEN) {
    return { ok: false, code: "query_too_long", field: "query" };
  }

  const note = normalizeSpace(firstString(record, ["note", "body", "detail"])) ?? "";
  if (note.length > MAX_REPORT_NOTE_LEN) {
    return { ok: false, code: "note_too_long", field: "note" };
  }

  for (const [field, value] of [["query", query], ["note", note]] as ReadonlyArray<readonly [string, string]>) {
    if (piiKinds(value).length > 0) {
      return { ok: false, code: "pii_blocked", field, warning: PII_WARNING_TEXT };
    }
  }
  for (const [field, value] of [["query", query], ["note", note]] as ReadonlyArray<readonly [string, string]>) {
    if (xssKinds(value).length > 0) return { ok: false, code: "xss_blocked", field };
  }

  return {
    ok: true,
    draft: {
      status: "draft",
      source: "zero-search-report",
      game,
      query,
      note,
      deviceHash: deviceHashRaw,
      createdAt: new Date(nowMs).toISOString(),
    },
  };
}

// --------------------------------------------------------------------------- 익명 해시 · 레이트 리밋
/** 원문을 비가역 SHA-256 64-hex 로 바꾼다. kind 로 도메인을 분리(143-A hash_identity 와 같은 재료 모양). */
export function hashIdentity(raw: string, kind: string): string {
  return createHash("sha256").update(`nexa-ugc-v1:${kind}:${String(raw).trim()}`, "utf8").digest("hex");
}

/** 같은 기기·게임·검색어·메모의 중복 제보 판정 키(비가역 해시). */
export function reportDedupeKey(draft: Pick<ReportDraft, "game" | "query" | "note" | "deviceHash">): string {
  return hashIdentity(`${draft.deviceHash}\u0000${draft.game}\u0000${draft.query}\u0000${draft.note}`, "report-dedupe");
}

export function createDedupeKey(raw: string): string {
  return hashIdentity(raw, "dedupe");
}

export function isPositiveIntText(value: string): boolean {
  return DECIMAL_INT_RE.test(value) && Number(value) > 0;
}

export interface RateLimitDecision {
  allowed: boolean;
  reason: string | null;
  retryAfterSec: number;
}

export interface RateLimiter {
  check(key: string, nowSec: number): RateLimitDecision;
  record(key: string, nowSec: number): void;
  reset(): void;
}

export interface RateLimiterOptions {
  perMinute?: number;
  perDay?: number;
  minuteSeconds?: number;
  daySeconds?: number;
}

/**
 * 슬라이딩 윈도우 레이트 리밋(키=신원 해시). 기본 분당 3건 · 일당 10건.
 * 메모리 내 구현 — 서버리스 인스턴스 간 공유는 DB/Redis 로 옮긴다(문서 참조).
 */
export function createRateLimiter(options: RateLimiterOptions = {}): RateLimiter {
  const perMinute = options.perMinute ?? RATE_LIMIT_PER_MINUTE;
  const perDay = options.perDay ?? RATE_LIMIT_PER_DAY;
  const minuteSeconds = options.minuteSeconds ?? MINUTE_WINDOW_SECONDS;
  const daySeconds = options.daySeconds ?? DAY_WINDOW_SECONDS;
  const hits = new Map<string, number[]>();

  function prune(key: string, nowSec: number): number[] {
    const list = (hits.get(key) ?? []).filter((t) => t > nowSec - daySeconds);
    hits.set(key, list);
    return list;
  }

  return {
    check(key: string, nowSec: number): RateLimitDecision {
      const list = prune(key, nowSec);
      const minute = list.filter((t) => t > nowSec - minuteSeconds);
      if (minute.length >= perMinute) {
        const oldest = minute.length > 0 ? minute[0] : nowSec;
        return {
          allowed: false,
          reason: "rate_limit_minute",
          retryAfterSec: Math.max(0, Math.ceil(oldest + minuteSeconds - nowSec)),
        };
      }
      if (list.length >= perDay) {
        const oldest = list.length > 0 ? list[0] : nowSec;
        return {
          allowed: false,
          reason: "rate_limit_day",
          retryAfterSec: Math.max(0, Math.ceil(oldest + daySeconds - nowSec)),
        };
      }
      return { allowed: true, reason: null, retryAfterSec: 0 };
    },
    record(key: string, nowSec: number): void {
      const list = prune(key, nowSec);
      list.push(nowSec);
      list.sort((a, b) => a - b);
      hits.set(key, list);
    },
    reset(): void {
      hits.clear();
    },
  };
}
