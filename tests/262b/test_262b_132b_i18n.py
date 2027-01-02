"""262-B Queue1: nexa-132b.js en/zh-Hant 한국어 동적 주입 0자 + ko 무회귀 (오프라인).

node 로 lang=ko/en/zh-Hant 각각 전체 파일을 최소 DOM 스텁으로 실행해
문자열 선택 로직(tr/itemLabel/gameNames/tftShareText)을 검증하고,
정적으로는 사전·주석 밖 한글 리터럴이 데이터 매칭 키/마커/폴백으로만 남는지 본다.
"""
import json
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS_PATH = ROOT / "site/static/js/nexa-132b.js"
HANGUL = re.compile(r"[\uAC00-\uD7A3]")

NODE_SCRIPT = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const lang = process.argv[2];
function el() {
  return { style: {}, classList: { add() {}, remove() {}, toggle() {} },
    setAttribute() {}, getAttribute: () => null, appendChild() {}, remove() {},
    querySelector: () => null, querySelectorAll: () => [], addEventListener() {} };
}
global.window = global;
global.document = {
  documentElement: { lang: lang, getAttribute: () => "" },
  readyState: "complete",
  addEventListener() {},
  querySelector: () => null,
  querySelectorAll: () => [],
  createElement: () => el(),
  body: el(),
};
global.localStorage = { getItem: () => null, setItem: () => {} };
global.location = { hash: "", pathname: "/" + lang + "/", search: "", href: "", origin: "" };
global.navigator = {};
global.MutationObserver = class { observe() {} disconnect() {} };
global.Event = class { constructor(type) { this.type = type; } };
eval(src);
const I = global.__NX132B_I18N__;
const vars = { id: "x1", label: "Genshin Impact", code: "ABC", done: 1, total: 2,
  hit: 1, picked: 2, avg: "4.17", tier: "S", traits: "Trait", units: "Ahri",
  kind: "Coupon", text: "hi", path: "/en/", n: 1, state: "On", v: "10",
  name: "Mission", ver: "19.2b", top4: "58.0%" };
const rendered = {};
Object.keys(I.strings).forEach((k) => { rendered[k] = I.tr(k, vars); });
const deck = { id: "x", name: "Deck", tier: "S",
  traits_meta: [{ short_label: "Trait" }], stats: { avg: "4.17", top4: "58.0%" },
  units: [{ n: "Ahri", pos: "3-0", items: ["무한의 대검"] },
          { n: "Annie", pos: "0-3", items: [] }] };
console.log(JSON.stringify({
  lang: I.lang,
  rendered: rendered,
  keys: Object.keys(I.strings),
  itemInfinity: I.itemLabel("무한의 대검"),
  itemBf: I.itemLabel("B.F. 대검"),
  compShortBf: I.compShort("B.F. 대검"),
  gameGenshin: I.gameNames[I.lang].genshin,
  gamePokemon: I.gameNames[I.lang].pokemon,
  labelByKo: I.gameLabelByKoName("원신"),
  shareDetail: global.__NX140__.tftShareText(deck, "detail", "https://e/#deck-x"),
  shareBoard: global.__NX140__.tftShareText(deck, "board", "https://e/#deck-x"),
  shareOneline: global.__NX140__.tftShareText(deck, "oneline", "https://e/#deck-x"),
}));
"""

# ko 기존 문구 무회귀 (적발 3곳 포함)
KO_EXPECTED = {
    "reportBtn": "정보 제보",
    "reportMissingBtn": "찾는 정보 제보하기",
    "todayRoutine": "오늘의 루틴",
    "dueToday": " 오늘 마감",
    "close": "닫기",
    "copied": "복사됐어요",
    "couponCopied": "쿠폰 코드 복사됐어요",
    "deckShare": "덱 카드 공유",
    "readingProgress": "읽기 진행",
    "missionReportBtn": "이 임무 정보 제보",
    "details": "자세히",
    "collapse": "접기",
}
EN_EXPECTED = {
    "reportBtn": "Report info",
    "reportMissingBtn": "Report missing info",
    "todayRoutine": "Today's routine",
}
ZH_EXPECTED = {
    "reportBtn": "回報資訊",
    "reportMissingBtn": "回報找不到的資訊",
    "todayRoutine": "今日日常",
}


def run_lang(node, lang):
    r = subprocess.run([node, "-e", NODE_SCRIPT, str(JS_PATH), lang],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, f"lang={lang}: {r.stderr}"
    return json.loads(r.stdout)


def static_checks(js):
    assert "document.documentElement.lang" in js
    assert "adsbygoogle" not in js.lower()
    # 사전 블록(262-B i18n ~ window.__NX132B_I18N__)과 주석을 제거한 본문에서
    # 한글 리터럴은 데이터 매칭 키·구형 값 마이그레이션·마커·ko 폴백만 허용
    body = js.split("window.__NX132B_I18N__ = NX132B_I18N;", 1)[1]
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    allow = (
        "DA_", '"대검"', '"쇠사슬 조끼":"조끼"', "test(label)", "4배", "draft.kind = {",
        'btn.textContent = "덱 카드 공유"',
        'copyText(b.code, "쿠폰 코드 복사됐어요")',
        'okMsg === "쿠폰 코드 복사됐어요"',
        'genshin: "원신"', 'tft: "TFT", pokemon:', '"arc-raiders": "아크 레이더스"',
        "var s = ({",
        # 263-B 배너 패턴 번역의 ko 원본 키 (en/zh 표시는 tests/263b 런타임 검증)
        '["증바람", "ARAM"', '["패치 예정", "patch upcoming"',
        '["최신 업데이트", "latest update"', '["만료 임박", "expiring soon"',
        '["(미검증)", "(unverified)"', 'patch_upcoming: ["패치 예정"',
        'update_recent: ["최신 업데이트"', 'coupon_expiring: ["쿠폰 만료 임박"',
        'coupon_unverified: ["쿠폰 만료 임박 (미검증)"',
    )
    bad = [ln.strip() for ln in body.splitlines()
           if HANGUL.search(ln) and not any(a in ln for a in allow)]
    assert not bad, f"사전 밖 한글 리터럴 잔존: {bad[:5]}"
    # tr("key") 로 쓰는 키는 전부 사전에 있어야 함 (키 존재는 node 실행에서 대조)
    return set(re.findall(r'tr\("([A-Za-z]+)"', js))


def main():
    js = JS_PATH.read_text(encoding="utf-8")
    used_keys = static_checks(js)

    node = shutil.which("node")
    if not node:
        print("262b 132b i18n: node 없음 — 정적 검증만 통과, 실행 검증 skip")
        return
    chk = subprocess.run([node, "--check", str(JS_PATH)], capture_output=True, text=True)
    assert chk.returncode == 0, chk.stderr

    results = {lang: run_lang(node, lang) for lang in ("ko", "en", "zh-Hant")}
    for lang, r in results.items():
        assert r["lang"] == lang, r["lang"]
        assert used_keys <= set(r["keys"]), f"사전에 없는 키: {used_keys - set(r['keys'])}"

    # ko 무회귀: 기존 문구 그대로
    ko = results["ko"]["rendered"]
    for k, v in KO_EXPECTED.items():
        assert ko[k] == v, (k, ko[k])
    assert results["ko"]["itemInfinity"] == "무한의 대검"
    assert results["ko"]["compShortBf"] == "대검"
    assert results["ko"]["gameGenshin"] == "원신"
    assert "[TIERQ TFT] S티어 Deck" in results["ko"]["shareDetail"]
    assert "시너지: Trait" in results["ko"]["shareDetail"]
    assert "배치: Ahri(3-0) 무한의 대검" in results["ko"]["shareDetail"]
    assert "평균 4.17등 · TOP4 58.0%" in results["ko"]["shareDetail"]
    assert "배치(앞줄→뒷줄)" in results["ko"]["shareBoard"]

    # en/zh-Hant: 렌더된 전 문자열·아이템명·게임명·공유문에 한글 0자
    for lang, expected in (("en", EN_EXPECTED), ("zh-Hant", ZH_EXPECTED)):
        r = results[lang]
        for k, v in expected.items():
            assert r["rendered"][k] == v, (lang, k, r["rendered"][k])
        leaks = {k: v for k, v in r["rendered"].items() if HANGUL.search(v)}
        assert not leaks, f"{lang} 한글 혼입: {leaks}"
        for field in ("itemInfinity", "itemBf", "compShortBf", "gameGenshin",
                      "gamePokemon", "labelByKo", "shareDetail", "shareBoard",
                      "shareOneline"):
            assert not HANGUL.search(r[field]), (lang, field, r[field])
    assert results["en"]["itemInfinity"] == "Infinity Edge"
    assert results["en"]["gameGenshin"] == "Genshin Impact"
    assert results["zh-Hant"]["gameGenshin"] == "原神"
    assert "Traits: Trait" in results["en"]["shareDetail"]
    assert "Infinity Edge" in results["en"]["shareDetail"]

    print("262b 132b i18n ok (ko 무회귀, en/zh-Hant 한글 0자)")


if __name__ == "__main__":
    main()


def test_main():
    main()
