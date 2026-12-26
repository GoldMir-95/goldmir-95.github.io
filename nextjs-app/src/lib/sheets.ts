/**
 * 149-A nextjs-app 시트 어댑터 — 단일 앱용으로 141-A `packages/nexa-next-migration` 의
 * 열 계약(columns) · 파서(validate) · 5분 캐시/Stale 폴백(cache) · Google Sheets 읽기 전용
 * 어댑터(google-sheets) · missions/ananta_missions 로더를 one module 로 통합한 것.
 *
 * 핵심 계약
 *   · 공통 10열(base) `missions`(13열 확장) · `ananta_missions`(18열 확장) 파싱.
 *   · **외부 노출은 `status === "published"` 행만** — draft 는 조용히 제외.
 *   · `slug` 는 필수 · 소문자/숫자/하이픈 · 시트 전체(초안 포함)에서 중복 금지 → 중복 slug 전부 제외.
 *   · 헤더/행 구조가 깨지면 공개 목록을 비운다(fail closed).
 *   · 5분 ISR(revalidate = 300)과 같은 300초 TTL 인메모리 캐시 + Stale 폴백(직전 정상 스냅샷 유지).
 *   · Stale 폴백 구조화 로그(127-A `127a-ops-log-v1`): ts · tab · event · cache_age_s ·
 *     upstream_status · fallback_used · error_code · rows_served. 자유 텍스트·원문 검색어 없음.
 *   · 환경변수가 없으면 외부 호출 0 · `not_connected_mock_contract_only`(빈 결과) 로 안전 폴백.
 *     환경변수 값은 로그·오류 메시지·응답에 절대 남기지 않는다.
 */
import { ENV_NAMES, readEnvValue, requireServerRuntime } from "./env";
import type {
  AnantaMissionRow,
  CacheResult,
  MissionRow,
  OpsLogEvent,
  OpsLogRecord,
  SheetHealthState,
  SheetKind,
  SheetParseResult,
  SheetSource,
  UpstreamErrorCode,
  UpstreamErrorKind,
} from "./types";

// ============================================================================ 열 계약 (단일 출처 = Python 검증기·스키마 JSON)
/** 공통 10열 — 순서가 시트 헤더 순서다 (115-A · 120-A 공통). */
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

/** 실버 팰리스 확장 3열. */
export const MISSIONS_EXTRA_COLUMNS = ["category", "tip", "likes"] as const;
/** 실버 팰리스 `missions` 시트 13열. */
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
/** 외부 노출은 오직 이 값 하나만 허용한다. */
export const PUBLISHED_STATUS = "published" as const;

export const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
export const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
export const INTEGER_PATTERN = /^-?\d+$/;

/** ANANTA 어휘 — data/games/ananta/locations.json · game_meta.json#official_links 에서 동결한 값. */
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
  return ANANTA_OFFICIAL_HOST_SUFFIXES.some((suffix) => lower === suffix || lower.endsWith(`.${suffix}`));
}

// --------------------------------------------------------------------------- 셀 직렬화 (115-A 규칙 그대로)
export function escapeListPart(text: string, sep: string): string {
  let out = text.replaceAll("\\", "\\\\").replaceAll("\n", "\\n").replaceAll("\r", "\\r");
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

export function encodeList(values: readonly unknown[], sep: string): string {
  if (values.length === 0) return "";
  return values.map((v) => escapeListPart(String(v), sep)).join(sep);
}

export function decodeList(cell: string, sep: string): string[] {
  if (cell === "") return [];
  return splitEscaped(cell, sep);
}

export function listSeparator(column: ListColumn): string {
  return LIST_COLUMNS[column];
}

// ============================================================================ 행 파싱 · 검증
export function isBlank(value: unknown): boolean {
  return value === null || value === undefined || (typeof value === "string" && value.trim() === "");
}

export function isValidIsoDate(value: unknown): boolean {
  if (typeof value !== "string" || !ISO_DATE_PATTERN.test(value)) return false;
  const [year, month, day] = value.split("-").map((part) => Number.parseInt(part, 10));
  const date = new Date(Date.UTC(year, month - 1, day));
  return (
    date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day
  );
}

export function isValidHttpUrl(value: unknown): boolean {
  if (typeof value !== "string" || value === "" || /\s/.test(value)) return false;
  try {
    const parsed = new URL(value);
    return (parsed.protocol === "http:" || parsed.protocol === "https:") && parsed.hostname !== "";
  } catch {
    return false;
  }
}

/** 헤더 셀 → 열 이름: BOM 제거 · 소문자 · 공백/하이픈 → 밑줄. */
export function normalizeHeaderName(raw: string): string {
  return raw.replace(/^\uFEFF/, "").trim().toLowerCase().replace(/[\s-]+/g, "_");
}

function allColumns(kind: SheetKind): readonly string[] {
  return kind === "ananta_missions" ? ANANTA_SHEET_COLUMNS : MISSIONS_COLUMNS;
}

/** 시트 행 → JSON 행 (손실 없는 디코드). */
export function decodeSheetRow(cells: Record<string, unknown>, kind: SheetKind): MissionRow {
  const row: Record<string, unknown> = {};

  for (const col of BASE_SHEET_COLUMNS) {
    const raw = cells[col];
    const text = raw === null || raw === undefined ? "" : String(raw);
    if (col === "aliases") {
      if (Array.isArray(raw)) row[col] = raw.map((v) => String(v));
      else row[col] = raw === null || raw === undefined ? [] : decodeList(text, LIST_COLUMNS.aliases);
    } else if (col === "steps") {
      if (Array.isArray(raw)) row[col] = raw.map((v) => String(v));
      else row[col] = raw === null || raw === undefined ? [] : decodeList(text, LIST_COLUMNS.steps);
    } else if (col === "source_url") {
      if (text === "") continue; // 옵션 — 빈 셀은 필드 생략(115-A 규칙)
      row[col] = text;
    } else {
      row[col] = text;
    }
  }

  const extras = kind === "ananta_missions" ? ANANTA_EXTRA_COLUMNS : MISSIONS_EXTRA_COLUMNS;
  for (const col of extras) {
    if (!(col in cells)) continue;
    const raw = cells[col];
    const text = raw === null || raw === undefined ? "" : String(raw);
    const listSep = (LIST_COLUMNS as Record<string, string>)[col];
    if (listSep !== undefined) {
      if (Array.isArray(raw)) row[col] = raw.map((v) => String(v));
      else if (text === "") row[col] = [];
      else row[col] = decodeList(text, listSep);
    } else if (col === "likes") {
      if (text === "") continue;
      const trimmed = text.trim();
      row[col] = INTEGER_PATTERN.test(trimmed) ? Number.parseInt(trimmed, 10) : text;
    } else {
      if (text === "") continue;
      row[col] = text;
    }
  }

  const known = allColumns(kind) as readonly string[];
  for (const [key, value] of Object.entries(cells)) {
    if (!known.includes(key)) row[key] = value; // 스키마 밖 열도 손실 없이 통과
  }
  return row as MissionRow;
}

/** 행 1개 검증 — 문제 목록(빈 배열이면 통과). */
export function validateSheetRow(row: Record<string, unknown>, index: number, kind: SheetKind): string[] {
  const slugValue = row.slug;
  const where =
    typeof slugValue === "string" && slugValue.trim() !== ""
      ? `rows[${index}] (${slugValue})`
      : `rows[${index}]`;
  const problems: string[] = [];
  const required: readonly string[] = kind === "ananta_missions" ? ANANTA_REQUIRED_COLUMNS : MISSIONS_REQUIRED_COLUMNS;

  for (const col of required) {
    if (!(col in row)) {
      problems.push(`${where}: 필수 열 '${col}' 누락`);
      continue;
    }
    const value = row[col];
    if (col === "steps") {
      if (!Array.isArray(value)) problems.push(`${where}: 'steps' 는 문자열 배열이어야 합니다`);
      else if (value.length === 0) problems.push(`${where}: 'steps' 가 빈 목록입니다`);
      else if (value.some((item) => isBlank(item))) problems.push(`${where}: 'steps' 에 빈 문자열 항목이 있습니다`);
      else if (value.some((item) => typeof item !== "string")) problems.push(`${where}: 'steps' 항목은 모두 문자열이어야 합니다`);
    } else if (isBlank(value)) {
      problems.push(`${where}: 필수 열 '${col}' 가 빈 값입니다`);
    }
  }

  const status = row.status;
  if (!isBlank(status) && !(STATUS_VALUES as readonly string[]).includes(String(status))) {
    problems.push(`${where}: status ${JSON.stringify(status)} 는 ${JSON.stringify(STATUS_VALUES)} 중 하나여야 합니다`);
  }

  if (!isBlank(slugValue)) {
    if (typeof slugValue !== "string" || !SLUG_PATTERN.test(slugValue)) {
      problems.push(`${where}: slug ${JSON.stringify(slugValue)} 는 소문자·숫자·하이픈만 씁니다(^[a-z0-9]+(-[a-z0-9]+)*$)`);
    }
  }

  for (const col of ["title", "next_action", "location_or_requirement", "game_version"]) {
    const value = row[col];
    if (col in row && !isBlank(value) && typeof value !== "string") {
      problems.push(`${where}: '${col}' 는 문자열이어야 합니다`);
    }
  }

  if ("aliases" in row && row.aliases !== null && row.aliases !== undefined) {
    const aliases = row.aliases;
    if (!Array.isArray(aliases)) {
      problems.push(`${where}: 'aliases' 는 문자열 배열이어야 합니다`);
    } else {
      const seen = new Set<string>();
      for (const item of aliases) {
        if (typeof item !== "string" || item.trim() === "") {
          problems.push(`${where}: 'aliases' 에 빈 값이 있습니다`);
          continue;
        }
        const key = item.trim().toLowerCase();
        if (seen.has(key)) problems.push(`${where}: 'aliases' 중복 ${JSON.stringify(item)}`);
        seen.add(key);
      }
    }
  }

  if (!isBlank(row.verified_at) && !isValidIsoDate(row.verified_at)) {
    problems.push(`${where}: verified_at ${JSON.stringify(row.verified_at)} 는 YYYY-MM-DD 실제 날짜여야 합니다`);
  }

  if ("source_url" in row && row.source_url !== null && row.source_url !== undefined) {
    const sourceUrl = row.source_url;
    if (typeof sourceUrl !== "string") problems.push(`${where}: 'source_url' 는 문자열이어야 합니다`);
    else if (sourceUrl.trim() === "") problems.push(`${where}: 'source_url' 가 빈 문자열입니다`);
    else if (!isValidHttpUrl(sourceUrl)) problems.push(`${where}: source_url ${JSON.stringify(sourceUrl)} 는 http(s) URL 이어야 합니다`);
  }

  if (!isBlank(row.category) && typeof row.category !== "string") {
    problems.push(`${where}: 'category' 는 문자열이어야 합니다`);
  }
  if ("tip" in row && row.tip !== null && row.tip !== undefined && typeof row.tip !== "string") {
    problems.push(`${where}: 'tip' 는 문자열이어야 합니다`);
  }
  if ("likes" in row && row.likes !== null && row.likes !== undefined) {
    const likes = row.likes;
    if (typeof likes !== "number" || !Number.isInteger(likes)) {
      problems.push(`${where}: 'likes' 는 정수여야 합니다 (현재 ${JSON.stringify(likes)})`);
    } else if (likes < 0) {
      problems.push(`${where}: 'likes' 는 0 이상이어야 합니다 (현재 ${likes})`);
    }
  }

  if (kind === "ananta_missions") {
    problems.push(...validateAnantaExtras(row, where));
  }
  return problems;
}

function validateAnantaExtras(row: Record<string, unknown>, where: string): string[] {
  const problems: string[] = [];
  const region = row.region;

  if (isBlank(region) || typeof region !== "string") {
    problems.push(`${where}: 필수 열 'region' 이 비어 있거나 문자열이 아닙니다`);
  } else if (!(region in ANANTA_REGION_DISTRICTS)) {
    problems.push(
      `${where}: region ${JSON.stringify(region)} 은 locations.json 도시 id ${JSON.stringify(Object.keys(ANANTA_REGION_DISTRICTS))} 중 하나여야 합니다`,
    );
  }

  if ("district" in row && row.district !== null && row.district !== undefined) {
    const district = row.district;
    if (typeof district !== "string") {
      problems.push(`${where}: 'district' 는 문자열이어야 합니다`);
    } else if (district.trim() === "") {
      problems.push(`${where}: 'district' 가 빈 문자열입니다`);
    } else if (typeof region === "string" && region in ANANTA_REGION_DISTRICTS) {
      if (!ANANTA_REGION_DISTRICTS[region].includes(district)) {
        problems.push(
          `${where}: district ${JSON.stringify(district)} 는 region ${JSON.stringify(region)} 의 구역 id ${JSON.stringify(ANANTA_REGION_DISTRICTS[region])} 중 하나여야 합니다`,
        );
      }
    } else {
      const known = Object.values(ANANTA_REGION_DISTRICTS).flat();
      if (!known.includes(district)) {
        problems.push(`${where}: district ${JSON.stringify(district)} 는 locations.json 구역 id ${JSON.stringify([...new Set(known)])} 중 하나여야 합니다`);
      }
    }
  }

  if ("chapter" in row && row.chapter !== null && row.chapter !== undefined) {
    const chapter = row.chapter;
    if (typeof chapter !== "string") problems.push(`${where}: 'chapter' 는 문자열이어야 합니다`);
    else if (chapter.trim() === "") problems.push(`${where}: 'chapter' 가 빈 문자열입니다`);
  }

  if ("open_world_elements" in row && row.open_world_elements !== null && row.open_world_elements !== undefined) {
    const elements = row.open_world_elements;
    if (!Array.isArray(elements)) {
      problems.push(`${where}: 'open_world_elements' 는 문자열 배열이어야 합니다`);
    } else {
      const vocab = anantaOpenWorldVocabulary();
      const seen = new Set<string>();
      for (const item of elements) {
        if (typeof item !== "string" || item.trim() === "") {
          problems.push(`${where}: 'open_world_elements' 에 빈 값이 있습니다`);
          continue;
        }
        if (!vocab.includes(item)) {
          problems.push(`${where}: open_world_elements ${JSON.stringify(item)} 은 허용 목록 ${JSON.stringify(vocab)} 에 없습니다`);
        }
        if (seen.has(item)) problems.push(`${where}: 'open_world_elements' 중복 ${JSON.stringify(item)}`);
        seen.add(item);
      }
    }
  }

  const official = row.official_source_url;
  if (official !== undefined && official !== null) {
    if (typeof official !== "string") {
      problems.push(`${where}: 'official_source_url' 는 문자열이어야 합니다`);
    } else if (official.trim() === "") {
      problems.push(`${where}: 'official_source_url' 가 빈 문자열입니다`);
    } else if (!isValidHttpUrl(official)) {
      problems.push(`${where}: official_source_url ${JSON.stringify(official)} 는 http(s) URL 이어야 합니다`);
    } else {
      const host = new URL(official).hostname.toLowerCase();
      if (!isAllowedOfficialHost(host)) {
        problems.push(
          `${where}: official_source_url 호스트 ${JSON.stringify(host)} 는 공식 출처가 아닙니다(허용 ${JSON.stringify([...ANANTA_OFFICIAL_HOSTS])} · *.${ANANTA_OFFICIAL_HOST_SUFFIXES.join(", *.")})`,
        );
      }
    }
  }
  if (row.status === "published" && isBlank(official)) {
    problems.push(`${where}: status 'published' 행은 'official_source_url'(공식 출처 URL)이 필수입니다`);
  }
  return problems;
}

/** 시트 전체 파싱 → published 행만 · draft · 중복 slug · 검증 실패 행 제외 · 구조 오류는 fail closed. */
export function parseSheet<T extends MissionRow = MissionRow>(values: unknown, kind: SheetKind): SheetParseResult<T> {
  const columns = allColumns(kind);
  const requiredColumns: readonly string[] = kind === "ananta_missions" ? ANANTA_REQUIRED_COLUMNS : MISSIONS_REQUIRED_COLUMNS;
  const result: SheetParseResult<T> = {
    ok: false,
    blocked: false,
    columns,
    total_rows: 0,
    header: [],
    structural_errors: [],
    problems: [],
    published: [],
    draft_excluded: 0,
    duplicate_slug_excluded: 0,
    invalid_excluded: 0,
    duplicate_slugs: {},
  };

  if (!Array.isArray(values) || values.length === 0) {
    result.structural_errors.push("빈 응답 — 헤더 행이 없습니다");
    result.blocked = true;
    return result;
  }
  const headerRaw = values[0];
  if (!Array.isArray(headerRaw)) {
    result.structural_errors.push("헤더 행이 배열이 아닙니다");
    result.blocked = true;
    return result;
  }

  const header = headerRaw.map((cell) => normalizeHeaderName(cell === null || cell === undefined ? "" : String(cell)));
  result.header = header;
  const seen = new Map<string, number>();
  const emptyIndexes: number[] = [];
  header.forEach((name, i) => {
    if (name === "") emptyIndexes.push(i);
    else if (seen.has(name)) {
      result.structural_errors.push(`헤더 열 이름 중복: '${name}' (열 ${seen.get(name)} · ${i})`);
    } else seen.set(name, i);
  });
  if (emptyIndexes.length > 0) result.structural_errors.push(`빈 헤더 이름: 열 ${emptyIndexes.join(", ")}`);
  const missingRequired = requiredColumns.filter((col) => !seen.has(col));
  if (missingRequired.length > 0) {
    result.structural_errors.push(`필수 헤더 누락: ${missingRequired.join(", ")}`);
  }

  const dataRows = values.slice(1);
  result.total_rows = dataRows.length;
  if (result.structural_errors.length > 0) {
    // 구조가 깨진 시트는 일부만 노출하지 않는다 — 공개 목록 비움(fail closed).
    result.blocked = true;
    return result;
  }

  const decoded: Array<{ index: number; row: MissionRow; problems: string[]; duplicated: boolean }> = [];
  const slugIndexes = new Map<string, number[]>();

  dataRows.forEach((rawRow, offset) => {
    const index = offset + 1; // 시트 행 번호(헤더 = 1행)
    if (!Array.isArray(rawRow)) {
      result.problems.push(`rows[${index}]: 행이 배열이 아닙니다`);
      result.invalid_excluded += 1;
      return;
    }
    if (rawRow.length > header.length) {
      result.problems.push(`rows[${index}]: 행 길이(${rawRow.length})가 헤더 열 수(${header.length})보다 깁니다`);
      result.invalid_excluded += 1;
      return;
    }
    const cells: Record<string, unknown> = {};
    for (let c = 0; c < header.length; c += 1) {
      const cell = c < rawRow.length ? rawRow[c] : "";
      cells[header[c]] = cell === null || cell === undefined ? "" : String(cell);
    }
    const row = decodeSheetRow(cells, kind);
    const problems = validateSheetRow(row as unknown as Record<string, unknown>, index, kind);
    if (typeof row.slug === "string" && row.slug.trim() !== "") {
      const list = slugIndexes.get(row.slug) ?? [];
      list.push(index);
      slugIndexes.set(row.slug, list);
    }
    decoded.push({ index, row, problems, duplicated: false });
  });

  for (const [slug, list] of slugIndexes) {
    if (list.length > 1) result.duplicate_slugs[slug] = list;
  }
  const duplicateSlugs = new Set(Object.keys(result.duplicate_slugs));

  for (const item of decoded) {
    const slug = typeof item.row.slug === "string" ? item.row.slug : "";
    const duplicated = slug !== "" && duplicateSlugs.has(slug);
    item.duplicated = duplicated;
    if (duplicated) {
      result.duplicate_slug_excluded += 1;
      const others = result.duplicate_slugs[slug].filter((n) => n !== item.index);
      result.problems.push(`rows[${item.index}] (${slug}): slug 중복 — rows[${others.join(", ")}] 와 같습니다`);
    }
    for (const problem of item.problems) result.problems.push(problem);
    if (item.problems.length > 0) {
      result.invalid_excluded += 1;
      continue;
    }
    if (duplicated) continue; // 초안 포함 시트 전체에서 중복 slug → 공개 제외
    if (item.row.status === "draft") {
      result.draft_excluded += 1;
      continue; // draft 는 조용히 제외
    }
    if (item.row.status === "published") {
      result.published.push(item.row as unknown as T);
    }
  }

  result.ok = result.problems.length === 0;
  return result;
}

export function parseMissionsSheet(values: unknown): SheetParseResult<MissionRow> {
  return parseSheet<MissionRow>(values, "missions");
}

export function parseAnantaMissionsSheet(values: unknown): SheetParseResult<AnantaMissionRow> {
  return parseSheet<AnantaMissionRow>(values, "ananta_missions");
}

/** 공개 행 배열만 돌려주는 헬퍼(캐시 스냅샷 적재용). */
export function publishedRows<T extends MissionRow>(rows: readonly T[]): T[] {
  return rows.filter((row) => row.status === "published");
}

// ============================================================================ 5분 캐시 · Stale 폴백 · 구조화 로그
export const TTL_SECONDS = 300;
export const ISR_REVALIDATE_SECONDS = 300;
export const DEFAULT_SHEET_TIMEOUT_MS = 5000;
export const WARN_STALE_FALLBACK = "stale_cache_fallback" as const;
export const WARN_COLD_START_FAILURE = "cold_start_upstream_failure" as const;
export const OPS_LOG_EVENTS = [
  "cache_hit_fresh",
  "upstream_refresh_ok",
  "stale_cache_fallback",
  "cold_start_upstream_failure",
] as const;

export type UpstreamErrorKindAlias = UpstreamErrorKind;

export class UpstreamError extends Error {
  readonly kind: UpstreamErrorKind;
  readonly status: number | null;

  constructor(kind: UpstreamErrorKind, message: string, status: number | null = null) {
    super(message);
    this.name = "UpstreamError";
    this.kind = kind;
    this.status = status;
  }
}

export function classifyUpstreamError(error: unknown): { code: UpstreamErrorCode; status: number } {
  if (error instanceof UpstreamError) {
    if (error.kind === "timeout") return { code: "upstream_timeout", status: 504 };
    if (error.kind === "invalid_payload") return { code: "upstream_invalid_payload", status: 502 };
    if (error.kind === "http" && error.status !== null) {
      return { code: "upstream_5xx", status: error.status };
    }
    return { code: "upstream_error", status: error.status ?? 500 };
  }
  const name = error instanceof Error ? error.name : "";
  const message = error instanceof Error ? error.message : String(error ?? "");
  if (name === "AbortError" || name === "TimeoutError" || /timeout|timed out|aborted/i.test(message)) {
    return { code: "upstream_timeout", status: 504 };
  }
  const statusMatch = message.match(/\b5\d\d\b/);
  if (statusMatch) return { code: "upstream_5xx", status: Number.parseInt(statusMatch[0], 10) };
  return { code: "upstream_error", status: 500 };
}

function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error ?? "unknown upstream error");
}

/** 구조화 운영 로그 1줄 출력 — 127-A `127a-ops-log-v1` 필드만 · 값은 문자열·숫자·불리언뿐. */
export function emitOpsLog(record: OpsLogRecord): void {
  try {
    console.info(JSON.stringify(record));
  } catch {
    // 로깅 실패가 요청 처리에 영향을 주지 않는다.
  }
}

export interface CacheStateSnapshot {
  initialized: boolean;
  source: SheetSource | "uninitialized";
  fetched_at: number | null;
  cache_age_s: number | null;
  rows: number;
  upstream_calls: number;
  last_event: OpsLogEvent | null;
  last_error_code: UpstreamErrorCode | null;
  stale_fallback_used: boolean;
}

export interface CacheOptions<T> {
  ttlSeconds?: number;
  timeoutMs?: number;
  tab?: string;
  countRows?: (value: T) => number;
  nowMs?: () => number;
  onLog?: (record: OpsLogRecord) => void;
}

export class StaleWhileErrorCache<T> {
  private readonly loader: (signal: AbortSignal) => Promise<T>;
  private readonly ttlSeconds: number;
  private readonly timeoutMs: number;
  private readonly tab: string;
  private readonly countRows: (value: T) => number;
  private readonly nowMs: () => number;
  private readonly onLog: (record: OpsLogRecord) => void;

  private value: T | null = null;
  private fetchedAt: number | null = null;
  private upstreamCalls = 0;
  private inflight: Promise<{ value: T | null; error: unknown }> | null = null;
  private lastEvent: OpsLogEvent | null = null;
  private lastErrorCode: UpstreamErrorCode | null = null;
  private lastStale = false;

  constructor(loader: (signal: AbortSignal) => Promise<T>, options: CacheOptions<T> = {}) {
    this.loader = loader;
    this.ttlSeconds = options.ttlSeconds ?? TTL_SECONDS;
    this.timeoutMs = options.timeoutMs ?? DEFAULT_SHEET_TIMEOUT_MS;
    this.tab = options.tab ?? "missions";
    this.countRows = options.countRows ?? (() => 0);
    this.nowMs = options.nowMs ?? (() => Date.now());
    this.onLog = options.onLog ?? emitOpsLog;
    if (this.ttlSeconds <= 0) throw new Error("ttlSeconds 는 1 이상이어야 합니다");
  }

  get upstream_calls(): number {
    return this.upstreamCalls;
  }

  private hasCache(): boolean {
    return this.value !== null && this.fetchedAt !== null;
  }

  private async loadOnce(): Promise<{ value: T | null; error: unknown }> {
    this.upstreamCalls += 1;
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, this.timeoutMs);
    try {
      const loaded = await this.loader(controller.signal);
      if (loaded === null || loaded === undefined) {
        throw new UpstreamError("invalid_payload", "upstream returned empty payload");
      }
      return { value: loaded, error: null };
    } catch (error) {
      if (timedOut) {
        return { value: null, error: new UpstreamError("timeout", `upstream timeout after ${this.timeoutMs}ms`) };
      }
      return { value: null, error };
    } finally {
      clearTimeout(timer);
    }
  }

  /** now(초) 기준 캐시 조회. 만료면 업스트림 시도(성공 갱신 · 실패 시 직전 스냅샷 유지). */
  async get(nowSeconds?: number): Promise<CacheResult<T>> {
    const now = nowSeconds === undefined ? this.nowMs() / 1000 : nowSeconds;

    if (this.hasCache() && this.fetchedAt !== null && now - this.fetchedAt < this.ttlSeconds) {
      const result: CacheResult<T> = {
        value: this.value,
        source: "cache",
        stale: false,
        warning: null,
        error: null,
        error_code: null,
        upstream_status: null,
        upstream_called: false,
        upstream_calls: this.upstreamCalls,
        fetched_at: this.fetchedAt,
        cache_age: now - this.fetchedAt,
      };
      this.recordLog(result, now);
      return result;
    }

    if (this.inflight === null) {
      this.inflight = this.loadOnce().finally(() => {
        this.inflight = null;
      });
    }
    const { value, error } = await this.inflight;

    if (value !== null) {
      // 성공 갱신 — 새 값으로 교체(TTL 반열린 경계: age < ttl 이 신선)
      this.value = value;
      this.fetchedAt = now;
      this.lastStale = false;
      const result: CacheResult<T> = {
        value,
        source: "fresh",
        stale: false,
        warning: null,
        error: null,
        error_code: null,
        upstream_status: 200,
        upstream_called: true,
        upstream_calls: this.upstreamCalls,
        fetched_at: now,
        cache_age: 0,
      };
      this.recordLog(result, now);
      return result;
    }

    const { code, status } = classifyUpstreamError(error);
    if (this.hasCache()) {
      // 직전 정상 스냅샷 유지 — fetched_at 은 바꾸지 않는다(다음 조회에서 재시도).
      const result: CacheResult<T> = {
        value: this.value,
        source: "stale",
        stale: true,
        warning: WARN_STALE_FALLBACK,
        error: errorMessage(error),
        error_code: code,
        upstream_status: status,
        upstream_called: true,
        upstream_calls: this.upstreamCalls,
        fetched_at: this.fetchedAt,
        cache_age: this.fetchedAt === null ? null : now - this.fetchedAt,
      };
      this.recordLog(result, now);
      return result;
    }

    // 콜드 스타트 실패 — 예외를 던지지 않고 빈 값 + 경고 플래그.
    const result: CacheResult<T> = {
      value: null,
      source: "empty",
      stale: false,
      warning: WARN_COLD_START_FAILURE,
      error: errorMessage(error),
      error_code: code,
      upstream_status: status,
      upstream_called: true,
      upstream_calls: this.upstreamCalls,
      fetched_at: null,
      cache_age: null,
    };
    this.recordLog(result, now);
    return result;
  }

  /** 캐시 조회 결과 → 127-A 운영 로그 1줄. */
  toOpsLogRecord(result: CacheResult<T>, nowIso: string): OpsLogRecord {
    const event: OpsLogEvent =
      result.source === "cache"
        ? "cache_hit_fresh"
        : result.source === "fresh"
          ? "upstream_refresh_ok"
          : result.source === "stale"
            ? WARN_STALE_FALLBACK
            : WARN_COLD_START_FAILURE;
    const rowsServed = result.value === null ? 0 : this.countRows(result.value);
    return {
      ts: nowIso,
      tab: this.tab,
      event,
      cache_age_s: result.cache_age,
      upstream_status: result.upstream_status,
      fallback_used: result.stale,
      error_code: result.error_code,
      rows_served: rowsServed,
    };
  }

  private recordLog(result: CacheResult<T>, nowSeconds: number): void {
    const record = this.toOpsLogRecord(result, new Date(nowSeconds * 1000).toISOString());
    this.lastEvent = record.event;
    this.lastErrorCode = record.error_code;
    this.lastStale = result.stale;
    this.onLog(record);
  }

  /** health 라우트용 현재 캐시 상태(업스트림 호출 없음). */
  state(nowSeconds?: number): CacheStateSnapshot {
    const now = nowSeconds === undefined ? this.nowMs() / 1000 : nowSeconds;
    const age = this.fetchedAt === null ? null : now - this.fetchedAt;
    return {
      initialized: this.hasCache(),
      source: !this.hasCache() ? "uninitialized" : this.lastStale ? "stale" : "cache",
      fetched_at: this.fetchedAt,
      cache_age_s: age,
      rows: this.value === null ? 0 : this.countRows(this.value),
      upstream_calls: this.upstreamCalls,
      last_event: this.lastEvent,
      last_error_code: this.lastErrorCode,
      stale_fallback_used: this.lastStale,
    };
  }

  /** 테스트·수동 초기화용. */
  reset(): void {
    this.value = null;
    this.fetchedAt = null;
    this.inflight = null;
    this.lastEvent = null;
    this.lastErrorCode = null;
    this.lastStale = false;
  }
}

/** 연결 전 상태를 나타내는 공통 결과 — 업스트림 호출 0. */
export function notConnectedResult<T>(tab: string): CacheResult<T> {
  return {
    value: null,
    source: "empty",
    stale: false,
    warning: null,
    error: `${tab}: not_connected_mock_contract_only`,
    error_code: null,
    upstream_status: null,
    upstream_called: false,
    upstream_calls: 0,
    fetched_at: null,
    cache_age: null,
  };
}

export function isStaleSuccess<T>(result: CacheResult<T>): boolean {
  return result.stale === true && result.value !== null;
}

// ============================================================================ Google Sheets 읽기 전용 어댑터
export const SHEETS_API_BASE = "https://sheets.googleapis.com/v4/spreadsheets";
export const SHEETS_READONLY_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly";
export const DEFAULT_SHEET_CACHE_TTL_SECONDS = 300;

export interface SheetTarget {
  sheetId: string;
  tab: string;
  range: string;
}

export type SheetConnectionState = "not_connected_mock_contract_only" | "credentials_present_live_unverified";

export interface SheetConnectionStatus {
  status: SheetConnectionState;
  live_fetch_attempted: false;
  missing: string[];
}

/** 실버 팰리스 `missions` 시트 대상. 시트 ID 가 없으면 null(연결 전). */
export function readMissionsSheetTarget(): SheetTarget | null {
  const sheetId = readEnvValue(ENV_NAMES.missionsSheetId);
  if (!sheetId) return null;
  const tab = readEnvValue(ENV_NAMES.missionsSheetTab) ?? "missions";
  const range = readEnvValue(ENV_NAMES.missionsSheetRange) ?? `${tab}!A1:M`;
  return { sheetId, tab, range };
}

/** ANANTA `ananta_missions` 시트 대상(공통 10열 + 확장 8열 = 18열 → A1:R). */
export function readAnantaSheetTarget(): SheetTarget | null {
  const sheetId = readEnvValue(ENV_NAMES.anantaSheetId);
  if (!sheetId) return null;
  const tab = readEnvValue(ENV_NAMES.anantaSheetTab) ?? "ananta_missions";
  const range = readEnvValue(ENV_NAMES.anantaSheetRange) ?? `${tab}!A1:R`;
  return { sheetId, tab, range };
}

/** 캐시 TTL(기본 300초 = 5분 ISR 과 동일) · 업스트림 타임아웃(기본 5000ms). */
export function readSheetAdapterOptions(): { ttlSeconds: number; timeoutMs: number } {
  const ttlRaw = readEnvValue(ENV_NAMES.sheetCacheTtlSeconds);
  const timeoutRaw = readEnvValue(ENV_NAMES.sheetFetchTimeoutMs);
  const ttl = ttlRaw === null ? Number.NaN : Number.parseInt(ttlRaw, 10);
  const timeout = timeoutRaw === null ? Number.NaN : Number.parseInt(timeoutRaw, 10);
  return {
    ttlSeconds: Number.isFinite(ttl) && ttl > 0 ? ttl : DEFAULT_SHEET_CACHE_TTL_SECONDS,
    timeoutMs: Number.isFinite(timeout) && timeout > 0 ? timeout : DEFAULT_SHEET_TIMEOUT_MS,
  };
}

/** 환경변수의 존재 여부만 확인한다 — 값은 읽어서 출력하지 않는다. */
export function sheetsConnectionStatus(target: SheetTarget | null, sheetIdVar: string): SheetConnectionStatus {
  const hasServiceAccount =
    Boolean(readEnvValue(ENV_NAMES.googleServiceAccountEmail)) && Boolean(readEnvValue(ENV_NAMES.googlePrivateKey));
  const hasCredentialsFile = Boolean(readEnvValue(ENV_NAMES.googleApplicationCredentials));
  const hasCredentials = hasServiceAccount || hasCredentialsFile;
  const missing: string[] = [];
  if (!target) missing.push(sheetIdVar);
  if (!hasCredentials) {
    missing.push(ENV_NAMES.googleServiceAccountEmail, ENV_NAMES.googlePrivateKey);
  }
  return {
    status: missing.length === 0 ? "credentials_present_live_unverified" : "not_connected_mock_contract_only",
    live_fetch_attempted: false,
    missing,
  };
}

export interface GoogleServiceAccountCredentials {
  client_email: string;
  private_key: string;
}

/** 서비스 계정 자격증명 — 환경변수(이메일 + 개인키)에서만 만든다. */
export function readGoogleCredentialsFromEnv(): GoogleServiceAccountCredentials | null {
  const email = readEnvValue(ENV_NAMES.googleServiceAccountEmail);
  const rawKey = process.env[ENV_NAMES.googlePrivateKey];
  if (!email || !rawKey) return null;
  // Vercel 환경변수에는 줄바꿈이 `\n` 문자열로 들어가므로 실제 줄바꿈으로 되돌린다.
  const privateKey = rawKey.includes("\\n") ? rawKey.replaceAll("\\n", "\n") : rawKey;
  return { client_email: email, private_key: privateKey };
}

interface GoogleAuthLike {
  getClient(): Promise<{ getAccessToken(): Promise<{ token?: string | null } | null> }>;
}

/** OAuth2 액세스 토큰 — google-auth-library 를 서버 런타임에서만 동적 import 한다. */
export async function getGoogleAccessToken(): Promise<string> {
  requireServerRuntime("google sheets access token");
  const credentials = readGoogleCredentialsFromEnv();
  const authModule = (await import("google-auth-library")) as unknown as {
    GoogleAuth: new (options: { credentials?: GoogleServiceAccountCredentials; scopes?: string[] }) => GoogleAuthLike;
  };
  const auth = credentials
    ? new authModule.GoogleAuth({ credentials, scopes: [SHEETS_READONLY_SCOPE] })
    : new authModule.GoogleAuth({ scopes: [SHEETS_READONLY_SCOPE] });
  const client = await auth.getClient();
  const token = await client.getAccessToken();
  if (!token || !token.token) {
    throw new UpstreamError("unknown", "google access token unavailable");
  }
  return token.token;
}

export type SheetValues = string[][];

export interface FetchSheetValuesInit {
  fetchImpl?: typeof fetch;
  accessToken?: string;
  signal?: AbortSignal;
}

/**
 * Google Sheets API v4 `values.get` — ROWS · FORMATTED_VALUE(셀 문자열 그대로) 조회.
 * 비 2xx 는 UpstreamError("http", status) 로 던져 캐시가 Stale 폴백·오류 분류를 하게 한다.
 */
export async function fetchSheetValues(target: SheetTarget, init: FetchSheetValuesInit = {}): Promise<SheetValues> {
  requireServerRuntime("google sheets fetch");
  const fetchFn = init.fetchImpl ?? fetch;
  const accessToken = init.accessToken ?? (await getGoogleAccessToken());
  const url =
    `${SHEETS_API_BASE}/${encodeURIComponent(target.sheetId)}/values/` +
    `${encodeURIComponent(target.range)}?majorDimension=ROWS&valueRenderOption=FORMATTED_VALUE`;

  const response = await fetchFn(url, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      Accept: "application/json",
    },
    signal: init.signal,
    cache: "no-store",
  });

  if (!response.ok) {
    throw new UpstreamError("http", `sheets upstream status ${response.status}`, response.status);
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new UpstreamError("invalid_payload", "sheets response is not valid JSON");
  }
  if (payload === null || typeof payload !== "object") {
    throw new UpstreamError("invalid_payload", "sheets response is not an object");
  }
  const values = (payload as { values?: unknown }).values;
  if (values === undefined) return []; // 빈 시트 — 헤더 없음 → 파서가 빈 응답으로 차단
  if (!Array.isArray(values)) {
    throw new UpstreamError("invalid_payload", "sheets response values is not an array");
  }
  return values.map((row) =>
    Array.isArray(row) ? row.map((cell) => (cell === null || cell === undefined ? "" : String(cell))) : [String(row)],
  );
}

// ============================================================================ missions · ananta_missions 로더
export const MISSIONS_REVALIDATE_SECONDS = ISR_REVALIDATE_SECONDS;
export const MISSIONS_SHEET_TAB = "missions";
export const MISSIONS_HUB_ROUTE = "/silver-palace/";
export const ANANTA_MISSIONS_REVALIDATE_SECONDS = ISR_REVALIDATE_SECONDS;
export const ANANTA_MISSIONS_SHEET_TAB = "ananta_missions";
export const ANANTA_MISSION_ROUTE_PREFIX = "/ananta/missions/";
export const ANANTA_MISSION_LANGS = ["ko", "en", "zh-Hant"] as const;
export type AnantaMissionLang = (typeof ANANTA_MISSION_LANGS)[number];
export const ANANTA_MISSION_LANG_PREFIXES: Readonly<Record<AnantaMissionLang, string>> = {
  ko: "",
  en: "/en",
  "zh-Hant": "/zh-hant",
};

export interface MissionSheetSnapshot {
  rows: MissionRow[];
  total_rows: number;
  excluded: { draft: number; duplicate_slug: number; invalid: number };
  problems: string[];
  fetched_at: number;
}

export interface AnantaMissionSnapshot {
  rows: AnantaMissionRow[];
  total_rows: number;
  excluded: { draft: number; duplicate_slug: number; invalid: number };
  problems: string[];
  fetched_at: number;
}

/** slug + 언어 → 정본 경로. URL 은 slug 로만 결정된다. */
export function anantaMissionUrl(slug: string, lang: AnantaMissionLang = "ko"): string {
  return `${ANANTA_MISSION_LANG_PREFIXES[lang]}${ANANTA_MISSION_ROUTE_PREFIX}${slug}`;
}

/** generateStaticParams 용 — published 행의 slug 만 정적 파라미터가 된다. */
export function anantaMissionStaticParams(rows: readonly Pick<AnantaMissionRow, "slug">[]): Array<{ slug: string }> {
  return rows.map((row) => ({ slug: row.slug }));
}

/** 업스트림 1회 조회 → 파싱 → 공개(published) 스냅샷. 구조 오류는 UpstreamError 로 던진다. */
export async function loadMissionsSnapshot(signal?: AbortSignal): Promise<MissionSheetSnapshot> {
  const target = readMissionsSheetTarget();
  if (!target) throw new UpstreamError("invalid_payload", "NEXA_MISSIONS_SHEET_ID is not configured");
  const token = await getGoogleAccessToken();
  const values = await fetchSheetValues(target, { accessToken: token, signal });
  const parsed = parseMissionsSheet(values);
  if (parsed.blocked) {
    throw new UpstreamError("invalid_payload", `missions sheet blocked: ${parsed.structural_errors.join("; ")}`);
  }
  return {
    rows: parsed.published,
    total_rows: parsed.total_rows,
    excluded: { draft: parsed.draft_excluded, duplicate_slug: parsed.duplicate_slug_excluded, invalid: parsed.invalid_excluded },
    problems: parsed.problems,
    fetched_at: Date.now() / 1000,
  };
}

export async function loadAnantaMissionsSnapshot(signal?: AbortSignal): Promise<AnantaMissionSnapshot> {
  const target = readAnantaSheetTarget();
  if (!target) throw new UpstreamError("invalid_payload", "NEXA_ANANTA_SHEET_ID is not configured");
  const token = await getGoogleAccessToken();
  const values = await fetchSheetValues(target, { accessToken: token, signal });
  const parsed = parseAnantaMissionsSheet(values);
  if (parsed.blocked) {
    throw new UpstreamError("invalid_payload", `ananta_missions sheet blocked: ${parsed.structural_errors.join("; ")}`);
  }
  return {
    rows: parsed.published,
    total_rows: parsed.total_rows,
    excluded: { draft: parsed.draft_excluded, duplicate_slug: parsed.duplicate_slug_excluded, invalid: parsed.invalid_excluded },
    problems: parsed.problems,
    fetched_at: Date.now() / 1000,
  };
}

interface SheetCacheRegistry {
  missions: StaleWhileErrorCache<MissionSheetSnapshot> | null;
  ananta: StaleWhileErrorCache<AnantaMissionSnapshot> | null;
}

// Next.js dev HMR·라우트 재평가 때도 캐시를 유지한다(전역 레지스트리).
const globalForSheetCaches = globalThis as unknown as { __nexa149aSheetCaches?: SheetCacheRegistry };
function sheetCacheRegistry(): SheetCacheRegistry {
  if (!globalForSheetCaches.__nexa149aSheetCaches) {
    globalForSheetCaches.__nexa149aSheetCaches = { missions: null, ananta: null };
  }
  return globalForSheetCaches.__nexa149aSheetCaches;
}

export function createMissionsCache(): StaleWhileErrorCache<MissionSheetSnapshot> {
  const options = readSheetAdapterOptions();
  return new StaleWhileErrorCache<MissionSheetSnapshot>((signal) => loadMissionsSnapshot(signal), {
    ttlSeconds: options.ttlSeconds,
    timeoutMs: options.timeoutMs,
    tab: MISSIONS_SHEET_TAB,
    countRows: (snapshot) => snapshot.rows.length,
  });
}

export function createAnantaMissionsCache(): StaleWhileErrorCache<AnantaMissionSnapshot> {
  const options = readSheetAdapterOptions();
  return new StaleWhileErrorCache<AnantaMissionSnapshot>((signal) => loadAnantaMissionsSnapshot(signal), {
    ttlSeconds: options.ttlSeconds,
    timeoutMs: options.timeoutMs,
    tab: ANANTA_MISSIONS_SHEET_TAB,
    countRows: (snapshot) => snapshot.rows.length,
  });
}

/** 공개 임무 목록 — 5분 TTL 인메모리 캐시 + Stale 폴백. 환경변수 없으면 업스트림 호출 0 · 빈 결과. */
export async function getPublishedMissions(nowSeconds?: number): Promise<CacheResult<MissionSheetSnapshot>> {
  if (readMissionsSheetTarget() === null) {
    return notConnectedResult<MissionSheetSnapshot>(MISSIONS_SHEET_TAB);
  }
  const registry = sheetCacheRegistry();
  if (registry.missions === null) registry.missions = createMissionsCache();
  return registry.missions.get(nowSeconds);
}

export async function getPublishedAnantaMissions(nowSeconds?: number): Promise<CacheResult<AnantaMissionSnapshot>> {
  if (readAnantaSheetTarget() === null) {
    return notConnectedResult<AnantaMissionSnapshot>(ANANTA_MISSIONS_SHEET_TAB);
  }
  const registry = sheetCacheRegistry();
  if (registry.ananta === null) registry.ananta = createAnantaMissionsCache();
  return registry.ananta.get(nowSeconds);
}

/** 캐시 재생성(운영자 수동 초기화·테스트용). */
export function resetSheetCaches(): void {
  const registry = sheetCacheRegistry();
  registry.missions = null;
  registry.ananta = null;
}

export function getMissionsSheetConnectionStatus(): SheetConnectionStatus {
  return sheetsConnectionStatus(readMissionsSheetTarget(), ENV_NAMES.missionsSheetId);
}

export function getAnantaMissionsSheetConnectionStatus(): SheetConnectionStatus {
  return sheetsConnectionStatus(readAnantaSheetTarget(), ENV_NAMES.anantaSheetId);
}

/** health 라우트용 시트 상태 — 캐시 상태·누락 환경변수 이름만. 업스트림 호출 없음 · 비밀값 미노출. */
export function getSheetHealthStates(nowSeconds?: number): {
  missions: SheetHealthState;
  ananta_missions: SheetHealthState;
} {
  const registry = sheetCacheRegistry();
  const build = (conn: SheetConnectionStatus, snap: CacheStateSnapshot | null, sheetIdVar: string): SheetHealthState => ({
    configured: conn.missing.indexOf(sheetIdVar) === -1,
    credentials_present: conn.missing.indexOf(ENV_NAMES.googleServiceAccountEmail) === -1,
    status: conn.status,
    missing: conn.missing,
    cache: {
      initialized: snap?.initialized ?? false,
      source: snap?.source ?? "uninitialized",
      fetched_at: snap?.fetched_at ?? null,
      cache_age_s: snap?.cache_age_s ?? null,
      rows_published: snap?.rows ?? 0,
      upstream_calls: snap?.upstream_calls ?? 0,
      last_event: snap?.last_event ?? null,
      last_error_code: snap?.last_error_code ?? null,
      stale_fallback_used: snap?.stale_fallback_used ?? false,
    },
  });
  return {
    missions: build(
      getMissionsSheetConnectionStatus(),
      registry.missions ? registry.missions.state(nowSeconds) : null,
      ENV_NAMES.missionsSheetId,
    ),
    ananta_missions: build(
      getAnantaMissionsSheetConnectionStatus(),
      registry.ananta ? registry.ananta.state(nowSeconds) : null,
      ENV_NAMES.anantaSheetId,
    ),
  };
}
