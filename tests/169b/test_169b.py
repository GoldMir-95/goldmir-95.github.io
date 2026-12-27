"""169-B 후속(184-B): 내부 운영 카드는 공개 화면에서 제거됐다 — 재도입 금지."""
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = ROOT / "site/static/js/nexa-168-169b.js"

def test_ops_card_not_rendered():
    s = JS.read_text(encoding="utf-8")
    for label in ["OpsStatusCard", "장애 복구 검증 항목", "데이터 매니페스트",
                  "RECOVERY_ITEMS", "PREFLIGHT_ITEMS"]:
        assert label not in s, label

def test_search_cluster_kept():
    s = JS.read_text(encoding="utf-8")
    assert "data-search-empty" in s and "variants" in s

def test_css_exists():
    css = (ROOT / "site/static/css/nexa-168-169b.css").read_text(encoding="utf-8")
    assert ".nx168-cluster" in css and ".nx169-ops" not in css
