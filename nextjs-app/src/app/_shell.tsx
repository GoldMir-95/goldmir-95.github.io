"use client";
/** 142-B 공용 껍데기 실조립: 56px 헤더(HeaderSwitcher+검색) · GlobalSearchModal ·
 *  0건 제보(ReportModal) · 푸터 수집 거부 토글(OptOut).
 *  nextjs-app/src/components·lib 로 이관한 컴포넌트를 재사용하고, 검색 인덱스·제보 전송은 props/콜백 계약이다
 *  (api/** 는 피클 영역). 기본 search 는 빈 결과라 0건 제보 흐름으로 이어진다. */
import { useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { HeaderSwitcher } from "../components/HeaderSwitcher";
import { GlobalSearchModal, type SearchHit } from "../components/GlobalSearchModal";
import { AnalyticsOptOutToggle } from "../components/AnalyticsOptOutToggle";
import { isHubSlug, type HubSlug } from "../lib/hub-theme-tokens";
import { ReportModal, type ReportPayload } from "../components/ReportModal";
import { SILVER_PALACE_HUB_URL } from "./_external-links";

// 207-A: 이 앱(Vercel)에는 /silver-palace 라우트가 없어 GitHub Pages 허브로 보낸다.
const HUB_HREF: Record<HubSlug, string> = { tft: "/tft", "silver-palace": SILVER_PALACE_HUB_URL, lol: "/lol" };

export function Shell({ children, search = () => [], onReportSubmit, onOptOutChange }: {
  children: ReactNode;
  search?: (query: string) => SearchHit[];
  onReportSubmit?: (payload: ReportPayload) => void | Promise<void>;
  onOptOutChange?: (optedOut: boolean) => void;
}) {
  const pathname = usePathname() ?? "/";
  const router = useRouter();
  const [searchOpen, setSearchOpen] = useState(false);
  const [reportQuery, setReportQuery] = useState<string | null>(null);
  const segment = pathname.split("/").filter(Boolean)[0] ?? "";
  const current: HubSlug = isHubSlug(segment) ? segment : "tft";

  return (
    <>
      <div data-component="SiteHeader"
        style={{
          height: 56, display: "flex", alignItems: "center", gap: 8, padding: "0 12px",
          position: "sticky", top: 0, zIndex: 40,
          background: "var(--nx-surface)", borderBottom: "1px solid var(--nx-border-solid)",
        }}>
        <a href="/" aria-label="TIERQ 홈"
          style={{ fontWeight: 800, color: "var(--nx-text)", textDecoration: "none", minHeight: 44, display: "inline-flex", alignItems: "center" }}>
          TIERQ
        </a>
        <div style={{ flex: 1, minWidth: 0 }}>
          <HeaderSwitcher hubs={[{ slug: "tft", label: "TFT" }, { slug: "silver-palace", label: "실버 팰리스" }, { slug: "lol", label: "LoL 증바람" }]} current={current} onSelect={(hub) => {
            if (!isHubSlug(hub)) return;
            const href = HUB_HREF[hub];
            if (/^https?:\/\//.test(href)) { window.location.assign(href); return; }
            router.push(href);
          }} />
        </div>
        <button type="button" aria-label="전역 검색 열기" onClick={() => setSearchOpen(true)}
          style={{ minHeight: 44, minWidth: 44, borderRadius: 999 }}>
          검색
        </button>
      </div>
      <main data-component="HubMain" style={{ maxWidth: 1080, margin: "0 auto", padding: "16px 12px 40px" }}>
        {children}
      </main>
      <footer data-component="SiteFooter"
        style={{ borderTop: "1px solid var(--nx-border-solid)", padding: "16px 12px", color: "var(--nx-muted)", fontSize: 13 }}>
        <AnalyticsOptOutToggle onChange={onOptOutChange} />
        <p style={{ margin: "8px 0 0" }}>
          TIERQ는 비공식 팬 사이트예요. 게임명·이미지의 권리는 각 권리자에게 있으며, 삭제 요청 시 즉시 제거해요.
        </p>
      </footer>
      <GlobalSearchModal open={searchOpen} onClose={() => setSearchOpen(false)} search={search}
        onZeroResult={(query) => { setSearchOpen(false); setReportQuery(query); }} />
      <ReportModal open={reportQuery !== null} initialTitle={reportQuery ?? ""}
        onClose={() => setReportQuery(null)}
        onSubmit={async (payload) => { await onReportSubmit?.(payload); }} />
    </>
  );
}
