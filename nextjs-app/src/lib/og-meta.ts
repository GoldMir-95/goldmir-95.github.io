/* 통합 이관: prototypes/nextjs-shell/lib/og-meta.ts 에서 복사 — nextjs-app 밖 import(Turbopack workspace root 거부·tsc react 해석 실패) 해소. 원본 프로토타입은 게이트 뒤 참조로 유지. */
/**
 * 142-B 소셜 공유 프리뷰(og) 최적화 계약 (운영 미노출).
 * 정적 빌드(scripts/build.py OG_TITLE/OG_DESC)와 같은 상한을 Next metadata 로 옮긴다:
 * 제목 60자·설명 110자, 넘으면 말줄임. canonical/og:url 은 호출자가 준 절대 URL만 쓰고
 * 도메인을 코드에 박지 않는다(독립 도메인 게이트 미충족).
 */
export const OG_TITLE_MAX = 60;
export const OG_DESC_MAX = 110;

export function clampOg(text: string, max: number): string {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  return clean.length <= max ? clean : clean.slice(0, max - 1).trimEnd() + "…";
}

export interface OgInput {
  title: string;
  description: string;
  /** 절대 URL. 없으면 canonical/og:url 을 만들지 않는다(추측 금지). */
  url?: string;
  imageUrl?: string;
  type?: "website" | "article";
}

export function buildOgMetadata(input: OgInput) {
  const title = clampOg(input.title, OG_TITLE_MAX);
  const description = clampOg(input.description, OG_DESC_MAX);
  return {
    title,
    description,
    ...(input.url ? { alternates: { canonical: input.url } } : {}),
    openGraph: {
      type: input.type ?? "website",
      siteName: "TIERQ",
      title,
      description,
      ...(input.url ? { url: input.url } : {}),
      ...(input.imageUrl
        ? { images: [{ url: input.imageUrl, width: 1200, height: 630, alt: title }] }
        : {}),
    },
    twitter: {
      card: "summary_large_image" as const,
      title,
      description,
      ...(input.imageUrl ? { images: [input.imageUrl] } : {}),
    },
  };
}
