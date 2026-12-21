#!/usr/bin/env python3
"""067-D LoL 도감 상세 고도화 테스트 (오프라인).

- 스킬 P/Q/W/E/R: Data Dragon champion/{id}.json 로드 + 실패 폴백(이름만/오류, 날조 금지)
- 레벨 성장 스탯: 공식 성장 곡선 순수 로직을 node로 실제 실행해 검증
- 챔피언 비교 2~3명 / 즐겨찾기·최근 본 챔피언(localStorage) / 증바람·솔로 이동 버튼
- 067-D CSS 레이어 글자 하한 11.5px, 모바일 오버플로 가드
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


def extract_fn(src, name):
    # 문자열/정규식 속 중괄호('{{', /\{\{...\}\}/)에 속지 않게
    # 같은 들여쓰기의 다음 function 선언까지를 함수 본문으로 본다.
    i = src.index(f"function {name}(")
    j = src.find("\n  function ", i)
    k = src.find("\n  var RD_CMP_ROWS", i)
    ends = [x for x in (j, k) if x != -1]
    return src[i:min(ends)] if ends else src[i:]


lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
# 도감 JS 블록만 따로 본다 (lol-data JSON의 기존 값과 섞이지 않게)
block = lol[lol.index("/* ---------------- 064"):lol.index("function setTab(")]
css = lol[lol.index("067-D 도감 상세"):lol.index("</style>", lol.index("067-D 도감 상세"))]

# ---------- (1) 스킬 상세 로드 + 폴백 ----------
for marker in ("data/ko_KR/champion/' + encodeURIComponent(c.id) + '.json",
               "detailCache", "loadRosterDetail", "retryRosterSkills",
               "rosterSkillsHtml", "rosterCleanDesc",
               "/img/passive/", "/img/spell/",
               "스킬 P · Q · W · E · R",
               "스킬 설명을 불러오지 못해 이름만 표시합니다",
               "확인되지 않은 설명은 표시하지 않습니다",
               "스킬 다시 불러오기",
               "window.retryRosterSkills"):
    check(f"skills marker {marker}", marker in block)
check("skills use description not tooltip placeholders", ".tooltip" not in block)
check("skills meta from official burn fields",
      all(m in block for m in ("cooldownBurn", "costBurn", "rangeBurn", "maxrank")))
check("no hardcoded skill names in roster JS (공식값만)",
      "서리 화살" not in block and "궁사의 집중" not in block)
check("detail cache prevents refetch + race guard",
      "detailCache[c.id] !== undefined" in block and "roster.detailId !== c.id" in block)
check("lore swaps in only from official detail", "entry.lore" in block and 'id="rd-lore"' in block)

# ---------- (2) 레벨 성장 스탯 ----------
for marker in ("rosterStatAtLevel", "0.7025 + 0.0175", "setRosterLevel",
               'id="rd-level"', 'min="1" max="18"', "레벨 성장 스탯",
               "hpperlevel", "attackdamageperlevel", "armorperlevel",
               "spellblockperlevel", "hpregenperlevel", "attackspeedperlevel",
               "공격 속도 계수를 제공하지 않아", "window.setRosterLevel"):
    check(f"growth marker {marker}", marker in block)

# ---------- (3) 챔피언 비교 2~3명 ----------
for marker in ('id="roster-compare"', "renderRosterCompare", "toggleRosterCompare",
               "addRosterCompareFromSelect", "clearRosterCompare",
               "챔피언 비교", "비교는 최대 3명까지예요", "roster.compare.length >= 3",
               "is-best", "rd-cmp-table", "window.toggleRosterCompare"):
    check(f"compare marker {marker}", marker in lol)
check("compare table needs at least 2", "champs.length < 2" in block)
check("compare shares roster level", 'id="rd-cmp-level"' in block)

# ---------- (4) 즐겨찾기 / 최근 본 챔피언 ----------
for marker in ('id="roster-personal"', "nexa:lol:roster-fav:v1", "nexa:lol:roster-recent:v1",
               "toggleRosterFav", "clearRosterRecent", "pushRosterRecent",
               "★ 즐겨찾기", "최근 본 챔피언", "최근 기록 지우기",
               "window.toggleRosterFav", "aria-pressed"):
    check(f"personal marker {marker}", marker in lol)
check("fav cap 30 / recent cap 8",
      "roster.fav.length >= 30" in block and ".slice(0,8)" in block)
check("stored ids validated", "/^[A-Za-z0-9]+$/" in block)
check("recent pushed on detail open", "pushRosterRecent(id)" in block)

# ---------- (5) 증바람 · 솔로 이동 버튼 ----------
for marker in ("goRosterMayhem", "goRosterMayhemCompare", "goRosterSolo",
               "증바람 빌드·룬·카운터", "증바람 비교기에 넣기",
               "증바람 챔피언 선택 보기", "솔로 '+soloMeta.label+' 추천에서 보기",
               "솔로 전 포지션 추천 보기", "soloPosOf",
               "window.goRosterMayhem", "window.goRosterSolo"):
    check(f"nav marker {marker}", marker in block)
check("mayhem build only for prepared 24 (openModal gated by byId, 067-A 확장)",
      "if (has) openModal(id)" in block)
# 067 통합: 솔로 전 포지션(067-C) — 포함된 포지션으로 이동해 검색 프리셋
check("solo search preset only when in a solo position list",
      "state.soloQ = (meta && c) ? c.name : ''" in block
      and "state.soloPos = meta ? meta.key : 'top'" in block
      and "renderSolo()" in block)
check("honest notes for missing build/solo entry",
      "빌드·룬·카운터 상세는 준비된 24챔피언만 있어요" in block
      and "솔로 전 포지션 추천(탑 실측·그 외 편집 티어)에 이 챔피언은 없어요" in block)

# ---------- 기존 도감 회귀 + CSS ----------
for marker in ('id="tab-roster"', 'id="view-roster"', 'id="roster-grid"',
               "data/ko_KR/champion.json", "loadRoster", "openRosterDetail"):
    check(f"roster regression {marker}", marker in lol)
check("067-D CSS font floor 11.5px",
      all(float(x) >= 11.5 for x in re.findall(r"font-size:\s*([\d.]+)px", css)))
check("067-D CSS overflow guards",
      "overflow-x:auto" in css and "min-width:0" in css and "overflow-wrap:anywhere" in css)
check("067-D touch targets 44px", css.count("min-height:44px") >= 5)

# ---------- node 순수 로직 ----------
node = shutil.which("node")
if node:
    js = f"""
var D = {{ version: '16.24.1' }};
function esc(s){{return String(s==null?'':s).replace(/[&<>"']/g,function(c){{return {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c];}});}}
var roster = {{ level: 18, detailCache: {{}} }};
var __fallback = {{ passive: {{name:'P이름', img:'p.png'}},
  spells: [{{key:'Q',name:'Q이름',img:'q.png'}},{{key:'W',name:'W이름',img:'w.png'}},
           {{key:'E',name:'E이름',img:'e.png'}},{{key:'R',name:'R이름',img:'r.png'}}] }};
function byId(id){{ return id === 'Ashe' ? __fallback : null; }}
{extract_fn(block, 'rosterVer')}
{extract_fn(block, 'rosterStatAtLevel')}
{extract_fn(block, 'rosterFmt')}
{extract_fn(block, 'rosterAsBonusPct')}
{extract_fn(block, 'rosterAsAtLevel')}
{extract_fn(block, 'rosterCleanDesc')}
{extract_fn(block, 'rosterSkillRow')}
{extract_fn(block, 'rosterSkillsHtml')}
{extract_fn(block, 'rosterCompareValue')}
const out = {{}};
out.lv1 = rosterStatAtLevel(600, 100, 1);
out.lv2 = rosterStatAtLevel(600, 100, 2);
out.lv18 = rosterStatAtLevel(600, 100, 18);
out.lvClamp = rosterStatAtLevel(600, 100, 99);
out.nullBase = rosterStatAtLevel(null, 100, 18);
out.asBonus18 = rosterAsBonusPct({{attackspeedperlevel: 2.5}}, 18);
out.as18 = rosterAsAtLevel({{attackspeed: 0.658, attackspeedperlevel: 2.5}}, 18);
out.fmt = [rosterFmt(1234.0,0), rosterFmt(1.50,2), rosterFmt(null,0)];
out.clean = rosterCleanDesc('<magicDamage>마법 피해</magicDamage>를 {{{{ e1 }}}} 입힙니다.<br>다음 줄');
roster.detailCache = {{ Ashe: 'error', Aatrox: 'error' }};
out.fallback = rosterSkillsHtml({{id:'Ashe'}});
out.noFallback = rosterSkillsHtml({{id:'Aatrox'}});
roster.detailCache = {{ Ashe: {{ passive: {{name:'P', description:'패시브 설명', image:{{full:'Ashe_P.png'}}}},
  spells: [{{name:'Q스킬', description:'Q 설명', cooldownBurn:'4', costBurn:'50', costType:'마나',
             rangeBurn:'600', maxrank:5, image:{{full:'AsheQ.png'}}}}] }} }};
out.loaded = rosterSkillsHtml({{id:'Ashe', partype:'마나'}});
roster.detailCache = {{}};
out.loading = rosterSkillsHtml({{id:'Ashe'}});
out.cmpHp = rosterCompareValue({{stats:{{hp:600,hpperlevel:100}},info:{{}}}}, {{key:'hp',per:'hpperlevel'}});
out.cmpInfo = rosterCompareValue({{stats:{{}},info:{{attack:7}}}}, {{info:'attack'}});
console.log(JSON.stringify(out));
"""
    r = subprocess.run([node, "-e", js], capture_output=True, text=True)
    check("node harness runs", r.returncode == 0)
    if r.returncode != 0:
        print(r.stderr[:2000], file=sys.stderr)
    else:
        o = json.loads(r.stdout)
        check("growth lv1 = base", o["lv1"] == 600)
        check("growth lv2 = base + g*0.72", abs(o["lv2"] - 672) < 1e-9)
        check("growth lv18 = base + 17g", o["lv18"] == 2300)
        check("growth level clamped to 18", o["lvClamp"] == 2300)
        check("growth null base stays null", o["nullBase"] is None)
        check("AS bonus lv18 = 17 * perlevel%", abs(o["asBonus18"] - 42.5) < 1e-9)
        check("AS approx lv18", abs(o["as18"] - 0.658 * 1.425) < 1e-9)
        check("fmt trims zeros / null dash", o["fmt"] == ["1234", "1.5", "-"])
        check("cleanDesc strips tags and placeholders",
              o["clean"] == "마법 피해를 입힙니다. 다음 줄")
        check("fallback shows names only + retry",
              "이름만 표시합니다" in o["fallback"] and "Q이름" in o["fallback"]
              and "retryRosterSkills" in o["fallback"] and "sk-desc" not in o["fallback"])
        check("no-fallback error invents nothing",
              "확인되지 않은 설명은 표시하지 않습니다" in o["noFallback"]
              and "rd-skill" not in o["noFallback"])
        check("loaded skills render P/Q + official meta",
              "패시브 설명" in o["loaded"] and "Q 설명" in o["loaded"]
              and "재사용 대기시간 4초" in o["loaded"] and "소모 50 마나" in o["loaded"]
              and "/img/passive/Ashe_P.png" in o["loaded"] and "/img/spell/AsheQ.png" in o["loaded"])
        check("loading state shown before fetch resolves", "불러오는 중" in o["loading"])
        check("compare value uses growth at shared level", o["cmpHp"] == 2300 and o["cmpInfo"] == 7)
else:
    print("SKIP node not found")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
