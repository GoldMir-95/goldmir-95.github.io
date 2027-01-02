# 267-A — 자동화 고도화(신선도 D-3 예고·updated 갱신 후보·TFT SSOT 연결) + LoL Match-V5 요약

> TIERQ 마스터 지시서 273차 · 2027-01-02 KST · 기준 `origin/source` `bf2cf48641a76ddbb04999ada5147a29d0efed5c`
> 브랜치 `feat/267a-automation-048-and-lol-matches` · Draft PR 전용(병합·실배포 없음)
> 회귀 테스트 `tests/267a/` · `tests/048/test_auto_refresh.py`

## 1. Queue 1 — 자동화·`tests/048` 청산

### 1.1 `scripts/auto_refresh.py`
- **D-3 사전 신선도 예고**: `data/apps.json` 의 허브(§`sts2` 포함)가 18~20일 경과하면 `level:"info"` · `category:"hub-updated-pre"` 경고를 낸다. 21일 초과의 기존 `warn` 전에 공식 뉴스로 `updated` 를 갱신할 수 있게 미리 알린다.
  - info 는 `needs_review()` · `--strict` · `WARNINGS=` · `summary_counts().warnings` 에서 제외 — **CI 비차단**. 보고서에는 `[정보]` 로 표시하고 `INFO=` 건수를 따로 출력한다.
- **`updated` 갱신 후보**: `patch_scan_detailed()` 가 공식 뉴스/버전 소스(Data Dragon·Steam 공식·HTTP 버전 소스)를 확인했는데 패치 변동이 없으면 `renewal_candidates`(info · `updated-candidate`)로 남긴다. 보고서의 "apps.json updated 갱신 후보" 절과 `--json-out` 의 `renewal_candidates` 에 들어가며, 조치 필요(`NEEDS_REVIEW`)와 분리된다 — 21일 경과로 CI 가 갑자기 깨지는 사고를 예방한다.
  - 하위 호환: `patch_detections_detailed()` 2-튜플 래퍼와 기존 `notes`/`actionable` 키 순서는 그대로다.

### 1.2 `scripts/refresh_tft_live.py --with-ssot-fill`
- `--with-ssot-fill` (기본 `False` — 기존 호출과 100% 하위 호환) 을 켜면 수집(`sync_tft_meta.py --write`) 직후 `scripts/refresh_tft_ssot_fill.py --json`(오프라인 실행이면 `--offline`)을 같은 흐름에서 실행하고, 이어서 델타→오늘자 스냅샷→`tft-live-meta.json` 을 만든다. 3시간 TFT 자동 갱신 크론(`/workspace/work/tierq-246a-tft-live-cron.patch`)과 265-A SSOT 보강을 단일 실행으로 연결하는 옵션이다.
- 실패 시 SSOT 스크립트가 rc≠0 이거나 `ok:false` 면 `RefreshError` — 이 실행에서 바뀔 수 있는 `data/tft/meta.json` · `meta-deltas.json` · `tft-live-meta.json` · 오늘자 스냅샷 · SSOT 스냅샷(fill·grades)을 시작 전 바이트로 모두 되돌린다(기존 데이터 보존).
- `--build-only` 와 함께 쓰면 수집이 없으므로 SSOT 보강은 생략한다. 요약 JSON 에는 옵션을 켰을 때만 `ssot_fill` 키가 붙는다.

### 1.3 `tests/048/test_auto_refresh.py`
- 261-A 쿠폰 SSOT 갱신으로 노후해진 기대값 2건(`real data future demotes dated codes`, `cli reports moved`)을 **현행 SSOT 에서 만료일을 유도**하는 방식으로 청산했다(옛 실버 코드·고정 개수 하드코딩 제거).
- pytest 수집이 가능하도록 `test_*` 함수 + `main()` + `if __name__ == "__main__":` 래핑으로 정리 — `pytest tests/048` ALL GREEN, 직접 실행(`python3 tests/048/test_auto_refresh.py`)도 동일.

## 2. Queue 2 — LoL 전적검색 Match-V5 어댑터

- 신규 `nextjs-app/src/lib/riot-lol-matches.ts`
  - `getLolRecentMatches()`: `RIOT_API_KEY` 가 있을 때만 `GET https://{regional}.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?start=0&count=N`(N=5~10, 기본 10) → `GET /lol/match/v5/matches/{matchId}` 상세를 조회해 요청한 소환사 참가자 행만 요약한다(챔피언·승패·K/D/A·KDA·큐·종료 시각·길이).
  - `aggregateMatchSummaries()`: 승/패/승률·평균 KDA·주력 챔피언(최다 출전, 동률은 승리→이름순)·챔피언별 전적.
  - 5분 서버 메모리 캐시(TTL 300초 · 최대 200항목). 상세 1건 실패는 그 판만 빼고 `note` 에 건수를 남긴다(추측 0 · PUUID·API 키 미노출).
  - `getLolSummonerWithMatches()`: 247-A `getLolSummoner()` 결과에 키가 있을 때만 `matches` · `match_summary` · `match_status` · `match_note` 를 더한다. Match-V5 실패(429 등)는 소환사·랭크 200 응답을 깨지 않고 빈 목록 + `match_status` 로 정직하게 표시한다.
- `nextjs-app/src/lib/riot-lol.ts`: 내부 전용 `riotPuuid`(응답 payload 에는 넣지 않음)와 `riotGetJson` export 만 추가 — 247-A `LolSummonerPayload` 계약 필드 불변.
- `nextjs-app/src/app/api/lol/summoner/route.ts`: `getLolSummonerWithMatches()` 로 교체. **`RIOT_API_KEY` 미설정 시 기존 `{ ok:true, configured:false, ... }` 페이로드를 한 글자도 바꾸지 않고 그대로** 돌려준다(가짜 전적 0건 · `matches` 키 없음).

## 3. 검증

| 항목 | 결과 |
|---|---|
| `python3 -m pytest tests/048 -q` | 4 passed |
| `python3 -m pytest tests/267a -q` | 10 passed |
| `node --experimental-strip-types tests/267a/lol_matches_node_test.mjs` | 8 passed |
| `node --experimental-strip-types tests/247a/lol_summoner_node_test.mjs` | 6 passed (247-A 하위 호환) |
| `TZ=UTC python3 scripts/build.py --clean` | rc 0 |
| `TZ=UTC python3 scripts/check_build.py` | 오류 0 · 경고 0 (콘텐츠 페이지 123 · HTML 162) |
| `python3 scripts/auto_refresh.py --dry-run` | `WARNINGS=0 URGENT=0 NEEDS_REVIEW=0 CANDIDATES=3 INFO=1` |
| `site/static/js/nexa-shared-data.js` sha256 | `f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1` 불변 |
| `nextjs-app` `tsc --noEmit` / `npm run build` | rc 0 / rc 0 (Next.js 16.5.3 · `/api/lol/summoner` ƒ 라우트 포함) |

- `pytest tests/048 tests/267a tests/265a tests/264a tests/247a` 합계: **59 passed** (node v22.14.0 로 247a·267a 하네스 포함 실행).
- node/npm 환경: 셸 PATH 에 없던 node v22.14.0(`/workspace/tools/node/bin`)을 명시하고, `nextjs-app/node_modules` 는 기존 247-A 작업본 의존성을 하드링크 복사해 `tsc --noEmit`·`npm run build` 를 실행했다(네트워크 설치 없음). 빌드 산출물(`.next`, `.generated-search-data`, `dist`)은 커밋하지 않았다.

## 4. 참고

- Modifications out of scope avoided: `nexa-chrome.css`, `data/pages.json`, `site/extra/**`, `nexa-shared-data.js`, `tests/258b/**`, `tests/259b/**`, `.github/workflows/**`, `dist/**`, `BUGS.md`, `CHANGELOG.md`, `HANDOFF.md` 는 수정·커밋하지 않았다.
