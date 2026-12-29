"""NEXA 147-B CLS 예약 + normalizeBanner 테스트 (로컬 정적/노드, 네트워크 없음)."""
import pathlib, re, shutil, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
my = (ROOT/"site/extra/my/index.html").read_text(encoding="utf-8")
codes = (ROOT/"site/extra/codes/index.html").read_text(encoding="utf-8")
lol = (ROOT/"site/extra/lol/index.html").read_text(encoding="utf-8")
js = (ROOT/"site/static/js/nexa-132b.js").read_text(encoding="utf-8")
fails=[]
def check(name,cond):
    print(("PASS " if cond else "FAIL ")+name)
    if not cond: fails.append(name)

# B-1 /my/
check("my today reserve", ".of-card.of-today:not([data-of-ready]){min-height:392px" in my)
check("my desktop reserve", "@media (min-width:721px){.of-card.of-today:not([data-of-ready]){min-height:448px}}" in my)
check("my scope reserve", "#of-scope:empty{min-height:54px" in my and "#of-scope:empty{min-height:50px}" in my)
check("my subs reserve", "#of-coupons:empty,#of-patches:empty{min-height:96px" in my)
check("my subs not hidden initially", 'id="of-coupons" hidden' not in my and 'id="of-patches" hidden' not in my)
check("my ready flag set in render", 'todayCard.setAttribute("data-of-ready", "1")' in my)

# B-3 codes/lol
check("codes list skeleton", "#co-list:empty:not(.co147b-filled){min-height:150vh" in codes)
check("codes reserve released once", 'box.classList.add("co147b-filled")' in codes)
check("codes next/chips reserve", "#co-next:empty{min-height:57px" in codes and "#chips-active:empty{min-height:44px}" in codes)
check("codes prerender placeholder kept", codes.count("<!--PRERENDER:SUMMARY-->")==1)
check("lol grid reserve", "#champ-grid:empty{min-height:1035px" in lol and "#b074-all-grid:not(.b209b-filled){min-height:150vh" in lol)
check("lol flow/rail/filter reserve", all(t in lol for t in ["#d068-flow:empty{min-height:120px","#rail-champ:empty{min-height:180px","#role-filters:empty"]))

# B-2 normalizeBanner 실행 검증 (node로 순수 함수만 추출)
m=re.search(r"/\*147B-NORMALIZE-START\*/(.*?)/\*147B-NORMALIZE-END\*/",js,re.S)
check("normalizeBanner block", bool(m))
check("coupon uses normalizeBanner", "c._norm = normalizeBanner(c)" in js and "esc(c._norm.code)" in js)
check("toast aria-live precreated", 'live.setAttribute("aria-live", "polite")' in js)
check("toast clear-then-set", js.count('t.textContent = ""; t.classList.add("on");')==2)
node=shutil.which("node"); check("node available", node is not None)
if node and m:
    script=m.group(1)+"""
const assert=require('assert');
// 명시 code 최우선 (URL·구형 필드와 달라도)
assert.strictEqual(normalizeBanner({code:' NEW1 ',couponCode:'OLD',url:'https://x/?code=URL1'}).code,'NEW1');
// 구형 폴백
assert.strictEqual(normalizeBanner({couponCode:'OLD2'}).code,'OLD2');
assert.strictEqual(normalizeBanner({redeemCode:'OLD3'}).code,'OLD3');
assert.strictEqual(normalizeBanner({url:'https://x/gift?code=ABC%20123&y=1'}).code,'ABC123');
// 제목에서 추측하지 않음 / 깨진 입력 안전
assert.strictEqual(normalizeBanner({title:'쿠폰 ABCD1234 받으세요'}).code,'');
assert.strictEqual(normalizeBanner(null).code,'');
assert.strictEqual(normalizeBanner('str').code,'');
assert.strictEqual(normalizeBanner({code:123}).code,'123');
// label/ends 폴백
const n=normalizeBanner({code:'X',title:'원신',expireAt:'2027-01-01'});
assert.strictEqual(n.label,'원신'); assert.strictEqual(n.ends,'2027-01-01');
console.log('normalizeBanner node ok');
"""
    r=subprocess.run([node,"-e",script],capture_output=True,text=True)
    print(r.stdout.strip() or r.stderr.strip())
    check("normalizeBanner node cases", r.returncode==0)
print("FAILURES",fails) if fails else print("ALL PASS")
sys.exit(1 if fails else 0)
