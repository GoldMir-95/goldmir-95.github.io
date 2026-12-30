#!/usr/bin/env python3
"""night-0330 가이드 섹션 앵커 복사 링크 회귀 테스트.

읽기 진행바·목차 스크롤스파이는 이미 있어(081/114-B/134-B/143-B),
실제 공백인 섹션 단위 링크 복사를 검증한다: 빌드 산출물에서 모든
가이드 섹션(+FAQ) 제목에 앵커가 붙고, href 가 실재 id 를 가리키며,
3개 언어 aria-label 이 현지화됐는지 본다.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
fails = []


def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + (f" {extra}" if extra and not ok else ""))
    if not ok:
        fails.append(name)


i18n = json.loads((ROOT / "data/i18n.json").read_text(encoding="utf-8"))
phrases = i18n.get("strings") or i18n.get("phrases") or i18n
for key in ("guides.anchor_copy", "guides.anchor_copied"):
    entry = phrases.get(key) or {}
    check(f"i18n {key} 3언어", all(entry.get(l) for l in ("ko", "en", "zh-Hant")), str(entry))
check("anchor_copy {title} 자리표시자",
      all("{title}" in (phrases["guides.anchor_copy"].get(l) or "")
          for l in ("ko", "en", "zh-Hant")))

build = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
check("build section_anchor 정의·섹션/FAQ 적용",
      "def section_anchor" in build and build.count("section_anchor(") >= 3)
check("build aria-label·copied-label 현지화",
      'guides.anchor_copy' in build and 'data-copied-label' in build)

app = (ROOT / "site/static/js/app.js").read_text(encoding="utf-8")
layer = app.split("night-0330: 가이드 섹션 앵커 복사", 1)[1].split("__MIRUI__", 1)[0] \
    if "night-0330: 가이드 섹션 앵커 복사" in app else ""
check("app.js 앵커 클릭 핸들러", "[data-guide-anchor]" in layer and "preventDefault" in layer)
check("app.js clipboard + textarea 폴백 + 실패 시 해시 이동",
      "navigator.clipboard.writeText" in layer and 'execCommand("copy")' in layer
      and "window.location.hash" in layer)
check("app.js 복사 후 주소 해시만 교체(점프 없음)",
      "history.replaceState" in layer and "is-copied" in layer)
check("앵커 레이어 경쟁 브랜드 전면 표기 없음",
      not re.search(r"op\.gg|lol\.ps|lolchess", layer, re.I))

css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
anchor_css = css.split(".guide-anchor {", 1)[1].split("}", 1)[0] if ".guide-anchor {" in css else ""
check("css 앵커 터치 영역·넘침 방지",
      "min-height: 2rem" in anchor_css and "max-width: 100%" in anchor_css
      and "box-sizing: border-box" in anchor_css)
check("css hover/focus-visible/is-copied 상태",
      ".guide-anchor:hover" in css and ".guide-anchor:focus-visible" in css
      and ".guide-anchor.is-copied" in css)

# ---- node 동작: 클릭 시 절대 URL 복사·해시 교체·라벨 전환, 실패 시 폴백 ----
import subprocess
import tempfile

harness = """
const assert = require('assert');
let copied = null, replaced = null, hashSet = null, execOk = true;
const span = { textContent: '#' };
const classes = new Set();
let handler = null;
const anchor = {
  getAttribute: (k) => ({ href: '#builds', 'data-copied-label': '링크 복사됨' })[k],
  addEventListener: (ev, fn) => { handler = fn; },
  querySelector: () => span,
  classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c) },
};
global.document = {
  querySelectorAll: () => [anchor],
  createElement: () => ({ style: {}, select() {}, remove() {} }),
  body: { appendChild() {} },
  execCommand: () => execOk,
};
global.window = {
  location: { href: 'https://tierq.pages.dev/ko/guides/x/?a=1#old',
              set hash(v) { hashSet = v; } },
  history: { replaceState: (s, t, u) => { replaced = u; } },
};
Object.defineProperty(globalThis, 'navigator', { configurable: true,
  value: { clipboard: { writeText: (t) => { copied = t; return Promise.resolve(); } } } });
""" + layer[layer.index("try {"):layer.rindex("} catch (e) {}") + len("} catch (e) {}")] + """
(async () => {
  let prevented = false;
  handler({ preventDefault: () => { prevented = true; } });
  await new Promise((r) => setTimeout(r, 10));
  assert.ok(prevented);
  assert.strictEqual(copied, 'https://tierq.pages.dev/ko/guides/x/?a=1#builds');
  assert.strictEqual(replaced, '#builds');
  assert.strictEqual(span.textContent, '링크 복사됨');
  assert.ok(classes.has('is-copied'));
  // clipboard 거부 + execCommand 실패 -> 해시 이동 폴백
  navigator.clipboard.writeText = () => Promise.reject(new Error('denied'));
  execOk = false;
  handler({ preventDefault: () => {} });
  await new Promise((r) => setTimeout(r, 10));
  assert.strictEqual(hashSet, 'builds');
  console.log('node ok');
})();
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(harness)
    harness_path = f.name
r = subprocess.run(["node", harness_path], capture_output=True, text=True)
check("node 앵커 복사 동작(성공·폴백)", r.returncode == 0 and "node ok" in r.stdout,
      (r.stderr or r.stdout)[:600].replace("\n", " | "))

dist = ROOT / "dist"
if dist.exists():
    guides = sorted((ROOT / "data/guides").glob("*.json"))
    checked = 0
    for lang, copied in (("ko", "링크 복사됨"), ("en", "Link copied"), ("zh-hant", "連結已複製")):
        for gpath in guides:
            page = dist / lang / "guides" / gpath.stem / "index.html"
            if not page.exists():
                continue
            html = page.read_text(encoding="utf-8", errors="ignore")
            anchors = re.findall(
                r'<a class="guide-anchor" href="#([^"]+)" data-guide-anchor '
                r'data-copied-label="([^"]+)" aria-label="([^"]+)"', html)
            sections = re.findall(r'<section class="guide-section[^"]*" id="([^"]+)"', html)
            if not check(f"{lang}/{gpath.stem} 섹션마다 앵커 1개",
                         [a[0] for a in anchors] == sections,
                         f"anchors={[a[0] for a in anchors]} sections={sections}"):
                pass
            check(f"{lang}/{gpath.stem} copied-label 현지화",
                  bool(anchors) and all(a[1] == copied for a in anchors))
            check(f"{lang}/{gpath.stem} aria-label 비어있지 않음·자리표시자 없음",
                  bool(anchors) and all(a[2] and "{title}" not in a[2] for a in anchors))
            checked += 1
    check("dist 가이드 페이지 검사함", checked > 0, f"checked={checked}")
else:
    print("SKIP dist 없음 (build 후 재실행)")

print(f"\n[night0330b] {'FAIL ' + str(len(fails)) if fails else 'all passed'}")
sys.exit(1 if fails else 0)
