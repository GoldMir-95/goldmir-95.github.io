/**
 * 149-A nextjs-app 단일 앱 Next.js 설정.
 *
 * · 환경변수가 하나도 없어도 이 파일은 아무것도 던지지 않는다(안전한 폴백으로 빌드·기동 가능).
 * · 비밀값·자격증명은 여기서 읽지 않는다 — 전부 서버 런타임의 process.env 에서만 읽는다.
 * · 라우트 응답에는 보안 헤더를 붙이고, /api/* 는 항상 no-store(캐시 금지)로 둔다.
 */
import path from "node:path";
import type { NextConfig } from "next";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "SAMEORIGIN" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // google-auth-library 는 네이티브/Node 전용 모듈을 쓰므로 서버 번들에서 외부 패키지로 둔다.
  serverExternalPackages: ["google-auth-library"],
  // 146-A 오버레이 라우트가 저장소 루트의 overlay-app/api/generated/*.json 을 정적 import 한다.
  // Turbopack workspace root 를 저장소 루트로 둬야 프로젝트 밖 JSON 을 해석한다(docs/146a §5).
  turbopack: { root: path.join(__dirname, "..") },
  outputFileTracingRoot: path.join(__dirname, ".."),
  // 195-A — prebuild(scripts/sync-search-data.mjs)가 ../data 에서 복사한 통합검색 경량 JSON 을
  // /api/search/unified 서버리스 함수 번들에 포함한다. 패턴은 Next.js 프로젝트 루트(nextjs-app) 기준.
  outputFileTracingIncludes: {
    "/api/search/unified": ["./.generated-search-data/**/*"],
    // 246-A: GET /api/tft/meta — 정적 폴백 스냅샷(generated/tft-live-meta.json)을 서버리스 함수에 포함한다.
    "/api/tft/meta": ["./.generated-search-data/**/*"],
  },
  async headers() {
    return [
      {
        source: "/api/:path*",
        headers: [{ key: "Cache-Control", value: "no-store" }, ...securityHeaders],
      },
      {
        source: "/:path*",
        headers: securityHeaders,
      },
    ];
  },
};

export default nextConfig;
