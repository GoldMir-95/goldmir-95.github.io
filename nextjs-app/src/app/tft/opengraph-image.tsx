/** 143-B TFT 허브 og 이미지. */
import { makeOgImage, ogSize, ogContentType } from "../_og";
export const size = ogSize;
export const contentType = ogContentType;
export const alt = "TFT 덱 티어 — 고밀도 테이블";
export default function Image() { return makeOgImage("TFT 덱 티어", "고밀도 테이블 · 시너지/코스트 피벗"); }
