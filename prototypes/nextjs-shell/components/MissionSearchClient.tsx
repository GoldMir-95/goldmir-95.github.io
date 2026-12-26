"use client";
/** 141-B MissionSearchClient: 실버 팰리스 임무 검색 클라이언트 껍데기 (운영 미노출).
 *  임무 데이터는 서버(Sheets ISR, 141-A 게이트 뒤)가 props 로 주입한다.
 *  여기서는 필터·0건 상태만 맡고 데이터를 만들지 않는다. */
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
      m.title.toLowerCase().includes(q) || (m.keywords ?? []).some((k) => k.toLowerCase().includes(q)))),
    [missions, q],
  );
  return (
    <section data-component="MissionSearchClient" aria-label="임무 검색">
      <input value={query} onChange={(e) => setQuery(e.target.value)} type="search"
        aria-label="임무 검색어" placeholder="임무 이름 검색"
        style={{ width: "100%", minHeight: 44, fontSize: 16 }} />
      {hits.length === 0 ? (
        <div>
          <p role="status">찾는 임무가 없어요.</p>
          <button type="button" style={{ minHeight: 44 }} onClick={() => onZeroResult?.(query.trim())}>
            3초 제보하기
          </button>
        </div>
      ) : (
        <ul>{hits.map((m) => (
          <li key={m.id}><a href={m.href} style={{ display: "block", minHeight: 44 }}>{m.title}</a></li>
        ))}</ul>
      )}
    </section>
  );
}
