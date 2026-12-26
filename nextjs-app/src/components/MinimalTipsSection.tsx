"use client";
/** 144-B MinimalTipsSection: 한줄팁(120자)·도움이 됐어요·신고.
 *  게이트: ugcEnabledGames 에 game 이 없으면 아무것도 렌더하지 않는다(DOM 0).
 *  저장/카운터/신고 처리는 호출자 콜백 계약 — api/** 는 피클 영역.
 *  등록·도움은 낙관 업데이트 후 실패 시 롤백하고, 결과는 aria-live 토스트로 알린다. */
import { useState } from "react";

export const TIP_MAX_LEN = 120;
const PII_RE = /[^\s@]+@[^\s@]+\.[^\s@]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;

export interface MinimalTip { id: string; text: string; helpful: number }

export function MinimalTipsSection({ game, ugcEnabledGames, tips: initialTips, onAddTip, onHelpful, onReport }: {
  game: string;
  /** UGC 오픈 게임 slug 목록. 미포함 게임은 섹션 자체가 없다. */
  ugcEnabledGames: string[];
  tips: MinimalTip[];
  onAddTip?: (text: string) => void | Promise<void>;
  onHelpful?: (tipId: string) => void | Promise<void>;
  onReport?: (tipId: string) => void | Promise<void>;
}) {
  const [tips, setTips] = useState<MinimalTip[]>(initialTips);
  const [draft, setDraft] = useState("");
  const [helped, setHelped] = useState<Record<string, boolean>>({});
  const [reported, setReported] = useState<Record<string, boolean>>({});
  const [toast, setToast] = useState("");

  if (!ugcEnabledGames.includes(game)) return null;

  const addTip = async () => {
    const text = draft.trim().replace(/\s+/g, " ");
    if (!text) return;
    if (text.length > TIP_MAX_LEN) { setToast(`팁은 ${TIP_MAX_LEN}자 이내로 써 주세요.`); return; }
    if (PII_RE.test(text)) { setToast("이메일·전화번호는 넣을 수 없어요."); return; }
    const temp: MinimalTip = { id: `temp-${Date.now()}`, text, helpful: 0 };
    setTips((prev) => [temp, ...prev]); // 낙관 업데이트
    setDraft("");
    try {
      await onAddTip?.(text);
      setToast("팁이 등록됐어요.");
    } catch {
      setTips((prev) => prev.filter((t) => t.id !== temp.id)); // 롤백
      setDraft(text);
      setToast("등록에 실패해 되돌렸어요. 다시 시도해 주세요.");
    }
  };

  const markHelpful = async (tipId: string) => {
    if (helped[tipId]) return; // 같은 기기 중복 방지
    setHelped((h) => ({ ...h, [tipId]: true }));
    setTips((prev) => prev.map((t) => (t.id === tipId ? { ...t, helpful: t.helpful + 1 } : t)));
    try {
      await onHelpful?.(tipId);
    } catch {
      setHelped((h) => ({ ...h, [tipId]: false })); // 롤백
      setTips((prev) => prev.map((t) => (t.id === tipId ? { ...t, helpful: t.helpful - 1 } : t)));
      setToast("반영에 실패해 되돌렸어요.");
    }
  };

  const report = async (tipId: string) => {
    if (reported[tipId]) return;
    setReported((r) => ({ ...r, [tipId]: true }));
    try {
      await onReport?.(tipId);
      setToast("신고가 접수됐어요. 검수 후 조치해요.");
    } catch {
      setReported((r) => ({ ...r, [tipId]: false }));
      setToast("신고에 실패했어요. 다시 시도해 주세요.");
    }
  };

  return (
    <section data-component="MinimalTipsSection" aria-label="한줄 팁" style={{ color: "var(--nx-text)" }}>
      <h2 style={{ fontSize: 15, margin: "0 0 8px" }}>한줄 팁</h2>
      {tips.length === 0 ? (
        <p role="status">아직 팁이 없어요. 첫 팁을 남겨 보세요.</p>
      ) : (
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 6 }}>
          {tips.map((t) => (
            <li key={t.id} style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <span style={{ flex: 1 }}>{t.text}</span>
              <button type="button" style={{ minHeight: 44 }} disabled={!!helped[t.id]}
                aria-pressed={!!helped[t.id]} onClick={() => void markHelpful(t.id)}>
                도움이 됐어요 {t.helpful}
              </button>
              <button type="button" style={{ minHeight: 44 }} disabled={!!reported[t.id]}
                aria-label="이 팁 신고" onClick={() => void report(t.id)}>
                {reported[t.id] ? "신고됨" : "신고"}
              </button>
            </li>
          ))}
        </ul>
      )}
      <div style={{ display: "flex", gap: 8, alignItems: "center", marginTop: 8 }}>
        <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={TIP_MAX_LEN}
          aria-label="한줄 팁" placeholder={`한줄 팁(${TIP_MAX_LEN}자 이내)`}
          style={{ flex: 1, minHeight: 44, fontSize: 16 }} />
        <span aria-hidden="true" style={{ color: "var(--nx-muted)", fontSize: 12 }}>
          {draft.length}/{TIP_MAX_LEN}
        </span>
        <button type="button" style={{ minHeight: 44 }} onClick={() => void addTip()}>등록</button>
      </div>
      <div aria-live="polite" role="status" style={{ minHeight: 20, fontSize: 13, color: "var(--nx-muted)" }}>
        {toast}
      </div>
    </section>
  );
}
