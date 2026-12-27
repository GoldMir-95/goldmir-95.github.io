// NEXA Overlay — Tauri v2 초경량 PC 데스크톱 오버레이 골격 (152-A · 운영 미노출)
//
//   · Alt+X : 오버레이 표시/숨김 토글 — 표시만 하고 포커스를 빼앗지 않는다(set_focus 호출 금지).
//   · Alt+C : 클릭 통과 토글 — 기본은 클릭 통과(true, 게임 입력 그대로 전달) ↔ 상호작용 모드.
//   · 닫기 요청(창 X · UI 의 Esc 처리)은 숨김으로 전환하고 앱을 종료하지 않는다(게임 위 상주).
//
// 예산 목표: 바이너리 < 15MB · 상주 메모리 < 80MB · 창 360x520 · 투명 · 항상 위.
//   · 창 설정은 overlay-app/desktop/tauri.conf.json(transparent · alwaysOnTop · decorations=false ·
//     skipTaskbar · focus=false · visible=false · 360x520 고정).
//   · 프런트엔드(overlay-app/ui — 146-B 뮤즈 담당)는 같은 폴더 규약의 Alt+X/Alt+C/Esc 목업과
//     1:1 로 맞춘다(docs/146b-overlay-design-spec.md).
//
// 주의: 이 파일은 **골격**이다 — Rust 툴체인이 없는 환경에서 작성돼 `cargo build` 미실행 상태다.
//       API 는 Tauri v2 (tauri 2.x · tauri-plugin-global-shortcut 2.x) 기준.
//
// 171-A 계약: 단축키·투명도·예산의 선언 원본은 overlay-app/desktop/shortcuts.json,
//   패키징·업데이터 계약은 overlay-app/desktop/tauri.conf.json · updater-manifest.schema.json 이다.
//   이 파일의 Alt+X/Alt+C 등록과 shortcuts.json 의 accelerator 가 1:1 이다.
//   투명도(40~95%) 영속 저장은 overlay-app/ui/overlay.js 가 오버레이 WebView localStorage
//   (nexa:overlay-ui:v1 · opacity 필드)에 저장하고 시작 시 복원한다 — Tauri 앱 데이터 디렉터리에 유지된다.

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::sync::atomic::{AtomicBool, Ordering};

use tauri::{AppHandle, Manager, WindowEvent};
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};

/// tauri.conf.json `app.windows[0].label` 과 같은 값.
const OVERLAY_LABEL: &str = "overlay";

/// 클릭 통과 상태 — 기본 true(게임 입력을 그대로 통과시킨다). Alt+C 로 토글.
static CLICK_THROUGH: AtomicBool = AtomicBool::new(true);

fn overlay_window(app: &AppHandle) -> Option<tauri::WebviewWindow> {
    app.get_webview_window(OVERLAY_LABEL)
}

/// 클릭 통과 설정 — `window.set_ignore_cursor_events(true)` 면 마우스 입력이 창을 지나 게임으로 간다.
fn set_click_through(app: &AppHandle, enabled: bool) {
    CLICK_THROUGH.store(enabled, Ordering::SeqCst);
    if let Some(window) = overlay_window(app) {
        let _ = window.set_ignore_cursor_events(enabled);
    }
}

/// Alt+X — 표시/숨김 토글.
/// 표시할 때는 `show()` 만 호출한다 — set_focus 는 게임 포커스를 빼앗으므로 절대 호출하지 않는다.
/// 열 때마다 기본은 클릭 통과 상태로 되돌린다(게임 조작 방해 방지).
fn toggle_overlay(app: &AppHandle) {
    let Some(window) = overlay_window(app) else {
        return;
    };
    let visible = window.is_visible().unwrap_or(false);
    if visible {
        let _ = window.hide();
    } else {
        let _ = window.show();
        set_click_through(app, true);
    }
}

fn main() {
    let toggle_shortcut = Shortcut::new(Some(Modifiers::ALT), Code::KeyX);
    let click_shortcut = Shortcut::new(Some(Modifiers::ALT), Code::KeyC);

    tauri::Builder::default()
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(move |app, shortcut, event| {
                    if event.state() != ShortcutState::Pressed {
                        return;
                    }
                    if shortcut == &toggle_shortcut {
                        toggle_overlay(app);
                    } else if shortcut == &click_shortcut {
                        let next = !CLICK_THROUGH.load(Ordering::SeqCst);
                        set_click_through(app, next);
                    }
                })
                .build(),
        )
        .setup(move |app| {
            // Alt 조합만 사용한다 — WASD/QWER 등 게임 키와 충돌하지 않는다(순수 수식키 조합).
            let handle = app.handle();
            app.global_shortcut().register(toggle_shortcut)?;
            app.global_shortcut().register(click_shortcut)?;

            // 시작 상태: 숨김 + 클릭 통과(포커스 탈취 0).
            if let Some(window) = handle.get_webview_window(OVERLAY_LABEL) {
                let _ = window.set_ignore_cursor_events(true);
                let _ = window.hide();
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            // 닫기 요청은 숨김으로 바꾼다 — 오버레이는 게임 위에 상주하며 Alt+X 로 다시 연다.
            if let WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running NEXA Overlay");
}
