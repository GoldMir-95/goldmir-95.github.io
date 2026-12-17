# NEXA 이미지 시스템 (업무 016-A · 2026-12-17)

게임 허브의 캐릭터·몬스터·아이템·스킬·대표 이미지를 한 규칙으로 다루기 위한 공통 모듈입니다.
핵심 원칙은 **"사용 허가가 확인된 자산만 실제 이미지로 쓰고, 나머지는 자체 제작 SVG 초상으로 그린다"** 입니다.

## 구성

| 파일 | 역할 |
|---|---|
| `data/image-registry.json` | **이미지 사용 조건의 단일 출처.** 게임별 정책 근거 URL·확인일·허가 상태·저장 방식·대상 수 |
| `site/static/css/nexa-image-system.css` | 초상·미디어 박스 규격(비율·크기·모바일 390px·고지 문구) |
| `site/static/js/nexa-image-system.js` | 렌더러 `window.NXS` (초상 생성, 이미지+폴백, 실패 자동 대체, 선언형 바인딩) |
| `tests/verify_images.py` | 레지스트리·허브·외부 호스트·`<img>` 속성·대표 이미지 규격 자동 검사 |

빌드(`scripts/build.py`)는 `site/static` 을 그대로 `dist/assets` 로 복사하므로 **build.py 수정 없이** 배포됩니다.
허브는 `<head>` 에서 CSS·JS 를 한 줄씩 불러오고, `<html data-nxs-game="<slug>">` 로 자기 게임을 밝힙니다.

## 허브에서 쓰는 법

```js
// 1) 자체 제작 초상 (허가 없음·미확인 게임)
NXS.portrait({ name: c.ko, color: el.color, emblem: c.el, role: c.role, rarity: c.r, size: 'md' });
//   size: xs(22) sm(32) md(40) lg(56) xl(76) · round:true → 원형 · cls 로 기존 프레임 클래스 추가

// 2) 허용된 실제 이미지 + 실패 시 초상 폴백
NXS.media({ src: 'https://ddragon.leagueoflegends.com/...png', name: '애쉬', emblem: 'sword',
            width: 52, height: 52, ratio: '1 / 1', alt: '애쉬' });

// 3) 선언형 (JS 를 새로 쓰지 않고 마크업만으로)
<span class="nxs nxs--md" data-nxs-portrait data-nxs-name="히유키"
      data-nxs-el="glacio" data-nxs-auto="1"></span>
```

- **실패 대체**: `NXS.media` 는 초상을 항상 먼저 깔아 두고 그 위에 `<img>` 를 올립니다. 실패하면 `NXS.fail` 이 이미지만 숨깁니다.
  허브가 직접 그리는 `<img>`(예: LoL 챔피언·아이템)는 문서 캡처 리스너(`NXS.autoFail`)가 같은 자리에 초상을 그려 넣습니다.
- **규격**: 초상 1:1, 대표 이미지 16:9(720×405 webp), `loading="lazy"` · `decoding="async"` · `width`/`height` 명시.
  CSS 에서 `aspect-ratio` 로 박스를 먼저 잡으므로 CLS(레이아웃 밀림)가 없습니다.

## 새 캐릭터·새 게임을 추가할 때

1. `data/image-registry.json` 의 `games.<slug>.assets[]` 에 자산을 적습니다.
   - `storage`: `cdn_direct`(허용 CDN) / `local_self_made`(자체 제작 파일) / `generated_svg`(런타임 초상)
   - `status`: `approved` · `policy_conditional_pending_registration` · `not_permitted` · `unknown` · `self_made`
   - `source.page_url`(정책·출처 페이지) · `policy.checked_at`(확인일)은 필수입니다.
2. 허브에서 `NXS.portrait(...)` 또는 `NXS.media(...)` 로 그립니다. 캐릭터 데이터만 늘리면 초상은 자동으로 생성됩니다.
3. `python3 tests/verify_images.py` 로 검사합니다. 실패하면 배포하지 않습니다.

## 게임별 판정 (2026-12-17 확인)

| 게임 | 실제 이미지 | 근거 요약 |
|---|---|---|
| LoL · TFT | **Data Dragon 사용 중**(조건부) | Riot은 Data Dragon·Press Kit만 허용, 보일러플레이트 상시 게시·제품 등록 후 광고 수익화 가능. `source` 푸터에 보일러플레이트 게시됨 / 포털 등록은 미제출 |
| 포켓몬 챔피언스 | 자체 SVG | 가이드라인은 **비영리** 영상·스크린샷만, 캐릭터 일러스트 추출·배포 금지. 지원 페이지도 IP 사용을 말림 |
| 명조 | 자체 SVG | 2차 창작은 비영리 한정, **공식 소재 직접 복사·트레이스 금지** |
| 원신 · 스타레일 | 자체 SVG | HoYoverse 팬 콘텐츠는 **비상업 개인 이용**, 수익은 지정 파트너 프로그램만 |
| 실버 팰리스 | 자체 SVG | 비영리 한정 + §4(1) 공식 자료 직접 복사 금지 + §4(3) 타 플랫폼 홍보 금지 |
| 메이플스토리 | 자체 SVG | 넥슨 IP 가이드: UGC 비영리 한정(영상 플랫폼 광고만 예외), 웹 서비스는 개별 문의 |
| StS2 · 아크 레이더스 | 자체 SVG | 웹 서비스 사용에 대한 문면 없음(=근거 없음) |
| ANANTA · 팰월드 모바일 · DED.NET · GTA 6 | 대표 이미지만 자체 제작 | 상업·광고 사용 금지 문면 |

> "공식 사이트나 API에서 이미지에 접근할 수 있다"는 사실은 사용 허가가 아닙니다.
> PokeAPI·StarRailRes·enka.network·CommunityDragon·Fandom 같은 제3자·미러 호스트는 쓰지 않습니다(`hosts.blocked`).

## 검사

```bash
python3 scripts/build.py --clean
python3 scripts/check_build.py            # 오류 0 · 경고 0
python3 -W error tests/run_js_tests.py
python3 tests/verify_codes_b19.py
python3 tests/verify_images.py            # 이 시스템 전용 검사 (오류 0 · 경고 0)
```

브라우저 검증(390px·1280px)은 작업 산출물 `work/task-016a/browser_check.py` 로 수행합니다.
광고·외부 CDN 요청을 끊은 상태(오프라인 상당)에서도 초상 대체 UI 가 그려지고, 콘솔 오류·가로 스크롤·깨진 이미지가 0건이어야 합니다.
