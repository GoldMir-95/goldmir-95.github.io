#!/usr/bin/env python3
"""072-E 메이플 SF 저장·KST 초기화 / STS2 덱 저장 / 실버 쿠폰 전 표면 강등 구멍 검증.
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
    feed = read("site/extra/feed/index.html")
    my = read("site/extra/my/index.html")
    today = read("site/static/js/today.js")

    for name, s in (("maple", m), ("sts2", t)):
        chk("072-E" in s, f"{name} 072-E 마커")
        small = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", s.split("072-E")[1][:300])]
        chk(all(x >= 11.5 for x in small), f"{name} 신규 CSS 글자 하한 {small}")
    chk('data-072e="sf-saved"' in m and "nexa:maple:sf" in m, "maple SF 저장 표시·키")
    chk("loadSf();" in m and m.count("saveSf") >= 2, "maple SF 저장·복원 연결")
    chk("localStorage.removeItem(SF_KEY)" in m, "maple SF 초기화 시 저장 삭제")
    chk('data-072e="deck-saved"' in t and "nexa:sts2:deck" in t, "sts2 덱 저장 표시·키")
    chk("loadDeck();" in t and t.count("saveDeck()") >= 6, "sts2 덱 저장·복원 연결")
    # 쿠폰 강등 구멍: feed/my/home 경계 타이머 + 실버 JSON-LD
    chk("nextBoundaryMs" in feed and "scheduleBoundary();" in feed, "feed 마감 경계 타이머")
    chk("crossedCodeBoundary" in my and "if (crossed) { renderAll(); return; }" in my, "my 만료 경계 전체 재렌더")
    chk("nextCodeBoundaryMs" in today and "scheduleBoundary();" in today, "home(today) 만료 경계 타이머")
    # 232-A: 12-22 만료 쿠폰이 정적으로 정리되어 페이지에 쿠폰 코드가 없고 카드 2장은 이미 만료 표기다.
    chk('<script type="application/ld+json">' in v and "SILVERPALACE1214" not in v, "silver JSON-LD 정적 유지 · 쿠폰 코드 0")
    chk("만료되어 더 이상 입력할 수 없습니다" in v and 'data-coupon-card data-coupon-expiry="2026-12-22T00:59+09:00"' in v, "silver 쿠폰 정적 만료 상태 유지")
    chk('"expireAt": "2026-12-22T00:59"' in read("site/static/js/nexa-shared-data.js"),
        "공유 데이터 만료 시각 2026-12-22T00:59 KST 유지")

    EXP = "Date.parse('2026-12-22T00:59+09:00')"

    # --- maple: SF 저장/복원/손상값 + KST 초기화 (기기 TZ 무관) ---
    sf_fn = extract(m, "  var SF_KEY", "  function sfStars()")
    kst_fn = extract(m, "  function kstMidnightMs", "  function fmtLeft")
    run_node(r"""
    let store = {};
    global.localStorage = { getItem:k=>store[k]??null, setItem:(k,val)=>{store[k]=val}, removeItem:k=>{delete store[k]} };
    let els = {'sf-lv':{value:'160'},'sf-disc':{value:'0'}};
    global.$ = id => els[id] || null;
    let state = { sf:{lv:160,from:17,to:22,disc:0,starCatch:true,shining:false,destroy30:false,free:false,safeguard:false} };
    """ + sf_fn + kst_fn + r"""
    let out = [];
    state.sf = {lv:200,from:18,to:22,disc:0.05,starCatch:false,shining:true,destroy30:false,free:false,safeguard:true};
    saveSf();
    state.sf = {lv:160,from:17,to:22,disc:0,starCatch:true,shining:false,destroy30:false,free:false,safeguard:false};
    loadSf();
    out.push(['sf-restore', state.sf.lv===200 && state.sf.from===18 && state.sf.disc===0.05 && state.sf.safeguard===true && els['sf-lv'].value==='200']);
    store['nexa:maple:sf'] = JSON.stringify({lv:999,from:99,to:1,disc:9,starCatch:'x'});
    loadSf();
    out.push(['sf-corrupt-rejected', state.sf.lv===200 && state.sf.from===18 && state.sf.to>state.sf.from]);
    store['nexa:maple:sf'] = '{broken';
    loadSf();
    out.push(['sf-broken-json-safe', state.sf.lv===200]);
    // KST: 2026-12-21 23:30 KST -> 다음 자정 12-22 00:00 KST, 주간은 목요일 12-24 00:00 KST
    const now = Date.parse('2026-12-21T23:30:00+09:00');
    out.push(['kst-daily', nextDaily(now).getTime()===Date.parse('2026-12-22T00:00:00+09:00')]);
    out.push(['kst-weekly-thu', nextWeekly(now).getTime()===Date.parse('2026-12-24T00:00:00+09:00')]);
    out.push(['kst-label', kstLabel(nextDaily(now))==='12/22 0:00 KST'.replace(' 0:',' 00:')]);
    let bad = out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?'PASS ':'FAIL ')+x[0]).join('\n'));
    process.exit(bad.length?1:0);
    """, "node maple SF 저장·KST 초기화")

    # --- sts2: 덱 저장/복원/유효성 ---
    deck_fn = extract(t, "  var DECK_KEY", "  function pickList()")
    run_node(r"""
    let store = {};
    global.localStorage = { getItem:k=>store[k]??null, setItem:(k,val)=>{store[k]=val} };
    const CH = { ironclad:{id:'ironclad',arche:[{id:'a1',core:['C1','C2'],ext:['E1']}]},
                 silent:{id:'silent',arche:[{id:'b1',core:['S1'],ext:[]}] } };
    global.findChar = id => CH[id] || null;
    global.findArch = (cid,aid) => { const c=CH[cid]; return c ? (c.arche.find(a=>a.id===aid)||null) : null; };
    let state = { buildChar:'ironclad', arch:'a1', picks:{'ironclad:a1':['C1','E1']} };
    """ + deck_fn + r"""
    let out = [];
    saveDeck();
    state = { buildChar:'silent', arch:'b1', picks:{} };
    loadDeck();
    out.push(['deck-restore', state.buildChar==='ironclad' && state.arch==='a1' &&
      JSON.stringify(state.picks['ironclad:a1'])===JSON.stringify(['C1','E1'])]);
    store['nexa:sts2:deck'] = JSON.stringify({buildChar:'nope',arch:'zz',
      picks:{'ironclad:a1':['C2','GHOST','C2'],'ghost:x':['C1'],'silent:b1':'no'}});
    state = { buildChar:'silent', arch:'b1', picks:{} };
    loadDeck();
    out.push(['deck-invalid-filtered', state.buildChar==='silent' &&
      JSON.stringify(state.picks)===JSON.stringify({'ironclad:a1':['C2']})]);
    store['nexa:sts2:deck'] = '{broken';
    loadDeck();
    out.push(['deck-broken-safe', state.buildChar==='silent']);
    let bad = out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?'PASS ':'FAIL ')+x[0]).join('\n'));
    process.exit(bad.length?1:0);
    """, "node sts2 덱 저장·복원")

    # --- silver: 쿠폰 만료 강등 경계 전/정각/멱등 (정적 만료 카드 2장 외의 동작 하네스 최소판) ---
    fn = extract(v, "function applyCouponExpiry", "(function scheduleCouponExpiry")
    run_node(r"""
    class El { constructor(txt){this.textContent=txt||"";this.attrs={};this.kids={};this.disabled=false;
      this.classList={s:new Set(),add(c){this.s.add(c)},remove(c){this.s.delete(c)},
        contains(c){return this.s.has(c)},toggle(c,on){on?this.s.add(c):this.s.delete(c)}}}
      getAttribute(k){return this.attrs[k]} setAttribute(k,val){this.attrs[k]=val}
      removeAttribute(k){delete this.attrs[k]} querySelector(sel){return this.kids[sel]||null}
      querySelectorAll(sel){return this.kids[sel]||[]} }
    function card(){
      const c=new El(); c.attrs["data-coupon-expiry"]="2026-12-22T00:59+09:00";
      const title=new El("활성 쿠폰"), pill=new El("12/22 마감"), note=new El("안내"), btn=new El("복사"); btn.attrs.onclick="x";
      c.kids={"[data-coupon-title]":title,"[data-coupon-pill]":pill,"[data-coupon-note]":note,"[data-coupon-copy]":[btn]};
      c._={title,pill,note,btn}; return c; }
    const cards=[card()];
    global.document={querySelectorAll(sel){
      if(sel==="[data-coupon-card]")return cards;
      return [];}};
    """ + fn + r"""
    const EXP = Date.parse("2026-12-22T00:59+09:00");
    let out=[];
    out.push(["before-active", applyCouponExpiry(EXP-60000)===EXP && cards[0]._.pill.textContent.includes("1분 남음")]);
    out.push(["at-boundary", applyCouponExpiry(EXP)===null]);
    out.push(["expired-card", cards[0].classList.contains("is-expired") && cards[0]._.pill.textContent==="만료됨" && cards[0]._.btn.disabled===true]);
    applyCouponExpiry(EXP+60000); applyCouponExpiry(EXP+120000);
    out.push(["idempotent-note", (cards[0]._.note.textContent.match(/더 이상/g)||[]).length===1]);
    let bad=out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?"PASS ":"FAIL ")+x[0]).join("\n"));
    process.exit(bad.length?1:0);
    """, "node silver 쿠폰 강등 경계·멱등")

    # --- feed/my/today 경계 계산 ---
    feed_fn = extract(feed, "  function nextBoundaryMs", "  function scheduleBoundary()")
    run_node(r"""
    const EXP = Date.parse('2026-12-22T00:59:00+09:00');
    global.ITEMS = [{id:'p-code',date:'2026-12-22T00:59'},{id:'w',date:'2026-12-22T05:00',end:'2026-12-22T12:00'}];
    global.itemEnd = it => new Date(Date.parse((it.end||it.date)+':00+09:00'));
    global.toDate = s => new Date(Date.parse(s+':00+09:00'));
    global.$ = () => ({ querySelectorAll: () => [{ getAttribute: () => '2026-12-22T00:59' }] });
    """ + feed_fn + r"""
    let out=[];
    out.push(['feed-next-is-coupon', nextBoundaryMs(EXP-3600000)===EXP]);
    out.push(['feed-after-coupon-next', nextBoundaryMs(EXP)===Date.parse('2026-12-22T12:00:00+09:00')]);
    out.push(['feed-none-left', nextBoundaryMs(Date.parse('2027-01-01T00:00:00+09:00'))===null]);
    let bad=out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?'PASS ':'FAIL ')+x[0]).join('\n'));
    process.exit(bad.length?1:0);
    """, "node feed 경계 계산")

    my_fn = extract(my, "  function crossedCodeBoundary", "  /* 1분마다")
    run_node(r"""
    global.CODES = [{code:'SILVERPALACE1214',expireAt:'2026-12-22T00:59',ends:'2026-12-22T00:59'},
                    {code:'X',ends:''},{code:'Y',expireDate:'2026-12-31',ends:'2026-12-31'}];
    """ + my_fn + r"""
    const EXP = Date.parse('2026-12-22T00:59:00+09:00');
    let out=[];
    out.push(['my-crossed', crossedCodeBoundary(EXP-60000, EXP)===true]);
    out.push(['my-not-yet', crossedCodeBoundary(EXP-120000, EXP-60000)===false]);
    out.push(['my-already-past', crossedCodeBoundary(EXP, EXP+60000)===false]);
    let bad=out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?'PASS ':'FAIL ')+x[0]).join('\n'));
    process.exit(bad.length?1:0);
    """, "node my 경계 교차 판정")

    today_fn = (extract(today, "  function parseExact", "  function normalizeCodeEntry")
                + extract(today, "  function normalizeCodeEntry", "  /* nexa-shared-data")
                + extract(today, "  function nextCodeBoundaryMs", "  function scheduleBoundary()"))
    run_node(r"""
    global.payload = () => ({ codes: [['silver','silver-palace','SILVERPALACE1214','2026-12-22T00:59','official'],
                                      ['pokemon','pokemon','10M1NTRNR','2026-12-31','official']] });
    global.isPlainObject = v => !!(v && typeof v === 'object' && !Array.isArray(v));
    """ + today_fn + r"""
    const EXP = Date.parse('2026-12-22T00:59:00+09:00');
    let out=[];
    out.push(['today-next-is-coupon', nextCodeBoundaryMs(new Date(EXP-3600000))===EXP]);
    out.push(['today-dateonly-ignored', nextCodeBoundaryMs(new Date(EXP))===null]);
    let bad=out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?'PASS ':'FAIL ')+x[0]).join('\n'));
    process.exit(bad.length?1:0);
    """, "node today 경계 계산")


def test_072e_aligned():
    run_checks()
    assert fails == [], f"072e 실패 {len(fails)}건: {fails}"

if __name__ == "__main__":
    run_checks()
    print(f"\n{'FAILED '+str(len(fails)) if fails else 'ALL PASS'}")
    sys.exit(1 if fails else 0)
