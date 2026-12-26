"use client";
/** 141-B CouponCopyBadge: 쿠폰 코드 복사 + 미사용 배지.
 *  정적 codes 허브와 같은 규칙 — 미사용 배지는 미사용일 때 항상 보이고,
 *  사용 완료로 체크하면 배지가 사라진다. 저장·상태는 호출자 몫. */
import { useEffect, useRef, useState } from "react";

export function CouponCopyBadge({ code, used, onToggleUsed }: {
  code: string;
  used: boolean;
  onToggleUsed?: (used: boolean) => void;
}) {
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  async function copy() {
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(code);
      else { // 비보안 컨텍스트 폴백
        const ta = document.createElement("textarea");
        ta.value = code; document.body.appendChild(ta); ta.select();
        const ok = document.execCommand("copy"); ta.remove();
        if (!ok) throw new Error("copy failed");
      }
      setFailed(false); setCopied(true);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopied(false), 1600);
    } catch { setCopied(false); setFailed(true); }
  }
  return (
    <span data-component="CouponCopyBadge"
      style={{ display: "inline-flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
      <button type="button" className="nx141-btn" onClick={copy}
        aria-label={`${code} 복사`} aria-live="polite">
        <code>{code}</code> {copied ? "✓ 복사됨" : failed ? "복사 실패 — 직접 입력" : "복사"}
      </button>
      {!used && <span className="nx141-badge">미사용</span>}
      <button type="button" className="nx141-btn" aria-pressed={used}
        onClick={() => onToggleUsed?.(!used)}>
        {used ? "사용 완료 ✓" : "사용 완료로 체크"}
      </button>
    </span>
  );
}
