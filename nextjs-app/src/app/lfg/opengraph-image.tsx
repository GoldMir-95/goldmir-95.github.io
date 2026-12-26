/** 150-B LFG og 이미지 (기존 누락분 — 루트 폴백 대신 전용). */
import { makeOgImage, ogSize, ogContentType } from "../_og";
export const size = ogSize;
export const contentType = ogContentType;
export const alt = "파티 모집 — 게임·목적·마이크 필터";
export default function Image() {
  return makeOgImage("파티 모집", "게임·목적·마이크로 좁혀 10초 만에 모집");
}
