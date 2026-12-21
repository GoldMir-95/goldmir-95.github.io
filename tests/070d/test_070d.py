"""070-D 명조/원신/스타레일 단계 전환 확장 테스트.

069는 히어로 태그만 전환했고 레일·일정표·눈썹·메타·체크 항목의 정적 문구가
개막/종료 후에도 낡은 채 남았다. 070-D는 그 표면까지 전환하고,
원신 히어로 타이머와 스타레일 4.8 체크리스트를 추가한다.
"""
import pathlib, subprocess, tempfile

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

for name, s in (("wuwa", wu), ("genshin", gi), ("starrail", sr)):
    check("070-D" in s, f"{name} 070-D marker")
    check('aria-live="polite"' in s, f"{name} phase aria-live")
    for i in ("phase-eyebrow", "phase-meta", "rail-pickup-sp", "rail-pickup-note"):
        check(f'id="{i}"' in s, f"{name} #{i}")

# 명조: 일정표·코드·체크 항목 id
for i in ("sched-maint-t", "sched-maint-note", "sched-open-t", "sched-open-note",
          "codes-next-note", "pick-anna-t", "base-kpi-v", "base-kpi-l",
          "check-mail-t", "check-mail-s", "check-plate-t", "check-code-s", "check-party-t"):
    check(f'id="{i}"' in wu, f"wu #{i}")
# 원신: 히어로 타이머 신설 + 레일/일정표 id
for i in ("hero-phase-label", "hero-phase-timer", "rail-pickup-title",
          "sched-p1-t", "sched-p2-note", "cd-p1-label", "cd-p2-label",
          "pick-sub-0", "pick-sub-3"):
    check(f'id="{i}"' in gi, f"gi #{i}")
check('id="hero-phase-label">전반 종료까지<' in gi, "gi hero timer initial label")
# 스타레일: 4.8 체크리스트 신설 + cd-patch 확인 전
check('data-070d="checklist"' in sr and sr.count("data-check=") == 4, "sr checklist 4 items")
check("sr_48check_v1" in sr and "toggleCheck070" in sr and "syncCheck070();" in sr, "sr checklist persist")
check('"확인 전"' in sr and 'p[0] === "cd-patch"' in sr, "sr cd-patch past label")
for i in ("rail-pickup-title", "cd-patch-label", "check-title", "check-count",
          "check-power-t", "check-party-s"):
    check(f'id="{i}"' in sr, f"sr #{i}")

js = r"""
function T(iso) { return new Date(iso).getTime(); }
function assertEq(got, want, msg) {
  if (got !== want) { console.error("FAIL " + msg + ": " + got + " != " + want); process.exit(1); }
}
function assertHas(got, want, msg) {
  if (String(got).indexOf(want) < 0) { console.error("FAIL " + msg + ": " + got + " lacks " + want); process.exit(1); }
}
function assertLacks(got, want, msg) {
  if (String(got).indexOf(want) >= 0) { console.error("FAIL " + msg + ": " + got + " has " + want); process.exit(1); }
}
"""
js += "var PHASE_END=T('2026-12-22T05:00:00+09:00'), V40=T('2026-12-22T12:00:00+09:00');\n"
js += extract_fn(wu, "phase069").replace("function phase069(", "function phase_wu(") + "\n"
js += r"""
var b = phase_wu(T('2026-12-21T20:00:00+09:00'));
assertEq(b.key, 'before', 'wu before');
assertHas(b.checks.mail[0], '점검 전', 'wu before mail');
var m = phase_wu(T('2026-12-22T05:00:00+09:00'));
assertEq(m.key, 'maint', 'wu maint');
assertHas(m.eyebrow, '점검 중', 'wu maint eyebrow');
assertHas(m.checks.mail[0], '개막 후 우편함', 'wu maint mail');
var o = phase_wu(T('2026-12-22T12:00:00+09:00'));
assertEq(o.key, 'open', 'wu open');
assertEq(o.schedOpenT, '4.0 개막', 'wu open sched title');
assertHas(o.eyebrow, '4.0 개막', 'wu open eyebrow');
assertHas(o.eyebrow, '티어 3.8 기준', 'wu open honesty');
assertHas(o.railNote, '4.0 개막', 'wu open rail');
assertLacks(o.railNote, '개막 예정', 'wu open rail no stale 예정');
assertLacks(o.codesNote, '전후', 'wu open codes no stale 전후');
assertLacks(o.checks.mail[0], '점검 전', 'wu open mail no stale deadline');
assertEq(o.pickAnna, '안나 · 전반 진행 중', 'wu open anna');
assertEq(phase_wu(T('2026-12-25T00:00:00+09:00')).key, 'open', 'wu stays open');
"""
js += "var P1_END=T('2027-01-05T18:59:00+09:00'), P2_START=T('2027-01-05T19:00:00+09:00'), P2_END=T('2027-01-26T15:59:00+09:00');\n"
js += extract_fn(gi, "phase069").replace("function phase069(", "function phase_gi(") + "\n"
js += r"""
assertEq(phase_gi(T('2026-12-21T20:00:00+09:00')).hero, '전반 종료까지', 'gi p1 hero');
assertEq(phase_gi(T('2027-01-05T18:59:30+09:00')).hero, '후반 시작까지', 'gi gap hero');
var p2 = phase_gi(T('2027-01-10T00:00:00+09:00'));
assertEq(p2.key, 'p2', 'gi p2');
assertHas(p2.subs[0], '전반 종료', 'gi p2 sub0');
assertHas(p2.subs[2], '후반 진행 중', 'gi p2 sub2');
assertHas(p2.schedP1, '종료', 'gi p2 sched p1');
var af = phase_gi(T('2027-01-26T15:59:00+09:00'));
assertEq(af.key, 'after', 'gi after');
assertHas(af.eyebrow, '기원 종료', 'gi after eyebrow');
assertLacks(af.railNote, '진행 중', 'gi after rail no stale');
"""
js += "var BANNER_END=T('2026-12-22T16:00:00+09:00'), PATCH_END=T('2026-12-23T07:00:00+09:00');\n"
js += extract_fn(sr, "phase069").replace("function phase069(", "function phase_sr(") + "\n"
js += r"""
assertEq(phase_sr(T('2026-12-21T20:00:00+09:00')).check, '4.8 업데이트 전 체크', 'sr banner check');
var w = phase_sr(T('2026-12-22T20:00:00+09:00'));
assertEq(w.key, 'wait', 'sr wait');
assertEq(w.rail, '4.7 픽업 종료', 'sr wait rail');
assertHas(w.railNote, '종료됐습니다', 'sr wait note');
var a = phase_sr(T('2026-12-23T07:00:00+09:00'));
assertEq(a.key, 'after', 'sr after');
assertHas(a.top, '공식 확인 전', 'sr after no opening claim');
assertHas(a.eyebrow, '공식 확인 전', 'sr after eyebrow');
assertEq(a.cdPatch, '4.8 예정 시각', 'sr after cd label');
assertLacks(a.railNote, '합류하고', 'sr after rail no stale claim');
assertHas(a.checks.party[0], '확인', 'sr after party check');
console.log('HARNESS OK');
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js)
    name = f.name
r = subprocess.run(["node", name], capture_output=True, text=True)
check(r.returncode == 0 and "HARNESS OK" in r.stdout, f"node harness: {r.stdout} {r.stderr}")

print(f"{passed} passed, 0 failed")
