/**
 * 141-A 사이트 정본 오리진 — 독립 도메인 이전 뒤 canonical·sitemap·OG 의 기준.
 * 값은 NEXT_PUBLIC_SITE_URL(공개 값) 하나만 쓰고, 비어 있으면 상대 경로를 만들지 않는다.
 */
export function readSiteUrl(): string | null {
  const value = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (!value) return null;
  return value.replace(/\/+$/, "");
}

/**
 * 분석 리포트의 '운영 도메인' 정규화 목록 — 지금은 정적 사이트 호스트 하나.
 * 독립 도메인으로 옮기면 이 배열과 supabase/analytics_reports_5.sql 의 own_hosts 를 함께 갱신한다.
 */
export const OWN_HOSTS: readonly string[] = ["goldmir-95.github.io"];
