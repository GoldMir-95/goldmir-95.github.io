'use strict';
const fs=require('fs'),path=require('path'),assert=require('assert');
const html=fs.readFileSync(path.join(__dirname,'..','..','..','site','extra','tft','index.html'),'utf8');
const D=JSON.parse(html.match(/<script id="tft-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);

class El{
 constructor(tag='div'){this.tagName=tag.toUpperCase();this.attrs={};this.children=[];this.listeners={};this._html='';this.focused=false;
  this.classList={_s:new Set(),add:(c)=>this.classList._s.add(c),remove:(c)=>this.classList._s.delete(c),
   toggle:(c,f)=>{f?this.classList._s.add(c):this.classList._s.delete(c)},contains:(c)=>this.classList._s.has(c)};}
 set innerHTML(v){this._html=v;this.children=[];
  for(const m of v.matchAll(/<button\b([^>]*)>/g)){const b=new El('button');
   for(const a of m[1].matchAll(/([\w-]+)="([^"]*)"/g))b.attrs[a[1]]=a[2];
   if(b.attrs.class)b.attrs.class.split(/\s+/).forEach(c=>b.classList.add(c));this.children.push(b);}}
 get innerHTML(){return this._html}
 getAttribute(k){return k in this.attrs?this.attrs[k]:null}
 setAttribute(k,v){this.attrs[k]=String(v)}
 addEventListener(t,f){(this.listeners[t]??=[]).push(f)}
 dispatch(t,e={}){e.preventDefault??=()=>{e.defaultPrevented=true};(this.listeners[t]||[]).forEach(f=>f(e));return e}
 click(){this.dispatch('click')}
 focus(){this.focused=true;document.activeElement=this}
 querySelectorAll(sel){
  if(sel==='.comp-btn')return this.children.filter(e=>e.classList.contains('comp-btn'));
  if(sel==='.co-uses a')return[];
  return[];}
}
const els={};['comp-a','comp-b','calc-out','combo-grid'].forEach(id=>els[id]=new El());
els['comp-a'].setAttribute('aria-label','재료 1 선택');els['comp-b'].setAttribute('aria-label','재료 2 선택');
els['combo-grid'].innerHTML=D.items.map(it=>`<button type="button" class="combo" data-n="${it.n}" data-a="${it.a}" data-b="${it.b}"></button>`).join('');
global.document={activeElement:null,getElementById:id=>els[id],
 querySelectorAll:sel=>sel==='#combo-grid .combo'?els['combo-grid'].children:[]};
global.NXS={media:o=>`<img src="${o.src}" alt="">`,portrait:o=>`<span>${o.name}</span>`};
global.window={};

// 실제 소스에서 의존 함수와 계산기 구간을 그대로 추출해 실행한다.
function extract(start,end){const i=html.indexOf(start),j=html.indexOf(end,i);assert(i>=0&&j>i,start);return html.slice(i,j)}
const src=[
 'var D='+JSON.stringify(D)+'; var state={a:null,b:null};',
 extract('  function esc(s)','  function itemByName'),
 extract('  function compByKey(k)','  /* 초상화는'),
 extract('  var itemImages = {','  /* ---------------- 메타 덱'),
 extract('  function comboOf(a, b)','  function renderItems()'),
 'function openDeck(){}',
 'global.__api={state,comboOf,renderCompPickers,renderCalc,pickRecipe,resetCalc,itemIco,itemImages};'
].join('\n');
eval(src);
const {state,comboOf,renderCompPickers,renderCalc,pickRecipe,resetCalc,itemIco,itemImages}=global.__api;
const btn=(slot,k)=>els['comp-'+slot].children.find(b=>b.getAttribute('data-k')===k);
const pressed=(slot,k)=>btn(slot,k).getAttribute('aria-pressed');
const out=()=>els['calc-out'].innerHTML;
const hits=()=>els['combo-grid'].children.filter(e=>e.classList.contains('is-hit')).map(e=>e.getAttribute('data-n'));
let n=0;function check(name,fn){fn();n++;console.log('ok',n,'-',name)}

renderCompPickers();renderCalc();
check('22 재료 1만 선택하면 남은 재료 2 안내',()=>{btn('a','bf').click();
 assert.match(out(),/재료 1.*B\.F\. 대검/);assert.match(out(),/재료 2를 골라/);assert.equal(pressed('a','bf'),'true')});
check('23 같은 재료 재선택으로 한쪽만 해제',()=>{btn('a','bf').click();
 assert.equal(state.a,null);assert.equal(pressed('a','bf'),'false');assert.match(out(),/재료 두 개/);
 assert.match(btn('a','bf').getAttribute('aria-label')||'',/재료 1.*B\.F\. 대검.*선택/);
 assert.match(els['comp-a'].getAttribute('aria-label'),/아직 선택 안 함/)});
check('22 재료 2만 선택하면 남은 재료 1 안내(대칭)',()=>{btn('b','bow').click();
 assert.match(out(),/재료 2.*곡궁/);assert.match(out(),/재료 1을 골라/);assert.equal(pressed('b','bow'),'true')});
check('23 나머지 선택·교체 시 결과와 레이블 동기화',()=>{btn('a','bf').click();
 assert.match(out(),/거인 학살자/);assert.deepEqual(hits(),['거인 학살자']);
 assert.match(btn('a','bf').getAttribute('aria-label'),/선택됨.*해제/);
 assert.match(els['comp-a'].getAttribute('aria-label'),/현재 B\.F\. 대검/);
 btn('a','rod').click();assert.equal(state.a,'rod');assert.equal(pressed('a','bf'),'false');
 assert.match(out(),/구인수의 격노검/);assert.deepEqual(hits(),['구인수의 격노검'])});
check('23 한쪽 해제 시 결과·강조 제거, 다른 쪽 유지',()=>{btn('b','bow').click();
 assert.equal(state.b,null);assert.equal(state.a,'rod');assert.deepEqual(hits(),[]);
 assert.match(out(),/재료 2를 골라/);assert.match(els['comp-b'].getAttribute('aria-label'),/아직 선택 안 함/)});
check('23 기존 resetCalc로 전체 초기화',()=>{btn('b','tear').click();assert.ok(state.a&&state.b);
 resetCalc();assert.deepEqual([state.a,state.b],[null,null]);assert.deepEqual(hits(),[]);
 assert.ok(els['comp-a'].children.concat(els['comp-b'].children).every(b=>b.getAttribute('aria-pressed')==='false'))});
check('24 재료·초기화는 네이티브 버튼이고 포커스 표시가 있음',()=>{
 assert.ok(els['comp-a'].children.concat(els['comp-b'].children).every(b=>b.getAttribute('type')==='button'));
 assert.match(html,/<button type="button" class="nx-reset"[^>]*onclick="resetCalc\(\)"[^>]*>초기화<\/button>/);
 assert.match(html,/\.comp-btn:focus-visible[^{]*\{[^}]*outline/);
 assert.match(html,/\.nx-reset:focus-visible[^{]*\{[^}]*outline/)});
check('24 방향키·Home·End로 재료 버튼 이동',()=>{const first=btn('a','bf');first.focus();
 first.dispatch('keydown',{key:'ArrowRight'});assert.equal(document.activeElement,btn('a','bow'));
 document.activeElement.dispatch('keydown',{key:'ArrowDown'});assert.equal(document.activeElement,els['comp-a'].children[5]);
 document.activeElement.dispatch('keydown',{key:'Home'});assert.equal(document.activeElement,first);
 first.dispatch('keydown',{key:'End'});assert.equal(document.activeElement,els['comp-a'].children[7])});
check('양방향 36조합 전수',()=>{assert.equal(D.components.length,8);assert.equal(D.items.length,36);
 const seen=new Set();for(const it of D.items){assert.equal(comboOf(it.a,it.b).n,it.n);assert.equal(comboOf(it.b,it.a).n,it.n);
  seen.add([it.a,it.b].sort().join('+'))}
 assert.equal(seen.size,36);
 for(const x of D.components)for(const y of D.components)assert.ok(comboOf(x.k,y.k),x.k+'+'+y.k)});
check('44종 아이콘 매핑·공식 CDN 회귀',()=>{const names=[...D.components.map(c=>c.n),...D.items.map(i=>i.n)];
 assert.equal(names.length,44);assert.equal(Object.keys(itemImages).length,44);
 for(const name of names){assert.ok(itemImages[name],name);
  assert.match(itemIco('',name,''),/https:\/\/ddragon\.leagueoflegends\.com\/cdn\/16\.24\.1\/img\/tft-item\//)}});
check('공식 링크 회귀',()=>{for(const u of [
 'https://teamfighttactics.leagueoflegends.com/ko-kr/news/game-updates/',
 'https://teamfighttactics.leagueoflegends.com/ko-kr/news/media/tft-set-19-prismatic-tour-overview/'])
  assert.ok(html.includes(u),u)});
console.log(`\n${n} tests passed`);
