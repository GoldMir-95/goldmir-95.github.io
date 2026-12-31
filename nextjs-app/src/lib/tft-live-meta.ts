/**
 * 246-A TFT 실시간 메타 — 공통 JSON 계약 v1.1 서버 모듈 (GET /api/tft/meta 가 사용).
 *
 * 계약(docs/246a-tft-live-meta-contract.md 의 §2 와 1:1)
 *   schema_version "1.1" (247-A: v1.0 + delta_baseline_date · v1.0 응답도 하위 호환으로 읽는다)
 *   source "riot-api"|"opgg-live"|"static-snapshot"
 *   is_live · stale_fallback · is_stale · patch · data_dragon_version · region_tier
 *   as_of · as_of_kst · checked_age_min · delta_baseline_date("YYYY-MM-DD" | null)
 *   boards · tier_counts · decks[] · deltas[] · meta_checked_note
 *
 * 수집 우선순위 (요청 처리 중)
 *   1) RIOT_API_KEY 환경변수가 있으면 공식 Riot TFT API 어댑터를 먼저 시도한다.
 *      단, Riot 공식 API 는 조합별 평균 등수·순방률·승률 집계를 제공하지 않는다(2026-12 기준 공개 엔드포인트 확인).
 *      그래서 어댑터는 키 유효성·연결을 실제로 확인만 하고, 계약 지표를 만들 수 없으면 정직하게 null 을 돌려준다(추측 0).
 *   2) 서버사이드 OP.GG 라이브 수집(타임아웃 6.5초) — 공개 HTML 의 추천 조합 카드를 파싱해 덱 통계를 갱신한다.
 *   3) 모두 실패하면 직전 유효 스냅샷(메모리 캐시 또는 data/generated/tft-live-meta.json 정적 폴백)을
 *      is_live:false · stale_fallback:true 로 돌려준다. 가짜 수치는 절대 만들지 않는다.
 *
 * 캐시
 *   · 서버 메모리 라이브 캐시 TTL 30분(= Cache-Control s-maxage=1800 과 동일).
 *   · ?fresh=1 은 서버 단기 쿨다운 5분이 지난 경우에만 재수집한다(DDoS·차단 방어).
 *   · 정적 폴백 파일은 build.py 가 dist/assets/data/tft/live-meta.json 으로도 복사한다.
 */
import { promises as fs } from "node:fs";
import path from "node:path";

export const TFT_LIVE_META_SCHEMA_VERSION = "1.1";
/** 247-A: v1.1 에 추가된 delta_baseline_date 는 additive — v1.0 응답도 그대로 유효(하위 호환 100%). */
export const TFT_LIVE_META_SCHEMA_VERSIONS: readonly string[] = ["1.0", "1.1"];
/** 247-A: delta_baseline_date 는 "YYYY-MM-DD" 또는 null. */
export const TFT_DELTA_BASELINE_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
export const TFT_META_CACHE_CONTROL = "public, s-maxage=1800, stale-while-revalidate=3600";
export const TFT_META_NO_STORE = "no-store";
/** 서버 라이브 메모리 캐시 TTL — s-maxage=1800(30분)과 같은 값. */
export const TFT_LIVE_TTL_MS = 30 * 60 * 1000;
/** ?fresh=1 재수집 최소 간격(서버 단기 쿨다운) — 5분. */
export const TFT_FRESH_COOLDOWN_MS = 5 * 60 * 1000;
/** OP.GG / Riot 수집 타임아웃 — 계약 6~8초 범위. */
export const TFT_COLLECT_TIMEOUT_MS = 6500;
/** 24시간 이상 지난 스냅샷은 지연(is_stale)으로 표시. */
export const TFT_STALE_AFTER_MIN = 24 * 60;
export const TFT_OPGG_URL = "https://op.gg/ko/tft/meta-trends/comps";
export const TFT_REGION_TIER = "KR/PL+";
/** 편집 티어 규칙 — 평균 등수 < 4.30 → S, 그 외 A (data/tft/README.md). */
export const TFT_S_AVG_LIMIT = 4.30;
/** 라이브 병합 시 최소 매칭 비율 — 이보다 적으면 수집 실패로 본다. */
export const TFT_LIVE_MIN_MATCH_RATIO = 0.7;
/** data/ 기준 정적 스냅샷 상대 경로(prebuild 가 .generated-search-data/ 로도 복사). */
export const TFT_LIVE_META_REL = "generated/tft-live-meta.json";
/** 195-A 통합검색 prebuild 복사본 디렉터리 이름(같은 서버 데이터 해석 규칙). */
export const TFT_BUNDLED_DATA_DIRNAME = ".generated-search-data";

/** 207-A·204-A 와 같은 정확한 Origin 화이트리스트 — 와일드카드 금지. */
export const TFT_META_CORS_ALLOWED_ORIGINS: readonly string[] = [
  "https://goldmir-95.github.io",
  "https://goldmir-95-github-io.vercel.app",
  "http://localhost:3000",
  "https://tierq.pages.dev",
  "https://tierq-api.vercel.app",
];
export const TFT_META_CORS_ALLOW_METHODS = "GET, OPTIONS";
export const TFT_META_CORS_ALLOW_HEADERS = "Content-Type";
export const TFT_META_CORS_MAX_AGE = "86400";

export const TFT_META_SECURITY_HEADERS: Readonly<Record<string, string>> = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "SAMEORIGIN",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Content-Security-Policy": "default-src 'none'; frame-ancestors 'self'",
};

export type TftLiveMetaSource = "riot-api" | "opgg-live" | "static-snapshot";
export type TftDeltaKind = "avg_up" | "avg_down" | "tier_up" | "tier_down" | "new";

export interface TftLiveMetaDeck {
  id: string;
  name_ko: string;
  tier: "S" | "A";
  prev_tier: "S" | "A" | null;
  avg: number | null;
  prev_avg: number | null;
  delta_avg: number | null;
  delta_rank: number | null;
  games: number | null;
  pick_rate: number | null;
  top4_rate: number | null;
  win_rate: number | null;
  units: string[];
  traits: string[];
  items: string[];
  confidence: "high" | "low";
  is_new: boolean;
  /** 부가 필드(계약 필수 아님) — 서버사이드 OP.GG 라이브 병합용 덱↔조합 id. */
  comp_id?: string | null;
  /** 259-A 부가 필드(계약 필수 아님) — 257-A 팀 플래너 코드. 미검증 덱은 null · status "unverified". */
  team_code?: string | null;
  team_code_status?: "verified" | "unverified" | null;
}

export interface TftLiveMetaDelta {
  id: string;
  name_ko: string;
  kind: TftDeltaKind;
  summary: string;
}

export interface TftLiveMetaPayload {
  schema_version: string;
  source: TftLiveMetaSource;
  is_live: boolean;
  stale_fallback: boolean;
  is_stale: boolean;
  patch: string;
  data_dragon_version: string;
  region_tier: string;
  as_of: string;
  as_of_kst: string;
  checked_age_min: number;
  /** 247-A 계약 v1.1 — 덴타 기준 스냅샷의 날짜(YYYY-MM-DD) · 기준이 없으면 null. v1.0 응답에는 없을 수 있다. */
  delta_baseline_date?: string | null;
  boards: number | null;
  tier_counts: Record<string, number>;
  decks: TftLiveMetaDeck[];
  deltas: TftLiveMetaDelta[];
  meta_checked_note: string;
}

export type TftMetaStatus =
  | "live-fresh"
  | "live-collected"
  | "fresh-cooldown"
  | "static-snapshot"
  | "stale-fallback";

export interface TftOpggComp {
  id: string;
  name: string;
  avg: number;
  pick: number;
  win: number;
  top4: number;
  games: number;
  units: { name: string; star3: boolean; items: string[] }[];
}

export interface TftOpggParsed {
  patch_label: string | null;
  analyzed_boards: number | null;
  comps: TftOpggComp[];
}

// --------------------------------------------------------------------------- #
// 시간 표기 (KST)
// --------------------------------------------------------------------------- #
function pad2(n: number): string {
  return n < 10 ? `0${n}` : String(n);
}

/** "2026-12-31T12:03:00+09:00" — KST ISO(+09:00) 표기. */
export function formatKstIso(nowMs: number): string {
  const d = new Date(nowMs + 9 * 3600 * 1000);
  return (
    `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}` +
    `T${pad2(d.getUTCHours())}:${pad2(d.getUTCMinutes())}:${pad2(d.getUTCSeconds())}+09:00`
  );
}

/** "2026-12-31 12:03 KST". */
export function formatKstLabel(nowMs: number): string {
  const d = new Date(nowMs + 9 * 3600 * 1000);
  return (
    `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())} ` +
    `${pad2(d.getUTCHours())}:${pad2(d.getUTCMinutes())} KST`
  );
}

/** as_of(KST ISO) → 경과 분(정수, 음수는 0). */
export function ageMinutesSince(asOf: string, nowMs: number): number {
  const t = Date.parse(asOf);
  if (Number.isNaN(t)) return 0;
  return Math.max(0, Math.round((nowMs - t) / 60000));
}

// --------------------------------------------------------------------------- #
// 정적 스냅샷 로드 (data/generated/tft-live-meta.json — prebuild 복사본 우선)
// --------------------------------------------------------------------------- #
export function staticSnapshotCandidates(explicitDir?: string | null): string[] {
  if (explicitDir) return [path.resolve(explicitDir)];
  const out: string[] = [];
  const envDir = typeof process !== "undefined" && process.env ? process.env.NEXA_DATA_DIR : undefined;
  if (typeof envDir === "string" && envDir.trim() !== "") out.push(path.resolve(envDir.trim()));
  out.push(path.resolve(process.cwd(), TFT_BUNDLED_DATA_DIRNAME));
  out.push(path.resolve(process.cwd(), "nextjs-app", TFT_BUNDLED_DATA_DIRNAME));
  out.push(path.resolve(process.cwd(), "data"));
  out.push(path.resolve(process.cwd(), "..", "data"));
  return out;
}

export function isValidTftLiveMetaPayload(value: unknown): value is TftLiveMetaPayload {
  if (value === null || typeof value !== "object" || Array.isArray(value)) return false;
  const p = value as Record<string, unknown>;
  if (typeof p.schema_version !== "string" || !TFT_LIVE_META_SCHEMA_VERSIONS.includes(p.schema_version)) return false;
  if (p.schema_version === "1.1" && !("delta_baseline_date" in p)) return false;
  if (p.delta_baseline_date !== undefined && p.delta_baseline_date !== null) {
    if (typeof p.delta_baseline_date !== "string" || !TFT_DELTA_BASELINE_DATE_RE.test(p.delta_baseline_date)) return false;
  }
  if (p.source !== "riot-api" && p.source !== "opgg-live" && p.source !== "static-snapshot") return false;
  for (const key of ["is_live", "stale_fallback", "is_stale"]) {
    if (typeof p[key] !== "boolean") return false;
  }
  if (typeof p.as_of !== "string" || typeof p.as_of_kst !== "string") return false;
  if (typeof p.patch !== "string" || typeof p.tier_counts !== "object" || p.tier_counts === null) return false;
  if (!Array.isArray(p.decks) || p.decks.length === 0) return false;
  if (!Array.isArray(p.deltas)) return false;
  for (const d of p.decks) {
    if (d === null || typeof d !== "object") return false;
    const deck = d as Record<string, unknown>;
    if (typeof deck.id !== "string" || typeof deck.name_ko !== "string") return false;
    if (deck.tier !== "S" && deck.tier !== "A") return false;
    if (!Array.isArray(deck.units) || !Array.isArray(deck.traits) || !Array.isArray(deck.items)) return false;
    if (deck.confidence !== "high" && deck.confidence !== "low") return false;
    if (typeof deck.is_new !== "boolean") return false;
    // 259-A 부가 필드 — 없어도 하위 호환 통과, 있으면 형식을 검사한다.
    if (deck.team_code !== undefined && deck.team_code !== null) {
      if (typeof deck.team_code !== "string" || !/^02[0-9a-f]{30}TFTSet19$/.test(deck.team_code)) return false;
    }
    if (deck.team_code_status !== undefined && deck.team_code_status !== null) {
      if (deck.team_code_status !== "verified" && deck.team_code_status !== "unverified") return false;
    }
  }
  return true;
}

export interface StaticSnapshotLoad {
  payload: TftLiveMetaPayload | null;
  path: string | null;
  reason: string;
}

export async function loadStaticTftLiveMeta(explicitDir?: string | null): Promise<StaticSnapshotLoad> {
  for (const dir of staticSnapshotCandidates(explicitDir)) {
    const file = path.join(dir, TFT_LIVE_META_REL);
    try {
      const text = await fs.readFile(file, "utf8");
      const parsed: unknown = JSON.parse(text);
      if (!isValidTftLiveMetaPayload(parsed)) return { payload: null, path: file, reason: "invalid_schema" };
      return { payload: parsed, path: file, reason: "ok" };
    } catch (err: unknown) {
      const code = (err as { code?: string } | null)?.code;
      if (code === "ENOENT" || code === "ENOTDIR") continue;
      return { payload: null, path: file, reason: "read_error" };
    }
  }
  return { payload: null, path: null, reason: "missing" };
}

// --------------------------------------------------------------------------- #
// 경과 시간 반영 (checked_age_min · is_stale)
// --------------------------------------------------------------------------- #
export function withAge(payload: TftLiveMetaPayload, nowMs: number): TftLiveMetaPayload {
  const age = ageMinutesSince(payload.as_of, nowMs);
  return {
    ...payload,
    checked_age_min: age,
    is_stale: age >= TFT_STALE_AFTER_MIN,
  };
}

// --------------------------------------------------------------------------- #
// OP.GG 공개 HTML 파서 (scripts/sync_tft_meta.py::parse_opgg 포팅)
// --------------------------------------------------------------------------- #
function decodeEntities(text: string): string {
  return text
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&#x27;/g, "'");
}

function textOf(segment: string): string {
  const noScript = segment.replace(/<script[\s\S]*?<\/script>/g, " ");
  const noTags = noScript.replace(/<[^>]+>/g, " ");
  return decodeEntities(noTags).replace(/\s+/g, " ").trim();
}

const OPGG_STAT_RE = /평균 순위 ([\d.]+) 픽률 ([\d.]+) 승률 ([\d.]+)% 순방률 ([\d.]+)% 게임 수 ([\d,]+)/;
const OPGG_DIFF = "(?:쉬움|보통|어려움)";

export function parseOpggHtml(html: string): TftOpggParsed {
  const comps: TftOpggComp[] = [];
  for (const chunk of html.split("<article ").slice(1)) {
    const idMatch = /^id="tft-comp-([0-9a-f]{32})"/.exec(chunk);
    if (!idMatch) continue;
    const end = chunk.indexOf("<article");
    const seg = end > 0 ? chunk.slice(0, end) : chunk;
    const text = textOf(seg);
    const sm = OPGG_STAT_RE.exec(text);
    if (!sm) continue;
    const body = text.includes(">") ? text.slice(text.indexOf(">") + 1).trim() : text;
    const head = body.includes("1st ") ? body.slice(0, body.indexOf("1st ")) : body;
    // JS 정규식의 \b 는 ASCII 기준이라 한글(쉬움·보통·어려움) 뒤에서 성립하지 않는다 — \b 없이 뒤를 잘라낸다.
    const name = head.replace(new RegExp(`\\s+\\d+\\s+${OPGG_DIFF}.*$`), "").trim();

    const units: TftOpggComp["units"] = [];
    for (const b of seg.split('data-slot="tft-avatar" data-tft-frame="avatar"').slice(1)) {
      const nm = /data-tft-frame="name"[^>]*>([^<]+)</.exec(b);
      if (!nm) continue;
      const items: string[] = [];
      const itemRe = /data-tft-frame="item focus"[^>]*aria-label="([^"]+)"/g;
      let im: RegExpExecArray | null;
      while ((im = itemRe.exec(b)) !== null && items.length < 3) {
        items.push(decodeEntities(im[1]));
      }
      units.push({ name: decodeEntities(nm[1]).trim(), star3: b.includes('aria-label="★★★"'), items });
    }
    if (units.length === 0) continue;
    comps.push({
      id: idMatch[1],
      name,
      avg: Number(sm[1]),
      pick: Number(sm[2]),
      win: Number(sm[3]),
      top4: Number(sm[4]),
      games: Number(sm[5].replace(/,/g, "")),
      units,
    });
  }

  const pageText = textOf(html);
  const boards = /분석한 소환사 보드\s*:\s*([\d,]+)/.exec(pageText);
  const plabel = /추천 조합\s*\(패치\s*([0-9.]+[a-z]?)\)/.exec(pageText);
  return {
    patch_label: plabel ? plabel[1] : null,
    analyzed_boards: boards ? Number(boards[1].replace(/,/g, "")) : null,
    comps,
  };
}

// --------------------------------------------------------------------------- #
// OP.GG 라이브 병합 — 정적 스냅샷 덱 + 라이브 조합 통계 → 계약 페이로드
// --------------------------------------------------------------------------- #
function round2(n: number): number {
  return Math.round(n * 100) / 100;
}

function tierFor(avg: number): "S" | "A" {
  return avg < TFT_S_AVG_LIMIT ? "S" : "A";
}

function rankDecks(decks: { id: string; avg: number | null; top4_rate: number | null }[]): Map<string, number> {
  const ordered = [...decks].sort((a, b) => {
    const aa = a.avg === null ? 99 : a.avg;
    const bb = b.avg === null ? 99 : b.avg;
    if (aa !== bb) return aa - bb;
    const at = a.top4_rate === null ? 0 : a.top4_rate;
    const bt = b.top4_rate === null ? 0 : b.top4_rate;
    if (at !== bt) return bt - at;
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });
  const out = new Map<string, number>();
  ordered.forEach((d, i) => out.set(d.id, i + 1));
  return out;
}

function rosterJaccard(deck: TftLiveMetaDeck, comp: TftOpggComp): number {
  const lu = new Set(deck.units);
  const cu = new Set(comp.units.map((u) => u.name));
  let inter = 0;
  for (const n of lu) if (cu.has(n)) inter += 1;
  const union = new Set([...lu, ...cu]).size || 1;
  return inter / union;
}

function findCompForDeck(deck: TftLiveMetaDeck, comps: TftOpggComp[]): { comp: TftOpggComp | null; byId: boolean } {
  const id = typeof deck.comp_id === "string" && deck.comp_id ? deck.comp_id : null;
  if (id) {
    const hit = comps.find((c) => c.id === id);
    if (hit) return { comp: hit, byId: true };
  }
  let best: TftOpggComp | null = null;
  let bestScore = [0, 0, 0];
  for (const c of comps) {
    const score = [rosterJaccard(deck, c), c.games];
    const better =
      score[0] > bestScore[0] ||
      (score[0] === bestScore[0] && score[1] > bestScore[1]);
    if (better) {
      best = c;
      bestScore = [score[0], score[1], 0];
    }
  }
  if (best && bestScore[0] > 0) return { comp: best, byId: false };
  return { comp: null, byId: false };
}

function signWord(delta: number): string {
  if (delta < 0) return `▲${Math.abs(delta).toFixed(2)}`;
  if (delta > 0) return `▼${delta.toFixed(2)}`;
  return "±0.00";
}

function deltaKindFor(prevTier: string | null, tier: string, deltaAvg: number | null, deltaRank: number | null): TftDeltaKind {
  if (prevTier && prevTier !== tier) {
    const score: Record<string, number> = { S: 2, A: 1 };
    return (score[tier] ?? 0) > (score[prevTier] ?? 0) ? "tier_up" : "tier_down";
  }
  if (deltaAvg !== null && deltaAvg !== 0) return deltaAvg < 0 ? "avg_up" : "avg_down";
  if (deltaRank !== null && deltaRank !== 0) return deltaRank > 0 ? "avg_up" : "avg_down";
  return "avg_up";
}

/**
 * 정적 스냅샷(payload)을 뼈대로 OP.GG 라이브 조합 통계를 병합한다.
 * 매칭 실패 덱은 스냅샷 값을 유지하되 prev_(avg·tier)·delta_(avg·rank) 를 null 로 두어 "변동 없음"을 정직하게 표시한다.
 * 매칭 비율이 TFT_LIVE_MIN_MATCH_RATIO 미만이면 수집 실패로 보고 null 을 돌려준다.
 */
export function mergeOpggLive(
  snapshot: TftLiveMetaPayload,
  parsed: TftOpggParsed,
  nowMs: number,
): TftLiveMetaPayload | null {
  if (!parsed.comps || parsed.comps.length === 0) return null;

  const matched: { deck: TftLiveMetaDeck; comp: TftOpggComp; byId: boolean }[] = [];
  for (const deck of snapshot.decks) {
    const found = findCompForDeck(deck, parsed.comps);
    if (found.comp && Number.isFinite(found.comp.avg)) matched.push({ deck, comp: found.comp, byId: found.byId });
  }
  if (matched.length === 0) return null;
  if (matched.length / snapshot.decks.length < TFT_LIVE_MIN_MATCH_RATIO) return null;

  // 델타 기준은 정적 스냅샷의 직전 기준그대로 이어간다(정적 폴백 파일과 같은 의미론).
  //   · 라이브 응답의 prev_avg·prev_tier = 스냅샷의 prev_avg·prev_tier (기준 스냅샷 값)
  //   · 직전 순위 = 스냅샷 순위 + 스냅샷 delta_rank (delta_rank = prev_rank − rank)
  const snapshotRank = rankDecks(snapshot.decks.map((d) => ({ id: d.id, avg: d.avg, top4_rate: d.top4_rate })));
  const prevRankOf = (deck: TftLiveMetaDeck): number | null => {
    const r = snapshotRank.get(deck.id);
    if (r === undefined || deck.delta_rank === null || deck.delta_rank === undefined) return null;
    return r + deck.delta_rank;
  };
  const matchedById = new Map(matched.map((m) => [m.deck.id, m]));
  const nextRank = rankDecks(
    snapshot.decks.map((d) => ({
      id: d.id,
      avg: matchedById.has(d.id) ? round2(matchedById.get(d.id)!.comp.avg) : d.avg,
      top4_rate: matchedById.has(d.id) ? matchedById.get(d.id)!.comp.top4 / 100 : d.top4_rate,
    })),
  );

  const decks: TftLiveMetaDeck[] = [];
  for (const deck of snapshot.decks) {
    const m = matchedById.get(deck.id);
    if (!m) {
      // 매칭 실패 덱은 스냅샷 값 그대로(가짜 수치 0)
      decks.push({ ...deck });
      continue;
    }
    const avg = round2(m.comp.avg);
    const tier = tierFor(avg);
    const prevAvg = deck.prev_avg;
    const deltaAvg = prevAvg === null || prevAvg === undefined ? null : round2(avg - prevAvg);
    const pr = prevRankOf(deck);
    const nr = nextRank.get(deck.id);
    const dr = pr !== null && nr !== undefined ? pr - nr : null;
    decks.push({
      ...deck,
      tier,
      prev_tier: deck.prev_tier,
      avg,
      prev_avg: prevAvg,
      delta_avg: deltaAvg,
      delta_rank: dr,
      games: m.comp.games,
      pick_rate: round4(m.comp.pick / 100),
      top4_rate: round4(m.comp.top4 / 100),
      win_rate: round4(m.comp.win / 100),
      confidence: m.byId ? deck.confidence : "low",
    });
  }

  const snapshotDeltaById = new Map(snapshot.deltas.map((d) => [d.id, d]));
  const deltas: TftLiveMetaDelta[] = [];
  for (const deck of decks) {
    if (deck.is_new) continue;
    const deltaAvg = deck.delta_avg;
    const dr = deck.delta_rank;
    const prevTier = deck.prev_tier;
    const measurable = (deltaAvg !== null && deltaAvg !== undefined && deltaAvg !== 0) ||
      (prevTier !== null && prevTier !== undefined && prevTier !== deck.tier) ||
      (dr !== null && dr !== undefined && dr !== 0);
    // 스냅샷 deltas 에 있던 덱은 수치 변동이 없어도(예: top4·pick 만 변동) 유지한다 — 정적 폴백과 같은 목록.
    if (!measurable && !snapshotDeltaById.has(deck.id)) continue;
    const parts: string[] = [];
    if (deck.prev_avg !== null && deck.prev_avg !== undefined && deltaAvg !== null && deltaAvg !== undefined) {
      parts.push(`평균 ${deck.prev_avg.toFixed(2)} → ${deck.avg!.toFixed(2)} (${signWord(deltaAvg)})`);
    }
    if (dr !== null && dr !== undefined && dr !== 0) {
      const pr = prevRankOf(deck);
      const nr = nextRank.get(deck.id);
      if (pr !== null && nr !== undefined) parts.push(`${pr}위 → ${nr}위`);
    }
    if (prevTier && prevTier !== deck.tier) parts.push(`${prevTier} → ${deck.tier}`);
    if (parts.length === 0) parts.push("변동 없음");
    const fallbackKind = snapshotDeltaById.get(deck.id)?.kind ?? "avg_down";
    deltas.push({
      id: deck.id,
      name_ko: deck.name_ko,
      kind: measurable ? deltaKindFor(prevTier ?? null, deck.tier, deltaAvg ?? null, dr ?? null) : fallbackKind,
      summary: parts.join(" · "),
    });
  }

  const tierCounts: Record<string, number> = {};
  for (const d of decks) tierCounts[d.tier] = (tierCounts[d.tier] ?? 0) + 1;
  const patch = parsed.patch_label || snapshot.patch;
  const boards = parsed.analyzed_boards !== null && parsed.analyzed_boards !== undefined
    ? parsed.analyzed_boards
    : snapshot.boards;

  return {
    schema_version: TFT_LIVE_META_SCHEMA_VERSION,
    source: "opgg-live",
    is_live: true,
    stale_fallback: false,
    is_stale: false,
    patch: String(patch),
    data_dragon_version: snapshot.data_dragon_version,
    region_tier: snapshot.region_tier || TFT_REGION_TIER,
    as_of: formatKstIso(nowMs),
    as_of_kst: formatKstLabel(nowMs),
    checked_age_min: 0,
    delta_baseline_date: snapshot.delta_baseline_date ?? null,
    boards,
    tier_counts: tierCounts,
    decks,
    deltas,
    meta_checked_note:
      `실측 출처 기준 · OP.GG TFT 메타 트렌드 라이브 수집 · Data Dragon ${snapshot.data_dragon_version} · ` +
      `패치 ${patch} · 지역/티어 ${snapshot.region_tier || TFT_REGION_TIER} · 미제공 지표는 null(추정치 0)`,
  };
}

function round4(n: number): number {
  return Math.round(n * 10000) / 10000;
}

// --------------------------------------------------------------------------- #
// 수집 — ① Riot 공식 API 어댑터 ② OP.GG 라이브
// --------------------------------------------------------------------------- #
export interface TftCollectResult {
  payload: TftLiveMetaPayload | null;
  reason: string;
  attempts: string[];
}

const TFT_USER_AGENT =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36 TIERQ-TFT-Meta/246A";

async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  timeoutMs: number,
  fetchImpl: typeof fetch,
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetchImpl(url, { ...init, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

/**
 * RIOT_API_KEY 가 있을 때 먼저 시도하는 공식 Riot TFT API 어댑터.
 *
 * 정직 고지: Riot 공식 TFT API(TFT-League-V1 · TFT-Match-V1 · TFT-Summoner-V1)는
 * "조합별 평균 등수·순방률·승률·픽률" 집계를 제공하지 않는다. 그래서 이 어댑터는
 * 키 유효성·연결을 실제 TFT 리그 엔드포인트로 확인한 뒤, 계약 지표를 만들 수 없으면
 * 추측 대신 null 을 돌려주고 OP.GG 라이브 수집으로 폴백한다(metrics_source 는 항상 실측).
 * 훗날 Riot 이 조합 통계 엔드포인트를 공개하면 이 함수에서 페이로드를 만들어 돌려주면 된다.
 */
export async function collectFromRiotApi(
  apiKey: string,
  _snapshot: TftLiveMetaPayload,
  nowMs: number,
  fetchImpl: typeof fetch = fetch,
): Promise<TftCollectResult> {
  const url = "https://kr.api.riotgames.com/tft/league/v1/challenger?queue=RANKED_TFT";
  try {
    const res = await fetchWithTimeout(
      url,
      { method: "GET", headers: { "X-Riot-Token": apiKey, Accept: "application/json" } },
      TFT_COLLECT_TIMEOUT_MS,
      fetchImpl,
    );
    if (!res.ok) {
      return { payload: null, reason: `riot-http-${res.status}`, attempts: ["riot-api"] };
    }
    await res.text().catch(() => "");
    // 키·연결은 확인됐지만 Riot API 에는 조합별 메타 지표가 없다 — 날조하지 않고 OP.GG 로 넘긴다.
    void nowMs;
    return { payload: null, reason: "riot-api-no-comp-meta", attempts: ["riot-api"] };
  } catch (err: unknown) {
    const name = (err as { name?: string } | null)?.name || "error";
    return { payload: null, reason: `riot-${name === "AbortError" ? "timeout" : "network-error"}`, attempts: ["riot-api"] };
  }
}

export async function collectFromOpgg(
  snapshot: TftLiveMetaPayload,
  nowMs: number,
  fetchImpl: typeof fetch = fetch,
): Promise<TftCollectResult> {
  try {
    const res = await fetchWithTimeout(
      TFT_OPGG_URL,
      { method: "GET", headers: { "User-Agent": TFT_USER_AGENT, Accept: "text/html" } },
      TFT_COLLECT_TIMEOUT_MS,
      fetchImpl,
    );
    if (!res.ok) {
      return { payload: null, reason: `opgg-http-${res.status}`, attempts: ["opgg"] };
    }
    const html = await res.text();
    const parsed = parseOpggHtml(html);
    const merged = mergeOpggLive(snapshot, parsed, nowMs);
    if (!merged) {
      return { payload: null, reason: `opgg-unmatched(comps=${parsed.comps.length})`, attempts: ["opgg"] };
    }
    return { payload: merged, reason: "ok", attempts: ["opgg"] };
  } catch (err: unknown) {
    const name = (err as { name?: string } | null)?.name || "error";
    return {
      payload: null,
      reason: `opgg-${name === "AbortError" ? "timeout" : "network-error"}`,
      attempts: ["opgg"],
    };
  }
}

/** ① Riot(키 있으면) → ② OP.GG 라이브 → 없으면 null(호출부가 직전 유효 스냅샷으로 폴백). */
export async function collectTftMetaLive(
  snapshot: TftLiveMetaPayload,
  env: Record<string, string | undefined>,
  nowMs: number,
  fetchImpl: typeof fetch = fetch,
): Promise<TftCollectResult> {
  const attempts: string[] = [];
  let lastReason = "not-attempted";
  const apiKey = (env.RIOT_API_KEY || "").trim();
  if (apiKey) {
    const riot = await collectFromRiotApi(apiKey, snapshot, nowMs, fetchImpl);
    attempts.push(...riot.attempts);
    if (riot.payload) return { ...riot, attempts };
    lastReason = riot.reason;
  }
  const opgg = await collectFromOpgg(snapshot, nowMs, fetchImpl);
  attempts.push(...opgg.attempts);
  if (opgg.payload) return { payload: opgg.payload, reason: "ok", attempts };
  return { payload: null, reason: `${lastReason};${opgg.reason}`, attempts };
}

// --------------------------------------------------------------------------- #
// 서버 메모리 캐시 + ?fresh=1 쿨다운
// --------------------------------------------------------------------------- #
interface TftMetaCacheState {
  payload: TftLiveMetaPayload | null;
  /** "live" = 마지막 성공 수집이 OP.GG/Riot 라이브 · "static" = 정적 스냅샷만 */
  source: "none" | "live" | "static";
  /** 마지막 라이브 수집 성공 시각(ms). 정적이면 0. */
  fetchedAt: number;
  /** 마지막 수집 시도 시각(ms · 성공·실패 무관). 0 = 시도 없음. */
  lastAttemptAt: number;
  lastAttemptFailed: boolean;
  lastReason: string;
}

const tftMetaCache: TftMetaCacheState = {
  payload: null,
  source: "none",
  fetchedAt: 0,
  lastAttemptAt: 0,
  lastAttemptFailed: false,
  lastReason: "cold",
};

/** 테스트용 캐시 초기화. */
export function resetTftMetaCacheForTests(): void {
  tftMetaCache.payload = null;
  tftMetaCache.source = "none";
  tftMetaCache.fetchedAt = 0;
  tftMetaCache.lastAttemptAt = 0;
  tftMetaCache.lastAttemptFailed = false;
  tftMetaCache.lastReason = "cold";
}

/** 테스트용 캐시 상태 읽기(읽기 전용 스냅샷). */
export function peekTftMetaCacheForTests(): Readonly<TftMetaCacheState> {
  return { ...tftMetaCache };
}

export interface GetTftLiveMetaOptions {
  fresh?: boolean;
  nowMs?: number;
  fetchImpl?: typeof fetch;
  env?: Record<string, string | undefined>;
  /** 테스트용 — 정적 스냅샷을 직접 주입. */
  staticPayload?: TftLiveMetaPayload | null;
  /** 테스트용 — 라이브 수집기 교체. */
  collect?: typeof collectTftMetaLive;
}

export interface GetTftLiveMetaResult {
  payload: TftLiveMetaPayload | null;
  status: TftMetaStatus;
  collected: boolean;
  reason: string;
  /** ?fresh=1 인데 쿨다운이면 남은 초. */
  cooldownRemainingSec: number;
}

/**
 * GET /api/tft/meta 의 본체 — 메모리 캐시(30분) + ?fresh=1 쿨다운(5분) + 실패 시 직전 유효 스냅샷 폴백.
 *
 * 상태
 *   live-fresh      라이브 캐시가 TTL 안 = is_live:true
 *   live-collected  이번 요청에서 라이브 수집 성공 = is_live:true
 *   fresh-cooldown  ?fresh=1 이지만 5분 쿨다운 중 = 직전 유효 스냅샷 그대로
 *   static-snapshot 라이브 수집을 시도하지 않았고 정적 폴백 파일만 있음 = is_live:false · stale_fallback:false
 *   stale-fallback  라이브 수집 실패(또는 쿨다운 중 실패 이력) → 직전 유효 스냅샷 = is_live:false · stale_fallback:true
 */
export async function getTftLiveMeta(opts: GetTftLiveMetaOptions = {}): Promise<GetTftLiveMetaResult> {
  const now = opts.nowMs ?? Date.now();
  const fresh = Boolean(opts.fresh);
  const env = opts.env ?? process.env;
  const fetchImpl = opts.fetchImpl ?? fetch;
  const collect = opts.collect ?? collectTftMetaLive;

  if (!tftMetaCache.payload) {
    let base: TftLiveMetaPayload | null = null;
    if (opts.staticPayload !== undefined) base = opts.staticPayload;
    else base = (await loadStaticTftLiveMeta()).payload;
    if (!base) {
      return { payload: null, status: "static-snapshot", collected: false, reason: "snapshot_unavailable", cooldownRemainingSec: 0 };
    }
    tftMetaCache.payload = base;
    tftMetaCache.source = "static";
    tftMetaCache.fetchedAt = 0;
  }

  const liveAgeMs = now - tftMetaCache.fetchedAt;
  const liveFresh = tftMetaCache.source === "live" && tftMetaCache.fetchedAt > 0 && liveAgeMs < TFT_LIVE_TTL_MS;
  const sinceAttempt = tftMetaCache.lastAttemptAt > 0 ? now - tftMetaCache.lastAttemptAt : Number.POSITIVE_INFINITY;
  const cooldownActive = sinceAttempt < TFT_FRESH_COOLDOWN_MS;
  const cooldownRemainingSec = cooldownActive ? Math.max(1, Math.ceil((TFT_FRESH_COOLDOWN_MS - sinceAttempt) / 1000)) : 0;

  let collected = false;
  let cooldownBlocked = false;

  const wantCollect = fresh ? true : !liveFresh;
  if (wantCollect) {
    if (cooldownActive) {
      cooldownBlocked = fresh;
    } else {
      tftMetaCache.lastAttemptAt = now;
      const res = await collect(tftMetaCache.payload as TftLiveMetaPayload, env, now, fetchImpl);
      if (res.payload) {
        tftMetaCache.payload = res.payload;
        tftMetaCache.source = "live";
        tftMetaCache.fetchedAt = now;
        tftMetaCache.lastAttemptFailed = false;
        tftMetaCache.lastReason = "ok";
        collected = true;
      } else {
        tftMetaCache.lastAttemptFailed = true;
        tftMetaCache.lastReason = res.reason;
      }
    }
  }

  const current = tftMetaCache.payload as TftLiveMetaPayload;
  if (tftMetaCache.source === "live") {
    const ok = !tftMetaCache.lastAttemptFailed;
    const payload = withAge(
      { ...current, source: "opgg-live", is_live: ok, stale_fallback: !ok },
      now,
    );
    const status: TftMetaStatus = collected ? "live-collected" : cooldownBlocked || fresh ? "fresh-cooldown" : "live-fresh";
    return { payload, status, collected, reason: tftMetaCache.lastReason, cooldownRemainingSec };
  }

  // 정적 스냅샷만 있는 상태 (라이브 수집 실패 이력이 있으면 stale_fallback:true)
  const failed = tftMetaCache.lastAttemptFailed;
  const payload = withAge(
    { ...current, source: "static-snapshot", is_live: false, stale_fallback: failed },
    now,
  );
  const status: TftMetaStatus = failed ? "stale-fallback" : "static-snapshot";
  return { payload, status, collected, reason: tftMetaCache.lastReason, cooldownRemainingSec };
}
