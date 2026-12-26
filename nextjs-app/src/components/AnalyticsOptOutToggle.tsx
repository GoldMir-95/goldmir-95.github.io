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
      <input type="checkbox" checked={optedOut} style={{ width: 22, height: 22 }}
        onChange={(e) => { setOptedOut(e.target.checked); onChange?.(e.target.checked); }} />
      방문 분석 수집 거부
      <span className="nx141-badge">{optedOut ? "수집 안 함" : "수집 허용"}</span>
    </label>
  );
}
