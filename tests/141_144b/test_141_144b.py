"""141~144-B 게이트 뒤 프로토타입 델타 검증 (운영 미노출).
순수 로직은 node 로 실제 실행하고, 컴포넌트는 게이트/접근성 계약을 정적 검증한다.
저장소 빌드 코드에 의존하지 않는다."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
SHELL = ROOT / "prototypes" / "nextjs-shell"
GATE = ROOT / "prototypes" / "community-gate"


def node(expr):
    out = subprocess.run(["node", "-e", expr], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_kpi_gate_closed_when_unmeasured():
    r = node(f"""
const g=require({json.dumps(str(GATE/'kpi-gate.js'))});
console.log(JSON.stringify([
 g.evaluateKpiGate(null), g.evaluateKpiGate({{}}),
 g.evaluateKpiGate({{firstSearchBrowsers:199,researchRate14dKst:0.9}}),
 g.evaluateKpiGate({{firstSearchBrowsers:500,researchRate14dKst:0.149}}),
 g.evaluateKpiGate({{firstSearchBrowsers:200,researchRate14dKst:0.15}}),
 g.openGames({{tft:{{firstSearchBrowsers:200,researchRate14dKst:0.15}},lol:null}}),
]));""")
    assert [x["open"] for x in r[:5]] == [False, False, False, False, True]
    assert r[5] == ["tft"]


def test_sheet_draft_contract():
    r = node(f"""
const s=require({json.dumps(str(GATE/'sheet-draft.js'))});
const q=s.createDraftQueue();
console.log(JSON.stringify([
 q.enqueue({{game:'silver-palace',query:'없는 임무',deviceHash:'d1'}},0),
 q.enqueue({{game:'silver-palace',query:'없는 임무',deviceHash:'d1'}},1),
 s.buildSheetDraft({{game:'lol',query:'a@b.com'}},0),
 s.buildSheetDraft({{game:'Bad Game',query:'x'}},0),
 s.buildSheetDraft({{game:'lol',query:'  '}},0),
]));""")
    assert r[0]["ok"] and r[0]["draft"]["status"] == "draft"
    assert r[0]["draft"]["source"] == "zero-search-report"
    assert r[1] == {"ok": False, "reason": "duplicate"}
    assert r[2]["reason"] == "pii" and r[3]["reason"] == "bad-game"
    assert r[4]["reason"] == "empty-query"


def _lum(hex_color):
    c = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def test_hub_accent_aa():
    text = (SHELL / "hub-theme-tokens.ts").read_text(encoding="utf-8")
    import re
    pairs = re.findall(r'"--hub-accent": "(#[0-9a-f]{6})", "--hub-accent-fg": "(#[0-9a-f]{6})"', text)
    assert len(pairs) == 3, pairs
    for bg, fg in pairs:
        ratio = (max(_lum(bg), _lum(fg)) + 0.05) / (min(_lum(bg), _lum(fg)) + 0.05)
        assert ratio >= 4.5, (bg, fg, ratio)
    for slug in ("tft", "silver-palace", "lol"):
        assert slug in text


def test_components_exist_and_gated():
    expected = {
        "HeaderSwitcher.tsx": ["aria-current", "minHeight: 44"],
        "GlobalSearchModal.tsx": ["aria-modal", "Escape", "onZeroResult"],
        "MissionSearchClient.tsx": ["onZeroResult", 'type="search"'],
        "AnalyticsOptOutToggle.tsx": ["initialOptedOut = true"],
        "ZeroReportModal.tsx": ["aria-modal", '"draft"', "PII_RE"],
        "OneLineTips.tsx": ["if (!kpiGatePassed) return null", "도움이 됐어요", "maxLength={80}"],
        "LfgBoard.tsx": ["if (!kpiGatePassed) return null", "expiresAt > now"],
        "RoutineProfile.tsx": ["if (!kpiGatePassed) return null", "slice(0, 6)"],
    }
    for name, needles in expected.items():
        text = (SHELL / "components" / name).read_text(encoding="utf-8")
        assert "운영 미노출" in text, name
        for n in needles:
            assert n in text, (name, n)


def test_og_contract():
    text = (SHELL / "lib" / "og-meta.ts").read_text(encoding="utf-8")
    assert "OG_TITLE_MAX = 60" in text and "OG_DESC_MAX = 110" in text
    assert "summary_large_image" in text and "1200" in text and "630" in text
    # 도메인 하드코딩 금지(독립 도메인 게이트 미충족)
    assert "github.io" not in text and "https://" not in text


def test_no_prod_wiring():
    # 프로토타입이 운영(site/)을 참조하거나 운영이 프로토타입을 로드하면 안 된다.
    for p in list(SHELL.rglob("*.tsx")) + list(SHELL.rglob("*.ts")):
        assert "site/extra" not in p.read_text(encoding="utf-8"), p
    site = ROOT / "site"
    if site.exists():
        for p in site.rglob("*"):
            if p.is_file() and p.suffix in (".html", ".js", ".css"):
                t = p.read_text(encoding="utf-8", errors="ignore")
                assert "OneLineTips" not in t and "LfgBoard" not in t, p
