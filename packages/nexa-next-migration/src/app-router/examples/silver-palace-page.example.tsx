/**
 * 141-A 예시(운영 미연결 · wired_into_build: false) — 실버 팰리스 허브 `/silver-palace/`.
 * Next.js App Router 라우트 파일로 옮길 때 이 세그먼트 설정 3줄을 그대로 쓴다.
 *   · revalidate = 300   → 5분 ISR (시트 CMS 캐시 TTL 300초와 같은 창)
 *   · dynamic = "force-static"
 *   · dynamicParams = false → 정적 slug 밖 경로는 404
 */
import { getPublishedMissions } from "../../sheets/missions";

export const revalidate = 300;
export const dynamic = "force-static";
export const dynamicParams = false;

export default async function SilverPalacePage() {
  const result = await getPublishedMissions();
  const missions = result.value?.rows ?? [];
  return (
    <main data-hub="silver-palace" data-source={result.source} data-stale={String(result.stale)}>
      <h1>실버 팰리스 임무</h1>
      {result.stale ? (
        <p role="status" data-warning={result.warning ?? ""}>
          최신 시트를 불러오지 못해 직전 정상 데이터를 보여 주고 있습니다.
        </p>
      ) : null}
      <ul>
        {missions.map((mission) => (
          <li key={mission.slug} data-slug={mission.slug}>
            {mission.title}
          </li>
        ))}
      </ul>
    </main>
  );
}
