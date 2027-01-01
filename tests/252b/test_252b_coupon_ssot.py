"""252-B — 쿠폰 SSOT 단일화: 허브 3곳(원신·스타레일·명조)이 로컬 목록 없이
공용 데이터(NEXA_CODES)를 직접 렌더하고, codes/calendar 문구가 만료 후 상태와 맞는지.

    python3 -m pytest tests/252b -q
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
HUBS = {
    "genshin": "site/extra/genshin/index.html",
    "starrail": "site/extra/starrail/index.html",
    "wuwa": "site/extra/wuwa/index.html",
}


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def ssot_counts():
    js = """
const C = require('./site/static/js/nexa-shared-data.js');
const now = new Date('2027-01-01T00:22:00+09:00');
const split = C.splitCodes(now);
const out = {};
for (const g of ['genshin','starrail','wuwa']) {
  const act = split.active.filter(c => c.g === g);
  out[g] = {
    active: act.filter(c => ['official_active','user_reported_success'].includes(C.classifyCodeStatus(c, now))).map(c => c.code),
    soft: act.filter(c => !['official_active','user_reported_success'].includes(C.classifyCodeStatus(c, now))).map(c => c.code),
    dead: split.expired.filter(c => c.g === g).map(c => c.code),
  };
}
console.log(JSON.stringify({verifiedAt: C.verifiedAt, games: out}));
"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_hubs_have_no_local_coupon_lists():
    for game, path in HUBS.items():
        html = read(path)
        for var in ("CODES_OK", "CODES_ACTIVE", "CODES_SOFT", "CODES_DEAD", "CODES_EXPIRED"):
            assert f"var {var}" not in html, (game, var)
        # 하드코딩 코드 행({ code: "..." })이 남아 있으면 SSOT 단일화가 아니다.
        assert not re.findall(r'\{ code: "[A-Z0-9]+"', html), game
        assert "252-B" in html and "splitCodes" in html and "classifyCodeStatus" in html, game
        assert "nexa-shared-data.js" in html, game


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음 — 쿠폰 SSOT 카운트 검사 생략")
def test_static_counts_match_ssot_active():
    data = ssot_counts()
    gi, sr, wu = (read(HUBS[g]) for g in ("genshin", "starrail", "wuwa"))
    assert f'<small id="tabcount-codes">{len(data["games"]["genshin"]["active"])}</small>' in gi
    assert f'id="rail-code-count">{len(data["games"]["genshin"]["active"])}개</span>' in gi
    assert f'<small id="tabcount-codes">{len(data["games"]["starrail"]["active"])}</small>' in sr
    assert f'id="code-count">{len(data["games"]["starrail"]["active"])}개 활성</span>' in sr
    assert f'id="code-dead-count">{len(data["games"]["starrail"]["dead"])}개</span>' in sr
    assert f'id="quick-code-count">{len(data["games"]["starrail"]["active"])}</span>' in sr
    assert f'<small id="tabcount-codes">{len(data["games"]["wuwa"]["active"])}</small>' in wu
    # 스타레일 정적 히어로 = SSOT 활성 첫 3개(JS 렌더와 동일)
    hero = re.findall(r'class="sr-hero-code" onclick="copyCode\(\'([A-Z0-9]+)\'\)"', sr)
    assert hero == data["games"]["starrail"]["active"][:3]


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음 — 쿠폰 SSOT 카운트 검사 생략")
def test_checked_label_uses_verified_at():
    data = ssot_counts()
    for path in HUBS.values():
        html = read(path)
        assert f"공용 데이터 점검 {data['verifiedAt']}" in html, path
        assert "verifiedAt" in html, path


def test_codes_calendar_wording_after_expiry():
    codes = read("site/extra/codes/index.html")
    assert "미검증(제보만) 코드로 분류했습니다" in codes
    assert "미검증(제보만) 코드로 분류합니다" not in codes
    assert "만료 전 미검증 분류" in codes
    cal = read("site/extra/calendar/index.html")
    assert "2027-01-01 기준" in cal
    assert 'short: "10M1NTRNR 만료됨", checked: "2027-01-01 00:00 KST"' in cal
    assert "2026-12-31까지 유효했고 2027-01-01 00:00 KST부터 만료" in cal


def test_no_adsense_in_touched_pages():
    for path in list(HUBS.values()) + ["site/extra/codes/index.html", "site/extra/calendar/index.html"]:
        html = read(path).lower()
        assert "googlesyndication" not in html and "adsbygoogle" not in html, path
