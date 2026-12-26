/* 141-B 도구 15종 공통 ?s= 복원: [data-tool-content] 안 입력값을
   ?s=키.값~키.값 으로 동기화하고, 공유 링크 진입 시 복원 후 기존 계산기를
   다시 돌린다(input/change 재발행). 외부 전송 없음, 값 길이 상한 있음.
   필드 키: id/name 우선, 없으면 data-tc-* 속성명+순번(렌더러 산출물 계약).
   순수 코덱은 window.NEXA_TOOL_SHARE 로 노출해 테스트가 그대로 실행한다. */
(function () {
  "use strict";
  var MAX_LEN = 800, MAX_FIELDS = 40;

  function encodeState(state) {
    var parts = [];
    Object.keys(state || {}).sort().forEach(function (k) {
      var v = state[k];
      if (v === "" || v == null) return;
      parts.push(encodeURIComponent(k) + "." + encodeURIComponent(String(v)));
    });
    var out = parts.join("~");
    return out.length > MAX_LEN ? "" : out;
  }
  function decodeState(text) {
    var out = {};
    if (!text || String(text).length > MAX_LEN) return out;
    String(text).split("~").slice(0, MAX_FIELDS).forEach(function (tok) {
      var dot = tok.indexOf(".");
      if (dot <= 0) return;
      try {
        var k = decodeURIComponent(tok.slice(0, dot));
        if (/^[a-zA-Z0-9_-]{1,64}$/.test(k)) out[k] = decodeURIComponent(tok.slice(dot + 1));
      } catch (e) { /* 깨진 토큰은 버린다 */ }
    });
    return out;
  }
  var api = { encodeState: encodeState, decodeState: decodeState };
  if (typeof window !== "undefined") window.NEXA_TOOL_SHARE = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof document === "undefined" || !document.querySelectorAll) return;
  if (window.__nexaToolShare141) return;
  window.__nexaToolShare141 = true;

  function fieldsOf(root) {
    var seen = {}, out = [];
    Array.prototype.forEach.call(
      root.querySelectorAll("input,select,textarea"), function (el) {
        var type = (el.getAttribute("type") || "").toLowerCase();
        if (["password", "file", "hidden", "submit", "button"].indexOf(type) >= 0) return;
        var key = el.id || el.getAttribute("name") || "";
        if (!key) {
          for (var i = 0; i < el.attributes.length; i++) {
            if (el.attributes[i].name.indexOf("data-tc-") === 0) {
              key = el.attributes[i].name.slice(8); break;
            }
          }
        }
        if (!key) return;
        seen[key] = (seen[key] || 0) + 1;
        out.push({ el: el, key: seen[key] > 1 ? key + "-" + seen[key] : key, type: type });
      });
    return out.slice(0, MAX_FIELDS);
  }
  function readField(f) {
    if (f.type === "checkbox" || f.type === "radio") return f.el.checked ? "1" : "";
    return f.el.value;
  }
  function writeField(f, v) {
    if (f.type === "checkbox" || f.type === "radio") { f.el.checked = v === "1"; return true; }
    if (f.el.tagName === "SELECT") {
      var ok = Array.prototype.some.call(f.el.options, function (o) { return o.value === v; });
      if (!ok) return false;
    }
    f.el.value = v;
    return true;
  }

  function initRoot(root) {
    var fields = fieldsOf(root);
    if (!fields.length) return;
    var defaults = {};
    fields.forEach(function (f) { defaults[f.key] = readField(f); });

    /* 복원: ?s= 값이 실제 필드와 맞을 때만 적용하고 계산기를 다시 돌린다 */
    var restored = decodeState(new URLSearchParams(location.search).get("s") || "");
    var touched = [];
    fields.forEach(function (f) {
      if (Object.prototype.hasOwnProperty.call(restored, f.key) &&
          writeField(f, restored[f.key])) touched.push(f.el);
    });
    touched.forEach(function (el) {
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    });

    var timer = null;
    function sync() {
      var state = {};
      fields.forEach(function (f) {
        var v = readField(f);
        if (v !== defaults[f.key]) state[f.key] = v;
      });
      var enc = encodeState(state);
      var q = new URLSearchParams(location.search);
      if (enc) q.set("s", enc); else q.delete("s");
      history.replaceState(null, "",
        location.pathname + (q.toString() ? "?" + q : "") + location.hash);
    }
    fields.forEach(function (f) {
      ["input", "change"].forEach(function (ev) {
        f.el.addEventListener(ev, function () {
          clearTimeout(timer); timer = setTimeout(sync, 250);
        });
      });
    });

    /* 결과 링크 복사 버튼: 기존 .tc-share-bar 가 있으면 그 안에, 없으면 결과 뒤에 */
    var bar = root.querySelector(".tc-share-bar");
    if (!bar) {
      var result = root.querySelector(".tc-result");
      if (!result) return;
      bar = document.createElement("div");
      bar.className = "tc-share-bar";
      result.parentNode.insertBefore(bar, result.nextSibling);
    }
    if (bar.querySelector(".tc-share-link141")) return;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "tc-btn tc-share-link141";
    btn.textContent = "결과 링크 복사";
    btn.setAttribute("aria-live", "polite");
    btn.addEventListener("click", function () {
      sync();
      var url = location.href;
      function done(ok) {
        btn.textContent = ok ? "링크 복사됨" : "복사 실패 — 주소창 링크를 복사하세요";
        setTimeout(function () { btn.textContent = "결과 링크 복사"; }, 1600);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () { done(true); },
          function () { done(false); });
      } else done(false);
    });
    bar.appendChild(btn);
  }

  function init() {
    Array.prototype.forEach.call(
      document.querySelectorAll("[data-tool-content]"), initRoot);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else init();
})();
