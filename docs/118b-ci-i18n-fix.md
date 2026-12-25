# 118-B PR #205/#206 CI 실패 수정 (2026-12-25)

- 원인: 116-B 스냅샷의 scripts/build.py가 search.empty_cta.*·search.empty_pii·guides.tools·toolpage.guides* i18n 키를 참조하지만 data/i18n.json에 키가 없어 빌드가 `i18n 키가 없습니다`로 종료됐다. 로컬 통합 트리에는 키가 있어 로컬 검증은 통과했던 것.
- 수정: data/i18n.json에 누락 키 7종을 ko/en/zh-Hant로 추가. 코드·동작 무변경.
- 기준: 117-B(feat/117b-home-favs-recent-chips) 위 stacked. 병합·배포 안 함, Draft PR.
- 검증: GitHub Actions Build and test (build --clean · check_build · run_js_tests) + tests/118b.
