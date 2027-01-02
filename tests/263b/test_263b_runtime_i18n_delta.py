"""263-B delta: 132b 외 런타임 JS en/zh-Hant 한국어 노출 4곳+잠재 1곳 가드."""
import pathlib, shutil, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT / p).read_text()
def main():
    chrome = read("site/static/js/chrome.js")
    assert "copiedLabel" in chrome and "✓ Copied" in chrome and "✓ 已複製" in chrome
    assert chrome.count("copiedLabel()") >= 2  # aria-live + 버튼 라벨
    hub = read("site/static/js/hub.js")
    assert "gameLabelByKoName" in hub and "Genshin Impact" in hub and "原神" in hub
    b175 = read("site/static/js/nexa-175-176b.js")
    assert "typeBadges" in b175 and "LoL champion" in b175 and "LoL 英雄" in b175
    img = read("site/static/js/nexa-image-system.js")
    assert "portraitWord" in img and "portrait" in img and "肖像" in img
    search = read("site/static/js/search.js")
    assert "catBadgeLabel" in search and "ARC Raiders" in search and "MapleStory" in search
    if shutil.which("node"):
        for f in ("chrome.js", "hub.js", "nexa-175-176b.js", "nexa-image-system.js", "search.js"):
            r = subprocess.run(["node", "--check", str(ROOT / "site/static/js" / f)], capture_output=True, text=True)
            assert r.returncode == 0, (f, r.stderr)
    print("263b runtime i18n delta guards ok")
if __name__ == "__main__":
    main()
