"use client";
/** 141-B GlobalSearchModal: 전역 검색 모달 껍데기 (운영 미노출).
 *  결과 데이터는 호출자 주입(실검색 로그·인덱스는 141-A 게이트 뒤). 0건이면
 *  onZeroResult 로 142-B 제보 모달에 연결한다. Esc 닫기·aria-modal·자동 포커스. */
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
  const hits = query.trim() ? search(query.trim()) : [];
  return (
    <div role="dialog" aria-modal="true" aria-label="전역 검색"
      onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}
      style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,.45)", display: "grid", placeItems: "start center", padding: 16 }}>
      <div style={{ background: "var(--nx-surface)", color: "var(--nx-text)", borderRadius: 16, padding: 16, width: "min(560px,100%)" }}>
        <input ref={inputRef} value={query} onChange={(e) => setQuery(e.target.value)}
          type="search" aria-label="검색어" placeholder="게임·공략·쿠폰 검색"
          style={{ width: "100%", minHeight: 44, fontSize: 16 }} />
        {query.trim() && hits.length === 0 ? (
          <div>
            <p role="status">검색 결과가 없어요.</p>
            <button type="button" style={{ minHeight: 44 }} onClick={() => onZeroResult?.(query.trim())}>
              3초 제보하기
            </button>
          </div>
        ) : (
          <ul>{hits.map((h) => (
            <li key={h.id}><a href={h.href} style={{ display: "block", minHeight: 44 }}>{h.title} · {h.game}</a></li>
          ))}</ul>
        )}
        <button type="button" style={{ minHeight: 44 }} onClick={onClose}>닫기</button>
      </div>
    </div>
  );
}
