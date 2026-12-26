/** 142-B 루트 레이아웃 실조립: 테마 토큰 주입 + Shell(56px 헤더·검색·푸터 OptOut).
 *  metadata 는 og-meta 계약(제목 60자·설명 110자 상한, 도메인 하드코딩 없음). */
import type { ReactNode } from "react";
import { themeCssVars } from "../../../prototypes/nextjs-shell/theme-tokens";
import { buildOgMetadata } from "../../../prototypes/nextjs-shell/lib/og-meta";
import { Shell } from "./_shell";

export const metadata = buildOgMetadata({
  title: "NEXA — 게임 공략·데이터 허브",
  description: "TFT·실버 팰리스·LoL 공략과 데이터를 한곳에서. 확인된 정보만 빠르게 찾아보세요.",
});

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko" data-theme="light" style={{ cssText: themeCssVars("light") } as never}>
      <body style={{ margin: 0, background: "var(--nx-bg)", color: "var(--nx-text)", fontFamily: "sans-serif" }}>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
