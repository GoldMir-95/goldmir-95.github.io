"use client";
/** 142-B 0건 검색 3초 제보 모달 -> 시트 draft UX (운영 미노출).
 *  검색어는 미리 채워져 있고 한 번의 탭으로 제출된다(3초). 실제 시트 전송은
 *  141-A 게이트 뒤라 onSubmitDraft 로 draft 행만 넘긴다(sheet-draft.js 계약).
 *  PII 패턴이면 제출을 막고 이유를 알린다. */
import { useState } from "react";

const PII_RE = /[^\s@]+@[^\s@]+\.[^\s@]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;

export function ZeroReportModal({ open, game, query, onClose, onSubmitDraft }: {
  open: boolean;
  game: string;
  query: string;
  onClose: () => void;
  onSubmitDraft: (draft: { status: "draft"; source: "zero-search-report"; game: string; query: string; note: string }) => void;
}) {
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  if (!open) return null;
  const submit = () => {
    if (PII_RE.test(query) || PII_RE.test(note)) {
      setError("이메일·전화번호는 넣을 수 없어요.");
      return;
    }
    onSubmitDraft({ status: "draft", source: "zero-search-report", game, query: query.trim(), note: note.trim() });
    setDone(true);
  };
  return (
    <div role="dialog" aria-modal="true" aria-label="검색 결과 제보"
      onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}
      style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,.45)", display: "grid", placeItems: "center", padding: 16 }}>
      <div style={{ background: "var(--nx-surface)", color: "var(--nx-text)", borderRadius: 16, padding: 16, width: "min(420px,100%)" }}>
        {done ? (
          <>
            <p role="status">제보가 접수됐어요. 검수 후 반영돼요.</p>
            <button type="button" style={{ minHeight: 44 }} onClick={onClose}>닫기</button>
          </>
        ) : (
          <>
            <p>“{query}” 결과가 없네요. 제보하면 검수 후 채워 넣을게요.</p>
            <input value={note} onChange={(e) => setNote(e.target.value)} aria-label="한줄 메모(선택)"
              placeholder="한줄 메모(선택)" maxLength={200} style={{ width: "100%", minHeight: 44, fontSize: 16 }} />
            {error ? <p role="alert">{error}</p> : null}
            <button type="button" style={{ minHeight: 44 }} onClick={submit}>제보하기</button>
            <button type="button" style={{ minHeight: 44 }} onClick={onClose}>취소</button>
          </>
        )}
      </div>
    </div>
  );
}
