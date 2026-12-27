# 171-A — Tauri v2 오버레이 패키징 스펙 완결 · 패치/핫픽스 웹훅 델타 풀 파이프라인 시뮬레이터

- **작업 번호**: NEXA `171-A` (Issue #32 · 피클 담당)
- **기준 `source`**: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`
- **작업 브랜치**: `feat/171a-tauri-v2-spec-and-webhook-sim` → Draft PR(base `source`)만 생성 · **병합·운영 배포·PR close 없음**
- **허용 영역**: `overlay-app/desktop/**`, `scripts/simulate_patch_webhook.py`, `tests/171a/**`, `docs/171a-*`
- **무수정**: `site/**` · `data/**` · `scripts/build.py` · `nextjs-app/**` · `overlay-app/ui/**` · `overlay-app/api/generated/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`
- **상태**: 스펙·시뮬레이터·테스트 완료. Rust 툴체인이 없는 환경이라 `cargo build`/실기 측정·실제 서명은 **미실행·미검증**(아래 4장).

## 산출물

| 구분 | 경로 | 비고 |
|---|---|---|
| Tauri v2 설정(호환 확장) | `overlay-app/desktop/tauri.conf.json` | 152-A 필드 전부 보존 + 패키징 메타·아이콘·NSIS·업데이터 아티팩트 |
| Tauri CLI 진입 설정(심볼릭 링크 복원) | `overlay-app/desktop/src-tauri/tauri.conf.json` → `../tauri.conf.json` | 152-A 문서 계약. 통합본에서 일반 파일로 바뀌어 실패하던 `tests/152a` 1건 해소 |
| 단축키·투명도 계약 | `overlay-app/desktop/shortcuts.json` | 신규 |
| 업데이터 매니페스트 JSON Schema | `overlay-app/desktop/updater-manifest.schema.json` | 신규 · JSON Schema 2020-12 |
| 클라이언트 계약 확장 | `overlay-app/desktop/overlay-client-contract.json` | `settings`(투명도 영속) · `offline_fallback.cache_validation` · `packaging` · `delta_webhook` |
| 앱 아이콘 5종 | `overlay-app/desktop/src-tauri/icons/{32x32.png,128x128.png,128x128@2x.png,icon.ico,icon.png}` | NEXA 로고(`nexa-logo-a-icon.png`)에서 생성 · PNG 32/128/256/512 + ICO 16~256 |
| Rust 골격 주석 | `overlay-app/desktop/src-tauri/src/main.rs` | 코드 변경 0 — `shortcuts.json`·투명도 저장 위치 안내 주석만 추가 |
| 웹훅 델타 시뮬레이터 | `scripts/simulate_patch_webhook.py` | 신규 · `--json` · Exit 0 = 전 시나리오 PASS |
| 회귀 테스트 | `tests/171a/test_171a_desktop_packaging.py` · `tests/171a/test_171a_webhook_simulator.py` | 신규 |
| 문서 | `docs/171a-tauri-v2-packaging-and-webhook-simulator.md` | 이 문서 |

---

## 1. `overlay-app/desktop/` Tauri v2 패키징 완결

### 1.1 `tauri.conf.json` — 152-A 호환 확장

Tauri v2 스키마(`https://schema.tauri.app/config/2`)의 키만 사용한다. 152-A 가 검증한 핵심 값은 **하나도 바꾸지 않았다**.

| 항목 | 값 |
|---|---|
| 기본 | `productName: NEXA Overlay` · `mainBinaryName: nexa-overlay` · `identifier: com.nexa.overlay` · `version: 0.1.0` |
| 창(`overlay`) | **360×520**(min=max=360×520) · `resizable:false` · `maximizable:false` · `minimizable:false` · `decorations:false` · `shadow:false` · `center:true` |
| Always-on-Top | `alwaysOnTop:true` · `alwaysOnBottom:false` · `visibleOnAllWorkspaces:true` · `skipTaskbar:true` |
| 투명·포커스 보호 | `transparent:true` · `focus:false` · `visible:false` · `dragDropEnabled:false` · `devtools:false` · `zoomHotkeysEnabled:false` |
| 프런트엔드 | `frontendDist:"../ui"`(146-B `overlay-app/ui`) · `devUrl:http://localhost:1420` · `withGlobalTauri:false` |
| CSP | 152-A 와 동일 · `connect-src 'self' https://goldmir-95.github.io` · `freezePrototype:true` · capabilities `["default"]` |
| 번들 대상 | `["nsis","deb","appimage"]` · `webviewInstallMode:{"type":"skip"}`(WebView2 번들 제외 → 크기 예산) |
| 패키징 메타 | `publisher:"NEXA"` · `copyright:"© 2026 NEXA"` · `homepage:"https://goldmir-95.github.io/"` · `license:"UNLICENSED"` |
| 업데이터 아티팩트 | `createUpdaterArtifacts:true` — 빌드 시 `.sig`(minisign) 생성. 개인키는 `TAURI_SIGNING_PRIVATE_KEY` 환경변수로만(커밋 금지) |
| Windows NSIS | `installMode:"currentUser"` · `languages:["Korean","English"]` · `displayLanguageSelector:false` · `compression:"lzma"` · `installerIcon/uninstallerIcon:"icons/icon.ico"` · `startMenuFolder:"NEXA"` · `allowDowngrades:false` |
| Linux | `deb.depends:[]` · `appimage.bundleMediaFramework:false` |
| 아이콘 | `["icons/32x32.png","icons/128x128.png","icons/128x128@2x.png","icons/icon.ico","icons/icon.png"]` — 5종 모두 실제 파일 존재·치수 확인 |

**예산 목표 스펙(설계 기준 · 실측은 미검증)**

| 항목 | 목표 | 구현 근거 |
|---|---|---|
| 바이너리 | **< 15MB** = 15,728,640 B | 시스템 WebView2/WebKitGTK · `webviewInstallMode:skip` · `Cargo.toml` `[profile.release]` `opt-level="z"`·`lto=true`·`codegen-units=1`·`panic="abort"`·`strip=true` · Electron/Chromium·tokio·reqwest·shell/fs 플러그인 없음 |
| 상주 메모리 | **< 80MB** = 83,886,080 B | WebView 1개 · `devtools:false` · UI 는 이벤트 기반(폴링/rAF 없음) · `overlay-app/ui` 40KB 예산 |
| 유휴 CPU | ≤ 1% | 이벤트 기반 UI · 폴링 60초(숨김 시 중지) · 저사양 모드 |
| 창 | **360×520** · Always-on-Top · 투명 | 위 창 설정 |

> **업데이터 런타임 플러그인은 넣지 않았다.** `tauri-plugin-updater` 는 HTTP 스택(reqwest/tokio)을 끌어와 152-A `test_cargo_toml_size_budget` 의 금지 의존성(`tokio`·`reqwest`)과 <15MB/<80MB 예산에 정면으로 충돌한다. 이번 범위는 **릴리스 아티팩트 계약**(`createUpdaterArtifacts:true` + `updater-manifest.schema.json`)까지이고, 앱 안에서 업데이트를 확인·설치하는 클라이언트 연결은 다음 승인 사항으로 남긴다(4장).

`tests/152a::test_tauri_conf_symlink_for_cli` 가 기대하는 `src-tauri/tauri.conf.json → ../tauri.conf.json` 심볼릭 링크를 복원했다. 기준 `source` 에서는 같은 내용의 일반 파일(100644)로 들어가 있어 152-A 테스트 1건이 실패하던 상태였고, 171-A 의 허용 영역(`overlay-app/desktop/**`) 안에서 고쳤다 — `pytest tests/152a/` **36 passed**.

### 1.2 `shortcuts.json` — 전역·로컬 단축키 + 투명도 영속 저장

`overlay-app/desktop/shortcuts.json` 은 선언 계약이고, 실제 등록은 `src-tauri/src/main.rs`, 로컬 단축키·투명도 저장은 `overlay-app/ui/overlay.js` 가 맡는다. 테스트가 셋을 1:1 로 대조한다.

| id | 키 | 범위 | 동작 |
|---|---|---|---|
| `toggle_overlay` | **Alt+X** | 전역(global · `tauri-plugin-global-shortcut`) | 표시/숨김. 표시는 `show()` 만 — `set_focus` 호출 없음(포커스 비탈취), 열 때마다 클릭 통과를 `true` 로 초기화 |
| `toggle_click_through` | **Alt+C** | 전역 | `window.set_ignore_cursor_events(enabled)` 토글. 기본 `true`(게임 입력 통과) |
| `dismiss` | Escape | 오버레이 WebView | 숨김 + 열기 전 포커스 요소로 반환 |
| `opacity_up` / `opacity_down` | Alt+ArrowUp / Alt+ArrowDown | 오버레이 WebView | 투명도 ±5% · 40~95 clamp · 즉시 영속 저장 |
| `widget_tft` / `widget_lol` / `widget_silver` | Alt+1 / Alt+2 / Alt+3 | 오버레이 WebView | 위젯 탭 선택 |
| `focus_silver_search` | Alt+S | 오버레이 WebView | 실버 초성 검색으로 이동·포커스 |
| `tab_prev` / `tab_next` / `tab_first` / `tab_last` | ArrowLeft / ArrowRight / Home / End | 탭리스트 | 탭 이동 |

- 전역 단축키는 **Alt 조합만** 쓴다 — 게임 입력([W,A,S,D,Q,E,R,F,1,2,3,4])과 충돌하지 않는다. IME 조합(`isComposing`) 중에는 로컬 단축키를 가로채지 않는다.
- 기본값: `overlay_visible_on_start:false` · `click_through_default:true` · `focus_steal_on_show:false` · `hide_on_close_request:true` · `click_through_reset_on_show:true`.
- **투명도 40~95% 영속 저장** — `localStorage` 키 **`nexa:overlay-ui:v1`**(146-B UI 구현과 같은 키) · `opacity` 필드 정수 % · `min_pct:40` · `max_pct:95` · `default_pct:92` · `step_pct:1` · `keyboard_step_pct:5` · `clamp:true` · `rounding:nearest_integer` · `css_variable:"--nxo-opacity"`(값 = pct/100) · 입력 시 저장, 시작 시 복원(`restore_on_startup:true`, 잘못된 값이면 92) · 숨김/표시·앱 재시작 뒤에도 유지(Tauri 앱 데이터 디렉터리의 WebView localStorage). 70% 미만이면 저대비 경고.
- `overlay-client-contract.json#settings.opacity` · `hotkeys` · `budgets` 와 값이 일치하며, `overlay-app/ui`(수정 금지 · 읽기만)의 상수(`OPACITY_MIN=40, OPACITY_MAX=95`, `PREF_KEY="nexa:overlay-ui:v1"`, `--nxo-opacity:.92`)와도 일치한다.

### 1.3 `updater-manifest.schema.json` — Tauri v2 업데이터 매니페스트 스키마

JSON Schema 2020-12(`$id: https://goldmir-95.github.io/schemas/overlay/updater-manifest.schema.json`). Tauri v2 updater 가 읽는 `latest.json` 형식이다.

- 필수 4키(`additionalProperties:false`): `version`(SemVer `^\\d+\\.\\d+\\.\\d+…`) · `notes`(≤4000자) · `pub_date`(RFC 3339, 시간대 포함) · `platforms`.
- `platforms`: `windows-x86_64`(NSIS `.nsis.zip`) · `linux-x86_64`(AppImage `.AppImage.tar.gz`) 중 **1개 이상**(`anyOf`). 각 값은 `{signature, url}` 만 허용.
  - `signature`: Tauri updater `.sig` 내용(minisign — `untrusted comment:` 줄 + Base64) · 32~8192자 · printable ASCII.
  - `url`: **`https://`** 만 · 최대 2048자.
- 예시 2건(둘 플랫폼 / Windows 단독 핫픽스) 유효 확인 · 변조 12종(버전 형식·pub_date·빈 platforms·http URL·상대 경로·서명 누락/짧음·추가 필드·미지원 플랫폼 키 등) 전부 거부.
- `x-nexa`: `manifest_url`(GitHub Releases `latest.json`) · `current_version:"0.1.0"` · `binary_bytes_max:15728640` · `resident_memory_bytes_max:83886080` · 서명 `TAURI_SIGNING_PRIVATE_KEY`(커밋 금지, 서명 필수) · 정책 `allow_downgrade:false` · `allow_prerelease:false` · `verify_signature_before_install:true` · `install_on:"user consent"` · `channel:"stable"`.
- 예시의 `signature` 는 형식 예시이며 실제 서명이 아니다(스키마에 명시).

### 1.4 `overlay-client-contract.json` 확장 (기존 계약 보존)

- **`settings`** — `storage`(`nexa:overlay-ui:v1`, localStorage, `merge_on_save`, 저장 불가 시 세션 메모리 폴백) · `opacity`(40~95 · 기본 92 · 1% 단위 · Alt+↑/↓ 5% · clamp · 반올림 · `--nxo-opacity` · 입력 시 저장/시작 시 복원 · 잘못된 값 92 · 70% 미만 경고) · `low_spec`(`lowspec` 불리언).
- **`offline_fallback.cache_validation`** — 기존 3단계 폴백(`memory_cache → disk_cache → empty_state` · `max_stale_sec 86400` · `stale_badge_after_sec 300` · 빈 상태 문구)에 검증 규칙을 추가: 로드 시 checksum 검증 · 강한 ETag 만 · 디스크 캐시 ≤ 51,200 B · 원자적 쓰기(`.tmp`) · 손상 캐시는 버리고 다음 폴백으로 · 메타 없는 파일 무시 · 미래 `fetched_at` 은 stale 취급 · 배지 `"오프라인 캐시"`.
- **`packaging`** — `tauri.conf.json`·`shortcuts.json`·`updater-manifest.schema.json`·아이콘 경로, targets, 예산, 창, 업데이터(`create_updater_artifacts:true`, 서명 env).
- **`delta_webhook`** — `simulator:"scripts/simulate_patch_webhook.py"` · `tolerance_sec:300` · `duplicate_status:200` · `conflict_status:409` · `invalid_signature_status:401` · `stale_timestamp_status:401`.

---

## 2. `scripts/simulate_patch_webhook.py` — 패치/핫픽스 웹훅 델타 풀 파이프라인 시뮬레이터

네트워크·DB·저장소 수정 없이 로컬에서 원샷으로 돌리는 검증기다.

```bash
python3 scripts/simulate_patch_webhook.py            # 사람이 읽는 PASS/FAIL 목록 + 요약 (전부 PASS → exit 0)
python3 scripts/simulate_patch_webhook.py --json     # 기계용 JSON (전부 PASS → exit 0, 실패 → exit 1)
python3 scripts/simulate_patch_webhook.py --now 1798340400 --out-dir /tmp/nexa-171a-sim
```

- 기본 시계는 결정론적 고정값 `--now 1798340400`(2026-12-27 12:00 KST). `--out-dir` 를 주면 기준 번들·패치/핫픽스 적용 후 스냅샷을 파일로 남긴다(생략 시 임시 폴더 후 삭제).
- 비밀은 `NEXA_OVERLAY_WEBHOOK_SECRET` 환경변수가 있으면 그 값, 없으면 시뮬레이션 전용 기본값(테스트 전용 · 실제 배포 비밀 아님). 비밀 값 자체는 출력하지 않는다.

### 2.1 파이프라인

1. **기준 번들 빌드** — `scripts/build_overlay_bundle.py` 의 `build_outputs`/`write_outputs` 를 그대로 호출해 TFT·LoL·실버 팰리스 번들을 임시 폴더에 빌드한다. 각 번들은 비압축·gzip 모두 **< 50KB(51,200 B)**, `etag = "sha256-<64hex>"`, `checksum = sha256:<64hex>`, etag ≡ checksum(etag·checksum 제외 정규 JSON 해시)을 확인한다. 저장소의 `overlay-app/api/generated/**` 는 읽지도 쓰지도 않는다.
2. **이벤트 생성** — 게임별 **patch → hotfix** 2건(총 6건). `patch_version`/`previous_patch_version`·`sequence`(1 → 2)·`previous_snapshot_etag`(직전 스냅샷 ETag)·델타 항목은 `overlay-app/api/webhook-delta-spec.json` 스키마를 만족한다(hotfix 는 `previous_patch_version == patch_version`).
3. **HMAC-SHA256 서명** — `X-Nexa-Signature: sha256=<64 lowercase hex>` = `HMAC-SHA256(secret, "<X-Nexa-Timestamp>.<raw request body bytes>")`, `X-Nexa-Timestamp`(unix 초), `X-Nexa-Event-Id`(본문 `event_id` 와 동일). 상수시간 비교(`hmac.compare_digest`).
4. **로컬 수신기 `OverlayWebhookReceiver`** — `nextjs-app/src/lib/overlay-webhook.ts`(153-A)와 같은 순서로 판정한다:
   1) 본문 ≤ 65,536 B(초과 413 `payload_too_large`) 2) 비밀 미설정 503 `webhook_not_configured` 3) 타임스탬프 ASCII 숫자 + 현재와 **±300초** 이내(아니면 401 `stale_timestamp`) 4) 서명 검증(불일치 401 `invalid_signature`) 5) JSON·스키마(400 `invalid_json`/`invalid_payload`) 6) `X-Nexa-Event-Id` == 본문 `event_id`(아니면 400 `event_id_mismatch`) 7) 멱등: 같은 `event_id`·같은 본문 지문 → **200 `{ok:true, duplicate:true}`**, 같은 `event_id`·다른 본문 → **409 `event_id_conflict`** 8) 순번·기준선: 지난/같은 순번 → 200 `stale:true`, 건너뜀 → 202 `sequence_gap`, `previous_snapshot_etag` 불일치 → 202 `snapshot_mismatch`, 최초 발행은 `sequence 1 + previous null` 만 9) 적용 → **200 `{ok:true, applied:true, event_id, sequence}`**.
   - 수신기 상태는 소비자와 같은 의미로, 먼저 발행된 전체 스냅샷(GET 기준 번들 ETag)을 `seed_snapshot` 으로 갖고 시작한다(계약 `snapshot_baseline.current_snapshot` = 마지막 GET ETag).
5. **델타 적용 → 새 전체 스냅샷 · ETag 갱신** — `build_overlay_bundle.make_bundle` 로 새 데이터의 `etag`·`checksum` 을 다시 계산한다. 새 이벤트의 `snapshot_etag` 가 그 새 번들 ETag 와 같고 이전 ETag 와 다름을 확인한다. 새 데이터는 직전 스냅샷 `data` 를 복사해 시뮬레이션 전용 `data.applied_deltas` 에 적용 이력을 덧붙인 것이다(원천 `data/**` 는 수정 금지라 파일을 바꾸지 않는다 — 2.4 참조). 새 번들도 < 50KB · checksum 일치.
6. **클라이언트 캐시 · 조건부 GET** — 클라이언트도 같은 델타를 적용해 계산한 ETag 가 새 `snapshot_etag` 와 같아야 하고, 캐시 ETag 가 새 값으로 갱신된다. `GET /api/overlay/v1/{game}` 시뮬레이션: `If-None-Match: <새 ETag>` → **304**(빈 본문 0 B) · `<이전 ETag>` → **200**(새 번들, 새 ETag) · `W/<새 ETag>` 약한 태그 → 200(강한 ETag 만 비교) · `*` → 304.

### 2.2 시나리오 (총 51개 · 전부 PASS 기준)

| 그룹 | 수 | 내용 |
|---|---|---|
| `contract` | 2 | 스펙 `x-nexa` 상수 대조 · HMAC 테스트 벡터(`examples[0]` · secret `nexa-152a-test-secret` · ts `1798266600` → `sha256=5754aeb4…`) 재계산 일치 |
| `bundle_baseline` | 3 | 게임별 기준 번들 < 50KB · ETag/checksum 형식 · checksum ≡ etag |
| `replay` | 12 | 게임별 재생 공격 과거(−301s)·미래(+301s) → **401 `stale_timestamp`**, 타임스탬프 헤더 누락 → 401, 거부된 요청이 상태를 바꾸지 않음 |
| `tampered` | 6 | 게임별 변조 서명(다른 비밀 키) → **401 `invalid_signature`**, 변조 본문(원본 서명 그대로) → 401 |
| `normal` | 6 | 게임별 patch → **200 `applied:true`** (sequence 1), hotfix → 200 (sequence 2) |
| `idempotency` | 12 | 게임별 같은 `event_id`·같은 본문 재전송 → **200 `duplicate:true`**, 같은 `event_id`·다른 본문 → **409 `event_id_conflict`**, 중복·충돌 뒤에도 상태 불변 |
| `etag_refresh` | 6 | 게임별 patch·hotfix 뒤 `snapshot_etag` == 새 번들 ETag · 이전 ETag 와 다름 · < 50KB · checksum 유효 · 클라이언트 캐시 ETag 갱신 · `If-None-Match` 새/이전/약한 태그 → 304/200/200 |
| `sequencing` | 4 | TFT: 순번 건너뜀 → 202 `sequence_gap`(expected 3) · 기준선 불일치 → 202 `snapshot_mismatch` · 지난 순번 → 200 `stale:true` · 예외 요청이 상태를 바꾸지 않음 |

`--json` 출력 구조:

```json
{
  "schema_version": "1.0", "task": "171-A", "tool": "simulate_patch_webhook",
  "now_sec": 1798340400, "secret_source": "simulation-default",
  "bundle_builder": "scripts/build_overlay_bundle.py", "max_bundle_bytes": 51200,
  "summary": {"total": 51, "passed": 51, "failed": 0, "status": "PASS"},
  "bundles": {
    "tft": {"baseline": {"etag": "…", "raw_bytes": 36007, "gzip_bytes": 9342, "under_50kb": true},
            "after_patch": {"etag": "…", "raw_bytes": 36566, "under_50kb": true, "checksum_valid": true,
                            "client_cached_etag": "…", "if_none_match_new": 304, "if_none_match_old": 200},
            "after_hotfix": {"…": "…"}, "final_etag": "…", "final_sequence": 2, "state": {"last_sequence": 2, "snapshot_etag": "…"}},
    "lol": {"…": "…"}, "silver-palace": {"…": "…"}
  },
  "scenarios": [{"id": "tft.patch.normal", "group": "normal", "expected": {"status": 200, "applied": true}, "actual": {"…": "…"}, "ok": true}],
  "failures": []
}
```

### 2.3 기준 번들 실측(2026-12-27 · 이 환경 · 기준 source 빌드)

| 게임 | 기준 | 패치 후 | 핫픽스 후 | 50KB 미만 |
|---|---|---|---|---|
| TFT | 36,007 B (`19.2`) | 36,566 B (`19.3`) | 36,888 B (`19.3` 핫픽스 — 버전 동일) | ✅ |
| LoL | 37,687 B (`26.24`) | 38,203 B (`26.25`) | 38,531 B (`26.25`) | ✅ |
| 실버 팰리스 | 31,536 B (`1.0`) | 32,041 B (`1.1`) | 32,354 B (`1.1`) | ✅ |

ETag·바이트 수는 기준 `source` 의 데이터로 매 실행 결정론적으로 계산된다(두 번 실행 `--json` 출력이 바이트 단위로 같음).

### 2.4 적용 모델과 한계

- `data.applied_deltas` 는 **시뮬레이터 전용 로컬 스냅샷 표시**다. `data/**`·`overlay-app/api/generated/**`(수정 금지)는 건드리지 않으며, 실제 반영은 원천 데이터 변경 → `build_overlay_bundle.py` 재빌드 → 웹훅 발행 순서다.
- 수신기는 153-A `overlay-webhook.ts` 의 규칙을 Python 으로 옮긴 로컬 시뮬레이션이다(프로세스 메모리 저장소). 실제 Next.js 라우트·DB(`overlay_webhook_events`·`overlay_webhook_state`)·네트워크 전송은 실행하지 않는다.
- ETag 304 비교는 계약(`etag_cache`·`patch-feed-spec.json`)의 **강한 ETag 만** 규칙을 따른다.

---

## 3. 검증 결과 (2026-12-27 · 이 환경)

| 검사 | 결과 |
|---|---|
| `python3 scripts/simulate_patch_webhook.py` | **51/51 PASS · exit 0** |
| `python3 scripts/simulate_patch_webhook.py --json` | `summary.status = PASS` · `failed = 0` · 두 실행 바이트 동일 |
| `pytest tests/171a/` | **25 passed** (데스크톱 패키징 12 · 웹훅 시뮬레이터 13) |
| `pytest tests/152a/` | **36 passed** (심볼릭 링크 복원으로 기준선의 1 failed 해소) |
| `python3 scripts/build.py --clean` | ✅ |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ |
| Tauri v2 공식 설정 스키마(다운로드본) 대조 | `tauri.conf.json` 오류 0 (개발 시 1회 검증, 테스트는 키 부분집합으로 고정) |
| JSON Schema 2020-12(업데이터 예시) | 예시 2건 유효 · 변조 12종 거부 |

기존 기준선과 무관한 사항: Rust 툴체인·`cargo` 빌드·실제 바이너리 크기/상주 메모리/단축키 OS 등록·업데이터 서명은 이 환경에서 **미실행·미검증**이다.

---

## 4. 남은 일 · 승인 필요 항목

1. **Rust 실빌드·실측** — Rust 툴체인 환경(Windows WebView2 / Linux WebKitGTK)에서 `cargo tauri build` 실행 → 바이너리 < 15MB·상주 메모리 < 80MB·유휴 CPU ≤ 1% 실측, NSIS 설치/업데이터 아티팩트 생성 확인. 현재 예산은 스펙·정적 검증만.
2. **업데이터 서명·배포** — `TAURI_SIGNING_PRIVATE_KEY`(운영 비밀)로 `.sig` 생성 후 GitHub Release 에 아티팩트·`latest.json` 게시. 앱 안 자동 업데이트를 켜려면 `tauri-plugin-updater` 추가 여부(크기/메모리 예산과 충돌)를 결정해야 한다.
3. **OS 전역 단축키 실기 검증** — Windows `RegisterHotKey`·Linux X11/XWayland 에서 Alt+X/Alt+C 충돌·동작 확인(현재 계약·코드 대조만).
4. **웹훅 실환경** — 운영 `NEXA_OVERLAY_WEBHOOK_SECRET` 설정과 153-A Next.js 라우트(`/api/overlay/v1/webhook`)의 실요청 검증은 이번 범위 밖(로컬 시뮬레이터만).
