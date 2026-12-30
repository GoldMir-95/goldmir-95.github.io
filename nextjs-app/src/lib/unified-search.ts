/**
 * 175-A 멀티 게임 통합 초성 검색 엔진 — 서버/클라이언트 공용.
 *
 * 순수 함수(buildUnifiedIndex · searchUnifiedIndex · unifiedDatasetsToItems · parseUnifiedQuery)는
 * 브라우저·Node 어디서나 동작한다. 파일 로더(loadUnifiedDatasets · getUnifiedSearchIndex)만
 * `node:fs/promises` 를 **동적 import** 로 불러 서버 런타임에서만 쓴다(클라이언트 번들에 fs 없음).
 *
 * 다루는 데이터(data/** 실제 파일만 · 없는 파일은 정직하게 빈 배열 + sources 상태 "missing")
 *   · silver-palace 미션   data/game-data/silver-palace/missions.json      rows[] (status=published)
 *   · silver-palace 캐릭터 data/game-data/silver-palace/characters.json    roster[] (+ attributes.json 속성명)
 *   · LoL 챔피언          data/lol/solo-snapshot.json                    champions[]
 *   · LoL 듀오            data/lol/duo-synergy.json                    duos[]   (기준 source 에 없으면 [])
 *   · TFT 메타 덱         data/tft/meta.json                            decks[]
 *   · TFT 아이템          data/tft/items.json                            components[](재료 8) · items[](완성템 36) — 212-A
 *   · ARC Raiders 82항목  data/games/arc-raiders/loadout-compare-v2.json  weapons 26 · catalogs.shields 3 · augments 10 · parts 10 · arc_enemies 26 · maps 7 — 218-A
 *   · 메이플 보스·직업     data/maplestory/maple-data.json              bosses 56 · jobs 15 (허브 #maple-data 추출) — 232-A
 *   · 쿠폰                data/generated/home-alerts-banner.json         sections.coupons_*
 *   · 도구 15종           data/tool-pages.json                          tools[] (status=published)
 *
 * 랭킹 3단계 (앞 단계가 이기면 뒤 단계는 보지 않는다)
 *   1단계 exact            제목/별칭의 정규화 문자열(띄어쓰기·구두점 무시)과 정확히 같음
 *   2단계 prefix/chosung   접두 일치 · 초성(ㄱ~ㅎ) 정확/접두/단어 일치 · 토큰별 접두·초성 혼합
 *   3단계 partial          제목/별칭/부제/토큰 어딘가에 부분 문자열로 포함
 *   · 한글 초성 규칙은 149-A `search.ts`(104-A 초성) 를 그대로 재사용한다(CHO · JAMO_ONLY · initials · normalize).
 *   · 같은 단계 안에서는 점수 → 짧은 제목 → id 순으로 결정론 정렬한다.
 *
 * PII
 *   · 검색어는 normalizeTerm → 80자 상한 → containsPii(12패턴) 검사 후에만 쓴다. PII 면 { ok:false, error:"pii_not_allowed" }.
 *   · 이 모듈은 검색어를 저장·로깅하지 않는다(반환 객체에만 정규화 검색어를 담는다).
 */
import { containsPii, initials, JAMO_ONLY, normalize, normalizeTerm } from "./search";

export const UNIFIED_SEARCH_SCHEMA_VERSION = 1;
export const UNIFIED_MAX_QUERY_LEN = 80;
export const UNIFIED_DEFAULT_LIMIT = 20;
export const UNIFIED_MAX_LIMIT = 50;

// ============================================================================ 게임 · 타입
/** 아이템의 주 게임 버킷 7종. */
export const UNIFIED_GAMES = ["lol", "tft", "silver-palace", "arc-raiders", "maplestory", "codes", "tools"] as const;
export type UnifiedGame = (typeof UNIFIED_GAMES)[number];

export const UNIFIED_TYPES = [
  "champion",
  "duo",
  "deck",
  "item",
  "mission",
  "character",
  "coupon",
  "tool",
  "arc",
  "maple",
] as const;
export type UnifiedType = (typeof UNIFIED_TYPES)[number];

/** `?game=` 필터 허용값 — 주 게임 버킷 5종 + 도구/쿠폰의 하위 허브 slug. */
export const UNIFIED_GAME_FILTERS = [
  "lol",
  "tft",
  "silver-palace",
  "codes",
  "tools",
  "genshin",
  "starrail",
  "wuwa",
  "pokemon",
  "maplestory",
  "arc-raiders",
  "sts2",
] as const;

export const UNIFIED_GAME_LABELS: Record<UnifiedGame, string> = {
  lol: "리그 오브 레전드",
  tft: "전략적 팀 전투",
  "silver-palace": "실버 팰리스",
  "arc-raiders": "ARC 레이더스",
  maplestory: "메이플스토리",
  codes: "쿠폰",
  tools: "도구",
};

export const UNIFIED_TYPE_LABELS: Record<UnifiedType, string> = {
  champion: "LoL 챔피언",
  duo: "LoL 듀오",
  deck: "TFT 메타 덱",
  item: "TFT 아이템",
  mission: "실버 팰리스 임무",
  character: "실버 팰리스 캐릭터",
  coupon: "쿠폰",
  tool: "도구",
  arc: "ARC 레이더스",
  maple: "메이플스토리",
};

export function isUnifiedGameFilter(value: unknown): value is string {
  return typeof value === "string" && (UNIFIED_GAME_FILTERS as readonly string[]).includes(value);
}

// ============================================================================ 타입
export type UnifiedMetaValue = string | number | boolean | null;

export interface UnifiedItem {
  /** 결정론적 고유 ID — 예: "lol:champion:Ashe" · "tft:deck:ashe" · "silver-palace:mission:<slug>". */
  id: string;
  game: UnifiedGame;
  type: UnifiedType;
  title: string;
  subtitle: string;
  /** 별칭·약어·영문명·키워드 — 같은 3단계 랭킹으로 함께 검색한다. */
  aliases: string[];
  /** 사이트 내부 경로(딥링크 포함 가능). */
  href: string;
  /** 도구·쿠폰의 하위 허브 slug(예: genshin · tft). `?game=` 필터가 함께 본다. */
  hub?: string;
  meta?: Record<string, UnifiedMetaValue>;
}

export type UnifiedMatchKind =
  | "exact"
  | "prefix"
  | "chosung_exact"
  | "chosung_prefix"
  | "chosung_word"
  | "partial";

export type UnifiedRankStage = 1 | 2 | 3;

export interface UnifiedMatchOutcome {
  stage: UnifiedRankStage;
  match: UnifiedMatchKind;
  field: "title" | "alias" | "subtitle";
  subscore: number;
  pos: number;
}

export interface UnifiedSearchHit {
  id: string;
  game: UnifiedGame;
  type: UnifiedType;
  title: string;
  subtitle: string;
  href: string;
  hub?: string;
  score: number;
  stage: UnifiedRankStage;
  match: UnifiedMatchKind;
  matched_field: "title" | "alias" | "subtitle";
  meta?: Record<string, UnifiedMetaValue>;
}

export interface UnifiedSearchGroup {
  game: UnifiedGame;
  count: number;
}

export type UnifiedQueryError = "missing_query" | "query_too_long" | "pii_not_allowed";

export interface ParsedUnifiedQuery {
  ok: true;
  /** 정규화 표시용 검색어(소문자·NFKC·공백 1칸). */
  query: string;
  /** 띄어쓰기·구두점까지 지운 비교용 문자열. */
  squished: string;
  isJamoOnly: boolean;
  tokens: string[];
}

export type UnifiedQueryParse = ParsedUnifiedQuery | { ok: false; error: UnifiedQueryError };

export interface UnifiedSearchResult {
  schema_version: 1;
  /** 검색어가 거부됐으면 오류 코드, 아니면 null. */
  blocked: UnifiedQueryError | null;
  query: string;
  query_squished: string;
  game: string | null;
  /** 필터 적용 후 매칭된 전체 수(limit 전). */
  total: number;
  count: number;
  took_ms: number;
  results: UnifiedSearchHit[];
  /** limit 전 매칭 수를 게임 버킷별로 센 값(UNIFIED_GAMES 순). */
  groups: UnifiedSearchGroup[];
}

// ============================================================================ 정규화 · 초성
/** 글자·숫자(한글 음절·호환 자모 포함)만 남기고 공백·구두점·기호를 모두 지운 비교용 문자열. */
const NON_WORD = /[^\p{L}\p{N}]+/gu;
function compact(value: unknown): string {
  return normalize(value).replace(NON_WORD, "");
}
function wordList(text: string): string[] {
  return normalize(text)
    .split(" ")
    .map((w) => w.replace(NON_WORD, ""))
    .filter(Boolean);
}

/** 검색어 정규화 — 제어문자 정리 → 80자 상한 → PII 차단 → 소문자·NFKC·공백 1칸. */
export function parseUnifiedQuery(raw: unknown): UnifiedQueryParse {
  if (typeof raw !== "string") return { ok: false, error: "missing_query" };
  const term = normalizeTerm(raw);
  if (term === null) return { ok: false, error: "missing_query" };
  if (Array.from(term).length > UNIFIED_MAX_QUERY_LEN) return { ok: false, error: "query_too_long" };
  if (containsPii(term)) return { ok: false, error: "pii_not_allowed" };
  const query = normalize(term);
  if (query === "") return { ok: false, error: "missing_query" };
  const squished = compact(term);
  if (squished === "") return { ok: false, error: "missing_query" };
  const tokens = wordList(term);
  if (tokens.length === 0) return { ok: false, error: "missing_query" };
  return { ok: true, query, squished, isJamoOnly: JAMO_ONLY.test(squished), tokens };
}

function safeText(value: unknown): string {
  return typeof value === "string" ? value : value === null || value === undefined ? "" : String(value);
}

// ============================================================================ 색인 준비
export interface PreparedUnifiedItem {
  item: UnifiedItem;
  titleSquish: string;
  titleInitials: string;
  titleWords: string[];
  titleWordInitials: string[];
  aliasSquishes: string[];
  aliasInitials: string[];
  aliasWords: string[];
  aliasWordInitials: string[];
  subSquish: string;
  titleLength: number;
}

export interface UnifiedIndex {
  schema_version: 1;
  item_count: number;
  prepared: PreparedUnifiedItem[];
}

function prepareItem(item: UnifiedItem): PreparedUnifiedItem {
  const titleSquish = compact(item.title);
  const titleWords = wordList(item.title);
  const aliasSquishes: string[] = [];
  const aliasInitials: string[] = [];
  const aliasWords: string[] = [];
  const aliasWordInitials: string[] = [];
  for (const rawAlias of item.aliases) {
    const alias = safeText(rawAlias).trim();
    if (!alias) continue;
    const aSquish = compact(alias);
    if (!aSquish) continue;
    aliasSquishes.push(aSquish);
    aliasInitials.push(initials(aSquish));
    for (const word of wordList(alias)) {
      aliasWords.push(word);
      aliasWordInitials.push(initials(word));
    }
  }
  return {
    item,
    titleSquish,
    titleInitials: initials(titleSquish),
    titleWords,
    titleWordInitials: titleWords.map((w) => initials(w)),
    aliasSquishes,
    aliasInitials,
    aliasWords,
    aliasWordInitials,
    subSquish: compact(item.subtitle),
    titleLength: titleSquish.length,
  };
}

export function buildUnifiedIndex(items: readonly UnifiedItem[]): UnifiedIndex {
  const seen = new Set<string>();
  const prepared: PreparedUnifiedItem[] = [];
  for (const item of items) {
    if (!item || typeof item.id !== "string" || !item.id || typeof item.title !== "string" || !item.title) continue;
    if (seen.has(item.id)) continue;
    seen.add(item.id);
    prepared.push(prepareItem(item));
  }
  return { schema_version: 1, item_count: prepared.length, prepared };
}

// ============================================================================ 매칭 · 랭킹
function firstIndexContaining(list: readonly string[], needle: string): { index: number; pos: number } | null {
  for (let i = 0; i < list.length; i += 1) {
    const pos = list[i].indexOf(needle);
    if (pos !== -1) return { index: i, pos };
  }
  return null;
}

function tokenPrefixHit(token: string, words: readonly string[], wordInits: readonly string[]): boolean {
  if (JAMO_ONLY.test(token)) {
    for (const w of wordInits) {
      if (w && (w === token || w.startsWith(token))) return true;
    }
    return false;
  }
  for (const w of words) {
    if (w && (w === token || w.startsWith(token))) return true;
  }
  return false;
}

/**
 * 항목 1개 판정 — 맞지 않으면 null.
 * 1단계 exact → 2단계 prefix/chosung → 3단계 partial 순으로 첫 성공을 반환한다.
 */
export function matchPreparedItem(p: PreparedUnifiedItem, q: ParsedUnifiedQuery): UnifiedMatchOutcome | null {
  const qs = q.squished;
  if (!qs) return null;

  // 1단계 — 정확 일치(띄어쓰기·구두점 무시)
  if (p.titleSquish === qs) return { stage: 1, match: "exact", field: "title", subscore: 100, pos: 0 };
  if (p.aliasSquishes.indexOf(qs) !== -1) return { stage: 1, match: "exact", field: "alias", subscore: 92, pos: 0 };

  // 2단계 — 접두 / 초성 일치
  if (q.isJamoOnly) {
    if (p.titleInitials === qs) return { stage: 2, match: "chosung_exact", field: "title", subscore: 84, pos: 0 };
    if (p.aliasInitials.indexOf(qs) !== -1) return { stage: 2, match: "chosung_exact", field: "alias", subscore: 80, pos: 0 };
    if (p.titleInitials.startsWith(qs)) return { stage: 2, match: "chosung_prefix", field: "title", subscore: 74, pos: 0 };
    if (p.aliasInitials.some((v) => v.startsWith(qs))) {
      return { stage: 2, match: "chosung_prefix", field: "alias", subscore: 70, pos: 0 };
    }
    if (p.titleWordInitials.indexOf(qs) !== -1) return { stage: 2, match: "chosung_word", field: "title", subscore: 64, pos: 0 };
    if (p.aliasWordInitials.indexOf(qs) !== -1) return { stage: 2, match: "chosung_word", field: "alias", subscore: 60, pos: 0 };
  } else {
    if (p.titleSquish.startsWith(qs)) return { stage: 2, match: "prefix", field: "title", subscore: 78, pos: 0 };
    if (p.aliasSquishes.some((v) => v.startsWith(qs))) {
      return { stage: 2, match: "prefix", field: "alias", subscore: 72, pos: 0 };
    }
    if (p.subSquish.startsWith(qs)) return { stage: 2, match: "prefix", field: "subtitle", subscore: 58, pos: 0 };
    if (q.tokens.length > 1) {
      const allWords = p.titleWords.concat(p.aliasWords);
      const allWordInits = p.titleWordInitials.concat(p.aliasWordInitials);
      if (q.tokens.every((tok) => tokenPrefixHit(tok, allWords, allWordInits))) {
        const inTitle = q.tokens.every((tok) => tokenPrefixHit(tok, p.titleWords, p.titleWordInitials));
        return { stage: 2, match: "prefix", field: inTitle ? "title" : "alias", subscore: 66, pos: 0 };
      }
    }
  }

  // 3단계 — 부분 일치
  //   · 초성 질의의 부분 일치는 **단어 하나의 초성 안**에서만 인정한다(104-A: 제목·별칭을 이어 붙인 초성 부분 일치 금지).
  if (q.isJamoOnly) {
    const tiWord = firstIndexContaining(p.titleWordInitials, qs);
    if (tiWord !== null) return { stage: 3, match: "partial", field: "title", subscore: 46, pos: tiWord.pos };
    const aiWord = firstIndexContaining(p.aliasWordInitials, qs);
    if (aiWord !== null) return { stage: 3, match: "partial", field: "alias", subscore: 40, pos: aiWord.pos };
  } else {
    const ti = p.titleSquish.indexOf(qs);
    if (ti !== -1) return { stage: 3, match: "partial", field: "title", subscore: 48, pos: ti };
    const ai = firstIndexContaining(p.aliasSquishes, qs);
    if (ai !== null) return { stage: 3, match: "partial", field: "alias", subscore: 42, pos: ai.pos };
    const si = p.subSquish.indexOf(qs);
    if (si !== -1) return { stage: 3, match: "partial", field: "subtitle", subscore: 34, pos: si };
  }

  // 토큰별 부분 일치(띄어쓰기·순서가 달라도 모든 토큰이 어딘가에 있으면)
  if (q.tokens.length > 1) {
    const haystack = [p.titleSquish, ...p.aliasSquishes, p.subSquish].join(" ");
    if (q.tokens.every((tok) => haystack.indexOf(tok) !== -1)) {
      return { stage: 3, match: "partial", field: "title", subscore: 28, pos: 0 };
    }
  }
  return null;
}

export function itemMatchesGame(item: UnifiedItem, game: string | null | undefined): boolean {
  if (!game || game === "all") return true;
  return item.game === game || item.hub === game;
}

function nowMs(): number {
  if (typeof performance !== "undefined" && typeof performance.now === "function") return performance.now();
  return Date.now();
}

function roundMs(value: number): number {
  return Math.round(value * 100) / 100;
}

export interface SearchUnifiedOptions {
  game?: string | null;
  limit?: number;
}

function emptyResult(parsed: UnifiedQueryParse, game: string | null, blocked: UnifiedQueryError | null, took: number): UnifiedSearchResult {
  return {
    schema_version: 1,
    blocked,
    query: parsed.ok ? parsed.query : "",
    query_squished: parsed.ok ? parsed.squished : "",
    game,
    total: 0,
    count: 0,
    took_ms: roundMs(took),
    results: [],
    groups: [],
  };
}

/** 통합 검색 실행 — 결정론 정렬(점수 desc → 짧은 제목 → id asc). */
export function searchUnifiedIndex(
  index: UnifiedIndex,
  rawQuery: unknown,
  options: SearchUnifiedOptions = {},
): UnifiedSearchResult {
  const started = nowMs();
  const rawGame = typeof options.game === "string" ? options.game.trim().toLowerCase() : "";
  const game = rawGame && rawGame !== "all" ? rawGame : null;
  const parsed = parseUnifiedQuery(rawQuery);
  if (!parsed.ok) return emptyResult(parsed, game, parsed.error, nowMs() - started);

  const scored: Array<{ p: PreparedUnifiedItem; m: UnifiedMatchOutcome; score: number }> = [];
  const counts = new Map<UnifiedGame, number>();
  for (const p of index.prepared) {
    if (!itemMatchesGame(p.item, game)) continue;
    const m = matchPreparedItem(p, parsed);
    if (!m) continue;
    const bonus =
      Math.max(0, 60 - Math.min(p.titleLength, 60)) + (m.field === "title" ? 5 : 0) - Math.min(m.pos, 30);
    // stage 1(exact) 이 가장 높고 stage 3(partial) 이 가장 낮다 — (4 - stage) 가중치.
    const score = (4 - m.stage) * 100000 + m.subscore * 100 + bonus;
    scored.push({ p, m, score });
    counts.set(p.item.game, (counts.get(p.item.game) ?? 0) + 1);
  }
  scored.sort((a, b) => {
    if (b.score !== a.score) return b.score - a.score;
    if (a.p.titleLength !== b.p.titleLength) return a.p.titleLength - b.p.titleLength;
    return a.p.item.id < b.p.item.id ? -1 : a.p.item.id > b.p.item.id ? 1 : 0;
  });

  const requestedLimit = typeof options.limit === "number" && Number.isFinite(options.limit) ? Math.floor(options.limit) : UNIFIED_DEFAULT_LIMIT;
  const limit = Math.max(1, Math.min(requestedLimit, UNIFIED_MAX_LIMIT));
  const results: UnifiedSearchHit[] = scored.slice(0, limit).map(({ p, m, score }) => {
    const hit: UnifiedSearchHit = {
      id: p.item.id,
      game: p.item.game,
      type: p.item.type,
      title: p.item.title,
      subtitle: p.item.subtitle,
      href: p.item.href,
      score,
      stage: m.stage,
      match: m.match,
      matched_field: m.field,
    };
    if (p.item.hub) hit.hub = p.item.hub;
    if (p.item.meta) hit.meta = p.item.meta;
    return hit;
  });

  const groups: UnifiedSearchGroup[] = [];
  for (const g of UNIFIED_GAMES) {
    const count = counts.get(g) ?? 0;
    if (count > 0) groups.push({ game: g, count });
  }

  return {
    schema_version: 1,
    blocked: null,
    query: parsed.query,
    query_squished: parsed.squished,
    game,
    total: scored.length,
    count: results.length,
    took_ms: roundMs(nowMs() - started),
    results,
    groups,
  };
}

/** 편의: 아이템 배열에서 색인을 만들고 바로 검색. */
export function searchUnifiedItems(
  items: readonly UnifiedItem[],
  rawQuery: unknown,
  options: SearchUnifiedOptions = {},
): UnifiedSearchResult {
  return searchUnifiedIndex(buildUnifiedIndex(items), rawQuery, options);
}

// ============================================================================ 데이터셋 → 아이템
export interface UnifiedDatasets {
  /** data/game-data/silver-palace/missions.json → rows[] */
  silverPalaceMissions: Record<string, unknown>[];
  /** data/game-data/silver-palace/characters.json → roster[] */
  silverPalaceCharacters: Record<string, unknown>[];
  /** characters.json → aka{id: 설명} */
  silverPalaceCharacterAka: Record<string, unknown> | null;
  /** data/game-data/silver-palace/attributes.json → info{attr:{ko}} */
  silverPalaceAttributes: Record<string, unknown> | null;
  /** data/lol/solo-snapshot.json → champions[] */
  lolChampions: Record<string, unknown>[];
  lolChampionsPatch: string | null;
  /** data/lol/duo-synergy.json → duos[] (파일이 없으면 빈 배열) */
  lolDuos: Record<string, unknown>[];
  /** data/tft/meta.json → decks[] */
  tftDecks: Record<string, unknown>[];
  tftDecksPatch: string | null;
  /** data/tft/items.json → components[](재료 8종) */
  tftItemComponents: Record<string, unknown>[];
  /** data/tft/items.json → items[](완성템 36종) */
  tftItems: Record<string, unknown>[];
  tftItemsPatch: string | null;
  /** data/generated/home-alerts-banner.json → sections.coupons_* (실제 수록분만) */
  coupons: Record<string, unknown>[];
  couponsActiveTotal: number | null;
  /** data/tool-pages.json → tools[] */
  tools: Record<string, unknown>[];
  /** data/games/arc-raiders/loadout-compare-v2.json → weapons[] (26) */
  arcRaidersWeapons: Record<string, unknown>[];
  /** 같은 파일 catalogs.shields[] (3) */
  arcRaidersShields: Record<string, unknown>[];
  /** 같은 파일 catalogs.augments[] (10) */
  arcRaidersAugments: Record<string, unknown>[];
  /** 같은 파일 catalogs.parts[] (10) */
  arcRaidersParts: Record<string, unknown>[];
  /** 같은 파일 arc_enemies[] (26) */
  arcRaidersEnemies: Record<string, unknown>[];
  /** 같은 파일 maps[] (7) */
  arcRaidersMaps: Record<string, unknown>[];
  /** 같은 파일 ko_audit.resolved[] — maps[].ko 구 한글명(from) 별칭 */
  arcRaidersResolvedMaps: Record<string, unknown>[];
  arcRaidersPatch: string | null;
  /** data/maplestory/maple-data.json → bosses[] (56행 · 허브 #maple-data 추출) — 232-A */
  maplestoryBosses: Record<string, unknown>[];
  /** 같은 파일 jobs[] (15직업) */
  maplestoryJobs: Record<string, unknown>[];
  maplestoryPatch: string | null;
}

export const UNIFIED_DATA_FILES = {
  silverPalaceMissions: "game-data/silver-palace/missions.json",
  silverPalaceCharacters: "game-data/silver-palace/characters.json",
  silverPalaceAttributes: "game-data/silver-palace/attributes.json",
  lolChampions: "lol/solo-snapshot.json",
  lolDuos: "lol/duo-synergy.json",
  tftDecks: "tft/meta.json",
  tftItems: "tft/items.json",
  coupons: "generated/home-alerts-banner.json",
  tools: "tool-pages.json",
  arcRaiders: "games/arc-raiders/loadout-compare-v2.json",
  maplestory: "maplestory/maple-data.json",
} as const;

export type UnifiedSourceKey =
  | "silver-palace-missions"
  | "silver-palace-characters"
  | "silver-palace-attributes"
  | "lol-champions"
  | "lol-duos"
  | "tft-decks"
  | "tft-items"
  | "coupons"
  | "tools"
  | "arc-raiders"
  | "maplestory";

export interface UnifiedSourceStatus {
  key: UnifiedSourceKey;
  /** 저장소 기준 상대 경로 — 예: "data/lol/duo-synergy.json" */
  file: string;
  status: "ok" | "missing" | "invalid";
  count: number;
  note?: string;
}

/** 로더가 돌려주는 원본 데이터 + 각 출처의 정직한 상태. */
export interface UnifiedLoadedDatasets {
  datasets: UnifiedDatasets;
  sources: UnifiedSourceStatus[];
  data_dir: string | null;
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function asString(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function asNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function asStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const out: string[] = [];
  for (const v of value) {
    const s = asString(v);
    if (s) out.push(s);
  }
  return out;
}

function asRecordArray(value: unknown): Record<string, unknown>[] {
  if (!Array.isArray(value)) return [];
  const out: Record<string, unknown>[] = [];
  for (const v of value) {
    const r = asRecord(v);
    if (r) out.push(r);
  }
  return out;
}

function clip(text: string, max = 120): string {
  const chars = Array.from(text);
  return chars.length <= max ? text : `${chars.slice(0, max - 1).join("")}…`;
}

function joinParts(parts: Array<string | null | undefined>, sep = " · "): string {
  return parts.filter((v): v is string => typeof v === "string" && v.trim() !== "").join(sep);
}

/** 실버 팰리스 미션(published 만) → 통합 검색 아이템. */
export function buildSilverPalaceMissionItems(missions: readonly Record<string, unknown>[]): UnifiedItem[] {
  const items: UnifiedItem[] = [];
  for (const r of missions) {
    if (asString(r.status) !== "published") continue;
    const slug = asString(r.slug);
    const title = asString(r.title);
    if (!slug || !title) continue;
    const category = asString(r.category);
    const location = asString(r.location_or_requirement);
    const nextAction = asString(r.next_action);
    const verified = asString(r.verified_at);
    const subtitle = clip(joinParts([category, location]) || nextAction);
    const aliases = [...asStringArray(r.aliases), slug, nextAction].filter(Boolean);
    items.push({
      id: `silver-palace:mission:${slug}`,
      game: "silver-palace",
      type: "mission",
      title,
      subtitle,
      aliases,
      href: `/silver-palace/missions/${encodeURIComponent(slug)}`,
      hub: "silver-palace",
      meta: { category: category || null, verified_at: verified || null },
    });
  }
  return items;
}

/** 실버 팰리스 캐릭터 20명 → 통합 검색 아이템. */
export function buildSilverPalaceCharacterItems(
  roster: readonly Record<string, unknown>[],
  attributes: Readonly<Record<string, unknown>> | null = null,
  aka: Readonly<Record<string, unknown>> | null = null,
): UnifiedItem[] {
  const attrInfo = asRecord(attributes?.info);
  const items: UnifiedItem[] = [];
  for (const c of roster) {
    const id = asString(c.id);
    const name = asString(c.name);
    if (!id || !name) continue;
    const en = asString(c.en);
    const roleLabel = asString(c.roleLabel);
    const job = asString(c.job);
    const sub = asString(c.sub);
    const obtainLabel = asString(c.obtainLabel);
    const attrKey = asString(c.attr);
    const attrName = attrKey ? asString(asRecord(attrInfo?.[attrKey])?.ko) : "";
    const rarity = asNumber(c.rarity);
    const akaText = aka ? asString(aka[id]) : "";
    const subtitle = clip(joinParts([en, rarity !== null ? `${rarity}성` : "", attrName, roleLabel]));
    const aliases = [id, en, job, sub, attrName, roleLabel, obtainLabel, akaText].filter(Boolean);
    items.push({
      id: `silver-palace:character:${id}`,
      game: "silver-palace",
      type: "character",
      title: name,
      subtitle,
      aliases,
      href: "/silver-palace/#tab-roster",
      hub: "silver-palace",
      meta: {
        rarity: rarity,
        role: asString(c.role) || null,
        attr: attrKey || null,
        obtain: asString(c.obtain) || null,
      },
    });
  }
  return items;
}

/**
 * 228-A — 한국 게이머 줄임말 별칭(LoL 챔피언). 정식명(title·aliases)과 별개로 커뮤니티에서
 * 실제로 치는 짧은 이름만 둔다. 초성(예 ㅂㅊ → 블츠)은 buildUnifiedIndex 가 alias 에서
 * initials 로 자동 파생하므로 따로 적지 않는다.
 * · ARC 무기 '케틀'(weapon:kettle, 218-A 고정 1위)·카타(초성 ㅋㅌ → 218-A 상위 2)와 겹치는
 *   '케틀'(Caitlyn)·'카타'(Katarina), 정식명과 정규화가 같은 '리신'(Lee Sin)·'신짜오'·'탐켄치'는 뺐다.
 * · 여기 없는 챔피언은 기존 별칭(id·영문명·한글명·태그)만 그대로 쓴다.
 */
export const LOL_CHAMPION_KO_ALIASES: Readonly<Record<string, readonly string[]>> = {
  Aatrox: ["아트"],
  Akali: ["아칼"],
  Anivia: ["애니비"],
  Aphelios: ["아펠"],
  AurelionSol: ["아우솔"],
  Azir: ["아지"],
  Belveth: ["벨베"],
  Blitzcrank: ["블츠"],
  Briar: ["브리"],
  Cassiopeia: ["카시"],
  Chogath: ["초가"],
  Corki: ["코르"],
  Darius: ["다리"],
  Elise: ["엘리"],
  Ezreal: ["이즈"],
  Fiddlesticks: ["피들"],
  Fiora: ["피오"],
  Gangplank: ["갱플"],
  Graves: ["그브"],
  Hecarim: ["헤카"],
  Heimerdinger: ["하이머"],
  Illaoi: ["일라"],
  Irelia: ["이렐"],
  JarvanIV: ["자르반"],
  Kalista: ["칼리"],
  Kassadin: ["카사"],
  Khazix: ["카직"],
  Kindred: ["킨드"],
  KogMaw: ["코그"],
  KSante: ["크산"],
  Leblanc: ["르블"],
  Lissandra: ["리산"],
  Malphite: ["말파"],
  Malzahar: ["말자"],
  MasterYi: ["마이"],
  Milio: ["밀리"],
  MissFortune: ["미포"],
  Mordekaiser: ["모데"],
  Morgana: ["모르"],
  Naafiri: ["나피"],
  Nasus: ["나서"],
  Nautilus: ["노틸"],
  Nidalee: ["니달"],
  Olaf: ["올라"],
  Pantheon: ["판테"],
  Rammus: ["람머"],
  RekSai: ["렉사"],
  Renekton: ["레넥"],
  Samira: ["사미"],
  Sejuani: ["세주"],
  Seraphine: ["세라"],
  Skarner: ["스카"],
  Syndra: ["신드"],
  TahmKench: ["탐켄"],
  Taliyah: ["탈리"],
  Thresh: ["쓰레"],
  Tristana: ["트리스"],
  Trundle: ["트런"],
  Tryndamere: ["트린"],
  TwistedFate: ["트페"],
  Udyr: ["우디"],
  Urgot: ["우르"],
  Velkoz: ["벨코"],
  Viktor: ["빅토"],
  Vladimir: ["블라디"],
  Volibear: ["볼베"],
  Xerath: ["제라"],
};

/** LoL 챔피언 173명 → 통합 검색 아이템. */
export function buildLolChampionItems(
  champions: readonly Record<string, unknown>[],
  patch: string | null = null,
): UnifiedItem[] {
  const items: UnifiedItem[] = [];
  for (const c of champions) {
    const id = asString(c.id);
    const name = asString(c.name);
    if (!id || !name) continue;
    const titleEn = asString(c.title);
    const tags = asStringArray(c.tags);
    const subtitle = clip(joinParts([titleEn, tags.join(" / ")]));
    /* 228-A: 한국 게이머 줄임말 별칭(LOL_CHAMPION_KO_ALIASES)을 기존 별칭 뒤에 붙인다. */
    const koAliases = LOL_CHAMPION_KO_ALIASES[id] ?? [];
    const aliases = [id, id.toLowerCase(), titleEn, name, ...tags, ...koAliases].filter(Boolean);
    items.push({
      id: `lol:champion:${id}`,
      game: "lol",
      type: "champion",
      title: name,
      subtitle,
      aliases,
      href: `/lol/#tab-solo/champ=${encodeURIComponent(id)}`,
      hub: "lol",
      meta: { champion_id: id, tags: tags.join(", ") || null, patch: patch || null },
    });
  }
  return items;
}

const DUO_PAIR_TYPE_KO: Record<string, string> = {
  bot_duo: "원딜+서폿",
  jg_mid: "정글+미드",
  top_jg: "탑+정글",
};

const DUO_LANE_HASH: Record<string, string> = {
  bot_duo: "bottom",
  jg_mid: "jungle-mid",
  top_jg: "top-jungle",
};

/** LoL 듀오 시너지(data/lol/duo-synergy.json duos[]) → 통합 검색 아이템. 파일이 없으면 빈 배열. */
export function buildLolDuoItems(duos: readonly Record<string, unknown>[]): UnifiedItem[] {
  const items: UnifiedItem[] = [];
  for (const d of duos) {
    const id = asString(d.id);
    const a = asRecord(d.champ_a);
    const b = asRecord(d.champ_b);
    const aId = asString(a?.id);
    const bId = asString(b?.id);
    const aKo = asString(a?.ko) || aId;
    const bKo = asString(b?.ko) || bId;
    if (!id || !aKo || !bKo) continue;
    const pairType = asString(d.pair_type);
    const pairKo = DUO_PAIR_TYPE_KO[pairType] ?? pairType;
    const lane = DUO_LANE_HASH[pairType] ?? "bottom";
    const tier = d.tier === null || d.tier === undefined ? "" : String(d.tier);
    const winRate = asNumber(d.duo_win_rate);
    const synergy = asNumber(d.synergy_score);
    const games = asNumber(d.games);
    const patch = asString(d.patch);
    const subtitle = clip(
      joinParts([
        pairKo,
        tier ? `${tier}티어` : "",
        winRate !== null ? `승률 ${winRate}%` : "",
        synergy !== null ? `시너지 ${synergy > 0 ? "+" : ""}${synergy}%p` : "",
      ]),
    );
    const aliases = [
      aKo,
      bKo,
      aId,
      bId,
      `${aKo} ${bKo}`,
      `${bKo} ${aKo}`,
      ...asStringArray(d.combo_tags),
      asString(d.one_line_tip),
    ].filter(Boolean);
    items.push({
      id: `lol:duo:${id}`,
      game: "lol",
      type: "duo",
      title: `${aKo} + ${bKo}`,
      subtitle,
      aliases,
      href: `/lol/#tab-duo/lane=${lane}/pick=${encodeURIComponent(aId || aKo)}`,
      hub: "lol",
      meta: {
        pair_type: pairType || null,
        tier: tier || null,
        synergy_score: synergy,
        duo_win_rate: winRate,
        games: games,
        patch: patch || null,
      },
    });
  }
  return items;
}

/** TFT 메타 덱(data/tft/meta.json decks[]) → 통합 검색 아이템. */
export function buildTftDeckItems(
  decks: readonly Record<string, unknown>[],
  patch: string | null = null,
): UnifiedItem[] {
  const items: UnifiedItem[] = [];
  for (const d of decks) {
    const id = asString(d.id);
    const name = asString(d.name);
    if (!id || !name) continue;
    const tier = asString(d.tier);
    const tempo = asString(d.tempo);
    const carry = asString(d.carry);
    const traits = asStringArray(d.traits);
    const units = asRecordArray(d.units)
      .map((u) => asString(u.name))
      .filter(Boolean);
    const subtitle = clip(
      joinParts([tier ? `${tier}티어` : "", tempo, carry ? `캐리 ${carry}` : "", traits.slice(0, 3).join(" · ")]),
    );
    const aliases = [id, carry, ...traits, ...units].filter(Boolean);
    items.push({
      id: `tft:deck:${id}`,
      game: "tft",
      type: "deck",
      title: name,
      subtitle,
      aliases,
      href: `/tft/#deck-${encodeURIComponent(id)}`,
      hub: "tft",
      meta: { tier: tier || null, tempo: tempo || null, carry: carry || null, patch: patch || null },
    });
  }
  return items;
}

/** 별칭 목록 — 제목과 같은 값·빈 값은 뺀다. 초성-only 값(예 "ㅇㄴ" = 여눈)은 별칭 초성으로 직접 적중하도록 남긴다. */
function tftItemAliases(values: readonly unknown[], title: string): string[] {
  const out: string[] = [];
  const seen = new Set<string>();
  const titleKey = compact(title);
  for (const raw of values) {
    const text = safeText(raw).trim();
    if (!text) continue;
    const key = compact(text);
    if (!key || key === titleKey) continue;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(text);
  }
  return out;
}

/**
 * items.json `initials`(정식명·별칭 초성 후보) 중 jamo-only 값만 별칭으로 옮긴다.
 * 211-A 조회 규약(① search 정확 → ② name_initials → ③ initials)을 통합검색의 정확 일치로 그대로 반영한다.
 * 예: 여신의 눈물 "ㅇㄴ"(여눈 별칭 초성) · B.F. 대검 "ㄷㄱ"(대검) · 죽음의 검 "ㅈㅇㅇㄱ".
 */
function tftInitialAliases(node: Record<string, unknown>): string[] {
  const out: string[] = [];
  for (const raw of asStringArray(node.initials)) {
    const key = compact(raw);
    if (!key || !JAMO_ONLY.test(key)) continue;
    out.push(raw);
  }
  return out;
}

/**
 * 232-A — TFT 아이템 한국 게이머 약어 보충(완성템 id 기준).
 * data/tft/items.json 의 aliases·search 에 이미 있는 약어(구인수·인피·쇼진·워모그·가갑·죽검·태불망·보건·도장 …)는
 * 다시 적지 않고, items.json 에 없어 2단계 접두로만 잡히거나 빠져 있던 약어만 여기서 보충한다.
 * · 무한(무한의 대검) · 구인(구인수의 격노검) · 워모(워모그의 갑옷) · 레드(붉은 덩굴정령) · 데스캡(라바돈의 죽음모자)
 */
export const TFT_ITEM_KO_ALIASES: Readonly<Record<string, readonly string[]>> = {
  DA_InfinityEdge: ["무한"],
  DA_GuinsoosRageblade: ["구인"],
  DA_WarmogsArmor: ["워모"],
  DA_RedBuff: ["레드"],
  DA_RabadonsDeathcap: ["데스캡"],
};

/**
 * TFT 아이템(data/tft/items.json components[](8)·items[](36), 211-A SSOT) → 통합 검색 아이템.
 *   · 재료 8종  — href /tft/#tab-items/matrix (조합표에서 이 재료가 행·열로 보인다)
 *   · 완성템 36 — href /tft/#item-<hub_key> (허브 기존 딥링크 — 해당 조합을 계산기에 담아 연다)
 *   · 별칭은 items.json 의 aliases · search(정규화 키) · initials 중 초성 전용 값(ㅇㄴ·ㄷㄱ·ㅈㅇㅇㄱ 등)을 쓴다.
 *     초성은 엔진이 제목·별칭에서 계산하고, 여기에 초성 전용 별칭을 더해 짧은 약칭 초성이 제목 초성에 묻히지 않게 한다.
 */
export function buildTftItemSearchItems(
  components: readonly Record<string, unknown>[],
  items: readonly Record<string, unknown>[],
  patch: string | null = null,
): UnifiedItem[] {
  const out: UnifiedItem[] = [];
  const componentNames = new Map<string, string>();
  for (const c of components) {
    const key = asString(c.key);
    const name = asString(c.name);
    if (key && name) componentNames.set(key, name);
  }
  for (const c of components) {
    const id = asString(c.id);
    const name = asString(c.name);
    if (!id || !name) continue;
    const key = asString(c.key);
    const slug = asString(c.slug);
    const stat = asString(c.stat);
    const builds = asStringArray(c.builds);
    const subtitle = clip(joinParts([stat, builds.length ? `완성템 ${builds.length}종` : ""]));
    out.push({
      id: `tft:item:${id}`,
      game: "tft",
      type: "item",
      title: name,
      subtitle,
      aliases: tftItemAliases(
        [key, slug, id, ...asStringArray(c.aliases), ...asStringArray(c.search), ...tftInitialAliases(c), ...(TFT_ITEM_KO_ALIASES[id] ?? [])],
        name,
      ),
      href: "/tft/#tab-items/matrix",
      hub: "tft",
      meta: { tft_item_kind: "component", key: key || null, item_id: id, slug: slug || null, patch: patch || null },
    });
  }
  for (const it of items) {
    const id = asString(it.id);
    const name = asString(it.name);
    if (!id || !name) continue;
    const hubKey = asString(it.hub_key);
    const parts = asStringArray(it.components).map((k) => componentNames.get(k) ?? k);
    const decks = asStringArray(it.decks);
    const subtitle = clip(joinParts([parts.join(" + "), decks.length ? `메타 덱 ${decks.length}곳` : ""]));
    out.push({
      id: `tft:item:${id}`,
      game: "tft",
      type: "item",
      title: name,
      subtitle,
      aliases: tftItemAliases(
        [hubKey, id, ...asStringArray(it.aliases), ...asStringArray(it.search), ...tftInitialAliases(it), ...(TFT_ITEM_KO_ALIASES[id] ?? [])],
        name,
      ),
      href: hubKey ? `/tft/#item-${encodeURIComponent(hubKey)}` : "/tft/#tab-items/list",
      hub: "tft",
      meta: {
        tft_item_kind: "completed",
        item_id: id,
        hub_key: hubKey || null,
        components: parts.join(" + ") || null,
        decks: decks.length,
        use_count: asNumber(it.use_count),
        patch: patch || null,
      },
    });
  }
  return out;
}

/** 쿠폰(data/generated/home-alerts-banner.json sections.coupons_*) → 통합 검색 아이템. */
export function buildCouponItems(coupons: readonly Record<string, unknown>[]): UnifiedItem[] {
  const items: UnifiedItem[] = [];
  const seen = new Set<string>();
  for (const c of coupons) {
    const code = asString(c.code);
    if (!code || seen.has(code)) continue;
    seen.add(code);
    const game = asString(c.game);
    const gameLabel = asString(c.game_label) || game;
    const reward = asString(c.reward);
    const expiry = asString(c.expiry_label) || asString(c.expires);
    const state = asString(c.state);
    const subtitle = clip(joinParts([reward, expiry]));
    const aliases = [code, gameLabel, `${gameLabel} 쿠폰`, reward, game].filter(Boolean);
    items.push({
      id: `codes:coupon:${code}`,
      game: "codes",
      type: "coupon",
      title: `${gameLabel} 쿠폰 ${code}`,
      subtitle,
      aliases,
      href: `/codes/?game=${encodeURIComponent(game)}`,
      hub: game || undefined,
      meta: { code, state: state || null, expires: asString(c.expires) || null, game_label: gameLabel || null },
    });
  }
  return items;
}

/** 도구 15종(data/tool-pages.json tools[]) → 통합 검색 아이템. */
export function buildToolItems(tools: readonly Record<string, unknown>[]): UnifiedItem[] {
  const items: UnifiedItem[] = [];
  for (const t of tools) {
    if (asString(t.status) !== "published") continue;
    const id = asString(t.id);
    const hub = asString(t.hub);
    const slug = asString(t.slug) || id;
    const titleObj = asRecord(t.title);
    const descObj = asRecord(t.description);
    const title = asString(titleObj?.ko) || asString(titleObj?.en) || asString(t.title);
    const description = asString(descObj?.ko) || asString(descObj?.en) || asString(t.description);
    if (!id || !hub || !slug || !title) continue;
    const aliases = [...asStringArray(t.aliases), ...asStringArray(t.keywords), slug, hub, id].filter(Boolean);
    items.push({
      id: `tools:tool:${id}`,
      game: "tools",
      type: "tool",
      title,
      subtitle: clip(description),
      aliases,
      href: `/${hub}/${slug}/`,
      hub,
      meta: { hub, cat: asString(t.cat) || null, updated: asString(t.updated) || null },
    });
  }
  return items;
}

/** ARC Raiders slug — 영문 원문 이름을 소문자·하이픈 슬러그로(예 Kettle→kettle · ARC Reclaimer→arc-reclaimer). */
function arcSlug(value: string): string {
  return normalize(value)
    .replace(/[^a-z0-9가-힣]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

const ARC_GAME_LABEL = "ARC 레이더스";

/**
 * ARC Raiders 82항목(data/games/arc-raiders/loadout-compare-v2.json) → 통합 검색 아이템. 218-A.
 *   · 무기 26   title=ko · aliases=[name, class, ammo]           subtitle "ARC 레이더스 · 무기 · <class>"  href /arc-raiders/#tab-weapons
 *   · 방패 3    title=ko · aliases=[name, id]                     subtitle "ARC 레이더스 · 방패"            href /arc-raiders/#tab-weapons
 *   · 증강 10   title=ko · aliases=[name, id]                     subtitle "ARC 레이더스 · 증강"            href /arc-raiders/#tab-weapons
 *   · 파츠 10   title=ko · aliases=[name, id]                     subtitle "ARC 레이더스 · 파츠"            href /arc-raiders/#tab-weapons
 *   · ARC 적 26 title=ko · aliases=[name, category]              subtitle "ARC 레이더스 · ARC 적 · <category>" href /arc-raiders/#tab-maps
 *   · 맵 7      title=ko · aliases=[name, alt, 구 한글명(ko_audit.resolved.from)] subtitle "ARC 레이더스 · 맵" href /arc-raiders/#tab-maps
 *   · id = arc-raiders:<cat>:<slug> (cat = weapon|shield|augment|part|enemy|map) · game="arc-raiders" · type="arc" · hub="arc-raiders" · meta.cat=cat
 *   · 이중 계산 금지: 맵 7은 82항목 안에 이미 포함된다(무기 26+방패 3+증강 10+파츠 10+ARC 적 26+맵 7 = 82).
 */
export function buildArcRaidersItems(
  weapons: readonly Record<string, unknown>[],
  shields: readonly Record<string, unknown>[],
  augments: readonly Record<string, unknown>[],
  parts: readonly Record<string, unknown>[],
  enemies: readonly Record<string, unknown>[],
  maps: readonly Record<string, unknown>[],
  resolvedMaps: readonly Record<string, unknown>[] = [],
  patch: string | null = null,
): UnifiedItem[] {
  const out: UnifiedItem[] = [];
  const legacyByMap = new Map<string, string[]>();
  for (const r of resolvedMaps) {
    if (asString(r.field) !== "maps[].ko") continue;
    const name = asString(r.name);
    const from = asString(r.from);
    if (!name || !from) continue;
    const list = legacyByMap.get(name) ?? [];
    if (!list.includes(from)) list.push(from);
    legacyByMap.set(name, list);
  }

  for (const w of weapons) {
    const name = asString(w.name);
    const title = asString(w.ko) || name;
    if (!title) continue;
    const cls = asString(w.class);
    const ammo = asString(w.ammo);
    out.push({
      id: `arc-raiders:weapon:${arcSlug(name || title)}`,
      game: "arc-raiders",
      type: "arc",
      title,
      subtitle: clip(joinParts([ARC_GAME_LABEL, "무기", cls])),
      aliases: [name, cls, ammo].filter(Boolean),
      href: "/arc-raiders/#tab-weapons",
      hub: "arc-raiders",
      meta: { cat: "weapon", patch: patch || null },
    });
  }
  for (const s of shields) {
    const id = asString(s.id);
    const name = asString(s.name);
    const title = asString(s.ko) || name;
    if (!id || !title) continue;
    out.push({
      id: `arc-raiders:shield:${id}`,
      game: "arc-raiders",
      type: "arc",
      title,
      subtitle: ARC_GAME_LABEL + " · 방패",
      aliases: [name, id].filter(Boolean),
      href: "/arc-raiders/#tab-weapons",
      hub: "arc-raiders",
      meta: { cat: "shield", patch: patch || null },
    });
  }
  for (const a of augments) {
    const id = asString(a.id);
    const name = asString(a.name);
    const title = asString(a.ko) || name;
    if (!id || !title) continue;
    out.push({
      id: `arc-raiders:augment:${id}`,
      game: "arc-raiders",
      type: "arc",
      title,
      subtitle: ARC_GAME_LABEL + " · 증강",
      aliases: [name, id].filter(Boolean),
      href: "/arc-raiders/#tab-weapons",
      hub: "arc-raiders",
      meta: { cat: "augment", patch: patch || null },
    });
  }
  for (const p of parts) {
    const id = asString(p.id);
    const name = asString(p.name);
    const title = asString(p.ko) || name;
    if (!id || !title) continue;
    out.push({
      id: `arc-raiders:part:${id}`,
      game: "arc-raiders",
      type: "arc",
      title,
      subtitle: ARC_GAME_LABEL + " · 파츠",
      aliases: [name, id].filter(Boolean),
      href: "/arc-raiders/#tab-weapons",
      hub: "arc-raiders",
      meta: { cat: "part", patch: patch || null },
    });
  }
  for (const e of enemies) {
    const name = asString(e.name);
    const title = asString(e.ko) || name;
    if (!title) continue;
    const category = asString(e.category);
    out.push({
      id: `arc-raiders:enemy:${arcSlug(name || title)}`,
      game: "arc-raiders",
      type: "arc",
      title,
      subtitle: clip(joinParts([ARC_GAME_LABEL, "ARC 적", category])),
      aliases: [name, category].filter(Boolean),
      href: "/arc-raiders/#tab-maps",
      hub: "arc-raiders",
      meta: { cat: "enemy", patch: patch || null },
    });
  }
  for (const m of maps) {
    const name = asString(m.name);
    const title = asString(m.ko) || asString(m.ko_official) || name;
    if (!title) continue;
    const slug = asString(m.id) || arcSlug(name || title);
    const alt = asString(m.alt);
    const legacy = legacyByMap.get(name) ?? [];
    out.push({
      id: `arc-raiders:map:${slug}`,
      game: "arc-raiders",
      type: "arc",
      title,
      subtitle: ARC_GAME_LABEL + " · 맵",
      aliases: [name, alt, ...legacy].filter(Boolean),
      href: "/arc-raiders/#tab-maps",
      hub: "arc-raiders",
      meta: { cat: "map", patch: patch || null },
    });
  }
  return out;
}

/** 메이플스토리 난이도 → ASCII 키(별칭·메타용). */
const MAPLESTORY_DIFFICULTY_KEYS: Readonly<Record<string, string>> = {
  노멀: "normal",
  하드: "hard",
  카오스: "chaos",
  이지: "easy",
  익스트림: "extreme",
};

const MAPLESTORY_GAME_LABEL = "메이플스토리";

/**
 * 232-A — 한국 게이머 줄임말 별칭(메이플스토리 보스). 키는 `<보스명>|<난이도>`(허브 #maple-data.bosses 56행 기준).
 * 실제로 편입된 보스 행에만 매핑하고, 없는 보스는 만들지 않는다.
 * · 카벨 = 카오스 벨룸 · 카쿰 = 카오스 자쿰 · 카파풀 = 카오스 파풀라투스 · 하매 = 하드 매그너스
 * · 가엔슬 = 가디언 엔젤 슬라임 · 스데 = 하드 스우+데미안 파티 · 루윌 = 하드 루시드+윌 파티(두 보스 기신)
 * · 검마 = 하드 검은 마법사 · 익검마 = 익스트림 검은 마법사 · 세렌 = 선택받은 세렌 · 칼로스 = 감시자 칼로스
 * · 카링처럼 제목 자체가 짧은 이름인 보스는 적지 않는다(초성·접둤는 엔진이 자동 파생).
 */
export const MAPLESTORY_BOSS_KO_ALIASES: Readonly<Record<string, readonly string[]>> = {
  "벨룸|카오스": ["카벨"],
  "자쿰|카오스": ["카쿰"],
  "파풀라투스|카오스": ["카파풀"],
  "매그너스|하드": ["하매"],
  "가디언 엔젤 슬라임|노멀": ["가엔슬"],
  "가디언 엔젤 슬라임|카오스": ["가엔슬", "카가엔슬"],
  "스우|하드": ["스데"],
  "데미안|하드": ["스데"],
  "루시드|하드": ["루윌", "하루윌"],
  "윌|하드": ["루윌", "하루윌"],
  "선택받은 세렌|노멀": ["세렌"],
  "선택받은 세렌|하드": ["세렌"],
  "선택받은 세렌|익스트림": ["세렌"],
  "감시자 칼로스|이지": ["칼로스"],
  "감시자 칼로스|노멀": ["칼로스"],
  "감시자 칼로스|카오스": ["칼로스"],
  "감시자 칼로스|익스트림": ["칼로스"],
  "검은 마법사|하드": ["검마"],
  "검은 마법사|익스트림": ["익검마"],
};

/** 232-A — 메이플 직업 줄임말 별칭. 키는 허브 #maple-data.jobs[].id(15직업). */
export const MAPLESTORY_JOB_KO_ALIASES: Readonly<Record<string, readonly string[]>> = {
  "f/p": ["불독"],
  "i/l": ["썬콜"],
  dk: ["닼나"],
  pala: ["팔라"],
  bm: ["보마"],
  pf: ["패파"],
  nl: ["나로"],
  shad: ["섀도"],
  db: ["듀블"],
  cannon: ["캐논"],
};

/**
 * 메이플스토리 보스 56행 · 직업 15행(data/maplestory/maple-data.json — 허브 #maple-data 추출) → 통합 검색 아이템. 232-A.
 *   · 보스 56행 title=보스명 · subtitle "메이플스토리 · 보스 · <난이도> · Lv.<lv>" · href /maplestory/#tab-boss · id maplestory:boss:<보스명>-<난이도>
 *   · 직업 15행 title=직업명 · subtitle "메이플스토리 · 직업 · <계열> · <주스탯>" · href /maplestory/#tab-jobs · id maplestory:job:<id 슬러그>
 *   · 같은 보스의 난이도 행은 별도 아이템이다(결정석 값·파티 인원이 난이도별로 다르므로 56행 그대로 색인).
 *   · game="maplestory" · type="maple" · hub="maplestory" · meta.cat=boss|job · meta.patch=허브 #maple-data.patch.current
 */
export function buildMaplestoryItems(
  bosses: readonly Record<string, unknown>[],
  jobs: readonly Record<string, unknown>[],
  patch: string | null = null,
): UnifiedItem[] {
  const out: UnifiedItem[] = [];
  for (const b of bosses) {
    const name = asString(b.n);
    const difficulty = asString(b.d);
    if (!name || !difficulty) continue;
    const diffKey = MAPLESTORY_DIFFICULTY_KEYS[difficulty] ?? arcSlug(difficulty);
    const lv = asNumber(b.lv);
    const crystal = asNumber(b.v);
    const maxParty = asNumber(b.max);
    const cyc = asString(b.cyc);
    const koAliases = MAPLESTORY_BOSS_KO_ALIASES[`${name}|${difficulty}`] ?? [];
    const aliases = [
      `${difficulty} ${name}`,
      difficulty,
      diffKey,
      cyc === "month" ? "월간" : "",
      ...koAliases,
    ].filter(Boolean);
    out.push({
      id: `maplestory:boss:${name}-${difficulty}`,
      game: "maplestory",
      type: "maple",
      title: name,
      subtitle: clip(joinParts([MAPLESTORY_GAME_LABEL, "보스", difficulty, lv !== null ? `Lv.${lv}` : ""])),
      aliases,
      href: "/maplestory/#tab-boss",
      hub: "maplestory",
      meta: {
        cat: "boss",
        difficulty,
        difficulty_key: diffKey,
        lv,
        crystal,
        max_party: maxParty,
        cycle: cyc || null,
        patch: patch || null,
      },
    });
  }
  for (const j of jobs) {
    const jobId = asString(j.id);
    const name = asString(j.n);
    if (!jobId || !name) continue;
    const slug = jobId.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "job";
    const cls = asString(j.cls);
    const clsId = asString(j.clsId);
    const stat = asString(j.stat);
    const koAliases = MAPLESTORY_JOB_KO_ALIASES[jobId] ?? [];
    const aliases = [jobId, cls, clsId, stat, ...koAliases].filter(Boolean);
    out.push({
      id: `maplestory:job:${slug}`,
      game: "maplestory",
      type: "maple",
      title: name,
      subtitle: clip(joinParts([MAPLESTORY_GAME_LABEL, "직업", cls, stat])),
      aliases,
      href: "/maplestory/#tab-jobs",
      hub: "maplestory",
      meta: { cat: "job", job_id: jobId, class: cls || null, class_key: clsId || null, patch: patch || null },
    });
  }
  return out;
}

/** 데이터셋 전체 → 통합 검색 아이템(결정론 순서). */
export function unifiedDatasetsToItems(datasets: UnifiedDatasets): UnifiedItem[] {
  return [
    ...buildLolChampionItems(datasets.lolChampions, datasets.lolChampionsPatch),
    ...buildLolDuoItems(datasets.lolDuos),
    ...buildTftDeckItems(datasets.tftDecks, datasets.tftDecksPatch),
    ...buildTftItemSearchItems(datasets.tftItemComponents, datasets.tftItems, datasets.tftItemsPatch),
    ...buildSilverPalaceMissionItems(datasets.silverPalaceMissions),
    ...buildSilverPalaceCharacterItems(
      datasets.silverPalaceCharacters,
      datasets.silverPalaceAttributes,
      datasets.silverPalaceCharacterAka,
    ),
    ...buildArcRaidersItems(
      datasets.arcRaidersWeapons,
      datasets.arcRaidersShields,
      datasets.arcRaidersAugments,
      datasets.arcRaidersParts,
      datasets.arcRaidersEnemies,
      datasets.arcRaidersMaps,
      datasets.arcRaidersResolvedMaps,
      datasets.arcRaidersPatch,
    ),
    ...buildMaplestoryItems(datasets.maplestoryBosses, datasets.maplestoryJobs, datasets.maplestoryPatch),
    ...buildCouponItems(datasets.coupons),
    ...buildToolItems(datasets.tools),
  ];
}

export function emptyUnifiedDatasets(): UnifiedDatasets {
  return {
    silverPalaceMissions: [],
    silverPalaceCharacters: [],
    silverPalaceCharacterAka: null,
    silverPalaceAttributes: null,
    lolChampions: [],
    lolChampionsPatch: null,
    lolDuos: [],
    tftDecks: [],
    tftDecksPatch: null,
    tftItemComponents: [],
    tftItems: [],
    tftItemsPatch: null,
    coupons: [],
    couponsActiveTotal: null,
    tools: [],
    arcRaidersWeapons: [],
    arcRaidersShields: [],
    arcRaidersAugments: [],
    arcRaidersParts: [],
    arcRaidersEnemies: [],
    arcRaidersMaps: [],
    arcRaidersResolvedMaps: [],
    arcRaidersPatch: null,
    maplestoryBosses: [],
    maplestoryJobs: [],
    maplestoryPatch: null,
  };
}

// ============================================================================ 서버 전용 로더 (동적 node:fs)
type FsPromises = typeof import("node:fs/promises");
type PathModule = typeof import("node:path");

// 번들러(클라이언트 번들)가 node: 모듈을 정적으로 끌어오지 않도록 specifier 를 변수로 둔다.
// 이 로더들은 서버 런타임에서만 호출된다(클라이언트는 순수 함수만 쓴다).
const NODE_FS_PROMISES = "node:fs/promises";
const NODE_PATH = "node:path";

async function loadNodeModules(): Promise<{ fs: FsPromises; pathMod: PathModule }> {
  const fs = (await import(/* webpackIgnore: true */ /* turbopackIgnore: true */ NODE_FS_PROMISES)) as FsPromises;
  const pathMod = (await import(/* webpackIgnore: true */ /* turbopackIgnore: true */ NODE_PATH)) as PathModule;
  return { fs, pathMod };
}

/** 195-A — prebuild(scripts/sync-search-data.mjs)가 복사해 서버리스 번들에 포함하는 경량 검색 데이터 디렉터리 이름. */
export const UNIFIED_BUNDLED_DATA_DIRNAME = ".generated-search-data";

/**
 * data 디렉터리 위치 해석 — 명시 경로 → NEXA_DATA_DIR → 번들 복사본 → cwd/data → cwd/../data.
 *
 * 195-A: Vercel 프로덕션은 Root Directory 가 `nextjs-app/` 이라 상위 `../data/**` 가 함수 번들에 없다.
 *   그래서 prebuild 가 복사한 `nextjs-app/.generated-search-data/**`(outputFileTracingIncludes 포함)를
 *   먼저 찾는다. 런타임 cwd 가 `nextjs-app`(로컬 `npm run start`)이면 `cwd/.generated-search-data`,
 *   Vercel 함수(cwd=/var/task=저장소 루트 미러 · 앱=nextjs-app/)이면 `cwd/nextjs-app/.generated-search-data` 다.
 *   로컬 개발(`nextjs-app` 에서 `next dev`)에서는 복사본이 없어도 `../data` 폴백으로 그대로 동작한다.
 */
export async function resolveUnifiedDataDir(
  explicit?: string | null,
  fs?: FsPromises,
  pathMod?: PathModule,
): Promise<string | null> {
  const loaded = fs && pathMod ? null : await loadNodeModules();
  const fsMod = fs ?? loaded!.fs;
  const pathLib = pathMod ?? loaded!.pathMod;
  const candidates: string[] = [];
  if (explicit) {
    candidates.push(pathLib.resolve(explicit));
  } else {
    const envDir = typeof process !== "undefined" && process.env ? process.env.NEXA_DATA_DIR : undefined;
    if (typeof envDir === "string" && envDir.trim() !== "") candidates.push(pathLib.resolve(envDir.trim()));
    // 195-A 번들 복사본 우선 — 로컬 start(cwd=nextjs-app) · Vercel 함수(cwd=저장소 루트 미러).
    candidates.push(pathLib.resolve(process.cwd(), UNIFIED_BUNDLED_DATA_DIRNAME));
    candidates.push(pathLib.resolve(process.cwd(), "nextjs-app", UNIFIED_BUNDLED_DATA_DIRNAME));
    // 폴백 — 저장소 원본 data/**(로컬 체크아웃 전용).
    candidates.push(pathLib.resolve(process.cwd(), "data"));
    candidates.push(pathLib.resolve(process.cwd(), "..", "data"));
  }
  for (const dir of candidates) {
    try {
      const stat = await fsMod.stat(dir);
      if (!stat.isDirectory()) continue;
      if (explicit) return dir;
      for (const marker of ["tool-pages.json", "game-data/silver-palace/missions.json"]) {
        try {
          await fsMod.access(pathLib.join(dir, marker));
          return dir;
        } catch {
          // 다음 마커 확인
        }
      }
    } catch {
      // 후보 아님 — 다음 후보
    }
  }
  return null;
}

interface RawFileRead {
  status: "ok" | "missing" | "invalid";
  value: unknown;
}

async function readJsonAt(fs: FsPromises, pathMod: PathModule, dir: string | null, rel: string): Promise<RawFileRead> {
  if (!dir) return { status: "missing", value: null };
  try {
    const text = await fs.readFile(pathMod.join(dir, rel), "utf8");
    try {
      return { status: "ok", value: JSON.parse(text) };
    } catch {
      return { status: "invalid", value: null };
    }
  } catch (err: unknown) {
    const code = asRecord(err)?.code;
    if (code === "ENOENT" || code === "ENOTDIR") return { status: "missing", value: null };
    return { status: "invalid", value: null };
  }
}

function sourceStatus(
  key: UnifiedSourceKey,
  file: string,
  read: RawFileRead,
  count: number,
  note?: string,
): UnifiedSourceStatus {
  const out: UnifiedSourceStatus = { key, file: `data/${file}`, status: read.status, count };
  if (read.status === "ok" && count === 0) out.status = "invalid";
  if (note) out.note = note;
  return out;
}

let bundledRawFiles: Readonly<Partial<Record<UnifiedSourceKey, unknown>>> | null = null;

/** Vercel 서버리스 환경에서 정적 import 된 JSON 번들을 폴백 소스로 등록한다. */
export function registerBundledUnifiedRawFiles(
  files: Readonly<Partial<Record<UnifiedSourceKey, unknown>>> | null,
): void {
  bundledRawFiles = files;
}

/**
 * 201-A — 정적 번들(`registerBundledUnifiedRawFiles`)에서 key 에 해당하는 원본 JSON 을 찾는다.
 * lol-duos 처럼 번들에 없는 key 는 found:false 로 정직한 missing 을 유지한다.
 */
function bundledRawValue(key: UnifiedSourceKey): { found: boolean; value: unknown } {
  if (
    bundledRawFiles !== null &&
    Object.prototype.hasOwnProperty.call(bundledRawFiles, key) &&
    bundledRawFiles[key] !== undefined
  ) {
    return { found: true, value: bundledRawFiles[key] };
  }
  return { found: false, value: null };
}

/**
 * data/** 실제 파일을 읽어 데이터셋을 만든다.
 * 없는 파일은 빈 배열 + status "missing", 깨진 JSON/모양 위반은 빈 배열 + status "invalid" (throw 하지 않음).
 *
 * 201-A — 런타임에 data 디렉터리(`dir`)가 잡혀도 개별 파일이 ENOENT/missing 이면(
 * 호출자가 명시 경로를 주지 않았을 때만) 파일 단위로 정적 번들(`bundledRawFiles`)에 폴백한다.
 * `options.allowBundledFallback` 는 getUnifiedSearchIndex 처럼 이미 해석한 dir 을 넘길 때
 * "명시 경로가 아니었음"을 유지하기 위한 내부 스위치다. 깨진 JSON(invalid)은 폴백하지 않는다.
 */
export async function loadUnifiedDatasets(
  dataDir?: string | null,
  options: { allowBundledFallback?: boolean } = {},
): Promise<UnifiedLoadedDatasets> {
  const { fs, pathMod } = await loadNodeModules();
  const dir = await resolveUnifiedDataDir(dataDir, fs, pathMod);
  const bundledFallbackAllowed = bundledRawFiles !== null && (options.allowBundledFallback ?? !dataDir);
  const useBundled = dir === null && !dataDir && bundledRawFiles !== null;
  const readSource = async (key: UnifiedSourceKey, rel: string): Promise<RawFileRead> => {
    if (useBundled && bundledRawFiles) {
      const bundled = bundledRawValue(key);
      return bundled.found ? { status: "ok", value: bundled.value } : { status: "missing", value: null };
    }
    const direct = await readJsonAt(fs, pathMod, dir, rel);
    if (direct.status === "missing" && bundledFallbackAllowed) {
      const bundled = bundledRawValue(key);
      if (bundled.found) return { status: "ok", value: bundled.value };
    }
    return direct;
  };
  const datasets = emptyUnifiedDatasets();
  const sources: UnifiedSourceStatus[] = [];

  // 1) 실버 팰리스 미션
  {
    const rel = UNIFIED_DATA_FILES.silverPalaceMissions;
    const read = await readSource("silver-palace-missions", rel);
    const rows = read.status === "ok" ? asRecordArray(asRecord(read.value)?.rows) : [];
    if (read.status === "ok" && Array.isArray(asRecord(read.value)?.rows)) datasets.silverPalaceMissions = rows;
    sources.push(sourceStatus("silver-palace-missions", rel, read, rows.length));
  }

  // 2) 실버 팰리스 캐릭터 (+ aka)
  {
    const rel = UNIFIED_DATA_FILES.silverPalaceCharacters;
    const read = await readSource("silver-palace-characters", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const roster = root ? asRecordArray(root.roster) : [];
    if (read.status === "ok" && root && Array.isArray(root.roster)) {
      datasets.silverPalaceCharacters = roster;
      datasets.silverPalaceCharacterAka = asRecord(root.aka);
    }
    sources.push(sourceStatus("silver-palace-characters", rel, read, roster.length));
  }

  // 3) 실버 팰리스 속성명(선택 — 없어도 캐릭터 검색은 동작)
  {
    const rel = UNIFIED_DATA_FILES.silverPalaceAttributes;
    const read = await readSource("silver-palace-attributes", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    if (root) datasets.silverPalaceAttributes = root;
    const count = root && asRecord(root.info) ? Object.keys(asRecord(root.info) as Record<string, unknown>).length : 0;
    if (read.status === "ok" && count === 0) {
      sources.push({ key: "silver-palace-attributes", file: `data/${rel}`, status: "invalid", count: 0 });
    } else {
      sources.push({ key: "silver-palace-attributes", file: `data/${rel}`, status: read.status, count, note: "선택 — 속성명 표시용" });
    }
  }

  // 4) LoL 챔피언
  {
    const rel = UNIFIED_DATA_FILES.lolChampions;
    const read = await readSource("lol-champions", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const champions = root ? asRecordArray(root.champions) : [];
    if (read.status === "ok" && root && Array.isArray(root.champions)) {
      datasets.lolChampions = champions;
      datasets.lolChampionsPatch = asString(root.patch) || null;
    }
    sources.push(sourceStatus("lol-champions", rel, read, champions.length));
  }

  // 5) LoL 듀오 시너지 — 기준 source 에 파일이 없으면 정직하게 missing · 0건
  {
    const rel = UNIFIED_DATA_FILES.lolDuos;
    const read = await readSource("lol-duos", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const duos = root ? asRecordArray(root.duos) : [];
    if (read.status === "ok" && root && Array.isArray(root.duos)) {
      datasets.lolDuos = duos;
    }
    sources.push(
      sourceStatus(
        "lol-duos",
        rel,
        read,
        duos.length,
        read.status === "missing" ? "data/lol/duo-synergy.json 미수록(미병합) — 빈 배열 폴백" : undefined,
      ),
    );
  }

  // 6) TFT 메타 덱
  {
    const rel = UNIFIED_DATA_FILES.tftDecks;
    const read = await readSource("tft-decks", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const decks = root ? asRecordArray(root.decks) : [];
    if (read.status === "ok" && root && Array.isArray(root.decks)) {
      datasets.tftDecks = decks;
      datasets.tftDecksPatch = asString(root.patch_version) || null;
    }
    sources.push(sourceStatus("tft-decks", rel, read, decks.length));
  }

  // 6b) TFT 아이템 — data/tft/items.json (211-A SSOT · 재료 8 + 완성템 36)
  {
    const rel = UNIFIED_DATA_FILES.tftItems;
    const read = await readSource("tft-items", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const components = root ? asRecordArray(root.components) : [];
    const items = root ? asRecordArray(root.items) : [];
    if (read.status === "ok" && root && Array.isArray(root.components) && Array.isArray(root.items)) {
      datasets.tftItemComponents = components;
      datasets.tftItems = items;
      datasets.tftItemsPatch = asString(root.patch_version) || null;
    }
    sources.push(
      sourceStatus(
        "tft-items",
        rel,
        read,
        components.length + items.length,
        read.status === "missing" ? "data/tft/items.json 미수록 — 빈 배열 폴백" : undefined,
      ),
    );
  }

  // 7) 쿠폰 — home-alerts-banner.json sections.coupons_* 에 실제로 수록된 항목만
  {
    const rel = UNIFIED_DATA_FILES.coupons;
    const read = await readSource("coupons", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const sections = root ? asRecord(root.sections) : null;
    const coupons: Record<string, unknown>[] = [];
    const seen = new Set<string>();
    if (sections) {
      for (const key of ["coupons_expiring", "coupons_unverified_expiring", "coupons_expired"]) {
        for (const c of asRecordArray(sections[key])) {
          const code = asString(c.code);
          if (!code || seen.has(code)) continue;
          seen.add(code);
          coupons.push(c);
        }
      }
    }
    if (root) {
      datasets.coupons = coupons;
      datasets.couponsActiveTotal = asNumber(asRecord(root.summary)?.coupons_active_total);
    }
    sources.push(
      sourceStatus(
        "coupons",
        rel,
        read,
        coupons.length,
        "home-alerts-banner.json 의 만료 임박·미검증·만료 목록에 수록된 코드만 — 전체 코드의 기준 원본은 site/static/js/nexa-shared-data.js(검색 엔진은 data/** 만 읽는다)",
      ),
    );
  }

  // 8) 도구 15종
  {
    const rel = UNIFIED_DATA_FILES.tools;
    const read = await readSource("tools", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const tools = root ? asRecordArray(root.tools) : [];
    if (read.status === "ok" && root && Array.isArray(root.tools)) {
      datasets.tools = tools;
    }
    sources.push(sourceStatus("tools", rel, read, tools.length));
  }

  // 9) ARC Raiders 82항목 — 무기 26 · 방패 3 · 증강 10 · 파츠 10 · ARC 적 26 · 맵 7 (218-A)
  {
    const rel = UNIFIED_DATA_FILES.arcRaiders;
    const read = await readSource("arc-raiders", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const weapons = root ? asRecordArray(root.weapons) : [];
    const catalogs = root ? asRecord(root.catalogs) : null;
    const shields = catalogs ? asRecordArray(catalogs.shields) : [];
    const augments = catalogs ? asRecordArray(catalogs.augments) : [];
    const parts = catalogs ? asRecordArray(catalogs.parts) : [];
    const enemies = root ? asRecordArray(root.arc_enemies) : [];
    const maps = root ? asRecordArray(root.maps) : [];
    const audit = root ? asRecord(root.ko_audit) : null;
    const resolved = audit ? asRecordArray(audit.resolved) : [];
    if (read.status === "ok" && root) {
      datasets.arcRaidersWeapons = weapons;
      datasets.arcRaidersShields = shields;
      datasets.arcRaidersAugments = augments;
      datasets.arcRaidersParts = parts;
      datasets.arcRaidersEnemies = enemies;
      datasets.arcRaidersMaps = maps;
      datasets.arcRaidersResolvedMaps = resolved;
      datasets.arcRaidersPatch = asString(root.patch_version) || null;
    }
    const count = weapons.length + shields.length + augments.length + parts.length + enemies.length + maps.length;
    sources.push(
      sourceStatus(
        "arc-raiders",
        rel,
        read,
        count,
        read.status === "missing" ? "data/games/arc-raiders/loadout-compare-v2.json 미수록 — 빈 배열 폴백" : undefined,
      ),
    );
  }

  // 10) 메이플스토리 보스 56 · 직업 15 — data/maplestory/maple-data.json (허브 #maple-data 추출, 232-A)
  {
    const rel = UNIFIED_DATA_FILES.maplestory;
    const read = await readSource("maplestory", rel);
    const root = read.status === "ok" ? asRecord(read.value) : null;
    const bosses = root ? asRecordArray(root.bosses) : [];
    const jobs = root ? asRecordArray(root.jobs) : [];
    if (read.status === "ok" && root && Array.isArray(root.bosses) && Array.isArray(root.jobs)) {
      datasets.maplestoryBosses = bosses;
      datasets.maplestoryJobs = jobs;
      datasets.maplestoryPatch = asString(asRecord(root.patch)?.current) || null;
    }
    const count = bosses.length + jobs.length;
    sources.push(
      sourceStatus(
        "maplestory",
        rel,
        read,
        count,
        read.status === "missing" ? "data/maplestory/maple-data.json 미수록 — 빈 배열 폴백" : undefined,
      ),
    );
  }

  return { datasets, sources, data_dir: dir ?? (useBundled ? "<bundled>" : null) };
}

// ============================================================================ 서버 색인 캐시
interface UnifiedIndexCacheEntry {
  signature: string;
  index: UnifiedIndex;
  sources: UnifiedSourceStatus[];
  item_count: number;
  data_dir: string | null;
  items: UnifiedItem[];
}

let unifiedCache: UnifiedIndexCacheEntry | null = null;

export interface LoadedUnifiedIndex {
  index: UnifiedIndex;
  items: UnifiedItem[];
  sources: UnifiedSourceStatus[];
  item_count: number;
  data_dir: string | null;
  cached: boolean;
}

/** 테스트용 캐시 초기화. */
export function resetUnifiedSearchCacheForTests(): void {
  unifiedCache = null;
}

/**
 * 서버 색인(파일 mtime·size 서명으로 자동 무효화). data/** 가 바뀌면 다음 호출에서 다시 만든다.
 * data 디렉터리를 찾지 못해도 throw 하지 않고 빈 색인을 돌려준다(정직한 빈 배열 폴백).
 */
export async function getUnifiedSearchIndex(options: { dataDir?: string | null } = {}): Promise<LoadedUnifiedIndex> {
  const { fs, pathMod } = await loadNodeModules();
  const dir = await resolveUnifiedDataDir(options.dataDir, fs, pathMod);
  const useBundled = dir === null && !options.dataDir && bundledRawFiles !== null;
  let signature: string;
  if (useBundled) {
    signature = "<bundled>";
  } else {
    const parts: string[] = [dir ?? "<no-data-dir>"];
    if (dir) {
      for (const rel of Object.values(UNIFIED_DATA_FILES)) {
        try {
          const st = await fs.stat(pathMod.join(dir, rel));
          parts.push(`${rel}:${st.size}:${st.mtimeMs}`);
        } catch {
          parts.push(`${rel}:-`);
        }
      }
    }
    signature = parts.join("|");
  }
  if (unifiedCache && unifiedCache.signature === signature) {
    return {
      index: unifiedCache.index,
      items: unifiedCache.items,
      sources: unifiedCache.sources,
      item_count: unifiedCache.item_count,
      data_dir: unifiedCache.data_dir,
      cached: true,
    };
  }
  // 201-A — 해석된 dir 을 넘기더라도 호출자가 명시 경로를 준 게 아니면 파일 단위 번들 폴백을 허용한다.
  const loaded = await loadUnifiedDatasets(dir ?? options.dataDir, {
    allowBundledFallback: !options.dataDir && bundledRawFiles !== null,
  });
  const items = unifiedDatasetsToItems(loaded.datasets);
  const index = buildUnifiedIndex(items);
  unifiedCache = {
    signature,
    index,
    sources: loaded.sources,
    item_count: index.item_count,
    data_dir: loaded.data_dir,
    items,
  };
  return {
    index,
    items,
    sources: loaded.sources,
    item_count: index.item_count,
    data_dir: loaded.data_dir,
    cached: false,
  };
}
