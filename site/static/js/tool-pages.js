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

  var api = {
    tftCombo: tftCombo, tftCraftable: tftCraftable, tftNear: tftNear, parseInv: parseInv,
    genshinMatch: genshinMatch, genshinPossible: genshinPossible,
    genshinResonance: genshinResonance, emBonus: emBonus,
    pokemonBuckets: pokemonBuckets, pokemonOffense: pokemonOffense,
    staminaCalc: staminaCalc, durationLabel: durationLabel,
    waveplateCalc: waveplateCalc, pokemonSpeed: pokemonSpeed,
    pokemonSpeedRank: pokemonSpeedRank, spRemaining: spRemaining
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
      if (navigator.clipboard) navigator.clipboard.writeText(url);
      share.textContent = "링크 복사됨";
      setTimeout(function () { share.textContent = "조합 링크 복사"; }, 1500);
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

  function init() {
    qsa("[data-tool-content]").forEach(function (root) {
      var kind = root.getAttribute("data-tool-content");
      if (kind === "tft-item-combiner") initTft(root);
      else if (kind === "genshin-reactions") initGenshin(root);
      else if (kind === "pokemon-type-chart") initPokemon(root);
      else if (kind === "genshin-resin-calculator") initStamina(root, "resin");
      else if (kind === "starrail-trailblaze-power-calculator") initStamina(root, "trailblaze");
      else if (kind === "wuwa-waveplate-calculator") initWaveplate(root);
      else if (kind === "pokemon-speed-calculator") initPokemonSpeed(root);
    });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
