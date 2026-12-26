"use client";
/** 141-B AnalyticsOptOutToggle: 분석 수집 거부 토글.
 *  기본값은 수집 안 함(opt-in 전제, 동의 전 수집 없음). 저장·GA 로드는 호출자 몫. */
import { useState } from "react";

export function AnalyticsOptOutToggle({ initialOptedOut = true, onChange }: {
  initialOptedOut?: boolean;
  onChange?: (optedOut: boolean) => void;
}) {
  const [optedOut, setOptedOut] = useState(initialOptedOut);
  return (
    <label data-component="AnalyticsOptOutToggle"
      style={{ display: "flex", alignItems: "center", gap: 12, minHeight: 44,
        color: "var(--nx-text)", cursor: "pointer" }}>
      <input type="checkbox" checked={optedOut} aria-describedby="nx-optout-desc" style={{ width: 22, height: 22, flexShrink: 0 }}
        onChange={(e) => { setOptedOut(e.target.checked); onChange?.(e.target.checked); }} />
      <span>방문 분석 수집 거부
        <span id="nx-optout-desc" style={{ display: "block", fontSize: 12, color: "var(--nx-muted)" }}>
          동의 전에는 수집하지 않아요. 언제든 바꿀 수 있어요.
        </span>
      </span>
      <span className="nx141-badge">{optedOut ? "수집 안 함" : "수집 허용"}</span>
    </label>
  );
}
