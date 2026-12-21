#!/usr/bin/env python3
"""067-E 증강 도감·비교기 고도화+가이드/SEO 회귀 테스트 (오프라인, 소스만 검사).

- 비교 결과 공유 링크(해시 cmp-...)·복사, 시너지 조합 카드(편집 추천),
  챔피언 추천 증강 하이라이트 연결, 초보 가이드 FAQ 아코디언,
  FAQ JSON-LD 화면 문구 일치·메타 갱신.
- 수치 날조 금지: 조합/하이라이트는 lol-data 편집 점수에서만 도출되는지 재계산.
"""
import itertools
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, unquote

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


s = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
D = json.loads(re.search(r'id="lol-data"[^>]*>(.*?)</script>', s, re.S).group(1))
aug_names = {a["name"] for a in D["augments"]}

# (1) 공유 링크 해시·복사
for token in ['data-067e="share"', 'id="cmp-share-url"', 'onclick="copyCompareLink()"',
              'onclick="copyCompareSummary()"', "function comparePart()",
              "function compareShareUrl()", "function applyComparePart(val)",
              "else if (key === 'cmp') applyComparePart(val);",
              "window.copyCompareLink = copyCompareLink",
              "window.copyCompareSummary = copyCompareSummary",
              "'cmp-' + String(state.pick).toLowerCase() + ':'",
              "encodeURIComponent(n)"]:
    check(f"share {token[:40]}", token in s)
# 해시 라운드트립 시뮬레이션: 챔피언 id + 증강 3개 인코딩/복원, 전부 실존 이름
sample = ["지옥의 전도체", "보석 건틀릿", "마법 미사일"]
check("share sample augs exist", all(n in aug_names for n in sample))
part = "cmp-brand:" + "~".join(quote(n, safe="") for n in sample)
val = unquote(part.split("-", 1)[1])
cid, names = val.split(":", 1)
check("share hash roundtrip", cid == "brand" and names.split("~") == sample)
check("share sync on transitions", s.count("syncHash();") >= 8)

# (2) 시너지 조합 카드 — 데이터에서 재계산해 6장 도출 가능 + 편집 추천 표기
pairs = {}
for c in D["champs"]:
    hi = sorted(n for n, v in c["augScores"].items() if v >= 88)
    for a, b in itertools.combinations(hi, 2):
        pairs.setdefault((a, b), []).append(c["name"])
check("combo pairs derivable", len(pairs) >= 6 and max(len(v) for v in pairs.values()) >= 3)
for token in ['data-067e="synergy-combos"', 'id="combo-grid"', "function synergyCombos()",
              "function renderCombos()", "function useCombo(champId, a, b)",
              "window.useCombo = useCombo", "편집 추천 조합", "함께 추천되는 챔피언",
              "c.augScores[n] >= 88", "out.length < 6", "rows[r].mates.length < 2"]:
    check(f"combo {token[:40]}", token in s)

# (3) 챔피언 추천 증강 하이라이트 연결
for token in ['data-067e="rec-link"', 'data-067e="rec-banner"', 'id="aug-rec-banner"',
              "function gotoAugRec()", "function toggleAugHighlight()",
              "window.gotoAugRec = gotoAugRec", "window.toggleAugHighlight = toggleAugHighlight",
              "augHighlight: true", "' is-rec'", "rec-badge", "slot-best-aug",
              "추천 증강 도감에서 보기", "비교기로 돌아가기"]:
    check(f"highlight {token[:40]}", token in s)
check("highlight scores from data",
      all(isinstance(v, (int, float)) for c in D["champs"] for v in c["augScores"].values()))

# (4) 가이드 FAQ 아코디언
faq_html = re.findall(r'<details class="faq-item"><summary>(.*?)</summary><p>(.*?)</p></details>', s, re.S)
check("faq accordion count >=6", len(faq_html) >= 6)
check("faq in guide view", 'data-067e="guide-faq"' in s
      and s.index('id="view-guide"') < s.index('data-067e="guide-faq"'))

# (5) FAQ JSON-LD 화면 일치 + 메타
ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', s, re.S).group(1))
faq_ld = [g for g in ld["@graph"] if g.get("@type") == "FAQPage"]
check("faq json-ld exists", len(faq_ld) == 1)
ld_pairs = [(e["name"], e["acceptedAnswer"]["text"]) for e in faq_ld[0]["mainEntity"]]
check("faq json-ld matches screen exactly", ld_pairs == faq_html)
desc = re.search(r'<meta name="description" content="([^"]*)"', s).group(1)
og = re.search(r'<meta property="og:description" content="([^"]*)"', s).group(1)
for kw in ["공유 링크", "시너지 조합", "초보 가이드 FAQ"]:
    check(f"meta desc {kw}", kw in desc and kw in og)
check("title faq", "초보 가이드 FAQ" in re.search(r"<title>(.*?)</title>", s).group(1))

# 제약: 글자 하한·오버플로 방지·구조 균형·편집 표기
css = re.search(r"067-E.*?</style>", s, re.S).group(0)
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", css)]
check("e67 font floor 11.5", sizes and min(sizes) >= 11.5)
check("e67 overflow guards", "min-width: 0" in css and "flex-wrap: wrap" in css
      and "minmax(min(260px, 100%), 1fr)" in css)
check("div balance", len(re.findall(r"<div[\s>]", s)) == len(re.findall(r"</div>", s)))
check("details balance", len(re.findall(r"<details[\s>]", s)) == len(re.findall(r"</details>", s)))
check("editorial labels", s.count("편집 추천") >= 10 and "실경기 표본 없음" in s)
check("markers", s.count("data-067e=") >= 5)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
