/** 142-B 루트 레이아웃 실조립: 테마 토큰 주입 + Shell(56px 헤더·검색·푸터 OptOut).
 *  metadata 는 og-meta 계약(제목 60자·설명 110자 상한, 도메인 하드코딩 없음). */
import type { ReactNode } from "react";
import { themeCssVars } from "../lib/theme-tokens";
import { buildOgMetadata } from "../lib/og-meta";
import { Shell } from "./_shell";
import { LoginButton } from "../components/LoginButton"; // 151-B 헤더 우측 로그인(준비 상태 정직 표기)
import "./globals.css"; // 149-B: --nx-* 토큰·공용 클래스 실로드

export const metadata = buildOgMetadata({
  title: "TIERQ — 게임 공략·데이터 허브",
  description: "TFT·실버 팰리스·LoL 공략과 데이터를 한곳에서. 확인된 정보만 빠르게 찾아보세요.",
});

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko" data-theme="light" style={{ cssText: themeCssVars("light") } as never}>
      <body style={{ margin: 0, background: "var(--nx-bg)", color: "var(--nx-text)", fontFamily: "sans-serif" }}>
        <Shell>{children}</Shell>
        <LoginButton />
      </body>
    </html>
  );
}
