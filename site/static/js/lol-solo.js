/* NEXA 솔로 랭크 전면 개편.
   구조 참고: 대형 통계 플랫폼의 포지션 탭 + 고밀도 표 + 행 클릭 상세(룬 페이지) 흐름.
   데이터 원칙(날조 금지):
   - 전체 챔피언·이름·역할·아이콘·룬 설명: Riot Data Dragon 최신 버전 런타임 조회(자동 갱신).
   - 포지션별 플레이 비율: 공개 포지션 비율 데이터(championrates) 런타임 조회, 패치 표기.
   - 승률·픽률·밴률·표본: 실측 집계가 있는 챔피언(탑 TOP10)만 표시, 나머지는 칸을 비운다.
   - 티어·추천 룬·카운터·팁: NEXA 편집 추천으로 명시. 실경기 통계로 표기하지 않는다. */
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
  var ROLE_KO = { Marksman: '원딜', Mage: '메이지', Tank: '탱커', Fighter: '전사', Support: '서포터', Assassin: '암살자' };
  /* 편집 추천 룬 아키타입(역할 기준). 상세 데이터가 있는 챔피언은 그 값을 우선한다. */
  var ARCH = {
    Marksman: { key: '치명적 속도', pri: '정밀', sec: '영감', note: '평타 지속 딜 기준 편집 추천입니다. 포킹형이면 유성·정복자로 바꾸세요.' },
    Mage: { key: '신비로운 유성', pri: '마법', sec: '영감', note: '스킬 포킹 기준 편집 추천입니다. 폭딜형이면 감전을 보세요.' },
    Assassin: { key: '감전', pri: '지배', sec: '마법', note: '짧은 교환 폭딜 기준 편집 추천입니다.' },
    Tank: { key: '착취의 손아귀', pri: '결의', sec: '영감', note: '라인 유지·탱킹 기준 편집 추천입니다. 진입형이면 여진을 보세요.' },
    Fighter: { key: '정복자', pri: '정밀', sec: '결의', note: '긴 교전 지속 딜 기준 편집 추천입니다.' },
    Support: { key: '콩콩이 소환', pri: '마법', sec: '영감', note: '견제·보호 기준 편집 추천입니다. 진입형 탱커면 여진을 보세요.' }
  };
  var CACHE_KEY = 'nexa:lol-solo:v1';
  var CACHE_MS = 6 * 60 * 60 * 1000;
  var state = { pos: 'top', q: '', sort: 'rec', ver: null, champs: [], rates: null, ratesPatch: null, runes: null, fetchedAt: null, detailId: null, live: false };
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
  function pct(v) { return v == null || isNaN(v) ? '—' : (Math.round(v * 10) / 10).toFixed(1) + '%'; }
  function champIcon(id) { return 'https://ddragon.leagueoflegends.com/cdn/' + (state.ver || embedded.version) + '/img/champion/' + id + '.png'; }
  function rateOf(c, posKey) {
    if (!state.rates || !c.numId) return null;
    var p = POS.filter(function (x) { return x.key === posKey; })[0];
    if (!p || !p.rate) return null;
    var r = state.rates[String(c.numId)];
    return r && r[p.rate] ? r[p.rate].playRate : null;
  }
  function positionsOf(c) {
    var out = [];
    POS.slice(1).forEach(function (p) { var v = rateOf(c, p.key); if (v != null && v >= 1) out.push({ key: p.key, label: p.label, rate: v }); });
    out.sort(function (a, b) { return b.rate - a.rate; });
    if (!out.length && editById[c.id]) {
      var ep = POS.filter(function (x) { return x.key === editById[c.id].pos; })[0];
      if (ep) out.push({ key: ep.key, label: ep.label, rate: null });
    }
    return out;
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
  function tierOf(c) {
    if (measuredById[c.id] && state.pos === 'top') return { label: '실측 ' + measuredById[c.id].rank + '위', cls: 'is-measured' };
    if (editById[c.id]) return { label: editById[c.id].tier, cls: 'is-edit' };
    var d = detailById[c.id];
    if (d && d.tier) return { label: d.tier, cls: 'is-edit' };
    return null;
  }
  function rows() {
    var list = state.champs.filter(function (c) {
      if (state.pos !== 'all') {
        var ps = positionsOf(c);
        if (!ps.some(function (p) { return p.key === state.pos; })) return false;
      }
      if (state.q) {
        var q = state.q.toLowerCase();
        var hay = (c.name + ' ' + c.id + ' ' + (c.title || '')).toLowerCase();
        if (hay.indexOf(q) < 0) return false;
      }
      return true;
    });
    function num(v) { return v == null ? -1 : v; }
    list.sort(function (a, b) {
      var ma = measuredById[a.id], mb = measuredById[b.id];
      if (state.sort === 'name') return a.name.localeCompare(b.name, 'ko');
      if (state.sort === 'win') return num(mb && parseFloat(mb.win)) - num(ma && parseFloat(ma.win));
      if (state.sort === 'pick') return num(mb && parseFloat(mb.pick)) - num(ma && parseFloat(ma.pick));
      if (state.sort === 'ban') return num(mb && parseFloat(mb.ban)) - num(ma && parseFloat(ma.ban));
      /* 추천순: 실측 종합 점수 > 편집 티어 > 포지션 픽 비율 */
      var sa = (ma && state.pos === 'top' ? 1000 + ma.ps : 0) + (editById[a.id] ? 100 : 0) + num(rateOf(a, state.pos === 'all' ? (positionsOf(a)[0] || {}).key : state.pos));
      var sb = (mb && state.pos === 'top' ? 1000 + mb.ps : 0) + (editById[b.id] ? 100 : 0) + num(rateOf(b, state.pos === 'all' ? (positionsOf(b)[0] || {}).key : state.pos));
      return sb - sa;
    });
    return list;
  }
  function detailHtml(c) {
    var r = runeOf(c), info = runeInfo(r.key), d = detailById[c.id], m = measuredById[c.id];
    var ps = positionsOf(c);
    var h = '<div class="lsx-detail-head"><img src="' + champIcon(c.id) + '" alt="" width="48" height="48" loading="lazy">'
      + '<div><strong>' + esc(c.name) + '</strong> <span>' + esc(c.title || '') + '</span>'
      + '<div class="lsx-detail-sub">' + esc((c.tags || []).map(function (t) { return ROLE_KO[t] || t; }).join(' · ')) + '</div></div>'
      + '<button type="button" class="lsx-close" data-lsx-close aria-label="상세 닫기">✕</button></div>';
    if (m) h += '<div class="lsx-stats"><span>실측 종합 <b>' + m.ps + '</b></span><span>승률 <b>' + esc(m.win) + '</b></span><span>픽률 <b>' + esc(m.pick) + '</b></span><span>밴률 <b>' + esc(m.ban) + '</b></span><span>표본 <b>' + esc(m.n) + '</b></span></div>';
    if (ps.length) {
      h += '<h4>포지션 픽 비율</h4><div class="lsx-bars">' + POS.slice(1).map(function (p) {
        var v = rateOf(c, p.key);
        return '<div class="lsx-bar"><span>' + p.label + '</span><i><b style="width:' + Math.min(100, (v || 0) * 10) + '%"></b></i><em>' + pct(v) + '</em></div>';
      }).join('') + '</div>';
    }
    h += '<h4>추천 룬 ' + (r.detailed ? '<span class="lsx-badge">챔피언별 편집 추천</span>' : '<span class="lsx-badge">역할군 편집 추천</span>') + '</h4>';
    h += '<div class="lsx-rune"><div class="lsx-rune-main">'
      + (info ? '<img src="https://ddragon.leagueoflegends.com/cdn/img/' + esc(info.rune.icon) + '" alt="" width="44" height="44" loading="lazy">' : '')
      + '<div><strong>' + esc(r.key) + '</strong><div>' + esc(r.pri) + ' 주 룬 · ' + esc(r.sec) + ' 보조</div></div></div>'
      + (info ? '<p class="lsx-rune-desc">' + esc(String(info.rune.longDesc || info.rune.shortDesc || '').replace(/<[^>]+>/g, ' ')) + '</p>' : '')
      + (r.note ? '<p>' + esc(r.note) + '</p>' : '');
    if (info) {
      h += '<div class="lsx-rune-alt"><span>같은 ' + esc(info.path.name) + ' 핵심 룬</span>' + info.siblings.map(function (s) {
        return '<span class="lsx-rune-chip' + (s.name === r.key ? ' is-on' : '') + '"><img src="https://ddragon.leagueoflegends.com/cdn/img/' + esc(s.icon) + '" alt="" width="22" height="22" loading="lazy">' + esc(s.name) + '</span>';
      }).join('') + '</div>';
    }
    h += '</div>';
    var counter = (editById[c.id] && editById[c.id].counter) || (TOP_META[c.id] && TOP_META[c.id].counter);
    var tip = (editById[c.id] && editById[c.id].tip) || (TOP_META[c.id] && TOP_META[c.id].tip);
    if (counter) h += '<p><b>주의할 상대</b> ' + esc(counter) + '</p>';
    if (tip) h += '<p><b>운영 팁</b> ' + esc(tip) + '</p>';
    if (d && d.skillOrder) h += '<p><b>스킬 순서</b> ' + esc(d.skillOrder.order.join(' → ')) + ' <span>' + esc(d.skillOrder.note || '') + '</span></p>';
    return h;
  }
  function render() {
    var root = document.getElementById('lsx-root');
    if (!root) return;
    var list = rows();
    var counts = {};
    POS.forEach(function (p) {
      counts[p.key] = p.key === 'all' ? state.champs.length
        : state.champs.filter(function (c) { return positionsOf(c).some(function (x) { return x.key === p.key; }); }).length;
    });
    var patchLabel = state.ver ? '패치 ' + state.ver.split('.').slice(0, 2).join('.') : '';
    var h = '<div class="lsx-head"><h2>협곡 솔로 랭크</h2>'
      + '<span class="lsx-patch">' + esc(patchLabel) + (state.live ? ' · 최신 데이터 자동 갱신' : ' · 내장 데이터') + '</span>'
      + (state.fetchedAt ? '<span class="lsx-updated">갱신 ' + esc(state.fetchedAt) + '</span>' : '')
      + '</div>'
      + '<p class="lsx-note">전체 챔피언 ' + state.champs.length + '명 · 포지션 비율은 공개 포지션 픽 비율 데이터' + (state.ratesPatch ? ' (' + esc(state.ratesPatch) + ')' : '')
      + ', 승률·픽률·밴률은 실측 집계가 있는 챔피언만 표시합니다. 추천 등급·룬은 NEXA 편집 추천이며, 증바람 정보는 증바람 탭에서만 보여줍니다. '
      + '<a href="https://lol.ps/statistics" target="_blank" rel="noopener">출처 ↗</a></p>'
      + '<div class="lsx-pos" role="group" aria-label="포지션">' + POS.map(function (p) {
        return '<button type="button" class="lsx-chip" data-lsx-pos="' + p.key + '" aria-pressed="' + (state.pos === p.key) + '">' + p.label + '<small>' + counts[p.key] + '</small></button>';
      }).join('') + '</div>'
      + '<div class="lsx-tools"><label class="lsx-search"><span aria-hidden="true">⌕</span>'
      + '<input id="lsx-q" type="search" placeholder="챔피언 검색 (이름 · 영문)" value="' + esc(state.q) + '" aria-label="챔피언 검색" autocomplete="off"></label>'
      + '<div class="lsx-sorts" role="group" aria-label="정렬">' + [['rec', '추천순'], ['win', '승률순'], ['pick', '픽률순'], ['ban', '밴률순'], ['name', '이름순']].map(function (s) {
        return '<button type="button" class="lsx-chip is-sm" data-lsx-sort="' + s[0] + '" aria-pressed="' + (state.sort === s[0]) + '">' + s[1] + '</button>';
      }).join('') + '</div><span class="lsx-count" role="status">' + list.length + '명</span></div>'
      + '<div class="lsx-wrap"><table class="lsx-table"><thead><tr><th>#</th><th>챔피언</th><th>추천 등급</th><th>승률</th><th>픽률</th><th>밴률</th><th>포지션 비율</th><th>추천 핵심 룬</th></tr></thead><tbody>';
    list.forEach(function (c, i) {
      var m = measuredById[c.id], t = tierOf(c), r = runeOf(c), info = runeInfo(r.key);
      var posRate = state.pos === 'all' ? (positionsOf(c)[0] || {}).rate : rateOf(c, state.pos);
      h += '<tr data-lsx-row="' + esc(c.id) + '" tabindex="0" aria-label="' + esc(c.name) + ' 상세">'
        + '<td>' + (i + 1) + '</td>'
        + '<td class="lsx-champ"><img src="' + champIcon(c.id) + '" alt="" width="34" height="34" loading="lazy"><span><b>' + esc(c.name) + '</b><small>' + esc((c.tags || []).map(function (x) { return ROLE_KO[x] || x; }).join(' · ')) + '</small></span></td>'
        + '<td>' + (t ? '<span class="lsx-tier ' + t.cls + '">' + esc(t.label) + '</span>' : '—') + '</td>'
        + '<td>' + (m ? esc(m.win) : '—') + '</td><td>' + (m ? esc(m.pick) : '—') + '</td><td>' + (m ? esc(m.ban) : '—') + '</td>'
        + '<td>' + pct(posRate) + '</td>'
        + '<td class="lsx-rune-cell">' + (info ? '<img src="https://ddragon.leagueoflegends.com/cdn/img/' + esc(info.rune.icon) + '" alt="" width="24" height="24" loading="lazy">' : '') + esc(r.key) + '</td></tr>';
      if (state.detailId === c.id) h += '<tr class="lsx-detail-row"><td colspan="8">' + detailHtml(c) + '</td></tr>';
    });
    h += '</tbody></table></div>';
    if (!list.length) h += '<p class="lsx-empty">조건에 맞는 챔피언이 없어요.</p>';
    root.innerHTML = h;
    bind(root);
  }
  function bind(root) {
    root.querySelectorAll('[data-lsx-pos]').forEach(function (b) {
      b.addEventListener('click', function () { state.pos = b.getAttribute('data-lsx-pos'); state.detailId = null; render(); });
    });
    root.querySelectorAll('[data-lsx-sort]').forEach(function (b) {
      b.addEventListener('click', function () { state.sort = b.getAttribute('data-lsx-sort'); render(); });
    });
    var q = root.querySelector('#lsx-q');
    if (q) q.addEventListener('input', function () {
      state.q = q.value; var pos = q.selectionStart; render();
      var nq = document.getElementById('lsx-q'); if (nq) { nq.focus(); try { nq.setSelectionRange(pos, pos); } catch (e) {} }
    });
    root.querySelectorAll('[data-lsx-row]').forEach(function (row) {
      function open() { var id = row.getAttribute('data-lsx-row'); state.detailId = state.detailId === id ? null : id; render(); }
      row.addEventListener('click', open);
      row.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
    });
    var close = root.querySelector('[data-lsx-close]');
    if (close) close.addEventListener('click', function (e) { e.stopPropagation(); state.detailId = null; render(); });
  }
  function applyData(d, live) {
    state.ver = d.ver; state.champs = d.champs; state.rates = d.rates; state.ratesPatch = d.ratesPatch;
    state.runes = d.runes; state.fetchedAt = d.fetchedAt; state.live = !!live;
    render();
  }
  function fallback() {
    var champs = (embedded.champs || []).map(function (c) { return { id: c.id, name: c.name, title: c.title, tags: [], numId: null }; });
    (embedded.solo || []).forEach(function (s) {
      if (!champs.some(function (c) { return c.id === s.id; })) champs.push({ id: s.id, name: s.name, title: '', tags: [], numId: null });
    });
    applyData({ ver: embedded.version, champs: champs, rates: null, ratesPatch: null, runes: null, fetchedAt: null }, false);
  }
  function load() {
    try {
      var cached = JSON.parse(localStorage.getItem(CACHE_KEY) || 'null');
      if (cached && Date.now() - cached.at < CACHE_MS) { applyData(cached.data, true); return; }
    } catch (e) {}
    fetch('https://ddragon.leagueoflegends.com/api/versions.json').then(function (r) { return r.json(); }).then(function (versions) {
      var ver = versions[0];
      return Promise.all([
        fetch('https://ddragon.leagueoflegends.com/cdn/' + ver + '/data/ko_KR/champion.json').then(function (r) { return r.json(); }),
        fetch('https://ddragon.leagueoflegends.com/cdn/' + ver + '/data/ko_KR/runesReforged.json').then(function (r) { return r.json(); }).catch(function () { return null; }),
        fetch('https://cdn.merakianalytics.com/riot/lol/resources/latest/en-US/championrates.json').then(function (r) { return r.json(); }).catch(function () { return null; })
      ]).then(function (res) {
        var champs = Object.keys(res[0].data).map(function (k) {
          var c = res[0].data[k];
          return { id: c.id, numId: c.key, name: c.name, title: c.title, tags: c.tags || [] };
        }).sort(function (a, b) { return a.name.localeCompare(b.name, 'ko'); });
        var data = {
          ver: ver, champs: champs, runes: res[1],
          rates: res[2] ? res[2].data : null, ratesPatch: res[2] ? res[2].patch : null,
          fetchedAt: new Date().toISOString().slice(0, 10)
        };
        try { localStorage.setItem(CACHE_KEY, JSON.stringify({ at: Date.now(), data: data })); } catch (e) {}
        applyData(data, true);
      });
    }).catch(function () { fallback(); });
  }
  function init() {
    var view = document.getElementById('view-solo');
    if (!view || document.getElementById('lsx-root')) return;
    view.innerHTML = '<div class="card lsx-card"><div id="lsx-root"><p class="lsx-empty">최신 챔피언 데이터를 불러오는 중…</p></div></div>';
    load();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
