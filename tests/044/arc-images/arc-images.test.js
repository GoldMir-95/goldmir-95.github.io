const fs=require('fs'),path=require('path');
const root=path.join(__dirname,'../../..');
const html=fs.readFileSync(path.join(root,'site/extra/arc-raiders/index.html'),'utf8');
const m=html.match(/<script id="arc-data" type="application\/json">([\s\S]*?)<\/script>/);
const D=JSON.parse(m[1]);
let pass=0,fail=0; const ok=(c,n)=>{c?pass++:fail++;console.log((c?'PASS ':'FAIL ')+n)};
const slug=s=>s.toLowerCase().replace(/ /g,'_');
const jsPath=path.join(root,'site/static/js/arc-hub-images.js');
ok(fs.existsSync(jsPath),'허브 이미지 JS 파일');
const js=fs.readFileSync(jsPath,'utf8');
ok(Buffer.byteLength(js)<=600*1024,'추가 용량 600KB 이하 ('+Buffer.byteLength(js)+' bytes)');
const win={}; new Function('window',js)(win);
const IMG=win.ARC_HUB_IMAGES||{};
function webpSize(buf){
  if(buf.toString('ascii',0,4)!=='RIFF'||buf.toString('ascii',8,12)!=='WEBP')return null;
  const type=buf.toString('ascii',12,16);
  if(type==='VP8X')return[1+buf.readUIntLE(24,3),1+buf.readUIntLE(27,3)];
  if(type==='VP8L'){const b=buf.readUInt32LE(21);return[1+(b&0x3fff),1+((b>>14)&0x3fff)];}
  if(type==='VP8 ')return[buf.readUInt16LE(26)&0x3fff,buf.readUInt16LE(28)&0x3fff];
  return null;
}
function checkGroup(group,keys,maxW,label){
  const g=IMG[group]||{};
  ok(Object.keys(g).length===keys.length,label+' 개수 '+keys.length);
  keys.forEach(k=>{
    const uri=g[k];
    const buf=uri&&uri.startsWith('data:image/webp;base64,')?Buffer.from(uri.split(',')[1],'base64'):null;
    const dim=buf?webpSize(buf):null;
    ok(!!buf&&buf.length>800&&dim&&dim[0]<=maxW,label+' '+k+' webp '+(dim?dim.join('x'):'?'));
  });
}
checkGroup('arc',D.arc.map(a=>slug(a.n)),160,'ARC 적');
checkGroup('maps',D.maps.map(x=>slug(x.n)),480,'맵');
const partKeys=[...html.matchAll(/\['([a-z0-9_]+)', '(?:머즐|산탄 머즐|언더배럴|경량 탄창|중형 탄창|산탄 탄창|개머리판) ·/g)].map(x=>x[1]);
ok(partKeys.length===8,'추천 파츠 키 8종 추출');
checkGroup('parts',[...new Set([...partKeys,'silencer_ii','lightweight_stock'])],160,'파츠');
const shieldKeys=[...html.matchAll(/data-shield-icon="([a-z_]+)"/g)].map(x=>x[1]);
checkGroup('shields',shieldKeys,160,'방패');
ok(html.includes('arc-hub-images.js'),'허브가 이미지 JS 로드');
ok(html.includes('function partIcon')&&html.includes("partIcon(p[0]"),'모달 추천 파츠 아이콘');
ok(html.includes("partIcon('silencer_ii'")&&html.includes("partIcon('lightweight_stock'"),'모달 노트 파츠 아이콘');
ok(html.includes('class="map-img"')&&html.includes('function mapMark'),'맵 실제 이미지 + SVG 폴백 유지');
ok(html.includes('function arcIcon')&&html.includes('__arcSealFallback')&&html.includes('arc-seal'),'ARC 적 실제 이미지 + 모노그램 폴백 유지');
ok((html.match(/onerror=/g)||[]).length>=4,'이미지 로드 실패 폴백 onerror');
ok(html.includes('비공식 팬 사이트')&&html.includes('arcraiders.wiki')&&html.includes('Embark Studios')&&html.includes('삭제 요청'),'법적 고지·출처');
ok(!html.includes('arcraiders.wiki/w/images')&&!js.includes('arcraiders.wiki/w/images'),'핫링크 없음');
console.log(pass+' passed, '+fail+' failed'); process.exit(fail?1:0);
