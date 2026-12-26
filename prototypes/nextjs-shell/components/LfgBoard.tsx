"use client";
/** 144-B 미니멀 파티 Duo/LFG 모집 보드 UI (운영 미노출, KPI 게이트 뒤).
 *  모집글 데이터·만료 청소·신고/차단은 144-A 스키마 게이트 뒤라 props/콜백 계약만 둔다.
 *  게이트 닫힘 시 렌더 없음. 만료된 글은 호출자가 걸러 주입한다(lfg.js listActive 계약). */
import { useState } from "react";

export interface LfgPost {
  id: string; game: string; title: string;
  purpose?: string; mic?: boolean; expiresAt: number;
}

export function LfgBoard({ kpiGatePassed, posts, now, onCreate, onReport }: {
  kpiGatePassed: boolean;
  posts: LfgPost[];
  now: number;
  onCreate?: (input: { game: string; title: string; mic: boolean }) => void;
  onReport?: (postId: string) => void;
}) {
  const [title, setTitle] = useState("");
  const [mic, setMic] = useState(false);
  if (!kpiGatePassed) return null;
  const active = posts.filter((p) => p.expiresAt > now);
  return (
    <section data-component="LfgBoard" aria-label="파티 모집" style={{ color: "var(--nx-text)" }}>
      {active.length === 0 ? <p role="status">지금 모집 중인 파티가 없어요.</p> : (
        <ul style={{ listStyle: "none", padding: 0 }}>
          {active.map((p) => (
            <li key={p.id} style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <span style={{ flex: 1 }}>
                {p.title} · {p.game}{p.purpose ? ` · ${p.purpose}` : ""}{p.mic ? " · 마이크" : ""}
              </span>
              <button type="button" style={{ minHeight: 44 }} onClick={() => onReport?.(p.id)}>신고</button>
            </li>
          ))}
        </ul>
      )}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={60}
          aria-label="모집 제목" placeholder="예: 듀오 같이 하실 분"
          style={{ flex: 1, minHeight: 44, fontSize: 16 }} />
        <label style={{ display: "flex", alignItems: "center", gap: 6, minHeight: 44 }}>
          <input type="checkbox" checked={mic} onChange={(e) => setMic(e.target.checked)} /> 마이크
        </label>
        <button type="button" style={{ minHeight: 44 }}
          onClick={() => { if (title.trim()) { onCreate?.({ game: "", title: title.trim(), mic }); setTitle(""); } }}>
          모집하기
        </button>
      </div>
    </section>
  );
}
