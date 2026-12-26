"use client";
/** 144-B MinimalTipsSection: 한줄팁(120자)·도움이 됐어요·신고.
 *  게이트(150-B): enabled=false 이거나 ugcEnabledGames 에 game 이 없으면
 *  아무것도 렌더하지 않는다(DOM 0).
 *  저장/카운터/신고 처리는 호출자 콜백 계약 — api/** 는 피클 영역.
 *  등록·도움은 낙관 업데이트 후 실패 시 롤백하고, 결과는 aria-live 토스트로 알린다.
 *  151-B: LocalMinimalTips 가 localStorage 로컬 동작으로 실배선한다
 *  (게이트 목록 기본 빈 배열 = 전 게임 DOM 0, 통과 게임만 목록에 넣어 켠다).
 *  onAddTip 이 저장된 id 를 반환하면 임시 id 를 그 id 로 교체해
 *  같은 세션의 도움이 됐어요·신고도 저장본에 정확히 붙는다. */
import { useEffect, useState } from "react";

export const TIP_MAX_LEN = 120;
const PII_RE = /[^\s@]+@[^\s@]+\.[^\s@]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;

export interface MinimalTip { id: string; text: string; helpful: number }

export function MinimalTipsSection({ game, enabled = true, ugcEnabledGames, tips: initialTips, initialHelpedIds = [], initialReportedIds = [], onAddTip, onHelpful, onReport }: {
  game: string;
  /** Feature Flag: false 면 게임과 무관하게 DOM 0. */
  enabled?: boolean;
  /** UGC 오픈 게임 slug 목록. 미포함 게임은 섹션 자체가 없다([] = 전부 비활성). */
  ugcEnabledGames: string[];
  tips: MinimalTip[];
  /** 이 기기에서 이미 도움이 됐어요를 누른 팁 id(새로고침 후 중복 방지). */
  initialHelpedIds?: string[];
  /** 이 기기에서 이미 신고한 팁 id. */
  initialReportedIds?: string[];
  /** 저장된 팁 id 를 반환하면 임시 id 를 교체한다. */
  onAddTip?: (text: string) => void | string | Promise<void | string>;
  onHelpful?: (tipId: string) => void | Promise<void>;
  onReport?: (tipId: string) => void | Promise<void>;
}) {
  const [tips, setTips] = useState<MinimalTip[]>(initialTips);
  const [draft, setDraft] = useState("");
  const [helped, setHelped] = useState<Record<string, boolean>>(
    () => Object.fromEntries(initialHelpedIds.map((id) => [id, true])));
  const [reported, setReported] = useState<Record<string, boolean>>(
    () => Object.fromEntries(initialReportedIds.map((id) => [id, true])));
  const [toast, setToast] = useState("");

  if (!enabled || !ugcEnabledGames.includes(game)) return null;

  const addTip = async () => {
    const text = draft.trim().replace(/\s+/g, " ");
    if (!text) return;
    if (text.length > TIP_MAX_LEN) { setToast(`팁은 ${TIP_MAX_LEN}자 이내로 써 주세요.`); return; }
    if (PII_RE.test(text)) { setToast("이메일·전화번호는 넣을 수 없어요."); return; }
    const temp: MinimalTip = { id: `temp-${Date.now()}`, text, helpful: 0 };
    setTips((prev) => [temp, ...prev]); // 낙관 업데이트
    setDraft("");
    try {
      const savedId = await onAddTip?.(text);
      if (typeof savedId === "string" && savedId) {
        setTips((prev) => prev.map((t) => (t.id === temp.id ? { ...t, id: savedId } : t)));
      }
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

/** 151-B 로컬 실배선: 팁·도움이 됐어요·신고를 이 기기 localStorage 에만 저장한다.
 *  서버 전송·공개 없음(화면에 명시). ugcEnabledGames 기본 빈 배열이라
 *  게이트를 통과한 게임 slug 를 넣어 주기 전에는 전 게임 DOM 0 이고,
 *  내부 컴포넌트를 마운트하지 않아 localStorage 접근도 없다. */
const TIPS_STORE_PREFIX = "nexa:tips:v1:";
const TIPS_STORE_MAX = 100;

interface LocalTipsState {
  tips: MinimalTip[];
  helpedIds: string[];
  reportedIds: string[];
}

function loadLocalTips(game: string): LocalTipsState {
  try {
    const raw = window.localStorage.getItem(TIPS_STORE_PREFIX + game);
    if (!raw) return { tips: [], helpedIds: [], reportedIds: [] };
    const v = JSON.parse(raw) as Partial<LocalTipsState>;
    return {
      tips: Array.isArray(v.tips)
        ? v.tips.filter((t) => t && typeof t.id === "string"
            && typeof t.text === "string" && t.text.length <= TIP_MAX_LEN
            && typeof t.helpful === "number")
          .slice(0, TIPS_STORE_MAX)
        : [],
      helpedIds: Array.isArray(v.helpedIds)
        ? v.helpedIds.filter((id) => typeof id === "string") : [],
      reportedIds: Array.isArray(v.reportedIds)
        ? v.reportedIds.filter((id) => typeof id === "string") : [],
    };
  } catch {
    return { tips: [], helpedIds: [], reportedIds: [] };
  }
}

export function LocalMinimalTips({ game, enabled = true, ugcEnabledGames = [] }: {
  game: string;
  /** Feature Flag: false 면 DOM 0. */
  enabled?: boolean;
  /** 게이트 통과 게임 slug 목록. 기본 빈 배열 = 전 게임 비활성(DOM 0). */
  ugcEnabledGames?: string[];
}) {
  if (!enabled || !ugcEnabledGames.includes(game)) return null;
  return <LocalMinimalTipsInner game={game} ugcEnabledGames={ugcEnabledGames} />;
}

function LocalMinimalTipsInner({ game, ugcEnabledGames }: {
  game: string;
  ugcEnabledGames: string[];
}) {
  const [state, setState] = useState<LocalTipsState | null>(null);

  useEffect(() => { setState(loadLocalTips(game)); }, [game]);

  if (!state) return null; // 저장본을 읽기 전에는 빈 섹션을 깜빡이지 않는다

  const persist = (next: LocalTipsState) => {
    window.localStorage.setItem(TIPS_STORE_PREFIX + game, JSON.stringify(next));
    setState(next);
  };

  return (
    <div data-component="LocalMinimalTips">
      <MinimalTipsSection
        game={game}
        ugcEnabledGames={ugcEnabledGames}
        tips={state.tips}
        initialHelpedIds={state.helpedIds}
        initialReportedIds={state.reportedIds}
        onAddTip={(text) => {
          const tip: MinimalTip = { id: `local-${Date.now()}`, text, helpful: 0 };
          persist({ ...state, tips: [tip, ...state.tips].slice(0, TIPS_STORE_MAX) });
          return tip.id;
        }}
        onHelpful={(tipId) => {
          if (state.helpedIds.includes(tipId)) return;
          persist({
            ...state,
            tips: state.tips.map((t) =>
              t.id === tipId ? { ...t, helpful: t.helpful + 1 } : t),
            helpedIds: [...state.helpedIds, tipId],
          });
        }}
        onReport={(tipId) => {
          if (state.reportedIds.includes(tipId)) return;
          persist({ ...state, reportedIds: [...state.reportedIds, tipId] });
        }}
      />
      <p style={{ margin: "4px 0 0", fontSize: 12, color: "var(--nx-muted)" }}>
        팁은 이 기기에만 저장돼요. 서버 공개는 준비 중입니다.
      </p>
    </div>
  );
}
