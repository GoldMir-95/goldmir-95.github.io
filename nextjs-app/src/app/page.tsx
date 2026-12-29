/** 142-B 홈 실조립: 루틴바 + 고정(즐겨찾기) + 4섹션(주력 허브·가이드·쿠폰/이벤트·도구).
 *  목록 데이터는 props 주입 계약(데이터 레이어는 피클 영역), 비면 준비중+공식 출처. */
import { buildOgMetadata } from "../lib/og-meta";
import { EmptyState } from "./_empty";
import { SILVER_PALACE_HUB_URL } from "./_external-links";

export const metadata = buildOgMetadata({
  title: "TIERQ — 오늘 할 게임, 한눈에",
  description: "고정한 게임 루틴과 TFT·실버 팰리스·LoL 허브, 최신 가이드·쿠폰·도구를 한 화면에서 확인하세요.",
});

export interface HomeLink { id: string; title: string; href: string; note?: string }

const HUBS: HomeLink[] = [
  { id: "tft", title: "TFT 덱 티어", href: "/tft", note: "고밀도 덱 테이블·피벗" },
  { id: "silver-palace", title: "실버 팰리스 임무", href: SILVER_PALACE_HUB_URL, note: "임무 단계별 공략" },
  { id: "lol", title: "LoL 증바람·협곡", href: "/lol", note: "모드별 챔피언" },
];

function LinkList({ items, emptyLabel, officialSourceUrl }: {
  items: HomeLink[]; emptyLabel: string; officialSourceUrl?: string;
}) {
  if (items.length === 0) return <EmptyState label={emptyLabel} officialSourceUrl={officialSourceUrl} />;
  return (
    <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 8 }}>
      {items.map((it) => (
        <li key={it.id}>
          <a href={it.href} style={{ display: "flex", minHeight: 44, alignItems: "center", gap: 8, color: "var(--nx-text)" }}>
            <span style={{ fontWeight: 600 }}>{it.title}</span>
            {it.note ? <span style={{ color: "var(--nx-muted)", fontSize: 13 }}>{it.note}</span> : null}
          </a>
        </li>
      ))}
    </ul>
  );
}

export default function HomePage({ routine = [], pinned = [], guides = [], coupons = [], tools = [], officialSourceUrl }: {
  /** 오늘의 루틴(최대 6개 노출) */
  routine?: HomeLink[];
  /** 고정해 둔 게임·페이지 */
  pinned?: HomeLink[];
  guides?: HomeLink[];
  coupons?: HomeLink[];
  tools?: HomeLink[];
  officialSourceUrl?: string;
}) {
  return (
    <div style={{ display: "grid", gap: 24 }}>
      <h1 style={{ fontSize: 22, margin: 0 }}>오늘 할 게임, 한눈에</h1>
      <nav data-section="routine-bar" aria-label="오늘의 루틴"
        style={{ display: "flex", gap: 8, overflowX: "auto", paddingBottom: 4 }}>
        {routine.length === 0 ? (
          <span role="status" style={{ color: "var(--nx-muted)", minHeight: 44, display: "inline-flex", alignItems: "center" }}>
            루틴이 비어 있어요. 아래 허브에서 게임을 고정해 보세요.
          </span>
        ) : routine.slice(0, 6).map((r) => (
          <a key={r.id} href={r.href}
            style={{ minHeight: 44, display: "inline-flex", alignItems: "center", padding: "0 14px", borderRadius: 999, border: "1px solid var(--nx-border-solid)", color: "var(--nx-text)", whiteSpace: "nowrap" }}>
            {r.title}
          </a>
        ))}
      </nav>

      <section data-section="pinned" aria-label="고정한 게임">
        <h2 style={{ fontSize: 16, margin: "0 0 8px" }}>내 게임 고정{pinned.length ? ` · ${pinned.length}개` : ""}</h2>
        <LinkList items={pinned} emptyLabel="고정한 게임이" officialSourceUrl={officialSourceUrl} />
      </section>

      <section data-section="hubs" aria-label="주력 허브">
        <h2 style={{ fontSize: 16, margin: "0 0 8px" }}>주력 허브</h2>
        <LinkList items={HUBS} emptyLabel="허브가" />
      </section>

      <section data-section="guides" aria-label="최신 가이드">
        <h2 style={{ fontSize: 16, margin: "0 0 8px" }}>최신 가이드</h2>
        <LinkList items={guides} emptyLabel="가이드가" officialSourceUrl={officialSourceUrl} />
      </section>

      <section data-section="coupons" aria-label="쿠폰·이벤트">
        <h2 style={{ fontSize: 16, margin: "0 0 8px" }}>쿠폰·이벤트</h2>
        <LinkList items={coupons} emptyLabel="쿠폰·이벤트가" officialSourceUrl={officialSourceUrl} />
      </section>

      <section data-section="tools" aria-label="도구·계산기">
        <h2 style={{ fontSize: 16, margin: "0 0 8px" }}>도구·계산기</h2>
        <LinkList items={tools} emptyLabel="도구가" officialSourceUrl={officialSourceUrl} />
      </section>
    </div>
  );
}
