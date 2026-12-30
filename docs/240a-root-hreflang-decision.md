# 240-A — 루트 `/` hreflang 처리 결정 메모

> 240-A · 2026-12-30 KST · 기준 `origin/source` `0732027f`
> 이 문서는 **비교 기록만** 남긴다. `scripts/build.py` 수정 0건(루트 `x-default` 재설계는 미실행).
> **241-A 확정(2026-12-30)**: 결론 — **현행 `H10 info` 영구 유지 확정 (241차 재오픈 방지)**. `scripts/build.py` 루트 `x-default` 전용 재설계는 다시 열지 않는다.

## 1. 현재 상태 (실빌드 실측)

- `dist/index.html`(루트 `/`): `<html lang="ko">` · canonical `https://tierq.pages.dev/` · hreflang `ko`→`/ko/`, `en`→`/en/`, `zh-Hant`→`/zh-hant/`, `x-default`→`/`(자기 자신).
- 언어 허브 3종(`/ko/`·`/en/`·`/zh-hant/`)은 셋만으로 서로를 대칭 묶음으로 가리키고 `x-default`=`/en/` 이며, 루트 `/` 를 되가리키지 않는다(220-A 허브 구조).
- 그래서 `scripts/audit_seo_schema_rich.py` 는 루트의 **H3**(자기 언어 hreflang `ko` 가 canonical `/` 와 다름) · **H6**(대체 집합이 `en/`·`ko/`·`zh-hant/` 와 다름)를 error 가 아닌 **info H10 1건**으로 기록하고, `scripts/audit_seo_indexing.py` 도 루트→허브 링크를 info `html.hreflang_root_portal_links` 로만 기록한다.
- 실빌드 `python3 scripts/audit_seo_schema_rich.py --json` → `status pass · errors 0 · warnings 0 · infos 3 · exit_code 0` (H10 findings 1건).

## 2. 5줄 비교 — 현행 H10 info 유지 vs `build.py` 루트 `x-default` 전용 재설계

1. **현행 유지(권고)** — 장점: 코드 변경 0 · `errors 0 · warnings 0 · exit 0` 유지 · sitemap↔HTML hreflang **560 일치** · 루트→언어 허브 3종 크롤 경로 신호 보존 · 방문자 언어 이동(브라우저 언어 리다이렉트) 불변. 단점: 루트 H3·H6 모순이 H10 info 1건(+ indexing info)으로 상시 기록된다.
2. **SEO 영향(현행)** — Google 은 `x-default` 를 언어 미지정 대체본으로 읽는다. 루트가 `x-default`=`/` 이면서 `ko`→`/ko/`·`en`→`/en/`·`zh-Hant`→`/zh-hant/` 를 선언해 루트→허브 대체 신호가 살아 있고, H10 은 error 가 아니라 색인을 막지 않는다(색인·순위 개선 효과는 미실측 — 단정하지 않음).
3. **`build.py` 루트 `x-default` 전용 재설계** — 루트 헤드의 `ko`/`en`/`zh-Hant` alternate 를 빼고 `x-default`→`/` 하나만 남기며, sitemap 루트 `<xhtml:link>` 4개도 같은 모양으로 줄여야 한다(둘을 따로 바꾸면 `sitemap.alternate_html_mismatch` warning). 장점: H3/H6 예외·H10 info 소멸 · 규칙 예외 없는 상태. 단점: `build.py`(`build_root`·`build_sitemap`) 동시 수정 · hreflang 수 560→556 변동으로 `tests/113a`(560) · `tests/151a` · `tests/174a` · `tests/237a` 스냅샷 ripple · 루트→`/ko/` 대체 신호 상실.
4. **SEO 영향(재설계 시)** — 루트는 별도 hreflang 클러스터가 되어 `/ko/` 와의 언어 묶음이 끊긴다. 루트는 이미 `lang="ko"`·자기 canonical `/` 이라 색인은 유지되지만, `x-default` 백업 역할이 약해져 `/en/`·`/zh-hant/` 로의 대체 신호도 약해질 수 있다(개선 확인된 근거 없음).
5. **결론** — 이번 `240-A` 는 **현행 유지(H10 info)**. `info` 는 통과를 막지 않고 `errors 0 · warnings 0 · exit 0` 이다. `build.py` 루트 재설계는 빌드 구조와 스냅샷 5종을 건드리는 별도 차수 결정 사항이라 **수정하지 않는다**. 241-A에서 **현행 `H10 info` 영구 유지 확정(241차 재오픈 방지)**.

## 3. 재현

```bash
python3 scripts/build.py --clean
python3 scripts/audit_seo_schema_rich.py --json | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['summary'] if 'summary' in d else {k:d[k] for k in ('status','errors','warnings','infos','exit_code')}); print([f['rule'] for f in d['findings']])"
python3 -m pytest tests/113a tests/174a tests/237a -q
```
