"use client";
/** 141-B CouponCopyBadge: 쿠폰 코드 복사 + 미사용 배지.
 *  정적 codes 허브와 같은 규칙 — 미사용 배지는 미사용일 때 항상 보이고,
 *  사용 완료로 체크하면 배지가 사라진다. 저장·상태는 호출자 몫. */
import { useState } from "react";

export function CouponCopyBadge({ code, used, onToggleUsed }: {
  code: string;
  used: boolean;
  onToggleUsed?: (used: boolean) => void;
}) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch { setCopied(false); }
  }
  return (
    <span data-component="CouponCopyBadge"
      style={{ display: "inline-flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
      <button type="button" className="nx141-btn" onClick={copy}
        aria-label={`${code} 복사`} aria-live="polite">
        <code>{code}</code> {copied ? "✓ 복사됨" : "복사"}
      </button>
      {!used && <span className="nx141-badge">미사용</span>}
      <button type="button" className="nx141-btn" aria-pressed={used}
        onClick={() => onToggleUsed?.(!used)}>
        {used ? "사용 완료 ✓" : "사용 완료로 체크"}
      </button>
    </span>
  );
}
