"use client";
/** 141-B GlobalSearchModal: 전역 검색 모달. 결과는 호출자 주입, 0건이면
 *  onZeroResult 로 3초 제보에 연결. Esc 닫기·aria-modal·자동 포커스·배경 클릭 닫기. */
import { useEffect, useRef, useState } from "react";

export interface SearchHit { id: string; title: string; href: string; game: string }

export function GlobalSearchModal({ open, onClose, search, onZeroResult }: {
  open: boolean;
  onClose: () => void;
  search: (query: string) => SearchHit[];
  onZeroResult?: (query: string) => void;
}) {
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  useEffect(() => { if (open) inputRef.current?.focus(); }, [open ]);
  if (!open) return null;
  const q = query.trim();
  const hits = q ? search(q) : [];
  return (
    <div role="dialog" aria-modal="true" aria-label="전역 검색" data-component="GlobalSearchModal"
      onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,.45)",
        display: "grid", placeItems: "start center", padding: 16, zIndex: 50 }}>
      <div style={{ background: "var(--nx-surface)", color: "var(--nx-text)",
        borderRadius: 16, padding: 16, width: "min(560px,100%)", boxSizing: "border-box" }}>
        <input ref={inputRef} value={query} onChange={(e) => setQuery(e.target.value)}
          type="search" className="nx141-input" aria-label="검색어"
          placeholder="게임·공략·쿠폰 검색" />
        {q && hits.length === 0 ? (
          <div>
            <p role="status">검색 결과가 없어요.</p>
            <button type="button" className="nx141-btn" onClick={() => onZeroResult?.(q)}>
              3초 제보하기
            </button>
          </div>
        ) : (
          <ul style={{ listStyle: "none", margin: "8px 0 0", padding: 0 }}>
            {hits.map((h) => (
              <li key={h.id}>
                <a className="nx141-link" href={h.href}>{h.title} · {h.game}</a>
              </li>
            ))}
          </ul>
        )}
        <button type="button" className="nx141-btn" onClick={onClose}
          style={{ marginTop: 12 }}>닫기</button>
      </div>
    </div>
  );
}
