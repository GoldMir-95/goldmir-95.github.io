/**
 * 141-A 예시(운영 미연결 · wired_into_build: false) — 무한대(ANANTA) `/ananta/missions/[slug]`.
 * URL 은 slug 로만 결정된다(제목을 바꿔도 같은 slug 면 canonical·alternates 불변).
 *   · generateStaticParams 는 published 행의 slug 만 반환한다(draft 는 정적 페이지가 되지 않는다).
 *   · dynamicParams = false → 공개 목록 밖 slug 는 notFound().
 *   · revalidate = 300 → 5분 ISR + 300초 TTL Stale 캐시.
 */
import { notFound } from "next/navigation";
import {
  anantaMissionPaths,
  anantaMissionStaticParams,
  getPublishedAnantaMissions,
} from "../../sheets/ananta-missions";

export const revalidate = 300;
export const dynamic = "force-static";
export const dynamicParams = false;

export async function generateStaticParams() {
  const result = await getPublishedAnantaMissions();
  return anantaMissionStaticParams(result.value?.rows ?? []);
}

export async function generateMetadata({ params }: { params: { slug: string } }) {
  const result = await getPublishedAnantaMissions();
  const mission = (result.value?.rows ?? []).find((row) => row.slug === params.slug);
  if (!mission) return { title: "임무를 찾을 수 없습니다 | NEXA" };
  const paths = anantaMissionPaths(mission.slug);
  return {
    title: `${mission.title} | NEXA`,
    description: mission.next_action,
    alternates: {
      canonical: paths.canonical,
      languages: {
        ko: paths.alternates.ko,
        en: paths.alternates.en,
        "zh-Hant": paths.alternates["zh-Hant"],
        "x-default": paths.alternates.ko,
      },
    },
  };
}

export default async function AnantaMissionPage({ params }: { params: { slug: string } }) {
  const result = await getPublishedAnantaMissions();
  const mission = (result.value?.rows ?? []).find((row) => row.slug === params.slug);
  if (!mission) notFound();
  return (
    <article
      data-route="/ananta/missions/[slug]"
      data-slug={mission.slug}
      data-source={result.source}
      data-stale={String(result.stale)}
    >
      <h1>{mission.title}</h1>
      <p>{mission.next_action}</p>
      <ol>
        {(mission.steps ?? []).map((step, index) => (
          <li key={index}>{step}</li>
        ))}
      </ol>
    </article>
  );
}
