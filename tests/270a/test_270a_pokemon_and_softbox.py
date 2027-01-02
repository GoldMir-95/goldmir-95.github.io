#!/usr/bin/env python3
"""270-A: pokemon D-3 공식 재확인 결과 · 14허브 신선도 감사 · starrail/wuwa softBox.hidden 보완 검증.

    python3 -m pytest tests/270a -q
    python3 tests/270a/test_270a_pokemon_and_softbox.py

검증 범위
  1) Queue 1 — 2027-01-02 공식 재확인에서 변동(신규 캠페인 897 · Champions Helper 2027-01-02 12:09 갱신)을
     찾았으므로 data/apps.json `pokemon.updated` 는 "2026-12-15" 유지(임의 인상 금지) · 근거가 감사 문서에 있음.
  2) 14개 허브 updated 경과일 표가 data/apps.json 과 일치 · 14일 이상 3곳(pokemon·my·feed) 표시.
  3) Queue 2 — starrail·wuwa renderCodes 가 softBox.hidden 도 설정(1줄) · [hidden] CSS 규칙 존재 ·
     Node 하네스로 renderCodes 를 실제 실행해 soft 0건 → hidden true / soft 1건 → hidden false 확인.
  4) Queue 3 — 1월 창(2027-01-02~01-31) 만료 코드 3건 · 1월 일정 5건이 감사 문서와 일치.
  5) site/static/js/nexa-shared-data.js sha256 불변(읽기 전용 SSOT).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
APPS = ROOT / "data" / "apps.json"
DOC = ROOT / "docs" / "270a-freshness-audit-2027-01-02.md"
SHARED = ROOT / "site/static/js/nexa-shared-data.js"
CALENDAR = ROOT / "data/generated/calendar-events.json"
HUBS = ("starrail", "wuwa")
AS_OF = date(2027, 1, 2)
SHARED_SHA256 = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"
NODE = shutil.which("node")

# 2027-01-02 공식 재확인에서 변동을 찾지 못했을 때만 apps.json 의 pokemon.updated 를 이 값으로 올린다.
# 이번에는 변동이 있어 올리지 않았다(감사 문서 §1).
EXPECTED_POKEMON_UPDATED = "2026-12-15"
STALE_FLAG = "⚠ 예"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _apps() -> dict:
    return json.loads(_read(APPS))["apps"]


def _doc_rows() -> dict[str, str]:
    """감사 문서 §2 표에서 apps.json 슬러그가 있는 행만 뽑는다(코드 표면·일정 표면 제외)."""
    slugs = set(_apps())
    rows: dict[str, str] = {}
    for line in _read(DOC).splitlines():
        m = re.match(r"^\|\s*\d+\s*\|\s*`([a-z0-9\-]+)`\s*\|", line)
        if m and m.group(1) in slugs:
            rows[m.group(1)] = line
    return rows


# --------------------------------------------------------------------------- Queue 1


def test_pokemon_updated_kept_because_official_changes_found():
    apps = _apps()
    assert len(apps) == 14
    assert apps["pokemon"]["updated"] == EXPECTED_POKEMON_UPDATED, (
        "변동 발견 시 pokemon.updated 는 임의로 올리지 않는다(2026-12-15 유지)"
    )
    doc = _read(DOC)
    # 변동의 근거 URL·시각이 문서에 남아 있어야 '미변경'이 정당화된다.
    assert "champions-news.pokemon-home.com/en/page/897.html" in doc
    assert "New Year's Campaign 2027" in doc
    assert "2027-01-02 12:09" in doc
    assert "champions-helper.com/battle-data" in doc
    assert "브리두라스" in doc and "루카리오" in doc  # TOP10 신규 진입
    assert "무수정" in doc


def test_freshness_table_matches_apps_json():
    apps = _apps()
    rows = _doc_rows()
    assert set(rows) == set(apps), f"감사 표 누락: {set(apps) ^ set(rows)}"
    stale = set()
    for slug, meta in apps.items():
        updated = meta["updated"]
        elapsed = (AS_OF - date.fromisoformat(updated)).days
        row = rows[slug]
        assert f"| {updated} |" in row, (slug, row)
        assert f"{elapsed}일" in row, (slug, elapsed, row)
        flagged = STALE_FLAG in row
        assert flagged is (elapsed >= 14), (slug, elapsed, flagged)
        if flagged:
            stale.add(slug)
    assert stale == {"pokemon", "my", "feed"}
    # 21일 초과(age > 21) 경고 시작일은 updated + 22일
    assert "2027-01-06" in rows["pokemon"]  # 18일 + 4일 = 22일


# --------------------------------------------------------------------------- Queue 2


def _soft_block(html: str) -> str:
    i = html.index('var softBox = document.getElementById("code-soft");')
    j = html.index('if (softBox) softBox.innerHTML = g.soft.map(', i)
    return html[i:j]


@pytest.mark.parametrize("slug", HUBS)
def test_softbox_hidden_set_like_genshin(slug):
    html = _read(ROOT / f"site/extra/{slug}/index.html")
    assert html.count("softBox.hidden") == 1, slug
    assert "softBox.hidden = !g.soft.length;" in _soft_block(html), slug
    assert html.count("if (softBox) softBox.hidden = !g.soft.length;") == 1, slug
    # softLabel 은 기존 그대로(회귀 없음)
    assert "if (softLabel) softLabel.hidden = !g.soft.length;" in html, slug
    # hidden 속성이 실제로 비노출이 되는 규칙
    assert "[hidden] { display: none !important; }" in html, slug
    # 컨테이너·라벨 요소가 존재
    assert 'id="code-soft"' in html and 'id="code-soft-label"' in html, slug
    # 비교 기준: genshin 은 같은 의미를 한 줄로 이미 설정한다
    genshin = _read(ROOT / "site/extra/genshin/index.html")
    assert "softEl.hidden = softEl.previousElementSibling.hidden = !g.soft.length;" in genshin


def _extract_render_codes(html: str) -> str:
    start = html.index("  function renderCodes(nowOpt) {")
    k = html.index("{", start)
    depth = 0
    while True:
        ch = html[k]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        k += 1
    return html[start:k + 1]


NODE_HARNESS = r"""
const fs = require('fs');
const fnSrc = fs.readFileSync(process.argv[2], 'utf8');
const els = {};
function el(id) {
  return els[id] || (els[id] = { id, hidden: false, innerHTML: '', textContent: '', previousElementSibling: { hidden: false } });
}
global.document = { getElementById: el };
global.window = { NEXA_CODES: { verifiedAt: '2027-01-01 03:00 KST', expiryInfo: () => ({ dateLabel: '2027-01-10' }) } };
global.esc = s => String(s);
global.copyCode = () => {};
global.hubRedeemLink = () => '';
global.codeTag252 = () => '미검증';
global.shortNote252 = s => String(s || '');
global.codeDeadline252 = () => '';
let state = { active: [], soft: [], dead: [] };
global.hubCodes252 = () => state;
const renderCodes = new Function(fnSrc + '; return renderCodes;')();
const now = new Date('2027-01-02T15:00:00+09:00');

state = { active: [{ code: 'A1', reward: 'r', status: 'official_active' }], soft: [], dead: [] };
renderCodes(now);
const empty = {
  hidden: els['code-soft'].hidden,
  labelHidden: els['code-soft-label'].hidden,
  innerHTML: els['code-soft'].innerHTML,
};

state = { active: [], soft: [{ code: 'S1', reward: 'r', status: 'unverified', note: 'n' }], dead: [] };
renderCodes(now);
const filled = {
  hidden: els['code-soft'].hidden,
  labelHidden: els['code-soft-label'].hidden,
  hasS1: els['code-soft'].innerHTML.indexOf('S1') > -1,
};

console.log(JSON.stringify({ empty, filled }));
"""


@pytest.mark.skipif(not NODE, reason="node 없음 — renderCodes 실행 검사 생략")
@pytest.mark.parametrize("slug", HUBS)
def test_render_codes_sets_softbox_hidden_in_dom_stub(slug):
    html = _read(ROOT / f"site/extra/{slug}/index.html")
    with tempfile.TemporaryDirectory() as td:
        fn = Path(td) / "render_codes.js"
        fn.write_text(_extract_render_codes(html), encoding="utf-8")
        harness = Path(td) / "harness.js"
        harness.write_text(NODE_HARNESS, encoding="utf-8")
        r = subprocess.run([NODE, str(harness), str(fn)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    # soft 0건 → 라벨과 컨테이너 모두 hidden (보완 전에는 컨테이너 hidden 이 false 로 남았다)
    assert out["empty"] == {"hidden": True, "labelHidden": True, "innerHTML": ""}, out["empty"]
    # soft 1건 → 다시 표시 + 내용 렌더
    assert out["filled"] == {"hidden": False, "labelHidden": False, "hasS1": True}, out["filled"]


# --------------------------------------------------------------------------- Queue 3


def _code_entries() -> list[dict]:
    out = []
    for line in _read(SHARED).splitlines():
        s = line.strip().rstrip(",")
        if s.startswith('{"g":'):
            out.append(json.loads(s))
    return out


def test_january_expiry_scan_matches_doc():
    codes = _code_entries()
    assert len(codes) == 79  # 활성 35 + 만료 44
    jan = []
    for c in codes:
        e = c.get("expireAt") or c.get("ends") or c.get("expireDate") or ""
        if len(e) >= 10 and "2027-01-02" <= e[:10] <= "2027-01-31":
            jan.append((c["code"], c["g"], e))
    assert sorted(jan) == sorted([
        ("HAPPYNEWYEAR", "genshin", "2027-01-10T01:00"),
        ("TSARITSASCALLTOARMS", "genshin", "2027-01-16T00:59"),
        ("TSARITSA", "genshin", "2027-01-31T01:00"),
    ]), jan
    dead = {c["code"]: c for c in codes if c.get("s") == "dead"}
    assert "10M1NTRNR" in dead and dead["10M1NTRNR"].get("expireDate") == "2026-12-31"

    doc = _read(DOC)
    for code, _g, _e in jan:
        assert f"`{code}`" in doc, code
    assert "`10M1NTRNR`" in doc
    assert "2027-01-10 01:00" in doc and "2027-01-16 00:59" in doc and "2027-01-31 01:00" in doc


def test_january_calendar_events_match_doc():
    events = json.loads(_read(CALENDAR))["events"]
    jan = []
    for e in events:
        st = (e.get("start") or "")[:10]
        if "2027-01-02" <= st <= "2027-01-31":
            jan.append(e["id"])
    assert jan == ["p-banner", "k-bp", "t-next", "l-next", "a-release"], jan
    doc = _read(DOC)
    for eid in jan:
        assert f"`{eid}`" in doc, eid
    # note 에만 있는 1월 마감 2건
    for eid in ("g-open", "g-quest"):
        assert f"`{eid}`" in doc, eid
    assert "2027-01-26 15:59" in doc and "2027-01-27 00:59" in doc
    # 공식 재확인에서만 포착한 신규 캠페인 마감(01-14)
    assert "2027-01-14 10:59 KST" in doc


# --------------------------------------------------------------------------- 불변 가드


def test_shared_data_sha256_unchanged():
    digest = hashlib.sha256(SHARED.read_bytes()).hexdigest()
    assert digest == SHARED_SHA256, digest


TESTS = (
    test_pokemon_updated_kept_because_official_changes_found,
    test_freshness_table_matches_apps_json,
    test_softbox_hidden_set_like_genshin,
    test_render_codes_sets_softbox_hidden_in_dom_stub,
    test_january_expiry_scan_matches_doc,
    test_january_calendar_events_match_doc,
    test_shared_data_sha256_unchanged,
)


def main() -> int:
    passed = skipped = failed = 0
    for t in TESTS:
        try:
            if t is test_render_codes_sets_softbox_hidden_in_dom_stub and not NODE:
                skipped += 1
                print(f"SKIP {t.__name__}: node 없음")
                continue
            if t is test_softbox_hidden_set_like_genshin or t is test_render_codes_sets_softbox_hidden_in_dom_stub:
                for slug in HUBS:  # parametrize 를 수동 실행
                    t(slug)
            else:
                t()
            passed += 1
            print(f"PASS {t.__name__}")
        except BaseException as exc:  # noqa: BLE001 — 단독 실행 러너
            if exc.__class__.__name__ == "Skipped":
                skipped += 1
                print(f"SKIP {t.__name__}: {exc}")
            else:
                failed += 1
                print(f"FAIL {t.__name__}: {exc!r}")
    print(f"\n270a pokemon/softbox: {passed} passed, {skipped} skipped, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
