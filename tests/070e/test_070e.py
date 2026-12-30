#!/usr/bin/env python3
"""070-E 메이플/STS2/실버 UI/UX 보완 + 실버 쿠폰 만료 강등 완전성 검증.

228-A 정합: 197-B 이후 실버 페이지에서 쿠폰 코드(SILVERPALACE1214)·칩·요약이 빠지고 가이드 문구도
쿠폰 없는 현재 마크업 문구로 바뀌어, 노드 하네스의 mock 문구/기대값을 현재 페이지 기준으로 맞췄다
(강등 경계·is-expired·멱등 계약 자체는 그대로).
"""
import os, pathlib, re, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[2]
# 228-A: node 가 PATH 에 없어도 로컬 검증이 되게 후보를 물린다(CI 에는 node 가 있다).
NODE = (os.environ.get("NEXA_NODE") or shutil.which("node")
        or next((p for p in ("/workspace/tools/node/bin/node",) if pathlib.Path(p).is_file()), "node"))
fails = []
def chk(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)

pages = {n: (ROOT/f"site/extra/{n}/index.html").read_text() for n in ("maplestory","sts2","silver-palace")}
for n,s in pages.items():
    chk("070-E" in s, f"{n} 070-E 마커")
    small = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", s.split("070-E")[1][:1600])]
    chk(all(x >= 11.5 for x in small), f"{n} 신규 CSS 글자 하한 11.5px {small}")

m, t, v = pages["maplestory"], pages["sts2"], pages["silver-palace"]
# 메이플: 낡은 D-1 제거 + 날짜 판정, 결과 복사 2종
chk("<b>D-1</b>하이퍼 버닝" not in m and 'id="maple-burning-state"' in m, "maple 낡은 D-1 제거")
for fn in ("copyBossSummary","copySfSummary","burningStateText"):
    chk(m.count(fn) >= 2, f"maple {fn} 정의+사용")
chk('data-070e="boss-copy"' in m and 'data-070e="sf-copy"' in m, "maple 복사 버튼 2종")
# STS2: 자체 제작 커버 -> 실제 캐릭터 이미지 히어로, 덱 복사
chk("NEXA 자체 제작 커버" not in t and 'id="hero-chars"' in t and "renderHeroChars" in t, "sts2 실제 이미지 히어로")
chk(t.count("copyDeckPlan") >= 2 and 'data-070e="deck-copy"' in t, "sts2 덱 플랜 복사")
chk("STS2_ICONS" in t[t.index("function renderHeroChars"):][:600], "sts2 히어로가 실제 아이콘 사용")
# 실버: 강등 표면 확대
for hook in ('data-coupon-guide="start"','data-coupon-guide="tenmin"',"data-coupon-rail","data-coupon-faq","data-coupon-faq-body"):
    chk(hook in v, f"silver 강등 훅 {hook}")
chk("오늘 마감" not in v, "silver 자정 넘김 '오늘 마감' 오표기 제거")

# --- node: 쿠폰 강등 전 표면 (경계 전/정각/후, 멱등) ---
fn = v[v.index("function applyCouponExpiry"):v.index("(function scheduleCouponExpiry")]
harness = r"""
class El { constructor(txt){this.textContent=txt||"";this.attrs={};this.kids={};this.disabled=false;
  this.classList={s:new Set(),add(c){this.s.add(c)},remove(c){this.s.delete(c)},
    contains(c){return this.s.has(c)},toggle(c,on){on?this.s.add(c):this.s.delete(c)}}}
  getAttribute(k){return this.attrs[k]} setAttribute(k,val){this.attrs[k]=val}
  removeAttribute(k){delete this.attrs[k]} querySelector(sel){return this.kids[sel]||null}
  querySelectorAll(sel){return this.kids[sel]||[]} }
function card(){ const c=new El(); c.attrs["data-coupon-expiry"]="2026-12-22T00:59+09:00";
  const title=new El("활성 쿠폰"), pill=new El("12/22 마감"), note=new El("안내"), btn=new El("복사");
  btn.attrs.onclick="x";
  c.kids={"[data-coupon-title]":title,"[data-coupon-pill]":pill,"[data-coupon-note]":note,"[data-coupon-copy]":[btn]};
  c._={title,pill,note,btn}; return c; }
const cards=[card(),card()];
const chip=new El("쿠폰 SILVERPALACE1214");
const li=new El(); const liNote=new El("12/22까지"); li.kids={"[data-coupon-summary-note]":liNote};
const g1=new El("우편 보상을 먼저 받고 시작하면 초반 재화가 넉넉해집니다."); g1.attrs["data-coupon-guide"]="start";
const g2=new El("우편·출석·이벤트 보상부터 확인하세요."); g2.attrs["data-coupon-guide"]="tenmin";
const rail=new El(); rail.attrs["aria-label"]="4인 파티 · 활성 쿠폰 · 일일 초기화";
const faq=new El(); const faqBody=new El("12월 22일 00:59까지입니다.");
faq.kids={"[data-coupon-faq-body]":faqBody};
global.document={querySelectorAll(sel){
  if(sel==="[data-coupon-card]")return cards;
  if(sel==="[data-coupon-chip]")return [chip];
  if(sel==="[data-coupon-summary]")return [li];
  if(sel==="[data-coupon-guide]")return [g1,g2];
  if(sel==="[data-coupon-rail]")return [rail];
  if(sel==="[data-coupon-faq]")return [faq];
  return [];}};
""" + fn + r"""
const EXP=Date.parse("2026-12-22T00:59+09:00");
let out=[];
out.push(["before-next", applyCouponExpiry(EXP-4.5*3600000)===EXP]);
out.push(["before-pill", cards[0]._.pill.textContent.includes("마감까지 4시간 30분 남음")]);
out.push(["before-guides-active", !g1.classList.contains("is-expired") && g1.textContent==="우편 보상을 먼저 받고 시작하면 초반 재화가 넉넉해집니다."]);
out.push(["at-boundary", applyCouponExpiry(EXP)===null]);
out.push(["expired-cards", cards.every(c=>c.classList.contains("is-expired") && c._.btn.disabled)]);
out.push(["expired-guide-start", g1.classList.contains("is-expired") && g1.textContent==="우편 보상을 먼저 받고 시작하면 초반 재화가 넉넉해집니다." && !g1.textContent.includes("쿠폰")]);
out.push(["expired-guide-tenmin", g2.classList.contains("is-expired") && g2.textContent==="우편·출석·이벤트 보상부터 확인하세요." && !g2.textContent.includes("쿠폰")]);
out.push(["expired-rail", rail.attrs["aria-label"].includes("만료 쿠폰")]);
out.push(["expired-faq", faq.classList.contains("is-expired") && faqBody.textContent.includes("이미 만료됐습니다")]);
applyCouponExpiry(EXP+60000); applyCouponExpiry(EXP+120000);
out.push(["idempotent-faq", (faqBody.textContent.match(/이미 만료/g)||[]).length===1]);
out.push(["idempotent-chip", chip.textContent==="쿠폰 (만료) SILVERPALACE1214"]);
let bad=out.filter(x=>!x[1]);
console.log(out.map(x=>(x[1]?"PASS ":"FAIL ")+x[0]).join("\n"));
process.exit(bad.length?1:0);
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
    f.write(harness); path = f.name
r = subprocess.run([NODE, path], capture_output=True, text=True)
print(r.stdout, r.stderr)
chk(r.returncode == 0, "node 쿠폰 강등 전 표면 경계·멱등")

# --- node: 버닝 상태 날짜 판정 ---
bf = m[m.index("function burningStateText"):m.index("(function () {\n    var el = $('maple-burning-state');")]
h2 = bf + r"""
const S=Date.parse('2026-12-17T00:00:00+09:00'), E=Date.parse('2027-03-17T23:59:59+09:00');
let ok = burningStateText(S-86400000)==='D-1' && burningStateText(S)==='진행 중' &&
  burningStateText(Date.parse('2026-12-21T20:17:00+09:00'))==='진행 중' &&
  burningStateText(E)==='진행 중' && burningStateText(E+1000)==='종료';
console.log(burningStateText(S-86400000), burningStateText(S), burningStateText(E+1000));
process.exit(ok?0:1);
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
    f.write(h2); path = f.name
r = subprocess.run([NODE, path], capture_output=True, text=True)
print(r.stdout, r.stderr)
chk(r.returncode == 0, "node 버닝 상태 D-1/진행 중/종료")

print(f"\n{'FAILED '+str(len(fails)) if fails else 'ALL PASS'}")


def test_070e_checks_all_pass():
    """pytest 수집용 — 스크립트를 직접 실행할 때와 같은 검사를 그대로 단언한다."""
    assert not fails, f"070-E 실패 {len(fails)}건: {fails}"


if __name__ == "__main__":
    sys.exit(1 if fails else 0)
