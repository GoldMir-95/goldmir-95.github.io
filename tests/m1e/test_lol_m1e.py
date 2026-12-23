import pathlib, re, sys, json, collections
root = pathlib.Path(__file__).resolve().parents[2]
s = (root / "site/extra/lol/index.html").read_text()
fails = []
def ck(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

# 17 비교기: 미확인 없음, 포지션 구분은 솔로 탭 전용(증바람 해시에 pos 없음), 전 챔피언 담기
ck("미확인 표기 없음", "미확인" not in s)
ck("증바람 pos 딥링크 무시 유지", "옛 증바람 pos- 딥링크는 라인 구분이 없어 무시" in s)
ck("전 챔피언 비교기 담기 버튼", 'data-b074-cmp' in s and "pickAnyChamp" in s)
ck("순위·점수차 표시", "best-ranklist" in s and "res.ranked" in s)
ck("비상세 챔피언 점수 날조 없음", "챔피언별 편집 점수가 없어 순위를 매기지 않습니다" in s)

# 18 빌드 탐색
ck("비교 결과에서 추천 빌드 열기", 'id="cmp-build-btn"' in s and "openPickBuild" in s)
ck("빌드 방향에서 해당 빌드 상세", "{ build: " in s and "sec: " in s and "d068-build-btn" in s)

# 19 공유: 쿼리 제거, 챔피언+증강만, Web Share + 폴백, no-basis 요약 가능
ck("공유 URL 쿼리 제거", "split('#')[0].split('?')[0]" in s)
ck("공유 해시는 챔피언+증강 3개만", "'cmp-' + String(state.pick).toLowerCase()" in s)
ck("Web Share + 복사 폴백", "navigator.share" in s and "shareCompare" in s)
ck("no-basis도 champ 포함(요약 크래시 방지)", "state: 'no-basis', champ: info" in s)

# 20 데이터 최신성·브랜드
vers = collections.Counter(re.findall(r"ddragon\.leagueoflegends\.com/cdn/([\d.]+)/", s))
ck("Data Dragon 단일 버전 16.24.1", set(vers) == {"16.24.1"})
ck("최신 확인일 표기", "16.24.1(2026-12-23 최신 버전 확인)" in s)
front = [l for l in s.splitlines() if ("증바GG" in l or "ARAM Mayhem" in l)
         and not any(k in l for k in ("gd-src", "foot-note", "lol-data"))]
ck("경쟁 브랜드 전면 표기 없음(작은 출처만)", not front)
ck("참고 티어 용어", "참고 티어순" in s)
d = json.loads(re.search(r'<script id="lol-data"[^>]*>(.*?)</script>', s, re.S).group(1))
ck("상세 24명·증강 83종 유지", len(d["champs"]) == 24 and len(d["augments"]) == 83)
id2name, conflicts = {}, []
def walk(o):
    if isinstance(o, dict):
        m = re.search(r"/img/item/(\d+)\.png", o.get("img") or "")
        if m and o.get("name"):
            if id2name.setdefault(m.group(1), o["name"]) != o["name"]:
                conflicts.append(m.group(1))
        for v in o.values(): walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
walk(d)
ck("아이템 id-이름 정합(70종)", len(id2name) == 70 and not conflicts)
aug = {a["name"] for a in d["augments"]}
ck("증강 점수·1순위 증강 실재", all(k in aug and c["bestAug"] in aug
   for c in d["champs"] for k in c["augScores"]))
ck("Riot 비공식 고지 유지", "Riot Games와 무관한 비공식" in s)
sys.exit(1 if fails else 0)
