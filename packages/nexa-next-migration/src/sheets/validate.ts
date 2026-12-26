/**
 * 141-A Google Sheets 값(행 배열) → 계약 검증 → 공개(published) 행.
 *
 * 규칙 출처: scripts/validate_missions_sheet.py (115-A) · scripts/validate_ananta_missions_sheet.py (120-A)
 *   · `status` 는 published | draft 만. **외부 노출은 `status === "published"` 행만** — draft 는 조용히 제외.
 *   · `slug` 는 필수 · 소문자/숫자/하이픈 · 시트 전체(초안 포함)에서 중복 금지 → 중복 slug 행은 모두 제외.
 *   · 필수 열 빈 값 · steps 빈 목록 · aliases 중복 · verified_at 날짜 · source_url http(s) 검사.
 *   · 헤더/행 구조가 깨지면(구조 오류) 공개 목록을 비운다(fail closed).
 */
import {
  ANANTA_EXTRA_COLUMNS,
  ANANTA_OFFICIAL_HOST_SUFFIXES,
  ANANTA_OFFICIAL_HOSTS,
  ANANTA_REGION_DISTRICTS,
  ANANTA_REQUIRED_COLUMNS,
  ANANTA_SHEET_COLUMNS,
  BASE_SHEET_COLUMNS,
  INTEGER_PATTERN,
  ISO_DATE_PATTERN,
  LIST_COLUMNS,
  MISSIONS_COLUMNS,
  MISSIONS_EXTRA_COLUMNS,
  MISSIONS_REQUIRED_COLUMNS,
  SLUG_PATTERN,
  STATUS_VALUES,
  anantaOpenWorldVocabulary,
  decodeList,
  isAllowedOfficialHost,
  type ListColumn,
} from "./columns";

export type SheetKind = "missions" | "ananta_missions";

export interface MissionRow {
  status: string;
  slug: string;
  title: string;
  aliases: string[];
  next_action: string;
  location_or_requirement: string;
  steps: string[];
  game_version: string;
  verified_at: string;
  source_url?: string;
  category?: string;
  tip?: string;
  likes?: number;
  [extra: string]: unknown;
}

export interface AnantaMissionRow extends MissionRow {
  region?: string;
  district?: string;
  chapter?: string;
  open_world_elements?: string[];
  official_source_url?: string;
}

export interface SheetParseResult<T> {
  ok: boolean;
  blocked: boolean;
  columns: readonly string[];
  total_rows: number;
  header: string[];
  structural_errors: string[];
  problems: string[];
  published: T[];
  draft_excluded: number;
  duplicate_slug_excluded: number;
  invalid_excluded: number;
  duplicate_slugs: Record<string, number[]>;
}

// --------------------------------------------------------------------------- 작은 판정 함수
export function isBlank(value: unknown): boolean {
  return value === null || value === undefined || (typeof value === "string" && value.trim() === "");
}

export function isValidIsoDate(value: unknown): boolean {
  if (typeof value !== "string" || !ISO_DATE_PATTERN.test(value)) return false;
  const [year, month, day] = value.split("-").map((part) => Number.parseInt(part, 10));
  const date = new Date(Date.UTC(year, month - 1, day));
  return (
    date.getUTCFullYear() === year &&
    date.getUTCMonth() === month - 1 &&
    date.getUTCDate() === day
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

// --------------------------------------------------------------------------- 시트 행 → JSON 행 (손실 없는 디코드)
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

// --------------------------------------------------------------------------- 행 검증
export function validateSheetRow(
  row: Record<string, unknown>,
  index: number,
  kind: SheetKind,
): string[] {
  const slugValue = row.slug;
  const where =
    typeof slugValue === "string" && slugValue.trim() !== ""
      ? `rows[${index}] (${slugValue})`
      : `rows[${index}]`;
  const problems: string[] = [];
  const required: readonly string[] =
    kind === "ananta_missions" ? ANANTA_REQUIRED_COLUMNS : MISSIONS_REQUIRED_COLUMNS;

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

// --------------------------------------------------------------------------- 시트 전체 파싱
export function parseSheet<T extends MissionRow = MissionRow>(
  values: unknown,
  kind: SheetKind,
): SheetParseResult<T> {
  const columns = allColumns(kind);
  const requiredColumns: readonly string[] =
    kind === "ananta_missions" ? ANANTA_REQUIRED_COLUMNS : MISSIONS_REQUIRED_COLUMNS;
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

  const header = headerRaw.map((cell) =>
    normalizeHeaderName(cell === null || cell === undefined ? "" : String(cell)),
  );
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
      result.problems.push(
        `rows[${item.index}] (${slug}): slug 중복 — rows[${others.join(", ")}] 와 같습니다`,
      );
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

/** 목록 열 구분자 조회(테스트·문서 대조용). */
export function listSeparator(column: ListColumn): string {
  return LIST_COLUMNS[column];
}
