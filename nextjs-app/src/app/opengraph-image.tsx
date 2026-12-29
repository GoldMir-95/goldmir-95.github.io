/** 143-B 홈 og 이미지 (공용 생성기 재사용). */
import { makeOgImage, ogSize, ogContentType } from "./_og";
export const size = ogSize;
export const contentType = ogContentType;
export const alt = "TIERQ — 오늘 할 게임, 한눈에";
export default function Image() { return makeOgImage("오늘 할 게임, 한눈에"); }
