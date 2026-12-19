// ARC 방패 수치 테스트 (034-B)
// 공식 근거: Embark Live Update 2.3.0 Heavy Shield base charge 80→90
//            Embark Frozen Trail 2.0 Heavy Shield movement penalty 15%→10%
// index.html의 실제 SHIELDS 데이터와 정적 표·체크리스트 문구가 서로 일치하는지 실행 검증한다.
// 사용법: node test_shield_values.js [index.html 경로]
'use strict';
const fs = require('fs');
const path = require('path');
const candidates = [
  process.argv[2],
  path.join(__dirname, '..', 'index.html'),
  path.join(__dirname, '..', '..', '..', 'site', 'extra', 'arc-raiders', 'index.html'),
].filter(Boolean);
const file = candidates.find((p) => fs.existsSync(p));
if (!file) { console.error('index.html을 찾지 못함: ' + candidates.join(', ')); process.exit(2); }
const html = fs.readFileSync(file, 'utf8');

let passed = 0, failed = 0;
function check(label, cond, detail) {
  if (cond) { passed++; console.log('PASS ' + label); }
  else { failed++; console.log('FAIL ' + label + (detail ? ' — ' + detail : '')); }
}

// 실제 SHIELDS 배열 원문을 추출해 평가한다 (복사본 로직 아님)
const m = html.match(/var SHIELDS = (\[[\s\S]*?\n  \]);/);
check('SHIELDS 데이터 추출', !!m);
const SHIELDS = m ? eval(m[1]) : [];
const byId = Object.fromEntries(SHIELDS.map((s) => [s.id, s]));

check('Heavy Shield 충전 90 (2.3.0)', byId.heavy && byId.heavy.charge === 90, JSON.stringify(byId.heavy));
check('Heavy Shield 경감 52.5% 유지 (공식 변경 없음)', byId.heavy && byId.heavy.mit === '52.5%');
check('Heavy Shield 무게 9.0 유지', byId.heavy && byId.heavy.w === 9.0);
check('Light Shield 40 / 40% 유지', byId.light && byId.light.charge === 40 && byId.light.mit === '40%');
check('Medium Shield 70 / 42.5% 유지', byId.medium && byId.medium.charge === 70 && byId.medium.mit === '42.5%');

// 정적 표 행이 데이터와 일치
function row(name) {
  const r = html.match(new RegExp('<b>' + name + '</b><span class="val">(\\d+)</span><span class="val hide-m">([\\d.]+%)</span><span class="val hide-m">([^<]+)</span>'));
  return r ? { charge: +r[1], mit: r[2], speed: r[3] } : null;
}
const heavyRow = row('Heavy Shield');
check('표 Heavy 행 존재', !!heavyRow);
check('표 Heavy 충전 90', heavyRow && heavyRow.charge === 90, JSON.stringify(heavyRow));
check('표 Heavy 경감 52.5%', heavyRow && heavyRow.mit === '52.5%');
check('표 Heavy 이속 -10% (2.0 공식)', heavyRow && heavyRow.speed === '-10%', JSON.stringify(heavyRow));
const lightRow = row('Light Shield'), medRow = row('Medium Shield');
check('표 Light 40/40%/없음', lightRow && lightRow.charge === 40 && lightRow.mit === '40%' && lightRow.speed === '없음');
check('표 Medium 70/42.5%/-5%', medRow && medRow.charge === 70 && medRow.mit === '42.5%' && medRow.speed === '-5%');

// 표와 플래너 데이터 일치 (한쪽만 고치는 실수 방지)
check('표↔SHIELDS 충전 일치', heavyRow && byId.heavy && heavyRow.charge === byId.heavy.charge
  && lightRow.charge === byId.light.charge && medRow.charge === byId.medium.charge);

// 체크리스트 문구
check('체크리스트 중량 90', html.includes('경량 40 · 중형 70 · 중량 90'));
check('낡은 중량 80 문구 없음', !html.includes('중량 80'));
check('낡은 이속 -15% 없음', !html.includes('-15%'));

// 플래너 옵션 라벨이 SHIELDS.charge를 그대로 쓰는지 (실제 코드 경로)
check('플래너 옵션이 s.charge 사용', html.includes("s.n + ' (충전 ' + s.charge + ')</option>'"));
check('요약이 sh.charge 사용', html.includes("sh.charge + ' · ' + sh.mit"));

console.log(`\n${passed} passed, ${failed} failed (${file})`);
process.exit(failed ? 1 : 0);
