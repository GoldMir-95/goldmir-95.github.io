"""140~146-B: 공유 포맷·필터·로드맵·매치업·상성·도구 URL·OG/가이드·제보/배너·프로토타입 게이트."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def node_eval(script):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_140_144_shared_delta_markers():
    js = read("site/static/js/nexa-132b.js")
    for marker in ["TftShareFormat", "SilverTimeOfDayFilter", "SilverRoadmapChecklist",
                   "LolMatchupSwitch", "PokemonAutoCalcToggle", "ArcLoadoutInteractive",
                   "ToolShareUrl", "GuideInlineToolCard", "ReportModal", "PatchBanner",
                   "nexa:silver:roadmap:v1", "nexa:pokemon:auto-calc:v1",
                   "nexa:patch-banner:"]:
        assert marker in js, marker
    delta = js.split("140~144-B")[1]
    # 140-B 홈 배너 GET 1건만 허용, 그 외 외부 전송 없음
    assert delta.count("fetch(") == 1 and "home-alerts-banner.json" in delta
    assert "XMLHttpRequest" not in delta
    # 실버 시간대는 게임 내 제한이 아님을 명시 (날조 방지)
    assert "게임 내 시간 제한이 아니라" in js
    # ARC 스킬트리 데이터 없음 명시
    assert "스킬트리 데이터는 아직 없어" in js


def test_140_tft_share_format_and_tool_codec_and_pii():
    result = node_eval(r"""
const fs = require("fs");
const src = fs.readFileSync("site/static/js/nexa-132b.js", "utf8");
// 브라우저 전역 최소 스텁으로 순수 헬퍼만 추출 실행
global.window = global; global.document = {
  documentElement: { getAttribute: () => "" }, readyState: "complete",
  addEventListener: () => {}, querySelector: () => null, querySelectorAll: () => [],
  body: {}, createElement: () => ({ style: {}, setAttribute() {}, appendChild() {} }),
};
global.localStorage = { getItem: () => null, setItem: () => {} };
global.location = { hash: "", pathname: "/", search: "", href: "", origin: "" };
global.navigator = {};
eval(src.split("140~144-B")[1].split("ready(function")[0]
  .replace(/^.*?\(function \(\) \{/s, "").replace(/\}\)\(\);\s*$/, ""));
const deck = { id: "x", name: "테스트덱", tier: "S",
  traits_meta: [{ short_label: "전쟁기계" }],
  stats: { avg: "4.17", top4: "58.0%" },
  units: [{ n: "애쉬", pos: "3-0", items: ["무한의 대검"] },
          { n: "애니", pos: "0-3", items: [] }] };
const out = {
  oneline: __NX140__.tftShareText(deck, "oneline", "https://e/#deck-x"),
  detail: __NX140__.tftShareText(deck, "detail", "https://e/#deck-x"),
  board: __NX140__.tftShareText(deck, "board", "https://e/#deck-x"),
  codec: __NX140__.toolStateDecode(__NX140__.toolStateEncode({ a: "1", b: "한글 값", c: "" })),
  piiMail: __NX140__.hasPii("mail me at a@b.com"),
  piiPhone: __NX140__.hasPii("010-1234-5678"),
  piiClean: __NX140__.hasPii("코드 XXX 만료됐어요"),
};
console.log(JSON.stringify(out));
""")
    assert "애쉬, 애니" in result["oneline"]
    assert "평균 4.17등" in result["detail"] and "전쟁기계" in result["detail"]
    lines = result["board"].split("\n")
    assert lines[2].split(" | ")[3] == "애니"  # 0행 3열
    assert lines[5].split(" | ")[0] == "애쉬"  # 3행 0열
    assert result["codec"] == {"a": "1", "b": "한글 값"}
    assert result["piiMail"] and result["piiPhone"] and not result["piiClean"]


def test_141_tool_pages_count_and_mobile_css():
    tools = json.loads(read("data/tool-pages.json"))["tools"]
    published = [t for t in tools if t.get("status") == "published"]
    assert len(published) == 15
    css = read("site/static/css/nexa-132b.css")
    assert ".tc .tc-result{position:sticky" in css  # 모바일 결과 1화면 고정
    assert ".nx141-x4" in css


def test_142_nextjs_shell_tokens_match_css():
    css = read("site/static/css/nexa-chrome.css")
    ts = read("prototypes/nextjs-shell/theme-tokens.ts")
    pairs = re.findall(r'"(--nx-[a-z0-9-]+)":\s*"(#[0-9a-f]{6})"', ts)
    assert len(pairs) >= 20
    for name, value in pairs:
        assert f"{name}: {value}" in css, (name, value)
    layout = read("prototypes/nextjs-shell/app/layout.tsx")
    for slot in ["SiteHeader", "GameTabBar", "GamerRoutineStrip", "HubMain", "SiteFooter"]:
        assert slot in layout
    # 운영 미노출: site/ 어디에서도 프로토타입을 참조하지 않음
    for p in (ROOT / "site").rglob("*"):
        if p.is_file() and p.suffix in (".html", ".js", ".css"):
            assert "prototypes/nextjs-shell" not in p.read_text(encoding="utf-8", errors="ignore")


def test_143_og_length_guard_and_guide():
    build = read("scripts/build.py")
    assert '"OG_TITLE"' in build and '"OG_DESC"' in build
    base = read("site/templates/base.html")
    assert 'property="og:title" content="{{OG_TITLE}}"' in base
    assert 'name="twitter:description" content="{{OG_DESC}}"' in base
    js = read("site/static/js/nexa-132b.js")
    assert "IntersectionObserver" in js and "nx143-toc-on" in js


def test_145_tips_gate_dedupe_xss():
    result = node_eval(r"""
const { createTipStore } = require("./prototypes/community-gate/tips.js");
const closed = createTipStore({ kpiGatePassed: false });
const open = createTipStore({ kpiGatePassed: true });
const out = {
  closedAdd: closed.addTip("팁", "dev1"),
  closedHtml: closed.renderTipsHtml(),
  ok: open.addTip("<script>alert(1)</script>", "dev1"),
  dup: open.addTip("<script>alert(1)</script>", "dev1"),
  pii: open.addTip("연락처 010-1234-5678", "dev2"),
  long: open.addTip("x".repeat(81), "dev2"),
  help1: open.markHelpful("tip-1", "dev2"),
  helpDup: open.markHelpful("tip-1", "dev2"),
  html: open.renderTipsHtml(),
};
console.log(JSON.stringify(out));
""")
    assert result["closedAdd"] == {"ok": False, "reason": "gate-closed"}
    assert result["closedHtml"] == ""
    assert result["ok"]["ok"] and result["dup"]["reason"] == "duplicate"
    assert result["pii"]["reason"] == "pii" and result["long"]["reason"] == "too-long"
    assert result["help1"] == {"ok": True, "helpful": 1}
    assert result["helpDup"]["reason"] == "duplicate"
    assert "<script>" not in result["html"] and "&lt;script&gt;" in result["html"]


def test_146_lfg_expiry_report_block_and_profile():
    result = node_eval(r"""
const { createLfgBoard, createRoutineProfile } = require("./prototypes/community-gate/lfg.js");
const closed = createLfgBoard({ kpiGatePassed: false });
const board = createLfgBoard({ kpiGatePassed: true });
const now = 1000000;
const a = board.addPost({ game: "tft", title: "듀오 구해요", authorHash: "me", ttlMs: 60000 }, now);
const b = board.addPost({ game: "lol", title: "증바람 같이", authorHash: "me" }, now);
board.report(b.post.id, "r1"); board.report(b.post.id, "r1");
board.report(b.post.id, "r2");
const third = board.report(b.post.id, "r3");
const profile = createRoutineProfile();
profile.toggleFavorite("tft"); profile.toggleFavorite("lol"); profile.toggleFavorite("tft");
const out = {
  closedAdd: closed.addPost({ game: "tft", title: "x" }, now),
  activeNow: board.listActive(now + 1000).map(p => p.id),
  activeAfterExpiry: board.listActive(now + 61000).map(p => p.id),
  third, selfReport: board.report(a.post.id, "me"),
  routine: profile.routineOrder(),
  badSlug: profile.toggleFavorite("Bad Slug!"),
};
console.log(JSON.stringify(out));
""")
    assert result["closedAdd"]["reason"] == "gate-closed"
    assert result["activeNow"] == ["lfg-1"]  # lfg-2 는 신고 3명으로 차단
    assert result["activeAfterExpiry"] == []  # 만료 제외
    assert result["third"]["blocked"] and result["third"]["reportCount"] == 3
    assert result["selfReport"]["reason"] == "self-report"
    assert result["routine"] == ["lol"] and result["badSlug"]["ok"] is False


def test_145_146_not_exposed_in_site():
    for p in (ROOT / "site").rglob("*"):
        if p.is_file() and p.suffix in (".html", ".js", ".css"):
            text = p.read_text(encoding="utf-8", errors="ignore")
            assert "prototypes/community-gate" not in text and "createTipStore" not in text
            assert "createLfgBoard" not in text
