/**
 * 149-A app/robots.ts — robots.txt (Next.js MetadataRoute).
 *   · allow: "/"  ·  disallow: "/api/"  ·  sitemap: {origin}/sitemap.xml
 *   · NEXT_PUBLIC_SITE_URL 이 없으면 정적 사이트 기본 호스트로 폴백한다.
 */
import type { MetadataRoute } from "next";
import { resolveSiteUrl } from "@/lib/env";

export default function robots(): MetadataRoute.Robots {
  const base = resolveSiteUrl();
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        disallow: ["/api/"],
      },
    ],
    sitemap: `${base}/sitemap.xml`,
    host: base,
  };
}
