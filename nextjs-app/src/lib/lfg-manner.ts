/**
 * 153-A — LFG 파티 완료 후 매너 투표(엄지척) 핸들러 (152-A 004 lfg_manner_vote RPC 연동).
 *
 *   POST /api/lfg/[id]/manner   body: { targetHandle }   (또는 target_handle)
 *   라우트 파일(nextjs-app/src/app/api/lfg/[id]/manner/route.ts)은 이 모듈을 호출하는 얇은 래퍼다.
 *
 * 신원
 *   · 153-A auth-adapter(getSessionHandle) 단일 진입점을 쓴다.
 *     - 운영(NODE_ENV=production): Authorization: Bearer <Supabase Auth JWT> 검증만 신뢰(x-nexa-handle 무시).
 *     - 개발/테스트(NODE_ENV≠production): x-nexa-handle 익명 핸들을 허용한다.
 *     - 핸들 없음·검증 실패 → 401 unauthorized (fail closed).
 *
 * 상태 코드
 *   · 400 invalid_post_id      — id 가 UUID 형식이 아니다(UUID_RE).
 *   · 400 invalid_json / invalid_payload — 본문이 JSON 객체가 아니거나 허용 키(targetHandle·target_handle) 밖 키가 있다.
 *   · 400 invalid_handle       — targetHandle 이 익명 핸들 형식(^[a-z0-9_]{3,24}$)이 아니다.
 *   · 400 self_vote            — 자기 투표(voter_handle == target_handle). DB RPC·CHECK 도 최종 차단한다.
 *   · 401 unauthorized         — 미인증(세션 핸들 없음).
 *   · 403 not_party_member     — 파티 작성자를 한쪽에도 포함하지 않는 투표.
 *   · 404 not_found            — 모집글이 없다.
 *   · 409 vote_closed / party_not_completed — 만료·삭제된 글 또는 아직 full/closed 가 아닌 글.
 *   · 503 storage_not_configured — Supabase service_role 환경변수가 없다(createServiceClient throw).
 *   · 500 vote_failed          — RPC 가 DB 오류를 돌려줬다.
 *   · 200 {ok:true, duplicate, code, targetReceived} —
 *       - 처음 투표: duplicate:false, code:"voted"
 *       - 중복 투표: duplicate:true, code:"duplicate_vote" (같은 post·voter·target 은 UNIQUE + RPC 가 멱등 처리)
 */
import { getSessionHandle, unauthorizedBody } from "./auth-adapter";
import type { AuthEnvRecord } from "./auth-adapter";
import { validateHandle } from "./lfg/safety";
import { UUID_RE, createServiceClient } from "./supabase/service";

export const LFG_MANNER_RPC = "lfg_manner_vote" as const;

function json(body: unknown, status = 200): Response {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

/** supabase-js rpc 반환의 최소 계약(테스트 주입용). */
export interface LfgMannerRpcClient {
  rpc(
    fn: string,
    params: Record<string, unknown>,
  ): Promise<{ data: unknown; error: unknown }>;
}

export interface LfgMannerDeps {
  /** 인증·RPC 환경 레코드(기본 process.env). 테스트 주입용. */
  env?: AuthEnvRecord;
  /** service_role 클라이언트. undefined 면 createServiceClient(), null 이면 저장소 미설정(503). */
  client?: LfgMannerRpcClient | null;
}

interface MannerVoteRpcResult {
  ok?: boolean;
  duplicate?: boolean;
  code?: string;
  status?: string;
  voter_handle?: string;
  target_handle?: string;
  target_received?: number;
}

const ALLOWED_BODY_KEYS = ["targetHandle", "target_handle"] as const;

/**
 * 매너 투표 요청 1건을 처리한다(POST 본문·파라미터를 그대로 받는다).
 * 반환은 표준 Response — 라우트와 Node 하네스가 같은 함수를 쓴다.
 */
export async function handleLfgManner(
  request: Request,
  id: string,
  deps: LfgMannerDeps = {},
): Promise<Response> {
  const identity = await getSessionHandle(request, deps.env ? { env: deps.env } : {});
  if (!identity.handle) {
    return json(
      {
        ...unauthorizedBody("lfg_manner"),
        ...(identity.devHeaderIgnored ? { dev_header_ignored: true } : {}),
      },
      401,
    );
  }
  const voter = identity.handle;

  if (!UUID_RE.test(id)) {
    return json({ ok: false, code: "invalid_post_id" }, 400);
  }

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return json({ ok: false, code: "invalid_json" }, 400);
  }
  if (typeof payload !== "object" || payload === null || Array.isArray(payload)) {
    return json({ ok: false, code: "invalid_payload" }, 400);
  }
  const body = payload as Record<string, unknown>;
  if (Object.keys(body).some((key) => !(ALLOWED_BODY_KEYS as readonly string[]).includes(key))) {
    return json({ ok: false, code: "invalid_payload" }, 400);
  }
  const target = validateHandle(body.targetHandle ?? body.target_handle);
  if (!target) {
    return json({ ok: false, code: "invalid_handle" }, 400);
  }
  // 자기 투표는 DB(체크 제약·가드 트리거·RPC)도 거부하지만 입구에서 먼저 400 으로 끝낸다.
  if (target === voter) {
    return json({ ok: false, code: "self_vote" }, 400);
  }

  let client: LfgMannerRpcClient | null;
  try {
    // supabase-js 의 rpc() 반환은 PostgrestFilterBuilder(thenable) — "await 하면 {data,error}" 계약만 보고 좁힌다.
    client = deps.client !== undefined
      ? deps.client
      : (createServiceClient() as unknown as LfgMannerRpcClient);
  } catch {
    return json({ ok: false, code: "storage_not_configured" }, 503);
  }
  if (!client) {
    return json({ ok: false, code: "storage_not_configured" }, 503);
  }

  let data: unknown;
  let error: unknown;
  try {
    ({ data, error } = await client.rpc(LFG_MANNER_RPC, {
      p_post_id: id,
      p_voter_handle: voter,
      p_target_handle: target,
    }));
  } catch {
    return json({ ok: false, code: "service_unavailable" }, 503);
  }
  if (error) {
    return json({ ok: false, code: "vote_failed" }, 500);
  }

  const result = (data ?? {}) as MannerVoteRpcResult;
  const received = typeof result.target_received === "number" ? result.target_received : null;
  switch (result.code) {
    case "self_vote":
      return json({ ok: false, code: "self_vote" }, 400);
    case "invalid_handle":
      return json({ ok: false, code: "invalid_handle" }, 400);
    case "not_found":
      return json({ ok: false, code: "not_found" }, 404);
    case "not_party_member":
      return json({ ok: false, code: "not_party_member" }, 403);
    case "vote_closed":
      return json({ ok: false, code: "vote_closed", status: result.status ?? null }, 409);
    case "party_not_completed":
      return json({ ok: false, code: "party_not_completed", status: result.status ?? null }, 409);
    case "duplicate_vote":
      return json(
        {
          ok: true,
          duplicate: true,
          code: "duplicate_vote",
          targetHandle: target,
          targetReceived: received,
        },
        200,
      );
    case "voted":
      return json(
        {
          ok: true,
          duplicate: false,
          code: "voted",
          targetHandle: target,
          targetReceived: received,
        },
        200,
      );
    default:
      // RPC 가 모르는 코드를 돌려주면 조용히 성공으로 처리하지 않는다.
      if (result.ok === true) {
        return json(
          {
            ok: true,
            duplicate: result.duplicate === true,
            code: result.code ?? "voted",
            targetHandle: target,
            targetReceived: received,
          },
          200,
        );
      }
      return json({ ok: false, code: result.code ?? "vote_rejected" }, 400);
  }
}
