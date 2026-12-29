/** 142-B TFT 허브 실조립: 고밀도 덱 테이블 + 피벗(덱/시너지/코스트 기준 묶기).
 *  덱 데이터는 props 주입 계약(메타 파이프라인·api 는 피클 영역), 수치는 주입값만 표시한다.
 *  0건이면 준비중+공식 출처. 피벗은 ?pivot= 쿼리로 서버에서 묶는다. */
import { buildOgMetadata } from "../../lib/og-meta";
import { EmptyState } from "../_empty";
import { LocalMinimalTips } from "../../components/MinimalTipsSection"; // 151-B 한줄 팁(게이트 기본 OFF)

export const metadata = {
  ...buildOgMetadata({
    title: "TFT 덱 티어 — 고밀도 테이블",
    description: "덱 티어·평균 순위·픽률을 한 표에서 비교하고, 시너지·코스트 기준으로 피벗해 보세요.",
  }),
  // 207-A: 덱 데이터가 비어 있는 미완성 placeholder 페이지(Vercel)는 검색 색인에서 제외한다.
  robots: { index: false, follow: false },
};

export interface TftDeck {
  id: string;
  name: string;
  tier: string;
  mainTrait: string;
  costTier: string;
  avgPlace?: number;
  pickRate?: number;
  winRate?: number;
  href?: string;
  /** 핵심 아이템(주입값만, 아이템 피벗 기준) */
  coreItems?: string[];
}

const PIVOTS = [
  { key: "deck", label: "덱순" },
  { key: "trait", label: "시너지별" },
  { key: "cost", label: "코스트별" },
  { key: "item", label: "아이템별" },
] as const;
type PivotKey = (typeof PIVOTS)[number]["key"];

const cell: React.CSSProperties = { padding: "6px 8px", fontSize: 13, fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" };

function DeckTable({ decks }: { decks: TftDeck[] }) {
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="nx-table" style={{ minWidth: 640 }}>
        <caption style={{ textAlign: "left", padding: "0 8px 6px", color: "var(--nx-muted)", fontSize: 13 }}>
          덱 {decks.length}개 · 티어·평균 순위·픽률·승률 비교
        </caption>
        <thead>
          <tr style={{ textAlign: "left", color: "var(--nx-muted)" }}>
            <th scope="col" style={cell}>티어</th><th scope="col" style={cell}>덱</th>
            <th scope="col" style={cell}>핵심 시너지</th><th scope="col" style={cell}>핵심 아이템</th>
            <th scope="col" style={cell}>코스트</th><th scope="col" style={cell}>평균 순위</th>
            <th scope="col" style={cell}>픽률</th><th scope="col" style={cell}>승률</th>
          </tr>
        </thead>
        <tbody>
          {decks.map((d) => (
            <tr key={d.id} style={{ borderTop: "1px solid var(--nx-border-solid)" }}>
              <td style={{ ...cell, fontWeight: 800 }}>{d.tier}</td>
              <td style={cell}>{d.href ? <a href={d.href}>{d.name}</a> : d.name}</td>
              <td style={cell}>{d.mainTrait}</td>
              <td style={cell}>{d.coreItems?.join(" · ") ?? "—"}</td>
              <td style={cell}>{d.costTier}</td>
              <td style={cell}>{d.avgPlace ?? "—"}</td>
              <td style={cell}>{d.pickRate != null ? `${d.pickRate}%` : "—"}</td>
              <td style={cell}>{d.winRate != null ? `${d.winRate}%` : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default async function TftPage({ searchParams, decks = [], officialSourceUrl }: {
  searchParams: Promise<{ pivot?: string }>;
  decks?: TftDeck[];
  officialSourceUrl?: string;
}) {
  const { pivot: raw } = await searchParams;
  const pivot: PivotKey = PIVOTS.some((p) => p.key === raw) ? (raw as PivotKey) : "deck";
  const groups = new Map<string, TftDeck[]>();
  if (pivot !== "deck") {
    for (const d of decks) {
      const keys = pivot === "trait" ? [d.mainTrait]
        : pivot === "cost" ? [d.costTier]
        : (d.coreItems?.length ? d.coreItems : ["아이템 정보 없음"]);
      for (const key of keys) groups.set(key, [...(groups.get(key) ?? []), d]);
    }
  }
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <h1 style={{ fontSize: 22, margin: 0 }}>TFT 덱 티어</h1>
      <nav aria-label="테이블 피벗" style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {PIVOTS.map((p) => (
          <a key={p.key} href={p.key === "deck" ? "/tft" : `/tft?pivot=${p.key}`}
            aria-current={pivot === p.key ? "page" : undefined}
            style={{
              minHeight: 44, display: "inline-flex", alignItems: "center", padding: "0 14px", borderRadius: 999,
              border: "1px solid var(--nx-border-solid)", textDecoration: "none",
              ...(pivot === p.key
                ? { background: "var(--nx-accent)", color: "var(--nx-on-accent)", fontWeight: 700 }
                : { color: "var(--nx-text)" }),
            }}>
            {p.label}
          </a>
        ))}
      </nav>
      {decks.length === 0 ? (
        <EmptyState label="덱 데이터가" officialSourceUrl={officialSourceUrl} />
      ) : pivot === "deck" ? (
        <DeckTable decks={decks} />
      ) : (
        [...groups.entries()].map(([key, group]) => (
          <section key={key} aria-label={`${key} 덱`}>
            <h2 style={{ fontSize: 15, margin: "0 0 6px" }}>{key} · {group.length}덱</h2>
            <DeckTable decks={group} />
          </section>
        ))
      )}
      {/* 151-B 한줄 팁: 게이트 통과 게임만 ugcEnabledGames 에 넣어 켠다(기본 빈 목록=DOM 0) */}
      <LocalMinimalTips game="tft" />
    </div>
  );
}
