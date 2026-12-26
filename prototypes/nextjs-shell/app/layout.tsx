/**
 * 142-B App Router 공용 껍데기 프로토타입 (운영 미노출).
 * 정적 허브(site/extra/*)의 헤더·탭바·루틴 스트립·푸터 구조를 그대로 옮긴 계약 코드.
 * 실제 이관 시 metadata 는 scripts/build.py 의 OG 규칙(143-B 길이 상한)을 따른다.
 */
import type { ReactNode } from "react";
import { themeCssVars, type ThemeName } from "../theme-tokens";

export const metadata = {
  title: { default: "NEXA", template: "%s | NEXA" },
  openGraph: { type: "website", siteName: "NEXA", images: [{ width: 1200, height: 630 }] },
  twitter: { card: "summary_large_image" },
};

export default function RootLayout({
  children,
  theme = "light",
  game,
}: {
  children: ReactNode;
  theme?: ThemeName;
  game?: string;
}) {
  return (
    <html lang="ko" data-theme={theme} data-nxs-game={game} style={{ cssText: themeCssVars(theme) } as never}>
      <body>
        <header data-component="SiteHeader" />
        <nav data-component="GameTabBar" role="tablist" aria-label="게임 화면" />
        <div data-component="GamerRoutineStrip" />
        <main data-component="HubMain">{children}</main>
        <footer data-component="SiteFooter" />
      </body>
    </html>
  );
}
