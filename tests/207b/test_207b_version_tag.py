#!/usr/bin/env python3
"""207-B 묶음 C (P1-4) — 원신·명조 모바일 390px 버전 태그 잘림 수리 정적 검사.

실행: python3 tests/207b/test_207b_version_tag.py

원인: nexa-202b-parity.css 의 칩 규칙(inline-flex·white-space:nowrap·pill)이
span·b·small 3줄 카드인 .gi-version-tag/.wu-version-tag 에도 적용돼
모바일에서 한 줄로 눌리며 잘렸다(원신 82px·명조 149px).
수리: ① parity 칩 셀렉터에서 두 클래스 제외 ② 각 허브 모바일 미디어쿼리에
max-width:100%·white-space:normal·overflow-wrap 명시.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
fails = []


def chk(cond, msg):
    print(("OK " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def rules(css):
    """(selector, body) 목록 — 주석 제거 후 단순 파싱 (중첩 @media 내부 규칙 포함)."""
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(s.strip(), b.strip())
            for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", body)]


HUBS = [("genshin", "gi", "218px"), ("wuwa", "wu", "208px")]
parity = read("site/static/css/nexa-202b-parity.css")

# 1) parity: 버전 태그가 칩 규칙(nowrap/inline-flex)에 다시 묶이지 않는다
chk(parity.count("{") == parity.count("}"), "parity CSS 중괄호 균형")
for _, prefix, _ in HUBS:
    cls = f".{prefix}-version-tag"
    bad = [(s, b) for s, b in rules(parity)
           if cls in s and ("nowrap" in b or "inline-flex" in b)]
    chk(not bad, f"parity 에 {cls} nowrap/inline-flex 규칙 0 (실제 {len(bad)})")
    # 주석 속 언급은 허용, 셀렉터로는 등장하지 않아야 한다
    in_selector = [s for s, _ in rules(parity) if cls in s]
    chk(not in_selector, f"parity 셀렉터에 {cls} 없음 (실제 {in_selector})")
# 칩 규칙 자체는 살아 있어야 한다 (다른 배지 회귀 방지)
chip = [(s, b) for s, b in rules(parity)
        if ".gi-code-badge" in s and "white-space: nowrap" in b]
chk(len(chip) == 1, f"parity 칩 규칙 유지 (실제 {len(chip)})")

for hub, prefix, min_w in HUBS:
    html = read(f"site/extra/{hub}/index.html")
    # 규칙 파싱은 <style> 블록만 (본문 JS 의 중괄호·주석에 걸리지 않게)
    style = "\n".join(re.findall(r"<style>(.*?)</style>", html, flags=re.S))
    cls = f".{prefix}-version-tag"

    # 2) 마크업: 3줄 카드(span/b/small) 그대로
    m = re.search(rf'<div class="{prefix}-version-tag"[^>]*>(.*?)</div>',
                  html, flags=re.S)
    chk(m is not None, f"{hub} {cls} 마크업 존재")
    if m:
        for tag in ("span", "b", "small"):
            chk(f"<{tag} " in m.group(1) or f"<{tag}>" in m.group(1),
                f"{hub} 버전 태그 안에 <{tag}> 줄 존재")

    # 3) 데스크톱 기본 카드 규칙 무변경 (padding·min-width·우측 정렬)
    base = [b for s, b in rules(style) if s == cls and "padding: 10px 14px" in b]
    chk(len(base) == 1 and f"min-width: {min_w}" in base[0]
        and "text-align: right" in base[0],
        f"{hub} 데스크톱 카드 규칙 유지 (padding 10px 14px·min-width {min_w})")
    # 자식 3줄은 block (한 줄 flex 로 눌리지 않음)
    for tag in ("span", "b", "small"):
        child = [b for s, b in rules(style) if s == f"{cls} {tag}"]
        chk(child and "display: block" in child[0],
            f"{hub} {cls} {tag} display:block")

    # 4) 모바일(@media max-width:880px): 390px 에서 줄바꿈·폭 제한
    media = re.search(r"@media \(max-width: 880px\) \{(.*?)\n  \}",
                      style, flags=re.S)
    chk(media is not None, f"{hub} 모바일 미디어쿼리 존재")
    if media:
        block = media.group(1)
        tag_rule = [b for s, b in rules(block)
                    if s == cls and "text-align: left" in b]
        chk(len(tag_rule) == 1, f"{hub} 모바일 {cls} 규칙 1개")
        if tag_rule:
            for prop in ("min-width: 0", "max-width: 100%",
                         "box-sizing: border-box", "white-space: normal",
                         "overflow-wrap: break-word"):
                chk(prop in tag_rule[0], f"{hub} 모바일 {cls} 에 {prop}")
            chk("nowrap" not in tag_rule[0],
                f"{hub} 모바일 {cls} 에 nowrap 없음")
        child_rule = [b for s, b in rules(block)
                      if f"{cls} span" in s and f"{cls} small" in s]
        chk(len(child_rule) == 1 and "white-space: normal" in child_rule[0]
            and "overflow-wrap: break-word" in child_rule[0],
            f"{hub} 모바일 {cls} 자식 줄바꿈 규칙")

    # 5) parity 가 인라인 <style> 뒤에 로드되는 구조 유지 (수리 전제)
    link = 'nexa-202b-parity.css'
    chk(html.index(link) > html.rindex("</style>"),
        f"{hub} parity 링크가 인라인 스타일 뒤")

print()
if fails:
    print(f"FAIL {len(fails)}건")
    sys.exit(1)
print("ALL OK")
