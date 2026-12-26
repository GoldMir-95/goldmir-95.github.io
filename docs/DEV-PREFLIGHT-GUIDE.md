# NEXA 작업자 빠른 시작 & 실수 방지 가이드 (`DEV-PREFLIGHT-GUIDE`)

다음 작업자(AI · 개발자)가 저장소 구조를 빠르게 파악하고, **반복 결함·충돌·토큰 낭비 없이** 바로 안전하게 PR을 제출하기 위한 1페이지 기준서입니다.

---

## 1. 작업 시작 전 30초 체크
```bash
REPO_URL=https://github.com/GoldMir-95/goldmir-95.github.io.git
git fetch "$REPO_URL" source
gh pr list --repo GoldMir-95/goldmir-95.github.io --state open --limit 20
git checkout -b <feat|fix|perf|docs>/<작업명> FETCH_HEAD
```
- **배포 기준 브랜치**: `source` (`main`=`5ca217a`는 롤백 아카이브 — 직접 push 금지).
- **수정 금지**: `dist/**` (빌드 산출물), `.github/workflows/*` (승인 없이 수정 금지).

---

## 2. 커밋 전 1줄 필수 검증 (`scripts/preflight.py`)
```bash
python3 scripts/preflight.py --restore-dist
```
아래 5단계 + 금지 파일 스테이징 검사를 한 번에 실행하고, 통과 시 `dist/`를 자동 원복합니다:
1. `python3 scripts/build.py --clean`
2. `python3 scripts/check_build.py` (오류 0 · 경고 0)
3. `python3 -W error tests/run_js_tests.py`
4. `python3 tests/verify_images.py` (오류 0 · 경고 0)
5. `python3 tests/verify_site_quality.py` (중복 ID · `noopener` · `console.log` · `onerror` 가드 · `1fr` 점검)

> 신규/수정 파일에 엄격 기준까지 적용하려면 `python3 scripts/preflight.py --restore-dist --strict-quality` 사용.

---

## 3. 자주 발생하는 5대 회귀 패턴 & 예방 규칙

| # | 실수 패턴 | 실제 장애 사례 | 올바른 패턴 |
|---|---|---|---|
| 1 | `onerror="this.parentNode.outerHTML=..."` | 이미지 실패 시 `parentNode` null로 `pageerror` 80+건 (PR `#240`/`#284`) | `if(this.parentNode&&window.__fn){...}` 가드 + `escAttr()` 필수 |
| 2 | `grid-template-columns: 1fr` (단독 `1fr`) | 360·390px에서 긴 텍스트/표가 컬럼을 밀어 가로 스크롤 발생 | `minmax(0, 1fr)` 사용 (PR `#286`) |
| 3 | 빈 컨테이너·후행 `insertBefore(firstChild)` | `/tft/`·`/my/`·`/calendar/`·독립 도구에서 `CLS 0.13~0.81` 발생 | 컨테이너 `min-height` + `contain: layout style` 예약, 후행 배너는 `appendChild` |
| 4 | `.of-mygames` 초기 빈 상태 노출 후 접힘 | JS 실행 전 빈 카드가 그려졌다 사라지며 본문 상단 점프 (`CLS 0.20+`) | `.of-mygames:has(.of-empty), .of-mygames:has(.of-games:empty) { display: none; }` |
| 5 | `dist/` 수정본이 함께 `git add` 됨 | 다음 빌드에서 덮어써지고 대규모 PR 충돌 발생 | `scripts/preflight.py --restore-dist` 실행 후 원본 파일만 `git add` |

---

## 4. UI 수정 시 브라우저 검수 기준
- **폭**: `360px` / `390px` / `1280px` × **다크·라이트 양테마**
- **통과 기준**: `scrollWidth <= clientWidth` (오버플로 0px), `CLS < 0.1`, `LCP < 2.5s`, `pageerror 0건`, 깨진 이미지 `0건`.
