/* 132~134-B 품질 마감 공용 델타 — 없는 요소는 조용히 건너뜀, 수치 날조 없음 */
(function () {
  "use strict";
  var game = document.documentElement.getAttribute("data-nxs-game") || "";

  /* 132-B(1) 실버: 임무리스트 상위 5개를 TOP5 칩으로 (목록 실데이터에서만) */
  if (game === "silver-palace") {
    var buildTop5 = function () {
      if (document.querySelector(".nx132-top5")) return true;
      var titles = [];
      document.querySelectorAll(".mission-card h4").forEach(function (h) {
        var t = (h.textContent || "").trim();
        if (t && titles.indexOf(t) < 0) titles.push(t);
      });
      var anchor = document.getElementById("filter-row");
      if (!anchor || titles.length < 2) return false;
      var row = document.createElement("div");
      row.className = "nx132-top5";
      row.setAttribute("data-component", "MissionTop5Chips");
      var label = document.createElement("span");
      label.className = "chip-label"; label.textContent = "TOP5";
      row.appendChild(label);
      titles.slice(0, 5).forEach(function (t) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "chip"; b.textContent = t;
        b.addEventListener("click", function () {
          var input = document.getElementById("search-input");
          if (!input) return;
          input.value = t;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.focus();
        });
        row.appendChild(b);
      });
      anchor.parentNode.insertBefore(row, anchor);
      return true;
    };
    if (!buildTop5()) {
      var mo = new MutationObserver(function () { if (buildTop5()) mo.disconnect(); });
      mo.observe(document.body, { childList: true, subtree: true });
      setTimeout(function () { mo.disconnect(); }, 15000);
    }
  }

  /* 132-B(5) TFT 아코디언: Esc 로 열린 덱 상세 닫기 (Enter/Space 는 button 기본) */
  if (game === "tft") {
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      var open = document.querySelector('.dk-expand[aria-expanded="true"]');
      if (open) { open.click(); open.focus(); }
    });
  }

  /* 134-B 가이드 읽기 진행바 (가이드 본문에서만) */
  var article = document.querySelector("article.guide .guide-body");
  if (article) {
    var bar = document.createElement("div");
    bar.className = "nx134-progress";
    bar.setAttribute("role", "progressbar");
    bar.setAttribute("aria-label", "읽기 진행");
    bar.setAttribute("aria-valuemin", "0");
    bar.setAttribute("aria-valuemax", "100");
    bar.setAttribute("aria-valuenow", "0");
    bar.setAttribute("data-component", "GuideReadingProgress");
    document.body.appendChild(bar);
    var tick = function () {
      var r = article.getBoundingClientRect();
      var total = Math.max(1, r.height - window.innerHeight);
      var pct = Math.min(100, Math.max(0, Math.round((-r.top / total) * 100)));
      bar.style.width = pct + "%";
      bar.setAttribute("aria-valuenow", String(pct));
    };
    document.addEventListener("scroll", tick, { passive: true });
    tick();
  }
})();

/* ===== 138~141-B: 루틴 스트립·피벗·공유카드·빠른선택·제보 draft (로컬만, 새 수치 없음) ===== */
(function () {
  "use strict";
  function ready(fn) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn);
    else fn();
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function lsGet(k, fb) {
    try { var v = JSON.parse(window.localStorage.getItem(k) || "null"); return v == null ? fb : v; }
    catch (e) { return fb; }
  }
  function lsSet(k, v) { try { window.localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function toast(msg) {
    var t = document.querySelector(".nx138-toast");
    if (!t) {
      t = document.createElement("div"); t.className = "nx138-toast";
      t.setAttribute("role", "status"); t.setAttribute("aria-live", "polite");
      document.body.appendChild(t);
    }
    /* 147-B: aria-live 영역이 비어 있는 상태에서 텍스트를 넣어야 낭독됨 */
    t.textContent = ""; t.classList.add("on");
    clearTimeout(t._h);
    setTimeout(function () { t.textContent = msg; }, 30);
    t._h = setTimeout(function () { t.classList.remove("on"); }, 2200);
  }
  function copyText(text, okMsg) {
    function done() { toast(okMsg || "복사됐어요"); }
    function fail() { toast("복사에 실패했어요"); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, fail);
    } else {
      var ta = document.createElement("textarea"); ta.value = text;
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy") ? done() : fail(); } catch (e) { fail(); }
      ta.remove();
    }
  }
  /*147B-NORMALIZE-START*/
  /* 147-B(B-2) 쿠폰 배너 정규화: 명시적 code 필드 최우선.
     구형 폴백은 couponCode/redeemCode/serial 과 URL의 ?code= 만 — 제목·본문에서
     코드를 추측하지 않음(오복사 방지). 코드가 없으면 code:"" 로 안전하게 반환. */
  function normalizeBanner(raw) {
    var b = (raw && typeof raw === "object") ? raw : {};
    function clean(v) { return String(v == null ? "" : v).replace(/\s+/g, ""); }
    var code = clean(b.code) || clean(b.couponCode) || clean(b.redeemCode) || clean(b.serial);
    if (!code) {
      var url = String(b.url || b.href || b.src || "");
      var m = url.match(/[?&]code=([^&#]+)/i);
      if (m) { try { code = clean(decodeURIComponent(m[1])); } catch (e) { code = clean(m[1]); } }
    }
    return {
      code: code,
      label: String(b.label || b.game || b.title || b.name || ""),
      ends: String(b.expireDate || b.ends || b.expireAt || b.endDate || ""),
      raw: b
    };
  }
  /*147B-NORMALIZE-END*/
  if (typeof window !== "undefined") {
    window.NEXA147B = window.NEXA147B || {};
    window.NEXA147B.normalizeBanner = normalizeBanner;
  }
  var game = document.documentElement.getAttribute("data-nxs-game") || "";

  /* 이어보기 기록: 임무·덱·도구 클릭/해시를 localStorage 한 곳에 (개인정보 없음) */
  var RESUME_KEY = "nexa:resume:v1";
  function recordResume(label, url) {
    if (!label || !url) return;
    var list = lsGet(RESUME_KEY, []).filter(function (x) { return x && x.url !== url; });
    list.unshift({ label: String(label).slice(0, 40), url: url, t: Date.now() });
    lsSet(RESUME_KEY, list.slice(0, 6));
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (a && /^\//.test(a.getAttribute("href") || "") && a.textContent.trim()) {
      recordResume(a.textContent.trim().replace(/\s+/g, " "), a.getAttribute("href"));
    }
  }, true);
  if (game === "tft" && /^#deck-/.test(location.hash)) {
    recordResume("TFT 덱 " + location.hash.slice(6), location.pathname + location.hash);
  }

  ready(function () {
    /* 147-B: 복사 토스트 aria-live 영역을 클릭 전에 미리 둠 */
    if (!document.querySelector(".nx138-toast")) {
      var live = document.createElement("div"); live.className = "nx138-toast";
      live.setAttribute("role", "status"); live.setAttribute("aria-live", "polite");
      document.body.appendChild(live);
    }
    /* ---- 138-B(3) 홈 오늘의 게이머 루틴 슬림 스트립 (1줄, 기존 4섹션 위) ---- */
    try {
      var home = document.querySelector(".nh-home");
      if (home && !document.querySelector(".nx138-routine")) {
        var now = new Date(); now.setHours(0, 0, 0, 0);
        var coupons = [];
        if (window.NEXA_CODES && Array.isArray(window.NEXA_CODES.active)) {
          coupons = window.NEXA_CODES.active.filter(function (c) {
            c._norm = normalizeBanner(c); /* 147-B: 명시 code 최우선 */
            if (!c._norm.code) return false;
            var end = c._norm.ends; if (!end) return false;
            var d = new Date(String(end).slice(0, 10) + "T00:00:00");
            var diff = Math.round((d - now) / 86400000);
            c._dday = diff;
            return diff >= 0 && diff <= 7 &&
              window.NEXA_CODES.classifyCodeStatus(c, new Date()) !== "expired";
          }).sort(function (a, b) { return a._dday - b._dday; }).slice(0, 3);
        }
        var resume = lsGet(RESUME_KEY, []).slice(0, 3);
        if (coupons.length || resume.length) {
          var strip = document.createElement("div");
          strip.className = "nx138-routine"; strip.setAttribute("data-component", "GamerRoutineStrip");
          strip.innerHTML = "<b>오늘의 루틴</b>"
            + coupons.map(function (c) {
                return '<button type="button" class="nx138-chip nx138-coupon" data-code="' + esc(c._norm.code)
                  + '" aria-label="' + esc((c._norm.label || c.label) + " 쿠폰 " + c._norm.code + " 복사") + '">'
                  + esc(c._norm.label || c.label) + " <code>" + esc(c._norm.code) + "</code> <em>D-" + c._dday + "</em></button>";
              }).join("")
            + resume.map(function (r) {
                return '<a class="nx138-chip" href="' + esc(r.url) + '">이어보기 · ' + esc(r.label) + "</a>";
              }).join("");
          strip.querySelectorAll(".nx138-coupon").forEach(function (b) {
            b.addEventListener("click", function () {
              copyText(b.getAttribute("data-code"), "쿠폰 코드 복사됐어요");
            });
          });
          var jump = home.querySelector(".nh-jump");
          if (jump && jump.nextSibling) home.insertBefore(strip, jump.nextSibling);
          else home.insertBefore(strip, home.firstChild);
        }
      }
    } catch (e) {}

    /* ---- 138-B(4) 실버: 체크리스트 진행중이면 상단 이어하기 칩 ---- */
    try {
      if (game === "silver-palace") {
        var daily = lsGet("sp_routine", {}), board = lsGet("sp_board", {});
        var doneN = Object.keys(daily).filter(function (k) { return daily[k]; }).length
          + Object.keys(board).filter(function (k) { return board[k]; }).length;
        var totalN = 5 + document.querySelectorAll("[data-routine]").length;
        if (doneN > 0 && doneN < totalN && !document.querySelector(".nx138-resume-chip")) {
          var chip = document.createElement("button");
          chip.type = "button"; chip.className = "nx138-chip nx138-resume-chip";
          chip.setAttribute("data-component", "SilverResumeChip");
          chip.textContent = "이어하기 · 체크리스트 " + doneN + "/" + totalN;
          chip.addEventListener("click", function () {
            if (typeof window.goTab === "function") window.goTab("routine");
            var el = document.getElementById("daily-routine-list");
            if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
          });
          var anchor = document.querySelector(".e65-quick") || document.getElementById("filter-row");
          if (anchor) anchor.parentNode.insertBefore(chip, anchor);
        }
      }
    } catch (e) {}

    /* ---- 138-B(4)+139-B LoL: 즐겨찾기 빠른선택을 3택 비교기 상단에 고정 + 상황별 템트리 전환 ---- */
    try {
      if (game === "lol") {
        var dataEl = document.getElementById("lol-data");
        var D = window.__LOL_DATA__ || (dataEl ? JSON.parse(dataEl.textContent) : null);
        var cmp = document.querySelector(".cmp-card");
        if (D && cmp && !cmp.querySelector(".nx138-favpin")) {
          var favs = lsGet("nexa:lol:roster-fav:v1", []);
          var byId = {}; (D.champs || []).forEach(function (c) { byId[c.id] = c; });
          var lolIco = function (cid, nm) {
            if (!cid) return "";
            return '<img class="nx138-cico" src="https://ddragon.leagueoflegends.com/cdn/16.24.1/img/champion/'
              + esc(cid) + '.png" alt="" width="22" height="22" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">';
          };
          var pin = document.createElement("div");
          pin.className = "nx138-favpin"; pin.setAttribute("data-component", "LolFavQuickPick");
          pin.innerHTML = "<b>★ 빠른선택</b>" + (favs.filter(function (id) { return byId[id]; }).length
            ? favs.filter(function (id) { return byId[id]; }).slice(0, 8).map(function (id) {
                return '<button type="button" class="nx138-chip nx138-chip--ico" data-fav="' + esc(id) + '">'
                  + lolIco(id, byId[id].name) + '<span>' + esc(byId[id].name) + "</span></button>";
              }).join("")
            : '<span class="nx138-note">도감에서 ★를 누르면 여기 고정돼요</span>');
          pin.querySelectorAll("[data-fav]").forEach(function (b) {
            b.addEventListener("click", function () {
              if (typeof window.pickChamp === "function") window.pickChamp(b.getAttribute("data-fav"));
            });
          });
          var top = cmp.querySelector(".cmp-top");
          if (top) cmp.insertBefore(pin, top);
        }
        /* 상황별 템트리: 기존 builds 라벨에서만 AP/AD/탱 분류, 없는 방향은 버튼 자체를 만들지 않음 */
        var flow = document.getElementById("d068-flow");
        if (D && flow && !document.querySelector(".nx138-builds")) {
          var box = document.createElement("div");
          box.className = "nx138-builds"; box.setAttribute("data-component", "LolBuildSwitch");
          flow.parentNode.insertBefore(box, flow.nextSibling);
          var classify = function (label) {
            if (/주문|마법|\bAP\b/.test(label)) return "AP";
            if (/탱|방어|체력|브루저/.test(label)) return "탱";
            if (/공격|치명|물리|\bAD\b|공속|속도/.test(label)) return "AD";
            return "기본";
          };
          var renderBuilds = function () {
            var nameEl = document.getElementById("pick-name");
            var champ = (D.champs || []).filter(function (c) {
              return nameEl && c.name === nameEl.textContent.trim();
            })[0];
            if (!champ || !champ.builds) { box.innerHTML = ""; return; }
            var variants = Object.keys(champ.builds).map(function (k) {
              return { key: k, label: champ.builds[k].label || k,
                items: champ.builds[k].items || [], kind: classify(champ.builds[k].label || "") };
            });
            var kinds = ["AP", "AD", "탱", "기본"].filter(function (k) {
              return variants.some(function (v) { return v.kind === k; });
            });
            box.innerHTML = "<b>상황별 템트리</b>"
              + kinds.map(function (k, i) {
                  return '<button type="button" class="nx138-chip" data-kind="' + k
                    + '" aria-pressed="' + (i === 0) + '">' + k + "</button>";
                }).join("")
              + '<div class="nx138-build-out" aria-live="polite"></div>';
            var show = function (kind) {
              var out = box.querySelector(".nx138-build-out");
              out.innerHTML = variants.filter(function (v) { return v.kind === kind; }).map(function (v) {
                return "<p><b>" + esc(v.label) + "</b><br>"
                  + v.items.map(function (it, i) { return (i + 1) + ". " + esc(it.name); }).join(" → ")
                  + "</p>";
              }).join("");
              box.querySelectorAll("[data-kind]").forEach(function (b) {
                b.setAttribute("aria-pressed", String(b.getAttribute("data-kind") === kind));
              });
            };
            box.querySelectorAll("[data-kind]").forEach(function (b) {
              b.addEventListener("click", function () { show(b.getAttribute("data-kind")); });
            });
            if (kinds.length) show(kinds[0]);
          };
          renderBuilds();
          var pickName = document.getElementById("pick-name");
          if (pickName && window.MutationObserver) {
            new MutationObserver(renderBuilds).observe(pickName, { childList: true, characterData: true, subtree: true });
          }
        }
      }
    } catch (e) {}

    /* ---- 139-B ARC: 로드아웃 한눈 정리(현재 선택 요약+프리셋 빠른 전환, 기존 데이터만) ---- */
    try {
      if (game === "arc-raiders") {
        var planner = document.getElementById("planner-form");
        if (planner && !planner.querySelector(".nx138-arc-sum")) {
          var sum = document.createElement("div");
          sum.className = "nx138-arc-sum"; sum.setAttribute("data-component", "ArcLoadoutSummary");
          var fields = [["pl-aug", "증강"], ["pl-shield", "실드"], ["pl-w1", "주무기"],
            ["pl-w2", "보조"], ["pl-map", "맵"]];
          var renderSum = function () {
            sum.innerHTML = "<b>로드아웃 정리</b>" + fields.map(function (f) {
              var el = document.getElementById(f[0]);
              var txt = el && el.options && el.selectedIndex >= 0
                ? el.options[el.selectedIndex].textContent.trim() : "";
              return txt ? '<span class="nx138-chip">' + f[1] + " · " + esc(txt) + "</span>" : "";
            }).join("")
            + '<span class="nx138-note">스킬트리 데이터는 아직 없어 표시하지 않아요</span>';
          };
          planner.addEventListener("change", renderSum);
          var grid = planner.querySelector(".pl-grid");
          if (grid) grid.parentNode.insertBefore(sum, grid);
          renderSum();
        }
      }
    } catch (e) {}

    /* ---- 138-B(2)+139-B TFT: 내 아이템으로 덱 추천 (아이콘 2탭 피커) + 덱 공유 카드 ---- */
    try {
      if (game === "tft") {
        var tEl = document.getElementById("tft-data");
        var T = tEl ? JSON.parse(tEl.textContent) : null;
        var rows = document.getElementById("deck-rows");
        if (T && rows && !document.querySelector(".nx138-pivot")) {
          var TFT_ITEM_DD = {
            "B.F. 대검":"DA_Component_BFSword","곡궁":"DA_Component_RecurveBow","쓸데없이 큰 지팡이":"DA_Component_NeedlesslyLargeRod",
            "여신의 눈물":"DA_Component_TearOfTheGoddess","쇠사슬 조끼":"DA_Component_ChainVest","음전자 망토":"DA_Component_NegatronCloak",
            "거인의 허리띠":"DA_Component_GiantsBelt","연습용 장갑":"DA_Component_SparringGloves",
            "죽음의 검":"DA_Deathblade","거인 학살자":"DA_GiantSlayer","마법공학 총검":"DA_HextechGunblade","쇼진의 창":"DA_SpearOfShojin",
            "밤의 끝자락":"DA_EdgeOfNight","피바라기":"DA_Bloodthirster","스테락의 도전":"DA_SteraksGage","무한의 대검":"DA_InfinityEdge",
            "붉은 덩굴정령":"DA_RedBuff","구인수의 격노검":"DA_GuinsoosRageblade","공허의 지팡이":"DA_VoidStaff","거인의 결의":"DA_TitansResolve",
            "크라켄의 분노":"DA_KrakensFury","내셔의 이빨":"DA_NashorsTooth","최후의 속삭임":"DA_LastWhisper","라바돈의 죽음모자":"DA_RabadonsDeathcap",
            "대천사의 지팡이":"DA_ArchangelsStaff","크라운가드":"DA_Crownguard","이온 충격기":"DA_IonicSpark","모렐로노미콘":"DA_Morellonomicon",
            "보석 건틀릿":"DA_JeweledGauntlet","푸른 파수꾼":"DA_BlueBuff","수호자의 맹세":"DA_ProtectorsVow","적응형 투구":"DA_AdaptiveHelm",
            "정령의 형상":"DA_SpiritVisage","정의의 손길":"DA_HandOfJustice","덤불 조끼":"DA_BrambleVest","가고일 돌갑옷":"DA_GargoyleStoneplate",
            "태양불꽃 망토":"DA_SunfireCape","굳건한 심장":"DA_SteadfastHeart","용의 발톱":"DA_DragonsClaw","저녁갑주":"DA_Evenshroud",
            "수은":"DA_Quicksilver","워모그의 갑옷":"DA_WarmogsArmor","타격대의 철퇴":"DA_StrikersFlail","도적의 장갑":"DA_ThiefsGloves"
          };
          var COMP_SHORT = {
            "B.F. 대검":"대검","곡궁":"곡궁","쓸데없이 큰 지팡이":"지팡이","여신의 눈물":"눈물",
            "쇠사슬 조끼":"조끼","음전자 망토":"망토","거인의 허리띠":"허리띠","연습용 장갑":"장갑"
          };
          var itemImg = function (name, sz) {
            var id = TFT_ITEM_DD[name];
            if (!id) return "";
            return '<img src="https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-item/' + id
              + '.png" alt="" width="' + (sz || 30) + '" height="' + (sz || 30)
              + '" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">';
          };
          var recipes = {};
          (T.items || []).forEach(function (it) { recipes[it.n] = [it.a, it.b]; });
          var compNames = (T.components || []).map(function (c) { return c.n; });
          var compKeyByName = {};
          (T.components || []).forEach(function (c) { compKeyByName[c.n] = c.k; });
          var fullNames = (T.items || []).map(function (i) { return i.n; });
          var deckItems = function (d) {
            var set = {};
            (d.units || []).forEach(function (u) {
              (u.items || []).forEach(function (n) { set[n] = true; });
            });
            return Object.keys(set);
          };
          var matchesPick = function (itemName, p) {
            if (itemName === p) return true;
            var pk = compKeyByName[p] || p;
            return (recipes[itemName] || []).indexOf(pk) >= 0;
          };
          var pivotRank = function (picked) {
            return (T.decks || []).filter(function (d) { return d.tier === "S" || d.tier === "A"; })
              .map(function (d) {
                var items = deckItems(d);
                var hit = picked.filter(function (p) {
                  return items.some(function (n) { return matchesPick(n, p); });
                });
                return { deck: d, hit: hit, avg: parseFloat(d.stats && d.stats.avg) || 99 };
              }).filter(function (r) { return r.hit.length; })
              .sort(function (a, b) { return b.hit.length - a.hit.length || a.avg - b.avg; });
          };
          window.__NX138__ = { pivotRank: pivotRank };
          var picked = [];
          var pvTab = "comp";
          var panel = document.createElement("div");
          panel.className = "nx138-pivot"; panel.setAttribute("data-component", "TftItemPivot");
          panel.innerHTML = '<button type="button" class="nx138-chip nx138-pivot-toggle" aria-expanded="false">'
            + '<span>내 아이템으로 덱 추천</span><span class="nx138-pv-cnt">0/3</span><span aria-hidden="true">▾</span></button>'
            + '<div class="nx138-pivot-body" hidden>'
            + '<div class="nx138-pv-bar">'
            + '<div class="nx138-pv-tabs" role="tablist" aria-label="아이템 종류">'
            + '<button type="button" role="tab" class="nx138-pv-tab" data-pv-tab="comp" aria-selected="true">기본 재료 (8)</button>'
            + '<button type="button" role="tab" class="nx138-pv-tab" data-pv-tab="full" aria-selected="false">완성 아이템 (36)</button>'
            + '</div><div class="nx138-pv-picked" aria-live="polite"></div></div>'
            + '<div class="nx138-pivot-chips" data-pv-grid role="group" aria-label="보유 아이템 선택"></div>'
            + '<div class="nx138-pivot-out" aria-live="polite"></div></div>';
          var pvAnchor = (rows.parentNode && rows.parentNode.querySelector && rows.parentNode.querySelector(".deck-head")) || rows;
          rows.parentNode.insertBefore(panel, pvAnchor);
          var toggleBtn = panel.querySelector(".nx138-pivot-toggle");
          var cntBadge = panel.querySelector(".nx138-pv-cnt");
          var body = panel.querySelector(".nx138-pivot-body");
          var gridEl = panel.querySelector("[data-pv-grid]");
          var pickedEl = panel.querySelector(".nx138-pv-picked");
          var out = panel.querySelector(".nx138-pivot-out");
          toggleBtn.addEventListener("click", function () {
            var open = body.hidden; body.hidden = !open;
            toggleBtn.setAttribute("aria-expanded", String(open));
          });
          var renderPicked = function () {
            cntBadge.textContent = picked.length + "/3";
            if (!picked.length) {
              pickedEl.innerHTML = '<span class="nx138-note">아이템 최대 3개 선택</span>';
              return;
            }
            pickedEl.innerHTML = picked.map(function (n) {
              return '<button type="button" class="nx138-pv-sel" data-pv-rm="' + esc(n) + '" aria-label="' + esc(n) + ' 빼기">'
                + itemImg(n, 22) + '<span>' + esc(COMP_SHORT[n] || n) + ' ×</span></button>';
            }).join("") + '<button type="button" class="nx138-pv-clear" data-pv-clear>초기화</button>';
            pickedEl.querySelectorAll("[data-pv-rm]").forEach(function (b) {
              b.addEventListener("click", function () {
                var idx = picked.indexOf(b.getAttribute("data-pv-rm"));
                if (idx >= 0) picked.splice(idx, 1);
                renderGrid(); renderPicked(); renderPivot();
              });
            });
            var clr = pickedEl.querySelector("[data-pv-clear]");
            if (clr) clr.addEventListener("click", function () {
              picked.length = 0; renderGrid(); renderPicked(); renderPivot();
            });
          };
          var renderGrid = function () {
            var list = pvTab === "comp" ? compNames : fullNames;
            gridEl.className = "nx138-pivot-chips" + (pvTab === "full" ? " is-full" : "");
            gridEl.innerHTML = list.map(function (n) {
              var on = picked.indexOf(n) >= 0;
              return '<button type="button" class="nx138-pv-tile" data-item="' + esc(n)
                + '" title="' + esc(n) + '" aria-pressed="' + on + '">'
                + itemImg(n, pvTab === "comp" ? 32 : 28)
                + '<span>' + esc(pvTab === "comp" ? (COMP_SHORT[n] || n) : n) + '</span></button>';
            }).join("");
            gridEl.querySelectorAll("[data-item]").forEach(function (b) {
              b.addEventListener("click", function () {
                var n = b.getAttribute("data-item"), i = picked.indexOf(n);
                if (i >= 0) picked.splice(i, 1);
                else if (picked.length < 3) picked.push(n);
                else { toast("최대 3개까지 고를 수 있어요"); return; }
                renderGrid(); renderPicked(); renderPivot();
              });
            });
          };
          var renderPivot = function () {
            if (!picked.length) { out.innerHTML = ""; return; }
            var ranked = pivotRank(picked);
            out.innerHTML = ranked.length ? ranked.map(function (r) {
              var dItems = deckItems(r.deck);
              var icons = dItems.map(function (n) {
                var isHit = picked.some(function (p) { return matchesPick(n, p); });
                return '<span class="nx138-pv-item' + (isHit ? ' is-hit' : '') + '" title="' + esc(n) + '">'
                  + itemImg(n, 24) + '</span>';
              }).join("");
              return '<button type="button" class="nx138-pivot-row" data-deck="' + esc(r.deck.id) + '">'
                + '<span class="nx138-pv-rtop"><span class="nx138-pv-tier">' + esc(r.deck.tier) + '</span>'
                + '<b>' + esc(r.deck.name) + '</b>'
                + '<span class="nx138-pv-stat">' + r.hit.length + '/' + picked.length + ' 일치 · ' + esc(r.deck.stats.avg) + '등</span></span>'
                + '<span class="nx138-pv-items">' + icons + '</span></button>';
            }).join("") : '<p class="nx138-note">맞는 S/A 덱이 없어요. 다른 아이템을 골라 보세요.</p>';
            out.querySelectorAll("[data-deck]").forEach(function (b) {
              b.addEventListener("click", function () {
                var id = b.getAttribute("data-deck");
                if (typeof window.gotoDeckRow === "function") window.gotoDeckRow(id);
                else if (typeof window.openDeck === "function") window.openDeck(id);
              });
            });
          };
          panel.querySelectorAll("[data-pv-tab]").forEach(function (tb) {
            tb.addEventListener("click", function () {
              pvTab = tb.getAttribute("data-pv-tab");
              panel.querySelectorAll("[data-pv-tab]").forEach(function (x) {
                x.setAttribute("aria-selected", String(x === tb));
              });
              renderGrid();
            });
          });
          renderGrid(); renderPicked();
          /* 덱 공유 카드: 모달에 복사/공유 버튼 주입 (개인정보 제외, 덱·배치·링크만) */
          var modalBox = document.getElementById("modal-box");
          var injectShare = function () {
            if (!modalBox || modalBox.querySelector(".nx138-share")) return;
            /* 259-B: /tft/ 모달 헤더 액션 그룹의 '덱 카드 공유'가 대신한다 — 구 알약 버튼 주입 비활성 */
            if (modalBox.querySelector(".t259b-share-wrap")) return;
            var title = modalBox.querySelector("#m-title");
            if (!title) return;
            var deck = (T.decks || []).filter(function (d) { return d.name === title.textContent.trim(); })[0];
            if (!deck) return;
            var btn = document.createElement("button");
            btn.type = "button"; btn.className = "nx138-share"; btn.textContent = "덱 카드 공유";
            btn.addEventListener("click", function () {
              var url = "https://tierq.pages.dev/tft/#deck-" + deck.id;
              var text = "[TIERQ TFT] " + deck.tier + "티어 " + deck.name + "\n시너지: "
                + (deck.traits_meta || []).map(function (m) { return m.short_label; }).join(" · ")
                + "\n배치: " + (deck.units || []).map(function (u) {
                    return u.n + (u.pos ? "(" + u.pos + ")" : "")
                      + (u.items && u.items.length ? " " + u.items.join("/") : "");
                  }).join(" · ")
                + "\n" + url;
              if (navigator.share) {
                navigator.share({ title: deck.name, text: text, url: url }).catch(function () {});
              } else copyText(text, "덱 카드 복사됐어요");
              recordResume("TFT " + deck.name, location.pathname + "#deck-" + deck.id);
            });
            var nav = modalBox.querySelector(".dg-nav");
            if (nav) nav.appendChild(btn);
          };
          if (modalBox && window.MutationObserver) {
            new MutationObserver(injectShare).observe(modalBox, { childList: true });
          }
        }
      }
    } catch (e) {}

    /* ---- 141-B 제보 시트 draft: 외부 전송 없음, 로컬 저장+복사만 (3초 흐름) ---- */
    try {
      var footer = document.querySelector("footer");
      if (footer && !document.querySelector(".nx138-report-btn")) {
        var rbtn = document.createElement("button");
        rbtn.type = "button"; rbtn.className = "nx138-chip nx138-report-btn";
        rbtn.textContent = "정보 제보";
        rbtn.addEventListener("click", function () {
          var old = document.querySelector(".nx138-sheet");
          if (old) { old.remove(); return; }
          var draft = lsGet("nexa:report-draft:v1", { kind: "쿠폰", text: "" });
          var sheet = document.createElement("div");
          sheet.className = "nx138-sheet"; sheet.setAttribute("role", "dialog");
          sheet.setAttribute("aria-label", "정보 제보 초안");
          sheet.setAttribute("data-component", "ReportDraftSheet");
          sheet.innerHTML = "<b>3초 제보</b>"
            + '<div class="nx138-sheet-kinds" role="group" aria-label="제보 종류">'
            + ["쿠폰", "데이터 오류", "기타"].map(function (k) {
                return '<button type="button" class="nx138-chip" data-kind="' + k
                  + '" aria-pressed="' + (draft.kind === k) + '">' + k + "</button>";
              }).join("") + "</div>"
            + '<textarea rows="3" aria-label="제보 내용" placeholder="한 줄이면 돼요 (예: 코드 XXX 만료됐어요)">'
            + esc(draft.text || "") + "</textarea>"
            + '<div class="nx138-sheet-actions">'
            + '<button type="button" class="nx138-chip nx138-sheet-copy">제보문 복사</button>'
            + '<button type="button" class="nx138-chip nx138-sheet-close">닫기</button></div>'
            + '<p class="nx138-note">전송되지 않아요. 이 기기에 초안만 저장되고, 복사한 글을 원하는 곳에 붙여넣으면 돼요.</p>';
          document.body.appendChild(sheet);
          var ta = sheet.querySelector("textarea");
          var save = function () {
            draft.text = ta.value; lsSet("nexa:report-draft:v1", draft);
          };
          ta.addEventListener("input", save);
          sheet.querySelectorAll("[data-kind]").forEach(function (b) {
            b.addEventListener("click", function () {
              draft.kind = b.getAttribute("data-kind"); save();
              sheet.querySelectorAll("[data-kind]").forEach(function (x) {
                x.setAttribute("aria-pressed", String(x === b));
              });
            });
          });
          sheet.querySelector(".nx138-sheet-copy").addEventListener("click", function () {
            save();
            copyText("[NEXA 제보 · " + draft.kind + "] " + (ta.value.trim() || "(내용 없음)")
              + "\n페이지: " + location.pathname, "제보문 복사됐어요");
          });
          sheet.querySelector(".nx138-sheet-close").addEventListener("click", function () {
            save(); sheet.remove();
          });
          ta.focus();
        });
        footer.appendChild(rbtn);
      }
    } catch (e) {}
  });
})();

/* ===== 140~144-B: 공유 포맷·시간대 필터·로드맵·매치업·상성 연동·도구 URL·가이드·제보·패치 배너 =====
   원칙: 기존 실데이터만 사용, 새 수치 없음, 외부 전송 없음(로컬 저장·복사만). */
(function () {
  "use strict";
  function ready(fn) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn);
    else fn();
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function lsGet(k, fb) {
    try { var v = JSON.parse(window.localStorage.getItem(k) || "null"); return v == null ? fb : v; }
    catch (e) { return fb; }
  }
  function lsSet(k, v) { try { window.localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function toast(msg) {
    var t = document.querySelector(".nx138-toast");
    if (!t) {
      t = document.createElement("div"); t.className = "nx138-toast";
      t.setAttribute("role", "status"); t.setAttribute("aria-live", "polite");
      document.body.appendChild(t);
    }
    /* 147-B: aria-live 영역이 비어 있는 상태에서 텍스트를 넣어야 낭독됨 */
    t.textContent = ""; t.classList.add("on");
    clearTimeout(t._h);
    setTimeout(function () { t.textContent = msg; }, 30);
    t._h = setTimeout(function () { t.classList.remove("on"); }, 2200);
  }
  function copyText(text, okMsg) {
    function done() { toast(okMsg || "복사됐어요"); }
    function fail() { toast("복사에 실패했어요"); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, fail);
    } else {
      var ta = document.createElement("textarea"); ta.value = text;
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy") ? done() : fail(); } catch (e) { fail(); }
      ta.remove();
    }
  }
  var game = document.documentElement.getAttribute("data-nxs-game") || "";

  /* ---- 순수 헬퍼 (테스트에서 직접 검증) ---- */
  /* TFT 공유 포맷 3종: 한줄 / 상세 / 배치표(4행×7열, pos="행-열" 실데이터만) */
  function tftShareText(deck, format, url) {
    var units = deck.units || [];
    var head = "[TIERQ TFT] " + deck.tier + "티어 " + deck.name;
    if (format === "oneline") {
      return head + " · " + units.map(function (u) { return u.n; }).join(", ") + " · " + url;
    }
    if (format === "board") {
      var grid = [];
      for (var r = 0; r < 4; r++) { grid.push(["·", "·", "·", "·", "·", "·", "·"]); }
      units.forEach(function (u) {
        var m = /^([0-3])-([0-6])$/.exec(u.pos || "");
        if (m) grid[+m[1]][+m[2]] = u.n.slice(0, 2);
      });
      var lines = grid.map(function (row) { return row.join(" | "); });
      return head + "\n배치(앞줄→뒷줄)\n" + lines.join("\n")
        + "\n" + units.map(function (u) {
            return u.n + (u.items && u.items.length ? ": " + u.items.join("/") : "");
          }).join("\n")
        + "\n" + url;
    }
    return head + "\n시너지: " + (deck.traits_meta || []).map(function (m) { return m.short_label; }).join(" · ")
      + "\n배치: " + units.map(function (u) {
          return u.n + (u.pos ? "(" + u.pos + ")" : "")
            + (u.items && u.items.length ? " " + u.items.join("/") : "");
        }).join(" · ")
      + (deck.stats ? "\n평균 " + deck.stats.avg + "등 · TOP4 " + deck.stats.top4 : "")
      + "\n" + url;
  }
  /* 도구 URL 파라미터 코덱: {키:값} ↔ ?s=키.값~키.값 (값은 encodeURIComponent, 길이 상한) */
  function toolStateEncode(state) {
    return Object.keys(state).sort().filter(function (k) {
      return state[k] !== "" && state[k] != null;
    }).map(function (k) {
      return encodeURIComponent(k) + "." + encodeURIComponent(String(state[k]).slice(0, 40));
    }).join("~").slice(0, 600);
  }
  function toolStateDecode(s) {
    var out = {};
    String(s || "").slice(0, 600).split("~").forEach(function (pair) {
      var i = pair.indexOf(".");
      if (i <= 0) return;
      try {
        var k = decodeURIComponent(pair.slice(0, i));
        if (/^[a-zA-Z0-9_-]{1,40}$/.test(k)) out[k] = decodeURIComponent(pair.slice(i + 1)).slice(0, 40);
      } catch (e) {}
    });
    return out;
  }
  /* 제보 PII 탐지: 이메일·전화번호 패턴이면 경고 (전송 자체가 없음) */
  function hasPii(text) {
    return /[^\s@]+@[^\s@]+\.[^\s@]+/.test(text)
      || /01[016789][-\s]?\d{3,4}[-\s]?\d{4}/.test(text)
      || /\d{6}[-\s]?[1-4]\d{6}/.test(text);
  }
  window.__NX140__ = { tftShareText: tftShareText, toolStateEncode: toolStateEncode,
    toolStateDecode: toolStateDecode, hasPii: hasPii };

  ready(function () {
    /* ---- 140-B TFT: 덱 모달에 공유 포맷 선택 + 미리보기 ---- */
    try {
      if (game === "tft") {
        var tEl = document.getElementById("tft-data");
        var T = tEl ? JSON.parse(tEl.textContent) : null;
        var modalBox = document.getElementById("modal-box");
        var injectShareFmt = function () {
          if (!T || !modalBox || modalBox.querySelector(".nx140-sharefmt")) return;
          /* 259-B: /tft/ 모달이 자체 공유 팝오버(기본 숨김·라이브 수치·운영 주소)를 쓴다 — 구 주입 박스 비활성 */
          if (modalBox.querySelector(".t259b-share-wrap")) return;
          var title = modalBox.querySelector("#m-title");
          if (!title) return;
          var deck = (T.decks || []).filter(function (d) { return d.name === title.textContent.trim(); })[0];
          if (!deck) return;
          var url = "https://tierq.pages.dev/tft/#deck-" + deck.id; /* 259-B: 미러에서도 운영 주소로 공유 */
          var fmt = lsGet("nexa:tft:share-fmt:v1", "detail");
          var box = document.createElement("div");
          box.className = "nx140-sharefmt"; box.setAttribute("data-component", "TftShareFormat");
          box.innerHTML = "<b>공유 포맷</b>"
            + [["oneline", "한줄"], ["detail", "상세"], ["board", "배치표"]].map(function (f) {
                return '<button type="button" class="nx138-chip" data-fmt="' + f[0]
                  + '" aria-pressed="' + (fmt === f[0]) + '">' + f[1] + "</button>";
              }).join("")
            + '<button type="button" class="nx138-chip nx140-share-copy">이 포맷으로 복사</button>'
            + '<pre class="nx140-share-preview" aria-live="polite"></pre>';
          var render = function () {
            box.querySelector(".nx140-share-preview").textContent = tftShareText(deck, fmt, url);
            box.querySelectorAll("[data-fmt]").forEach(function (b) {
              b.setAttribute("aria-pressed", String(b.getAttribute("data-fmt") === fmt));
            });
          };
          box.querySelectorAll("[data-fmt]").forEach(function (b) {
            b.addEventListener("click", function () {
              fmt = b.getAttribute("data-fmt");
              lsSet("nexa:tft:share-fmt:v1", fmt); render();
            });
          });
          box.querySelector(".nx140-share-copy").addEventListener("click", function () {
            copyText(tftShareText(deck, fmt, url), "덱 카드 복사됐어요");
          });
          var nav = modalBox.querySelector(".dg-nav");
          if (nav && nav.parentNode) nav.parentNode.insertBefore(box, nav.nextSibling);
          else modalBox.appendChild(box);
          render();
        };
        if (modalBox && window.MutationObserver) {
          new MutationObserver(injectShareFmt).observe(modalBox, { childList: true });
        }
      }
    } catch (e) {}

    /* ---- 140-B 실버: 구역 맵 시간대 필터(내 플레이 시간 기준 동선 길이) + 초반 성장 로드맵 탭 ---- */
    try {
      if (game === "silver-palace") {
        var mapCard = document.querySelector('[data-component="SilverTacticalMap"]');
        if (mapCard && !mapCard.querySelector(".nx140-timeofday") && typeof window.setSpTacticalFilter === "function") {
          var tod = document.createElement("div");
          tod.className = "nx140-timeofday"; tod.setAttribute("role", "group");
          tod.setAttribute("aria-label", "플레이 시간대별 동선 필터");
          tod.setAttribute("data-component", "SilverTimeOfDayFilter");
          /* 게임 내 시간 제한이 아님을 명시: 낮=긴 동선, 황혼=보통, 심야=짧게 마무리 */
          tod.innerHTML = "<b>플레이 시간대</b>"
            + [["long", "낮 · 긴 동선"], ["mid", "황혼 · 보통"], ["short", "심야 · 짧게"]].map(function (f) {
                return '<button type="button" class="nx138-chip" data-tod="' + f[0]
                  + '" aria-pressed="false">' + f[1] + "</button>";
              }).join("")
            + '<span class="nx138-note">게임 내 시간 제한이 아니라 내 플레이 길이에 맞춘 동선 구분이에요</span>';
          tod.querySelectorAll("[data-tod]").forEach(function (b) {
            b.addEventListener("click", function () {
              var on = b.getAttribute("aria-pressed") === "true";
              window.setSpTacticalFilter(on ? "all" : b.getAttribute("data-tod"));
              tod.querySelectorAll("[data-tod]").forEach(function (x) {
                x.setAttribute("aria-pressed", String(!on && x === b));
              });
            });
          });
          var filters = mapCard.querySelector(".sp-tactical-filters");
          if (filters) filters.parentNode.insertBefore(tod, filters);
        }
        /* 로드맵 탭: 기존 체크리스트 항목을 순서대로 모아 진행률과 함께 (새 항목 발명 없음) */
        var tablist = document.querySelector(".nx-tabs");
        var board = document.getElementById("tab-board");
        if (tablist && board && !document.getElementById("tab-roadmap")) {
          var items = [];
          document.querySelectorAll("[data-routine]").forEach(function (cb) {
            var wrap = cb.closest(".step-item");
            var label = wrap ? wrap.textContent.trim().replace(/\s+/g, " ") : cb.getAttribute("data-routine");
            items.push({ key: cb.getAttribute("data-routine"), label: label });
          });
          if (items.length >= 3) {
            var btn = document.createElement("button");
            btn.type = "button"; btn.className = "nx-tab"; btn.setAttribute("role", "tab");
            btn.setAttribute("data-tab", "roadmap"); btn.setAttribute("aria-selected", "false");
            btn.setAttribute("aria-controls", "tab-roadmap");
            btn.innerHTML = "초반 로드맵 <small>성장 순서</small>";
            btn.addEventListener("click", function () {
              if (typeof window.switchTab === "function") window.switchTab("roadmap");
            });
            tablist.appendChild(btn);
            var saved = lsGet("nexa:silver:roadmap:v1", {});
            var panel = document.createElement("section");
            panel.className = "panel"; panel.id = "tab-roadmap";
            panel.setAttribute("role", "tabpanel"); panel.setAttribute("aria-label", "초반 성장 로드맵 체크리스트");
            panel.hidden = true;
            panel.innerHTML = '<div class="card" data-component="SilverRoadmapChecklist">'
              + "<h3>초반 성장 로드맵</h3>"
              + '<p class="nx138-note">기존 초반 루틴 항목을 순서대로 모았어요. 체크는 이 브라우저에만 저장돼요.</p>'
              + '<div class="nx140-road-progress" role="progressbar" aria-label="로드맵 진행률"'
              + ' aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><i></i></div>'
              + '<ol class="nx140-road-list">'
              + items.map(function (it, i) {
                  return '<li><label><input type="checkbox" data-road="' + esc(it.key) + '"'
                    + (saved[it.key] ? " checked" : "") + "> <b>" + (i + 1) + "단계</b> "
                    + esc(it.label) + "</label></li>";
                }).join("")
              + "</ol></div>";
            board.parentNode.insertBefore(panel, board.nextSibling);
            var syncProgress = function () {
              var done = items.filter(function (it) { return saved[it.key]; }).length;
              var pct = Math.round((done / items.length) * 100);
              var bar = panel.querySelector(".nx140-road-progress");
              bar.setAttribute("aria-valuenow", String(pct));
              bar.querySelector("i").style.width = pct + "%";
              btn.querySelector("small").textContent = "성장 순서 · " + done + "/" + items.length;
            };
            panel.querySelectorAll("[data-road]").forEach(function (cb) {
              cb.addEventListener("change", function () {
                saved[cb.getAttribute("data-road")] = cb.checked;
                lsSet("nexa:silver:roadmap:v1", saved); syncProgress();
              });
            });
            syncProgress();
          }
        }
      }
    } catch (e) {}

    /* ---- 140-B LoL 증바람: 매치업/상대 조합 팁 1클릭 전환 (counters·situational 실데이터) ---- */
    try {
      if (game === "lol") {
        var dataEl = document.getElementById("lol-data");
        var D = window.__LOL_DATA__ || (dataEl ? JSON.parse(dataEl.textContent) : null);
        var flow = document.getElementById("d068-flow");
        if (D && flow && !document.querySelector(".nx140-matchup")) {
          var byId = {}; (D.champs || []).forEach(function (c) { byId[c.id] = c; });
          var view = "comp";
          var mbox = document.createElement("div");
          mbox.className = "nx140-matchup"; mbox.setAttribute("data-component", "LolMatchupSwitch");
          flow.parentNode.insertBefore(mbox, flow.nextSibling);
          var renderMatchup = function () {
            var nameEl = document.getElementById("pick-name");
            var champ = (D.champs || []).filter(function (c) {
              return nameEl && c.name === nameEl.textContent.trim();
            })[0];
            if (!champ) { mbox.innerHTML = ""; return; }
            var compHtml = (champ.situational || []).map(function (s) {
              return "<p><b>" + esc(s.when) + "</b> → " + esc(s.item && s.item.name) + "</p>";
            }).join("") + (champ.mayhemTip ? '<p class="nx138-note">' + esc(champ.mayhemTip) + "</p>" : "");
            var counterList = function (list, label) {
              return "<p><b>" + label + "</b></p>" + (list || []).map(function (x) {
                var foe = byId[x.id];
                var cid = foe ? foe.id : x.id;
                var nm = foe ? foe.name : x.id;
                var img = cid ? '<img src="https://ddragon.leagueoflegends.com/cdn/16.24.1/img/champion/'
                  + esc(cid) + '.png" alt="" width="26" height="26" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">' : "";
                return '<p class="nx138-matchup-row">' + img + "<span><b>" + esc(nm) + "</b> — " + esc(x.why) + "</span></p>";
              }).join("");
            };
            var matchupHtml = counterList(champ.counters && champ.counters.hard, "힘든 상대")
              + counterList(champ.counters && champ.counters.easy, "수월한 상대");
            mbox.innerHTML = "<b>상대 대응</b>"
              + [["comp", "상대 조합 팁"], ["matchup", "매치업"]].map(function (v) {
                  return '<button type="button" class="nx138-chip" data-view="' + v[0]
                    + '" aria-pressed="' + (view === v[0]) + '">' + v[1] + "</button>";
                }).join("")
              + '<div class="nx140-matchup-out" aria-live="polite">'
              + (view === "comp" ? compHtml : matchupHtml) + "</div>";
            mbox.querySelectorAll("[data-view]").forEach(function (b) {
              b.addEventListener("click", function () {
                view = b.getAttribute("data-view"); renderMatchup();
              });
            });
          };
          renderMatchup();
          var pickName = document.getElementById("pick-name");
          if (pickName && window.MutationObserver) {
            new MutationObserver(renderMatchup).observe(pickName,
              { childList: true, characterData: true, subtree: true });
          }
        }
      }
    } catch (e) {}

    /* ---- 141-B 포켓몬: 4배 약점 하이라이트 + 싱글 TOP10 클릭 상성 자동연동 토글 ---- */
    try {
      if (game === "pokemon") {
        var markX4 = function () {
          document.querySelectorAll("#type-grid > *, #weak-line > *, #calc-buckets .bk").forEach(function (el) {
            var t = el.textContent || "";
            if (/4배|×\s?4|x4/i.test(t)) el.classList.add("nx141-x4");
          });
          var c4 = document.getElementById("c4");
          if (c4 && +c4.textContent > 0) c4.closest(".x4") && c4.closest(".x4").classList.add("nx141-x4-on");
        };
        markX4();
        ["type-grid", "weak-line", "calc-buckets"].forEach(function (id) {
          var el = document.getElementById(id);
          if (el && window.MutationObserver) {
            new MutationObserver(markX4).observe(el, { childList: true, subtree: true, characterData: true });
          }
        });
        var rankRows = document.getElementById("rank-rows");
        var rankTitle = document.getElementById("rank-title");
        if (rankRows && rankTitle && !document.querySelector(".nx141-autocalc")) {
          var auto = lsGet("nexa:pokemon:auto-calc:v1", false);
          var toggle = document.createElement("button");
          toggle.type = "button"; toggle.className = "nx138-chip nx141-autocalc";
          toggle.setAttribute("data-component", "PokemonAutoCalcToggle");
          var syncToggle = function () {
            toggle.setAttribute("aria-pressed", String(!!auto));
            toggle.textContent = "행 클릭 시 상성 바로보기 " + (auto ? "켬" : "끔");
          };
          toggle.addEventListener("click", function () {
            auto = !auto; lsSet("nexa:pokemon:auto-calc:v1", auto); syncToggle();
          });
          syncToggle();
          rankTitle.parentNode.appendChild(toggle);
          rankRows.addEventListener("click", function (e) {
            if (!auto) return;
            if (e.target.closest && e.target.closest("button:not(.rrow), a, input, select")) return;
            /* 행 자체의 selectMon 이 먼저 돌도록 다음 틱에 상성 탭으로 전환 */
            setTimeout(function () {
              if (typeof window.setTab === "function") window.setTab("type");
              var grid = document.getElementById("type-grid");
              if (grid) grid.scrollIntoView({ behavior: "smooth", block: "center" });
            }, 0);
          });
        }
      }
    } catch (e) {}

    /* ---- 141-B ARC: 로드아웃 인터랙티브(선택 슬롯 포커스·무기 스펙 비교) — 스킬트리 데이터 없음 명시 ---- */
    try {
      if (game === "arc-raiders") {
        var planner = document.getElementById("planner-form");
        var arcEl = document.getElementById("arc-data");
        if (planner && !planner.querySelector(".nx141-arc-interactive")) {
          var weapons = {};
          try {
            var AD = arcEl ? JSON.parse(arcEl.textContent) : null;
            (AD && (AD.weapons || AD.items) || []).forEach(function (w) { if (w && w.n) weapons[w.n] = w; });
          } catch (e2) {}
          var ibox = document.createElement("div");
          ibox.className = "nx141-arc-interactive"; ibox.setAttribute("data-component", "ArcLoadoutInteractive");
          var slotFields = [["pl-aug", "증강"], ["pl-shield", "실드"], ["pl-w1", "주무기"],
            ["pl-w2", "보조무기"], ["pl-map", "맵"]];
          var renderArc = function () {
            var chips = slotFields.map(function (f) {
              var el = document.getElementById(f[0]);
              var txt = el && el.options && el.selectedIndex >= 0
                ? el.options[el.selectedIndex].textContent.trim() : "";
              return txt ? '<button type="button" class="nx138-chip" data-focus="' + f[0] + '">'
                + f[1] + " · " + esc(txt) + "</button>" : "";
            }).join("");
            var spec = ["pl-w1", "pl-w2"].map(function (id) {
              var el = document.getElementById(id);
              var val = el ? String(el.value || "") : "";
              var name = el && el.options && el.selectedIndex >= 0
                ? el.options[el.selectedIndex].textContent.trim() : "";
              var w = weapons[val] || Object.keys(weapons).filter(function (n) {
                var ww = weapons[n];
                return name.indexOf(n) >= 0 || (ww.ko && name.indexOf(ww.ko) >= 0);
              }).map(function (n) { return weapons[n]; })[0];
              return w ? "<p><b>" + esc(w.ko ? (w.ko + " (" + w.n + ")") : w.n) + "</b> " + esc(w.cls || "")
                + (w.dmg ? " · 피해 " + esc(w.dmg) : "") + (w.rpm ? " · 연사 " + esc(w.rpm) : "")
                + (w.mag ? " · 탄창 " + esc(w.mag) : "")
                + (w.one ? "<br>" + esc(w.one) : "") + "</p>" : "";
            }).join("");
            ibox.innerHTML = "<b>로드아웃 인터랙티브</b>" + chips
              + (spec ? '<div class="nx141-arc-spec" aria-live="polite">' + spec + "</div>" : "")
              + '<span class="nx138-note">스킬트리 데이터는 아직 없어 표시하지 않아요. 칩을 누르면 해당 선택칸으로 이동해요.</span>';
            ibox.querySelectorAll("[data-focus]").forEach(function (b) {
              b.addEventListener("click", function () {
                var el = document.getElementById(b.getAttribute("data-focus"));
                if (el) { el.scrollIntoView({ behavior: "smooth", block: "center" }); el.focus(); }
              });
            });
          };
          planner.addEventListener("change", renderArc);
          var slots = document.getElementById("plan-slots");
          if (slots) slots.parentNode.insertBefore(ibox, slots);
          else planner.appendChild(ibox);
          renderArc();
        }
      }
    } catch (e) {}

    /* ---- 141-B 도구 15종 공통: 결과 공유 URL 파라미터 복원 통일 (?s=) ---- */
    try {
      var tc = document.querySelector(".tc[data-tool-content]");
      if (tc && !tc.querySelector(".nx141-tool-share")) {
        var fields = Array.prototype.slice.call(tc.querySelectorAll("input, select")).filter(function (el) {
          return (el.id || el.getAttribute("data-tc-key")) && el.type !== "hidden"
            && el.type !== "checkbox" && el.type !== "radio";
        });
        var keyOf = function (el) { return el.getAttribute("data-tc-key") || el.id; };
        if (fields.length) {
          var restoring = false;
          var syncUrl = function () {
            if (restoring) return;
            var state = {};
            fields.forEach(function (el) { state[keyOf(el)] = el.value; });
            var enc = toolStateEncode(state);
            try {
              history.replaceState(null, "", location.pathname
                + (enc ? "?s=" + enc : "") + location.hash);
            } catch (e3) {}
          };
          var timer = null;
          tc.addEventListener("input", function () {
            clearTimeout(timer); timer = setTimeout(syncUrl, 300);
          });
          tc.addEventListener("change", syncUrl);
          var shareBtn = document.createElement("button");
          shareBtn.type = "button"; shareBtn.className = "nx138-chip nx141-tool-share";
          shareBtn.setAttribute("data-component", "ToolShareUrl");
          shareBtn.textContent = "결과 링크 복사";
          shareBtn.addEventListener("click", function () {
            syncUrl();
            copyText(location.href, "결과 링크 복사됐어요");
          });
          tc.insertBefore(shareBtn, tc.firstChild);
          /* 복원: ?s= 값이 실제 필드와 맞을 때만 적용하고 기존 계산기를 다시 돌린다 */
          var param = new URLSearchParams(location.search).get("s");
          if (param) {
            var state = toolStateDecode(param);
            restoring = true;
            var applied = 0;
            fields.forEach(function (el) {
              var v = state[keyOf(el)];
              if (v == null || v === el.value) return;
              if (el.tagName === "SELECT"
                  && !Array.prototype.some.call(el.options, function (o) { return o.value === v; })) return;
              el.value = v; applied++;
              el.dispatchEvent(new Event("input", { bubbles: true }));
              el.dispatchEvent(new Event("change", { bubbles: true }));
            });
            restoring = false;
            if (applied) toast("공유 링크의 입력값을 복원했어요");
          }
        }
      }
    } catch (e) {}

    /* ---- 143-B 가이드: sticky 목차 현재 섹션 하이라이트 + 관련 계산기 인라인 카드 ---- */
    try {
      var toc = document.querySelector(".guide-toc");
      var body = document.querySelector("article.guide .guide-body");
      if (toc && body) {
        var links = {};
        toc.querySelectorAll('a[href^="#"]').forEach(function (a) {
          links[a.getAttribute("href").slice(1)] = a;
        });
        if (window.IntersectionObserver && Object.keys(links).length) {
          var io = new IntersectionObserver(function (entries) {
            entries.forEach(function (en) {
              if (!en.isIntersecting) return;
              Object.keys(links).forEach(function (id) {
                links[id].classList.toggle("nx143-toc-on", id === en.target.id);
                if (id === en.target.id) links[id].setAttribute("aria-current", "true");
                else links[id].removeAttribute("aria-current");
              });
            });
          }, { rootMargin: "-20% 0px -70% 0px" });
          body.querySelectorAll("section[id], h2[id], h3[id]").forEach(function (s) {
            if (links[s.id]) io.observe(s);
          });
        }
        var tools = document.querySelector(".guide-tools");
        var sections = body.querySelectorAll(":scope > section");
        if (tools && sections.length >= 2 && !body.querySelector(".nx143-inline-tool")) {
          var inline = tools.cloneNode(true);
          inline.className += " nx143-inline-tool";
          inline.setAttribute("data-component", "GuideInlineToolCard");
          inline.removeAttribute("data-guide-tools");
          sections[1].parentNode.insertBefore(inline, sections[1].nextSibling);
        }
      }
    } catch (e) {}

    /* ---- 144-B 제보 모달(0건 검색·임무 상세): 전송 없음, 로컬 draft + PII 경고 ---- */
    var openReportModal = function (contextLabel) {
      var old = document.querySelector(".nx144-modal");
      if (old) { old.remove(); return; }
      var draft = lsGet("nexa:report-draft:v1", { kind: "쿠폰", text: "" });
      var modal = document.createElement("div");
      modal.className = "nx144-modal"; modal.setAttribute("role", "dialog");
      modal.setAttribute("aria-modal", "true"); modal.setAttribute("aria-label", "정보 제보");
      modal.setAttribute("data-component", "ReportModal");
      modal.innerHTML = "<b>정보 제보</b>"
        + (contextLabel ? '<p class="nx138-note">' + esc(contextLabel) + "</p>" : "")
        + '<textarea rows="3" aria-label="제보 내용" placeholder="한 줄이면 돼요">'
        + esc(draft.text || "") + "</textarea>"
        + '<p class="nx144-pii" role="alert" hidden>개인정보(이메일·전화번호 등)로 보이는 내용이 있어요. '
        + "지우고 복사하는 걸 권장해요.</p>"
        + '<div class="nx138-sheet-actions">'
        + '<button type="button" class="nx138-chip nx144-copy">제보문 복사</button>'
        + '<button type="button" class="nx138-chip nx144-close">닫기</button></div>'
        + '<p class="nx138-note">전송되지 않아요. 이 기기에 초안만 저장돼요. '
        + "이름·연락처 같은 개인정보는 적지 마세요.</p>";
      document.body.appendChild(modal);
      var ta = modal.querySelector("textarea");
      var pii = modal.querySelector(".nx144-pii");
      var check = function () {
        draft.text = ta.value; lsSet("nexa:report-draft:v1", draft);
        pii.hidden = !hasPii(ta.value);
      };
      ta.addEventListener("input", check); check();
      modal.querySelector(".nx144-copy").addEventListener("click", function () {
        check();
        copyText("[NEXA 제보] " + (ta.value.trim() || "(내용 없음)")
          + "\n페이지: " + location.pathname, "제보문 복사됐어요");
      });
      modal.querySelector(".nx144-close").addEventListener("click", function () { modal.remove(); });
      modal.addEventListener("keydown", function (e) { if (e.key === "Escape") modal.remove(); });
      ta.focus();
    };
    try {
      document.querySelectorAll("[data-search-empty]").forEach(function (empty) {
        if (empty.querySelector(".nx144-report-btn")) return;
        var b = document.createElement("button");
        b.type = "button"; b.className = "nx138-chip nx144-report-btn";
        b.textContent = "찾는 정보 제보하기";
        b.addEventListener("click", function () { openReportModal("검색 결과가 0건이었어요"); });
        empty.appendChild(b);
      });
      if (game === "silver-palace") {
        var detail = document.getElementById("detail-panel");
        if (detail && !detail.querySelector(".nx144-report-btn")) {
          var db = document.createElement("button");
          db.type = "button"; db.className = "nx138-chip nx144-report-btn";
          db.textContent = "이 임무 정보 제보";
          db.addEventListener("click", function () {
            var h = detail.querySelector("h3, h4");
            openReportModal(h ? "임무: " + h.textContent.trim() : "임무 상세");
          });
          detail.appendChild(db);
        }
      }
    } catch (e) {}

    /* ---- 144-B 핫픽스/패치 배너: 접이식 + 버전별 닫힘 유지 (허브 실데이터 버전만) ---- */
    try {
      var version = "", bannerVer = "", displayVer = "";
      if (game === "lol") {
        var ld = document.getElementById("lol-data");
        var ldData = window.__LOL_DATA__ || (ld ? JSON.parse(ld.textContent) : null);
        if (ldData) {
          version = ldData.version || "";
          bannerVer = version ? ("26.24 (DDragon " + version + ")") : "";
        }
      } else if (game === "tft") {
        var td2 = document.getElementById("tft-data");
        if (td2) version = (JSON.parse(td2.textContent).patch || {}).currentVersion || "";
        /* 263-A: TFT 패치 표기 통일(257-B 계약) — 데이터 버전(19.2)은 그대로 두고 배너 표시만 19.2b */
        if (version === "19.2") displayVer = "19.2b";
      }
      if (!bannerVer) bannerVer = version;
      if (!displayVer) displayVer = version;
      if (version) {
        var dismissKey = "nexa:patch-banner:" + game + ":" + version + ":v1";
        function bindPatchBanner(banner) {
          banner.querySelector(".nx144-banner-fold").addEventListener("click", function () {
            var bodyEl = banner.querySelector(".nx144-banner-body");
            bodyEl.hidden = !bodyEl.hidden;
            this.setAttribute("aria-expanded", String(!bodyEl.hidden));
            this.textContent = bodyEl.hidden ? "자세히" : "접기";
          });
          banner.querySelector(".nx144-banner-close").addEventListener("click", function () {
            lsSet(dismissKey, true); banner.remove();
          });
        }
        var existing = document.querySelector(".nx144-patch-banner");
        if (existing) {
          /* 140-D W-1: lol 허브는 첫 페인트 전에 페이지 인라인 스크립트가 배너를 미리 그려 둔다 —
             여기서는 버전 문구를 채우고 접기·닫기 동작만 연결한다(중복 삽입·레이아웃 밀림 없음). */
          var verEls = existing.querySelectorAll(".nx144-pb-ver");
          for (var vi = 0; vi < verEls.length; vi++) verEls[vi].textContent = bannerVer;
          if (lsGet(dismissKey, false)) existing.remove();
          else bindPatchBanner(existing);
        } else if (!lsGet(dismissKey, false)) {
          var banner = document.createElement("div");
          banner.className = "nx144-patch-banner";
          banner.setAttribute("data-component", "PatchBanner");
          banner.innerHTML = "<b>패치 " + esc(displayVer) + " 기준</b>"
            + '<button type="button" class="nx138-chip nx144-banner-fold" aria-expanded="false">자세히</button>'
            + '<button type="button" class="nx138-chip nx144-banner-close" aria-label="패치 배너 닫기">닫기</button>'
            + '<p class="nx144-banner-body" hidden>이 허브 데이터는 패치 ' + esc(displayVer)
            + " 기준으로 확인됐어요. 핫픽스로 수치가 바뀌면 데이터 기준일이 함께 갱신돼요.</p>";
          var main = document.querySelector("main") || document.body;
          main.appendChild(banner); /* CLS: 첫 화면 밀림 방지 */
          bindPatchBanner(banner);
        }
      }
    } catch (e) {}
  });
})();

/* ===== 140-B 동결 결함: 홈 배너 실배선 (home-alerts-banner.json, 방어적) =====
   빌드 산출물 기준 상대경로 ../data/generated/home-alerts-banner.json 을 읽는다.
   140-A 빌드 연동이 다른 경로를 쓰면 <meta name="home-alerts-banner" content="..."> 로 덮을 수 있다.
   파일 없음/로드 실패/빈 배열이면 조용히 숨기고 레이아웃을 만들지 않는다. */
(function () {
  "use strict";
  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function lsGet(k, fb) {
    try { var v = JSON.parse(window.localStorage.getItem(k) || "null"); return v == null ? fb : v; }
    catch (e) { return fb; }
  }
  function lsSet(k, v) { try { window.localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function toast(msg) {
    var t = document.querySelector(".nx138-toast");
    if (!t) {
      t = document.createElement("div"); t.className = "nx138-toast";
      t.setAttribute("role", "status"); t.setAttribute("aria-live", "polite");
      document.body.appendChild(t);
    }
    t.textContent = msg; t.classList.add("on");
    clearTimeout(t._h); t._h = setTimeout(function () { t.classList.remove("on"); }, 2200);
  }
  function copyText(text, okMsg) {
    function done() { toast(okMsg || "복사됐어요"); }
    function fail() { toast("복사에 실패했어요"); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, fail);
    } else {
      var ta = document.createElement("textarea"); ta.value = text;
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy") ? done() : fail(); } catch (e) { fail(); }
      ta.remove();
    }
  }
  /* 스키마 방어: 필드명이 달라도 핵심만 뽑고, 없으면 버린다 (추측 수치 없음) */
  var GAME_KO = {
    genshin: "원신", starrail: "스타레일", wuwa: "명조", lol: "LoL",
    tft: "TFT", pokemon: "포켓몬 챔피언스", "silver-palace": "실버 팰리스",
    "arc-raiders": "아크 레이더스", maplestory: "메이플스토리", sts2: "슬더스2"
  };
  function parseBannerDate(subtitle, id) {
    var m = /\b(20\d{2}-\d{2}-\d{2})\b/.exec(String(subtitle || ""));
    if (!m) m = /\b(20\d{2}-\d{2}-\d{2})\b/.exec(String(id || ""));
    return m ? m[1] : "";
  }
  function liveDday(targetDate, fallbackDday, nowMs) {
    if (!targetDate) return (fallbackDday != null && fallbackDday !== "" ? Number(fallbackDday) : null);
    var p = targetDate.split("-");
    if (p.length !== 3) return (fallbackDday != null && fallbackDday !== "" ? Number(fallbackDday) : null);
    var kstNow = new Date(nowMs + 9 * 3600 * 1000);
    var todayUtc = Date.UTC(kstNow.getUTCFullYear(), kstNow.getUTCMonth(), kstNow.getUTCDate());
    var tgtUtc = Date.UTC(+p[0], +p[1] - 1, +p[2]);
    return Math.round((tgtUtc - todayUtc) / (24 * 3600 * 1000));
  }
  function bannerHasGameName(title, gameKey) {
    var t = String(title || "");
    if (!gameKey) return true;
    var g = String(gameKey);
    if (t.toLowerCase().indexOf(g.toLowerCase()) !== -1) return true;
    var ko = GAME_KO[g];
    if (ko && t.indexOf(ko) !== -1) return true;
    return false;
  }
  function normalizeBanner(b, i) {
    if (!b || typeof b !== "object") return null;
    var code = b.code || b.coupon || b.coupon_code || b.couponCode || "";
    var title = b.title || b.label || b.text || b.message || b.name || "";
    var game = b.game || b.game_label || b.gameLabel || "";
    var subtitle = String(b.subtitle || "");
    var type = String(b.type || "");
    if (!title && !code) return null;
    var url = b.url || b.href || b.link || "";
    if (url && !/^(\/|https:\/\/)/.test(String(url))) url = "";
    var id = String(b.id || b.key || code || title || i);
    var targetDate = (type === "update_recent") ? "" : parseBannerDate(subtitle, id);
    /* update_recent 는 D-day 대상이 아니지만 기준일이 오래되면 '최신' 표기가 거짓이 된다.
       생성본이 갱신되지 않아도 72시간(생성 windows.recent_update_hours) 지난 항목은 숨긴다. */
    var asOfDate = (type === "update_recent") ? parseBannerDate(subtitle, id) : "";
    return {
      id: id,
      title: String(title || code),
      game: String(game || ""),
      code: String(code || ""),
      url: String(url || ""),
      serviceDate: String(b.service_date || b.serviceDate || b.date || ""),
      dday: (b.dday != null ? b.dday : (b.d_day != null ? b.d_day : null)),
      subtitle: subtitle,
      type: type,
      targetDate: targetDate,
      asOfDate: asOfDate
    };
  }
  function bannerVisible(banner, dismissed, nowMs) {
    var d = dismissed && dismissed[banner.id];
    if (!d) return true;
    if (banner.serviceDate && d.serviceDate === banner.serviceDate) return false;
    return !(d.t && nowMs - d.t < 24 * 60 * 60 * 1000);
  }
  window.__NX140B__ = { normalizeBanner: normalizeBanner, bannerVisible: bannerVisible,
    liveDday: liveDday, bannerPath: "../data/generated/home-alerts-banner.json" };

  function ready(fn) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn);
    else fn();
  }
  ready(function () {
    try {
      var home = document.querySelector(".nh-home");
      if (!home || typeof window.fetch !== "function") return;
      var meta = document.querySelector('meta[name="home-alerts-banner"]');
      var path = (meta && meta.getAttribute("content")) || window.__NX140B__.bannerPath;
      window.fetch(path, { credentials: "same-origin" }).then(function (r) {
        if (!r.ok) return null;
        return r.json().catch(function () { return null; });
      }).catch(function () {
        if (!document.querySelector(".nx138-routine")) home.classList.add("nx138-nostrip");
        return null;
      }).then(function (data) {
        var list = data && Array.isArray(data.banners) ? data.banners
          : (Array.isArray(data) ? data : []);
        var dismissed = lsGet("nexa:home-banner-dismiss:v1", {});
        var nowMs = Date.now();
        var banners = list.map(normalizeBanner).filter(function (b) {
          if (!b || !bannerVisible(b, dismissed, nowMs)) return false;
          var dd = liveDday(b.targetDate, b.dday, nowMs);
          if (dd !== null && dd < 0) return false;
          if (b.asOfDate && liveDday(b.asOfDate, null, nowMs) < -3) return false;
          b._liveDday = dd;
          return true;
        });
        var strip = document.querySelector(".nx138-routine");
        var existingText = strip ? (strip.textContent || "") : "";
        var fresh = banners.filter(function (b) {
          if (b.code && existingText.indexOf(b.code) !== -1) return false;
          return true;
        }).slice(0, 3);
        if (!fresh.length) {
          /* 179-B: 스트립이 없으면 CLS 예약(점프바 아래 60px)을 해제한다 */
          if (!strip) home.classList.add("nx138-nostrip");
          return;
        }
        if (!strip) {
          strip = document.createElement("div");
          strip.className = "nx138-routine"; strip.setAttribute("data-component", "GamerRoutineStrip");
          strip.innerHTML = "<b>오늘의 루틴</b>";
          var jump = home.querySelector(".nh-jump");
          if (jump && jump.nextSibling) home.insertBefore(strip, jump.nextSibling);
          else home.insertBefore(strip, home.firstChild);
        }
        fresh.forEach(function (b) {
          if (b.code && (strip.textContent || "").indexOf(b.code) !== -1) return;
          var wrap = document.createElement("span");
          wrap.className = "nx140-banner"; wrap.setAttribute("data-component", "HomeAlertBanner");
          var prefix = (!bannerHasGameName(b.title, b.game))
            ? ((GAME_KO[b.game] || b.game) + " · ") : "";
          var dd = b._liveDday;
          var dSuffix = (dd === null || isNaN(dd)) ? "" : (dd === 0 ? " 오늘 마감" : " D-" + dd);
          var label = prefix + b.title + dSuffix;
          var showCode = !!(b.code && b.title.indexOf(b.code) === -1);
          var main;
          if (b.code) {
            main = document.createElement("button");
            main.type = "button"; main.className = "nx138-chip nx140-banner-main";
            main.setAttribute("aria-label", label + " 쿠폰 " + b.code + " 복사");
            main.innerHTML = esc(label) + (showCode ? " <code>" + esc(b.code) + "</code>" : "");
            main.addEventListener("click", function () {
              copyText(b.code, "쿠폰 코드 복사됐어요");
            });
          } else if (b.url) {
            main = document.createElement("a");
            main.className = "nx138-chip nx140-banner-main"; main.href = b.url;
            main.textContent = label;
          } else {
            main = document.createElement("span");
            main.className = "nx138-chip nx140-banner-main"; main.textContent = label;
          }
          var close = document.createElement("button");
          close.type = "button"; close.className = "nx140-banner-close";
          close.setAttribute("aria-label", label + " 배너 닫기");
          close.textContent = "×";
          close.addEventListener("click", function () {
            var d = lsGet("nexa:home-banner-dismiss:v1", {});
            d[b.id] = { t: Date.now(), serviceDate: b.serviceDate };
            lsSet("nexa:home-banner-dismiss:v1", d);
            wrap.remove();
          });
          wrap.appendChild(main); wrap.appendChild(close);
          strip.appendChild(wrap);
        });
      }).catch(function () { /* 없음/실패: 조용히 숨김 */ });
    } catch (e) {}
  });
})();
