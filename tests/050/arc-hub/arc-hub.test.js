// 050 ARC Raiders 허브 전면 개선: 무기 한줄 설명·장갑 효과성·핵심 스펙,
// 가이드 탭(초보·상황별·파밍·탈출), 목적별 빠른 진입·섹션 앵커 회귀 방지.
// 데이터는 기존 허브 데이터에서 도출한 것만 허용한다(무기 무게 등 미확인 수치 금지).
const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '../../..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');
const arc = read('site/extra/arc-raiders/index.html');
const build = read('scripts/build.py');
const i18n = JSON.parse(read('data/i18n.json')).strings;
const apps = JSON.parse(read('data/apps.json')).apps;
let pass = 0, fail = 0;
const ok = (c, n) => { c ? pass++ : fail++; console.log((c ? 'PASS ' : 'FAIL ') + n); };

// --- 무기 데이터: 한줄 설명 26종 ---
const data = JSON.parse(arc.match(/<script id="arc-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
ok(data.weapons.length === 26, '무기 26종');
ok(data.weapons.every((w) => w.one && w.one.length >= 10 && w.one.length <= 60),
  '무기 26종 한줄 설명(one) 존재·길이');
ok(data.weapons.every((w) => !/\d+(\.\d+)?\s*(kg|킬로)/.test(w.one)), '한줄 설명에 미확인 무게 수치 없음');

// --- 장갑 효과성: 탄약 관통 등급 3단계 도출 ---
for (const [ammo, armor] of [['light', 'lo'], ['shotgun', 'lo'], ['medium', 'mid'],
  ['heavy', 'hi'], ['energy', 'hi'], ['launcher', 'hi']]) {
  ok(new RegExp(ammo + ":\\s+\\{[^}]*armor: '" + armor + "'").test(arc),
    `탄약 ${ammo} 장갑 효과성 ${armor}`);
}
for (const label of ['장갑에 매우 효과적', '장갑에 다소 효과적', '장갑에 약함']) {
  ok(arc.includes(label), '장갑 배지 문구: ' + label);
}
const armorOf = { light: 'lo', shotgun: 'lo', medium: 'mid', heavy: 'hi', energy: 'hi', launcher: 'hi' };
const counts = { hi: 0, mid: 0, lo: 0 };
data.weapons.forEach((w) => counts[armorOf[w.ammo]]++);
ok(counts.hi + counts.mid + counts.lo === 26 && counts.hi > 0 && counts.mid > 0 && counts.lo > 0,
  '장갑 효과성 분포 ' + JSON.stringify(counts));
ok(arc.includes('장갑 효과성 배지') && arc.includes('장갑판은 중형탄 이상만 박힙니다'),
  '배지 도출 근거 각주');
ok(arc.includes('무기 자체 무게는 위키 표에 없어 표시하지 않고'), '미확인 무기 무게 미표시 명시');

// --- 무기 행: 한줄 설명·배지·핵심 스펙(탄창·개조 슬롯·탄약 무게) ---
ok(arc.includes('class="wdesc"') && arc.includes('esc(w.one || w.note)'), '행 한줄 설명 렌더');
ok(arc.includes('armorBadge(w)'), '행 장갑 배지 렌더');
ok(arc.includes("slotText(w)") && arc.includes('개조 슬롯'), '행 개조 슬롯 수');
ok(arc.includes('ammoSpec(w)') && arc.includes('/발 · 스택'), '행 탄약 1발 무게·스택');
ok(arc.includes('id="f-armor"') && arc.includes('function setArmor'), '장갑 효과 필터');
ok(arc.includes("AMMO[w.ammo].armor !== state.armor"), '장갑 효과 필터 적용');
ok(arc.includes("['장갑 효과성'") && arc.includes("['탄약 무게'"), '비교표 장갑·탄약 무게 행');
ok(arc.includes('<span>개조 슬롯</span>') && arc.includes('<span>탄약 무게 (1발)</span>'), '모달 핵심 스펙');

// --- 가이드 탭 ---
ok(arc.includes('id="tab-guide"') && arc.includes('id="view-guide"'), '가이드 탭·패널');
ok(arc.includes("['weapons', 'planner', 'maps', 'guide']"), 'setTab 가이드 포함');
for (const id of ['guide-beginner', 'guide-loadouts', 'guide-farming', 'guide-extract']) {
  ok(arc.includes(`id="${id}"`), '가이드 섹션 #' + id);
  ok(arc.includes(`href="#${id}"`), '가이드 목차 링크 #' + id);
}
for (const title of ['초보 가이드', '상황별 추천 로드아웃', '파밍 팁', '탈출 팁',
  '솔로', '파밍', 'PvP', 'ARC 사냥']) {
  ok(arc.includes(title), '가이드 문구: ' + title);
}
ok(arc.includes('근거: 무기·탄약·증강 수치는 ARC Raiders 위키 표'), '가이드 출처 표기');
ok(arc.includes('정답이 아니며'), '추천 과장 방지 문구');

// --- 프리셋: 가이드 카드와 값 동기화, 무기·증강·방패 실재·호환 ---
const presetBlock = arc.match(/var PRESETS = \{([\s\S]*?)\n  \};/)[1];
const weaponNames = new Set(data.weapons.map((w) => w.n));
const augShields = {};
for (const m of arc.matchAll(/\{ id: '(\w+)', n: '[^']+', limit: \d+, slots: \d+, shields: \[([^\]]+)\] \}/g)) {
  augShields[m[1]] = m[2].replace(/'/g, '').split(', ');
}
for (const key of ['solo', 'farming', 'pvp', 'arc']) {
  const m = presetBlock.match(new RegExp(key + ":\\s+\\{ aug: '(\\w+)', shield: '(\\w+)', w1: '([^']+)', w2: '([^']+)'"));
  ok(!!m, '프리셋 ' + key + ' 존재');
  if (!m) continue;
  ok(weaponNames.has(m[3]) && weaponNames.has(m[4]), `프리셋 ${key} 무기 실재 (${m[3]}·${m[4]})`);
  ok((augShields[m[1]] || []).includes(m[2]), `프리셋 ${key} 증강·방패 호환 (${m[1]}·${m[2]})`);
  ok(arc.includes(`applyPreset('${key}')`), '가이드 카드 버튼 ' + key);
}
ok(arc.includes('function applyPreset') && arc.includes('window.applyPreset = applyPreset'),
  'applyPreset 구현·노출');

// --- 빠른 진입 · 섹션 앵커 ---
for (const [href, label] of [['#weapons-table', '무기 고르기'], ['#planner-form', '로드아웃 짜기'],
  ['#maps-list', '맵 · 적 공략'], ['#guide-beginner', '초보 가이드']]) {
  ok(arc.includes(`href="${href}"`) && arc.includes(label), '빠른 진입 ' + label);
}
for (const id of ['weapons-table', 'gear', 'planner-form', 'checklist', 'maps-list', 'arc-list']) {
  ok(arc.includes(`id="${id}"`), '섹션 앵커 #' + id);
}
ok(arc.includes('var ANCHOR_TAB') && arc.includes('function routeHash'), '앵커 해시 라우팅');
ok(arc.includes("'guide-beginner': 'guide'"), '가이드 앵커 → 가이드 탭');
ok(arc.includes('scroll-margin-top'), '앵커 스크롤 여백(스티키 헤더)');

// --- 등록 동기화: build mods · i18n · apps tools ---
ok(build.includes('("hub.arc-raiders.mod.guide", "#tab-guide")'), 'build.py 가이드 모듈 등록');
ok(i18n['hub.arc-raiders.mod.guide'] && i18n['hub.arc-raiders.mod.guide'].ko
  && i18n['hub.arc-raiders.mod.guide'].en && i18n['hub.arc-raiders.mod.guide']['zh-Hant'],
  'i18n 가이드 모듈 3언어');
const tools = apps['arc-raiders'].tools;
ok(tools.some((t) => t.href === '#tab-guide' && t.label.ko && t.label.en && t.label['zh-Hant']),
  'apps.json 가이드 도구 등록');

// --- 기존 기능 유지: 이미지 지연 로딩·비교·플래너·모달 ---
ok(!/<script[^>]*src="[^"]*arc-hub-images\.js/.test(arc), '허브 이미지 지연 로딩 유지');
ok(/arc-weapon-icons\.js\?v=\{\{BUILD_ID\}\}" defer/.test(arc), '무기 아이콘 defer 유지');
ok(arc.includes('function renderCmp') && arc.includes('function openDetail')
  && arc.includes('function applyBeginner') && arc.includes('renderChecks()'),
  '비교·모달·플래너·체크리스트 유지');
ok((arc.match(/<!--PRERENDER:SUMMARY-->/g) || []).length === 1, '사전 렌더링 자리표시자 1개 유지');

console.log(pass + ' passed, ' + fail + ' failed');
process.exit(fail ? 1 : 0);
