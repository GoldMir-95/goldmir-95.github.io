"""228-B TFT: 1클릭 공유 3줄 규격(#396 메이플·명조 통일) + 추천 덱 카드 문구 다이어트."""
import json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT/"site/extra/tft/index.html").read_text(encoding="utf-8")
JS = (ROOT/"site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")
CSS = (ROOT/"site/static/css/tierq-211b-tft.css").read_text(encoding="utf-8")

def _node(script):
    out = subprocess.run(["node","-e",script],cwd=ROOT,capture_output=True,text=True,timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)

def test_share_text_three_lines_fixed_url():
    d = _node("""
const a=require('./site/static/js/tierq-211b-tft.js');
const data={patch:{currentVersion:'19.1'},components:[{k:'bow',n:'곡궁'},{k:'glove',n:'연습용 장갑'}],
  items:[{n:'최후의 속삭임'}],decks:[{id:'d1'}]};
console.log(JSON.stringify({
 picked:a.buildShareText(data,{bow:2,glove:1},
   [{name:'테스트 덱',tier:'S',craftableCount:1,totalItems:3},{name:'둘째'}]),
 empty:a.buildShareText(data,{},[]), url:a.SHARE_URL}));
""")
    lines = d["picked"].split("\n")
    assert len(lines) == 3
    assert lines[0].startswith("[TIERQ TFT] 패치 19.1 · 재료 3개: 곡궁×2, 연습용 장갑")
    assert lines[1] == "1순위 테스트 덱 (S) · 완성 1/3개 · 겹치는 덱 2종"
    assert lines[2] == "https://tierq.pages.dev/tft/" == d["url"]
    assert d["empty"].split("\n")[2] == "https://tierq.pages.dev/tft/"
    assert "tft-mat" not in d["picked"]  # 공유문은 고정 URL, 해시는 주소창에만

def test_share_button_toast_fallback_44px():
    assert 'class="tq211-reset tq228-share" data-tq211-share' in JS
    assert "선택 공유" in JS and "3줄 요약 복사" in JS
    assert 'data-tq228-toast role="status" aria-live="polite"' in JS
    assert "navigator.clipboard.writeText" in JS          # 1차 클립보드
    assert 'document.execCommand("copy")' in JS           # 폴백(명조 legacyCopy 패턴)
    assert "복사하지 못했어요. " in JS                      # 실패 시 원문 안내(메이플 패턴)
    assert ".tq228-share { min-width: 44px; min-height: 44px; }" in CSS
    assert ".tq228-toast.show" in CSS

def test_card_text_diet_chips():
    for tag in ["✓ 완성", "+1재료", "대체", "부족", "tq228-patch", "tq228-chip", "tq228-meta"]:
        assert tag in JS, tag
    for gone in ["바로 만들 수 있어요", "재료 하나만 더 있으면", "남은 재료로 되는 대체템",
                 "덱 완성까지 부족", "가진 재료를 누르면 완성 가능한 덱부터 보여줘요",
                 "아직 바로 완성되는 아이템은 없어요"]:
        assert gone not in JS, gone
    assert "재료 1개 더면" in JS and "전환 가이드" in JS  # 211b 기존 계약 유지
    assert "@media (max-width: 480px)" in CSS and ".tq228-row" in CSS

def test_no_regression_entrypoints():
    # 211b/212b/213b + 즐겨찾기만 토글 무회귀(정적 계약)
    assert 'data-tierq-211b", "tft-material-decks"' in JS
    assert "data-tq212-q" in JS and "data-tq212-builds-more" in JS
    assert PAGE.count('id="tierq-211b-tft"') == 1
    assert 'id="deck-fav-only"' in PAGE and "toggleDeckFavOnly()" in PAGE
    assert 'aria-pressed="false" onclick="toggleDeckFavOnly()"' in PAGE
