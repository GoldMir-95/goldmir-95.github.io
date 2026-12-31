#!/usr/bin/env python3
"""M1-H 스타레일: 첫 화면 코드·공유·설명 축소·4.8 점검 최신성."""
import pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
s = (ROOT / "site/extra/starrail/index.html").read_text(encoding="utf-8")
fails = []
def check(cond, msg):
    if not cond: fails.append(msg)

# 29 첫 화면 코드+복사, 이벤트/픽업 진입
check('id="hero-codes"' in s and "g.active.slice(0, 3)" in s, "hero codes top3 (252-B SSOT)")
check("sr-hero-code" in s and "copyCode(\\'' + c.code" in s, "hero code copy onclick")
check("전체 코드·이벤트" in s and "픽업·무료 지급" in s, "event/pickup entry")
check(s.index('id="hero-codes"') < s.index('id="panel-roster"'), "hero codes before panels")

# 30 공유 (개인정보 금지)
for fn in ["shareParty", "shareChar", "copyChar", "partyShareText", "charShareText", "navigator.share"]:
    check(fn in s, f"share {fn}")
check("계정 정보 없음" in s, "privacy note")
share_block = s[s.index("M1-H 공유"):s.index("window.copyPartyLink")]
for bad in ["localStorage", "LS.get", "uid", "UID", "email"]:
    check(bad not in share_block, f"share block no {bad}")

# 31 반복·긴 설명 제거
for gone in ["지금 쓸 수 있는 코드</h2>", "다음 배치는 4.8 방송 시점", "공식 미공지", "4.8 예상까지"]:
    check(gone not in s, f"removed: {gone}")

# 32 공식 점검 반영, 개막 단정 금지, 기준 4.7 유지
for txt in ["2026-12-23 07:00 시작 · 약 5시간(공식)", "점검 보상 성옥 300",
            "4.8 점검 중 · 종료 공식 확인 전", "공략 기준 4.7 · 4.8 데이터 갱신 전",
            "공용 데이터 점검 2026-12-21 16:00 KST"]:
    check(txt in s, f"freshness: {txt}")

# phase 경계 node 실행
m = re.search(r"  function phase069\(nowMs\) \{.*?\n  \}\n  var phaseKey069", s, re.S)
check(bool(m), "phase069 extract")
if m:
    js = ("function T(x){return new Date(x).getTime();}\n"
          "var BANNER_END=T('2026-12-22T16:00:00+09:00'),PATCH_END=T('2026-12-23T07:00:00+09:00');\n"
          + m.group(0).rsplit("var phaseKey069", 1)[0] + """
const eq=(g,w,msg)=>{if(g!==w){console.error('FAIL '+msg+' '+g+'!='+w);process.exit(1);}};
eq(phase069(T('2026-12-23T06:59:59+09:00')).key,'wait','before maint');
eq(phase069(T('2026-12-23T07:00:00+09:00')).sub2,'maint','maint start');
eq(phase069(T('2026-12-23T10:22:00+09:00')).top.includes('점검 중'),true,'maint now');
eq(phase069(T('2026-12-23T11:59:59+09:00')).sub2,'maint','maint edge');
eq(phase069(T('2026-12-23T12:00:00+09:00')).sub2,'open','expected end');
eq(phase069(T('2026-12-24T00:00:00+09:00')).sub.includes('기준 4.7'),true,'open honesty');
""")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    check(r.returncode == 0, f"node phase: {r.stderr.strip()}")

if fails:
    print("FAIL\n" + "\n".join(fails)); sys.exit(1)
print("PASS m1-h starrail")
