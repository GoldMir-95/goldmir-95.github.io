/* 141-B·148-B 도구 15종 공통 ?s= 복원: [data-tool-content] 안 입력값을
   ?s=키.값~키.값 으로 동기화하고, 공유 링크 진입 시 복원 후 기존 계산기를
   다시 돌린다(input/change 재발행). 외부 전송 없음, 값 길이 상한 있음.
   필드 키: id/name 우선, 없으면 data-tc-* 속성명+순번(렌더러 산출물 계약).
   순수 코덱은 window.NEXA_TOOL_SHARE 로 노출해 테스트가 그대로 실행한다. */
(function () {
  "use strict";
  var MAX_LEN = 800, MAX_FIELDS = 120; /* 148-B: 메이플 보스 체크박스 등 40개 초과 도구 절단 방지 */

  function encodeState(state, keepEmpty) {
    var parts = [];
    Object.keys(state || {}).sort().forEach(function (k) {
      var v = state[k];
      /* 148-B: 기본값이 있는데 비운 상태도 복원돼야 하므로 keepEmpty면 빈값 토큰(k.) 유지 */
      if (v == null || (v === "" && !keepEmpty)) return;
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
  function fitsState(state) {
    var n = 0;
    Object.keys(state || {}).forEach(function (k) {
      n += encodeURIComponent(k).length + encodeURIComponent(String(state[k])).length + 2;
    });
    return n <= MAX_LEN;
  }
  var api = { encodeState: encodeState, decodeState: decodeState, fitsState: fitsState };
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
        /* 148-B: 체크박스·라디오는 value가 정체성 — DOM 순서가 바뀌어도 같은 항목 복원 */
        if ((type === "checkbox" || type === "radio") && el.value &&
            /^[a-zA-Z0-9_-]{1,32}$/.test(el.value) && el.value !== "on") {
          key = key + "-" + el.value;
        }
        seen[key] = (seen[key] || 0) + 1;
        out.push({ el: el, key: seen[key] > 1 ? key + "-" + seen[key] : key, type: type });
      });
    return out.slice(0, MAX_FIELDS);
  }
  function readField(f) {
    if (f.type === "checkbox" || f.type === "radio") return f.el.checked ? "1" : "0"; /* 148-B: 기본 체크를 끈 상태도 구분 */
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

  /* 148-B: 기본값은 HTML 초기값(defaultValue/defaultChecked/selected)에서 읽는다.
     복원 뒤에 캡처하면 공유값이 기본값이 돼 버리고, 동적 렌더 필드도 같은 규칙 적용. */
  function defaultOf(f) {
    if (f.type === "checkbox" || f.type === "radio") return f.el.defaultChecked ? "1" : "0";
    if (f.el.tagName === "SELECT") {
      var sel = null;
      Array.prototype.forEach.call(f.el.options, function (o) { if (o.defaultSelected) sel = o; });
      return sel ? sel.value : (f.el.options[0] ? f.el.options[0].value : "");
    }
    return f.el.defaultValue != null ? f.el.defaultValue : "";
  }
  /* 148-B: 버튼으로만 바뀌는 상태(TFT 재료 픽·인벤토리 스테퍼)도 직렬화 */
  function buttonState(root) {
    var st = {};
    Array.prototype.forEach.call(root.querySelectorAll("[data-tc-tft-side]"), function (b) {
      if (b.getAttribute("aria-pressed") === "true") {
        st["tft-" + b.getAttribute("data-tc-tft-side")] = b.getAttribute("data-key") || "";
      }
    });
    Array.prototype.forEach.call(root.querySelectorAll("[data-tc-inv-count]"), function (o) {
      var n = parseInt(o.textContent, 10);
      if (n > 0) st["inv-" + o.getAttribute("data-tc-inv-count")] = String(Math.min(n, 99));
    });
    return st;
  }
  function restoreButtons(root, restored) {
    var touched = false;
    ["a", "b"].forEach(function (side) {
      var want = restored["tft-" + side];
      if (!want) return;
      Array.prototype.forEach.call(
        root.querySelectorAll('[data-tc-tft-side="' + side + '"]'), function (b) {
          if (b.getAttribute("data-key") === want &&
              b.getAttribute("aria-pressed") !== "true") { b.click(); touched = true; }
        });
    });
    Object.keys(restored).forEach(function (k) {
      if (k.indexOf("inv-") !== 0) return;
      var item = k.slice(4), n = parseInt(restored[k], 10);
      if (!(n > 0)) return;
      var inc = root.querySelector('[data-tc-inv-inc="' + item + '"]');
      if (!inc) return;
      for (var i = 0; i < Math.min(n, 99); i++) inc.click();
      touched = true;
    });
    return touched;
  }
  function toast148(msg) {
    var el = document.querySelector(".tc-toast148");
    if (!el) {
      el = document.createElement("div");
      el.className = "tc-toast148";
      el.setAttribute("role", "status");
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._t148);
    el._t148 = setTimeout(function () { el.classList.remove("show"); }, 2400);
  }
  function copyText148(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; },
        function () { return copyFallback148(text); });
    }
    return Promise.resolve(copyFallback148(text));
  }
  function copyFallback148(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;opacity:0";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      ta.remove();
      return !!ok;
    } catch (e) { return false; }
  }

  function initRoot(root) {
    if (!fieldsOf(root).length &&
        !root.querySelector("[data-tc-tft-side],[data-tc-inv-count]")) return;

    /* 복원: ?s= 값이 실제 필드와 맞을 때만 적용하고 계산기를 다시 돌린다 */
    var restored = decodeState(new URLSearchParams(location.search).get("s") || "");
    var touched = [];
    fieldsOf(root).forEach(function (f) {
      if (Object.prototype.hasOwnProperty.call(restored, f.key) &&
          writeField(f, restored[f.key])) touched.push(f.el);
    });
    var btnTouched = restoreButtons(root, restored);
    touched.forEach(function (el) {
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    });
    if (touched.length || btnTouched) toast148("공유 링크의 입력값을 복원했습니다");

    var timer = null, overflow = false;
    function sync() {
      var state = buttonState(root);
      fieldsOf(root).forEach(function (f) {  /* 동적 렌더 필드도 매번 다시 스캔 */
        var v = readField(f);
        if (v !== defaultOf(f)) state[f.key] = v;
      });
      overflow = !fitsState(state);
      var enc = overflow ? "" : encodeState(state, true);
      var q = new URLSearchParams(location.search);
      if (enc) q.set("s", enc); else q.delete("s");
      history.replaceState(null, "",
        location.pathname + (q.toString() ? "?" + q : "") + location.hash);
      return !overflow;
    }
    /* 위임: 입력·버튼 클릭 모두 동기화 (픽·스테퍼·프리셋 버튼 포함) */
    ["input", "change", "click"].forEach(function (ev) {
      root.addEventListener(ev, function () {
        clearTimeout(timer); timer = setTimeout(sync, 250);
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
    btn.addEventListener("click", function () {
      var fits = sync();
      copyText148(location.href).then(function (ok) {
        btn.textContent = ok ? "링크 복사됨" : "복사 실패 — 주소창 링크를 복사하세요";
        toast148(!fits ? "입력이 길어 링크에 다 담기지 않았습니다"
          : ok ? "결과 링크를 복사했습니다. 다른 브라우저에서 열면 그대로 복원됩니다"
          : "복사가 막혔습니다. 주소창 링크를 복사하세요");
        setTimeout(function () { btn.textContent = "결과 링크 복사"; }, 1600);
      });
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
