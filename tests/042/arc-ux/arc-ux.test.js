const fs=require('fs'),path=require('path');
const htmlPath=process.env.ARC_HTML||path.join(__dirname,'..','..','..','site','extra','arc-raiders','index.html');
const html=fs.readFileSync(htmlPath,'utf8');
let pass=0,fail=0;function ok(c,n){if(c){pass++;console.log('PASS',n)}else{fail++;console.log('FAIL',n)}}
// extract helpers
function extract(name){const i=html.indexOf('function '+name+'(');if(i<0)return null;let d=0;for(let j=html.indexOf('{',i);j<html.length;j++){if(html[j]==='{')d++;else if(html[j]==='}'){d--;if(!d)return html.slice(i,j+1)}}return null}
for(const fn of ['rangeOf','statBar','cmpWinner','sortWeapons','rangeText','clsColor']){
  ok(!!extract(fn),'helper exists: '+fn);
}
if(fail===0){
  const colors=(html.match(/var CLS_COLORS = \{[^}]*\};/)||[''])[0];
  const code=colors+'\n'+['rangeOf','numOf','statBar','cmpWinner','sortWeapons','rangeText','clsColor'].map(extract).join('\n');
  const f=new Function(code+';return{statBar,cmpWinner,sortWeapons,rangeText,clsColor}')();
  ok(f.statBar(50,100).includes('width:50%'),'statBar 50%');
  ok(f.statBar(200,100).includes('width:100%'),'statBar clamp');
  ok(f.statBar(null,100).includes('미확인'),'statBar null label');
  const a={n:'A',dmg:'10',rpm:'500',mag:'20',range:50},b={n:'B',dmg:'20',rpm:'300',mag:'10',range:null};
  ok(f.cmpWinner([a,b],'dmg')==='B','winner dmg');
  ok(f.cmpWinner([a,b],'rpm')==='A','winner rpm');
  ok(f.cmpWinner([a,b],'range')==='A','winner range null excluded');
  ok(f.cmpWinner([a,{...a,n:'C'}],'dmg')===null,'tie no winner');
  ok(f.rangeText({range:42.8,cls:'돌격소총'}).includes('42.8m'),'range unit m');
  ok(f.rangeText({range:null,cls:'산탄총'}).includes('추정'),'range estimated label');
  const sorted=f.sortWeapons([a,b],'피해순');
  ok(sorted[0].n==='B','sort dmg desc');
  ok(f.sortWeapons([a,b],'사거리순')[1].n==='B','sort range null last');
  ok(typeof f.clsColor('SMG')==='string'&&f.clsColor('SMG').startsWith('#'),'class color');
}
ok(html.includes('stat-bar'),'stat bar css/markup');
ok(html.includes('cmp-win'),'compare winner highlight');
ok(html.includes('f-sort'),'sort filter UI');
ok(html.includes('추정'),'estimated range wording');
console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail?1:0);
