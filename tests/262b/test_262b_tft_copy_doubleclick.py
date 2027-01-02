"""262-B: /tft/ 한줄 복사 더블클릭 라벨 고착 수리 가드 (node 시뮬레이션)."""
import pathlib, re, shutil, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
def main():
    html = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
    m = re.search(r"function m1aCopy\(text, btn, doneLabel\)\{.*?\n  \}\n", html, re.S)
    assert m, "m1aCopy not found"
    assert "dataset.origLabel" in m.group(0) and "clearTimeout" in m.group(0)
    node = shutil.which("node")
    if not node:
        print("262b tft copy ok (node skip)"); return
    js = """
let timers=[]; global.setTimeout=(fn,ms)=>{timers.push(fn);return timers.length;};
global.clearTimeout=(id)=>{timers[id-1]=null;};
global.navigator={clipboard:{writeText:()=>Promise.resolve()}};
function m1aCopyFallback(){}
""" + m.group(0) + """
const btn={textContent:'한줄 복사',dataset:{}};
(async()=>{ m1aCopy('x',btn,'복사됨'); await Promise.resolve();
  m1aCopy('x',btn,'복사됨'); await Promise.resolve();
  if(btn.textContent!=='복사됨') throw new Error('label '+btn.textContent);
  timers.forEach(fn=>fn&&fn());
  if(btn.textContent!=='한줄 복사') throw new Error('stuck '+btn.textContent);
  console.log('doubleclick restore ok'); })();
"""
    r = subprocess.run([node, "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "doubleclick restore ok" in r.stdout
    print("262b tft copy ok")
if __name__ == "__main__":
    main()

def test_main():
    main()
