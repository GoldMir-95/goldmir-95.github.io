/* NEXA — 통합 검색 (의존성 없음)
   빌드가 만든 /assets/data/search-<build>.json 을 처음 입력할 때 한 번만 불러와,
   게임·도구·통계·가이드·캐릭터를 즉시 좁혀 보여줍니다.

   지원하는 입력
     · 한글 / 영문 / 약칭        롤, lol, 증바람, 롤체, 포챔스, 실팰, 슬더스
     · 초성                      ㄹ, ㅇㅅ(원신), ㅁㅈ(명조), ㅍㅋㅁ(포켓몬)
     · 띄어쓰기 무시             실버팰리스 = 실버 팰리스
     · 간단한 오타 보정          포캣몬, 명조우 (한 글자까지)

   순수 필터 함수는 window.__MIRSEARCH__.filter / normalize 로 노출해 테스트합니다. */
(function () {
  "use strict";

  function indexCandidates() {
    var list = [];
    try {
      var meta = document.querySelector('meta[name="search-index"]');
      if (meta && meta.getAttribute("content")) list.push(meta.getAttribute("content"));
    } catch (error) {}
    /* 074-E: GitHub Pages 의 /ko/ · /codes/ 같은 하위 경로에서도 색인을 찾도록
       이 스크립트(search.js) 자신의 실제 주소에서 배포 루트를 되짚어 후보를 만듭니다.
       (예: /assets/js/search.js → /assets/data/search.json, /repo/assets/js/… → /repo/assets/data/… )
       104-A: 빌드가 해시 이름(search-<id>.json)과 함께 고정 이름 search.json 도 쓰므로
       meta 가 없는 페이지나 /ko/ 하위 경로에서도 404 없이 같은 색인을 찾습니다. */
    try {
      var scripts = document.querySelectorAll('script[src*="assets/js/search.js"]');
      for (var i = 0; i < scripts.length; i += 1) {
        var src = String(scripts[i].getAttribute("src") || "").split("?")[0].split("#")[0];
        var at = src.indexOf("assets/js/search.js");
        if (at !== -1) list.push(src.slice(0, at) + "assets/data/search.json");
      }
    } catch (error) {}
    list.push("assets/data/search.json");
    list.push("/assets/data/search.json");
    var out = [];
    for (var j = 0; j < list.length; j += 1) {
      if (list[j] && out.indexOf(list[j]) === -1) out.push(list[j]);
    }
    return out;
  }
  var MAX_RESULTS = 10;
  var MAX_EXPANDED = 24; /* 070-A '더 보기' 상한 */
  var RECENT_KEY = "nexa:recent-search:v1";
  var PINNED_KEY = "nexa:pinned-search:v1"; /* 071-A 고정 검색어 */
  var MAX_RECENT = 6;
  var cache = null;
  var pending = null;

  /* ---------------------------------------------------------------- 문자열 */
  var CHO = ["ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ", "ㅆ", "ㅇ",
             "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];
  var JAMO_ONLY = /^[\u3131-\u314e]+$/;   /* ㄱ~ㅎ (초성) */
  var SQUASH = /[\s\u00a0·,./|(){}'"’\-_·・:;+]+/g;

  function charInitial(ch) {
    var code = ch.charCodeAt(0);
    if (code >= 0xac00 && code <= 0xd7a3) {
      return CHO[Math.floor((code - 0xac00) / 588)];
    }
    return ch;
  }

  function initials(text) {
    var out = "";
    var value = String(text === null || text === undefined ? "" : text);
    for (var i = 0; i < value.length; i += 1) {
      var ch = value.charAt(i);
      if (/\s/.test(ch)) continue;
      out += charInitial(ch);
    }
    return out;
  }

  /* 화면 표시·토큰 비교용 — 구두점을 공백으로 바꾸고 공백을 하나로 줄입니다.
     NFKC 가 호환용 자모(ㄱ~ㅎ, U+3131~)를 조합용(U+1100~)으로 바꾸므로 초성만 되돌립니다. */
  function normalize(value) {
    return String(value === null || value === undefined ? "" : value)
      .toLowerCase()
      .normalize("NFKC")
      .replace(/[\u1100-\u1112]/g, function (ch) {
        return CHO[ch.charCodeAt(0) - 0x1100];
      })
      .replace(SQUASH, " ")
      .trim();
  }

  /* 부분 문자열 비교용 — 공백까지 지운 형태(띄어쓰기 무시). */
  function squish(value) {
    return normalize(value).replace(/ /g, "");
  }

  function levenshtein(a, b, limit) {
    if (a === b) return 0;
    if (Math.abs(a.length - b.length) > limit) return limit + 1;
    var prev = [];
    var cur = [];
    for (var j = 0; j <= b.length; j += 1) prev[j] = j;
    for (var i = 1; i <= a.length; i += 1) {
      cur[0] = i;
      var best = cur[0];
      for (var k = 1; k <= b.length; k += 1) {
        var cost = a.charAt(i - 1) === b.charAt(k - 1) ? 0 : 1;
        cur[k] = Math.min(prev[k] + 1, cur[k - 1] + 1, prev[k - 1] + cost);
        if (cur[k] < best) best = cur[k];
      }
      if (best > limit) return limit + 1;
      prev = cur;
      cur = [];
    }
    return prev[b.length];
  }

  function typoLimit(token) {
    if (token.length <= 2) return 0;
    if (token.length <= 5) return 1;
    return 2;
  }

  /* ---------------------------------------------------------------- 색인 준비 */
  function wordSet(text) {
    var set = {};
    var parts = text.split(" ");
    for (var i = 0; i < parts.length; i += 1) {
      var word = parts[i].replace(/ /g, "");
      if (word) set[word] = true;
    }
    return set;
  }

  function prepare(entry) {
    if (entry.__nx) return entry.__nx;
    var title = normalize(entry.title);
    var keys = normalize(entry.keys);
    var sub = normalize(entry.sub);
    var idx = {
      title: title,
      keys: keys,
      sub: sub,
      titleSquish: title.replace(/ /g, ""),
      keysSquish: (title + " " + keys).replace(/ /g, ""),
      subSquish: sub.replace(/ /g, ""),
      titleWords: wordSet(title),
      keyWords: wordSet(title + " " + keys),
      initials: initials(title),
      keysInitials: initials(title + " " + keys),
      wordInitials: (title + " " + keys).split(" ").filter(Boolean).map(initials),
      words: (title + " " + keys + " " + sub).split(" ").filter(function (w) { return w.length > 1; })
    };
    entry.__nx = idx;
    return idx;
  }

  function kindBoost(kind) {
    if (kind === "game") return 6;
    if (kind === "tool") return 4;
    if (kind === "page") return 3;
    if (kind === "stats") return 3;
    return 1;
  }

  function fuzzyHit(idx, token) {
    var limit = typoLimit(token);
    if (!limit) return 0;
    for (var i = 0; i < idx.words.length; i += 1) {
      var word = idx.words[i];
      if (Math.abs(word.length - token.length) > limit) continue;
      if (levenshtein(word, token, limit) <= limit) return 2;
    }
    return 0;
  }

  /* 순위 등급 — 계획서의 1~5순위를 그대로 값으로 씁니다 (등급 차이가 보너스보다 항상 큽니다).
     10: 검색어 전체가 항목 이름과 정확히 일치
      8: 게임명(앞 단어)이 별칭으로 걸리고 캐릭터·항목명(뒤 단어)이 제목에 걸림
      7: 게임명이 제목에, 뒤 단어가 별칭(키워드)에 걸림 — 게임 홈·하위 페이지
      6: 제목 일치
      4: 약칭(키워드 한 단어가 정확히 일치)
      2: 설명문·키워드 부분 일치, 오타 보정 */
  var TIER = { exact: 10, comboItem: 8, comboGame: 7, title: 6, alias: 4, desc: 2 };

  /* 한 단어가 이 항목의 어디에 걸리는지 — 'title' | 'alias' | 'partial' | 'desc' | ''
     제목 부분 일치(예: '롤' ⊂ '롤토체스…')는 정확 별칭('롤' = LoL)보다 아래 등급입니다(094-B). */
  function tokenPlace(idx, token) {
    var squished = token.replace(/ /g, "");
    if (idx.titleWords[squished] || idx.titleSquish === squished) return "title";
    if (idx.keyWords[token] || idx.keyWords[squished]) return "alias";
    if (idx.titleSquish.indexOf(squished) !== -1) return "partial";
    if (idx.keysSquish.indexOf(squished) !== -1) return "desc";
    if (idx.subSquish.indexOf(squished) !== -1) return "desc";
    return "";
  }

  /* 104-A: 초성은 단어 통째로 일치할 때만(예: 증바람 → ㅈㅂㄹ) 인정합니다. */
  function wordInitialExact(list, qs) {
    for (var i = 0; i < list.length; i += 1) {
      if (list[i] && list[i] === qs) return true;
    }
    return false;
  }

  function scoreEntry(entry, query) {
    var idx = prepare(entry);
    var q = normalize(query);
    var qs = q.replace(/ /g, "");
    if (!qs) return 0;

    /* 초성만 입력한 경우 — ㄹ, ㅇㅅ, ㅍㅋㅁ
       104-A: 제목 초성(정확·접두·포함)을 먼저 보고, 약칭은 단어 통째로의 초성 일치·접두만 인정합니다.
       이전처럼 제목+약칭을 이어 붙인 초성 문자열의 부분 일치를 허용하면 ‘ㅇㅅ’에 ‘포켓몬(ㅊㅍㅇㅅ)’이,
       ‘ㅁㅈ’에 ‘공명자 도감(ㄱㅁㅈ… )’이 섞여 들어와 결과가 지저분해졌습니다. */
    if (JAMO_ONLY.test(qs)) {
      var hit = 0;
      if (idx.initials === qs) hit = 42;
      else if (idx.initials.indexOf(qs) === 0) hit = 34;
      else if (wordInitialExact(idx.wordInitials, qs)) hit = 16;
      return hit ? hit + kindBoost(entry.kind) : 0;
    }

    /* 여러 단어는 AND — 모든 단어가 어딘가에 걸려야 남깁니다. */
    var tokens = q.split(" ").filter(Boolean);
    if (!tokens.length) tokens = [qs];
    var places = [];
    var exactTitle = 0;
    var titleHit = 0;
    var aliasHit = 0;
    var partialHit = 0;
    var fuzzy = false;
    for (var i = 0; i < tokens.length; i += 1) {
      var token = tokens[i];
      var place = tokenPlace(idx, token);
      if (!place) {
        if (!fuzzyHit(idx, token)) return 0;      /* 오타 보정도 실패 → 탈락 */
        place = "desc";
        fuzzy = true;
      }
      places.push(place);
      if (place === "title") {
        titleHit += 1;
        if (idx.titleWords[token.replace(/ /g, "")]) exactTitle += 1;
      } else if (place === "alias") {
        aliasHit += 1;
      } else if (place === "partial") {
        partialHit += 1;
      }
    }

    var laterTitle = false;
    var laterAlias = false;
    for (var j = 1; j < places.length; j += 1) {
      if (places[j] === "title") laterTitle = true;
      if (places[j] === "alias") laterAlias = true;
    }

    var tier;
    if (!fuzzy && qs === idx.titleSquish) tier = TIER.exact;
    else if (!fuzzy && tokens.length > 1 && laterTitle && places[0] === "alias") tier = TIER.comboItem;
    else if (!fuzzy && tokens.length > 1 && places[0] === "title" && laterAlias) tier = TIER.comboGame;
    else if (!fuzzy && titleHit > 0) tier = TIER.title;
    else if (!fuzzy && aliasHit > 0) tier = TIER.alias;
    else if (!fuzzy && partialHit > 0) tier = 3;
    else tier = TIER.desc;

    /* 같은 등급 안에서는 제목이 짧고 정확할수록 위로 — '캡틴'이 '무한대 · 캐릭터 DB'보다 먼저. */
    var bonus = exactTitle * 500 + kindBoost(entry.kind) * 10 - Math.min(idx.titleSquish.length, 60);
    return tier * 10000 + bonus;
  }

  /* 066-A 개인화 랭킹 — Steam 라이브러리처럼 내 게임/최근 방문을 같은 등급 안에서
     끌어올립니다(등급 간격 10000보다 작은 보너스라 정확 일치를 뒤집지 않음). */
  function slugSet(list) {
    var set = {};
    (Array.isArray(list) ? list : []).forEach(function (item) {
      var slug = typeof item === "string" ? item : (item && item.slug);
      if (slug) set[slug] = true;
    });
    return set;
  }
  function personalBoost(entry, personal) {
    if (!personal || !entry || !entry.slug) return 0;
    if (personal.fav && personal.fav[entry.slug]) return 900;
    if (personal.visited && personal.visited[entry.slug]) return 400;
    return 0;
  }

  function filter(entries, query, lang, personal, limit) {
    var maxResults = Math.max(1, Math.min(Number(limit) || MAX_RESULTS, MAX_EXPANDED));
    var q = normalize(query);
    if (!q) return [];
    var hits = [];
    for (var i = 0; i < entries.length; i += 1) {
      var entry = entries[i];
      if (lang && entry.lang && entry.lang !== lang) continue;
      var score = scoreEntry(entry, q);
      if (score > 0) hits.push({ entry: entry, score: score + personalBoost(entry, personal), order: i });
    }
    hits.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      return a.order - b.order;
    });
    /* '원신 계산기'처럼 두 단어가 한 항목에 같이 없으면, 앞 단어(게임 이름)만으로 다시 찾습니다. */
    if (!hits.length) {
      var tokens = q.split(" ").filter(Boolean);
      if (tokens.length > 1) return filter(entries, tokens[0], lang, personal, maxResults);
    }
    var top = hits.slice(0, maxResults).map(function (hit) {
      var boost = personalBoost(hit.entry, personal);
      if (!boost) return hit.entry;
      var copy = {};
      for (var key in hit.entry) {
        if (Object.prototype.hasOwnProperty.call(hit.entry, key)) copy[key] = hit.entry[key];
      }
      delete copy.__nx;
      if (boost >= 900) copy.mine = true; else copy.visitedMark = true;
      return copy;
    });
    return withRelated(top, hits, entries, lang);
  }

  /* 게임이 걸리면 같은 장르의 다른 게임을 '관련 게임'으로 두 개까지 덧붙입니다. */
  function withRelated(top, hits, entries, lang) {
    if (!top.length) return top;
    var genre = "";
    for (var i = 0; i < top.length; i += 1) {
      if (top[i].kind === "game" && top[i].genre) { genre = top[i].genre; break; }
    }
    if (!genre) return top;
    var have = {};
    top.forEach(function (entry) { have[entry.url] = true; });
    var added = 0;
    for (var j = 0; j < entries.length && added < 2; j += 1) {
      var entry = entries[j];
      if (entry.kind !== "game" || entry.genre !== genre) continue;
      if (have[entry.url]) continue;
      if (lang && entry.lang && entry.lang !== lang) continue;
      var copy = {};
      for (var key in entry) if (Object.prototype.hasOwnProperty.call(entry, key)) copy[key] = entry[key];
      delete copy.__nx;
      copy.related = true;
      copy.badge = entry.related_badge || copy.badge;
      top.push(copy);
      have[entry.url] = true;
      added += 1;
    }
    return top;
  }

  /* 무결과 대안: 제목/별칭 단어와 편집거리·접두사가 가까운 항목 최대 3개 */
  function suggest(entries, query, lang) {
    var q = squish(query);
    if (!q) return [];
    var scored = [];
    entries.forEach(function (entry, order) {
      if (lang && entry.lang && entry.lang !== lang) return;
      var idx = prepare(entry);
      var best = 99;
      idx.words.concat([idx.titleSquish]).forEach(function (word) {
        var w = word.replace(/ /g, "");
        if (!w) return;
        var d = levenshtein(w, q, 4);
        if (w.indexOf(q) === 0 || q.indexOf(w) === 0) d = Math.min(d, 1);
        if (d < best) best = d;
      });
      if (best <= 3) scored.push({ entry: entry, d: best, order: order });
    });
    scored.sort(function (a, b) { return a.d - b.d || a.order - b.order; });
    return scored.slice(0, 3).map(function (x) { return x.entry; });
  }

  /* 209-B 검색 0건 폴백 칩 — 한국어 큐레이션 추천어를 인기 검색어 앞에 두되,
     색인에 실제로 걸리는(재검색 시 1건 이상) 것만 보여 줍니다. 추천 칩을 눌렀는데
     또 0건이 되는 폴백은 폴백이 아니기 때문입니다. 현재 검색어와 중복은 제외하고
     최대 5개. entries 가 없으면(색인 미로드) 검증 없이 후보를 그대로 돌려줍니다. */
  var EMPTY_FALLBACK_KO = ["비번", "루시안", "ㅅㄱㅌ", "실버", "아크"];
  function emptyFallbackTerms(popular, query, lang, entries) {
    var base = popular ? popular.slice(0, 5) : [];
    var candidates = (lang === "ko" ? EMPTY_FALLBACK_KO : []).concat(base);
    var q = normalize(query);
    var seen = {};
    var out = [];
    candidates.forEach(function (term) {
      var t = String(term || "").trim();
      if (!t || seen[t] || normalize(t) === q) return;
      seen[t] = true;
      if (entries && !filter(entries, t, lang).length) return;
      out.push(t);
    });
    return out.slice(0, 5);
  }

  /* 225-B 검색 0건 대안 칩 — 추천어 재검색과 별개로, 5대 주력 게임 인기 도구로
     원클릭 이동하는 링크 칩을 0건 패널에 즉시 노출합니다. 링크(<a>)라 검색 제출이
     아니므로 data-search-chip 을 붙이지 않고 search 이벤트도 발사하지 않습니다.
     입력 중(input) 이벤트 불변식은 그대로입니다. 터치 타깃은 인라인 44px 로 보장합니다
     (CSS .quick-chip--lg 44px 와 이중). */
  var EMPTY_ALT_TOOLS = [
    { href: "/tft/", ko: "롤토체스 덱 티어", en: "TFT deck tiers", zh: "TFT 陣容梯隊" },
    { href: "/lol/aram-augment-tier/", ko: "롤 증바람 증강 티어", en: "LoL ARAM augment tiers", zh: "英雄聯盟 ARAM 增幅梯隊" },
    { href: "/arc-raiders/", ko: "ARC 레이더스 도구", en: "ARC Raiders tools", zh: "ARC Raiders 工具" },
    { href: "/maplestory/", ko: "메이플스토리 도구", en: "MapleStory tools", zh: "MapleStory 工具" },
    { href: "/wuwa/", ko: "명조 도구", en: "Wuthering Waves tools", zh: "鳴潮工具" }
  ];
  var EMPTY_ALT_COPY = {
    ko: { label: "인기 도구 바로가기",
          tip: "초성(예: ㅁㅈ)이나 이름 일부만 입력해도 찾을 수 있어요." },
    en: { label: "Popular tools",
          tip: "Try initials (e.g. ㅁㅈ) or just part of a name." },
    zh: { label: "熱門工具",
          tip: "也可以只輸入首字母（例如 ㅁㅈ）或名稱的一部分來搜尋。" }
  };
  function emptyAltHtml(lang) {
    var key = lang === "ko" ? "ko" : (String(lang || "").indexOf("zh") === 0 ? "zh" : "en");
    var copy = EMPTY_ALT_COPY[key];
    return '<div class="quick-empty-tools quick-empty-alt" data-component="SearchEmptyAltTools">' +
      '<p class="quick-empty-alt-tip">' + escapeHtml(copy.tip) + "</p>" +
      '<span class="quick-empty-tools-label">' + escapeHtml(copy.label) + "</span>" +
      EMPTY_ALT_TOOLS.map(function (tool, i) {
        return '<a class="quick-chip quick-chip--lg" data-empty-alt="' + (i + 1) +
          '" href="' + escapeHtml(tool.href) + '"' +
          ' style="min-height:44px;min-width:44px;display:inline-flex;align-items:center;box-sizing:border-box">' +
          escapeHtml(tool[key]) + "</a>";
      }).join(" ") + "</div>";
  }

  function defaults(entries, lang) {
    return entries.filter(function (entry) {
      return !lang || !entry.lang || entry.lang === lang;
    }).filter(function (entry) {
      return entry.kind === "game";
    }).slice(0, 5);
  }

  /* 045-A: 검색어를 치기 전 패널 — Steam 검색 패널의 '최근 본 항목'처럼, 즐겨찾기
     (nexa:favs:v1)와 최근 방문(nexa:visited:v1)을 기본 추천보다 앞에 둡니다.
     순수 함수로 분리해 테스트합니다. favs/visited 는 저장된 배열 그대로 받습니다. */
  var MAX_PERSONAL = 5;
  var MAX_EMPTY_PANEL = 8;
  function personalEntries(favs, visited, fallback, labelMy, labelVisited) {
    var seen = {};
    var out = [];
    function push(title, url, badge, color, img, slug) {
      var name = String(title || "").trim();
      var href = String(url || "").trim();
      if (!name || !href || seen[href] || (slug && seen["slug:" + slug])) return;
      seen[href] = true;
      if (slug) seen["slug:" + slug] = true;
      out.push({
        kind: "game", cat: "personal", title: name, url: href,
        sub: badge || "", badge: badge || "",
        color: color || "", img: img || ""
      });
    }
    (Array.isArray(favs) ? favs : []).forEach(function (item) {
      if (item) push(item.name, item.url, labelMy, item.color, item.img, item.slug);
    });
    (Array.isArray(visited) ? visited : []).forEach(function (item) {
      if (item) push(item.title, item.url, labelVisited, item.color, "", item.slug);
    });
    out = out.slice(0, MAX_PERSONAL);
    (Array.isArray(fallback) ? fallback : []).forEach(function (entry) {
      if (out.length >= MAX_EMPTY_PANEL || !entry || seen[entry.url]) return;
      seen[entry.url] = true;
      out.push(entry);
    });
    return out;
  }

  function readStoredList(key) {
    try {
      var raw = window.localStorage.getItem(key);
      var list = raw ? JSON.parse(raw) : [];
      return Array.isArray(list) ? list : [];
    } catch (error) {
      return [];
    }
  }

  /* 065-A 카테고리 필터 — 결과 배지(cat) 기준으로 좁힙니다. 순수 함수로 테스트합니다. */
  /* 219-B: 통합검색 arc 타입(game:"arc-raiders" · type:"arc") 프런트 호환 —
     배지·필터가 undefined/빈칸이 되지 않게 cat "arc"로 정규화한다.
     235-B: 232-A에서 신설된 maple 타입(game:"maplestory" · type:"maple")도
     같은 패턴으로 정규화한다(안 하면 cat "game"으로 떨어지고 배지가 빈다). */
  function isArcEntry(entry) {
    return !!entry && (entry.type === "arc" || entry.game === "arc-raiders" || entry.cat === "arc");
  }
  function isMapleEntry(entry) {
    return !!entry && (entry.type === "maple" || entry.game === "maplestory" || entry.cat === "maple");
  }
  function entryCat(entry) {
    if (!entry) return "game";
    if (entry.related) return "related";
    if (isArcEntry(entry)) return "arc";
    if (isMapleEntry(entry)) return "maple";
    return entry.cat || entry.kind || "game";
  }
  function catCounts(entries) {
    var counts = {};
    (entries || []).forEach(function (entry) {
      var cat = entryCat(entry);
      counts[cat] = (counts[cat] || 0) + 1;
    });
    return counts;
  }
  function filterByCat(entries, cat) {
    if (!cat || cat === "all") return (entries || []).slice();
    return (entries || []).filter(function (entry) { return entryCat(entry) === cat; });
  }

  /* 066-A 빠른 이동 액션 — data-actions("이름~설명~주소~키워드|…")를 결과 항목으로.
     빈 검색에서는 전부, 의도 검색어(쿠폰·일정·숙제…)에서는 맞는 것만 맨 위에. */
  function parseActions(raw, badge) {
    return String(raw || "").split("|").filter(Boolean).map(function (row) {
      var parts = row.split("~");
      return {
        kind: "action", cat: "action", title: parts[0] || "", sub: parts[1] || "",
        url: parts[2] || "", keys: parts[3] || "", badge: badge || "",
        img: "", color: "#ff2e63"
      };
    }).filter(function (a) { return a.title && a.url; });
  }
  function matchActions(actions, query) {
    var q = squish(query);
    if (!q) return (actions || []).slice();
    return (actions || []).filter(function (action) {
      var hay = squish(action.title + " " + action.keys);
      if (hay.indexOf(q) !== -1) return true;
      var tokens = normalize(query).split(" ").filter(Boolean);
      return tokens.length > 1 && tokens.every(function (t) {
        return hay.indexOf(t.replace(/ /g, "")) !== -1;
      });
    }).slice(0, 2);
  }

  /* 070-A Tab 자동완성 — 활성/첫 결과가 검색어로 시작할 때만 제목 전체로 채웁니다. */
  function completionFor(entry, query) {
    if (!entry || !entry.title) return "";
    var q = normalize(query);
    var title = String(entry.title).trim();
    if (!q || normalize(title).indexOf(q) !== 0) return "";
    return normalize(title) === q ? "" : title;
  }

  /* 071-A 검색어 고정(Discord 고정 메시지식) — 고정어는 최근 목록 맨 앞에 남고,
     전체 지우기·개수 제한에서도 밀려나지 않습니다. 순수 함수로 테스트합니다. */
  function togglePinnedList(pinned, term) {
    var list = (Array.isArray(pinned) ? pinned : []).filter(function (x) { return x !== term; });
    if ((Array.isArray(pinned) ? pinned : []).indexOf(term) === -1 && term) list.unshift(term);
    return list.slice(0, MAX_RECENT);
  }
  function mergeRecent(recent, pinned) {
    var seen = {}, out = [];
    (pinned || []).concat(recent || []).forEach(function (term) {
      if (term && !seen[term]) { seen[term] = true; out.push(term); }
    });
    return out;
  }
  /* 개수 제한 적용 — 고정어는 항상 남기고 나머지만 최근순으로 채웁니다. */
  function capRecent(recent, pinned) {
    var keep = mergeRecent(recent, pinned);
    var pinnedSet = {};
    (pinned || []).forEach(function (t) { pinnedSet[t] = true; });
    var rest = keep.filter(function (t) { return !pinnedSet[t]; });
    return mergeRecent(rest.slice(0, Math.max(0, MAX_RECENT - (pinned || []).length)), pinned);
  }

  /* 073-A 오타 교정 안내(Google "Showing results for"식) — 결과가 오타 보정으로만
     걸렸을 때(제목/별칭/설명 어디에도 검색어가 그대로 없음) 가장 가까운 제목 단어를
     돌려줍니다. 초성·약칭·정확 일치는 교정이 아니므로 빈 문자열. */
  function correctionFor(results, query) {
    var q = normalize(query);
    var tokens = q.split(" ").filter(Boolean);
    if (tokens.length !== 1 || q.length < 3 || JAMO_ONLY.test(q)) return "";
    var list = (results || []).filter(function (e) { return e && !e.related; });
    if (!list.length) return "";
    for (var i = 0; i < list.length; i += 1) {
      if (tokenPlace(prepare(list[i]), q)) return "";
    }
    var limit = typoLimit(q);
    if (!limit) return "";
    var best = "", bestD = limit + 1;
    list.forEach(function (entry) {
      String(entry.title || "").split(/\s+/).forEach(function (word) {
        var w = normalize(word);
        if (!w || w === q) return;
        var d = levenshtein(w, q, limit);
        if (d <= limit && d < bestD) { bestD = d; best = word; }
      });
    });
    return best;
  }

  /* 073-A 검색 결과에서 바로 ★(Steam 위시리스트식) — hub.js 와 같은 저장 형식/상한. */
  var MAX_FAVS = 12;
  function toggleFavList(list, entry) {
    var rows = (Array.isArray(list) ? list : []).filter(function (x) { return x && x.slug; });
    if (!entry || !entry.slug) return rows;
    if (rows.some(function (x) { return x.slug === entry.slug; })) {
      return rows.filter(function (x) { return x.slug !== entry.slug; });
    }
    rows.push({ slug: entry.slug, name: entry.title || "", url: entry.url || "",
                color: entry.color || "", img: entry.img || "" });
    return rows.slice(-MAX_FAVS);
  }
  function favHtml(entry, labelFav, labelFavOn, isOn) {
    if (!entry || entry.kind !== "game" || !entry.slug) return "";
    var label = (entry.title || "") + " — " + (isOn ? (labelFavOn || labelFav || "") : (labelFav || ""));
    return '<button type="button" class="quick-result-fav' + (isOn ? " is-on" : "") +
      '" data-search-fav="' + escapeHtml(entry.slug) + '"' +
      ' aria-pressed="' + (isOn ? "true" : "false") + '"' +
      ' aria-label="' + escapeHtml(label) + '" title="' + escapeHtml(label) + '">' +
      '<svg width="15" height="15" viewBox="0 0 24 24" fill="' + (isOn ? "currentColor" : "none") +
      '" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg></button>';
  }

  window.__MIRSEARCH__ = {
    filter: filter, normalize: normalize, squish: squish, initials: initials,
    defaults: defaults, score: scoreEntry, suggest: suggest,
    personalEntries: personalEntries, slugSet: slugSet,
    parseActions: parseActions, matchActions: matchActions,
    entryCat: entryCat, isArcEntry: isArcEntry, isMapleEntry: isMapleEntry, catCounts: catCounts, filterByCat: filterByCat,
    highlight: highlight, completionFor: completionFor, resultHtml: resultHtml,
    togglePinnedList: togglePinnedList, mergeRecent: mergeRecent, capRecent: capRecent,
    correctionFor: correctionFor, toggleFavList: toggleFavList, favHtml: favHtml,
    emptyFallbackTerms: emptyFallbackTerms, EMPTY_FALLBACK_KO: EMPTY_FALLBACK_KO,
    emptyAltHtml: emptyAltHtml, EMPTY_ALT_TOOLS: EMPTY_ALT_TOOLS,
    viewState: viewState, panelVisibility: panelVisibility,
    indexCandidates: indexCandidates, load: load,
    MAX_RESULTS: MAX_RESULTS, MAX_EXPANDED: MAX_EXPANDED
  };

  /* 074-E 검색 패널 상태 — 로딩(loading)과 무결과(empty)는 같은 순간에 켜지지 않습니다. */
  function viewState(flags) {
    var loading = !!(flags && flags.loading);
    var query = !!(flags && flags.query);
    var count = Number((flags && flags.count) || 0);
    var error = !!(flags && flags.error);
    if (error) return "error";
    if (loading) return "loading";
    if (query && !count) return "empty";
    if (query) return "results";
    return "suggest";
  }

  function panelVisibility(state) {
    return {
      status: state === "loading" || state === "error",
      empty: state === "empty",
      list: state === "results" || state === "suggest"
    };
  }

  /* ---------------------------------------------------------------- 색인 로드 */
  function load() {
    if (cache) return Promise.resolve(cache);
    if (pending) return pending;
    var urls = indexCandidates();
    function attempt(i) {
      if (i >= urls.length) return Promise.reject(new Error("search index unavailable"));
      return fetch(urls[i], { credentials: "same-origin" })
        .then(function (response) {
          if (!response.ok) throw new Error("HTTP " + response.status);
          return response.json();
        })
        .then(function (payload) {
          cache = payload.entries || [];
          return cache;
        })
        .catch(function () { return attempt(i + 1); });
    }
    pending = attempt(0).then(function (entries) {
      pending = null;
      return entries;
    }, function (error) {
      pending = null;
      throw error;
    });
    return pending;
  }

  /* ---------------------------------------------------------------- 최근 검색어 */
  function readRecent() {
    try {
      var raw = window.localStorage.getItem(RECENT_KEY);
      var list = raw ? JSON.parse(raw) : [];
      return Array.isArray(list) ? list.filter(function (x) { return typeof x === "string"; }) : [];
    } catch (error) {
      return [];
    }
  }

  function readPinned() {
    try {
      var raw = window.localStorage.getItem(PINNED_KEY);
      var list = raw ? JSON.parse(raw) : [];
      return Array.isArray(list) ? list.filter(function (x) { return typeof x === "string"; }) : [];
    } catch (error) { return []; }
  }
  function writeList(key, list) {
    try {
      if (list.length) window.localStorage.setItem(key, JSON.stringify(list));
      else window.localStorage.removeItem(key);
    } catch (error) {}
  }
  function togglePinned(term) {
    writeList(PINNED_KEY, togglePinnedList(readPinned(), term));
  }

  function saveRecent(term) {
    var value = String(term || "").trim();
    if (value.length < 1) return;
    var list = readRecent().filter(function (x) { return x !== value; });
    list.unshift(value);
    writeList(RECENT_KEY, capRecent(list, readPinned()));
  }

  /* 210-B: 칩 클릭 = 검색 제출 1회를 chrome.js 공개 훅으로 보냅니다.
     chrome.js 자체 칩 핸들러와 겹쳐도 1500ms 중복 창이 1건으로 접고,
     입력 중(input) 경로는 이 함수를 부르지 않습니다. */
  function submitSearchEvent(term) {
    try {
      var analytics = window.NEXA_ANALYTICS;
      if (analytics && typeof analytics.submitSearch === "function") {
        analytics.submitSearch(term);
      }
    } catch (error) {}
  }

  function removeRecent(term) {
    writeList(RECENT_KEY, readRecent().filter(function (x) { return x !== term; }));
    if (readPinned().indexOf(term) !== -1) togglePinned(term); /* × 는 고정도 함께 해제 */
  }

  function clearRecent() {
    writeList(RECENT_KEY, readPinned()); /* 고정어는 전체 지우기에도 남습니다 */
  }

  /* ---------------------------------------------------------------- 그리기 */
  function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  /* 069-A: 일치 구간 전부 강조 — 원문 구간을 모아 겹침을 합친 뒤 이스케이프해
     <mark> 안쪽을 다시 매칭하거나 태그를 깨는 일이 없습니다.
     072-A: 초성(ㅇㅅ→원신)·붙여쓰기(실버팰리스→실버 팰리스) 매칭도 왜 걸렸는지
     보이게 원문 구간으로 되돌려 강조합니다. */
  function mappedRange(raw, query) {
    var q = squish(query);
    if (!q) return null;
    var jamo = JAMO_ONLY.test(q);
    var hay = "";
    var map = [];
    for (var i = 0; i < raw.length; i += 1) {
      var ch = raw.charAt(i);
      if (/\s/.test(ch)) continue;
      var folded = jamo ? charInitial(ch) : normalize(ch);
      if (!folded || folded === " ") continue;
      hay += folded;
      for (var k = 0; k < folded.length; k += 1) map.push(i);
    }
    var at = hay.indexOf(q);
    if (at === -1) return null;
    return [map[at], map[at + q.length - 1] + 1];
  }
  function highlight(text, query) {
    var raw = String(text === null || text === undefined ? "" : text);
    var words = normalize(query).split(" ").filter(Boolean);
    if (!raw || !words.length) return escapeHtml(raw);
    var lower = raw.toLowerCase();
    var ranges = [];
    words.forEach(function (word) {
      var at = lower.indexOf(word);
      while (at !== -1) {
        ranges.push([at, at + word.length]);
        at = lower.indexOf(word, at + Math.max(1, word.length));
      }
    });
    if (!ranges.length) {
      var mapped = mappedRange(raw, query);
      if (mapped) ranges.push(mapped);
    }
    if (!ranges.length) return escapeHtml(raw);
    ranges.sort(function (a, b) { return a[0] - b[0] || b[1] - a[1]; });
    var out = "";
    var pos = 0;
    ranges.forEach(function (range) {
      if (range[1] <= pos) return;
      var start = Math.max(range[0], pos);
      out += escapeHtml(raw.slice(pos, start)) +
        "<mark>" + escapeHtml(raw.slice(start, range[1])) + "</mark>";
      pos = range[1];
    });
    return out + escapeHtml(raw.slice(pos));
  }

  function thumbHtml(entry) {
    var color = entry.color || "#8b93a7";
    if (entry.kind === "action") {
      return '<span class="quick-result-thumb is-action" style="--thumb-color:' + escapeHtml(color) +
        '" aria-hidden="true"><b>↗</b></span>';
    }
    if (entry.img) {
      var title = entry.title || "?";
      var match = String(entry.img).match(/([A-Za-z0-9-]+)\.webp/i);
      var slot = match ? match[1] : "";
      return '<span class="quick-result-thumb" data-cover-slot="' + escapeHtml(slot) + '" data-cover-name="' + escapeHtml(title) + '" style="--thumb-color:' + escapeHtml(color) + ';--cover-accent:' + escapeHtml(color) + '">' +
        '<span class="cover-fallback" aria-hidden="true"><span class="cover-fallback-mark">' + escapeHtml(title.trim().charAt(0)) + '</span></span>' +
        '<img src="' + escapeHtml(entry.img) + '" alt="" width="720" height="405" loading="lazy" decoding="async" onerror="this.style.display=&quot;none&quot;;window.NXS&amp;&amp;NXS.coverFail(this)"></span>';
    }
    return '<span class="quick-result-thumb is-mark" style="--thumb-color:' + escapeHtml(color) + '">' +
      '<b>' + escapeHtml((entry.title || "?").trim().charAt(0)) + "</b></span>";
  }

  /* 263-B: arc/maple 배지 폴백 언어 분기 (en/zh는 EMPTY_ALT_TOOLS 표기와 동일, 그 외 ko 기존값) */
  function catBadgeLabel(cat, lang) {
    var key = String(lang || "").indexOf("zh") === 0 ? "zh"
      : String(lang || "").indexOf("en") === 0 ? "en" : "ko";
    if (cat === "arc") return key === "ko" ? "ARC 레이더스" : "ARC Raiders";
    if (cat === "maple") return key === "ko" ? "메이플스토리" : "MapleStory";
    return "";
  }

  function resultHtml(entry, query, labelMine, labelUpdated, index, lang) {
    /* 072-A Alt+1~9 바로 열기(066-A)를 결과 행에 그대로 보여 줍니다(데스크톱만 CSS). */
    var keyHint = query && typeof index === "number" && index >= 0 && index < 9
      ? '<kbd class="quick-result-key" aria-hidden="true">Alt+' + (index + 1) + "</kbd>"
      : "";
    var cat = entryCat(entry);
    var badge = entry.badge || catBadgeLabel(cat, lang || entry.lang);
    var href = entry.url || entry.href || "";
    var sub = entry.sub || "";
    if (entry.kind === "game" && entry.state) sub = sub ? sub + " · " + entry.state : entry.state;
    var mine = entry.mine && labelMine
      ? '<span class="quick-result-mine">★ ' + escapeHtml(labelMine) + "</span>" : "";
    /* 069-A 신선도 칩 — 실제 갱신일(YYYY-MM-DD)이 있을 때만 MM-DD 로 짧게. */
    var updated = /^\d{4}-\d{2}-\d{2}$/.test(entry.updated || "") && labelUpdated
      ? '<span class="quick-result-updated" title="' +
        escapeHtml(labelUpdated.replace("{date}", entry.updated)) + '">' +
        escapeHtml(labelUpdated.replace("{date}", entry.updated.slice(5))) + "</span>"
      : "";
    return '<a class="quick-result quick-result--card' + (entry.kind === "action" ? " is-action" : "") +
      '" data-kind="' + escapeHtml(entry.kind || cat) + '"' +
      (entry.mine ? ' data-mine="1"' : "") +
      ' href="' + escapeHtml(href) + '">' +
      thumbHtml(entry) +
      '<span class="quick-result-main">' +
        '<span class="quick-result-title">' + highlight(entry.title, query) + "</span>" +
        '<span class="quick-result-sub">' + highlight(sub, query) + "</span>" +
      "</span>" +
      '<span class="quick-result-side">' + mine + updated + keyHint +
        '<span class="quick-result-badge" data-cat="' + escapeHtml(cat) + '">' +
          escapeHtml(badge) + "</span>" +
        '<span class="quick-result-arrow" aria-hidden="true">›</span>' +
      "</span></a>";
  }

  function chipHtml(label, extra, rank) {
    var rankHtml = rank ? '<b class="quick-chip-rank" aria-hidden="true">' + rank + "</b>" : "";
    return '<button type="button" class="quick-chip"' + (extra || "") + ">" + rankHtml + escapeHtml(label) + "</button>";
  }

  function buildBox(root) {
    var input = root.querySelector("[data-search-input]");
    var panel = root.querySelector("[data-search-panel]");
    var list = root.querySelector("[data-search-results]");
    var chips = root.querySelector("[data-search-chips]");
    var filters = root.querySelector("[data-search-filters]");
    var status = root.querySelector("[data-search-status]");
    var empty = root.querySelector("[data-search-empty]");
    var clear = root.querySelector("[data-search-clear]");
    if (!input || !panel || !list) return null;

    var popular = (root.getAttribute("data-popular") || "").split("|").filter(Boolean);
    var popularGames = (root.getAttribute("data-popular-games") || "").split("|").filter(Boolean);
    var popularTools = (root.getAttribute("data-popular-tools") || "").split("|").filter(Boolean);
    var labelPopularGames = root.getAttribute("data-label-popular-games") || "";
    var labelPopularTools = root.getAttribute("data-label-popular-tools") || "";
    var labelRecent = root.getAttribute("data-label-recent") || "";
    var labelPopular = root.getAttribute("data-label-popular") || "";
    var labelClear = root.getAttribute("data-label-clear") || "";
    var labelTip = root.getAttribute("data-label-tip") || "";
    var labelEmptySuggest = root.getAttribute("data-label-empty-suggest") || "";
    var labelEmptyTools = root.getAttribute("data-label-empty-tools") || labelPopularTools || "";
    /* 110-A: 0건 안내의 고정 CTA 3종("이름~주소|…")과 제보 시 PII 금지 안내. */
    var emptyCtas = (root.getAttribute("data-empty-ctas") || "").split("|").filter(Boolean).map(function (row) {
      var parts = row.split("~");
      return { label: parts[0] || "", href: parts[1] || "" };
    }).filter(function (cta) { return cta.label && cta.href; });
    var labelEmptyPii = root.getAttribute("data-label-empty-pii") || "";
    var reportUrl = root.getAttribute("data-report-url") || "";
    var labelReport = root.getAttribute("data-label-report") || "";
    var labelLoadFailed = root.getAttribute("data-label-load-failed") || "";
    var labelLoading = (status && status.textContent) ? String(status.textContent) : "";
    var labelMy = root.getAttribute("data-label-my") || "";
    var labelVisited = root.getAttribute("data-label-visited") || "";
    var labelRetry = root.getAttribute("data-label-retry") || "";
    var labelCount = root.getAttribute("data-label-count") || "{n}";
    var labelFilterAll = root.getAttribute("data-label-filter-all") || "All";
    var labelRemoveRecent = root.getAttribute("data-label-remove-recent") || "×";
    var labelUpdated = root.getAttribute("data-label-updated") || "";
    var labelShare = root.getAttribute("data-label-share") || "";
    var labelCopied = root.getAttribute("data-label-copied") || "";
    var labelMore = root.getAttribute("data-label-more") || "";
    var labelGroupMine = root.getAttribute("data-label-group-mine") || "";
    var labelGroupFeatured = root.getAttribute("data-label-group-featured") || "";
    var labelPin = root.getAttribute("data-label-pin") || "";
    var labelCorrected = root.getAttribute("data-label-corrected") || "";
    var labelFav = root.getAttribute("data-label-fav") || "";
    var labelFavOn = root.getAttribute("data-label-fav-on") || "";
    var labelUnpin = root.getAttribute("data-label-unpin") || "";
    var isInline = !!(root.className && root.className.indexOf("--inline") !== -1);
    var catLabels = {};
    (root.getAttribute("data-cat-labels") || "").split("|").forEach(function (pair) {
      var at = pair.indexOf(":");
      if (at > 0) catLabels[pair.slice(0, at)] = pair.slice(at + 1);
    });
    var actions = parseActions(root.getAttribute("data-actions"), catLabels.action || "");
    var lang = document.documentElement.getAttribute("lang") || "en";
    var active = -1;
    var current = [];
    var allEntries = [];
    var activeCat = "all";
    var lastQuery = "";
    var resultLimit = MAX_RESULTS;
    var truncated = false;
    var correction = ""; /* 073-A 오타 교정 단어(있을 때만 필터 줄에 안내 칩) */

    function setExpanded(expanded) {
      input.setAttribute("aria-expanded", expanded ? "true" : "false");
      panel.hidden = !expanded;
    }

    function optionItems() {
      return Array.prototype.filter.call(list.children, function (item) {
        return item.getAttribute && item.getAttribute("role") === "option";
      });
    }
    function setActive(index) {
      active = index;
      var options = optionItems();
      if (index >= 0 && options[index] && options[index].id) {
        input.setAttribute("aria-activedescendant", options[index].id);
      } else if (input.removeAttribute) {
        input.removeAttribute("aria-activedescendant");
      }
      options.forEach(function (item, i) {
        var link = item.querySelector ? item.querySelector("a") : null;
        if (link) link.classList.toggle("is-active", i === index);
        item.classList.toggle("is-active", i === index);
        item.setAttribute("aria-selected", i === index ? "true" : "false");
      });
      /* 070-A 키보드로 내려가도 활성 결과가 패널 밖으로 사라지지 않게 */
      if (index >= 0 && options[index] && options[index].scrollIntoView) {
        try { options[index].scrollIntoView({ block: "nearest" }); } catch (error) {}
      }
    }

    function renderChips(show, large) {
      if (!chips) return;
      if (chips.classList) chips.classList.toggle("is-large", !!large);
      if (!show) {
        chips.hidden = true;
        chips.innerHTML = "";
        return;
      }
      var pinned = readPinned();
      var recent = mergeRecent(readRecent(), pinned);
      var html = "";
      if (recent.length) {
        html += '<div class="quick-chips-head"><span>' + escapeHtml(labelRecent) + "</span>" +
          '<button type="button" class="quick-chips-clear" data-search-clear-recent>' +
          escapeHtml(labelClear) + "</button></div>" +
          '<div class="quick-chips-row">' +
          recent.map(function (term) {
            var isPinned = pinned.indexOf(term) !== -1;
            var pinSvg = '<svg width="11" height="11" viewBox="0 0 24 24" fill="' +
              (isPinned ? "currentColor" : "none") + '" stroke="currentColor" stroke-width="2" ' +
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
              '<path d="M12 17v5"/><path d="M9 3h6l1 7 3 3H5l3-3z"/></svg>';
            return '<span class="quick-chip-wrap' + (isPinned ? " is-pinned" : "") + '">' +
              chipHtml(term, ' data-search-chip="' + escapeHtml(term) + '" data-recent="1"') +
              '<button type="button" class="quick-chip-pin" data-search-pin="' +
              escapeHtml(term) + '" aria-pressed="' + (isPinned ? "true" : "false") +
              '" aria-label="' +
              escapeHtml((isPinned ? labelUnpin : labelPin).replace("{term}", term)) + '">' +
              pinSvg + '</button>' +
              '<button type="button" class="quick-chip-remove" data-search-remove-recent="' +
              escapeHtml(term) + '" aria-label="' +
              escapeHtml(labelRemoveRecent.replace("{term}", term)) + '">×</button></span>';
          }).join("") +
          "</div>";
      }
      /* 197-B: 0건(large)일 땐 인기 TOP5를 빈 결과 박스 안에 두므로 여기선 생략(중복 방지) */
      if (popular.length && !large) {
        html += '<div class="quick-chips-head"><span>' + escapeHtml(labelPopular) + "</span></div>" +
          '<div class="quick-chips-row">' +
          popular.map(function (term, i) {
            return chipHtml(term, ' data-search-chip="' + escapeHtml(term) + '"', i + 1);
          }).join("") +
          "</div>";
      }
      if (labelTip) html += '<p class="quick-chips-tip">' + escapeHtml(labelTip) + "</p>";
      chips.innerHTML = html;
      chips.hidden = !html;
    }

    function renderFilters() {
      if (!filters) return;
      var counts = catCounts(allEntries);
      var cats = Object.keys(counts);
      var showCats = cats.length >= 2 && allEntries.length >= 3;
      var showShare = isInline && !!lastQuery && !!labelShare;
      var showMore = !!lastQuery && truncated && resultLimit < MAX_EXPANDED && !!labelMore;
      var showCorrection = !!lastQuery && !!correction && !!labelCorrected;
      if (!lastQuery || (!showCats && !showShare && !showMore && !showCorrection)) {
        filters.hidden = true;
        filters.innerHTML = "";
        return;
      }
      var order = ["action", "game", "arc", "tool", "maple", "stats", "guide", "character", "related", "personal"];
      cats.sort(function (a, b) { return order.indexOf(a) - order.indexOf(b); });
      function chip(cat, label, n) {
        return '<button type="button" class="quick-filter-chip' +
          (activeCat === cat ? " is-on" : "") + '" data-search-filter="' + escapeHtml(cat) +
          '" aria-pressed="' + (activeCat === cat ? "true" : "false") + '">' +
          escapeHtml(label) + ' <small>' + n + "</small></button>";
      }
      filters.innerHTML =
        (showCorrection
          ? '<button type="button" class="quick-filter-chip quick-correct-chip" data-search-correct="' +
            escapeHtml(correction) + '">' +
            escapeHtml(labelCorrected.replace("{term}", correction)) + "</button>"
          : "") +
        '<span class="quick-filter-count" aria-live="polite">' +
        escapeHtml(labelCount.replace("{n}", String(current.length) + (truncated ? "+" : ""))) + "</span>" +
        (showCats ? chip("all", labelFilterAll, allEntries.length) +
          cats.map(function (cat) {
            var badge = "";
            allEntries.forEach(function (e) { if (!badge && entryCat(e) === cat) badge = e.badge || ""; });
            return chip(cat, catLabels[cat] || badge || catBadgeLabel(cat, lang) || cat, counts[cat]);
          }).join("") : "") +
        (showMore
          ? '<button type="button" class="quick-filter-chip quick-more-chip" data-search-more>' +
            escapeHtml(labelMore) + " ▾</button>"
          : "") +
        (showShare
          ? '<button type="button" class="quick-filter-chip quick-share-chip" data-search-share>' +
            escapeHtml(labelShare) + "</button>"
          : "");
      filters.hidden = false;
    }

    function groupLabel(entry) {
      if (entry && entry.__group) return entry.__group;
      if (entry.kind === "action") return catLabels.action || "";
      if (entry.cat === "personal") return labelGroupMine;
      return labelGroupFeatured;
    }

    /* 074-E 검색어 입력 전 — '인기 게임 / 자주 쓰는 도구' 목록을 색인에서 만듭니다.
       두 목록 데이터(data-popular-games|data-popular-tools)가 없으면 빈 배열을 돌려
       부르는 쪽이 기존 기본 목록으로 물러납니다. */
    function copyWithGroup(entry, group) {
      var copy = {};
      for (var key in entry) {
        if (Object.prototype.hasOwnProperty.call(entry, key)) copy[key] = entry[key];
      }
      delete copy.__nx;
      copy.__group = group;
      return copy;
    }
    function suggestEntries(entries) {
      var bySlug = {};
      var byUrl = {};
      (entries || []).forEach(function (entry) {
        if (!entry) return;
        if (entry.kind === "game" && entry.slug && !bySlug[entry.slug]) bySlug[entry.slug] = entry;
        if (entry.url && !byUrl[entry.url]) byUrl[entry.url] = entry;
      });
      var out = [];
      var seen = {};
      popularGames.forEach(function (slug) {
        var entry = bySlug[slug];
        if (entry && !seen[entry.url]) {
          seen[entry.url] = true;
          out.push(copyWithGroup(entry, labelPopularGames));
        }
      });
      popularTools.forEach(function (href) {
        var entry = byUrl[href];
        if (entry && !seen[entry.url]) {
          seen[entry.url] = true;
          out.push(copyWithGroup(entry, labelPopularTools));
        }
      });
      return out;
    }
    function renderSuggest(entries) {
      var list = suggestEntries(entries);
      if (!list.length) {
        /* 인기 목록을 만들 자료가 없으면 예전처럼 내 게임·빠른 이동으로 물러납니다. */
        var personal = personalEntries(
          readStoredList("nexa:favs:v1"), readStoredList("nexa:visited:v1"),
          defaults(entries, lang), labelMy, labelVisited
        );
        list = withActions(personal, "").slice(0, 10);
      }
      render(list, "", false);
    }
    function renderList() {
      list.innerHTML = "";
      var favSet = slugSet(readStoredList("nexa:favs:v1"));
      var lastGroup = null;
      current.forEach(function (entry, idx) {
        if (!lastQuery) {
          var group = groupLabel(entry);
          if (group && group !== lastGroup) {
            var head = document.createElement("li");
            head.className = "quick-group-head";
            head.setAttribute("role", "presentation");
            head.setAttribute("aria-hidden", "true");
            head.textContent = group;
            list.appendChild(head);
          }
          lastGroup = group;
        }
        var li = document.createElement("li");
        li.id = (list.id || "q-results") + "-opt-" + idx;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", "false");
        var star = favHtml(entry, labelFav, labelFavOn, !!(entry.slug && favSet[entry.slug]));
        if (star) li.className = "has-fav";
        li.innerHTML = resultHtml(entry, lastQuery, labelMy, labelUpdated, idx, lang) + star;
        list.appendChild(li);
      });
      setActive(current.length ? 0 : -1);
    }

    function render(entries, query, isLoading) {
      allEntries = entries;
      activeCat = "all";
      lastQuery = query || "";
      current = entries;
      list.innerHTML = "";
      /* 074-E: 로딩(status)과 무결과(empty)는 절대 같이 보이지 않습니다. */
      if (status) status.hidden = !isLoading;
      if (empty) {
        var showEmpty = !isLoading && entries.length === 0 && !!query;
        empty.hidden = !showEmpty;
        if (showEmpty) {
          empty.setAttribute("role", "status");
          var base = empty.getAttribute("data-empty-base") || empty.textContent;
          empty.setAttribute("data-empty-base", base);
          var sugg = cache ? suggest(cache, query, lang) : [];
          var html = escapeHtml(base) + ' <b>"' + escapeHtml(query) + '"</b>';
          if (sugg.length) {
            html += '<span class="quick-empty-suggest">' + escapeHtml(labelEmptySuggest) + " " +
              sugg.map(function (e) {
                return '<button type="button" class="quick-chip quick-chip--lg" data-search-chip="' +
                  escapeHtml(e.title) + '">' + escapeHtml(e.title) + "</button>";
              }).join(" ") + "</span>";
          }
          /* 225-B: 0건이면 색인·인기어 유무와 무관하게 5대 주력 게임 도구 칩과
             초성/부분검색 안내를 같은 렌더에서 즉시 보여 줍니다. */
          html += emptyAltHtml(lang);
          /* 197-B: 0건일 때 인기 검색어 TOP5 칩(순위 표시).
             209-B: 한국어 큐레이션 추천어를 앞에 합치되 색인에 걸리는 것만 남깁니다
             (emptyFallbackTerms). 클릭은 기존 data-search-chip 핸들러가 받아
             1클릭 재검색하고, chrome.js 가 search 이벤트를 1회 발사합니다. */
          var fallbackTerms = emptyFallbackTerms(popular, query, lang, cache);
          if (fallbackTerms.length) {
            html += '<div class="quick-empty-tools quick-empty-top5" data-component="SearchEmptyTop5">' +
              '<span class="quick-empty-tools-label">' + escapeHtml(labelPopular) + " TOP5</span>" +
              fallbackTerms.map(function (term, i) {
                return chipHtml(term, ' data-search-chip="' + escapeHtml(term) +
                  '" data-empty-top5="' + (i + 1) + '"', i + 1);
              }).join(" ") + "</div>";
          }
          /* 104-A: 0건일 때 인기 도구 3개와 제보·문의 링크를 보여 줍니다.
             110-A: data-empty-ctas 가 있으면 운영팩 고정 CTA 3종(리딤 코드 센터 · 실버 팰리스 DB ·
             LoL 증바람 3택 비교기)을, 없으면 기존처럼 색인에서 인기 도구 3개를 고릅니다. */
          var toolLinks = [];
          if (emptyCtas.length) {
            for (var ei = 0; ei < emptyCtas.length && toolLinks.length < 3; ei += 1) {
              toolLinks.push({ title: emptyCtas[ei].label, url: emptyCtas[ei].href });
            }
          } else if (cache && popularTools.length) {
            for (var pi = 0; pi < popularTools.length && toolLinks.length < 3; pi += 1) {
              var toolHref = popularTools[pi];
              for (var ci = 0; ci < cache.length; ci += 1) {
                var te = cache[ci];
                if (te && te.url === toolHref && (!lang || !te.lang || te.lang === lang)) {
                  toolLinks.push(te);
                  break;
                }
              }
            }
          }
          if (toolLinks.length) {
            html += '<div class="quick-empty-tools" data-component="SearchEmptyCtas"><span class="quick-empty-tools-label">' + escapeHtml(labelEmptyTools) + '</span>' +
              toolLinks.map(function (e, ctaIndex) {
                return '<a class="quick-chip quick-chip--lg" data-empty-cta="' + ctaIndex + '" href="' + escapeHtml(e.url) + '">' + escapeHtml(e.title) + '</a>';
              }).join(" ") + '</div>';
          }
          if (reportUrl && labelReport) {
            html += '<p class="quick-empty-report"><a href="' + escapeHtml(reportUrl) + '">' + escapeHtml(labelReport) + '</a>' +
              (labelEmptyPii ? ' <span class="quick-empty-pii">' + escapeHtml(labelEmptyPii) + '</span>' : '') + '</p>';
          }
          empty.innerHTML = html;
          renderChips(true, true); /* 인기 칩을 무결과일 때 크게 다시 보여준다 */
        }
      }
      renderList();
      renderFilters();
      setExpanded(true);
    }

    function personalNow() {
      return {
        fav: slugSet(readStoredList("nexa:favs:v1")),
        visited: slugSet(readStoredList("nexa:visited:v1"))
      };
    }
    function withActions(results, query) {
      var matched = matchActions(actions, query);
      if (!matched.length) return results;
      var have = {};
      matched.forEach(function (a) { have[a.url] = true; });
      return matched.concat(results.filter(function (e) { return !have[e.url]; }));
    }

    /* 069-A Google식 검색 URL 동기화 — 홈 인라인 검색만 ?q= 를 주소에 남겨
       새로고침·공유·뒤로가기에서 같은 결과를 복원합니다(오버레이는 주소 불변). */
    function syncUrl(query) {
      if (!isInline || typeof history === "undefined" || !history.replaceState) return;
      try {
        var url = new URL(window.location.href);
        if (query) url.searchParams.set("q", query);
        else url.searchParams.delete("q");
        history.replaceState(null, "", url.pathname + url.search + url.hash);
      } catch (error) {}
    }
    function copyShareLink(button) {
      var done = function () {
        if (!button || !labelCopied) return;
        var before = button.textContent;
        button.textContent = labelCopied;
        setTimeout(function () { button.textContent = before; }, 1600);
      };
      var href = window.location.href;
      if (typeof navigator !== "undefined" && navigator.clipboard &&
          navigator.clipboard.writeText) {
        navigator.clipboard.writeText(href).then(done, function () {});
        return;
      }
      try {
        var area = document.createElement("textarea");
        area.value = href;
        document.body.appendChild(area);
        area.select();
        document.execCommand("copy");
        document.body.removeChild(area);
        done();
      } catch (error) {}
    }

    function runQuery(term, keepLimit) {
      var query = String(term || "").trim();
      if (!keepLimit) resultLimit = MAX_RESULTS;
      truncated = false;
      syncUrl(query);
      if (!query) {
        correction = "";
        /* 074-E: 입력 전에는 '인기 게임 / 자주 쓰는 도구'를 보여 줍니다. */
        load().then(function (entries) {
          if (input.value.trim()) return;
          renderChips(true);
          renderSuggest(entries);
        }).catch(function () {
          /* 색인 실패해도 빠른 이동은 바로 쓸 수 있게 */
          renderChips(true);
          render(matchActions(actions, ""), "", false);
        });
        return;
      }
      renderChips(false);
      if (cache) {
        renderResults(cache, query);
        return;
      }
      if (empty) empty.hidden = true;
      if (status) {
        status.hidden = false;
        status.setAttribute("role", "status");
        status.textContent = labelLoading;
      }
      /* 069-A 로딩 스켈레톤 — 결과 자리 높이를 미리 잡아 패널이 튀지 않습니다. */
      list.innerHTML = '<li class="quick-skeleton" aria-hidden="true"></li>' +
        '<li class="quick-skeleton" aria-hidden="true"></li>' +
        '<li class="quick-skeleton" aria-hidden="true"></li>';
      setExpanded(true);
      load().then(function (entries) {
        if (input.value.trim() === query) renderResults(entries, query);
      }).catch(function () {
        /* 로드 실패는 무결과와 구분: 검색어 유지 + 재시도 버튼 */
        if (empty) empty.hidden = true;
        if (status) {
          status.hidden = false;
          status.setAttribute("role", "alert");
          status.innerHTML = escapeHtml(labelLoadFailed) +
            ' <button type="button" class="quick-chip" data-search-retry>' +
            escapeHtml(labelRetry) + "</button>";
        }
        setExpanded(true);
      });
    }

    function renderResults(entries, query) {
      var results = filter(entries, query, lang, personalNow(), resultLimit);
      var plain = results.filter(function (e) { return !e.related; }).length;
      truncated = plain >= resultLimit;
      correction = correctionFor(results, query);
      render(withActions(results, query), query, false);
    }

    var debounce = null;
    function schedule() {
      if (debounce) clearTimeout(debounce);
      debounce = setTimeout(function () {
        var query = input.value.trim();
        if (clear) clear.hidden = query.length === 0;
        runQuery(query);
      }, 40);
    }

    input.addEventListener("input", schedule);
    input.addEventListener("focus", function () {
      if (!input.value.trim() && !cache) load().catch(function () {});
      runQuery(input.value.trim());
    });
    input.addEventListener("keydown", function (event) {
      /* 061-B IME: 한글 조합 중 Enter는 조합 확정이므로 결과로 이동하면 안 됩니다.
         일부 브라우저·IME는 isComposing 대신 keyCode/which 229로만 알려줍니다. */
      if (event.isComposing || event.keyCode === 229 || event.which === 229) return;
      if (event.altKey && /^[1-9]$/.test(event.key || "")) {
        /* 066-A Discord식 Alt+숫자 바로 열기 */
        var jump = current[Number(event.key) - 1];
        if (jump) {
          event.preventDefault();
          saveRecent(input.value.trim());
          window.location.href = jump.url;
        }
      } else if (event.key === "Tab" && !event.shiftKey && current.length) {
        var completion = completionFor(current[active >= 0 ? active : 0], input.value.trim()) ||
          completionFor(current[0], input.value.trim());
        if (completion) {
          event.preventDefault();
          input.value = completion;
          if (clear) clear.hidden = false;
          runQuery(completion);
        }
      } else if (event.key === "ArrowDown") {
        event.preventDefault();
        if (current.length) setActive((active + 1) % current.length);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        if (current.length) setActive((active - 1 + current.length) % current.length);
      } else if (event.key === "Home" && current.length) {
        event.preventDefault();
        setActive(0);
      } else if (event.key === "End" && current.length) {
        event.preventDefault();
        setActive(current.length - 1);
      } else if (event.key === "PageDown" && current.length) {
        event.preventDefault();
        setActive(Math.min(current.length - 1, active + 5));
      } else if (event.key === "PageUp" && current.length) {
        event.preventDefault();
        setActive(Math.max(0, active - 5));
      } else if (event.key === "Enter") {
        if (current.length && active >= 0) {
          event.preventDefault();
          saveRecent(input.value.trim());
          /* 071-A Ctrl/⌘+Enter — 결과를 새 탭으로(검색 화면 유지) */
          if (event.ctrlKey || event.metaKey) {
            window.open(current[active].url, "_blank", "noopener");
          } else {
            window.location.href = current[active].url;
          }
        }
      } else if (event.key === "Escape") {
        /* 072-A Esc 2단계 — 패널이 열려 있으면 닫기만, 이미 닫혔으면 검색어 지우기.
           079: 브라우저 기본 동작(<input type="search"> 값 지우기)이 input 이벤트를 다시 일으켜
           방금 닫은 패널을 곧바로 다시 여는 문제를 막기 위해, 패널을 닫을 때는 기본 동작을 막습니다. */
        if (panel && !panel.hidden) {
          event.preventDefault();
          setExpanded(false);
        } else if (input.value) {
          event.preventDefault();
          input.value = "";
          if (clear) clear.hidden = true;
          syncUrl("");
        }
      }
    });
    /* 결과를 눌러 들어가면 그 검색어를 최근 검색어에 남깁니다. */
    list.addEventListener("click", function (event) {
      /* 073-A ★ 토글 — 이동/최근검색 저장 없이 즐겨찾기만 바꾸고 홈에 알립니다. */
      var favBtn = event.target;
      while (favBtn && favBtn !== list &&
             !(favBtn.hasAttribute && favBtn.hasAttribute("data-search-fav"))) {
        favBtn = favBtn.parentNode;
      }
      if (favBtn && favBtn !== list && favBtn.hasAttribute("data-search-fav")) {
        event.preventDefault();
        var slug = favBtn.getAttribute("data-search-fav");
        var entry = null;
        current.forEach(function (e) { if (!entry && e.slug === slug && e.kind === "game") entry = e; });
        if (!entry) return;
        var next = toggleFavList(readStoredList("nexa:favs:v1"), entry);
        writeList("nexa:favs:v1", next);
        var on = next.some(function (x) { return x.slug === slug; });
        favBtn.classList.toggle("is-on", on);
        favBtn.setAttribute("aria-pressed", on ? "true" : "false");
        var label = (entry.title || "") + " — " + (on ? labelFavOn : labelFav);
        favBtn.setAttribute("aria-label", label);
        favBtn.setAttribute("title", label);
        var svg = favBtn.querySelector ? favBtn.querySelector("svg") : null;
        if (svg) svg.setAttribute("fill", on ? "currentColor" : "none");
        try {
          var raw = window.localStorage.getItem("nexa:favs:v1");
          var sev;
          try { sev = new StorageEvent("storage", { key: "nexa:favs:v1", newValue: raw }); }
          catch (e1) { sev = new Event("storage"); sev.key = "nexa:favs:v1"; }
          window.dispatchEvent(sev);
          window.dispatchEvent(new Event("nexa:favs"));
        } catch (e2) {}
        return;
      }
      var node = event.target;
      while (node && node !== list && node.tagName !== "A") node = node.parentNode;
      if (!node || node.tagName !== "A") return;
      saveRecent(input.value.trim());
    });
    if (chips) {
      chips.addEventListener("click", function (event) {
        var node = event.target;
        while (node && node !== chips && node.tagName !== "BUTTON") node = node.parentNode;
        if (!node || node.tagName !== "BUTTON") return;
        if (node.hasAttribute("data-search-pin")) {
          togglePinned(node.getAttribute("data-search-pin") || "");
          renderChips(true, !!(empty && !empty.hidden));
          return;
        }
        if (node.hasAttribute("data-search-remove-recent")) {
          removeRecent(node.getAttribute("data-search-remove-recent") || "");
          renderChips(true, !!(empty && !empty.hidden));
          return;
        }
        if (node.hasAttribute("data-search-clear-recent")) {
          clearRecent();
          renderChips(true, !!(empty && !empty.hidden));
          return;
        }
        var term = node.getAttribute("data-search-chip") || node.textContent || "";
        if (!term) return;
        input.value = term;
        if (clear) clear.hidden = false;
        saveRecent(term);
        input.focus();
        runQuery(term);
        submitSearchEvent(term);
      });
    }
    if (filters) {
      filters.addEventListener("click", function (event) {
        var node = event.target;
        while (node && node !== filters && node.tagName !== "BUTTON") node = node.parentNode;
        if (!node || node.tagName !== "BUTTON") return;
        if (node.hasAttribute("data-search-correct")) {
          var fixed = node.getAttribute("data-search-correct") || "";
          if (!fixed) return;
          input.value = fixed;
          if (clear) clear.hidden = false;
          saveRecent(fixed); /* 209-B: 교정 칩도 제출로 보고 최근 검색어에 남깁니다 */
          input.focus();
          runQuery(fixed);
          submitSearchEvent(fixed);
          return;
        }
        if (node.hasAttribute("data-search-share")) { copyShareLink(node); return; }
        if (node.hasAttribute("data-search-more")) {
          resultLimit = MAX_EXPANDED;
          runQuery(lastQuery, true);
          input.focus();
          return;
        }
        activeCat = node.getAttribute("data-search-filter") || "all";
        current = filterByCat(allEntries, activeCat);
        renderList();
        renderFilters();
        input.focus();
      });
    }
    panel.addEventListener("click", function (event) {
      var node = event.target;
      while (node && node !== panel && node.tagName !== "BUTTON") node = node.parentNode;
      if (!node || node.tagName !== "BUTTON") return;
      if (node.hasAttribute("data-search-retry")) { runQuery(input.value.trim()); return; }
      if (node.hasAttribute("data-search-chip") && !(chips && chips.contains(node))) {
        /* 209-B: 0건 추천/인기 칩 1클릭 재검색 — 칩 영역 칩과 같은 제출 취급
           (최근 검색어 저장 + chrome.js search 이벤트). */
        var term = node.getAttribute("data-search-chip") || "";
        if (!term) return;
        input.value = term;
        if (clear) clear.hidden = false;
        saveRecent(term);
        input.focus();
        runQuery(term);
        submitSearchEvent(term);
      }
    });
    if (clear) {
      clear.addEventListener("click", function () {
        input.value = "";
        clear.hidden = true;
        input.focus();
        runQuery("");
      });
    }
    document.addEventListener("click", function (event) {
      if (!root.contains(event.target)) setExpanded(false);
    });
    /* 071-A 히어로 placeholder 순환 — 인기 검색어를 예시로 돌려 보여줍니다.
       입력·포커스 중, 모션 줄이기 설정, 탭 비활성일 때는 멈춥니다. */
    if (isInline) {
      var examples = (root.getAttribute("data-placeholder-examples") || "")
        .split("|").filter(Boolean);
      var basePlaceholder = input.getAttribute("placeholder") || "";
      var reduceMotion = false;
      try {
        reduceMotion = !!(window.matchMedia &&
          window.matchMedia("(prefers-reduced-motion: reduce)").matches);
      } catch (error) {}
      if (examples.length && !reduceMotion && typeof setInterval === "function") {
        var phIndex = -1;
        setInterval(function () {
          if (input.value || document.activeElement === input ||
              (typeof document !== "undefined" && document.hidden)) return;
          phIndex = (phIndex + 1) % (examples.length + 1);
          input.setAttribute("placeholder",
            phIndex === examples.length ? basePlaceholder : examples[phIndex]);
        }, 3200);
      }
    }
    return { root: root, update: runQuery, input: input,
      closePanel: function () { setExpanded(false); } };
  }

  var boxes = Array.prototype.map.call(
    document.querySelectorAll("[data-search-box]"), buildBox).filter(Boolean);

  /* 079: 검색 결과 패널이 열려 있을 때 Esc 를 누르면 포커스가 결과·다른 곳에 있어도 패널을 닫습니다. */
  if (typeof document !== "undefined" && document.addEventListener) {
    document.addEventListener("keydown", function (event) {
      if (event.defaultPrevented || event.isComposing || event.keyCode === 229 || event.which === 229) return;
      if (event.key !== "Escape") return;
      boxes.forEach(function (b) { if (b && b.closePanel) b.closePanel(); });
    });
  }

  /* 066-A 검색 버튼에 닿기만 해도 색인을 미리 받아 첫 입력 지연을 없앱니다. */
  Array.prototype.forEach.call(document.querySelectorAll("[data-search-open]"), function (btn) {
    ["pointerenter", "focus", "touchstart"].forEach(function (type) {
      btn.addEventListener(type, function () { load().catch(function () {}); }, { passive: true });
    });
  });

  /* 065-A 홈 히어로 인기 검색 칩 — 인라인 검색에 바로 넣어 실행합니다. */
  Array.prototype.forEach.call(document.querySelectorAll("[data-hot-term]"), function (btn) {
    btn.addEventListener("click", function () {
      var term = btn.getAttribute("data-hot-term") || "";
      var box = null;
      boxes.forEach(function (b) {
        if (!box && b.root.className && b.root.className.indexOf("--inline") !== -1) box = b;
      });
      if (!box) box = boxes[0];
      if (!term || !box) return;
      box.input.value = term;
      saveRecent(term);
      box.input.focus();
      box.update(term);
      submitSearchEvent(term);
    });
  });

  /* ?q= 로 들어오면 검색 결과를 바로 펼칩니다 (허브 검색 폼 제출·외부 링크용). */
  function runQueryFromUrl() {
    if (typeof location === "undefined" || !location.search) return;
    var query = "";
    try {
      query = new URLSearchParams(location.search).get("q") || "";
    } catch (error) {
      return;
    }
    if (!query) return;
    var inlineInput = document.querySelector(".quick-search--inline [data-search-input]");
    var input = inlineInput || document.querySelector(".quick-search--overlay [data-search-input]");
    if (!input) return;
    if (!inlineInput && window.__MIRUI__ && window.__MIRUI__.openSearch) window.__MIRUI__.openSearch();
    input.value = query;
    input.dispatchEvent(new Event("input"));
  }

  runQueryFromUrl();

  /* 069-A 뒤로/앞으로 가기 — 주소의 ?q= 를 인라인 검색에 다시 맞춥니다. */
  if (typeof window !== "undefined" && window.addEventListener) {
    window.addEventListener("popstate", function () {
      var query = "";
      try {
        query = new URLSearchParams(location.search).get("q") || "";
      } catch (error) { return; }
      boxes.forEach(function (b) {
        if (b.root.className && b.root.className.indexOf("--inline") !== -1 &&
            b.input.value.trim() !== query) {
          b.input.value = query;
          b.update(query);
        }
      });
    });
  }
})();
