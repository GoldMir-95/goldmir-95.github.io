"use strict";
/* NEXA Overlay 146-B (overlay-app/ui, prototypes/overlay 이관·보강)
   규격: 360×520·가로 스크롤 0, 투명도 40~95%, 위젯 3종(TFT 피벗/LoL 3택/실버 초성),
   Alt+X 토글·Alt+C 클릭 통과·Alt+1/2/3 위젯, 키보드 100%(탭 ←/→/Home/End 포함).
   범위: 정적 프로토타입만. 실제 데스크톱 앱/인게임 연동/네트워크 요청 없음.
   포커스 충돌 방지 규칙 (구현 기준):
   1) 오버레이를 "표시"하는 것만으로 포커스를 빼앗지 않는다 (게임 입력 유지).
   2) Esc로 닫으면 열기 전 포커스 요소로 반환한다.
   3) 입력 필드 타이핑 중/IME 조합 중(isComposing)에는 단축키를 가로채지 않는다 (Esc 제외).
   4) Alt 조합 단축키만 사용해 WASD/QWER 등 게임 키와 충돌하지 않는다.
   5) 숨김 상태에서는 inert로 탭 순서에서 완전히 제외한다.
   저사양: 폴링/rAF 루프 없음, 이벤트 기반 렌더만, 목록 렌더 상한 8개. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MAX_RESULTS = 8;

/* ---------- 게이트: 운영 미노출 ---------- */
const gated = new URLSearchParams(location.search).get("proto") === "146b";
const overlay = $("#overlay"), gate = $("#gate");
if (!gated) { gate.hidden = false; }

/* ---------- 샘플 데이터 (실데이터 아님을 UI에 표기) ---------- */
const COMPONENTS = ["B.F. 대검","곡궁","쇠사슬 조끼","음전자 망토","쓸데없이 큰 지팡이","여신의 눈물","거인의 허리띠","연습용 장갑","뒤집개"];
const TFT_ITEMS = [ // [완성템, 재료1, 재료2, 용도]
  ["무한의 대검","B.F. 대검","연습용 장갑","AD 캐리"],["구인수의 격노검","곡궁","쓸데없이 큰 지팡이","공속 캐리"],
  ["가고일 돌갑옷","쇠사슬 조끼","음전자 망토","탱커"],["보석 건틀릿","쓸데없이 큰 지팡이","연습용 장갑","AP 캐리"],
  ["푸른 파수꾼","여신의 눈물","여신의 눈물","마나"],["워모그의 갑옷","거인의 허리띠","거인의 허리띠","체력 탱커"],
  ["최후의 속삭임","곡궁","연습용 장갑","방관"],["수은","음전자 망토","연습용 장갑","군중제어 면역"],
  ["쇼진의 창","B.F. 대검","여신의 눈물","AD 마나"],["태양불꽃 망토","쇠사슬 조끼","거인의 허리띠","전열"],
];
const AUGMENTS = [ // [이름, 등급, 역할별 점수]
  ["공격 속도 강화","실버",{ad:8,ap:3,tank:2,support:3}],["주문력 폭발","골드",{ad:2,ap:9,tank:2,support:4}],
  ["단단한 피부","실버",{ad:3,ap:3,tank:9,support:5}],["회복 파동","골드",{ad:4,ap:5,tank:5,support:9}],
  ["치명타 집중","프리즘",{ad:10,ap:1,tank:1,support:1}],["마나 순환","실버",{ad:4,ap:8,tank:3,support:7}],
];
const SILVER_SAMPLE = [ // 실버 팰리스 실로스터 아님 — 초성 검색 검증용 샘플
  ["실버 기사","전열 · 샘플"],["팰리스 마법사","후열 · 샘플"],["검은 검사","근접 · 샘플"],
  ["은빛 궁수","원거리 · 샘플"],["성벽 수호자","탱커 · 샘플"],["달빛 사제","힐러 · 샘플"],
];

/* ---------- 초성 검색 ---------- */
const CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
function choseongOf(text) {
  return [...text].map((ch) => {
    const code = ch.charCodeAt(0) - 0xac00;
    return code >= 0 && code <= 11171 ? CHOSEONG[Math.floor(code / 588)] : ch;
  }).join("");
}
function silverSearch(query) {
  const q = query.trim().replace(/\s+/g, "");
  if (!q) return SILVER_SAMPLE.slice(0, MAX_RESULTS);
  return SILVER_SAMPLE.filter(([name]) => {
    const flat = name.replace(/\s+/g, "");
    return flat.includes(q) || choseongOf(flat).includes(q);
  }).slice(0, MAX_RESULTS);
}

/* ---------- TFT 피벗 ---------- */
const owned = new Set();
function tftPivots() {
  const bag = [...owned];
  return TFT_ITEMS.map(([name, a, b, use]) => {
    const rest = [...bag]; const missing = [];
    for (const need of [a, b]) {
      const i = rest.indexOf(need);
      if (i >= 0) rest.splice(i, 1); else missing.push(need);
    }
    return { name, use, missing };
  }).sort((x, y) => x.missing.length - y.missing.length || x.name.localeCompare(y.name, "ko"))
    .slice(0, MAX_RESULTS);
}
function renderTft() {
  $("#tft-results").innerHTML = tftPivots().map((r) =>
    `<li><strong>${r.name}</strong> · ${r.use}<br><span class="need">${
      r.missing.length ? "부족: " + r.missing.join(", ") : "지금 완성 가능"}</span></li>`).join("");
}
$("#tft-components").innerHTML = COMPONENTS.map((c) =>
  `<button type="button" class="chip" aria-pressed="false" data-comp="${c}">${c}</button>`).join("");
$("#tft-components").addEventListener("click", (e) => {
  const btn = e.target.closest("[data-comp]"); if (!btn) return;
  const c = btn.dataset.comp;
  owned.has(c) ? owned.delete(c) : owned.add(c);
  btn.setAttribute("aria-pressed", String(owned.has(c)));
  renderTft();
});

/* ---------- LoL 증강 3택 ---------- */
function renderLol() {
  const role = $("#lol-role").value;
  const picks = $$("#lol-picks select").map((s) => AUGMENTS[Number(s.value)]);
  const scores = picks.map((a) => a[2][role]);
  const best = scores.indexOf(Math.max(...scores));
  $$("#lol-picks .pick").forEach((el, i) => {
    el.classList.toggle("is-best", i === best);
    $(".score", el).textContent = `${picks[i][1]} · 적합도 ${scores[i]}`;
  });
  $("#lol-verdict").textContent = `추천: ${picks[best][0]} (역할 적합도 ${scores[best]}점, 샘플 기준)`;
}
$("#lol-picks").innerHTML = [0, 1, 2].map((i) =>
  `<div class="pick"><label>${i + 1}번 증강<select data-pick="${i}">${
    AUGMENTS.map((a, j) => `<option value="${j}"${j === i * 2 ? " selected" : ""}>${a[0]}</option>`).join("")
  }</select></label><p class="score"></p></div>`).join("");
$("#lol-picks").addEventListener("change", renderLol);
$("#lol-role").addEventListener("change", renderLol);

/* ---------- 실버 팰리스 ---------- */
function renderSilver() {
  const rows = silverSearch($("#silver-q").value);
  $("#silver-results").innerHTML = rows.length
    ? rows.map(([n, d]) => `<li><strong>${n}</strong> <span class="need">${d} · 초성 ${choseongOf(n.replace(/\s+/g, ""))}</span></li>`).join("")
    : `<li>결과 없음 (샘플 ${SILVER_SAMPLE.length}건 기준)</li>`;
}
$("#silver-q").addEventListener("input", renderSilver);

/* ---------- 탭 / 토글 / 포커스 규칙 ---------- */
const TABS = ["tft", "lol", "silver"];
let lastFocused = null;
function selectTab(name, focusTab = false) {
  for (const t of TABS) {
    const tab = $(`#tab-${t}`), panel = $(`#panel-${t}`);
    const on = t === name;
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
    panel.hidden = !on;
  }
  if (focusTab) $(`#tab-${name}`).focus();
  $("#status").textContent = { tft: "TFT 피벗", lol: "LoL 증강", silver: "초성 검색" }[name];
}
$$(".tabs [data-tab]").forEach((tab, i) => {
  tab.addEventListener("click", () => selectTab(tab.dataset.tab));
  // 키보드 100%: 탭 목록에서 ←/→/Home/End 로 이동(roving tabindex)
  tab.addEventListener("keydown", (e) => {
    let next = null;
    if (e.key === "ArrowRight") next = (i + 1) % TABS.length;
    else if (e.key === "ArrowLeft") next = (i - 1 + TABS.length) % TABS.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = TABS.length - 1;
    if (next !== null) { e.preventDefault(); selectTab(TABS[next], true); }
  });
});

function showOverlay(stealFocus) {
  lastFocused = document.activeElement;
  overlay.hidden = false;
  overlay.inert = false;
  if (stealFocus) $(".tabs [aria-selected='true']").focus();
}
function hideOverlay() {
  overlay.hidden = true;
  overlay.inert = true; // 숨김 시 탭 순서 제외
  if (lastFocused && document.contains(lastFocused)) lastFocused.focus();
}
$("#btn-close").addEventListener("click", hideOverlay);
$("#btn-passthrough").addEventListener("click", (e) => {
  const on = overlay.classList.toggle("is-passthrough");
  e.currentTarget.setAttribute("aria-pressed", String(on));
});
const OPACITY_MIN = 40, OPACITY_MAX = 95; // 투명도 허용 범위(%)
$("#opacity").addEventListener("input", (e) => {
  const v = Math.min(OPACITY_MAX, Math.max(OPACITY_MIN, Number(e.target.value)));
  overlay.style.setProperty("--nxo-opacity", String(v / 100));
  $("#opacity-value").textContent = v + "%";
  // 낮은 불투명도에서는 밝은 게임 화면 위 대비 4.5:1 보장이 어려움 안내
  $("#status").textContent = v < 70 ? "투명도가 낮으면 글자 대비가 떨어질 수 있어요" : "";
});
$("#lowspec").addEventListener("change", (e) =>
  overlay.classList.toggle("is-lowspec", e.target.checked));

document.addEventListener("keydown", (e) => {
  if (!gated || e.isComposing) return;               // IME 조합 중 가로채기 금지
  const typing = /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement?.tagName || "");
  if (e.key === "Escape" && !overlay.hidden) { hideOverlay(); return; }
  if (!e.altKey) return;                              // Alt 조합만: 게임 키 무충돌
  const key = e.key.toLowerCase();
  if (typing && key !== "x") return;                  // 입력 중 탭 단축키 금지(토글만 허용)
  if (key === "x") { e.preventDefault(); overlay.hidden ? showOverlay(false) : hideOverlay(); }
  else if (["1", "2", "3"].includes(e.key)) {
    e.preventDefault();
    if (overlay.hidden) showOverlay(false);
    selectTab(TABS[Number(e.key) - 1]);
  } else if (key === "c" && !overlay.hidden) {
    e.preventDefault(); $("#btn-passthrough").click();
  }
});

/* 초기 렌더 (이벤트 기반, 폴링 없음) */
renderTft(); renderLol(); renderSilver(); selectTab("tft");
if (gated) showOverlay(false); // 게이트 통과 시에도 포커스는 빼앗지 않음
else overlay.inert = true;

/* 테스트/검증용 순수 함수 노출 (네트워크·연동 없음) */
window.__NEXO_PROTO__ = { choseongOf, silverSearch, tftPivots, gated, OPACITY_MIN, OPACITY_MAX };
