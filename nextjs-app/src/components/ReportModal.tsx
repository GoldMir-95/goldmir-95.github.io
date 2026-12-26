"use client";
/** 143-B ReportModal: 0건·오류 제보 모달 (2필드: 제목·내용, 3초 제보).
 *  150-B 마감: Esc/포커스 트랩을 document 캡처 리스너로 올려 포커스가
 *  다이얼로그 밖에 있어도 동작하고, aria-labelledby/describedby·aria-invalid,
 *  배경 스크롤 잠금, 제출 중 닫기 차단을 갖춘다.
 *  전송은 호출자 콜백(onSubmit) 계약 — api/** 는 피클 영역이라 여기서 호출하지 않는다.
 *  시트 draft 대기열 계약: payload 는 항상 status:"draft" 로 넘어가며,
 *  호출자는 시트에 draft 행으로 쌓고 검수 후에만 반영한다(즉시 공개 금지).
 *  PII(이메일·전화번호) 패턴이면 경고하고 제출을 막는다. 제출 중·같은 내용 재제출은
 *  중복 방지한다. 닫을 때 원래 포커스 복원. enabled=false 면 DOM 0. */
import { useEffect, useId, useRef, useState } from "react";

const PII_RE = /[^\s@]+@[^\s@]+\.[^\s@]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;

export interface ReportContext { game?: string; pagePath?: string; kind?: string }
export interface ReportPayload {
  title: string; body: string;
  /** 시트 draft 대기열 상태 — 검수 전 공개 금지. */
  status: "draft";
  /** 제출 시각(ISO). 대기열 정렬·만료 판단용. */
  queuedAt: string;
  context: ReportContext;
}

export function ReportModal({ open, enabled = true, initialTitle = "", context = {}, onClose, onSubmit }: {
  open: boolean;
  /** Feature Flag: false 면 open 이어도 DOM 0. */
  enabled?: boolean;
  initialTitle?: string;
  context?: ReportContext;
  onClose: () => void;
  onSubmit: (payload: ReportPayload) => void | Promise<void>;
}) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const titleId = `report-title-${uid}`;
  const descId = `report-desc-${uid}`;
  const piiId = `report-pii-warning-${uid}`;
  const errorId = `report-error-${uid}`;
  const [title, setTitle] = useState(initialTitle);
  const [body, setBody] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const dialogRef = useRef<HTMLDivElement>(null);
  const lastSentRef = useRef<string>("");
  const restoreFocusRef = useRef<Element | null>(null);
  const submittingRef = useRef(false);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const active = open && enabled;
  useEffect(() => {
    if (!active) return;
    setTitle(initialTitle);
    setBody("");
    setDone(false);
    setError("");
    restoreFocusRef.current = document.activeElement;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden"; // 배경 스크롤 잠금
    dialogRef.current
      ?.querySelector<HTMLElement>("input,textarea,button:not([disabled])")?.focus();
    // 포커스가 다이얼로그 밖에 있어도 Esc/Tab 트랩이 동작하도록 document 캡처
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (submittingRef.current) return; // 제출 중 닫기 차단(중복·유실 방지)
        e.preventDefault(); onCloseRef.current(); return;
      }
      if (e.key !== "Tab") return;
      const els = Array.from(dialogRef.current?.querySelectorAll<HTMLElement>(
        "input:not([disabled]),textarea:not([disabled]),button:not([disabled]),a[href]") ?? []);
      if (els.length === 0) { e.preventDefault(); return; }
      const firstEl = els[0];
      const lastEl = els[els.length - 1];
      const inside = dialogRef.current?.contains(document.activeElement);
      if (!inside) { // 포커스 탈출 시 다이얼로그로 회수
        e.preventDefault();
        (e.shiftKey ? lastEl : firstEl).focus();
      } else if (e.shiftKey && document.activeElement === firstEl) {
        e.preventDefault(); lastEl.focus();
      } else if (!e.shiftKey && document.activeElement === lastEl) {
        e.preventDefault(); firstEl.focus();
      }
    };
    document.addEventListener("keydown", onKey, true);
    return () => {
      document.removeEventListener("keydown", onKey, true);
      document.body.style.overflow = prevOverflow;
      const el = restoreFocusRef.current;
      if (el instanceof HTMLElement && el.isConnected) el.focus();
    };
  }, [active, initialTitle]);

  if (!active) return null;

  const piiFound = PII_RE.test(title) || PII_RE.test(body);

  const submit = async () => {
    const payload: ReportPayload = {
      title: title.trim(), body: body.trim(),
      status: "draft", queuedAt: new Date().toISOString(), context,
    };
    if (!payload.title) { setError("제목을 입력해 주세요."); return; }
    if (piiFound) { setError("이메일·전화번호 같은 개인정보는 넣을 수 없어요."); return; }
    const key = `${payload.title}\n${payload.body}`;
    if (submitting || lastSentRef.current === key) return; // 중복 제출 방지
    submittingRef.current = true;
    setSubmitting(true);
    setError("");
    try {
      await onSubmit(payload);
      lastSentRef.current = key;
      setDone(true);
    } catch {
      setError("전송에 실패했어요. 잠시 후 다시 시도해 주세요.");
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  };

  return (
    <div onClick={() => { if (!submitting) onClose(); }}
      style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,.45)", display: "grid", placeItems: "center", padding: 16, zIndex: 60 }}>
      <div ref={dialogRef} role="dialog" aria-modal="true"
        aria-labelledby={titleId} aria-describedby={descId}
        onClick={(e) => e.stopPropagation()}
        style={{ background: "var(--nx-surface)", color: "var(--nx-text)", borderRadius: 16, padding: 16, width: "min(420px,100%)", display: "grid", gap: 10 }}>
        {done ? (
          <>
            <h2 id={titleId} style={{ fontSize: 16, margin: 0 }}>제보하기</h2>
            <p id={descId} role="status" style={{ margin: 0 }}>제보가 접수됐어요. 검수 대기열(draft)에 쌓였고, 검수 후 반영돼요.</p>
            <button type="button" style={{ minHeight: 44 }} onClick={onClose}>닫기</button>
          </>
        ) : (
          <>
            <h2 id={titleId} style={{ fontSize: 16, margin: 0 }}>제보하기</h2>
            <p id={descId} style={{ margin: 0, fontSize: 13, color: "var(--nx-muted)" }}>
              제목 한 줄이면 3초면 돼요. 검수 대기열(draft)에 쌓여 검수 후 반영돼요.
            </p>
            <label style={{ display: "grid", gap: 4 }}>
              제목
              <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80}
                aria-label="제보 제목" aria-invalid={piiFound || undefined}
                aria-describedby={piiFound ? piiId : error ? errorId : undefined}
                placeholder="예: 임무 이름 검색 결과 없음"
                style={{ minHeight: 44, fontSize: 16 }} />
            </label>
            <label style={{ display: "grid", gap: 4 }}>
              내용
              <textarea value={body} onChange={(e) => setBody(e.target.value)} maxLength={500} rows={4}
                aria-label="제보 내용" aria-invalid={piiFound || undefined}
                aria-describedby={piiFound ? piiId : error ? errorId : undefined}
                placeholder="무엇이 없거나 틀렸는지 한두 줄로 알려 주세요"
                style={{ fontSize: 16 }} />
            </label>
            {piiFound ? (
              <p id={piiId} role="alert" style={{ margin: 0, color: "var(--nx-down, #b91c1c)" }}>
                이메일·전화번호 같은 개인정보는 넣을 수 없어요. 지우고 다시 시도해 주세요.
              </p>
            ) : null}
            {error && !piiFound ? <p id={errorId} role="alert" style={{ margin: 0 }}>{error}</p> : null}
            <div style={{ display: "flex", gap: 8 }}>
              <button type="button" style={{ minHeight: 44, flex: 1 }} disabled={submitting || piiFound}
                onClick={() => void submit()}>
                {submitting ? "보내는 중…" : "제보하기"}
              </button>
              <button type="button" style={{ minHeight: 44 }} disabled={submitting}
                onClick={onClose}>취소 (Esc)</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
