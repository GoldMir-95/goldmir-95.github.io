"""145-B 파티 보드 + 통합 프로필 게이트 뒤 프로토타입 검증 (운영 미노출).
순수 로직은 node로 실제 실행, 컴포넌트는 게이트/접근성 계약을 정적 검증한다."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
PP = ROOT / "prototypes" / "party-profile"
LOGIC = PP / "party-logic.js"


def node(body):
    expr = f"const L=require({json.dumps(str(LOGIC))});\n{body}"
    out = subprocess.run(["node", "-e", expr], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


POSTS_JS = """
const now=1000000, M=60000;
const posts=[
 {id:'a',game:'lol',server:'KR',purpose:'duo',mic:true,title:'듀오',authorId:'u1',createdAt:now,expiresAt:now+10*M},
 {id:'b',game:'lol',server:'KR',purpose:'ranked',mic:false,title:'랭크',authorId:'u2',createdAt:now,expiresAt:now+50*M},
 {id:'c',game:'tft',server:'KR',purpose:'duo',mic:true,title:'티에프티',authorId:'u3',createdAt:now,expiresAt:now+20*M},
 {id:'d',game:'lol',server:'JP',purpose:'duo',mic:true,title:'만료',authorId:'u1',createdAt:now,expiresAt:now},
 {id:'e',game:'lol',server:'KR',purpose:'duo',mic:false,title:'과거',authorId:'u4',createdAt:now,expiresAt:now-M},
];
const ids=xs=>xs.map(p=>p.id);
"""


def test_filter_purpose_based():
    r = node(POSTS_JS + """
console.log(JSON.stringify([
 ids(L.filterPosts(posts,{},now)),                                  // 만료 d,e 제외, 임박순
 ids(L.filterPosts(posts,{game:'lol',purpose:'duo'},now)),
 ids(L.filterPosts(posts,{server:'JP'},now)),                       // JP는 만료뿐
 ids(L.filterPosts(posts,{mic:'on'},now)),
 ids(L.filterPosts(posts,{mic:'off'},now)),
 ids(L.filterPosts(posts,{expiresWithinMin:30},now)),
 ids(L.filterPosts(posts,{favoritesOnly:true,favoriteGames:['tft']},now)),
 ids(L.filterPosts(posts,{favoritesOnly:true,favoriteGames:[]},now)),
]));""")
    assert r == [["a", "c", "b"], ["a"], [], ["a", "c"], ["b"],
                 ["a", "c"], ["c"], []]


def test_expiry_auto_hide():
    r = node(POSTS_JS + """
console.log(JSON.stringify([
 L.isExpired(posts[3],now), L.isExpired(posts[0],now),
 L.nextExpiryMs(posts,now), L.nextExpiryMs([posts[3],posts[4]],now),
 L.remainingLabel(posts[0],now), L.remainingLabel(posts[3],now),
 L.filterOptions(posts,now),
]));""")
    assert r[:4] == [True, False, 600000, None]
    assert r[4] == "10분 남음" and r[5] == "만료됨"
    # 만료된 JP 서버는 선택지에 없음
    assert r[6] == {"games": ["lol", "tft"], "servers": ["KR"],
                    "purposes": ["duo", "ranked"]}


def test_report_block_state():
    r = node(POSTS_JS + """
let m=L.createModerationState();
m=L.reportPost(m,'a'); m=L.reportPost(m,'a');       // 중복 신고 멱등
const afterReport=ids(L.filterPosts(posts,{},now,m));
m=L.undoReport(m,'a');
const afterUndo=ids(L.filterPosts(posts,{},now,m));
m=L.blockAuthor(m,'u2');
const afterBlock=ids(L.filterPosts(posts,{},now,m));
m=L.unblockAuthor(m,'u2');
console.log(JSON.stringify([afterReport,afterUndo,afterBlock,
 ids(L.filterPosts(posts,{},now,m)), m]));
""")
    assert r[0] == ["c", "b"] and r[1] == ["a", "c", "b"]
    assert r[2] == ["a", "c"] and r[3] == ["a", "c", "b"]
    assert r[4] == {"reportedIds": [], "blockedAuthorIds": []}


def test_validate_create():
    r = node("""
const now=1000000;
console.log(JSON.stringify([
 L.validateCreateInput({title:' 듀오 구해요 ',game:'lol',server:'KR',purpose:'duo',mic:true,ttlMin:15},now),
 L.validateCreateInput({title:'',game:'lol',purpose:'duo'},now),
 L.validateCreateInput({title:'x'.repeat(61),game:'lol',purpose:'duo'},now),
 L.validateCreateInput({title:'연락 010-1234-5678',game:'lol',purpose:'duo'},now),
 L.validateCreateInput({title:'a@b.com',game:'lol',purpose:'duo'},now),
 L.validateCreateInput({title:'t',game:'',purpose:'duo'},now),
 L.validateCreateInput({title:'t',game:'lol',purpose:'hack'},now),
 L.validateCreateInput({title:'t',game:'lol',purpose:'duo',ttlMin:999},now).draft.expiresAt-now,
]));""")
    assert r[0]["ok"] and r[0]["draft"]["title"] == "듀오 구해요"
    assert r[0]["draft"]["expiresAt"] == 1000000 + 15 * 60000
    assert [x["reason"] for x in r[1:7]] == [
        "empty-title", "title-too-long", "pii", "pii", "no-game", "bad-purpose"]
    assert r[7] == 30 * 60000  # 허용 외 ttl은 30분 기본


def test_profile_integration():
    r = node(POSTS_JS + """
const games=['lol','tft','wuthering','genshin','hsr','arc','maple','pokemon']
  .map(s=>({slug:s,label:s,href:'/'+s+'/'}));
let m=L.blockAuthor(L.createModerationState(),'u9');
const v=L.buildProfileView({games,favorites:games.map(g=>g.slug),
  posts,myAuthorId:'u1',now,moderation:m});
const empty=L.buildProfileView({games,favorites:[],posts,myAuthorId:'u1',now});
console.log(JSON.stringify([
 v.routine.map(g=>g.slug), v.myActivePosts.map(p=>p.id),
 v.blockedCount, v.quickFilter, empty.quickFilter, empty.routine.length,
]));""")
    assert r[0] == ["lol", "tft", "wuthering", "genshin", "hsr", "arc"]  # 최대 6
    assert r[1] == ["a"]  # 내 글 중 만료 d 제외
    assert r[2] == 1
    assert r[3] == {"game": "lol", "favoritesOnly": True}
    assert r[4] == {"favoritesOnly": False} and r[5] == 0


def test_components_gated_and_accessible():
    board = (PP / "PartyBoard.tsx").read_text(encoding="utf-8")
    profile = (PP / "PartyProfile.tsx").read_text(encoding="utf-8")
    for text in (board, profile):
        assert "운영 미노출" in text
        assert "if (!kpiGatePassed) return null" in text
        assert "minHeight: 44" in text
        assert "aria-label" in text
    for needle in ("nextExpiryMs", "setTimeout", "reportPost", "undoReport",
                   "blockAuthor", "차단 확정", "내 게임만", "30분 안에 시작",
                   "aria-pressed", 'role="status"', "validateCreateInput"):
        assert needle in board, needle
    for needle in ("buildProfileView", "내 게임 파티 바로 보기", "unblockAuthor",
                   "aria-pressed", "오늘의 루틴"):
        assert needle in profile, needle


def test_no_prod_wiring_or_hardcoded_domain():
    for p in PP.iterdir():
        t = p.read_text(encoding="utf-8")
        assert "site/extra" not in t and "github.io" not in t, p
        assert "https://" not in t and "http://" not in t, p
    site = ROOT / "site"
    assert not site.exists()  # 운영 코드 없음(로컬 프로토타입만)


def test_doc_states_gate_unmet():
    doc = (ROOT / "docs" / "145b-party-profile.md").read_text(encoding="utf-8")
    for needle in ("게이트 미충족", "실측 없음", "실서비스", "백엔드", "KPI 실측을 하지 않았다",
                   "운영 화면에 노출되지 않는다"):
        assert needle in doc, needle
