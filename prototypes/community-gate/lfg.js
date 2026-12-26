/* 146-B 파티 Duo/LFG 보드 + 크로스게임 즐겨찾기/루틴 프로필 — 운영 미노출 로컬 프로토타입.
   만료·신고 차단 규칙만 순수 로직으로 검증한다. site/ 에서 로드하지 않는다. */
"use strict";

var LFG_TTL_MS = 2 * 60 * 60 * 1000; /* 모집글 기본 만료 2시간 */
var REPORT_BLOCK_THRESHOLD = 3;      /* 서로 다른 신고자 3명부터 차단 */

function createLfgBoard(opts) {
  opts = opts || {};
  var gatePassed = !!opts.kpiGatePassed;
  var posts = [];
  var seq = 0;
  return {
    isEnabled: function () { return gatePassed; },
    addPost: function (input, now) {
      if (!gatePassed) return { ok: false, reason: "gate-closed" };
      input = input || {};
      var game = String(input.game || "").trim();
      var title = String(input.title || "").trim().replace(/\s+/g, " ");
      if (!game || !title) return { ok: false, reason: "empty" };
      if (title.length > 60) return { ok: false, reason: "too-long" };
      if (/[^\s@]+@[^\s@]+\.[^\s@]+/.test(title)
          || /01[016789][-\s]?\d{3,4}[-\s]?\d{4}/.test(title)) {
        return { ok: false, reason: "pii" };
      }
      var ttl = Math.min(Math.max(+input.ttlMs || LFG_TTL_MS, 60000), 24 * 60 * 60 * 1000);
      var post = {
        id: "lfg-" + (++seq), game: game, title: title,
        authorHash: String(input.authorHash || ""),
        createdAt: now, expiresAt: now + ttl, reports: {},
      };
      posts.push(post);
      return { ok: true, post: post };
    },
    report: function (postId, reporterHash) {
      var post = posts.filter(function (p) { return p.id === postId; })[0];
      if (!post) return { ok: false, reason: "not-found" };
      if (reporterHash === post.authorHash) return { ok: false, reason: "self-report" };
      post.reports[reporterHash] = true; /* 같은 신고자 중복은 1회로만 셈 */
      return { ok: true, reportCount: Object.keys(post.reports).length,
        blocked: Object.keys(post.reports).length >= REPORT_BLOCK_THRESHOLD };
    },
    /* 만료·차단된 글은 목록에서 제외 (삭제가 아니라 노출 차단) */
    listActive: function (now, game) {
      if (!gatePassed) return [];
      return posts.filter(function (p) {
        return p.expiresAt > now
          && Object.keys(p.reports).length < REPORT_BLOCK_THRESHOLD
          && (!game || p.game === game);
      });
    },
  };
}

/* 크로스게임 즐겨찾기/루틴 프로필: 게임 slug 목록만, 개인정보 없음. */
function createRoutineProfile() {
  var favorites = [];
  return {
    toggleFavorite: function (slug) {
      slug = String(slug || "").trim();
      if (!/^[a-z0-9-]{1,40}$/.test(slug)) return { ok: false, reason: "bad-slug" };
      var i = favorites.indexOf(slug);
      if (i >= 0) favorites.splice(i, 1); else favorites.push(slug);
      return { ok: true, favorites: favorites.slice() };
    },
    /* 루틴 순서: 즐겨찾기 순서 그대로, 최대 6개까지만 스트립에 노출 */
    routineOrder: function () { return favorites.slice(0, 6); },
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { createLfgBoard: createLfgBoard, createRoutineProfile: createRoutineProfile,
    LFG_TTL_MS: LFG_TTL_MS, REPORT_BLOCK_THRESHOLD: REPORT_BLOCK_THRESHOLD };
}
