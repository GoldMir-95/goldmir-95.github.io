/* TIERQ 212-B Queue2 (211-B 확장) — 피클 items.json 계약 직결·해시 공유
 * 211-B 원본: — TFT 킬러 도구: 보유 재료 클릭 → 갈 수 있는 메타 덱 추천·전환 가이드
 *
 * 데이터 원본은 페이지에 이미 있는 것만 재사용한다(새 통계·덱 날조 없음):
 *   1순위 opts.data, 2순위 window.TIERQ_TFT_DATA / window.NEXA_TFT_DATA,
 *   3순위 <script id="tft-data" type="application/json"> (현재 TFT 허브의 실제 원본).
 *   형태: { patch:{currentVersion}, dd, components:[{k,n,s,stat}] (재료 8종),
 *           items:[{n,a,b,i,e,why}] (완성템 36종, a/b = 재료 key),
 *           decks:[{id,name,tier,tempo,carry,lv,early,itemOrder,stats:{avg,top4,...},
 *                   units:[{n,cid,cost,pos:"행-열"(0~3행·0~6열),star,items:[완성템 이름],itemAlt?}]}] }
 *
 * 추천 규칙(화면에도 그대로 적는다):
 *   - 덱의 필요 완성템 = units[].items 전부(중복 포함). itemAlt(대체템)는 점수에서 빼고
 *     남은 재료로 만들 수 있을 때만 따로 표시한다.
 *   - "지금 완성 가능" = 보유 재료를 겹쳐 쓰지 않고 동시에 만들 수 있는 최대 개수(정확 탐색).
 *     기존 m1aDeckFit처럼 아이템마다 따로 세면 같은 재료를 중복 계산하므로 그 방식을 쓰지 않는다.
 *     동률이면 덱 데이터 순서상 앞 유닛의 아이템을 먼저 고른다.
 *   - "재료 겹침" = Σ min(보유, 덱 총 필요) / 덱 총 필요 재료 수.
 *   - 정렬: 완성 가능 개수 ↓ → 재료 겹침 ↓ → 보유 재료 종류를 많이 쓰는 덱 → 겹침 비율 ↓ → 티어 → 평균 등수 ↑.
 *   - "재료 1개만 더" = 최적 제작 후 남은 재료 기준으로 딱 1개 부족한 덱 아이템.
 *
 * 마운트: <div id="tierq-211b-tft"></div> 하나면 자동 초기화된다.
 * 전역은 window.TIERQ211B_TFT 하나만 노출한다. 병합·배포·HTML 연결은 코디네이터 몫.
 */
(function (global) {
  "use strict";

  var MOUNT_ID = "tierq-211b-tft";
  var MAX_PER_COMPONENT = 6; /* 기존 b069 보유 재료 도구와 같은 상한 */
  var INV_KEY = "nexa:tft:inv:v1"; /* 기존 b069와 같은 저장 키 — 두 도구가 같은 보유 재료를 본다 */
  var TOP_N = 5;
  var BUILD_TOP_N = 8; /* 지금 완성 가능 칩 기본 노출 수 — 나머지는 더 보기 토글 */

  /* 재료 아이콘: TFT 허브 인라인 itemImages 표의 재료 8종만 옮겼다(Data Dragon 16.24.1 tft-item). */
  var COMPONENT_ICON = {
    bf: "DA_Component_BFSword",
    bow: "DA_Component_RecurveBow",
    rod: "DA_Component_NeedlesslyLargeRod",
    tear: "DA_Component_TearOfTheGoddess",
    vest: "DA_Component_ChainVest",
    cloak: "DA_Component_NegatronCloak",
    belt: "DA_Component_GiantsBelt",
    glove: "DA_Component_SparringGloves"
  };
  var ITEM_ICON_BASE = "https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-item/";
  /* champion/ 에 초상화가 없는 TFT 전용 유닛 — 허브 인라인 표와 동일 */
  var TFT_ONLY = { Smeech: "DA_Smeech19", Alune: "DA_Alune19", Kobuko: "DA_Kobuko19" };
  var TIER_RANK = { "S+": 0, S: 1, A: 2, B: 3, C: 4 };

  /* ---------------- 순수 로직 (DOM 없음 — node에서 그대로 검증 가능) ---------------- */

  function isObj(v) { return !!v && typeof v === "object" && !Array.isArray(v); }
  function patchLabel(v) { var p = String(v || ""); return p === "19.2" ? "19.2b" : p; }

  function validData(d) {
    return isObj(d) && Array.isArray(d.components) && d.components.length > 0 &&
      Array.isArray(d.items) && Array.isArray(d.decks);
  }

  function normalizeOwned(owned, components) {
    var out = {};
    (components || []).forEach(function (c) {
      var n = owned ? parseInt(owned[c.k], 10) : 0;
      out[c.k] = isFinite(n) ? Math.max(0, Math.min(MAX_PER_COMPONENT, n)) : 0;
    });
    return out;
  }

  function ownedTotal(owned) {
    return Object.keys(owned || {}).reduce(function (s, k) { return s + (owned[k] || 0); }, 0);
  }

  function itemIndex(items) {
    var byName = {};
    (items || []).forEach(function (it) { if (it && it.n) byName[it.n] = it; });
    return byName;
  }

  /* 덱 필요 완성템 목록(유닛 순서 유지). 조합표에 없는 이름은 세지 않고 unknown으로만 센다. */
  function deckEntries(deck, byName) {
    var entries = [], unknown = 0;
    (deck.units || []).forEach(function (u) {
      (u.items || []).forEach(function (name) {
        var it = byName[name];
        if (!it) { unknown++; return; }
        entries.push({ unit: u.n, item: name, a: it.a, b: it.b });
      });
    });
    return { entries: entries, unknown: unknown };
  }

  function canCraft(entry, left) {
    if (entry.a === entry.b) return (left[entry.a] || 0) >= 2;
    return (left[entry.a] || 0) >= 1 && (left[entry.b] || 0) >= 1;
  }

  function missingCount(entry, left) {
    if (entry.a === entry.b) return Math.max(0, 2 - (left[entry.a] || 0));
    return Math.max(0, 1 - (left[entry.a] || 0)) + Math.max(0, 1 - (left[entry.b] || 0));
  }

  function missingKey(entry, left) {
    if (entry.a === entry.b) return entry.a;
    return (left[entry.a] || 0) < 1 ? entry.a : entry.b;
  }

  /* 동시에 만들 수 있는 최대 개수 + 그 조합(동률이면 앞 아이템 우선). 덱 아이템 ≤ 12개라 전수 탐색으로 충분하다. */
  function optimalCraft(entries, owned, compKeys) {
    var memo = {};
    function solve(idx, left) {
      if (idx >= entries.length) return { picked: [], left: left };
      var key = idx + "|" + compKeys.map(function (k) { return left[k] || 0; }).join(",");
      if (memo[key]) return memo[key];
      var skip = solve(idx + 1, left);
      var best = skip;
      var e = entries[idx];
      if (canCraft(e, left)) {
        var next = {};
        compKeys.forEach(function (k) { next[k] = left[k] || 0; });
        next[e.a]--; next[e.b]--;
        var takeRest = solve(idx + 1, next);
        var take = { picked: [idx].concat(takeRest.picked), left: takeRest.left };
        if (take.picked.length >= skip.picked.length) best = take;
      }
      memo[key] = best;
      return best;
    }
    var start = {};
    compKeys.forEach(function (k) { start[k] = owned[k] || 0; });
    return solve(0, start);
  }

  function rankDecks(data, ownedInput, contract) {
    if (!validData(data)) return [];
    var owned = normalizeOwned(ownedInput, data.components);
    if (ownedTotal(owned) === 0) return [];
    var byName = itemIndex(data.items);
    var boost = contractDeckBoost(contract, owned);
    var compKeys = data.components.map(function (c) { return c.k; });
    var compName = {};
    data.components.forEach(function (c) { compName[c.k] = c.n; });

    var rows = data.decks.map(function (deck) {
      var got = deckEntries(deck, byName);
      var entries = got.entries;
      var demand = {};
      entries.forEach(function (e) {
        demand[e.a] = (demand[e.a] || 0) + 1;
        demand[e.b] = (demand[e.b] || 0) + 1;
      });
      var demandTotal = entries.length * 2;
      var overlap = compKeys.reduce(function (s, k) {
        return s + Math.min(owned[k] || 0, demand[k] || 0);
      }, 0);
      /* 동률 보정: 보유한 재료 종류를 덱이 총 몇 개 쓰는지(재료 1개만 골랐을 때 겹침이 전부 1로 같아지는 경우) */
      var ownedKindDemand = compKeys.reduce(function (s, k) {
        return s + ((owned[k] || 0) > 0 ? (demand[k] || 0) : 0);
      }, 0);
      var opt = optimalCraft(entries, owned, compKeys);
      var pickedSet = {};
      opt.picked.forEach(function (i) { pickedSet[i] = 1; });

      var craftable = opt.picked.map(function (i) {
        return { unit: entries[i].unit, item: entries[i].item };
      });
      var nextOne = [];
      entries.forEach(function (e, i) {
        if (pickedSet[i]) return;
        if (missingCount(e, opt.left) === 1) {
          var mk = missingKey(e, opt.left);
          nextOne.push({ unit: e.unit, item: e.item, missing: mk, missingName: compName[mk] || mk });
        }
      });
      var missing = compKeys
        .map(function (k) { return { k: k, name: compName[k], n: Math.max(0, (demand[k] || 0) - (owned[k] || 0)) }; })
        .filter(function (m) { return m.n > 0; })
        .sort(function (x, y) { return y.n - x.n || compKeys.indexOf(x.k) - compKeys.indexOf(y.k); });

      /* 대체템(itemAlt)은 점수 제외 — 최적 제작 후 남은 재료로 바로 되면 참고로만 */
      var altReady = [];
      (deck.units || []).forEach(function (u) {
        (u.itemAlt || []).forEach(function (name) {
          var it = byName[name];
          if (it && canCraft({ a: it.a, b: it.b }, opt.left) &&
              !altReady.some(function (r) { return r.unit === u.n && r.item === name; })) {
            altReady.push({ unit: u.n, item: name });
          }
        });
      });

      var avg = deck.stats ? parseFloat(deck.stats.avg) : NaN;
      return {
        deck: deck,
        id: deck.id,
        name: deck.name,
        tier: deck.tier || "",
        craftable: craftable,
        craftableCount: craftable.length,
        totalItems: entries.length,
        unknownItems: got.unknown,
        overlap: overlap,
        ownedKindDemand: ownedKindDemand,
        demandTotal: demandTotal,
        overlapRatio: demandTotal ? overlap / demandTotal : 0,
        nextOne: nextOne,
        missing: missing,
        altReady: altReady,
        contractHits: boost.hits[deck.id] || 0,
        leftover: ownedTotal(opt.left),
        avg: isFinite(avg) ? avg : 99
      };
    }).filter(function (r) { return r.overlap > 0; });

    /* 재료 1개만 골랐으면 겹침이 전부 같아지므로 그 재료를 많이 쓰는 덱을, 여럿이면 덱 완성 비율을 먼저 본다 */
    var single = ownedTotal(owned) === 1;
    rows.sort(function (x, y) {
      return y.craftableCount - x.craftableCount ||
        y.overlap - x.overlap ||
        y.contractHits - x.contractHits ||
        (single ? y.ownedKindDemand - x.ownedKindDemand : y.overlapRatio - x.overlapRatio) ||
        (single ? y.overlapRatio - x.overlapRatio : y.ownedKindDemand - x.ownedKindDemand) ||
        ((TIER_RANK[x.tier] != null ? TIER_RANK[x.tier] : 9) -
         (TIER_RANK[y.tier] != null ? TIER_RANK[y.tier] : 9)) ||
        x.avg - y.avg ||
        String(x.name).localeCompare(String(y.name), "ko");
    });
    return rows;
  }


  /* ---------------- 212-B: items.json 계약(피클 PR #370 스키마) ----------------
   * 계약: {schema_version, patch_version, components:[{key,name,aliases,search,
   *   name_initials,initials,builds:[완성템 id],decks:[덱 id]}],
   *   items:[{id,name,components:[key,key],aliases,search,name_initials,initials,decks,use_count}]}
   * 계약이 없으면(미병합·404·스키마 불일치) 페이지 데이터 이름+계산 초성만으로 폴백한다.
   * 별칭·초성 데이터를 코드에 하드코딩하지 않는다. */
  var ITEMS_URL_CANDIDATES = ["items.json", "data/tft/items.json", "../data/tft/items.json"];
  var HASH_PREFIX = "#tft-mat=";

  function normQuery(q) {
    return String(q == null ? "" : q).toLowerCase().replace(/[\s.\-_·]/g, "");
  }
  var CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
  function choseongOf(name) {
    return String(name || "").split("").map(function (ch) {
      var code = ch.charCodeAt(0);
      if (code >= 0xac00 && code <= 0xd7a3) return CHOSEONG[Math.floor((code - 0xac00) / 588)];
      return /[a-z0-9]/i.test(ch) ? ch.toLowerCase() : "";
    }).join("");
  }
  function validItemsContract(d) {
    return isObj(d) && Array.isArray(d.components) && d.components.length > 0 &&
      Array.isArray(d.items) && d.items.length > 0 &&
      d.components.every(function (c) { return c && c.key && c.name && Array.isArray(c.builds) && Array.isArray(c.decks); }) &&
      d.items.every(function (i) { return i && i.id && i.name && Array.isArray(i.components) && Array.isArray(i.decks); });
  }
  /* 점수 낮을수록 앞: 이름초성 정확 > 별칭/검색어 정확 > 초성 정확 > 이름 정확 > 접두 > 부분.
     같은 점수면 재료가 완성템보다 앞(ㄷㄱ→B.F. 대검이 가고일 돌갑옷보다 앞). */
  function matchScore(entry, q) {
    var fields = [
      [entry.name_initials, 0], [entry.aliases, 1], [entry.search, 1],
      [entry.initials, 2], [[entry.name], 3]
    ];
    var best = 99;
    fields.forEach(function (pair) {
      (pair[0] || []).forEach(function (f) {
        var nf = normQuery(f);
        if (!nf) return;
        if (nf === q) best = Math.min(best, pair[1]);
        else if (nf.indexOf(q) === 0) best = Math.min(best, 4 + pair[1] / 10);
        else if (nf.indexOf(q) > 0) best = Math.min(best, 6 + pair[1] / 10);
      });
    });
    return best;
  }
  function searchContract(contract, query, limit) {
    var q = normQuery(query);
    if (!validItemsContract(contract) || !q) return [];
    var rows = [];
    contract.components.forEach(function (c) {
      var sc = matchScore(c, q);
      if (sc < 99) rows.push({ kind: "component", key: c.key, name: c.name, score: sc,
        builds: c.builds.slice(), decks: c.decks.slice(), icon: c.icon || "" });
    });
    contract.items.forEach(function (i) {
      var sc = matchScore(i, q);
      if (sc < 99) rows.push({ kind: "item", id: i.id, name: i.name, score: sc,
        components: i.components.slice(), decks: i.decks.slice(),
        useCount: i.use_count || 0, icon: i.icon || "" });
    });
    rows.sort(function (x, y) {
      return x.score - y.score ||
        (x.kind === y.kind ? 0 : x.kind === "component" ? -1 : 1) ||
        String(x.name).localeCompare(String(y.name), "ko");
    });
    return rows.slice(0, limit || 8);
  }
  /* 폴백: 페이지 데이터의 이름과 계산 초성만(별칭 없음 — 화면에 그대로 표기) */
  function searchPageData(data, query, limit) {
    var q = normQuery(query);
    if (!validData(data) || !q) return [];
    var rows = [];
    data.components.forEach(function (c) {
      var sc = matchScore({ name: c.n, name_initials: [choseongOf(c.n)] }, q);
      if (sc < 99) rows.push({ kind: "component", key: c.k, name: c.n, score: sc, builds: [], decks: [] });
    });
    data.items.forEach(function (i) {
      var sc = matchScore({ name: i.n, name_initials: [choseongOf(i.n)] }, q);
      if (sc < 99) rows.push({ kind: "item", name: i.n, score: sc, components: [i.a, i.b], decks: [] });
    });
    rows.sort(function (x, y) {
      return x.score - y.score ||
        (x.kind === y.kind ? 0 : x.kind === "component" ? -1 : 1) ||
        String(x.name).localeCompare(String(y.name), "ko");
    });
    return rows.slice(0, limit || 8);
  }
  /* 계약 보강: 선택 재료가 decks에 닿는 덱별 히트 수 + 지금 builds로 완성 가능한 완성템 이름 */
  function contractDeckBoost(contract, owned) {
    var boost = { hits: {}, craftableBuilds: [] };
    if (!validItemsContract(contract)) return boost;
    var byId = {};
    contract.items.forEach(function (i) { byId[i.id] = i; });
    var seenBuild = {};
    contract.components.forEach(function (c) {
      if (!((owned || {})[c.key] > 0)) return;
      c.decks.forEach(function (id) { boost.hits[id] = (boost.hits[id] || 0) + 1; });
      c.builds.forEach(function (id) {
        var it = byId[id];
        if (!it || seenBuild[id]) return;
        var need = {};
        it.components.forEach(function (k) { need[k] = (need[k] || 0) + 1; });
        var ok = Object.keys(need).every(function (k) { return ((owned || {})[k] || 0) >= need[k]; });
        if (ok) { seenBuild[id] = 1; boost.craftableBuilds.push({ id: id, name: it.name, icon: it.icon || "", decks: it.decks.slice() }); }
      });
    });
    return boost;
  }
  /* 해시 공유: #tft-mat=bf2.bow1 (개수 1은 생략 가능하게 bf.bow2도 파싱) */
  function encodeOwnedHash(owned, components) {
    var parts = (components || []).filter(function (c) { return (owned || {})[c.k] > 0; })
      .map(function (c) { return c.k + (owned[c.k] > 1 ? owned[c.k] : ""); });
    return parts.length ? HASH_PREFIX + parts.join(".") : "";
  }
  function decodeOwnedHash(hash, components) {
    var h = String(hash || "");
    var legacy = /[&#]inv=([a-z0-9.]+)/.exec(h);
    if (h.indexOf(HASH_PREFIX) !== 0 && !legacy) return null;
    var known = {};
    (components || []).forEach(function (c) { known[c.k] = 1; });
    var owned = {};
    (legacy && h.indexOf(HASH_PREFIX) !== 0 ? legacy[1] : h.slice(HASH_PREFIX.length)).split(".").forEach(function (part) {
      var m = /^([a-z]+)(\d*)$/.exec(part);
      if (m && known[m[1]]) owned[m[1]] = m[2] ? parseInt(m[2], 10) : 1;
    });
    return normalizeOwned(owned, components);
  }

  /* 228-B: 1클릭 공유 — #396 메이플·명조 규격([TIERQ 게임] 3줄 요약 + 고정 URL).
     개인 선택 해시는 주소창에만 남기고 공유문 URL은 고정한다. */
  var SHARE_URL = "https://tierq.pages.dev/tft/";
  function buildShareText(data, owned, rows) {
    var patch = data && data.patch && data.patch.currentVersion ? patchLabel(data.patch.currentVersion) : "";
    var names = ((data && data.components) || []).filter(function (c) { return (owned || {})[c.k] > 0; })
      .map(function (c) { return c.n + (owned[c.k] > 1 ? "×" + owned[c.k] : ""); });
    var total = ownedTotal(owned || {});
    var line1 = "[TIERQ TFT] " + (patch ? "패치 " + patch + " · " : "") +
      (total ? "재료 " + total + "개: " + names.join(", ")
             : "메타 덱 " + ((data && data.decks) || []).length + "종");
    var top = rows && rows.length ? rows[0] : null;
    var line2 = top
      ? "1순위 " + top.name + (top.tier ? " (" + top.tier + ")" : "") +
        " · 완성 " + top.craftableCount + "/" + top.totalItems + "개 · 겹치는 덱 " + rows.length + "종"
      : "완성템 " + ((data && data.items) || []).length + "종 · 증강 티어 19.1 기준";
    return line1 + "\n" + line2 + "\n" + SHARE_URL;
  }
  function legacyCopy228(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", "");
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return !!ok;
    } catch (e) { return false; }
  }
  function copyShare228(text, done, fail) {
    var fallback = function () { legacyCopy228(text) ? done() : fail(); };
    if (global.navigator && global.navigator.clipboard && global.navigator.clipboard.writeText) {
      global.navigator.clipboard.writeText(text).then(done, fallback);
    } else fallback();
  }

  /* ---------------- DOM 렌더 ---------------- */

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function readPageData() {
    if (typeof document === "undefined") return null;
    if (validData(global.TIERQ_TFT_DATA)) return global.TIERQ_TFT_DATA;
    if (validData(global.NEXA_TFT_DATA)) return global.NEXA_TFT_DATA;
    var el = document.getElementById("tft-data");
    if (!el) return null;
    try {
      var d = JSON.parse(el.textContent);
      return validData(d) ? d : null;
    } catch (e) { return null; }
  }

  function loadOwned(components) {
    try {
      var raw = global.localStorage && global.localStorage.getItem(INV_KEY);
      return normalizeOwned(raw ? JSON.parse(raw) : {}, components);
    } catch (e) { return normalizeOwned({}, components); }
  }

  function saveOwned(owned) {
    try {
      if (global.localStorage) global.localStorage.setItem(INV_KEY, JSON.stringify(owned));
    } catch (e) { /* 저장 실패해도 도구는 계속 동작한다 */ }
  }

  function champImg(data, unit) {
    var cid = unit.cid || unit.c || "";
    if (!/^[A-Za-z0-9_]+$/.test(cid)) return "";
    var dd = typeof data.dd === "string" && data.dd ? data.dd : "";
    if (!dd) return "";
    var src = TFT_ONLY[cid]
      ? dd.replace("/img/champion/", "/img/tft-champion/") + TFT_ONLY[cid] + ".png"
      : dd + cid + ".png";
    return '<img src="' + esc(src) + '" alt="" width="40" height="40" loading="lazy" decoding="async" ' +
      'onerror="this.remove()">';
  }

  function costClass(cost) {
    return (cost >= 1 && cost <= 5) || cost === 7 ? "tq211-cost-" + cost : "tq211-cost-1";
  }

  /* 4행 × 7열 미니보드. pos "행-열"이 없는/범위 밖 유닛은 칸에 넣지 않는다(위치 날조 금지). */
  function boardHtml(data, deck) {
    var cells = {};
    var placed = [];
    (deck.units || []).forEach(function (u) {
      var m = /^([0-3])-([0-6])$/.exec(String(u.pos || ""));
      if (!m || cells[u.pos]) return;
      cells[u.pos] = u;
      placed.push(u);
    });
    if (!placed.length) return "";
    var label = placed.map(function (u) {
      return u.n + " " + (u.cost || "?") + "코스트" + (u.star ? " " + u.star + "성" : "");
    }).join(", ");
    var html = '<div class="tq211-board" role="img" aria-label="' + esc(deck.name) +
      ' 배치 4행 7열: ' + esc(label) + '">';
    for (var r = 0; r < 4; r++) {
      html += '<div class="tq211-brow">';
      for (var c = 0; c < 7; c++) {
        var u = cells[r + "-" + c];
        if (!u) { html += '<span class="tq211-bcell" aria-hidden="true"></span>'; continue; }
        html += '<span class="tq211-bcell is-on ' + costClass(u.cost) +
          (deck.carry && u.n === deck.carry ? " is-carry" : "") + '" title="' +
          esc(u.n + " · " + (u.cost || "?") + "코스트" + (u.star ? " · " + u.star + "성" : "")) + '">' +
          '<span class="tq211-bface" data-l="' + esc(String(u.n).charAt(0)) + '">' + champImg(data, u) + "</span>" +
          (u.star ? '<span class="tq211-bstar" aria-hidden="true">' + "★".repeat(Math.min(3, u.star)) + "</span>" : "") +
          '<span class="tq211-bname">' + esc(u.n) + "</span></span>";
      }
      html += "</div>";
    }
    html += "</div>" +
      '<p class="tq211-legend">테두리 = 코스트 ' +
      [1, 2, 3, 4, 5, 7].map(function (n) {
        return '<span class="tq211-lg ' + costClass(n) + '">' + n + "</span>";
      }).join(" ") + " · 굵은 테두리=캐리</p>";
    return html;
  }

  function create(root, opts) {
    opts = opts || {};
    var data = validData(opts.data) ? opts.data : readPageData();
    var fromHash = data && typeof global.location !== "undefined"
      ? decodeOwnedHash(global.location.hash, data.components) : null;
    var state = {
      owned: data ? (opts.owned ? normalizeOwned(opts.owned, data.components)
        : fromHash && ownedTotal(fromHash) > 0 ? fromHash : loadOwned(data.components)) : {},
      showAll: false,
      showAllBuilds: false,
      openBoards: {},
      contract: validItemsContract(opts.contract) ? opts.contract : null,
      contractState: validItemsContract(opts.contract) ? "ready" : "loading"
    };

    root.classList.add("tq211");
    root.setAttribute("data-tierq-211b", "tft-material-decks");

    if (!data) {
      root.innerHTML = '<div class="tq211-empty" role="status">' +
        "<strong>덱 데이터를 불러오지 못했어요.</strong>" +
        "<p>덱·아이템 데이터(#tft-data)가 필요해요. 새로고침해 보세요.</p></div>";
      return { root: root, rank: function () { return []; }, clear: function () {}, getOwned: function () { return {}; } };
    }

    var patch = data.patch && data.patch.currentVersion ? patchLabel(data.patch.currentVersion) : "";
    /* 228-B 문구 다이어트: 긴 기준 문장 → 패치 뱃지 + 칩 */
    var basisChips = (patch ? '<span class="tq228-patch">패치 ' + esc(patch) + "</span>" : "") +
      '<span class="tq228-chip">덱 ' + data.decks.length + "종</span>" +
      '<span class="tq228-chip">완성템 ' + data.items.length + "종</span>" +
      '<span class="tq228-chip">증강 티어 19.1 기준</span>';

    root.innerHTML =
      '<div class="tq211-head">' +
        '<div class="tq211-head-text">' +
          '<h2 class="tq211-title" id="tq211-title">보유 재료로 갈 수 있는 메타 덱</h2>' +
          '<p class="tq211-sub tq228-sub">' + basisChips + "</p>" +
        "</div>" +
        '<span class="tq211-head-btns">' +
          '<button type="button" class="tq211-reset tq228-share" data-tq211-share ' +
            'aria-label="선택 공유 — 3줄 요약 복사">선택 공유</button>' +
          '<button type="button" class="tq211-reset" data-tq211-reset>초기화</button>' +
        "</span>" +
      "</div>" +
      '<div class="tq212-search">' +
        '<label class="tq212-search-label" for="tq212-q">재료·완성템 검색</label>' +
        '<input id="tq212-q" type="search" data-tq212-q autocomplete="off" ' +
          'placeholder="이름 · 별칭 · 초성으로 검색" aria-describedby="tq212-contract-status">' +
        '<p class="tq212-status" id="tq212-contract-status" data-tq212-status role="status"></p>' +
        '<ul class="tq212-hits" data-tq212-hits></ul>' +
      "</div>" +
      '<div class="tq211-comps" role="group" aria-label="보유 재료 선택 — 누르면 1개 선택, 다시 누르면 해제">' +
        data.components.map(function (c) {
          var icon = COMPONENT_ICON[c.k]
            ? '<img src="' + ITEM_ICON_BASE + COMPONENT_ICON[c.k] + '.png" alt="" width="36" height="36" ' +
              'loading="lazy" decoding="async" onerror="this.remove()">'
            : "";
          return '<div class="tq211-comp" data-tq211-comp="' + esc(c.k) + '">' +
            '<button type="button" class="tq211-comp-main" data-tq211-toggle="' + esc(c.k) +
              '" aria-pressed="false" aria-label="' + esc(c.n) + ' 보유 토글">' +
              '<span class="tq211-comp-ico" data-l="' + esc(String(c.n).charAt(0)) + '">' + icon + "</span>" +
              '<span class="tq211-comp-name">' + esc(c.n) + "</span>" +
              (c.stat ? '<span class="tq211-comp-stat">' + esc(c.stat) + "</span>" : "") +
              '<span class="tq211-comp-count" data-tq211-count aria-hidden="true">0</span>' +
            "</button>" +
            '<span class="tq211-step">' +
              '<button type="button" data-tq211-dec="' + esc(c.k) + '" aria-label="' + esc(c.n) + ' 하나 빼기">−</button>' +
              '<button type="button" data-tq211-inc="' + esc(c.k) + '" aria-label="' + esc(c.n) + ' 하나 더하기">+</button>' +
            "</span>" +
          "</div>";
        }).join("") +
      "</div>" +
      '<p class="tq211-summary" data-tq211-summary role="status" aria-live="polite"></p>' +
      '<div class="tq211-results" data-tq211-results></div>' +
      '<details class="tq211-rule"><summary>추천 기준</summary>' +
      "<p>보유 재료를 겹쳐 쓰지 않고 동시에 완성할 수 있는 개수 → 재료 겹침 → 티어 → 평균 등수. " +
      "대체템은 개수에서 빼고 따로 표시해요.</p></details>" +
      '<div class="tq228-toast" data-tq228-toast role="status" aria-live="polite"></div>';

    var summaryEl = root.querySelector("[data-tq211-summary]");
    var searchEl = root.querySelector("[data-tq212-q]");
    var hitsEl = root.querySelector("[data-tq212-hits]");
    var statusEl = root.querySelector("[data-tq212-status]");
    var resultsEl = root.querySelector("[data-tq211-results]");
    var resetBtn = root.querySelector("[data-tq211-reset]");
    var toastEl = root.querySelector("[data-tq228-toast]");
    var toastTimer = null;
    function showToast228(msg) {
      if (!toastEl) return;
      toastEl.textContent = msg;
      toastEl.classList.add("show");
      if (toastTimer) clearTimeout(toastTimer);
      toastTimer = setTimeout(function () { toastEl.classList.remove("show"); }, 2400);
    }

    function syncChips() {
      data.components.forEach(function (c) {
        var box = root.querySelector('[data-tq211-comp="' + c.k + '"]');
        if (!box) return;
        var n = state.owned[c.k] || 0;
        box.classList.toggle("is-on", n > 0);
        var main = box.querySelector("[data-tq211-toggle]");
        main.setAttribute("aria-pressed", n > 0 ? "true" : "false");
        main.setAttribute("aria-label", c.n + (n > 0 ? " " + n + "개 보유 중 — 누르면 해제" : " 보유 토글"));
        box.querySelector("[data-tq211-count]").textContent = String(n);
        box.querySelector("[data-tq211-dec]").disabled = n <= 0;
        box.querySelector("[data-tq211-inc]").disabled = n >= MAX_PER_COMPONENT;
      });
      resetBtn.disabled = ownedTotal(state.owned) === 0;
    }

    function itemListHtml(list, render) {
      return '<ul class="tq211-items">' + list.map(function (x) {
        return "<li>" + render(x) + "</li>";
      }).join("") + "</ul>";
    }

    function cardHtml(row, rank) {
      var d = row.deck;
      var stats = [];
      if (d.stats && d.stats.avg) stats.push("평균 " + d.stats.avg + "등");
      if (d.stats && d.stats.top4) stats.push("순방 " + d.stats.top4);
      var open = rank === 0 || !!state.openBoards[row.id];
      /* 230-B: 가이드 긴 설명은 카드에서 3줄(390은 2줄) 클램프 — 전문은 덱 상세에 그대로 */
      var guide = "";
      if (d.early) guide += '<p class="tq230-guide-p"><b>초반</b> ' + esc(d.early) + "</p>";
      if (d.lv) guide += '<p class="tq230-guide-p"><b>레벨업</b> ' + esc(d.lv) + "</p>";
      if (d.itemOrder) guide += '<p class="tq230-guide-p"><b>아이템 순서</b> ' + esc(d.itemOrder) + "</p>";
      guide += boardHtml(data, d);

      return '<li class="tq211-card' + (rank === 0 ? " is-top" : "") + '">' +
        '<div class="tq211-card-head">' +
          '<span class="tq211-rank" aria-label="' + (rank + 1) + '순위">' + (rank + 1) + "</span>" +
          (row.tier ? '<span class="tq211-tier tq211-tier-' + esc(row.tier.replace("+", "plus").toLowerCase()) + '">' +
            esc(row.tier) + "</span>" : "") +
          '<div class="tq211-card-name"><strong>' + esc(row.name) + "</strong>" +
            '<small class="tq228-meta">' + [d.tempo, d.carry ? "캐리 " + d.carry : ""].concat(stats).filter(Boolean)
              .map(function (m) { return '<span class="tq228-chip">' + esc(m) + "</span>"; }).join("") + "</small></div>" +
        "</div>" +
        '<p class="tq211-evidence">' +
          '<span class="tq211-badge is-strong">지금 완성 ' + row.craftableCount + "/" + row.totalItems + "개</span>" +
          '<span class="tq211-badge">재료 겹침 ' + row.overlap + "/" + row.demandTotal + "개</span>" +
          (row.nextOne.length ? '<span class="tq211-badge">재료 1개 더면 +' + row.nextOne.length + "</span>" : "") +
          (row.contractHits ? '<span class="tq211-badge">선택 재료 덱</span>' : "") +
        "</p>" +
        /* 228-B: 라벨 문단 → 아이콘 칩 한 줄(✓ 완성 / +1재료 / 대체 / 부족) */
        (row.craftable.length
          ? '<div class="tq228-row"><span class="tq228-tag is-good">✓ 완성</span>' +
            itemListHtml(row.craftable, function (x) {
              return "<b>" + esc(x.item) + "</b><span>" + esc(x.unit) + "</span>";
            }) + "</div>"
          : "") +
        (row.nextOne.length
          ? '<div class="tq228-row"><span class="tq228-tag">+1재료</span>' +
            itemListHtml(row.nextOne.slice(0, 3), function (x) {
              return "<b>" + esc(x.item) + "</b><span>" + esc(x.unit) + " · " + esc(x.missingName) + "</span>";
            }) + (row.nextOne.length > 3
              ? '<span class="tq228-chip">외 ' + (row.nextOne.length - 3) + "개</span>" : "") + "</div>"
          : "") +
        (row.altReady.length
          ? '<div class="tq228-row"><span class="tq228-tag">대체</span>' +
            itemListHtml(row.altReady, function (x) {
              return "<b>" + esc(x.item) + "</b><span>" + esc(x.unit) + "</span>";
            }) + "</div>"
          : "") +
        (row.missing.length
          ? '<div class="tq228-row"><span class="tq228-tag is-warn">부족</span>' +
            itemListHtml(row.missing.slice(0, 4), function (m) {
              return "<b>" + esc(m.name) + "</b><span>" + m.n + "개</span>";
            }) + (row.missing.length > 4
              ? '<span class="tq228-chip">외 ' + (row.missing.length - 4) + "종</span>" : "") + "</div>"
          : '<p class="tq211-missing is-done">✓ 재료 전부 모임</p>') +
        '<details class="tq211-guide" data-tq211-guide="' + esc(row.id) + '"' + (open ? " open" : "") + ">" +
          "<summary>전환 가이드 · 배치</summary>" +
          '<div class="tq211-guide-body">' + guide + "</div>" +
        "</details>" +
        '<button type="button" class="tq211-open" data-tq211-open="' + esc(row.id) + '">덱 상세</button>' +
      "</li>";
    }

    function buildChipHtml(b) {
      var ico = b.icon
        ? '<img src="' + esc(b.icon) + '" alt="" width="28" height="28" loading="lazy" decoding="async" onerror="this.remove()">'
        : "";
      return '<li class="tq212-build-chip">' +
        '<span class="tq212-build-ico" data-l="' + esc(String(b.name).charAt(0)) + '">' + ico + "</span>" +
        '<span class="tq212-build-text">' +
          '<span class="tq212-build-name">' + esc(b.name) + "</span>" +
          (b.decks.length ? '<span class="tq212-build-decks">덱 ' + b.decks.length + "종</span>" : "") +
        "</span>" +
        "</li>";
    }

    function renderContractStatus() {
      statusEl.classList.remove("is-ready");
      if (state.contractState === "ready" && state.contract) {
        if (state.contract.patch_version) {
          statusEl.classList.add("is-ready");
          statusEl.innerHTML = '<span class="tq212-patch">패치 ' + esc(state.contract.patch_version) + "</span>";
        } else {
          statusEl.textContent = "";
        }
      } else if (state.contractState === "loading") {
        statusEl.textContent = "불러오는 중…";
      } else {
        statusEl.textContent = "별칭 미연결 · 이름·초성만";
      }
    }
    function compNameOf(key) {
      var c = data.components.filter(function (x) { return x.k === key; })[0];
      return c ? c.n : key;
    }
    function renderSearch() {
      var q = searchEl.value;
      if (!normQuery(q)) { hitsEl.innerHTML = ""; return; }
      var rows = state.contract ? searchContract(state.contract, q) : searchPageData(data, q);
      if (!rows.length) {
        hitsEl.innerHTML = '<li class="tq212-hit-none">결과 없음' +
          (state.contract ? "" : " · 별칭 미연결") + "</li>";
        return;
      }
      hitsEl.innerHTML = rows.map(function (r, idx) {
        var meta = r.kind === "component"
          ? "재료" + (r.builds.length ? " · 완성템 " + r.builds.length + "종" : "") +
            (r.decks.length ? " · 쓰는 덱 " + r.decks.length + "종" : "")
          : "완성템 · " + r.components.map(compNameOf).join(" + ") +
            (r.decks.length ? " · 쓰는 덱 " + r.decks.length + "종" : " · 덱 사용 없음");
        var act = r.kind === "component" ? "재료 1개 추가" : "재료 2개 추가";
        return '<li><button type="button" class="tq212-hit" data-tq212-hit="' + idx + '">' +
          "<b>" + esc(r.name) + "</b><span>" + esc(meta) + "</span><em>" + act + "</em></button></li>";
      }).join("");
      hitsEl._rows = rows;
    }
    function loadContract() {
      if (state.contract || opts.contract === false) {
        if (opts.contract === false) state.contractState = "fallback";
        renderContractStatus(); return;
      }
      var urls = opts.itemsUrl ? [opts.itemsUrl]
        : global.TIERQ_TFT_ITEMS_URL ? [global.TIERQ_TFT_ITEMS_URL] : ITEMS_URL_CANDIDATES;
      if (typeof global.fetch !== "function") {
        state.contractState = "fallback"; renderContractStatus(); return;
      }
      var tryNext = function (i) {
        if (i >= urls.length) {
          state.contractState = "fallback"; renderContractStatus(); renderSearch(); return;
        }
        global.fetch(urls[i], { credentials: "same-origin" }).then(function (r) {
          if (!r.ok) throw new Error("http " + r.status);
          return r.json();
        }).then(function (d) {
          if (!validItemsContract(d)) throw new Error("schema");
          state.contract = d; state.contractState = "ready";
          renderContractStatus(); renderSearch(); renderResults();
        }).catch(function () { tryNext(i + 1); });
      };
      tryNext(0);
    }

    function renderResults() {
      var total = ownedTotal(state.owned);
      if (!total) {
        summaryEl.textContent = "재료를 눌러 보세요 · 2개 이상은 + 로 개수 맞추기";
        resultsEl.innerHTML = '<div class="tq211-empty">' +
          "<strong>선택한 재료 없음</strong>" +
          "<p>예: 곡궁 + 연습용 장갑 → 최후의 속삭임 완성 덱부터</p></div>";
        return;
      }
      var rows = rankDecks(data, state.owned, state.contract);
      if (!rows.length) {
        summaryEl.textContent = "재료 " + total + "개 · 겹치는 덱 없음";
        resultsEl.innerHTML = '<div class="tq211-empty">' +
          "<strong>겹치는 덱 없음</strong>" +
          "<p>재료를 더하거나 초기화해 보세요.</p>" +
          '<button type="button" class="tq211-reset" data-tq211-reset2>초기화</button></div>';
        return;
      }
      var anyCraft = rows.some(function (r) { return r.craftableCount > 0; });
      summaryEl.innerHTML = '<span class="tq211-sum-nums">재료 ' + total + "개 · 겹치는 덱 " + rows.length + "종</span>" +
        '<span class="tq211-sum-top"><b>1순위</b> ' + esc(rows[0].name) +
          (anyCraft ? "<em>완성 " + rows[0].craftableCount + "개</em>" : "") + "</span>";
      var shown = state.showAll ? rows : rows.slice(0, TOP_N);
      var boost = contractDeckBoost(state.contract, state.owned);
      var builds = boost.craftableBuilds.slice().sort(function (x, y) {
        return (y.decks.length - x.decks.length) || String(x.name).localeCompare(String(y.name), "ko");
      });
      var buildsLine = "";
      if (builds.length) {
        var showAllBuilds = !!state.showAllBuilds;
        var shownBuilds = showAllBuilds ? builds : builds.slice(0, BUILD_TOP_N);
        buildsLine = '<section class="tq212-builds" data-tq212-builds aria-label="지금 완성 가능한 아이템">' +
          '<p class="tq212-builds-head"><b>지금 완성 가능</b><span class="tq212-builds-count">' + builds.length + "종</span></p>" +
          '<ul class="tq212-build-chips">' + shownBuilds.map(buildChipHtml).join("") + "</ul>" +
          (builds.length > BUILD_TOP_N
            ? '<button type="button" class="tq212-builds-more" data-tq212-builds-more aria-expanded="' + showAllBuilds + '">' +
              (showAllBuilds ? "접기" : "+" + (builds.length - BUILD_TOP_N) + "개 더") + "</button>"
            : "") +
          "</section>";
      }
      resultsEl.innerHTML =
        (anyCraft ? "" : '<p class="tq211-banner">바로 완성되는 아이템 없음 · 겹침 많은 덱부터 — 카드의 +1재료 칩 확인</p>') +
        buildsLine +
        '<ol class="tq211-list">' + shown.map(cardHtml).join("") + "</ol>" +
        (rows.length > TOP_N
          ? '<button type="button" class="tq211-more" data-tq211-more aria-expanded="' + state.showAll + '">' +
            (state.showAll ? "상위 " + TOP_N + "개만" : "덱 " + rows.length + "종 모두 보기") + "</button>"
          : "");
    }

    function writeHash(force) {
      if (typeof global.location === "undefined" || !global.history || !global.history.replaceState) return;
      var cur = global.location.hash || "";
      if (!force && cur && cur.indexOf(HASH_PREFIX) !== 0) return; /* #tab-/#deck- 해시는 건드리지 않는다 */
      var next = encodeOwnedHash(state.owned, data.components);
      global.history.replaceState(null, "", next || global.location.pathname + global.location.search);
    }
    function update(save) {
      if (save !== false) { saveOwned(state.owned); writeHash(false); }
      syncChips();
      renderResults();
    }

    root.addEventListener("click", function (ev) {
      var t = ev.target.closest ? ev.target.closest("button") : null;
      if (!t || !root.contains(t)) return;
      var toggle = t.getAttribute("data-tq211-toggle");
      var inc = t.getAttribute("data-tq211-inc");
      var dec = t.getAttribute("data-tq211-dec");
      if (toggle) {
        state.owned[toggle] = state.owned[toggle] > 0 ? 0 : 1;
        update();
      } else if (inc) {
        state.owned[inc] = Math.min(MAX_PER_COMPONENT, (state.owned[inc] || 0) + 1);
        update();
      } else if (dec) {
        state.owned[dec] = Math.max(0, (state.owned[dec] || 0) - 1);
        update();
      } else if (t.hasAttribute("data-tq211-reset") || t.hasAttribute("data-tq211-reset2")) {
        Object.keys(state.owned).forEach(function (k) { state.owned[k] = 0; });
        state.showAll = false;
        state.showAllBuilds = false;
        update();
        var first = root.querySelector("[data-tq211-toggle]");
        if (first && t.hasAttribute("data-tq211-reset2")) first.focus();
      } else if (t.hasAttribute("data-tq211-more")) {
        state.showAll = !state.showAll;
        renderResults();
        var more = root.querySelector("[data-tq211-more]");
        if (more) more.focus();
      } else if (t.hasAttribute("data-tq212-builds-more")) {
        state.showAllBuilds = !state.showAllBuilds;
        renderResults();
        var moreBuilds = root.querySelector("[data-tq212-builds-more]");
        if (moreBuilds) moreBuilds.focus();
      } else if (t.hasAttribute("data-tq211-share")) {
        writeHash(true); /* 선택은 주소창 해시에만 남기고 공유문은 고정 URL 규격 */
        var shareRows = ownedTotal(state.owned) ? rankDecks(data, state.owned, state.contract) : [];
        var shareText = buildShareText(data, state.owned, shareRows);
        copyShare228(shareText,
          function () { showToast228("공유 요약을 복사했어요."); },
          function () { showToast228("복사하지 못했어요. " + shareText); });
      } else if (t.getAttribute("data-tq212-hit") != null) {
        var hit = (hitsEl._rows || [])[parseInt(t.getAttribute("data-tq212-hit"), 10)];
        if (hit) {
          var keys = hit.kind === "component" ? [hit.key] : hit.components;
          keys.forEach(function (k) {
            if (state.owned[k] != null) state.owned[k] = Math.min(MAX_PER_COMPONENT, state.owned[k] + 1);
          });
          update();
        }
      } else if (t.getAttribute("data-tq211-open")) {
        var id = t.getAttribute("data-tq211-open");
        if (typeof global.openDeck === "function") global.openDeck(id);
        else if (typeof global.gotoDeckRow === "function") global.gotoDeckRow(id);
        else {
          var panel = document.getElementById("deck-panel-" + id);
          if (panel && panel.scrollIntoView) panel.scrollIntoView({ block: "start" });
        }
      }
    });

    /* 펼친 전환 가이드는 재료가 바뀌어도 유지한다 */
    root.addEventListener("toggle", function (ev) {
      var d = ev.target;
      if (d && d.getAttribute && d.getAttribute("data-tq211-guide")) {
        state.openBoards[d.getAttribute("data-tq211-guide")] = !!d.open;
      }
    }, true);

    /* 다른 탭/기존 b069 도구에서 바뀐 보유 재료 반영 */
    if (global.addEventListener) {
      global.addEventListener("storage", function (ev) {
        if (ev.key !== INV_KEY) return;
        state.owned = loadOwned(data.components);
        update(false);
      });
    }

    if (searchEl) searchEl.addEventListener("input", renderSearch);
    renderContractStatus();
    update(false);
    loadContract();

    return {
      root: root,
      rank: function (owned) { return rankDecks(data, owned || state.owned, state.contract); },
      getContractState: function () { return state.contractState; },
      search: function (q) {
        return state.contract ? searchContract(state.contract, q) : searchPageData(data, q);
      },
      getOwned: function () {
        var copy = {};
        Object.keys(state.owned).forEach(function (k) { copy[k] = state.owned[k]; });
        return copy;
      },
      setOwned: function (owned) {
        state.owned = normalizeOwned(owned, data.components);
        update();
      },
      clear: function () {
        Object.keys(state.owned).forEach(function (k) { state.owned[k] = 0; });
        state.showAll = false;
        state.showAllBuilds = false;
        update();
      }
    };
  }

  var instance = null;
  var api = {
    version: "212-B",
    MOUNT_ID: MOUNT_ID,
    rank: function (data, owned, contract) { return rankDecks(data, owned, contract); },
    validItemsContract: validItemsContract,
    searchContract: searchContract,
    searchPageData: searchPageData,
    contractDeckBoost: contractDeckBoost,
    buildShareText: buildShareText,
    SHARE_URL: SHARE_URL,
    encodeOwnedHash: encodeOwnedHash,
    decodeOwnedHash: decodeOwnedHash,
    choseongOf: choseongOf,
    ITEMS_URL_CANDIDATES: ITEMS_URL_CANDIDATES,
    normalizeOwned: normalizeOwned,
    init: function (target, opts) {
      var root = typeof target === "string"
        ? document.getElementById(target.replace(/^#/, ""))
        : (target || document.getElementById(MOUNT_ID));
      if (!root) return null;
      instance = create(root, opts);
      return instance;
    },
    getInstance: function () { return instance; }
  };

  global.TIERQ211B_TFT = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;

  if (typeof document !== "undefined") {
    var boot = function () { if (document.getElementById(MOUNT_ID)) api.init(); };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
    else boot();
  }
})(typeof window !== "undefined" ? window : globalThis);

/* 246-B: TFT 실시간 메타 하이드레이션 — API → 정적 폴백 → SSR(#tft-data) 3단.
 * 브라우저가 외부 집계 사이트를 직접 호출하지 않는다(서버 API 1회 수집+캐시 계약).
 * 수집 실패·미제공 지표는 가짜로 채우지 않고 스냅샷/지연으로 정직하게 표시한다.
 * 246-D: 같은 decks[]로 덱 행 통계·티어·상단 패치 표시까지 함께 맞추고(중복 숫자 해소),
 *         "오늘 바뀐 메타" 칩에 덱 이름을 붙여 누르면 해당 덱 행으로 이동시킨다. */
(function (global) {
  "use strict";
  var API_URL = "https://tierq-api.vercel.app/api/tft/meta";
  var STATIC_URL = "/assets/data/tft/live-meta.json";
  var TIMEOUT_MS = 4500;
  var COOLDOWN_MS = 30000;
  var VISIBILITY_REFETCH_MS = 5 * 60 * 1000;
  var KST_OFFSET_MS = 9 * 60 * 60 * 1000;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function ageMinutes(data, nowMs) {
    /* 247-B 델타 흡수(246-D): as_of 기준이 우선 — checked_age_min 은 서버 캐시(s-maxage) 응답에서
       캐시 생성 시점 값으로 남아 실제보다 젊게 보인다. as_of 가 없을 때만 checked_age_min 폴백. */
    var t = data && data.as_of ? Date.parse(data.as_of) : NaN;
    if (isFinite(t)) return Math.max(0, Math.round(((nowMs || Date.now()) - t) / 60000));
    if (data && isFinite(data.checked_age_min)) return Math.max(0, Math.round(data.checked_age_min));
    return null;
  }
  function ageLabel(min) {
    if (min == null) return "";
    if (min < 1) return "방금 갱신";
    if (min < 60) return min + "분 전 갱신";
    if (min < 1440) return Math.floor(min / 60) + "시간 전 갱신";
    return Math.floor(min / 1440) + "일 전 갱신";
  }
  function badgeFor(data, nowMs) {
    var age = ageMinutes(data, nowMs);
    if (!data || data.is_stale || (age != null && age >= 1440)) return { text: "지연", cls: "is-stale" };
    if (data.is_live && !data.stale_fallback) return { text: "LIVE", cls: "is-live" };
    return { text: "스냅샷", cls: "" };
  }
  function deltaBadgeText(deck) {
    if (!deck) return "";
    if (deck.is_new) return "NEW";
    var parts = [];
    if (deck.prev_tier && deck.tier && deck.prev_tier !== deck.tier) parts.push(deck.prev_tier + "→" + deck.tier);
    if (isFinite(deck.delta_rank) && deck.delta_rank !== 0) {
      parts.push((deck.delta_rank > 0 ? "▲" : "▼") + Math.abs(deck.delta_rank) + "위");
    }
    if (isFinite(deck.prev_avg) && isFinite(deck.avg) && deck.prev_avg !== deck.avg) {
      parts.push("평균 " + Number(deck.prev_avg).toFixed(2) + "→" + Number(deck.avg).toFixed(2));
    }
    return parts.join(" · ");
  }
  function validLive(data) {
    return !!data && typeof data === "object" && Array.isArray(data.decks) &&
      !!(data.as_of || data.as_of_kst) && !!data.patch;
  }
  /* 247-B 델타 흡수(246-D): 빈 decks[] 응답은 LIVE 로 표시하지 않고 실패로 보아 폴백시킨다 */
  function usableLive(data) {
    return validLive(data) && data.decks.length > 0;
  }

  /* ---------------- 246-D: 표시 문자열 순수 함수 (DOM 없음 — node 검증) ---------------- */
  function kstParts(data) {
    if (!data) return null;
    var m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(String(data.as_of_kst || ""));
    if (m) return { date: m[1] + "-" + m[2] + "-" + m[3], time: m[4] + ":" + m[5] };
    var t = data.as_of ? Date.parse(data.as_of) : NaN;
    if (!isFinite(t)) return null;
    var d = new Date(t + KST_OFFSET_MS);
    function p2(n) { return (n < 10 ? "0" : "") + n; }
    return {
      date: d.getUTCFullYear() + "-" + p2(d.getUTCMonth() + 1) + "-" + p2(d.getUTCDate()),
      time: p2(d.getUTCHours()) + ":" + p2(d.getUTCMinutes())
    };
  }
  function clockKst(data) {
    var p = kstParts(data);
    return p ? p.time + " KST" : "";
  }
  function dateKst(data) {
    var p = kstParts(data);
    return p ? p.date : "";
  }
  /* LIVE 바 문구를 두 구간으로: a = 패치·갱신 나이, b = 시각(압축 13:24 KST)·분석 보드 수.
     390px에서는 두 줄로 쌓여 잘림 없이 전부 보인다. */
  function liveTextParts(data) {
    var patch = data && data.patch ? (String(data.patch) === "19.2" ? "19.2b" : String(data.patch)) : "";
    var age = ageLabel(ageMinutes(data));
    var clock = clockKst(data);
    var boards = (data && isFinite(data.boards) && Number(data.boards) > 0)
      ? "분석 보드 " + Number(data.boards).toLocaleString("ko-KR") + "건" : "";
    var a = [], b = [];
    if (patch) a.push("패치 " + patch);
    if (age) a.push(age);
    if (clock) b.push(clock);
    if (boards) b.push(boards);
    return { a: a.join(" · "), b: b.join(" · ") };
  }
  function pct100(rate, digits) {
    var n = Number(rate);
    if (!isFinite(n)) return "";
    var f = Math.pow(10, digits);
    return (Math.round(n * 100 * f + 1e-9) / f).toFixed(digits) + "%";
  }
  /* 라이브 decks[] → 덱 행 지표 문자열(SSR #tft-data.stats 와 같은 단위·자릿수) */
  function liveStatMap(deck) {
    var out = {};
    if (!deck) return out;
    var avg = parseFloat(deck.avg);
    if (isFinite(avg)) out["평균 등수"] = avg.toFixed(2);
    if (deck.pick_rate != null && isFinite(Number(deck.pick_rate))) out["픽률"] = pct100(deck.pick_rate, 2);
    if (deck.win_rate != null && isFinite(Number(deck.win_rate))) out["1등"] = pct100(deck.win_rate, 2);
    if (deck.top4_rate != null && isFinite(Number(deck.top4_rate))) out["순방"] = pct100(deck.top4_rate, 1);
    return out;
  }
  /* "오늘 바뀐 메타" 칩: 덱 이름을 맨 앞에 — "키아나 ▲3위 · 4.27→4.12" */
  function deltaChipText(delta, deck, name) {
    var d = deck || {};
    var parts = [];
    if (d.is_new) parts.push("NEW");
    if (d.prev_tier && d.tier && d.prev_tier !== d.tier) parts.push(d.prev_tier + "→" + d.tier);
    if (isFinite(d.delta_rank) && Number(d.delta_rank) !== 0) {
      parts.push((d.delta_rank > 0 ? "▲" : "▼") + Math.abs(Number(d.delta_rank)) + "위");
    }
    if (isFinite(d.prev_avg) && isFinite(d.avg) && Number(d.prev_avg) !== Number(d.avg)) {
      parts.push(Number(d.prev_avg).toFixed(2) + "→" + Number(d.avg).toFixed(2));
    }
    if (!parts.length && delta && delta.summary) parts.push(String(delta.summary));
    var label = parts.join(" · ");
    return name ? (label ? name + " " + label : name) : label;
  }
  function shortDeckName(deck, pageDeck) {
    var carry = pageDeck && pageDeck.carry ? String(pageDeck.carry).split(/\s*·\s*/)[0].trim() : "";
    if (carry.length >= 2) return carry;
    var raw = (deck && deck.name_ko) || (pageDeck && pageDeck.name) || carry || "";
    var out = String(raw).replace(/\s*(리롤|패스트\s*8|슬로우\s*롤|표준형)\s*$/, "").trim();
    return out || String(raw);
  }
  /* 248-B: 델타 기준일 정직 표기 — API delta_baseline_date(YYYY-MM-DD)가 있을 때만
     "어제 대비"(as_of KST 기준 전일) 또는 "MM-DD 대비"로 바꾼다. 없거나 형식이
     깨졌으면 빈 문자열을 돌려 기존 "오늘 바뀐 메타" 문구를 그대로 유지한다(가짜 기준일 0). */
  function baselineLabel(data) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String((data && data.delta_baseline_date) || ""));
    if (!m) return "";
    var base = Date.UTC(+m[1], +m[2] - 1, +m[3]);
    var chk = new Date(base);
    if (chk.getUTCFullYear() !== +m[1] || chk.getUTCMonth() !== +m[2] - 1 || chk.getUTCDate() !== +m[3]) return "";
    var today = dateKst(data);
    var tm = /^(\d{4})-(\d{2})-(\d{2})$/.exec(today || "");
    if (tm && Date.UTC(+tm[1], +tm[2] - 1, +tm[3]) - base === 86400000) return "어제 대비";
    return m[2] + "-" + m[3] + " 대비";
  }
  function cooldownLabel(remainingSec, ok) {
    var s = Math.max(0, Math.ceil(Number(remainingSec) || 0));
    return (ok ? "✓ 최신" : "↻ 대기") + " (" + s + "초)";
  }

  var live = { API_URL: API_URL, STATIC_URL: STATIC_URL, TIMEOUT_MS: TIMEOUT_MS,
    COOLDOWN_MS: COOLDOWN_MS, ageMinutes: ageMinutes, ageLabel: ageLabel,
    badgeFor: badgeFor, deltaBadgeText: deltaBadgeText, validLive: validLive,
    usableLive: usableLive,
    clockKst: clockKst, dateKst: dateKst, liveTextParts: liveTextParts,
    liveStatMap: liveStatMap, deltaChipText: deltaChipText,
    shortDeckName: shortDeckName, cooldownLabel: cooldownLabel,
    baselineLabel: baselineLabel };
  global.TIERQ246B_TFT_LIVE = live;
  if (typeof module !== "undefined" && module.exports) module.exports.live246 = live;
  if (typeof document === "undefined" || typeof fetch === "undefined") return;

  var lastFetchAt = 0, lastData = null, cooling = false, coolTimer = null, pageCache = null;

  function pageData() {
    if (pageCache) return pageCache;
    var el = document.getElementById("tft-data");
    if (!el) return null;
    try { pageCache = JSON.parse(el.textContent); } catch (e) { pageCache = null; }
    return pageCache;
  }
  function pageDeck(id) {
    var pd = pageData();
    if (!pd || !Array.isArray(pd.decks) || !id) return null;
    for (var i = 0; i < pd.decks.length; i++) if (pd.decks[i] && pd.decks[i].id === id) return pd.decks[i];
    return null;
  }

  function fetchJson(url) {
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, TIMEOUT_MS) : null;
    return fetch(url, { headers: { Accept: "application/json" }, signal: ctrl ? ctrl.signal : undefined })
      .then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.json(); })
      .then(function (d) { if (timer) clearTimeout(timer); if (!usableLive(d)) throw new Error("schema"); return d; })
      .catch(function (e) { if (timer) clearTimeout(timer); throw e; });
  }

  function applyDeckBadges() {
    if (!lastData) return;
    var byId = {};
    lastData.decks.forEach(function (d) { if (d && d.id) byId[d.id] = d; });
    document.querySelectorAll("#deck-rows .deck[data-id]").forEach(function (row) {
      var deck = byId[row.getAttribute("data-id")];
      var text = deltaBadgeText(deck);
      var old = row.querySelector(".tft-delta-badge");
      if (!text) { if (old) old.remove(); return; }
      if (old && old.textContent === text) return;
      if (old) old.remove();
      var name = row.querySelector(".dk-name strong");
      if (!name) return;
      var badge = document.createElement("span");
      badge.className = "tft-delta-badge" + ((deck.delta_rank < 0) ? " is-down" : "");
      badge.textContent = text;
      name.appendChild(badge);
    });
  }

  /* 246-D: 라이브 decks[]로 덱 행 통계·티어·순위 동기화.
     1순위 — 페이지 인라인 스크립트의 TIERQ_TFT_APPLY_LIVE(payload): D(#tft-data)를 같은 실데이터로
     갱신해 행 지표·티어 뱃지·순번·필터·정렬·상세 모달까지 한 번에 맞춘다.
     2순위 — 훅이 없는 삽입 환경에선 행 DOM의 지표·티어만 직접 갱신한다. */
  function applyDeckStats(data) {
    if (!data || !Array.isArray(data.decks)) return 0;
    var hook = global.TIERQ_TFT_APPLY_LIVE;
    if (typeof hook === "function") {
      var n = 0;
      try { n = hook(data) | 0; } catch (e) { n = 0; }
      if (n > 0) {
        /* 보유 재료 도구는 같은 D(window.TIERQ_TFT_DATA)를 보므로 현재 선택 재료로 다시 그린다 */
        try {
          var api = global.TIERQ211B_TFT;
          var inst = api && api.getInstance ? api.getInstance() : null;
          if (inst && inst.getOwned && inst.setOwned) inst.setOwned(inst.getOwned());
        } catch (e2) { /* 도구 재렌더 실패가 표 동기화를 막지 않는다 */ }
        return n;
      }
    }
    return applyDeckStatsDom(data.decks);
  }

  function applyDeckStatsDom(decks) {
    var byId = {};
    (decks || []).forEach(function (d) { if (d && d.id) byId[d.id] = d; });
    var n = 0;
    var rows = document.querySelectorAll("#deck-rows .deck[data-id]");
    Array.prototype.forEach.call(rows, function (row) {
      var L = byId[row.getAttribute("data-id")];
      if (!L) return;
      if (L.tier) {
        var tierEl = row.querySelector(".tier");
        if (tierEl) { tierEl.textContent = L.tier; tierEl.className = "tier t-" + String(L.tier).toLowerCase(); }
        row.setAttribute("data-tier", L.tier);
      }
      var vals = liveStatMap(L);
      var cells = row.querySelectorAll(".dk-stats .dk-stat");
      Array.prototype.forEach.call(cells, function (cell) {
        var label = cell.querySelector("span"), b = cell.querySelector("b");
        if (!label || !b) return;
        var v = vals[String(label.textContent || "").trim()];
        if (v && b.textContent !== v) { b.textContent = v; n++; }
      });
    });
    return n;
  }

  /* 246-D: 상단 헤더도 같은 실데이터로 — 패치 배지(19.2b·확인일)를 동기화하고
     보드 수는 LIVE 바에만 남겨 중복 문구를 줄인다. */
  function applyHeader(data) {
    if (!data) return;
    var patch = data.patch ? String(data.patch) : "";
    var badge = document.querySelector(".tft-slimhead .tft-patch-badge");
    if (badge && patch) badge.textContent = "패치 " + patch;
    var sum = document.getElementById("tft-sum");
    if (sum) {
      var day = dateKst(data);
      var pd = pageData();
      var bits = [];
      if (pd && Array.isArray(pd.decks)) bits.push("덱 " + pd.decks.length + "종");
      if (pd && Array.isArray(pd.items)) bits.push("아이템 " + pd.items.length + "종");
      if (pd && Array.isArray(pd.augments)) bits.push("증강 " + pd.augments.length + "종");
      var head = day ? day + " 확인" : "실시간 확인";
      sum.textContent = bits.length ? head + " · " + bits.join(" · ") : head;
    }
  }

  function apply(data) {
    lastData = data;
    var badge = document.getElementById("tft-live-badge");
    var text = document.getElementById("tft-live-text");
    var box = document.getElementById("tft-live-deltas");
    var b = badgeFor(data);
    if (badge) { badge.textContent = b.text; badge.className = "tft-live-badge" + (b.cls ? " " + b.cls : ""); }
    if (text) {
      var tp = liveTextParts(data);
      if (tp.a || tp.b) {
        text.innerHTML = '<span class="tft-live-line">' + esc(tp.a) + '</span>' +
          (tp.b ? '<span class="tft-live-line">' + esc(tp.b) + '</span>' : '');
      }
    }
    if (box) {
      var deltas = Array.isArray(data.deltas) ? data.deltas.slice(0, 5) : [];
      var byId = {};
      (Array.isArray(data.decks) ? data.decks : []).forEach(function (d) { if (d && d.id) byId[d.id] = d; });
      var base = baselineLabel(data);
      var html = '<span class="tft-live-deltas-label">' +
        esc(base ? base + " 변동" : "오늘 바뀐 메타") + '</span>';
      if (deltas.length) {
        html += deltas.map(function (d) {
          var deck = d && byId[d.id];
          var down = d && (d.kind === "avg_down" || d.kind === "tier_down");
          var name = shortDeckName(deck || { name_ko: d && d.name_ko }, pageDeck(d && d.id));
          var label = deltaChipText(d, deck, name) || (d && (d.name_ko || d.summary)) || "";
          var full = ((d && d.name_ko) || name) + ((d && d.summary) ? " — " + d.summary : "");
          var attr = d && d.id ? ' data-live-deck="' + esc(d.id) + '"' : '';
          return '<button type="button" class="tft-live-chip' + (down ? " is-down" : "") + '"' + attr +
            ' title="' + esc(full) + '" aria-label="' + esc(label + " — 해당 덱 행으로 이동") + '">' +
            esc(label) + "</button>";
        }).join("");
      } else {
        html += '<span class="tft-live-deltas-empty">' +
          esc((base || "전일 대비") + " 변동 데이터가 아직 없어요") + '</span>';
      }
      box.innerHTML = html;
    }
    applyDeckStats(data);
    applyDeckBadges();
    applyHeader(data);
  }

  function applyFailure() {
    var empty = document.getElementById("tft-live-deltas-empty");
    if (empty) empty.textContent = "실시간 변동은 아직 확인되지 않았어요 · 아래 스냅샷 기준";
  }

  /* 246-D: 수동 갱신 버튼 — 요청 중엔 "↻ 갱신 중…", 완료 뒤 30초 쿨다운은 "✓ 최신 (N초)",
     실패 뒤 쿨다운은 "↻ 대기 (N초)"로 1초씩 내려가 무한 로딩처럼 보이지 않는다. */
  function startCooldown(ok) {
    var btn = document.getElementById("tft-live-refresh");
    cooling = true;
    if (btn) btn.disabled = true;
    var endAt = Date.now() + COOLDOWN_MS;
    function tick() {
      var remain = Math.ceil((endAt - Date.now()) / 1000);
      if (remain <= 0) {
        if (coolTimer) { clearInterval(coolTimer); coolTimer = null; }
        cooling = false;
        if (btn) {
          btn.disabled = false;
          btn.textContent = "↻ 지금 갱신";
          btn.setAttribute("aria-label", "최신 메타 지금 갱신");
        }
        return;
      }
      if (btn) {
        btn.textContent = cooldownLabel(remain, ok);
        btn.setAttribute("aria-label", (ok ? "최신 메타로 갱신됨. " : "갱신하지 못했어요. ") + remain + "초 후 다시 시도");
      }
    }
    tick();
    if (coolTimer) clearInterval(coolTimer);
    coolTimer = setInterval(tick, 1000);
  }

  function refresh(manual) {
    var now = Date.now();
    if (manual && cooling) return Promise.resolve(false);
    lastFetchAt = now;
    var btn = document.getElementById("tft-live-refresh");
    if (manual && btn) {
      cooling = true; btn.disabled = true; btn.textContent = "↻ 갱신 중…";
      btn.setAttribute("aria-label", "최신 메타 갱신 중");
    }
    return fetchJson(manual ? API_URL + "?fresh=1" : API_URL)
      .catch(function () { return fetchJson(STATIC_URL); })
      .then(function (d) { apply(d); if (manual) startCooldown(true); return true; })
      .catch(function () { if (!lastData) applyFailure(); if (manual) startCooldown(false); return false; });
  }

  /* 246-D: 변동 칩 클릭 → 해당 덱 행으로 부드럽게 이동 (필터에 가려져 없으면 필터 해제까지) */
  function focusDeckRow(id) {
    if (!id) return false;
    var safe = String(id).replace(/["\\]/g, "");
    var row = null;
    try { row = document.querySelector('#deck-rows .deck[data-id="' + safe + '"]'); } catch (e) { row = null; }
    if (!row) {
      if (typeof global.gotoDeckRow === "function") { global.gotoDeckRow(id); return true; }
      return false;
    }
    if (row.scrollIntoView) row.scrollIntoView({ behavior: "smooth", block: "center" });
    if (row.classList) {
      row.classList.add("is-flash");
      setTimeout(function () { row.classList.remove("is-flash"); }, 1800);
    }
    return true;
  }

  function boot() {
    if (!document.getElementById("tft-live")) return;
    var btn = document.getElementById("tft-live-refresh");
    if (btn) btn.addEventListener("click", function () { refresh(true); });
    var deltasBox = document.getElementById("tft-live-deltas");
    if (deltasBox) deltasBox.addEventListener("click", function (ev) {
      var t = ev.target && ev.target.closest ? ev.target.closest("[data-live-deck]") : null;
      if (t) focusDeckRow(t.getAttribute("data-live-deck"));
    });
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden && Date.now() - lastFetchAt >= VISIBILITY_REFETCH_MS) refresh(false);
    });
    var rows = document.getElementById("deck-rows");
    if (rows && typeof MutationObserver !== "undefined") {
      var queued = false;
      new MutationObserver(function () {
        if (queued || !lastData) return; queued = true;
        setTimeout(function () { queued = false; applyDeckBadges(); }, 0);
      }).observe(rows, { childList: true });
    }
    refresh(false);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})(typeof window !== "undefined" ? window : globalThis);

/* 257-B: TFT 덱 가이드 — /assets/data/tft/meta.json(257-A 계약) 소비.
 * team_code 는 verified 인 덱만 복사 가능, null/미검증은 가짜 코드를 만들지 않는다.
 * meta 미도착·404 면 live-meta team_code 로 폴백하고, 둘 다 실패하면 버튼을 비활성으로 둔다.
 * difficulty/when_to_play/mid_board 등 null 필드는 병합만 하고 화면에서 숨긴다(인라인 패널 규칙). */
(function (global) {
  "use strict";
  var META_URL = "/assets/data/tft/meta.json";
  var LIVE_URL = "/assets/data/tft/live-meta.json";
  var TIMEOUT_MS = 4500;
  var FIELDS = ["team_code", "team_code_status", "team_code_set", "tier_before",
    "playstyle", "difficulty", "when_to_play", "leveling_steps", "early_board",
    "mid_board", "item_alternatives", "positioning_tip", "recommended_augments"];

  function validTeamCode(deck) {
    return !!(deck && deck.team_code_status === "verified" &&
      typeof deck.team_code === "string" &&
      /^02[0-9a-f]{30}TFTSet19$/.test(deck.team_code));
  }
  function mergeMeta(pageData, meta) {
    if (!pageData || !Array.isArray(pageData.decks) || !meta || !Array.isArray(meta.decks)) return 0;
    var byId = {};
    meta.decks.forEach(function (d) { if (d && d.id) byId[d.id] = d; });
    var n = 0;
    pageData.decks.forEach(function (d) {
      var m = byId[d.id];
      if (!m) return;
      FIELDS.forEach(function (f) { if (f in m) d[f] = m[f]; });
      if (!validTeamCode(d)) d.team_code = null;
      n++;
    });
    return n;
  }
  function markUnavailable(pageData) {
    if (!pageData || !Array.isArray(pageData.decks)) return;
    pageData.decks.forEach(function (d) {
      if (!d.team_code_status) d.team_code_status = "unavailable";
    });
  }
  var api = { META_URL: META_URL, LIVE_URL: LIVE_URL, validTeamCode: validTeamCode,
    mergeMeta: mergeMeta, markUnavailable: markUnavailable };
  global.TIERQ257B_TFT = api;
  if (typeof module !== "undefined" && module.exports) module.exports.t257b = api;
  if (typeof document === "undefined" || typeof fetch === "undefined") return;

  function pageData() {
    if (global.TIERQ_TFT_DATA) return global.TIERQ_TFT_DATA;
    var el = document.getElementById("tft-data");
    if (!el) return null;
    try { return JSON.parse(el.textContent); } catch (e) { return null; }
  }
  function fetchJson(url) {
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, TIMEOUT_MS) : null;
    return fetch(url, { headers: { Accept: "application/json" }, signal: ctrl ? ctrl.signal : undefined })
      .then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.json(); })
      .then(function (d) { if (timer) clearTimeout(timer); return d; })
      .catch(function (e) { if (timer) clearTimeout(timer); throw e; });
  }
  function rerender() {
    if (typeof global.__t257bRerender === "function") global.__t257bRerender();
  }
  var toastTimer = null;
  function toast(text) {
    var el = document.getElementById("t257-toast");
    if (!el) return;
    el.textContent = text;
    el.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.hidden = true; }, 2600);
  }
  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      var ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", "");
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try {
        if (document.execCommand("copy")) resolve(); else reject(new Error("copy"));
      } catch (e) { reject(e); }
      ta.remove();
    });
  }
  function deckById(id) {
    var pd = pageData();
    if (!pd || !Array.isArray(pd.decks)) return null;
    for (var i = 0; i < pd.decks.length; i++) if (pd.decks[i].id === id) return pd.decks[i];
    return null;
  }
  function onCopy(btn) {
    var deck = deckById(btn.getAttribute("data-t257-copy"));
    if (!validTeamCode(deck)) { toast("이 덱은 검증된 팀 코드가 없어요."); return; }
    copyText(deck.team_code).then(function () {
      btn.classList.add("is-copied");
      setTimeout(function () { btn.classList.remove("is-copied"); }, 1600);
      toast(deck.name + " 팀 코드를 복사했어요. 챔피언만 담겨 있어요.");
    }).catch(function () {
      toast("복사에 실패했어요. 코드: " + deck.team_code);
    });
  }
  function onBoardTab(btn) {
    var panel = btn.closest ? btn.closest(".deck-panel") : null;
    if (!panel) return;
    var key = btn.getAttribute("data-t257-board");
    panel.querySelectorAll("[data-t257-board]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b === btn));
    });
    panel.querySelectorAll("[data-t257-pane]").forEach(function (pane) {
      pane.hidden = pane.getAttribute("data-t257-pane") !== key;
    });
  }
  function itemTip(btn) {
    var panel = btn.closest ? btn.closest(".deck-panel") : null;
    var pd = pageData();
    if (!panel || !pd) return;
    var name = btn.getAttribute("data-t257-item");
    var it = null;
    (pd.items || []).forEach(function (x) { if (x.n === name) it = x; });
    if (!it) return;
    var comp = {};
    (pd.components || []).forEach(function (c) { comp[c.k] = c.n; });
    var recipe = [comp[it.a], comp[it.b]].filter(Boolean).join(" + ");
    var tip = panel.querySelector("[data-t257-tip]");
    if (tip) tip.textContent = name + (recipe ? " = " + recipe : "") + (it.e ? " · " + it.e : "");
    panel.querySelectorAll("[data-t257-item]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b === btn));
    });
  }
  function boot() {
    document.addEventListener("click", function (ev) {
      var t = ev.target;
      if (!t || !t.closest) return;
      var copy = t.closest("[data-t257-copy]");
      if (copy && !copy.disabled) { onCopy(copy); return; }
      var tab = t.closest("[data-t257-board]");
      if (tab) { onBoardTab(tab); return; }
      var item = t.closest("[data-t257-item]");
      if (item) itemTip(item);
    });
    document.addEventListener("mouseover", function (ev) {
      var t = ev.target;
      var item = t && t.closest ? t.closest("[data-t257-item]") : null;
      if (item) itemTip(item);
    });
    document.addEventListener("focusin", function (ev) {
      var t = ev.target;
      var item = t && t.closest ? t.closest("[data-t257-item]") : null;
      if (item) itemTip(item);
    });
    fetchJson(META_URL)
      .then(function (meta) {
        if (!mergeMeta(pageData(), meta)) throw new Error("schema");
        rerender();
      })
      .catch(function () {
        return fetchJson(LIVE_URL).then(function (live) {
          if (!mergeMeta(pageData(), live)) throw new Error("schema");
          rerender();
        });
      })
      .catch(function () {
        markUnavailable(pageData());
        rerender();
      });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})(typeof window !== "undefined" ? window : globalThis);
