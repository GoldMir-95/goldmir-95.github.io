"use client";
/** 141-B MissionSearchClient: 임무 검색 클라이언트. 임무 데이터는 서버가 props 로
 *  주입하고 여기서는 필터·0건 상태만 맡는다(데이터 발명 없음). */
import { useMemo, useState } from "react";

export interface Mission { id: string; title: string; href: string; keywords?: string[] }

export function MissionSearchClient({ missions, onZeroResult }: {
  missions: Mission[];
  onZeroResult?: (query: string) => void;
}) {
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const hits = useMemo(
    () => (!q ? missions : missions.filter((m) =>
      m.title.toLowerCase().includes(q) ||
      (m.keywords ?? []).some((k) => k.toLowerCase().includes(q)))),
    [missions, q],
  );
  return (
    <section data-component="MissionSearchClient" aria-label="임무 검색">
      <input value={query} onChange={(e) => setQuery(e.target.value)} type="search"
        className="nx141-input" aria-label="임무 검색어" placeholder="임무 이름 검색" />
      {query ? (
        <button type="button" className="nx141-btn" style={{ marginTop: 8 }}
          onClick={() => setQuery("")}>검색어 지우기</button>
      ) : null}
      <p role="status" style={{ color: "var(--nx-muted)", fontSize: 13 }}>
        {hits.length}개 임무
      </p>
      {hits.length === 0 ? (
        <div>
          <p>찾는 임무가 없어요.</p>
          <button type="button" className="nx141-btn"
            onClick={() => onZeroResult?.(query.trim())}>3초 제보하기</button>
        </div>
      ) : (
        <ul style={{ listStyle: "none", margin: 0, padding: 0 }}>
          {hits.map((m) => (
            <li key={m.id}><a className="nx141-link" href={m.href}>{m.title}</a></li>
          ))}
        </ul>
      )}
    </section>
  );
}
