"use client";
/** 205-B 분석 이벤트 클라이언트 배선: pageview(진입 1회)·search(제출 시 1회).
 *  opt-out(nexa:analytics:optout=1)·DNT·GPC 면 전송 중단. browser-id 는
 *  localStorage nexa:browser-id:v1 UUID 를 유지한다. 실패는 무영향(throw 없음).
 *  PII 미전송: 경로 쿼리·해시 제거, referrer 는 호스트만, PII 형태 검색어는 전송하지 않는다. */

export const BROWSER_ID_KEY = "nexa:browser-id:v1";
export const OPT_OUT_KEY = "nexa:analytics:optout";

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
// 이메일·전화·URL·카드번호 형태는 클라이언트에서 전송 자체를 막는다(서버 가드와 이중).
const PII_PATTERN =
  /[^\s@]+@[^\s@]+\.[^\s@]+|https?:\/\/|www\.[^\s]+\.[^\s]+|\b\d{2,3}[-. ]\d{3,4}[-. ]\d{4}\b|\b\d{13,19}\b|\b\d{4}[- ]\d{4}[- ]\d{4}[- ]\d{4}\b/;

type AnalyticsLang = "ko" | "en" | "zh-Hant";

function storageGet(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function storageSet(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    /* 저장 불가 환경에서도 수집 흐름은 계속(실패 무영향) */
  }
}

/** 수집 중단 여부: opt-out 플래그 · DNT · GPC 중 하나라도 켜져 있으면 true. */
export function analyticsBlocked(): boolean {
  if (typeof window === "undefined") return true;
  if (storageGet(OPT_OUT_KEY) === "1") return true;
  const nav = window.navigator as Navigator & { globalPrivacyControl?: boolean; doNotTrack?: string | null };
  const dnt = nav.doNotTrack ?? (window as { doNotTrack?: string | null }).doNotTrack;
  if (dnt === "1" || dnt === "yes") return true;
  if (nav.globalPrivacyControl === true) return true;
  return false;
}

/** opt-out 토글 저장: 켜면 "1", 끄면 키 제거(기본 수집 상태로 복귀). */
export function setAnalyticsOptOut(optedOut: boolean): void {
  try {
    if (optedOut) window.localStorage.setItem(OPT_OUT_KEY, "1");
    else window.localStorage.removeItem(OPT_OUT_KEY);
  } catch {
    /* 실패 무영향 */
  }
}

export function isAnalyticsOptedOut(): boolean {
  return typeof window !== "undefined" && storageGet(OPT_OUT_KEY) === "1";
}

/** 유지되는 browser UUID. 기존 값이 유효하면 그대로, 아니면 새로 발급해 저장. */
function browserId(): string | null {
  const existing = storageGet(BROWSER_ID_KEY);
  if (existing && UUID_PATTERN.test(existing)) return existing;
  let id: string | null = null;
  try {
    id = window.crypto.randomUUID();
  } catch {
    id = null;
  }
  if (!id || !UUID_PATTERN.test(id)) return null;
  storageSet(BROWSER_ID_KEY, id);
  return id;
}

function currentLang(): AnalyticsLang {
  const lang = document.documentElement.lang;
  if (lang === "en" || lang.startsWith("en-")) return "en";
  if (lang === "zh-Hant" || lang.startsWith("zh")) return "zh-Hant";
  return "ko";
}

function postEvent(path: string, payload: Record<string, unknown>): void {
  try {
    void fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      keepalive: true,
    }).catch(() => undefined);
  } catch {
    /* 실패 무영향 */
  }
}

let pageViewSent = false;

/** 진입 1회만 pageview 전송(StrictMode 이중 effect·SPA 이동에도 재전송 없음). */
export function sendPageViewOnce(): void {
  if (pageViewSent || typeof window === "undefined") return;
  pageViewSent = true;
  if (analyticsBlocked()) return;
  const id = browserId();
  if (!id) return;
  const params = new URLSearchParams(window.location.search);
  let referrerHost: string | null = null;
  try {
    if (document.referrer) referrerHost = new URL(document.referrer).hostname.toLowerCase() || null;
  } catch {
    referrerHost = null;
  }
  postEvent("/api/events/pageview", {
    browser_id: id,
    path: window.location.pathname.toLowerCase().slice(0, 200),
    referrer_host: referrerHost,
    utm_source: params.get("utm_source")?.toLowerCase().slice(0, 100) ?? null,
    utm_medium: params.get("utm_medium")?.toLowerCase().slice(0, 100) ?? null,
    utm_campaign: params.get("utm_campaign")?.toLowerCase().slice(0, 100) ?? null,
    lang: currentLang(),
    is_test: false,
  });
}

/** 검색 제출 시 1회만 전송. 입력 중에는 호출하지 않는다. PII 형태면 전송하지 않는다. */
export function sendSearchEvent(query: string, results: number): void {
  if (typeof window === "undefined") return;
  const q = query.trim();
  if (!q || PII_PATTERN.test(q)) return;
  if (analyticsBlocked()) return;
  const id = browserId();
  if (!id) return;
  const segment = window.location.pathname.split("/").filter(Boolean)[0] ?? "";
  postEvent("/api/events/search", {
    session_id: id,
    browser_id: id,
    query: q.slice(0, 80),
    results: Math.max(0, Math.floor(results)),
    lang: currentLang(),
    is_test: false,
    game_slug: /^[a-z0-9-]{1,40}$/.test(segment) ? segment : null,
  });
}
