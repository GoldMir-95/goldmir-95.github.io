#!/usr/bin/env python3
"""149-A 회귀 테스트 — 단일 nextjs-app/ 백엔드 코어 · API · SEO 라우트 · 001 SQL.

    python3 -m pytest tests/149a/test_149a_nextjs_backend.py -v

검증 층 (Node 없이 Python 3.12 만으로 항상 통과하는 정적 계약 + 실제 TS 소스 추출 교차검증)
  1) 소유권·구조 — 필수 파일 존재 · 뮤즈 독점 경로는 #266 병합 후 존재 가능(정합성 검사로 허용) ·
     평문 비밀값 0건 · import 대상 모듈(.ts/.tsx)·심볼 실재
  2) package.json · tsconfig.json · next.config.ts 계약
  3) .env.example — 값 없음 · 비밀 패턴 0건 · env.ts ENV_NAMES 와 이름 집합 일치 · TS 가 읽는 환경변수 이름 전부 포함
  4) 시트 계약 교차검증 — 열·구분자·필수열·어휘·TTL 300·Stale 로그 8필드·이벤트 4종을 Python 검증기·스키마 JSON·locations.json 과 대조
  5) 검색 — 한글 초성 3단계(42/34/16) · PII_PATTERNS 정규식 원문을 Python re 로 옮겨 PII 47+ 변형 차단·안전 질의 통과·80자 절단 실측
  6) API 라우트 계약 — /api/events/search(202·400·405·413·zero_result_query null) · /api/health(이름만·값 미노출)
  7) SEO — sitemap(published 만·revalidate 300) · robots(disallow /api/)
  8) SQL 001 — pglast 구문 파싱 · search_events·page_views · 기본 거부 RLS · service_role 전용 write · PII CHECK/트리거 · 호환 뷰
  9) 문서 · 113-A *.sql 가드 갱신
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import unicodedata
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import search_pii_guard as spg  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402
import validate_ananta_missions_sheet as vam  # noqa: E402

APP = ROOT / "nextjs-app"
SRC = APP / "src"
LIB = SRC / "lib"
DOC_PATH = ROOT / "docs" / "149a-nextjs-app-backend.md"
SQL_PATH = APP / "supabase" / "migrations" / "001_init_production.sql"
ENV_EXAMPLE = APP / ".env.example"
SCHEMA_SQL = ROOT / "supabase" / "schema.sql"
SCHEMA_JSON = ROOT / "data" / "schemas" / "ananta-missions.schema.json"
LOCATIONS_JSON = ROOT / "data" / "games" / "ananta" / "locations.json"
GAME_META_JSON = ROOT / "data" / "games" / "ananta" / "game_meta.json"

REQUIRED_FILES = [
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "next.config.ts",
    ".env.example",
    ".gitignore",
    "src/lib/env.ts",
    "src/lib/types.ts",
    "src/lib/sheets.ts",
    "src/lib/search.ts",
    "src/lib/analytics.ts",
    "src/app/api/events/search/route.ts",
    "src/app/api/health/route.ts",
    "src/app/sitemap.ts",
    "src/app/robots.ts",
    "supabase/migrations/001_init_production.sql",
]


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def code_lines(text: str) -> str:
    """TS/JS 줄 주석 제거(테스트용 단순 정리 — 블록 주석은 남긴다)."""
    out = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("//") or stripped.startswith("*") or stripped.startswith("/*"):
            continue
        out.append(line)
    return "\n".join(out)


def strip_sql_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def ts_files() -> list[pathlib.Path]:
    return sorted(p for p in SRC.rglob("*") if p.is_file() and p.suffix in (".ts", ".tsx"))


def all_ts_text() -> str:
    return "\n".join(read(p) for p in ts_files())


def ts_array(text: str, name: str) -> list[str]:
    """`NAME = ["a", "b"] as const;` 에서 문자열 배열을 뽑는다."""
    match = re.search(rf"\b{name}\s*=\s*\[(.*?)\]\s*as const;", text, re.S)
    assert match, f"TS 배열 {name} 를 찾지 못했습니다"
    return re.findall(r'"([^"]+)"', match.group(1))


def ts_array_resolved(text: str, name: str) -> list[str]:
    """스프레드(`...BASE`)까지 펼쳐 문자열 배열을 순서대로 뽑는다."""
    match = re.search(rf"\b{name}\s*=\s*\[(.*?)\]\s*as const;", text, re.S)
    assert match, f"TS 배열 {name} 를 찾지 못했습니다"
    out: list[str] = []
    for tok in re.finditer(r'\.\.\.(\w+)|"([^"]+)"', match.group(1)):
        if tok.group(1):
            out.extend(ts_array_resolved(text, tok.group(1)))
        else:
            out.append(tok.group(2))
    return out


def ts_object_strings(text: str, name: str) -> dict[str, str]:
    """`NAME = { key: "value", ... } as const;` 를 dict 로."""
    match = re.search(rf"\b{name}\s*=\s*\{{(.*?)\}}\s*as const;", text, re.S)
    assert match, f"TS 객체 {name} 를 찾지 못했습니다"
    return dict(re.findall(r"^\s*(\w+):\s*\"([^\"]+)\",", match.group(1), re.M))


def ts_object_ints(text: str, name: str) -> dict[str, int]:
    match = re.search(rf"\b{name}\s*=\s*\{{([^}}]*)\}}\s*as const;", text, re.S)
    assert match, f"TS 객체 {name} 를 찾지 못했습니다"
    return {k: int(v) for k, v in re.findall(r"(\w+):\s*(\d+)", match.group(1))}


def env_example_vars() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in read(ENV_EXAMPLE).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.match(r"^([A-Z][A-Z0-9_]*)=(.*)$", stripped)
        assert match, f".env.example 형식 위반 줄: {line!r}"
        out[match.group(1)] = match.group(2)
    return out


def env_names_from_ts() -> dict[str, str]:
    return ts_object_strings(read(LIB / "env.ts"), "ENV_NAMES")


def extract_pii_patterns() -> list[tuple[str, re.Pattern[str]]]:
    """src/lib/search.ts 의 PII_PATTERNS 배열 → (kind, Python re) 목록."""
    text = read(LIB / "search.ts")
    block = re.search(r"export const PII_PATTERNS[^=]*=\s*\[(.*?)\];", text, re.S)
    assert block, "PII_PATTERNS 블록을 찾지 못했습니다"
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for line in block.group(1).splitlines():
        m = re.search(r'\{\s*kind:\s*"([a-z_]+)",\s*regex:\s*/(.+)/([a-z]*)\s*,?\s*\}', line.strip())
        if not m:
            continue
        kind, body, flags = m.group(1), m.group(2), m.group(3)
        body = body.replace("\\/", "/")
        py_flags = re.IGNORECASE if "i" in flags else 0
        patterns.append((kind, re.compile(body, py_flags)))
    return patterns


_EXTRACTED = extract_pii_patterns()
DATE_RE = re.compile(r"(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]+")


def ts_normalize_term(term: str | None) -> str | None:
    if term is None:
        return None
    value = re.sub(r"\s+", " ", CONTROL_RE.sub(" ", str(term))).strip()
    return value or None


def ts_pii_kinds(text: str | None) -> list[str]:
    if text is None:
        return []
    probe = unicodedata.normalize("NFKC", str(text))
    if not probe:
        return []
    phone_probe = DATE_RE.sub(" ", probe)
    found = []
    for kind, rx in _EXTRACTED:
        hay = phone_probe if kind.startswith("phone") else probe
        if rx.search(hay) is not None:
            found.append(kind)
    return found


def ts_sanitize_query(term: str | None) -> str | None:
    """search.ts sanitizeQuery 의 Python 대응 구현(같은 순서·같은 추출 정규식)."""
    norm = ts_normalize_term(term)
    if norm is None:
        return None
    if ts_pii_kinds(norm):
        return None
    out = norm[:80].rstrip()
    return out or None


# ============================================================================ 1. 소유권·구조
class StructureAndOwnershipTests(unittest.TestCase):
    def test_required_files_exist(self):
        missing = [rel for rel in REQUIRED_FILES if not (APP / rel).is_file()]
        self.assertEqual(missing, [])

    def test_muse_owned_paths_consistency(self):
        """153-A: PR #266(뮤즈) 병합 후에는 뮤즈 독점 파일이 존재한다 — 부재 전제 대신 정합성을 잡는다.

        · 뮤즈 독점 경로(src/components/**, **/page.tsx, layout.tsx, globals.css)는 존재하거나(병합 후)
          없거나(병합 전) 둘 다 정상이다.
        · 어느 상태에서도 피클 소유 경로(src/lib/**, src/app/api/**)에는 뮤즈 독점 파일명이 없어야 하고,
          발견되는 뮤즈 독점 파일은 허용된 뮤즈 경로 안에만 있을 수 있다.
        · components/ 가 있으면 비어 있지 않고 컴포넌트 파일이 있어야 한다.
        """
        muse_names = ("page.tsx", "layout.tsx", "globals.css")
        # 1) 피클 소유 경로(src/lib, src/app/api)에는 뮤즈 독점 파일이 없어야 한다.
        for owned in (LIB, SRC / "app" / "api"):
            for p in owned.rglob("*"):
                if p.is_file():
                    self.assertNotIn(p.name, muse_names, f"피클 소유 경로에 뮤즈 독점 파일: {p.relative_to(APP)}")
        # 2) 발견되는 뮤즈 독점 파일은 허용된 경로 패턴 안에만 있어야 한다.
        for p in SRC.rglob("*"):
            if not p.is_file() or p.name not in muse_names:
                continue
            rel = p.relative_to(SRC).as_posix()
            if p.name == "layout.tsx":
                self.assertEqual(rel, "app/layout.tsx", f"허용되지 않은 layout.tsx: {rel}")
            elif p.name == "globals.css":
                self.assertEqual(rel, "app/globals.css", f"허용되지 않은 globals.css: {rel}")
            else:  # page.tsx — 루트 또는 하위 세그먼트의 app/**/page.tsx 만
                self.assertTrue(rel.startswith("app/") and rel.endswith("page.tsx"), f"허용되지 않은 page.tsx: {rel}")
                self.assertNotIn("components", rel.split("/"), f"components/ 아래 page.tsx: {rel}")
        # 3) components/ — 병합 전에는 부재, 병합 후에는 컴포넌트 파일을 가진 디렉터리.
        comp = SRC / "components"
        if comp.exists():
            files = [p for p in comp.rglob("*") if p.is_file()]
            self.assertTrue(files, "src/components/ 가 있으면 뮤즈 컴포넌트 파일이 있어야 한다")
            self.assertTrue(any(p.suffix in (".tsx", ".ts", ".css") for p in files),
                            "src/components/ 에 컴포넌트 파일(.tsx/.ts/.css)이 없다")
        # PR #266 병합 전(부재)과 병합 후(존재) 둘 다 통과하는 정합성 검사다 — 상태를 강제하지 않는다.

    def test_no_dist_or_node_modules_committed(self):
        self.assertFalse((APP / "dist").exists())
        gitignore = read(APP / ".gitignore")
        for token in ("node_modules/", ".next/", "next-env.d.ts", ".env"):
            self.assertIn(token, gitignore)

    def test_no_secret_literals_in_app_sources(self):
        targets = [ENV_EXAMPLE, SQL_PATH, APP / "next.config.ts", APP / "package.json", APP / "tsconfig.json"]
        targets += ts_files()
        patterns = {
            "jwt": r"eyJ[A-Za-z0-9_-]{8,}",
            "pem_private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
            "stripe_like": r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}",
            "github_token": r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}",
            "google_api_key": r"\bAIza[0-9A-Za-z_-]{20,}",
            "long_hex": r"\b[0-9a-f]{32,}\b",
            "bearer_literal": r"(?i)bearer\s+[A-Za-z0-9._-]{10,}",
        }
        for path in targets:
            text = read(path)
            for label, pattern in patterns.items():
                self.assertIsNone(re.search(pattern, text), f"{path.relative_to(ROOT)}: 비밀값 패턴 {label}")
        # 문서는 기준 커밋 SHA(40 hex)를 적으므로 long_hex 만 제외하고 검사한다.
        doc = read(DOC_PATH)
        for label, pattern in patterns.items():
            if label == "long_hex":
                continue
            self.assertIsNone(re.search(pattern, doc), f"docs: 비밀값 패턴 {label}")

    def test_env_example_has_no_urls_or_emails_as_values(self):
        for name, value in env_example_vars().items():
            self.assertEqual(value, "", f"{name} 값이 비어 있지 않다")
        text = read(ENV_EXAMPLE)
        active = "\n".join(line for line in text.splitlines() if line.strip() and not line.strip().startswith("#"))
        self.assertIsNone(re.search(r"https?://", active), ".env.example 활성 줄에 URL 값이 있으면 안 된다")
        self.assertIsNone(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", active))

    def test_no_any_or_ts_ignore_in_sources(self):
        for path in ts_files():
            text = read(path)
            self.assertIsNone(re.search(r":\s*any\b|\bas\s+any\b", text), f"{path}: any 타입 사용")
            self.assertNotIn("@ts-ignore", text)
            self.assertNotIn("@ts-expect-error", text)

    def test_internal_imports_resolve_to_existing_exports(self):
        export_re = re.compile(r"export\s+(?:async\s+)?(?:function|const|let|class|interface|type|enum)\s+(\w+)")
        exports_cache: dict[pathlib.Path, set[str]] = {}
        import_re = re.compile(r'import\s+(?:type\s+)?\{([^}]+)\}\s+from\s+"(@/lib/[\w/-]+|\./[\w.-]+)"')

        def resolve_target(path: pathlib.Path, spec: str) -> pathlib.Path | None:
            """153-A: 뮤즈 .tsx(예: layout.tsx → ./_shell) 도 해석한다 — .ts → .tsx → /index.ts → /index.tsx."""
            if spec.startswith("@/"):
                base = SRC / spec[2:]
            else:
                base = path.parent / spec
            candidates = [base.with_suffix(".ts"), base.with_suffix(".tsx"),
                          base / "index.ts", base / "index.tsx"]
            if base.suffix in (".ts", ".tsx") and base.is_file():
                return base
            for cand in candidates:
                if cand.is_file():
                    return cand
            return None

        checked = 0
        for path in ts_files():
            text = read(path)
            for names_raw, spec in import_re.findall(text):
                target = resolve_target(path, spec)
                self.assertIsNotNone(target, f"{path.relative_to(APP)} → 없는 모듈 {spec}")
                assert target is not None
                if target not in exports_cache:
                    exports_cache[target] = set(export_re.findall(read(target)))
                exports = exports_cache[target]
                for raw in names_raw.split(","):
                    name = raw.strip()
                    if not name:
                        continue
                    name = re.sub(r"^type\s+", "", name)
                    name = name.split(" as ")[0].strip()
                    self.assertIn(name, exports, f"{path.relative_to(APP)}: {spec} 에서 {name} 를 export 하지 않는다")
                    checked += 1
        self.assertGreater(checked, 10)


# ============================================================================ 2. package.json · tsconfig · next.config.ts
class ConfigContractTests(unittest.TestCase):
    def test_package_json_contract(self):
        pkg = json.loads(read(APP / "package.json"))
        self.assertTrue(pkg["private"])
        self.assertEqual(pkg["name"], "nexa-next-app")
        for script in ("dev", "build", "start", "typecheck"):
            self.assertIn(script, pkg["scripts"])
        deps = pkg["dependencies"]
        for dep in ("next", "react", "react-dom", "google-auth-library", "@supabase/supabase-js"):
            self.assertIn(dep, deps)
        dev = pkg["devDependencies"]
        for dep in ("typescript", "@types/node", "@types/react", "@types/react-dom"):
            self.assertIn(dep, dev)
        self.assertTrue(deps["next"].startswith("16.") or deps["next"][0].isdigit())
        self.assertIn(">=20.9", pkg["engines"]["node"])

    def test_package_lock_present_and_matches_package_name(self):
        lock = json.loads(read(APP / "package-lock.json"))
        self.assertIn("lockfileVersion", lock)
        self.assertEqual(lock["name"], "nexa-next-app")
        root = lock["packages"][""]
        for dep in ("next", "react", "react-dom", "google-auth-library", "@supabase/supabase-js"):
            self.assertIn(dep, root["dependencies"])
        self.assertIn("node_modules/next", lock["packages"])

    def test_tsconfig_contract(self):
        cfg = json.loads(read(APP / "tsconfig.json"))
        co = cfg["compilerOptions"]
        self.assertTrue(co["strict"])
        self.assertTrue(co["noEmit"])
        self.assertEqual(co["moduleResolution"], "bundler")
        self.assertEqual(co["jsx"], "react-jsx")
        self.assertEqual(co["paths"]["@/*"], ["./src/*"])
        self.assertTrue(any(p.get("name") == "next" for p in co["plugins"]))
        self.assertIn("next-env.d.ts", cfg["include"])
        self.assertIn("node_modules", cfg["exclude"])

    def test_next_config_contract(self):
        text = read(APP / "next.config.ts")
        self.assertIn('import type { NextConfig } from "next"', text)
        self.assertIn("poweredByHeader: false", text)
        self.assertIn("serverExternalPackages", text)
        self.assertRegex(text, r'key:\s*"Cache-Control",\s*value:\s*"no-store"')
        self.assertIn("async headers()", text)
        self.assertIn("export default nextConfig", text)
        self.assertNotIn("process.env", code_lines(text))


# ============================================================================ 3. .env.example ↔ env.ts
class EnvExampleTests(unittest.TestCase):
    def test_env_example_has_all_18_names_empty(self):
        variables = env_example_vars()
        self.assertEqual(len(variables), 18)  # 149-A 15개 + 153-A 통합 3개(SUPABASE_JWT_SECRET·SUPABASE_AUTH_JWKS_URL·NEXA_OVERLAY_WEBHOOK_SECRET)
        self.assertTrue(all(v == "" for v in variables.values()))

    def test_env_names_match_env_ts_exactly(self):
        from_example = set(env_example_vars())
        from_ts = set(env_names_from_ts().values())
        self.assertEqual(from_example, from_ts)

    def test_every_env_literal_read_in_src_is_declared(self):
        declared = set(env_example_vars())
        literals = set(re.findall(r'"((?:GOOGLE|NEXA|NEXT_PUBLIC|SUPABASE)_[A-Z0-9_]+)"', all_ts_text()))
        self.assertEqual(literals - declared, set())

    def test_env_ts_has_18_unique_names_and_public_split(self):
        names = env_names_from_ts()
        self.assertEqual(len(names), 18)
        self.assertEqual(len(set(names.values())), 18)
        text = read(LIB / "env.ts")
        block = re.search(r"export const PUBLIC_ENV_NAMES[^=]*=\s*\[(.*?)\]", text, re.S)
        self.assertIsNotNone(block)
        public_names = [names[key] for key in re.findall(r"ENV_NAMES\.(\w+)", block.group(1))]
        self.assertEqual(set(public_names), {"NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_ANON_KEY", "NEXT_PUBLIC_SITE_URL"})
        sblock = re.search(r"export const SERVER_ONLY_ENV_NAMES[^=]*=\s*\[(.*?)\];", text, re.S)
        self.assertIsNotNone(sblock)
        server_only = [names[key] for key in re.findall(r"ENV_NAMES\.(\w+)", sblock.group(1))]
        for secret in ("SUPABASE_SERVICE_ROLE_KEY", "GOOGLE_PRIVATE_KEY", "GOOGLE_SERVICE_ACCOUNT_EMAIL"):
            self.assertIn(secret, server_only)
            self.assertNotIn(secret, public_names)
            self.assertFalse(secret.startswith("NEXT_PUBLIC_"))

    def test_env_example_comments_name_issuance_locations(self):
        text = read(ENV_EXAMPLE)
        self.assertGreaterEqual(text.count("발급 위치"), 3)
        self.assertIn("Google Cloud Console", text)
        self.assertIn("Supabase Dashboard", text)

    def test_secret_env_names_never_prefixed_public(self):
        for name in env_example_vars():
            if any(tag in name for tag in ("PRIVATE_KEY", "SERVICE_ROLE", "SERVICE_ACCOUNT", "APPLICATION_CREDENTIALS")):
                self.assertFalse(name.startswith("NEXT_PUBLIC_"), name)


# ============================================================================ 4. 시트 계약 교차검증
class SheetContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sheets = read(LIB / "sheets.ts")
        cls.types = read(LIB / "types.ts")

    def test_base_10_columns_match_python_validator(self):
        self.assertEqual(ts_array(self.sheets, "BASE_SHEET_COLUMNS"), list(vms.SHEET_COLUMNS))
        self.assertEqual(len(ts_array(self.sheets, "BASE_SHEET_COLUMNS")), 10)

    def test_missions_13_columns_match_python_validator(self):
        self.assertEqual(ts_array_resolved(self.sheets, "MISSIONS_EXTRA_COLUMNS"), list(vms.EXTRA_COLUMNS))
        self.assertEqual(ts_array_resolved(self.sheets, "MISSIONS_COLUMNS"), list(vms.ALL_COLUMNS))

    def test_ananta_18_columns_match_schema_json(self):
        schema = json.loads(read(SCHEMA_JSON))["x-nexa-columns"]
        self.assertEqual(ts_array_resolved(self.sheets, "ANANTA_EXTRA_COLUMNS"), list(schema["ananta_extension"]))
        self.assertEqual(ts_array_resolved(self.sheets, "ANANTA_SHEET_COLUMNS"), list(schema["sheet_order"]))
        self.assertEqual(len(ts_array_resolved(self.sheets, "ANANTA_SHEET_COLUMNS")), 18)

    def test_required_columns_match_validators(self):
        # 실버 팰리스 필수 열 = 공통 8열(115-A) + category(game_data.py 로더 규칙)
        self.assertEqual(ts_array_resolved(self.sheets, "MISSIONS_REQUIRED_COLUMNS"), list(vms.REQUIRED_COLUMNS) + ["category"])
        self.assertEqual(ts_array_resolved(self.sheets, "ANANTA_REQUIRED_COLUMNS"), list(vam.REQUIRED_COLUMNS))

    def test_list_separators_match_115a(self):
        block = re.search(r"export const LIST_COLUMNS = \{(.*?)\} as const;", self.sheets, re.S).group(1)
        self.assertIn('aliases: "|"', block)
        self.assertIn('open_world_elements: "|"', block)
        self.assertIn('steps: "\\n"', block)
        self.assertEqual(vms.LIST_COLUMNS, {"aliases": "|", "steps": "\n"})
        self.assertEqual(vam.LIST_COLUMNS.get("open_world_elements"), "|")

    def test_ananta_region_districts_match_locations_json(self):
        locations = json.loads(read(LOCATIONS_JSON))
        block = re.search(r"export const ANANTA_REGION_DISTRICTS[^=]*=\s*\{(.*?)\n\};", self.sheets, re.S).group(1)
        parsed: dict[str, list[str]] = {}
        for region, rest in re.findall(r'"?([a-z-]+)"?\s*:\s*\[([^\]]*)\]', block):
            parsed[region] = re.findall(r'"([a-z-]+)"', rest)
        cities = {c["id"]: [d["id"] for d in c.get("districts", [])] for c in locations["cities"]}
        self.assertEqual(parsed, cities)

    def test_ananta_official_hosts_match_game_meta(self):
        meta = json.loads(read(GAME_META_JSON))
        hosts = set()
        for link in meta.get("official_links") or []:
            url = link.get("url") if isinstance(link, dict) else str(link)
            m = re.match(r"https?://([^/]+)", url or "")
            if m:
                hosts.add(m.group(1).lower())
        ts_hosts = set(ts_array(self.sheets, "ANANTA_OFFICIAL_HOSTS"))
        self.assertTrue(ts_hosts and ts_hosts.issubset(hosts), f"{ts_hosts} ⊄ {hosts}")
        self.assertIn("anantagame.com", ts_array(self.sheets, "ANANTA_OFFICIAL_HOST_SUFFIXES"))

    def test_published_filter_and_duplicate_slug_blocking_present(self):
        self.assertIn('PUBLISHED_STATUS = "published" as const', self.sheets)
        self.assertIn('if (item.row.status === "draft")', self.sheets)
        self.assertIn('if (item.row.status === "published")', self.sheets)
        self.assertIn("result.duplicate_slugs[slug] = list", self.sheets)
        self.assertIn("if (duplicated) continue;", self.sheets)
        self.assertIn("result.blocked = true", self.sheets)
        self.assertIn("not_connected_mock_contract_only", self.sheets)
        self.assertIn("status !== \"published\"", read(LIB / "search.ts"))

    def test_isr_ttl_300_and_timeout_defaults(self):
        self.assertRegex(self.sheets, r"export const TTL_SECONDS = 300;")
        self.assertRegex(self.sheets, r"export const ISR_REVALIDATE_SECONDS = 300;")
        self.assertRegex(self.sheets, r"export const DEFAULT_SHEET_TIMEOUT_MS = 5000;")
        self.assertIn("MISSIONS_REVALIDATE_SECONDS = ISR_REVALIDATE_SECONDS", self.sheets)

    def test_stale_fallback_ops_log_contract_127a(self):
        for event in ("cache_hit_fresh", "upstream_refresh_ok", "stale_cache_fallback", "cold_start_upstream_failure"):
            self.assertIn(f'"{event}"', self.sheets)
        log_match = re.search(r"export interface OpsLogRecord \{(.*?)\}", self.types, re.S)
        self.assertIsNotNone(log_match)
        for field in ("ts", "tab", "event", "cache_age_s", "upstream_status", "fallback_used", "error_code", "rows_served"):
            self.assertIn(field, log_match.group(1))
        for code in ("upstream_timeout", "upstream_5xx", "upstream_invalid_payload", "upstream_error"):
            self.assertIn(f'"{code}"', self.types)
        self.assertIn("console.info(JSON.stringify(record))", self.sheets)
        self.assertIn("WARN_STALE_FALLBACK", self.sheets)
        self.assertIn("fetched_at 은 바꾸지 않는다", self.sheets)

    def test_sheet_adapter_uses_readonly_sheets_api_only(self):
        self.assertIn("sheets.googleapis.com/v4/spreadsheets", self.sheets)
        self.assertIn("spreadsheets.readonly", self.sheets)
        self.assertIn('method: "GET"', self.sheets)
        self.assertNotIn("values:append", self.sheets)
        self.assertNotIn("values:batchUpdate", self.sheets)
        self.assertIn("cache: \"no-store\"", self.sheets)

    def test_slug_date_integer_patterns(self):
        self.assertIn("SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/", self.sheets)
        self.assertIn("ISO_DATE_PATTERN = /^\\d{4}-\\d{2}-\\d{2}$/", self.sheets)
        self.assertIn("INTEGER_PATTERN = /^-?\\d+$/", self.sheets)


# ============================================================================ 5. 검색 · PII
class SearchAndPiiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.search = read(LIB / "search.ts")

    def test_chosung_alphabet_19_jamo(self):
        m = re.search(r"export const CHO = \[(.*?)\] as const;", self.search, re.S)
        self.assertIsNotNone(m)
        cho = re.findall(r'"([ㄱ-ㅎ])"', m.group(1))
        self.assertEqual(cho, list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"))
        self.assertEqual(len(cho), 19)
        self.assertIn("JAMO_ONLY = /^[\\u3131-\\u314e]+$/", self.search)

    def test_chosung_three_stages_scores_and_names(self):
        self.assertEqual(ts_object_ints(self.search, "CHOSUNG_SCORE"), {"exact": 42, "prefix": 34, "word": 16})
        for name in ('"chosung_exact"', '"chosung_prefix"', '"chosung_word"'):
            self.assertIn(name, self.search)
        self.assertIn("export function matchChosung", self.search)
        self.assertIn("prepared.initials === qs", self.search)
        self.assertIn("prepared.initials.indexOf(qs) === 0", self.search)
        self.assertIn("wordInitialExact(prepared.wordInitials, qs)", self.search)
        # 1 → 2 → 3 순서 (앞 단계가 이기면 뒤 단계는 보지 않는다)
        i1 = self.search.find("prepared.initials === qs")
        i2 = self.search.find("prepared.initials.indexOf(qs) === 0")
        i3 = self.search.find("wordInitialExact(prepared.wordInitials, qs)")
        self.assertTrue(0 < i1 < i2 < i3)

    def test_search_tiers_and_fuzzy_rules(self):
        self.assertEqual(
            ts_object_ints(self.search, "SEARCH_TIER"),
            {"exact": 10, "comboItem": 8, "comboGame": 7, "title": 6, "alias": 4, "partial": 3, "desc": 2},
        )
        for token in ("combo_item", "combo_game", "levenshtein", "typoLimit", "tokenPlace"):
            self.assertIn(token, self.search)

    def test_build_search_index_hrefs_and_published_guard(self):
        self.assertIn("if (row.status !== \"published\") continue;", self.search)
        self.assertIn("/silver-palace/missions/${slug}", self.search)
        self.assertIn("/ananta/missions/${slug}", self.search)
        self.assertIn("zero_result_query: results.length === 0 ? queryNorm : null", self.search)
        self.assertIn("MAX_QUERY_LEN = 80", self.search)

    def test_pii_patterns_port_has_four_digit_kinds(self):
        kinds = [kind for kind, _ in _EXTRACTED]
        self.assertEqual(len(kinds), 12)
        for expected in ("email", "email_loose", "url_scheme", "url_any_scheme", "phone", "phone_kr", "phone_kr_rep", "rrn", "card", "long_id"):
            self.assertIn(expected, kinds)

    def test_pii_variants_35_plus_blocked(self):
        variants = [
            # email 8
            "user@example.com", "USER@EXAMPLE.COM", "a.b+c@sub.domain.co.kr", "user＠example.com",
            "user @ example . com", "a@b.io", "메일 user@naver.com 주소", "x@y.org",
            # phone 13
            "010-1234-5678", "01012345678", "010 1234 5678", "010.1234.5678", "+82 10-1234-5678",
            "+82-10-1234-5678", "02-123-4567", "02.123.4567", "031 123 4567", "1588-1234", "1899-1234",
            "０１０-１２３４-５６７８", "+1 (415) 555-2671",
            # rrn / card / long id 11
            "900101-1234567", "900101 1234567", "9001011234567", "９００１０１-１２３４５６７",
            "4111-1111-1111-1111", "4111 1111 1111 1111", "4111111111111111", "1234-5678-9012-3456",
            "1234567890123", "1234 5678 9012 3456 7", "123-456-789-012-345",
            # url 14
            "https://example.com", "http://a.b", "HTTP://EXAMPLE.COM", "www.example.com", "WWW.NAVER.COM",
            "ftp://files.example.com", "javascript:alert(1)", "data:text/html,hi", "//evil.example.com",
            "example.com/path", "bit.ly/abc123", "naver.com/a", "https://a.b/c?d=e", "www.anantagame.com",
        ]
        self.assertGreaterEqual(len(variants), 35)
        for variant in variants:
            self.assertTrue(ts_pii_kinds(variant), f"PII 를 잡지 못함: {variant}")
            self.assertIsNone(ts_sanitize_query(variant), f"PII 인데 통과: {variant}")

    def test_pii_blocked_even_past_80_chars(self):
        self.assertIsNone(ts_sanitize_query("가" * 80 + " user@example.com"))
        self.assertEqual(len(ts_sanitize_query("가" * 100)), 80)

    def test_safe_game_queries_pass_unchanged(self):
        safe = [
            ("실버 팰리스", "실버 팰리스"), ("  실버   팰리스  ", "실버 팰리스"), ("ㅅㅂㅍㄹㅅ", "ㅅㅂㅍㄹㅅ"),
            ("원신 7.3", "원신 7.3"), ("2026-12-25", "2026-12-25"), ("lol 16.24", "lol 16.24"), ("op.gg", "op.gg"),
            ("명조 4.0 쿠폰", "명조 4.0 쿠폰"), ("TFT 19.2 메타", "TFT 19.2 메타"), ("증바람 ㅈㅂㄹ", "증바람 ㅈㅂㄹ"),
            ("스타레일 워프 천장", "스타레일 워프 천장"), ("포켓몬 18타입 상성", "포켓몬 18타입 상성"),
            ("010", "010"), ("버전 1.0.0", "버전 1.0.0"), ("ㅁㅈ", "ㅁㅈ"), ("실버팰리스", "실버팰리스"),
            ("아크 레이더스 보스", "아크 레이더스 보스"), ("원신", "원신"),
        ]
        for raw, expected in safe:
            self.assertEqual(ts_sanitize_query(raw), expected, raw)
            self.assertFalse(spg.contains_pii(raw), f"116-A Python 가드도 통과해야 한다: {raw}")

    def test_empty_and_control_chars(self):
        self.assertIsNone(ts_sanitize_query("   "))
        self.assertIsNone(ts_sanitize_query(None))
        self.assertEqual(ts_sanitize_query("a\x00\x07b"), "a b")

    def test_pii_guard_parity_with_python_reference_on_samples(self):
        samples = ["실버 팰리스", "user@example.com", "010-1234-5678", "https://a.b", "2026-12-25", "900101-1234567", "4111-1111-1111-1111"]
        for sample in samples:
            self.assertEqual(
                ts_sanitize_query(sample) is None,
                spg.sanitize_query(sample) is None,
                f"116-A Python 가드와 판정 불일치: {sample}",
            )

    def test_search_events_zero_result_query_formula(self):
        self.assertIn("pii_blocked: piiBlocked,", self.search)
        self.assertIn("zero_result_query: null,", self.search)
        self.assertIn("query_norm: null,", self.search)


# ============================================================================ 6. API 라우트
class ApiRouteStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.search_route = read(SRC / "app" / "api" / "events" / "search" / "route.ts")
        cls.health_route = read(SRC / "app" / "api" / "health" / "route.ts")

    def test_search_route_segment_config(self):
        self.assertIn('export const dynamic = "force-dynamic";', self.search_route)
        self.assertIn('export const runtime = "nodejs";', self.search_route)
        self.assertIn("export async function POST(request: Request)", self.search_route)
        self.assertNotIn("process.env", self.search_route)

    def test_search_route_validation_and_status_codes(self):
        for token in ("MAX_BODY_BYTES = 4096", 'fail(413, "payload_too_large")', 'fail(400, "invalid_json")',
                      'fail(400, "missing_query")', 'fail(400, "invalid_results")',
                      'fail(405, "method_not_allowed", { Allow: "POST" })', 'fail(500, "internal_error")'):
            self.assertIn(token, self.search_route)
        self.assertIn("UUID_PATTERN", self.search_route)
        self.assertIn('"Cache-Control": "no-store"', self.search_route)

    def test_search_route_zero_result_query_and_pii_contract(self):
        self.assertIn("const queryNorm = sanitizeQuery(rawQuery);", self.search_route)
        self.assertIn("const piiBlocked = rawQuery.trim() !== \"\" && queryNorm === null;", self.search_route)
        self.assertIn("const zeroResultQuery = !piiBlocked && queryNorm !== null && results === 0 ? queryNorm : null;", self.search_route)
        self.assertIn("zero_result_query: zeroResultQuery", self.search_route)
        self.assertIn("pii_blocked: piiBlocked", self.search_route)
        self.assertIn('storage: "skipped"', self.search_route)
        self.assertIn("await recordSearchEvent({", self.search_route)
        self.assertIn("status: 202", self.search_route)

    def test_health_route_returns_names_only_never_values(self):
        self.assertIn('export const dynamic = "force-dynamic";', self.health_route)
        self.assertIn('export const runtime = "nodejs";', self.health_route)
        self.assertIn("export function GET(): NextResponse", self.health_route)
        self.assertIn("envPresenceReport(ALL_ENV_NAMES)", self.health_route)
        self.assertIn("getSheetHealthStates()", self.health_route)
        self.assertIn("supabaseConfigStatus()", self.health_route)
        self.assertNotIn("readSupabaseServerConfig", self.health_route)
        self.assertNotIn("process.env", self.health_route)
        self.assertNotIn("serviceRoleKey", self.health_route)
        self.assertIn('"Cache-Control": "no-store"', self.health_route)
        self.assertNotIn("export const HEALTH_VERSION", self.health_route, "Next 라우트 파일은 핸들러·세그먼트 설정외 export 금지")

    def test_health_response_type_has_no_secret_value_fields(self):
        types = read(LIB / "types.ts")
        block = re.search(r"export interface HealthResponse \{(.*?)\n\}", types, re.S).group(1)
        for forbidden in ("serviceRoleKey", "privateKey", "anonKey", "password", "token"):
            self.assertNotIn(forbidden, block)

    def test_analytics_guards_and_fallback(self):
        text = read(LIB / "analytics.ts")
        self.assertIn('SEARCH_EVENTS_TABLE = "search_events"', text)
        self.assertIn('PAGE_VIEWS_TABLE = "page_views"', text)
        self.assertIn("assertNotPublicEnvName(SERVICE_ROLE_ENV_NAME)", text)
        self.assertIn("requireServerRuntime", text)
        self.assertIn("ANALYTICS_TIMEOUT_MS = 1500", text)
        self.assertIn('storage: "not_configured"', text)
        self.assertIn('storage: "error"', text)
        self.assertIn("persistSession: false", text)
        self.assertIn("export const PAGE_VIEWS_APPEND_ONLY = true;", text)
        # update/delete 헬퍼를 두지 않는다(page_views append-only)
        self.assertNotRegex(text, r"export async function (update|delete)")

    def test_analytics_column_whitelists_match_sql(self):
        text = read(LIB / "analytics.ts")
        se = re.search(r"export const SEARCH_EVENT_COLUMNS = \[(.*?)\] as const;", text, re.S).group(1)
        pv = re.search(r"export const PAGE_VIEW_COLUMNS = \[(.*?)\] as const;", text, re.S).group(1)
        # 173-A: 006_analytics_dimensions.sql 이 search_events.game_slug · page_views.device_class 를 추가했다.
        self.assertEqual(
            re.findall(r'"([a-z_]+)"', se),
            ["created_at", "session_id", "query_norm", "results", "lang", "is_test", "game_slug"],
        )
        self.assertEqual(
            re.findall(r'"([a-z_]+)"', pv),
            ["created_at", "browser_id", "path", "referrer_host", "utm_source", "utm_medium", "utm_campaign", "lang", "is_test", "device_class"],
        )


# ============================================================================ 7. SEO
class SeoRouteTests(unittest.TestCase):
    def test_sitemap_published_only_and_revalidate_literal(self):
        text = read(SRC / "app" / "sitemap.ts")
        self.assertIn("export const revalidate = 300;", text, "Next 는 리터럴 revalidate 만 인식한다")
        self.assertNotIn("export const revalidate = ISR_REVALIDATE_SECONDS", text)
        self.assertIn("getPublishedMissions()", text)
        self.assertIn('if (row.status !== "published") continue;', text)
        self.assertIn("MISSIONS_HUB_ROUTE", text)
        self.assertIn("resolveSiteUrl()", text)
        self.assertNotIn("getPublishedAnantaMissions", code_lines(text))
        self.assertNotIn("process.env", text)

    def test_robots_disallows_api_and_declares_sitemap(self):
        text = read(SRC / "app" / "robots.ts")
        self.assertIn("export default function robots(): MetadataRoute.Robots", text)
        self.assertIn('disallow: ["/api/"]', text)
        self.assertIn("allow: \"/\"", text)
        self.assertIn("sitemap: `${base}/sitemap.xml`", text)
        self.assertIn("resolveSiteUrl()", text)
        self.assertNotIn("process.env", text)

    def test_site_url_fallback_default(self):
        env = read(LIB / "env.ts")
        self.assertIn('DEFAULT_SITE_URL = "https://goldmir-95.github.io"', env)
        self.assertIn("return readSiteUrl() ?? DEFAULT_SITE_URL;", env)


# ============================================================================ 8. SQL 001
class SqlMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = read(SQL_PATH)
        cls.code = strip_sql_comments(cls.sql)

    def test_sql_parses_as_postgres(self):
        try:
            import pglast
        except Exception:  # pragma: no cover - pglast 미설치 환경
            self.skipTest("pglast 미설치")
        stmts = pglast.parse_sql(self.sql)
        self.assertGreater(len(stmts), 25)

    def test_tables_search_events_and_page_views(self):
        self.assertRegex(self.code, r"create table if not exists public\.search_events \(")
        self.assertRegex(self.code, r"create table if not exists public\.page_views \(")
        self.assertNotRegex(self.code, r"create table if not exists public\.page_events\b")
        for col in ("session_id", "query_norm", "results", "is_test"):
            self.assertRegex(self.code, rf"\b{col}\b")
        for col in ("browser_id", "path", "referrer_host", "utm_source", "utm_campaign", "is_test"):
            self.assertRegex(self.code, rf"\b{col}\b")
        for forbidden in ("ip_address", "user_agent", "email", "phone"):
            self.assertNotRegex(self.code, rf"\b{forbidden}\s+(text|varchar|inet|uuid)")

    def test_search_events_constraints_match_schema_sql(self):
        schema = strip_sql_comments(read(SCHEMA_SQL))
        constraints = re.findall(r"constraint\s+(search_events_\w+)", schema)
        self.assertGreaterEqual(len(constraints), 8)
        for name in constraints:
            self.assertIn(name, self.code, f"schema.sql 제약 {name} 이 001 에 없다")

    def test_page_views_constraints_and_append_only(self):
        for name in ("page_views_path_format", "page_views_lang_allowed", "page_views_referrer_host_format",
                     "page_views_utm_source_format", "page_views_utm_medium_format", "page_views_utm_campaign_format"):
            self.assertIn(name, self.code)
        self.assertRegex(self.code, r"grant select, insert on table public\.page_views to service_role;")
        self.assertRegex(self.code, r"revoke update, delete, truncate on table public\.page_views from service_role;")
        self.assertNotRegex(self.code, r"grant [^;]*(update|delete)[^;]* on table public\.page_views to service_role")

    def test_default_deny_rls_for_both_tables(self):
        for table in ("search_events", "page_views"):
            self.assertRegex(self.code, rf"alter table public\.{table} enable row level security;")
            self.assertRegex(self.code, rf"revoke all on table public\.{table} from public, anon, authenticated;")
            self.assertRegex(self.code, rf"revoke all on sequence public\.{table}_id_seq from public, anon, authenticated;")
        self.assertGreaterEqual(len(re.findall(r"\bas restrictive\b", self.code)), 2)
        flat = re.sub(r"\s+", " ", self.code)
        self.assertRegex(flat, r"create policy search_events_deny_public on public\.search_events as restrictive for all to anon, authenticated using \(false\) with check \(false\);")
        self.assertRegex(flat, r"create policy page_views_deny_public on public\.page_views as restrictive for all to anon, authenticated using \(false\) with check \(false\);")

    def test_service_role_only_write(self):
        self.assertRegex(self.code, r"grant select, insert, update, delete on table public\.search_events to service_role;")
        self.assertRegex(self.code, r"grant usage, select on sequence public\.search_events_id_seq to service_role;")
        self.assertRegex(self.code, r"grant usage, select on sequence public\.page_views_id_seq to service_role;")
        self.assertNotRegex(self.code, r"\bgrant\b[^;]*\bto\b[^;]*\b(anon|authenticated)\b")
        self.assertNotIn("disable row level security", self.code.lower())

    def test_pii_guard_trigger_and_checks(self):
        self.assertIn("create or replace function public.search_events_guard_pii()", self.code)
        self.assertIn("search_events_guard_pii_trg", self.code)
        self.assertIn("before insert or update of query_norm on public.search_events", self.code)
        self.assertIn("raise exception 'search_events: PII blocked'", self.code)
        self.assertIn("search_events_query_norm_no_email", self.code)
        self.assertIn("search_events_query_norm_no_url", self.code)
        self.assertIn("search_events_query_norm_no_phone", self.code)
        self.assertIn("search_events_query_norm_no_rrn_card", self.code)
        self.assertIn("char_length(query_norm) between 1 and 80", self.code)
        # 절단 전 PII 검사 순서 (트리거 주석·코드 모두)
        self.assertLess(self.code.find("PII 검사"), self.code.find("left(new.query_norm, 80)"))

    def test_compatibility_view_page_events(self):
        flat = re.sub(r"\s+", " ", self.code)
        self.assertRegex(flat, r"create or replace view public\.page_events with \(security_invoker = true\) as select .* from public\.page_views;")
        self.assertRegex(self.code, r"grant select on table public\.page_events to service_role;")
        self.assertRegex(self.code, r"revoke all on table public\.page_events from public, anon, authenticated;")

    def test_sql_is_idempotent_and_has_no_secret(self):
        self.assertNotIn("drop table", self.code.lower())
        self.assertIsNone(re.search(r"password\s*=|-----BEGIN", self.sql, re.I))

    def test_docs_have_verification_sql_block(self):
        self.assertIn("[검증 SQL]", self.sql)
        self.assertIn("has_table_privilege", self.sql)


# ============================================================================ 9. 문서 · 113a 가드
class DocsAndGuardTests(unittest.TestCase):
    def test_doc_exists_with_required_tokens(self):
        self.assertTrue(DOC_PATH.is_file())
        doc = read(DOC_PATH)
        required = [
            "7fa6f398cd7eceee0bdc5ee1da67885fb737236d", "feat/149a-nextjs-app-backend-core",
            "149-B", "149-C", "/api/events/search", "/api/health", "sitemap", "robots",
            "001_init_production.sql", "search_events", "page_views", "page_events",
            "초성 3단계", "chosung_exact", "chosung_prefix", "chosung_word", "Stale", "stale_cache_fallback",
            "PII", "zero_result_query", "Draft PR", "published", "draft", "not_connected_mock_contract_only",
            "next build", "tsc --noEmit", "127a-ops-log-v1", "security_invoker",
        ]
        required += list(env_example_vars().keys())
        for token in required:
            self.assertIn(token, doc, f"문서에 필수 토큰 누락: {token}")
        self.assertNotIn("-----BEGIN", doc)

    def test_113a_sql_guard_updated_for_new_migration(self):
        """153-A: 113-A 의 *.sql 가드는 #275 허용 규칙(정본 3 + nextjs-app/supabase/ · supabase/migrations/)이 최종본이다."""
        text = read(ROOT / "tests" / "113a" / "test_113a_migration_map.py")
        self.assertIn("nextjs-app/supabase/migrations/001_init_production.sql", text)
        self.assertIn("nextjs-app/supabase/", text)
        self.assertIn("supabase/migrations/", text)
        self.assertNotIn("*.sql 파일 4개", text)

    def test_legacy_supabase_files_untouched(self):
        # 기존 supabase/schema.sql 은 116-A·122-A 원문 그대로(149-A 가 수정하지 않는다)
        for rel in ("supabase/schema.sql", "supabase/analytics.sql", "supabase/analytics_reports_5.sql"):
            text = read(ROOT / rel)
            self.assertIn("create", text.lower())
        self.assertNotIn("146-A", read(SQL_PATH))

    def test_primary_migration_lives_under_nextjs_app_only(self):
        """153-A: nextjs-app/ 아래 SQL 은 001(149-A) + 003(144-A) + 004(152-A) + 005(151-A) + analytics_daily_ops(151-A) 다.

        173-A: `006_analytics_dimensions.sql` 을 기준 목록에 추가하고, 병렬 PR #311(172-A)의
        `analytics_weekly_executive.sql` 은 병합 전(부재)·병합 후(존재) 둘 다 통과하도록 선택 허용한다.
        """
        sqls = sorted(str(p.relative_to(ROOT)) for p in APP.rglob("*.sql"))
        required = {
            "nextjs-app/supabase/analytics_daily_ops.sql",
            "nextjs-app/supabase/migrations/001_init_production.sql",
            "nextjs-app/supabase/migrations/003_lfg_and_profiles.sql",
            "nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql",
            "nextjs-app/supabase/migrations/005_gamer_identity_cards.sql",
            "nextjs-app/supabase/migrations/006_analytics_dimensions.sql",
            "nextjs-app/supabase/migrations/007_alert_subscriptions.sql",
        }
        optional = {"nextjs-app/supabase/analytics_weekly_executive.sql"}
        self.assertEqual(sorted(required - set(sqls)), [], "nextjs-app/ 필수 migration SQL 누락")
        self.assertEqual(sorted(set(sqls) - required - optional), [], "nextjs-app/ 에 허용 밖 SQL 파일")


if __name__ == "__main__":
    unittest.main()
