/* 094-B: 독립 도구 페이지 인페이지 계산 (TFT 조합·원신 반응·포켓몬 상성).
   데이터는 빌더가 초기 HTML에 심은 application/json 블록만 읽습니다(fetch 없음).
   순수 계산 함수는 window.NEXA_TOOL_PAGES 로 노출해 테스트가 그대로 실행합니다. */
(function () {
  "use strict";

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  /* ---------------------------------------------------------- TFT */
  function tftCombo(data, a, b) {
    if (!a || !b) return null;
    for (var i = 0; i < data.items.length; i++) {
      var it = data.items[i];
      if ((it.a === a && it.b === b) || (it.a === b && it.b === a)) return it;
    }
    return null;
  }
  function tftCraftable(data, inv) {
    return data.items.filter(function (it) {
      var need = {};
      need[it.a] = (need[it.a] || 0) + 1;
      need[it.b] = (need[it.b] || 0) + 1;
      return Object.keys(need).every(function (k) { return (inv[k] || 0) >= need[k]; });
    });
  }
  function tftNear(data, inv) {
    var out = [];
    data.items.forEach(function (it) {
      var need = {};
      need[it.a] = (need[it.a] || 0) + 1;
      need[it.b] = (need[it.b] || 0) + 1;
      var missing = [];
      Object.keys(need).forEach(function (k) {
        var lack = need[k] - (inv[k] || 0);
        if (lack > 0) missing.push({ key: k, count: lack });
      });
      if (missing.length === 1 && missing[0].count === 1) {
        out.push({ item: it, missing: missing[0].key });
      }
    });
    return out;
  }
  function parseInv(text, keys) {
    var inv = {};
    String(text || "").split(".").forEach(function (tok) {
      var m = /^([a-z]+)([1-6])$/.exec(tok.trim());
      if (m && keys.indexOf(m[1]) >= 0) inv[m[1]] = parseInt(m[2], 10);
    });
    return inv;
  }

  /* ---------------------------------------------------------- 원신 */
  function genshinMatch(data, aura, trigger) {
    var out = [];
    data.reactions.forEach(function (r) {
      if (r.kind === "증폭") {
        (r.orders || []).forEach(function (o) {
          if (o.aura === aura && o.trigger === trigger) out.push({ reaction: r, mult: o.mult });
        });
        return;
      }
      var els = r.els || [];
      var hit = false;
      if (els.length === 2) hit = els.indexOf(aura) >= 0 && els.indexOf(trigger) >= 0 && aura !== trigger;
      else if (els.length === 1) {
        hit = (els[0] === aura || els[0] === trigger) &&
          (r.counterparts || []).indexOf(els[0] === aura ? trigger : aura) >= 0;
      }
      if (hit) out.push({ reaction: r, mult: null });
    });
    return out;
  }
  function genshinPossible(data, present) {
    return data.reactions.filter(function (r) {
      var req = r.requires || [];
      for (var i = 0; i < req.length; i++) if (!present[req[i]]) return false;
      var els = r.els || [];
      if (els.length === 2) return !!present[els[0]] && !!present[els[1]];
      if (els.length === 1) {
        if (!present[els[0]]) return false;
        return (r.counterparts || []).some(function (k) { return !!present[k]; });
      }
      return false;
    });
  }
  function genshinResonance(data, party) {
    var filled = party.filter(Boolean);
    if (filled.length !== 4) return [];
    var counts = {};
    filled.forEach(function (el) { counts[el] = (counts[el] || 0) + 1; });
    var active = data.resonance.filter(function (r) { return r.el && counts[r.el] >= 2; });
    if (!active.length && Object.keys(counts).length === 4) {
      active = data.resonance.filter(function (r) { return !r.el; });
    }
    return active;
  }
  function emBonus(spec, em) {
    em = Math.max(0, Number(em) || 0);
    return spec.coef * em / (em + spec.denom);
  }

  /* ---------------------------------------------------------- 포켓몬 */
  function pokemonBuckets(data, defense) {
    var names = data.types.map(function (t) { return t.ko; });
    var buckets = { "4": [], "2": [], "1": [], "0.5": [], "0.25": [], "0": [] };
    names.forEach(function (atk) {
      var mult = 1;
      defense.forEach(function (d) { mult *= data.chart[d][atk]; });
      buckets[String(mult)].push(atk);
    });
    return buckets;
  }
  function pokemonOffense(data, stab) {
    var names = data.types.map(function (t) { return t.ko; });
    var strong = [], blocked = [];
    names.forEach(function (defense) {
      var best = Math.max.apply(null, stab.map(function (s) { return data.chart[defense][s]; }));
      if (best >= 2) strong.push(defense);
      else if (best <= 0.5) blocked.push(defense);
    });
    return { strong: strong, blocked: blocked };
  }

  /* ------------------------------------------------- 097-B 레진·개척력 */
  function staminaCalc(now, cap, minutesPer) {
    var v = parseInt(now, 10);
    if (isNaN(v) || v < 0) v = 0;
    if (v > cap) v = cap;
    var need = cap - v;
    var minutes = need * minutesPer;
    return { now: v, cap: cap, need: need, minutes: minutes,
             hours: Math.floor(minutes / 60), mins: minutes % 60, full: need === 0 };
  }
  function durationLabel(minutes) {
    if (!minutes) return "가득";
    var h = Math.floor(minutes / 60), m = minutes % 60;
    return (h > 0 ? h + "시간 " : "") + m + "분";
  }
  /* ------------------------------------------- 098-B 웨이브플레이트·스피드 */
  function waveplateCalc(now, crystal, cap, minutesPer, crystalPer, crystalCap) {
    var base = staminaCalc(now, cap, minutesPer);
    var c = staminaCalc(crystal, crystalCap, crystalPer);
    return { now: base.now, cap: cap, need: base.need, minutes: base.minutes,
             hours: base.hours, mins: base.mins, full: base.full,
             crystal: c.now, crystalCap: crystalCap, crystalNeed: c.need,
             crystalMinutes: c.minutes, crystalFull: c.full,
             totalMinutes: base.minutes + c.minutes };
  }
  function clampInt(value, lo, hi) {
    var v = parseInt(value, 10);
    if (isNaN(v)) v = lo;
    return Math.max(lo, Math.min(hi, v));
  }
  /* floor((종족값+20+SP)×보정) — 보정은 1.1/1.0/0.9 만, 그 외는 1.0.
     부동소수 오차를 피하려고 10분율 정수(11/10/9)로 계산합니다. */
  function pokemonSpeed(base, sp, align, offset, spMax) {
    var b = clampInt(base, 0, 255);
    var s = clampInt(sp, 0, spMax == null ? 32 : spMax);
    var tenths = Math.round((Number(align) || 1) * 10);
    if ([11, 10, 9].indexOf(tenths) < 0) tenths = 10;
    return Math.floor((b + (offset == null ? 20 : offset) + s) * tenths / 10);
  }
  var SPEED_RANK = { "-6": [1, 4], "-5": [2, 7], "-4": [1, 3], "-3": [2, 5],
                     "-2": [1, 2], "-1": [2, 3], "0": [1, 1], "1": [3, 2],
                     "2": [2, 1], "3": [5, 2], "4": [3, 1], "5": [7, 2], "6": [4, 1] };
  function pokemonSpeedRank(speed, rank) {
    var v = clampInt(speed, 0, 100000);
    var f = SPEED_RANK[String(clampInt(rank, -6, 6))];
    return Math.floor(v * f[0] / f[1]);
  }
  function spRemaining(sp, other, spTotal) {
    var total = spTotal == null ? 66 : spTotal;
    return total - clampInt(sp, 0, total) - clampInt(other, 0, total);
  }
  function kstLabel(ts) {
    try {
      return new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul",
        month: "numeric", day: "numeric", weekday: "short",
        hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date(ts)) + " KST";
    } catch (e) { return ""; }
  }

  /* ------------------------------------------- 099-C 메이플·LoL 증바람 */
  function formatMeso(value) {
    var n = Math.round(Number(value) || 0);
    if (n >= 100000000) {
      var eok = Math.floor(n / 100000000);
      var man = Math.round((n % 100000000) / 10000);
      if (man >= 10000) { eok += 1; man -= 10000; }
      return man > 0 ? eok + "억 " + man.toLocaleString("ko-KR") + "만" : eok + "억";
    }
    if (n >= 10000) return Math.floor(n / 10000).toLocaleString("ko-KR") + "만";
    return n.toLocaleString("ko-KR");
  }
  function mapleBossDivisor(boss, party) {
    var p = clampInt(party, 1, 6);
    var cap = boss && boss.max ? clampInt(boss.max, 1, 6) : 0;
    return cap ? Math.min(p, cap) : p;
  }
  function mapleComputeBoss(bosses, pickedIndices, party) {
    var list = Array.isArray(bosses) ? bosses : [];
    var picked = Array.isArray(pickedIndices) ? pickedIndices : [];
    var p = clampInt(party, 1, 6);
    var week = [], month = [], seen = {};
    for (var idx = 0; idx < picked.length; idx++) {
      var i = parseInt(picked[idx], 10);
      if (isNaN(i) || i < 0 || i >= list.length || seen[i]) continue;
      seen[i] = true;
      var b = list[i];
      var share = (Number(b.v) || 0) / mapleBossDivisor(b, p);
      var entry = { i: i, b: b, v: share };
      if (b.cyc === "month") month.push(entry);
      else week.push(entry);
    }
    function byShare(a, c) { return c.v !== a.v ? c.v - a.v : a.i - c.i; }
    week.sort(byShare);
    month.sort(byShare);
    var top = week.slice(0, 12);
    var cut = week.slice(12);
    var sumWeek = 0, sumMonth = 0;
    top.forEach(function (x) { sumWeek += x.v; });
    month.forEach(function (x) { sumMonth += x.v; });
    return {
      party: p,
      weekCount: week.length,
      top: top,
      cut: cut,
      month: month,
      sumWeek: sumWeek,
      sumMonth: sumMonth
    };
  }
  function lolGradeOf(score) {
    return score >= 94 ? "S+" : score >= 88 ? "S" : score >= 80 ? "A" : "B";
  }
  /* 214-B 초성 검색: 허브(site/extra/lol/index.html) choseong()과 같은 규칙.
     공백 무시 부분문자열 + 질의에 자모(ㄱ-ㅎ)가 있을 때만 초성 부분문자열을
     허용한다(완성 음절 질의가 같은 초성 전부로 번지는 오탐 방지). */
  var LOL_CHO = ["ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ",
                 "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];
  function lolChoseong(str) {
    var s = String(str == null ? "" : str), out = "";
    for (var i = 0; i < s.length; i++) {
      var code = s.charCodeAt(i);
      if (code >= 0xAC00 && code <= 0xD7A3) out += LOL_CHO[Math.floor((code - 0xAC00) / 588)];
      else out += s.charAt(i);
    }
    return out;
  }
  function lolSearchNorm(s) {
    return String(s == null ? "" : s).toLowerCase().replace(/\s+/g, "");
  }
  function lolSearchHit(q, candidates) {
    var query = lolSearchNorm(q);
    if (!query) return true;
    var hasJamo = /[ㄱ-ㅎ]/.test(query);
    var choQ = hasJamo ? lolChoseong(query) : "";
    var list = Array.isArray(candidates) ? candidates : [];
    for (var i = 0; i < list.length; i++) {
      if (list[i] == null || list[i] === "") continue;
      var norm = lolSearchNorm(list[i]);
      if (norm.indexOf(query) >= 0) return true;
      if (hasJamo && lolChoseong(norm).indexOf(choQ) >= 0) return true;
    }
    return false;
  }
  /* 214-B 확장 병합: 이름 기준 dedupe. 확장 쪽 비어 있지 않은 필드가
     embedded 값을 덮어써 최신 why·픽률 등을 즉시 반영하되 순서는 유지. */
  function lolMergeByName(base, extra) {
    var out = [], seen = {};
    (Array.isArray(base) ? base : []).forEach(function (a) {
      if (!a || !a.name || seen[a.name] != null) return;
      seen[a.name] = out.length;
      out.push(a);
    });
    (Array.isArray(extra) ? extra : []).forEach(function (a) {
      if (!a || !a.name) return;
      if (seen[a.name] == null) {
        seen[a.name] = out.length;
        out.push(a);
        return;
      }
      var merged = {}, k;
      for (k in out[seen[a.name]]) merged[k] = out[seen[a.name]][k];
      for (k in a) {
        if (a[k] !== "" && a[k] != null) merged[k] = a[k];
      }
      out[seen[a.name]] = merged;
    });
    return out;
  }
  /* 214-B 1순위 핵심 이유: why 우선, 없으면 등급·티어·픽률 근거만 표기. */
  function lolAugReason(aug) {
    if (!aug) return "";
    if (aug.why) return String(aug.why);
    var parts = [];
    if (aug.grade) parts.push(aug.grade + " 등급");
    if (aug.tier) parts.push(aug.tier + " 티어");
    if (typeof aug.pick === "number") parts.push("픽률 " + aug.pick.toFixed(1) + "%");
    return parts.length ? parts.join(" · ") + " 기준" : "";
  }
  function lolCompare3Pick(champ, picks, augMap) {
    var raw = Array.isArray(picks) ? picks.slice(0, 3) : [];
    var filled = raw.filter(function (p) { return !!p; });
    if (!champ) return { state: "no-champ", ranked: [], missing: filled, best: [], ties: false };
    if (filled.length < 3) {
      return { state: "incomplete", missingCount: 3 - filled.length,
               ranked: [], missing: [], best: [], ties: false };
    }
    var seen = {};
    for (var u = 0; u < filled.length; u++) {
      if (seen[filled[u]]) {
        return { state: "duplicate", dup: filled[u],
                 ranked: [], missing: [], best: [], ties: false };
      }
      seen[filled[u]] = true;
    }
    var scores = champ.augScores || {};
    var map = augMap || {};
    var rows = filled.map(function (name) {
      var sc = Object.prototype.hasOwnProperty.call(scores, name) ? scores[name] : null;
      return { name: name, score: typeof sc === "number" ? sc : null, aug: map[name] || null };
    });
    var scored = rows.filter(function (r) { return typeof r.score === "number"; })
                     .sort(function (a, b) { return b.score - a.score; });
    var missing = rows.filter(function (r) { return typeof r.score !== "number"; });
    if (!scored.length) {
      return { state: "no-basis", rows: rows, ranked: [], missing: missing, best: [], ties: false };
    }
    var bestScore = scored[0].score;
    var best = scored.filter(function (r) { return r.score === bestScore; })
                     .map(function (r) { return r.name; });
    return {
      state: "ok", rows: rows, ranked: scored, missing: missing,
      best: best, ties: best.length > 1
    };
  }
  var LOL_TIER_RANK = { S: 0, A: 1, B: 2, C: 3, D: 4 };
  function lolFilterAugments(augs, opts) {
    var list = Array.isArray(augs) ? augs : [];
    var o = opts || {};
    var q = String(o.q || "").trim();
    var grade = o.grade && o.grade !== "전체" ? o.grade : "";
    var tier = o.tier && o.tier !== "전체" ? o.tier : "";
    var sort = o.sort || "pick";
    var out = list.filter(function (a) {
      if (grade && a.grade !== grade) return false;
      if (tier && a.tier !== tier) return false;
      if (q) {
        /* 214-B: 초성은 증강명·별칭에만, 효과·분류는 기존 부분문자열만
           (긴 효과문의 초성 흐름에서 우연히 걸리는 오탐 방지). 공백 무시. */
        if (lolSearchHit(q, [a.name].concat(a.aliases || []))) return true;
        var qn = lolSearchNorm(q);
        var hay = [a.effect, a.cat];
        for (var i = 0; i < hay.length; i++) {
          if (lolSearchNorm(hay[i]).indexOf(qn) >= 0) return true;
        }
        return false;
      }
      return true;
    }).slice();
    out.sort(function (a, b) {
      if (sort === "tier") {
        var ra = Object.prototype.hasOwnProperty.call(LOL_TIER_RANK, a.tier) ? LOL_TIER_RANK[a.tier] : 9;
        var rb = Object.prototype.hasOwnProperty.call(LOL_TIER_RANK, b.tier) ? LOL_TIER_RANK[b.tier] : 9;
        if (ra !== rb) return ra - rb;
        if ((b.pick || 0) !== (a.pick || 0)) return (b.pick || 0) - (a.pick || 0);
      } else if (sort === "name") {
        return String(a.name || "").localeCompare(String(b.name || ""), "ko");
      } else {
        if ((b.pick || 0) !== (a.pick || 0)) return (b.pick || 0) - (a.pick || 0);
      }
      return String(a.name || "").localeCompare(String(b.name || ""), "ko");
    });
    return out;
  }

  /* ------------------------------------------- 101-B ARC·STS2 */
  function arcNumOf(value) {
    var m = /[0-9]+(?:\.[0-9]+)?/.exec(String(value == null ? "" : value));
    return m ? parseFloat(m[0]) : null;
  }
  function arcDps(w) {
    var dmg = arcNumOf(w && w.dmg), rpm = arcNumOf(w && w.rpm);
    if (dmg === null || rpm === null) return null;
    return Math.round(dmg * rpm / 60 * 10) / 10;
  }
  function arcMagDmg(w) {
    var dmg = arcNumOf(w && w.dmg), mag = arcNumOf(w && w.mag);
    if (dmg === null || mag === null) return null;
    return Math.round(dmg * mag * 10) / 10;
  }
  function arcMetric(w, metric) {
    if (metric === "dps") return arcDps(w);
    if (metric === "magdmg") return arcMagDmg(w);
    if (metric === "range") return typeof w.range === "number" ? w.range : null;
    if (metric === "dmg") return arcNumOf(w.dmg);
    return null;
  }
  function arcConditional(w, metric) {
    var fields = { dps: ["dmg", "rpm"], magdmg: ["dmg", "mag"], dmg: ["dmg"], range: [] }[metric] || [];
    return fields.some(function (f) { return String(w[f] || "").indexOf("(") >= 0; });
  }
  function arcCompare(picked, metric, weaponMap) {
    var names = (Array.isArray(picked) ? picked : []).filter(Boolean);
    if (names.length < 2) return { state: "lt2", winner: null, diff: null, values: {} };
    var a = names[0], b = names[1];
    var wa = weaponMap[a], wb = weaponMap[b];
    if (!wa || !wb) return { state: "missing", winner: null, diff: null, values: {} };
    var values = {};
    values[a] = arcMetric(wa, metric);
    values[b] = arcMetric(wb, metric);
    if (arcConditional(wa, metric) || arcConditional(wb, metric)) {
      return { state: "conditional", winner: null, diff: null, values: values };
    }
    if (values[a] === null || values[b] === null) {
      return { state: "missing", winner: null, diff: null, values: values };
    }
    if (values[a] === values[b]) return { state: "tie", winner: null, diff: 0, values: values };
    return {
      state: "ok", winner: values[a] > values[b] ? a : b,
      diff: Math.round(Math.abs(values[a] - values[b]) * 10) / 10, values: values
    };
  }
  function arcLoadout(planner, weaponMap, augId, shieldId, w1, w2, ammoCount) {
    var aug = null, shield = null;
    (planner.augments || []).forEach(function (x) { if (x.id === augId) aug = x; });
    (planner.shields || []).forEach(function (x) { if (x.id === shieldId) shield = x; });
    var primary = weaponMap[w1], secondary = weaponMap[w2] || null;
    if (!aug || !shield || !primary) return { state: "missing" };
    var count = clampInt(ammoCount, 0, 100000);
    var ammo = (planner.ammo || {})[primary.ammo] || {};
    var weight = Math.round(count * (Number(ammo.w) || 0) * 100) / 100;
    var stacks = ammo.stack && count ? Math.ceil(count / ammo.stack) : 0;
    var compatible = (aug.shields || []).indexOf(shieldId) >= 0;
    var warn = !compatible ? "incompatible"
      : (aug.limit && weight > aug.limit * 0.7 ? "weight" : "none");
    return {
      state: "ok", aug: aug, shield: shield, primary: primary, secondary: secondary,
      ammo: count, ammoInfo: ammo, limit: aug.limit, slots: aug.slots,
      weight: weight, stacks: stacks, compatible: compatible, warn: warn,
      secondaryAmmoDiffers: !!secondary && secondary.ammo !== primary.ammo
    };
  }
  var ARC_TIER_RANK = { S: 0, A: 1, B: 2, C: 3, "✗": 4 };
  function arcFilterWeapons(weapons, opts) {
    var o = opts || {};
    var q = String(o.q || "").trim().toLowerCase();
    var out = (Array.isArray(weapons) ? weapons : []).filter(function (w) {
      if (o.cls && o.cls !== "전체" && w.cls !== o.cls) return false;
      if (o.ammo && o.ammo !== "전체" && w.ammo !== o.ammo) return false;
      if (o.pvp && o.pvp !== "전체" && w.pvp !== o.pvp) return false;
      if (o.pve && o.pve !== "전체" && w.pve !== o.pve) return false;
      if (q) {
        var hay = [w.n, w.cls, w.ammo, w.ammoLabel, w.rar].join(" ").toLowerCase();
        if (hay.indexOf(q) < 0) return false;
      }
      return true;
    }).slice();
    function byName(a, b) { return String(a.n || "").localeCompare(String(b.n || ""), "ko"); }
    out.sort(function (a, b) {
      if (o.sort === "name") return byName(a, b);
      if (o.sort === "pvp" || o.sort === "pve") {
        var ra = ARC_TIER_RANK[a[o.sort]] != null ? ARC_TIER_RANK[a[o.sort]] : 9;
        var rb = ARC_TIER_RANK[b[o.sort]] != null ? ARC_TIER_RANK[b[o.sort]] : 9;
        if (ra !== rb) return ra - rb;
        if ((arcDps(b) || 0) !== (arcDps(a) || 0)) return (arcDps(b) || 0) - (arcDps(a) || 0);
      } else if (o.sort === "range") {
        var va = typeof a.range === "number" ? a.range : -1;
        var vb = typeof b.range === "number" ? b.range : -1;
        if (vb !== va) return vb - va;
      } else if (o.sort === "magdmg") {
        if ((arcMagDmg(b) || 0) !== (arcMagDmg(a) || 0)) return (arcMagDmg(b) || 0) - (arcMagDmg(a) || 0);
      } else if ((arcDps(b) || 0) !== (arcDps(a) || 0)) {
        return (arcDps(b) || 0) - (arcDps(a) || 0);
      }
      return byName(a, b);
    });
    return out;
  }
  var STS2_TIER_RANK = { S: 0, A: 1, B: 2, "-": 3 };
  function sts2FilterCards(cards, opts) {
    var o = opts || {};
    var q = String(o.q || "").trim().toLowerCase();
    var out = (Array.isArray(cards) ? cards : []).filter(function (c) {
      if (o.char && o.char !== "전체" && c.char !== o.char) return false;
      if (o.tier && o.tier !== "전체" && c.t !== o.tier) return false;
      if (o.kind && o.kind !== "전체" && c.k !== o.kind) return false;
      if (o.cost && o.cost !== "전체" && String(c.c) !== String(o.cost)) return false;
      if (q) {
        var hay = [c.n, c.charKo, c.k, c.r, c.d].join(" ").toLowerCase();
        if (hay.indexOf(q) < 0) return false;
      }
      return true;
    }).slice();
    out.sort(function (a, b) {
      if (o.sort === "name") return String(a.n || "").localeCompare(String(b.n || ""), "ko");
      if (o.sort === "cost") {
        var ca = arcNumOf(a.c), cb = arcNumOf(b.c);
        ca = ca === null ? 99 : ca; cb = cb === null ? 99 : cb;
        if (ca !== cb) return ca - cb;
      }
      var ra = STS2_TIER_RANK[a.t] != null ? STS2_TIER_RANK[a.t] : 9;
      var rb = STS2_TIER_RANK[b.t] != null ? STS2_TIER_RANK[b.t] : 9;
      if (ra !== rb) return ra - rb;
      var byChar = String(a.charKo || "").localeCompare(String(b.charKo || ""), "ko");
      if (byChar) return byChar;
      return String(a.n || "").localeCompare(String(b.n || ""), "ko");
    });
    return out;
  }
  function sts2DeckSummary(char, cards, archeId) {
    if (!char) return { state: "missing" };
    var archeList = char.arche || [];
    var arche = null;
    archeList.forEach(function (a) { if (a.id === archeId) arche = a; });
    if (!arche) arche = archeList[0] || null;
    var mine = (Array.isArray(cards) ? cards : []).filter(function (c) { return c.char === char.id; });
    var tierCounts = { S: 0, A: 0, B: 0, "-": 0 };
    mine.forEach(function (c) { if (tierCounts[c.t] != null) tierCounts[c.t] += 1; });
    return {
      state: "ok", char: char, arche: arche,
      sCards: mine.filter(function (c) { return c.t === "S"; }).map(function (c) { return c.n; }),
      tierCounts: tierCounts, cardCount: mine.length
    };
  }

  /* ------------------------------------------- 105-B 스타포스·명조 튜닝 */
  function starforceCalc(data, level, from, to, opts) {
    opts = opts || {};
    var lv = clampInt(level, 140, 250);
    var lo = clampInt(from, 10, 29);
    var hi = clampInt(to, lo + 1, 30);
    var cost = 0, dest = 0, tries = 0, safe = 1, rows = [];
    for (var st = lo; st < hi; st++) {
      var r = data.table[String(st)];
      var pp = r[0], mm = r[1], dd = r[2];
      if (opts.starCatch && dd > 0) {
        var add = pp * 0.05;
        dd = dd - add * (dd / (dd + mm));
        pp += add;
      }
      if (opts.destroy30 && st <= 21 && dd > 0) dd *= 0.7;
      if (opts.safeguard && st >= 15 && st <= 17) dd = 0;
      mm = 100 - pp - dd;
      var div = data.divisors[String(st)] || data.divisors.default || 200;
      var base = 1000 + Math.pow(lv, 3) * Math.pow(st + 1, 2.7) / div;
      var total = base * (opts.shining ? 0.7 : 1);
      if (opts.safeguard && st >= 15 && st <= 17) total += base * 2;
      var attempt = Math.round(total / 10) * 10;
      var pf = pp / 100, df = dd / 100;
      cost += attempt / pf; dest += df / pf; tries += 1 / pf;
      safe *= df > 0 ? pf / (pf + df) : 1;
      rows.push({ from: st, successPct: pp, maintainPct: mm, destroyPct: dd,
                  attemptCost: attempt, expectedCost: attempt / pf });
    }
    return { level: lv, from: lo, to: hi, cost: cost, destroy: dest,
             tries: tries, safePct: safe * 100, rows: rows };
  }
  function conveneCalc(pity, guaranteed, goal, hardPity, astritePerPull) {
    var hard = hardPity || 80, per = astritePerPull || 160;
    var p = clampInt(pity, 0, hard - 1);
    var pulls = goal === "featured_resonator"
      ? (hard - p) + (guaranteed ? 0 : hard) : hard - p;
    return { pity: p, guaranteed: !!guaranteed, goal: goal,
             maxPulls: pulls, astrite: pulls * per };
  }


  /* 110-B 결과 복사·공유·재방문 (순수 함수) */
  function resultShareText(title, text, url) {
    var lines = [];
    if (title) lines.push(String(title).trim());
    var body = String(text || "").replace(/\s+/g, " ").trim();
    if (body) lines.push(body);
    if (url) lines.push(String(url).split("#")[0]);
    return lines.join("\n");
  }
  function recentToolsUpdate(list, entry, max) {
    var out = [];
    (Array.isArray(list) ? list : []).forEach(function (e) {
      if (e && e.path && e.path !== entry.path) out.push({ path: e.path, title: e.title || e.path });
    });
    out.unshift({ path: entry.path, title: entry.title || entry.path });
    return out.slice(0, max || 5);
  }
  var api = {
    tftCombo: tftCombo, tftCraftable: tftCraftable, tftNear: tftNear, parseInv: parseInv,
    genshinMatch: genshinMatch, genshinPossible: genshinPossible,
    genshinResonance: genshinResonance, emBonus: emBonus,
    pokemonBuckets: pokemonBuckets, pokemonOffense: pokemonOffense,
    staminaCalc: staminaCalc, durationLabel: durationLabel,
    waveplateCalc: waveplateCalc, pokemonSpeed: pokemonSpeed,
    pokemonSpeedRank: pokemonSpeedRank, spRemaining: spRemaining,
    formatMeso: formatMeso, mapleBossDivisor: mapleBossDivisor, mapleComputeBoss: mapleComputeBoss,
    lolGradeOf: lolGradeOf, lolCompare3Pick: lolCompare3Pick, lolFilterAugments: lolFilterAugments,
    lolChoseong: lolChoseong, lolSearchHit: lolSearchHit,
    lolMergeByName: lolMergeByName, lolAugReason: lolAugReason,
    arcNumOf: arcNumOf, arcDps: arcDps, arcMagDmg: arcMagDmg, arcCompare: arcCompare,
    arcLoadout: arcLoadout, arcFilterWeapons: arcFilterWeapons,
    sts2FilterCards: sts2FilterCards, sts2DeckSummary: sts2DeckSummary,
    starforceCalc: starforceCalc, conveneCalc: conveneCalc,
    resultShareText: resultShareText, recentToolsUpdate: recentToolsUpdate
  };
  if (typeof window !== "undefined") window.NEXA_TOOL_PAGES = api;
  if (typeof document === "undefined" || !document.querySelector) return;

  function readJson(id) {
    var el = document.getElementById(id);
    if (!el) return null;
    try { return JSON.parse(el.textContent || "{}"); } catch (e) { return null; }
  }
  function qs(sel, root) { return (root || document).querySelector(sel); }
  function qsa(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  /* ---------------------------------------------------------- TFT 화면 */
  function initTft(root) {
    var data = readJson("tft-combiner-data");
    if (!data) return;
    var compName = {};
    data.components.forEach(function (c) { compName[c.k] = c.n; });
    var sel = { a: "bow", b: "rod" };
    var params = new URLSearchParams(location.search);
    ["a", "b"].forEach(function (side) {
      if (!params.has(side)) return;
      var v = params.get(side);
      sel[side] = v && compName[v] ? v : "";
    });
    var hashM = /[&#]a=([a-z]+)(?:&b=([a-z]+))?/.exec(location.hash || "");
    if (!params.get("a") && hashM && compName[hashM[1]]) {
      sel.a = hashM[1];
      sel.b = hashM[2] && compName[hashM[2]] ? hashM[2] : "";
    }
    var result = qs("[data-tc-tft-result]", root);
    function usageText(name) {
      var u = data.usage[name] || { units: 0, decks: 0, examples: [] };
      if (!u.units) return "현재 메타 덱 사용 없음";
      var ex = u.examples.map(function (e) {
        return '<a href="' + esc(data.hub) + '#deck-' + esc(e.deck_id) + '">' +
          esc(e.unit) + "(" + esc(e.deck) + ")</a>";
      }).join(" · ");
      return "메타 덱 유닛 " + u.units + "곳 · " + u.decks + "개 덱" + (ex ? " — " + ex : "");
    }
    function render() {
      qsa("[data-tc-tft-side]", root).forEach(function (btn) {
        btn.setAttribute("aria-pressed",
          sel[btn.getAttribute("data-tc-tft-side")] === btn.getAttribute("data-key") ? "true" : "false");
      });
      qsa("[data-tc-matrix-cell]", root).forEach(function (cell) {
        var pair = cell.getAttribute("data-tc-matrix-cell").split("+");
        cell.classList.toggle("is-on",
          !!sel.a && !!sel.b &&
          ((pair[0] === sel.a && pair[1] === sel.b) || (pair[0] === sel.b && pair[1] === sel.a)));
      });
      if (sel.a && sel.b) {
        var it = tftCombo(data, sel.a, sel.b);
        result.innerHTML = it
          ? '<p class="tc-answer"><strong>' + esc(compName[sel.a]) + " + " + esc(compName[sel.b]) +
            " = " + esc(it.n) + '</strong></p><p>' + esc(it.e) + '</p><p class="tc-note">' +
            esc(it.why) + '</p><p class="tc-note">' + usageText(it.n) + "</p>"
          : "<p>조합을 찾지 못했습니다.</p>";
      } else if (sel.a || sel.b) {
        var fixed = sel.a || sel.b;
        var rows = data.components.map(function (c) {
          var item = tftCombo(data, fixed, c.k);
          return '<li><button type="button" class="tc-btn" data-tc-fill="' + esc(c.k) + '">' +
            esc(compName[fixed]) + " + " + esc(c.n) + " = " + esc(item.n) + "</button></li>";
        }).join("");
        result.innerHTML = "<p><strong>" + esc(compName[fixed]) +
          "</strong>와(과) 조합할 재료를 고르세요.</p><ul class=\"tc-list\">" + rows + "</ul>";
        qsa("[data-tc-fill]", result).forEach(function (btn) {
          btn.addEventListener("click", function () {
            sel[sel.a ? "b" : "a"] = btn.getAttribute("data-tc-fill");
            syncUrl(); render();
          });
        });
      } else {
        result.innerHTML = '<p class="tc-note">재료 2개를 고르면 완성템이 여기에 나옵니다.</p>';
      }
    }
    function syncUrl() {
      var q = new URLSearchParams(location.search);
      ["a", "b"].forEach(function (side) {
        if (sel[side]) q.set(side, sel[side]); else q.delete(side);
      });
      history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : "") + location.hash);
    }
    qsa("[data-tc-tft-side]", root).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var side = btn.getAttribute("data-tc-tft-side");
        var key = btn.getAttribute("data-key");
        sel[side] = sel[side] === key ? "" : key;
        syncUrl(); render();
      });
    });
    qsa("[data-tc-matrix-cell] a", root).forEach(function (link) {
      link.addEventListener("click", function (ev) {
        var pair = link.parentNode.getAttribute("data-tc-matrix-cell").split("+");
        sel = { a: pair[0], b: pair[1] };
        syncUrl(); render();
        ev.preventDefault();
        result.scrollIntoView({ block: "nearest" });
      });
    });
    var reset = qs("[data-tc-tft-reset]", root);
    if (reset) reset.addEventListener("click", function () {
      sel = { a: "", b: "" }; syncUrl(); render();
    });
    var share = qs("[data-tc-tft-share]", root);
    if (share) share.addEventListener("click", function () {
      var url = location.origin + location.pathname +
        (sel.a || sel.b ? "?a=" + sel.a + "&b=" + sel.b : "");
      function done(ok) {
        share.textContent = ok ? "링크 복사됨" : "복사 실패 — 길게 눌러 복사";
        setTimeout(function () { share.textContent = "조합 링크 복사"; }, 1500);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () { done(true); },
          function () { done(false); });
      } else { done(false); }
    });

    /* 보유 재료 역검색 — 허브와 같은 저장 키 */
    var INV_KEY = "nexa:tft:inv:v1";
    var keys = data.components.map(function (c) { return c.k; });
    var inv = {};
    var fromUrl = parseInv(params.get("inv") || "", keys);
    var invFromUrl = Object.keys(fromUrl).length > 0;
    if (invFromUrl) inv = fromUrl;
    else {
      try {
        var saved = JSON.parse(localStorage.getItem(INV_KEY) || "{}");
        keys.forEach(function (k) {
          var n = parseInt(saved[k], 10);
          if (n >= 1 && n <= 6) inv[k] = n;
        });
      } catch (e) { inv = {}; }
    }
    var invResult = qs("[data-tc-inv-result]", root);
    function renderInv(save) {
      qsa("[data-tc-inv-count]", root).forEach(function (out) {
        out.textContent = String(inv[out.getAttribute("data-tc-inv-count")] || 0);
      });
      var total = keys.reduce(function (s, k) { return s + (inv[k] || 0); }, 0);
      if (!total) {
        invResult.innerHTML = '<p class="tc-note">보유 재료를 넣으면 결과가 여기에 나옵니다. ' +
          "예: 곡궁 1 · 연습용 장갑 1 → 최후의 속삭임.</p>";
      } else {
        var craft = tftCraftable(data, inv);
        var near = tftNear(data, inv);
        invResult.innerHTML =
          "<p><strong>만들 수 있음 " + craft.length + "종</strong>: " +
          esc(craft.map(function (it) { return it.n; }).join(" · ") || "없음") + "</p>" +
          "<p><strong>하나만 더 있으면 " + near.length + "종</strong>: " +
          esc(near.map(function (x) {
            return x.item.n + "(" + compName[x.missing] + " 1개 더)";
          }).join(" · ") || "없음") + "</p>";
      }
      if (save) {
        try { localStorage.setItem(INV_KEY, JSON.stringify(inv)); } catch (e) { /* 저장만 실패 */ }
      }
    }
    qsa("[data-tc-inv-inc],[data-tc-inv-dec]", root).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var inc = btn.hasAttribute("data-tc-inv-inc");
        var key = btn.getAttribute(inc ? "data-tc-inv-inc" : "data-tc-inv-dec");
        inv[key] = Math.min(6, Math.max(0, (inv[key] || 0) + (inc ? 1 : -1)));
        if (!inv[key]) delete inv[key];
        renderInv(true);
      });
    });
    var invReset = qs("[data-tc-inv-reset]", root);
    if (invReset) invReset.addEventListener("click", function () {
      inv = {}; renderInv(true);
    });
    render();
    renderInv(false);
  }

  /* ---------------------------------------------------------- 원신 화면 */
  function initGenshin(root) {
    var data = readJson("genshin-reactions-data");
    if (!data) return;
    var aura = qs("[data-tc-aura]", root), trigger = qs("[data-tc-trigger]", root);
    var emInput = qs("[data-tc-em]", root), baseInput = qs("[data-tc-base]", root);
    var result = qs("[data-tc-genshin-result]", root);
    function render() {
      var em = Math.max(0, Number(emInput.value) || 0);
      var base = Math.max(0, Number(baseInput.value) || 0);
      var matches = genshinMatch(data, aura.value, trigger.value);
      if (!matches.length) {
        result.innerHTML = "<p><strong>" + esc(data.elements[aura.value]) + " 부착 → " +
          esc(data.elements[trigger.value]) + " 공격</strong>: 이 순서로 발동하는 반응이 없습니다.</p>";
        return;
      }
      result.innerHTML = matches.map(function (m) {
        var r = m.reaction;
        var head = "<p class=\"tc-answer\"><strong>" + esc(data.elements[aura.value]) +
          " 부착 → " + esc(data.elements[trigger.value]) + " 공격 = " + esc(r.name) +
          (m.mult ? " " + m.mult + "배" : "") + "</strong> (" + esc(r.kind) + ")</p>";
        var body = "";
        if (r.kind === "증폭") {
          var bonus = emBonus(data.em_bonus.amplifying, em);
          var finalMult = m.mult * (1 + bonus);
          body = "<p>EM " + em + " 증폭 보너스 +" + (bonus * 100).toFixed(2) + "% 적용 시 " +
            finalMult.toFixed(3).replace(/0+$/, "").replace(/\.$/, "") + "배" +
            (base ? ", 기본 피해 " + base.toLocaleString("ko-KR") + " 기준 약 " +
              Math.round(base * finalMult).toLocaleString("ko-KR") : "") + "입니다.</p>";
        } else if (r.kind === "격화" || r.kind === "격변") {
          var spec = r.kind === "격화" ? data.em_bonus.catalytic : data.em_bonus.transformative;
          var b2 = emBonus(spec, em);
          body = "<p>계수 " + r.coef + " · EM " + em + " 보너스 +" + (b2 * 100).toFixed(2) +
            "% (절대 피해는 레벨 계수가 필요해 계산하지 않습니다).</p>";
        } else {
          body = "<p>피해 반응이 아니라 상태/보호막 계열이라 배율이 없습니다.</p>";
        }
        var note = r.requires_note ? '<p class="tc-note">전제: ' + esc(r.requires_note) + "</p>" : "";
        return head + body + note + '<p class="tc-note">' + esc(r.desc || "") + "</p>";
      }).join("");
    }
    [aura, trigger, emInput, baseInput].forEach(function (el) {
      el.addEventListener("change", render);
      el.addEventListener("input", render);
    });
    var partySelects = qsa("[data-tc-party]", root);
    var partyResult = qs("[data-tc-party-result]", root);
    function renderParty() {
      var party = partySelects.map(function (s) { return s.value; });
      var present = {};
      party.forEach(function (el) { if (el) present[el] = true; });
      var res = genshinResonance(data, party);
      var rx = genshinPossible(data, present);
      var filled = party.filter(Boolean).length;
      partyResult.innerHTML =
        '<p class="tc-answer"><strong>공명: ' +
        esc(filled < 4 ? "4인 파티에서만 발동합니다" :
          (res.map(function (r) { return r.name; }).join(" + ") || "없음")) + "</strong></p>" +
        "<p>가능한 반응: " + esc(rx.map(function (r) { return r.name; }).join(" · ") || "없음") + "</p>" +
        '<p class="tc-note">촉진·발산은 트리거에 따라 갈리는 대안이며, 달빛·별빛 전환은 계산하지 않습니다.</p>';
    }
    partySelects.forEach(function (s) { s.addEventListener("change", renderParty); });
    render();
    renderParty();
  }

  /* ---------------------------------------------------------- 포켓몬 화면 */
  function initPokemon(root) {
    var data = readJson("pokemon-type-data");
    if (!data) return;
    var t1 = qs("[data-tc-type1]", root), t2 = qs("[data-tc-type2]", root);
    var result = qs("[data-tc-pokemon-result]", root);
    var labels = { "4": "×4", "2": "×2", "1": "×1", "0.5": "×½", "0.25": "×¼", "0": "×0" };
    function render() {
      if (t2.value && t2.value === t1.value) t2.value = "";
      var defense = [t1.value].concat(t2.value ? [t2.value] : []);
      var buckets = pokemonBuckets(data, defense);
      var offense = pokemonOffense(data, defense);
      result.innerHTML =
        '<p class="tc-answer"><strong>' + esc(defense.join("·")) + " 방어</strong></p>" +
        '<ul class="tc-list">' + ["4", "2", "1", "0.5", "0.25", "0"].map(function (m) {
          return "<li><strong>" + labels[m] + "</strong> " +
            esc(buckets[m].join("·") || "없음") + "</li>";
        }).join("") + "</ul>" +
        '<p class="tc-note">자속 공격이 ×2로 찌르는 방어 타입: ' +
        esc(offense.strong.join("·") || "없음") + " · 막힘(≤×½): " +
        esc(offense.blocked.join("·") || "없음") + "</p>";
    }
    [t1, t2].forEach(function (s) { s.addEventListener("change", render); });
    render();
  }

  /* ------------------------------------------------- 097-B 레진·개척력 화면 */
  function lsGet(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      if (raw === null) return fallback;
      var v = JSON.parse(raw);
      return typeof v === "number" && isFinite(v) ? v : fallback;
    } catch (e) { return fallback; }
  }
  function lsSet(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* 저장만 실패 */ }
  }
  function initStamina(root, kind) {
    var data = readJson(kind === "resin" ? "genshin-resin-data" : "starrail-trailblaze-data");
    if (!data) return;
    var nowInput = qs("[data-tc-stamina-now]", root);
    var capSelect = qs("[data-tc-stamina-cap]", root);
    var reserveInput = qs("[data-tc-reserve-now]", root);
    var result = qs("[data-tc-stamina-result]", root);
    if (!nowInput || !result) return;
    /* 허브와 같은 저장 키(gi_resin/gi_cap · sr_plate) 호환. 분석 이벤트는 보내지 않습니다. */
    if (data.storage && data.storage.cap && capSelect) {
      var savedCap = lsGet(data.storage.cap, data.cap);
      capSelect.value = String(savedCap === data.capLegacy ? data.capLegacy : data.cap);
    }
    if (data.storage && data.storage.now) {
      var savedNow = lsGet(data.storage.now, null);
      if (savedNow !== null) nowInput.value = String(savedNow);
    }
    function render(save) {
      var cap = capSelect ? (parseInt(capSelect.value, 10) || data.cap) : data.cap;
      var c = staminaCalc(nowInput.value, cap, data.minutesPer);
      nowInput.max = String(cap);
      if (save && data.storage) {
        if (data.storage.now) lsSet(data.storage.now, c.now);
        if (data.storage.cap) lsSet(data.storage.cap, cap);
      }
      var head, body;
      if (c.full) {
        head = "지금 가득입니다 (" + cap + ")";
        body = kind === "resin"
          ? "이 상태로 두면 회복이 멈춥니다. 비경 1회(" + data.costs.domain + ")라도 써서 자리를 비우세요."
          : "남는 회복분은 예비 개척력(" + data.reservePer + "분에 1, 최대 " +
            data.reserveCap.toLocaleString("ko-KR") + ")으로만 쌓입니다.";
      } else {
        head = "보유 " + c.now + " → " + c.need + " 남음, " + durationLabel(c.minutes) + " 뒤 가득";
        body = "완충 시각 <strong>" + esc(kstLabel(Date.now() + c.minutes * 60000)) + "</strong>";
      }
      if (kind === "resin") {
        var refills = Math.ceil(c.need / data.refill);
        var primo = data.primogemCosts.slice(0, Math.min(refills, data.primogemCosts.length))
          .reduce(function (sum, x) { return sum + x; }, 0);
        body += "<br>지금 보유로 비경 " + Math.floor(c.now / data.costs.domain) +
          "회 · 필드 보스 " + Math.floor(c.now / data.costs.field_boss) +
          "회 · 주간 보스 " + Math.floor(c.now / data.costs.weekly_boss_first3) +
          "회(주 3회까지 " + data.costs.weekly_boss_first3 + ")를 할 수 있습니다." +
          (c.full ? "" : "<br>약한 레진 " + refills + "개(" + data.refill + " 회복) 또는 원석 보충 " +
            Math.min(refills, data.primogemCosts.length) + "회(원석 " + primo + ")면 가득 찹니다.");
      } else {
        body += "<br>지금 보유로 유물 동굴 " + Math.floor(c.now / data.costs.cavern_relic) +
          "회 · 차원 장신구 " + Math.floor(c.now / data.costs.planar_ornament) +
          "회 · 전쟁의 여운 " + Math.floor(c.now / data.costs.echo_of_war_weekly) + "회분을 할 수 있습니다.";
        var reserve = reserveInput ? staminaCalc(reserveInput.value, data.reserveCap, data.reservePer) : null;
        if (reserve) {
          body += reserve.full
            ? "<br>예비 개척력이 최대(" + data.reserveCap.toLocaleString("ko-KR") + ")라 더 쌓이지 않습니다. 한 번에 " + data.withdrawMax + "까지 꺼낼 수 있습니다."
            : "<br>예비 개척력 " + reserve.now.toLocaleString("ko-KR") + " 보유 · 가득 찬 뒤부터 " +
              durationLabel(reserve.minutes) + "이면 예비도 최대가 됩니다(하루 " +
              Math.floor(1440 / data.reservePer) + " 적립).";
        }
      }
      result.innerHTML = '<p class="tc-answer"><strong>' + esc(head) + "</strong></p><p>" + body + "</p>";
    }
    [nowInput, capSelect, reserveInput].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", function () { render(true); });
      el.addEventListener("change", function () { render(true); });
    });
    render(false);
  }

  /* ------------------------------------------- 098-B 웨이브플레이트 화면 */
  function initWaveplate(root) {
    var data = readJson("wuwa-waveplate-data");
    if (!data) return;
    var nowInput = qs("[data-tc-stamina-now]", root);
    var crystalInput = qs("[data-tc-crystal-now]", root);
    var result = qs("[data-tc-stamina-result]", root);
    if (!nowInput || !result) return;
    /* 허브와 같은 저장 키(wu_plate) 호환. 분석 이벤트는 보내지 않습니다. */
    if (data.storage && data.storage.now) {
      var savedNow = lsGet(data.storage.now, null);
      if (savedNow !== null) nowInput.value = String(savedNow);
    }
    function render(save) {
      var c = waveplateCalc(nowInput.value, crystalInput ? crystalInput.value : 0,
        data.cap, data.minutesPer, data.crystalPer, data.crystalCap);
      if (save && data.storage && data.storage.now) lsSet(data.storage.now, c.now);
      var head = c.full ? "지금 가득입니다 (" + data.cap + ")"
        : "보유 " + c.now + " \u2192 " + c.need + " 남음, " + durationLabel(c.minutes) + " 뒤 가득";
      var body = c.full
        ? "이후에는 웨이브플레이트 결정이 " + data.crystalPer + "분에 1개씩 최대 " +
          data.crystalCap + "개까지 쌓입니다."
        : "완충 시각 <strong>" + esc(kstLabel(Date.now() + c.minutes * 60000)) + "</strong>";
      body += "<br>지금 보유로 연성 도전 " + Math.floor(c.now / data.costs.forgery) +
        "회 · 시뮬레이션 " + Math.floor(c.now / data.costs.simulation) +
        "회 · 보스 " + Math.floor(c.now / data.costs.boss) +
        "회 · 주간 도전 " + Math.floor(c.now / data.costs.weekly) +
        "회 · 테이싯 필드 " + Math.floor(c.now / data.costs.tacet_field) + "회분을 할 수 있습니다.";
      body += c.crystalFull
        ? "<br>결정이 최대(" + data.crystalCap + "개)라 더 쌓이지 않습니다."
        : "<br>결정 " + c.crystal + "개 보유 · 가득 찬 뒤부터 " +
          durationLabel(c.crystalMinutes) + "이면 결정도 최대가 됩니다" +
          (c.full ? "." : " (지금부터는 " + durationLabel(c.totalMinutes) + ").");
      result.innerHTML = '<p class="tc-answer"><strong>' + esc(head) + "</strong></p><p>" + body + "</p>";
    }
    [nowInput, crystalInput].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", function () { render(true); });
      el.addEventListener("change", function () { render(true); });
    });
    render(false);
  }

  /* ------------------------------------------- 098-B 포켓몬 스피드 화면 */
  function initPokemonSpeed(root) {
    var data = readJson("pokemon-speed-data");
    if (!data) return;
    var monSel = qs("[data-tc-speed-mon]", root);
    var spInput = qs("[data-tc-speed-sp]", root);
    var alignSel = qs("[data-tc-speed-align]", root);
    var otherInput = qs("[data-tc-speed-other]", root);
    var rankSel = qs("[data-tc-speed-rank]", root);
    var rivalSel = qs("[data-tc-speed-rival]", root);
    var result = qs("[data-tc-speed-result]", root);
    if (!monSel || !spInput || !alignSel || !result) return;
    var byKo = {};
    data.mons.forEach(function (m) { byKo[m.ko] = m; });
    function render() {
      var mon = byKo[monSel.value] || data.mons[0];
      var sp = clampInt(spInput.value, 0, data.spMax);
      var align = Number(alignSel.value) || 1;
      var speed = pokemonSpeed(mon.base, sp, align, data.offset, data.spMax);
      var rank = rankSel ? clampInt(rankSel.value, -6, 6) : 0;
      var ranked = pokemonSpeedRank(speed, rank);
      var other = otherInput ? clampInt(otherInput.value, 0, data.spTotal) : 0;
      var remain = spRemaining(sp, other, data.spTotal);
      var jun = pokemonSpeed(mon.base, data.spMax, 1, data.offset, data.spMax);
      var choi = pokemonSpeed(mon.base, data.spMax, 1.1, data.offset, data.spMax);
      var neutral0 = pokemonSpeed(mon.base, 0, 1, data.offset, data.spMax);
      var body = "무투자 무보정 " + neutral0 + " · 준속 " + jun + " · 최속 " + choi + ".";
      if (rank) body += "<br>스피드 랭크 " + (rank > 0 ? "+" : "") + rank + " 적용 시 " + ranked + "입니다.";
      body += remain < 0
        ? "<br><strong>SP 합계 " + data.spTotal + "을 " + (-remain) + " 초과했습니다.</strong> 다른 능력치 SP를 줄이세요."
        : "<br>남은 SP는 " + remain + "입니다(합계 " + data.spTotal + " 기준).";
      if (rivalSel && byKo[rivalSel.value]) {
        var rival = byKo[rivalSel.value];
        var rivalSpeed = pokemonSpeed(rival.base, data.spMax, 1.1, data.offset, data.spMax);
        var mine = rank ? ranked : speed;
        body += "<br>" + esc(rival.ko) + " 최속 " + rivalSpeed + "와 비교하면 " +
          (mine > rivalSpeed ? "먼저 움직입니다." :
           mine < rivalSpeed ? "늦게 움직입니다." : "동속이라 선공이 확률로 갈립니다.");
      }
      result.innerHTML = '<p class="tc-answer"><strong>' + esc(mon.ko) + " 종족값 " + mon.base +
        " · " + sp + " SP · 보정 \u00d7" + align + " = " + speed + "</strong></p><p>" + body + "</p>";
    }
    [monSel, spInput, alignSel, otherInput, rankSel, rivalSel].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", render);
      el.addEventListener("change", render);
    });
    render();
  }

  /* ------------------------------------------- 099-C 메이플 보스 결정석 화면 */
  function initMapleBoss(root) {
    var data = readJson("maple-boss-data");
    if (!data || !Array.isArray(data.bosses)) return;
    var partySel = qs("[data-tc-maple-party]", root);
    var qInput = qs("[data-tc-maple-q]", root);
    var result = qs("[data-tc-maple-result]", root);
    var boxes = qsa("input[data-tc-maple-boss]", root);
    var items = qsa("[data-tc-boss-item]", root);
    if (!partySel || !result || !boxes.length) return;
    var storageKey = data.storageKey || "nexa:maple:boss";
    var pickedMap = {};
    var party = 1;

    function loadState() {
      var loaded = false;
      try {
        var raw = localStorage.getItem(storageKey);
        if (raw) {
          var parsed = JSON.parse(raw);
          if (parsed && typeof parsed === "object") {
            party = clampInt(parsed.party, 1, 6);
            if (parsed.picked && typeof parsed.picked === "object") {
              Object.keys(parsed.picked).forEach(function (k) {
                var i = parseInt(k, 10);
                if (parsed.picked[k] && !isNaN(i) && i >= 0 && i < data.bosses.length) {
                  pickedMap[i] = true;
                }
              });
            }
            loaded = true;
          }
        }
      } catch (e) { /* storage unavailable */ }
      if (!loaded) {
        (data.defaultPicked || []).forEach(function (i) { pickedMap[i] = true; });
      }
    }
    function saveState() {
      try {
        localStorage.setItem(storageKey, JSON.stringify({ picked: pickedMap, party: party }));
      } catch (e) { /* storage unavailable */ }
    }
    function syncControls() {
      partySel.value = String(party);
      boxes.forEach(function (cb) {
        cb.checked = !!pickedMap[parseInt(cb.value, 10)];
      });
    }
    function render() {
      var indices = Object.keys(pickedMap).filter(function (k) { return pickedMap[k]; }).map(Number);
      var res = mapleComputeBoss(data.bosses, indices, party);
      var cutText = res.cut.length
        ? res.cut.map(function (x) { return x.b.n + " " + x.b.d; }).join(", ")
        : "없음";
      var monthNote = res.month.length
        ? res.month.map(function (x) { return x.b.n + " " + x.b.d + " " + formatMeso(x.v); }).join(" · ") + " · "
        : "";
      result.innerHTML =
        '<p class="tc-answer"><strong>주간 상위 12종 합계: ' + esc(formatMeso(res.sumWeek)) + ' 메소</strong></p>' +
        '<p>체크한 주간 보스 ' + res.weekCount + '종 중 ' + res.top.length + '종 반영 (' +
        res.party + '인 기준). 제외 ' + res.cut.length + '종: ' + esc(cutText) + '.</p>' +
        '<p>월간(검은 마법사): ' + esc(monthNote) + esc(formatMeso(res.sumMonth)) +
        ' 메소 (주간 12종 한도와 별도).</p>';
    }
    function filterItems() {
      var q = qInput ? String(qInput.value || "").trim().toLowerCase() : "";
      items.forEach(function (el) {
        var name = String(el.getAttribute("data-name") || "").toLowerCase();
        var hit = !q || name.indexOf(q) >= 0;
        el.hidden = !hit;
      });
      if (q) {
        qsa(".tc-boss-grid", root).forEach(function (grid) {
          var hasHit = qsa("[data-tc-boss-item]", grid).some(function (el) { return !el.hidden; });
          var det = grid.closest ? grid.closest("details") : null;
          if (det && hasHit) det.open = true;
        });
      }
    }

    loadState();
    syncControls();
    render();

    partySel.addEventListener("change", function () {
      party = clampInt(partySel.value, 1, 6);
      saveState();
      render();
    });
    boxes.forEach(function (cb) {
      cb.addEventListener("change", function () {
        var i = parseInt(cb.value, 10);
        if (cb.checked) pickedMap[i] = true;
        else delete pickedMap[i];
        saveState();
        render();
      });
    });
    if (qInput) {
      qInput.addEventListener("input", filterItems);
      qInput.addEventListener("search", filterItems);
    }
    qsa("[data-tc-maple-preset]", root).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var mode = btn.getAttribute("data-tc-maple-preset");
        pickedMap = {};
        if (mode === "ex13") {
          (data.defaultPicked || []).forEach(function (i) { pickedMap[i] = true; });
        } else if (mode === "top12") {
          data.bosses.map(function (b, i) { return { i: i, b: b }; })
            .filter(function (x) { return x.b.cyc !== "month"; })
            .sort(function (a, c) { return c.b.v !== a.b.v ? c.b.v - a.b.v : a.i - c.i; })
            .slice(0, 12)
            .forEach(function (x) { pickedMap[x.i] = true; });
        }
        syncControls();
        saveState();
        render();
      });
    });
  }

  /* ------------------------------------------- 099-C LoL 증바람 증강 화면 */
  function initLolAug(root) {
    var data = readJson("lol-aug-data");
    if (!data || !Array.isArray(data.augments) || !Array.isArray(data.champs)) return;
    var champSel = qs("[data-tc-lol-champ]", root);
    var pickSels = [0, 1, 2].map(function (i) { return qs('[data-tc-lol-pick="' + i + '"]', root); });
    var cmpResult = qs("[data-tc-lol-result]", root);
    var qInput = qs("[data-tc-lol-q]", root);
    var gradeSel = qs("[data-tc-lol-grade]", root);
    var tierSel = qs("[data-tc-lol-tier]", root);
    var sortSel = qs("[data-tc-lol-sort]", root);
    var rowsBody = qs("[data-tc-lol-rows]", root);
    var countEl = qs("[data-tc-lol-count]", root);
    /* 214-B: embedded가 기본값. 확장 병합 시 이 배열·맵만 교체된다. */
    var augments = data.augments.slice();
    var champs = data.champs.slice();
    var augMap = {};
    var champMap = {};
    function rebuildMaps() {
      augMap = {};
      champMap = {};
      augments.forEach(function (a) { augMap[a.name] = a; });
      champs.forEach(function (c) { champMap[c.name] = c; });
    }
    rebuildMaps();

    function augMeta(a) {
      if (!a) return "";
      return [a.grade, a.tier ? a.tier + " 티어" : "",
              "픽률 " + Number(a.pick || 0).toFixed(1) + "%"]
        .filter(Boolean).join(" · ");
    }
    function augBrief(name) {
      var a = augMap[name];
      if (!a) return esc(name);
      return esc(a.name) + " (" + esc(augMeta(a)) + ") — " + esc(a.effect);
    }
    /* 214-B 미집계 정직 표기: 점수 없는 증강은 우열 단정 없이 기본 등급만. */
    function missingRow(name) {
      var a = augMap[name];
      return '<li><span class="tc-miss214">집계 데이터 없음(기본 등급 참고)</span> ' +
        esc(name) + (a ? " — " + esc(augMeta(a)) : "") + "</li>";
    }
    function renderCompare() {
      if (!champSel || !cmpResult) return;
      var picks = pickSels.map(function (el) { return el ? el.value : ""; });
      var champ = champMap[champSel.value] || null;
      var res = lolCompare3Pick(champ, picks, augMap);
      var html = "";
      if (res.state === "no-champ") {
        html = '<p class="tc-answer"><strong>상세 24명 밖 챔피언 — 추천 점수 없음</strong></p>' +
          '<p>우열을 단정하지 않고 등급·티어·픽률·효과만 표시합니다.</p>' +
          '<ul class="tc-list">' + picks.filter(Boolean).map(missingRow).join("") + "</ul>" +
          '<ul class="tc-list">' + picks.filter(Boolean).map(function (n) {
            return "<li>" + augBrief(n) + "</li>";
          }).join("") + "</ul>";
      } else if (res.state === "incomplete") {
        html = '<p class="tc-answer"><strong>증강 3개를 모두 선택하세요</strong></p>' +
          '<p>아직 ' + res.missingCount + '개가 비어 있습니다.</p>';
      } else if (res.state === "duplicate") {
        html = '<p class="tc-answer"><strong>중복 선택: ' + esc(res.dup) + '</strong></p>' +
          '<p>서로 다른 증강 3개를 고르세요.</p>';
      } else if (res.state === "no-basis") {
        html = '<p class="tc-answer"><strong>' + esc(champ.name) + ': 선택한 3개 모두 추천 점수 미등록</strong></p>' +
          '<p>우열을 단정하지 않고 등급·티어·픽률·효과만 표시합니다.</p>' +
          '<ul class="tc-list">' + res.rows.map(function (r) {
            return missingRow(r.name);
          }).join("") + "</ul>" +
          '<ul class="tc-list">' + res.rows.map(function (r) {
            return "<li>" + augBrief(r.name) + "</li>";
          }).join("") + "</ul>";
      } else {
        var lead = res.best.map(function (n) { return n + " " + champ.augScores[n] + "점"; }).join(" · ");
        var badge = res.ties ? "공동 1순위 강력 추천" : "1순위 강력 추천";
        var reasons = res.best.map(function (n) {
          var why = lolAugReason(augMap[n]);
          return why ? '<p class="tc-why214"><strong>핵심 이유</strong> ' +
            esc(n) + ": " + esc(why) + "</p>" : "";
        }).join("");
        var ranked = res.ranked.map(function (r) {
          var a = augMap[r.name];
          var basis = champ.augBasis && champ.augBasis[r.name];
          var basisKo = { verified: "실측", editorial: "편집", heuristic: "추정", unscored: "미집계" }[basis] || "";
          return "<li>" + esc(r.name) + " " + r.score + "점(" + lolGradeOf(r.score) + ")" +
            (basisKo ? " · " + basisKo + " 근거" : "") +
            (a ? " — " + esc(augMeta(a)) : "") + "</li>";
        }).join("");
        var miss = res.missing.length
          ? '<ul class="tc-list">' + res.missing.map(function (r) {
              return missingRow(r.name);
            }).join("") + "</ul>"
          : "";
        html = '<p class="tc-answer"><span class="tc-best214">' + badge + "</span> " +
          "<strong>" + esc(champ.name) + ": " + esc(lead) + (res.ties ? " 공동 1위" : " 1위") +
          "</strong></p>" + reasons +
          '<ul class="tc-list">' + ranked + "</ul>" + miss;
      }
      cmpResult.innerHTML = html + '<p class="tc-note">※ 추천 점수는 실경기 승률이 아닙니다.</p>';
    }
    function renderTable() {
      if (!rowsBody) return;
      var filtered = lolFilterAugments(augments, {
        q: qInput ? qInput.value : "",
        grade: gradeSel ? gradeSel.value : "전체",
        tier: tierSel ? tierSel.value : "전체",
        sort: sortSel ? sortSel.value : "pick"
      });
      if (countEl) countEl.textContent = filtered.length + "종 표시";
      if (!filtered.length) {
        rowsBody.innerHTML = '<tr><td colspan="6">조건에 맞는 증강이 없습니다.</td></tr>';
        return;
      }
      rowsBody.innerHTML = filtered.map(function (a) {
        return '<tr data-tc-aug-row="' + esc(a.name) + '">' +
          '<th scope="row">' + esc(a.name) + '</th>' +
          '<td><span class="tc-badge">' + esc(a.grade) + '</span></td>' +
          '<td><span class="tc-badge" data-tier="' + esc(a.tier) + '">' + esc(a.tier) + '</span></td>' +
          '<td class="tc-num">' + Number(a.pick || 0).toFixed(1) + '%</td>' +
          '<td>' + esc(a.cat) + '</td>' +
          '<td>' + esc(a.effect) + '</td></tr>';
      }).join("");
    }

    /* 214-B 빠른 검색 주입: 챔피언·증강 select 위에 초성·별칭 입력칸과
       후보 목록(절대배치 오버레이 — 열릴 때 레이아웃 이동 없음)을 붙인다.
       datalist는 브라우저가 부분문자열로만 걸러 초성 검색이 안 되므로
       직접 목록을 그린다. 후보 클릭/Enter 첫 후보로 select 값을 설정. */
    var quickSeq = 0;
    function champCandidates() {
      var list = champs.map(function (c) {
        return { value: c.name, label: c.name,
                 meta: c.tier ? c.tier + " 티어" : "",
                 keys: [c.name, c.id, c.en].concat(c.aliases || []) };
      });
      list.push({ value: "__other__", label: "그 외 챔피언",
                  meta: "상세 24명 밖", keys: ["그 외 챔피언", "그외"] });
      return list;
    }
    function augCandidates() {
      return augments.map(function (a) {
        return { value: a.name, label: a.name, meta: augMeta(a),
                 keys: [a.name].concat(a.aliases || []) };
      });
    }
    function attachQuickSearch(sel, label, candidatesFn) {
      if (!sel || !sel.parentNode || sel.getAttribute("data-tc-quick214")) return;
      sel.setAttribute("data-tc-quick214", "1");
      var field = sel.closest ? sel.closest("label") : null;
      var wrap = document.createElement("div");
      wrap.className = "tc-field214";
      if (field && field.parentNode) {
        field.parentNode.insertBefore(wrap, field);
        wrap.appendChild(field);
      } else {
        sel.parentNode.insertBefore(wrap, sel);
        wrap.appendChild(sel);
      }
      var box = document.createElement("div");
      box.className = "tc-quick214";
      var listId = "tc-quick214-" + (++quickSeq);
      var input = document.createElement("input");
      input.type = "search";
      input.className = "tc-quick-input214";
      input.placeholder = label + " 빠른 검색 (초성·별칭)";
      input.setAttribute("aria-label", label + " 빠른 검색 (초성·별칭)");
      input.setAttribute("aria-expanded", "false");
      input.setAttribute("aria-controls", listId);
      input.setAttribute("autocomplete", "off");
      var list = document.createElement("div");
      list.className = "tc-quick-list214";
      list.id = listId;
      list.hidden = true;
      box.appendChild(input);
      box.appendChild(list);
      wrap.insertBefore(box, wrap.firstChild);
      var current = [];
      function close() {
        list.hidden = true;
        input.setAttribute("aria-expanded", "false");
      }
      function choose(item) {
        if (!item) return;
        sel.value = item.value;
        input.value = "";
        close();
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      }
      function renderList() {
        var q = input.value.trim();
        if (!q) { current = []; close(); return; }
        current = candidatesFn().filter(function (it) {
          return lolSearchHit(q, it.keys);
        }).slice(0, 8);
        list.innerHTML = current.length
          ? current.map(function (it, i) {
              return '<button type="button" class="tc-quick-item214" data-i="' + i + '">' +
                "<span>" + esc(it.label) + "</span>" +
                (it.meta ? '<small>' + esc(it.meta) + "</small>" : "") + "</button>";
            }).join("")
          : '<p class="tc-quick-empty214">검색 결과 없음 — 초성이나 별칭으로 다시 입력하세요.</p>';
        list.hidden = false;
        input.setAttribute("aria-expanded", "true");
      }
      input.addEventListener("input", renderList);
      input.addEventListener("focus", renderList);
      input.addEventListener("keydown", function (e) {
        if (e.key === "Enter") {
          e.preventDefault();
          if (current.length) choose(current[0]);
        } else if (e.key === "Escape") {
          input.value = "";
          close();
        }
      });
      list.addEventListener("click", function (e) {
        var btn = e.target.closest ? e.target.closest("[data-i]") : null;
        if (btn) choose(current[Number(btn.getAttribute("data-i"))]);
      });
      document.addEventListener("click", function (e) {
        if (!box.contains(e.target)) close();
      });
    }
    attachQuickSearch(champSel, "챔피언", champCandidates);
    pickSels.forEach(function (sel, i) {
      attachQuickSearch(sel, "증강 " + (i + 1), augCandidates);
    });

    /* 214-B 확장 로더/폴백: 전역 데이터·URL 또는 root dataset.augmentsSrc가
       있을 때만 병합한다. 없으면 fetch 자체를 시도하지 않아 콘솔 404가 없다.
       실패하면 조용히 embedded를 유지한다. */
    function rebuildOptions() {
      if (champSel) {
        var cv = champSel.value;
        champSel.innerHTML = champs.map(function (c) {
          return '<option value="' + esc(c.name) + '">' + esc(c.name) +
            (c.tier ? " (" + esc(c.tier) + ")" : "") + "</option>";
        }).join("") + '<option value="__other__">그 외 챔피언 (상세 24명 밖)</option>';
        champSel.value = champMap[cv] || cv === "__other__" ? cv : (champs[0] || {}).name || "";
      }
      var sorted = augments.slice().sort(function (a, b) {
        return (b.pick || 0) - (a.pick || 0) ||
          String(a.name).localeCompare(String(b.name), "ko");
      });
      pickSels.forEach(function (sel) {
        if (!sel) return;
        var v = sel.value;
        sel.innerHTML = sorted.map(function (a) {
          return '<option value="' + esc(a.name) + '">' + esc(a.name) +
            " (" + esc(a.grade) + " · " + esc(a.tier) + ")</option>";
        }).join("");
        if (augMap[v]) sel.value = v;
      });
    }
    function applyExtension(payload) {
      var extAugs = Array.isArray(payload) ? payload
        : (payload && Array.isArray(payload.augments) ? payload.augments : null);
      var extChamps = payload && Array.isArray(payload.champs) ? payload.champs : null;
      if (!extAugs && !extChamps) return;
      if (extAugs) augments = lolMergeByName(augments, extAugs);
      if (extChamps) champs = lolMergeByName(champs, extChamps);
      rebuildMaps();
      rebuildOptions();
      renderCompare();
      renderTable();
    }
    function fetchExtension(url) {
      if (!url || typeof fetch !== "function") return;
      fetch(url).then(function (r) {
        if (!r.ok) throw new Error("augments " + r.status);
        return r.json();
      }).then(applyExtension).catch(function () { /* embedded 유지 */ });
    }

    /* 217-B: aram-augment-scores SSOT opt-in. data-scores-src/전역이 있을 때만 fetch. */
    function applyScores(payload) {
      var rows = Array.isArray(payload) ? payload
        : (payload && (payload.scores || payload.rows || payload.data)) || null;
      if (!rows && payload && typeof payload === "object") {
        rows = [];
        Object.keys(payload).forEach(function (ck) {
          var v = payload[ck];
          if (v && typeof v === "object") Object.keys(v).forEach(function (ak) {
            var r = v[ak];
            rows.push(typeof r === "object" ? Object.assign({ champion: ck, augment: ak }, r)
              : { champion: ck, augment: ak, score: r });
          });
        });
      }
      /* 실스키마: champions[].augScores{증강:점수} · scoreBasis{증강:basis} */
      if (payload && Array.isArray(payload.champions)) {
        var hit = false;
        payload.champions.forEach(function (pc) {
          var champ = champMap[pc.name];
          if (!champ || !pc.augScores) return;
          champ.augScores = Object.assign({}, champ.augScores || {}, pc.augScores);
          champ.augBasis = Object.assign({}, champ.augBasis || {}, pc.scoreBasis || {});
          hit = true;
        });
        if (hit) { renderCompare(); return; }
      }
      if (!Array.isArray(rows) || !rows.length) return;
      var touched = false;
      rows.forEach(function (r) {
        if (!r || typeof r !== "object") return;
        var champ = champMap[r.champion || r.champ || r.championName];
        var augName = r.augment || r.aug || r.augmentName || r.name;
        var score = r.score != null ? r.score : r.value;
        if (!champ || !augName || score == null || isNaN(Number(score))) return;
        champ.augScores = champ.augScores || {};
        champ.augBasis = champ.augBasis || {};
        champ.augScores[augName] = Number(score);
        if (r.scoreBasis || r.basis) champ.augBasis[augName] = r.scoreBasis || r.basis;
        touched = true;
      });
      if (touched) renderCompare();
    }
    function useScores(v) {
      if (typeof v === "string" && v) {
        if (typeof fetch !== "function") return;
        fetch(v).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
          .then(applyScores).catch(function () { /* embedded 유지 */ });
      } else if (v) applyScores(v);
    }

    [champSel].concat(pickSels).forEach(function (el) {
      if (el) el.addEventListener("change", renderCompare);
    });
    [qInput, gradeSel, tierSel, sortSel].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", renderTable);
      el.addEventListener("change", renderTable);
      if (el === qInput) el.addEventListener("search", renderTable);
    });
    renderCompare();
    renderTable();
    function useExtension(v) {
      if (typeof v === "string" && v) fetchExtension(v);
      else if (v) applyExtension(v);
    }
    if (typeof window !== "undefined") {
      /* 확장 스크립트가 이 파일보다 늦게 전역을 채워도 즉시 병합되게 감시.
         전역이 끝내 없으면 fetch를 시도하지 않는다(콘솔 404 방지). */
      try {
        var extVal = window.__TIERQ_LOL_AUGMENTS__;
        Object.defineProperty(window, "__TIERQ_LOL_AUGMENTS__", {
          configurable: true, enumerable: true,
          get: function () { return extVal; },
          set: function (v) { extVal = v; useExtension(v); }
        });
        if (extVal) useExtension(extVal);
        else if (root.dataset && root.dataset.augmentsSrc) fetchExtension(root.dataset.augmentsSrc);
        if (window.__TIERQ_LOL_SCORES__) useScores(window.__TIERQ_LOL_SCORES__);
        else if (root.dataset && root.dataset.scoresSrc) useScores(root.dataset.scoresSrc);
      } catch (e) {
        useExtension(window.__TIERQ_LOL_AUGMENTS__);
      }
    }
  }

  /* ------------------------------------------- 101-B ARC 화면 */
  function fmt1(v) { return v == null ? "—" : Number(v).toFixed(1); }
  function initArc(root) {
    var data = readJson("arc-weapon-data");
    if (!data || !Array.isArray(data.weapons)) return;
    var weaponMap = {};
    data.weapons.forEach(function (w) { weaponMap[w.n] = w; });
    var cmpSels = [0, 1].map(function (i) { return qs('[data-tc-arc-cmp="' + i + '"]', root); });
    var metricSel = qs("[data-tc-arc-metric]", root);
    var cmpResult = qs("[data-tc-arc-cmp-result]", root);
    var metricLabels = { dps: "이론 DPS", magdmg: "한 탄창 피해", range: "사거리", dmg: "피해" };
    function renderCompare() {
      if (!cmpResult || !cmpSels[0] || !cmpSels[1]) return;
      var names = cmpSels.map(function (el) { return el.value; });
      var metric = metricSel ? metricSel.value : "dps";
      var res = arcCompare(names, metric, weaponMap);
      var head;
      if (res.state === "ok") {
        head = names[0] + " " + metricLabels[metric] + " " + fmt1(res.values[names[0]]) +
          " · " + names[1] + " " + fmt1(res.values[names[1]]) +
          " — " + res.winner + " +" + fmt1(res.diff);
      } else if (res.state === "conditional") {
        head = "조건부 수치가 섞여 우열을 단정하지 않습니다 (" + names.join(" vs ") + ")";
      } else if (res.state === "tie") {
        head = names.join(" · ") + " " + metricLabels[metric] + " 동률 " + fmt1(res.values[names[0]]);
      } else if (res.state === "missing") {
        head = "비교할 수치가 없는 무기입니다 (" + names.join(" vs ") + ")";
      } else {
        head = "무기 2정을 선택하세요";
      }
      cmpResult.innerHTML = '<p class="tc-answer"><strong>' + esc(head) + "</strong></p>" +
        '<p class="tc-note">이론값은 전탄 명중·재장전 제외 기준입니다.</p>';
    }
    var qInput = qs("[data-tc-arc-q]", root);
    var clsSel = qs("[data-tc-arc-cls]", root);
    var ammoSel = qs("[data-tc-arc-ammo]", root);
    var pvpSel = qs("[data-tc-arc-pvp]", root);
    var pveSel = qs("[data-tc-arc-pve]", root);
    var sortSel = qs("[data-tc-arc-sort]", root);
    var rowsBody = qs("[data-tc-arc-rows]", root);
    var countEl = qs("[data-tc-arc-count]", root);
    function tierBadge(t) {
      return '<span class="tc-badge" data-tier="' + esc(t) + '">' + esc(t) + "</span>";
    }
    function renderTable() {
      if (!rowsBody) return;
      var filtered = arcFilterWeapons(data.weapons, {
        q: qInput ? qInput.value : "", cls: clsSel ? clsSel.value : "전체",
        ammo: ammoSel ? ammoSel.value : "전체", pvp: pvpSel ? pvpSel.value : "전체",
        pve: pveSel ? pveSel.value : "전체", sort: sortSel ? sortSel.value : "dps"
      });
      if (countEl) countEl.textContent = filtered.length + "종 표시";
      if (!filtered.length) {
        rowsBody.innerHTML = '<tr><td colspan="12">조건에 맞는 무기가 없습니다.</td></tr>';
        return;
      }
      rowsBody.innerHTML = filtered.map(function (w) {
        return '<tr data-tc-weapon-row="' + esc(w.n) + '"><th scope="row">' + esc(w.n) + "</th>" +
          "<td>" + esc(w.cls) + "</td>" +
          "<td>" + esc(w.ammoLabel) + " <small>관통 " + esc(w.pen) + "</small></td>" +
          "<td>" + esc(w.rar) + "</td><td>" + tierBadge(w.pvp) + "</td><td>" + tierBadge(w.pve) + "</td>" +
          '<td class="tc-num">' + esc(w.dmg) + '</td><td class="tc-num">' + esc(w.rpm) + "</td>" +
          '<td class="tc-num">' + esc(w.mag) + '</td><td class="tc-num">' + fmt1(arcDps(w)) + "</td>" +
          '<td class="tc-num">' + fmt1(arcMagDmg(w)) + '</td><td class="tc-num">' + fmt1(w.range) + "</td></tr>";
      }).join("");
    }
    var augSel = qs("[data-tc-arc-aug]", root);
    var shieldSel = qs("[data-tc-arc-shield]", root);
    var w1Sel = qs("[data-tc-arc-w1]", root);
    var w2Sel = qs("[data-tc-arc-w2]", root);
    var ammoInput = qs("[data-tc-arc-ammo-count]", root);
    var planResult = qs("[data-tc-arc-plan-result]", root);
    function renderPlan() {
      if (!planResult || !augSel || !shieldSel || !w1Sel) return;
      var res = arcLoadout(data.planner, weaponMap, augSel.value, shieldSel.value,
        w1Sel.value, w2Sel ? w2Sel.value : "", ammoInput ? ammoInput.value : 0);
      if (res.state !== "ok") {
        planResult.innerHTML = '<p class="tc-answer"><strong>로드아웃을 계산할 수 없습니다</strong></p>';
        return;
      }
      var warnText = res.warn === "incompatible"
        ? "방패 호환 오류 — " + res.aug.n + "은(는) " + res.shield.n + "와 맞지 않습니다."
        : res.warn === "weight"
          ? "무게 경고 — 탄약만으로 한도의 70%를 넘습니다."
          : "방패 호환 정상 · 경고 없음.";
      var subText = res.secondaryAmmoDiffers
        ? "보조무기 " + res.secondary.n + "는 탄약 종류가 달라 별도 탄약이 필요합니다(무게 미포함)."
        : "보조무기와 탄약 종류가 같습니다(보조무기 탄약 무게는 미포함).";
      planResult.innerHTML =
        '<p class="tc-answer"><strong>' + esc(res.primary.n) + " 탄약 " + res.ammo +
        "발 무게 " + fmt1(res.weight) + " · 중량 한도 " + esc(res.limit) +
        " · " + res.stacks + "스택</strong></p>" +
        "<p>" + esc(warnText) + " " + esc(subText) + "</p>";
    }
    cmpSels.concat([metricSel]).forEach(function (el) {
      if (el) el.addEventListener("change", renderCompare);
    });
    [qInput, clsSel, ammoSel, pvpSel, pveSel, sortSel].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", renderTable);
      el.addEventListener("change", renderTable);
      if (el === qInput) el.addEventListener("search", renderTable);
    });
    [augSel, shieldSel, w1Sel, w2Sel, ammoInput].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", renderPlan);
      el.addEventListener("change", renderPlan);
    });
    renderCompare();
    renderTable();
    renderPlan();
  }

  /* ------------------------------------------- 101-B STS2 화면 */
  function initSts2(root) {
    var data = readJson("sts2-card-data");
    if (!data || !Array.isArray(data.cards) || !Array.isArray(data.characters)) return;
    var charMap = {};
    data.characters.forEach(function (c) { charMap[c.id] = c; });
    var deckCharSel = qs("[data-tc-sts2-deck-char]", root);
    var deckArcheSel = qs("[data-tc-sts2-deck-arche]", root);
    var deckResult = qs("[data-tc-sts2-deck-result]", root);
    function renderDeck() {
      if (!deckResult || !deckCharSel) return;
      var char = charMap[deckCharSel.value] || data.characters[0];
      if (deckArcheSel && deckArcheSel.getAttribute("data-char") !== char.id) {
        deckArcheSel.innerHTML = (char.arche || []).map(function (a) {
          return '<option value="' + esc(a.id) + '">' + esc(a.name) + "</option>";
        }).join("");
        deckArcheSel.setAttribute("data-char", char.id);
      }
      var res = sts2DeckSummary(char, data.cards, deckArcheSel ? deckArcheSel.value : "");
      var arche = res.arche || {};
      var sText = res.sCards.length ? res.sCards.join(" · ") : "미평가(베타)";
      deckResult.innerHTML =
        '<p class="tc-answer"><strong>' + esc(char.ko) + " · " + esc(arche.name || "") +
        " — " + esc(arche.win || "") + "</strong></p>" +
        "<p>S티어 카드: " + esc(sText) + ". 핵심 카드 " +
        esc((arche.core || []).join(" · ")) + ".</p>" +
        "<p>" + esc(arche.tip || "") + "</p>";
    }
    var qInput = qs("[data-tc-sts2-q]", root);
    var charSel = qs("[data-tc-sts2-char]", root);
    var tierSel = qs("[data-tc-sts2-tier]", root);
    var kindSel = qs("[data-tc-sts2-kind]", root);
    var costSel = qs("[data-tc-sts2-cost]", root);
    var sortSel = qs("[data-tc-sts2-sort]", root);
    var rowsBody = qs("[data-tc-sts2-rows]", root);
    var countEl = qs("[data-tc-sts2-count]", root);
    function renderTable() {
      if (!rowsBody) return;
      var filtered = sts2FilterCards(data.cards, {
        q: qInput ? qInput.value : "", char: charSel ? charSel.value : "전체",
        tier: tierSel ? tierSel.value : "전체", kind: kindSel ? kindSel.value : "전체",
        cost: costSel ? costSel.value : "전체", sort: sortSel ? sortSel.value : "tier"
      });
      if (countEl) countEl.textContent = filtered.length + "항목 표시";
      if (!filtered.length) {
        rowsBody.innerHTML = '<tr><td colspan="7">조건에 맞는 카드가 없습니다.</td></tr>';
        return;
      }
      rowsBody.innerHTML = filtered.map(function (c) {
        var tierLabel = c.t === "-" ? "미평가" : c.t;
        return '<tr data-tc-card-row="' + esc(c.n) + '"><th scope="row">' + esc(c.n) + "</th>" +
          "<td>" + esc(c.charKo) + (c.beta ? " (베타)" : "") + "</td>" +
          '<td><span class="tc-badge" data-tier="' + esc(c.t) + '">' + esc(tierLabel) + "</span></td>" +
          '<td class="tc-num">' + esc(c.c) + "</td><td>" + esc(c.k) + "</td><td>" + esc(c.r) + "</td>" +
          "<td>" + esc(c.d) + "</td></tr>";
      }).join("");
    }
    [deckCharSel, deckArcheSel].forEach(function (el) {
      if (el) el.addEventListener("change", renderDeck);
    });
    [qInput, charSel, tierSel, kindSel, costSel, sortSel].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", renderTable);
      el.addEventListener("change", renderTable);
      if (el === qInput) el.addEventListener("search", renderTable);
    });
    renderDeck();
    renderTable();
  }


  function initPity(root, kind) {
    var data = readJson(kind + "-data");
    if (!data) return;
    var typeSel = qs("[data-tc-pity-type]", root);
    var nowInput = qs("[data-tc-pity-now]", root);
    var guarSel = qs("[data-tc-pity-guaranteed]", root);
    var ownedInput = qs("[data-tc-pity-owned]", root);
    var result = qs("[data-tc-pity-result]", root);
    if (!typeSel || !nowInput || !result) return;
    function num(el, fb) { var v = parseInt(el && el.value, 10); return isFinite(v) ? v : fb; }
    function render() {
      var t = data.types[typeSel.value] || data.types[Object.keys(data.types)[0]];
      var hard = t.hardPity;
      var pity = Math.max(0, Math.min(hard - 1, num(nowInput, 0)));
      var owned = Math.max(0, num(ownedInput, 0));
      var remaining = hard - pity;
      var maxWishes = (guarSel && guarSel.value === "1") || t.featured === false ? remaining : remaining + hard;
      var affordable = Math.floor(owned / data.cost);
      var shortfall = Math.max(0, maxWishes - affordable);
      result.innerHTML = "<p class=\"tc-answer\"><strong>5성까지 " + remaining + "회, 픽업 최악 " +
        maxWishes + "회 · " + (maxWishes * data.cost).toLocaleString("ko-KR") + data.currency + "</strong></p>" +
        "<p>보유분으로 " + affordable + "회 가능하고, 최악 기준 부족분은 " + shortfall + "회 · " +
        (shortfall * data.cost).toLocaleString("ko-KR") + data.currency + "입니다.</p>";
      try { localStorage.setItem(data.storage, JSON.stringify({type:typeSel.value,pity:pity,guaranteed:guarSel?guarSel.value:"0",owned:owned})); } catch(e) {}
    }
    try {
      var saved = JSON.parse(localStorage.getItem(data.storage) || "null");
      if (saved) { if (data.types[saved.type]) typeSel.value = saved.type;
        nowInput.value = saved.pity; if (guarSel) guarSel.value = saved.guaranteed;
        if (ownedInput) ownedInput.value = saved.owned; }
    } catch(e) {}
    [typeSel, nowInput, guarSel, ownedInput].forEach(function(el){
      if (!el) return; el.addEventListener("input", render); el.addEventListener("change", render);
    });
    render();
  }

  /* ------------------------------------------- 105-B 스타포스 화면 */
  function initStarforce(root) {
    var data = readJson("maplestory-starforce-data");
    if (!data) return;
    var levelSel = qs("[data-tc-sf-level]", root);
    var fromSel = qs("[data-tc-sf-from]", root);
    var toSel = qs("[data-tc-sf-to]", root);
    var result = qs("[data-tc-sf-result]", root);
    if (!levelSel || !fromSel || !toSel || !result) return;
    var optEls = qsa("[data-tc-sf-opt]", root);
    function render(save) {
      var opts = {};
      optEls.forEach(function (el) { opts[el.getAttribute("data-tc-sf-opt")] = !!el.checked; });
      var c = starforceCalc(data, levelSel.value, fromSel.value, toSel.value, opts);
      if (String(c.to) !== toSel.value) toSel.value = String(c.to);
      if (save && data.storage) {
        try { localStorage.setItem(data.storage, JSON.stringify({
          lv: c.level, from: c.from, to: c.to, disc: 0,
          starCatch: !!opts.starCatch, shining: !!opts.shining,
          destroy30: !!opts.destroy30, free: false, safeguard: !!opts.safeguard })); }
        catch (e) { /* 저장만 실패 */ }
      }
      result.innerHTML = '<p class="tc-answer"><strong>' + c.level + "제 " + c.from +
        "\u2192" + c.to + "성: 기대비용 " + esc(formatMeso(c.cost)) + " 메소, 기대 파괴 " +
        c.destroy.toFixed(2) + "회, 파괴 없이 도달 " + c.safePct.toFixed(1) +
        "%</strong></p><p>평균 시도 " + Math.round(c.tries) +
        "회 기준입니다. 기대값은 평균이며 파괴 뒤 복구 비용은 더하지 않습니다.</p>";
    }
    [levelSel, fromSel, toSel].concat(optEls).forEach(function (el) {
      el.addEventListener("change", function () { render(true); });
    });
    render(false);
  }

  /* ------------------------------------------- 105-B 명조 튜닝 화면 */
  function initConvene(root) {
    var data = readJson("wuwa-convene-data");
    if (!data) return;
    var goalSel = qs("[data-tc-convene-goal]", root);
    var pityInput = qs("[data-tc-convene-pity]", root);
    var guarEl = qs("[data-tc-convene-guaranteed]", root);
    var result = qs("[data-tc-convene-result]", root);
    if (!goalSel || !pityInput || !result) return;
    function render(save) {
      var c = conveneCalc(pityInput.value, guarEl && guarEl.checked, goalSel.value,
        data.hardPity, data.astritePerPull);
      if (save && data.storage) {
        try { localStorage.setItem(data.storage, JSON.stringify({
          goal: c.goal, pity: c.pity, guaranteed: c.guaranteed })); }
        catch (e) { /* 저장만 실패 */ }
      }
      var label = c.goal === "featured_weapon" ? "픽업 무기"
        : c.goal === "any_5star" ? "아무 5성" : "픽업 캐릭터";
      result.innerHTML = '<p class="tc-answer"><strong>' + esc(label) + " · 천장 " + c.pity +
        (c.guaranteed ? " · 다음 5성 픽업 확정" : "") + ": 최대 " + c.maxPulls +
        "뽑, 별의 소리 " + c.astrite.toLocaleString("ko-KR") +
        "</strong></p><p>천장 보장 기준 최대 필요량입니다. 별의 소리 " + data.astritePerPull +
        " 교환비와 소프트 천장 약 " + data.softPity + "회는 추정·참고(공식 문서 미확인)입니다.</p>";
    }
    [goalSel, pityInput, guarEl].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", function () { render(true); });
      el.addEventListener("change", function () { render(true); });
    });
    render(false);  }


  /* 107-B: 장문 도구 섹션 점프 칩 + 스크롤스파이 (모바일 첫 화면 스크롤 피로 감소) */
  function initJumpNav(root) {
    var heads = qsa("h2", root).filter(function (h) { return h.textContent.trim(); });
    if (heads.length < 3 || root.querySelector(".tc-jump")) return;
    var nav = document.createElement("nav");
    nav.className = "tc-jump";
    nav.setAttribute("data-component", "ToolJumpNav");
    nav.setAttribute("aria-label", "섹션 바로가기");
    var links = heads.map(function (h, i) {
      if (!h.id) h.id = "tc-sec-" + (i + 1);
      var a = document.createElement("a");
      a.href = "#" + h.id;
      a.textContent = h.textContent.trim();
      nav.appendChild(a);
      return a;
    });
    root.insertBefore(nav, root.firstChild);
    if ("IntersectionObserver" in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (!e.isIntersecting) return;
          links.forEach(function (a) {
            var on = a.getAttribute("href") === "#" + e.target.id;
            a.classList.toggle("is-on", on);
            if (on) a.setAttribute("aria-current", "location");
            else a.removeAttribute("aria-current");
            if (on) nav.scrollTo({ left: a.offsetLeft - (nav.clientWidth - a.clientWidth) / 2, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
          });
        });
      }, { rootMargin: "-30% 0px -60% 0px" });
      heads.forEach(function (h) { io.observe(h); });
    }
  }

  /* 110-B: 결과 복사·공유 버튼 + 최근 본 도구 */
  function initToolShare(root) {
    var title = (document.querySelector("h1") || {}).textContent || document.title;
    title = String(title).trim();
    try {
      var key = "nexa:recent-tools:v1";
      var prev = JSON.parse(localStorage.getItem(key) || "[]");
      var others = (Array.isArray(prev) ? prev : []).filter(function (e) {
        return e && typeof e.path === "string" && /^\/(?!\/)/.test(e.path) &&
          e.path !== location.pathname;
      }).slice(0, 4);
      localStorage.setItem(key, JSON.stringify(
        recentToolsUpdate(prev, { path: location.pathname, title: title }, 5)));
      if (others.length) {
        var nav = document.createElement("nav");
        nav.className = "tc-recent";
        nav.setAttribute("data-component", "RecentTools");
        nav.setAttribute("aria-label", "최근 본 도구");
        nav.innerHTML = '<span class="tc-recent-label">최근 본 도구</span>' + others.map(function (e) {
          return '<a href="' + esc(e.path) + '">' + esc(e.title) + "</a>";
        }).join("");
        var jump = root.querySelector(".tc-jump");
        if (jump && jump.nextSibling) root.insertBefore(nav, jump.nextSibling);
        else if (jump) root.appendChild(nav);
        else root.insertBefore(nav, root.firstChild);
      }
    } catch (e) { /* 저장 실패해도 도구는 동작 */ }
    qsa(".tc-result", root).forEach(function (result) {
      if (result.nextSibling && result.nextSibling.className === "tc-share-bar") return;
      var bar = document.createElement("div");
      bar.className = "tc-share-bar";
      bar.setAttribute("data-component", "ToolResultShare");
      var copy = document.createElement("button");
      copy.type = "button"; copy.className = "tc-btn"; copy.textContent = "결과 복사";
      copy.setAttribute("aria-live", "polite");
      copy.addEventListener("click", function () {
        var text = resultShareText(title, result.innerText || result.textContent, location.href);
        function feedback(msg) {
          copy.textContent = msg;
          setTimeout(function () { copy.textContent = "결과 복사"; }, 1500);
        }
        function fallback() {
          var ta = document.createElement("textarea");
          ta.value = text; ta.setAttribute("readonly", "");
          ta.style.position = "fixed"; ta.style.opacity = "0";
          document.body.appendChild(ta); ta.select();
          var ok = false;
          try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
          document.body.removeChild(ta);
          feedback(ok ? "복사됨" : "복사 실패 — 길게 눌러 복사");
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(
            function () { feedback("복사됨"); }, fallback);
        } else { fallback(); }
      });
      bar.appendChild(copy);
      if (navigator.share) {
        var share = document.createElement("button");
        share.type = "button"; share.className = "tc-btn"; share.textContent = "공유";
        share.addEventListener("click", function () {
          navigator.share({ title: title,
            text: resultShareText("", result.innerText || result.textContent, ""),
            url: location.href.split("#")[0] }).catch(function () {});
        });
        bar.appendChild(share);
      }
      result.parentNode.insertBefore(bar, result.nextSibling);
    });
  }
  function init() {
    qsa("[data-tool-content]").forEach(function (root) {
      var kind = root.getAttribute("data-tool-content");
      initJumpNav(root);
      if (kind === "tft-item-combiner") initTft(root);
      else if (kind === "genshin-reactions") initGenshin(root);
      else if (kind === "pokemon-type-chart") initPokemon(root);
      else if (kind === "genshin-resin-calculator") initStamina(root, "resin");
      else if (kind === "starrail-trailblaze-power-calculator") initStamina(root, "trailblaze");
      else if (kind === "wuwa-waveplate-calculator") initWaveplate(root);
      else if (kind === "pokemon-speed-calculator") initPokemonSpeed(root);
      else if (kind === "maplestory-boss-crystal-calculator") initMapleBoss(root);
      else if (kind === "lol-aram-augment-tier") initLolAug(root);
      else if (kind === "arc-raiders-weapon-loadout-tier") initArc(root);
      else if (kind === "sts2-card-character-tier") initSts2(root);
      else if (kind === "genshin-pity-calculator" || kind === "starrail-warp-calculator") initPity(root, kind);
      else if (kind === "maplestory-starforce-calculator") initStarforce(root);
      else if (kind === "wuwa-convene-calculator") initConvene(root);
      initToolShare(root);
    });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
  /* 141-B: 도구 15종 ?s= 복원 모듈을 같은 자산 폴더에서 불러온다.
     빌더(scripts)는 tool-pages.js 만 싣는 계약이라 여기서 연결한다. */
  try {
    var cur = document.currentScript && document.currentScript.src;
    if (cur && cur.indexOf("tool-pages.js") >= 0 && !window.__nexaToolShare141) {
      var s141 = document.createElement("script");
      s141.src = cur.replace("tool-pages.js", "nexa-tool-share.js");
      s141.defer = true;
      document.head.appendChild(s141);
    }
  } catch (e) { /* 공유 복원 실패해도 계산기는 동작 */ }
})();
