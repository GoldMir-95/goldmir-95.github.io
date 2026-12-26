/* 통합 이관: prototypes/nextjs-shell/components/primitives.tsx 에서 복사 — nextjs-app 밖 import(Turbopack workspace root 거부·tsc react 해석 실패) 해소. 원본 프로토타입은 게이트 뒤 참조로 유지. */
/**
 * 142-B 공용 프리미티브 계약 (운영 미노출).
 * 정적 사이트의 .nx138-chip / 카드 / 진행바와 같은 토큰·터치 규격(44px)을 쓴다.
 */
import type { ButtonHTMLAttributes, ReactNode } from "react";

export function Chip(props: ButtonHTMLAttributes<HTMLButtonElement> & { pressed?: boolean }) {
  const { pressed, ...rest } = props;
  return (
    <button
      type="button"
      className="nx138-chip"
      aria-pressed={pressed == null ? undefined : pressed}
      style={{ minHeight: 44 }}
      {...rest}
    />
  );
}

export function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section
      style={{
        background: "var(--nx-surface)",
        color: "var(--nx-text)",
        border: "1px solid var(--nx-border-solid)",
        borderRadius: 16,
        padding: 14,
      }}
    >
      <h2 style={{ fontSize: 15, margin: "0 0 8px" }}>{title}</h2>
      {children}
    </section>
  );
}

export function ReadingProgress({ pct }: { pct: number }) {
  const clamped = Math.min(100, Math.max(0, Math.round(pct)));
  return (
    <div
      role="progressbar"
      aria-label="읽기 진행"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={clamped}
      data-component="GuideReadingProgress"
      style={{ height: 3, width: `${clamped}%`, background: "var(--nx-accent)" }}
    />
  );
}
