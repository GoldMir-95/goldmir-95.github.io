# 124-A — 에버그린 가이드 2차 초안 5편 · Google Search Console/네이버 서치어드바이저 색인 누락 체크리스트 · config.json 점검

> 124-A · 2026-12-26 (KST) · Pickle
> 기준 `origin/source` **`95b1014f30880dfbe59691e417007196c70eb476`** (PR #211 통합 배포본) → 작업 브랜치 `feat/124a-evergreen-drafts-and-seo-checklist` (워크트리 `/workspace/work/124a-wt`)
> 이 작업은 **신규 3파일만 추가**합니다 — `data/drafts/124a-evergreen-guides-v2.json` · `docs/124a-evergreen-v2-and-seo-indexing-checklist.md` · `tests/124a/test_124a_evergreen_and_seo.py`.
> 기존 코드·데이터·`config.json`·`robots.txt`(=`scripts/build.py`)·`data/guides/*`·`dist/**` 미커밋, 열린 PR #212~#226 브랜치 무수정 → **충돌 파일 0건**. **Draft PR만 생성 · 병합·배포·`source` push 없음(무단 병합 금지)**, 1회 수행 후 종료.

---

## 0. 요약

1. **에버그린 가이드 2차 초안 5편(`status: draft`)** 을 `data/drafts/124a-evergreen-guides-v2.json` 에 작성했습니다. 5대 게임(메이플스토리·원신·붕괴: 스타레일·명조·실버 팰리스) 각 1편, 총 5편이며 기존 발행 가이드 28편(그중 102-A 에버그린 3편/9페이지 포함)과 slug·제목·주제가 겹치지 않습니다. `data/guides/`·`site/guides/` 에 넣지 않아 빌드·사이트맵·검색 색인 변동은 **0**입니다.
2. 각 초안에는 `slug` · `game` · `status: "draft"` · 3언어 `title` · 3언어 `meta_description`(≤160자) · 3언어 `target_keywords` · 3언어 `summary_3lines`(각 3줄) · `sections`(H2 + 핵심 표 포함, 5~6개) · `faq`(5문항, 3언어, FAQPage JSON-LD 변환 가능) · `related_tools` · `internal_links` · `source_refs`(공식 출처 포함) · `unverified`(미확인 한계)가 들어 있습니다.
3. **검색 콘솔 체크리스트·실측** — 빌드 산출물(`python3 scripts/build.py --clean`) 기준:
   - `dist/sitemap.xml` **155 URL**(중복 0 · 전부 `https://goldmir-95.github.io/` · lastmod 155/155 · hreflang 155/155 · 대상 파일 누락 0 · 초안/draft·`/api/`·404 유입 0). 구성: 허브 14 + 공개 도구 15 + `/codes/{genshin,wuwa,starrail}` 3 + 가이드 84(28편×3언어) + 가이드 목록 3 + 홈 3 + 언어별 정적 페이지 33 = 155.
   - HTML 162개 중 색인 가능 155개(색인 가능 HTML 집합 = sitemap 집합, canonical 155/155 자기 URL 일치) · noindex/리디렉트 6개(404 + 언어 루트로 보내는 바로가기 5개) · Google 소유확인 HTML 1개. JSON-LD 블록 162개 모두 JSON 파싱 성공.
   - `dist/robots.txt` = `User-agent: *` · `Allow: /` · `Sitemap: https://goldmir-95.github.io/sitemap.xml`. **`Disallow: /api/` 는 아직 없음** — 이를 추가하는 PR #215(120-C)가 열려 있으나 source 미병합이라, 이 PR(충돌 최소화 원칙)에서는 `robots.txt` 원문·`scripts/build.py` 를 수정하지 않고 현 상태를 기록합니다.
   - `config.json` — 필수 키·3언어 정상. `analytics.enabled=false` · `ga4_id=""` · `cloudflare_token=""` · `verification.google/naver/bing=""`(저장소에 측정 ID·인증 토큰 원문 없음). `verification.google_html_file="googlee88fcb860325bbc7"` → `dist/googlee88fcb860325bbc7.html` 생성 확인. GA4·네이버 소유확인 값은 `deploy-pages.yml` 이 `secrets.GA4_MEASUREMENT_ID`·`secrets.NAVER_SITE_VERIFICATION` 으로 `source` 배포 빌드에만 주입합니다. 기본 빌드 HTML에 `googletagmanager`·`naver-site-verification` 메타 **0건**.
4. **로그인 필요로 미확인**: Google Search Console·네이버 서치어드바이저의 실제 소유확인 승인 상태·사이트맵 제출 상태·색인 현황·수집 요청 결과는 콘솔 로그인 없이 확인할 수 없어 **“미확인”** 으로 분리했습니다(§7). 실측 트래픽 수치는 없습니다.
5. **검증**: `python3 scripts/build.py --clean` ✅ · `python3 scripts/check_build.py` 오류 0 · 경고 0 ✅ · `python3 tests/run_js_tests.py` ✅ · `pytest tests/124a/` ✅. 자세한 수치는 §4·§5.

---

## 1. 기준 상태와 산출물

| 항목 | 값 |
|---|---|
| 저장소 | `GoldMir-95/goldmir-95.github.io` |
| 기준 `origin/source` | `95b1014f30880dfbe59691e417007196c70eb476` (PR #211, 2026-12-25 20:59 KST) |
| 작업 브랜치 | `feat/124a-evergreen-drafts-and-seo-checklist` (별도 워크트리 `/workspace/work/124a-wt`) |
| 신규 파일 | `data/drafts/124a-evergreen-guides-v2.json` · `docs/124a-evergreen-v2-and-seo-indexing-checklist.md` · `tests/124a/test_124a_evergreen_and_seo.py` |
| 기존 파일 수정 | **0** (`config.json`·`scripts/build.py`·`robots.txt`·`data/guides/*`·`dist/**` 무수정) |
| 확인 시각 | 2026-12-26 03:xx~04:xx KST |
| 검증 환경 | Python 3.12 · pytest · quickjs(`tests/run_js_tests.py`) |
| 원격에 남긴 것 | 본 브랜치 push 와 Draft PR 1건뿐. **병합·배포 없음** |

---

## 2. 열린 PR과의 충돌 점검 (파일 교집합 0)

- 이 PR의 신규 3파일은 열린 PR #212~#226 어느 것의 변경 파일 목록에도 없습니다(2026-12-26 KST `gh pr view <n> --json files` 대조).
  - #212 `BUGS.md`·`CHANGELOG.md`·`HANDOFF.md`·`docs/119b*`·`scripts/build.py`·CSS·JS·`tests/119b` / #213 `scripts/check_build.py`·CSS·`tests/119c` / #214 `data/apps.json`·허브 HTML·`nexa-shared-data.js`·`tests/064·094a·095a·099a·107a·111a·117a·118a·119a` / #215 `scripts/build.py`·`tests/120c` / #216 `docs/120b*`·CSS·JS·`tests/120b` / #217 `data/schemas/*`·`scripts/cms_cache_sim.py`·`supabase/analytics.sql`·`tests/120a` / #218 `tests/121c` / #219 `tests/122c` / #220 `data/game-data/silver-palace/{missions,puzzle-guides}.json`·`docs/097a`·`docs/121a*`·`scripts/missions_integrity_report.py`·`tests/097a·121a` / #221 `CHANGELOG.md`·`HANDOFF.md`·`docs/121-125b*`·CSS·`tests/121_125b` / #222 `tests/123c` / #223 `data/guides/ananta-combat-damage-basics.json`·`tests/124c` / #224 `docs/122a*`·`supabase/*`·`tests/113a·122a` / #225 `tests/125c` / #226 `docs/123a*`·`docs/BRAND-DOMAIN-AUDIT.md`·`scripts/four_games_integrity_audit.py`·`site/extra/{arc-raiders,lol}/index.html`·`tests/123a`·`tests/m1c-arc`.
- 특히 **121-A(#220)** 와의 중복 회피: 121-A 는 실버 팰리스 `puzzle-guides.json`(자물쇠·회중시계 퍼즐 6종)과 `missions.json` 별칭 확장을 다룹니다. 이 초안의 실버 팰리스 편은 **퍼즐 정답·자물쇠/회중시계 풀이를 다루지 않고**, 초반 병목 임무(명성 20 정신적 돌파·사고 실험 5번 방·The Dead 17:00 조건·스토리 장면 순서)만 다룹니다.
- **#223(124-C)** 는 `data/guides/ananta-combat-damage-basics.json` 을 수정합니다. 이 PR은 `data/guides/*` 를 수정하지 않습니다.
- **#215(120-C)** 는 `robots.txt` 에 `Disallow: /api/` 를 추가하는 `scripts/build.py` 변경입니다. 이 PR은 같은 파일을 수정하지 않고 현 상태만 기록합니다(§5.2).

---

## 3. 에버그린 가이드 2차 초안 5편 (`status: draft`)

> 위치: `data/drafts/124a-evergreen-guides-v2.json` (스키마 `nexa-evergreen-guide-drafts-v2`, `wired_into_build: false`, `reference_date_kst: "2026-12-26"`).
> **발행 전 초안**이며 `data/guides/`·`site/guides/`·`dist/` 사이트맵에 반영되지 않습니다.

| # | slug | 게임 | 제목(ko) | 대상 키워드(ko) | 관련 도구 | 확인된 공식 출처 |
|---|---|---|---|---|---|---|
| 1 | `maplestory-starforce-15-22-guide` | maplestory | 메이플스토리 스타포스 15~22성 확률과 순서 | 스타포스 확률·15성 22성·파괴확률·파괴방지·스타캐치·순서 | `/maplestory/starforce-calculator/` · `/maplestory/boss-crystal-calculator/` · `#tab-starforce` | `maplestory.nexon.com/news/update/767`(1.2.401 확률표) · `News/Notice/133192`(스타캐치 1.05배) |
| 2 | `genshin-wish-pity-guide` | genshin | 원신 기원 천장·반천장·별빛 포착 정리 | 원신 천장·반천장·기원 확률·별빛 포착·무기 천장·원석 계산 | `/genshin/pity-calculator/` · `/genshin/resin-calculator/` · `/genshin/elemental-reactions/` · `#tab-guide` | `genshin.hoyoverse.com/ko/news/public`(7.3 공시) · `detail/125274`(별빛 포착) · HoYoverse 고객센터 기원 보장 문서 |
| 3 | `starrail-relic-lightcone-priority-guide` | starrail | 붕괴: 스타레일 유물·광추 육성 우선순위 | 스타레일 유물 우선순위·광추·육성 순서·주옵션·속도 134·개척력 300 | `/starrail/trailblaze-power-calculator/` · `/starrail/warp-calculator/` · `#tab-endgame` · `#tab-roster` | `hsr.hoyoverse.com/ko-kr/news/public`(4.8 공시) · HoYoverse 고객센터 천장 문서 · HoYoLAB `21174438`(예비 개척력) |
| 4 | `wuwa-astrite-echo-routine-guide` | wuwa | 명조 별의 소리 수급과 에코 주옵션 루틴 | 명조 별의 소리·수급·웨이브플레이트·에코 주옵션·일일 루틴·역경의 탑 | `/wuwa/waveplate-calculator/` · `/wuwa/convene-calculator/` · `#tab-routine` · `#tab-tower` | `wutheringwaves.kurogames.com/en/main/news/detail/758`(Convene Details) · 공식 KR 뉴스 |
| 5 | `silver-palace-early-blockers-guide` | silver-palace | 실버 팰리스 초반 막히는 지점 — 명성 20·사고 실험 5번 방 | 실버 팰리스 공략·막힘·명성 20·정신적 돌파·사고 실험·The Dead | `#tab-search` · `#tab-board` · `#tab-routine` | `silverpalace.elementagames.com/en-us/newsDetail?id=388`(12-24 수정사항·최적화) |

### 3.1 주제 선정 근거 (기존 발행물과 중복 없음)

- 기존 `data/guides/*.json` 28편을 전수 확인했습니다. 102-A 에버그린 3편/9페이지(`lol-aram-mayhem-augment-guide`, `maplestory-weekly-boss-crystal-guide`, `genshin-starrail-wuwa-stamina-routine-guide`)와 주제가 겹치지 않습니다.
- **메이플스토리**: 기존 `maplestory-weekly-boss-crystal-guide`(결정석 수익)와 달리 **스타포스 15~22성 확률·옵션·순서**만 다룹니다(도구 `/maplestory/starforce-calculator/` 의 설명 가이드).
- **원신**: 기존 공유 체력 가이드(퓨어 레진 강조)와 달리 **기원 천장·반천장·별빛 포착·무기 기원**을 다룹니다(도구 `/genshin/pity-calculator/` 의 설명 가이드).
- **붕괴: 스타레일**: 공유 체력 가이드의 개척력 회복 비교와 달리 **광추·유물 육성 순서·역할별 주옵션·4.7 T0 빌드 예시**가 중심입니다.
- **명조**: 공유 체력 가이드의 세 게임 비교와 달리 **별의 소리 수급처·역경의 탑 4주 800·에코 4-3-3-1-1 주옵션**을 다룹니다.
- **실버 팰리스**: 기존 18편(초반 육성 루트·일일 루틴·사고 실험 공략 등)은 “첫 주 순서”, “활력 240 소모”, “사고 실험 10방 공략”이 각각 있습니다. 이 초안은 **막히는 조건과 해결(명성 20 정신적 돌파·사고 실험 5번 방 두 팀·The Dead 17:00·스토리 18장면 고정 순서)** 만 표로 묶고, 121-A 의 자물쇠·회중시계 퍼즐 풀이는 넣지 않았습니다.

### 3.2 초안별 필수 필드 충족

모든 초안에 다음이 3언어(`ko`/`en`/`zh-Hant`)로 들어 있습니다: `title` · `meta_description`(160자 이내) · `target_keywords` · `summary_3lines`(3줄) · `sections`(H2 `title` + `blocks`, 표 최소 1개) · `faq`(5문항 `q`/`a`) · `related_tools` · `internal_links` · `source_refs` · `unverified` 및 `limits` 섹션. `status` 는 5편 모두 `"draft"` 입니다.

- **공식·비공식 경계**: 공식 공시·공지에서 확인한 수치(`official`)와 커뮤니티 표·계산기 모델(`official: false`)을 문서 본문·`source_refs.kind`·`unverified` 로 분리했습니다. 추측 수치는 본문에 단정하지 않았습니다(소프트 천장·기대값 등은 “커뮤니티 추정/계산 모델”로 표기).
- **내부 링크 유효성**: `related_tools`·`internal_links` 의 모든 URL 은 실제로 빌드된 허브(`/maplestory/` 등 14종) · 공개 도구 15종(`/genshin/pity-calculator/` 등) · 발행 가이드(`/ko/guides/...`) · 허브 앵커(`#tab-guide`, `#tab-routine`, `#tab-search`, `#tab-board`, `#tab-endgame`, `#tab-roster`, `#tab-starforce`, `#tab-tower`, `#tab-guide`)만 가리키며, 테스트가 `site/extra/<hub>/index.html` 의 `id` 와 `dist/` 파일 존재를 확인합니다. 미발행 초안을 링크하는 곳은 0건입니다.

### 3.3 발행(promotion) 전 체크리스트

1. `data/drafts/124a-evergreen-guides-v2.json` 의 해당 편을 `data/guides/<slug>.json` 으로 옮긴다.
2. `Guide` 클래스 필수 필드를 채운다: `published_at`·`updated_at`(YYYY-MM-DD), `tags`, `summary`(`{ko,en,zh-Hant}` 각 **1개 문자열** — `summary_3lines` 3줄을 합쳐 160자 이내 권장), `sources`(`[{url,label,verified_at}]` — `source_refs` 의 공식·커뮤니티 출처를 옮김, `internal` 은 제외 가능).
3. `sections[].blocks` 는 `p`·`h3`·`note`·`list`/`ul`/`ol`·`table` 만 지원합니다(현 초안 전부 이 타입). `section.id` 는 소문자·숫자·하이픈.
4. `data/tool-pages.json` 의 해당 도구 항목 `guides` 배열에 slug 를 연결하면 가이드 → 도구 동선(108-B)이 자동으로 붙는다(선택).
5. 발행 직전에 `source_refs` 의 공식 URL·확인일을 다시 확인하고, 버전이 바뀐 수치(예: 스타레일 4.8 신규 캐릭터, 원신 7.3 후반 기원)는 갱신한다.
6. `python3 scripts/build.py --clean` → `python3 scripts/check_build.py` → `python3 tests/run_js_tests.py` → `pytest tests/124a/` → 사이트맵에 `/<lang>/guides/<slug>/` 3개가 추가됐는지 확인.
7. `status`·`meta_description`·`target_keywords`·`related_tools`·`internal_links`·`unverified` 는 초안 전용 메타로 남아 있어도 `Guide` 가 읽지 않는다(무시됨).

---

## 4. Google Search Console & 네이버 서치어드바이저 색인 누락 체크리스트

> 아래 “NEXA 현재 상태”는 2026-12-26 KST 이 워크트리에서 `python3 scripts/build.py --clean` 으로 만든 `dist/` 와 `config.json` 실측입니다. 콘솔 화면은 로그인 필요라 확인하지 못했습니다(§7).

### 4.1 색인 누락 흔한 원인 — 점검표

| # | 점검 항목 | 흔한 원인(색인 누락 사유) | 확인 방법 | NEXA 현재 상태(2026-12-26 빌드) |
|---|---|---|---|---|
| 1 | `robots.txt` 차단 | `Disallow: /` 또는 경로 차단 → “robots.txt에 의해 차단됨” | GSC URL 검사 > robots.txt 테스트, robots.txt 보고서 / 네이버 서치어드바이저 수집 요청 전 robots 확인 | `User-agent: *` · `Allow: /` · `Sitemap: https://goldmir-95.github.io/sitemap.xml`. **`Disallow: /api/` 는 아직 없음(PR #215 미병합)** — 허브·가이드·도구를 막는 규칙 0 |
| 2 | `noindex` 메타 | robots 메타·헤더 `noindex` → “noindex 태그로 인해 차단됨” | GSC URL 검사 > 색인 생성 가능 여부, 페이지 HTML `<meta name="robots">` | noindex/리디렉트 HTML 6개(404 + 루트·출시 전 바로가기 5개). 색인 가능 155개 HTML 중 noindex 0 · 사이트맵 noindex 유입 0 |
| 3 | `canonical` 불일치 | canonical 이 다른 URL(예: 언어 루트·http·끝 슬래시 없음)을 가리켜 “중복 페이지, Google에서 다른 URL 선택” | GSC URL 검사 > canonical, 페이지 소스 | 색인 가능 155개 HTML 모두 canonical **정확히 1개**, sitemap `loc` 과 100% 자기 일치(불일치 0) |
| 4 | `hreflang`·언어별 URL | 언어별 URL(ko/en/zh-hant)의 상호 대체 링크 누락·오류 | GSC 국제 타겟팅 보고서, sitemap `xhtml:link` | sitemap 155/155 URL 에 `xhtml:link rel="alternate"`(self 포함). 가이드·홈·정적 페이지는 hreflang self 링크 일치 |
| 5 | 리디렉트·404·soft 404 | 리디렉트 체인/루프, 404·soft 404, 대소문자 경로 | GSC 페이지 색인 보고서의 “찾을 수 없음(404)”·“리디렉트가 포함된 페이지” | 404.html 은 noindex·사이트맵 제외. 바로가기 5개는 언어 루트로 리디렉트(meta refresh)되고 사이트맵 제외. 사이트맵 대상 파일 누락 0 |
| 6 | `sitemap.xml` 미제출·형식 오류 | 사이트맵 미제출, XML 오류, lastmod 누락, 미발행 URL 유입 | GSC 사이트맵 보고서 / 네이버 사이트맵 제출 현황 | 155 URL · 중복 0 · 도메인 불일치 0 · lastmod 155/155 · `https://goldmir-95.github.io/` 밖 0 · `/draft`·`/api/`·404 0 |
| 7 | 30일 이상 미크롤링 | “발견됨 - 현재 색인이 생성되지 않음”(크롤 대기·크롤 예산), “크롤링됨 - 현재 색인이 생성되지 않음”(품질·중복 판단) | GSC 페이지 색인 보고서 사유별 URL, URL 검사 > 크롤링·마지막 크롤링 | 확인 불가(콘솔 로그인 필요). 이번 초안은 `status: draft` 이며 발행 전이므로 색인 대상이 아님 |
| 8 | 크롤러 접근성·봇 차단 | CDN/WAF·호스팅이 Googlebot·Yeti(네이버) 를 차단, 5xx | GSC 크롤 통계·URL 검사 `robots.txt 테스트`, 서버 로그 | GitHub Pages 공개 정적 호스팅 · 공개 URL 200(이전 114-A 실측). 이번 작업은 외부 URL 재측정 없음 |
| 9 | 중복·얇은 콘텐츠 | 같은 내용의 언어별·태그별 페이지, 본문 부족 → “중복 페이지”, “품질이 낮은 콘텐츠” | GSC 페이지 색인 사유, 콘텐츠 품질 점검 | 가이드는 1편=1 URL×3언어(hreflang). 에버그린 초안은 FAQ·표·공식 출처를 포함해 발행 전 검수 |
| 10 | URL 매개변수·대소문자 | `?utm=` 등 매개변수 URL·대문자 경로가 별도 페이지로 색인 | GSC URL 매개변수 도구, sitemap | 정적 경로·소문자 slug 만 사용, 사이트맵 155 URL 에 매개변수 0 |
| 11 | 소유확인·속성 불일치 | URL 접두어(`https://goldmir-95.github.io/`) vs 도메인 속성 혼동, 소유확인 값 누락 | GSC 소유 확인 상태 / 네이버 소유확인(HTML 메타·HTML 파일·DNS) | Google HTML 파일 `googlee88fcb860325bbc7.html` 생성 확인(53바이트). 메타 `naver-site-verification`·`google-site-verification` 은 기본 빌드 0건, 배포 시크릿 주입 |
| 12 | 수동 조치·보안 문제 | 스팸·해킹·수동 조치 → 사이트 전체 색인 제외 | GSC “보안 및 수동 조치” 보고서 / 네이버 수집 제한 | 확인 불가(콘솔 로그인 필요) |
| 13 | GA4·분석 태그 | 측정 ID 미주입, 동의 전 전송 | GSC·GA4 실시간 보고서 | 저장소 기본 빌드는 `analytics.enabled=false`·`ga4_id=""`(GA4 로더 0건). `source` 배포 빌드에서만 워크플로 시크릿 주입 |

### 4.2 Google Search Console — 운영 점검 순서 (로그인 후)

1. **속성·소유확인**: 속성 유형(URL 접두어 `https://goldmir-95.github.io/` 권장)과 소유확인 상태 확인. HTML 파일은 `dist/googlee88fcb860325bbc7.html` 로 이미 생성됨.
2. **사이트맵 보고서**: `https://goldmir-95.github.io/sitemap.xml` 제출 여부, “검색된 페이지 수 155”와 상태 “성공” 확인.
3. **페이지 색인 생성 보고서**: 사유별(크롤링됨-색인 안 됨 / 발견됨-색인 안 됨 / 중복 페이지 / noindex / robots 차단 / 404 / 리디렉트) URL 을 이번 체크리스트 §4.1 과 대조.
4. **URL 검사**: 색인 누락 대표 URL 3~5개(홈 `/ko/`, 허브 1개, 도구 1개 `/genshin/pity-calculator/`, 가이드 1개 `/ko/guides/genshin-starrail-wuwa-stamina-routine-guide/`)로 색인 생성 가능 여부·canonical·사용자 선언 canonical·크롤링된 페이지·마지막 크롤링 확인 → 필요 시 “색인 생성 요청”.
5. **개선사항·Core Web Vitals·수동 조치·보안 문제** 확인.

### 4.3 네이버 서치어드바이저 — 운영 점검 순서 (로그인 후)

1. **사이트 등록·소유확인**: 사이트 주소 등록 후 소유확인(HTML 메타 `naver-site-verification` 값은 `secrets.NAVER_SITE_VERIFICATION` → 배포 빌드에만 주입).
2. **요청 > 사이트맵 제출**: `sitemap.xml` 제출·처리 결과 확인.
3. **요청 > 수집 요청**: 새 글·허브 URL 수집 요청(1일 한도·중복 요청 주의).
4. **현황 > 색인 현황·수집 현황**: 색인된 URL·제외 URL 확인. 제외 사유(robots.txt 차단·noindex·리디렉트·중복·404)를 §4.1 과 대조.
5. **검색 노출 현황·사이트 진단**: 사이트 최적화 진단 항목(타이틀·메타·헤딩·이미지 alt 등) 확인.

### 4.4 색인 누락이 보일 때의 대응 우선순위

1. `robots.txt`·`noindex`·`canonical` — 코드/설정으로 바로 고칠 수 있음(현재 0건).
2. `sitemap.xml` 제출·`lastmod` — URL 이 정상인지부터 확인(현재 155/155 정상).
3. 404·리디렉트 체인 — 깨진 내부 링크 0 인지 `check_build.py` 로 확인.
4. “발견됨-색인 안 됨 / 크롤링됨-색인 안 됨” — 내부 링크 보강·콘텐츠 품질·발행 후 URL 검사로 색인 요청.
5. 30일 이상 미크롤링 — 사이트맵 재제출·수집 요청, 내부 링크·사이트 권위 개선.

---

## 5. 실측 결과 (2026-12-26 KST, `dist/` 빌드 산출물)

### 5.1 `dist/sitemap.xml`

| 항목 | 측정값 |
|---|---|
| URL 수 | **155** |
| 중복 URL | 0 |
| 도메인 불일치(`https://goldmir-95.github.io/` 밖) | 0 |
| `lastmod` 누락·형식 오류 | 0 / 155 |
| hreflang(`xhtml:link`) 없는 URL | 0 / 155 (self 링크 포함) |
| 대상 파일 누락 | 0 |
| 초안(`status: draft`)·`/api/`·404 유입 | 0 |
| 구성 | 허브 14 · 공개 도구 15 · `/codes/{genshin,wuwa,starrail}` 3 · 가이드 84(28×3언어) · 가이드 목록 3 · 홈 3 · 언어별 정적 페이지 33 = **155** |
| 공개 도구 15/15 포함 | ✅ (`data/tool-pages.json` 의 `status=published` 15종) |
| 가이드 84/84 포함 | ✅ (`data/guides/*.json` 28편 × ko·en·zh-hant) |
| 허브 14/14 포함 | ✅ (`data/apps.json` 14개) |

### 5.2 `dist/robots.txt`

```text
User-agent: *
Allow: /
Disallow: /api/          ← 현재 source 빌드에는 없음 (PR #215 미병합)
Sitemap: https://goldmir-95.github.io/sitemap.xml
```

- 실측 원문은 `User-agent: *` · `Allow: /` · 빈 줄 · `Sitemap: https://goldmir-95.github.io/sitemap.xml` **3줄(74바이트)** 이며 **`Disallow: /api/` 는 아직 없습니다**.
- `/api/` 차단은 열린 **PR #215(120-C)** 가 `scripts/build.py` 의 `build_robots()` 를 고쳐 추가합니다. 이 PR은 충돌 최소화를 위해 같은 파일을 수정하지 않았고, 테스트는 “Disallow 가 있으면 `/api/` 만”, “없으면 문서에 PR #215·미병합 기록” 을 검증합니다. PR #215 병합 후에는 `Disallow: /api/` 가 자동으로 붙습니다.
- `Sitemap` 지시문 도메인 = `config.json.site_origin` 과 일치합니다.

### 5.3 `config.json` 점검표

| 키 | 값(민감값 제외) | 판정 |
|---|---|---|
| `site_name` / `site_origin` / `base_path` | `NEXA` / `https://goldmir-95.github.io` / `""` | 정상 (sitemap·robots 도메인과 일치) |
| `contact_email` | 공개 문의 주소(형식 정상) | 정상 |
| `default_language` / `languages` / `lang_slugs` | `en` / `[ko,en,zh-Hant]` / `ko·en·zh-hant` | 정상 |
| `registry_path` / `search_index_path` / `og_image_path` | `data/registry.json` / `/assets/data/search.json` / `/assets/img/og-default.png` | 파일 존재·경로 정상 |
| `analytics.enabled` / `analytics.ga4_id` | `false` / `""` | 정상 — 저장소 기본값 꺼짐, 운영은 배포 시크릿 주입 |
| `analytics.cloudflare_token` | `""` | 정상(비어 있음) |
| `verification.google` / `naver` / `bing` | `""` / `""` / `""` | 정상 — 인증 토큰 원문 저장소 미기재 |
| `verification.google_html_file` | `googlee88fcb860325bbc7` | 정상 — `dist/googlee88fcb860325bbc7.html`(53바이트) 생성, 내용 `google-site-verification: googlee88fcb860325bbc7.html` |
| `adsense.client` / `enabled` | 공개 게시자 ID(`ca-pub-…16자리`) / `true` | 정상 — `dist/ads.txt` 에 같은 ID 생성 |
| `_notes` | 설명 텍스트 | 정상 |

- **민감값 노출 점검**: 저장소 `config.json`·빌드 HTML·이 문서 어디에도 GA4 측정 ID 원문·네이버/구글/빙 소유확인 토큰 원문이 없습니다. `analytics.ga4_id`·`verification.*` 는 빈 문자열이며, `deploy-pages.yml` 이 `source` 배포 빌드에서만 `secrets.GA4_MEASUREMENT_ID` → `NEXA_GA4_ID`, `secrets.NAVER_SITE_VERIFICATION` → `NEXA_NAVER_SITE_VERIFICATION` 으로 주입합니다.
- **기본 빌드 태그 부재 확인**: HTML 162개 전체에서 `googletagmanager` 0건 · `naver-site-verification` 0건 · `__NEXA_ANALYTICS_CONFIGURED__` 0건.

### 5.4 HTML·색인 정합성

| 항목 | 측정값 |
|---|---|
| HTML 파일 | **162** = 색인 가능 155 + noindex/리디렉트 6 + Google 소유확인 1 |
| noindex/리디렉트 6 | `404.html` + 언어 루트로 보내는 바로가기 5(`index.html`, `ananta/`, `dednet/`, `gta-6/`, `palworld-mobile/`) |
| canonical | 색인 가능 155/155 정확히 1개·자기 URL 일치(불일치 0) |
| sitemap ↔ 색인 가능 HTML | 완전 일치(양방향 차집합 0) |
| JSON-LD | 블록 162개 모두 JSON 파싱 성공(오류 0) |
| noindex 페이지 사이트맵 유입 | 0 |

---

## 6. 신규 테스트 `tests/124a/test_124a_evergreen_and_seo.py`

- `pytest tests/124a/` 로 실행. **14개 테스트**로 다음을 검증합니다.
  - 초안 메타(스키마·5대 게임·`status: draft`) · slug 고유성·기존 28편과 비충돌 · 초안이 `build.py`/`check_build.py`·`dist` 사이트맵에 연결되지 않음
  - 3언어 제목 길이(ko≤40·en≤60·zh-Hant≤30) · `meta_description` 40~160자 · `summary_3lines` 정확히 3줄 · `target_keywords` 4~8개
  - `sections` H2·허용 블록 타입·표(≥2열·≥3행·열 수 일치)·3언어 완전성·`limits`(미확인/한계) 섹션
  - `faq` 3~5문항 · 질문 중복 0 · FAQPage JSON-LD 변환(`@context schema.org`, `@type FAQPage`, `Question`/`Answer`)과 직렬화 왕복
  - `related_tools`·`internal_links` 대상 실재성(허브·공개 도구·발행 가이드·허브 앵커 id·`dist` 파일)
  - `source_refs`(https·고유·kind enum·공식 호스트·확인일) · `unverified` 한계
  - 체크리스트 문서 필수 항목·측정값·초안 slug 수록
  - `config.json` 필수 키·3언어·민감값 미기재·워크플로 시크릿 이름
  - `dist/` 있을 때: `robots.txt` Sitemap 지시문·`/api/` 상태, `sitemap.xml` 155 URL·중복 0·published 전용·허브 14/15도구/84가이드, canonical·noindex·hreflang·JSON-LD, 기본 빌드 GA4/네이버 메타 0건·Google 소유확인 HTML·`ads.txt`

---

## 7. 미확인 항목 (로그인 필요 — 이 작업에서 확인하지 않음)

| 구분 | 미확인 내용 |
|---|---|
| Google Search Console | 속성 등록·소유확인 승인 상태, `sitemap.xml` 제출·처리 상태, 페이지 색인 생성 보고서 사유 분포(30일 이상 미크롤링 등), URL 검사 결과, Core Web Vitals, 수동 조치·보안 문제 |
| 네이버 서치어드바이저 | 사이트 등록·소유확인 상태, 사이트맵 제출·수집 요청 한도 소진 여부, 색인 현황·수집 현황(제외 사유), 검색 노출 현황·사이트 진단 |
| GA4 | 실시간·DebugView 수신 여부, 속성 설정(시간대·데이터 보관·내부 트래픽 필터) |
| 실제 트래픽·검색량 | 키워드 도구·서치 콘솔 검색량 미연결 → 월간 검색량·노출 수치는 **미확인(추정 금지)** |
| 외부 URL 상태 | 이번 작업에서는 외부 URL HTTP 재측정을 하지 않음(계획서 출처 URL 의 200/403 상태는 이전 작업 2026-12-24~25 기록 기준) |

---

## 8. 재현 명령

```bash
cd /workspace/work/124a-wt
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 tests/run_js_tests.py
python3 -m pytest tests/124a/ -v
```

## 9. 변경 파일

| 파일 | 종류 | 내용 |
|---|---|---|
| `data/drafts/124a-evergreen-guides-v2.json` | 신규 | 에버그린 가이드 2차 초안 5편(3언어·FAQ·표·출처·미확인) |
| `docs/124a-evergreen-v2-and-seo-indexing-checklist.md` | 신규 | 이 문서 — 초안 요약·발행 체크리스트·GSC/네이버 색인 누락 체크리스트·config/robots/sitemap 실측 |
| `tests/124a/test_124a_evergreen_and_seo.py` | 신규 | 초안 스키마·FAQPage JSON-LD·내부 링크·config/sitemap/robots 정합성 회귀 테스트 |
| 그 밖 | **없음** | 기존 코드·데이터·`config.json`·`dist/**`·워크플로 수정 0 |
