"use client";
/** 143-B 가이드 읽기 UI: 상단 진행바(스크롤) + sticky 목차칩(현재 섹션 하이라이트) +
 *  하단 관련 계산기 카드. 섹션·계산기는 props 주입, 본문 렌더는 호출자(children). */
import { useEffect, useState, type ReactNode } from "react";
import { ReadingProgress } from "../../../../prototypes/nextjs-shell/components/primitives";

export interface GuideTocItem { id: string; heading: string }
export interface GuideCalculator { title: string; href: string; note?: string }

export function GuideUi({ toc, calculator, children }: {
  toc: GuideTocItem[];
  calculator?: GuideCalculator;
  children: ReactNode;
}) {
  const [pct, setPct] = useState(0);
  const [activeId, setActiveId] = useState(toc[0]?.id ?? "");

  useEffect(() => {
    const onScroll = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      setPct(max > 0 ? (window.scrollY / max) * 100 : 0);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    const sections = toc
      .map((t) => document.getElementById(t.id))
      .filter((el): el is HTMLElement => el !== null);
    if (sections.length === 0 || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) setActiveId(entry.target.id);
        }
      },
      { rootMargin: "-96px 0px -60% 0px" },
    );
    sections.forEach((s) => observer.observe(s));
    return () => observer.disconnect();
  }, [toc]);

  return (
    <div data-component="GuideUi">
      <div style={{ position: "sticky", top: 56, zIndex: 30, background: "var(--nx-bg)" }}>
        <ReadingProgress pct={pct} />
        {toc.length > 0 ? (
          <nav aria-label="가이드 목차"
            style={{ display: "flex", gap: 8, overflowX: "auto", padding: "8px 0" }}>
            {toc.map((t) => (
              <a key={t.id} href={`#${t.id}`}
                aria-current={activeId === t.id ? "true" : undefined}
                style={{
                  minHeight: 44, display: "inline-flex", alignItems: "center", padding: "0 14px",
                  borderRadius: 999, border: "1px solid var(--nx-border-solid)",
                  textDecoration: "none", whiteSpace: "nowrap",
                  ...(activeId === t.id
                    ? { background: "var(--nx-accent)", color: "#fff", fontWeight: 700 }
                    : { color: "var(--nx-text)", background: "var(--nx-surface)" }),
                }}>
                {t.heading}
              </a>
            ))}
          </nav>
        ) : null}
      </div>
      {children}
      {calculator ? (
        <aside data-component="GuideCalculatorCard" aria-label="관련 계산기"
          style={{
            marginTop: 24, background: "var(--nx-surface)", border: "1px solid var(--nx-border-solid)",
            borderRadius: 16, padding: 16,
          }}>
          <h2 style={{ fontSize: 15, margin: "0 0 4px" }}>관련 계산기</h2>
          {calculator.note ? (
            <p style={{ margin: "0 0 8px", color: "var(--nx-muted)", fontSize: 13 }}>{calculator.note}</p>
          ) : null}
          <a href={calculator.href}
            style={{ display: "inline-flex", alignItems: "center", minHeight: 44, fontWeight: 700 }}>
            {calculator.title} 열기
          </a>
        </aside>
      ) : null}
    </div>
  );
}
