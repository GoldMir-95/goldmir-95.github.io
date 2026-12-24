/* NEXA 공통 — '같이 할 사람 찾기' 카드 엔진 (LoL · TFT · 향후 ARC Raiders 공용)
 *
 * 각 허브에는 카드 골격(#party-finder · #pf-opts · #party-preview · #party-copy · #party-status · #party-timer)과
 * 게임별 선택지만 담은 <script id="party-finder-config" type="application/json"> 만 둡니다.
 * 이 파일이 옵션 칩 렌더링 · 모집 문구 실시간 조립 · '지금 바로' 30분 만료(KST HH:MM)와 1초 카운트다운 ·
 * 원탭 복사(Clipboard API → execCommand 폴백 → '복사됨 ✓' 피드백)를 공통으로 처리합니다.
 * 개인 ID(Riot ID·소환사명·디스코드 ID) 입력·노출 필드는 두지 않습니다.
 *
 * 설정(config) 형식:
 *   { "prefix": "[LoL]", "tail": "…",
 *     "groups": [ { "key": "purpose", "label": "목적", "options": [ { "id": "solo", "label": "솔랭·듀오" } ] },
 *                 { "key": "start", "label": "시작", "kind": "start",
 *                   "options": [ { "id": "now", "label": "지금 바로", "now": true }, … ] }, … ],
 *     "defaults": { "purpose": "solo", "start": "now", … } }
 */
(function (global) {
  "use strict";

  var TTL_MS = 30 * 60 * 1000;
  var DEFAULT_TAIL = "같이 하실 분 구해요. 관심 있으면 댓글이나 답글로 알려 주세요.";

  function pad2(n) { return (n < 10 ? "0" : "") + n; }
  function kstHHMM(ms) {
    var d = new Date(ms + 9 * 3600 * 1000);
    return pad2(d.getUTCHours()) + ":" + pad2(d.getUTCMinutes());
  }
  function countdown(ms) {
    var total = Math.ceil(Math.max(0, ms) / 1000);
    return pad2(Math.floor(total / 60)) + ":" + pad2(total % 60);
  }

  function normalizeConfig(cfg) {
    var groups = (cfg && cfg.groups) || [];
    var out = { prefix: (cfg && cfg.prefix) || "", tail: (cfg && cfg.tail) || DEFAULT_TAIL, groups: [] };
    var defaults = (cfg && cfg.defaults) || {};
    for (var i = 0; i < groups.length; i++) {
      var g = groups[i];
      var gClone = { key: String(g.key), label: String(g.label || ""), kind: g.kind || "", options: [] };
      var firstId = "";
      for (var j = 0; j < g.options.length; j++) {
        var o = g.options[j];
        var oClone = { id: String(o.id), label: String(o.label || ""), now: !!o.now };
        gClone.options.push(oClone);
        if (!firstId) firstId = oClone.id;
      }
      if (gClone.kind === "start") {
        var nowOpt = null;
        for (var k = 0; k < gClone.options.length; k++) {
          if (gClone.options[k].now) { nowOpt = gClone.options[k]; break; }
        }
        if (!nowOpt && gClone.options.length) { gClone.options[0].now = true; nowOpt = gClone.options[0]; }
        gClone.nowId = nowOpt ? nowOpt.id : "";
        gClone.nowLabel = nowOpt ? nowOpt.label : "";
      }
      var def = defaults[gClone.key];
      gClone.defaultId = (def !== undefined && def !== null && optionLabelOf(gClone, def) !== "") ? String(def) : firstId;
      out.groups.push(gClone);
    }
    return out;
  }

  function optionLabelOf(group, id) {
    for (var i = 0; i < group.options.length; i++) {
      if (group.options[i].id === String(id)) return group.options[i].label;
    }
    return "";
  }
  function startGroupOf(cfg) {
    for (var i = 0; i < cfg.groups.length; i++) {
      if (cfg.groups[i].kind === "start") return cfg.groups[i];
    }
    return null;
  }
  function isNow(state, cfg) {
    var sg = startGroupOf(cfg);
    return !!sg && String(state[sg.key]) === String(sg.nowId);
  }
  function startPhrase(state, cfg, expiresAt, nowMs) {
    var sg = startGroupOf(cfg);
    if (!sg) return "";
    var label = optionLabelOf(sg, state[sg.key]);
    if (!isNow(state, cfg)) return label;
    if (expiresAt > nowMs) return label + " (" + kstHHMM(expiresAt) + " 만료 · 30분)";
    return label + " (만료됨)";
  }

  function partyText(cfg, state, expiresAt, nowMs) {
    var parts = [];
    for (var i = 0; i < cfg.groups.length; i++) {
      var g = cfg.groups[i];
      parts.push(g.kind === "start" ? startPhrase(state, cfg, expiresAt, nowMs) : optionLabelOf(g, state[g.key]));
    }
    var head = cfg.prefix ? cfg.prefix + " " + parts.join(" · ") : parts.join(" · ");
    return head + "\n" + cfg.tail;
  }

  function timerText(cfg, state, expiresAt, nowMs) {
    if (!isNow(state, cfg)) return "";
    var sg = startGroupOf(cfg);
    if (expiresAt > nowMs) return countdown(expiresAt - nowMs) + " 남음 · " + kstHHMM(expiresAt) + " 만료";
    return "만료됨 · " + sg.nowLabel + "를 다시 누르면 갱신";
  }

  function create(rawCfg, doc, nowFn) {
    doc = doc || global.document;
    var cfg = normalizeConfig(rawCfg);
    var now = typeof nowFn === "function" ? nowFn : function () { return Date.now(); };
    var state = {};
    var chips = [];
    var copyTimer = null;
    var startedAt = now();
    for (var i = 0; i < cfg.groups.length; i++) state[cfg.groups[i].key] = cfg.groups[i].defaultId;
    var expiresAt = startedAt + TTL_MS;

    function el(id) { return doc.getElementById(id); }
    function groupByKey(key) {
      for (var g = 0; g < cfg.groups.length; g++) {
        if (cfg.groups[g].key === key) return cfg.groups[g];
      }
      return null;
    }

    function render(nowMs) {
      var t = nowMs === undefined ? now() : nowMs;
      var preview = el("party-preview");
      if (preview) preview.textContent = partyText(cfg, state, expiresAt, t);
      var timer = el("party-timer");
      if (timer) {
        if (isNow(state, cfg)) {
          timer.hidden = false;
          timer.textContent = timerText(cfg, state, expiresAt, t);
          timer.className = "pf-timer" + (expiresAt > t ? "" : " is-expired");
        } else {
          timer.hidden = true;
          timer.textContent = "";
          timer.className = "pf-timer";
        }
      }
    }

    function updatePressed() {
      for (var c = 0; c < chips.length; c++) {
        chips[c].el.setAttribute("aria-pressed", String(String(state[chips[c].group]) === String(chips[c].id)));
      }
    }

    function pick(group, id) {
      var g = groupByKey(group);
      if (!g || optionLabelOf(g, id) === "") return;
      state[group] = String(id);
      if (g.kind === "start" && String(id) === String(g.nowId)) expiresAt = now() + TTL_MS;
      updatePressed();
      render();
    }

    function renderChips() {
      var box = el("pf-opts");
      if (!box) return;
      box.innerHTML = "";
      for (var gi = 0; gi < cfg.groups.length; gi++) {
        var g = cfg.groups[gi];
        var gEl = doc.createElement("div");
        gEl.className = "pf-g";
        gEl.setAttribute("role", "group");
        gEl.setAttribute("aria-labelledby", "pf-label-" + g.key);
        gEl.setAttribute("data-group", g.key);
        var lab = doc.createElement("span");
        lab.className = "pf-label";
        lab.setAttribute("id", "pf-label-" + g.key);
        lab.textContent = g.label;
        gEl.appendChild(lab);
        var chipBox = doc.createElement("div");
        chipBox.className = "pf-chips";
        chipBox.setAttribute("id", "pchips-" + g.key);
        gEl.appendChild(chipBox);
        for (var oi = 0; oi < g.options.length; oi++) {
          (function (group, opt) {
            var b = doc.createElement("button");
            b.type = "button";
            b.className = "pf-chip";
            b.setAttribute("data-group", group.key);
            b.setAttribute("data-id", opt.id);
            b.textContent = opt.label;
            b.setAttribute("aria-pressed", String(String(state[group.key]) === String(opt.id)));
            b.addEventListener("click", function () { pick(group.key, opt.id); });
            chipBox.appendChild(b);
            chips.push({ group: group.key, id: opt.id, el: b });
          })(g, g.options[oi]);
        }
        box.appendChild(gEl);
      }
    }

    function fallbackCopy(text) {
      try {
        var ta = doc.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        ta.style.top = "0";
        doc.body.appendChild(ta);
        ta.select();
        if (ta.setSelectionRange) ta.setSelectionRange(0, text.length);
        var ok = doc.execCommand("copy");
        doc.body.removeChild(ta);
        return !!ok;
      } catch (e) { return false; }
    }

    function setCopyState(ok) {
      var btn = el("party-copy");
      var st = el("party-status");
      if (btn) {
        btn.textContent = ok ? "복사됨 ✓" : "복사하기";
        btn.className = ok ? "pf-copy is-copied" : "pf-copy";
      }
      if (st) {
        st.textContent = ok ? "모집 문구를 복사했어요. 채팅·디스코드에 붙여넣으세요." : "복사에 실패했어요. 문구를 길게 눌러 직접 복사해 주세요.";
        st.className = "pf-status " + (ok ? "is-ok" : "is-err");
      }
      if (ok && typeof setTimeout === "function") {
        if (copyTimer && typeof clearTimeout === "function") clearTimeout(copyTimer);
        copyTimer = setTimeout(function () {
          var b = el("party-copy");
          if (b) { b.textContent = "복사하기"; b.className = "pf-copy"; }
        }, 2200);
      }
    }

    function copy() {
      var text = partyText(cfg, state, expiresAt, now());
      var ok = function () { setCopyState(true); };
      var fail = function () { setCopyState(fallbackCopy(text)); };
      try {
        if (typeof navigator !== "undefined" && navigator.clipboard && navigator.clipboard.writeText) {
          var ret = navigator.clipboard.writeText(text);
          if (ret && typeof ret.then === "function") ret.then(ok, fail);
          else ok();
        } else {
          fail();
        }
      } catch (e) { fail(); }
    }

    function tick(nowMs) { render(nowMs); }

    renderChips();
    render(startedAt);
    var copyBtn = el("party-copy");
    if (copyBtn && copyBtn.addEventListener) copyBtn.addEventListener("click", copy);

    return {
      config: cfg,
      state: state,
      allowedGroups: (function () { var a = []; for (var c = 0; c < cfg.groups.length; c++) a.push(cfg.groups[c].key); return a; })(),
      getExpiresAt: function () { return expiresAt; },
      pick: pick,
      copy: copy,
      tick: tick,
      render: render,
      partyText: function (sel, exp, t) { return partyText(cfg, sel || state, exp === undefined ? expiresAt : exp, t === undefined ? now() : t); },
      timerText: function (sel, exp, t) { return timerText(cfg, sel || state, exp === undefined ? expiresAt : exp, t === undefined ? now() : t); }
    };
  }

  function initPartyFinder() {
    if (typeof document === "undefined" || !document.getElementById) return null;
    var cfgEl = document.getElementById("party-finder-config");
    var root = document.getElementById("party-finder");
    if (!cfgEl || !root) return null;
    var raw;
    try { raw = JSON.parse(cfgEl.textContent); } catch (e) { return null; }
    if (!raw || !raw.groups || !raw.groups.length) return null;
    return create(raw, document);
  }

  var engine = initPartyFinder();
  if (engine) {
    global.pickParty = engine.pick;
    global.copyParty = engine.copy;
    global.tickParty = engine.tick;
    global.__partyText = engine.partyText;
    global.__partyTimerText = engine.timerText;
    global.__partyState = engine.state;
    global.__partyConfig = engine.config;
    if (typeof setInterval === "function") setInterval(function () { engine.tick(); }, 1000);
  }

  global.NexaPartyFinder = { create: create, init: initPartyFinder, TTL_MS: TTL_MS, kstHHMM: kstHHMM, countdown: countdown };
})(typeof window !== "undefined" ? window : globalThis);
