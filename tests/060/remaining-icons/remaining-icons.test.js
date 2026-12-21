// 060-A: 남은 허브(메이플·STS2·포켓몬) 실제 이미지 — 아이콘 전수·defer·폴백·고지·핫링크 없음
const fs=require('fs'),path=require('path');
const root=path.join(__dirname,'../../..');
let pass=0,fail=0; const ok=(c,n)=>{c?pass++:fail++;console.log((c?'PASS ':'FAIL ')+n)};
const read=p=>fs.readFileSync(path.join(root,p),'utf8');
function loadIcons(file,varName){
  const js=read(file); const win={}; new Function('window',js)(win);
  return {js,icons:win[varName]||{}};
}
function checkDataUri(icons,key,label){
  const uri=icons[key];
  ok(!!uri&&uri.startsWith('data:image/webp;base64,')&&Buffer.from(uri.split(',')[1],'base64').length>500,label+' '+key+' 데이터 URI');
}
function checkHub(html,file,varName,label){
  ok(new RegExp('<script src="\\{\\{BASE\\}\\}/assets/js/'+file+'\\?v=\\{\\{BUILD_ID\\}\\}" defer></script>').test(html),label+' 아이콘 JS defer 로드');
  ok(html.includes('window.'+varName),label+' 아이콘 참조');
  ok(html.includes("addEventListener('DOMContentLoaded'")||html.includes('addEventListener("DOMContentLoaded"'),label+' 도착 후 재렌더(DCL)');
  ok(html.includes('is-broken'),label+' 로드 실패 폴백');
  ok(html.includes('비공식')&&html.includes('삭제 요청 시 즉시 제거'),label+' 비공식·삭제 요청 고지');
  ok(!/https?:\/\/[^\s"']+\.(png|jpe?g|webp|gif)/i.test(html),label+' 외부 이미지 핫링크 없음');
}

// 메이플: 직업 15 + 고유 보스 25 (보스 56행은 이름으로 공유)
{
  const html=read('site/extra/maplestory/index.html');
  const data=JSON.parse(html.match(/id="maple-data"[^>]*>([\s\S]*?)<\/script>/)[1]);
  ok(data.jobs.length===15,'메이플 직업 15종');
  const bossNames=[...new Set(data.bosses.map(b=>b.n))];
  ok(data.bosses.length===56&&bossNames.length===25,'메이플 보스 56행·고유 25종');
  const {js,icons}=loadIcons('site/static/js/maple-icons.js','MAPLE_ICONS');
  data.jobs.forEach(j=>checkDataUri(icons,'job:'+j.id,'메이플 직업'));
  const bossMap=html.match(/var BOSS_ICON = \{([\s\S]*?)\};/)[1];
  const mapped=[...bossMap.matchAll(/'([^']+)': '([^']+)'/g)];
  ok(mapped.length===25,'메이플 BOSS_ICON 매핑 25종');
  bossNames.forEach(n=>ok(mapped.some(m=>m[1]===n),'메이플 보스 매핑 '+n));
  mapped.forEach(m=>checkDataUri(icons,'boss:'+m[2],'메이플 보스'));
  ok(Object.keys(icons).length===40,'메이플 아이콘 40개');
  checkHub(html,'maple-icons.js','MAPLE_ICONS','메이플');
  ok(html.includes('maplestorywiki.net')&&html.includes('넥슨코리아'),'메이플 출처·권리자 표기');
  ok(html.includes('NXS.portrait'),'메이플 자체 초상 폴백 유지');
  ok(!/static\.wikia\.nocookie\.net|media\.maplestorywiki\.net/.test(html+js),'메이플 핫링크 호스트 없음');
}
// STS2: 캐릭터 6 (더 풀 포함)
{
  const html=read('site/extra/sts2/index.html');
  const data=JSON.parse(html.match(/id="st-data"[^>]*>([\s\S]*?)<\/script>/)[1]);
  const chars=data.chars.concat(data.fool?[data.fool]:[]);
  ok(chars.length===6,'STS2 캐릭터 6종');
  const {js,icons}=loadIcons('site/static/js/sts2-icons.js','STS2_ICONS');
  chars.forEach(c=>checkDataUri(icons,c.id,'STS2'));
  ok(Object.keys(icons).length===6,'STS2 아이콘 6개');
  checkHub(html,'sts2-icons.js','STS2_ICONS','STS2');
  ok(html.includes('slaythespire.wiki.gg')&&html.includes('Mega Crit'),'STS2 출처·권리자 표기');
  ok(html.includes('function classSymbol'),'STS2 자체 SVG 문양 폴백 유지');
  ok(!html.includes('NXS.'),'STS2 NXS 동기 호출 없음(047 perf 전제)');
  ok(!/slaythespire\.wiki\.gg\/images\//.test(html+js),'STS2 핫링크 호스트 없음');
}
// 포켓몬: 42종
{
  const html=read('site/extra/pokemon/index.html');
  const data=JSON.parse(html.match(/id="pkm-data"[^>]*>([\s\S]*?)<\/script>/)[1]);
  ok(data.mons.length===42,'포켓몬 42종');
  const {js,icons}=loadIcons('site/static/js/pokemon-icons.js','POKEMON_ICONS');
  data.mons.forEach(m=>checkDataUri(icons,m.k,'포켓몬'));
  ok(Object.keys(icons).length===42,'포켓몬 아이콘 42개');
  checkHub(html,'pokemon-icons.js','POKEMON_ICONS','포켓몬');
  ok(html.includes('PokeAPI sprites')&&html.includes('The Pokémon Company'),'포켓몬 출처·권리자 표기');
  ok(html.includes('NXS.portrait'),'포켓몬 이니셜 초상 폴백 유지');
  ok(!/raw\.githubusercontent\.com/.test(html+js),'포켓몬 핫링크 호스트 없음');
}
// 레지스트리 동기화
{
  const reg=JSON.parse(read('data/image-registry.json'));
  const find=(g,slot)=>reg.games[g].assets.find(a=>a.slot===slot);
  ok(find('maplestory','job_artwork').count===15&&find('maplestory','boss_thumbnail').count===25,'레지스트리 메이플 15+25');
  ok(find('sts2','character_icon').count===6,'레지스트리 STS2 6');
  ok(find('pokemon','pokemon_artwork').count===42&&find('pokemon','pokemon_artwork').storage==='local_base64_js','레지스트리 포켓몬 42');
  for(const [g,slot] of [['maplestory','job_artwork'],['maplestory','boss_thumbnail'],['sts2','character_icon'],['pokemon','pokemon_artwork']]){
    const a=find(g,slot);
    ok(a.status==='fair_use_notice'&&fs.existsSync(path.join(root,a.file)),'레지스트리 '+g+'/'+slot+' fair_use_notice+파일 존재');
  }
}
console.log(pass+' passed, '+fail+' failed'); process.exit(fail?1:0);
