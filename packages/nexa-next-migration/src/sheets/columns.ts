/**
 * 141-A 시트 열 계약 — 단일 출처는 저장소의 Python 검증기·스키마 JSON 이다.
 *   · 실버 팰리스 `missions`   : scripts/validate_missions_sheet.py  (10열 + 확장 3열 = 13필드)
 *   · 무한대(ANANTA) `ananta_missions` : data/schemas/ananta-missions.schema.json (공통 10열 + 확장 8열 = 18열)
 *
 * 아래 상수는 그 계약을 TypeScript 로 옮긴 초안이다. 이름·순서·구분자를 바꾸지 않는다
 * (tests/141a 가 Python 검증기·스키마 JSON 과 기계 대조한다).
 */

/** 109-A 운영팩 공통 10열 — 순서가 시트 헤더 순서다. */
export const BASE_SHEET_COLUMNS = [
  "status",
  "slug",
  "title",
  "aliases",
  "next_action",
  "location_or_requirement",
  "steps",
  "game_version",
  "verified_at",
  "source_url",
] as const;

export type BaseSheetColumn = (typeof BASE_SHEET_COLUMNS)[number];

/** 실버 팰리스 확장 3열 — 정적 JSON 에만 있는 필드도 시트 열로 두면 손실 없이 왕복한다. */
export const MISSIONS_EXTRA_COLUMNS = ["category", "tip", "likes"] as const;

/** 실버 팰리스 `missions` 시트 13열(필드). */
export const MISSIONS_COLUMNS = [...BASE_SHEET_COLUMNS, ...MISSIONS_EXTRA_COLUMNS] as const;

/** ANANTA 확장 8열 — schema x-nexa-columns.ananta_extension 그대로. */
export const ANANTA_EXTRA_COLUMNS = [
  "category",
  "region",
  "district",
  "chapter",
  "open_world_elements",
  "official_source_url",
  "tip",
  "likes",
] as const;

/** ANANTA `ananta_missions` 시트 18열 — schema x-nexa-columns.sheet_order 그대로. */
export const ANANTA_SHEET_COLUMNS = [...BASE_SHEET_COLUMNS, ...ANANTA_EXTRA_COLUMNS] as const;

/** 목록 열의 셀 구분자(115-A 셀 직렬화 규칙). */
export const LIST_COLUMNS = {
  aliases: "|",
  steps: "\n",
  open_world_elements: "|",
} as const;

export type ListColumn = keyof typeof LIST_COLUMNS;

/** 공통 필수 열(10열 중 옵션 aliases·source_url 제외). */
export const BASE_REQUIRED_COLUMNS = [
  "status",
  "slug",
  "title",
  "next_action",
  "location_or_requirement",
  "steps",
  "game_version",
  "verified_at",
] as const;

/** 실버 팰리스 필수 열 = 공통 + category(로더 scripts/game_data.py 규칙). */
export const MISSIONS_REQUIRED_COLUMNS = [...BASE_REQUIRED_COLUMNS, "category"] as const;

/** ANANTA 필수 열 = 공통 + category + region. */
export const ANANTA_REQUIRED_COLUMNS = [...BASE_REQUIRED_COLUMNS, "category", "region"] as const;

export const STATUS_VALUES = ["published", "draft"] as const;
export type SheetStatus = (typeof STATUS_VALUES)[number];

/** 외부 노출은 오직 이 값 하나만 허용한다. */
export const PUBLISHED_STATUS = "published" as const;

export const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
export const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
export const INTEGER_PATTERN = /^-?\d+$/;

/**
 * ANANTA 어휘 — data/games/ananta/locations.json · game_meta.json#official_links 에서 동결한 값.
 * 지도·공식 링크 데이터가 바뀌면 이 상수도 함께 갱신한다(tests/141a 가 대조).
 */
export const ANANTA_REGION_DISTRICTS: Readonly<Record<string, readonly string[]>> = {
  "nova-city": ["downtown", "residential", "financial", "nightlife"],
  chongxiao: ["longqi-village", "temple-district"],
};

export const ANANTA_OPEN_WORLD_GENERIC = ["exploration", "puzzle"] as const;
export const ANANTA_MARKER_TYPES = ["collectible", "shop", "vehicle", "quest", "boss", "npc"] as const;
export const ANANTA_LAYERS = ["ground", "sky", "underground"] as const;

/** official_source_url 허용 호스트 — game_meta.json#official_links(official_site·steam·press_release). */
export const ANANTA_OFFICIAL_HOSTS = ["www.anantagame.com", "store.steampowered.com", "prtimes.jp"] as const;
/** `*.anantagame.com` 하위 도메인만 허용한다(접미 우회 예: anantagame.com.evil.com 차단). */
export const ANANTA_OFFICIAL_HOST_SUFFIXES = ["anantagame.com"] as const;

export function anantaOpenWorldVocabulary(): string[] {
  return [
    ...ANANTA_OPEN_WORLD_GENERIC,
    ...ANANTA_MARKER_TYPES,
    ...ANANTA_LAYERS.map((layer) => `layer:${layer}`),
  ];
}

export function anantaRegionDistricts(): Record<string, string[]> {
  const out: Record<string, string[]> = {};
  for (const [region, districts] of Object.entries(ANANTA_REGION_DISTRICTS)) {
    out[region] = [...districts];
  }
  return out;
}

export function isAllowedOfficialHost(host: string): boolean {
  const lower = host.toLowerCase();
  if ((ANANTA_OFFICIAL_HOSTS as readonly string[]).includes(lower)) return true;
  return ANANTA_OFFICIAL_HOST_SUFFIXES.some(
    (suffix) => lower === suffix || lower.endsWith(`.${suffix}`),
  );
}

// --------------------------------------------------------------------------- 셀 직렬화 (115-A 규칙 그대로)
/** 목록 항목 1개 → 셀 문자열. `\` · 줄바꿈 · (구분자가 | 이면) `|` 를 이스케이프한다. */
export function escapeListPart(text: string, sep: string): string {
  let out = text
    .replaceAll("\\", "\\\\")
    .replaceAll("\n", "\\n")
    .replaceAll("\r", "\\r");
  if (sep !== "\n") out = out.replaceAll(sep, `\\${sep}`);
  return out;
}

/** 이스케이프된 셀 1개를 구분자로 나눈다(Python `_split_escaped` 포팅). */
export function splitEscaped(cell: string, sep: string): string[] {
  const parts: string[] = [];
  let buf = "";
  let i = 0;
  while (i < cell.length) {
    const ch = cell[i];
    if (ch === "\\" && i + 1 < cell.length) {
      const nxt = cell[i + 1];
      if (nxt === "n") buf += "\n";
      else if (nxt === "r") buf += "\r";
      else if (nxt === "\\") buf += "\\";
      else if (nxt === sep) buf += sep;
      else buf += nxt;
      i += 2;
      continue;
    }
    if (ch === sep) {
      parts.push(buf);
      buf = "";
      i += 1;
      continue;
    }
    buf += ch;
    i += 1;
  }
  parts.push(buf);
  return parts;
}

/** 문자열 목록 → 시트 셀 1개(이스케이프 포함). 빈 목록은 빈 셀. */
export function encodeList(values: readonly unknown[], sep: string): string {
  if (values.length === 0) return "";
  return values.map((v) => escapeListPart(String(v), sep)).join(sep);
}

/** 시트 셀 1개 → 문자열 목록. 빈 셀은 빈 목록([]). */
export function decodeList(cell: string, sep: string): string[] {
  if (cell === "") return [];
  return splitEscaped(cell, sep);
}
