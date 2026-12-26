"use client";
/** 143-B ReportModal: 0건·오류 제보 모달 (2필드: 제목·내용).
 *  전송은 호출자 콜백(onSubmit) 계약 — api/** 는 피클 영역이라 여기서 호출하지 않는다.
 *  PII(이메일·전화번호) 패턴이면 경고하고 제출을 막는다. 제출 중·같은 내용 재제출은
 *  중복 방지한다. Esc 닫기, 포커스 트랩, 닫을 때 원래 포커스 복원. */
import { useEffect, useRef, useState } from "react";

const PII_RE = /[^\s@]+@[^\s@]+\.[^\s@]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;

export interface ReportPayload { title: string; body: string }

export function ReportModal({ open, initialTitle = "", onClose, onSubmit }: {
  open: boolean;
  initialTitle?: string;
  onClose: () => void;
  onSubmit: (payload: ReportPayload) => void | Promise<void>;
}) {
  const [title, setTitle] = useState(initialTitle);
  const [body, setBody] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const dialogRef = useRef<HTMLDivElement>(null);
  const lastSentRef = useRef<string>("");
  const restoreFocusRef = useRef<Element | null>(null);

  useEffect(() => {
    if (!open) return;
    setTitle(initialTitle);
    setDone(false);
    setError("");
    restoreFocusRef.current = document.activeElement;
    const first = dialogRef.current?.querySelector<HTMLElement>("input,textarea,button");
    first?.focus();
    return () => {
      if (restoreFocusRef.current instanceof HTMLElement) restoreFocusRef.current.focus();
    };
  }, [open, initialTitle]);

  if (!open) return null;

  const piiFound = PII_RE.test(title) || PII_RE.test(body);

  const submit = async () => {
    const payload = { title: title.trim(), body: body.trim() };
    if (!payload.title) { setError("제목을 입력해 주세요."); return; }
    if (piiFound) { setError("이메일·전화번호 같은 개인정보는 넣을 수 없어요."); return; }
    const key = `${payload.title}\n${payload.body}`;
    if (submitting || lastSentRef.current === key) return; // 중복 제출 방지
    setSubmitting(true);
    setError("");
    try {
      await onSubmit(payload);
      lastSentRef.current = key;
      setDone(true);
    } catch {
      setError("전송에 실패했어요. 잠시 후 다시 시도해 주세요.");
    } finally {
      setSubmitting(false);
    }
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") { onClose(); return; }
    if (e.key !== "Tab") return;
    // 포커스 트랩: 다이얼로그 안 포커스 가능 요소만 순환
    const els = Array.from(
      dialogRef.current?.querySelectorAll<HTMLElement>(
        "input,textarea,button:not([disabled]),a[href]") ?? [],
    );
    if (els.length === 0) return;
    const firstEl = els[0];
    const lastEl = els[els.length - 1];
    if (e.shiftKey && document.activeElement === firstEl) {
      e.preventDefault(); lastEl.focus();
    } else if (!e.shiftKey && document.activeElement === lastEl) {
      e.preventDefault(); firstEl.focus();
    }
  };

  return (
    <div role="dialog" aria-modal="true" aria-label="제보하기" onKeyDown={onKeyDown}
      style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,.45)", display: "grid", placeItems: "center", padding: 16, zIndex: 60 }}>
      <div ref={dialogRef}
        style={{ background: "var(--nx-surface)", color: "var(--nx-text)", borderRadius: 16, padding: 16, width: "min(420px,100%)", display: "grid", gap: 10 }}>
        {done ? (
          <>
            <p role="status" style={{ margin: 0 }}>제보가 접수됐어요. 검수 후 반영돼요.</p>
            <button type="button" style={{ minHeight: 44 }} onClick={onClose}>닫기</button>
          </>
        ) : (
          <>
            <h2 style={{ fontSize: 16, margin: 0 }}>제보하기</h2>
            <label style={{ display: "grid", gap: 4 }}>
              제목
              <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80}
                aria-label="제보 제목" placeholder="예: 임무 이름 검색 결과 없음"
                style={{ minHeight: 44, fontSize: 16 }} />
            </label>
            <label style={{ display: "grid", gap: 4 }}>
              내용
              <textarea value={body} onChange={(e) => setBody(e.target.value)} maxLength={500} rows={4}
                aria-label="제보 내용" aria-describedby={piiFound ? "report-pii-warning" : undefined}
                placeholder="무엇이 없거나 틀렸는지 한두 줄로 알려 주세요"
                style={{ fontSize: 16 }} />
            </label>
            {piiFound ? (
              <p id="report-pii-warning" role="alert" style={{ margin: 0, color: "var(--nx-down, #b91c1c)" }}>
                이메일·전화번호 같은 개인정보는 넣을 수 없어요. 지우고 다시 시도해 주세요.
              </p>
            ) : null}
            {error && !piiFound ? <p role="alert" style={{ margin: 0 }}>{error}</p> : null}
            <div style={{ display: "flex", gap: 8 }}>
              <button type="button" style={{ minHeight: 44, flex: 1 }} disabled={submitting || piiFound}
                onClick={() => void submit()}>
                {submitting ? "보내는 중…" : "제보하기"}
              </button>
              <button type="button" style={{ minHeight: 44 }} onClick={onClose}>취소</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
