"""163-B 검증: 실버 보유 TOP3·부족 포지션·활력 240·?s= 복원,
TFT 증강+재료 복합 피벗·즐겨찾기 고정 바, /profile 명함 요약 복사(PII 없음).
순수 규칙은 node로 실제 실행해 확인한다(기존 페이지 데이터만 사용)."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = (ROOT / "site/static/js/nexa-132b.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/nexa-132b.css").read_text(encoding="utf-8")


def run163(expr):
    block = JS[JS.index("/* ===== 163-B"):]
    script = """
global.window = global;
global.document = { readyState: "complete",
  documentElement: { getAttribute: () => "" },
  addEventListener: () => {}, querySelector: () => null };
global.navigator = {};
""" + block + "\nconsole.log(JSON.stringify(" + expr + "));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


ROSTER = json.dumps([
    {"id": "a", "name": "가", "rarity": 5, "attr": "ignis", "role": "dealer"},
    {"id": "b", "name": "나", "rarity": 5, "attr": "ignis", "role": "breaker"},
    {"id": "c", "name": "다", "rarity": 4, "attr": "alba", "role": "support"},
    {"id": "d", "name": "라", "rarity": 4, "attr": "alba", "role": "sustain"},
    {"id": "e", "name": "마", "rarity": 4, "attr": "ignis", "role": "dealer"},
])


def test_sp_top3_missing_share_vitality():
    r = run163(f"""(() => {{
      const roster = {ROSTER};
      const guide = {{ a: {{ partners: ["나"] }} }};
      const top = __NX163__.spTopParties(roster, ["a","b","c","d","e"], guide, 3);
      return {{
        topKeys: top.map(x => x.key), topScores: top.map(x => x.score),
        missing: __NX163__.spMissingRoles(roster, ["a","e"]),
        routeSum: __NX163__.spVitalityRoute().reduce((s,x)=>s+x.cost,0),
        share: __NX163__.spDecodeShare("a,zzz,b,a", roster),
        enc: __NX163__.spEncodeShare(["a","b"]),
        partial: __NX163__.spTopParties(roster, ["a","b"], guide, 3).length,
        empty: __NX163__.spTopParties(roster, [], guide, 3).length,
      }};
    }})()""")
    # 4역할 커버+공명 쌍+파트너 쌍이 가장 높은 조합이 1위, TOP3 서로 다름
    assert r["topKeys"][0] == "a,b,c,d", r
    assert len(set(r["topKeys"])) == 3 and r["topScores"] == sorted(r["topScores"], reverse=True)
    assert r["missing"] == ["breaker", "support", "sustain"]
    assert r["routeSum"] == 240
    assert r["share"] == ["a", "b"] and r["enc"] == "a,b"
    assert r["partial"] == 1 and r["empty"] == 0


def test_tft_composite_pivot():
    r = run163("""(() => {
      const T = {
        components: [{k:"bow",n:"곡궁"},{k:"bf",n:"B.F. 대검"}],
        items: [{n:"최후의 속삭임",a:"bow",b:"bf"},{n:"죽음의 검",a:"bf",b:"bf"}],
        decks: [
          {id:"x",name:"덱X",tier:"S",stats:{avg:"4.5"},
           augs:[{n:"증강1"}],units:[{items:["최후의 속삭임"]}]},
          {id:"y",name:"덱Y",tier:"S",stats:{avg:"4.1"},
           augs:[{n:"증강2"}],units:[{items:["죽음의 검"]}]},
          {id:"z",name:"덱Z",tier:"A",stats:{avg:"4.9"},
           augs:[{n:"증강1"}],units:[{items:["죽음의 검"]}]},
        ]};
      return __NX163__.tftPivotRank(T, ["증강1"], ["곡궁"])
        .map(r => [r.deck.id, r.score, r.augHit, r.compHit]);
    })()""")
    # 증강+재료 둘 다 맞는 x(3+2=5) > 증강만 z(3), 재료만 닿는 y는 곡궁 불일치로 제외
    assert r == [["x", 5, ["증강1"], ["곡궁"]], ["z", 3, ["증강1"], []]], r


def test_wiring_and_profile_summary_no_pii():
    for needle in (
        "nexa:sp:roster:v1", "SpOwnedPartyTop3", "?s=", "3줄 요약 복사",
        "활력 240 루트", "부족 포지션", "TftAugCompPivot", "TftFavPinBar",
        "nexa:tft:deck-fav:v1", "증강 일치 +3",
    ):
        assert needle in JS, needle
    assert ".nx163-favbar{position:sticky" in CSS
    card = (ROOT / "nextjs-app/src/components/GamerCard.tsx").read_text(encoding="utf-8")
    summary = card[card.index("export function buildCardSummary"):card.index("function loadCard")]
    assert "uids" not in summary and "PII_RE" in summary
    assert "명함 요약 1클릭 복사" in card
    page = (ROOT / "nextjs-app/src/app/profile/page.tsx").read_text(encoding="utf-8")
    assert "copyCardSummary" in page and "명함 요약 1클릭 복사" in page
    assert "개인정보는" in page
    # 게이트 기본 OFF 유지(151-B 계약)
    assert "<GamerCard />" in page
