/**
 * Vercel 서버리스 번들용 통합검색 정적 JSON import.
 *
 * overlay/v1/[game]/route.ts 와 동일하게 저장소 루트 data/** JSON 을 정적 import 하여
 * Turbopack/Vercel 서버리스 청크에 직접 포함한다(파일시스템 cwd·outputFileTracing 누락 회피).
 * lol/duo-synergy.json 은 미수록 상태이므로 의도적으로 생략해 정직한 missing/0 폴백을 유지한다.
 * 218-A — ARC Raiders 82항목(data/games/arc-raiders/loadout-compare-v2.json)을 10번째 소스로 등록한다.
 * 232-A — 메이플스토리 보스 56·직업 15(data/maplestory/maple-data.json)를 11번째 소스로 등록한다.
 */
import silverPalaceMissions from "../../../data/game-data/silver-palace/missions.json";
import silverPalaceCharacters from "../../../data/game-data/silver-palace/characters.json";
import silverPalaceAttributes from "../../../data/game-data/silver-palace/attributes.json";
import lolChampions from "../../../data/lol/solo-snapshot.json";
import tftDecks from "../../../data/tft/meta.json";
import tftItems from "../../../data/tft/items.json";
import couponsBanner from "../../../data/generated/home-alerts-banner.json";
import tools from "../../../data/tool-pages.json";
import arcRaiders from "../../../data/games/arc-raiders/loadout-compare-v2.json";
import maplestoryData from "../../../data/maplestory/maple-data.json";
import type { UnifiedSourceKey } from "./unified-search";

export const BUNDLED_UNIFIED_RAW_FILES: Readonly<Partial<Record<UnifiedSourceKey, unknown>>> = {
  "silver-palace-missions": silverPalaceMissions,
  "silver-palace-characters": silverPalaceCharacters,
  "silver-palace-attributes": silverPalaceAttributes,
  "lol-champions": lolChampions,
  "tft-decks": tftDecks,
  "tft-items": tftItems,
  coupons: couponsBanner,
  tools,
  "arc-raiders": arcRaiders,
  maplestory: maplestoryData,
};
