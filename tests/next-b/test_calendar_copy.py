"""next-b: 캘린더 일정 복사 — 소스에서 실제 함수를 추출해 node로 실행 검증."""
import pathlib, re, subprocess, tempfile, os

HTML = pathlib.Path(__file__).resolve().parents[2] / "site/extra/calendar/index.html"
S = HTML.read_text(encoding="utf-8")

def extract_fn(name):
    i = S.index(f"function {name}(")
    j = S.index("{", i); depth = 0
    for k in range(j, len(S)):
        if S[k] == "{": depth += 1
        elif S[k] == "}":
            depth -= 1
            if depth == 0:
                return S[i:k + 1]
    raise AssertionError(name)

def test_static_surface():
    assert 'data-copy-id="' in S and "일정 복사" in S
    assert ".ev .ev-copy{min-height:44px" in S          # 44px 터치 타깃
    assert 'id="cal-copy-note" role="status" aria-live="polite"' in S
    assert "navigator.clipboard.writeText" in S and "fallbackCopy" in S
    assert S.count('data-copy-id="') == 1               # 카드 한 곳에만 (중복 버튼 없음)

def test_copy_text_logic():
    fns = ["hasTime", "toDate", "kstParts", "kstKey", "hmStr", "weekdayLabel",
           "dayKeyOf", "eventFirstDay", "eventLastDay", "isMultiDay",
           "fullDateLabel", "copyTextFor"]
    js = 'var TZ="Asia/Seoul";\nvar GAMES={genshin:{label:"원신"}};\n'
    js += "\n".join(extract_fn(f) for f in fns)
    js += """
global.window = { location: { href: "https://example.test/calendar/#tab-list" } };
const cases = [
  {g:"genshin",title:"점검",start:"2026-12-31T07:00",end:"2026-12-31T12:00",note:"예상 5시간",src:"https://example.test/src"},
  {g:"genshin",title:"종일 일정",start:"2027-01-04"},
  {g:"genshin",title:"연말연시",start:"2026-12-31T23:00",end:"2027-01-02T01:00"},
];
console.log(cases.map(copyTextFor).join("\\n---\\n"));
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(js); fn = f.name
    try:
        r = subprocess.run(["node", fn], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(fn)
    assert r.returncode == 0, r.stderr
    out = r.stdout
    # 같은 날: 시작 전체 날짜 + 종료 시각만, 출처·페이지 URL 포함, 해시 제거
    assert "[원신] 점검" in out and "2026년 12월 31일" in out and "07:00 KST ~ 12:00 KST" in out
    assert "출처: https://example.test/src" in out
    assert "https://example.test/calendar/" in out and "#tab-list" not in out
    # 종일: 시각을 지어내지 않음
    assert "2027년 1월 4일" in out and "(시각 미공지)" in out
    # 연도 경계 다일: 종료일에도 연도 표기
    assert "2026년 12월 31일" in out and "~ 2027년 1월 2일" in out

if __name__ == "__main__":
    test_static_surface(); test_copy_text_logic(); print("OK calendar copy")
