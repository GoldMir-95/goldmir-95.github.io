/** 143-B LoL 허브 og 이미지. */
import { makeOgImage, ogSize, ogContentType } from "../_og";
export const size = ogSize;
export const contentType = ogContentType;
export const alt = "LoL 챔피언 — 협곡·증바람·아레나";
export default function Image() { return makeOgImage("LoL 챔피언", "협곡 · 증바람 · 아레나 3택"); }
