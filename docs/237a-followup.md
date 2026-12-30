# 237-A 후속 메모 — `PR #407` 병합 후 `tests/151a` 2줄 정리 · 남은 확인 과제

> 237-A · 2026-12-30 KST · Draft PR(`feat/237a-tests-and-silver-palace-recount`, base `source` `3db8ba5d`)

## 1. `PR #407`(235-A) 병합 후 즉시 제거할 diff — `tests/151a/test_151a_ops_auth_profile.py`

237-A 는 `PR #407` 을 merge 하지 않는다(파일 교집합 0 원칙). 그래서 `test_real_repo_dist_if_present` 는 빌드 산출물로 허용 목록을 분기한다:

- 지금(`source` `3db8ba5d`): 루트 `/` 가 색인 기준선이면서 `sitemap.xml` 에 없고 `/ko/` 와 description 이 같아 잔여 2건(`indexable_missing_from_sitemap(<origin>/)` · `description_duplicate(index.html, ko/index.html)`)만 허용.
- `PR #407` 병합 후: `scripts/build.py` 가 루트 description 을 분리하고 `<loc>{origin}/</loc>` 를 sitemap 에 넣으므로 `root_in_sitemap == True` → 허용 목록이 자동으로 **0건**이 되어 오류 0건을 요구한다(그때까지 테스트와 CI 는 이미 초록).

병합 뒤에는 분기 줄 2개를 아래처럼 고정값으로 바꿔 분기를 없앤다(테스트 동작 변화 없음 · 허용 목록 2→0 상수화):

```diff
--- a/tests/151a/test_151a_ops_auth_profile.py
+++ b/tests/151a/test_151a_ops_auth_profile.py
@@
-        sitemap_text = (dist / "sitemap.xml").read_text(encoding="utf-8")
-        root_in_sitemap = f"<loc>{origin}/</loc>" in sitemap_text
-        allow_root_gap = 1 if not root_in_sitemap else 0
+        allow_root_gap = 0  # PR #407(235-A) 병합으로 루트 sitemap 누락·description 중복 2건 해소 — 허용 0
         errs = [f for f in report["findings"] if f["severity"] == "error"]
```

- 함께 정리하면 좋은 것: 위 주석의 "미병합(현재 source)이면 … `#407 병합 후(root_in_sitemap)에는`" 문단을 "허용 0건" 한 줄로 줄인다.
- 확인 명령: `python3 scripts/build.py --clean && python3 -m pytest tests/151a -q` → 실빌드에서 `errors 0` · `index_missing_static 0` · `description_duplicate 0`.
- **반영 완료(238-A, 2026-12-30)**: PR #409 병합(`7cec0cbc`, #407 포함) 후 위 2줄 정리를 그대로 반영했다 — `tests/151a` 는 `allow_root_gap = 0` 고정이고 `root_in_sitemap` 분기가 없다(tests/237a 도 함께 정합).

## 2. 237-A 가 남긴 확인 과제

1. **실버 팰리스 공식 사이트** — `silverpalace.elementagames.com` 은 JS 렌더라 수치 정적 확인 불가. 탐험 가이드 수치는 비공식 tooltip.gg(2026-12-30) 기준이고, 나머지 출처 6곳은 `verified_at` 2026-12-15 유지.
2. **`silver-palace-equipment-build-guide`(228-A 우선순위 1순위)** — Prydwen Implements(2026-12-08)·Game8 전체 임플리먼트(2026-12-18 갱신) 열람은 성공(충돌 없음)했으나 전수 대조·날짜 갱신은 다음 차수. Game8 은 가이드 소스 라벨의 "(2026-12-15 갱신)" 보다 페이지 갱신일이 뒤(12-18).
3. **`new-releases-2027`(우선순위 2순위)** — 다음 차수 공식 출처 재확인 대상.
4. **`docs/193a-seo-ctr-pack.md` · `tests/193a/seo_top30_snapshot.json`** — 193-A SEO 스냅샷의 가이드 요약 desc 인용(1,044·7,045)은 과거 감사 기록으로 남겨 두었다. 스냅샷을 다시 만들 때 새 요약(1,037·7,145)이 들어간다.
5. **콜드/웜 기준(`tests/175a`)** — 콜드 `< 300ms`(캐시 리셋 직후 11소스 로드 + 색인) / 웜 `< 100ms` 분리. 실측 콜드 ~85ms · 웜 0.4~3ms(Node 22 · 902항목).
