"use strict";
/* NEXA Overlay 158-B: 실번들 연동 (152-B 프로토타입 승격)
   데이터: GET /api/overlay/v1/{tft,lol,silver-palace} 실번들만 사용한다.
   샘플 데이터는 제거됐다 — 번들이 없으면 빈 상태+재시도만 보인다.
   갱신: ETag/If-None-Match → 304면 localStorage 캐시 유지, 200이면 교체+저장,
   네트워크 오류면 캐시 폴백. 폴링 없음: 열 때 1회 + Alt+R/새로고침 버튼 명시 갱신만.
   규격: 360×520·가로 스크롤 0, 투명도 40~95%(Alt+↑/↓·슬라이더, 저장),
   Alt+X 토글·Alt+C 클릭 통과·Alt+1/2/3 위젯·Alt+S 검색·Alt+R 새로고침, 키보드 100%.
   포커스 규칙: 표시만으로 포커스를 빼앗지 않음, Esc 닫으면 반환,
   입력/IME 조합 중 단축키 가로채기 금지(Esc·Alt+X 제외), 숨김 시 inert. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MAX_RESULTS = 8;
const esc = (v) => String(v == null ? "" : v).replace(/&/g, "&amp;").replace(/</g, "&lt;")
  .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");

/* ---------- 게이트: 운영 미노출 ---------- */
const params = new URLSearchParams(location.search);
const gated = params.get("proto") === "146b";
const overlay = $("#overlay"), gate = $("#gate");
if (!gated) { gate.hidden = false; }

/* ---------- 실번들 엔드포인트 ---------- */
const GAMES = ["tft", "lol", "silver-palace"];
function apiBase() {
  const raw = params.get("apiBase") || window.NEXA_OVERLAY_API_BASE || "/api/overlay/v1";
  return /^(https?:\/\/|\/)/.test(raw) ? String(raw).replace(/\/$/, "") : "/api/overlay/v1";
}
const bundleUrl = (game) => apiBase() + "/" + game;
const BUNDLE_KEY = (game) => "nexa:overlay-bundle:v1:" + game;

/* localStorage 캐시: {etag, bundle, savedAt} — 304/오프라인 폴백의 단일 소스 */
function loadCachedBundle(game) {
  try {
    const raw = JSON.parse(localStorage.getItem(BUNDLE_KEY(game)) || "null");
    return raw && raw.bundle && raw.bundle.data ? raw : null;
  } catch { return null; }
}
function saveCachedBundle(game, etag, bundle) {
  try {
    localStorage.setItem(BUNDLE_KEY(game),
      JSON.stringify({ etag: etag || bundle.etag || null, bundle, savedAt: Date.now() }));
  } catch { /* 용량 초과 시 화면 상태만 유지 */ }
}

/* ---------- ETag/304 fetcher (152-B 계약 유지 + 캐시 초기값) ---------- */
function createEtagFetcher({ url, fetchImpl, store, initial }) {
  const doFetch = fetchImpl || ((...a) => fetch(...a));
  let cache = initial || null;
  return {
    get data() { return cache; },
    async refresh() {
      const etag = store ? store.get(url) : null;
      let res;
      try {
        res = await doFetch(url, {
          headers: etag ? { "If-None-Match": etag } : {},
          cache: "no-store",
        });
      } catch (err) {
        return { status: "error", data: cache, error: String(err) };
      }
      if (res.status === 304) return { status: "not-modified", data: cache };
      if (res.status !== 200) {
        return { status: "error", data: cache, error: "HTTP " + res.status };
      }
      cache = await res.json();
      const next = res.headers && res.headers.get ? res.headers.get("ETag") : null;
      if (store && next) store.set(url, next);
      return { status: "updated", data: cache, etag: next || cache.etag || null };
    },
  };
}

/* 게임별 상태: bundle(봉투) + source(live|cache|none) */
const state = {};
for (const game of GAMES) {
  const cached = loadCachedBundle(game);
  state[game] = {
    bundle: cached ? cached.bundle : null,
    source: cached ? "cache" : "none",
    fetcher: createEtagFetcher({
      url: bundleUrl(game),
      initial: cached ? cached.bundle : null,
      store: {
        get: () => (loadCachedBundle(game) || {}).etag || null,
        set: () => {}, /* 실제 저장은 refreshBundles가 봉투와 함께 수행 */
      },
    }),
  };
}
const dataOf = (game) => (state[game].bundle && state[game].bundle.data) || null;

async function refreshBundles() {
  if (!gated) return [];
  setStatus("데이터 새로고침 중…");
  const results = await Promise.all(GAMES.map(async (game) => {
    const r = await state[game].fetcher.refresh();
    if (r.status === "updated" && r.data) {
      state[game].bundle = r.data;
      state[game].source = "live";
      saveCachedBundle(game, r.etag, r.data);
    } else if (r.data) {
      state[game].bundle = r.data; /* 304/오류: 캐시 유지 */
      if (r.status === "not-modified") state[game].source = "live";
    }
    return { game, status: r.status };
  }));
  renderAll();
  const live = results.filter((r) => r.status !== "error").length;
  setStatus(live === GAMES.length ? "최신 데이터" :
    live ? "일부 캐시 사용 중" : "오프라인 — 캐시 사용 중");
  return results;
}

/* ---------- 초성 검색 (실버 실로스터) ---------- */
const CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
function choseongOf(text) {
  return [...text].map((ch) => {
    const code = ch.charCodeAt(0) - 0xac00;
    return code >= 0 && code <= 11171 ? CHOSEONG[Math.floor(code / 588)] : ch;
  }).join("");
}
function silverCharacters() {
  const d = dataOf("silver-palace");
  return d && Array.isArray(d.characters) ? d.characters : [];
}
function silverSearch(query, chars) {
  const list = chars || silverCharacters();
  const q = String(query || "").trim().replace(/\s+/g, "").toLowerCase();
  if (!q) return list.slice(0, MAX_RESULTS);
  return list.filter((c) => {
    const hay = [c.name, c.job, c.roleLabel, c.en].join(" ").replace(/\s+/g, "").toLowerCase();
    return hay.includes(q) || choseongOf(hay).includes(q);
  }).slice(0, MAX_RESULTS);
}
function renderSilver() {
  const chars = silverCharacters();
  const box = $("#silver-results");
  if (!chars.length) {
    box.innerHTML = `<li>실버 팰리스 번들을 아직 불러오지 못했어요. <span class="need">Alt+R로 다시 시도</span></li>`;
    return;
  }
  const rows = silverSearch($("#silver-q").value, chars);
  box.innerHTML = rows.length
    ? rows.map((c) => `<li><strong>${esc(c.name)}</strong> <span class="need">${esc(c.rarity)}성 · ${esc(c.roleLabel || c.job || "")} · 초성 ${esc(choseongOf(String(c.name).replace(/\s+/g, "")))}</span></li>`).join("")
    : `<li>결과 없음 (실로스터 ${chars.length}명 기준)</li>`;
  $("#silver-meta").textContent = bundleMeta("silver-palace", `캐릭터 ${chars.length}명`);
}
$("#silver-q").addEventListener("input", renderSilver);

/* ---------- TFT 피벗 (실번들 재료·완성템) ---------- */
const owned = new Set(); /* 보유 재료 key */
function tftPivots(data, ownedKeys) {
  const d = data || dataOf("tft");
  if (!d || !Array.isArray(d.items)) return [];
  const nameOf = Object.fromEntries((d.components || []).map((c) => [c.key, c.name]));
  const bag = [...(ownedKeys || owned)];
  return d.items.map((item) => {
    const rest = [...bag]; const missing = [];
    for (const need of [item.a, item.b]) {
      const i = rest.indexOf(need);
      if (i >= 0) rest.splice(i, 1); else missing.push(nameOf[need] || need);
    }
    return { name: item.name, use: item.why || "", missing };
  }).sort((x, y) => x.missing.length - y.missing.length || x.name.localeCompare(y.name, "ko"))
    .slice(0, MAX_RESULTS);
}
function renderTft() {
  const d = dataOf("tft");
  const chips = $("#tft-components");
  if (!d || !Array.isArray(d.components)) {
    chips.innerHTML = "";
    $("#tft-results").innerHTML = `<li>TFT 번들을 아직 불러오지 못했어요. <span class="need">Alt+R로 다시 시도</span></li>`;
    return;
  }
  chips.innerHTML = d.components.map((c) =>
    `<button type="button" class="chip" aria-pressed="${owned.has(c.key)}" data-comp="${esc(c.key)}">${esc(c.name)}</button>`).join("");
  $("#tft-results").innerHTML = tftPivots(d).map((r) =>
    `<li><strong>${esc(r.name)}</strong>${r.use ? " · " + esc(r.use) : ""}<br><span class="need">${
      r.missing.length ? "부족: " + esc(r.missing.join(", ")) : "지금 완성 가능"}</span></li>`).join("");
  $("#tft-meta").textContent = bundleMeta("tft", `완성템 ${d.items.length}종`);
}
$("#tft-components").addEventListener("keydown", (e) => {
  const chips = $$("#tft-components [data-comp]");
  const i = chips.indexOf(document.activeElement);
  if (i < 0) return;
  let next = null;
  if (e.key === "ArrowRight") next = (i + 1) % chips.length;
  else if (e.key === "ArrowLeft") next = (i - 1 + chips.length) % chips.length;
  else if (e.key === "Home") next = 0;
  else if (e.key === "End") next = chips.length - 1;
  if (next !== null) { e.preventDefault(); chips[next].focus(); }
});
$("#tft-components").addEventListener("click", (e) => {
  const btn = e.target.closest("[data-comp]"); if (!btn) return;
  const c = btn.dataset.comp;
  owned.has(c) ? owned.delete(c) : owned.add(c);
  renderTft();
  const again = $(`#tft-components [data-comp="${CSS.escape(c)}"]`);
  if (again) again.focus(); /* 재렌더 후 포커스 유지(키보드 연속 조작) */
});

/* ---------- LoL 증강 3택 (실번들 증강 티어·분류) ---------- */
const ROLE_CAT = { ad: "피해량", ap: "피해량", tank: "저항", support: "보조" };
const TIER_SCORE = { S: 50, A: 40, B: 30, C: 20, D: 10 };
function lolAugments() {
  const d = dataOf("lol");
  return d && Array.isArray(d.augments) ? d.augments : [];
}
function augmentScore(aug, role) {
  if (!aug) return 0;
  const cat = ROLE_CAT[role] || "";
  return (TIER_SCORE[aug.tier] || 0) + (cat && String(aug.cat || "").includes(cat) ? 8 : 0)
    + Math.min(5, Number(aug.pick) || 0);
}
function renderLol() {
  const augs = lolAugments();
  const picksBox = $("#lol-picks");
  if (!augs.length) {
    picksBox.innerHTML = "";
    $("#lol-verdict").textContent = "LoL 번들을 아직 불러오지 못했어요. Alt+R로 다시 시도하세요.";
    return;
  }
  if (!picksBox.children.length) {
    picksBox.innerHTML = [0, 1, 2].map((i) =>
      `<div class="pick"><label>${i + 1}번 증강<select data-pick="${i}">${
        augs.map((a, j) => `<option value="${j}"${j === i * 2 ? " selected" : ""}>${esc(a.name)}</option>`).join("")
      }</select></label><p class="score"></p></div>`).join("");
  }
  const role = $("#lol-role").value;
  const picks = $$("#lol-picks select").map((s) => augs[Number(s.value)]);
  const scores = picks.map((a) => augmentScore(a, role));
  const best = scores.indexOf(Math.max(...scores));
  $$("#lol-picks .pick").forEach((el, i) => {
    el.classList.toggle("is-best", i === best);
    $(".score", el).textContent = `${picks[i].grade} · ${picks[i].tier}티어 · ${picks[i].cat}`;
  });
  $("#lol-verdict").textContent = `추천: ${picks[best].name} (${picks[best].tier}티어 · ${picks[best].cat} — 실번들 기준)`;
  $("#lol-meta").textContent = bundleMeta("lol", `증강 ${augs.length}종`);
}
$("#lol-picks").addEventListener("change", renderLol);
$("#lol-role").addEventListener("change", renderLol);

function bundleMeta(game, extra) {
  const b = state[game].bundle;
  if (!b) return "";
  const src = state[game].source === "live" ? "실번들" : "캐시";
  return `${src} · 패치 ${b.patch_version || "-"} · ${extra}`;
}
function renderAll() { renderTft(); renderLol(); renderSilver(); }

/* ---------- 탭 / 토글 / 포커스 규칙 ---------- */
const TABS = ["tft", "lol", "silver"];
let lastFocused = null;
function setStatus(text) { $("#status").textContent = text; }
function selectTab(name, focusTab = false) {
  for (const t of TABS) {
    const tab = $(`#tab-${t}`), panel = $(`#panel-${t}`);
    const on = t === name;
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
    panel.hidden = !on;
  }
  if (focusTab) $(`#tab-${name}`).focus();
}
$$(".tabs [data-tab]").forEach((tab, i) => {
  tab.addEventListener("click", () => selectTab(tab.dataset.tab));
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
  overlay.inert = true;
  if (lastFocused && document.contains(lastFocused)) lastFocused.focus();
}
$("#btn-close").addEventListener("click", hideOverlay);
$("#btn-refresh").addEventListener("click", () => { refreshBundles(); });
$("#btn-passthrough").addEventListener("click", (e) => {
  const on = overlay.classList.toggle("is-passthrough");
  e.currentTarget.setAttribute("aria-pressed", String(on));
});
const OPACITY_MIN = 40, OPACITY_MAX = 95;
$("#opacity").addEventListener("input", (e) => setOpacity(Number(e.target.value)));
$("#lowspec").addEventListener("change", (e) => {
  overlay.classList.toggle("is-lowspec", e.target.checked);
  savePrefs({ lowspec: e.target.checked });
});
document.addEventListener("keydown", (e) => {
  if (!gated || e.isComposing) return;
  const typing = /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement?.tagName || "");
  if (e.key === "Escape" && !overlay.hidden) { hideOverlay(); return; }
  if (!e.altKey) return;
  const key = e.key.toLowerCase();
  if (typing && key !== "x") return;
  if (key === "x") { e.preventDefault(); overlay.hidden ? showOverlay(false) : hideOverlay(); }
  else if ((e.key === "ArrowUp" || e.key === "ArrowDown") && !overlay.hidden) {
    e.preventDefault();
    setOpacity(Number($("#opacity").value) + (e.key === "ArrowUp" ? 5 : -5));
  } else if (key === "r" && !overlay.hidden) {
    e.preventDefault(); refreshBundles();
  } else if (key === "s") {
    e.preventDefault();
    if (overlay.hidden) showOverlay(false);
    selectTab("silver");
    $("#silver-q").focus();
  } else if (["1", "2", "3"].includes(e.key)) {
    e.preventDefault();
    if (overlay.hidden) showOverlay(false);
    selectTab(TABS[Number(e.key) - 1]);
  } else if (key === "c" && !overlay.hidden) {
    e.preventDefault(); $("#btn-passthrough").click();
  }
});

/* ---------- 투명도/저사양 설정 저장 ---------- */
const PREF_KEY = "nexa:overlay-ui:v1";
function loadPrefs() {
  try { return JSON.parse(localStorage.getItem(PREF_KEY)) || {}; }
  catch { return {}; }
}
function savePrefs(patch) {
  try {
    localStorage.setItem(PREF_KEY, JSON.stringify({ ...loadPrefs(), ...patch }));
  } catch { /* 저장 실패 시 화면 상태만 유지 */ }
}
function setOpacity(v, announce = true) {
  const clamped = Math.min(OPACITY_MAX, Math.max(OPACITY_MIN, Math.round(v)));
  $("#opacity").value = String(clamped);
  overlay.style.setProperty("--nxo-opacity", String(clamped / 100));
  $("#opacity-value").textContent = clamped + "%";
  if (announce) {
    setStatus(clamped < 70 ? "투명도가 낮으면 글자 대비가 떨어질 수 있어요" : "");
  }
  savePrefs({ opacity: clamped });
  return clamped;
}

/* 초기: 캐시 즉시 렌더 → 실번들 1회 조건부 갱신 (폴링 없음) */
renderAll(); selectTab("tft");
{ const prefs = loadPrefs();
  if (typeof prefs.opacity === "number") setOpacity(prefs.opacity, false);
  if (prefs.lowspec) {
    $("#lowspec").checked = true;
    overlay.classList.add("is-lowspec");
  } }
if (gated) { showOverlay(false); refreshBundles(); }
else overlay.inert = true;

window.__NEXO_PROTO__ = { choseongOf, silverSearch, tftPivots, augmentScore, gated,
  OPACITY_MIN, OPACITY_MAX, createEtagFetcher, setOpacity, refreshBundles,
  bundleUrl, loadCachedBundle, saveCachedBundle, state };
