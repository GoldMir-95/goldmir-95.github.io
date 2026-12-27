"""171-A: overlay-app/desktop/ Tauri v2 패키징 스펙 · 단축키 · 업데이터 매니페스트 스키마 · 클라이언트 계약 회귀 테스트.

    python3 -m pytest tests/171a/ -v

검증 범위(네트워크·Rust 빌드 없음)
  1) overlay-app/desktop/tauri.conf.json — 152-A 계약과 호환되는 확장(패키징 메타·아이콘·NSIS·업데이터 아티팩트)
     + src-tauri/tauri.conf.json 심볼릭 링크 복원 + 공식 Tauri v2 설정 키 부분집합 검사
  2) overlay-app/desktop/shortcuts.json — 전역 Alt+X(표시/숨김)·Alt+C(클릭 통과), 로컬 단축키, 투명도 40~95% 영속 저장
     + main.rs · overlay-app/ui · overlay-client-contract.json 과 1:1 대조
  3) overlay-app/desktop/updater-manifest.schema.json — JSON Schema 2020-12 · 예시 유효 · 변조 거부
  4) overlay-app/desktop/overlay-client-contract.json — settings(투명도 영속 저장) · 오프라인 캐시 폴백 검증 · packaging
  5) docs/171a-tauri-v2-packaging-and-webhook-simulator.md — 핵심 계약·한계 기록
"""
from __future__ import annotations

import importlib.util
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DESKTOP = ROOT / "overlay-app" / "desktop"
TAURI_CONF = DESKTOP / "tauri.conf.json"
TAURI_LINK = DESKTOP / "src-tauri" / "tauri.conf.json"
SHORTCUTS = DESKTOP / "shortcuts.json"
UPDATER_SCHEMA = DESKTOP / "updater-manifest.schema.json"
CONTRACT = DESKTOP / "overlay-client-contract.json"
ICON_DIR = DESKTOP / "src-tauri" / "icons"
MAIN_RS = DESKTOP / "src-tauri" / "src" / "main.rs"
CARGO_TOML = DESKTOP / "src-tauri" / "Cargo.toml"
CAPABILITIES = DESKTOP / "src-tauri" / "capabilities" / "default.json"
WEBHOOK_SPEC = ROOT / "overlay-app" / "api" / "webhook-delta-spec.json"
UI_JS = ROOT / "overlay-app" / "ui" / "overlay.js"
UI_HTML = ROOT / "overlay-app" / "ui" / "index.html"
UI_CSS = ROOT / "overlay-app" / "ui" / "overlay.css"
SIMULATOR = ROOT / "scripts" / "simulate_patch_webhook.py"
DOCS = ROOT / "docs" / "171a-tauri-v2-packaging-and-webhook-simulator.md"

BINARY_MAX = 15 * 1024 * 1024  # 15,728,640
MEMORY_MAX = 80 * 1024 * 1024  # 83,886,080


def read(path: Path) -> str:
    assert path.exists(), f"파일 없음: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(read(path))


def load_simulator_module():
    assert SIMULATOR.exists(), "scripts/simulate_patch_webhook.py 없음"
    spec = importlib.util.spec_from_file_location("simulate_patch_webhook_171a", SIMULATOR)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


SIM = load_simulator_module()


# --------------------------------------------------------------------------- #
# 1) tauri.conf.json
# --------------------------------------------------------------------------- #
def test_tauri_conf_core_contract_kept() -> None:
    conf = load_json(TAURI_CONF)
    assert conf["$schema"] == "https://schema.tauri.app/config/2"
    assert conf["productName"] == "NEXA Overlay"
    assert conf["mainBinaryName"] == "nexa-overlay"
    assert conf["identifier"] == "com.nexa.overlay"
    assert conf["version"] == "0.1.0"
    assert conf["build"]["frontendDist"] == "../ui"
    assert conf["build"]["devUrl"].startswith("http://localhost:")

    windows = conf["app"]["windows"]
    assert len(windows) == 1
    w = windows[0]
    assert w["label"] == "overlay"
    assert (w["width"], w["height"]) == (360, 520)
    assert (w["minWidth"], w["minHeight"], w["maxWidth"], w["maxHeight"]) == (360, 520, 360, 520)
    assert w["resizable"] is False
    assert w["transparent"] is True
    assert w["alwaysOnTop"] is True
    assert w["alwaysOnBottom"] is False
    assert w["decorations"] is False
    assert w["skipTaskbar"] is True
    assert w["shadow"] is False
    assert w["focus"] is False          # 시작·표시 시 포커스 탈취 금지
    assert w["visible"] is False        # Alt+X 로 표시할 때까지 숨김
    assert w["center"] is True
    assert w["devtools"] is False
    assert w["zoomHotkeysEnabled"] is False
    assert w["maximizable"] is False and w["minimizable"] is False
    assert w["visibleOnAllWorkspaces"] is True
    assert w["dragDropEnabled"] is False

    sec = conf["app"]["security"]
    assert sec["capabilities"] == ["default"]
    assert sec["freezePrototype"] is True
    assert "default-src 'self'" in sec["csp"]
    assert "https://goldmir-95.github.io" in sec["csp"]
    assert "'unsafe-eval'" not in sec["csp"]
    assert conf["app"]["withGlobalTauri"] is False


def test_tauri_conf_packaging_complete() -> None:
    conf = load_json(TAURI_CONF)
    bundle = conf["bundle"]
    assert bundle["active"] is True
    assert bundle["targets"] == ["nsis", "deb", "appimage"]
    assert bundle["createUpdaterArtifacts"] is True
    assert bundle["publisher"] == "NEXA"
    assert bundle["copyright"] == "© 2026 NEXA"
    assert bundle["homepage"] == "https://goldmir-95.github.io/"
    assert bundle["license"] == "UNLICENSED"
    assert bundle["shortDescription"]
    assert bundle["longDescription"]
    assert bundle["windows"]["webviewInstallMode"] == {"type": "skip"}
    assert bundle["windows"]["allowDowngrades"] is False

    nsis = bundle["windows"]["nsis"]
    assert nsis["installMode"] == "currentUser"
    assert nsis["languages"] == ["Korean", "English"]
    assert nsis["displayLanguageSelector"] is False
    assert nsis["compression"] == "lzma"
    assert nsis["installerIcon"] == "icons/icon.ico"
    assert nsis["uninstallerIcon"] == "icons/icon.ico"
    assert nsis["startMenuFolder"] == "NEXA"

    assert bundle["linux"]["deb"]["depends"] == []
    assert bundle["linux"]["appimage"]["bundleMediaFramework"] is False

    # 아이콘 — 실제 파일 존재 + PNG/ICO 규격
    icons = bundle["icon"]
    assert icons == [
        "icons/32x32.png",
        "icons/128x128.png",
        "icons/128x128@2x.png",
        "icons/icon.ico",
        "icons/icon.png",
    ]
    expected_png = {
        "icons/32x32.png": 32,
        "icons/128x128.png": 128,
        "icons/128x128@2x.png": 256,
        "icons/icon.png": 512,
    }
    src_tauri = DESKTOP / "src-tauri"
    for rel in icons:
        p = src_tauri / rel
        assert p.is_file() and p.stat().st_size > 0, rel
    for rel, size in expected_png.items():
        raw = (src_tauri / rel).read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", rel
        width, height = struct.unpack(">II", raw[16:24])
        assert (width, height) == (size, size), rel
    ico = (src_tauri / "icons/icon.ico").read_bytes()
    reserved, ico_type, count = struct.unpack("<HHH", ico[:6])
    assert (reserved, ico_type) == (0, 1)
    assert count >= 5
    sizes = {ico[6 + i * 16] or 256 for i in range(count)}
    assert {16, 32, 48, 256}.issubset(sizes)
    # NSIS installerIcon 경로도 같은 파일을 가리킨다
    assert (src_tauri / nsis["installerIcon"]).is_file()


def test_tauri_conf_uses_only_tauri_v2_keys() -> None:
    """공식 Tauri v2 설정 스키마에 없는 키(오타·자체 확장)가 섞이지 않았는지 확인한다."""
    conf = load_json(TAURI_CONF)
    top_keys = {"$schema", "productName", "mainBinaryName", "version", "identifier", "app", "build", "bundle", "plugins"}
    assert set(conf).issubset(top_keys)
    window_keys = {
        "label", "title", "url", "width", "height", "minWidth", "minHeight", "maxWidth", "maxHeight",
        "resizable", "maximizable", "minimizable", "fullscreen", "decorations", "transparent",
        "alwaysOnTop", "alwaysOnBottom", "visibleOnAllWorkspaces", "skipTaskbar", "shadow", "focus",
        "visible", "maximized", "center", "contentProtected", "dragDropEnabled", "devtools",
        "zoomHotkeysEnabled",
    }
    assert set(conf["app"]["windows"][0]).issubset(window_keys)
    security_keys = {"csp", "capabilities", "freezePrototype", "assetProtocol", "dangerousDisableAssetCspModification", "devCsp", "headers", "pattern"}
    assert set(conf["app"]["security"]).issubset(security_keys)
    assert set(conf["app"]).issubset({"withGlobalTauri", "windows", "security", "macOSPrivateApi", "trayIcon", "enableGTKAppId", "androidTauriProtocolHostname", "appDirectoriesOverride"})
    bundle_keys = {
        "active", "targets", "createUpdaterArtifacts", "publisher", "copyright", "homepage", "license", "licenseFile",
        "category", "shortDescription", "longDescription", "icon", "windows", "linux", "android", "iOS", "macOS",
        "resources", "externalBin", "fileAssociations", "useLocalToolsDir",
    }
    assert set(conf["bundle"]).issubset(bundle_keys)
    nsis_keys = {
        "template", "installerTarget", "headerImage", "sidebarImage", "installerIcon", "uninstallerIcon",
        "uninstallerHeaderImage", "installMode", "languages", "displayLanguageSelector", "startMenuFolder",
        "compression", "installerHooks", "customLanguageFiles", "minimumWebview2Version",
    }
    assert set(conf["bundle"]["windows"]["nsis"]).issubset(nsis_keys)
    assert set(conf["bundle"]["windows"]).issubset({"webviewInstallMode", "allowDowngrades", "bundleVCRuntime", "certificateThumbprint", "digestAlgorithm", "minimumWebview2Version", "nsis", "signCommand", "timestampUrl", "tsp", "wix"})
    assert set(conf["bundle"]["linux"]).issubset({"appimage", "deb", "rpm", "pacman"})
    assert set(conf["bundle"]["linux"]["deb"]).issubset({"depends", "recommends", "provides", "conflicts", "replaces", "files", "section", "priority", "changelog", "desktopTemplate"})
    assert set(conf["bundle"]["linux"]["appimage"]).issubset({"bundleMediaFramework", "files"})


def test_tauri_conf_symlink_restored_for_cli() -> None:
    """152-A 문서 계약: Tauri CLI 가 읽는 src-tauri/tauri.conf.json 은 ../tauri.conf.json 심볼릭 링크다."""
    assert TAURI_LINK.exists()
    assert TAURI_LINK.is_symlink()
    assert TAURI_LINK.resolve() == TAURI_CONF.resolve()
    assert TAURI_LINK.read_text(encoding="utf-8") == read(TAURI_CONF)
    # Cargo 예산 설정은 그대로(무거운 런타임 없음)
    cargo = "\n".join(re.sub(r"#.*$", "", line) for line in read(CARGO_TOML).splitlines())
    assert 'tauri = { version = "2"' in cargo
    assert "tauri-plugin-global-shortcut = \"2\"" in cargo
    assert "reqwest" not in cargo and "tokio" not in cargo
    caps = load_json(CAPABILITIES)
    assert caps["windows"] == ["overlay"]
    assert "core:window:allow-set-ignore-cursor-events" in caps["permissions"]
    assert "global-shortcut:default" in caps["permissions"]


# --------------------------------------------------------------------------- #
# 2) shortcuts.json
# --------------------------------------------------------------------------- #
def test_shortcuts_global_bindings() -> None:
    sc = load_json(SHORTCUTS)
    assert sc["schema_version"] == "1.0"
    assert sc["contract"] == "nexa-overlay-shortcuts"
    assert sc["task"] == "171-A"
    assert sc["registration"]["plugin"] == "tauri-plugin-global-shortcut"
    assert sc["registration"]["state_filter"] == "pressed_only"
    assert sc["registration"]["window_label"] == "overlay"

    defaults = sc["defaults"]
    assert defaults["overlay_visible_on_start"] is False
    assert defaults["click_through_default"] is True
    assert defaults["focus_steal_on_show"] is False
    assert defaults["hide_on_close_request"] is True
    assert defaults["click_through_reset_on_show"] is True

    global_bindings = {s["id"]: s for s in sc["shortcuts"]}
    assert set(global_bindings) == {"toggle_overlay", "toggle_click_through"}
    toggle = global_bindings["toggle_overlay"]
    assert toggle["accelerator"] == "Alt+X"
    assert toggle["modifiers"] == ["Alt"]
    assert toggle["key_code"] == "KeyX"
    assert toggle["scope"] == "global"
    assert toggle["event_state"] == "pressed"
    assert "set_focus is never called" in toggle["show_behavior"]
    click = global_bindings["toggle_click_through"]
    assert click["accelerator"] == "Alt+C"
    assert click["modifiers"] == ["Alt"]
    assert click["key_code"] == "KeyC"
    assert click["scope"] == "global"
    assert click["event_state"] == "pressed"
    assert "set_ignore_cursor_events" in click["behavior"]

    # 전역은 Alt 조합만 — WASD/QWER 단독 키 금지
    for binding in sc["shortcuts"]:
        assert binding["accelerator"].startswith("Alt+")
        assert binding["key_code"] not in sc["conflicts"]["reserved_game_keys"]
    assert sc["conflicts"]["ime_composing_guard"] is True
    assert "W" in sc["conflicts"]["reserved_game_keys"] and "D" in sc["conflicts"]["reserved_game_keys"]


def test_shortcuts_local_and_opacity_persistence() -> None:
    sc = load_json(SHORTCUTS)
    local = {s["id"]: s for s in sc["local_shortcuts"]}
    assert local["dismiss"]["accelerator"] == "Escape"
    assert local["dismiss"]["scope"] == "overlay-webview"
    assert local["opacity_up"]["accelerator"] == "Alt+ArrowUp"
    assert local["opacity_up"]["delta_pct"] == 5
    assert local["opacity_down"]["accelerator"] == "Alt+ArrowDown"
    assert local["opacity_down"]["delta_pct"] == -5
    assert local["opacity_up"]["clamp_pct"] == [40, 95]
    assert local["opacity_up"]["persist"] is True
    for idx, wid in enumerate(("widget_tft", "widget_lol", "widget_silver"), start=1):
        assert local[wid]["accelerator"] == f"Alt+{idx}"
    assert local["focus_silver_search"]["accelerator"] == "Alt+S"
    assert local["tab_prev"]["accelerator"] == "ArrowLeft" and local["tab_next"]["accelerator"] == "ArrowRight"
    assert local["tab_first"]["accelerator"] == "Home" and local["tab_last"]["accelerator"] == "End"

    op = sc["opacity"]
    assert (op["min_pct"], op["max_pct"]) == (40, 95)
    assert op["default_pct"] == 92
    assert op["step_pct"] == 1
    assert op["keyboard_step_pct"] == 5
    assert op["clamp"] is True
    assert op["css_variable"] == "--nxo-opacity"
    persist = op["persistence"]
    assert persist["mechanism"] == "localStorage"
    assert persist["key"] == "nexa:overlay-ui:v1"
    assert persist["field"] == "opacity"
    assert persist["saved_on"] == "input"
    assert persist["restored_on"] == "startup"
    assert persist["survives_restart"] is True
    assert persist["invalid_fallback_pct"] == 92
    assert sc["platforms"]["windows"]["status"] == "target" and sc["platforms"]["linux"]["status"] == "target"
    assert sc["unverified"] and "미검증" in sc["unverified"][0]


def test_shortcuts_match_contract_main_rs_and_overlay_ui() -> None:
    sc = load_json(SHORTCUTS)
    contract = load_json(CONTRACT)
    # 계약 hotkeys/budgets 와 일치
    assert contract["hotkeys"]["toggle_overlay"] == "Alt+X"
    assert contract["hotkeys"]["toggle_click_through"] == "Alt+C"
    assert contract["hotkeys"]["dismiss"] == "Escape"
    assert contract["hotkeys"]["click_through_default"] is True
    assert contract["hotkeys"]["focus_steal_on_show"] is False
    assert contract["budgets"]["binary_bytes_max"] == BINARY_MAX
    assert contract["budgets"]["resident_memory_bytes_max"] == MEMORY_MAX
    assert contract["budgets"]["window"] == {
        "width": 360, "height": 520, "transparent": True, "always_on_top": True, "resizable": False, "skip_taskbar": True,
    }
    # 계약 settings.opacity 와 shortcuts.opacity 1:1
    c_op = contract["settings"]["opacity"]
    s_op = sc["opacity"]
    assert c_op["min"] == s_op["min_pct"] == 40
    assert c_op["max"] == s_op["max_pct"] == 95
    assert c_op["default"] == s_op["default_pct"] == 92
    assert c_op["step"] == s_op["step_pct"] == 1
    assert c_op["keyboard_step"] == s_op["keyboard_step_pct"] == 5
    assert c_op["css_variable"] == s_op["css_variable"] == "--nxo-opacity"
    assert c_op["field"] == s_op["persistence"]["field"] == "opacity"
    assert contract["settings"]["storage"]["key"] == s_op["persistence"]["key"] == "nexa:overlay-ui:v1"
    assert c_op["clamp"] is True and c_op["restore_on_startup"] is True
    assert c_op["invalid_fallback"] == s_op["persistence"]["invalid_fallback_pct"] == 92
    assert c_op["low_contrast_warning_below"] == 70

    # main.rs — 전역 단축키 등록과 1:1
    main_rs = read(MAIN_RS)
    assert "Shortcut::new(Some(Modifiers::ALT), Code::KeyX)" in main_rs
    assert "Shortcut::new(Some(Modifiers::ALT), Code::KeyC)" in main_rs
    assert "app.global_shortcut().register(toggle_shortcut)?" in main_rs
    assert "app.global_shortcut().register(click_shortcut)?" in main_rs
    assert "set_focus(" not in re.sub(r"//.*$", "", main_rs, flags=re.M)

    # overlay-app/ui — 실제 구현 상수와 일치(수정 금지 영역인 ui 는 읽기만 한다)
    ui_js = read(UI_JS)
    ui_html = read(UI_HTML)
    ui_css = read(UI_CSS)
    assert 'const OPACITY_MIN = 40, OPACITY_MAX = 95;' in ui_js
    assert 'const PREF_KEY = "nexa:overlay-ui:v1";' in ui_js
    assert 'savePrefs({ opacity: clamped });' in ui_js
    assert "overlay.style.setProperty(\"--nxo-opacity\", String(clamped / 100));" in ui_js
    assert "if (typeof prefs.opacity === \"number\") setOpacity(prefs.opacity, false);" in ui_js
    assert 'min="40" max="95" value="92" step="1"' in ui_html
    assert "--nxo-opacity:.92;" in ui_css
    assert "clamped < 70" in ui_js  # low_contrast_warning_below 와 일치
    # UI 가 처리하는 로컬 단축키가 shortcuts.json 과 같은 키
    assert 'e.key === "ArrowUp"' in ui_js and 'e.key === "ArrowDown"' in ui_js
    assert 'key === "x"' in ui_js and 'key === "s"' in ui_js
    assert 'key === "c"' in ui_js
    assert "Escape" in ui_js


# --------------------------------------------------------------------------- #
# 3) updater-manifest.schema.json
# --------------------------------------------------------------------------- #
def test_updater_schema_2020_12_shape() -> None:
    s = load_json(UPDATER_SCHEMA)
    assert s["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert s["$id"] == "https://goldmir-95.github.io/schemas/overlay/updater-manifest.schema.json"
    assert s["type"] == "object"
    assert s["additionalProperties"] is False
    assert s["required"] == ["version", "notes", "pub_date", "platforms"]
    props = s["properties"]
    assert props["version"]["pattern"].startswith("^\\d+")
    assert props["pub_date"]["format"] == "date-time"
    platforms = props["platforms"]
    assert platforms["type"] == "object" and platforms["additionalProperties"] is False
    assert set(platforms["properties"]) == {"windows-x86_64", "linux-x86_64"}
    assert {"required": ["windows-x86_64"]} in platforms["anyOf"]
    assert {"required": ["linux-x86_64"]} in platforms["anyOf"]
    artifact = s["$defs"]["platformArtifact"]
    assert artifact["additionalProperties"] is False
    assert artifact["required"] == ["signature", "url"]
    assert artifact["properties"]["url"]["pattern"].startswith("^https://")
    assert artifact["properties"]["signature"]["minLength"] >= 32

    x = s["x-nexa"]
    assert x["task"] == "171-A"
    assert "tauri" in x["format"].lower()
    assert x["binary_bytes_max"] == BINARY_MAX
    assert x["resident_memory_bytes_max"] == MEMORY_MAX
    assert x["signing"]["require_signature"] is True
    assert x["signing"]["private_key_env"] == "TAURI_SIGNING_PRIVATE_KEY"
    assert x["signing"]["private_key_never_committed"] is True
    assert x["update_policy"]["allow_downgrade"] is False
    assert x["update_policy"]["allow_prerelease"] is False
    assert x["update_policy"]["verify_signature_before_install"] is True
    for key in ("tauri_config", "shortcuts", "client_contract", "webhook_delta_spec"):
        assert (ROOT / x["related"][key]).is_file(), key
    conf = load_json(TAURI_CONF)
    assert x["current_version"] == conf["version"] == "0.1.0"
    assert conf["bundle"]["createUpdaterArtifacts"] is True


def test_updater_examples_valid_and_tampered_rejected() -> None:
    s = load_json(UPDATER_SCHEMA)
    examples = s["examples"]
    assert len(examples) == 2
    for i, ex in enumerate(examples):
        assert SIM.validate_schema(ex, s) == [], f"examples[{i}]"
    assert set(examples[0]["platforms"]) == {"windows-x86_64", "linux-x86_64"}
    assert set(examples[1]["platforms"]) == {"windows-x86_64"}

    base = json.loads(json.dumps(examples[0]))

    def broken(mutator) -> list[str]:
        doc = json.loads(json.dumps(base))
        mutator(doc)
        return SIM.validate_schema(doc, s)

    assert broken(lambda d: d.pop("version"))
    assert broken(lambda d: d.update(version="1.0"))                        # SemVer 아님
    assert broken(lambda d: d.update(pub_date="2026-12-27 12:00"))          # RFC 3339 아님
    assert broken(lambda d: d.update(platforms={}))                         # 빈 platforms
    def no_platform(d):
        d["platforms"].pop("windows-x86_64")
        d["platforms"].pop("linux-x86_64")
    assert broken(no_platform)                                              # 둘 다 없음 → anyOf 실패(minProperties)
    assert broken(lambda d: d["platforms"].pop("linux-x86_64")) == []      # windows 만 있으면 허용(anyOf)
    assert broken(lambda d: d["platforms"].pop("windows-x86_64")) == []    # linux 만 있어도 허용(anyOf)
    assert broken(lambda d: d["platforms"].update({"darwin-x86_64": {"signature": "x" * 40, "url": "https://x.example/a"}}))
    assert broken(lambda d: d["platforms"]["windows-x86_64"].update(url="http://insecure.example/a.zip"))
    assert broken(lambda d: d["platforms"]["windows-x86_64"].update(url="relative/path.zip"))
    assert broken(lambda d: d["platforms"]["windows-x86_64"].pop("signature"))
    assert broken(lambda d: d["platforms"]["windows-x86_64"].update(signature="short"))
    assert broken(lambda d: d["platforms"]["windows-x86_64"].update(extra="x"))
    assert broken(lambda d: d.update(extra_field="x"))
    assert SIM.validate_schema(base, s) == []                               # 원본은 유효

    # 서명·URL 이 바뀌면 매니페스트 해시가 달라진다(변조 감지용 무결성 확인)
    import hashlib

    def digest(doc) -> str:
        return hashlib.sha256(json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    tampered = json.loads(json.dumps(base))
    tampered["platforms"]["windows-x86_64"]["url"] = tampered["platforms"]["windows-x86_64"]["url"].replace("0.2.0", "0.2.1")
    assert digest(base) != digest(tampered)


# --------------------------------------------------------------------------- #
# 4) overlay-client-contract.json — settings · offline_fallback · packaging
# --------------------------------------------------------------------------- #
def test_client_contract_settings_and_cache_validation() -> None:
    c = load_json(CONTRACT)
    settings = c["settings"]
    assert settings["task"] == "171-A"
    assert settings["storage"]["mechanism"] == "localStorage"
    assert settings["storage"]["key"] == "nexa:overlay-ui:v1"
    assert settings["storage"]["merge_on_save"] is True
    op = settings["opacity"]
    assert op["unit"] == "percent"
    assert (op["min"], op["max"], op["default"], op["step"]) == (40, 95, 92, 1)
    assert op["keyboard_step"] == 5
    assert op["keyboard_shortcuts"] == ["Alt+ArrowUp", "Alt+ArrowDown"]
    assert op["clamp"] is True and op["restore_on_startup"] is True
    assert op["persist_on"] == "input" and op["invalid_fallback"] == 92
    assert op["low_contrast_warning_below"] == 70
    assert settings["low_spec"] == {"field": "lowspec", "value_type": "boolean", "default": False}

    fb = c["offline_fallback"]
    assert fb["enabled"] is True
    assert fb["order"] == ["memory_cache", "disk_cache", "empty_state"]
    assert fb["max_stale_sec"] == 86400 and fb["stale_badge_after_sec"] == 300
    cv = fb["cache_validation"]
    assert cv["verify_checksum_on_load"] is True
    assert cv["require_strong_etag"] is True
    assert cv["disk_cache_max_bytes"] == c["endpoint"]["max_response_bytes"] == 51200
    assert cv["atomic_write"] is True and cv["temp_suffix"] == ".tmp"
    assert "discard" in cv["on_corrupt_disk_cache"]
    assert "fetched_at" in cv["clock_skew_guard"]
    assert cv["offline_badge_label"] == "오프라인 캐시"


def test_client_contract_packaging_and_delta_webhook_links() -> None:
    c = load_json(CONTRACT)
    conf = load_json(TAURI_CONF)
    pk = c["packaging"]
    assert pk["task"] == "171-A"
    for key in ("tauri_config", "shortcuts", "updater_manifest_schema"):
        assert (ROOT / pk[key]).is_file(), key
    assert (ROOT / pk["icon_dir"]).is_dir()
    assert pk["targets"] == conf["bundle"]["targets"]
    assert pk["binary_bytes_max"] == c["budgets"]["binary_bytes_max"] == BINARY_MAX
    assert pk["resident_memory_bytes_max"] == c["budgets"]["resident_memory_bytes_max"] == MEMORY_MAX
    assert pk["idle_cpu_percent_max"] == c["budgets"]["idle_cpu_percent_max"] == 1
    assert pk["window"] == {
        "width": 360, "height": 520, "always_on_top": True, "transparent": True,
        "decorations": False, "skip_taskbar": True, "resizable": False,
    }
    assert pk["updater"]["create_updater_artifacts"] is True
    assert pk["updater"]["manifest_schema"] == pk["updater_manifest_schema"]
    assert pk["updater"]["signing_private_key_env"] == "TAURI_SIGNING_PRIVATE_KEY"
    assert conf["version"] == "0.1.0"

    dw = c["delta_webhook"]
    assert dw["spec_path"] == "overlay-app/api/webhook-delta-spec.json"
    assert (ROOT / dw["simulator"]).is_file()
    assert dw["headers"] == {"signature": "X-Nexa-Signature", "timestamp": "X-Nexa-Timestamp", "event_id": "X-Nexa-Event-Id"}
    spec = load_json(WEBHOOK_SPEC)
    x = spec["x-nexa"]
    assert dw["tolerance_sec"] == x["signature"]["tolerance_sec"] == 300
    assert dw["duplicate_status"] == x["idempotency"]["duplicate_response"]["status"] == 200
    assert dw["conflict_status"] == x["idempotency"]["conflict_response"]["status"] == 409
    assert dw["invalid_signature_status"] == x["signature"]["on_invalid"]["status"] == 401
    assert dw["stale_timestamp_status"] == x["signature"]["on_stale_timestamp"]["status"] == 401


# --------------------------------------------------------------------------- #
# 5) 문서
# --------------------------------------------------------------------------- #
def test_docs_cover_packaging_and_simulator() -> None:
    doc = read(DOCS)
    for token in (
        "171-A",
        "overlay-app/desktop/tauri.conf.json",
        "overlay-app/desktop/shortcuts.json",
        "overlay-app/desktop/updater-manifest.schema.json",
        "overlay-app/desktop/overlay-client-contract.json",
        "overlay-app/desktop/src-tauri/icons",
        "Alt+X",
        "Alt+C",
        "360",
        "520",
        "15MB",
        "80MB",
        "40",
        "95",
        "92",
        "nexa:overlay-ui:v1",
        "오프라인",
        "X-Nexa-Signature",
        "HMAC-SHA256",
        "X-Nexa-Timestamp",
        "X-Nexa-Event-Id",
        "300",
        "401",
        "409",
        "duplicate",
        "sequence_gap",
        "snapshot_mismatch",
        "ETag",
        "304",
        "50KB",
        "simulate_patch_webhook.py",
        "build_overlay_bundle.py",
        "tests/171a",
        "applied_deltas",
        "미검증",
    ):
        assert token in doc, f"문서에 {token!r} 누락"
    assert "cargo" in doc.lower() or "Rust" in doc
