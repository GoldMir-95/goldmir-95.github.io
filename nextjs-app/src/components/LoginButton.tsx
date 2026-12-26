"use client";
/** 151-B 헤더 우측 미니멀 로그인 버튼 + 소셜 로그인 모달.
 *  실제 Auth/백엔드는 아직 없다: 제공자 버튼은 UI 계약만 있고, 기본 동작은
 *  "아직 연결되지 않았어요"라는 준비 상태 정직 표기다(가짜 로그인 성공·가짜 세션 금지).
 *  실연동 시 호출자가 onProviderSelect 로 OAuth 시작을 주입한다(api/** 는 피클 영역).
 *  비로그인에도 검색·도구는 그대로 쓸 수 있다는 안내를 모달에 명시한다.
 *  enabled=false 면 버튼·모달·헤더 예약 스타일까지 DOM 0.
 *  헤더 본체는 app/_shell.tsx(151-B 소유권 밖)라, layout 에서 이 컴포넌트를
 *  고정 위치로 얹고 헤더 우측 공간만 예약한다. 통합 시 _shell 헤더 안으로
 *  옮기면 예약 스타일은 지울 수 있다. */
import { useEffect, useId, useRef, useState } from "react";

export type LoginProvider = "google" | "discord" | "kakao";

export const LOGIN_PROVIDERS: { id: LoginProvider; label: string }[] = [
  { id: "google", label: "Google" },
  { id: "discord", label: "Discord" },
  { id: "kakao", label: "카카오" },
];

export function LoginButton({ enabled = true, onProviderSelect }: {
  /** Feature Flag: false 면 DOM 0. */
  enabled?: boolean;
  /** 실 Auth 연동 시 OAuth 시작 콜백. 미주입이면 준비 중 안내만 한다. */
  onProviderSelect?: (provider: LoginProvider) => void;
}) {
  const [open, setOpen] = useState(false);
  const [notice, setNotice] = useState("");
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const titleId = `login-title-${uid}`;
  const descId = `login-desc-${uid}`;
  const dialogRef = useRef<HTMLDivElement>(null);
  const restoreFocusRef = useRef<Element | null>(null);

  useEffect(() => {
    if (!open) return;
    setNotice("");
    restoreFocusRef.current = document.activeElement;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden"; // 배경 스크롤 잠금
    dialogRef.current
      ?.querySelector<HTMLElement>("button:not([disabled])")?.focus();
    // 포커스가 다이얼로그 밖에 있어도 Esc/Tab 트랩이 동작하도록 document 캡처
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); setOpen(false); return; }
      if (e.key !== "Tab") return;
      const els = Array.from(dialogRef.current?.querySelectorAll<HTMLElement>(
        "button:not([disabled]),a[href]") ?? []);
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
  }, [open]);

  if (!enabled) return null;

  const selectProvider = (provider: LoginProvider, label: string) => {
    if (onProviderSelect) { onProviderSelect(provider); return; }
    // 가짜 로그인 성공 금지: 연결 전 상태를 그대로 알린다.
    setNotice(`${label} 로그인은 아직 연결되지 않았어요. 준비가 끝나면 여기서 바로 로그인할 수 있어요.`);
  };

  return (
    <>
      {/* 헤더 우측 예약 공간: 검색 버튼이 로그인 버튼과 겹치지 않게 한다 */}
      <style>{`[data-component="SiteHeader"]{padding-right:96px!important}`}</style>
      <button type="button" data-component="LoginButton" aria-haspopup="dialog"
        onClick={() => setOpen(true)}
        style={{
          position: "fixed", top: 6, right: 12, zIndex: 41,
          minHeight: 44, minWidth: 64, padding: "0 14px", borderRadius: 999,
          border: "1px solid var(--nx-border-solid)", background: "var(--nx-surface)",
          color: "var(--nx-text)", font: "inherit", fontWeight: 700, cursor: "pointer",
        }}>
        로그인
      </button>
      {open ? (
        <div onClick={() => setOpen(false)}
          style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,.45)", display: "grid", placeItems: "center", padding: 16, zIndex: 60 }}>
          <div ref={dialogRef} role="dialog" aria-modal="true"
            aria-labelledby={titleId} aria-describedby={descId}
            onClick={(e) => e.stopPropagation()}
            style={{ background: "var(--nx-surface)", color: "var(--nx-text)", borderRadius: 16, padding: 16, width: "min(360px,100%)", display: "grid", gap: 10 }}>
            <h2 id={titleId} style={{ fontSize: 16, margin: 0 }}>로그인</h2>
            <p id={descId} style={{ margin: 0, fontSize: 13, color: "var(--nx-muted)" }}>
              로그인 없이도 검색과 도구는 100% 무료로 쓸 수 있어요.
              로그인은 고정게임·게이머 명함을 기기 간에 동기화하기 위한 준비 중 기능이에요.
            </p>
            {LOGIN_PROVIDERS.map((p) => (
              <button key={p.id} type="button" className="nx141-btn" style={{ minHeight: 44 }}
                onClick={() => selectProvider(p.id, p.label)}>
                {p.label}로 계속하기
                {onProviderSelect ? null : (
                  <span style={{ marginLeft: 8, fontSize: 12, color: "var(--nx-muted)" }}>준비 중</span>
                )}
              </button>
            ))}
            <div aria-live="polite" role="status"
              style={{ minHeight: 20, fontSize: 13, color: "var(--nx-muted)" }}>
              {notice}
            </div>
            <button type="button" className="nx141-btn" style={{ minHeight: 44 }} onClick={() => setOpen(false)}>
              닫기 (Esc)
            </button>
          </div>
        </div>
      ) : null}
    </>
  );
}
