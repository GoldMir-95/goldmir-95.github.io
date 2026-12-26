/* NEXA 협곡 솔로 랭크.
   데이터 원칙(날조 금지):
   - 전체 챔피언·이름·역할·아이콘·룬 설명: Riot Data Dragon 최신 버전 런타임 조회(자동 갱신).
   - 포지션별 플레이 비율: 공개 비율 데이터 내장본(lol-solo-data.js, sync_lol_meta.py 생성).
     원본 소스는 CORS 헤더가 없어 브라우저 직접 조회가 막히므로 내장본이 기준이며,
     패치·확인일을 화면에 표기한다. 런타임 조회가 성공하면 그 값으로 교체한다.
   - 승률·픽률·밴률: 실측 집계가 있는 탑 TOP10만 상세에 표시. 표에는 빈칸 열을 만들지 않는다.
   - 추천 등급·룬·카운터·팁: NEXA 편집 추천으로 명시. 실경기 통계로 표기하지 않는다. */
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
    pos: 'all', q: '', sort: 'rate', role: 'all', range: 'all', resource: 'all',
    diff: 'all', badge: 'all', minRate: 0, dir: -1, compare: [], ver: embeddedData.version || null,
    champs: (embeddedData.champions || []).slice(),
    ratesPatch: embeddedData.ratesPatch || null, checkedAt: embeddedData.checkedAt || null,
    runes: null, detailId: null, live: false
  };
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
    ['rate', '플레이 비율순'], ['name', '이름순'], ['attack', '공격순'], ['defense', '방어순'],
    ['magic', '마법순'], ['difficulty', '난이도순'], ['hp', '체력순'], ['ad', '공격력순'],
    ['range', '사거리순'], ['speed', '이동속도순'], ['armor', '방어력순']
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
      if (state.badge.indexOf('tier-') === 0 && !(editById[c.id] && editById[c.id].tier === state.badge.slice(5))) return false;
      if (state.minRate > 0 && sortRate(c) < state.minRate) return false;
      if (state.q) {
        var q = state.q.toLowerCase();
        if ((c.name + ' ' + c.id + ' ' + (c.title || '')).toLowerCase().indexOf(q) < 0) return false;
      }
      return true;
    });
    list.sort(function (a, b) {
      if (state.sort === 'name') return a.name.localeCompare(b.name, 'ko');
      return (sortVal(b) - sortVal(a)) * -state.dir || sortRate(b) - sortRate(a) || a.name.localeCompare(b.name, 'ko');
    });
    return list;
  }
  function detailHtml(c) {
    var r = runeOf(c), info = runeInfo(r.key), d = detailById[c.id], m = measuredById[c.id];
    var h = '<div class="lsx-detail-head"><img src="' + champIcon(c.id) + '" alt="" width="48" height="48" loading="lazy">'
      + '<div><strong>' + esc(c.name) + '</strong> <span>' + esc(c.title || '') + '</span>'
      + '<div class="lsx-detail-sub">' + esc((c.tags || []).map(function (t) { return ROLE_KO[t] || t; }).join(' · ')) + '</div></div>'
      + '<button type="button" class="lsx-close" data-lsx-close aria-label="상세 닫기">✕</button></div>';
    if (m) h += '<div class="lsx-stats"><span>탑 실측 종합 <b>' + m.ps + '</b></span><span>승률 <b>' + esc(m.win) + '</b></span><span>픽률 <b>' + esc(m.pick) + '</b></span><span>밴률 <b>' + esc(m.ban) + '</b></span><span>표본 <b>' + esc(m.n) + '</b></span></div>';
    h += '<h4>포지션 플레이 비율' + (state.ratesPatch ? ' <span class="lsx-badge">' + esc(state.ratesPatch) + ' 패치</span>' : '') + '</h4><div class="lsx-bars">'
      + POS.slice(1).map(function (p) {
        var v = rateOf(c, p.key) || 0;
        return '<div class="lsx-bar"><span>' + p.label + '</span><i><b style="width:' + Math.min(100, v * 10) + '%"></b></i><em>' + pct(v) + '</em></div>';
      }).join('') + '</div>';
    if (c.info || c.stats) {
      var lv18 = function (base, per) { return base == null ? '—' : Math.round(base + (per || 0) * 17); };
      var as18 = statOf(c, 'attackspeed') == null ? '—'
        : (statOf(c, 'attackspeed') * (1 + (statOf(c, 'attackspeedperlevel') || 0) * 17 / 100)).toFixed(2);
      h += '<h4>공식 기본 지표 <span class="lsx-badge">Data Dragon</span></h4>'
        + '<div class="lsx-bars">'
        + [['공격', infoOf(c, 'attack')], ['방어', infoOf(c, 'defense')], ['마법', infoOf(c, 'magic')], ['난이도', infoOf(c, 'difficulty')]]
          .map(function (x) { return '<div class="lsx-bar"><span>' + x[0] + '</span><i><b style="width:' + ((x[1] || 0) * 10) + '%"></b></i><em>' + (x[1] == null ? '—' : x[1] + '/10') + '</em></div>'; }).join('')
        + '</div><div class="lsx-stats">'
        + '<span>자원 <b>' + esc((c.partype || '').trim() || '없음') + '</b></span>'
        + '<span>사거리 <b>' + (statOf(c, 'attackrange') == null ? '—' : statOf(c, 'attackrange')) + '</b></span>'
        + '<span>이동속도 <b>' + (statOf(c, 'movespeed') == null ? '—' : statOf(c, 'movespeed')) + '</b></span>'
        + '<span>체력 <b>' + (statOf(c, 'hp') == null ? '—' : statOf(c, 'hp') + ' → ' + lv18(statOf(c, 'hp'), statOf(c, 'hpperlevel')) + ' (18레벨 계산값)') + '</b></span>'
        + '<span>공격력 <b>' + (statOf(c, 'attackdamage') == null ? '—' : statOf(c, 'attackdamage') + ' → ' + lv18(statOf(c, 'attackdamage'), statOf(c, 'attackdamageperlevel'))) + '</b></span>'
        + '<span>공격속도 <b>' + (statOf(c, 'attackspeed') == null ? '—' : statOf(c, 'attackspeed') + ' → ' + as18) + '</b></span>'
        + '<span>방어력 <b>' + (statOf(c, 'armor') == null ? '—' : statOf(c, 'armor') + ' → ' + lv18(statOf(c, 'armor'), statOf(c, 'armorperlevel'))) + '</b></span>'
        + '<span>마법저항력 <b>' + (statOf(c, 'spellblock') == null ? '—' : statOf(c, 'spellblock') + ' → ' + lv18(statOf(c, 'spellblock'), statOf(c, 'spellblockperlevel'))) + '</b></span>'
        + '</div>';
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
    if (state.runes && info) {
      var secPath = state.runes.filter(function (x) { return x.name === r.sec; })[0];
      var slotHtml = function (path, title) {
        if (!path) return '';
        return '<div class="lsx-rune-slots"><span>' + title + ' · ' + esc(path.name) + '</span>'
          + path.slots.map(function (slot) {
            return '<div class="lsx-rune-slot">' + slot.runes.map(function (rn) {
              return '<span class="lsx-rune-chip' + (rn.name === r.key ? ' is-on' : '') + '" title="' + esc(String(rn.shortDesc || '').replace(/<[^>]+>/g, ' ')) + '">'
                + '<img src="https://ddragon.leagueoflegends.com/cdn/img/' + esc(rn.icon) + '" alt="" width="20" height="20" loading="lazy">' + esc(rn.name) + '</span>';
            }).join('') + '</div>';
          }).join('') + '</div>';
      };
      h += slotHtml(info.path, '주 룬 전체') + slotHtml(secPath, '보조 룬 전체');
    }
    h += '</div>';
    var counter = (editById[c.id] && editById[c.id].counter) || (TOP_META[c.id] && TOP_META[c.id].counter);
    var tip = (editById[c.id] && editById[c.id].tip) || (TOP_META[c.id] && TOP_META[c.id].tip);
    if (counter) h += '<p><b>주의할 상대</b> ' + esc(counter) + '</p>';
    if (tip) h += '<p><b>운영 팁</b> ' + esc(tip) + '</p>';
    if (d && d.skillOrder) h += '<p><b>스킬 순서</b> ' + esc(d.skillOrder.order.join(' → ')) + ' <span>' + esc(d.skillOrder.note || '') + '</span></p>';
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
  function topByPosHtml() {
    return '<div class="lsx-toppos">' + POS.slice(1).map(function (p) {
      var top = state.champs.filter(function (c) { return (rateOf(c, p.key) || 0) >= MIN_RATE; })
        .sort(function (a, b) { return rateOf(b, p.key) - rateOf(a, p.key); }).slice(0, 5);
      return '<div class="lsx-topcard"><h3>' + p.label + ' 플레이 비율 TOP5</h3><ol>'
        + top.map(function (c) {
          return '<li><button type="button" data-lsx-jump="' + esc(c.id) + '" data-lsx-jump-pos="' + p.key + '">'
            + '<img src="' + champIcon(c.id) + '" alt="" width="24" height="24" loading="lazy">'
            + '<span>' + esc(c.name) + '</span><b>' + pct(rateOf(c, p.key)) + '</b></button></li>';
        }).join('') + '</ol></div>';
    }).join('') + '</div>';
  }
  function compareHtml() {
    if (state.compare.length < 2) return state.compare.length
      ? '<p class="lsx-note">비교할 챔피언을 한 명 더 골라주세요. (행 오른쪽 비교 버튼)</p>' : '';
    var a = state.champs.filter(function (c) { return c.id === state.compare[0]; })[0];
    var b = state.champs.filter(function (c) { return c.id === state.compare[1]; })[0];
    if (!a || !b) return '';
    var row = function (label, va, vb) {
      return '<tr><th>' + label + '</th><td>' + esc(va) + '</td><td>' + esc(vb) + '</td></tr>';
    };
    var mp = function (c) { var m = mainPos(c); return m ? m.label + ' ' + pct(m.rate) : '분류 없음'; };
    return '<div class="lsx-compare"><h3>챔피언 비교</h3><div class="lsx-wrap"><table class="lsx-table lsx-compare-table"><thead><tr><th>지표</th><th>'
      + esc(a.name) + '</th><th>' + esc(b.name) + '</th></tr></thead><tbody>'
      + row('주 포지션 비율', mp(a), mp(b))
      + row('공격 / 방어 / 마법 / 난이도',
          [infoOf(a,'attack'),infoOf(a,'defense'),infoOf(a,'magic'),infoOf(a,'difficulty')].join(' / '),
          [infoOf(b,'attack'),infoOf(b,'defense'),infoOf(b,'magic'),infoOf(b,'difficulty')].join(' / '))
      + row('체력 (1레벨)', statOf(a,'hp'), statOf(b,'hp'))
      + row('공격력', statOf(a,'attackdamage'), statOf(b,'attackdamage'))
      + row('방어력 / 마법저항력', statOf(a,'armor') + ' / ' + statOf(a,'spellblock'), statOf(b,'armor') + ' / ' + statOf(b,'spellblock'))
      + row('사거리 / 이동속도', statOf(a,'attackrange') + ' / ' + statOf(a,'movespeed'), statOf(b,'attackrange') + ' / ' + statOf(b,'movespeed'))
      + row('추천 핵심 룬 (편집)', runeOf(a).key, runeOf(b).key)
      + '</tbody></table></div><button type="button" class="lsx-chip is-sm" data-lsx-compare-clear>비교 초기화</button></div>';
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
    var pv = state.ver ? state.ver.split('.') : null;
    var patchLabel = pv ? '패치 ' + (parseInt(pv[0], 10) + 10) + '.' + pv[1] : '';
    var h = '<div class="lsx-head"><h2>협곡 솔로 랭크</h2>'
      + '<span class="lsx-patch">' + esc(patchLabel) + (state.live ? ' · 챔피언·룬 최신 자동 갱신' : '') + '</span>'
      + (state.checkedAt ? '<span class="lsx-updated">포지션 비율 ' + esc(state.ratesPatch || '') + ' 패치 · ' + esc(state.checkedAt) + ' 확인</span>' : '')
      + '</div>'
      + '<p class="lsx-note">전체 챔피언 ' + state.champs.length + '명. 포지션 분류는 플레이 비율 ' + MIN_RATE + '% 이상 기준입니다. '
      + '승률·픽률·밴률·KDA·게임시간은 전 챔피언 실측 공개 소스가 없어 날조하지 않고, 실측 집계가 있는 탑 TOP10만 상세에서 보여줍니다. '
      + '공격·방어·마법·난이도와 기본 스탯은 Riot Data Dragon 공식 값, 추천 룬·등급은 NEXA 편집 추천입니다. 증바람 정보는 증바람 탭에서만 보여줍니다. '
      + '<a href="https://lol.ps/statistics" target="_blank" rel="noopener">출처 ↗</a></p>'
      + kpiHtml(list) + topByPosHtml() + compareHtml()
      + '<div class="lsx-pos" role="group" aria-label="포지션">' + POS.map(function (p) {
        return '<button type="button" class="lsx-chip" data-lsx-pos="' + p.key + '" aria-pressed="' + (state.pos === p.key) + '">' + p.label + '<small>' + counts[p.key] + '</small></button>';
      }).join('') + '</div>'
      + '<div class="lsx-tools"><label class="lsx-search"><span aria-hidden="true">⌕</span>'
      + '<input id="lsx-q" type="search" placeholder="챔피언 검색 (이름 · 영문)" value="' + esc(state.q) + '" aria-label="챔피언 검색" autocomplete="off"></label>'
      + '<div class="lsx-sorts" role="group" aria-label="정렬">' + SORTS.map(function (s) {
        return '<button type="button" class="lsx-chip is-sm" data-lsx-sort="' + s[0] + '" aria-pressed="' + (state.sort === s[0]) + '">' + s[1] + '</button>';
      }).join('') + '</div><span class="lsx-count" role="status">' + list.length + '명</span></div>'
      + '<div class="lsx-filters">'
      + filterGroup('역할', 'role', [['all', '전체'], ['Marksman', '원딜'], ['Mage', '메이지'], ['Assassin', '암살자'], ['Fighter', '전사'], ['Tank', '탱커'], ['Support', '서포터']], state.role)
      + filterGroup('사거리', 'range', [['all', '전체'], ['ranged', '원거리'], ['melee', '근접']], state.range)
      + filterGroup('자원', 'resource', [['all', '전체'], ['mana', '마나'], ['energy', '기력'], ['other', '기타']], state.resource)
      + filterGroup('난이도', 'diff', [['all', '전체'], ['easy', '쉬움'], ['mid', '보통'], ['hard', '어려움']], state.diff)
      + filterGroup('등급', 'badge', [['all', '전체'], ['tier-S', '편집 S'], ['tier-A', '편집 A'], ['tier-B', '편집 B'], ['measured', '탑 실측']], state.badge)
      + filterGroup('최소 비율', 'minRate', [[0, '전체'], [1, '1%+'], [2, '2%+'], [3, '3%+'], [5, '5%+']], state.minRate)
      + '<button type="button" class="lsx-chip is-sm lsx-reset" data-lsx-reset>필터 초기화</button></div>'
      + '<div class="lsx-wrap"><table class="lsx-table"><thead><tr><th>#</th><th>챔피언</th><th>주 포지션</th><th>'
      + (state.pos === 'all' ? '주 포지션 플레이 비율' : POS.filter(function (p) { return p.key === state.pos; })[0].label + ' 플레이 비율')
      + '</th><th>공격</th><th>방어</th><th>마법</th><th>난이도</th><th>사거리</th><th>추천 핵심 룬</th><th>비교</th></tr></thead><tbody>';
    list.forEach(function (c, i) {
      var badge = badgeOf(c), r = runeOf(c), info = runeInfo(r.key), mp = mainPos(c);
      var sub = (c.tags || []).map(function (x) { return ROLE_KO[x] || x; }).join(' · ');
      h += '<tr data-lsx-row="' + esc(c.id) + '" tabindex="0" aria-label="' + esc(c.name) + ' 상세">'
        + '<td>' + (i + 1) + '</td>'
        + '<td class="lsx-champ"><img src="' + champIcon(c.id) + '" alt="" width="34" height="34" loading="lazy"><span><b>' + esc(c.name) + '</b>'
        + (badge ? ' <span class="lsx-tier ' + badge.cls + '">' + esc(badge.label) + '</span>' : '')
        + '<small>' + esc(sub) + '</small></span></td>'
        + '<td>' + (mp ? esc(mp.label) : '분류 없음') + '</td>'
        + '<td>' + pct(sortRate(c)) + '</td>'
        + '<td>' + (infoOf(c, 'attack') == null ? '—' : infoOf(c, 'attack')) + '</td>'
        + '<td>' + (infoOf(c, 'defense') == null ? '—' : infoOf(c, 'defense')) + '</td>'
        + '<td>' + (infoOf(c, 'magic') == null ? '—' : infoOf(c, 'magic')) + '</td>'
        + '<td>' + (infoOf(c, 'difficulty') == null ? '—' : infoOf(c, 'difficulty')) + '</td>'
        + '<td>' + (statOf(c, 'attackrange') == null ? '—' : statOf(c, 'attackrange')) + '</td>'
        + '<td class="lsx-rune-cell">' + (info ? '<img src="https://ddragon.leagueoflegends.com/cdn/img/' + esc(info.rune.icon) + '" alt="" width="24" height="24" loading="lazy">' : '') + esc(r.key) + '</td>'
        + '<td><button type="button" class="lsx-chip is-sm" data-lsx-compare="' + esc(c.id) + '" aria-pressed="' + (state.compare.indexOf(c.id) >= 0) + '">' + (state.compare.indexOf(c.id) >= 0 ? '비교 중' : '비교') + '</button></td></tr>';
      if (state.detailId === c.id) h += '<tr class="lsx-detail-row"><td colspan="11">' + detailHtml(c) + '</td></tr>';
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
    root.querySelectorAll('[data-lsx-filter]').forEach(function (b) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-lsx-filter'), v = b.getAttribute('data-lsx-value');
        state[k] = k === 'minRate' ? parseFloat(v) : v;
        state.detailId = null; render();
      });
    });
    var dirBtn = root.querySelector('[data-lsx-dir]');
    if (dirBtn) dirBtn.addEventListener('click', function () { state.dir = -state.dir; render(); });
    root.querySelectorAll('[data-lsx-compare]').forEach(function (b) {
      b.addEventListener('click', function (e) {
        e.stopPropagation();
        var id = b.getAttribute('data-lsx-compare'), i = state.compare.indexOf(id);
        if (i >= 0) state.compare.splice(i, 1);
        else { state.compare.push(id); if (state.compare.length > 2) state.compare.shift(); }
        render();
      });
    });
    var cmpClear = root.querySelector('[data-lsx-compare-clear]');
    if (cmpClear) cmpClear.addEventListener('click', function () { state.compare = []; render(); });
    root.querySelectorAll('[data-lsx-jump]').forEach(function (b) {
      b.addEventListener('click', function () {
        state.pos = b.getAttribute('data-lsx-jump-pos');
        state.detailId = b.getAttribute('data-lsx-jump');
        state.q = ''; render();
        var row = root.querySelector('[data-lsx-row="' + state.detailId + '"]');
        if (row && row.scrollIntoView) row.scrollIntoView({ block: 'center' });
      });
    });
    var reset = root.querySelector('[data-lsx-reset]');
    if (reset) reset.addEventListener('click', function () {
      state.role = state.range = state.resource = state.diff = state.badge = 'all';
      state.minRate = 0; state.q = ''; state.detailId = null; render();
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
    load();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
