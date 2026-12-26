/**
 * 147-A/148-A UGC·제보 API 핸들러 라이브러리 (Next 비의존 · Node 런타임).
 *
 * route.ts 는 이 모듈의 결과를 NextResponse 로 옮기기만 하는 얇은 껍데기다 —
 * 그래서 이 파일은 next/server 를 import 하지 않고, 단위 테스트(Node)가 그대로 실행한다.
 *
 *   POST /api/reports                    → handleReportsPost   (3초 제보 → 시트 draft 대기열 검증)
 *   GET  /api/tips?game=<slug>           → handleTipsList      (한줄 팁 목록 · Feature Flag 403 가드)
 *   POST /api/tips                       → handleTipsCreate    (한줄 팁 등록 · 세션 401 · Flag 403 · 검증 422 · 429 · 409)
 *   POST /api/tips/[id]/helpful          → handleTipHelpful    (도움이 됐어요 · 404 팁 없음 · 403 Flag · 409 중복 추천)
 *
 * Feature Flag 정책 (150-A feature-flags.ts 단일 판정)
 *   · getFeatureGateStatus(game, { feature: "tips" }) 로만 판정한다(fail closed: 기본 전부 잠김).
 *   · 알려진 게임이지만 플래그·KPI 게이트가 닫혀 있으면 **403** `ugc_feature_disabled`
 *     (ugcDisabledResponseBody — 내부 KPI 수치는 응답에 싣지 않는다 · 151-C "UGC 비활성 게임 403").
 *   · 없는 게임 slug 는 **404** `unknown_game`, 없는/비공개 팁은 **404** `tip_not_found`.
 *   · 게이트 판정 근거(kpiByGame 등)는 deps.gateOptions 로 주입한다(151-A 운영 CLI 연결 지점).
 *
 * 신원 (147-A auth-adapter)
 *   · 팁 등록·추천은 신원이 필요하다(401 unauthorized). 운영은 Supabase Auth JWT 검증만 신뢰하고
 *     x-nexa-handle 은 개발(NODE_ENV !== "production")에서만 읽는다.
 *   · 저장소에는 해시만 남긴다: author_hash · voter_hash = hashIdentity(핸들, kind) SHA-256.
 *
 * 저장 (143-A 143a_ugc_tips.sql · 144-A supabase 서비스 클라이언트)
 *   · game_tips / game_tip_votes / game_tip_features 는 service_role 서버 쓰기만 한다.
 *   · Supabase 환경변수가 없으면 안전 폴백: 목록 GET 은 200 + storage "not_configured",
 *     쓰기(POST)는 503 storage_not_configured (5xx 크래시·가짜 성공 없음).
 */
import {
  getSessionHandle,
  type AuthEnvRecord,
  type SessionIdentity,
  type SessionVerifier,
} from "./auth-adapter";
import { getFeatureGateStatus, ugcDisabledResponseBody } from "./feature-flags";
import type { FeatureGateOptions, FeatureGateStatus } from "./feature-flags";
import {
  DAY_WINDOW_SECONDS,
  RATE_LIMIT_PER_DAY,
  RATE_LIMIT_PER_MINUTE,
  REPORT_DRAFT_STATUS,
  buildReportDraft,
  createRateLimiter,
  hashIdentity,
  isKnownGameSlug,
  isPositiveIntText,
  normalizeSpace,
  normalizeSlug,
  reportDedupeKey,
  validateTip,
  type RateLimiter,
  type ReportDraft,
} from "./ugc-guard";

export interface ApiResult {
  status: number;
  body: unknown;
  headers?: Record<string, string>;
}

const NO_STORE: Readonly<Record<string, string>> = { "Cache-Control": "no-store" };

function result(status: number, body: unknown, headers?: Record<string, string>): ApiResult {
  return headers ? { status, body, headers: { ...NO_STORE, ...headers } } : { status, body, headers: { ...NO_STORE } };
}

function methodNotAllowed(allow: string): ApiResult {
  return result(405, { ok: false, error: "method_not_allowed", code: "method_not_allowed" }, { Allow: allow });
}

export const reportsMethodNotAllowed = (): ApiResult => methodNotAllowed("POST");
export const tipsMethodNotAllowed = (): ApiResult => methodNotAllowed("GET, POST");
export const helpfulMethodNotAllowed = (): ApiResult => methodNotAllowed("POST");

// =========================================================================== /api/reports
export const REPORT_MAX_BODY_BYTES = 4096;
export const REPORT_DEDUPE_WINDOW_MS = 10 * 60 * 1000;
export const REPORT_QUEUE_LIMIT = 200;

interface ReportQueueState {
  rows: ReportDraft[];
  seen: Map<string, number>;
}

/** 시트 draft 대기열(서버 인스턴스 메모리). 시트 append(쓰기 권한)는 운영 연결 시 교체 지점. */
const reportQueue: ReportQueueState = { rows: [], seen: new Map() };

export function resetReportQueueForTests(): void {
  reportQueue.rows.length = 0;
  reportQueue.seen.clear();
}

export function reportQueueSize(): number {
  return reportQueue.rows.length;
}

export interface ReportsHandlerDeps {
  /** 현재 시각(ms) 주입 — 테스트 결정론용. 기본 Date.now(). */
  nowMs?: number;
}

function reportValidationStatus(code: string): number {
  switch (code) {
    case "invalid_body":
    case "invalid_game":
    case "invalid_device_hash":
      return 400;
    default:
      return 422;
  }
}

/**
 * POST /api/reports — 0건 검색·오류 3초 제보.
 * body: { game, query | title, note? | body?, deviceHash | device_hash } (ReportModal payload 동의어 허용)
 * 응답: 202 접수(draft 대기열) · 200 duplicate(같은 기기·게임·검색어 중복 — 새 행 없음)
 *       400 잘못된 요청 · 413 본문 초과 · 422 검증 실패(PII 경고 포함) · 405 그 외 메서드
 */
export async function handleReportsPost(
  request: Request,
  deps: ReportsHandlerDeps = {},
): Promise<ApiResult> {
  let rawText: string;
  try {
    rawText = await request.text();
  } catch {
    return result(400, { ok: false, error: "unreadable_body", code: "unreadable_body" });
  }
  if (rawText.length > REPORT_MAX_BODY_BYTES) {
    return result(413, { ok: false, error: "payload_too_large", code: "payload_too_large" });
  }
  let payload: unknown;
  try {
    payload = JSON.parse(rawText);
  } catch {
    return result(400, { ok: false, error: "invalid_json", code: "invalid_json" });
  }

  const nowMs = typeof deps.nowMs === "number" ? deps.nowMs : Date.now();
  const built = buildReportDraft(payload, nowMs);
  if (!built.ok) {
    const body: Record<string, unknown> = { ok: false, error: built.code, code: built.code };
    if (built.field) body.field = built.field;
    if (built.warning) body.warning = built.warning;
    return result(reportValidationStatus(built.code), body);
  }

  const draft = built.draft;
  const key = reportDedupeKey(draft);
  for (const [seenKey, at] of Array.from(reportQueue.seen.entries())) {
    if (nowMs - at > REPORT_DEDUPE_WINDOW_MS) reportQueue.seen.delete(seenKey);
  }
  const previous = reportQueue.seen.get(key);
  if (previous !== undefined && nowMs - previous <= REPORT_DEDUPE_WINDOW_MS) {
    return result(200, {
      ok: true,
      status: REPORT_DRAFT_STATUS,
      duplicate: true,
      queued: false,
      draft,
      storage: "sheet_draft_queue",
      queue_size: reportQueue.rows.length,
    });
  }

  if (reportQueue.rows.length >= REPORT_QUEUE_LIMIT) reportQueue.rows.shift();
  reportQueue.rows.push(draft);
  reportQueue.seen.set(key, nowMs);
  return result(202, {
    ok: true,
    status: REPORT_DRAFT_STATUS,
    duplicate: false,
    queued: true,
    draft,
    storage: "sheet_draft_queue",
    queue_size: reportQueue.rows.length,
  });
}

// =========================================================================== 팁 저장소 (143-A game_tips / game_tip_votes)
export interface StoredTip {
  id: number;
  game_slug: string;
  body: string;
  status: string;
  helpful_count: number;
  created_at: string;
}

export interface TipVoteResult {
  ok: boolean;
  duplicate: boolean;
  helpfulCount: number;
  error?: string;
}

export interface TipsStore {
  configured: boolean;
  listPublished(game: string, limit: number): Promise<StoredTip[]>;
  getPublished(id: number): Promise<StoredTip | null>;
  insertTip(input: { game_slug: string; body: string; author_hash: string }): Promise<{
    ok: boolean;
    tip?: StoredTip;
    error?: string;
  }>;
  countRecentTips(authorHash: string, sinceIso: string): Promise<number>;
  findDuplicateTip(authorHash: string, body: string, sinceIso: string): Promise<boolean>;
  addVote(tipId: number, voterHash: string): Promise<TipVoteResult>;
  countRecentVotes(voterHash: string, sinceIso: string): Promise<number>;
}

/** Supabase 미연결 안전 폴백 — 목록은 빈 배열, 쓰기는 실패(가짜 성공 금지). */
export const unconfiguredTipsStore: TipsStore = {
  configured: false,
  async listPublished(): Promise<StoredTip[]> {
    return [];
  },
  async getPublished(): Promise<StoredTip | null> {
    return null;
  },
  async insertTip(): Promise<{ ok: boolean; tip?: StoredTip; error?: string }> {
    return { ok: false, error: "storage_not_configured" };
  },
  async countRecentTips(): Promise<number> {
    return 0;
  },
  async findDuplicateTip(): Promise<boolean> {
    return false;
  },
  async addVote(): Promise<TipVoteResult> {
    return { ok: false, duplicate: false, helpfulCount: 0, error: "storage_not_configured" };
  },
  async countRecentVotes(): Promise<number> {
    return 0;
  },
};

const TIP_COLUMNS = "id, game_slug, body, status, helpful_count, created_at";

/**
 * Supabase service_role 저장소 — 144-A `@/lib/supabase/service` 의 createServiceClient() 를
 * 동적 import 로 가져온다. 환경변수 미설정·모듈 부재면 unconfiguredTipsStore 로 폴백한다.
 */
export async function createSupabaseTipsStore(): Promise<TipsStore> {
  try {
    const mod = await import("./supabase/service");
    const client = mod.createServiceClient();

    async function readHelpful(tipId: number): Promise<number> {
      try {
        const { data } = await client
          .from("game_tips")
          .select("helpful_count")
          .eq("id", tipId)
          .maybeSingle();
        const row = data as { helpful_count?: number } | null;
        return typeof row?.helpful_count === "number" ? row.helpful_count : 0;
      } catch {
        return 0;
      }
    }

    return {
      configured: true,
      async listPublished(game: string, limit: number): Promise<StoredTip[]> {
        try {
          const { data, error } = await client
            .from("game_tips")
            .select(TIP_COLUMNS)
            .eq("game_slug", game)
            .eq("status", "published")
            .order("helpful_count", { ascending: false })
            .order("created_at", { ascending: false })
            .limit(limit);
          if (error || !Array.isArray(data)) return [];
          return data as StoredTip[];
        } catch {
          return [];
        }
      },
      async getPublished(id: number): Promise<StoredTip | null> {
        try {
          const { data, error } = await client
            .from("game_tips")
            .select(TIP_COLUMNS)
            .eq("id", id)
            .eq("status", "published")
            .maybeSingle();
          if (error || !data) return null;
          return data as StoredTip;
        } catch {
          return null;
        }
      },
      async insertTip(input): Promise<{ ok: boolean; tip?: StoredTip; error?: string }> {
        try {
          const { data, error } = await client
            .from("game_tips")
            .insert({
              game_slug: input.game_slug,
              body: input.body,
              author_hash: input.author_hash,
              status: "pending",
            })
            .select(TIP_COLUMNS)
            .single();
          if (error || !data) return { ok: false, error: error?.code ?? "insert_failed" };
          return { ok: true, tip: data as StoredTip };
        } catch {
          return { ok: false, error: "insert_failed" };
        }
      },
      async countRecentTips(authorHash: string, sinceIso: string): Promise<number> {
        try {
          const { count, error } = await client
            .from("game_tips")
            .select("id", { count: "exact", head: true })
            .eq("author_hash", authorHash)
            .gte("created_at", sinceIso);
          if (error) return 0;
          return typeof count === "number" ? count : 0;
        } catch {
          return 0;
        }
      },
      async findDuplicateTip(authorHash: string, body: string, sinceIso: string): Promise<boolean> {
        try {
          const { count, error } = await client
            .from("game_tips")
            .select("id", { count: "exact", head: true })
            .eq("author_hash", authorHash)
            .eq("body", body)
            .gte("created_at", sinceIso);
          if (error) return false;
          return typeof count === "number" && count > 0;
        } catch {
          return false;
        }
      },
      async addVote(tipId: number, voterHash: string): Promise<TipVoteResult> {
        try {
          const { error } = await client
            .from("game_tip_votes")
            .insert({ tip_id: tipId, voter_hash: voterHash });
          if (error) {
            if (error.code === "23505") {
              return { ok: true, duplicate: true, helpfulCount: await readHelpful(tipId) };
            }
            return { ok: false, duplicate: false, helpfulCount: 0, error: error.code ?? "insert_failed" };
          }
          return { ok: true, duplicate: false, helpfulCount: await readHelpful(tipId) };
        } catch {
          return { ok: false, duplicate: false, helpfulCount: 0, error: "insert_failed" };
        }
      },
      async countRecentVotes(voterHash: string, sinceIso: string): Promise<number> {
        try {
          const { count, error } = await client
            .from("game_tip_votes")
            .select("id", { count: "exact", head: true })
            .eq("voter_hash", voterHash)
            .gte("created_at", sinceIso);
          if (error) return 0;
          return typeof count === "number" ? count : 0;
        } catch {
          return 0;
        }
      },
    };
  } catch {
    return unconfiguredTipsStore;
  }
}

// =========================================================================== /api/tips
export const TIP_MAX_BODY_BYTES = 2048;
export const TIPS_DEFAULT_LIMIT = 20;
export const TIPS_MAX_LIMIT = 50;

const defaultTipsLimiter: RateLimiter = createRateLimiter();

export function resetTipsRateLimiterForTests(): void {
  defaultTipsLimiter.reset();
}

export interface TipsHandlerDeps {
  store?: TipsStore;
  env?: AuthEnvRecord;
  verifier?: SessionVerifier | null;
  /** 현재 시각(초). 기본 Math.floor(Date.now() / 1000). */
  nowSec?: () => number;
  rateLimiter?: RateLimiter;
  /** getFeatureGateStatus 에 얹을 추가 판정 근거(151-A 운영 CLI 연결 지점 — kpiByGame 등). */
  gateOptions?: Partial<FeatureGateOptions>;
}

interface TipsContext {
  store: TipsStore;
  nowSec: number;
  limiter: RateLimiter;
  gateOptions: FeatureGateOptions;
  env?: AuthEnvRecord;
  verifier?: SessionVerifier | null;
}

async function resolveTipsContext(deps: TipsHandlerDeps): Promise<TipsContext> {
  const store = deps.store ?? (await createSupabaseTipsStore());
  const gateOptions: FeatureGateOptions = { feature: "tips", ...(deps.gateOptions ?? {}) };
  if (deps.env && gateOptions.env === undefined) gateOptions.env = deps.env;
  if (gateOptions.feature === undefined) gateOptions.feature = "tips";
  return {
    store,
    nowSec: deps.nowSec ? deps.nowSec() : Math.floor(Date.now() / 1000),
    limiter: deps.rateLimiter ?? defaultTipsLimiter,
    gateOptions,
    env: deps.env,
    verifier: deps.verifier,
  };
}

function disabledGateResponse(gate: FeatureGateStatus): ApiResult {
  return result(403, ugcDisabledResponseBody(gate));
}

function gateFor(game: string, ctx: TipsContext): ApiResult | null {
  const gate = getFeatureGateStatus(game, { ...ctx.gateOptions, feature: "tips" });
  if (gate.enabled) return null;
  return disabledGateResponse(gate);
}

function publicTip(tip: StoredTip): { id: string; text: string; helpful: number; createdAt: string } {
  return { id: String(tip.id), text: tip.body, helpful: tip.helpful_count ?? 0, createdAt: tip.created_at };
}

/**
 * GET /api/tips?game=<slug>&limit=<1..50>
 *   400 invalid_game(형식) · 404 unknown_game(모르는 게임) · 403 ugc_feature_disabled · 200
 */
export async function handleTipsList(request: Request, deps: TipsHandlerDeps = {}): Promise<ApiResult> {
  const url = new URL(request.url);
  const rawGame = url.searchParams.get("game");
  const game = normalizeSlug(rawGame);
  if (!game) return result(400, { ok: false, error: "invalid_game", code: "invalid_game" });
  if (!isKnownGameSlug(game)) return result(404, { ok: false, error: "unknown_game", code: "unknown_game" });

  const ctx = await resolveTipsContext(deps);
  const blocked = gateFor(game, ctx);
  if (blocked) return blocked;

  const rawLimit = url.searchParams.get("limit");
  let limit = TIPS_DEFAULT_LIMIT;
  if (rawLimit !== null && /^[0-9]{1,3}$/.test(rawLimit)) {
    limit = Math.min(TIPS_MAX_LIMIT, Math.max(1, Number(rawLimit)));
  }
  const tips = ctx.store.configured ? await ctx.store.listPublished(game, limit) : [];
  return result(200, {
    ok: true,
    game,
    feature: "tips",
    tips: tips.map(publicTip),
    storage: ctx.store.configured ? "supabase" : "not_configured",
  });
}

/**
 * POST /api/tips — 한줄 팁 등록(pending 검수 대기).
 * body: { game, text | body | tip }
 *   400 invalid_json/invalid_game · 413 · 401 unauthorized(세션 없음, 운영은 x-nexa-handle 무시)
 *   403 ugc_feature_disabled · 422 invalid_tip(code=empty|too_long|control_chars|xss|pii|banned_word)
 *   429 rate_limited(분당 3 · 일당 10) · 409 duplicate_tip · 503 storage_not_configured · 201
 */
export async function handleTipsCreate(request: Request, deps: TipsHandlerDeps = {}): Promise<ApiResult> {
  let rawText: string;
  try {
    rawText = await request.text();
  } catch {
    return result(400, { ok: false, error: "unreadable_body", code: "unreadable_body" });
  }
  if (rawText.length > TIP_MAX_BODY_BYTES) {
    return result(413, { ok: false, error: "payload_too_large", code: "payload_too_large" });
  }
  let payload: unknown;
  try {
    payload = JSON.parse(rawText);
  } catch {
    return result(400, { ok: false, error: "invalid_json", code: "invalid_json" });
  }
  if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
    return result(400, { ok: false, error: "invalid_body", code: "invalid_body" });
  }
  const body = payload as Record<string, unknown>;
  const game = normalizeSlug(body.game);
  if (!game) return result(400, { ok: false, error: "invalid_game", code: "invalid_game" });
  if (!isKnownGameSlug(game)) return result(404, { ok: false, error: "unknown_game", code: "unknown_game" });

  const session: SessionIdentity = await getSessionHandle(request, { env: ctxEnv(deps), verifier: deps.verifier });
  if (session.handle === null) {
    return result(401, {
      ok: false,
      error: "unauthorized",
      code: "unauthorized",
      feature: "tips",
      dev_header_ignored: session.devHeaderIgnored,
    });
  }

  const ctx = await resolveTipsContext(deps);
  const blocked = gateFor(game, ctx);
  if (blocked) return blocked;

  // 143-A `check_submission()` 와 같게 모든 시도를 먼저 레이트 리밋 창에 기록한다(내용 검사 전).
  const authorHash = hashIdentity(session.handle, "tip-author");
  const decision = ctx.limiter.check(authorHash, ctx.nowSec);
  if (!decision.allowed) {
    return result(
      429,
      { ok: false, error: "rate_limited", code: decision.reason ?? "rate_limited", retry_after_s: decision.retryAfterSec },
      { "Retry-After": String(decision.retryAfterSec) },
    );
  }
  ctx.limiter.record(authorHash, ctx.nowSec);

  const rawTextValue = body.text !== undefined ? body.text : body.body !== undefined ? body.body : body.tip;
  const validated = validateTip(rawTextValue);
  if (!validated.ok || validated.value === null) {
    return result(422, {
      ok: false,
      error: "invalid_tip",
      code: validated.reason ?? "invalid_tip",
      violations: validated.violations,
    });
  }
  const cleanText = validated.value;

  if (!ctx.store.configured) {
    return result(503, { ok: false, error: "storage_not_configured", code: "storage_not_configured" });
  }

  const sinceIso = new Date((ctx.nowSec - DAY_WINDOW_SECONDS) * 1000).toISOString();
  if ((await ctx.store.countRecentTips(authorHash, sinceIso)) >= RATE_LIMIT_PER_DAY) {
    return result(
      429,
      { ok: false, error: "rate_limited", code: "rate_limit_day", retry_after_s: DAY_WINDOW_SECONDS },
      { "Retry-After": String(DAY_WINDOW_SECONDS) },
    );
  }
  if (await ctx.store.findDuplicateTip(authorHash, cleanText, sinceIso)) {
    return result(409, { ok: false, error: "duplicate_tip", code: "duplicate_tip" });
  }

  const inserted = await ctx.store.insertTip({ game_slug: game, body: cleanText, author_hash: authorHash });
  if (!inserted.ok || !inserted.tip) {
    return result(500, { ok: false, error: "insert_failed", code: "insert_failed" });
  }
  return result(201, {
    ok: true,
    tip: { ...publicTip(inserted.tip), game, status: inserted.tip.status ?? "pending" },
  });
}

function ctxEnv(deps: TipsHandlerDeps): AuthEnvRecord | undefined {
  return deps.env;
}

/**
 * POST /api/tips/[id]/helpful — "도움이 됐어요" 1회 추천(중복 추천 409).
 *   400 invalid_tip_id · 401 unauthorized · 404 tip_not_found · 403 ugc_feature_disabled
 *   409 already_voted(중복 추천 — UNIQUE(tip_id, voter_hash)) · 429 rate_limited · 503 storage_not_configured · 200
 */
export async function handleTipHelpful(
  request: Request,
  rawId: string,
  deps: TipsHandlerDeps = {},
): Promise<ApiResult> {
  if (!isPositiveIntText(rawId)) {
    return result(400, { ok: false, error: "invalid_tip_id", code: "invalid_tip_id" });
  }
  const tipId = Number(rawId);
  if (!Number.isSafeInteger(tipId) || tipId <= 0) {
    return result(400, { ok: false, error: "invalid_tip_id", code: "invalid_tip_id" });
  }

  const session = await getSessionHandle(request, { env: ctxEnv(deps), verifier: deps.verifier });
  if (session.handle === null) {
    return result(401, {
      ok: false,
      error: "unauthorized",
      code: "unauthorized",
      feature: "tips",
      dev_header_ignored: session.devHeaderIgnored,
    });
  }

  const ctx = await resolveTipsContext(deps);
  if (!ctx.store.configured) {
    return result(503, { ok: false, error: "storage_not_configured", code: "storage_not_configured" });
  }
  const tip = await ctx.store.getPublished(tipId);
  if (!tip) return result(404, { ok: false, error: "tip_not_found", code: "tip_not_found" });

  const blocked = gateFor(tip.game_slug, ctx);
  if (blocked) return blocked;

  const voterHash = hashIdentity(session.handle, "tip-voter");
  const sinceIso = new Date((ctx.nowSec - 60) * 1000).toISOString();
  if ((await ctx.store.countRecentVotes(voterHash, sinceIso)) >= RATE_LIMIT_PER_MINUTE) {
    return result(
      429,
      { ok: false, error: "rate_limited", code: "rate_limit_minute", retry_after_s: 60 },
      { "Retry-After": "60" },
    );
  }

  const voted = await ctx.store.addVote(tipId, voterHash);
  if (!voted.ok) {
    return result(500, { ok: false, error: "vote_failed", code: "vote_failed" });
  }
  if (voted.duplicate) {
    return result(409, {
      ok: false,
      error: "already_voted",
      code: "already_voted",
      helpful: voted.helpfulCount,
    });
  }
  return result(200, { ok: true, tipId: String(tipId), helpful: voted.helpfulCount, duplicate: false });
}

/** 테스트·진단용 — 입력 정규화 확인(문서 계약). */
export function describeUnknownNormalize(value: unknown): string {
  return normalizeSpace(value) ?? "";
}
