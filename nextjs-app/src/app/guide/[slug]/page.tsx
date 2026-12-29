/** 143-B 가이드 상세 실조립: 진행바+sticky 목차칩+하단 계산기카드(GuideUi),
 *  generateMetadata(og 상한). 가이드 본문은 props 주입 계약(data/guides 연동은 피클 영역),
 *  없으면 준비중+공식 출처. */
import { buildOgMetadata } from "../../../lib/og-meta";
import { EmptyState } from "../../_empty";
import { GuideUi, type GuideCalculator } from "../_guide-ui";

export interface GuideDetail {
  slug: string;
  title: string;
  summary: string;
  sections: { id: string; heading: string; body: string }[];
  calculator?: GuideCalculator;
  officialSourceUrl?: string;
}

export async function generateMetadata({ params, guide }: {
  params: Promise<{ slug: string }>;
  guide?: GuideDetail;
}) {
  const { slug } = await params;
  const base = buildOgMetadata({
    title: guide ? `${guide.title} — TIERQ 가이드` : `TIERQ 가이드 ${slug}`,
    description: guide?.summary ?? "단계별로 따라 하는 게임 가이드. 목차로 원하는 부분부터 읽어 보세요.",
    type: "article",
  });
  // 207-A: 가이드 본문이 없는 미완성 placeholder 페이지(Vercel)는 검색 색인에서 제외한다.
  return guide ? base : { ...base, robots: { index: false, follow: false } };
}

export default async function GuidePage({ params, guide }: {
  params: Promise<{ slug: string }>;
  guide?: GuideDetail;
}) {
  const { slug } = await params;
  if (!guide) {
    return (
      <div style={{ display: "grid", gap: 16 }}>
        <h1 style={{ fontSize: 22, margin: 0 }}>가이드</h1>
        <EmptyState label={`가이드(${slug})가`} />
      </div>
    );
  }
  return (
    <article>
      <h1 style={{ fontSize: 24, margin: "0 0 6px" }}>{guide.title}</h1>
      <p style={{ margin: "0 0 8px", color: "var(--nx-muted)" }}>{guide.summary}</p>
      <GuideUi toc={guide.sections.map((s) => ({ id: s.id, heading: s.heading }))}
        calculator={guide.calculator}>
        {guide.sections.map((s) => (
          <section key={s.id} id={s.id} aria-label={s.heading} style={{ scrollMarginTop: 120 }}>
            <h2 style={{ fontSize: 18, margin: "20px 0 8px" }}>{s.heading}</h2>
            {s.body.split("\n").filter(Boolean).map((para, i) => (
              <p key={i} style={{ margin: "0 0 10px", lineHeight: 1.7 }}>{para}</p>
            ))}
          </section>
        ))}
      </GuideUi>
      {guide.officialSourceUrl ? (
        <p style={{ marginTop: 16, fontSize: 13 }}>
          <a href={guide.officialSourceUrl} target="_blank" rel="noreferrer">공식 출처에서 확인하기</a>
        </p>
      ) : null}
    </article>
  );
}
