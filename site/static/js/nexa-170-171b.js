/* 170~171-B — 오버레이 미리보기(171-A 스펙) + 패치 델타 요약(실데이터) + 반영 체크(170-A 런북).
   날조 없음: 델타는 data/generated/meta-deltas.json 실측값만, 체크 항목은 완료 주장이 아닌
   검증 항목 목록이다. 오버레이는 웹 미리보기이며 실제 데스크톱 앱이 아니다. */
(function () {
  "use strict";

  /* 171-A (PR #312) 스펙 상수: 360×520 · Alt+X 표시/숨김 · Alt+C 클릭 통과 · 투명도 40~95%(기본 92) */
  var OVERLAY_SPEC = { width: 360, height: 520, opacityMin: 40, opacityMax: 95, opacityDefault: 92, storageKey: "nexa:overlay-ui:v1" };
  /* 170-A (PR #313) 마스터 병합 런북의 반영 검증 항목(완료 표시 아님) */
  var RELEASE_CHECKS = ["병합 순서·충돌 해소 확인", "빌드·테스트 검증", "데이터 재생성 확인", "운영 화면 반영 확인"];

  function clampOpacity(v) {
    var n = Math.round(Number(v));
    if (!isFinite(n)) return OVERLAY_SPEC.opacityDefault;
    return Math.min(OVERLAY_SPEC.opacityMax, Math.max(OVERLAY_SPEC.opacityMin, n));
  }

  function summarizeDeltas(d) {
    if (!d || typeof d !== "object") return null;
    var items = Array.isArray(d.changed_items) ? d.changed_items : [];
    return {
      generatedAt: typeof d.generated_at === "string" ? d.generated_at : "",
      hotfix: d.hotfix_detected === true,
      metaShift: d.meta_shift_detected === true,
      changedCount: items.length,
      top: items.slice(0, 3).map(function (it) {
        return { name: String(it.name || it.id || ""), summary: String(it.summary || ""), trend: String(it.trend || "same") };
      }).filter(function (it) { return it.name; })
    };
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { OVERLAY_SPEC: OVERLAY_SPEC, RELEASE_CHECKS: RELEASE_CHECKS, clampOpacity: clampOpacity, summarizeDeltas: summarizeDeltas };
    return;
  }
  if (typeof document === "undefined") return;
  var lang = document.documentElement.getAttribute("lang") || "";
  if (lang && lang.indexOf("ko") !== 0) return;
  if (!/^\/(ko\/?)?$/.test(location.pathname)) return; /* 홈에서만 */
  var footer = document.querySelector(".site-footer");
  if (!footer || document.querySelector(".nx170-wrap")) return;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }

  var wrap = el("section", "wrap nx170-wrap");
  wrap.setAttribute("aria-label", "오버레이 미리보기와 패치 델타");

  /* (1) 오버레이 미리보기 */
  var card1 = el("div", "nx170-card");
  card1.setAttribute("data-component", "OverlayPreview");
  card1.appendChild(el("h2", "nx170-title", "게임 오버레이 미리보기"));
  card1.appendChild(el("p", "nx170-sub", "데스크톱 오버레이(360×520) 웹 미리보기예요. Alt+X 표시/숨김, Alt+C 클릭 통과를 눌러보세요."));
  var stage = el("div", "nx170-stage");
  var win = el("div", "nx170-win");
  win.appendChild(el("p", "nx170-win-head", "NEXA 오버레이"));
  win.appendChild(el("p", "nx170-win-body", "추천 덱·챔피언 정보가 이 창에 표시돼요."));
  var badge = el("span", "nx170-badge", "클릭 통과 꺼짐");
  win.appendChild(badge);
  stage.appendChild(win);
  card1.appendChild(stage);
  var row = el("label", "nx170-row", "투명도 ");
  var slider = document.createElement("input");
  slider.type = "range"; slider.min = OVERLAY_SPEC.opacityMin; slider.max = OVERLAY_SPEC.opacityMax; slider.step = 1;
  slider.setAttribute("aria-label", "오버레이 투명도");
  var val = el("span", "nx170-val", "");
  row.appendChild(slider); row.appendChild(val);
  card1.appendChild(row);

  var saved = OVERLAY_SPEC.opacityDefault;
  try {
    var raw = localStorage.getItem(OVERLAY_SPEC.storageKey);
    if (raw) saved = clampOpacity(JSON.parse(raw).opacity);
  } catch (e) { /* 저장값 손상 시 기본값 */ }
  function applyOpacity(v, persist) {
    var o = clampOpacity(v);
    slider.value = o; val.textContent = o + "%";
    win.style.opacity = String(o / 100);
    if (persist) { try { localStorage.setItem(OVERLAY_SPEC.storageKey, JSON.stringify({ opacity: o })); } catch (e) {} }
  }
  applyOpacity(saved, false);
  slider.addEventListener("input", function () { applyOpacity(slider.value, true); });

  var clickThrough = false;
  document.addEventListener("keydown", function (e) {
    if (!e.altKey) return;
    var k = String(e.key || "").toLowerCase();
    if (k === "x") { win.hidden = !win.hidden; }
    if (k === "c") {
      clickThrough = !clickThrough;
      win.classList.toggle("nx170-passthrough", clickThrough);
      badge.textContent = clickThrough ? "클릭 통과 켜짐" : "클릭 통과 꺼짐";
    }
  });

  /* (2) 패치 델타 요약 + 반영 체크 */
  var card2 = el("div", "nx170-card");
  card2.setAttribute("data-component", "PatchDeltaSummary");
  card2.appendChild(el("h2", "nx170-title", "최근 패치·메타 변화"));
  var body = el("div", "nx170-delta", "불러오는 중…");
  card2.appendChild(body);
  var checks = el("ul", "nx170-checks");
  RELEASE_CHECKS.forEach(function (c) { checks.appendChild(el("li", "", "반영 체크 · " + c)); });
  card2.appendChild(checks);

  wrap.appendChild(card1); wrap.appendChild(card2);
  footer.parentNode.insertBefore(wrap, footer);

  fetch("../data/generated/meta-deltas.json", { credentials: "same-origin" })
    .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
    .then(function (d) {
      var s = summarizeDeltas(d);
      body.textContent = "";
      if (!s) { body.textContent = "변화 데이터를 불러오지 못했어요."; return; }
      var head = "변경 " + s.changedCount + "건" + (s.hotfix ? " · 핫픽스 감지" : "") + (s.metaShift ? " · 메타 변화 감지" : "");
      body.appendChild(el("p", "nx170-delta-head", head));
      if (s.generatedAt) body.appendChild(el("p", "nx170-sub", "기준 " + s.generatedAt.replace("T", " ").slice(0, 16)));
      var ul = el("ul", "nx170-delta-list");
      s.top.forEach(function (it) {
        ul.appendChild(el("li", "", it.name + (it.summary ? " — " + it.summary : "")));
      });
      body.appendChild(ul);
    })
    .catch(function () { body.textContent = "변화 데이터를 불러오지 못했어요."; });
})();
