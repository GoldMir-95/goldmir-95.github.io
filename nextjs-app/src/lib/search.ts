/**
 * 149-A nextjs-app 검색 코어 — 한글 초성 3단계 검색 · 일반 토큰 랭킹 · PII 35+ 변형 차단.
 *
 * 규칙 출처
 *   · 초성·정규화·토큰 랭킹: site/static/js/search.js (104-A 초성 규칙 · 072-A 붙여쓰기 · 오타 보정)
 *   · PII·정규화: scripts/search_pii_guard.py (116-A) · tests/122c (이메일·전화·URL 변형 퍼징)
 *
 * 한글 초성 3단계 (질의가 ㄱ~ㅎ 초성만일 때, 앞 단계가 이기면 뒤 단계는 보지 않는다)
 *   1단계 chosung_exact  — 제목 전체 초성이 질의와 정확히 같음            (42)
 *   2단계 chosung_prefix — 제목 초성이 질의로 시작(접두)                    (34)
 *   3단계 chosung_word   — 제목·별칭의 '단어 하나'의 초성이 질의와 같음     (16)
 *   · 제목+별칭을 이어 붙인 초성의 부분 일치는 인정하지 않는다(104-A).
 *
 * PII 가드 (저장 전 query_norm 변환)
 *   1) 제어문자 → 공백 · 공백류 연속 → 1칸 · 앞뒤 trim · 비면 폐기(null)
 *   2) NFKC 로 펴서(전각 숫자·문자) PII 패턴 검사 — **80자 절단 전 전체 문자열**
 *      email · email_loose · url_scheme · url_any_scheme · url_protocol_relative ·
 *      url_domain_path · phone · phone_kr · phone_kr_rep · rrn · card · long_id
 *   3) 하나라도 걸리면 null. 없으면 80자 절단(truncate) 후 끝 공백 trim.
 *   · 날짜(YYYY-MM-DD)는 전화 검사에서만 잠시 지운다('2026-12-25' 오탐 방지, 116-A).
 */
import type {
  AnantaMissionRow,
  MissionRow,
  SearchHit,
  SearchIndexEntry,
  SearchKind,
  SearchMatch,
  SearchOutcome,
} from "./types";

// ============================================================================ 초성 · 문자열
export const CHO = [
  "ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ",
  "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
] as const;

/** ㄱ~ㅎ (호환용 자모) 만으로 이뤄진 질의 — 초성 검색. */
export const JAMO_ONLY = /^[\u3131-\u314e]+$/;
const SQUASH = /[\s\u00a0·,./|(){}'"’\-_·・:;+]+/g;

export function charInitial(ch: string): string {
  const code = ch.charCodeAt(0);
  if (code >= 0xac00 && code <= 0xd7a3) {
    return CHO[Math.floor((code - 0xac00) / 588)];
  }
  return ch;
}

export function initials(text: unknown): string {
  const value = String(text === null || text === undefined ? "" : text);
  let out = "";
  for (let i = 0; i < value.length; i += 1) {
    const ch = value.charAt(i);
    if (/\s/.test(ch)) continue;
    out += charInitial(ch);
  }
  return out;
}

/** 화면·토큰 비교용 — 소문자 · NFKC(호환 자모는 초성으로 되돌림) · 구두점→공백 · 공백 1칸. */
export function normalize(value: unknown): string {
  return String(value === null || value === undefined ? "" : value)
    .toLowerCase()
    .normalize("NFKC")
    .replace(/[\u1100-\u1112]/g, (ch) => CHO[ch.charCodeAt(0) - 0x1100])
    .replace(SQUASH, " ")
    .trim();
}

/** 부분 문자열 비교용 — 공백까지 지운 형태(띄어쓰기 무시). */
export function squish(value: unknown): string {
  return normalize(value).replace(/ /g, "");
}

export function levenshtein(a: string, b: string, limit: number): number {
  if (a === b) return 0;
  if (Math.abs(a.length - b.length) > limit) return limit + 1;
  let prev: number[] = [];
  let cur: number[] = [];
  for (let j = 0; j <= b.length; j += 1) prev[j] = j;
  for (let i = 1; i <= a.length; i += 1) {
    cur[0] = i;
    let best = cur[0];
    for (let k = 1; k <= b.length; k += 1) {
      const cost = a.charAt(i - 1) === b.charAt(k - 1) ? 0 : 1;
      cur[k] = Math.min(prev[k] + 1, cur[k - 1] + 1, prev[k - 1] + cost);
      if (cur[k] < best) best = cur[k];
    }
    if (best > limit) return limit + 1;
    prev = cur;
    cur = [];
  }
  return prev[b.length];
}

export function typoLimit(token: string): number {
  if (token.length <= 2) return 0;
  if (token.length <= 5) return 1;
  return 2;
}

function wordSet(text: string): Set<string> {
  const set = new Set<string>();
  for (const part of text.split(" ")) {
    const word = part.replace(/ /g, "");
    if (word) set.add(word);
  }
  return set;
}

// ============================================================================ PII 가드 (116-A · 122-C)
export const MAX_QUERY_LEN = 80;

const CONTROL_CHARS = /[\u0000-\u001f\u007f]+/g;
const WS_RUN = /\s+/g;
/** 날짜(YYYY-MM-DD · YYYY.MM.DD · YYYY/MM/DD) — 전화 검사에서만 잠시 지운다. */
export const DATE_PATTERN = /(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])/g;

export interface PiiPattern {
  kind: string;
  regex: RegExp;
}

/** PII 패턴 — scripts/search_pii_guard.py 의 PII_PATTERNS 와 122-C URL 범주를 합친 것. */
export const PII_PATTERNS: readonly PiiPattern[] = [
  { kind: "email", regex: /[^\s@]+@[^\s@]+\.[^\s@]+/ },
  { kind: "email_loose", regex: /[a-z0-9._%+-]+\s*@\s*[a-z0-9-]+(?:\s*\.\s*[a-z]{2,})+/i },
  { kind: "url_scheme", regex: /(?:https?:\/\/|www\.)/i },
  { kind: "url_any_scheme", regex: /(?:https?|ftp|javascript|data)\s*:/i },
  { kind: "url_protocol_relative", regex: /\/\/[a-z0-9.-]+\.[a-z]{2,}/i },
  { kind: "url_domain_path", regex: /\b[a-z0-9-]+\.(?:com|net|org|kr|co\.kr|io|gg|ly|me|tv|xyz|dev|app)\/[^\s]*/i },
  { kind: "phone", regex: /(?<![0-9])\+?[0-9](?:[-.\s()]{0,2}[0-9]){8,}/ },
  { kind: "phone_kr", regex: /(?<![0-9])0[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?![0-9])/ },
  { kind: "phone_kr_rep", regex: /(?<![0-9])1[5-9][0-9]{2}[-.\s]?[0-9]{4}(?![0-9])/ },
  { kind: "rrn", regex: /(?<![0-9])[0-9]{6}[- ]?[0-9]{7}(?![0-9])/ },
  { kind: "card", regex: /(?<![0-9])(?:[0-9]{4}[- ]?){3}[0-9]{1,4}(?![0-9])/ },
  { kind: "long_id", regex: /(?<![0-9])[0-9](?:[- ]?[0-9]){12,18}(?![0-9])/ },
];

/** 제어문자 제거 · 공백류 1칸 · trim. 비면 null. */
export function normalizeTerm(term: unknown): string | null {
  if (term === null || term === undefined) return null;
  const value = String(term).replace(CONTROL_CHARS, " ").replace(WS_RUN, " ").trim();
  return value === "" ? null : value;
}

/** 걸린 PII 종류 목록(비어 있으면 PII 없음). 검사용 사본에만 NFKC 를 적용한다. */
export function piiKinds(text: unknown): string[] {
  if (text === null || text === undefined) return [];
  const probe = String(text).normalize("NFKC");
  if (!probe) return [];
  const phoneProbe = probe.replace(DATE_PATTERN, " ");
  const found: string[] = [];
  for (const { kind, regex } of PII_PATTERNS) {
    const hay = kind.startsWith("phone") ? phoneProbe : probe;
    if (regex.test(hay)) found.push(kind);
  }
  return found;
}

export function containsPii(text: unknown): boolean {
  return piiKinds(text).length > 0;
}

/**
 * 검색어 → 로그용 query_norm. PII·빈 값이면 null.
 * 순서: 정규화 → 빈 값 폐기 → PII 검사(80자 절단 전) → 80자 절단 → 끝 공백 trim.
 */
export function sanitizeQuery(term: unknown): string | null {
  const norm = normalizeTerm(term);
  if (norm === null) return null;
  if (piiKinds(norm).length > 0) return null;
  const out = Array.from(norm).slice(0, MAX_QUERY_LEN).join("").trimEnd();
  return out === "" ? null : out;
}

// ============================================================================ 색인 · 점수
export const CHOSUNG_SCORE = { exact: 42, prefix: 34, word: 16 } as const;
export const SEARCH_TIER = { exact: 10, comboItem: 8, comboGame: 7, title: 6, alias: 4, partial: 3, desc: 2 } as const;

export interface ChosungMatch {
  stage: 1 | 2 | 3;
  score: number;
  match: "chosung_exact" | "chosung_prefix" | "chosung_word";
}

export interface EntryScore {
  score: number;
  match: SearchMatch;
  chosung_stage: 1 | 2 | 3 | null;
}

export interface PreparedEntry {
  entry: SearchIndexEntry;
  title: string;
  keys: string;
  sub: string;
  titleSquish: string;
  keysSquish: string;
  subSquish: string;
  titleWords: Set<string>;
  keyWords: Set<string>;
  initials: string;
  wordInitials: string[];
  words: string[];
}

function prepare(entry: SearchIndexEntry): PreparedEntry {
  const title = normalize(entry.title);
  const keys = normalize(entry.keys);
  const sub = normalize(entry.sub);
  const combined = `${title} ${keys}`;
  const words = `${title} ${keys} ${sub}`
    .split(" ")
    .filter((w) => w.length > 1);
  return {
    entry,
    title,
    keys,
    sub,
    titleSquish: title.replace(/ /g, ""),
    keysSquish: combined.replace(/ /g, ""),
    subSquish: sub.replace(/ /g, ""),
    titleWords: wordSet(title),
    keyWords: wordSet(combined),
    initials: initials(title),
    wordInitials: combined
      .split(" ")
      .filter(Boolean)
      .map((word) => initials(word)),
    words,
  };
}

function wordInitialExact(list: readonly string[], qs: string): boolean {
  for (const item of list) {
    if (item && item === qs) return true;
  }
  return false;
}

/**
 * 한글 초성 3단계 판정 — 질의가 초성(ㄱ~ㅎ)만일 때만.
 *   1단계 정확 · 2단계 접두 · 3단계 단어 통째 일치. 해당 없으면 null.
 */
export function matchChosung(prepared: PreparedEntry, query: string): ChosungMatch | null {
  const qs = normalize(query).replace(/ /g, "");
  if (!qs || !JAMO_ONLY.test(qs)) return null;
  if (prepared.initials === qs) {
    return { stage: 1, score: CHOSUNG_SCORE.exact, match: "chosung_exact" };
  }
  if (prepared.initials.indexOf(qs) === 0) {
    return { stage: 2, score: CHOSUNG_SCORE.prefix, match: "chosung_prefix" };
  }
  if (wordInitialExact(prepared.wordInitials, qs)) {
    return { stage: 3, score: CHOSUNG_SCORE.word, match: "chosung_word" };
  }
  return null;
}

function fuzzyHit(prepared: PreparedEntry, token: string): boolean {
  const limit = typoLimit(token);
  if (!limit) return false;
  for (const word of prepared.words) {
    if (Math.abs(word.length - token.length) > limit) continue;
    if (levenshtein(word, token, limit) <= limit) return true;
  }
  return false;
}

function tokenPlace(prepared: PreparedEntry, token: string): "title" | "alias" | "partial" | "desc" | "" {
  const squished = token.replace(/ /g, "");
  if (prepared.titleWords.has(squished) || prepared.titleSquish === squished) return "title";
  if (prepared.keyWords.has(token) || prepared.keyWords.has(squished)) return "alias";
  if (prepared.titleSquish.indexOf(squished) !== -1) return "partial";
  if (prepared.keysSquish.indexOf(squished) !== -1) return "desc";
  if (prepared.subSquish.indexOf(squished) !== -1) return "desc";
  return "";
}

/** 항목 1개 점수 — 맞지 않으면 null. 초성 질의는 초성 3단계 점수만 사용한다. */
export function scorePreparedEntry(prepared: PreparedEntry, query: string): EntryScore | null {
  const q = normalize(query);
  const qs = q.replace(/ /g, "");
  if (!qs) return null;

  if (JAMO_ONLY.test(qs)) {
    const cho = matchChosung(prepared, q);
    if (!cho) return null;
    return { score: cho.score, match: cho.match, chosung_stage: cho.stage };
  }

  const tokens = q.split(" ").filter(Boolean);
  if (tokens.length === 0) tokens.push(qs);

  const places: string[] = [];
  let exactTitle = 0;
  let titleHit = 0;
  let aliasHit = 0;
  let partialHit = 0;
  let fuzzy = false;

  for (const token of tokens) {
    let place = tokenPlace(prepared, token);
    if (!place) {
      if (!fuzzyHit(prepared, token)) return null;
      place = "desc";
      fuzzy = true;
    }
    places.push(place);
    if (place === "title") {
      titleHit += 1;
      if (prepared.titleWords.has(token.replace(/ /g, ""))) exactTitle += 1;
    } else if (place === "alias") {
      aliasHit += 1;
    } else if (place === "partial") {
      partialHit += 1;
    }
  }

  let laterTitle = false;
  let laterAlias = false;
  for (let j = 1; j < places.length; j += 1) {
    if (places[j] === "title") laterTitle = true;
    if (places[j] === "alias") laterAlias = true;
  }

  let tier: number;
  let match: SearchMatch;
  if (!fuzzy && qs === prepared.titleSquish) {
    tier = SEARCH_TIER.exact;
    match = "exact";
  } else if (!fuzzy && tokens.length > 1 && laterTitle && places[0] === "alias") {
    tier = SEARCH_TIER.comboItem;
    match = "combo_item";
  } else if (!fuzzy && tokens.length > 1 && places[0] === "title" && laterAlias) {
    tier = SEARCH_TIER.comboGame;
    match = "combo_game";
  } else if (!fuzzy && titleHit > 0) {
    tier = SEARCH_TIER.title;
    match = "title";
  } else if (!fuzzy && aliasHit > 0) {
    tier = SEARCH_TIER.alias;
    match = "alias";
  } else if (!fuzzy && partialHit > 0) {
    tier = SEARCH_TIER.partial;
    match = "partial";
  } else {
    tier = SEARCH_TIER.desc;
    match = "desc";
  }

  // 같은 등급 안에서는 제목이 짧고 정확할수록 위로 (search.js 와 같은 보너스 규칙).
  const bonus = exactTitle * 500 - Math.min(prepared.titleSquish.length, 60);
  return { score: tier * 10000 + bonus, match, chosung_stage: null };
}

/** 항목 1개 점수(공개) — 맞지 않으면 null. */
export function scoreEntry(entry: SearchIndexEntry, query: string): EntryScore | null {
  return scorePreparedEntry(prepare(entry), query);
}

/**
 * published 행 → 검색 색인. (방어: status !== "published" 는 절대 넣지 않는다.)
 *   · 실버 팰리스 mission: href="/silver-palace/missions/{slug}"
 *   · ANANTA mission:      href="/ananta/missions/{slug}"
 */
export function buildSearchIndex(
  rows: readonly (MissionRow | AnantaMissionRow)[],
  kind: SearchKind = "mission",
): SearchIndexEntry[] {
  const out: SearchIndexEntry[] = [];
  for (const row of rows) {
    if (row.status !== "published") continue;
    const slug = typeof row.slug === "string" ? row.slug : "";
    if (!slug) continue;
    const aliases = Array.isArray(row.aliases) ? row.aliases.join(" ") : "";
    const sub = [row.next_action, row.location_or_requirement, row.category]
      .filter((v): v is string => typeof v === "string" && v !== "")
      .join(" ");
    out.push({
      id: `${kind}:${slug}`,
      kind,
      slug,
      title: typeof row.title === "string" ? row.title : "",
      keys: aliases,
      sub,
      href: kind === "ananta-mission" ? `/ananta/missions/${slug}` : `/silver-palace/missions/${slug}`,
      verified_at: typeof row.verified_at === "string" ? row.verified_at : undefined,
    });
  }
  return out;
}

export interface SearchOptions {
  limit?: number;
}

export const MAX_SEARCH_RESULTS = 20;

/**
 * 검색 실행 + 로그용 페이로드 계산.
 *   · query_norm = sanitizeQuery(raw) — PII·빈 값이면 null
 *   · zero_result_query = 결과 0건이고 PII 가 아니라 안전한 검색어일 때만 값, 아니면 null
 */
export function searchEvents(
  index: readonly SearchIndexEntry[],
  rawQuery: unknown,
  options: SearchOptions = {},
): SearchOutcome {
  const raw = rawQuery === null || rawQuery === undefined ? "" : String(rawQuery);
  const query = normalizeTerm(raw) ?? "";
  const queryNorm = sanitizeQuery(raw);
  const piiBlocked = raw.trim() !== "" && queryNorm === null;
  const limit = Math.max(1, Math.min(options.limit ?? 10, MAX_SEARCH_RESULTS));

  if (queryNorm === null) {
    return {
      query,
      query_norm: null,
      pii_blocked: piiBlocked,
      zero_result_query: null,
      results: [],
      total: 0,
    };
  }

  const prepared = index.map((entry) => prepare(entry));
  const scored: Array<{ hit: SearchHit; order: number }> = [];
  prepared.forEach((item, order) => {
    const scoredEntry = scorePreparedEntry(item, queryNorm);
    if (!scoredEntry) return;
    scored.push({
      order,
      hit: {
        id: item.entry.id,
        kind: item.entry.kind,
        slug: item.entry.slug,
        title: item.entry.title,
        subtitle: item.entry.sub.slice(0, 120),
        href: item.entry.href,
        score: scoredEntry.score,
        match: scoredEntry.match,
        chosung_stage: scoredEntry.chosung_stage,
      },
    });
  });
  scored.sort((a, b) => (b.hit.score !== a.hit.score ? b.hit.score - a.hit.score : a.order - b.order));
  const results = scored.slice(0, limit).map((s) => s.hit);
  return {
    query,
    query_norm: queryNorm,
    pii_blocked: false,
    zero_result_query: results.length === 0 ? queryNorm : null,
    results,
    total: scored.length,
  };
}
