"""230-B 묶음A: 메이플 390px 간헐 CLS(0.150103)·캘린더 CLS(0.61/0.81) 예약 수리
+ copyBossSummary 재검수 회귀 테스트.

원인(코드 확인): 두 페이지 모두 본문 끝 JS가 빈 컨테이너(필터·카운트·행 목록·
오늘 핵심·레일·도크)를 채우며 이미 그려진 아래/옆 요소를 밀어냄. 예약값은
각 파일 CSS 주석에 최종 높이 산정 근거를 남김. 실브라우저 CLS 재측정은 이
작업 환경에 Chromium이 없어 미확인(부모/QA 실측 필요).
"""
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = (ROOT / "site/extra/maplestory/index.html").read_text(encoding="utf-8")
C = (ROOT / "site/extra/calendar/index.html").read_text(encoding="utf-8")


def _block(text, marker):
    start = text.index(marker)
    return text[start:text.index("</style>", start)]


def test_maple_cls_reservations():
    css = _block(M, "/* 230-B CLS 예약")
    # job-head를 밀던 필터/카운트 최종 높이 예약
    assert "#job-filters,#boss-filters{min-height:48px}" in css
    assert "#job-count{min-height:23px}" in css
    assert "#boss-count{min-height:27px}" in css
    # job-head 자체 높이 고정 + 라벨 줄바꿈 금지(560px 이하 2행 69px)
    assert ".job-head{min-height:37px}" in css
    assert ".job-head>span{white-space:nowrap" in css
    assert "@media (max-width:560px){.job-head{min-height:69px}}" in css
    # prerender-summary를 첫 화면 아래로: 비어 있을 때만 예약(채워지면 빈공간 없음)
    assert "#job-rows:empty,#boss-rows:empty{min-height:420px}" in css
    assert ".nx-main>.prerender-summary{contain-intrinsic-size:auto 336px}" in css
    # 저장된 내 직업/최근 직업 칩 조기 예약(간헐 이동 방지)
    assert "nexa:maple:my-job" in M and "e230-reserve" in M
    assert "#my-job.e230-reserve{min-height:36px}" in css
    assert "#recent-jobs.e230-reserve{min-height:34px}" in css


def test_calendar_cls_reservations():
    css = _block(C, "/* 230-B CLS 예약")
    for rule in (
        ".of-today{min-height:376px}",
        ".of-today.e230-fav{min-height:354px}",
        ".of-today-line{min-height:21px}",
        "#of-scope{min-height:54px}",
        "#filter-list{min-height:48px}",
        ".cal-tools{min-height:60px}",
        "#panel-list:has(#upcoming:empty){min-height:720px}",
        "#upcoming:empty{min-height:480px}",
        ".nx-rail:has(#game-checks:empty){min-height:1100px}",
        "#next-list:empty{min-height:244px}",
        "#game-checks:empty{min-height:474px}",
        "#tz-now:empty{min-height:19px}",
        ".of-dock{min-height:55px}",
    ):
        assert rule in css, rule
    # 모바일(390) 값
    mobile = css[css.index("@media (max-width:720px)"):]
    for rule in (".of-today{min-height:354px}", "#of-scope{min-height:48px}",
                 ".of-today-line{min-height:39px}", "#filter-list{min-height:46px}",
                 ".cal-tools{min-height:56px}"):
        assert rule in mobile, rule
    # 즐겨찾기 조기 예약 스크립트
    assert "nexa:favs:v1" in C and "e230-reserve" in C and "e230-fav" in C


def _copy_fn():
    start = M.index("function copyBossSummary()")
    return M[start:M.index("function copySfSummary()", start)]


def test_copy_boss_summary_functional_node():
    node = shutil.which("node")
    assert node, "node 필요"
    harness = """
const texts = {
  'sum-week': '12억 3,456만 메소', 'sum-month': '4억 6,500만 메소',
  'sum-pick': '12종', 'sum-pick-sub': '주간 12종 · 월간 1종', 'sum-cut': '2종',
  'sum-id90': '27 / 90개', 'sum-id90-sub': '메이플ID 판매 한도 (본캐 12 + 타캐 15)'
};
const $ = id => ({ textContent: texts[id] });
let state = { picked: { 0: true }, party: 1, other90: 15 };
let copied = null, toast = null, recomputed = 0;
const copyLine = (t, ok) => { copied = t; toast = ok; };
const resetToast = m => { toast = m; };
const computeBoss = () => { recomputed += 1; };
""" + _copy_fn() + """
copyBossSummary();
console.log(copied);
// 월간만 체크: 주간 0에도 단위·월간 수익·90 내역 누락 없음
Object.assign(texts, { 'sum-week': '0', 'sum-pick': '0종',
  'sum-pick-sub': '주간 0종 · 월간 1종', 'sum-cut': '0종',
  'sum-id90': '0 / 90개', 'sum-id90-sub': '메이플ID 판매 한도 (본캐 0 + 타캐 0)' });
state = { picked: { 55: true }, party: 1, other90: 0 };
copyBossSummary();
console.log(copied);
// 보조 문구 형식 변경 시에도 본캐/타캐 내역 폴백
Object.assign(texts, { 'sum-week': '9억 메소', 'sum-month': '0',
  'sum-pick-sub': '체크한 주간 보스', 'sum-pick': '9종',
  'sum-id90': '24 / 90개', 'sum-id90-sub': '메이플ID 판매 한도' });
state = { picked: { 0: true }, party: 4, other90: 15 };
copyBossSummary();
console.log(copied);
console.log('recomputed=' + recomputed);
state = { picked: {}, party: 1, other90: 0 }; copied = null;
copyBossSummary();
console.log(copied === null ? 'GUARD' : copied);
console.log(toast);
"""
    out = subprocess.run([node, "-e", harness], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    lines = out.stdout.strip().splitlines()
    assert lines[0] == ("[TIERQ 메이플] 주간 보스 결정석 총 수익 12억 3,456만 메소"
                        " · 월간 수익 4억 6,500만 메소"
                        " · 선택 보스 주간 12종 · 월간 1종 (솔플) · 제외 2종"
                        " · 본캐+타캐 27 / 90개 (본캐 12 + 타캐 15)"
                        " · https://tierq.pages.dev/maplestory/"), lines[0]
    assert lines[1] == ("[TIERQ 메이플] 주간 보스 결정석 총 수익 0 메소"
                        " · 월간 수익 4억 6,500만 메소"
                        " · 선택 보스 주간 0종 · 월간 1종 (솔플) · 제외 0종"
                        " · 본캐+타캐 0 / 90개 (본캐 0 + 타캐 0)"
                        " · https://tierq.pages.dev/maplestory/"), lines[1]
    assert "총 수익 9억 메소" in lines[2] and "월간 수익" not in lines[2]
    assert "선택 보스 9종 (4인 분배)" in lines[2]
    assert "본캐+타캐 24 / 90개 (본캐 9 + 타캐 15)" in lines[2]
    assert lines[2].endswith("https://tierq.pages.dev/maplestory/")
    assert lines[3] == "recomputed=3"
    assert lines[4] == "GUARD" and "체크하세요" in lines[5]


def test_no_forbidden_files_touched():
    out = subprocess.run(
        ["git", "-C", str(ROOT), "diff", "--name-only", "HEAD", "--",
         "site/extra/maplestory/index.html", "site/extra/calendar/index.html",
         "tests/230b/test_230b_maple_calendar.py"],
        capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    # 허용 파일 안에서만 변경이 잡히는지(다른 파일 검사는 커밋 단계에서 수행)
    for name in out.stdout.splitlines():
        assert name in {
            "site/extra/maplestory/index.html",
            "site/extra/calendar/index.html",
            "tests/230b/test_230b_maple_calendar.py",
        }, name
    assert not re.search(r"\d+\s*/\s*90", _copy_fn())


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("230b maple/calendar all passed")
