/* 142-B 0건 검색 3초 제보 -> 시트 draft 계약 (운영 미노출 순수 로직).
   실제 시트 전송은 141-A(비공개 Sheets 실연결) 게이트 뒤라 여기서 하지 않는다.
   이 모듈은 draft 행(payload) 생성·PII 차단·같은 기기 중복 큐잉 방지까지만 맡고,
   전송 계층은 status:"draft" 행을 그대로 append 하는 계약이다. */
"use strict";

var MAX_QUERY_LEN = 80;
var MAX_NOTE_LEN = 200;
var PII_RE = /[^\s@]+@[^\s@]+\.[^\s@]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;

function clean(s, max) {
  return String(s == null ? "" : s).trim().replace(/\s+/g, " ").slice(0, max);
}

/* 입력: {game, query, note?, deviceHash} + now(ms). 출력 draft 행 또는 거부 사유. */
function buildSheetDraft(input, now) {
  input = input || {};
  var game = clean(input.game, 40);
  var query = clean(input.query, MAX_QUERY_LEN);
  var note = clean(input.note, MAX_NOTE_LEN);
  if (!/^[a-z0-9-]{1,40}$/.test(game)) return { ok: false, reason: "bad-game" };
  if (!query) return { ok: false, reason: "empty-query" };
  if (PII_RE.test(query) || PII_RE.test(note)) return { ok: false, reason: "pii" };
  return {
    ok: true,
    draft: {
      status: "draft", /* 검수 전 절대 공개 행이 되지 않는다 */
      source: "zero-search-report",
      game: game,
      query: query,
      note: note,
      deviceHash: clean(input.deviceHash, 64),
      createdAt: new Date(now).toISOString(),
    },
  };
}

/* 로컬 큐: 같은 기기+게임+검색어 중복 제보는 1건만 쌓는다. */
function createDraftQueue() {
  var rows = [];
  return {
    enqueue: function (input, now) {
      var built = buildSheetDraft(input, now);
      if (!built.ok) return built;
      var d = built.draft;
      var dup = rows.some(function (r) {
        return r.deviceHash === d.deviceHash && r.game === d.game && r.query === d.query;
      });
      if (dup) return { ok: false, reason: "duplicate" };
      rows.push(d);
      return { ok: true, draft: d, queued: rows.length };
    },
    list: function () { return rows.slice(); },
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { buildSheetDraft: buildSheetDraft, createDraftQueue: createDraftQueue };
}
