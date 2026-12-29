/** 142-B LoL 허브 실조립: 모드 3택(협곡·증바람·아레나)을 최상단에 두고,
 *  선택 모드 챔피언만 아래에 보여 준다. 챔피언 데이터는 props 주입 계약,
 *  0건이면 준비중+공식 출처. 모드는 ?mode= 쿼리로 유지된다. */
import { buildOgMetadata } from "../../lib/og-meta";
import { EmptyState } from "../_empty";
import { LocalMinimalTips } from "../../components/MinimalTipsSection"; // 151-B 한줄 팁(게이트 기본 OFF)

export const metadata = {
  ...buildOgMetadata({
    title: "LoL 챔피언 — 협곡·증바람·아레나",
    description: "모드를 먼저 고르고 챔피언 티어와 핵심 팁을 확인하세요. 모드마다 화면이 분리돼요.",
  }),
  // 207-A: 챔피언 데이터가 비어 있는 미완성 placeholder 페이지(Vercel)는 검색 색인에서 제외한다.
  robots: { index: false, follow: false },
};

const MODES = [
  { key: "rift", label: "협곡", note: "소환사의 협곡" },
  { key: "aram", label: "증바람", note: "무작위 총력전" },
  { key: "arena", label: "아레나", note: "2대2대2대2" },
] as const;
type ModeKey = (typeof MODES)[number]["key"];

export interface LolChampion {
  id: string;
  name: string;
  modes: ModeKey[];
  tier?: string;
  tip?: string;
  href?: string;
}

export interface LolAugment { id: string; name: string; tier?: string; note?: string; href?: string }

export default async function LolPage({ searchParams, champions = [], augments = [], officialSourceUrl }: {
  searchParams: Promise<{ mode?: string }>;
  champions?: LolChampion[];
  /** 증강 3택 후보(최대 3개 노출, 데이터 없으면 섹션 숨김) */
  augments?: LolAugment[];
  officialSourceUrl?: string;
}) {
  const { mode: raw } = await searchParams;
  const mode: ModeKey = MODES.some((m) => m.key === raw) ? (raw as ModeKey) : "aram";
  const visible = champions.filter((c) => c.modes.includes(mode));
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <h1 style={{ fontSize: 22, margin: 0 }}>LoL 챔피언</h1>
      {augments.length > 0 ? (
        <section data-section="augment-3pick" aria-label="증강 3택 추천">
          <h2 style={{ fontSize: 16, margin: "0 0 8px" }}>증강 3택, 이 순서로</h2>
          <ol style={{ listStyle: "none", padding: 0, margin: 0, display: "grid",
            gridTemplateColumns: "repeat(3, minmax(0,1fr))", gap: 8 }}>
            {augments.slice(0, 3).map((a, i) => (
              <li key={a.id} className="nx-card" style={{ display: "grid", gap: 2, alignContent: "start" }}>
                <span style={{ color: "var(--nx-muted)", fontSize: 12, fontWeight: 800 }}>
                  {i + 1}순위{a.tier ? ` · ${a.tier}` : ""}
                </span>
                {a.href
                  ? <a href={a.href} style={{ fontWeight: 700, minHeight: 44, display: "inline-flex", alignItems: "center" }}>{a.name}</a>
                  : <strong style={{ minHeight: 44, display: "inline-flex", alignItems: "center" }}>{a.name}</strong>}
                {a.note ? <span style={{ color: "var(--nx-muted)", fontSize: 13 }}>{a.note}</span> : null}
              </li>
            ))}
          </ol>
        </section>
      ) : null}
      <nav data-section="mode-3pick" aria-label="게임 모드 선택"
        style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0,1fr))", gap: 8 }}>
        {MODES.map((m) => (
          <a key={m.key} href={`/lol?mode=${m.key}`}
            aria-current={mode === m.key ? "page" : undefined}
            style={{
              minHeight: 64, display: "grid", alignContent: "center", gap: 2, padding: "10px 12px",
              borderRadius: 16, border: "1px solid var(--nx-border-solid)", textDecoration: "none",
              ...(mode === m.key
                ? { background: "var(--nx-accent)", color: "var(--nx-on-accent)" }
                : { background: "var(--nx-surface)", color: "var(--nx-text)" }),
            }}>
            <strong style={{ fontSize: 17 }}>{m.label}</strong>
            <span style={{ fontSize: 12, opacity: 0.85 }}>{m.note}</span>
          </a>
        ))}
      </nav>
      {visible.length === 0 ? (
        <EmptyState label={`${MODES.find((m) => m.key === mode)?.label} 챔피언 데이터가`}
          officialSourceUrl={officialSourceUrl} />
      ) : (
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 8 }}>
          {visible.map((c) => (
            <li key={c.id}
              style={{ display: "flex", gap: 10, alignItems: "center", minHeight: 44, borderBottom: "1px solid var(--nx-border-solid)" }}>
              {c.tier ? <strong aria-label={`티어 ${c.tier}`}>{c.tier}</strong> : null}
              {c.href ? <a href={c.href} style={{ fontWeight: 600 }}>{c.name}</a> : <strong>{c.name}</strong>}
              {c.tip ? <span style={{ color: "var(--nx-muted)", fontSize: 13 }}>{c.tip}</span> : null}
            </li>
          ))}
        </ul>
      )}
      {/* 151-B 한줄 팁: 게이트 통과 게임만 ugcEnabledGames 에 넣어 켠다(기본 빈 목록=DOM 0) */}
      <LocalMinimalTips game="lol" />
    </div>
  );
}
