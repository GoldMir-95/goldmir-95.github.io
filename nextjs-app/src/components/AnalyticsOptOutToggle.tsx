"use client";
/** 141-B AnalyticsOptOutToggle: 분석 수집 거부 토글.
 *  205-B: 실제 상태는 localStorage nexa:analytics:optout=1 이 기준(opt-out 모델)이며
 *  마운트 시 저장값으로 동기화하고 변경 시 저장한다. 진입 1회 pageview 비컨도 여기서 마운트한다
 *  (푸터에 항상 렌더되므로 app/layout 수정 없이 실제 마운트 지점에 배선). */
import { useEffect, useState } from "react";
import { AnalyticsBeacon } from "./AnalyticsBeacon";
import { isAnalyticsOptedOut, setAnalyticsOptOut } from "./analytics-events";

export function AnalyticsOptOutToggle({ initialOptedOut = true, onChange }: {
  initialOptedOut?: boolean;
  onChange?: (optedOut: boolean) => void;
}) {
  const [optedOut, setOptedOut] = useState(initialOptedOut);
  useEffect(() => {
    setOptedOut(isAnalyticsOptedOut());
  }, []);
  return (
    <>
      <AnalyticsBeacon />
      <label data-component="AnalyticsOptOutToggle"
        style={{ display: "flex", alignItems: "center", gap: 12, minHeight: 44,
          color: "var(--nx-text)", cursor: "pointer" }}>
        <input type="checkbox" checked={optedOut} aria-describedby="nx-optout-desc" style={{ width: 22, height: 22, flexShrink: 0 }}
          onChange={(e) => {
            setOptedOut(e.target.checked);
            setAnalyticsOptOut(e.target.checked);
            onChange?.(e.target.checked);
          }} />
        <span>방문 분석 수집 거부
          <span id="nx-optout-desc" style={{ display: "block", fontSize: 12, color: "var(--nx-muted)" }}>
            켜면 방문·검색 분석을 수집하지 않아요. 언제든 바꿀 수 있어요.
          </span>
        </span>
        <span className="nx141-badge">{optedOut ? "수집 안 함" : "수집 허용"}</span>
      </label>
    </>
  );
}
