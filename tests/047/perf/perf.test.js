// 047-C 성능: ARC 허브 이미지 지연 로딩 + 무기 아이콘/NXS defer 회귀 방지
const fs=require('fs'),path=require('path');
const root=path.join(__dirname,'../../..');
const arc=fs.readFileSync(path.join(root,'site/extra/arc-raiders/index.html'),'utf8');
let pass=0,fail=0; const ok=(c,n)=>{c?pass++:fail++;console.log((c?'PASS ':'FAIL ')+n)};
// 허브 이미지(291KB)는 초기 <script src> 로 로드하지 않는다 — 수요 로딩만
ok(!/<script[^>]*src="[^"]*arc-hub-images\.js/.test(arc),'arc-hub-images 초기 script 태그 없음');
ok(arc.includes("HUB_IMAGES_SRC = '{{BASE}}/assets/js/arc-hub-images.js?v={{BUILD_ID}}'"),'지연 로드 URL(캐시버스터 유지)');
ok(arc.includes('function ensureHubImages'),'ensureHubImages 로더');
ok(arc.includes("name === 'planner' || name === 'maps') ensureHubImages()"),'탭 진입 시 로드');
ok(/function openDetail\(n\) \{[\s\S]{0,300}ensureHubImages\(\)/.test(arc),'상세 모달 오픈 시 로드');
ok(arc.includes("addEventListener('pointerenter', ensureHubImages)"),'탭 호버 프리페치');
ok(arc.includes('s.onerror')&&arc.includes("hubImagesState = 'idle'"),'로드 실패 시 폴백 유지+재시도 가능');
ok(arc.includes('applyShieldIcons();')&&arc.includes('renderMaps();')&&arc.includes('renderArc();'),'도착 후 방패·맵·ARC 다시 그림');
// 무기 아이콘은 defer + 도착 후 다시 그림, 실패 시 SVG 폴백
ok(/<script src="\{\{BASE\}\}\/assets\/js\/arc-weapon-icons\.js\?v=\{\{BUILD_ID\}\}" defer><\/script>/.test(arc),'arc-weapon-icons defer');
ok(arc.includes("addEventListener('DOMContentLoaded'")&&arc.includes('if (!window.ARC_WEAPON_ICONS) return;'),'아이콘 도착 후 재렌더(DCL)');
ok(arc.includes('if (!uri) return weaponMark'),'아이콘 없으면 SVG 폴백 유지');
// NXS를 동기 호출하지 않는 허브는 defer, 동기 호출 허브는 블로킹 유지
for(const hub of ['arc-raiders','calendar','codes','feed','lol','my','sts2']){
  const h=fs.readFileSync(path.join(root,'site/extra',hub,'index.html'),'utf8');
  ok(!h.includes('NXS.'),hub+' NXS 동기 호출 없음');
  ok(/nexa-image-system\.js\?v=\{\{BUILD_ID\}\}" defer/.test(h),hub+' NXS defer');
}
for(const hub of ['genshin','maplestory','pokemon','silver-palace','starrail','tft','wuwa']){
  const h=fs.readFileSync(path.join(root,'site/extra',hub,'index.html'),'utf8');
  ok(h.includes('NXS.'),hub+' NXS 동기 호출 존재(전제)');
  ok(/nexa-image-system\.js\?v=\{\{BUILD_ID\}\}"><\/script>/.test(h),hub+' NXS 블로킹 유지(깨짐 방지)');
}
console.log(pass+' passed, '+fail+' failed'); process.exit(fail?1:0);
