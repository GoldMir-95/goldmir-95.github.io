/* NEXA 협곡 솔로 랭크.
   데이터 원칙(날조 금지):
   - 전체 챔피언·이름·역할·아이콘·룬 설명: Riot Data Dragon 최신 버전 런타임 조회(자동 갱신).
   - 포지션별 플레이 비율: 공개 비율 데이터 내장본(lol-solo-data.js, sync_lol_meta.py 생성).
     원본 소스는 CORS 헤더가 없어 브라우저 직접 조회가 막히므로 내장본이 기준이며,
     패치·확인일을 화면에 표기한다. 런타임 조회가 성공하면 그 값으로 교체한다.
   - 승률·픽률·밴률: 실측 집계가 있는 탑 TOP10만 표시한다. 승률순 정렬은 실측 있는 챔피언을
     승률 내림차순으로 먼저 놓고, 나머지는 메타 티어순으로 뒤에 놓는다(없는 승률 날조 금지).
   - 메타 티어: 포지션 내 플레이 비율 백분위(70점) + 편집 추천/탑 실측 순위 보정(최대 26점)으로
     산정한 NEXA 메타 티어다. 승률 자체가 아니며 산정 근거를 화면에 명시한다.
   - 추천 룬·카운터·팁: NEXA 편집 추천으로 명시. 실경기 통계로 표기하지 않는다. */
(function () {
  'use strict';
  var POS = [
    { key: 'all', label: '전체', rate: null },
    { key: 'top', label: '탑', rate: 'TOP' },
    { key: 'jungle', label: '정글', rate: 'JUNGLE' },
    { key: 'mid', label: '미드', rate: 'MIDDLE' },
    { key: 'adc', label: '원딜', rate: 'BOTTOM' },
    { key: 'support', label: '서폿', rate: 'UTILITY' }
  ];
  var MIN_RATE = 0.5; /* 포지션 분류 기준: 플레이 비율 0.5% 이상 */
  var ROLE_KO = { Marksman: '원딜', Mage: '메이지', Tank: '탱커', Fighter: '전사', Support: '서포터', Assassin: '암살자' };
  var ARCH = {
    Marksman: { key: '치명적 속도', pri: '정밀', sec: '영감', note: '평타 지속 딜 기준 편집 추천입니다. 포킹형이면 유성·정복자로 바꾸세요.' },
    Mage: { key: '신비로운 유성', pri: '마법', sec: '영감', note: '스킬 포킹 기준 편집 추천입니다. 폭딜형이면 감전을 보세요.' },
    Assassin: { key: '감전', pri: '지배', sec: '마법', note: '짧은 교환 폭딜 기준 편집 추천입니다.' },
    Tank: { key: '착취의 손아귀', pri: '결의', sec: '영감', note: '라인 유지·탱킹 기준 편집 추천입니다. 진입형이면 여진을 보세요.' },
    Fighter: { key: '정복자', pri: '정밀', sec: '결의', note: '긴 교전 지속 딜 기준 편집 추천입니다.' },
    Support: { key: '콩콩이 소환', pri: '마법', sec: '영감', note: '견제·보호 기준 편집 추천입니다. 진입형 탱커면 여진을 보세요.' }
  };
  var CACHE_KEY = 'nexa:lol-solo:v3';
  var CACHE_MS = 6 * 60 * 60 * 1000;
  var embeddedData = window.__NEXA_LOL_SOLO_DATA__ || { version: '', ratesPatch: null, checkedAt: null, champions: [] };
  var state = {
    pos: 'all', q: '', sort: 'tier', role: 'all', range: 'all', resource: 'all',
    diff: 'all', badge: 'all', minRate: 0, ver: embeddedData.version || null,
    champs: (embeddedData.champions || []).slice(),
    ratesPatch: embeddedData.ratesPatch || null, checkedAt: embeddedData.checkedAt || null,
    runes: null, detailId: null, live: false, favOnly: false,
    favs: [], recent: []
  };
  try { state.favs = JSON.parse(localStorage.getItem('nexa:lol-favs') || '[]'); } catch (e) {}
  try { state.recent = JSON.parse(localStorage.getItem('nexa:lol-recent') || '[]'); } catch (e) {}
  var embedded = null;
  try { embedded = JSON.parse(document.getElementById('lol-data').textContent); } catch (e) { embedded = { champs: [], solo: [], version: '' }; }
  var detailById = {}, measuredById = {}, editById = {};
  (embedded.champs || []).forEach(function (c) { detailById[c.id] = c; });
  (embedded.solo || []).forEach(function (s) { measuredById[s.id] = s; });
  var SOLO_EDIT = window.__NEXA_LOL_SOLO_EDIT__ || {};
  Object.keys(SOLO_EDIT).forEach(function (pos) {
    (SOLO_EDIT[pos] || []).forEach(function (r) { editById[r.id] = { pos: pos, tier: r.tier, counter: r.counter, tip: r.tip }; });
  });
  var TOP_META = window.__NEXA_LOL_SOLO_TOP_META__ || {};

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  var CHO = ['ㄱ','ㄲ','ㄴ','ㄷ','ㄸ','ㄹ','ㅁ','ㅂ','ㅃ','ㅅ','ㅆ','ㅇ','ㅈ','ㅉ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ'];
  function choseong(str) {
    return String(str || '').split('').map(function (ch) {
      var code = ch.charCodeAt(0) - 0xAC00;
      return code >= 0 && code < 11172 ? CHO[Math.floor(code / 588)] : ch;
    }).join('');
  }
  function pct(v) { return v == null || isNaN(v) ? '0.0%' : (Math.round(v * 10) / 10).toFixed(1) + '%'; }
  function champIcon(id) { return 'https://ddragon.leagueoflegends.com/cdn/' + (state.ver || embedded.version) + '/img/champion/' + id + '.png'; }
  function rateOf(c, posKey) {
    var p = POS.filter(function (x) { return x.key === posKey; })[0];
    if (!p || !p.rate || !c.playRate) return null;
    var v = c.playRate[p.rate];
    return v == null ? null : v;
  }
  function positionsOf(c) {
    var out = [];
    POS.slice(1).forEach(function (p) {
      var v = rateOf(c, p.key);
      if (v != null && v >= MIN_RATE) out.push({ key: p.key, label: p.label, rate: v });
    });
    out.sort(function (a, b) { return b.rate - a.rate; });
    return out;
  }
  function mainPos(c) { return positionsOf(c)[0] || null; }
  function sortRate(c) {
    if (state.pos !== 'all') return rateOf(c, state.pos) || 0;
    var m = mainPos(c);
    return m ? m.rate : 0;
  }
  function runeOf(c) {
    var d = detailById[c.id];
    if (d && d.runes && d.runes.key) return { key: d.runes.key, pri: d.runes.pri, sec: d.runes.sec, note: d.runes.note || '', detailed: true };
    var a = ARCH[c.tags && c.tags[0]] || ARCH.Fighter;
    return { key: a.key, pri: a.pri, sec: a.sec, note: a.note, detailed: false };
  }
  function runeInfo(name) {
    if (!state.runes) return null;
    for (var i = 0; i < state.runes.length; i++) {
      var path = state.runes[i];
      var slot = path.slots && path.slots[0];
      if (!slot) continue;
      for (var j = 0; j < slot.runes.length; j++) {
        if (slot.runes[j].name === name) return { path: path, rune: slot.runes[j], siblings: slot.runes };
      }
    }
    return null;
  }
  function badgeOf(c) {
    if (measuredById[c.id]) return { label: '탑 실측 ' + measuredById[c.id].rank + '위', cls: 'is-measured' };
    if (editById[c.id]) return { label: '편집 추천 ' + editById[c.id].tier, cls: 'is-edit' };
    return null;
  }
  function winOf(c, posOverride) {
    var m = measuredById[c.id];
    var pos = posOverride || state.pos;
    if (!m || (pos !== 'all' && pos !== 'top')) return null;
    var v = parseFloat(String(m.win).replace(/[^0-9.]/g, ''));
    return isNaN(v) ? null : v;
  }
  function metaOf(c, posOverride) {
    var mp = mainPos(c);
    var posKey = posOverride || (state.pos !== 'all' ? state.pos : (mp && mp.key));
    if (!posKey) return { tier: 'D', score: 0, pos: null };
    var rate = rateOf(c, posKey) || 0;
    var pool = state.champs.map(function (x) { return rateOf(x, posKey) || 0; })
      .filter(function (v) { return v >= MIN_RATE; });
    var pctile = rate >= MIN_RATE && pool.length
      ? pool.filter(function (v) { return v <= rate; }).length / pool.length : 0;
    var bonus = 0, e = editById[c.id];
    if (e && e.pos === posKey) bonus += e.tier === 'S' ? 20 : e.tier === 'A' ? 14 : 8;
    var m = measuredById[c.id];
    if (m && posKey === 'top') {
      bonus += m.rank <= 3 ? 20 : m.rank <= 7 ? 14 : 8;
      var w = winOf(c, posKey);
      if (w != null) bonus += Math.max(0, Math.min(6, (w - 50) * 2));
    }
    var score = Math.round(pctile * 70 + bonus);
    /* 편집 추천·실측 순위가 플레이 비율(구 패치 비율 포함)에 묻히지 않게 하한 보장 */
    if (e && e.pos === posKey) score = Math.max(score, e.tier === 'S' ? 74 : e.tier === 'A' ? 58 : 45);
    if (m && posKey === 'top') score = Math.max(score, m.rank <= 3 ? 82 : m.rank <= 7 ? 68 : 55);
    var tier = score >= 78 ? 'S' : score >= 62 ? 'A' : score >= 45 ? 'B' : score >= 28 ? 'C' : 'D';
    return { tier: tier, score: score, pos: posKey };
  }
  function infoOf(c, k) { return c.info && c.info[k] != null ? c.info[k] : null; }
  function statOf(c, k) { return c.stats && c.stats[k] != null ? c.stats[k] : null; }
  function isRanged(c) { var r = statOf(c, 'attackrange'); return r != null && r >= 350; }
  function resourceOf(c) {
    var t = (c.partype || '').trim();
    if (t === '마나') return 'mana';
    if (t === '기력') return 'energy';
    return 'other';
  }
  function diffBand(c) {
    var d = infoOf(c, 'difficulty');
    if (d == null) return null;
    return d <= 4 ? 'easy' : d <= 7 ? 'mid' : 'hard';
  }
  var SORTS = [
    ['tier', '티어순'], ['win', '승률순'], ['rate', '플레이 비율순'], ['name', '이름순']
  ];
  function sortVal(c) {
    switch (state.sort) {
      case 'attack': return infoOf(c, 'attack') || 0;
      case 'defense': return infoOf(c, 'defense') || 0;
      case 'magic': return infoOf(c, 'magic') || 0;
      case 'difficulty': return infoOf(c, 'difficulty') || 0;
      case 'hp': return statOf(c, 'hp') || 0;
      case 'ad': return statOf(c, 'attackdamage') || 0;
      case 'range': return statOf(c, 'attackrange') || 0;
      case 'speed': return statOf(c, 'movespeed') || 0;
      case 'armor': return statOf(c, 'armor') || 0;
      default: return sortRate(c);
    }
  }
  function rows() {
    var list = state.champs.filter(function (c) {
      if (state.pos !== 'all' && !positionsOf(c).some(function (p) { return p.key === state.pos; })) return false;
      if (state.role !== 'all' && (c.tags || []).indexOf(state.role) < 0) return false;
      if (state.range === 'ranged' && !isRanged(c)) return false;
      if (state.range === 'melee' && isRanged(c)) return false;
      if (state.resource !== 'all' && resourceOf(c) !== state.resource) return false;
      if (state.diff !== 'all' && diffBand(c) !== state.diff) return false;
      if (state.badge === 'measured' && !measuredById[c.id]) return false;
      if (state.badge === 'edit' && !editById[c.id]) return false;
      if (state.badge.indexOf('tier-') === 0 && metaOf(c).tier !== state.badge.slice(5)) return false;
      if (state.minRate > 0 && sortRate(c) < state.minRate) return false;
      if (state.favOnly && state.favs.indexOf(c.id) < 0) return false;
      if (state.q) {
        var q = state.q.toLowerCase().replace(/\s/g, '');
        var hay = (c.name + c.id + (c.title || '')).toLowerCase().replace(/\s/g, '');
        if (hay.indexOf(q) < 0 && choseong(c.name).indexOf(q) < 0) return false;
      }
      return true;
    });
    list.sort(function (a, b) {
      if (state.sort === 'name') return a.name.localeCompare(b.name, 'ko');
      if (state.sort === 'win') {
        var wa = winOf(a), wb = winOf(b);
        if (wa != null && wb != null) return wb - wa || metaOf(b).score - metaOf(a).score;
        if (wa != null) return -1;
        if (wb != null) return 1;
        return metaOf(b).score - metaOf(a).score || sortRate(b) - sortRate(a);
      }
      if (state.sort === 'tier') {
        return metaOf(b).score - metaOf(a).score
          || (winOf(b) || 0) - (winOf(a) || 0)
          || sortRate(b) - sortRate(a) || a.name.localeCompare(b.name, 'ko');
      }
      return sortVal(b) - sortVal(a) || sortRate(b) - sortRate(a) || a.name.localeCompare(b.name, 'ko');
    });
    return list;
  }
  /* 챔피언 상세 페이지: 목록을 대체하는 전용 화면(클릭·검색·딥링크 진입).
     기본 스탯 바·칩은 실사용 가치가 낮아 제거하고,
     메타 티어·순위·플레이 비율·실측 승률/픽률/밴률·룬·상대 통계 중심으로 구성한다. */
  var skillCache = {};
  function champById(id) { return state.champs.filter(function (x) { return x.id === id; })[0] || null; }
  function matchChamps(q) {
    q = String(q || '').toLowerCase().replace(/\s/g, '');
    if (!q) return [];
    return state.champs.filter(function (c) {
      var hay = (c.name + c.id).toLowerCase().replace(/\s/g, '');
      return hay.indexOf(q) >= 0 || choseong(c.name).indexOf(q) >= 0;
    }).sort(function (a, b) {
      var ea = a.name.replace(/\s/g, '') === q ? 0 : 1, eb = b.name.replace(/\s/g, '') === q ? 0 : 1;
      return ea - eb || metaOf(b).score - metaOf(a).score;
    }).slice(0, 8);
  }
  function searchHtml() {
    var sug = state.q ? matchChamps(state.q) : [];
    return '<div class="lsx-search-wrap"><label class="lsx-search"><span aria-hidden="true">⌕</span>'
      + '<input id="lsx-q" type="search" placeholder="챔피언 검색 → 상세 이동" value="' + esc(state.q) + '" aria-label="챔피언 검색" autocomplete="off"></label>'
      + (sug.length ? '<div class="lsx-suggest" role="listbox">' + sug.map(function (c) {
          var meta = metaOf(c), mp = mainPos(c);
          return '<button type="button" role="option" data-lsx-suggest="' + esc(c.id) + '">'
            + '<img src="' + champIcon(c.id) + '" alt="" width="28" height="28" loading="lazy">'
            + '<b>' + esc(c.name) + '</b><small>' + esc(mp ? mp.label : '') + ' · ' + esc((c.tags || []).map(function (t) { return ROLE_KO[t] || t; }).join(' · ')) + '</small>'
            + '<span class="lsx-tier is-' + meta.tier.toLowerCase() + '">' + meta.tier + '</span></button>';
        }).join('') + '</div>' : '')
      + '</div>';
  }
  function ensureSkills(c) {
    if (skillCache[c.id] !== undefined || !state.ver) return;
    skillCache[c.id] = null;
    fetch('https://ddragon.leagueoflegends.com/cdn/' + state.ver + '/data/ko_KR/champion/' + c.id + '.json')
      .then(function (r) { return r.json(); })
      .then(function (j) {
        var d = j.data && j.data[c.id];
        skillCache[c.id] = d ? { passive: d.passive, spells: d.spells || [], allytips: d.allytips || [] } : false;
        if (state.detailId === c.id) render();
      }).catch(function () { skillCache[c.id] = false; });
  }
  function foeButtons(list, posKey) {
    return '<div class="lsx-foes">' + list.map(function (f) {
      return '<button type="button" class="lsx-foe" data-lsx-foe="' + esc(f.id) + '"><img src="' + champIcon(f.id) + '" alt="" width="30" height="30" loading="lazy"><b>' + esc(f.name) + '</b>'
        + '<span class="lsx-tier is-' + metaOf(f, posKey).tier.toLowerCase() + '">' + metaOf(f, posKey).tier + '</span>'
        + '<small>' + pct(rateOf(f, posKey) || 0) + '</small></button>';
    }).join('') + '</div>';
  }
  function detailPageHtml(c) {
    var r = runeOf(c), info = runeInfo(r.key), d = detailById[c.id], m = measuredById[c.id];
    var poss = positionsOf(c);
    if (m && !poss.some(function (p) { return p.key === 'top'; })) {
      poss.push({ key: 'top', label: '탑', rate: rateOf(c, 'top') || 0 });
    }
    var posKey = (state.pos !== 'all' && poss.some(function (p) { return p.key === state.pos; }))
      ? state.pos : (poss[0] && poss[0].key);
    var posLabel = posKey ? POS.filter(function (p) { return p.key === posKey; })[0].label : '';
    var meta = metaOf(c, posKey);
    var pool = posKey ? state.champs.filter(function (x) { return x.id === c.id || (rateOf(x, posKey) || 0) >= MIN_RATE; }) : [];
    var rankMeta = pool.filter(function (x) { return metaOf(x, posKey).score > meta.score; }).length + 1;
    var rankRate = pool.filter(function (x) { return (rateOf(x, posKey) || 0) > (rateOf(c, posKey) || 0); }).length + 1;
    var rate = posKey ? (rateOf(c, posKey) || 0) : 0;
    var avgRate = pool.length ? pool.reduce(function (a, x) { return a + (rateOf(x, posKey) || 0); }, 0) / pool.length : 0;
    var h = '<div class="lsx-detail-page">'
      + '<div class="lsx-detail-top"><button type="button" class="lsx-chip is-sm" data-lsx-back>← 챔피언 목록</button>'
      + searchHtml()
      + '<button type="button" class="lsx-chip is-sm" data-lsx-copy3>3줄 요약 복사</button>'
      + '<button type="button" class="lsx-chip is-sm" data-lsx-share>링크 복사</button></div>'
      + '<div class="lsx-hero"><img class="lsx-hero-img" src="https://ddragon.leagueoflegends.com/cdn/img/champion/splash/' + esc(c.id) + '_0.jpg" alt="" loading="lazy">'
      + '<div class="lsx-hero-main"><img src="' + champIcon(c.id) + '" alt="" width="64" height="64">'
      + '<div><h2>' + esc(c.name) + ' <span class="lsx-tier is-' + meta.tier.toLowerCase() + '">' + meta.tier + ' 티어</span></h2>'
      + '<div class="lsx-detail-sub">' + esc(c.title || '') + ' · ' + esc((c.tags || []).map(function (t) { return ROLE_KO[t] || t; }).join(' · ')) + '</div></div>'
      + '<button type="button" class="lsx-star' + (state.favs.indexOf(c.id) >= 0 ? ' is-on' : '') + '" data-lsx-star="' + esc(c.id) + '" aria-label="' + esc(c.name) + ' 즐겨찾기" aria-pressed="' + (state.favs.indexOf(c.id) >= 0) + '">★</button></div>'
      + (poss.length ? '<div class="lsx-pos lsx-detail-pos" role="group" aria-label="포지션">' + poss.map(function (p) {
          var pm = metaOf(c, p.key);
          return '<button type="button" class="lsx-chip" data-lsx-detail-pos="' + p.key + '" aria-pressed="' + (posKey === p.key) + '">'
            + p.label + ' <span class="lsx-tier is-' + pm.tier.toLowerCase() + '">' + pm.tier + '</span><small>플레이 비율 ' + pct(p.rate) + '</small></button>';
        }).join('') + '</div>' : '')
      + '<div class="lsx-kpis lsx-detail-kpis">'
      + '<div class="lsx-kpi"><span>' + esc(posLabel) + ' 메타 티어</span><b>' + meta.tier + ' · ' + meta.score + '점</b><small>' + pool.length + '명 중 ' + rankMeta + '위</small></div>'
      + '<div class="lsx-kpi"><span>' + esc(posLabel) + ' 플레이 비율</span><b>' + pct(rate) + '</b><small>' + rankRate + '위 · 포지션 평균 ' + pct(avgRate) + '</small></div>'
      + (m && posKey === 'top'
        ? '<div class="lsx-kpi"><span>승률 (실측)</span><b>' + esc(m.win) + '</b><small>탑 실측 ' + m.rank + '위 · 표본 ' + esc(m.n) + '</small></div>'
          + '<div class="lsx-kpi"><span>픽률 · 밴률 (실측)</span><b>' + esc(m.pick) + ' · ' + esc(m.ban) + '</b><small>종합 ' + esc(m.ps) + '</small></div>'
        : '<div class="lsx-kpi"><span>추천 핵심 룬</span><b>' + esc(r.key) + '</b><small>' + esc(r.pri) + ' 주 · ' + esc(r.sec) + ' 보조</small></div>')
      + '</div>'
      + '<p class="lsx-note">메타 티어는 포지션 플레이 비율 백분위와 편집 추천·탑 실측 순위를 합산한 NEXA 산정값으로 승률 자체는 아닙니다.'
      + (m && posKey === 'top' ? ' 승률·픽률·밴률은 실측 집계입니다.' : ' 이 포지션 승률 실측은 아직 없어 표시하지 않습니다.')
      + ' <a href="https://lol.ps/statistics" target="_blank" rel="noopener">출처 ↗</a></p>'
      + '<div class="lsx-detail-grid">';
    /* 왼쪽: 룬·스펠·스킬 */
    h += '<section class="lsx-panel"><h3>추천 룬 ' + (r.detailed ? '<span class="lsx-badge">챔피언별 편집 추천</span>' : '<span class="lsx-badge">역할군 편집 추천</span>') + '</h3>'
      + '<div class="lsx-rune-main">'
      + (info ? '<img src="https://ddragon.leagueoflegends.com/cdn/img/' + esc(info.rune.icon) + '" alt="" width="44" height="44" loading="lazy">' : '')
      + '<div><strong>' + esc(r.key) + '</strong><div>' + esc(r.pri) + ' 주 룬 · ' + esc(r.sec) + ' 보조</div></div></div>'
      + (r.note ? '<p>' + esc(r.note) + '</p>' : '');
    if (info && state.runes) {
      var secPath = state.runes.filter(function (x) { return x.name === r.sec; })[0];
      var slotRow = function (path, label) {
        return '<div class="lsx-rune-page"><span>' + esc(label) + '</span>' + path.slots.slice(1).map(function (slot) {
          return '<span class="lsx-rune-slot">' + slot.runes.map(function (rn) {
            return '<span class="lsx-rune-chip" title="' + esc(rn.name) + '"><img src="https://ddragon.leagueoflegends.com/cdn/img/' + esc(rn.icon) + '" alt="" width="20" height="20" loading="lazy">' + esc(rn.name) + '</span>';
          }).join('') + '</span>';
        }).join('') + '</div>';
      };
      h += slotRow(info.path, info.path.name + ' 하위 룬')
        + (secPath ? slotRow(secPath, secPath.name + ' 보조 룬') : '')
        + '<p class="lsx-note">핵심 룬만 편집 추천이고 나머지는 선택지입니다.</p>';
    }
    var SPELL = { top: '점멸 · 순간이동', jungle: '점멸 · 강타', mid: '점멸 · 점화', adc: '점멸 · 회복', support: '점멸 · 탈진' };
    var spells = (d && d.summoners && d.summoners.length) ? d.summoners.join(' · ') : (posKey ? SPELL[posKey] : '점멸');
    h += '<p><b>추천 스펠</b> ' + esc(spells) + ' <span class="lsx-badge">편집 추천</span></p>';
    if (d && d.skillOrder) h += '<p><b>스킬 순서</b> ' + esc(d.skillOrder.order.join(' → ')) + ' <span class="lsx-note">' + esc(d.skillOrder.note || '') + '</span></p>';
    var sk = skillCache[c.id];
    if (sk) {
      var keys = ['Q', 'W', 'E', 'R'];
      h += '<h3>스킬</h3><div class="lsx-skills">'
        + (sk.passive ? '<span class="lsx-skill"><img src="https://ddragon.leagueoflegends.com/cdn/' + esc(state.ver) + '/img/passive/' + esc(sk.passive.image.full) + '" alt="" width="36" height="36" loading="lazy"><b>P</b><small>' + esc(sk.passive.name) + '</small></span>' : '')
        + sk.spells.slice(0, 4).map(function (sp, i) {
            return '<span class="lsx-skill"><img src="https://ddragon.leagueoflegends.com/cdn/' + esc(state.ver) + '/img/spell/' + esc(sp.image.full) + '" alt="" width="36" height="36" loading="lazy"><b>' + keys[i] + '</b><small>' + esc(sp.name) + '</small></span>';
          }).join('') + '</div>';
    }
    h += '</section>';
    /* 오른쪽: 상대·비슷한 챔피언·팁 */
    h += '<section class="lsx-panel">';
    if (posKey) {
      var foes = pool.filter(function (x) { return x.id !== c.id; })
        .sort(function (a, b) { return (rateOf(b, posKey) || 0) - (rateOf(a, posKey) || 0); }).slice(0, 5);
      if (foes.length) h += '<h3>' + esc(posLabel) + '에서 자주 만나는 상대 <span class="lsx-badge">플레이 비율 기준 · 승률 아님</span></h3>' + foeButtons(foes, posKey);
      var similar = pool.filter(function (x) {
        return x.id !== c.id && (x.tags || []).some(function (t) { return (c.tags || []).indexOf(t) >= 0; });
      }).sort(function (a, b) { return metaOf(b, posKey).score - metaOf(a, posKey).score; }).slice(0, 5);
      if (similar.length) h += '<h3>비슷한 챔피언 <span class="lsx-badge">같은 포지션·역할군 · 티어순</span></h3>' + foeButtons(similar, posKey);
    }
    var counter = (editById[c.id] && editById[c.id].counter) || (TOP_META[c.id] && TOP_META[c.id].counter);
    var tip = (editById[c.id] && editById[c.id].tip) || (TOP_META[c.id] && TOP_META[c.id].tip);
    if (d && d.counters) {
      var hard = (d.counters.hard || []).map(function (x) { return champById(x.id); }).filter(Boolean);
      var easy = (d.counters.easy || []).map(function (x) { return champById(x.id); }).filter(Boolean);
      if (hard.length) h += '<h3>주의할 상대 <span class="lsx-badge">편집 추천</span></h3>' + foeButtons(hard, posKey);
      if (easy.length) h += '<h3>상대하기 편한 챔피언 <span class="lsx-badge">편집 추천</span></h3>' + foeButtons(easy, posKey);
    } else if (counter) h += '<p><b>주의할 상대</b> ' + esc(counter) + '</p>';
    if (tip) h += '<p><b>운영 팁</b> ' + esc(tip) + '</p>';
    if (poss.length > 1) {
      h += '<h3>포지션 플레이 비율' + (state.ratesPatch ? ' <span class="lsx-badge">' + esc(state.ratesPatch) + ' 패치</span>' : '') + '</h3><div class="lsx-bars">'
        + poss.map(function (p) {
          return '<div class="lsx-bar"><span>' + p.label + '</span><i><b style="width:' + Math.min(100, p.rate * 10) + '%"></b></i><em>' + pct(p.rate) + '</em></div>';
        }).join('') + '</div>';
    }
    h += duoDetailHtml(c);
    h += '</section></div></div>';
    ensureSkills(c);
    return h;
  }
  function avg(list, fn) {
    var vals = list.map(fn).filter(function (v) { return v != null && !isNaN(v); });
    return vals.length ? vals.reduce(function (a, b) { return a + b; }, 0) / vals.length : null;
  }
  function kpiHtml(list) {
    var rates = list.map(sortRate);
    var top = list.slice().sort(function (a, b) { return sortRate(b) - sortRate(a); })[0];
    var measured = Object.keys(measuredById).map(function (k) { return measuredById[k]; });
    var num = function (x) { return parseFloat(String(x).replace(/[^0-9.]/g, '')); };
    var cards = [
      ['표시 중', list.length + '명'],
      ['평균 플레이 비율', pct(avg(list, sortRate) || 0)],
      ['최다 플레이', top ? top.name + ' ' + pct(sortRate(top)) : '—'],
      ['원거리 / 근접', list.filter(isRanged).length + ' / ' + list.filter(function (c) { return !isRanged(c); }).length],
      ['평균 난이도', avg(list, function (c) { return infoOf(c, 'difficulty'); }) == null ? '—' : avg(list, function (c) { return infoOf(c, 'difficulty'); }).toFixed(1) + '/10']
    ];
    if (measured.length) cards.push(['탑 실측 TOP10 평균 승률·픽률·밴률',
      avg(measured, function (m) { return num(m.win); }).toFixed(1) + '% · '
      + avg(measured, function (m) { return num(m.pick); }).toFixed(1) + '% · '
      + avg(measured, function (m) { return num(m.ban); }).toFixed(1) + '%']);
    return '<div class="lsx-kpis">' + cards.map(function (c) {
      return '<div class="lsx-kpi"><span>' + esc(c[0]) + '</span><b>' + esc(c[1]) + '</b></div>';
    }).join('') + '</div>';
  }
  function filterGroup(label, attr, options, current) {
    return '<div class="lsx-fgroup" role="group" aria-label="' + esc(label) + '"><span>' + esc(label) + '</span>'
      + options.map(function (o) {
        return '<button type="button" class="lsx-chip is-sm" data-lsx-filter="' + attr + '" data-lsx-value="' + esc(o[0]) + '" aria-pressed="' + (String(current) === String(o[0])) + '">' + esc(o[1]) + '</button>';
      }).join('') + '</div>';
  }
  function render() {
    var root = document.getElementById('lsx-root');
    if (!root) return;
    var detail = state.detailId ? champById(state.detailId) : null;
    if (detail) { root.innerHTML = detailPageHtml(detail); bind(root); return; }
    var list = rows();
    var counts = {};
    POS.forEach(function (p) {
      counts[p.key] = p.key === 'all' ? state.champs.length
        : state.champs.filter(function (c) { return positionsOf(c).some(function (x) { return x.key === p.key; }); }).length;
    });
    var pv = state.ver ? state.ver.split('.') : null;
    var patchLabel = pv ? '패치 ' + (parseInt(pv[0], 10) + 10) + '.' + pv[1] : '';
    var h = '<div class="lsx-head"><h2>협곡 솔로 랭크</h2>'
      + '<span class="lsx-patch">' + esc(patchLabel) + (state.live ? ' · 챔피언·룬 최신 자동 갱신' : '') + '</span>'
      + (state.checkedAt ? '<span class="lsx-updated">포지션 비율 ' + esc(state.ratesPatch || '') + ' 패치 · ' + esc(state.checkedAt) + ' 확인</span>' : '')
      + '</div>'
      + '<p class="lsx-note">전체 ' + state.champs.length + '명 · 기본 정렬은 현 메타 티어순입니다. '
      + '메타 티어는 포지션 플레이 비율 백분위와 편집 추천·탑 실측 순위를 합산한 NEXA 산정값으로 승률 자체는 아닙니다. '
      + '승률은 실측 있는 탑 TOP10만 표시하며, 승률순에서는 실측 챔피언이 먼저 옵니다. '
      + '<a href="https://lol.ps/statistics" target="_blank" rel="noopener">출처 ↗</a></p>'
      + '<div class="lsx-pos" role="group" aria-label="포지션">' + POS.map(function (p) {
        return '<button type="button" class="lsx-chip" data-lsx-pos="' + p.key + '" aria-pressed="' + (state.pos === p.key) + '">' + p.label + '<small>' + counts[p.key] + '</small></button>';
      }).join('') + '</div>'
      + (function () {
          var pool = state.champs.filter(function (c) {
            return state.pos === 'all' || positionsOf(c).some(function (x) { return x.key === state.pos; });
          });
          var dist = { S: 0, A: 0, B: 0, C: 0, D: 0 };
          pool.forEach(function (c) { dist[metaOf(c).tier]++; });
          return '<div class="lsx-dist" role="group" aria-label="메타 티어 분포">'
            + '<span>' + (state.pos === 'all' ? '전체' : POS.filter(function (p) { return p.key === state.pos; })[0].label) + ' 티어 분포</span>'
            + ['S', 'A', 'B', 'C', 'D'].map(function (t) {
                var on = state.badge === 'tier-' + t;
                return '<button type="button" class="lsx-dist-btn' + (on ? ' is-on' : '') + '" data-lsx-dist="' + t + '" aria-pressed="' + on + '">'
                  + '<span class="lsx-tier is-' + t.toLowerCase() + '">' + t + '</span><b>' + dist[t] + '</b>'
                  + '<i><em style="width:' + (pool.length ? Math.round(dist[t] / pool.length * 100) : 0) + '%"></em></i></button>';
              }).join('') + '</div>';
        })()
      + (state.recent.length ? '<div class="lsx-recent"><span>최근 본 챔피언</span>' + state.recent.map(function (id) {
          var rc = state.champs.filter(function (x) { return x.id === id; })[0];
          return rc ? '<button type="button" class="lsx-foe" data-lsx-foe="' + esc(rc.id) + '"><img src="' + champIcon(rc.id) + '" alt="" width="24" height="24" loading="lazy"><b>' + esc(rc.name) + '</b></button>' : '';
        }).join('') + '</div>' : '')
      + '<div class="lsx-tools">' + searchHtml()
      + '<div class="lsx-sorts" role="group" aria-label="정렬">' + SORTS.map(function (s) {
        return '<button type="button" class="lsx-chip is-sm" data-lsx-sort="' + s[0] + '" aria-pressed="' + (state.sort === s[0]) + '">' + s[1] + '</button>';
      }).join('') + '</div><button type="button" class="lsx-chip is-sm" data-lsx-favonly aria-pressed="' + state.favOnly + '">★ 즐겨찾기</button><button type="button" class="lsx-chip is-sm" data-lsx-share>링크 복사</button><span class="lsx-count" role="status">' + list.length + '명</span></div>'
      + '<details class="lsx-filters-wrap"' + ((state.role!=='all'||state.range!=='all'||state.resource!=='all'||state.diff!=='all'||state.badge!=='all'||state.minRate>0) ? ' open' : '') + '><summary>상세 필터</summary><div class="lsx-filters">'
      + filterGroup('역할', 'role', [['all', '전체'], ['Marksman', '원딜'], ['Mage', '메이지'], ['Assassin', '암살자'], ['Fighter', '전사'], ['Tank', '탱커'], ['Support', '서포터']], state.role)
      + filterGroup('사거리', 'range', [['all', '전체'], ['ranged', '원거리'], ['melee', '근접']], state.range)
      + filterGroup('자원', 'resource', [['all', '전체'], ['mana', '마나'], ['energy', '기력'], ['other', '기타']], state.resource)
      + filterGroup('난이도', 'diff', [['all', '전체'], ['easy', '쉬움'], ['mid', '보통'], ['hard', '어려움']], state.diff)
      + filterGroup('메타 티어', 'badge', [['all', '전체'], ['tier-S', 'S'], ['tier-A', 'A'], ['tier-B', 'B'], ['tier-C', 'C'], ['tier-D', 'D'], ['measured', '탑 실측']], state.badge)
      + filterGroup('최소 비율', 'minRate', [[0, '전체'], [1, '1%+'], [2, '2%+'], [3, '3%+'], [5, '5%+']], state.minRate)
      + '<button type="button" class="lsx-chip is-sm lsx-reset" data-lsx-reset>필터 초기화</button></div></details>'
      + '<div class="lsx-wrap"><table class="lsx-table"><thead><tr><th>#</th><th>챔피언</th><th>메타 티어</th>'
      + (state.sort === 'win' ? '<th>승률(실측)</th>' : '') + '<th>주 포지션</th><th>'
      + (state.pos === 'all' ? '주 포지션 플레이 비율' : POS.filter(function (p) { return p.key === state.pos; })[0].label + ' 플레이 비율')
      + '</th><th>추천 핵심 룬</th><th aria-label="즐겨찾기"></th></tr></thead><tbody>';
    var lastTier = null, cols = state.sort === 'win' ? 8 : 7;
    list.forEach(function (c, i) {
      var meta = metaOf(c), win = winOf(c), r = runeOf(c), info = runeInfo(r.key), mp = mainPos(c);
      if (state.sort === 'tier' && meta.tier !== lastTier) {
        lastTier = meta.tier;
        h += '<tr class="lsx-tier-row"><td colspan="' + cols + '"><span class="lsx-tier is-' + meta.tier.toLowerCase() + '">' + meta.tier + ' 티어</span></td></tr>';
      }
      var sub = (c.tags || []).map(function (x) { return ROLE_KO[x] || x; }).join(' · ');
      h += '<tr data-lsx-row="' + esc(c.id) + '" tabindex="0" aria-label="' + esc(c.name) + ' 상세">'
        + '<td>' + (i + 1) + '</td>'
        + '<td class="lsx-champ"><img src="' + champIcon(c.id) + '" alt="" width="34" height="34" loading="lazy"><span><b>' + esc(c.name) + '</b>'
        + '<small>' + esc(sub) + '</small></span></td>'
        + '<td><span class="lsx-tier is-' + meta.tier.toLowerCase() + '">' + meta.tier + '</span> <small class="lsx-score">' + meta.score + '점</small></td>'
        + (state.sort === 'win' ? '<td class="lsx-win">' + (win == null ? '<span class="lsx-none">—</span>' : win.toFixed(2) + '%') + '</td>' : '')
        + '<td>' + (mp ? esc(mp.label) : '분류 없음') + '</td>'
        + '<td class="lsx-rate"><span class="lsx-rate-bar"><i style="width:' + Math.min(100, sortRate(c) * 10) + '%"></i></span>' + pct(sortRate(c)) + '</td>'
        + '<td class="lsx-rune-cell">' + (info ? '<img src="https://ddragon.leagueoflegends.com/cdn/img/' + esc(info.rune.icon) + '" alt="" width="24" height="24" loading="lazy">' : '') + esc(r.key) + '</td>'
        + '<td><button type="button" class="lsx-star' + (state.favs.indexOf(c.id) >= 0 ? ' is-on' : '') + '" data-lsx-star="' + esc(c.id) + '" aria-label="' + esc(c.name) + ' 즐겨찾기" aria-pressed="' + (state.favs.indexOf(c.id) >= 0) + '">★</button></td></tr>';
    });
    h += '</tbody></table></div>';
    if (!list.length) h += '<p class="lsx-empty">조건에 맞는 챔피언이 없어요.</p>';
    root.innerHTML = h;
    bind(root);
  }
  /* 딥링크: #tab-solo/pos=top/sort=win/champ=Warwick — 공유·북마크·새로고침 복원 */
  function syncHash() {
    var parts = ['#tab-solo'];
    if (state.pos !== 'all') parts.push('pos=' + state.pos);
    if (state.sort !== 'tier') parts.push('sort=' + state.sort);
    if (state.detailId) parts.push('champ=' + encodeURIComponent(state.detailId));
    try { history.replaceState(null, '', parts.join('/')); } catch (e) {}
  }
  function applyHash() {
    var raw = String(location.hash || '').replace(/^#/, '');
    if (raw.indexOf('tab-solo') !== 0) return false;
    raw.split('/').slice(1).forEach(function (seg) {
      var kv = seg.split('='), k = kv[0], v = kv.slice(1).join('=');
      try { v = decodeURIComponent(v); } catch (e) {}
      if (k === 'pos' && POS.some(function (p) { return p.key === v; })) state.pos = v;
      else if (k === 'sort' && SORTS.some(function (s) { return s[0] === v; })) state.sort = v;
      else if (k === 'champ' && state.champs.some(function (c) { return c.id === v; })) state.detailId = v;
    });
    if (state.detailId && state.pos !== 'all') {
      var dc = state.champs.filter(function (c) { return c.id === state.detailId; })[0];
      if (dc && !positionsOf(dc).some(function (p) { return p.key === state.pos; })
          && !(state.pos === 'top' && measuredById[dc.id])) {
        var mp = mainPos(dc);
        if (mp) state.pos = mp.key;
      }
    }
    return true;
  }
  function remember(id) {
    state.recent = [id].concat(state.recent.filter(function (x) { return x !== id; })).slice(0, 6);
    try { localStorage.setItem('nexa:lol-recent', JSON.stringify(state.recent)); } catch (e) {}
  }
  function openDetail(id) {
    var c = champById(id);
    if (!c) return;
    state.detailId = id; state.q = ''; state.favOnly = false;
    var poss = positionsOf(c);
    if (state.pos === 'all' || (!poss.some(function (x) { return x.key === state.pos; })
        && !(state.pos === 'top' && measuredById[id]))) {
      if (poss[0]) state.pos = poss[0].key;
    }
    remember(id); syncHash(); render();
    var root = document.getElementById('lsx-root');
    if (root) root.scrollIntoView({ block: 'start' });
  }
  /* ===== 162-B 듀오 시너지 탐색기 =====
     데이터: data/lol/duo-synergy.json (빌드가 dist/data/lol/ 로 복사하면 ../data/lol/ 에서 소비)
     또는 window.__NEXA_LOL_DUO__ 주입. 없거나 status=unverified 면 수치 없이
     'unverified · 확인 중' 빈 상태만 보여준다(승률·시너지 날조 금지). */
  var DUO_LANES = [
    { key: 'bottom', label: '바텀', sub: '원딜+서폿', pos: ['adc', 'support'] },
    { key: 'jungle-mid', label: '정글+미드', sub: '정글+미드', pos: ['jungle', 'mid'] },
    { key: 'top-jungle', label: '탑+정글', sub: '탑+정글', pos: ['top', 'jungle'] }
  ];
  var duo = { lane: 'bottom', q: '', pick: null, pickQ: '', open: null,
    status: 'idle', pairs: [], meta: {} };
  function duoLaneLabel(key) {
    var l = DUO_LANES.filter(function (x) { return x.key === key; })[0];
    return l ? l.label + ' (' + l.sub + ')' : key;
  }
  function duoNum(v) {
    if (v == null || v === '') return null;
    var n = parseFloat(String(v).replace(/[^0-9.\-]/g, ''));
    return isNaN(n) ? null : n;
  }
  function normalizeDuo(raw, champs) {
    var out = { status: 'unverified', patch: null, checkedAt: null, source: null, pairs: [] };
    if (!raw || typeof raw !== 'object') return out;
    var rows = Array.isArray(raw) ? raw
      : (raw.pairs || raw.duos || raw.synergies || raw.rows || raw.data || []);
    if (!Array.isArray(rows)) rows = [];
    out.patch = raw.patch || null;
    out.checkedAt = raw.checked_at || raw.checkedAt || raw.data_checked || raw.verified_at || null;
    out.source = typeof raw.source === 'string' ? raw.source
      : (raw.source && (raw.source.label || raw.source.url)) || raw.source_url || null;
    if (raw.status === 'unverified' || !rows.length) return out;
    var byKey = {};
    (champs || []).forEach(function (c) {
      byKey[String(c.id).toLowerCase()] = c;
      byKey[String(c.name).replace(/\s/g, '')] = c;
    });
    function resolve(v) {
      if (!v) return null;
      if (typeof v === 'object') v = v.id || v.name || v.champion || '';
      return byKey[String(v).toLowerCase()] || byKey[String(v).replace(/\s/g, '')] || null;
    }
    var LANE_ALIAS = { bottom: 'bottom', bot: 'bottom', '바텀': 'bottom', 'adc-support': 'bottom',
      'adc+support': 'bottom', '원딜+서폿': 'bottom', 'jungle-mid': 'jungle-mid',
      'jungle+mid': 'jungle-mid', '정글+미드': 'jungle-mid', 'mid-jungle': 'jungle-mid',
      'top-jungle': 'top-jungle', 'top+jungle': 'top-jungle', '탑+정글': 'top-jungle',
      'jungle-top': 'top-jungle' };
    rows.forEach(function (r) {
      if (!r || typeof r !== 'object' || r.status === 'unverified') return;
      var a = resolve(r.a || r.champA || r.first || r.champion1 || r.adc || r.aId || r.a_id || r.aName);
      var b = resolve(r.b || r.champB || r.second || r.champion2 || r.support || r.bId || r.b_id || r.bName);
      if (!a || !b || a.id === b.id) return;
      var lane = LANE_ALIAS[String(r.lane || r.group || r.category || r.combo || '').toLowerCase()]
        || LANE_ALIAS[String(r.lane || r.group || r.category || '')] || null;
      if (!lane) {
        var pa = positionsOf(a).map(function (p) { return p.key; });
        var pb = positionsOf(b).map(function (p) { return p.key; });
        DUO_LANES.forEach(function (l) {
          if (!lane && ((pa.indexOf(l.pos[0]) >= 0 && pb.indexOf(l.pos[1]) >= 0)
            || (pa.indexOf(l.pos[1]) >= 0 && pb.indexOf(l.pos[0]) >= 0))) lane = l.key;
        });
      }
      if (!lane) return;
      out.pairs.push({ lane: lane, aId: a.id, bId: b.id, aName: a.name, bName: b.name,
        win: duoNum(r.winRate != null ? r.winRate : (r.win_rate != null ? r.win_rate : r.win)),
        pick: duoNum(r.pickRate != null ? r.pickRate : (r.pick_rate != null ? r.pick_rate : r.pick)),
        games: duoNum(r.games != null ? r.games : (r.sample != null ? r.sample : r.n)),
        score: duoNum(r.synergy != null ? r.synergy : (r.score != null ? r.score : r.delta)),
        tier: r.tier || null, note: r.note || r.reason || r.tip || '' });
    });
    out.pairs.sort(function (x, y) {
      return (y.score == null ? -1e9 : y.score) - (x.score == null ? -1e9 : x.score)
        || (y.win == null ? -1 : y.win) - (x.win == null ? -1 : x.win)
        || (y.games || 0) - (x.games || 0);
    });
    if (out.pairs.length) out.status = 'ready';
    return out;
  }
  function duoPartners(pairs, lane, pickId, limit) {
    return (pairs || []).filter(function (p) {
      return (!lane || p.lane === lane) && (p.aId === pickId || p.bId === pickId);
    }).slice(0, limit || 5);
  }
  function duoTopFor(pairs, champId, limit) {
    return (pairs || []).filter(function (p) { return p.aId === champId || p.bId === champId; })
      .slice(0, limit || 3);
  }
  function duoMetricText(p) {
    var bits = [];
    if (p.score != null) bits.push('시너지 ' + p.score);
    if (p.win != null) bits.push('승률 ' + p.win + '%');
    if (p.pick != null) bits.push('픽률 ' + p.pick + '%');
    if (p.games != null) bits.push('표본 ' + p.games);
    if (p.tier) bits.push(p.tier + ' 티어');
    return bits.join(' · ');
  }
  function duoSummary3(p, meta, url) {
    var m = duoMetricText(p);
    return ['[NEXA 듀오 시너지] ' + p.aName + ' + ' + p.bName + ' · ' + duoLaneLabel(p.lane),
      m || '수치 확인 중 (unverified) — 확인되지 않은 승률·시너지는 표시하지 않습니다',
      url || (typeof location !== 'undefined' ? location.href : '')].join('\n');
  }
  function duoQueryHit(p, q) {
    var tokens = String(q || '').split(/[\s+·,\/]+/).filter(Boolean);
    if (!tokens.length) return true;
    var names = [p.aName, p.bName, p.aId, p.bId];
    return tokens.every(function (t) {
      var tt = t.toLowerCase();
      return names.some(function (n) {
        return String(n).toLowerCase().replace(/\s/g, '').indexOf(tt) >= 0
          || choseong(n).indexOf(tt) >= 0;
      });
    });
  }
  function loadDuo() {
    if (duo.status === 'loading' || duo.status === 'ready' || duo.status === 'unverified') return;
    duo.status = 'loading';
    function done(raw) {
      var n = normalizeDuo(raw, state.champs);
      duo.status = n.status; duo.pairs = n.pairs;
      duo.meta = { patch: n.patch, checkedAt: n.checkedAt, source: n.source };
      renderDuo();
      if (state.detailId) render();
    }
    if (window.__NEXA_LOL_DUO__) { done(window.__NEXA_LOL_DUO__); return; }
    if (typeof fetch !== 'function') { done(null); return; }
    fetch('../data/lol/duo-synergy.json', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(done).catch(function () { done(null); });
  }
  function syncDuoHash() {
    var parts = ['#tab-duo'];
    if (duo.lane !== 'bottom') parts.push('lane=' + duo.lane);
    if (duo.pick) parts.push('pick=' + encodeURIComponent(duo.pick));
    if (duo.q) parts.push('q=' + encodeURIComponent(duo.q));
    window.__NEXA_DUO_HASH__ = parts.join('/');
    try { history.replaceState(null, '', window.__NEXA_DUO_HASH__); } catch (e) {}
  }
  function applyDuoHash(raw) {
    if (String(raw || '').indexOf('tab-duo') !== 0) return false;
    String(raw).split('/').slice(1).forEach(function (seg) {
      var kv = seg.split('='), k = kv[0], v = kv.slice(1).join('=');
      try { v = decodeURIComponent(v); } catch (e) {}
      if (k === 'lane' && DUO_LANES.some(function (l) { return l.key === v; })) duo.lane = v;
      else if (k === 'pick' && champById(v)) duo.pick = v;
      else if (k === 'q') duo.q = v;
    });
    return true;
  }
  function duoChampCell(id, name) {
    return '<span class="lsx-duo-champ"><img src="' + champIcon(id) + '" alt="" width="30" height="30" loading="lazy"><b>' + esc(name) + '</b></span>';
  }
  function renderDuo() {
    var root = document.getElementById('lsx-duo-root');
    if (!root) return;
    var ready = duo.status === 'ready' && duo.pairs.length;
    var lanePairs = duo.pairs.filter(function (p) { return p.lane === duo.lane && duoQueryHit(p, duo.q); });
    var pickChamp = duo.pick ? champById(duo.pick) : null;
    var partners = pickChamp ? duoPartners(duo.pairs, duo.lane, duo.pick, 5) : [];
    var sug = duo.pickQ ? matchChamps(duo.pickQ) : [];
    var h = '<div class="lsx-head"><h2>듀오 시너지 탐색기</h2>'
      + (ready
        ? '<span class="lsx-badge lsx-badge-ready">데이터 확인됨'
          + (duo.meta.patch ? ' · 패치 ' + esc(duo.meta.patch) : '')
          + (duo.meta.checkedAt ? ' · ' + esc(duo.meta.checkedAt) + ' 확인' : '') + '</span>'
        : '<span class="lsx-badge lsx-badge-unverified">unverified · 확인 중</span>')
      + '</div>'
      + '<p class="lsx-note">바텀(원딜+서폿) · 정글+미드 · 탑+정글 조합 랭킹입니다. '
      + (ready ? '수치는 듀오 데이터 원본 값만 표시합니다.'
               : '듀오 시너지 데이터를 확인 중이라 승률·시너지 수치를 표시하지 않습니다. 데이터가 들어오면 이 화면에 바로 반영됩니다.')
      + ' 검색은 <kbd>/</kbd> 단축키로 바로 열 수 있어요.</p>'
      + '<div class="lsx-duo-subtabs" role="group" aria-label="듀오 조합 종류">'
      + DUO_LANES.map(function (l) {
          var n = duo.pairs.filter(function (p) { return p.lane === l.key; }).length;
          return '<button type="button" data-lsx-duo-lane="' + l.key + '" aria-pressed="' + (duo.lane === l.key) + '">'
            + l.label + '<small>' + l.sub + (ready ? ' · ' + n + '조합' : '') + '</small></button>';
        }).join('') + '</div>'
      + '<div class="lsx-tools"><label class="lsx-search lsx-duo-search"><span aria-hidden="true">⌕</span>'
      + '<input id="lsx-duo-q" type="search" placeholder="조합 검색 — 애쉬 룰루, ㅇㅅ ㄹㄹ" value="' + esc(duo.q)
      + '" aria-label="듀오 조합 검색 (초성 가능)" autocomplete="off"></label>'
      + '<span class="lsx-count" role="status" aria-live="polite">'
      + (ready ? lanePairs.length + '조합' : '확인 중') + '</span></div>'
      /* 내 챔프 피커 → 파트너 TOP5 */
      + '<section class="lsx-duo-picker" aria-label="내 챔피언 기준 파트너 찾기"><h3>내 챔피언으로 파트너 찾기</h3>'
      + '<div class="lsx-search-wrap"><label class="lsx-search"><span aria-hidden="true">⌕</span>'
      + '<input id="lsx-duo-pick-q" type="search" placeholder="내 챔피언 검색 (초성 가능)" value="' + esc(duo.pickQ)
      + '" aria-label="내 챔피언 검색" autocomplete="off"></label>'
      + (sug.length ? '<div class="lsx-suggest" role="listbox">' + sug.map(function (c) {
          return '<button type="button" role="option" data-lsx-duo-pick="' + esc(c.id) + '">'
            + '<img src="' + champIcon(c.id) + '" alt="" width="28" height="28" loading="lazy"><b>' + esc(c.name) + '</b>'
            + '<small>' + esc((mainPos(c) || {}).label || '') + '</small></button>';
        }).join('') + '</div>' : '') + '</div>';
    if (pickChamp) {
      h += '<p class="lsx-duo-picked">' + duoChampCell(pickChamp.id, pickChamp.name)
        + '<span>' + esc(duoLaneLabel(duo.lane)) + ' 파트너 TOP5</span>'
        + '<button type="button" class="lsx-chip is-sm" data-lsx-duo-clear>선택 지우기</button></p>';
      if (partners.length) {
        h += '<ol class="lsx-duo-top5">' + partners.map(function (p) {
          var otherId = p.aId === duo.pick ? p.bId : p.aId;
          var otherName = p.aId === duo.pick ? p.bName : p.aName;
          return '<li>' + duoChampCell(otherId, otherName)
            + (duoMetricText(p) ? '<small>' + esc(duoMetricText(p)) + '</small>' : '') + '</li>';
        }).join('') + '</ol>';
      } else {
        h += '<p class="lsx-empty lsx-duo-empty">확인 중 — ' + esc(pickChamp.name)
          + '의 ' + esc(duoLaneLabel(duo.lane)) + ' 파트너 데이터가 아직 없습니다. 수치를 지어내지 않고 비워 둡니다.</p>';
      }
    } else {
      h += '<p class="lsx-note">내 챔피언을 고르면 이 조합 종류에서 찰떡 파트너 TOP5를 보여줍니다.</p>';
    }
    h += '</section>';
    /* 고밀도 랭킹 테이블 + 행 아코디언 */
    if (lanePairs.length) {
      var has = function (k) { return lanePairs.some(function (p) { return p[k] != null; }); };
      h += '<div class="lsx-wrap"><table class="lsx-table lsx-duo-table"><thead><tr><th>#</th><th>조합</th>'
        + (has('score') ? '<th>시너지</th>' : '') + (has('win') ? '<th>승률</th>' : '')
        + (has('pick') ? '<th>픽률</th>' : '') + (has('games') ? '<th>표본</th>' : '')
        + '<th aria-label="자세히"></th></tr></thead><tbody>';
      lanePairs.forEach(function (p, i) {
        var open = duo.open === i;
        h += '<tr data-lsx-duo-row="' + i + '"><td>' + (i + 1) + '</td>'
          + '<td><span class="lsx-duo-pair">' + duoChampCell(p.aId, p.aName)
          + '<span class="lsx-duo-plus" aria-hidden="true">+</span>' + duoChampCell(p.bId, p.bName) + '</span></td>'
          + (has('score') ? '<td>' + (p.score == null ? '—' : p.score) + '</td>' : '')
          + (has('win') ? '<td>' + (p.win == null ? '—' : p.win + '%') + '</td>' : '')
          + (has('pick') ? '<td>' + (p.pick == null ? '—' : p.pick + '%') + '</td>' : '')
          + (has('games') ? '<td>' + (p.games == null ? '—' : p.games) + '</td>' : '')
          + '<td><button type="button" class="lsx-duo-expand" data-lsx-duo-expand="' + i
          + '" aria-expanded="' + open + '" aria-label="' + esc(p.aName + ' ' + p.bName) + ' 조합 자세히">'
          + (open ? '접기' : '자세히') + '</button></td></tr>';
        if (open) {
          h += '<tr class="lsx-duo-detail"><td colspan="7"><p>'
            + esc(p.note || '조합 설명은 확인 중입니다.')
            + (duoMetricText(p) ? ' <span class="lsx-note">' + esc(duoMetricText(p)) + '</span>' : '')
            + '</p><div class="lsx-duo-actions">'
            + '<button type="button" class="lsx-chip is-sm" data-lsx-duo-copy="' + i + '">3줄 요약 복사</button>'
            + '<button type="button" class="lsx-chip is-sm" data-lsx-duo-detail="' + esc(p.aId) + '">' + esc(p.aName) + ' 상세</button>'
            + '<button type="button" class="lsx-chip is-sm" data-lsx-duo-detail="' + esc(p.bId) + '">' + esc(p.bName) + ' 상세</button>'
            + '</div></td></tr>';
        }
      });
      h += '</tbody></table></div>';
    } else {
      h += '<p class="lsx-empty lsx-duo-empty">확인 중 — ' + esc(duoLaneLabel(duo.lane))
        + ' 조합 랭킹 데이터가 아직 없습니다. 확인되지 않은 순위를 만들지 않습니다.</p>';
    }
    root.innerHTML = h;
    bindDuo(root, lanePairs);
  }
  function bindDuo(root, lanePairs) {
    root.querySelectorAll('[data-lsx-duo-lane]').forEach(function (b) {
      b.addEventListener('click', function () {
        duo.lane = b.getAttribute('data-lsx-duo-lane'); duo.open = null;
        syncDuoHash(); renderDuo();
      });
    });
    var q = root.querySelector('#lsx-duo-q');
    if (q) q.addEventListener('input', function () {
      duo.q = q.value; duo.open = null;
      var pos = q.selectionStart; syncDuoHash(); renderDuo();
      var nq = document.getElementById('lsx-duo-q');
      if (nq) { nq.focus(); try { nq.setSelectionRange(pos, pos); } catch (e) {} }
    });
    var pq = root.querySelector('#lsx-duo-pick-q');
    if (pq) pq.addEventListener('input', function () {
      duo.pickQ = pq.value;
      var pos = pq.selectionStart; renderDuo();
      var nq = document.getElementById('lsx-duo-pick-q');
      if (nq) { nq.focus(); try { nq.setSelectionRange(pos, pos); } catch (e) {} }
    });
    root.querySelectorAll('[data-lsx-duo-pick]').forEach(function (b) {
      b.addEventListener('click', function () {
        duo.pick = b.getAttribute('data-lsx-duo-pick'); duo.pickQ = '';
        syncDuoHash(); renderDuo();
      });
    });
    var clear = root.querySelector('[data-lsx-duo-clear]');
    if (clear) clear.addEventListener('click', function () {
      duo.pick = null; syncDuoHash(); renderDuo();
    });
    root.querySelectorAll('[data-lsx-duo-expand]').forEach(function (b) {
      b.addEventListener('click', function () {
        var i = parseInt(b.getAttribute('data-lsx-duo-expand'), 10);
        duo.open = duo.open === i ? null : i;
        renderDuo();
        var nb = document.querySelector('[data-lsx-duo-expand="' + i + '"]');
        if (nb) nb.focus();
      });
    });
    root.querySelectorAll('[data-lsx-duo-copy]').forEach(function (b) {
      b.addEventListener('click', function () {
        var p = lanePairs[parseInt(b.getAttribute('data-lsx-duo-copy'), 10)];
        if (!p) return;
        var text = duoSummary3(p, duo.meta, location.href.split('#')[0] + (window.__NEXA_DUO_HASH__ || '#tab-duo'));
        if (window.NEXA161B && window.NEXA161B.copy3) window.NEXA161B.copy3(text, '듀오 3줄 요약을 복사했어요');
        else if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text);
      });
    });
    root.querySelectorAll('[data-lsx-duo-detail]').forEach(function (b) {
      b.addEventListener('click', function () {
        if (window.setTab) window.setTab('solo');
        openDetail(b.getAttribute('data-lsx-duo-detail'));
      });
    });
  }
  function duoDetailHtml(c) {
    if (duo.status === 'idle') loadDuo();
    var top = duoTopFor(duo.pairs, c.id, 3);
    var h = '<h3>찰떡 듀오 TOP3</h3>';
    if (top.length) {
      h += '<div class="lsx-foes">' + top.map(function (p) {
        var otherId = p.aId === c.id ? p.bId : p.aId;
        var otherName = p.aId === c.id ? p.bName : p.aName;
        return '<button type="button" class="lsx-foe" data-lsx-duo-go="' + esc(p.lane) + ':' + esc(c.id) + '">'
          + '<img src="' + champIcon(otherId) + '" alt="" width="30" height="30" loading="lazy"><b>' + esc(otherName) + '</b>'
          + '<small>' + esc(duoLaneLabel(p.lane)) + (duoMetricText(p) ? ' · ' + esc(duoMetricText(p)) : '') + '</small></button>';
      }).join('') + '</div>';
    } else {
      h += '<p class="lsx-note"><span class="lsx-badge lsx-badge-unverified">unverified · 확인 중</span> '
        + esc(c.name) + ' 듀오 시너지 데이터가 아직 없어 파트너를 표시하지 않습니다.</p>';
    }
    return h;
  }
  if (typeof window !== 'undefined') {
    window.NEXA162B = { normalizeDuo: normalizeDuo, duoSummary3: duoSummary3,
      duoPartners: duoPartners, duoTopFor: duoTopFor, duoQueryHit: duoQueryHit, DUO_LANES: DUO_LANES };
  }
  function bind(root) {
    root.querySelectorAll('[data-lsx-pos]').forEach(function (b) {
      b.addEventListener('click', function () { state.pos = b.getAttribute('data-lsx-pos'); state.detailId = null; syncHash(); render(); });
    });
    root.querySelectorAll('[data-lsx-filter]').forEach(function (b) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-lsx-filter'), v = b.getAttribute('data-lsx-value');
        state[k] = k === 'minRate' ? parseFloat(v) : v;
        state.detailId = null; render();
      });
    });
    var reset = root.querySelector('[data-lsx-reset]');
    if (reset) reset.addEventListener('click', function () {
      state.role = state.range = state.resource = state.diff = state.badge = 'all';
      state.minRate = 0; state.q = ''; state.detailId = null; render();
    });
    root.querySelectorAll('[data-lsx-sort]').forEach(function (b) {
      b.addEventListener('click', function () { state.sort = b.getAttribute('data-lsx-sort'); syncHash(); render(); });
    });
    var q = root.querySelector('#lsx-q');
    if (q) {
      q.addEventListener('input', function () {
        state.q = q.value; var pos = q.selectionStart; render();
        var nq = document.getElementById('lsx-q'); if (nq) { nq.focus(); try { nq.setSelectionRange(pos, pos); } catch (e) {} }
      });
      q.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter') return;
        var hit = matchChamps(q.value)[0];
        if (hit) { e.preventDefault(); openDetail(hit.id); }
      });
    }
    root.querySelectorAll('[data-lsx-suggest]').forEach(function (b) {
      b.addEventListener('click', function () { openDetail(b.getAttribute('data-lsx-suggest')); });
    });
    var back = root.querySelector('[data-lsx-back]');
    if (back) back.addEventListener('click', function () { state.detailId = null; syncHash(); render(); });
    root.querySelectorAll('[data-lsx-detail-pos]').forEach(function (b) {
      b.addEventListener('click', function () { state.pos = b.getAttribute('data-lsx-detail-pos'); syncHash(); render(); });
    });
    root.querySelectorAll('[data-lsx-dist]').forEach(function (b) {
      b.addEventListener('click', function () {
        var v = 'tier-' + b.getAttribute('data-lsx-dist');
        state.badge = state.badge === v ? 'all' : v;
        state.detailId = null; render();
      });
    });
    var shareBtn = root.querySelector('[data-lsx-share]');
    if (shareBtn) shareBtn.addEventListener('click', function () {
      syncHash();
      var url = location.href;
      function done() { shareBtn.textContent = '복사됨'; setTimeout(function () { shareBtn.textContent = '링크 복사'; }, 1600); }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, done);
      else done();
    });
    var favBtn = root.querySelector('[data-lsx-favonly]');
    if (favBtn) favBtn.addEventListener('click', function () { state.favOnly = !state.favOnly; state.detailId = null; render(); });
    root.querySelectorAll('[data-lsx-star]').forEach(function (b) {
      b.addEventListener('click', function (e) {
        e.stopPropagation();
        var id = b.getAttribute('data-lsx-star'), i = state.favs.indexOf(id);
        if (i >= 0) state.favs.splice(i, 1); else state.favs.push(id);
        try { localStorage.setItem('nexa:lol-favs', JSON.stringify(state.favs)); } catch (err) {}
        render();
      });
    });
    root.querySelectorAll('[data-lsx-foe]').forEach(function (b) {
      b.addEventListener('click', function (e) { e.stopPropagation(); openDetail(b.getAttribute('data-lsx-foe')); });
    });
    root.querySelectorAll('[data-lsx-duo-go]').forEach(function (b) {
      b.addEventListener('click', function () {
        var parts = b.getAttribute('data-lsx-duo-go').split(':');
        duo.lane = parts[0]; duo.pick = parts[1]; duo.open = null;
        syncDuoHash();
        if (window.setTab) window.setTab('duo');
        renderDuo();
        var dv = document.getElementById('view-duo');
        if (dv) dv.scrollIntoView({ block: 'start' });
      });
    });
    var copy3Btn = root.querySelector('[data-lsx-copy3]');
    if (copy3Btn) copy3Btn.addEventListener('click', function () {
      var c = champById(state.detailId);
      if (!c) return;
      var meta = metaOf(c), mp = mainPos(c);
      var text = ['[NEXA 솔로 랭크] ' + c.name + ' · ' + meta.tier + ' 티어',
        (mp ? mp.label + ' 플레이 비율 ' + pct(mp.rate) : '포지션 분류 없음')
          + ' · 추천 핵심 룬 ' + runeOf(c).key + ' (편집 추천)',
        location.href].join('\n');
      if (window.NEXA161B && window.NEXA161B.copy3) window.NEXA161B.copy3(text, '3줄 요약을 복사했어요');
      else if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text);
    });
    root.querySelectorAll('[data-lsx-row]').forEach(function (row) {
      function open() { openDetail(row.getAttribute('data-lsx-row')); }
      row.addEventListener('click', open);
      row.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
    });
  }
  function applyLive(ver, champs, runes) {
    var rateById = {};
    state.champs.forEach(function (c) { rateById[c.id] = c.playRate; });
    state.ver = ver;
    var prevById = {};
    state.champs.forEach(function (c) { prevById[c.id] = c; });
    state.champs = champs.map(function (c) {
      var prev = prevById[c.id] || {};
      c.playRate = rateById[c.id] || null;
      if (!c.info) c.info = prev.info || {};
      if (!c.stats) c.stats = prev.stats || {};
      if (!c.partype) c.partype = prev.partype || '';
      return c;
    });
    state.runes = runes;
    state.live = true;
    render();
  }
  function load() {
    render(); /* 내장 데이터로 즉시 표시 — 빈 표·0명을 보여주지 않는다 */
    try {
      var cached = JSON.parse(localStorage.getItem(CACHE_KEY) || 'null');
      if (cached && Date.now() - cached.at < CACHE_MS) { applyLive(cached.data.ver, cached.data.champs, cached.data.runes); return; }
    } catch (e) {}
    fetch('https://ddragon.leagueoflegends.com/api/versions.json').then(function (r) { return r.json(); }).then(function (versions) {
      var ver = versions[0];
      return Promise.all([
        fetch('https://ddragon.leagueoflegends.com/cdn/' + ver + '/data/ko_KR/champion.json').then(function (r) { return r.json(); }),
        fetch('https://ddragon.leagueoflegends.com/cdn/' + ver + '/data/ko_KR/runesReforged.json').then(function (r) { return r.json(); }).catch(function () { return null; })
      ]).then(function (res) {
        var champs = Object.keys(res[0].data).map(function (k) {
          var c = res[0].data[k];
          return { id: c.id, numId: c.key, name: c.name, title: c.title, tags: c.tags || [], info: c.info || {}, partype: c.partype || '', stats: c.stats || {} };
        });
        try { localStorage.setItem(CACHE_KEY, JSON.stringify({ at: Date.now(), data: { ver: ver, champs: champs, runes: res[1] } })); } catch (e) {}
        applyLive(ver, champs, res[1]);
      });
    }).catch(function () { /* 내장 데이터 유지 */ });
  }
  function init() {
    var view = document.getElementById('view-solo');
    if (!view || document.getElementById('lsx-root')) return;
    view.innerHTML = '<div class="card lsx-card"><div id="lsx-root"></div></div>';
    applyHash();
    var rawHash = String(location.hash || '').replace(/^#/, '');
    if (applyDuoHash(rawHash)) { syncDuoHash(); loadDuo(); }
    renderDuo();
    window.addEventListener('hashchange', function () {
      var h = String(location.hash || '').replace(/^#/, '');
      if (applyDuoHash(h)) { loadDuo(); renderDuo(); return; }
      if (applyHash()) render();
    });
    /* 162-B: '/' 단축키 — 입력 중이 아닐 때 현재 모드 검색으로 포커스 */
    document.addEventListener('keydown', function (e) {
      if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey) return;
      var t = e.target;
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return;
      var duoView = document.getElementById('view-duo');
      var soloView = document.getElementById('view-solo');
      var target = (duoView && !duoView.hidden) ? document.getElementById('lsx-duo-q')
        : (soloView && !soloView.hidden) ? document.getElementById('lsx-q')
        : document.getElementById('champ-q');
      if (target) { e.preventDefault(); target.focus(); if (target.select) target.select(); }
    });
    /* 듀오 탭을 처음 열 때 데이터 로드(404면 unverified 빈 상태) */
    var duoTab = document.getElementById('tab-duo');
    if (duoTab) duoTab.addEventListener('click', loadDuo);
    document.querySelectorAll('[data-lsx-mode="duo"]').forEach(function (b) {
      b.addEventListener('click', loadDuo);
    });
    load();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
