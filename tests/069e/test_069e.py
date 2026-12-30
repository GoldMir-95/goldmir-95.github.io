#!/usr/bin/env python3
"""069-E 메이플/STS2/실버 UI/UX + 실버 쿠폰 만료 강등 검증.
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
        chk("069-E" in s, f"{n} 069-E 마커")
        chk("ArrowRight" in s and "Home" in s and "tabIndex" in s, f"{n} 탭 키보드 이동+roving tabindex")
        chk("isComposing" in s, f"{n} IME 조합 가드")
        small = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", s.split("069-E")[1][:2000])]
        chk(all(x >= 11.5 for x in small), f"{n} 신규 CSS 글자 하한 11.5px {small}")

    m, t, v = pages["maplestory"], pages["sts2"], pages["silver-palace"]
    for fn in ("clearJobQueryOnly","clearJobClassOnly","clearBossQueryOnly","clearBossTierOnly","clearBossPickedOnly","hlMark"):
        chk(m.count(fn) >= 2, f"maple {fn} 정의+사용")
    chk('aria-keyshortcuts="/"' in m and "e69-empty-actions" in m, "maple / 단축키·빈결과 단계완화")
    for fn in ("onCardSort","clearCardQueryOnly","clearCardTierOnly","clearCardTypeOnly","clearCardCostOnly","hlMark"):
        chk(t.count(fn) >= 2, f"sts2 {fn} 정의+사용")
    chk('id="card-sort"' in t and "코스트 낮은순" in t and "카드명순" in t, "sts2 정렬 셀렉트")
    chk("data-coupon-summary" in v and "couponLeftText" in v and "is-urgent" in v, "silver 잔여시간·요약 강등")
    # 232-A: 12-22 만료 쿠폰이 정적 만료 상태로 정리되어 data-coupon-expiry 는 만료 카드 2곳만 남는다(요약 쿠폰 항목 제거).
    chk(v.count('data-coupon-expiry="2026-12-22T00:59+09:00"') == 2 and v.count('data-coupon-expiry="2026-12-22T00:59+09:00"') == v.count('is-expired" data-coupon-card data-coupon-expiry="2026-12-22T00:59+09:00"'), "silver 만료시각 카드2(정적 만료) 일치")

    # --- node: 쿠폰 강등 실제 실행 (경계 전/정각/후, 멱등) ---
    fn = v[v.index("function applyCouponExpiry"):v.index("(function scheduleCouponExpiry")]
    harness = r"""
    class El { constructor(txt){this.textContent=txt||"";this.attrs={};this.kids={};this.disabled=false;
      this.classList={s:new Set(),add(c){this.s.add(c)},remove(c){this.s.delete(c)},
        contains(c){return this.s.has(c)},toggle(c,on){on?this.s.add(c):this.s.delete(c)}}} 
      getAttribute(k){return this.attrs[k]} setAttribute(k,val){this.attrs[k]=val}
      removeAttribute(k){delete this.attrs[k]} querySelector(sel){return this.kids[sel]||null}
      querySelectorAll(sel){return this.kids[sel]||[]} }
    function card(){ const c=new El(); c.attrs["data-coupon-expiry"]="2026-12-22T00:59+09:00";
      const title=new El("활성 쿠폰"), pill=new El("12/22 마감"), note=new El("안내"),
            btn=new El("복사"); btn.attrs.onclick="x";
      c.kids={"[data-coupon-title]":title,"[data-coupon-pill]":pill,"[data-coupon-note]":note,"[data-coupon-copy]":[btn]};
      c._={title,pill,note,btn}; return c; }
    const cards=[card(),card()];
    const chip=new El("쿠폰 SILVERPALACE1214");
    const li=new El(); const liNote=new El("12/22까지"); li.kids={"[data-coupon-summary-note]":liNote};
    global.document={querySelectorAll(sel){
      if(sel==="[data-coupon-card]")return cards;
      if(sel==="[data-coupon-chip]")return [chip];
      if(sel==="[data-coupon-summary]")return [li];
      return [];}};
    """ + fn + r"""
    const EXP=Date.parse("2026-12-22T00:59+09:00");
    let out=[];
    out.push(["before-next", applyCouponExpiry(EXP-3600000)===EXP]);
    out.push(["before-pill", cards[0]._.pill.textContent.includes("1시간 0분 남음")]);
    out.push(["before-urgent", cards[0]._.pill.classList.contains("is-urgent")]);
    out.push(["before-active", !cards[0].classList.contains("is-expired") && !cards[0]._.btn.disabled]);
    out.push(["at-boundary", applyCouponExpiry(EXP)===null]);
    out.push(["expired-class", cards.every(c=>c.classList.contains("is-expired"))]);
    out.push(["expired-title", cards[0]._.title.textContent==="만료 쿠폰"]);
    out.push(["expired-pill", cards[0]._.pill.textContent==="만료됨" && !cards[0]._.pill.classList.contains("is-urgent")]);
    out.push(["expired-btn", cards[0]._.btn.disabled && !cards[0]._.btn.attrs.onclick && cards[0]._.btn.textContent==="만료"]);
    out.push(["expired-note", cards[0]._.note.textContent.includes("더 이상 입력할 수 없습니다")]);
    out.push(["chip", chip.textContent==="쿠폰 (만료) SILVERPALACE1214"]);
    out.push(["summary", li.classList.contains("is-expired") && liNote.textContent.includes("만료")]);
    applyCouponExpiry(EXP+60000); applyCouponExpiry(EXP+120000);
    out.push(["idempotent-chip", chip.textContent==="쿠폰 (만료) SILVERPALACE1214"]);
    out.push(["idempotent-note", (cards[0]._.note.textContent.match(/더 이상/g)||[]).length===1]);
    const cards2pill = cards[0]._.pill.textContent;
    out.push(["left-text-kept", cards2pill==="만료됨"]);
    let bad=out.filter(x=>!x[1]);
    console.log(out.map(x=>(x[1]?"PASS ":"FAIL ")+x[0]).join("\n"));
    process.exit(bad.length?1:0);
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(harness); path = f.name
    r = subprocess.run([NODE, path], capture_output=True, text=True)
    print(r.stdout, r.stderr)
    chk(r.returncode == 0, "node 쿠폰 강등 경계·멱등 실행")

    # hlMark 이스케이프
    hl = m[m.index("function hlMark"):m.index("function onJobSearch")]
    h2 = "function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}\n" + hl + r"""
    let a=hlMark("비숍 <b>","비숍"), b=hlMark("Corruption","corr"), c=hlMark("x","<script>");
    console.log(a,b,c);
    process.exit(a.includes('<mark class="e69-hl">비숍</mark>') && a.includes("&lt;b&gt;") &&
      b.includes(">Corr</mark>") && !c.includes("<script>") ? 0 : 1);
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(h2); path = f.name
    r = subprocess.run([NODE, path], capture_output=True, text=True)
    print(r.stdout, r.stderr)
    chk(r.returncode == 0, "node hlMark 하이라이트+이스케이프")


def test_069e_aligned():
    run_checks()
    assert fails == [], f"069e 실패 {len(fails)}건: {fails}"

if __name__ == "__main__":
    run_checks()
    print(f"\n{'FAILED '+str(len(fails)) if fails else 'ALL PASS'}")
    sys.exit(1 if fails else 0)
