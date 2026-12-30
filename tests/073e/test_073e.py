#!/usr/bin/env python3
"""073-E 메이플 딥링크·최근 본 직업 / STS2 카드 북마크 / 실버 쿠폰 잔여 구멍·최근 본 캐릭터 검증.
232-A: 12-22 만료 쿠폰 정적 정리 후 현행 마크업 기준으로 최소 정합 · run_checks() + pytest 수집 가능."""
import os, pathlib, re, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[2]
NODE = os.environ.get("NEXA_NODE") or shutil.which("node") or ("/workspace/tools/node/bin/node" if pathlib.Path("/workspace/tools/node/bin/node").is_file() else "node")
fails = []
def chk(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)
def read(p): return (ROOT / p).read_text()
def extract(src, start, end):
    return src[src.index(start):src.index(end, src.index(start))]
def run_node(js, label):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(js); path = f.name
    r = subprocess.run([NODE, path], capture_output=True, text=True)
    print(r.stdout, r.stderr)
    chk(r.returncode == 0, label)

def run_checks():
    fails.clear()

    m = read("site/extra/maplestory/index.html")
    t = read("site/extra/sts2/index.html")
    v = read("site/extra/silver-palace/index.html")

    for name, s in (("maple", m), ("sts2", t), ("silver", v)):
        chk("073-E" in s, f"{name} 073-E 마커")
        small = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", s.split("073-E")[1][:1600])]
        chk(all(x >= 11.5 for x in small), f"{name} 신규 CSS 글자 하한 {small}")
        chk(len(re.findall(r"<div[\s>]", s)) == len(re.findall(r"</div>", s)), f"{name} div 균형")

    # 메이플: 최근 본 직업 + 딥링크
    for fn in ("loadRecentJobs", "renderRecentJobs", "recordRecentJob", "clearRecentJobs",
               "copyJobLink", "jobIdFromHash"):
        chk(m.count(fn) >= 2, f"maple {fn} 정의+사용")
    chk('data-073e="recent-jobs"' in m and 'data-073e="job-link"' in m, "maple 최근 칩·링크 복사 버튼")
    chk("nexa:maple:recent-jobs" in m and "window.copyJobLink = copyJobLink" in m
        and "window.clearRecentJobs = clearRecentJobs" in m, "maple 저장 키·전역 노출")
    chk("recordRecentJob(id);" in m and "var deepJob = jobIdFromHash(location.hash);" in m,
        "maple 열 때 기록·진입 딥링크")

    # STS2: 카드 북마크
    for fn in ("loadCardMarks", "toggleCardMark", "toggleCardMarkOnly", "clearCardMarkOnly", "isCardMarked"):
        chk(t.count(fn) >= 2, f"sts2 {fn} 정의+사용")
    chk('data-073e="mark-only"' in t and 'data-073e="card-mark"' in t, "sts2 북마크 토글·행 버튼")
    chk("nexa:sts2:card-marks" in t and "window.toggleCardMarkOnly = toggleCardMarkOnly" in t,
        "sts2 저장 키·전역 노출")
    chk("state.cardMarkOnly && !isCardMarked(c.id, d.n)" in t, "sts2 북마크만 필터")

    # 실버: 최근 본 캐릭터 + 쿠폰 잔여 구멍 훅
    for fn in ("loadRecentChars", "renderRecentChars", "recordRecentChar", "clearRecentChars"):
        chk(v.count(fn) >= 2, f"silver {fn} 정의+사용")
    chk('data-073e="recent-chars"' in v and "nexa:sp:recent-chars:v1" in v, "silver 최근 칩·저장 키")
    chk("recordRecentChar(name);" in v, "silver 상세 열 때 기록")
    for hook in ("data-coupon-meta", "data-coupon-mail"):
        chk(hook in v, f"silver 강등 훅 {hook}")
    # 232-A: 12-22 만료 쿠폰이 정적으로 정리되어 페이지에 쿠폰 코드가 남지 않는다.
    chk("SILVERPALACE1214" not in v and "만료되어 더 이상 입력할 수 없습니다" in v, "silver 정적 만료 상태·쿠폰 코드 0")

    # --- node: maple 최근 본 직업 + 딥링크 판정 ---
    recent_fn = extract(m, "  function loadRecentJobs()", "  function renderJobs()")
    run_node(r"""
    let store = {};
    global.localStorage = { getItem:k=>store[k]??null, setItem:(k,val)=>{store[k]=val}, removeItem:k=>{delete store[k]} };
    const JOBS = { bishop:{id:'bishop',n:'비숍'}, hero:{id:'hero',n:'히어로'}, nl:{id:'nl',n:'나이트로드'} };
    global.jobById = id => JOBS[id] || null;
    global.esc = s => String(s);
    let box = { hidden:true, innerHTML:'' };
    global.$ = id => id === 'recent-jobs' ? box : null;
    let state = { recentJobs: [] };
    global.location = { origin:'https://example.test', pathname:'/maplestory/' };
    let copied = null;
    global.copyLine = (text, msg) => { copied = text; };
    """ + recent_fn + r"""
    let out = [];
    recordRecentJob('bishop'); recordRecentJob('hero'); recordRecentJob('bishop');
    out.push(['recent-dedupe-front', JSON.stringify(state.recentJobs)===JSON.stringify(['bishop','hero'])]);
    out.push(['recent-rendered', box.hidden===false && box.innerHTML.includes('최근 본 직업') && box.innerHTML.includes('비숍')]);
    store['nexa:maple:recent-jobs'] = JSON.stringify(['hero','ghost','hero','nl']);
    loadRecentJobs();
    out.push(['recent-load-filtered', JSON.stringify(state.recentJobs)===JSON.stringify(['hero','nl'])]);
    store['nexa:maple:recent-jobs'] = '{broken';
    loadRecentJobs();
    out.push(['recent-broken-safe', state.recentJobs.length===0]);
    clearRecentJobs();
    out.push(['recent-clear', state.recentJobs.length===0 && box.hidden===true && !('nexa:maple:recent-jobs' in store)]);
    out.push(['deeplink-ok', jobIdFromHash('#job=bishop')==='bishop']);
    out.push(['deeplink-unknown', jobIdFromHash('#job=ghost')===null]);
    out.push(['deeplink-tab-ignored', jobIdFromHash('#tab-boss')===null]);
    copyJobLink('nl');
    out.push(['deeplink-copy-url', copied==='https://example.test/maplestory/#job=nl']);
    let bad = out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?'PASS ':'FAIL ')+x[0]).join('\n'));
    process.exit(bad.length?1:0);
    """, "node maple 최근 본 직업·딥링크")

    # --- node: sts2 북마크 저장/유효성 ---
    mark_fn = extract(t, "  function markKey(", "  function resetCardFilter()")
    run_node(r"""
    let store = {};
    global.localStorage = { getItem:k=>store[k]??null, setItem:(k,val)=>{store[k]=val} };
    global.ALL = [ {id:'ironclad',cards:[{n:'Corruption'},{n:'Barricade'}]},
                   {id:'silent',cards:[{n:'Accuracy'}]} ];
    let renders = 0;
    global.renderCards = () => { renders++; };
    let state = { char:'ironclad', cardMarks:[], cardMarkOnly:false };
    """ + mark_fn + r"""
    let out = [];
    toggleCardMark('Corruption');
    out.push(['mark-on', isCardMarked('ironclad','Corruption') && !isCardMarked('silent','Corruption')]);
    out.push(['mark-saved', JSON.parse(store['nexa:sts2:card-marks']).includes('ironclad:Corruption')]);
    toggleCardMark('Corruption');
    out.push(['mark-off', !isCardMarked('ironclad','Corruption') && state.cardMarks.length===0]);
    store['nexa:sts2:card-marks'] = JSON.stringify(['silent:Accuracy','ironclad:GHOST','silent:Accuracy','bad']);
    loadCardMarks();
    out.push(['mark-load-filtered', JSON.stringify(state.cardMarks)===JSON.stringify(['silent:Accuracy'])]);
    store['nexa:sts2:card-marks'] = '{broken';
    loadCardMarks();
    out.push(['mark-broken-safe', state.cardMarks.length===0]);
    toggleCardMarkOnly();
    out.push(['markonly-on', state.cardMarkOnly===true]);
    clearCardMarkOnly();
    out.push(['markonly-clear', state.cardMarkOnly===false && renders>=4]);
    let bad = out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?'PASS ':'FAIL ')+x[0]).join('\n'));
    process.exit(bad.length?1:0);
    """, "node sts2 카드 북마크")

    # --- node: silver 쿠폰 잔여 구멍(입력 안내·메타·우편) 경계 전/정각/멱등 ---
    fn = extract(v, "function applyCouponExpiry", "(function scheduleCouponExpiry")
    run_node(r"""
    class El { constructor(txt){this.textContent=txt||"";this.innerHTML=txt||"";this.attrs={};this.kids={};this.disabled=false;
      this.classList={s:new Set(),add(c){this.s.add(c)},remove(c){this.s.delete(c)},
        contains(c){return this.s.has(c)},toggle(c,on){on?this.s.add(c):this.s.delete(c)}}}
      getAttribute(k){return this.attrs[k]} setAttribute(k,val){this.attrs[k]=val}
      removeAttribute(k){delete this.attrs[k]} querySelector(sel){return this.kids[sel]||null}
      querySelectorAll(sel){return this.kids[sel]||[]} }
    function card(noteText, metaHtml){
      const c=new El(); c.attrs["data-coupon-expiry"]="2026-12-22T00:59+09:00";
      const title=new El("쿠폰"), pill=new El("12/22 00:59까지"), note=new El(noteText),
            meta=new El(metaHtml), btn=new El("복사"); btn.attrs.onclick="x";
      c.kids={"[data-coupon-title]":title,"[data-coupon-pill]":pill,"[data-coupon-note]":note,
              "[data-coupon-meta]":meta,"[data-coupon-copy]":[btn]};
      c._={title,pill,note,meta,btn}; return c;
    }
    const c1=card("입력은 공식 교환 코드 페이지 또는 인게임 설정 → 계정 → 쿠폰에서 합니다.",
                  "리액터 결정 1,600<br>캐릭터당 1회 · 보상은 우편함에서 30일 안에 수령");
    const c2=card("2026년 12월 22일 00:59(KST)까지 · 캐릭터당 1회 · 보상은 우편함에서 30일 안에 받아야 합니다.", "");
    const mail=new El(); mail.innerHTML="<strong>우편함 확인</strong> — 출시 기념 우편과 쿠폰 보상은 30일 안에 받아야 합니다.";
    global.document={querySelectorAll(sel){
      if(sel==="[data-coupon-card]")return [c1,c2];
      if(sel==="[data-coupon-mail]")return [mail];
      return [];}};
    """ + fn + r"""
    const EXP = Date.parse("2026-12-22T00:59+09:00");
    let out=[];
    out.push(["before-active", applyCouponExpiry(EXP-60000)===EXP &&
      c1._.note.textContent.includes("공식 교환") && !mail.innerHTML.includes("이미 입력한")]);
    out.push(["at-boundary", applyCouponExpiry(EXP)===null]);
    out.push(["note-instruction-gone", !c1._.note.textContent.includes("공식 교환") &&
      !c1._.note.textContent.includes("설정 → 계정") &&
      c1._.note.textContent.includes("더 이상 입력할 수 없습니다")]);
    out.push(["meta-expired", c1._.meta.innerHTML.includes("캐릭터당 1회 · 만료됨") &&
      c1._.meta.innerHTML.includes("<br>")]);
    out.push(["rail-note-past", c2._.note.textContent.includes("00:59(KST) 마감") &&
      !c2._.note.textContent.includes("00:59(KST)까지")]);
    out.push(["mail-demoted", mail.innerHTML.includes("이미 입력한 쿠폰 보상")]);
    const snap = c1._.note.textContent + c1._.meta.innerHTML + c2._.note.textContent + mail.innerHTML;
    applyCouponExpiry(EXP+60000); applyCouponExpiry(EXP+120000);
    out.push(["idempotent", snap === c1._.note.textContent + c1._.meta.innerHTML + c2._.note.textContent + mail.innerHTML]);
    let bad=out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?"PASS ":"FAIL ")+x[0]).join("\n"));
    process.exit(bad.length?1:0);
    """, "node silver 쿠폰 잔여 구멍 강등")

    # --- node: silver 최근 본 캐릭터 ---
    recent_v = extract(v, "let recentChars = [];", "function openCharModal(name)")
    run_node(r"""
    let store = {};
    global.localStorage = { getItem:k=>store[k]??null, setItem:(k,val)=>{store[k]=val}, removeItem:k=>{delete store[k]} };
    global.readStoredJson = (k, fb) => { try { const r = store[k]; return r ? JSON.parse(r) : fb; } catch(e){ return fb; } };
    global.writeStoredJson = (k, val) => { store[k] = JSON.stringify(val); return true; };
    const NAMES = ['탐정','신데렐라','렉스','알프','벤담','퍼소'];
    global.rosterByName = n => NAMES.includes(n) ? {name:n} : null;
    global.escAttr = s => String(s);
    let box = { hidden:true, innerHTML:'' };
    global.document = { getElementById: id => id === 'recent-chars' ? box : null };
    """ + recent_v + r"""
    let out = [];
    recordRecentChar('탐정'); recordRecentChar('렉스'); recordRecentChar('탐정');
    out.push(['recent-dedupe-front', JSON.stringify(recentChars)===JSON.stringify(['탐정','렉스'])]);
    out.push(['recent-rendered', box.hidden===false && box.innerHTML.includes('최근 본 캐릭터') && box.innerHTML.includes('렉스')]);
    NAMES.forEach(n => recordRecentChar(n));
    out.push(['recent-cap5', recentChars.length===5 && recentChars[0]==='퍼소']);
    store['nexa:sp:recent-chars:v1'] = JSON.stringify(['알프','유령','알프']);
    loadRecentChars();
    out.push(['recent-load-filtered', JSON.stringify(recentChars)===JSON.stringify(['알프'])]);
    clearRecentChars();
    out.push(['recent-clear', recentChars.length===0 && box.hidden===true && !('nexa:sp:recent-chars:v1' in store)]);
    let bad = out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?'PASS ':'FAIL ')+x[0]).join('\n'));
    process.exit(bad.length?1:0);
    """, "node silver 최근 본 캐릭터")


def test_073e_aligned():
    run_checks()
    assert fails == [], f"073e 실패 {len(fails)}건: {fails}"

if __name__ == "__main__":
    run_checks()
    print(f"\n{'FAILED '+str(len(fails)) if fails else 'ALL PASS'}")
    sys.exit(1 if fails else 0)
