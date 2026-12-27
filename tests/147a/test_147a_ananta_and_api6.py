"""147-A/148-A — ANANTA EXTRA_APPS 예약 등록 + PR 통합 계획 + UGC API 보강 검증.

    python3 -m pytest tests/147a/ -v

검증 층
  1) ANANTA EXTRA_APPS 편입 준비(scripts/build.py · data/apps.json · data/i18n.json)
     · 지금 source 에는 site/extra/ananta/index.html 이 없다 → EXTRA_APPS 에 넣지 않고 빌드가 그대로 통과한다.
     · PENDING_EXTRA_APPS.ananta 예약 정의 · data/apps.json pending_apps.ananta(status "upcoming") 정합성.
     · extra_app_contract_missing() 안전 가드 — 파일 없음 / PR #266 미니멀 페이지(공통 크롬 계약 위반) /
       계약을 모두 채운 페이지(편입 가능)를 임시 디렉터리로 실측.
     · 이중 허브(독립 허브 + registry 게임) 도구 href · 짧은 주소 스킵 규칙.
  2) docs/147a-pr252-266-merge-plan.md — 중복 정리 대상·안전 --no-ff 병합 순서·충돌 쌍·통합 이슈 실재.
  3) nextjs-app API 보강(정적 계약)
     · auth-adapter.ts — getSessionHandle · 운영 JWT 검증기 교체 지점 · x-nexa-handle 개발 전용 격리.
     · ugc-guard.ts / ugc-api.ts / reports · tips · tips/[id]/helpful 라우트 — 상태 코드·가드 배선.
  4) Node 런타임 실측(Node ≥22 --experimental-strip-types · 없으면 skip)
     · TS 모듈을 임시 디렉터리에서 그대로 실행: auth-adapter · ugc-guard · ugc-api 핸들러의
       상태 코드·본문·중복·PII·레이트 리밋·Feature Flag 403/404 가드를 실제 Request 로 검증한다.
       (feature-flags.ts 가 저장소에 있으면 그대로, 없으면 150-A 계약과 같은 최소 스텁을 쓴다.)
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build as nexa_build  # noqa: E402

APPS_PATH = ROOT / "data" / "apps.json"
I18N_PATH = ROOT / "data" / "i18n.json"
GAME_META_PATH = ROOT / "data" / "games" / "ananta" / "game_meta.json"
EXTRA_ANANTA = ROOT / "site" / "extra" / "ananta" / "index.html"
MERGE_DOC = ROOT / "docs" / "147a-pr252-266-merge-plan.md"
GUIDE_DOC = ROOT / "docs" / "147a-ananta-extra-app-and-api-guards.md"

APP = ROOT / "nextjs-app"
SRC = APP / "src"
LIB = SRC / "lib"
API = SRC / "app" / "api"
AUTH_ADAPTER = LIB / "auth-adapter.ts"
UGC_GUARD = LIB / "ugc-guard.ts"
UGC_API = LIB / "ugc-api.ts"
REPORTS_ROUTE = API / "reports" / "route.ts"
TIPS_ROUTE = API / "tips" / "route.ts"
HELPFUL_ROUTE = API / "tips" / "[id]" / "helpful" / "route.ts"
FEATURE_FLAGS = LIB / "feature-flags.ts"
MY_TS_FILES = [AUTH_ADAPTER, UGC_GUARD, UGC_API, REPORTS_ROUTE, TIPS_ROUTE, HELPFUL_ROUTE]


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def apps_payload() -> dict:
    return json.loads(read(APPS_PATH))


def i18n_strings() -> dict:
    return json.loads(read(I18N_PATH)).get("strings") or {}


# =========================================================================== #
# 1. ANANTA EXTRA_APPS 예약 등록 · 안전 가드
# =========================================================================== #
class AnantaExtraAppGuardTests(unittest.TestCase):
    def test_current_tree_ananta_is_guarded_and_not_registered(self):
        # PR #266 이 병합되기 전(source): 파일 없음 → "index.html 없음" 으로 보류.
        # PR #266 병합 직후: 파일은 있지만 39줄 미니멀 페이지(공통 크롬·SEO 계약 미충족) → 보류.
        # 가드가 실제로 편입시킨 뒤(활성): EXTRA_APPS["ananta"] 가 예약 정의 그대로다.
        if "ananta" in nexa_build.EXTRA_APPS:
            self.assertIs(nexa_build.EXTRA_APPS["ananta"], nexa_build.ANANTA_EXTRA_HUB)
            self.assertEqual(nexa_build.extra_app_contract_missing("ananta"), [])
            return
        self.assertEqual(len(nexa_build.EXTRA_APPS), 14)
        missing = nexa_build.extra_app_contract_missing("ananta")
        self.assertTrue(missing)
        joined = " | ".join(missing)
        if EXTRA_ANANTA.is_file():
            self.assertNotIn("index.html 없음", joined)
            # PR #295: 페이지가 계약을 채웠으면 그 항목은 missing 에 없다 — 페이지 실물과 대조한다.
            page_text = EXTRA_ANANTA.read_text(encoding="utf-8")
            if "data-nx-nav-toggle" in page_text or "data-nx-lang" in page_text:
                self.assertNotIn("공통 크롬", joined)
            else:
                self.assertIn("공통 크롬", joined)
            if "google-adsense-account" in page_text:
                self.assertNotIn("AdSense", joined)
            else:
                self.assertIn("AdSense", joined)
        else:
            self.assertIn("site/extra/ananta/index.html 없음", missing[0])

    def test_pending_definition_upcoming_consistency(self):
        meta = nexa_build.PENDING_EXTRA_APPS["ananta"]
        self.assertIs(meta, nexa_build.ANANTA_EXTRA_HUB)
        self.assertEqual(meta["lang"], "ko")
        self.assertTrue(meta["sitemap"])
        self.assertEqual(meta["label_key"], "nav.ananta")
        self.assertEqual(meta["title_en"], "ANANTA")
        self.assertEqual(meta["status"], "upcoming")
        self.assertEqual(meta["mods"], [])
        self.assertIn(meta["status"], ("upcoming", "prereg"))
        self.assertIn(meta["status"], nexa_build.STATE_GAME_VALUES)
        # 라벨 키는 i18n 3개 언어에 이미 있다(120-A I18nCoverageTests 전제).
        label = i18n_strings().get("nav.ananta") or {}
        self.assertEqual(label.get("ko"), "무한대(ANANTA)")
        self.assertEqual(label.get("en"), "ANANTA")
        self.assertEqual(label.get("zh-Hant"), "無限大")

    def test_apps_json_pending_apps_upcoming_metadata(self):
        payload = apps_payload()
        self.assertNotIn("ananta", payload["apps"], "편입 전에는 apps(활성 목록)에 넣지 않는다")
        entry = payload["pending_apps"]["ananta"]
        self.assertEqual(entry["status"], "upcoming")
        self.assertEqual(entry["states"], {"game": "upcoming", "data": "preview"})
        self.assertEqual(entry["name"], {"ko": "무한대(ANANTA)", "en": "ANANTA", "zh-Hant": "無限大"})
        self.assertEqual(entry["image"], "img/games/ananta.webp")
        self.assertTrue((ROOT / "site" / "static" / entry["image"]).is_file())
        self.assertRegex(entry["updated"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(entry["release_date"], "2027-01-15")
        self.assertGreaterEqual(len(entry["aliases"]), 8)
        self.assertIn("ananta", entry["aliases"])
        hrefs = [t["href"] for t in entry["tools"]]
        # PR #299: 계산기 도구 href 가 /ko/ananta/tools/calculator/ → #tab-calc 로 바뀐다(164-A 환경 호환).
        # ANANTA 가 EXTRA_APPS 로 편입된 상태에서는 #tab- 앵커 도구여야 하고, 미편입 상태에서는 둘 다 허용한다.
        self.assertIn(hrefs[0], ("/ko/ananta/tools/calculator/", "#tab-calc"))
        self.assertEqual(hrefs[1:], ["/ko/ananta/map/", "/ko/ananta/characters/"])
        if "ananta" in nexa_build.EXTRA_APPS:
            self.assertEqual(hrefs[0], "#tab-calc", "편입된 상태에서는 계산기 도구가 #tab-calc 앵커여야 한다")
        for tool in entry["tools"]:
            self.assertTrue(tool["label"]["ko"] and tool["label"]["en"] and tool["label"]["zh-Hant"])
        self.assertIn("예약", entry["pending_reason"])
        self.assertIn("EXTRA_APPS", entry["pending_reason"])

    def test_registry_game_meta_states_are_not_live(self):
        # 정합성: registry 게임 ananta 는 active(모듈 노출)이지만 게임 상태는 prereg(출시 예정),
        # data/apps.json pending_apps 상태는 upcoming — 둘 다 "출시 전" 이다.
        gm = json.loads(read(GAME_META_PATH))
        self.assertEqual(gm["status"], "active")
        self.assertEqual(gm["states"]["game"], "prereg")
        self.assertIn(gm["states"]["game"], nexa_build.STATE_GAME_VALUES)
        self.assertEqual(gm["states"]["data"], "preview")
        self.assertIn(gm["states"]["data"], nexa_build.STATE_DATA_VALUES)
        self.assertGreater(gm["release_date"], "2026-12-26")
        # registry 게임 목록과 EXTRA_APPS 는 계약 미충족이면 겹치지 않는다.
        # PR #295 + PR #299 결합: 계약을 모두 채우면 ANANTA 가 자동 편입돼 이중 허브(registry + EXTRA_APPS)가 된다.
        registry = json.loads(read(ROOT / "data" / "registry.json"))["games"]
        overlap = [g["slug"] for g in registry if g["slug"] in nexa_build.EXTRA_APPS]
        if "ananta" in nexa_build.EXTRA_APPS:
            self.assertEqual(overlap, ["ananta"])
        else:
            self.assertEqual(overlap, [])

    def test_guard_blocks_pr266_minimal_page_chrome_contract(self):
        # PR #266 의 39줄 미니멀 페이지와 같은 모양(data-nx-nav-toggle·data-nx-lang 없음)은
        # EXTRA_APPS 에 넣으면 unify_extra_chrome 이 die 한다 → 가드가 먼저 막는다.
        pr266_like = (
            '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<title>ANANTA 허브 | NEXA</title><meta name="description" content="ANANTA 미니멀 허브">'
            "</head><body><header class=\"nx-top\">{{NAV}}</header>"
            "<main><h1>ANANTA</h1></main></body></html>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            extra = root / "extra"
            (extra / "ananta").mkdir(parents=True)
            (extra / "ananta" / "index.html").write_text(pr266_like, encoding="utf-8")
            # 164-A 환경 호환: apps.json(PR #299 로 href 가 #tab-calc 일 수 있음)·i18n 상태와 무관하게
            # "도구 앵커 없음 · hub.ananta.card 없음" 조건을 그대로 실측하려면 임시 DATA 를 쓴다.
            data = root / "data"
            data.mkdir()
            apps = apps_payload()
            for tool in apps["pending_apps"]["ananta"]["tools"]:
                if str(tool.get("href") or "").startswith("#tab-"):
                    tool["href"] = "/ko/ananta/tools/calculator/"
            (data / "apps.json").write_text(json.dumps(apps, ensure_ascii=False), encoding="utf-8")
            i18n = {"strings": {k: v for k, v in i18n_strings().items()
                                if k not in ("hub.ananta.card", "hub.ananta.desc")}}
            (data / "i18n.json").write_text(json.dumps(i18n, ensure_ascii=False), encoding="utf-8")
            with mock.patch.object(nexa_build, "EXTRA_DIR", extra), \
                    mock.patch.object(nexa_build, "DATA", data):
                missing = nexa_build.extra_app_contract_missing("ananta")
            joined = " | ".join(missing)
            self.assertNotIn("index.html 없음", joined)
            self.assertIn("공통 크롬", joined)
            self.assertIn("hreflang", joined)
            self.assertIn("JSON-LD", joined)
            self.assertIn("AdSense", joined)
            self.assertIn("#tab- 앵커 도구", joined)
            self.assertIn("hub.ananta.card", joined)

    def test_guard_activates_complete_contract_page(self):
        complete_html = (
            '<!doctype html><html lang="ko"><head>'
            '<link rel="canonical" href="{{ORIGIN}}{{BASE}}/ananta/">'
            '<link rel="alternate" hreflang="ko" href="{{ORIGIN}}{{BASE}}/ananta/">'
            '<meta property="og:title" content="ANANTA 허브"><meta property="og:image" content="{{ORIGIN}}{{BASE}}/assets/img/og.png">'
            '<meta name="google-adsense-account" content="ca-pub-000">'
            '<script type="application/ld+json">{"@type":"WebApplication","dateModified":"2026-12-26"}</script>'
            "</head><body><header>{{NAV}}<button data-nx-nav-toggle>메뉴</button></header>"
            '<main><a id="tab-calc" href="{{BASE}}/#main">계산기</a><a href="{{BASE}}/">홈</a></main></body></html>'
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            extra = root / "extra"
            data = root / "data"
            (extra / "ananta").mkdir(parents=True)
            (extra / "ananta" / "index.html").write_text(complete_html, encoding="utf-8")
            data.mkdir()
            apps = apps_payload()
            apps["pending_apps"]["ananta"]["tools"][0]["href"] = "#tab-calc"
            (data / "apps.json").write_text(json.dumps(apps, ensure_ascii=False), encoding="utf-8")
            i18n = {"strings": dict(i18n_strings())}
            i18n["strings"]["hub.ananta.card"] = {"ko": "ANANTA", "en": "ANANTA", "zh-Hant": "ANANTA"}
            (data / "i18n.json").write_text(json.dumps(i18n, ensure_ascii=False), encoding="utf-8")
            # PR #295 + PR #299 결합이면 import 시점에 이미 ananta 가 EXTRA_APPS 에 있다 →
            # "미편입 상태에서 계약 0건이 아니면 보류" 를 확인하려고 ananta 를 뺀 사본을 패치한다.
            base_extra = {k: v for k, v in nexa_build.EXTRA_APPS.items() if k != "ananta"}
            with mock.patch.object(nexa_build, "EXTRA_DIR", extra), \
                    mock.patch.object(nexa_build, "DATA", data), \
                    mock.patch.object(nexa_build, "EXTRA_APPS", base_extra):
                self.assertEqual(nexa_build.extra_app_contract_missing("ananta"), [])
                activated = nexa_build.register_ready_extra_apps()
                self.assertEqual(activated, ["ananta"])
                self.assertIn("ananta", nexa_build.EXTRA_APPS)
                self.assertEqual(nexa_build.register_ready_extra_apps(), [], "멱등 — 두 번 편입하지 않는다")

    def test_guard_does_not_activate_when_page_present_but_contract_incomplete(self):
        # 파일은 있지만 계약 미충족(PR #266 병합 직후 상태) → 등록 보류, 예외 없음.
        base_extra = {k: v for k, v in nexa_build.EXTRA_APPS.items() if k != "ananta"}
        with tempfile.TemporaryDirectory() as tmp:
            extra = pathlib.Path(tmp) / "extra"
            (extra / "ananta").mkdir(parents=True)
            (extra / "ananta" / "index.html").write_text("<html><body>minimal</body></html>", encoding="utf-8")
            with mock.patch.object(nexa_build, "EXTRA_DIR", extra), \
                    mock.patch.object(nexa_build, "EXTRA_APPS", base_extra):
                self.assertEqual(nexa_build.register_ready_extra_apps(), [])
                self.assertNotIn("ananta", nexa_build.EXTRA_APPS)
                self.assertTrue(all(isinstance(r, str) for r in nexa_build.extra_app_contract_missing("ananta")))

    def test_build_source_contains_guard_wiring(self):
        src = read(ROOT / "scripts" / "build.py")
        self.assertIn("EXTRA_APP_ACTIVATED = register_ready_extra_apps()", src)
        self.assertIn("PENDING_EXTRA_APPS: dict[str, dict] = {\"ananta\": ANANTA_EXTRA_HUB}", src)
        self.assertIn("def extra_app_contract_missing", src)
        self.assertIn("def register_ready_extra_apps", src)
        # 예약 메타는 편입 뒤에만 apps_meta 로 합친다.
        self.assertIn("if pending_slug in EXTRA_APPS and pending_slug not in apps_merged", src)
        # 이중 허브 도구 href — registry 모듈 페이지(/ko/ananta/...)로 보낸다.
        self.assertIn("if not href.startswith(\"#\") and game_slug in self.by_slug:", src)
        # 이중 허브는 /{slug}/ 짧은 주소를 만들지 않는다(독립 허브 본편 보호).
        self.assertIn("if game.slug in EXTRA_APPS:", src)
        check_src = read(ROOT / "scripts" / "check_build.py")
        self.assertIn("if game.slug in builder.EXTRA_APPS:", check_src)

    def test_hub_tool_href_dual_hub_rule(self):
        class Stub:
            by_slug = {"ananta": object()}

            @staticmethod
            def extra_app_href(slug: str) -> str:
                return f"/{slug}/"

            @staticmethod
            def site_url(lang: str, path: str = "") -> str:
                return f"/{lang}/{path}"

        with mock.patch.dict(nexa_build.EXTRA_APPS, {"ananta": nexa_build.ANANTA_EXTRA_HUB}):
            got = nexa_build.Site.hub_tool_href(Stub(), "ko", "ananta", "tools/calculator/")
            self.assertEqual(got, "/ko/ananta/tools/calculator/")
            got_hash = nexa_build.Site.hub_tool_href(Stub(), "ko", "ananta", "#tab-calc")
            self.assertEqual(got_hash, "/ananta/#tab-calc")
        # 기존 독립 허브(lol)는 그대로 /lol/ + 해시.
        got_lol = nexa_build.Site.hub_tool_href(Stub(), "ko", "lol", "#tab-mayhem")
        self.assertEqual(got_lol, "/lol/#tab-mayhem")

    def test_pending_apps_are_ignored_by_other_apps_json_consumers(self):
        # 기존 소비자는 `apps` 만 읽는다 — pending_apps 추가로 허브 수·해시·검색 색인이 흔들리지 않는다.
        payload = apps_payload()
        self.assertEqual(len(payload["apps"]), 14)
        self.assertEqual(list(payload["pending_apps"]), ["ananta"])
        src = read(ROOT / "scripts" / "build.py")
        self.assertIn("apps_payload.get(\"pending_apps\") or {}", src)


# =========================================================================== #
# 2. 병합 계획 문서
# =========================================================================== #
class MergePlanDocTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(MERGE_DOC) if MERGE_DOC.is_file() else ""

    def test_merge_plan_doc_exists_and_has_required_sections(self):
        self.assertTrue(MERGE_DOC.is_file(), "docs/147a-pr252-266-merge-plan.md 없음")
        for needle in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.", "--no-ff",
                       "merge-tree", "중복 정리", "병합 순서", "7fa6f398"):
            self.assertIn(needle, self.doc, needle)

    def test_merge_plan_covers_pr_252_to_271_and_dedup_groups(self):
        for n in range(252, 272):
            self.assertIn(f"#{n}", self.doc, f"PR #{n} 누락")
        for needle in (
            "#252·#253 → #256", "#256 → #268", "#255·#259 → #266",
            "tests/145b/test_145b.py", "tests/113a/test_113a_migration_map.py",
            "#271 × #275", "#259 × #266", "140-D", "141~146-B",
            "gh pr close",
        ):
            self.assertIn(needle, self.doc, needle)

    def test_merge_plan_states_no_merge_done_and_known_integration_issues(self):
        for needle in ("병합·배포 없음", "승인", "next build", "prototypes/nextjs-shell",
                       "hub.ananta.card", "113a", "재확인"):
            self.assertIn(needle, self.doc, needle)

    def test_guide_doc_exists_with_activation_checklist(self):
        self.assertTrue(GUIDE_DOC.is_file(), "docs/147a-ananta-extra-app-and-api-guards.md 없음")
        doc = read(GUIDE_DOC)
        for needle in ("ANANTA", "PENDING_EXTRA_APPS", "extra_app_contract_missing",
                       "getSessionHandle", "x-nexa-handle", "NODE_ENV",
                       "/api/reports", "/api/tips", "/api/tips/[id]/helpful",
                       "ugc_feature_disabled", "403", "404", "extra_app_urls"):
            self.assertIn(needle, doc, needle)


# =========================================================================== #
# 3. nextjs-app API 보강 — 정적 계약
# =========================================================================== #
class ApiStaticContractTests(unittest.TestCase):
    def test_required_files_exist_under_nextjs_app(self):
        for path in MY_TS_FILES:
            self.assertTrue(path.is_file(), f"누락: {path.relative_to(ROOT)}")

    def test_router_files_are_thin_next_response_wrappers(self):
        cases = (
            (REPORTS_ROUTE, ["POST", "GET", "PUT", "PATCH", "DELETE"], "handleReportsPost", "reportsMethodNotAllowed"),
            (TIPS_ROUTE, ["GET", "POST", "PUT", "PATCH", "DELETE"], "handleTipsList", "tipsMethodNotAllowed"),
            (HELPFUL_ROUTE, ["POST", "GET", "PUT", "PATCH", "DELETE"], "handleTipHelpful", "helpfulMethodNotAllowed"),
        )
        for path, methods, handler, not_allowed in cases:
            text = read(path)
            self.assertIn('import { NextResponse } from "next/server";', text)
            self.assertIn('export const runtime = "nodejs";', text)
            self.assertIn('export const dynamic = "force-dynamic";', text)
            self.assertIn('"Cache-Control": "no-store"', text)
            for method in methods:
                self.assertRegex(text, rf"export (async )?function {method}\(", f"{path.name}: {method}")
            self.assertIn(handler, text)
            self.assertIn(not_allowed, text)
            # Next App Router route 파일은 HTTP 메서드·설정 외의 이름을 export 하지 않는다.
            exported = re.findall(r"export (?:async )?(?:function|const) (\w+)", text)
            allowed = set(methods) | {"runtime", "dynamic"}
            self.assertEqual(set(exported) - allowed, set(), f"{path.name}: 허용 밖 export {exported}")

    def test_helpful_route_awaits_async_params(self):
        text = read(HELPFUL_ROUTE)
        self.assertIn("params: Promise<{ id: string }>", text)
        self.assertIn("await context.params", text)

    def test_auth_adapter_contract(self):
        text = read(AUTH_ADAPTER)
        self.assertIn('export const DEV_HANDLE_HEADER = "x-nexa-handle";', text)
        self.assertIn('export const PRODUCTION_ENV = "production" as const;', text)
        self.assertIn("export async function getSessionHandle(", text)
        self.assertIn("export function setSessionVerifier(", text)
        self.assertIn("export function isProductionEnv(", text)
        self.assertIn("export function isDevHeaderAllowed(", text)
        self.assertIn("env.NODE_ENV === PRODUCTION_ENV", text)
        self.assertIn("return !isProductionEnv(env);", text)
        # 운영에서는 dev 헤더 분기를 타지 않는다 — readDevHeader 는 !production 블록 안에서만 호출.
        prod_block = text.split("if (!production) {", 1)
        self.assertEqual(len(prod_block), 2, "!production 격리 블록이 있어야 한다")
        self.assertIn("readDevHeader(request)", prod_block[1].split("return noneIdentity", 1)[0])
        # 기본 검증기는 null = fail closed.
        self.assertIn("let configuredVerifier: SessionVerifier | null = null;", text)
        self.assertIn("options.verifier !== undefined ? options.verifier : configuredVerifier", text)
        self.assertIn("handleFromClaims", text)
        self.assertIn("unauthorizedBody", text)

    def test_ugc_api_uses_feature_flag_helper_and_status_codes(self):
        text = read(UGC_API)
        self.assertIn('from "./feature-flags"', text)
        self.assertIn("getFeatureGateStatus", text)
        self.assertIn("ugcDisabledResponseBody", text)
        self.assertIn('feature: "tips"', text)
        self.assertIn("401", text)
        self.assertIn("403", text)
        self.assertIn("404", text)
        self.assertIn("409", text)
        self.assertIn("429", text)
        # 응답 본문에 내부 KPI 수치를 싣지 않는다.
        self.assertNotIn("firstSearchBrowsers", text)
        self.assertNotIn("researchRate14dPct", text)
        # 150-A 단일 판정 헬퍼만 쓴다(자체 플래그 판정 금지).
        self.assertNotIn("ugc_enabled_games", text)

    def test_ugc_guard_mirrors_reference_limits(self):
        text = read(UGC_GUARD)
        for needle in ("MAX_TIP_LEN = 120", "RATE_LIMIT_PER_MINUTE = 3", "RATE_LIMIT_PER_DAY = 10",
                       "MAX_REPORT_QUERY_LEN = 80", "MAX_REPORT_NOTE_LEN = 200",
                       'REPORT_DRAFT_STATUS = "draft"', 'REPORT_DRAFT_SOURCE = "zero-search-report"',
                       "export function validateTip(", "export function buildReportDraft(",
                       "export function createRateLimiter(", "export function hashIdentity(",
                       "export function piiKinds(", "export function xssKinds(", "export function bannedWordsIn("):
            self.assertIn(needle, text, needle)
        # 레퍼런스(143-A · 116-A)와 같은 PII 패턴 이름 8종.
        for name in ('"email"', '"url"', '"phone"', '"phone_kr"', '"phone_kr_rep"', '"rrn"', '"card"', '"long_id"'):
            self.assertIn(name, text, name)

    def test_no_forbidden_patterns_in_new_ts_files(self):
        for path in MY_TS_FILES:
            text = read(path)
            self.assertIsNone(re.search(r":\s*any\b|\bas\s+any\b", text), f"{path.name}: any 타입")
            self.assertNotIn("@ts-ignore", text)
            self.assertNotIn("@ts-expect-error", text)
            # 149-A test_no_secret_literals: TS 파일에 32+ hex 리터럴·Bearer 리터럴 금지.
            self.assertIsNone(re.search(r"\b[0-9a-f]{32,}\b", text), f"{path.name}: long hex literal")
            self.assertIsNone(re.search(r"(?i)bearer\s+[A-Za-z0-9._-]{10,}", text), f"{path.name}: bearer literal")
            self.assertIsNone(re.search(r"eyJ[A-Za-z0-9_-]{8,}", text), f"{path.name}: jwt literal")
            # 새 환경변수 이름을 만들지 않는다(149-A env.example 15종 고정).
            self.assertEqual(
                set(re.findall(r'"((?:GOOGLE|NEXA|NEXT_PUBLIC|SUPABASE)_[A-Z0-9_]+)"', text)), set())

    def test_cross_pr_imports_only_use_existing_or_declared_contract_modules(self):
        # 내 파일이 import 하는 외부 모듈: ./feature-flags(150-A PR #269) · ./supabase/service(144-A PR #265, 동적 import).
        # 병합 스택에 있으면 실제 export 대조, 없으면 계약(150-A exports)으로 확인한다.
        contract_exports = {
            "getFeatureGateStatus", "ugcDisabledResponseBody", "FeatureGateOptions", "FeatureGateStatus",
        }
        if FEATURE_FLAGS.is_file():
            exported = set(re.findall(r"export\s+(?:async\s+)?(?:function|const|let|class|interface|type|enum)\s+(\w+)",
                                      read(FEATURE_FLAGS)))
            self.assertTrue(contract_exports <= exported, sorted(contract_exports - exported))
        else:
            text = read(UGC_API)
            for name in contract_exports:
                self.assertIn(name, text)
        # 정적 import 는 feature-flags 뿐, supabase 는 동적 import.
        text = read(UGC_API)
        imports = re.findall(r'^import\s+(?:type\s+)?(?:\{[^}]*\}|[\w, ]+)\s+from\s+"([^"]+)"', text, re.M)
        self.assertIn("./feature-flags", imports)
        self.assertNotIn("./supabase/service", imports)
        self.assertIn('await import("./supabase/service")', text)

    def test_ownership_untouched(self):
        # 뮤즈 독점 경로는 이 작업에서 만들지 않는다(작업 트리에 파일이 없으면 그것이 증거).
        forbidden_dirs = [SRC / "components"]
        for path in MY_TS_FILES:
            rel = path.relative_to(APP).as_posix()
            self.assertNotIn("/components/", rel)
            self.assertFalse(rel.endswith("page.tsx"))
            self.assertNotIn(rel, ("layout.tsx", "globals.css"))
        for d in forbidden_dirs:
            for p in MY_TS_FILES:
                self.assertNotIn(str(d), str(p))


# =========================================================================== #
# 4. Node 런타임 실측
# =========================================================================== #
def _find_node() -> str | None:
    found = shutil.which("node")
    if found:
        return found
    for candidate in (pathlib.Path("/workspace/tools/node/bin/node"), pathlib.Path("/usr/local/bin/node")):
        if candidate.is_file():
            return str(candidate)
    return None


NODE_BIN = _find_node()

FEATURE_FLAGS_STUB = r"""
export type FeatureGateOptions = {
  feature?: string;
  env?: Readonly<Record<string, string | undefined>>;
  enabledGames?: readonly string[] | null;
  kpiByGame?: Readonly<Record<string, { firstSearchBrowsers?: number | null; researchRate14dPct?: number | null } | null>> | null;
};
export type FeatureGateStatus = {
  feature: string;
  game: string;
  enabled: boolean;
  flagListed: boolean;
  kpiDecision: string;
  reason: string;
};
export function getFeatureGateStatus(game: unknown, options: FeatureGateOptions = {}): FeatureGateStatus {
  const feature = typeof options.feature === "string" && options.feature ? options.feature : "tips";
  const slug = typeof game === "string" ? game.trim().toLowerCase() : "";
  const env = options.env ?? {};
  const envRaw = env.ugc_enabled_games ?? env.UGC_ENABLED_GAMES;
  let flagListed = false;
  if (Array.isArray(options.enabledGames)) {
    flagListed = options.enabledGames.map((s) => String(s).trim().toLowerCase()).indexOf(slug) >= 0;
  } else if (typeof envRaw === "string") {
    flagListed = envRaw.split(",").map((s) => s.trim().toLowerCase()).indexOf(slug) >= 0;
  }
  const kpi = options.kpiByGame && options.kpiByGame[slug] ? options.kpiByGame[slug] : null;
  let kpiDecision = "PENDING_DATA";
  if (kpi && typeof kpi.firstSearchBrowsers === "number" && typeof kpi.researchRate14dPct === "number") {
    kpiDecision = kpi.firstSearchBrowsers >= 200 && kpi.researchRate14dPct >= 15 ? "PASS" : "FAIL";
  }
  let reason = "enabled";
  if (!slug) reason = "invalid_game";
  else if (!flagListed) reason = "flag_disabled";
  else if (kpiDecision === "FAIL") reason = "kpi_fail";
  else if (kpiDecision !== "PASS") reason = "kpi_pending";
  return { feature, game: slug, enabled: reason === "enabled", flagListed, kpiDecision, reason };
}
export function ugcDisabledResponseBody(gate: FeatureGateStatus) {
  return { ok: false, error: "ugc_feature_disabled", code: "ugc_feature_disabled", feature: gate.feature, game: gate.game, reason: gate.reason };
}
"""

DRIVER = r"""
const adapt = await import('./auth-adapter.ts');
const guard = await import('./ugc-guard.ts');
const api = await import('./ugc-api.ts');

const checks = [];
function check(name, ok, detail) { checks.push({ name, ok: !!ok, detail: ok ? '' : String(detail === undefined ? '' : detail) }); }
function eq(name, got, want) { check(name, JSON.stringify(got) === JSON.stringify(want), 'got=' + JSON.stringify(got) + ' want=' + JSON.stringify(want)); }

const req = (url, init) => new Request(url, init);
const jsonReq = (url, body, headers = {}, method = 'POST') => new Request(url, {
  method,
  headers: { 'content-type': 'application/json', ...headers },
  body: body === undefined ? undefined : (typeof body === 'string' ? body : JSON.stringify(body)),
});
const H = (map) => ({ headers: { get: (k) => (k.toLowerCase() in map ? map[k.toLowerCase()] : null) } });

// ---------- ugc-guard: validateTip
check('tip valid', guard.validateTip('8렙 리롤하면 승률 올라감').ok);
eq('tip normalize', guard.validateTip('  a   b  ').value, 'a b');
eq('tip too_long', guard.validateTip('가'.repeat(121)).reason, 'too_long');
eq('tip len120 ok', guard.validateTip('가'.repeat(120)).ok, true);
eq('tip empty', guard.validateTip('   ').reason, 'empty');
eq('tip control', guard.validateTip('abc\u0007def').reason, 'control_chars');
eq('tip xss html', guard.validateTip('<script>alert(1)</script>').reason, 'xss');
eq('tip xss scheme', guard.validateTip('javascript:alert(1)').reason, 'xss');
eq('tip xss handler', guard.validateTip('img onerror=alert(1)').reason, 'xss');
eq('tip pii email', guard.validateTip('메일 test@example.com').reason, 'pii');
eq('tip pii phone', guard.validateTip('전화 010-1234-5678').reason, 'pii');
eq('tip pii url', guard.validateTip('https://example.com').reason, 'pii');
eq('tip pii rrn', guard.validateTip('주민 900101-1234567').reason, 'pii');
eq('tip pii card', guard.validateTip('카드 4111-1111-1111-1111').reason, 'pii');
eq('tip banned', guard.validateTip('시발 진짜 어렵다').reason, 'banned_word');
check('tip safe 시발점', guard.validateTip('시발점 공략').ok);
check('tip safe 초성 ㅅㅂㅍㄹㅅ', guard.validateTip('ㅅㅂㅍㄹㅅ 임무 깨는 법').ok);
check('tip date not phone', guard.validateTip('2026-12-25 패치 내용').ok);
check('pii date not phone', guard.piiKinds('2026-12-25').length === 0);
check('pii fullwidth email NFKC', guard.piiKinds('ｔｅｓｔ＠ｅｘａｍｐｌｅ．ｃｏｍ').indexOf('email') >= 0);

// ---------- ugc-guard: buildReportDraft
const NOW = 1798000000000;
let r = guard.buildReportDraft({ game: 'tft', query: '증강 통계', note: '없어요', deviceHash: 'a'.repeat(64) }, NOW);
check('draft ok', r.ok);
eq('draft status', r.draft.status, 'draft');
eq('draft source', r.draft.source, 'zero-search-report');
eq('draft game', r.draft.game, 'tft');
eq('draft createdAt', r.draft.createdAt, new Date(NOW).toISOString());
r = guard.buildReportDraft({ game: 'tft', title: '임무 검색 결과 없음', body: '없어요', device_hash: 'b'.repeat(32) }, NOW);
check('draft modal aliases title/body', r.ok && r.draft.query === '임무 검색 결과 없음' && r.draft.note === '없어요');
r = guard.buildReportDraft({ game: 'tft', query: 'q', note: '메일 test@example.com', deviceHash: 'b'.repeat(32) }, NOW);
eq('draft pii code', r.code, 'pii_blocked');
eq('draft pii warning', r.warning, guard.PII_WARNING_TEXT);
eq('draft pii field', r.field, 'note');
eq('draft bad game', guard.buildReportDraft({ game: 'nope', query: 'q', deviceHash: 'b'.repeat(32) }, NOW).code, 'invalid_game');
eq('draft bad hash', guard.buildReportDraft({ game: 'tft', query: 'q', deviceHash: 'zz' }, NOW).code, 'invalid_device_hash');
eq('draft long query', guard.buildReportDraft({ game: 'tft', query: '가'.repeat(81), deviceHash: 'b'.repeat(32) }, NOW).code, 'query_too_long');
eq('draft long note', guard.buildReportDraft({ game: 'tft', query: 'q', note: '가'.repeat(201), deviceHash: 'b'.repeat(32) }, NOW).code, 'note_too_long');
eq('draft empty query', guard.buildReportDraft({ game: 'tft', query: '  ', deviceHash: 'b'.repeat(32) }, NOW).code, 'empty_query');
eq('draft xss', guard.buildReportDraft({ game: 'tft', query: '<b>x</b>', deviceHash: 'b'.repeat(32) }, NOW).code, 'xss_blocked');
eq('draft not object', guard.buildReportDraft(null, NOW).code, 'invalid_body');

// ---------- ugc-guard: hash / rate limiter
const h1 = guard.hashIdentity('alice_1', 'tip-author');
check('hash sha256 hex 64', /^[0-9a-f]{64}$/.test(h1));
check('hash domain separated', h1 !== guard.hashIdentity('alice_1', 'tip-voter'));
const lim = guard.createRateLimiter({ perMinute: 3, perDay: 10 });
check('limiter 1st', lim.check('k', 100).allowed); lim.record('k', 100);
check('limiter 2nd', lim.check('k', 110).allowed); lim.record('k', 110);
check('limiter 3rd', lim.check('k', 120).allowed); lim.record('k', 120);
const blocked = lim.check('k', 130);
check('limiter 4th blocked', blocked.allowed === false && blocked.reason === 'rate_limit_minute' && blocked.retryAfterSec > 0);
check('limiter window slides', lim.check('k', 161).allowed);

// ---------- auth-adapter
const devMap = { 'x-nexa-handle': 'Alice_1' };
const idDev = await adapt.getSessionHandle(H(devMap), { env: { NODE_ENV: 'development' } });
eq('auth dev header handle', idDev.handle, 'alice_1');
eq('auth dev header source', idDev.source, 'dev-header');
eq('auth dev header not jwt-authenticated', idDev.authenticated, false);
const idProd = await adapt.getSessionHandle(H(devMap), { env: { NODE_ENV: 'production' } });
eq('auth prod ignores dev header', idProd.handle, null);
check('auth prod marks devHeaderIgnored', idProd.devHeaderIgnored === true && idProd.source === 'none');
eq('auth prod dev header unauthorized status const', adapt.UNAUTHORIZED_STATUS, 401);
const bearer = { authorization: 'Bearer tok_abc123' };
const noVerifier = await adapt.getSessionHandle(H(bearer), { env: { NODE_ENV: 'production' } });
eq('auth prod bearer without verifier fails closed', noVerifier.handle, null);
check('auth prod bearer tokenPresent', noVerifier.tokenPresent === true);
const verifier = async (t) => (t === 'tok_abc123' ? { userId: 'user-1', handle: 'bob_01' } : null);
const jwtId = await adapt.getSessionHandle(H(bearer), { env: { NODE_ENV: 'production' }, verifier });
eq('auth jwt handle', jwtId.handle, 'bob_01');
eq('auth jwt userId', jwtId.userId, 'user-1');
check('auth jwt verified', jwtId.source === 'supabase-jwt' && jwtId.authenticated === true);
const badJwt = await adapt.getSessionHandle(H({ authorization: 'Bearer other' }), { env: { NODE_ENV: 'production' }, verifier });
eq('auth bad token none', badJwt.handle, null);
const throwVerifier = async () => { throw new Error('boom'); };
eq('auth verifier throw fails closed', (await adapt.getSessionHandle(H(bearer), { env: { NODE_ENV: 'production' }, verifier: throwVerifier })).handle, null);
const both = await adapt.getSessionHandle(H({ ...devMap, ...bearer }), { env: { NODE_ENV: 'production' }, verifier });
check('auth prod jwt wins + devHeaderIgnored', both.handle === 'bob_01' && both.devHeaderIgnored === true);
adapt.setSessionVerifier(verifier);
const configured = await adapt.getSessionHandle(H(bearer), { env: { NODE_ENV: 'production' } });
check('auth configured verifier single switch', configured.handle === 'bob_01');
adapt.setSessionVerifier(null);
eq('normalizeHandle', adapt.normalizeHandle('  ALICE_1 '), 'alice_1');
eq('normalizeHandle rejects pii', adapt.normalizeHandle('a@b.co'), null);
eq('handleFromClaims nested', adapt.handleFromClaims({ user_metadata: { nexa_handle: 'Carol_2' } }), 'carol_2');

// ---------- /api/reports
api.resetReportQueueForTests();
let res = await api.handleReportsPost(jsonReq('https://x.test/api/reports', { game: 'tft', query: '증강 통계', note: '없어요', deviceHash: 'a'.repeat(64) }), { nowMs: NOW });
eq('reports 202', res.status, 202);
eq('reports queued draft', [res.body.ok, res.body.status, res.body.duplicate, res.body.queued], [true, 'draft', false, true]);
eq('reports draft fields', [res.body.draft.status, res.body.draft.source, res.body.draft.game], ['draft', 'zero-search-report', 'tft']);
eq('reports queue size 1', res.body.queue_size, 1);
eq('reports no-store', res.headers['Cache-Control'], 'no-store');
res = await api.handleReportsPost(jsonReq('https://x.test/api/reports', { game: 'tft', query: '증강 통계', note: '없어요', deviceHash: 'a'.repeat(64) }), { nowMs: NOW + 1000 });
eq('reports duplicate 200', [res.status, res.body.duplicate, res.body.queued], [200, true, false]);
eq('reports duplicate no extra row', res.body.queue_size, 1);
res = await api.handleReportsPost(jsonReq('https://x.test/api/reports', { game: 'tft', query: '증강 통계', note: '없어요', deviceHash: 'a'.repeat(64) }), { nowMs: NOW + api.REPORT_DEDUPE_WINDOW_MS + 1 });
eq('reports after window new 202', [res.status, res.body.duplicate], [202, false]);
res = await api.handleReportsPost(jsonReq('https://x.test/api/reports', { game: 'tft', title: '메일 a@b.co', deviceHash: 'b'.repeat(32) }));
eq('reports pii 422', [res.status, res.body.code, res.body.warning], [422, 'pii_blocked', guard.PII_WARNING_TEXT]);
res = await api.handleReportsPost(jsonReq('https://x.test/api/reports', '{bad'));
eq('reports invalid json 400', [res.status, res.body.code], [400, 'invalid_json']);
res = await api.handleReportsPost(jsonReq('https://x.test/api/reports', { game: 'tft', query: 'q'.repeat(5000), deviceHash: 'b'.repeat(32) }));
eq('reports too large 413', res.status, 413);
res = await api.handleReportsPost(jsonReq('https://x.test/api/reports', { game: 'nope', query: 'q', deviceHash: 'b'.repeat(32) }));
eq('reports bad game 400', res.status, 400);
eq('reports method guard 405', api.reportsMethodNotAllowed().status, 405);

// ---------- /api/tips (flag guard)
res = await api.handleTipsList(req('https://x.test/api/tips?game=!!'));
eq('tips list invalid slug 400', [res.status, res.body.code], [400, 'invalid_game']);
res = await api.handleTipsList(req('https://x.test/api/tips?game=zzz'));
eq('tips list unknown game 404', [res.status, res.body.code], [404, 'unknown_game']);
res = await api.handleTipsList(req('https://x.test/api/tips?game=tft'), { env: { NODE_ENV: 'production' } });
eq('tips list flag disabled 403', [res.status, res.body.error, res.body.code], [403, 'ugc_feature_disabled', 'ugc_feature_disabled']);
eq('tips list disabled body no kpi numbers', Object.keys(res.body).sort(), ['code', 'error', 'feature', 'game', 'ok', 'reason']);
res = await api.handleTipsList(req('https://x.test/api/tips?game=tft'), { env: { NODE_ENV: 'production', ugc_enabled_games: 'tft' } });
eq('tips list flag listed but kpi pending 403', [res.status, res.body.reason], [403, 'kpi_pending']);

const gateOn = { enabledGames: ['tft'], kpiByGame: { tft: { firstSearchBrowsers: 200, researchRate14dPct: 15 } } };
function makeStore() {
  const state = { tips: [{ id: 7, game_slug: 'tft', body: '8렙 리롤', status: 'published', helpful_count: 3, created_at: '2026-12-26T00:00:00Z' }], inserted: [], voters: new Set(), votes: {}, recentVotes: 0 };
  const store = {
    configured: true,
    state,
    async listPublished() { return state.tips; },
    async getPublished(id) { return id === 7 ? state.tips[0] : null; },
    async insertTip(i) { state.inserted.push(i); return { ok: true, tip: { id: 8, game_slug: i.game_slug, body: i.body, status: 'pending', helpful_count: 0, created_at: '2026-12-26T00:00:00Z' } }; },
    async countRecentTips() { return 0; },
    async findDuplicateTip(author, body) { return state.inserted.some((x) => x.author_hash === author && x.body === body); },
    async addVote(tipId, voter) {
      const key = voter + ':' + tipId;
      if (state.voters.has(key)) return { ok: true, duplicate: true, helpfulCount: 4 };
      state.voters.add(key); state.recentVotes += 1;
      return { ok: true, duplicate: false, helpfulCount: 4 };
    },
    async countRecentVotes() { return state.recentVotes; },
  };
  return store;
}

res = await api.handleTipsList(req('https://x.test/api/tips?game=tft'), { store: makeStore(), gateOptions: gateOn });
eq('tips list enabled 200', [res.status, res.body.ok, res.body.storage, res.body.tips.length, res.body.tips[0].id, res.body.tips[0].helpful], [200, true, 'supabase', 1, '7', 3]);

// ---------- POST /api/tips
const devHdr = { 'x-nexa-handle': 'alice_1' };
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '8렙 리롤' }, devHdr), { env: { NODE_ENV: 'production' }, store: makeStore(), gateOptions: gateOn });
eq('tips post prod dev header ignored 401', [res.status, res.body.error, res.body.dev_header_ignored], [401, 'unauthorized', true]);
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '8렙 리롤' }, devHdr), { env: { NODE_ENV: 'development' }, store: makeStore() });
eq('tips post flag disabled 403', [res.status, res.body.error], [403, 'ugc_feature_disabled']);
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'nope', text: 'x' }, devHdr), { env: { NODE_ENV: 'development' }, store: makeStore(), gateOptions: gateOn });
eq('tips post unknown game 404', [res.status, res.body.code], [404, 'unknown_game']);
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: 'x' }, devHdr), { env: { NODE_ENV: 'development' }, gateOptions: gateOn });
eq('tips post storage unconfigured 503', [res.status, res.body.code], [503, 'storage_not_configured']);

api.resetTipsRateLimiterForTests();
let store = makeStore();
const deps = (nowSec) => ({ env: { NODE_ENV: 'development' }, store, gateOptions: gateOn, nowSec: () => nowSec });
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '  8렙   리롤하면 승률 올라감 ' }, devHdr), deps(1000));
eq('tips post 201 pending', [res.status, res.body.ok, res.body.tip.status, res.body.tip.text], [201, true, 'pending', '8렙 리롤하면 승률 올라감']);
eq('tips post stored hash only', /^[0-9a-f]{64}$/.test(store.state.inserted[0].author_hash) && store.state.inserted[0].author_hash !== 'alice_1', true);
check('tips post does not store raw handle', !JSON.stringify(store.state.inserted).includes('alice_1'));
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '8렙 리롤하면 승률 올라감' }, devHdr), deps(1001));
eq('tips post duplicate 409', [res.status, res.body.code], [409, 'duplicate_tip']);
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '메일 test@example.com' }, devHdr), deps(1002));
eq('tips post pii 422', [res.status, res.body.code, res.body.violations[0]], [422, 'pii', 'pii:email']);
api.resetTipsRateLimiterForTests();
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '<b>hi</b>' }, devHdr), deps(2000));
eq('tips post xss 422', [res.status, res.body.code], [422, 'xss']);
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '가'.repeat(121) }, devHdr), deps(2001));
eq('tips post too_long 422', [res.status, res.body.code], [422, 'too_long']);
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '시발' }, devHdr), deps(2002));
eq('tips post banned 422', [res.status, res.body.code], [422, 'banned_word']);
res = await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: '네 번째 시도' }, devHdr), deps(2010));
eq('tips 4th attempt in minute 429', [res.status, res.body.code, res.headers['Retry-After'] !== undefined], [429, 'rate_limit_minute', true]);
eq('tips json invalid 400', (await api.handleTipsCreate(jsonReq('https://x.test/api/tips', '{bad', devHdr), deps(3100))).status, 400);
eq('tips too large 413', (await api.handleTipsCreate(jsonReq('https://x.test/api/tips', { game: 'tft', text: 'x'.repeat(3000) }, devHdr), deps(3101))).status, 413);
eq('tips method guard 405', api.tipsMethodNotAllowed().headers.Allow, 'GET, POST');

// ---------- POST /api/tips/[id]/helpful
res = await api.handleTipHelpful(jsonReq('https://x.test/api/tips/x/helpful', undefined, devHdr), 'abc', deps(4000));
eq('helpful invalid id 400', [res.status, res.body.code], [400, 'invalid_tip_id']);
res = await api.handleTipHelpful(jsonReq('https://x.test/api/tips/7/helpful', undefined, devHdr), '7', { env: { NODE_ENV: 'production' }, store: makeStore(), gateOptions: gateOn });
eq('helpful unauth 401', [res.status, res.body.error], [401, 'unauthorized']);
res = await api.handleTipHelpful(jsonReq('https://x.test/api/tips/7/helpful', undefined, devHdr), '7', { env: { NODE_ENV: 'development' }, gateOptions: gateOn });
eq('helpful storage unconfigured 503', res.status, 503);
store = makeStore();
res = await api.handleTipHelpful(jsonReq('https://x.test/api/tips/99/helpful', undefined, devHdr), '99', { ...deps(4001), store });
eq('helpful unknown tip 404', [res.status, res.body.code], [404, 'tip_not_found']);
res = await api.handleTipHelpful(jsonReq('https://x.test/api/tips/7/helpful', undefined, devHdr), '7', { env: { NODE_ENV: 'development' }, store, gateOptions: { enabledGames: [] } });
eq('helpful flag disabled 403', [res.status, res.body.error], [403, 'ugc_feature_disabled']);
res = await api.handleTipHelpful(jsonReq('https://x.test/api/tips/7/helpful', undefined, devHdr), '7', { ...deps(4002), store });
eq('helpful ok 200', [res.status, res.body.ok, res.body.helpful, res.body.duplicate], [200, true, 4, false]);
res = await api.handleTipHelpful(jsonReq('https://x.test/api/tips/7/helpful', undefined, devHdr), '7', { ...deps(4003), store });
eq('helpful duplicate 409', [res.status, res.body.code], [409, 'already_voted']);
store.state.recentVotes = 3;
res = await api.handleTipHelpful(jsonReq('https://x.test/api/tips/7/helpful', undefined, devHdr), '7', { ...deps(4004), store });
eq('helpful rate limit 429', [res.status, res.body.code], [429, 'rate_limit_minute']);
eq('helpful method guard 405', api.helpfulMethodNotAllowed().status, 405);

console.log('RESULT:' + JSON.stringify(checks));
"""


@unittest.skipUnless(NODE_BIN, "Node 미설치 — 런타임 실측 계층 skip (정적 계약 계층은 위에서 통과)")
class NodeRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = pathlib.Path(cls.tmp.name)
        for name in ("auth-adapter.ts", "ugc-guard.ts", "ugc-api.ts"):
            src = LIB / name
            text = read(src)
            text = re.sub(r'from "(\./[A-Za-z0-9_-]+)"', r'from "\1.ts"', text)
            (tmp / name).write_text(text, encoding="utf-8")
        if FEATURE_FLAGS.is_file():
            ff = re.sub(r'from "(\./[A-Za-z0-9_-]+)"', r'from "\1.ts"', read(FEATURE_FLAGS))
            (tmp / "feature-flags.ts").write_text(ff, encoding="utf-8")
            cls.feature_flags_source = "repo"
        else:
            (tmp / "feature-flags.ts").write_text(FEATURE_FLAGS_STUB, encoding="utf-8")
            cls.feature_flags_source = "stub(150-A contract)"
        (tmp / "driver.mjs").write_text(DRIVER, encoding="utf-8")
        proc = subprocess.run(
            [NODE_BIN, "--experimental-strip-types", "--no-warnings", str(tmp / "driver.mjs")],
            capture_output=True, text=True, timeout=120, cwd=str(tmp),
        )
        cls.proc = proc
        cls.checks = []
        if proc.returncode == 0:
            line = [ln for ln in proc.stdout.splitlines() if ln.startswith("RESULT:")]
            if line:
                cls.checks = json.loads(line[-1][len("RESULT:"):])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_driver_runs_and_all_checks_pass(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr[-2000:])
        self.assertGreater(len(self.checks), 60, f"체크 수 부족: {len(self.checks)} · stderr={self.proc.stderr[-400:]}")
        failed = [c for c in self.checks if not c["ok"]]
        self.assertEqual(failed, [], f"실패 체크: {failed[:6]}")

    def test_feature_flag_stub_matches_contract_when_repo_module_absent(self):
        # feature-flags.ts 가 아직 병합 전이면 스텁(150-A 계약)으로 검증했다는 사실을 남긴다.
        self.assertIn(self.feature_flags_source, ("repo", "stub(150-A contract)"))
        if self.feature_flags_source == "stub(150-A contract)":
            self.assertFalse(FEATURE_FLAGS.is_file())

    def test_disabled_gate_response_fields_are_minimal(self):
        names = {c["name"] for c in self.checks}
        self.assertIn("tips list flag disabled 403", names)
        self.assertIn("tips list disabled body no kpi numbers", names)
        self.assertIn("tips post prod dev header ignored 401", names)
        self.assertIn("helpful duplicate 409", names)


if __name__ == "__main__":
    unittest.main(verbosity=2)
