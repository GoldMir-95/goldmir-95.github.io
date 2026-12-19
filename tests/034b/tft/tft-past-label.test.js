'use strict';
// 034-B TFT: 19.1 과거 집계 표기 / 현재 패치 19.2 고정 표기 검증 (실제 파일 기반)
const fs = require('fs'), path = require('path'), assert = require('assert');
const candidates = [
  process.env.TFT_HTML,
  path.join(__dirname, '..', 'index.html'), // 로컬 작업 레이아웃 nexa034/tft/tests/
  path.join(__dirname, '..', '..', '..', 'site', 'extra', 'tft', 'index.html'), // repo 레이아웃 tests/034b/tft/
].filter(Boolean);
const htmlPath = candidates.find(p => fs.existsSync(p));
assert(htmlPath, 'index.html not found: ' + candidates.join(', '));
const html = fs.readFileSync(htmlPath, 'utf8');
const D = JSON.parse(html.match(/<script id="tft-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
const OFFICIAL_192 = 'https://teamfighttactics.leagueoflegends.com/ko-kr/news/game-updates/teamfight-tactics-patch-19-2/';
let n = 0;
function check(name, fn) { fn(); n++; console.log('ok', n, '-', name); }
const grab = (re, label) => { const m = html.match(re); assert(m, label + ' not found'); return m[1]; };

check('데이터: 집계 19.1 / 현재 패치 19.2 분리 기록', () => {
  assert.equal(D.patch.sampleVersion, '19.1');
  assert.equal(D.patch.currentVersion, '19.2');
});
check('title: 19.1 과거 덱 티어표 + 현재 패치 19.2, 메타 덱 없음', () => {
  const t = grab(/<title>([^<]*)<\/title>/, 'title');
  assert.match(t, /19\.1 과거 덱 티어표/); assert.match(t, /현재 패치 19\.2/);
  assert.doesNotMatch(t, /메타 덱/);
});
check('meta/og/JSON-LD: 과거 집계와 현재 패치 동시 표기', () => {
  for (const [re, label] of [
    [/<meta name="description" content="([^"]*)"/, 'description'],
    [/<meta property="og:title" content="([^"]*)"/, 'og:title'],
    [/<meta property="og:description" content="([^"]*)"/, 'og:description'],
  ]) {
    const v = grab(re, label);
    assert.match(v, /19\.1 과거/, label); assert.match(v, /19\.2/, label);
    assert.doesNotMatch(v, /메타 덱/, label);
  }
  const ld = grab(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/, 'json-ld');
  assert.match(ld, /19\.1 과거/); assert.match(ld, /현재 패치 19\.2/);
  assert.doesNotMatch(ld, /메타 덱/);
});
check('H1: 19.1 과거 덱 티어표, 메타 덱 없음', () => {
  const h1 = grab(/<h1>([\s\S]*?)<\/h1>/, 'h1').replace(/<[^>]+>/g, '');
  assert.match(h1, /19\.1 과거 덱 티어표/); assert.doesNotMatch(h1, /메타 덱/);
});
check('상단 고정 표기: 현재 패치 19.2 · 19.1 과거 집계 + 공식 19.2 링크', () => {
  const strip = grab(/<section class="nx-strip">([\s\S]*?)<\/section>/, 'strip');
  assert.match(strip, /현재 패치 19\.2/);
  assert.match(strip, /19\.1 과거 집계/);
  assert.ok(strip.includes(OFFICIAL_192), 'official 19.2 patch notes link in strip');
});
check('덱 탭/티어표 H2/탭바 메타: 과거 표기', () => {
  const tab = grab(/id="tab-decks"[^>]*>([\s\S]*?)<\/button>/, 'tab-decks').replace(/<[^>]+>/g, ' ');
  assert.match(tab, /과거/); assert.match(tab, /19\.1/); assert.doesNotMatch(tab, /메타 덱/);
  assert.match(html, /<h2>19\.1 과거 덱 티어표<\/h2>/);
  assert.doesNotMatch(html, /<h2>메타 덱 티어표<\/h2>/);
  const meta = grab(/class="nx-tabbar-meta[^"]*">([^<]*)</, 'tabbar-meta');
  assert.match(meta, /현재 패치 19\.2/); assert.match(meta, /19\.1 과거/);
});
check('renderHero 실제 실행: 요약에 과거 덱·현재 패치 19.2', () => {
  const i = html.indexOf('function renderHero()');
  const j = html.indexOf('function renderRailTop()', i);
  assert(i >= 0 && j > i, 'renderHero extract');
  const sum = { innerHTML: '' };
  const documentStub = { getElementById: id => (id === 'tft-sum' ? sum : null) };
  const esc = s => String(s);
  const fn = new Function('D', 'document', 'esc', html.slice(i, j) + '\nreturn renderHero;');
  fn(D, documentStub, esc)();
  assert.match(sum.innerHTML, /과거 덱/);
  assert.match(sum.innerHTML, /현재 패치 <b>19\.2<\/b>/);
  assert.doesNotMatch(sum.innerHTML, /메타 덱/);
});
check('정적 요약/안내문: 과거·현재 패치 명시', () => {
  const sum = grab(/id="tft-sum">([\s\S]*?)<\/p>/, 'tft-sum');
  assert.match(sum, /과거 덱/); assert.match(sum, /현재 패치 <b>19\.2<\/b>/);
  assert.match(html, /현재 패치 19\.2[^<]*19\.2 변경 사항은 반영되지 않았습니다|19\.2 변경 사항은 반영되지 않았습니다/);
});
console.log('\n' + n + ' tests passed (' + htmlPath + ')');
