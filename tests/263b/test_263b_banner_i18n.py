"""263-B Queue 1/3: 배너 제목 en/zh-Hant 한국어 0자 + ko 무회귀 + codes/pokemon 가드 존재."""
import json, pathlib, re, shutil, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[2]
HANGUL = re.compile(r"[가-힣]")
NODE_SCRIPT = r"""
const fs=require("fs"); const src=fs.readFileSync(process.argv[1],"utf8"); const lang=process.argv[2];
function el(){return{style:{},classList:{add(){},remove(){},toggle(){}},setAttribute(){},getAttribute:()=>null,appendChild(){},remove(){},querySelector:()=>null,querySelectorAll:()=>[],addEventListener(){}};}
global.window=global;
global.document={documentElement:{lang:lang,getAttribute:()=>""},readyState:"complete",addEventListener(){},querySelector:()=>null,querySelectorAll:()=>[],createElement:()=>el(),body:el()};
global.localStorage={getItem:()=>null,setItem:()=>{}};
global.location={hash:"",pathname:"/"+lang+"/",search:"",href:"",origin:""};
global.navigator={}; global.MutationObserver=class{observe(){}disconnect(){}};
global.Event=class{constructor(t){this.type=t;}};
eval(src);
const tr=global.__NX140B__.translateBannerTitle;
const cases=[
 ["LoL 증바람 27.1 패치 예정","lol","patch_upcoming"],
 ["TFT 19.3 패치 예정","tft","patch_upcoming"],
 ["LoL 증바람 최신 업데이트","lol","update_recent"],
 ["명조 최신 업데이트","wuwa","update_recent"],
 ["원신 PJ2KEBRAYSRM 만료 임박","genshin","coupon_expiring"],
 ["포켓몬 챔피언스 10M1NTRNR 만료 임박 (미검증)","pokemon","coupon_unverified"],
 ["알 수 없는 새 배너 제목","lol","patch_upcoming"]];
console.log(JSON.stringify(cases.map(c=>tr(c[0],c[1],c[2]))));
"""
def run(lang):
    r=subprocess.run(["node","-e",NODE_SCRIPT,str(ROOT/"site/static/js/nexa-132b.js"),lang],capture_output=True,text=True)
    assert r.returncode==0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])
def main():
    if not shutil.which("node"):
        print("263b skipped (no node)"); return
    ko=run("ko"); assert ko[0]=="LoL 증바람 27.1 패치 예정" and ko[1]=="TFT 19.3 패치 예정", ko
    for lang in ("en","zh-Hant"):
        out=run(lang)
        for t in out: assert not HANGUL.search(t), (lang,t)
    codes=(ROOT/"site/extra/codes/index.html").read_text()
    assert "#co-next" in codes and "min-height" in codes
    seg=(ROOT/"site/static/css/tierq-260b-segv2.css").read_text()
    assert 'data-nxs-game="pokemon"' in seg and "flex-wrap:wrap" in seg.replace(" ","")
    print("263b banner i18n + codes/pokemon guards ok")
if __name__=="__main__":
    main()
