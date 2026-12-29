/** 143-B og 이미지 생성기 + 150-B 동적 og:title/description 헬퍼.
 *  모든 라우트 opengraph-image.tsx 가 makeOgImage 를, page metadata 는
 *  ogMetadata 를 공유한다(og 누락 0). 제목 60자·설명 110자 상한(og-meta 계약),
 *  설명은 핵심 1줄만 남긴다. 도메인·외부 이미지는 박지 않는다 —
 *  canonical/og:url 은 호출자가 준 절대 URL만 쓴다. 149-B 페이지는
 *  buildOgMetadata 직접 호출 대신 이 헬퍼로 갈아끼우면 된다. */
import type { Metadata } from "next";
import { ImageResponse } from "next/og";
import {
  buildOgMetadata, clampOg, OG_DESC_MAX, OG_TITLE_MAX,
} from "../lib/og-meta";

export const ogSize = { width: 1200, height: 630 };
export const ogContentType = "image/png";
export { OG_DESC_MAX, OG_TITLE_MAX };

const DEFAULT_DESC = "TIERQ 게임 공략·데이터 허브";

/** 핵심 1줄 추출: 첫 비어 있지 않은 줄만, 마크다운/HTML 장식 제거.
 *  줄이 길면 첫 문장(마침표·느낌표·물음표 뒤 공백)까지만 남긴다.
 *  단, 첫 문장이 너무 짧으면(8자 미만) 줄 전체를 쓴다. */
export function coreLine(text: string): string {
  const first = String(text || "")
    .split(/\r?\n/)
    .map((line) => line.replace(/<[^>]*>/g, " ").replace(/^[#>*\-\s]+/, "")
      .replace(/[*_`]/g, "").replace(/\s+/g, " ").trim())
    .find(Boolean) ?? "";
  const sentence = first.match(/^(.{8,}?[.!?。])\s+\S/);
  return sentence ? sentence[1] : first;
}

export interface OgMetadataInput {
  title: string;
  /** 본문/소개 전문을 넘겨도 핵심 1줄로 줄여 og:description 에 넣는다. */
  description?: string;
  /** 절대 URL. 없으면 canonical/og:url 을 만들지 않는다(추측 금지). */
  url?: string;
  imageUrl?: string;
  type?: "website" | "article";
}

/** 동적 라우트(generateMetadata)용: 제목·설명을 상한으로 자르고
 *  openGraph/twitter 를 같은 값으로 맞춘 Next Metadata 를 돌려준다. */
export function ogMetadata(input: OgMetadataInput): Metadata {
  const description = clampOg(coreLine(input.description ?? "") || DEFAULT_DESC,
    OG_DESC_MAX);
  return buildOgMetadata({ ...input, description }) as Metadata;
}

export function makeOgImage(title: string, subtitle = DEFAULT_DESC) {
  return new ImageResponse(
    (
      <div style={{
        width: "100%", height: "100%", display: "flex", flexDirection: "column",
        justifyContent: "center", padding: 72, background: "#f7f8fa", color: "#1a2233",
        fontFamily: "sans-serif",
      }}>
        <div style={{ fontSize: 34, fontWeight: 700, color: "#c9184a", marginBottom: 24 }}>TIERQ</div>
        <div style={{ fontSize: 64, fontWeight: 800, lineHeight: 1.15 }}>{clampOg(title, OG_TITLE_MAX)}</div>
        <div style={{ fontSize: 32, color: "#55606e", marginTop: 24 }}>
          {clampOg(coreLine(subtitle) || DEFAULT_DESC, OG_TITLE_MAX)}
        </div>
      </div>
    ),
    { ...ogSize },
  );
}
