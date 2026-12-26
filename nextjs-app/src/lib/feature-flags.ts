/**
 * 150-A — 1차 KPI · Feature Flag(`ugc_enabled_games`) 격리 계약 (단일 판정/차단 헬퍼).
 *
 * 1차 검증 KPI (143-A `scripts/evaluate_kpi_gate.py` 와 같은 임계치·경계)
 *   · 첫 검색 브라우저 >= 200  (199 FAIL / 200 PASS)
 *   · 14일 KST 재검색률 >= 15.0% (14.9 FAIL / 15.0 PASS)
 *   · 측정값 없음 · 비수치 · NaN/Inf · 비율 0~100 밖 → PENDING_DATA (차단)
 *
 * 격리 대상 (선택 오픈)
 *   · `tips`    — 한줄 팁 UGC (PR #262 / 143-A `game_tip_features`)
 *   · `lfg`     — 목적 기반 파티 LFG (PR #265 / 144-A `lfg_posts`)
 *   · `profile` — 게이머 프로필 (PR #265 / 144-A `gamer_profiles`)
 *   · `overlay` — 경량 오버레이 API (PR #264 / 146-A, 지원 게임 tft·lol·silver-palace)
 *
 * 판정식 (모두 충족해야 열린다 — fail closed)
 *   enabled(game, feature) =
 *        feature 가 알려진 기능
 *     AND feature 가 그 게임을 지원(overlay 는 3게임만)
 *     AND game 이 `ugc_enabled_games`(환경변수 또는 DB) 목록에 선택됨
 *     AND 그 게임의 1차 KPI 2개가 모두 PASS
 *
 * `ugc_enabled_games` (기본값 = 비어 있음 → 전부 비활성 `[]`)
 *   · 환경변수 `ugc_enabled_games` (쉼표 구분 게임 slug, 예: `ugc_enabled_games=tft,lol`)
 *     또는 DB `game_tip_features.feature_enabled = true` 목록을 `dbEnabledGames` 로 넘긴다.
 *   · 우선순위: 명시 `enabledGames` > 환경변수 > `dbEnabledGames` > 없음(`[]`).
 *     환경변수를 빈 문자열 `ugc_enabled_games=` 로 두면 "설정됨 = []" 으로 보아 전부 잠긴다(즉시 킬 스위치).
 *   · 이 파일은 서버 전용이다. `NEXT_PUBLIC_` 접두를 쓰지 않는다(브라우저 번들에 목록을 싣지 않는다).
 *
 * 이 모듈은 외부 의존성이 없다(Next.js·Supabase·네트워크 import 0) — 라우트 핸들러·서버 컴포넌트·
 * 테스트가 그대로 import 해 쓴다.
 */

export type UgcFeature = "tips" | "lfg" | "profile" | "overlay";

export type KpiDecision = "PASS" | "FAIL" | "PENDING_DATA";

export type FeatureGateReason =
  | "enabled"
  | "flag_disabled"
  | "kpi_fail"
  | "kpi_pending"
  | "invalid_game"
  | "unknown_feature"
  | "feature_unsupported";

export type UgcEnabledGamesSource = "explicit" | "env" | "db" | "none";

export type EnvRecord = Readonly<Record<string, string | undefined>>;

/** 직접 측정값(요약 JSON) 또는 143-A 판정 리포트의 게임 항목 형태. */
export type KpiMetricsInput = {
  firstSearchBrowsers?: number | null;
  researchRate14dPct?: number | null;
  first_search_browsers?: number | null;
  research_rate_14d_pct?: number | null;
  decision?: string | null;
  kpi_decision?: string | null;
  ugc_open_eligible?: boolean | null;
};

/** 143-A `evaluate_kpi_gate.py --format json` 의 `kpis.<metric>` 항목. */
export type EvaluatorKpiEntry = {
  value?: number | null;
  decision?: string | null;
};

/** 143-A 판정 리포트 `games[<slug>]` 항목. */
export type EvaluatorGameReport = {
  slug?: string;
  decision?: string | null;
  kpi_decision?: string | null;
  ugc_open_eligible?: boolean | null;
  kpis?: {
    first_search_browsers?: EvaluatorKpiEntry | null;
    research_rate_14d_pct?: EvaluatorKpiEntry | null;
  } | null;
};

/** 143-A 판정 리포트 `--format json` 전체(필요한 필드만). */
export type EvaluatorReport = {
  schema?: string;
  games?: Record<string, EvaluatorGameReport | null> | null;
  summary?: { ugc_open_eligible?: string[] } | null;
};

export type GameKpiInput = KpiMetricsInput | EvaluatorGameReport | null | undefined;

export type GameKpiGate = {
  firstSearchBrowsers: number | null;
  researchRate14dPct: number | null;
  firstSearchBrowsersPass: boolean;
  researchRatePass: boolean;
  decision: KpiDecision;
};

export type FeatureGateStatus = {
  feature: string;
  game: string;
  enabled: boolean;
  flagListed: boolean;
  flagSource: UgcEnabledGamesSource;
  kpiDecision: KpiDecision;
  kpi: GameKpiGate;
  reason: FeatureGateReason;
};

export type UgcEnabledGamesResolution = {
  games: string[];
  source: UgcEnabledGamesSource;
};

export type FeatureGateOptions = {
  /** 기본 "tips". */
  feature?: UgcFeature | string;
  /** 환경변수 소스(기본: process.env). 테스트 주입용. */
  env?: EnvRecord;
  /** 명시 목록(최우선). 예: 운영자 킬 스위치. */
  enabledGames?: readonly string[] | null;
  /** DB(`game_tip_features.feature_enabled = true`)에서 읽은 게임 목록. */
  dbEnabledGames?: readonly string[] | null;
  /** 게임 slug → 1차 KPI 측정값 또는 143-A 게임 리포트. */
  kpiByGame?: Readonly<Record<string, GameKpiInput>> | null;
  /** 143-A 판정 리포트 JSON 전체(`--format json` 결과). */
  kpiReport?: EvaluatorReport | null;
};

export type UgcDisabledResponseBody = {
  ok: false;
  error: "ugc_feature_disabled";
  code: "ugc_feature_disabled";
  feature: string;
  game: string;
  reason: FeatureGateReason;
};

/** `assertUgcFeatureEnabled` 가 던지는 차단 오류 — 라우트에서 status 404 로 응답한다. */
export interface UgcFeatureDisabledError extends Error {
  code: "ugc_feature_disabled";
  status: 404;
  game: string;
  feature: string;
  reason: FeatureGateReason;
  gate: FeatureGateStatus;
}

// --------------------------------------------------------------------------- 상수 (런타임 시작)
export const UGC_ENABLED_GAMES_ENV = "ugc_enabled_games";
export const UGC_ENABLED_GAMES_ENV_ALIASES: readonly string[] = ["ugc_enabled_games", "UGC_ENABLED_GAMES"];

/** 1차 검증 KPI 임계치 — 143-A `evaluate_kpi_gate.py` 와 동일(모두 >=). */
export const KPI_THRESHOLDS = {
  firstSearchBrowsers: 200,
  researchRate14dPct: 15.0,
} as const;

export const KPI_WINDOW_DAYS = 14;
export const KPI_TIMEZONE = "Asia/Seoul";

export const UGC_FEATURES: readonly UgcFeature[] = ["tips", "lfg", "profile", "overlay"];

/** 기능별 연결 PR·출처. */
export const UGC_FEATURE_SOURCES = {
  tips: { pr: 262, task: "143-A", label: "한줄 팁 UGC" },
  lfg: { pr: 265, task: "144-A", label: "목적 기반 파티 LFG" },
  profile: { pr: 265, task: "144-A", label: "게이머 프로필" },
  overlay: { pr: 264, task: "146-A", label: "경량 오버레이 API" },
} as const;

/** 146-A 오버레이 API 지원 게임(그 외 게임은 overlay 기능 대상이 아니다). */
export const OVERLAY_SUPPORTED_GAMES: readonly string[] = ["tft", "lol", "silver-palace"];

const GAME_SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const DEFAULT_FEATURE = "tips";

export class UgcFeatureDisabledError extends Error {
  code = "ugc_feature_disabled" as const;
  status = 404 as const;

  constructor(game: string, feature: string, reason: FeatureGateReason, gate: FeatureGateStatus) {
    super(`ugc_feature_disabled: feature=${feature} game=${game || "(invalid)"} reason=${reason}`);
    this.name = "UgcFeatureDisabledError";
    this.game = game;
    this.feature = feature;
    this.reason = reason;
    this.gate = gate;
  }
}

// --------------------------------------------------------------------------- 환경변수 · 목록
function getRuntimeEnv(): EnvRecord {
  if (typeof process === "undefined" || !process || !process.env) {
    return {};
  }
  return process.env;
}

/** 게임 slug 정규화 — trim · 소문자 · `^[a-z0-9]+(?:-[a-z0-9]+)*$` 만 통과, 아니면 `""`. */
export function normalizeGameSlug(value: unknown): string {
  if (typeof value !== "string") return "";
  const slug = value.trim().toLowerCase();
  return GAME_SLUG_PATTERN.test(slug) ? slug : "";
}

/** `ugc_enabled_games` 문자열(쉼표 구분) 또는 배열 → 정규화·중복 제거·정렬된 slug 배열. 없으면 `[]`. */
export function parseUgcEnabledGames(raw: unknown): string[] {
  let parts: unknown[] = [];
  if (typeof raw === "string") {
    parts = raw.split(",");
  } else if (Array.isArray(raw)) {
    parts = raw;
  } else {
    return [];
  }
  const seen: Record<string, boolean> = {};
  const out: string[] = [];
  for (const part of parts) {
    const slug = normalizeGameSlug(part);
    if (!slug || seen[slug] === true) continue;
    seen[slug] = true;
    out.push(slug);
  }
  out.sort();
  return out;
}

/** 환경변수에서만 읽는다. 키가 문자열로 존재하면(빈 문자열 포함) "env" 소스다. 없으면 `[]` · "none". */
export function readUgcEnabledGames(env: EnvRecord = getRuntimeEnv()): UgcEnabledGamesResolution {
  for (const name of UGC_ENABLED_GAMES_ENV_ALIASES) {
    const value = env ? env[name] : undefined;
    if (typeof value === "string") {
      return { games: parseUgcEnabledGames(value), source: "env" };
    }
  }
  return { games: [], source: "none" };
}

/** 우선순위: 명시 `enabledGames` > 환경변수 > `dbEnabledGames` > 없음(`[]`). */
export function resolveUgcEnabledGames(options: FeatureGateOptions = {}): UgcEnabledGamesResolution {
  if (Array.isArray(options.enabledGames)) {
    return { games: parseUgcEnabledGames(options.enabledGames), source: "explicit" };
  }
  const env = options.env ? options.env : getRuntimeEnv();
  const fromEnv = readUgcEnabledGames(env);
  if (fromEnv.source === "env") return fromEnv;
  if (Array.isArray(options.dbEnabledGames)) {
    return { games: parseUgcEnabledGames(options.dbEnabledGames), source: "db" };
  }
  return { games: [], source: "none" };
}

// --------------------------------------------------------------------------- 1차 KPI 판정
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toFiniteNumber(value: unknown): number | null {
  if (typeof value !== "number") return null;
  return Number.isFinite(value) ? value : null;
}

function decideMetric(value: number | null, threshold: number): KpiDecision {
  if (value === null) return "PENDING_DATA";
  return value >= threshold ? "PASS" : "FAIL";
}

function normalizeDecision(value: unknown): KpiDecision | null {
  if (value === "PASS" || value === "FAIL" || value === "PENDING_DATA") return value;
  return null;
}

function makePendingKpiGate(): GameKpiGate {
  return {
    firstSearchBrowsers: null,
    researchRate14dPct: null,
    firstSearchBrowsersPass: false,
    researchRatePass: false,
    decision: "PENDING_DATA",
  };
}

/**
 * 게임 1종의 1차 KPI 게이트를 판정한다. 임계치·경계는 143-A 와 동일(>=).
 * 143-A 리포트(`kpis.<metric>.value`·`decision`)와 요약 측정값을 모두 받는다.
 * 수치는 이 함수가 다시 계산하고, 143-A `decision` 이 더 보수적이면(FAIL/PENDING_DATA) 그쪽을 따른다.
 */
export function evaluateGameKpi(input: GameKpiInput): GameKpiGate {
  if (!isRecord(input)) return makePendingKpiGate();
  const source: Record<string, unknown> = input;
  let browsersRaw: unknown = null;
  let rateRaw: unknown = null;

  const kpis = isRecord(source.kpis) ? source.kpis : null;
  if (kpis) {
    const browsersEntry = isRecord(kpis.first_search_browsers) ? kpis.first_search_browsers : null;
    const rateEntry = isRecord(kpis.research_rate_14d_pct) ? kpis.research_rate_14d_pct : null;
    browsersRaw = browsersEntry ? browsersEntry.value : null;
    rateRaw = rateEntry ? rateEntry.value : null;
  } else {
    browsersRaw = source.firstSearchBrowsers !== undefined && source.firstSearchBrowsers !== null
      ? source.firstSearchBrowsers
      : source.first_search_browsers;
    rateRaw = source.researchRate14dPct !== undefined && source.researchRate14dPct !== null
      ? source.researchRate14dPct
      : source.research_rate_14d_pct;
  }

  const browsers = toFiniteNumber(browsersRaw);
  let rate = toFiniteNumber(rateRaw);
  // 0~100 밖의 비율은 측정 오류 — 수치로 인정하지 않는다(143-A 와 동일).
  if (rate !== null && (rate < 0 || rate > 100)) rate = null;

  const browsersDecision = decideMetric(browsers, KPI_THRESHOLDS.firstSearchBrowsers);
  const rateDecision = decideMetric(rate, KPI_THRESHOLDS.researchRate14dPct);
  let decision: KpiDecision = "PASS";
  if (browsersDecision === "FAIL" || rateDecision === "FAIL") {
    decision = "FAIL";
  } else if (browsersDecision === "PENDING_DATA" || rateDecision === "PENDING_DATA") {
    decision = "PENDING_DATA";
  }

  const evaluatorDecision = normalizeDecision(
    source.decision !== undefined && source.decision !== null ? source.decision : source.kpi_decision,
  );
  if (evaluatorDecision === "FAIL") {
    decision = "FAIL";
  } else if (evaluatorDecision === "PENDING_DATA" && decision !== "FAIL") {
    decision = "PENDING_DATA";
  }
  if (source.ugc_open_eligible === false && decision === "PASS") {
    decision = "PENDING_DATA";
  }

  return {
    firstSearchBrowsers: browsers,
    researchRate14dPct: rate,
    firstSearchBrowsersPass: browsersDecision === "PASS",
    researchRatePass: rateDecision === "PASS",
    decision,
  };
}

/** 143-A 판정 리포트 JSON(`games`) → `kpiByGame` 로 넘길 수 있는 평면 객체. 없으면 `{}`. */
export function kpiByGameFromReport(report: EvaluatorReport | null | undefined): Record<string, GameKpiInput> {
  const out: Record<string, GameKpiInput> = {};
  if (!report || !report.games) return out;
  const games = report.games;
  for (const slug of Object.keys(games)) {
    out[slug] = games[slug];
  }
  return out;
}

function resolveKpiInput(game: string, options: FeatureGateOptions): GameKpiInput {
  const byGame = options.kpiByGame;
  if (byGame && Object.prototype.hasOwnProperty.call(byGame, game)) {
    return byGame[game];
  }
  const report = options.kpiReport;
  if (report && report.games && Object.prototype.hasOwnProperty.call(report.games, game)) {
    return report.games[game];
  }
  return undefined;
}

// --------------------------------------------------------------------------- 기능 게이트
function isKnownFeature(feature: unknown): boolean {
  return typeof feature === "string" && UGC_FEATURES.some((f) => f === feature);
}

function featureSupportsGame(feature: string, slug: string): boolean {
  if (feature === "overlay") return OVERLAY_SUPPORTED_GAMES.indexOf(slug) !== -1;
  return true;
}

/**
 * 게임 1종 × 기능 1종의 게이트 상태(판정 근거 포함).
 * 기본값은 항상 잠김: `ugc_enabled_games` 미설정 → `[]` · KPI 미제공 → `PENDING_DATA`.
 */
export function getFeatureGateStatus(game: unknown, options: FeatureGateOptions = {}): FeatureGateStatus {
  const feature = typeof options.feature === "string" && options.feature ? options.feature : DEFAULT_FEATURE;
  const flag = resolveUgcEnabledGames(options);
  const slug = normalizeGameSlug(game);

  if (!slug) {
    return {
      feature,
      game: "",
      enabled: false,
      flagListed: false,
      flagSource: flag.source,
      kpiDecision: "PENDING_DATA",
      kpi: makePendingKpiGate(),
      reason: "invalid_game",
    };
  }
  if (!isKnownFeature(feature)) {
    return {
      feature,
      game: slug,
      enabled: false,
      flagListed: flag.games.indexOf(slug) !== -1,
      flagSource: flag.source,
      kpiDecision: "PENDING_DATA",
      kpi: makePendingKpiGate(),
      reason: "unknown_feature",
    };
  }

  const flagListed = flag.games.indexOf(slug) !== -1;
  const kpi = evaluateGameKpi(resolveKpiInput(slug, options));
  let reason: FeatureGateReason = "enabled";
  if (!featureSupportsGame(feature, slug)) {
    reason = "feature_unsupported";
  } else if (!flagListed) {
    reason = "flag_disabled";
  } else if (kpi.decision === "FAIL") {
    reason = "kpi_fail";
  } else if (kpi.decision !== "PASS") {
    reason = "kpi_pending";
  }

  return {
    feature,
    game: slug,
    enabled: reason === "enabled",
    flagListed,
    flagSource: flag.source,
    kpiDecision: kpi.decision,
    kpi,
    reason,
  };
}

/** 가장 가벼운 불리언 판정 — `getFeatureGateStatus(...).enabled` 와 항상 같다. */
export function isUgcEnabledForGame(game: unknown, options: FeatureGateOptions = {}): boolean {
  return getFeatureGateStatus(game, options).enabled === true;
}

/**
 * 차단 헬퍼 — 열려 있으면 상태를 돌려주고, 아니면 `UgcFeatureDisabledError`(status 404)를 던진다.
 * 라우트 핸들러 진입부에서 호출한다:
 *   try { assertUgcFeatureEnabled(game, { feature: "lfg", kpiByGame }); }
 *   catch (error) { if (error instanceof UgcFeatureDisabledError) return NextResponse.json(ugcDisabledResponseBody(error.gate), { status: error.status }); throw error; }
 */
export function assertUgcFeatureEnabled(game: unknown, options: FeatureGateOptions = {}): FeatureGateStatus {
  const gate = getFeatureGateStatus(game, options);
  if (gate.enabled) return gate;
  throw new UgcFeatureDisabledError(gate.game, gate.feature, gate.reason, gate);
}

/** 차단 응답 본문(비밀·KPI 수치 미포함 — feature·game·reason 만). */
export function ugcDisabledResponseBody(gate: FeatureGateStatus): UgcDisabledResponseBody {
  return {
    ok: false,
    error: "ugc_feature_disabled",
    code: "ugc_feature_disabled",
    feature: gate.feature,
    game: gate.game,
    reason: gate.reason,
  };
}

/**
 * 현재 열린 게임 목록(정렬) — `ugc_enabled_games` 에 있고 KPI PASS 인 게임만.
 * 150-B UI 는 이 목록에 없는 게임의 한줄 팁·LFG·오버레이 DOM 을 0건으로 둔다.
 */
export function getEnabledGames(options: FeatureGateOptions = {}): string[] {
  const feature = typeof options.feature === "string" && options.feature ? options.feature : DEFAULT_FEATURE;
  if (!isKnownFeature(feature)) return [];
  const flag = resolveUgcEnabledGames(options);
  const out: string[] = [];
  for (const slug of flag.games) {
    if (getFeatureGateStatus(slug, options).enabled) out.push(slug);
  }
  out.sort();
  return out;
}

/** `kpiByGame` 를 만들 때 쓰는 진단용 요약(비밀값 없음). */
export function describeFeatureGate(gate: FeatureGateStatus): string {
  return `feature=${gate.feature} game=${gate.game || "(invalid)"} enabled=${gate.enabled} reason=${gate.reason} kpi=${gate.kpiDecision} flagSource=${gate.flagSource}`;
}
