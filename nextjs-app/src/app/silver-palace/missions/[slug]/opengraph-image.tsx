/** 143-B 실버 팰리스 임무 상세 og 이미지 (slug별 생성). */
import { makeOgImage, ogSize, ogContentType } from "../../../_og";
export const size = ogSize;
export const contentType = ogContentType;
export const alt = "실버 팰리스 임무 공략";
export default async function Image({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return makeOgImage(`실버 팰리스 임무 ${slug}`, "개요 → 준비물 → 단계별 공략 → 보상");
}
