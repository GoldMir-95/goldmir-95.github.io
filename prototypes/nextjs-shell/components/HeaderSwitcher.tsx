"use client";
/** 141-B HeaderSwitcher: 게임 허브 전환 헤더 (운영 미노출). 현재 허브 aria-current, 44px 터치. */
import { HUB_SLUGS, hubCssVars, type HubSlug } from "../hub-theme-tokens";

const LABELS: Record<HubSlug, string> = { tft: "TFT", "silver-palace": "실버 팰리스", lol: "LoL 증바람" };

export function HeaderSwitcher({ current, onSelect }: {
  current: HubSlug;
  onSelect?: (hub: HubSlug) => void;
}) {
  return (
    <header data-component="HeaderSwitcher" style={{ background: "var(--nx-surface)", color: "var(--nx-text)" }}>
      <nav aria-label="게임 허브 전환" style={{ display: "flex", gap: 8, overflowX: "auto", padding: 8 }}>
        {HUB_SLUGS.map((hub) => (
          <button key={hub} type="button" aria-current={hub === current ? "page" : undefined}
            onClick={() => onSelect?.(hub)}
            style={{ minHeight: 44, padding: "0 16px", borderRadius: 999, border: "1px solid var(--nx-border-solid)",
              ...(hub === current
                ? { background: "var(--hub-accent)", color: "var(--hub-accent-fg)", cssText: hubCssVars(hub) } as never
                : { background: "var(--nx-surface-2)", color: "var(--nx-text)" }) }}>
            {LABELS[hub]}
          </button>
        ))}
      </nav>
    </header>
  );
}
