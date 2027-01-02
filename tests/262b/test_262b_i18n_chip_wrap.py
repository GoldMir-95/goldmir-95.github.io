"""262-B: en/zh-Hant 홈 .nh-chip 줄바꿈 보정 가드 (오프라인)."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
def main():
    css = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")
    assert 'html[lang="en"] .nh-chips' in css and 'html[lang="zh-Hant"] .nh-chips' in css
    block = css.split("262-B", 1)[1]
    assert "flex-wrap: wrap" in block and "white-space: normal" in block
    # 한국어 홈 기본 규칙(한 줄 말줄임)은 그대로 유지
    assert re.search(r"\.nh-chip \{[^}]*white-space: nowrap", css)
    assert "adsbygoogle" not in css.lower()
    print("262b i18n chip wrap ok")
if __name__ == "__main__":
    main()

def test_main():
    main()
