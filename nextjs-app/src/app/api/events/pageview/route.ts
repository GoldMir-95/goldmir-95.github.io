/**
 * 173-A POST /api/events/pageview — 페이지 조회 이벤트 수집(Route Handler · Node 런타임).
 *
 * · 저장 컬럼은 001_init_production.sql + 006_analytics_dimensions.sql 의 page_views 화이트리스트뿐이다
 *   (browser_id · path · referrer_host · utm_* · lang · is_test · device_class).
 * · `device_class` 는 **mobile · tablet · desktop · unknown 4값만** 허용한다. body 값이 이 4값이 아니거나
 *   없으면 서버에서 User-Agent 를 4값 중 하나로 분류하고, 분류할 수 없으면 `unknown` 을 저장한다.
 *   **User-Agent 원문·IP 주소는 저장·응답·로그 어디에도 남기지 않는다** — UA 문자열은 분류 함수 안에서만 쓰고 버린다.
 *   IP 관련 요청 헤더(x-forwarded-for 등)는 읽지도 않는다.
 * · `path` 는 정규화 경로만 저장한다: 소문자 · 쿼리·해시 제거 · '/' 시작 · 1~200자 · 공백 금지.
 *   path 에 PII(이메일·전화·URL 등, search.ts 가드 재사용)가 있으면 이벤트를 저장하지 않는다(202 skipped).
 *   referrer_host · utm_* 는 형식 위반·PII 가 있으면 null 로 버린다(이벤트 자체는 저장).
 * · 저장은 Supabase service_role INSERT 만(RLS 기본 거부). 미설정·503·타임아웃이어도 이 라우트는
 *   절대 5xx 를 돌려주지 않는다 — `{ ok: true, stored: false, storage: ... }` 로 202 안전 폴백.
 * · 응답·로그에 환경변수 값·비밀키·원문 UA·IP 를 남기지 않는다.
 * · 204-A CORS: GitHub Pages(goldmir-95.github.io)에서 Vercel 의 이벤트 API 로 익명 통계를 보낼 수 있도록
 *   **정확한 Origin 화이트리스트 3곳**에만 Access-Control-Allow-Origin 을 돌려준다(`*` 금지).
 *   화이트리스트 밖 Origin 은 OPTIONS preflight 를 403 으로 막고, POST 응답에는 ACAO 를 붙이지 않는다.
 *   모든 POST 응답(200/202/4xx/5xx)에 화이트리스트 Origin 일 때만 ACAO + Vary: Origin 을 합친다.
 */
import { NextResponse } from "next/server";
import { recordPageView } from "@/lib/analytics";
import { containsPii } from "@/lib/search";
import type { AnalyticsLang, ApiErrorResponse, PageViewInput } from "@/lib/types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const MAX_BODY_BYTES = 4096;
const NO_STORE = { "Cache-Control": "no-store" } as const;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const ALLOWED_LANGS: readonly AnalyticsLang[] = ["ko", "en", "zh-Hant"];

/** 173-A: page_views.device_class 허용 4값 — 006 CHECK(page_views_device_class_allowed) 와 같다. */
type DeviceClassValue = "mobile" | "tablet" | "desktop" | "unknown";
const DEVICE_CLASSES: readonly DeviceClassValue[] = ["mobile", "tablet", "desktop", "unknown"];
/** 173-A: PR #316(006)의 PageViewInput.device_class 와 합류할 때도 그대로 맞는 최소 교집합 타입. */
type PageViewPayload = PageViewInput & { device_class?: DeviceClassValue | null };

const MAX_PATH_LEN = 200;
const PATH_PATTERN = /^\/[^\s]*$/;
const HOST_PATTERN = /^[a-z0-9.-]+$/;
const UTM_PATTERN = /^[a-z0-9._~-]+$/;
const MAX_HOST_LEN = 253;
const MAX_UTM_LEN = 100;
/** 001_init_production.sql 주석: 운영 도메인 호스트는 internal 로 정규화한다. */
const SITE_HOSTS: readonly string[] = ["goldmir-95.github.io", "www.goldmir-95.github.io"];

// ============================================================================ 204-A CORS
/** 204-A: 익명 통계를 받을 수 있는 정확한 Origin 화이트리스트 — 와일드카드 금지. */
const CORS_ALLOWED_ORIGINS: readonly string[] = [
  "https://goldmir-95.github.io",
  "https://goldmir-95-github-io.vercel.app",
  "http://localhost:3000",
  // TIERQ 전환 준비(병행 유지) — Cloudflare Pages(tierq.pages.dev) → Vercel(tierq-api.vercel.app).
  "https://tierq.pages.dev",
  "https://tierq-api.vercel.app",
];
const CORS_ALLOW_METHODS = "POST, OPTIONS";
const CORS_ALLOW_HEADERS = "Content-Type";
const CORS_MAX_AGE = "86400";

/** 204-A: Origin 헤더가 화이트리스트에 정확히 일치할 때만 그 Origin 을 돌려준다(그 밖은 null). */
function allowedEventOrigin(h: Headers): string | null {
  const origin = h.get("origin");
  if (origin === null) return null;
  return (CORS_ALLOWED_ORIGINS as readonly string[]).includes(origin) ? origin : null;
}

/** 204-A: 허용 Origin 에만 ACAO, 모든 응답에 Vary: Origin. 비허용 Origin 이면 ACAO 를 붙이지 않는다. */
function corsHeaders(request: Request): Record<string, string> {
  const origin = allowedEventOrigin(request.headers);
  if (origin === null) return { Vary: "Origin" };
  return { "Access-Control-Allow-Origin": origin, Vary: "Origin" };
}

/** 204-A: POST 의 모든 응답(성공·오류 포함)에 CORS 헤더를 합친다. */
function withCors(request: Request, response: NextResponse): NextResponse {
  const headers = corsHeaders(request);
  const target = response.headers as unknown as { set?: (name: string, value: string) => void; [name: string]: unknown };
  for (const [name, value] of Object.entries(headers)) {
    if (typeof target.set === "function") target.set(name, value);
    else target[name] = value;
  }
  return response;
}

function fail(status: number, error: string, extraHeaders: Record<string, string> = {}): NextResponse {
  const body: ApiErrorResponse = { ok: false, error };
  return NextResponse.json(body, { status, headers: { ...NO_STORE, ...extraHeaders } });
}

function readLang(value: unknown): AnalyticsLang {
  return typeof value === "string" && (ALLOWED_LANGS as readonly string[]).includes(value)
    ? (value as AnalyticsLang)
    : "ko";
}

function isDeviceClass(value: unknown): value is DeviceClassValue {
  return typeof value === "string" && (DEVICE_CLASSES as readonly string[]).includes(value);
}

const TABLET_UA = /ipad|tablet|playbook|silk|kindle|nexus (?:7|9|10)|sm-t\d|lenovo tab|gt-p\d|touchpad/i;
const MOBILE_UA = /mobi|iphone|ipod|android|windows phone|blackberry|bb10|opera mini|iemobile|webos|phone/i;
const DESKTOP_UA = /windows nt|windows 9|macintosh|mac os x|x11|cros|linux|freebsd|openbsd/i;

/**
 * 173-A: User-Agent 를 4값 중 하나로만 분류한다(서버에서만 · 원문은 저장하지 않음).
 * 못 알아보거나 비어 있으면 unknown. 이 함수 밖으로 UA 문자열을 돌려주지 않는다.
 */
function classifyUserAgent(rawUserAgent: string | null): DeviceClassValue {
  if (typeof rawUserAgent !== "string") return "unknown";
  const ua = rawUserAgent.slice(0, 512);
  if (ua.trim() === "") return "unknown";
  if (TABLET_UA.test(ua)) return "tablet";
  if (/android/i.test(ua) && !/mobi/i.test(ua)) return "tablet";
  if (/macintosh/i.test(ua) && /mobile/i.test(ua)) return "tablet"; // iPadOS 데스크톱 모드 UA
  if (MOBILE_UA.test(ua)) return "mobile";
  if (DESKTOP_UA.test(ua)) return "desktop";
  return "unknown";
}

/**
 * 173-A: device_class 결정 — body 가 4값 화이트리스트면 그 값, 아니면(미전달·위반·비문자열·UA 원문 포함)
 * 서버에서 User-Agent 를 분류한 4값, 그것도 못 하면 unknown. 4값 밖의 값은 절대 저장·응답하지 않는다.
 */
function readDeviceClass(bodyValue: unknown, userAgent: string | null): DeviceClassValue {
  if (isDeviceClass(bodyValue)) return bodyValue;
  return classifyUserAgent(userAgent);
}

/** 173-A: path 정규화 — 소문자 · 쿼리·해시 제거 · '/' 시작 · 1~200자 · 공백 금지 · PII 차단. */
function readPath(value: unknown): { path: string | null; piiBlocked: boolean } {
  if (typeof value !== "string") return { path: null, piiBlocked: false };
  const trimmed = value.trim();
  if (trimmed === "") return { path: null, piiBlocked: false };
  if (containsPii(trimmed)) return { path: null, piiBlocked: true };
  const cut = trimmed.split(/[?#]/, 1)[0] ?? "";
  const lowered = cut.toLowerCase();
  if (lowered.length < 1 || lowered.length > MAX_PATH_LEN) return { path: null, piiBlocked: false };
  if (!PATH_PATTERN.test(lowered)) return { path: null, piiBlocked: false };
  return { path: lowered, piiBlocked: false };
}

/** 173-A: referrer_host — 호스트만 남기고 소문자·스킴/경로/포트 제거. 형식 위반·PII 는 null. */
function readReferrerHost(value: unknown): string | null {
  if (typeof value !== "string") return null;
  let candidate = value.trim().toLowerCase();
  if (candidate === "") return null;
  candidate = candidate.replace(/^[a-z][a-z0-9+.-]*:\/\//, "");
  candidate = candidate.split(/[/?#]/, 1)[0] ?? "";
  candidate = candidate.replace(/:\d+$/, "");
  candidate = candidate.replace(/\.$/, "");
  if (candidate.length < 1 || candidate.length > MAX_HOST_LEN) return null;
  if (!HOST_PATTERN.test(candidate)) return null;
  // 호스트만 남긴 뒤 PII 검사(www. 접두는 PII url_scheme 패턴과 겹치므로 떼고 본다).
  const piiProbe = candidate.startsWith("www.") ? candidate.slice(4) : candidate;
  if (containsPii(piiProbe)) return null;
  if ((SITE_HOSTS as readonly string[]).includes(candidate)) return "internal";
  return candidate;
}

/** 173-A: utm_* — 소문자 · 1~100자 · 공백 금지 · PII 는 null. */
function readUtm(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const candidate = value.trim().toLowerCase();
  if (candidate.length < 1 || candidate.length > MAX_UTM_LEN) return null;
  if (!UTM_PATTERN.test(candidate)) return null;
  if (containsPii(candidate)) return null;
  return candidate;
}

export async function POST(request: Request): Promise<NextResponse> {
  return withCors(request, await handlePost(request));
}

async function handlePost(request: Request): Promise<NextResponse> {
  try {
    let rawText: string;
    try {
      rawText = await request.text();
    } catch {
      return fail(400, "unreadable_body");
    }
    if (rawText.length > MAX_BODY_BYTES) return fail(413, "payload_too_large");

    let payload: unknown;
    try {
      payload = JSON.parse(rawText);
    } catch {
      return fail(400, "invalid_json");
    }
    if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
      return fail(400, "invalid_body");
    }
    const body = payload as Record<string, unknown>;

    // 173-A: device_class 4값 화이트리스트 — 위반·미전달은 서버 UA 분류 → unknown.
    // User-Agent 원문은 여기서 분류에만 쓰고 저장·응답·로그하지 않는다. IP 헤더는 읽지 않는다.
    const deviceClass = readDeviceClass(body.device_class, request.headers.get("user-agent"));
    const lang = readLang(body.lang);
    const isTest = body.is_test === true;
    const base = { ok: true as const, device_class: deviceClass };

    const pathRead = readPath(body.path);
    if (pathRead.piiBlocked) {
      return NextResponse.json(
        { ...base, stored: false, storage: "skipped", pii_blocked: true },
        { status: 202, headers: NO_STORE },
      );
    }

    const browserCandidate = body.browser_id !== undefined ? body.browser_id : body.session_id;
    if (
      pathRead.path === null ||
      typeof browserCandidate !== "string" ||
      !UUID_PATTERN.test(browserCandidate)
    ) {
      return NextResponse.json(
        { ...base, stored: false, storage: "skipped", pii_blocked: false },
        { status: 202, headers: NO_STORE },
      );
    }

    const pageView: PageViewPayload = {
      browser_id: browserCandidate,
      path: pathRead.path,
      referrer_host: readReferrerHost(body.referrer_host),
      utm_source: readUtm(body.utm_source),
      utm_medium: readUtm(body.utm_medium),
      utm_campaign: readUtm(body.utm_campaign),
      lang,
      is_test: isTest,
      device_class: deviceClass,
    };
    const record = await recordPageView(pageView);
    return NextResponse.json(
      // 207-A: 저장 실패 원인을 응답 error_code 로 노출한다(supabase_timeout·supabase_check_violation 등).
      { ...base, stored: record.stored, storage: record.storage, error_code: record.error_code, pii_blocked: false },
      { status: 202, headers: NO_STORE },
    );
  } catch {
    return fail(500, "internal_error");
  }
}

export function GET(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "POST" });
}

export function PUT(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "POST" });
}

export function DELETE(): NextResponse {
  return fail(405, "method_not_allowed", { Allow: "POST" });
}

/**
 * 204-A: CORS preflight — 화이트리스트 Origin 에만 204 No Content + CORS 헤더를 돌려준다.
 * 그 밖의 Origin(또는 Origin 없음)은 403 + ACAO 없음. GET/PUT/DELETE 405 계약은 그대로다.
 */
function OPTIONS(request: Request): NextResponse {
  const origin = allowedEventOrigin(request.headers);
  if (origin === null) return fail(403, "origin_not_allowed", { Vary: "Origin" });
  return new NextResponse(null, {
    status: 204,
    headers: {
      "Access-Control-Allow-Origin": origin,
      "Access-Control-Allow-Methods": CORS_ALLOW_METHODS,
      "Access-Control-Allow-Headers": CORS_ALLOW_HEADERS,
      "Access-Control-Max-Age": CORS_MAX_AGE,
      Vary: "Origin",
    },
  });
}

export { OPTIONS };
