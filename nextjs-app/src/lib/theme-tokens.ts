/* 통합 이관: prototypes/nextjs-shell/theme-tokens.ts 에서 복사 — nextjs-app 밖 import(Turbopack workspace root 거부·tsc react 해석 실패) 해소. 원본 프로토타입은 게이트 뒤 참조로 유지. */
/**
 * 142-B Next.js App Router 공용 껍데기 — 테마 토큰 실이관 (운영 미노출 프로토타입).
 * 값의 단일 출처는 site/static/css/nexa-chrome.css 의 --nx-* 토큰이며,
 * tests/140_146b 가 이 파일과 CSS 의 값 일치를 기계로 대조한다.
 * 정적 저장소라 이 코드는 빌드/배포에 포함되지 않는다 (prototypes/ 는 site/ 밖).
 */
export const themeTokens = {
  dark: {
    "--nx-bg": "#0b0d12",
    "--nx-bg-soft": "#0e1119",
    "--nx-surface": "#131722",
    "--nx-surface-2": "#171c29",
    "--nx-surface-3": "#1d2334",
    "--nx-border-solid": "#22283a",
    "--nx-border-strong-solid": "#2c3450",
    "--nx-text": "#f1f5f9",
    "--nx-muted": "#94a3b8",
    "--nx-accent": "#ff2e63",
    "--nx-up": "#34d399",
    "--nx-down": "#fb7185",
  },
  light: {
    "--nx-bg": "#f7f8fa",
    "--nx-bg-soft": "#eef0f4",
    "--nx-surface": "#ffffff",
    "--nx-surface-2": "#f4f6f9",
    "--nx-surface-3": "#e8ecf2",
    "--nx-border-solid": "#dde3ec",
    "--nx-border-strong-solid": "#c3ccd9",
    "--nx-text": "#1a2233",
    "--nx-muted": "#55606e",
    "--nx-accent": "#c9184a",
  },
} as const;

export type ThemeName = keyof typeof themeTokens;

/** layout 에서 <html data-theme> 와 함께 주입할 CSS 변수 선언 문자열. */
export function themeCssVars(theme: ThemeName): string {
  return Object.entries(themeTokens[theme])
    .map(([k, v]) => `${k}:${v}`)
    .join(";");
}

/** 공용 껍데기 계약: 모든 게임 허브가 같은 슬롯을 채운다 (정적 허브 data-component 명칭 유지). */
export interface ShellSlots {
  header: "SiteHeader";
  tabbar: "GameTabBar";
  routineStrip?: "GamerRoutineStrip";
  main: "HubMain";
  footer: "SiteFooter";
}

export const shellContract: ShellSlots = {
  header: "SiteHeader",
  tabbar: "GameTabBar",
  routineStrip: "GamerRoutineStrip",
  main: "HubMain",
  footer: "SiteFooter",
};
