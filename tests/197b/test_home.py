"""197-B 묶음3: 홈 배지 DOM 마운트 · og:description 말줄임 제거 · 검색 0건 TOP5 칩."""
import pathlib, re, sys
R = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "scripts"))
import build as builder  # noqa: E402

build_py = (R / "scripts/build.py").read_text()
hub = (R / "site/static/js/hub.js").read_text()
search = (R / "site/static/js/search.js").read_text()
css = (R / "site/static/css/nexa-home-dark.css").read_text()

# 1) 배지: build가 DOM을 만들고 hub.js가 채운다 (타일 부활 금지)
assert "data-home-codes-badge" in build_py and "nh-nav-badge" in build_py
assert 'data-badge-unused=' in build_py and 'data-badge-zero=' in build_py
assert "hub.tool.codes.badge" in build_py
assert "nh-tool--codes" not in build_py  # check_build 금지 타일 유지
assert 'querySelectorAll("[data-home-codes-badge]")' in hub
assert ".nh-nav-badge" in css

# 2) og:description 말줄임 … 제거
assert 'description[:109].rstrip() + "…"' not in build_py
assert 'rstrip(",·—-") + "…"' not in build_py
md = builder.Site.meta_description
long_no_sentence = " ".join(["긴설명"] * 60)          # 문장 경계 없음
out = md(long_no_sentence, 110)
assert "…" not in out and len(out) <= 110, out
out160 = md(long_no_sentence)
assert "…" not in out160 and len(out160) <= 160
assert md("짧은 설명입니다.") == "짧은 설명입니다."

# 3) 검색 0건 TOP5 칩: 빈 결과 박스 안, data-popular 5개·순위·재검색 핸들러 연결
assert "SearchEmptyTop5" in search and "data-empty-top5" in search
assert "popular.slice(0, 5)" in search
assert "popular.length && !large" in search  # chips 영역 인기 중복 방지

# 빌드 산출물 있으면 /ko/ 실측 (없으면 소스 검증만)
ko = R / "dist/ko/index.html"
if ko.exists():
    html = ko.read_text()
    if "nh-nav-badge" in html:  # 197-B 반영 빌드일 때만
        assert html.count("data-home-codes-badge") == 1
        og = re.search(r'property="og:description" content="([^"]*)"', html).group(1)
        assert "…" not in og and len(og) <= 110, og
print("197b home ok")
