/* NEXA 공통 이미지 시스템 (NEXA Image System, NXS) v1.1.0
 * 2026-12-17 · 업무 016-A / 2026-12-18 · 업무 018-B
 *  - v1.1.0: hueOf() 가 CSS 변수(var(--el-*))를 실제 색으로 읽어 속성별 색이 폴백되지 않게 함.
 *            커버 슬롯([data-cover-slot]) 실패 시 자체 제작 대체 타일(.cover-fallback)로 전환(coverFail).
 *            홈·게임 카드·도구 카드·검색 결과 썸네일까지 커버 슬롯을 확대.
 *
 * 목적
 *  - 게임 이미지의 "출처·사용 조건"과 "화면 표현"을 분리한다.
 *    · 사용 허가가 확인된 자산은 NXS.media() 로 실제 <img> 를 쓴다. (width/height, lazy, async, onerror)
 *    · 허가가 없거나 미확인인 게임은 NXS.portrait() 로 자체 제작 SVG 초상을 쓴다.
 *      (속성·역할·타입 = 색/문양, 실루엣 변형 + 이름 첫 글자 → 같은 게임 캐릭터끼리도 구분된다)
 *  - 이미지가 깨져도 레이아웃이 무너지지 않도록, 모든 미디어 박스에는 초상이 미리 깔린다.
 *  - 선언적으로 쓸 수 있게 data-* 속성만으로 초상을 붙일 수 있다:
 *      <span data-nxs-portrait data-nxs-name="히유키" data-nxs-el="glacio" data-nxs-role="dps"></span>
 *    (NXS.bind() 가 DOMContentLoaded 에 채운다)
 *
 * 이미지 사용 조건의 단일 출처는 data/image-registry.json 이고, 이 파일은 렌더러다.
 * 두 파일의 정합성은 tests/verify_images.py 가 검사한다.
 */
(function (global) {
  "use strict";

  var VERSION = "1.1.0";
  var NS = "http://www.w3.org/2000/svg";
  var uid = 0;
  var PORTRAIT_ID_TOKEN = "@@nxsid@@";
  var failed = 0;
  var cache = Object.create(null);

  /* ---------------- 유틸 ---------------- */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // 263-B: 초상 aria-label 단어는 페이지 언어(documentElement.lang)로 분기
  function portraitWord() {
    var lang = "";
    try {
      var doc = global && global.document;
      lang = String((doc && doc.documentElement && doc.documentElement.lang) || "ko").toLowerCase();
    } catch (e) {}
    return lang.indexOf("zh") === 0 ? "肖像"
      : lang.indexOf("en") === 0 ? "portrait"
      : "초상";
  }

  function hash(str) {
    var h = 2166136261;
    str = String(str == null ? "" : str);
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = (h * 16777619) >>> 0;
    }
    return h >>> 0;
  }

  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }

  // CSS 변수(var(--el-pyro)) 기본값(다크 기준). DOM 이 없거나 변수를 읽지 못해도 색이 폴백되지 않게 한다.
  var TOKEN_COLORS = {
    "--el-pyro": "#ff7a5c", "--el-hydro": "#4fb6f2", "--el-dendro": "#8fd14f",
    "--el-electro": "#b18cff", "--el-cryo": "#86e0f2", "--el-geo": "#e8b95c", "--el-anemo": "#6fe0bf",
    "--gold": "#ffd166", "--accent": "#ff2e63", "--cyan": "#4cc9f0", "--green": "#34d399", "--violet": "#a78bfa"
  };
  // 속성·역할 이름만 넘어왔을 때의 대표 hue — 색이 없어도 게임/속성별 개성이 남는다.
  var HUE_NAMES = {
    pyro: 11, fire: 11, flame: 14, fusion: 14, ember: 16, hydro: 202, water: 202, drop: 202,
    cryo: 187, ice: 187, glacio: 190, snow: 187, dendro: 95, grass: 95, leaf: 95, nature: 95, bloom: 95,
    electro: 262, lightning: 262, bolt: 262, electric: 262, fulmen: 262,
    anemo: 161, wind: 161, aero: 161, air: 161,
    geo: 38, rock: 38, ground: 38, stone: 38,
    spectro: 46, light: 46, sun: 46, holy: 46,
    havoc: 288, dark: 288, moon: 288, shadow: 288,
    physical: 220, normal: 220, neutral: 220,
    dps: 6, attacker: 6, dealer: 6, breaker: 6, sword: 6,
    tank: 205, shield: 205, defender: 205, preservation: 205,
    healer: 145, heal: 145, support: 145, abundance: 145, sup: 145, heart: 145,
    sub: 265, mage: 265, staff: 265, catalyst: 265, caster: 265, erudition: 265,
    hunt: 30, bow: 30, ranger: 30, archer: 30
  };

  // var(--token) / var(--token, fallback) → 실제 색 문자열. 브라우저에서는 계산된 토큰 값을 먼저 읽는다.
  function resolveColor(color) {
    if (color == null) return "";
    var c = String(color).trim();
    if (!c) return "";
    var m = c.match(/^var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*(.+?))?\s*\)$/);
    if (!m) return c;
    var resolved = "";
    var doc = global && global.document;
    if (doc && doc.documentElement && typeof global.getComputedStyle === "function") {
      try { resolved = global.getComputedStyle(doc.documentElement).getPropertyValue(m[1]).trim(); } catch (e) {}
    }
    if (resolved) return resolved;
    if (Object.prototype.hasOwnProperty.call(TOKEN_COLORS, m[1])) return TOKEN_COLORS[m[1]];
    if (m[2]) return resolveColor(m[2]);
    return "";
  }

  // 색 → hue(0~359). hex / hsl() / rgb() / 숫자 / CSS 변수 모두 받는다.
  function hueOf(color, fallback) {
    var fb = fallback == null ? 220 : fallback;
    if (color == null || color === "") return fb;
    if (typeof color === "number") return ((color % 360) + 360) % 360;
    var c = resolveColor(color);
    if (c === "") return fb;
    var m = c.match(/^hsl\(\s*([\d.]+)/i);
    if (m) return Math.round(parseFloat(m[1]));
    if (c.charAt(0) === "#") {
      var hex = c.slice(1);
      if (hex.length === 3) hex = hex[0] + hex[0] + hex[1] + hex[1] + hex[2] + hex[2];
      if (hex.length !== 6) return fb;
      var r = parseInt(hex.slice(0, 2), 16) / 255;
      var g = parseInt(hex.slice(2, 4), 16) / 255;
      var b = parseInt(hex.slice(4, 6), 16) / 255;
      var mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, h = 0;
      if (!d) return fb;
      if (mx === r) h = ((g - b) / d) % 6;
      else if (mx === g) h = (b - r) / d + 2;
      else h = (r - g) / d + 4;
      h *= 60;
      return Math.round(((h % 360) + 360) % 360);
    }
    var rgb = c.match(/^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)/i);
    if (rgb) {
      var rr = +rgb[1] / 255, gg = +rgb[2] / 255, bb = +rgb[3] / 255;
      var max = Math.max(rr, gg, bb), min = Math.min(rr, gg, bb), dd = max - min, hh = 0;
      if (!dd) return fb;
      if (max === rr) hh = ((gg - bb) / dd) % 6;
      else if (max === gg) hh = (bb - rr) / dd + 2;
      else hh = (rr - gg) / dd + 4;
      hh *= 60;
      return Math.round(((hh % 360) + 360) % 360);
    }
    var key = c.toLowerCase();
    if (Object.prototype.hasOwnProperty.call(HUE_NAMES, key)) return HUE_NAMES[key];
    return fb;
  }

  // 이름 첫 글자 — 한글·한자는 1자, 라틴은 1자(대문자). 기호는 건너뛴다.
  function initial(name) {
    var s = String(name == null ? "" : name).replace(/^[\s"'(\[]+/, "");
    var chars = Array.from(s);
    for (var i = 0; i < chars.length; i++) {
      var ch = chars[i];
      if (/[\s·.,:;!?"'()\[\]{}<>\/\\|+\-_=*&^%$#@~`]/.test(ch)) continue;
      return /[a-z]/.test(ch) ? ch.toUpperCase() : ch;
    }
    return "?";
  }

  /* ---------------- 문양(속성·역할·타입) ---------------- */
  var STROKE = 'fill="none" stroke="rgba(255,255,255,.94)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"';
  var SOLID = 'fill="rgba(255,255,255,.94)"';

  function gSnow() {
    return '<g ' + STROKE + '><path d="M0 -8.6V8.6M-7.4 -4.3L7.4 4.3M-7.4 4.3L7.4 -4.3"/>' +
      '<path d="M0 -5l-2.3 2.1M0 -5l2.3 2.1M-4.3 0l3 .9M4.3 0l-3 .9M0 5l-2.3-2.1M0 5l2.3-2.1"/></g>';
  }
  function gFlame() {
    return '<g ' + STROKE + '><path d="M0 8.6c3.9 0 6.2-2.7 6.2-5.8C6.2-1.4 0-8.8 0-8.8S-6.2-1.4-6.2 2.8C-6.2 5.9-3.9 8.6 0 8.6Z"/>' +
      '<path d="M0 6c1.7 0 2.6-1.3 2.6-2.9C2.6 1.2 0-2.2 0-2.2"/></g>';
  }
  function gDrop() {
    return '<g ' + STROKE + '><path d="M0-8.8C3.9-3 6.4-.2 6.4 3.2 6.4 6.6 3.6 8.8 0 8.8S-6.4 6.6-6.4 3.2C-6.4-.2-3.9-3 0-8.8Z"/></g>';
  }
  function gLeaf() {
    return '<g ' + STROKE + '><path d="M-7.8 7.8C-7.8-1.8-.4-8.6 8.2-8.2 8.8.8 2 8.4-7.8 7.8Z"/>' +
      '<path d="M-7.8 7.8C-3 3.9 1.6.2 5.6-4.6"/></g>';
  }
  function gBolt() {
    return '<g ' + SOLID + '><path d="M1.8-9L-4.9 1.2H-.5L-1.8 9L5 0H.6Z"/></g>';
  }
  function gWind() {
    return '<g ' + STROKE + '><path d="M-8.4-4.6h9.2c2.4 0 3.6 1 3.6 2.4S3.2 .4 1 .4H-4.2"/>' +
      '<path d="M-8.4 1.4h6.2c2 0 3 .8 3 2s-1 2-2.6 2H-3"/>' +
      '<path d="M-6 7.2h4.4"/></g>';
  }
  function gSun() {
    var rays = "";
    for (var i = 0; i < 8; i++) {
      var a = (i * Math.PI) / 4;
      rays += '<path d="M' + (Math.cos(a) * 5.4).toFixed(2) + ' ' + (Math.sin(a) * 5.4).toFixed(2) +
        'L' + (Math.cos(a) * 8.6).toFixed(2) + ' ' + (Math.sin(a) * 8.6).toFixed(2) + '"/>';
    }
    return '<g ' + STROKE + '><circle cx="0" cy="0" r="3.4"/>' + rays + '</g>';
  }
  function gMoon() {
    return '<g ' + STROKE + '><path d="M2.6-8.6A8.8 8.8 0 1 0 2.6 8.6 6.8 6.8 0 1 1 2.6-8.6Z"/></g>';
  }
  function gCrystal() {
    return '<g ' + STROKE + '><path d="M0-9 7.2-4.5V4.5L0 9-7.2 4.5V-4.5Z"/><path d="M0-9v18M-7.2-4.5 0 0l7.2-4.5M-7.2 4.5 0 0l7.2 4.5"/></g>';
  }
  function gGear() {
    var t = "";
    for (var i = 0; i < 6; i++) {
      var a = (i * Math.PI) / 3;
      t += '<path d="M' + (Math.cos(a) * 6).toFixed(2) + ' ' + (Math.sin(a) * 6).toFixed(2) +
        'L' + (Math.cos(a) * 8.8).toFixed(2) + ' ' + (Math.sin(a) * 8.8).toFixed(2) + '"/>';
    }
    return '<g ' + STROKE + '><circle cx="0" cy="0" r="3.2"/>' + t + '</g>';
  }
  function gEye() {
    return '<g ' + STROKE + '><path d="M-8.8 0s3.5-5.2 8.8-5.2S8.8 0 8.8 0 5.3 5.2 0 5.2-8.8 0-8.8 0Z"/><circle cx="0" cy="0" r="2.5" ' + SOLID + '/></g>';
  }
  function gFang() {
    return '<g ' + STROKE + '><path d="M-7.4-5.6 0 8.8 7.4-5.6"/><path d="M-3.2-4.4 0 1 3.2-4.4"/></g>';
  }
  function gFist() {
    return '<g ' + STROKE + '><rect x="-6.4" y="-5.4" width="12.8" height="10.8" rx="3"/><path d="M-3.2-5.4v4.2M0-5.4v4.2M3.2-5.4v4.2"/></g>';
  }
  function gStar() {
    return '<g ' + SOLID + '><path d="M0-8.8 2.4-2.4 8.8 0 2.4 2.4 0 8.8-2.4 2.4-8.8 0-2.4-2.4Z"/></g>';
  }
  function gCircle() {
    return '<g ' + STROKE + '><circle cx="0" cy="0" r="7"/><circle cx="0" cy="0" r="2.2" ' + SOLID + '/></g>';
  }
  function gBubble() {
    return '<g ' + STROKE + '><circle cx="-2.6" cy="1.4" r="5.2"/><circle cx="4.6" cy="-4.4" r="3"/><circle cx="4.8" cy="5" r="2"/></g>';
  }
  function gBug() {
    return '<g ' + STROKE + '><path d="M0-7.2 6.2-3.6v7.2L0 7.2-6.2 3.6v-7.2Z"/><path d="M-6.2-3.6-8.6-5M6.2-3.6 8.6-5M-6.2 3.6-8.6 5M6.2 3.6 8.6 5"/></g>';
  }
  function gRock() {
    return '<g ' + STROKE + '><path d="M-8.4 6.6 0-8.4 8.4 6.6Z"/><path d="M-3.2 6.6 0-1.4 3.2 6.6"/></g>';
  }
  function gGround() {
    return '<g ' + STROKE + '><path d="M-8.6 2.6 0-4.4 8.6 2.6"/><path d="M-8.6 7.8 0 .8 8.6 7.8"/></g>';
  }
  function gWing() {
    return '<g ' + STROKE + '><path d="M-8.8 5.2C-8.8-3.2-2.4-8.8 8.8-8.8 8.8 2.2 2.2 6.8-8.8 5.2Z"/><path d="M-6.4 3.4C-2.4.6 1.2-2.6 4.6-6"/></g>';
  }
  function gOrbit() {
    return '<g ' + STROKE + '><ellipse cx="0" cy="0" rx="8.6" ry="4.2" transform="rotate(-28)"/>' +
      '<circle cx="6.8" cy="-4.4" r="1.7" ' + SOLID + '/><circle cx="-6.6" cy="4.2" r="1.4" ' + SOLID + '/></g>';
  }
  function gDiamond() {
    return '<g ' + STROKE + '><path d="M0-8.8 7.4 0 0 8.8-7.4 0Z"/></g>';
  }
  function gSword() {
    return '<g ' + STROKE + '><path d="M0-9 2.4-4.4V2.4H-2.4V-4.4Z"/><path d="M-5.4 2.4H5.4M0 2.4V8.8"/></g>';
  }
  function gShield() {
    return '<g ' + STROKE + '><path d="M0-8.8 7.4-6v6.2C7.4 5.2 3.8 8.4 0 9-3.8 8.4-7.4 5.2-7.4.2V-6Z"/></g>';
  }
  function gHeart() {
    return '<g ' + STROKE + '><path d="M0 8.4C-3.4 5-8.6 2.2-8.6-2.6-8.6-5.6-6.4-7.8-3.8-7.8-1.6-7.8 0-6.2 0-4.4 0-6.2 1.6-7.8 3.8-7.8 6.4-7.8 8.6-5.6 8.6-2.6 8.6 2.2 3.4 5 0 8.4Z"/></g>';
  }
  function gBow() {
    return '<g ' + STROKE + '><path d="M2.6-8.8C-4.4-6-8 0-4.6 8.8"/><path d="M2.6-8.8-4.6 8.8M-.6-1.4 5.2-1.4"/></g>';
  }
  function gStaff() {
    return '<g ' + STROKE + '><path d="M-4.6 8.8 2.2-6.2"/><circle cx="4.4" cy="-6.8" r="3"/></g>';
  }
  function gCard() {
    return '<g ' + STROKE + '><rect x="-6.6" y="-8" width="13.2" height="16" rx="2.4"/><path d="M-3.4-3.4h6.8M-3.4 0h6.8M-3.4 3.4h3.6"/></g>';
  }
  function gCoin() {
    return '<g ' + STROKE + '><circle cx="0" cy="0" r="8"/><path d="M0-4.6V4.6M-3.2-2.2h5.2c1.2 0 2 .8 2 1.8s-.8 1.8-2 1.8H-3.2"/></g>';
  }
  function gCrown() {
    return '<g ' + STROKE + '><path d="M-8.6 6.2-6.4-5.4-2.4 1.2 0-6.6 2.4 1.2 6.4-5.4 8.6 6.2Z"/></g>';
  }

  var GLYPHS = {
    snow: gSnow, ice: gSnow, glacio: gSnow, frost: gSnow, water: gDrop, drop: gDrop,
    flame: gFlame, fire: gFlame, fusion: gFlame, pyro: gFlame, ember: gFlame,
    leaf: gLeaf, grass: gLeaf, spectro: gLeaf, nature: gLeaf, bloom: gLeaf,
    bolt: gBolt, electro: gBolt, electric: gBolt, lightning: gBolt,
    wind: gWind, aero: gWind, anemo: gWind, air: gWind,
    light: gSun, sun: gSun, holy: gSun, luminous: gSun,
    dark: gMoon, havoc: gMoon, ghost: gMoon, shadow: gMoon, illusion: gMoon,
    crystal: gCrystal, rock: gRock, ground: gGround, stone: gRock,
    gear: gGear, steel: gGear, metal: gGear, machine: gGear,
    eye: gEye, psychic: gEye, esper: gEye, mind: gEye,
    fang: gFang, dragon: gFang, beast: gFang,
    fist: gFist, fighting: gFist, combat: gFist,
    star: gStar, fairy: gStar, astral: gStar, starlight: gStar,
    normal: gCircle, neutral: gCircle, circle: gCircle,
    poison: gBubble, toxic: gBubble, acid: gBubble,
    bug: gBug, insect: gBug,
    wing: gWing, flying: gWing, bird: gWing,
    orbit: gOrbit, quantum: gOrbit, space: gOrbit, gravity: gOrbit,
    diamond: gDiamond, imaginary: gDiamond, void: gDiamond, aether: gDiamond,
    sword: gSword, dps: gSword, dealer: gSword, breaker: gSword, attacker: gSword,
    shield: gShield, tank: gShield, defender: gShield, preservation: gShield,
    heart: gHeart, healer: gHeart, heal: gHeart, abundance: gHeart, support: gHeart,
    bow: gBow, hunt: gBow, ranger: gBow, archer: gBow,
    staff: gStaff, catalyst: gStaff, mage: gStaff, caster: gStaff, erudition: gStaff,
    card: gCard, relic: gCard, deck: gCard,
    coin: gCoin, gold: gCoin, economy: gCoin,
    crown: gCrown, boss: gCrown, leader: gCrown,
    destruction: gSword, harmony: gHeart, nihility: gMoon, remembrance: gCrystal,
    elation: gStar, finality: gOrbit, path: gStar,
    /* 게임별 속성 키 — 원신·명조·스타레일·실버 팰리스 */
    geo: gRock, dendro: gLeaf, hydro: gDrop, cryo: gSnow, physical: gFist,
    glacies: gSnow, fulmen: gBolt, gravitas: gOrbit, radiatio: gSun, alba: gStar, ferrugo: gBubble,
    /* 포켓몬 타입(한글) */
    "노말": gCircle, "불꽃": gFlame, "물": gDrop, "전기": gBolt, "풀": gLeaf, "얼음": gSnow,
    "격투": gFist, "독": gBubble, "땅": gGround, "비행": gWing, "에스퍼": gEye, "벌레": gBug,
    "바위": gRock, "고스트": gMoon, "드래곤": gFang, "악": gMoon, "강철": gGear, "페어리": gStar,
    /* 직업·역할 키 */
    warrior: gSword, thief: gMoon, pirate: gSword,
    beginner: gStar, sustain: gHeart, sub: gSword, sup: gHeart
  };

  function glyph(key) {
    var f = GLYPHS[String(key || "").toLowerCase()];
    return f ? f() : gDiamond();
  }

  /* ---------------- 실루엣 ---------------- */
  // 사람형 6종 — 머리·어깨 실루엣을 이름 해시로 고정 배정해, 같은 속성이라도 서로 다르게 보이게 한다.
  function humanSilhouette(v) {
    var head = '<circle cx="48" cy="37" r="13"/>';
    var shoulders = '<path d="M23 96c0-18 11-29 25-29s25 11 25 29Z"/>';
    switch (v % 6) {
      case 0: // 후드 — 머리를 덮는 넓은 후드
        return '<g>' + shoulders +
          '<path d="M30 40c0-14 8-23 18-23s18 9 18 23c0 5-3 8-7 8H37c-4 0-7-3-7-8Z"/>' +
          '<circle cx="48" cy="40" r="9"/></g>';
      case 1: // 긴 머리 — 어깨까지 내려오는 머리
        return '<g>' + shoulders + head +
          '<path d="M33 34c0-11 7-17 15-17s15 6 15 17v26c0 4-3 6-6 4-2-9-4.6-13-9-13s-7 4-9 13c-3 2-6 0-6-4Z"/></g>';
      case 2: // 양갈래 — 좌우 묶음
        return '<g>' + shoulders + head +
          '<circle cx="28.6" cy="48" r="8"/><circle cx="67.4" cy="48" r="8"/>' +
          '<path d="M35 27.6c1.8-6 6.8-9.6 13-9.6s11.2 3.6 13 9.6c-3.4-1.8-8-2.8-13-2.8s-9.6 1-13 2.8Z"/></g>';
      case 3: // 투구 — 사각 투구 + 꼭대기 장식
        return '<g>' + shoulders +
          '<path d="M34 42V30c0-8 6.2-14 14-14s14 6 14 14v12Z"/>' +
          '<path d="M34 36h28M42 36v6M54 36v6M48 16v-5"/></g>';
      case 4: // 뿔 — 머리 밖으로 솟은 뿔
        return '<g>' + shoulders + head +
          '<path d="M36 29c-6-4-8.6-10-7.2-16 5 1.6 8.6 6 9.6 12.4ZM60 29c6-4 8.6-10 7.2-16-5 1.6-8.6 6-9.6 12.4Z"/></g>';
      default: // 모자 — 챙이 넓은 모자
        return '<g>' + shoulders + head +
          '<path d="M37 27c0-8 5-13 11-13s11 5 11 13Z"/>' +
          '<path d="M25 27h46c1.6 0 2.6 1 2.6 2.4S72.6 32 71 32H25c-1.6 0-2.6-1-2.6-2.6S23.4 27 25 27Z"/></g>';
    }
  }

  // 생물형 4종 — 포켓몬처럼 사람이 아닌 대상용.
  function creatureSilhouette(v) {
    switch (v % 4) {
      case 0: // 네발
        return '<g><ellipse cx="48" cy="62" rx="25" ry="15"/><circle cx="66" cy="40" r="12"/>' +
          '<path d="M60 30.5l-3-8 7 3.4ZM74 30.5l3-8-7 3.4Z"/>' +
          '<path d="M30 72v13M42 74v11M58 74v11M70 72v13"/></g>';
      case 1: // 새
        return '<g><ellipse cx="48" cy="60" rx="16" ry="19"/><circle cx="48" cy="33" r="11"/>' +
          '<path d="M37 29.6l-8-3 8-3ZM59 29.6l8-3-8-3Z"/>' +
          '<path d="M33 52C22 44 18 56 25 64 31 70 40 68 44 62ZM63 52c11-8 15 4 8 12-6 6-15 4-19-2Z"/></g>';
      case 2: // 뱀
        return '<g><path d="M64 22c-9 0-9 12 0 12s8 12-2 14-12 12-4 18 16 2 18-6" stroke="rgba(255,255,255,.28)" stroke-width="9" fill="none" stroke-linecap="round"/>' +
          '<circle cx="64" cy="22" r="9"/><path d="M70 16l6-4M70 28l7 3"/></g>';
      default: // 슬라임
        return '<g><path d="M17 78c0-19 14-34 31-34s31 15 31 34c0 8-14 12-31 12S17 86 17 78Z"/>' +
          '<circle cx="40" cy="62" r="3.4" fill="rgba(255,255,255,.5)" stroke="none"/>' +
          '<circle cx="56" cy="62" r="3.4" fill="rgba(255,255,255,.5)" stroke="none"/></g>';
    }
  }

  /* ---------------- 초상 SVG ---------------- */
  // opts: {name, color|hue, emblem, role, rarity, shape('human'|'creature'|'item'), variant, label}
  function portraitSvg(o) {
    o = o || {};
    var key = [o.name, o.color, o.emblem, o.role, o.rarity, o.shape, o.variant, portraitWord()].join("|");
    var tpl = cache[key];
    if (!tpl) { tpl = cache[key] = buildPortraitTpl(o); }
    // 12-26: 같은 초상이 여러 번 그려질 때 SVG gradient id(gn1 등)가 문서 안에서 겹치던 문제.
    //        캐시에는 id 토큰이 든 템플릿을 두고, 그릴 때마다 고유 id 로 치환한다.
    return tpl.split(PORTRAIT_ID_TOKEN).join("n" + (++uid));
  }

  function buildPortraitTpl(o) {
    var id = PORTRAIT_ID_TOKEN;
    var hue = hueOf(o.color, hueOf(o.role, 220));
    var h2 = (hue + 22) % 360;
    var seed = hash((o.name || "") + "|" + (o.emblem || "") + "|" + (o.role || ""));
    var shape = o.shape || "human";
    var variant = o.variant == null ? seed % 6 : Math.abs(o.variant) % 6;
    var sil = shape === "creature" ? creatureSilhouette(variant) : humanSilhouette(variant);
    var ring = o.rarity === 5 ? "rgba(230,198,122,.85)"
      : o.rarity === 4 ? "rgba(179,157,219,.8)" : "rgba(255,255,255,.22)";
    var ch = initial(o.name);
    var em = glyph(o.emblem || o.role);
    var label = o.label || o.name || "";
    var par = o.par || "xMidYMid meet";

    var svg = '<svg xmlns="' + NS + '" viewBox="0 0 96 96" width="96" height="96" preserveAspectRatio="' + par + '" role="img" aria-label="' + esc(label) + " " + portraitWord() + '" focusable="false">' +
      '<defs>' +
      '<linearGradient id="g' + id + '" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0" stop-color="hsl(' + hue + ' 58% 34%)"/>' +
      '<stop offset=".55" stop-color="hsl(' + hue + ' 48% 22%)"/>' +
      '<stop offset="1" stop-color="hsl(' + h2 + ' 52% 12%)"/>' +
      '</linearGradient>' +
      '<radialGradient id="r' + id + '" cx=".28" cy=".18" r=".85">' +
      '<stop offset="0" stop-color="hsl(' + hue + ' 92% 78%)" stop-opacity=".38"/>' +
      '<stop offset="1" stop-color="hsl(' + hue + ' 92% 78%)" stop-opacity="0"/>' +
      '</radialGradient>' +
      '</defs>' +
      '<rect width="96" height="96" fill="url(#g' + id + ')"/>' +
      '<rect width="96" height="96" fill="url(#r' + id + ')"/>' +
      '<defs><linearGradient id="f' + id + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0" stop-color="rgba(5,8,14,0)"/><stop offset="1" stop-color="rgba(5,8,14,.55)"/></linearGradient></defs>' +
      '<path d="M-6 84 102 52" stroke="hsl(' + hue + ' 90% 84%)" stroke-opacity=".10" stroke-width="12"/>' +
      '<circle cx="86" cy="10" r="26" fill="none" stroke="hsl(' + hue + ' 90% 88%)" stroke-opacity=".14" stroke-width="1.6"/>' +
      /* 속성·역할·타입 문양 — 작은 크기에서도 보이도록 큰 워터마크로 깐다 */
      '<g transform="translate(66 26) rotate(-8) scale(2.1)" opacity=".4" stroke="rgba(255,255,255,.9)">' + em + '</g>' +
      '<g fill="rgba(255,255,255,.24)" stroke="rgba(255,255,255,.62)" stroke-opacity=".55" stroke-width="1.1" stroke-linejoin="round">' + sil + '</g>' +
      '<rect x="0" y="48" width="96" height="48" fill="url(#f' + id + ')"/>' +
      '<text x="48" y="' + (shape === "creature" ? 76 : 77) + '" text-anchor="middle" font-family="\'Noto Sans KR\',Pretendard,system-ui,-apple-system,sans-serif" ' +
      'font-size="' + (ch.length > 1 ? 30 : 40) + '" font-weight="800" fill="#fff" fill-opacity=".97" ' +
      'paint-order="stroke" stroke="rgba(6,10,18,.72)" stroke-width="3.2">' + esc(ch) + '</text>' +
      '<rect x=".7" y=".7" width="94.6" height="94.6" rx="22" fill="none" stroke="' + ring + '" stroke-width="1.4"/>' +
      '</svg>';
    return svg;
  }

  function sizeClass(size) {
    var ok = { xs: 1, sm: 1, md: 1, lg: 1, xl: 1 };
    return ok[size] ? " nxs--" + size : "";
  }

  /* ---------------- 공개 API ---------------- */
  // 자체 제작 초상 하나
  function portrait(o) {
    o = o || {};
    var label = o.label || o.name || "";
    return '<span class="nxs' + sizeClass(o.size) + (o.round ? " nxs--round" : "") + (o.cls ? " " + o.cls : "") + '"' +
      ' style="--nxs-h:' + hueOf(o.color, 220) + '"' +
      ' role="img" aria-label="' + esc(label ? label + " " + portraitWord() : portraitWord()) + '"' +
      ' data-nxs-portrait="1" data-nxs-name="' + esc(o.name) + '" data-nxs-emblem="' + esc(o.emblem || o.role || "") + '">' +
      portraitSvg(o) + "</span>";
  }

  // 허용된 실제 이미지 + 초상 폴백. onerror 시 이미지만 숨기고 초상이 그대로 남는다.
  function media(o) {
    o = o || {};
    var ratio = o.ratio || "1 / 1";
    var w = o.width || 96, h = o.height || 96;
    var fb = portrait({ name: o.name, color: o.color, emblem: o.emblem, role: o.role, rarity: o.rarity, shape: o.shape, label: o.label || o.name, par: "xMidYMid slice" });
    if (!o.src) {
      return '<span class="nxs-media" style="--nxs-ratio:' + ratio + '" data-nxs="' + esc(o.id || "") + '">' + fb + "</span>";
    }
    return '<span class="nxs-media" style="--nxs-ratio:' + ratio + '" data-nxs="' + esc(o.id || "") + '" data-nxs-src="' + esc(o.src) + '">' +
      fb +
      '<img src="' + esc(o.src) + '" alt="' + esc(o.alt == null ? (o.name || "") : o.alt) + '"' +
      ' width="' + w + '" height="' + h + '" loading="lazy" decoding="async"' +
      (o.credit ? ' data-nxs-credit="' + esc(o.credit) + '"' : "") +
      ' onerror="NXS.fail(this)">' +
      "</span>";
  }

  function fail(img) {
    if (!img || !img.parentNode) return;
    img.classList.add("is-failed");
    img.setAttribute("data-nxs-failed", "1");
    img.removeAttribute("onerror");
    failed++;
    var host = img.parentNode;
    if (host && host.getAttribute) host.setAttribute("data-nxs-fallback", "1");
  }

  /* 커버 슬롯([data-cover-slot]) 이미지 실패 — 같은 박스 안의 자체 제작 대체 타일(.cover-fallback)이 그대로 보인다. */
  function coverFail(img) {
    if (!img || img.getAttribute("data-nxs-failed") === "1") return;
    img.classList.add("is-failed");
    img.setAttribute("data-nxs-failed", "1");
    img.removeAttribute("onerror");
    failed++;
    var host = (img.closest && img.closest("[data-cover-slot]")) || img.parentNode;
    if (host && host.setAttribute) host.setAttribute("data-cover-fallback", "1");
  }

  // 게임별 고지 문구 (권리자 표기 · 비제휴)
  var CREDITS = {
    riot: "© Riot Games, Inc. Data Dragon 자산. NEXA는 Riot Games의 보증을 받지 않는 비공식 팬 사이트입니다.",
    generic: "비공식 팬 사이트입니다. 각 게임의 개발사·퍼블리셔와 제휴하거나 승인받지 않았습니다."
  };
  function credit(kind) {
    return '<span class="nxs-credit">' + esc(CREDITS[kind] || CREDITS.generic) + "</span>";
  }

  // data-nxs-* 선언만으로 초상을 채운다 (정적 마크업용)
  function bind(root) {
    var scope = root || (typeof document !== "undefined" ? document : null);
    if (!scope || !scope.querySelectorAll) return 0;
    var nodes = scope.querySelectorAll("[data-nxs-portrait]:empty, [data-nxs-portrait][data-nxs-auto]");
    var n = 0;
    Array.prototype.forEach.call(nodes, function (el) {
      var d = el.dataset || {};
      el.innerHTML = portraitSvg({
        name: d.nxsName || d.nxsLabel || "",
        color: d.nxsColor || d.nxsEl || d.nxsAttr,
        emblem: d.nxsEmblem || d.nxsEl || d.nxsAttr || d.nxsRole || d.nxsType,
        role: d.nxsRole,
        rarity: d.nxsRarity ? Number(d.nxsRarity) : null,
        shape: d.nxsShape || "human",
        variant: d.nxsVariant ? Number(d.nxsVariant) : null
      });
      el.setAttribute("data-nxs-bound", "1");
      n++;
    });
    return n;
  }

  /* 문서 전체의 이미지 실패를 한 곳에서 받아 자체 제작 초상으로 바꾼다.
     허브가 <img> 를 직접 그리는 곳(예: LoL 챔피언·아이템 아이콘)도 이 경로로 대체된다.
     이름은 data-fb > data-nxs-name > alt 순서로, 크기는 width 속성으로 정한다. */
  function autoFail(img) {
    if (!img || !img.parentNode || img.getAttribute("data-nxs-failed")) return;
    if (img.closest && img.closest("[data-cover-slot]")) { coverFail(img); return; }
    var w = parseInt(img.getAttribute("width"), 10) || Math.round(img.getBoundingClientRect().width) || 32;
    var name = img.getAttribute("data-fb") || img.getAttribute("data-nxs-name") || img.getAttribute("alt") || "";
    var size = w <= 26 ? "xs" : w <= 34 ? "sm" : w <= 46 ? "md" : "lg";
    var span = document.createElement("span");
    span.innerHTML = portrait({
      name: name,
      color: img.getAttribute("data-nxs-color") || "#8ea6d8",
      emblem: img.getAttribute("data-nxs-emblem") || img.getAttribute("data-nxs-role") || "diamond",
      size: size,
      label: name
    });
    var el = span.firstChild;
    el.style.width = w + "px";
    el.style.height = w + "px";
    el.setAttribute("data-nxs-auto-fail", "1");
    img.setAttribute("data-nxs-failed", "1");
    failed++;
    img.parentNode.replaceChild(el, img);
  }

  /* 이미 DOM 파싱 중에 실패한 이미지(예: eager 이미지가 NXS 로드 전에 404/차단)를 뒤늦게라도 대체 타일로 전환한다. */
  function sweepCovers(root) {
    var scope = root || (typeof document !== "undefined" ? document : null);
    if (!scope || !scope.querySelectorAll) return 0;
    var imgs = scope.querySelectorAll("[data-cover-slot] > img, .nxs-media > img");
    var n = 0;
    for (var i = 0; i < imgs.length; i++) {
      var img = imgs[i];
      if (img.getAttribute("data-nxs-failed") === "1") continue;
      if (img.complete && img.naturalWidth === 0) {
        if (img.closest && img.closest("[data-cover-slot]")) coverFail(img);
        else fail(img);
        n++;
      }
    }
    return n;
  }

  if (typeof document !== "undefined") {
    document.addEventListener("error", function (e) {
      var t = e.target;
      if (!t || t.tagName !== "IMG") return;
      if (t.closest && t.closest("[data-cover-slot]")) { coverFail(t); return; }
      autoFail(t);
    }, true);
  }

  function audit() {
    if (typeof document === "undefined") return { portraits: 0, media: 0, covers: 0, failed: failed };
    return {
      portraits: document.querySelectorAll(".nxs-portrait, .nxs[data-nxs-portrait]").length,
      media: document.querySelectorAll(".nxs-media").length,
      mediaWithSrc: document.querySelectorAll(".nxs-media[data-nxs-src]").length,
      failed: document.querySelectorAll(".nxs-media[data-nxs-fallback]").length,
      covers: document.querySelectorAll("[data-cover-slot]").length,
      coverFallbacks: document.querySelectorAll("[data-cover-slot][data-cover-fallback='1']").length,
      failedGlobal: failed
    };
  }

  global.NXS = {
    version: VERSION,
    portrait: portrait,
    portraitSvg: portraitSvg,
    media: media,
    fail: fail,
    coverFail: coverFail,
    sweepCovers: sweepCovers,
    autoFail: autoFail,
    credit: credit,
    initials: initial,
    hue: hueOf,
    resolveColor: resolveColor,
    glyph: glyph,
    bind: bind,
    audit: audit,
    credits: CREDITS
  };

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", function () { bind(document); sweepCovers(); });
    } else {
      bind(document);
      sweepCovers();
    }
    if (typeof global.addEventListener === "function") global.addEventListener("load", function () { sweepCovers(); });
  }
})(typeof window !== "undefined" ? window : this);
