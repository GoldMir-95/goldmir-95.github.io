/* 145-B 미니멀 파티(Duo/LFG) + 크로스게임 프로필 순수 로직 (운영 미노출, KPI 게이트 뒤).
   144-B LfgBoard/RoutineProfile 기본형의 델타: 목적 기반 필터(게임/서버/목적/마이크/만료),
   만료 자동 숨김, 신고/차단 UI 상태, 즐겨찾기·루틴·내 모집글 프로필 통합.
   백엔드·실서비스·KPI 실측은 게이트 미충족이라 없음 — 데이터는 props 주입, 저장은 호출자 몫.
   개인정보 없음: authorId는 불투명 식별자만 다루고 제목의 연락처 패턴은 생성 단계에서 거부. */
"use strict";

var PURPOSES = ["duo", "ranked", "casual", "quest", "raid", "trade"];
var PURPOSE_LABELS = {
  duo: "듀오", ranked: "랭크", casual: "캐주얼",
  quest: "퀘스트", raid: "레이드", trade: "거래",
};
var TTL_OPTIONS_MIN = [15, 30, 60];
var TITLE_MAX = 60;
var ROUTINE_MAX = 6;
var PII_RE = /[\w.+-]+@[\w-]+\.[\w.]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;

function isExpired(post, now) {
  return !post || typeof post.expiresAt !== "number" || post.expiresAt <= now;
}

/* 만료 자동 숨김 타이머용: 다음 만료까지 남은 ms. 활성 글이 없으면 null. */
function nextExpiryMs(posts, now) {
  var best = null;
  (posts || []).forEach(function (p) {
    if (!isExpired(p, now) && (best === null || p.expiresAt < best)) best = p.expiresAt;
  });
  return best === null ? null : Math.max(0, best - now);
}

function remainingLabel(post, now) {
  var ms = post.expiresAt - now;
  if (ms <= 0) return "만료됨";
  var min = Math.ceil(ms / 60000);
  if (min < 60) return min + "분 남음";
  return Math.floor(min / 60) + "시간 " + (min % 60) + "분 남음";
}

/* 신고/차단 UI 상태. 실제 제재·서버 전송은 게이트 뒤 — 여기서는 내 화면에서만 숨긴다. */
function createModerationState() {
  return { reportedIds: [], blockedAuthorIds: [] };
}
function reportPost(state, postId) {
  if (state.reportedIds.indexOf(postId) >= 0) return state;
  return { reportedIds: state.reportedIds.concat([postId]),
           blockedAuthorIds: state.blockedAuthorIds.slice() };
}
function undoReport(state, postId) {
  return { reportedIds: state.reportedIds.filter(function (id) { return id !== postId; }),
           blockedAuthorIds: state.blockedAuthorIds.slice() };
}
function blockAuthor(state, authorId) {
  if (!authorId || state.blockedAuthorIds.indexOf(authorId) >= 0) return state;
  return { reportedIds: state.reportedIds.slice(),
           blockedAuthorIds: state.blockedAuthorIds.concat([authorId]) };
}
function unblockAuthor(state, authorId) {
  return { reportedIds: state.reportedIds.slice(),
           blockedAuthorIds: state.blockedAuthorIds.filter(function (id) { return id !== authorId; }) };
}
function isHiddenByModeration(post, state) {
  if (!state) return false;
  return state.reportedIds.indexOf(post.id) >= 0
    || state.blockedAuthorIds.indexOf(post.authorId) >= 0;
}

/* 목적 기반 필터. filters: {game, server, purpose, mic:'any'|'on'|'off',
   expiresWithinMin(숫자|null), favoritesOnly, favoriteGames[]}
   만료·신고·차단 글은 항상 제외. 정렬은 만료 임박순(먼저 사라지는 모집부터). */
function filterPosts(posts, filters, now, moderation) {
  var f = filters || {};
  return (posts || []).filter(function (p) {
    if (isExpired(p, now)) return false;
    if (isHiddenByModeration(p, moderation)) return false;
    if (f.game && p.game !== f.game) return false;
    if (f.server && p.server !== f.server) return false;
    if (f.purpose && p.purpose !== f.purpose) return false;
    if (f.mic === "on" && !p.mic) return false;
    if (f.mic === "off" && p.mic) return false;
    if (typeof f.expiresWithinMin === "number"
        && p.expiresAt - now > f.expiresWithinMin * 60000) return false;
    if (f.favoritesOnly && (f.favoriteGames || []).indexOf(p.game) < 0) return false;
    return true;
  }).sort(function (a, b) { return a.expiresAt - b.expiresAt; });
}

/* 필터 선택지 추출: 활성 글에 실제로 있는 게임/서버만 (빈 선택지·미확인 칸 금지). */
function filterOptions(posts, now, moderation) {
  var games = [], servers = [], purposes = [];
  (posts || []).forEach(function (p) {
    if (isExpired(p, now) || isHiddenByModeration(p, moderation)) return;
    if (games.indexOf(p.game) < 0) games.push(p.game);
    if (p.server && servers.indexOf(p.server) < 0) servers.push(p.server);
    if (p.purpose && purposes.indexOf(p.purpose) < 0) purposes.push(p.purpose);
  });
  return { games: games.sort(), servers: servers.sort(),
           purposes: PURPOSES.filter(function (x) { return purposes.indexOf(x) >= 0; }) };
}

/* 모집글 생성 입력 검증. 통과 시 expiresAt까지 계산한 draft 반환(저장 아님). */
function validateCreateInput(input, now) {
  var title = String((input && input.title) || "").trim();
  if (!title) return { ok: false, reason: "empty-title" };
  if (title.length > TITLE_MAX) return { ok: false, reason: "title-too-long" };
  if (PII_RE.test(title)) return { ok: false, reason: "pii" };
  if (!input.game) return { ok: false, reason: "no-game" };
  if (PURPOSES.indexOf(input.purpose) < 0) return { ok: false, reason: "bad-purpose" };
  var ttl = TTL_OPTIONS_MIN.indexOf(input.ttlMin) >= 0 ? input.ttlMin : 30;
  return { ok: true, draft: {
    game: input.game, server: input.server || "", purpose: input.purpose,
    mic: !!input.mic, title: title, createdAt: now, expiresAt: now + ttl * 60000,
  } };
}

/* 프로필 통합 뷰: 루틴 스트립(최대 6) + 즐겨찾기 + 내 활성 모집글 + 차단 수 +
   '10초 만에' 빠른 필터(첫 즐겨찾기 게임). 개인정보 없음. */
function buildProfileView(opts) {
  var games = opts.games || [], favorites = opts.favorites || [];
  var routine = favorites.slice(0, ROUTINE_MAX).map(function (slug) {
    return games.find(function (g) { return g.slug === slug; });
  }).filter(Boolean);
  var myActivePosts = (opts.posts || []).filter(function (p) {
    return p.authorId === opts.myAuthorId && !isExpired(p, opts.now);
  }).sort(function (a, b) { return a.expiresAt - b.expiresAt; });
  return {
    routine: routine,
    favoriteGames: favorites.slice(),
    myActivePosts: myActivePosts,
    blockedCount: ((opts.moderation || {}).blockedAuthorIds || []).length,
    quickFilter: favorites.length
      ? { game: favorites[0], favoritesOnly: true } : { favoritesOnly: false },
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    PURPOSES: PURPOSES, PURPOSE_LABELS: PURPOSE_LABELS,
    TTL_OPTIONS_MIN: TTL_OPTIONS_MIN, TITLE_MAX: TITLE_MAX, ROUTINE_MAX: ROUTINE_MAX,
    isExpired: isExpired, nextExpiryMs: nextExpiryMs, remainingLabel: remainingLabel,
    createModerationState: createModerationState, reportPost: reportPost,
    undoReport: undoReport, blockAuthor: blockAuthor, unblockAuthor: unblockAuthor,
    isHiddenByModeration: isHiddenByModeration,
    filterPosts: filterPosts, filterOptions: filterOptions,
    validateCreateInput: validateCreateInput, buildProfileView: buildProfileView,
  };
}
