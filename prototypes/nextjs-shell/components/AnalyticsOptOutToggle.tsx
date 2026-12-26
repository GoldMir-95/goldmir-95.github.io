"use client";
/** 141-B AnalyticsOptOutToggle: 분석 수집 거부 토글 (운영 미노출).
 *  기본값은 수집 안 함(opt-in 전제). 동의 상태 저장·GA 로드는 호출자 몫이며
 *  이 컴포넌트는 거부 선택을 즉시 반영하는 UI 계약만 제공한다. */
import { useState } from "react";

export function AnalyticsOptOutToggle({ initialOptedOut = true, onChange }: {
  initialOptedOut?: boolean;
  onChange?: (optedOut: boolean) => void;
}) {
  const [optedOut, setOptedOut] = useState(initialOptedOut);
  return (
    <label data-component="AnalyticsOptOutToggle"
      style={{ display: "flex", alignItems: "center", gap: 12, minHeight: 44, color: "var(--nx-text)" }}>
      <input type="checkbox" checked={optedOut} style={{ width: 22, height: 22 }}
        onChange={(e) => { setOptedOut(e.target.checked); onChange?.(e.target.checked); }} />
      방문 분석 수집 거부
    </label>
  );
}
