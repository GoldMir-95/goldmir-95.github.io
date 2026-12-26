"""145-B LFG 보드 + 통합 프로필 UI 검증 (세부계획 반영, 게이트 뒤·운영 미노출).
프로토타입 순수 로직은 node로 실제 실행, Next.js UI는 정적 계약으로 검증한다.
pytest 없이도 `python3 tests/145b/test_145b_lfg_profile_ui.py`로 실행 가능."""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PP = ROOT / "prototypes" / "party-profile"
LOGIC = PP / "party-logic.js"
APP = ROOT / "nextjs-app" / "src"
LFG_PAGE = APP / "app" / "lfg" / "page.tsx"
PROFILE_PAGE = APP / "app" / "profile" / "page.tsx"
BOARD = APP / "components" / "LfgBoardClient.tsx"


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
 ids(L.filterPosts(posts,{},now)),
 ids(L.filterPosts(posts,{game:'lol',purpose:'duo'},now)),
 ids(L.filterPosts(posts,{server:'JP'},now)),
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
    assert r[6] == {"games": ["lol", "tft"], "servers": ["KR"],
                    "purposes": ["duo", "ranked"]}


def test_report_block_state():
    r = node(POSTS_JS + """
let m=L.createModerationState();
m=L.reportPost(m,'a'); m=L.reportPost(m,'a');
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
    assert r[7] == 30 * 60000


def test_profile_integration_logic():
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
    assert r[0] == ["lol", "tft", "wuthering", "genshin", "hsr", "arc"]
    assert r[1] == ["a"]
    assert r[2] == 1
    assert r[3] == {"game": "lol", "favoritesOnly": True}
    assert r[4] == {"favoritesOnly": False} and r[5] == 0


def test_lfg_page_and_board_contract():
    page = LFG_PAGE.read_text(encoding="utf-8")
    board = BOARD.read_text(encoding="utf-8")
    assert "LfgBoardClient" in page and "metadata" in page
    assert "파티 모집" in page
    # 게임탭: tablist + roving tabindex + 화살표 키
    for needle in ('role="tablist"', 'role="tab"', "aria-selected",
                   "ArrowRight", "ArrowLeft", "Home", "End", "tabIndex"):
        assert needle in board, needle
    # 목적태그 6종 + 마이크 필터 3택
    for label in ("듀오", "랭크", "캐주얼", "퀘스트", "레이드", "거래"):
        assert label in board, label
    for needle in ("목적 태그", "마이크 필터", "마이크 무관", "마이크 켜짐",
                   "마이크 없음", '"any"', '"on"', '"off"'):
        assert needle in board, needle
    # 만료 카운트다운: mm:ss 포맷 + 1초 틱 + 만료 자동 숨김
    for needle in ("formatCountdown", "setInterval", "1000", "isExpired",
                   "만료까지", "nx-lfg__count--urgent"):
        assert needle in board, needle
    # 10초 등록 모달: dialog/aria-modal, Esc, 포커스 트랩·반환, 미리 채움
    for needle in ('role="dialog"', 'aria-modal="true"', "Escape",
                   "10초 만에 모집하기", "initialGame", "initialPurpose",
                   "initialMic", "validateLfgTitle", "TTL_OPTIONS_MIN",
                   "prev?.focus"):
        assert needle in board, needle
    # 신고/차단·44px·로컬 저장 명시·서버 전송 없음
    for needle in ("신고", "되돌리기", "이 작성자 차단 확정", "min-height:44px",
                   "이 기기에만 저장", "nexa:lfg:v1"):
        assert needle in board, needle
    for bad in ("fetch(", "XMLHttpRequest", "https://", "http://"):
        assert bad not in board and bad not in page, bad


def test_profile_page_contract():
    profile = PROFILE_PAGE.read_text(encoding="utf-8")
    # 고정게임(최대 6)·즐겨찾기
    for needle in ("고정게임", "PINNED_MAX = 6", "즐겨찾기", "aria-pressed",
                   "고정 해제", "/lfg/?game="):
        assert needle in profile, needle
    # KST 05:00 루틴 체크리스트
    for needle in ("routineDayKey", "msUntilRoutineReset", "RESET_HOUR_KST = 5",
                   "KST 05:00", "오늘의 루틴 체크리스트", 'role="progressbar"',
                   "nexa:profile:v1", "이 기기에만 저장"):
        assert needle in profile, needle
    for bad in ("fetch(", "XMLHttpRequest", "https://", "http://"):
        assert bad not in profile, bad


def test_routine_day_key_kst_0500():
    """KST 05:00 경계 계산을 node로 실제 실행해 검증 (TS 타입만 제거해 추출)."""
    import re
    src = PROFILE_PAGE.read_text(encoding="utf-8")
    consts = "\n".join(re.findall(
        r"^const (?:KST_OFFSET_MS|RESET_HOUR_KST) = .+;$", src, re.M))
    fns = []
    for name in ("routineDayKey", "msUntilRoutineReset"):
        m = re.search(rf"(?:export )?function {name}\(now: number\): (?:string|number) \{{.*?\n\}}",
                      src, re.S)
        assert m, name
        fns.append(m.group(0).replace("export function", "function")
                   .replace("(now: number): string", "(now)")
                   .replace("(now: number): number", "(now)"))
    body = consts + "\n" + "\n".join(fns) + """
const assert=require('assert');
// KST 2026-12-27 04:59 = UTC 2026-12-26 19:59 → 루틴 날짜는 12-26
assert.strictEqual(routineDayKey(Date.UTC(2026,11,26,19,59)), '2026-12-26');
// KST 2026-12-27 05:00 = UTC 2026-12-26 20:00 → 12-27로 전환
assert.strictEqual(routineDayKey(Date.UTC(2026,11,26,20,0)), '2026-12-27');
// KST 자정(UTC 15:00)에도 아직 전날 루틴
assert.strictEqual(routineDayKey(Date.UTC(2026,11,26,15,0)), '2026-12-26');
// 초기화까지: KST 04:00(UTC 19:00) → 1시간, KST 05:00 정각 → 24시간
assert.strictEqual(msUntilRoutineReset(Date.UTC(2026,11,26,19,0)), 3600000);
assert.strictEqual(msUntilRoutineReset(Date.UTC(2026,11,26,20,0)), 24*3600000);
console.log('ROUTINE_OK');"""
    out = subprocess.run(["node", "-e", body], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0 and "ROUTINE_OK" in out.stdout, out.stderr


def test_doc_states_gate_unmet():
    doc = (ROOT / "docs" / "145b-lfg-profile-ui.md").read_text(encoding="utf-8")
    for needle in ("게이트 미충족", "실측 없음", "실서비스", "백엔드",
                   "KPI 실측을 하지 않았다", "localStorage"):
        assert needle in doc, needle


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items())
           if n.startswith("test_") and callable(f)]
    failed = []
    for name, fn in fns:
        try:
            fn()
            print(f"PASS {name}")
        except Exception as e:  # noqa: BLE001
            failed.append(name)
            print(f"FAIL {name}: {e}")
    print(f"\n{len(fns) - len(failed)}/{len(fns)} passed")
    sys.exit(1 if failed else 0)
