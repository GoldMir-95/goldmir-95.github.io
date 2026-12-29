/** 142-B 실버 팰리스 임무 상세 실조립: 4단 순서(개요→준비물·조건→단계별 공략→보상·다음 임무),
 *  generateMetadata(og 상한) + HowTo JSON-LD. 임무 데이터는 props 주입 계약
 *  (Sheets ISR·api 는 피클 영역). 데이터가 없으면 준비중+공식 출처, 수치 날조 없음. */
import { buildOgMetadata } from "../../../../lib/og-meta";
import { EmptyState } from "../../../_empty";
import { SILVER_PALACE_HUB_URL } from "../../../_external-links";

export interface MissionDetail {
  slug: string;
  title: string;
  summary: string;
  requirements?: string[];
  steps?: string[];
  rewards?: string[];
  nextMission?: { title: string; href: string };
  officialSourceUrl?: string;
}

export async function generateMetadata({ params, mission }: {
  params: Promise<{ slug: string }>;
  mission?: MissionDetail;
}) {
  const { slug } = await params;
  const base = buildOgMetadata({
    title: mission ? `${mission.title} 공략 — 실버 팰리스 임무` : `실버 팰리스 임무 ${slug}`,
    description: mission?.summary ?? "실버 팰리스 임무 단계별 공략. 준비물부터 보상까지 순서대로 확인하세요.",
    type: "article",
  });
  // 207-A: 미션 데이터가 없는 미완성 placeholder 페이지(Vercel)는 검색 색인에서 제외한다.
  return mission ? base : { ...base, robots: { index: false, follow: false } };
}

function Stage({ step, title, children }: { step: number; title: string; children: React.ReactNode }) {
  return (
    <section data-stage={step} aria-label={`${step}단계 ${title}`}
      style={{ background: "var(--nx-surface)", border: "1px solid var(--nx-border-solid)", borderRadius: 16, padding: 16 }}>
      <h2 style={{ fontSize: 16, margin: "0 0 8px" }}>{step}. {title}</h2>
      {children}
    </section>
  );
}

export default async function MissionPage({ params, mission }: {
  params: Promise<{ slug: string }>;
  mission?: MissionDetail;
}) {
  const { slug } = await params;
  if (!mission) {
    return (
      <div style={{ display: "grid", gap: 16 }}>
        <h1 style={{ fontSize: 22, margin: 0 }}>실버 팰리스 임무</h1>
        <EmptyState label={`임무(${slug}) 공략이`} />
      </div>
    );
  }
  const howTo = mission.steps && mission.steps.length > 0 ? {
    "@context": "https://schema.org",
    "@type": "HowTo",
    name: `${mission.title} 공략`,
    description: mission.summary,
    ...(mission.requirements?.length
      ? { supply: mission.requirements.map((name) => ({ "@type": "HowToSupply", name })) } : {}),
    step: mission.steps.map((text, i) => ({
      "@type": "HowToStep", position: i + 1, name: `${i + 1}단계`, text,
    })),
  } : null;

  return (
    <article style={{ display: "grid", gap: 16 }}>
      {howTo ? (
        <script type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(howTo).replace(/</g, "\\u003c") }} />
      ) : null}
      <nav aria-label="현재 위치" style={{ fontSize: 13, color: "var(--nx-muted)" }}>
        <a href={SILVER_PALACE_HUB_URL} style={{ display: "inline-flex", alignItems: "center", minHeight: 44 }}>실버 팰리스</a>
        {" › "}<span aria-current="page">{mission.title}</span>
      </nav>
      <Stage step={1} title="임무 개요">
        <h1 style={{ fontSize: 22, margin: "0 0 6px" }}>{mission.title}</h1>
        <p style={{ margin: 0, color: "var(--nx-muted)" }}>{mission.summary}</p>
      </Stage>
      <Stage step={2} title="준비물·조건">
        {mission.requirements && mission.requirements.length > 0 ? (
          <ul style={{ margin: 0, paddingLeft: 20 }}>
            {mission.requirements.map((r) => <li key={r}>{r}</li>)}
          </ul>
        ) : <EmptyState label="준비물·조건 정보가" officialSourceUrl={mission.officialSourceUrl} />}
      </Stage>
      <Stage step={3} title="단계별 공략">
        {mission.steps && mission.steps.length > 0 ? (
          <ol style={{ margin: 0, paddingLeft: 20, display: "grid", gap: 6 }}>
            {mission.steps.map((s, i) => <li key={`${i}-${s}`}>{s}</li>)}
          </ol>
        ) : <EmptyState label="단계별 공략이" officialSourceUrl={mission.officialSourceUrl} />}
      </Stage>
      <Stage step={4} title="보상·다음 임무">
        {mission.rewards && mission.rewards.length > 0 ? (
          <ul style={{ margin: "0 0 8px", paddingLeft: 20 }}>
            {mission.rewards.map((r) => <li key={r}>{r}</li>)}
          </ul>
        ) : <EmptyState label="보상 정보가" officialSourceUrl={mission.officialSourceUrl} />}
        {mission.nextMission ? (
          <a href={mission.nextMission.href}
            style={{ display: "inline-flex", alignItems: "center", minHeight: 44 }}>
            다음 임무: {mission.nextMission.title}
          </a>
        ) : null}
        {mission.officialSourceUrl ? (
          <p style={{ margin: "8px 0 0", fontSize: 13 }}>
            <a href={mission.officialSourceUrl} target="_blank" rel="noreferrer">공식 출처에서 확인하기</a>
          </p>
        ) : null}
      </Stage>
    </article>
  );
}
