/* 250-B: /lol/ 소환사 전적검색 입구 MVP — GET tierq-api /api/lol/summoner 소비.
   계약: docs/247a-lol-summoner-api-contract.md. 가짜 전적 0: 미설정/실패는 정직 안내만. */
(function () {
  "use strict";
  var API = "https://tierq-api.vercel.app/api/lol/summoner";
  var KEY = "nexa:lol-summoner-recent:v1";
  var MAX_RECENT = 3;

  function parseRiotId(raw) {
    var s = String(raw || "").trim().replace(/\s+/g, " ");
    if (!s) return null;
    var i = s.lastIndexOf("#");
    var name = i >= 0 ? s.slice(0, i).trim() : s;
    var tag = i >= 0 ? s.slice(i + 1).trim() : "KR1";
    if (!name || name.length > 16) return null;
    if (!/^[A-Za-z0-9]{1,8}$/.test(tag)) return null;
    if (/[\u0000-\u001f\u007f]/.test(name)) return null;
    return { gameName: name, tagLine: tag, display: name + "#" + tag };
  }
  function winRate(wins, losses) {
    var w = Number(wins), l = Number(losses);
    if (!isFinite(w) || !isFinite(l) || w + l <= 0) return null;
    return Math.round((w / (w + l)) * 1000) / 10;
  }
  function queueLabel(q) {
    if (q === "RANKED_SOLO_5x5") return "솔로 랭크";
    if (q === "RANKED_FLEX_SR") return "자유 랭크";
    return null;
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function leagueHtml(leagues, queue) {
    var label = queueLabel(queue);
    var row = null;
    (leagues || []).forEach(function (l) { if (l && l.queue_type === queue) row = l; });
    if (!row) return '<div class="t251b-league"><span>' + label + '</span><b>랭크 없음</b></div>';
    var wr = winRate(row.wins, row.losses);
    var tier = esc(row.tier) + (row.rank ? " " + esc(row.rank) : "");
    var detail = esc(row.league_points) + " LP · " + esc(row.wins) + "승 " + esc(row.losses) + "패" +
      (wr == null ? "" : " · 승률 " + wr + "%");
    return '<div class="t251b-league"><span>' + label + "</span><b>" + tier + "</b><small>" + detail + "</small></div>";
  }
  /* 268-A: 267-A Match-V5 매치 요약(matches·match_summary·match_status·match_note) 소비.
     - 응답에 matches 키가 있을 때만 렌더한다 — 키가 없으면 기존 결과 HTML 그대로(무회귀).
     - 서버가 준 필드만 출력한다: 없는 값은 빼고 추측·가짜 수치를 만들지 않는다. */
  var QUEUE_NAMES = {
    400: "일반 (드래프트)", 420: "솔로 랭크", 430: "일반 (블라인드)", 440: "자유 랭크",
    450: "칼바람 나락", 480: "Swiftplay", 490: "Quickplay", 700: "격전", 720: "Clash (ARAM)",
    900: "ARURF", 1020: "One For All", 1400: "Ultimate Spellbook", 1700: "아레나",
    1900: "URF", 2300: "Brawl", 2400: "ARAM: Mayhem"
  };
  function isNum(v) { return typeof v === "number" && isFinite(v); }
  /* 261-B: window.TIERQ_LOL_NAMES(tierq-269a-lol-names.js) 소비 — 렌더 시점 동적 조회라
     로드 순서와 무관하고, 미로드/오류 시 기존 영문·QUEUE_NAMES 폴백을 그대로 유지한다. */
  function lolNames() {
    try {
      var n = typeof window !== "undefined" ? window.TIERQ_LOL_NAMES : null;
      return n && typeof n === "object" ? n : null;
    } catch (e) { return null; }
  }
  function champName(value) {
    var n = lolNames();
    if (n && typeof n.formatChampion === "function") {
      try {
        var v = n.formatChampion(value);
        if (typeof v === "string" && v) return v;
      } catch (e) { /* 폴백: 원본 유지 */ }
    }
    return value;
  }
  function queueName(q) {
    var n = lolNames();
    if (n && typeof n.formatQueue === "function") {
      try {
        var v = n.formatQueue(q);
        if (typeof v === "string" && v) return v;
      } catch (e) { /* 폴백: 기존 QUEUE_NAMES */ }
    }
    if (!isNum(q)) return null;
    var k = String(Math.trunc(q));
    return Object.prototype.hasOwnProperty.call(QUEUE_NAMES, k) ? QUEUE_NAMES[k] : null;
  }
  function fmtKda(kda) {
    return isNum(kda) ? (Math.round(kda * 100) / 100).toFixed(2) : null;
  }
  function fmtDuration(min) {
    if (!isNum(min) || min < 0) return null;
    var m = Math.round(min);
    if (m >= 60) {
      var h = Math.floor(m / 60), r = m % 60;
      return r ? h + "시간 " + r + "분" : h + "시간";
    }
    return m + "분";
  }
  function fmtPlayedAt(iso) {
    if (typeof iso !== "string" || !iso) return null;
    var t = new Date(iso);
    if (isNaN(t.getTime())) return null;
    var hh = String(t.getHours()), mm = String(t.getMinutes());
    if (hh.length < 2) hh = "0" + hh;
    if (mm.length < 2) mm = "0" + mm;
    return (t.getMonth() + 1) + "월 " + t.getDate() + "일 " + hh + ":" + mm;
  }
  function matchRowHtml(m) {
    if (!m || typeof m !== "object") return "";
    var champ = typeof m.champion === "string" ? m.champion.trim() : "";
    if (!champ || typeof m.win !== "boolean") return ""; /* 승패·챔피언이 없으면 그리지 않는다 */
    var kdaBit = "";
    if (isNum(m.kills) && isNum(m.deaths) && isNum(m.assists)) {
      var kda = fmtKda(m.kda);
      kdaBit = '<span class="t268a-mkda">' + esc(m.kills) + " / " + esc(m.deaths) + " / " + esc(m.assists) +
        (kda == null ? "" : " <small>(" + kda + ")</small>") + "</span>";
    }
    var meta = [];
    var qn = queueName(m.queue_id);
    if (qn) meta.push(esc(qn));
    var at = fmtPlayedAt(m.played_at);
    if (at) meta.push(esc(at));
    var dur = fmtDuration(m.duration_min);
    if (dur) meta.push(esc(dur));
    return '<li class="t268a-mrow' + (m.win ? " t268a-win" : " t268a-loss") + '">' +
      '<span class="t268a-mres">' + (m.win ? "승" : "패") + "</span>" +
      '<b class="t268a-mchamp">' + esc(champName(champ)) + "</b>" + kdaBit +
      (meta.length ? '<span class="t268a-mmeta">' + meta.join(" · ") + "</span>" : "") + "</li>";
  }
  function matchSummaryHtml(summary, count) {
    if (!summary || typeof summary !== "object") return "";
    var bits = [];
    var games = isNum(summary.games) ? summary.games : count;
    if (isNum(summary.wins) && isNum(summary.losses)) {
      bits.push('<span class="t268a-msum-item">최근 <b>' + esc(games) + '판</b> <b class="t268a-win-t">' +
        esc(summary.wins) + '승</b> <b class="t268a-loss-t">' + esc(summary.losses) + '패</b>' +
        (isNum(summary.win_rate) ? ' · 승률 <b>' + Math.round(summary.win_rate * 100) + '%</b>' : "") + "</span>");
    } else if (isNum(summary.win_rate)) {
      bits.push('<span class="t268a-msum-item">승률 <b>' + Math.round(summary.win_rate * 100) + "%</b></span>");
    }
    var kda = fmtKda(summary.avg_kda);
    if (kda != null) bits.push('<span class="t268a-msum-item">평균 KDA <b>' + kda + "</b></span>");
    var main = typeof summary.main_champion === "string" ? summary.main_champion.trim() : "";
    if (main) bits.push('<span class="t268a-msum-item">주력 챔피언 <b>' + esc(champName(main)) + "</b></span>");
    return bits.length ? '<p class="t268a-msum">' + bits.join("") + "</p>" : "";
  }
  function matchSectionHtml(data) {
    if (!data || typeof data !== "object" || data.configured === false) return "";
    if (!Object.prototype.hasOwnProperty.call(data, "matches")) return "";
    var matches = Array.isArray(data.matches) ? data.matches : [];
    var status = typeof data.match_status === "string" ? data.match_status : "";
    var note = typeof data.match_note === "string" ? data.match_note.trim() : "";
    if (status && status !== "ok") {
      /* 에러/미설정: 목록 없이 정직 안내 1줄만 */
      var msg;
      if (status === "rate_limited") msg = "최근 매치 조회 한도에 걸려 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요.";
      else if (status === "not_configured") msg = "Riot API 키가 연결되지 않아 최근 매치를 표시하지 않아요.";
      else msg = note || ("최근 매치를 불러오지 못했어요 (" + status + ").");
      return '<div class="t268a-matches t268a-matches--notice"><p class="t268a-mnote">' + esc(msg) + "</p></div>";
    }
    var rows = "";
    for (var i = 0; i < matches.length; i += 1) rows += matchRowHtml(matches[i]);
    if (!rows) {
      return '<div class="t268a-matches t268a-matches--notice"><p class="t268a-mnote">' +
        esc(note || "최근 매치가 아직 없어요.") + "</p></div>";
    }
    var sumHtml = matchSummaryHtml(data.match_summary, matches.length);
    return '<div class="t268a-matches">' + sumHtml + '<ul class="t268a-mlist">' + rows + "</ul>" +
      (note ? '<p class="t268a-mnote">' + esc(note) + "</p>" : "") + "</div>";
  }
  function resultHtml(data) {
    if (!data || data.configured === false) {
      return '<p class="t251b-msg">Riot API 키 연결 준비 중이에요. 연결되면 소환사 레벨·랭크가 바로 표시됩니다.</p>';
    }
    var name = (data.riot_id && data.riot_id.display) || "";
    var level = data.summoner && data.summoner.level != null ? "레벨 " + esc(data.summoner.level) : "레벨 정보 없음";
    return '<div class="t251b-card"><div class="t251b-who"><b>' + esc(name) + "</b><span>" + level +
      '</span></div><div class="t251b-leagues">' +
      leagueHtml(data.leagues, "RANKED_SOLO_5x5") + leagueHtml(data.leagues, "RANKED_FLEX_SR") +
      "</div>" + matchSectionHtml(data) + "</div>";
  }
  function errorHtml(status, code) {
    if (status === 404 || code === "summoner_not_found") {
      return '<p class="t251b-msg">소환사를 찾을 수 없어요 (닉네임#태그 확인)</p>';
    }
    if (status === 429 || code === "rate_limited") {
      return '<p class="t251b-msg">조회 요청이 많아요. 잠시 뒤 다시 시도해 주세요.</p>';
    }
    return '<p class="t251b-msg">Riot API 키 연결 준비 중이에요. 연결되면 소환사 레벨·랭크가 바로 표시됩니다.</p>';
  }

  if (typeof window !== "undefined") {
    window.__TIERQ250B__ = {
      parseRiotId: parseRiotId, winRate: winRate, queueLabel: queueLabel, resultHtml: resultHtml, errorHtml: errorHtml, API: API,
      matchSectionHtml: matchSectionHtml, matchRowHtml: matchRowHtml, matchSummaryHtml: matchSummaryHtml,
      queueName: queueName, fmtKda: fmtKda, fmtDuration: fmtDuration, fmtPlayedAt: fmtPlayedAt
    };
  }
  if (typeof document === "undefined") return;

  function loadRecent() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || "[]");
      return Array.isArray(v) ? v.filter(function (x) { return parseRiotId(x); }).slice(0, MAX_RECENT) : [];
    } catch (e) { return []; }
  }
  function saveRecent(display) {
    var list = loadRecent().filter(function (x) { return x.toLowerCase() !== display.toLowerCase(); });
    list.unshift(display);
    try { localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX_RECENT))); } catch (e) {}
    return list.slice(0, MAX_RECENT);
  }

  function init() {
    var root = document.getElementById("tierq-251b-summoner");
    if (!root || root.dataset.ready) return;
    root.dataset.ready = "1";
    var form = root.querySelector("form");
    var input = root.querySelector("input");
    var out = root.querySelector(".t251b-out");
    var chips = root.querySelector(".t251b-chips");
    var busy = false;

    function renderChips() {
      var list = loadRecent();
      chips.innerHTML = list.map(function (x) {
        return '<button type="button" class="t251b-chip" data-riot-id="' + esc(x) + '">' + esc(x) + "</button>";
      }).join("");
      chips.hidden = !list.length;
    }
    function search(raw) {
      var parsed = parseRiotId(raw);
      if (!parsed) {
        out.innerHTML = '<p class="t251b-msg">닉네임#태그 형식으로 입력해 주세요. 예: Hide on bush#KR1</p>';
        input.focus();
        return;
      }
      if (busy) return;
      busy = true;
      input.value = parsed.display;
      renderChipsFrom(saveRecent(parsed.display));
      out.innerHTML = '<p class="t251b-msg" aria-busy="true">소환사 정보를 불러오는 중…</p>';
      var url = API + "?riotId=" + encodeURIComponent(parsed.display) + "&region=kr";
      fetch(url, { headers: { Accept: "application/json" } })
        .then(function (res) {
          return res.json().catch(function () { return null; }).then(function (data) {
            if (!res.ok || !data || data.ok === false) {
              out.innerHTML = errorHtml(res.status, data && data.error);
            } else {
              out.innerHTML = resultHtml(data);
            }
          });
        })
        .catch(function () { out.innerHTML = errorHtml(0, "network"); })
        .then(function () { busy = false; });
    }
    function renderChipsFrom(list) {
      chips.innerHTML = list.map(function (x) {
        return '<button type="button" class="t251b-chip" data-riot-id="' + esc(x) + '">' + esc(x) + "</button>";
      }).join("");
      chips.hidden = !list.length;
    }
    form.addEventListener("submit", function (e) { e.preventDefault(); search(input.value); });
    chips.addEventListener("click", function (e) {
      var b = e.target.closest ? e.target.closest("[data-riot-id]") : null;
      if (b) search(b.getAttribute("data-riot-id"));
    });
    renderChips();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
