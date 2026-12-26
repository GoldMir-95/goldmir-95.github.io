"use client";
/** 143-B 미니멀 한줄팁 & 도움이 됐어요 UI (운영 미노출, KPI 게이트 뒤 선택적 오픈).
 *  kpiGatePassed 가 true 가 아니면 아무것도 렌더하지 않는다(기본 닫힘).
 *  팁 데이터·카운터 저장은 143-A 스키마 게이트 뒤라 호출자 주입/콜백으로만 연결한다.
 *  React 텍스트 렌더라 XSS 이스케이프는 프레임워크가 보장한다. */
import { useState } from "react";

export interface OneLineTip { id: string; text: string; helpful: number }

export function OneLineTips({ kpiGatePassed, tips, onAddTip, onHelpful }: {
  kpiGatePassed: boolean;
  tips: OneLineTip[];
  onAddTip?: (text: string) => void;
  onHelpful?: (tipId: string) => void;
}) {
  const [draft, setDraft] = useState("");
  const [helped, setHelped] = useState<Record<string, boolean>>({});
  if (!kpiGatePassed) return null;
  return (
    <section data-component="OneLineTips" aria-label="한줄 팁" style={{ color: "var(--nx-text)" }}>
      <ul style={{ listStyle: "none", padding: 0 }}>
        {tips.map((t) => (
          <li key={t.id} style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <span style={{ flex: 1 }}>{t.text}</span>
            <button type="button" style={{ minHeight: 44 }} disabled={!!helped[t.id]}
              aria-pressed={!!helped[t.id]}
              onClick={() => { setHelped((h) => ({ ...h, [t.id]: true })); onHelpful?.(t.id); }}>
              도움이 됐어요 {t.helpful + (helped[t.id] ? 1 : 0)}
            </button>
          </li>
        ))}
      </ul>
      <div style={{ display: "flex", gap: 8 }}>
        <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={80}
          aria-label="한줄 팁" placeholder="한줄 팁(80자 이내)"
          style={{ flex: 1, minHeight: 44, fontSize: 16 }} />
        <button type="button" style={{ minHeight: 44 }}
          onClick={() => { if (draft.trim()) { onAddTip?.(draft.trim()); setDraft(""); } }}>
          등록
        </button>
      </div>
    </section>
  );
}
