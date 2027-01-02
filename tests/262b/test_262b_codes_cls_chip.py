"""262-B Queue 2: /codes/ 잔여 CLS 높이 예약 + /pokemon/ 탭 잘림 + en 홈 탭 wrap 가드 (오프라인)."""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _block(text, marker):
    assert marker in text, f"marker not found: {marker}"
    return text.split(marker, 1)[1]


def main():
    codes = (ROOT / "site/extra/codes/index.html").read_text(encoding="utf-8")
    segv2 = (ROOT / "site/static/css/tierq-260b-segv2.css").read_text(encoding="utf-8")
    home = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")

    # 1) /codes/ CLS: KPI 숫자 슬롯 고정으로 요약 wrap 불변
    blk = _block(codes, "262-B /codes/ 390")
    assert re.search(r"#kpi-active[^{]*#kpi-soon\{[^}]*min-width:2ch", blk)
    assert re.search(r"#kpi-unused\{[^}]*min-width:5ch", blk)
    # ≤380px 요약 boot 예약(91px 축소 시프트) 해제
    assert re.search(r"@media \(max-width:380px\)\{html\.nx-codes-boot #co-summary\{min-height:0\}\}", blk)
    # #co-next 폭 구간별 최종 높이 예약 — boot·상시 동일 값이라 해제 시프트 없음
    for bp, h in [(None, "61px"), ("740px", "95.5px"), ("640px", "88px"),
                  ("395px", "108.5px"), ("370px", "142.5px")]:
        rule = r"body #co-next,html\.nx-codes-boot #co-next\{min-height:" + re.escape(h) + r"\}"
        if bp is None:
            assert re.search(rule, blk), h
        else:
            assert re.search(r"@media \(max-width:" + bp + r"\)\{" + rule + r"\}", blk), (bp, h)
    # noscript에서는 상시 예약도 해제(빈 바 방지)
    assert "body #co-next{min-height:0!important}" in codes
    # 기존 260-B 툴바 예약 유지, 광고 추가 없음
    assert "body .co-toolbar #chips-active{min-height:102px}" in codes
    assert "adsbygoogle" not in blk.lower()

    # 2) /pokemon/ 탭 잘림: segv2 CSS 전용, pokemon 스코프 한정
    pblk = _block(segv2, "262-B /pokemon/ 390px")
    assert '@media (max-width: 640px)' in pblk
    for sel in [".nx-tabbar-inner", ".nx-tabs", ".nx-tabs .nx-tab", ".nx-tabbar-meta"]:
        assert f'html[data-nxs-game="pokemon"] {sel}' in pblk, sel
    assert "flex-wrap: wrap" in pblk and "flex: 1 1 100%" in pblk
    assert re.search(r"\.nx-tab \{[^}]*padding: 8px 2px;[^}]*white-space: nowrap", pblk, re.S)
    # 스코프 밖 전역 .nx-tab 규칙을 새로 만들지 않음(silver-palace 무회귀)
    assert not re.search(r"(?m)^\.nx-tab", pblk)
    assert "silver-palace" not in pblk.split("*/", 1)[1]

    # 3) /en/ 홈 카테고리 탭: 컨테이너 wrap 보완, 한국어 규칙 유지
    hblk = _block(home, "262-B Queue 2: 위 보정은")
    assert 'html[lang="en"] .nh-tabs' in hblk and 'html[lang="zh-Hant"] .nh-tabs' in hblk
    assert "flex-wrap: wrap" in hblk and "flex: 1 1 auto" in hblk
    assert re.search(r"\.nh-tabs \[role=\"tab\"\] \{[^}]*flex: none", home)  # ko 기본 유지
    assert "adsbygoogle" not in hblk.lower()

    print("262b codes cls + pokemon/en chip ok")


if __name__ == "__main__":
    main()


def test_main():
    main()
