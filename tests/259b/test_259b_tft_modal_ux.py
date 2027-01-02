#!/usr/bin/env python3
"""259-B: /tft/ 덱 상세 모달 UX 대개편 · 증강 등급 73/73 배지 점등 · 5대 게임 필터 v2 통일 가드.

    python3 -m pytest tests/259b -q
    python3 tests/259b/test_259b_tft_modal_ux.py

검증 범위
  1) 모달 탭 5개(슬림 세그먼트) vs 액션 4개(헤더 우측 컴팩트 그룹) 분리 · 구 알약 목차 제거
  2) 공유 포맷 미리보기 기본 숨김 + 공유 버튼 클릭 시에만 열림
  3) 공유 텍스트가 라이브 하이드레이션 수치 + https://tierq.pages.dev/tft/#deck-… 로 동기화
     (구 정적 수치 4.32/53.1%·구 도메인 goldmir-95.github.io·[NEXA TFT] 0건)
  4) 스탯 1줄 4열 컴팩트 바 + 보조 표본 수 · 백드롭/z-index 상향(뒤쪽 비침 0)
  5) 증강 등급 73/73 — recommended_augments[].grade 우선(실버 14·골드 29·프리즘 30, 그 외 추천 0)
  6) 5대 게임 필터 v2 슬림 세그먼트(border-radius 10px · 44px 터치) · 공통 CSS 링크
  7) 동결 파일 nexa-shared-data.js sha256 불변
  ※ node 가 없으면 JS 실행 테스트는 skip 한다.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TFT = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
TFT_CSS = (ROOT / "site/static/css/tierq-259b-tft-modal.css").read_text(encoding="utf-8")
V2_CSS = (ROOT / "site/static/css/tierq-259b-v2-controls.css").read_text(encoding="utf-8")
NEXA132 = (ROOT / "site/static/js/nexa-132b.js").read_text(encoding="utf-8")
META = json.loads((ROOT / "data/tft/meta.json").read_text(encoding="utf-8"))
SHARED_HASH = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"


def _node(script: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node 없음 — JS 실행 테스트 skip")
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, cwd=ROOT, timeout=60)
    assert out.returncode == 0, out.stderr
    return out.stdout


def _hub_decks() -> list[dict]:
    m = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', TFT, re.S)
    assert m, "#tft-data 블록 없음"
    return json.loads(m.group(1))["decks"]


def _hub_augments() -> list[dict]:
    m = re.search(r'"augments":\s*(\[.*?\])\s*,\s*"augFit"', TFT, re.S)
    assert m, "인라인 augments 20종 표 없음"
    return json.loads(m.group(1))


# --------------------------------------------------------------------------- #
# 1) 탭 vs 액션 분리 · 공유 기본 숨김 · 스탯 바 · 오버레이
# --------------------------------------------------------------------------- #
def test_modal_header_actions_and_tab_segment():
    for bid in ('id="b069-fav"', 'id="dg-copy"', 'id="b070-memo"', 'id="dg-share"'):
        assert bid in TFT, bid
    assert 'class="m-actions nx2-segv2 t259b-actions"' in TFT
    assert 'class="dg-nav nx2-segv2 t259b-tabs"' in TFT
    assert "var tabsHtml = [['overview', '개요'], ['units', '구성원'], ['board', '배치'], ['leveling', '레벨업'], ['augments', '증강']]" in TFT
    # 구 알약 목차(가이드 목차)와 그 안의 액션 버튼 혼재 제거
    assert 'aria-label="가이드 목차"' not in TFT
    assert 'data-dg-sec="\'+i+\'"' not in TFT
    # 액션 그룹은 헤더 안에 있다
    head = TFT.split('<div class="m-head t259b-head">', 1)[1].split("'<nav class=\"dg-nav", 1)[0]
    for bid in ("b069-fav", "dg-copy", "b070-memo", "dg-share"):
        assert f'id="{bid}"' in head, bid
    # 모달 탭은 1줄 슬림 세그먼트(스크롤)로 고정
    assert ".modal-box .dg-nav.t259b-tabs {" in TFT_CSS
    assert "flex-wrap: nowrap" in TFT_CSS and "border-radius: 10px" in TFT_CSS
    assert "min-height: 44px" in TFT_CSS


def test_share_preview_hidden_by_default_and_popover():
    assert '<div class="t259b-share-wrap" id="dg-share-wrap" hidden>' in TFT
    assert 'id="dg-share" aria-expanded="false" aria-controls="dg-share-wrap"' in TFT
    for fmt in ("oneline", "detail", "board"):
        assert f'data-share-fmt="{fmt}"' in TFT
    assert "shareWrap.hasAttribute('hidden')" in TFT
    assert "shareWrap.removeAttribute('hidden')" in TFT
    assert ".modal-box .t259b-share-wrap[hidden] { display: none !important; }" in TFT_CSS
    # 구 132-B 미리보기 박스는 새 모달에서 주입하지 않는다
    assert 'modalBox.querySelector(".t259b-share-wrap")' in NEXA132
    assert 'modalBox.querySelector(".t259b-share-wrap")) return;' in NEXA132
    assert 'btn.textContent = "덱 카드 공유"' in NEXA132  # marker 유지(구 모달 폴백)
    assert 'modalBox.querySelector(".nx138-share")' in NEXA132


def test_compact_stat_bar_and_overlay_layering():
    assert 'class="m-stats t259b-statbar"' in TFT
    for label in ("평균 등수", "순방률", "1등 확률", "픽률"):
        assert f"<span>{label}</span>" in TFT, label
    assert 'class="t259b-statnote"' in TFT
    assert "'표본 ' + (d.stats.games || '—')" in TFT
    assert "<span>표본</span>" not in TFT  # 5칸 세로 카드 제거
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in TFT_CSS
    # 백드롭/z-index 상향 + 뒤쪽 ↑ 버튼·필터 비침 차단
    assert "z-index: 300" in TFT_CSS
    assert "rgba(4, 4, 10, .97)" in TFT_CSS
    assert "body.t259b-modal-open #b069-top" in TFT_CSS
    assert "document.body.classList.add('t259b-modal-open')" in TFT
    assert "document.body.classList.remove('t259b-modal-open')" in TFT
    # 탭 → 섹션 매핑(개요/구성원/배치/레벨업/증강)
    for sec in ("overview", "units", "board", "leveling", "augments"):
        assert f'data-sec="{sec}"' in TFT, sec


# --------------------------------------------------------------------------- #
# 2) 공유 텍스트 = 라이브 수치 + 운영 주소
# --------------------------------------------------------------------------- #
def test_share_and_memo_live_numbers_and_canonical_domain():
    assert "var T259B_TFT_URL = 'https://tierq.pages.dev/tft/';" in TFT
    assert "[TIERQ TFT]" in TFT
    assert "goldmir-95.github.io" not in TFT
    assert "[NEXA TFT]" not in TFT
    assert "[NEXA TFT]" not in NEXA132
    # 미러에서도 운영 주소로 나가는 공유 링크
    assert "https://tierq.pages.dev/tft/#deck-" in NEXA132
    assert "location.origin + location.pathname + \"#deck-\"" not in NEXA132


def test_share_text_function_uses_live_deck_values():
    a = TFT.index("var T259B_TFT_URL =")
    b = TFT.index("function t259bStoredFmt()")
    funcs = TFT[a:b]
    script = (
        "const esc = (s) => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;');\n"
        + funcs
        + """
const deck = { id:'ashe', name:'전쟁기계 애쉬 리롤', tier:'S', tempo:'리롤', carry:'애쉬',
  traits_meta:[{short_label:'4전쟁기계'},{short_label:'4비치 팝'}],
  stats:{avg:'4.17', top4:'58.0%', win:'9.31%', pick:'0.20%'},
  units:[{n:'애쉬', pos:'3-0', items:['무한의 대검']},{n:'애니', pos:'0-3', items:[]}] };
console.log(JSON.stringify({
  oneline: t259bShareText(deck,'oneline'),
  detail: t259bShareText(deck,'detail'),
  board: t259bShareText(deck,'board'),
}));
"""
    )
    r = json.loads(_node(script))
    url = "https://tierq.pages.dev/tft/#deck-ashe"
    for k in ("oneline", "detail", "board"):
        assert r[k].startswith("[TIERQ TFT] S티어 전쟁기계 애쉬 리롤"), (k, r[k][:60])
        assert url in r[k], (k, r[k][-80:])
        assert "goldmir-95.github.io" not in r[k]
    assert "평균 4.17등 · TOP4 58.0% · 1등 9.31%" in r["detail"]
    assert "4.32" not in r["detail"] and "53.1%" not in r["detail"]
    assert "배치(앞줄→뒷줄)" in r["board"] and "애니" in r["board"]
    assert "애쉬, 애니" in r["oneline"]


def test_deck_memo_live_and_canonical_url():
    a = TFT.index("var T259B_TFT_URL =")
    b = TFT.index("function t259bStoredFmt()")
    m0 = TFT.index("function b070DeckMemo(d){")
    m1 = TFT.index("/* 071-B: 보유 유닛으로 덱 찾기", m0)
    decks = _hub_decks()
    deck = dict(decks[0])
    deck["stats"] = {"avg": "4.17", "top4": "58.0%", "win": "9.31%", "pick": "0.20%", "games": "141,739판"}
    deck["tier"] = "S"
    script = (
        "const esc = (s) => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;');\n"
        + TFT[a:b] + "\n" + TFT[m0:m1]
        + "\nconst d = " + json.dumps(deck, ensure_ascii=False) + ";\nconsole.log(b070DeckMemo(d));\n"
    )
    out = _node(script)
    assert out.startswith("[TIERQ TFT] 전쟁기계 애쉬 리롤 (S 티어 · ")
    assert "평균 등수 4.17 · 순방률 58.0% · 픽률 0.20%" in out
    assert "https://tierq.pages.dev/tft/#deck-ashe" in out
    assert "goldmir-95.github.io" not in out and "[NEXA TFT]" not in out


# --------------------------------------------------------------------------- #
# 3) 증강 등급 73/73 배지 — recommended_augments[].grade 우선
# --------------------------------------------------------------------------- #
def test_augment_grade_source_priority_static():
    assert "SSOT/meta-light.json" in TFT
    assert "var g = (a.g && order.indexOf(a.g) >= 0) ? a.g : table[a.n];" in TFT
    assert "d.recommended_augments = x.recommended_augments" in TFT
    assert "/assets/data/tft/meta-light.json" in TFT
    assert "meta-light.json" in TFT
    # 등급 출처가 없을 때만 '그 외 추천' (257-B 계약 유지)
    assert "그 외 추천" in TFT
    tot = sum(len(d.get("recommended_augments") or []) for d in META["decks"])
    assert tot == 73


def test_augment_groups_73_of_73_badges_and_grade_wins():
    a = TFT.index("function t257AugGroups(d) {")
    b = TFT.index("function t257ItemChips(d) {", a)
    func = TFT[a:b]
    decks = [{"id": d["id"], "recommended_augments": d.get("recommended_augments") or []} for d in META["decks"]]
    script = (
        "const esc = (s) => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;');\n"
        "const D = { augments: " + json.dumps(_hub_augments(), ensure_ascii=False) + " };\n"
        + func
        + "\nconst decks = " + json.dumps(decks, ensure_ascii=False) + ";\n"
        + """
let html = '';
for (const d of decks) html += t257AugGroups(d);
const badges = [...html.matchAll(/class="t257-aug-grade g-([^"]+)"/g)].map(m => m[1]);
const counts = {};
badges.forEach(g => { counts[g] = (counts[g] || 0) + 1; });
const items = (html.match(/<li>/g) || []).length;
// 우선순위 확인: 인라인 20종 표는 '골드'지만 SSOT 등급은 '프리즘'인 증강
const deck = decks.find(d => d.recommended_augments.some(a => a.name === '파묻힌 보물 III'));
const piece = t257AugGroups(deck);
const li = piece.split('<li>').find(x => x.includes('파묻힌 보물 III')) || '';
console.log(JSON.stringify({ items, badges: badges.length, counts, unknown: (html.match(/그 외 추천/g) || []).length,
  buriedBadge: (li.match(/class="t257-aug-grade g-([^"]+)"/) || [])[1] }));
"""
    )
    r = json.loads(_node(script))
    assert r["items"] == 73 and r["badges"] == 73
    assert r["counts"] == {"실버": 14, "골드": 29, "프리즘": 30}, r["counts"]
    assert r["unknown"] == 0
    assert r["buriedBadge"] == "프리즘", r["buriedBadge"]


def test_modal_reuses_graded_aug_groups():
    assert '<div class="m-sec t259b-augs" data-sec="augments">' in TFT
    assert "t257AugGroups(d) +" in TFT
    assert "t259bRefreshModalAugs" in TFT


# --------------------------------------------------------------------------- #
# 4) 5대 게임 필터 v2 통일 (border-radius 10px · 44px 터치)
# --------------------------------------------------------------------------- #
def test_v2_controls_shared_css_and_five_hubs():
    assert ".nx2-segv2 {" in V2_CSS
    assert "border-radius: 10px" in V2_CSS
    assert "min-height: 44px" in V2_CSS
    for sel in (
        ".t251b form.nx2-segv2",
        ".arc-adv-body .fbar .fgroup.nx2-segv2",
        "#party-chips.nx2-segv2",
        ".co-toolbar .co-chips.nx2-segv2",
    ):
        assert sel in V2_CSS, sel
    pages = {g: (ROOT / f"site/extra/{g}/index.html").read_text(encoding="utf-8") for g in
             ("tft", "lol", "arc-raiders", "maplestory", "codes")}
    for g, html in pages.items():
        assert "tierq-259b-v2-controls.css" in html, g
    assert 'class="nx2-segv2 nx2-segv2--field t251b-seg"' in pages["lol"]
    assert pages["arc-raiders"].count('class="fgroup nx2-segv2"') == 6
    assert 'id="party-chips" class="nx2-segv2"' in pages["maplestory"]
    assert pages["codes"].count('class="co-chips nx2-segv2"') == 2
    # /tft/ 모달 CSS 2종도 링크
    assert "tierq-259b-tft-modal.css" in pages["tft"]


def test_frozen_shared_data_unchanged():
    p = ROOT / "site/static/js/nexa-shared-data.js"
    assert hashlib.sha256(p.read_bytes()).hexdigest() == SHARED_HASH


def main() -> int:
    fns = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in fns:
        fn()
        print("ok", name)
    if shutil.which("node"):
        a = TFT.index("var T259B_TFT_URL =")
        code = "const esc = (s) => String(s);\n" + TFT[a:TFT.index("function openDeck(")]
        tmp = ROOT / "tests" / "259b" / "_t259b_snippet.js"
        tmp.write_text(code, encoding="utf-8")
        try:
            subprocess.run(["node", "--check", str(tmp)], check=True)
        finally:
            tmp.unlink(missing_ok=True)
    print(f"259b OK ({len(fns)} tests)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
