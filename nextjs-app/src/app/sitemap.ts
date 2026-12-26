/**
 * 149-A app/sitemap.ts — XML sitemap (Next.js MetadataRoute).
 *
 * · **status === "published" 행만 포함** — draft 는 어떤 경우에도 넣지 않는다(방어 필터 한 번 더).
 * · 시트(Google Sheets)가 미설정·실패면 핵심 정적 라우트 3개만 담아 안전하게 반환한다(빈 sitemap 아님).
 * · ANANTA `/ananta/missions/[slug]` 페이지 라우트는 149-B 핵심 라우트 5종에 없어 이 sitemap 에 넣지 않는다
 *   (라우트가 생기면 getPublishedAnantaMissions 로 같은 방식으로 추가).
 */
import type { MetadataRoute } from "next";
import { resolveSiteUrl } from "@/lib/env";
import { getPublishedMissions, MISSIONS_HUB_ROUTE } from "@/lib/sheets";

// 5분 ISR — Next.js 는 리터럴 export 만 인식하므로 상수(ISR_REVALIDATE_SECONDS = 300)를 직접 적는다.
export const revalidate = 300;

const CORE_ROUTES: ReadonlyArray<{
  path: string;
  changeFrequency: "daily" | "weekly";
  priority: number;
}> = [
  { path: "/", changeFrequency: "daily", priority: 1 },
  { path: "/tft", changeFrequency: "daily", priority: 0.8 },
  { path: "/lol", changeFrequency: "daily", priority: 0.8 },
];

function missionPath(slug: string): string {
  const prefix = MISSIONS_HUB_ROUTE.replace(/\/$/, "");
  return `${prefix}/missions/${slug}`;
}

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const base = resolveSiteUrl();
  const now = new Date();
  const entries: MetadataRoute.Sitemap = CORE_ROUTES.map((route) => ({
    url: `${base}${route.path}`,
    lastModified: now,
    changeFrequency: route.changeFrequency,
    priority: route.priority,
  }));

  const missions = await getPublishedMissions();
  const rows = missions.value?.rows ?? [];
  for (const row of rows) {
    // 방어: 캐시 스냅샷은 이미 published 만 담지만 여기서도 status 를 다시 확인한다.
    if (row.status !== "published") continue;
    if (typeof row.slug !== "string" || row.slug === "") continue;
    const lastModified = row.verified_at ? new Date(`${row.verified_at}T00:00:00.000Z`) : now;
    entries.push({
      url: `${base}${missionPath(row.slug)}`,
      lastModified: Number.isNaN(lastModified.getTime()) ? now : lastModified,
      changeFrequency: "weekly",
      priority: 0.6,
    });
  }
  return entries;
}
