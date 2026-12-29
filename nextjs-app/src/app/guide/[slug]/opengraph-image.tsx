/** 143-B 가이드 상세 og 이미지 (slug별 생성). */
import { makeOgImage, ogSize, ogContentType } from "../../_og";
export const size = ogSize;
export const contentType = ogContentType;
export const alt = "TIERQ 가이드";
export default async function Image({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return makeOgImage(`TIERQ 가이드 ${slug}`, "목차로 원하는 부분부터");
}
