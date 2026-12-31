#!/usr/bin/env node
/**
 * 195-A — NEXA 통합검색 데이터 번들 동기화 (prebuild).
 *
 * Vercel 프로덕션은 Root Directory 가 `nextjs-app/` 이라 `/api/search/unified` 서버리스 함수에서
 * 저장소 상위 `../data/**` 를 읽지 못한다(8개 소스 전부 missing). 그래서 빌드 직전에
 * unified-search.ts 가 읽는 경량 JSON 만 `../data/**` 에서 `nextjs-app/.generated-search-data/` 로
 * 복사해 두고, `next.config.ts` 의 `outputFileTracingIncludes` 가 그 디렉터리를
 * `/api/search/unified` 함수 번들에 포함시킨다.
 *
 * 규칙
 *   · 대상은 unified-search.ts `UNIFIED_DATA_FILES` 8개뿐(전체 data/** 아님 · 합계 약 400KB).
 *   · 필수 6개(missions · characters · solo-snapshot · tft meta · home-alerts-banner · tool-pages)가
 *     원본에 없으면 빌드를 실패시킨다(조용한 0건 회귀 방지).
 *   · 선택 2개(attributes.json · duo-synergy.json)는 원본에 없으면 실패시키지 않고 skipped 에
 *     정직하게 기록한다(duo-synergy.json — 202-A부터 data/lol/duo-synergy.json 수록, 파일이 있으면 그대로 복사).
 *   · 원본 `../data` 가 없는 환경(예: 상위 디렉터리가 통째로 빠진 빌드 컨텍스트)에서는
 *     이미 복사본이 완비된 경우에만 재사용하고, 아니면 명확한 오류로 실패한다.
 *   · 원본 `data/**` 는 절대 수정하지 않는다(읽기 전용). 비밀값 없음 · 네트워크 없음.
 *
 * 사용
 *   node scripts/sync-search-data.mjs [--source <dataDir>] [--target <outDir>]
 *   npm run sync:search-data
 *   npm run build   (npm prebuild 훅이 자동 실행)
 *
 * 환경변수
 *   NEXA_SEARCH_DATA_SOURCE  원본 data 디렉터리 명시(선택).
 */
import { createHash } from "node:crypto";
import { promises as fs } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(SCRIPT_DIR, "..");

export const GENERATED_DIR_NAME = ".generated-search-data";
export const DEFAULT_TARGET_DIR = path.join(APP_DIR, GENERATED_DIR_NAME);
export const MANIFEST_FILE = "manifest.json";
export const MANIFEST_SCHEMA_VERSION = 1;

/** unified-search.ts `UNIFIED_DATA_FILES` 와 1:1 — 경로는 `data/` 기준 상대 경로. */
export const SEARCH_DATA_FILES = [
  { file: "game-data/silver-palace/missions.json", required: true },
  { file: "game-data/silver-palace/characters.json", required: true },
  {
    file: "game-data/silver-palace/attributes.json",
    required: false,
    reason: "선택 — 속성명 표시용(없어도 캐릭터 검색 동작)",
  },
  { file: "lol/solo-snapshot.json", required: true },
  {
    file: "lol/duo-synergy.json",
    required: false,
    reason: "선택 — LoL 듀오 시너지(202-A 수록, 파일이 없으면 정직하게 skip · 빌드는 통과)",
  },
  { file: "tft/meta.json", required: true },
  { file: "generated/home-alerts-banner.json", required: true },
  { file: "tool-pages.json", required: true },
];

export const REQUIRED_SEARCH_DATA_FILES = SEARCH_DATA_FILES.filter((e) => e.required).map((e) => e.file);
export const OPTIONAL_SEARCH_DATA_FILES = SEARCH_DATA_FILES.filter((e) => !e.required).map((e) => e.file);

// 214-A: 212-A 통합검색 tft-items 소스(data/tft/items.json, 재료 8 + 완성템 36 = 44종)도 복사한다.
// 218-A: ARC Raiders 82항목(data/games/arc-raiders/loadout-compare-v2.json — 무기 26·방패 3·증강 10·파츠 10·ARC 적 26·맵 7)도 복사한다.
// 232-A: 메이플스토리 보스 56·직업 15(data/maplestory/maple-data.json — 허브 #maple-data 추출)도 복사한다.
// Vercel `.generated-search-data` 레이아웃에서도 통합검색 902건 · 11/11 ok 로 일치.
// 기존 195-A 계약(필수 6 · 선택 2 · manifest.files 8개)은 깨지 않도록 manifest.extra_files 에 따로 기록한다.
export const EXTRA_SEARCH_DATA_FILES = [
  "tft/items.json",
  "games/arc-raiders/loadout-compare-v2.json",
  "maplestory/maple-data.json",
];

// 246-A: TFT 실시간 메타 정적 폴백(generated/tft-live-meta.json) — GET /api/tft/meta 서버리스 번들 포함용.
//   extra_files 계약(3건)과 별도이며, 원본이 없으면 정직하게 건너뛴다(빌드 실패시키지 않음).
export const TFT_LIVE_META_EXTRA_FILE = "generated/tft-live-meta.json";

async function copyExtraSearchFile(source, target, rel, extraFiles) {
  let text;
  try {
    text = await fs.readFile(path.join(source, rel), "utf8");
  } catch {
    return; // 원본에 없으면 정직하게 건너뛴다(기존 계약 유지)
  }
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch {
    return;
  }
  if (parsed === null || typeof parsed !== "object") return;
  const dest = path.join(target, rel);
  await fs.mkdir(path.dirname(dest), { recursive: true });
  await fs.writeFile(dest, text, "utf8");
  extraFiles.push({
    file: rel,
    required: false,
    bytes: Buffer.byteLength(text, "utf8"),
    sha256: createHash("sha256").update(text, "utf8").digest("hex"),
  });
}

async function isDirectory(p) {
  try {
    return (await fs.stat(p)).isDirectory();
  } catch {
    return false;
  }
}

async function hasRequiredFiles(dir) {
  for (const rel of REQUIRED_SEARCH_DATA_FILES) {
    try {
      await fs.access(path.join(dir, rel));
    } catch {
      return false;
    }
  }
  return true;
}

/** 원본 data 디렉터리 후보(우선순위 순). explicit → NEXA_SEARCH_DATA_SOURCE → repo/data → cwd/../data → cwd/data. */
export function sourceCandidates({ sourceDir, cwd } = {}) {
  if (sourceDir) return [path.resolve(sourceDir)];
  const cwdDir = cwd || process.cwd();
  const list = [];
  const env = process.env.NEXA_SEARCH_DATA_SOURCE;
  if (typeof env === "string" && env.trim() !== "") list.push(path.resolve(env.trim()));
  list.push(path.resolve(APP_DIR, "..", "data")); // 저장소 루트 data/(로컬 체크아웃 · Vercel 빌드 모두)
  list.push(path.resolve(cwdDir, "..", "data"));
  list.push(path.resolve(cwdDir, "data"));
  return [...new Set(list)];
}

function labelFor(dir) {
  const rel = path.relative(APP_DIR, dir);
  if (rel && !rel.startsWith("..") && !path.isAbsolute(rel)) return rel.split(path.sep).join("/");
  return path.basename(dir) || dir;
}

/**
 * 검색 데이터 동기화.
 * @param {{ sourceDir?: string|null, targetDir?: string|null, cwd?: string }} [options]
 */
export async function syncSearchData(options = {}) {
  const target = path.resolve(options.targetDir || DEFAULT_TARGET_DIR);
  const candidates = sourceCandidates({ sourceDir: options.sourceDir, cwd: options.cwd });

  let source = null;
  for (const candidate of candidates) {
    if (await isDirectory(candidate)) {
      source = candidate;
      break;
    }
  }

  // 원본이 없는 환경 — 이미 필수 파일이 갖춰진 복사본이 있으면 그대로 재사용한다.
  if (!source) {
    if (await hasRequiredFiles(target)) {
      return {
        ok: true,
        reused: true,
        source: null,
        target,
        files: [],
        skipped: [],
        errors: [],
        required_total: REQUIRED_SEARCH_DATA_FILES.length,
        required_copied: 0,
        optional_copied: 0,
      };
    }
    return {
      ok: false,
      reused: false,
      error: "source_data_missing",
      message:
        "원본 data 디렉터리를 찾지 못했습니다. 저장소 루트 data/ 가 빌드 환경에 있는지 확인하거나 " +
        "NEXA_SEARCH_DATA_SOURCE(또는 --source)로 경로를 지정하세요.",
      candidates,
      target,
      files: [],
      skipped: [],
      errors: ["원본 data 디렉터리 없음 · 기존 복사본도 없음"],
      required_total: REQUIRED_SEARCH_DATA_FILES.length,
      required_copied: 0,
      optional_copied: 0,
    };
  }

  // 매번 깨끗하게 다시 복사한다(원본에서 사라진 파일이 남지 않게).
  await fs.rm(target, { recursive: true, force: true });
  await fs.mkdir(target, { recursive: true });

  const files = [];
  const skipped = [];
  const errors = [];

  for (const entry of SEARCH_DATA_FILES) {
    const src = path.join(source, entry.file);
    let text;
    try {
      text = await fs.readFile(src, "utf8");
    } catch (err) {
      const code = err && typeof err === "object" ? err.code : undefined;
      if (code === "ENOENT" || code === "ENOTDIR") {
        if (entry.required) errors.push(`필수 파일 없음: data/${entry.file}`);
        else skipped.push({ file: entry.file, reason: entry.reason || "선택 파일 없음 — 정직하게 skip" });
        continue;
      }
      errors.push(`읽기 실패: data/${entry.file} (${code || "unknown"})`);
      continue;
    }
    let parsed;
    try {
      parsed = JSON.parse(text);
    } catch {
      if (entry.required) errors.push(`JSON 파싱 실패: data/${entry.file}`);
      else skipped.push({ file: entry.file, reason: "JSON 파싱 실패 — 선택 파일이라 skip" });
      continue;
    }
    if (parsed === null || typeof parsed !== "object") {
      if (entry.required) errors.push(`JSON 루트가 객체가 아님: data/${entry.file}`);
      else skipped.push({ file: entry.file, reason: "JSON 루트가 객체가 아님 — 선택 파일이라 skip" });
      continue;
    }
    const dest = path.join(target, entry.file);
    await fs.mkdir(path.dirname(dest), { recursive: true });
    await fs.writeFile(dest, text, "utf8");
    files.push({
      file: entry.file,
      required: entry.required,
      bytes: Buffer.byteLength(text, "utf8"),
      sha256: createHash("sha256").update(text, "utf8").digest("hex"),
    });
  }

  // 214-A: tft/items.json(44종) 추가 복사 — Vercel 레이아웃에서도 749건 · 9/9 ok 완전 일치
  const extraFiles = [];
  for (const rel of EXTRA_SEARCH_DATA_FILES) {
    await copyExtraSearchFile(source, target, rel, extraFiles);
  }

  // 246-A: TFT 실시간 메타 정적 폴백(data/generated/tft-live-meta.json)도 서버리스 번들에 포함한다.
  //   기존 195-A/214-A 계약(manifest.files 8 · extra_files 3)은 건드리지 않고 별도 키에 기록한다.
  const tftLiveMetaFile = [];
  await copyExtraSearchFile(source, target, TFT_LIVE_META_EXTRA_FILE, tftLiveMetaFile);

  const ok = errors.length === 0;
  const manifest = {
    schema_version: MANIFEST_SCHEMA_VERSION,
    generator: "nextjs-app/scripts/sync-search-data.mjs",
    ok,
    source: labelFor(source),
    required_files: REQUIRED_SEARCH_DATA_FILES,
    optional_files: OPTIONAL_SEARCH_DATA_FILES,
    files,
    extra_files: extraFiles,
    tft_live_meta_file: tftLiveMetaFile,
    skipped,
    errors,
  };
  await fs.writeFile(path.join(target, MANIFEST_FILE), JSON.stringify(manifest, null, 2) + "\n", "utf8");

  return {
    ok,
    reused: false,
    source,
    target,
    files,
    extra_files: extraFiles,
    skipped,
    errors,
    required_total: REQUIRED_SEARCH_DATA_FILES.length,
    required_copied: files.filter((f) => f.required).length,
    optional_copied: files.filter((f) => !f.required).length,
  };
}

function parseArgs(argv) {
  const out = { source: null, target: null, help: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--help" || arg === "-h") out.help = true;
    else if (arg === "--source") out.source = argv[(i += 1)] || null;
    else if (arg === "--target") out.target = argv[(i += 1)] || null;
    else if (arg.startsWith("--source=")) out.source = arg.slice("--source=".length);
    else if (arg.startsWith("--target=")) out.target = arg.slice("--target=".length);
  }
  return out;
}

const IS_MAIN =
  typeof process.argv[1] === "string" && process.argv[1] !== "" && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url;

if (IS_MAIN) {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    console.log("usage: node scripts/sync-search-data.mjs [--source <dataDir>] [--target <outDir>]");
    process.exit(0);
  }
  try {
    const result = await syncSearchData({ sourceDir: args.source, targetDir: args.target });
    const targetLabel = labelFor(result.target);
    if (!result.ok) {
      console.error(`[sync-search-data] ERROR ${result.error || "sync_failed"} → ${targetLabel}`);
      if (result.message) console.error(`[sync-search-data] ${result.message}`);
      for (const e of result.errors) console.error(`[sync-search-data] - ${e}`);
      if (result.candidates && result.candidates.length) {
        console.error(`[sync-search-data] 확인한 원본 후보: ${result.candidates.join(" · ")}`);
      }
      process.exit(1);
    }
    if (result.reused) {
      console.log(
        `[sync-search-data] 원본 data 없음 — 기존 ${targetLabel} 재사용(필수 ${REQUIRED_SEARCH_DATA_FILES.length}개 확인)`,
      );
      process.exit(0);
    }
    const skippedText = result.skipped.length
      ? ` · skip ${result.skipped.length}(${result.skipped.map((s) => s.file).join(", ")})`
      : "";
    console.log(
      `[sync-search-data] 복사 완료 → ${targetLabel} · 필수 ${result.required_copied}/${result.required_total} · 선택 ${result.optional_copied}/${OPTIONAL_SEARCH_DATA_FILES.length}${skippedText}`,
    );
    process.exit(0);
  } catch (err) {
    console.error(`[sync-search-data] ERROR ${err && err.message ? err.message : String(err)}`);
    process.exit(1);
  }
}
