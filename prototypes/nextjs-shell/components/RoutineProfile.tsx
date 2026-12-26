"use client";
/** 144-B 크로스게임 즐겨찾기·루틴 통합 프로필 UI (운영 미노출, KPI 게이트 뒤).
 *  즐겨찾기 slug 목록만 다루고 개인정보는 없다(lfg.js createRoutineProfile 계약).
 *  루틴 스트립 노출은 최대 6개. 저장은 호출자(localStorage/144-A 스키마) 몫. */
import { useState } from "react";

export interface RoutineGame { slug: string; label: string; href: string }

export function RoutineProfile({ kpiGatePassed, games, initialFavorites = [], onChange }: {
  kpiGatePassed: boolean;
  games: RoutineGame[];
  initialFavorites?: string[];
  onChange?: (favorites: string[]) => void;
}) {
  const [favorites, setFavorites] = useState<string[]>(initialFavorites);
  if (!kpiGatePassed) return null;
  const toggle = (slug: string) => {
    const next = favorites.includes(slug) ? favorites.filter((s) => s !== slug) : [...favorites, slug];
    setFavorites(next);
    onChange?.(next);
  };
  const routine = favorites.slice(0, 6)
    .map((slug) => games.find((g) => g.slug === slug)).filter(Boolean) as RoutineGame[];
  return (
    <section data-component="RoutineProfile" aria-label="내 게임 루틴" style={{ color: "var(--nx-text)" }}>
      {routine.length > 0 ? (
        <nav aria-label="오늘의 루틴" style={{ display: "flex", gap: 8, overflowX: "auto" }}>
          {routine.map((g) => (
            <a key={g.slug} href={g.href} style={{ minHeight: 44, display: "inline-flex", alignItems: "center", padding: "0 14px" }}>
              {g.label}
            </a>
          ))}
        </nav>
      ) : <p role="status">즐겨찾는 게임을 골라 루틴을 만들어 보세요.</p>}
      <ul style={{ listStyle: "none", padding: 0 }}>
        {games.map((g) => (
          <li key={g.slug}>
            <button type="button" style={{ minHeight: 44 }} aria-pressed={favorites.includes(g.slug)}
              onClick={() => toggle(g.slug)}>
              {favorites.includes(g.slug) ? "★" : "☆"} {g.label}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
