'use strict';
/* next-a: TFT 덱 표 ★ 즐겨찾기만 보기 필터.
   실제 소스 구간(decks·deckFiltersActive·sync/toggle)을 추출해 실행하고,
   마크업·초기화·빈 상태 연동은 정적으로 확인한다. */
const fs = require('fs'), path = require('path'), assert = require('assert');
const html = fs.readFileSync(path.join(__dirname, '..', '..', 'site', 'extra', 'tft', 'index.html'), 'utf8');
const D = JSON.parse(html.match(/<script id="tft-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
assert(D.decks.length >= 2, '덱 데이터 필요');

// 정적 연동 확인
assert(html.includes('id="deck-fav-only" aria-pressed="false" onclick="toggleDeckFavOnly()"'), '토글 칩 마크업');
assert(html.includes('window.toggleDeckFavOnly = toggleDeckFavOnly'), 'window 노출');
assert(html.includes("state.favOnly = false; syncDeckFavChip();"), '필터 초기화 시 해제');
assert(html.includes('즐겨찾기한 덱이 아직 없어요'), '즐겨찾기 0개 빈 상태 안내');
assert(html.includes('if(state.favOnly) renderDecks();'), '즐겨찾기 해제 시 목록 즉시 반영');
assert(/\.tft-controlbar \.chip\{min-height:44px/.test(html), '칩 44px 터치 영역');

// 실제 로직 실행
function extract(start, end) {
  const i = html.indexOf(start), j = html.indexOf(end, i);
  assert(i >= 0 && j > i, start);
  return html.slice(i, j);
}
let favIds = [];
const chip = { attrs: {}, innerHTML: '', setAttribute(k, v) { this.attrs[k] = v; } };
let renders = 0;
const state = { trait: '전체', tier: '전체', tempo: '전체', q: '', sort: 'tier', favOnly: false };
const ctx = {
  D, state, console,
  qNorm: (s) => String(s).toLowerCase().replace(/\s+/g, ''),
  choseongT: () => '',
  B069_FAV_KEY: 'nexa:tft:deck-fav:v1',
  b069Ids: () => favIds.slice(),
  document: { getElementById: (id) => (id === 'deck-fav-only' ? chip : null) },
  renderDecks: () => { renders++; },
};
const src = extract('  function deckNum', '  function chipHtml')
  + extract('  function syncDeckFavChip', '  function resetDeckFilters')
  + '\nreturn { decks, deckFiltersActive, syncDeckFavChip, toggleDeckFavOnly };';
const api = new Function(...Object.keys(ctx), src)(...Object.values(ctx));

// 기본: 전체, 필터 비활성
assert.strictEqual(api.decks().length, D.decks.length);
assert.strictEqual(api.deckFiltersActive(), false);

// 즐겨찾기 2개만 보기: 해당 덱만, 다른 필터와 AND 결합
favIds = [D.decks[0].id, D.decks[1].id];
api.toggleDeckFavOnly();
assert.strictEqual(state.favOnly, true);
assert.strictEqual(chip.attrs['aria-pressed'], 'true');
assert(chip.innerHTML.includes('<small>2</small>'), '개수 표시: ' + chip.innerHTML);
assert.deepStrictEqual(api.decks().map(d => d.id).sort(), favIds.slice().sort());
assert.strictEqual(api.deckFiltersActive(), true, '초기화 버튼 노출 조건');
state.tier = D.decks[0].tier === D.decks[1].tier ? '없는티어' : D.decks[0].tier;
assert(api.decks().every(d => favIds.includes(d.id) && d.tier === state.tier), '티어 필터와 AND');
state.tier = '전체';

// 즐겨찾기 0개: 빈 목록(안내 문구는 정적 확인), 토글 해제 시 전체 복귀
favIds = [];
assert.strictEqual(api.decks().length, 0);
api.toggleDeckFavOnly();
assert.strictEqual(chip.attrs['aria-pressed'], 'false');
assert(chip.innerHTML.includes('<small>0</small>'));
assert.strictEqual(api.decks().length, D.decks.length);
assert(renders >= 2, '토글마다 재렌더');

console.log('tft-fav-only: ok (' + D.decks.length + ' decks)');
