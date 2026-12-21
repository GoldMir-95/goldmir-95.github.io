"""072-D 명조/원신/스타레일 단계 스테퍼 + 표기 버그 수정 테스트.

069~071은 단계 전환 문구·체크 분리·D-day까지 했지만, 지금 어느 단계인지
한눈에 보이는 표시가 없었다. 072-D는 짧은 라벨 스테퍼를 추가하고,
복붙으로 잘못 들어간 표기(명조·원신 NEW 티어 "4.8", 스타레일 카운트다운
라벨)와 명조 T1.5 티어 누락을 고친다. 단계 경계 시각도 고정한다.
"""
import pathlib, re, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
passed = 0

def check(cond, msg):
    global passed
    assert cond, msg
    passed += 1

def extract_fn(src, name):
    i = src.index(f"function {name}(")
    j = src.index("{", i)
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise AssertionError(name)

wu = (ROOT / "site/extra/wuwa/index.html").read_text(encoding="utf-8")
gi = (ROOT / "site/extra/genshin/index.html").read_text(encoding="utf-8")
sr = (ROOT / "site/extra/starrail/index.html").read_text(encoding="utf-8")

STEPS = {
    "wuwa": (wu, [("before", "개막 전"), ("maint", "점검 중"), ("open", "개막")]),
    "genshin": (gi, [("p1", "전반"), ("gap", "전환"), ("p2", "후반"), ("after", "종료")]),
    "starrail": (sr, [("banner", "4.7 픽업"), ("wait", "대기"), ("after", "확인 전")]),
}
for name, (s, steps) in STEPS.items():
    check('data-072d="steps"' in s and 'class="d72-steps"' in s, f"{name} stepper markup")
    for key, label in steps:
        check(f'<li data-step="{key}">{label}</li>' in s, f"{name} step {key}")
    # 스테퍼 단계 키 = phase069가 실제로 반환하는 키와 정확히 일치
    phase_keys = re.findall(r'return \{ key: "(\w+)"', extract_fn(s, "phase069"))
    check(phase_keys == [k for k, _ in steps], f"{name} step keys == phase keys {phase_keys}")
    check("paintSteps072(ph.key);" in s, f"{name} paint wired on phase change")
    check('setAttribute("aria-current", "step")' in s, f"{name} aria-current")
    check(".d72-steps li.is-now" in s and ".d72-steps li.is-done" in s, f"{name} stepper css")
    check("window.__072D__" in s, f"{name} __072D__ hook")

# 스타레일 마지막 단계는 개막 단정이 아니라 "확인 전"이어야 한다
check('<li data-step="after">개막</li>' not in sr, "sr no premature open label")

# 표기 버그: 명조·원신에 스타레일 버전(4.8)이 NEW 티어 라벨로 남아 있으면 안 됨
check('"4.8 예정"' not in wu and '"4.8 예정"' not in gi, "no 4.8 label in wu/gi")
check('state.tier === "NEW" ? "4.0 예정"' in wu, "wu NEW label 4.0")
check('c.tier === "NEW" ? "4.0"' in wu, "wu NEW badge 4.0")
check('state.tier === "NEW" ? "신규 예정"' in gi, "gi NEW label generic")
check('c.tier === "NEW" ? "신규"' in gi, "gi NEW badge generic")

# 명조 T1.5: 로스터에 있는데 필터 순서·정렬 값에서 빠져 있었다
check('tier: "T1.5"' in wu, "wu roster has T1.5")
check('"T1", "T1.5", "T2"' in wu, "wu TIER_ORDER has T1.5")
check('"T1.5": 4.5' in wu, "wu TIER_VAL has T1.5")

# 스타레일 cd-patch(12-23 07:00 예상 점검) 라벨이 목표와 일치해야 한다
check("4.7 종료(예상)" not in sr, "sr cd-patch old label gone")
check(sr.count('cdPatch: "4.8 점검 예상"') == 2, "sr cdPatch banner/wait")
check('<span id="cd-patch-label">4.8 점검 예상</span>' in sr, "sr cd-patch static label")

js = r"""
function T(iso) { return new Date(iso).getTime(); }
function assertEq(got, want, msg) {
  if (got !== want) { console.error("FAIL " + msg + ": " + got + " != " + want); process.exit(1); }
}
"""
# 단계 경계: 상수는 각 페이지 원본에서 그대로 가져온다
def consts(src, names):
    out = ""
    for n in names:
        m = re.search(rf'var {n} = new Date\("([^"]+)"\)', src)
        assert m, n
        out += f'var {n} = new Date("{m.group(1)}").getTime();\n'
    return out

js += consts(wu, ["PHASE_END", "V40"])
js += extract_fn(wu, "phase069").replace("phase069", "wuPhase") + "\n"
js += consts(sr, ["PATCH_END", "BANNER_END"])
js += extract_fn(sr, "phase069").replace("phase069", "srPhase") + "\n"
js += consts(gi, ["P1_END", "P2_END", "P2_START"])
js += extract_fn(gi, "phase069").replace("phase069", "giPhase") + "\n"
js += extract_fn(wu, "stepIndex072") + "\n"
js += r"""
// 명조 4.0: 점검 12-22 05:00~12:00 KST, 경계 정확히
assertEq(wuPhase(T('2026-12-21T23:30:00+09:00')).key, 'before', 'wu night before');
assertEq(wuPhase(T('2026-12-22T04:59:59+09:00')).key, 'before', 'wu just before maint');
assertEq(wuPhase(T('2026-12-22T05:00:00+09:00')).key, 'maint', 'wu maint start');
assertEq(wuPhase(T('2026-12-22T11:59:59+09:00')).key, 'maint', 'wu just before open');
assertEq(wuPhase(T('2026-12-22T12:00:00+09:00')).key, 'open', 'wu open');
// 스타레일 4.8: 픽업 종료 12-22 16:00, 예상 시각 12-23 07:00 지나도 개막 단정 금지
assertEq(srPhase(T('2026-12-21T23:30:00+09:00')).key, 'banner', 'sr banner');
assertEq(srPhase(T('2026-12-22T16:00:00+09:00')).key, 'wait', 'sr wait');
assertEq(srPhase(T('2026-12-23T06:59:59+09:00')).key, 'wait', 'sr just before expected');
assertEq(srPhase(T('2026-12-23T07:00:00+09:00')).key, 'after', 'sr after expected');
assertEq(srPhase(T('2026-12-23T07:00:00+09:00')).top.indexOf('공식 확인 전') >= 0, true, 'sr after honest');
// 원신 7.3: 전반 1/5 18:59 종료, 후반 19:00 시작, 1/26 15:59 종료
assertEq(giPhase(T('2026-12-21T23:30:00+09:00')).key, 'p1', 'gi p1');
assertEq(giPhase(T('2027-01-05T18:59:00+09:00')).key, 'gap', 'gi gap');
assertEq(giPhase(T('2027-01-05T19:00:00+09:00')).key, 'p2', 'gi p2');
assertEq(giPhase(T('2027-01-26T15:59:00+09:00')).key, 'after', 'gi after');
// 스테퍼 인덱스
assertEq(stepIndex072(['before','maint','open'], 'maint'), 1, 'step idx');
assertEq(stepIndex072(['p1','gap','p2','after'], 'after'), 3, 'step idx last');
assertEq(stepIndex072(['banner','wait','after'], 'open'), -1, 'step idx unknown');
console.log('HARNESS OK');
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js)
    name = f.name
r = subprocess.run(["node", name], capture_output=True, text=True)
check(r.returncode == 0 and "HARNESS OK" in r.stdout, f"node harness: {r.stdout} {r.stderr}")

print(f"{passed} passed, 0 failed")
