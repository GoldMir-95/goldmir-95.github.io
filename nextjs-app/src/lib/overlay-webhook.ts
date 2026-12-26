/**
 * 153-A — 오버레이 패치/핫픽스 델타 웹훅 수신 (152-A webhook-delta-spec.json 계약).
 *
 *   POST /api/overlay/v1/webhook  (라우트 파일 nextjs-app/src/app/api/overlay/v1/webhook/route.ts 은 얇은 래퍼)
 *     헤더: X-Nexa-Signature: sha256=<64 lowercase hex>
 *           X-Nexa-Timestamp: <unix seconds, ASCII digits>
 *           X-Nexa-Event-Id:  <본문 event_id 와 같아야 한다>
 *     본문: overlay-app/api/webhook-delta-spec.json 스키마(schema_version "1.0")
 *
 * 검증 순서(하나라도 실패하면 적용하지 않는다 — fail closed)
 *   1) 본문 크기 ≤ 65,536 bytes (초과 413 payload_too_large)
 *   2) NEXA_OVERLAY_WEBHOOK_SECRET 환경변수 — 없으면 503 webhook_not_configured
 *   3) X-Nexa-Timestamp — ASCII 숫자 + 현재 시각과 ±300초 이내(아니면 401 stale_timestamp)
 *   4) X-Nexa-Signature — HMAC-SHA256(secret, "<timestamp>.<raw body bytes>") 를
 *      crypto.timingSafeEqual 상수시간 비교(불일치 401 invalid_signature)
 *   5) JSON 본문 + 스키마 검증(400 invalid_json / 400 invalid_payload)
 *   6) X-Nexa-Event-Id 헤더 == 본문 event_id (다르거나 없으면 400 event_id_mismatch)
 *   7) event_id 멱등 — 같은 event_id·같은 본문(지문) → 200 duplicate:true,
 *      같은 event_id·다른 본문 → 409 event_id_conflict
 *   8) 순번(sequence) — 게임별 단조 증가(첫 1). 지난/같은 순번 → 200 stale:true,
 *      순번 건너뜀·이전 스냅샷 ETag 불일치 → 202 snapshot_required(snapshot_required:true)
 *   9) 적용 → 200 {ok:true, applied:true, event_id, sequence}
 *
 * 저장소
 *   · 기본은 프로세스 메모리 저장소(168시간 보존 · 인스턴스 단위)다.
 *     다중 인스턴스 공유가 필요하면 deps.store 로 overlay_webhook_events · overlay_webhook_state
 *     테이블(webhook-delta-spec.json x-nexa.idempotency/sequencing) 기반 저장소를 주입한다.
 *
 * 이 파일은 next/server 를 import 하지 않는다(표준 Response.json) — Node 22 하네스에서 그대로 실행한다.
 */
import { createHash, createHmac, timingSafeEqual } from "node:crypto";

export const SIGNATURE_HEADER = "x-nexa-signature" as const;
export const TIMESTAMP_HEADER = "x-nexa-timestamp" as const;
export const EVENT_ID_HEADER = "x-nexa-event-id" as const;
export const WEBHOOK_SECRET_ENV = "NEXA_OVERLAY_WEBHOOK_SECRET" as const;

export const MAX_BODY_BYTES = 65536;
export const TIMESTAMP_TOLERANCE_SEC = 300;
export const RETENTION_HOURS = 168;
export const OVERLAY_GAME_SLUGS = ["tft", "lol", "silver-palace"] as const;
export const EVENT_TYPES = ["patch", "hotfix"] as const;
export const DELTA_ENTITIES = ["deck", "item", "augment", "mission", "character", "boss", "fact"] as const;
export const DELTA_CHANGES = ["added", "updated", "removed"] as const;

export const EVENT_ID_RE = /^evt_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
export const ETAG_RE = /^"sha256-[0-9a-f]{64}"$/;
export const OCCURRED_AT_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;
export const SIGNATURE_RE = /^sha256=([0-9a-f]{64})$/;
const TIMESTAMP_RE = /^\d{1,12}$/;

export type AuthEnv = Readonly<Record<string, string | undefined>>;

export interface WebhookDeltaItem {
  id: string;
  entity: (typeof DELTA_ENTITIES)[number];
  change: (typeof DELTA_CHANGES)[number];
  version: string;
  summary: string;
}

export interface WebhookPayload {
  schema_version: "1.0";
  event_id: string;
  event_type: (typeof EVENT_TYPES)[number];
  game_slug: (typeof OVERLAY_GAME_SLUGS)[number];
  patch_version: string;
  previous_patch_version: string;
  sequence: number;
  previous_snapshot_etag: string | null;
  snapshot_etag: string;
  occurred_at: string;
  delta_items: WebhookDeltaItem[];
}

export interface WebhookEventRecord {
  eventId: string;
  gameSlug: string;
  sequence: number;
  snapshotEtag: string;
  /** 적용한 원문 본문 bytes 의 sha256 hex — 같은 event_id 의 다른 본문(충돌) 판별. */
  fingerprint: string;
  receivedAtSec: number;
}

export interface WebhookSequenceState {
  gameSlug: string;
  lastSequence: number;
  snapshotEtag: string;
}

export interface WebhookEventStore {
  getEvent(eventId: string): WebhookEventRecord | null | Promise<WebhookEventRecord | null>;
  putEvent(record: WebhookEventRecord): void | Promise<void>;
  getState(gameSlug: string): WebhookSequenceState | null | Promise<WebhookSequenceState | null>;
  putState(state: WebhookSequenceState): void | Promise<void>;
}

export interface OverlayWebhookDeps {
  env?: AuthEnv;
  store?: WebhookEventStore;
  /** 테스트 주입용 현재 시각(초). 기본 Date.now()/1000. */
  nowSec?: number;
}

function json(body: unknown, status = 200): Response {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

// --------------------------------------------------------------------------- //
// 기본 저장소 — 프로세스 메모리(168시간 TTL · 5,000건 상한)
// --------------------------------------------------------------------------- //
const MEMORY_EVENT_LIMIT = 5000;

class MemoryWebhookStore implements WebhookEventStore {
  private readonly events = new Map<string, WebhookEventRecord>();
  private readonly states = new Map<string, WebhookSequenceState>();

  getEvent(eventId: string): WebhookEventRecord | null {
    return this.events.get(eventId) ?? null;
  }

  putEvent(record: WebhookEventRecord): void {
    this.events.set(record.eventId, record);
    if (this.events.size > MEMORY_EVENT_LIMIT) {
      const cutoff = record.receivedAtSec - RETENTION_HOURS * 3600;
      for (const [key, value] of this.events) {
        if (value.receivedAtSec < cutoff || this.events.size > MEMORY_EVENT_LIMIT) {
          this.events.delete(key);
        }
        if (this.events.size <= MEMORY_EVENT_LIMIT) break;
      }
    }
  }

  getState(gameSlug: string): WebhookSequenceState | null {
    return this.states.get(gameSlug) ?? null;
  }

  putState(state: WebhookSequenceState): void {
    this.states.set(state.gameSlug, state);
  }

  reset(): void {
    this.events.clear();
    this.states.clear();
  }
}

/** 모듈 단위 기본 저장소 — Next.js 핫 리로드·테스트 사이에 유지된다. resetDefaultWebhookStore() 로 비운다. */
const DEFAULT_STORE = new MemoryWebhookStore();

export function resetDefaultWebhookStore(): void {
  DEFAULT_STORE.reset();
}

// --------------------------------------------------------------------------- //
// 서명 검증 · 스키마 검증 (순수 함수)
// --------------------------------------------------------------------------- //
export function computeSignature(secret: string, timestamp: string, rawBody: Uint8Array): string {
  const hmac = createHmac("sha256", secret);
  hmac.update(`${timestamp}.`, "utf8");
  hmac.update(rawBody);
  return `sha256=${hmac.digest("hex")}`;
}

function constantTimeHexEqual(expectedHex: string, actualHex: string): boolean {
  if (!/^[0-9a-f]{64}$/.test(expectedHex) || !/^[0-9a-f]{64}$/.test(actualHex)) return false;
  const a = Buffer.from(expectedHex, "hex");
  const b = Buffer.from(actualHex, "hex");
  return a.length === b.length && timingSafeEqual(a, b);
}

export function verifySignature(
  secret: string,
  timestampHeader: string | null,
  signatureHeader: string | null,
  rawBody: Uint8Array,
): { ok: true } | { ok: false; code: "stale_timestamp" | "invalid_signature" } {
  if (!timestampHeader || !TIMESTAMP_RE.test(timestampHeader)) {
    return { ok: false, code: "stale_timestamp" };
  }
  if (!signatureHeader) return { ok: false, code: "invalid_signature" };
  const match = SIGNATURE_RE.exec(signatureHeader.trim());
  if (!match) return { ok: false, code: "invalid_signature" };
  const expected = computeSignature(secret, timestampHeader, rawBody);
  const expectedHex = expected.slice("sha256=".length);
  if (!constantTimeHexEqual(expectedHex, match[1])) {
    return { ok: false, code: "invalid_signature" };
  }
  return { ok: true };
}

export function isFreshTimestamp(timestampHeader: string, nowSec: number): boolean {
  if (!TIMESTAMP_RE.test(timestampHeader)) return false;
  const ts = Number.parseInt(timestampHeader, 10);
  if (!Number.isSafeInteger(ts)) return false;
  return Math.abs(nowSec - ts) <= TIMESTAMP_TOLERANCE_SEC;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isBoundedString(value: unknown, min: number, max: number): value is string {
  return typeof value === "string" && value.length >= min && value.length <= max;
}

const PAYLOAD_KEYS = [
  "schema_version", "event_id", "event_type", "game_slug", "patch_version",
  "previous_patch_version", "sequence", "previous_snapshot_etag", "snapshot_etag",
  "occurred_at", "delta_items",
] as const;
const DELTA_ITEM_KEYS = ["id", "entity", "change", "version", "summary"] as const;

/** webhook-delta-spec.json(2020-12) 의 required·const·enum·pattern·min/maxLength·min/maxItems 를 그대로 검사한다. */
export function validateWebhookPayload(doc: unknown): { ok: true; value: WebhookPayload } | { ok: false; errors: string[] } {
  const errors: string[] = [];
  if (!isPlainObject(doc)) return { ok: false, errors: ["body: object"] };
  for (const key of Object.keys(doc)) {
    if (!(PAYLOAD_KEYS as readonly string[]).includes(key)) errors.push(`unknown: ${key}`);
  }
  for (const key of PAYLOAD_KEYS) {
    if (!(key in doc)) errors.push(`missing: ${key}`);
  }
  if (doc.schema_version !== "1.0") errors.push("schema_version: const 1.0");
  if (typeof doc.event_id !== "string" || !EVENT_ID_RE.test(doc.event_id)) errors.push("event_id: pattern");
  if (typeof doc.event_type !== "string" || !(EVENT_TYPES as readonly string[]).includes(doc.event_type)) {
    errors.push("event_type: enum");
  }
  if (typeof doc.game_slug !== "string" || !(OVERLAY_GAME_SLUGS as readonly string[]).includes(doc.game_slug)) {
    errors.push("game_slug: enum");
  }
  if (!isBoundedString(doc.patch_version, 1, 32)) errors.push("patch_version: 1..32");
  if (!isBoundedString(doc.previous_patch_version, 1, 32)) errors.push("previous_patch_version: 1..32");
  if (typeof doc.sequence !== "number" || !Number.isSafeInteger(doc.sequence) || doc.sequence < 1) {
    errors.push("sequence: integer >= 1");
  }
  const prev = doc.previous_snapshot_etag;
  if (!(prev === null || (typeof prev === "string" && ETAG_RE.test(prev)))) {
    errors.push("previous_snapshot_etag: null | etag");
  }
  if (typeof doc.snapshot_etag !== "string" || !ETAG_RE.test(doc.snapshot_etag)) errors.push("snapshot_etag: etag");
  if (typeof doc.occurred_at !== "string" || !OCCURRED_AT_RE.test(doc.occurred_at)) errors.push("occurred_at: date-time");
  if (typeof doc.snapshot_etag === "string" && typeof prev === "string" && doc.snapshot_etag === prev) {
    errors.push("snapshot_etag: must differ from previous_snapshot_etag");
  }
  const items = doc.delta_items;
  if (!Array.isArray(items) || items.length < 1 || items.length > 200) {
    errors.push("delta_items: array 1..200");
  } else {
    items.forEach((item, idx) => {
      if (!isPlainObject(item)) {
        errors.push(`delta_items[${idx}]: object`);
        return;
      }
      for (const key of Object.keys(item)) {
        if (!(DELTA_ITEM_KEYS as readonly string[]).includes(key)) errors.push(`delta_items[${idx}].${key}: unknown`);
      }
      for (const key of DELTA_ITEM_KEYS) {
        if (!(key in item)) errors.push(`delta_items[${idx}].${key}: missing`);
      }
      if (!isBoundedString(item.id, 1, 120)) errors.push(`delta_items[${idx}].id: 1..120`);
      if (typeof item.entity !== "string" || !(DELTA_ENTITIES as readonly string[]).includes(item.entity)) {
        errors.push(`delta_items[${idx}].entity: enum`);
      }
      if (typeof item.change !== "string" || !(DELTA_CHANGES as readonly string[]).includes(item.change)) {
        errors.push(`delta_items[${idx}].change: enum`);
      }
      if (!isBoundedString(item.version, 1, 32)) errors.push(`delta_items[${idx}].version: 1..32`);
      if (typeof item.summary !== "string" || item.summary.length > 200) errors.push(`delta_items[${idx}].summary: max 200`);
    });
  }
  if (errors.length > 0) return { ok: false, errors };
  return { ok: true, value: doc as unknown as WebhookPayload };
}

function sha256Hex(bytes: Uint8Array): string {
  return createHash("sha256").update(bytes).digest("hex");
}

// --------------------------------------------------------------------------- //
// 핸들러
// --------------------------------------------------------------------------- //
export async function handleOverlayWebhook(
  request: Request,
  deps: OverlayWebhookDeps = {},
): Promise<Response> {
  const env: AuthEnv = deps.env ?? (typeof process !== "undefined" && process.env ? process.env : {});
  const store = deps.store ?? DEFAULT_STORE;
  const nowSec = typeof deps.nowSec === "number" ? deps.nowSec : Math.floor(Date.now() / 1000);

  // 1) 본문 크기
  let raw: Uint8Array;
  try {
    raw = new Uint8Array(await request.arrayBuffer());
  } catch {
    return json({ ok: false, code: "invalid_body" }, 400);
  }
  if (raw.byteLength > MAX_BODY_BYTES) {
    return json({ ok: false, code: "payload_too_large", max_bytes: MAX_BODY_BYTES }, 413);
  }

  // 2) 비밀 — 미설정이면 어떤 요청도 받지 않는다(fail closed)
  const secretRaw = env[WEBHOOK_SECRET_ENV];
  const secret = typeof secretRaw === "string" ? secretRaw.trim() : "";
  if (!secret) {
    return json({ ok: false, code: "webhook_not_configured" }, 503);
  }

  // 3) 타임스탬프 ±300초 재생 공격 차단
  const timestamp = request.headers.get(TIMESTAMP_HEADER);
  if (!timestamp || !TIMESTAMP_RE.test(timestamp)) {
    return json({ ok: false, code: "stale_timestamp" }, 401);
  }
  if (!isFreshTimestamp(timestamp, nowSec)) {
    return json({ ok: false, code: "stale_timestamp" }, 401);
  }

  // 4) HMAC-SHA256 상수시간 검증
  const signature = request.headers.get(SIGNATURE_HEADER);
  const verified = verifySignature(secret, timestamp, signature, raw);
  if (!verified.ok) {
    return json({ ok: false, code: verified.code }, 401);
  }

  // 5) JSON · 스키마
  let parsed: unknown;
  try {
    parsed = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(raw));
  } catch {
    return json({ ok: false, code: "invalid_json" }, 400);
  }
  const validated = validateWebhookPayload(parsed);
  if (!validated.ok) {
    return json({ ok: false, code: "invalid_payload", errors: validated.errors.slice(0, 20) }, 400);
  }
  const payload = validated.value;

  // 6) 헤더 event_id == 본문 event_id
  const headerEventId = request.headers.get(EVENT_ID_HEADER);
  if (!headerEventId || headerEventId !== payload.event_id) {
    return json({ ok: false, code: "event_id_mismatch" }, 400);
  }

  // 7) event_id 멱등 — 같은 본문 → 200 duplicate, 다른 본문 → 409 conflict
  const fingerprint = sha256Hex(raw);
  const existing = await store.getEvent(payload.event_id);
  if (existing) {
    if (existing.fingerprint === fingerprint) {
      return json({ ok: true, duplicate: true, event_id: payload.event_id }, 200);
    }
    return json({ ok: false, code: "event_id_conflict", event_id: payload.event_id }, 409);
  }

  // 8) 게임별 순번·스냅샷 기준선
  const state = await store.getState(payload.game_slug);
  if (state) {
    if (payload.sequence <= state.lastSequence) {
      return json({ ok: true, stale: true, event_id: payload.event_id, sequence: payload.sequence }, 200);
    }
    if (payload.sequence !== state.lastSequence + 1) {
      return json(
        { ok: true, snapshot_required: true, code: "sequence_gap", event_id: payload.event_id, expected_sequence: state.lastSequence + 1 },
        202,
      );
    }
    if (payload.previous_snapshot_etag !== state.snapshotEtag) {
      return json({ ok: true, snapshot_required: true, code: "snapshot_mismatch", event_id: payload.event_id }, 202);
    }
  } else {
    if (payload.sequence !== 1) {
      return json(
        { ok: true, snapshot_required: true, code: "sequence_gap", event_id: payload.event_id, expected_sequence: 1 },
        202,
      );
    }
    if (payload.previous_snapshot_etag !== null) {
      return json({ ok: true, snapshot_required: true, code: "snapshot_mismatch", event_id: payload.event_id }, 202);
    }
  }

  // 9) 적용
  await store.putEvent({
    eventId: payload.event_id,
    gameSlug: payload.game_slug,
    sequence: payload.sequence,
    snapshotEtag: payload.snapshot_etag,
    fingerprint,
    receivedAtSec: nowSec,
  });
  await store.putState({
    gameSlug: payload.game_slug,
    lastSequence: payload.sequence,
    snapshotEtag: payload.snapshot_etag,
  });
  return json(
    { ok: true, applied: true, event_id: payload.event_id, sequence: payload.sequence, game_slug: payload.game_slug },
    200,
  );
}
