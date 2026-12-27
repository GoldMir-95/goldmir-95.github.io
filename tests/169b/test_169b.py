"""169-B: 운영 상태(장애 복구 검증 항목) 카드 계약 — 합격 주장 금지."""
import pathlib, shutil, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = ROOT / "site/static/js/nexa-168-169b.js"

def test_recovery_items_match_169a_scenarios():
    s = JS.read_text(encoding="utf-8")
    for label in ["Sheets 장애 시 캐시 폴백", "검색 저장 장애 시 무중단 폴백",
                  "손상 JSON 빌드 차단", "오버레이 번들 용량 가드"]:
        assert label in s
    assert "OpsStatusCard" in s and "검증 항목" in s

def test_manifest_status_from_fetch_only():
    s = JS.read_text(encoding="utf-8")
    assert "/data/manifest.json" in s and "아직 없음" in s
    node = shutil.which("node")
    if node:
        r = subprocess.run([node, "-e",
            "const m=require(process.argv[1]); if(m.RECOVERY_ITEMS.length!==4)process.exit(1)",
            str(JS)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

def test_css_exists():
    css = (ROOT / "site/static/css/nexa-168-169b.css").read_text(encoding="utf-8")
    assert ".nx169-ops" in css and ".nx168-cluster" in css
