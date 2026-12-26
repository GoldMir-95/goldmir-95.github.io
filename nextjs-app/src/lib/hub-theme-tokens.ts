/* 통합 이관: prototypes/nextjs-shell/hub-theme-tokens.ts 에서 복사 — nextjs-app 밖 import(Turbopack workspace root 거부·tsc react 해석 실패) 해소. 원본 프로토타입은 게이트 뒤 참조로 유지. */
/**
 * 141-B 3대 주력 허브 테마 토큰 실이관 (운영 미노출, 게이트 뒤 프로토타입).
 * 전역 토큰은 theme-tokens.ts(--nx-*, 정적 CSS와 값 일치 검증됨)를 그대로 쓰고,
 * 허브별로는 강조색 한 쌍만 얹는다. 강조 배경 위 텍스트는 AA(>=4.5:1)를
 * tests/141_144b 가 기계로 검증한다. 새 데이터·수치는 없다(디자인 토큰만).
 */
export const hubThemeTokens = {
  tft: { "--hub-accent": "#6d28d9", "--hub-accent-fg": "#ffffff", "--hub-accent-soft": "#ede9fe" },
  "silver-palace": { "--hub-accent": "#0f766e", "--hub-accent-fg": "#ffffff", "--hub-accent-soft": "#ccfbf1" },
  lol: { "--hub-accent": "#1d4ed8", "--hub-accent-fg": "#ffffff", "--hub-accent-soft": "#dbeafe" },
} as const;

export type HubSlug = keyof typeof hubThemeTokens;
export const HUB_SLUGS = Object.keys(hubThemeTokens) as HubSlug[];

export function hubCssVars(hub: HubSlug): string {
  return Object.entries(hubThemeTokens[hub]).map(([k, v]) => `${k}:${v}`).join(";");
}
export function isHubSlug(v: string): v is HubSlug {
  return (HUB_SLUGS as string[]).includes(v);
}
