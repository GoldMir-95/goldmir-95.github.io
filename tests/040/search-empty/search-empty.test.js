const fs=require('fs'),vm=require('vm'),path=require('path');
const root=path.join(__dirname,'..','..','..');
const file=process.env.SEARCH_JS||path.join(root,'site/static/js/search.js');
const src=fs.readFileSync(file,'utf8');
let pass=0,fail=0; const ok=(c,n)=>{c?pass++:fail++; console.log((c?'PASS ':'FAIL ')+n)};
const sandbox={window:{},document:{querySelector:()=>null,querySelectorAll:()=>[],documentElement:{getAttribute:()=>'ko'}},location:{search:''},console,Event:class{}};
sandbox.window=sandbox; vm.createContext(sandbox); vm.runInContext(src,sandbox);
const S=sandbox.__MIRSEARCH__;
const entries=[
 {title:'원신',keys:'genshin impact',sub:'',kind:'game',lang:'ko',url:'/genshin/'},
 {title:'명조: 워더링 웨이브',keys:'wuwa',sub:'',kind:'game',lang:'ko',url:'/wuwa/'},
 {title:'포켓몬 챔피언스',keys:'pokemon champions',sub:'',kind:'game',lang:'ko',url:'/pokemon/'},
 {title:'리그 오브 레전드',keys:'lol 롤',sub:'',kind:'game',lang:'ko',url:'/lol/'},
];
ok(typeof S.suggest==='function','suggest 함수 노출');
if(S.suggest){
  const s=S.suggest(entries,'원싱','ko'); ok(s.length&&s[0].title==='원신','오타 제안 원싱→원신');
  const s2=S.suggest(entries,'포켓몬챔피언','ko'); ok(s2.length>=1,'부분 입력 제안');
  ok(S.suggest(entries,'zzzzzz','ko').length<=3,'제안 최대 3개');
}
ok(!/input\.value = "";\s*\n\s*if \(clear\) clear\.hidden = true;\s*\n\s*setExpanded\(false\);\s*\n\s*\}\s*\n\s*\}\);/.test(src)||src.includes('Escape')&&src.includes('검색어 유지'),'ESC가 검색어를 지우지 않음(코드 확인)');
ok(src.includes('data-search-retry'),'로드 실패 재시도 버튼');
ok(src.includes('labelLoadFailed'),'로드 실패 문구 구분');
ok(src.includes('renderChips(true)')&&src.includes('entries.length === 0'),'무결과 시 칩 표시 경로');
ok(src.includes('role="status"')||src.includes("setAttribute(\"role\", \"status\")"),'무결과 role=status');
console.log(`\n${pass} passed, ${fail} failed`); process.exit(fail?1:0);
