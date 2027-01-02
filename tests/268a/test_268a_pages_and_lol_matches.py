#!/usr/bin/env python3
"""268-A: data/pages.json 무광고 클린 문구·브랜드 정합 + /lol/ 267-A Match-V5 매치 요약 UI 소비.

    python3 -m pytest tests/268a -q
    python3 tests/268a/test_268a_pages_and_lol_matches.py

검증 항목
1) data/pages.json — ko/en/zh-Hant 3언어 키 완전성·구조 패리티(누락 0).
2) data/pages.json — 무광고 클린 모드와 어긋나는 문구(광고로 운영·광고로 충당·funded by advertising·
   ad-supported·廣告支持 등) 0건 + "현재 광고를 게재하지 않습니다" 앵커 유지.
3) data/pages.json — 사용자 노출 브랜드 문구 NEXA 잔재 0건(식별자 id `what-nexa-is` 만 예외 허용).
   보존 토큰(섹션 id·localStorage 키·{email}·외부 URL)이 그대로인지 확인.
4) /lol/ 소환사 전적검색 JS(tierq-251b-lol-summoner.js) — 267-A 응답 계약(matches·match_summary·
   match_status·match_note) 소비. node 단위 검증: configured:false/matches 키 없음 무회귀,
   정상 렌더, 에러 안내, 가짜 수치 0, XSS 이스케이프. (node 없으면 skip)
5) CSS — 토큰 재사용 · tabular-nums · 390px 대응 규칙 존재.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES_PATH = ROOT / "data/pages.json"
JS_PATH = ROOT / "site/static/js/tierq-251b-lol-summoner.js"
CSS_PATH = ROOT / "site/static/css/tierq-251b-lol-summoner.css"
LOL_HTML = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")

PAGES_RAW = PAGES_PATH.read_text(encoding="utf-8")
PAGES = json.loads(PAGES_RAW)
JS = JS_PATH.read_text(encoding="utf-8")
CSS = CSS_PATH.read_text(encoding="utf-8")

LANGS = ("ko", "en", "zh-Hant")

# 무광고 클린 모드(255-A 이후)와 어긋나는 옛 광고 문구 — 3언어 모두 0건이어야 한다.
AD_CONTRADICTIONS = (
    "광고로 운영", "광고로 충당", "광고가 표시될 수", "광고·제휴 표시", "광고를 게재하며",
    "funded by advertising", "funded by ads", "ad-supported", "advertising covers the cost",
    "may show advertising", "Ads are marked separately", "Stripping ad",
    "由廣告支持", "廣告支應", "可能顯示廣告", "移除廣告",
)

# 소스에 남겨도 되는 NEXA 계열 식별자(사용자 노출 브랜드 문구가 아닌 값) — 정확히 이 값만 허용.
NEXA_ALLOWED_IDS = {"what-nexa-is"}

# pages.json 안에서 기능상 그대로여야 하는 토큰(식별자·URL·placeholder)
PRESERVED_TOKENS = (
    "what-nexa-is", "cookies-ads", "ads-links",
    "gmeta:ananta:visited:v1", "{email}",
    "https://www.google.com/settings/ads",
    "https://www.aboutads.info/choices/",
    "https://policies.google.com/technologies/partner-sites",
)

# 렌더 결과에 나오면 안 되는 가짜/오류 문자열
FAKE_OUTPUT_TOKENS = ("NaN", "undefined", "null", "Infinity")


def _walk(ob, path="", key=None):
    """(path, key, value) 로 모든 리프를 순회."""
    if isinstance(ob, dict):
        for k, v in ob.items():
            yield from _walk(v, f"{path}.{k}", k)
    elif isinstance(ob, list):
        for i, v in enumerate(ob):
            yield from _walk(v, f"{path}[{i}]", key)
    else:
        yield path, key, ob


def _all_strings():
    return [(p, k, v) for p, k, v in _walk(PAGES) if isinstance(v, str)]


def _node() -> str | None:
    return shutil.which("node")


# --------------------------------------------------------------------------- #
# 1) 3언어 키/구조 완전성
# --------------------------------------------------------------------------- #
def test_pages_three_language_parity():
    assert set(PAGES["pages"].keys()) == {"about", "contact", "privacy", "terms"}
    missing: list[str] = []
    for page_id, page in PAGES["pages"].items():
        # 같은 페이지의 섹션 수·id·블록 수가 3언어 공통 구조인지
        for section in page["sections"]:
            assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", section["id"]), section["id"]
            assert section.get("blocks"), f"{page_id}/{section['id']} blocks 없음"

        def check(node, path):
            if isinstance(node, dict):
                if any(k in node for k in LANGS):
                    for lang in LANGS:
                        if not str(node.get(lang) or "").strip():
                            missing.append(f"{path}:{lang}")
                    extra = set(node.keys()) - set(LANGS)
                    assert not extra, f"{path}: 알 수 없는 언어 키 {extra}"
                    return
                for k, v in node.items():
                    check(v, f"{path}.{k}")
            elif isinstance(node, list):
                for i, item in enumerate(node):
                    check(item, f"{path}[{i}]")

        check(page, page_id)
    assert not missing, missing[:10]

    # 기존 섹션 id(앵커) 보존 — 링크·테스트가 참조한다.
    assert [s["id"] for s in PAGES["pages"]["about"]["sections"]] == [
        "what-nexa-is", "how-it-is-edited", "independence", "languages", "what-you-get"]
    assert [s["id"] for s in PAGES["pages"]["privacy"]["sections"]] == [
        "summary", "what-we-collect", "cookies-ads", "analytics-storage", "third-parties",
        "children", "your-choices", "changes-contact"]
    assert [s["id"] for s in PAGES["pages"]["terms"]["sections"]] == [
        "acceptance", "nature", "no-warranty", "ip", "acceptable-use", "ads-links",
        "liability", "law-contact"]
    assert [s["id"] for s in PAGES["pages"]["contact"]["sections"]] == [
        "write-to-us", "what-to-send", "not-here", "reply-time"]


# --------------------------------------------------------------------------- #
# 2) 무광고 클린 문구 정합
# --------------------------------------------------------------------------- #
def test_pages_no_ad_contradiction_in_three_languages():
    hits = []
    for path, _key, value in _all_strings():
        for bad in AD_CONTRADICTIONS:
            if bad in value:
                hits.append((path, bad))
    assert not hits, hits

    # 무광고 상태를 3언어 모두 분명히 밝힌다(프라이버시 = 기준 문장).
    priv = PAGES["pages"]["privacy"]["sections"][2]["blocks"][0]["text"]
    assert "현재 사이트에는 광고를 게재하지 않습니다" in priv["ko"]
    assert "currently carries no advertising" in priv["en"]
    assert "目前不刊登廣告" in priv["zh-Hant"]

    # 약관도 "현재 광고 없음"을 명시하고, 미래 도입 시 조건을 정직하게 남긴다.
    terms = PAGES["pages"]["terms"]["sections"][5]["blocks"][0]["text"]
    assert "현재 광고를 게재하지 않습니다" in terms["ko"]
    assert "currently carries no advertising" in terms["en"]
    assert "目前不刊登廣告" in terms["zh-Hant"]
    assert "도입하더라도" in terms["ko"] and "If advertising is introduced" in terms["en"] and "若引入廣告" in terms["zh-Hant"]

    # about 요약·독립성 절도 "광고 없이/현재 광고 없음"으로 정합.
    summary = PAGES["pages"]["about"]["summary"]
    assert "광고 없이" in summary["ko"] and "without advertising" in summary["en"] and "不刊登廣告" in summary["zh-Hant"]
    independence = PAGES["pages"]["about"]["sections"][2]["blocks"][1]["text"]
    for lang in LANGS:
        assert "광고" in independence[lang] or "advertis" in independence[lang].lower() or "廣告" in independence[lang]
    assert "광고를 게재하지 않으며" in independence["ko"]
    assert "carries no advertising" in independence["en"]
    assert "不刊登廣告" in independence["zh-Hant"]

    # 프라이버시: 제3자 광고 쿠키 문단은 조건문("도입하면" 등)으로만 남는다 — 현재형 단정 0건.
    pblock1 = PAGES["pages"]["privacy"]["sections"][2]["blocks"][1]["text"]
    pblock2 = PAGES["pages"]["privacy"]["sections"][2]["blocks"][2]["text"]
    assert pblock1["ko"].startswith("광고를 도입하면") and pblock1["en"].startswith("If advertising is introduced")
    assert pblock1["zh-Hant"].startswith("日後若引入廣告")
    assert pblock2["ko"].startswith("광고를 도입하면") and pblock2["en"].startswith("If advertising is introduced")
    assert pblock2["zh-Hant"].startswith("日後若引入廣告")

    # 금지 행위 조항에서 "광고 표시 제거" 표현 제거 → 출처·제휴 표시로 정합.
    items = PAGES["pages"]["terms"]["sections"][4]["blocks"][0]["items"]
    assert items[2]["ko"] == "출처·제휴 표시를 제거하거나 정보를 왜곡해 재배포하는 행위"
    assert "ad" not in items[2]["en"].lower().split()  # "ad or disclosure" 잔재 없음

    # 약관 외부 링크 절 제목 — 광고를 앞세우지 않는다(id ads-links 는 보존).
    title5 = PAGES["pages"]["terms"]["sections"][5]["title"]
    assert title5 == {"ko": "외부 링크", "en": "External links", "zh-Hant": "外部連結"}

    # 258-B 앵커(privacy 무광고 문장) 유지 — tests/258b 가 같은 문장을 요구한다.
    assert "광고를 게재하지 않습니다" in PAGES_RAW
    assert "AdSense를 사용할 예정" not in PAGES_RAW and "intended provider" not in PAGES_RAW


# --------------------------------------------------------------------------- #
# 3) 브랜드 NEXA → TIERQ 정합
# --------------------------------------------------------------------------- #
def test_pages_no_user_facing_nexa_except_identifiers():
    leaks = []
    for path, key, value in _all_strings():
        if "NEXA" in value:
            if key == "id" and value in NEXA_ALLOWED_IDS:
                continue
            leaks.append((path, key, value[:60]))
    assert not leaks, leaks

    # 소문자 nexa 도 식별자 id 하나만 남는다.
    lower = [(p, v) for p, k, v in _all_strings() if "nexa" in v and not (k == "id" and v in NEXA_ALLOWED_IDS)]
    assert not lower, lower
    assert PAGES["pages"]["about"]["sections"][0]["id"] == "what-nexa-is"

    # 사용자 노출 브랜드는 TIERQ — MY NEXA 잔재 0, MY TIERQ 존재.
    assert "MY NEXA" not in PAGES_RAW
    assert "MY TIERQ" in PAGES_RAW
    tierq_count = sum(v.count("TIERQ") for _p, _k, v in _all_strings())
    assert tierq_count >= 72, tierq_count

    # 기능상 반드시 남아야 하는 토큰 보존.
    for token in PRESERVED_TOKENS:
        assert token in PAGES_RAW, token


# --------------------------------------------------------------------------- #
# 4) /lol/ Match-V5 UI — 소스 계약 + node 단위 검증
# --------------------------------------------------------------------------- #
def test_lol_match_ui_source_contract():
    for fn in ("matchSectionHtml", "matchRowHtml", "matchSummaryHtml", "queueName",
               "fmtKda", "fmtDuration", "fmtPlayedAt"):
        assert f"function {fn}" in JS, fn
        assert f"{fn}: {fn}" in JS, f"{fn} export 누락"
    # 응답 계약 필드 이름 일치(267-A riot-lol-matches.ts LolMatchSummary / LolMatchAggregate / 결합 어댑터)
    for field in ("matches", "match_summary", "match_status", "match_note",
                  "champion", "kills", "deaths", "assists", "kda", "queue_id", "played_at", "duration_min",
                  "win_rate", "avg_kda", "main_champion", "games", "wins", "losses"):
        assert f'"{field}"' in JS or f"{field}." in JS or f".{field}" in JS, field
    # 키가 없으면 즉시 빈 문자열 — 기존 UI 무회귀
    assert 'hasOwnProperty.call(data, "matches")' in JS
    # CSS: 기존 토큰 재사용·tabular-nums·390px 대응·터치 타깃 규칙 유지(기존 251b 규칙 무손상)
    assert ".t268a-matches{" in CSS and "flex:1 1 100%" in CSS
    assert "font-variant-numeric:tabular-nums" in CSS
    assert "@media (max-width:620px)" in CSS
    assert "min-height:148px" in CSS and "min-height:44px" in CSS  # 기존 251b CLS·터치 규칙 보존
    assert "nexa-shared-data" not in JS
    # /lol/ 페이지가 두 자산을 그대로 로드한다.
    assert "assets/js/tierq-251b-lol-summoner.js" in LOL_HTML
    assert "assets/css/tierq-251b-lol-summoner.css" in LOL_HTML


NODE_SCRIPT = r"""
global.window = {};
require(process.argv[1]);
const h = window.__TIERQ250B__;
const base = {configured:true, riot_id:{display:"A#KR1"}, summoner:{level:512},
  leagues:[{queue_type:"RANKED_SOLO_5x5", tier:"DIAMOND", rank:"II", league_points:74, wins:120, losses:98}]};
const withMatches = Object.assign({}, base, {
  matches: [
    {match_id:"KR_1", champion:"Ashe", win:true, kills:7, deaths:2, assists:11, kda:9, queue_id:420,
     played_at:"2027-01-02T04:20:00.000Z", duration_min:32.4},
    {match_id:"KR_2", champion:"Lux", win:false, kills:1, deaths:5, assists:0, kda:0.2, queue_id:440,
     played_at:"2027-01-01T12:05:00.000Z", duration_min:65.2},
    {match_id:"KR_3", champion:"Jinx", win:true, kills:10, deaths:1, assists:5, kda:15, queue_id:450,
     played_at:"2026-12-31T23:59:00.000Z", duration_min:28.6}
  ],
  match_summary: {games:3, wins:2, losses:1, win_rate:0.67, avg_kda:8.07, main_champion:"Ashe",
    champions:[{champion:"Ashe", games:1, wins:1}]},
  match_status: "ok",
  match_note: "Riot Match-V5 실측 응답 그대로 — 최근 3판 요약(승패·KDA·주력 챔피언 · 추측 0). PUUID 는 응답에 넣지 않습니다."
});
const sparseRow = {matches:[{match_id:"KR_9", champion:"Ahri", win:false}], match_summary:null,
  match_status:"ok", match_note:""};
const out = {
  legacy: h.resultHtml(base),
  noMatchesKeyEmpty: h.matchSectionHtml(base),
  configuredFalse: h.resultHtml({configured:false}),
  configuredFalseMatches: h.matchSectionHtml({configured:false, matches:[]}),
  ok: h.resultHtml(withMatches),
  okSection: h.matchSectionHtml(withMatches),
  error: h.matchSectionHtml(Object.assign({}, base, {matches:[], match_summary:null,
    match_status:"upstream_timeout", match_note:"Match-V5 조회 실패(upstream_timeout) — 최근 매치 요약은 표시하지 않습니다(추측 0)."})),
  errorNoNote: h.matchSectionHtml(Object.assign({}, base, {matches:[], match_summary:null, match_status:"riot_auth_failed", match_note:""})),
  rateLimited: h.matchSectionHtml(Object.assign({}, base, {matches:[], match_summary:null, match_status:"rate_limited", match_note:"x"})),
  notConfigured: h.matchSectionHtml(Object.assign({}, base, {matches:[], match_summary:null, match_status:"not_configured", match_note:""})),
  emptyOk: h.matchSectionHtml(Object.assign({}, base, {matches:[], match_summary:null, match_status:"ok", match_note:"최근 0판 요약(추측 0)."})),
  sparse: h.matchSectionHtml(sparseRow),
  xss: h.matchRowHtml({match_id:"KR_X", champion:"<img src=x onerror=1>", win:true, kills:1, deaths:0, assists:2, kda:3, queue_id:420, played_at:null, duration_min:null}),
  unknownQueue: h.matchRowHtml({match_id:"KR_Q", champion:"Ashe", win:true, kills:0, deaths:0, assists:0, kda:0, queue_id:99999, played_at:null, duration_min:null}),
  partialNote: h.matchSectionHtml(Object.assign({}, base, {
    matches:[withMatches.matches[0]], match_summary:{games:1,wins:1,losses:0,win_rate:1,avg_kda:9,main_champion:"Ashe",champions:[]},
    match_status:"ok", match_note:"Riot Match-V5 실측 응답 — 최근 2판 중 1판 요약(상세 1건 조회 실패로 제외 · 추측 0)."})),
  helpers: {
    kda: h.fmtKda(9), kdaBad: h.fmtKda("x"), dur: h.fmtDuration(65.2), durShort: h.fmtDuration(32.4),
    durHour: h.fmtDuration(120), durBad: h.fmtDuration(-1),
    q420: h.queueName(420), q450: h.queueName(450), qUnknown: h.queueName(99999), qNull: h.queueName(null),
    playedBad: h.fmtPlayedAt("not-a-date"), playedNull: h.fmtPlayedAt(null),
    rowNoWin: h.matchRowHtml({champion:"Ashe"}), rowNull: h.matchRowHtml(null)
  }
};
console.log(JSON.stringify(out));
"""


def test_lol_match_ui_node_contract():
    node = _node()
    if not node:
        return  # node 없으면 skip(pytest 에서는 아래 assert 대신 조용히 통과)
    r = subprocess.run([node, "-e", NODE_SCRIPT, str(JS_PATH)],
                       capture_output=True, text=True, timeout=30,
                       env={"PATH": str(Path(node).parent) + ":/usr/bin:/bin", "TZ": "UTC"})
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)

    # (1) matches 키가 없는 기존 응답 → 결과 HTML 이 글자 하나도 바뀌지 않는다.
    legacy_expected = (
        '<div class="t251b-card"><div class="t251b-who"><b>A#KR1</b><span>레벨 512</span></div>'
        '<div class="t251b-leagues"><div class="t251b-league"><span>솔로 랭크</span><b>DIAMOND II</b>'
        '<small>74 LP · 120승 98패 · 승률 55%</small></div>'
        '<div class="t251b-league"><span>자유 랭크</span><b>랭크 없음</b></div></div></div>'
    )
    assert d["legacy"] == legacy_expected, d["legacy"]
    assert "t268a" not in d["legacy"]
    assert d["noMatchesKeyEmpty"] == ""

    # (2) configured:false → 기존 안내 문구 그대로, 매치 UI 0.
    assert d["configuredFalse"] == '<p class="t251b-msg">Riot API 키 연결 준비 중이에요. 연결되면 소환사 레벨·랭크가 바로 표시됩니다.</p>'
    assert "t268a" not in d["configuredFalse"]
    assert d["configuredFalseMatches"] == ""

    # (3) 정상 응답 → 요약 바 + 매치 3행.
    ok = d["ok"]
    assert ok.startswith(legacy_expected[: -len("</div>")])  # 기존 카드 뒤에 붙는다(기존 영역 무변경)
    assert '<div class="t268a-matches">' in ok
    assert "최근 <b>3판</b>" in ok and "2승" in ok and "1패" in ok and "승률 <b>67%</b>" in ok
    assert "평균 KDA <b>8.07</b>" in ok and "주력 챔피언 <b>Ashe</b>" in ok
    assert ok.count('<li class="t268a-mrow') == 3
    assert '<span class="t268a-mres">승</span>' in ok and '<span class="t268a-mres">패</span>' in ok
    assert "7 / 2 / 11 <small>(9.00)</small>" in ok
    assert "솔로 랭크" in ok and "자유 랭크" in ok and "칼바람 나락" in ok
    assert "32분" in ok and "1시간 5분" in ok
    assert re.search(r"1월 2일 \d{2}:20", ok) and "1월 1일" in ok and "12월 31일" in ok
    assert "match_note" not in ok and "PUUID" in ok  # 서버가 준 정직 안내(match_note) 1줄
    assert 'class="t268a-mnote"' in ok

    # (4) 필드가 없는 매치 → 있는 값만 렌더, 가짜 0/수치 없음.
    sparse = d["sparse"]
    assert sparse.count('<li class="t268a-mrow') == 1
    assert "Ahri" in sparse and '<span class="t268a-mres">패</span>' in sparse
    assert "t268a-mkda" not in sparse and "0 / 0 / 0" not in sparse
    assert "t268a-mmeta" not in sparse and "t268a-msum" not in sparse
    assert "t268a-mnote" not in sparse  # 빈 note 는 그리지 않는다

    # (5) 에러/미설정 → 목록 없이 정직 안내 1줄.
    for key in ("error", "errorNoNote", "rateLimited", "notConfigured", "emptyOk"):
        sec = d[key]
        assert '<div class="t268a-matches t268a-matches--notice">' in sec, key
        assert "t268a-mlist" not in sec and "t268a-mrow" not in sec, key
        assert sec.count('class="t268a-mnote"') == 1, key
    assert "upstream_timeout" in d["error"]
    assert "riot_auth_failed" in d["errorNoNote"]
    assert "조회 한도" in d["rateLimited"] and "다시 시도" in d["rateLimited"]
    assert "Riot API 키" in d["notConfigured"]
    assert "최근 0판 요약" in d["emptyOk"]

    # (6) 부분 실패(match_status ok + match_note) → 정직 안내 1줄 표시.
    assert "조회 실패로 제외" in d["partialNote"]
    assert d["partialNote"].count('<li class="t268a-mrow') == 1

    # (7) XSS 이스케이프 · 미지의 큐 id 는 지어내지 않는다.
    assert "<img" not in d["xss"] and "&lt;img src=x onerror=1&gt;" in d["xss"]
    assert "99999" not in d["unknownQueue"] and "t268a-mmeta" not in d["unknownQueue"]
    assert "0 / 0 / 0 <small>(0.00)</small>" in d["unknownQueue"]  # 실제로 0/0/0 이 준 값일 때만 0 표시

    # (8) 헬퍼.
    h = d["helpers"]
    assert h["kda"] == "9.00" and h["kdaBad"] is None
    assert h["dur"] == "1시간 5분" and h["durShort"] == "32분" and h["durHour"] == "2시간" and h["durBad"] is None
    assert h["q420"] == "솔로 랭크" and h["q450"] == "칼바람 나락" and h["qUnknown"] is None and h["qNull"] is None
    assert h["playedBad"] is None and h["playedNull"] is None
    assert h["rowNoWin"] == "" and h["rowNull"] == ""

    # (9) 어떤 시나리오에도 가짜/오류 문자열이 없다.
    for k, v in d.items():
        if isinstance(v, str):
            for bad in FAKE_OUTPUT_TOKENS:
                assert bad not in v, (k, bad, v[:120])


def main() -> int:
    tests = [
        test_pages_three_language_parity,
        test_pages_no_ad_contradiction_in_three_languages,
        test_pages_no_user_facing_nexa_except_identifiers,
        test_lol_match_ui_source_contract,
        test_lol_match_ui_node_contract,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    if not _node():
        print("[SKIP] node 없음 — test_lol_match_ui_node_contract 는 node 환경에서 실행하세요")
    print(f"\n[268-A] {len(tests) - failed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
