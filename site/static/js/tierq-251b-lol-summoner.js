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
  function resultHtml(data) {
    if (!data || data.configured === false) {
      return '<p class="t251b-msg">Riot API 키 연결 준비 중이에요. 연결되면 소환사 레벨·랭크가 바로 표시됩니다.</p>';
    }
    var name = (data.riot_id && data.riot_id.display) || "";
    var level = data.summoner && data.summoner.level != null ? "레벨 " + esc(data.summoner.level) : "레벨 정보 없음";
    return '<div class="t251b-card"><div class="t251b-who"><b>' + esc(name) + "</b><span>" + level +
      '</span></div><div class="t251b-leagues">' +
      leagueHtml(data.leagues, "RANKED_SOLO_5x5") + leagueHtml(data.leagues, "RANKED_FLEX_SR") +
      "</div></div>";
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
    window.__TIERQ250B__ = { parseRiotId: parseRiotId, winRate: winRate, queueLabel: queueLabel, resultHtml: resultHtml, errorHtml: errorHtml, API: API };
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
