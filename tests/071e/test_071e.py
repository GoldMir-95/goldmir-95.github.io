#!/usr/bin/env python3
"""071-E 메이플 내 직업 고정 · STS2 유물 검색 · 실버 쿠폰 강등 잔여 구멍 검증.
232-A: 12-22 만료 쿠폰 정적 정리 후 현행 마크업 기준으로 최소 정합 · run_checks() + pytest 수집 가능."""
import os, pathlib, re, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[2]
NODE = os.environ.get("NEXA_NODE") or shutil.which("node") or ("/workspace/tools/node/bin/node" if pathlib.Path("/workspace/tools/node/bin/node").is_file() else "node")
fails = []
def chk(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)

def run_checks():
    fails.clear()

    pages = {n: (ROOT/f"site/extra/{n}/index.html").read_text() for n in ("maplestory","sts2","silver-palace")}
    for n,s in pages.items():
        chk("071-E" in s, f"{n} 071-E 마커")
        small = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", s.split("071-E")[1][:1200])]
        chk(all(x >= 11.5 for x in small), f"{n} 신규 CSS 글자 하한 11.5px {small}")

    m, t, v = pages["maplestory"], pages["sts2"], pages["silver-palace"]
    # 메이플: 내 직업 고정 (저장·칩·목록 별·모달 토글·해제)
    for fn in ("loadMyJob","renderMyJob","toggleMyJob"):
        chk(m.count(fn) >= 2, f"maple {fn} 정의+사용")
    chk('data-071e="my-job"' in m and 'data-071e="pin"' in m, "maple 내 직업 칩·고정 버튼")
    chk("nexa:maple:my-job" in m and "localStorage.removeItem('nexa:maple:my-job')" in m, "maple 고정 저장·해제")
    chk("window.toggleMyJob = toggleMyJob" in m, "maple toggleMyJob 전역 노출")
    chk("e71-star" in m, "maple 목록 ★ 표시")
    # STS2: 유물 검색 + 강한 유물만 + 빈 결과 + 개수
    for fn in ("onRelicSearch","toggleRelicStrong","resetRelicFilter"):
        chk(t.count(fn) >= 3, f"sts2 {fn} 정의+사용+노출")
    chk('data-071e="relic-search"' in t and 'data-071e="relic-strong"' in t, "sts2 유물 검색줄·★ 토글")
    chk("조건에 맞는 유물이 없습니다" in t and "relic-count" in t, "sts2 빈 결과·개수 표시")
    chk("hlMark(r.n, state.relicQuery)" in t, "sts2 유물명 하이라이트")
    # 실버: 잔여 표면 훅
    for hook in ("data-coupon-quick","data-coupon-quick-title","data-coupon-intro",
                 'data-coupon-guide-head="start"','data-coupon-guide-head="tenmin"',"data-coupon-faq-q"):
        chk(hook in v, f"silver 강등 훅 {hook}")
    # 232-A: 12-22 만료 쿠폰이 정적으로 정리되어 메타·본문에 쿠폰 코드가 남지 않는다(구 메타 강등 셀렉터는 제거됨).
    chk("SILVERPALACE1214" not in v and '<meta name="description"' in v, "silver 메타·본문 쿠폰 코드 잔존 0")

    # --- node: 쿠폰 강등 전 표면 (경계 전/정각, 멱등) ---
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
    const g1=new El("활성 쿠폰과 우편 보상"); g1.attrs["data-coupon-guide"]="start";
    const g2=new El("마감 임박한 쿠폰부터"); g2.attrs["data-coupon-guide"]="tenmin";
    const rail=new El(); rail.attrs["aria-label"]="4인 파티 · 활성 쿠폰 · 일일 초기화";
    const faq=new El(); const faqBody=new El("12월 22일 00:59까지입니다.");
    faq.kids={"[data-coupon-faq-body]":faqBody};
    const quick=new El(); const quickTitle=new El("쿠폰 · 활력 · 천장");
    quick.kids={"[data-coupon-quick-title]":quickTitle};
    const intro=new El("활력·천장·쿠폰은 계산기에서 바로 나옵니다.");
    const head1=new El("3 쿠폰·우편 수령"); head1.attrs["data-coupon-guide-head"]="start";
    const head2=new El("1분 · 보상부터"); head2.attrs["data-coupon-guide-head"]="tenmin";
    const faqQ=new El("쿠폰 SILVERPALACE1214는 언제까지 쓸 수 있나요?");
    global.document={querySelectorAll(sel){
      if(sel==="[data-coupon-card]")return cards;
      if(sel==="[data-coupon-chip]")return [chip];
      if(sel==="[data-coupon-summary]")return [li];
      if(sel==="[data-coupon-guide]")return [g1,g2];
      if(sel==="[data-coupon-rail]")return [rail];
      if(sel==="[data-coupon-faq]")return [faq];
      if(sel==="[data-coupon-quick]")return [quick];
      if(sel==="[data-coupon-intro]")return [intro];
      if(sel==="[data-coupon-guide-head]")return [head1,head2];
      if(sel==="[data-coupon-faq-q]")return [faqQ];
      return [];}};
    """ + fn + r"""
    const EXP=Date.parse("2026-12-22T00:59+09:00");
    let out=[];
    out.push(["before-next", applyCouponExpiry(EXP-3600000)===EXP]);
    out.push(["before-quick-active", quickTitle.textContent.includes("쿠폰")]);
    out.push(["at-boundary", applyCouponExpiry(EXP)===null]);
    out.push(["expired-quick", quickTitle.textContent==="활력 · 천장" && quick.attrs["aria-label"].includes("만료")]);
    out.push(["expired-intro", intro.textContent==="활력·천장은 계산기에서 바로 나옵니다."]);
    out.push(["expired-head-start", head1.classList.contains("is-expired") && head1.textContent.includes("우편 수령 (쿠폰 만료)")]);
    out.push(["expired-head-tenmin-dim", head2.classList.contains("is-expired")]);
    out.push(["expired-faq-q", faqQ.classList.contains("is-expired") && faqQ.textContent.endsWith("(만료)")]);
    applyCouponExpiry(EXP+60000); applyCouponExpiry(EXP+120000);
    out.push(["idempotent-faq-q", (faqQ.textContent.match(/\(만료\)/g)||[]).length===1]);
    out.push(["idempotent-quick", quickTitle.textContent==="활력 · 천장"]);
    let bad=out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?"PASS ":"FAIL ")+x[0]).join("\n"));
    process.exit(bad.length?1:0);
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(harness); path = f.name
    r = subprocess.run([NODE, path], capture_output=True, text=True)
    print(r.stdout, r.stderr)
    chk(r.returncode == 0, "node 쿠폰 강등 잔여 표면 경계·멱등")


def test_071e_aligned():
    run_checks()
    assert fails == [], f"071e 실패 {len(fails)}건: {fails}"

if __name__ == "__main__":
    run_checks()
    print(f"\n{'FAILED '+str(len(fails)) if fails else 'ALL PASS'}")
    sys.exit(1 if fails else 0)
