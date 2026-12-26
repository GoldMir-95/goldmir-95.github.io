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
    /* ---- 138-B(3) 홈 오늘의 게이머 루틴 슬림 스트립 (1줄, 기존 4섹션 위) ---- */
    try {
      var home = document.querySelector(".nh-home");
      if (home && !document.querySelector(".nx138-routine")) {
        var now = new Date(); now.setHours(0, 0, 0, 0);
        var coupons = [];
        if (window.NEXA_CODES && Array.isArray(window.NEXA_CODES.active)) {
          coupons = window.NEXA_CODES.active.filter(function (c) {
            var end = c.expireDate || c.ends; if (!end) return false;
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
                return '<button type="button" class="nx138-chip nx138-coupon" data-code="' + esc(c.code)
                  + '" aria-label="' + esc(c.label + " 쿠폰 " + c.code + " 복사") + '">'
                  + esc(c.label) + " <code>" + esc(c.code) + "</code> <em>D-" + c._dday + "</em></button>";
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
        var D = dataEl ? JSON.parse(dataEl.textContent) : null;
        var cmp = document.querySelector(".cmp-card");
        if (D && cmp && !cmp.querySelector(".nx138-favpin")) {
          var favs = lsGet("nexa:lol:roster-fav:v1", []);
          var byId = {}; (D.champs || []).forEach(function (c) { byId[c.id] = c; });
          var pin = document.createElement("div");
          pin.className = "nx138-favpin"; pin.setAttribute("data-component", "LolFavQuickPick");
          pin.innerHTML = "<b>★ 빠른선택</b>" + (favs.filter(function (id) { return byId[id]; }).length
            ? favs.filter(function (id) { return byId[id]; }).slice(0, 8).map(function (id) {
                return '<button type="button" class="nx138-chip" data-fav="' + esc(id) + '">★ '
                  + esc(byId[id].name) + "</button>";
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
          var fields = [["pl-aug", "증강"], ["pl-shield", "방패"], ["pl-w1", "주무기"],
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

    /* ---- 138-B(2)+139-B TFT: 아이템 피벗 + 덱 공유 카드 ---- */
    try {
      if (game === "tft") {
        var tEl = document.getElementById("tft-data");
        var T = tEl ? JSON.parse(tEl.textContent) : null;
        var rows = document.getElementById("deck-rows");
        if (T && rows && !document.querySelector(".nx138-pivot")) {
          var recipes = {};
          (T.items || []).forEach(function (it) { recipes[it.n] = [it.a, it.b]; });
          var deckItems = function (d) {
            var set = {};
            (d.units || []).forEach(function (u) {
              (u.items || []).forEach(function (n) { set[n] = true; });
            });
            return Object.keys(set);
          };
          var pivotRank = function (picked) {
            return (T.decks || []).filter(function (d) { return d.tier === "S" || d.tier === "A"; })
              .map(function (d) {
                var items = deckItems(d);
                var hit = picked.filter(function (p) {
                  return items.indexOf(p) >= 0 || items.some(function (n) {
                    return (recipes[n] || []).indexOf(p) >= 0;
                  });
                });
                return { deck: d, hit: hit, avg: parseFloat(d.stats && d.stats.avg) || 99 };
              }).filter(function (r) { return r.hit.length; })
              .sort(function (a, b) { return b.hit.length - a.hit.length || a.avg - b.avg; });
          };
          window.__NX138__ = { pivotRank: pivotRank };
          var allNames = (T.components || []).map(function (c) { return c.n; })
            .concat((T.items || []).map(function (i) { return i.n; }));
          var picked = [];
          var panel = document.createElement("div");
          panel.className = "nx138-pivot"; panel.setAttribute("data-component", "TftItemPivot");
          panel.innerHTML = '<button type="button" class="nx138-chip nx138-pivot-toggle" aria-expanded="false">'
            + "아이템 피벗 · 보유 아이템으로 덱 찾기</button>"
            + '<div class="nx138-pivot-body" hidden>'
            + '<p class="nx138-note">재료·완성 아이템 1~3개를 고르면 맞는 S/A 덱을 일치 개수·평균 등수 순으로 보여줘요.</p>'
            + '<div class="nx138-pivot-chips" role="group" aria-label="보유 아이템 선택">'
            + allNames.map(function (n) {
                return '<button type="button" class="nx138-chip" data-item="' + esc(n)
                  + '" aria-pressed="false">' + esc(n) + "</button>";
              }).join("") + "</div>"
            + '<div class="nx138-pivot-out" aria-live="polite"></div></div>';
          rows.parentNode.insertBefore(panel, rows);
          var body = panel.querySelector(".nx138-pivot-body");
          panel.querySelector(".nx138-pivot-toggle").addEventListener("click", function () {
            var open = body.hidden; body.hidden = !open;
            this.setAttribute("aria-expanded", String(open));
          });
          var renderPivot = function () {
            var out = panel.querySelector(".nx138-pivot-out");
            if (!picked.length) { out.innerHTML = ""; return; }
            var ranked = pivotRank(picked);
            out.innerHTML = ranked.length ? ranked.map(function (r) {
              return '<button type="button" class="nx138-pivot-row" data-deck="' + esc(r.deck.id) + '">'
                + "<b>" + esc(r.deck.tier) + " · " + esc(r.deck.name) + "</b>"
                + "<span>일치 " + r.hit.length + " · 평균 " + esc(r.deck.stats.avg) + "등</span>"
                + "<span>" + deckItems(r.deck).map(function (n) {
                    return r.hit.indexOf(n) >= 0 || picked.some(function (p) {
                      return (recipes[n] || []).indexOf(p) >= 0;
                    }) ? "<mark>" + esc(n) + "</mark>" : esc(n);
                  }).join(" · ") + "</span></button>";
            }).join("") : '<p class="nx138-note">맞는 S/A 덱이 없어요. 다른 아이템을 골라 보세요.</p>';
            out.querySelectorAll("[data-deck]").forEach(function (b) {
              b.addEventListener("click", function () {
                if (typeof window.openDeck === "function") window.openDeck(b.getAttribute("data-deck"));
              });
            });
          };
          panel.querySelectorAll("[data-item]").forEach(function (b) {
            b.addEventListener("click", function () {
              var n = b.getAttribute("data-item"), i = picked.indexOf(n);
              if (i >= 0) picked.splice(i, 1);
              else if (picked.length < 3) picked.push(n);
              else { toast("최대 3개까지 고를 수 있어요"); return; }
              b.setAttribute("aria-pressed", String(picked.indexOf(n) >= 0));
              renderPivot();
            });
          });
          /* 덱 공유 카드: 모달에 복사/공유 버튼 주입 (개인정보 제외, 덱·배치·링크만) */
          var modalBox = document.getElementById("modal-box");
          var injectShare = function () {
            if (!modalBox || modalBox.querySelector(".nx138-share")) return;
            var title = modalBox.querySelector("#m-title");
            if (!title) return;
            var deck = (T.decks || []).filter(function (d) { return d.name === title.textContent.trim(); })[0];
            if (!deck) return;
            var btn = document.createElement("button");
            btn.type = "button"; btn.className = "nx138-share"; btn.textContent = "덱 카드 공유";
            btn.addEventListener("click", function () {
              var url = location.origin + location.pathname + "#deck-" + deck.id;
              var text = "[NEXA TFT] " + deck.tier + "티어 " + deck.name + "\n시너지: "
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
