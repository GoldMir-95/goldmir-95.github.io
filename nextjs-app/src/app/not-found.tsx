/** 142-B 404: 막다른 길 없이 홈·주력 허브 CTA 로 이어 준다. */
import { buildOgMetadata } from "../lib/og-meta";
import { SILVER_PALACE_HUB_URL } from "./_external-links";

export const metadata = buildOgMetadata({
  title: "페이지를 찾을 수 없어요 | TIERQ",
  description: "주소가 바뀌었거나 아직 준비 중인 페이지예요. 홈이나 주력 허브에서 다시 찾아보세요.",
});

const CTA = [
  { href: "/", label: "홈으로 가기", primary: true },
  { href: "/tft", label: "TFT 덱 티어", primary: false },
  // 207-A: 예전 "/silver-palace" 상대경로는 이 앱(Vercel)에 라우트가 없어 404 → GitHub Pages 허브로 보낸다.
  { href: SILVER_PALACE_HUB_URL, label: "실버 팰리스 임무", primary: false },
  { href: "/lol", label: "LoL 챔피언", primary: false },
];

export default function NotFound() {
  return (
    <section data-component="NotFound" style={{ display: "grid", gap: 12, justifyItems: "start", padding: "32px 0" }}>
      <p style={{ margin: 0, color: "var(--nx-muted)", fontWeight: 700 }}>404</p>
      <h1 style={{ margin: 0, fontSize: 24 }}>페이지를 찾을 수 없어요</h1>
      <p style={{ margin: 0, color: "var(--nx-muted)" }}>
        주소가 바뀌었거나 아직 준비 중인 페이지예요. 위쪽 검색으로 찾아보거나 아래에서 이어 가세요.
      </p>
      <nav aria-label="404 이동" style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {CTA.map((c) => (
          <a key={c.href} href={c.href}
            style={{
              minHeight: 44, display: "inline-flex", alignItems: "center", padding: "0 16px", borderRadius: 999,
              border: "1px solid var(--nx-border-solid)", textDecoration: "none",
              ...(c.primary
                ? { background: "var(--nx-accent)", color: "var(--nx-on-accent)", fontWeight: 700 }
                : { color: "var(--nx-text)" }),
            }}>
            {c.label}
          </a>
        ))}
      </nav>
    </section>
  );
}
