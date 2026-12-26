/**
 * 141-A App Router 세그먼트 설정 계약 — 시트 CMS 5분 ISR.
 *
 * Next.js App Router 는 라우트 파일(page.tsx / layout.tsx)이 `revalidate` 를 **리터럴 export** 해야 인식한다.
 * 그래서 실제 라우트 예시 두 개(src/app-router/examples/*.example.tsx)가 각각
 *   export const revalidate = 300;
 * 을 직접 선언한다. 이 파일은 그 값의 단일 출처이자 검증용 상수다.
 */
export const ISR_REVALIDATE_SECONDS = 300;
export const SHEET_CACHE_TTL_SECONDS = 300;
export const DYNAMIC_PARAMS_STATIC_ONLY = false;

export const ROUTE_SEGMENT_CONTRACT = {
  revalidate: ISR_REVALIDATE_SECONDS,
  dynamic: "force-static",
  dynamicParams: DYNAMIC_PARAMS_STATIC_ONLY,
} as const;

/** 시트 CMS 를 소비하는 라우트 목록(1단계 초안 — 운영 미연결). */
export const SHEET_CMS_ROUTES = [
  { route: "/silver-palace/", source: "missions", example: "examples/silver-palace-page.example.tsx" },
  {
    route: "/ananta/missions/[slug]",
    source: "ananta_missions",
    example: "examples/ananta-mission-page.example.tsx",
  },
] as const;
