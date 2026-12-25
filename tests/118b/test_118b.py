#!/usr/bin/env python3
"""118-B: PR #205/#206 CI 실패 회귀 — build.py 참조 i18n 키 존재 보장."""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
build = (ROOT / "scripts/build.py").read_text()
strings = json.loads((ROOT / "data/i18n.json").read_text())["strings"]
langs = ["ko", "en", "zh-Hant"]
fails = []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok: fails.append(name)
for key in ["search.empty_cta.codes", "search.empty_cta.silver", "search.empty_cta.lol",
            "search.empty_pii", "guides.tools", "toolpage.guides", "toolpage.guides_all"]:
    check(f"i18n 키 {key} 3개 언어", key in strings and all(strings[key].get(l) for l in langs))
refs = set(re.findall(r'P\.get\("((?:search|guides|toolpage)\.[\w.]+)"', build))
refs.discard("search.empty")  # has() 가드 후 hub.search.empty 폴백
check("build.py search/guides/toolpage 참조 키 전부 존재", all(r in strings for r in refs))
print(f"\n[118-B] {'FAIL ' + str(len(fails)) if fails else 'all passed'}")
sys.exit(1 if fails else 0)
