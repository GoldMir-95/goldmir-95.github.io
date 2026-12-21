"""071-D 명조/원신/스타레일 단계별 체크 분리·진행·D-day 테스트.

069/070은 단계 전환 때 체크 문구만 바꿔 개막 전 체크가 개막 후 항목에도
남았다. 071-D는 단계별 저장 분리 + 진행 바/다음 할 일/초기화 + 인간화된
남은 시간(D-day)을 추가하고, 원신 체크리스트를 신설한다.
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
    check("071-D" in s, f"{name} 071-D marker")
    for i in ("phase-dday", "check-progress", "check-progress-fill",
              "check-next-t", "check-next-btn", "check-reset", "check-count"):
        check(f'id="{i}"' in s, f"{name} #{i}")
    check('role="progressbar"' in s, f"{name} progressbar role")
    check("nextCheck071" in s and "resetCheck071" in s, f"{name} next/reset")
    check("paintCheck071(n, boxes.length, nextTitle)" in s, f"{name} paint wired")
    check("새 체크리스트예요" in s, f"{name} transition toast")
    check("prefers-reduced-motion" in s, f"{name} reduced motion")

# 단계별 저장 키 + 기존 저장 승계
check('checkKey071(phaseKey) { return "wu_40check_v1:" + phaseKey; }' in wu, "wu phase key")
check('checkKey071(phaseKey) { return "sr_48check_v1:" + phaseKey; }' in sr, "sr phase key")
check('checkKey071(phaseKey) { return "gi_73check_v1:" + phaseKey; }' in gi, "gi phase key")
check('phaseKey === "before") done = LS.get("wu_40check_v1", [])' in wu, "wu legacy inherit")
check('phaseKey === "banner") done = LS.get("sr_48check_v1", [])' in sr, "sr legacy inherit")
# 토글이 단계 키에 저장 (단일 키 덮어쓰기 제거)
check('LS.set("wu_40check_v1", done)' not in wu, "wu no single-key write")
check('LS.set("sr_48check_v1", done)' not in sr, "sr no single-key write")

# 원신 체크리스트 신설 4항목 + 단계 문구
check('data-071d="checklist"' in gi and gi.count("data-check=") == 4, "gi checklist 4 items")
check("toggleCheck071(this)" in gi and "syncCheck071();" in gi, "gi checklist wired")
for t in ("7.3 전반 종료 전 체크", "후반 시작 전 체크", "7.3 후반 체크", "기원 종료 후 체크"):
    check(t in gi, f"gi phase check title {t}")
for i in ("check-resin-t", "check-mail-t", "check-code-t", "check-party-t"):
    check(f'id="{i}"' in gi, f"gi #{i}")

# D-day 문구: 개막/예상 단정 금지 유지
check('"4.0 개막 · 전반 안나 진행 중"' in wu, "wu open dday")
check("공식 미공지" in sr and '"예정 시각 지남 · 공식 공지 확인 전"' in sr, "sr dday honesty")
check("18:59 전반 종료" in gi and "19:00 후반 시작" in gi, "gi dday labels")

js = r"""
function T(iso) { return new Date(iso).getTime(); }
function assertEq(got, want, msg) {
  if (got !== want) { console.error("FAIL " + msg + ": " + got + " != " + want); process.exit(1); }
}
"""
js += extract_fn(wu, "rel071") + "\n" + extract_fn(wu, "dayLabel071") + "\n"
js += extract_fn(wu, "checkKey071") + "\n"
js += r"""
assertEq(rel071(30 * 60000), '약 30분 뒤', 'rel mins');
assertEq(rel071(14 * 3600000), '약 14시간 뒤', 'rel hours');
assertEq(rel071(15 * 86400000), '약 15일 뒤', 'rel days');
assertEq(rel071(0), '지남', 'rel past');
assertEq(rel071(-1000), '지남', 'rel negative');
// 명조 4.0: 12-21 저녁 -> 내일 12:00 개막
assertEq(dayLabel071(T('2026-12-21T22:00:00+09:00'), T('2026-12-22T12:00:00+09:00')), '내일', 'wu dday tomorrow');
assertEq(dayLabel071(T('2026-12-22T06:00:00+09:00'), T('2026-12-22T12:00:00+09:00')), '오늘', 'wu dday today');
// 스타레일 4.8: 12-21 -> 12/23 (내일 아님, 날짜 표기)
assertEq(dayLabel071(T('2026-12-21T22:00:00+09:00'), T('2026-12-23T07:00:00+09:00')), '12/23', 'sr dday date');
assertEq(dayLabel071(T('2026-12-22T20:00:00+09:00'), T('2026-12-23T07:00:00+09:00')), '내일', 'sr dday tomorrow');
// 원신 전반 종료 1/5
assertEq(dayLabel071(T('2026-12-21T22:00:00+09:00'), T('2027-01-05T18:59:00+09:00')), '1/5', 'gi dday date');
// KST 자정 경계: UTC로는 같은 날이어도 KST 날짜가 다르면 내일
assertEq(dayLabel071(T('2026-12-21T23:30:00+09:00'), T('2026-12-22T00:30:00+09:00')), '내일', 'kst boundary');
assertEq(checkKey071('open'), 'wu_40check_v1:open', 'phase key');
console.log('HARNESS OK');
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js)
    name = f.name
r = subprocess.run(["node", name], capture_output=True, text=True)
check(r.returncode == 0 and "HARNESS OK" in r.stdout, f"node harness: {r.stdout} {r.stderr}")

print(f"{passed} passed, 0 failed")
