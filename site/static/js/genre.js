/* NEXA — 홈 장르 필터 (의존성 없음)
   홈(/{lang}/)의 '전체 · 장르…' 탭을 누르면 같은 화면에서 게임 카드를 바로 걸러 줍니다.
   ?genre=battle 같은 주소로 들어와도 그 장르로 열립니다(상단 드롭다운의 '전체 보기' 링크). */
(function () {
  "use strict";

  var tabs = document.querySelectorAll("[data-genre-filter]");
  var cards = document.querySelectorAll("[data-genre-card]");
  if (!tabs.length || !cards.length) return;

  var blocks = document.querySelectorAll("[data-genre-group]");
  var live = null;
  try {
    live = document.createElement("p");
    live.className = "visually-hidden";
    live.setAttribute("aria-live", "polite");
    live.setAttribute("data-genre-live", "");
    if (tabs[0].parentNode) tabs[0].parentNode.appendChild(live);
  } catch (error) { live = null; }

  var select = function (genre, revealTab) {
    var shown = 0;
    var i;
    for (i = 0; i < cards.length; i++) {
      var card = cards[i];
      var match = genre === "all" || card.getAttribute("data-genre") === genre;
      card.hidden = !match;
      if (match) shown++;
    }
    for (i = 0; i < tabs.length; i++) {
      var on = tabs[i].getAttribute("data-genre-filter") === genre;
      tabs[i].setAttribute("aria-selected", on ? "true" : "false");
    }
    for (i = 0; i < blocks.length; i++) {
      var block = blocks[i];
      var inside = block.querySelectorAll("[data-genre-card]");
      var left = 0;
      for (var j = 0; j < inside.length; j++) if (!inside[j].hidden) left++;
      block.hidden = left === 0;
    }
    var blocksWrap = document.querySelector("[data-genre-blocks]");
    if (blocksWrap && blocksWrap.setAttribute) {
      if (genre === "all") {
        if (blocksWrap.removeAttribute) blocksWrap.removeAttribute("data-fold-filtered");
      } else {
        blocksWrap.setAttribute("data-fold-filtered", "true");
      }
    }
    var foldBar = document.querySelector('[data-fold-bar="games"]');
    if (foldBar) foldBar.hidden = (genre !== "all");
    if (live) {
      var label = genre;
      for (var k = 0; k < tabs.length; k++) {
        if (tabs[k].getAttribute("data-genre-filter") === genre) {
          label = (tabs[k].textContent || genre).replace(/\s*\d+\s*$/, "").trim();
          /* 탭을 '누른' 때만 그 탭을 가로 스트립 안으로 드러냅니다. 첫 로드는 세로로
             페이지 전체를 끌어내려(load 시 자동 스크롤) 홈이 중간에서 열린 것처럼 보였습니다. */
          if (revealTab && tabs[k].scrollIntoView) {
            try { tabs[k].scrollIntoView({ block: "nearest", inline: "nearest" }); } catch (e) {}
          }
        }
      }
      live.textContent = label + " · " + shown;
    }
    return shown;
  };

  var apply = function (genre, remember) {
    select(genre, remember);
    if (!remember) return;
    try {
      var url = new URL(window.location.href);
      if (genre === "all") url.searchParams.delete("genre");
      else url.searchParams.set("genre", genre);
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (error) {
      /* 주소를 못 바꿔도 필터는 그대로 동작합니다. */
    }
  };

  var valid = function (genre) {
    for (var i = 0; i < tabs.length; i++) {
      if (tabs[i].getAttribute("data-genre-filter") === genre) return true;
    }
    return false;
  };

  for (var i = 0; i < tabs.length; i++) {
    (function (tab) {
      tab.addEventListener("click", function () {
        apply(tab.getAttribute("data-genre-filter") || "all", true);
      });
    })(tabs[i]);
  }

  var initial = "all";
  try {
    var asked = new URLSearchParams(window.location.search).get("genre");
    if (asked && valid(asked)) initial = asked;
  } catch (error) {
    /* URLSearchParams 가 없는 환경이면 전체로 시작합니다. */
  }
  apply(initial, false);
})();
