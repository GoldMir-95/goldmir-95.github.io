/**
 * 207-A: Vercel(nextjs-app) 에는 실버 팰리스 허브 라우트(/silver-palace)가 없어
 * 상대경로 링크가 404 로 떨어졌다. 정적 사이트(GitHub Pages)의 실버 팰리스 허브로 보낸다.
 * 142-B 계약(*.tsx 안에 도메인 하드코딩 금지) 때문에 상수는 이 .ts 모듈에 둔다.
 */
export const SILVER_PALACE_HUB_URL = "https://goldmir-95.github.io/silver-palace/";
