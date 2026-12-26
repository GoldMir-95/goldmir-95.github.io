/** 143-B og 이미지 생성기: 모든 라우트 opengraph-image.tsx 가 공유한다(og 누락 0).
 *  제목은 og-meta 상한(60자)으로 자르고, 도메인·외부 이미지는 박지 않는다. */
import { ImageResponse } from "next/og";
import { clampOg, OG_TITLE_MAX } from "../../../prototypes/nextjs-shell/lib/og-meta";

export const ogSize = { width: 1200, height: 630 };
export const ogContentType = "image/png";

export function makeOgImage(title: string, subtitle = "NEXA 게임 공략·데이터 허브") {
  return new ImageResponse(
    (
      <div style={{
        width: "100%", height: "100%", display: "flex", flexDirection: "column",
        justifyContent: "center", padding: 72, background: "#f7f8fa", color: "#1a2233",
        fontFamily: "sans-serif",
      }}>
        <div style={{ fontSize: 34, fontWeight: 700, color: "#c9184a", marginBottom: 24 }}>NEXA</div>
        <div style={{ fontSize: 64, fontWeight: 800, lineHeight: 1.15 }}>{clampOg(title, OG_TITLE_MAX)}</div>
        <div style={{ fontSize: 32, color: "#55606e", marginTop: 24 }}>{subtitle}</div>
      </div>
    ),
    { ...ogSize },
  );
}
