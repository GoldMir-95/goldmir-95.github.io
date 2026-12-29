"use client";
/** 205-B AnalyticsBeacon: 진입 1회 pageview 전송 지점.
 *  app/layout 수정 없이, 항상 마운트되는 푸터 AnalyticsOptOutToggle 안에서 렌더된다. */
import { useEffect } from "react";
import { sendPageViewOnce } from "./analytics-events";

export function AnalyticsBeacon() {
  useEffect(() => {
    sendPageViewOnce();
  }, []);
  return null;
}
