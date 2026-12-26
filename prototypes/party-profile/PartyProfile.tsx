"use client";
/** 145-B 크로스게임 즐겨찾기·루틴·파티 통합 프로필 (운영 미노출, KPI 게이트 뒤).
 *  144-B RoutineProfile 델타: 루틴 스트립(최대 6) + 내 활성 모집글(남은 시간) +
 *  차단 목록 해제 + '내 게임 파티 바로 보기' 빠른 필터로 보드 연결(정보→사람 10초 흐름).
 *  개인정보 없음(slug·불투명 authorId만). 저장·동기화는 호출자 몫, 실서비스는 게이트 뒤. */
import { useMemo, useState } from "react";
import {
  PURPOSE_LABELS, buildProfileView, remainingLabel, unblockAuthor,
  type PartyPost, type PartyFilters, type ModerationState, type RoutineGame,
} from "./party-logic";

export function PartyProfile({ kpiGatePassed, games, posts, myAuthorId,
  initialFavorites = [], initialModeration, onFavoritesChange, onQuickFilter, onUnblock }: {
  kpiGatePassed: boolean;
  games: RoutineGame[];
  posts: PartyPost[];
  myAuthorId: string;
  initialFavorites?: string[];
  initialModeration?: ModerationState;
  onFavoritesChange?: (favorites: string[]) => void;
  onQuickFilter?: (filters: PartyFilters) => void;
  onUnblock?: (authorId: string) => void;
}) {
  const [favorites, setFavorites] = useState<string[]>(initialFavorites);
  const [moderation, setModeration] = useState<ModerationState>(
    initialModeration ?? { reportedIds: [], blockedAuthorIds: [] });
  const [now] = useState(() => Date.now());
  const view = useMemo(() => buildProfileView(
    { games, favorites, posts, myAuthorId, now, moderation }),
    [games, favorites, posts, myAuthorId, now, moderation]);

  if (!kpiGatePassed) return null;
  const toggle = (slug: string) => {
    const next = favorites.includes(slug)
      ? favorites.filter((s) => s !== slug) : [...favorites, slug];
    setFavorites(next); onFavoritesChange?.(next);
  };

  return (
    <section data-component="PartyProfile" aria-label="내 게임 프로필" style={{ color: "var(--nx-text)" }}>
      {view.routine.length > 0 ? (
        <nav aria-label="오늘의 루틴" style={{ display: "flex", gap: 8, overflowX: "auto" }}>
          {view.routine.map((g) => (
            <a key={g.slug} href={g.href}
              style={{ minHeight: 44, display: "inline-flex", alignItems: "center", padding: "0 14px" }}>
              {g.label}
            </a>
          ))}
        </nav>
      ) : <p role="status">즐겨찾는 게임을 골라 루틴을 만들어 보세요.</p>}

      <button type="button" style={{ minHeight: 44, marginTop: 8 }}
        disabled={favorites.length === 0}
        onClick={() => onQuickFilter?.(view.quickFilter)}>
        내 게임 파티 바로 보기
      </button>

      <h3>내 모집글</h3>
      {view.myActivePosts.length === 0
        ? <p role="status">진행 중인 모집이 없어요.</p>
        : (
          <ul style={{ listStyle: "none", padding: 0 }}>
            {view.myActivePosts.map((p) => (
              <li key={p.id} style={{ minHeight: 44, display: "flex", alignItems: "center" }}>
                {p.title} · {p.game} · {PURPOSE_LABELS[p.purpose] ?? p.purpose}
                {" · "}{remainingLabel(p, now)}
              </li>
            ))}
          </ul>
        )}

      <h3>즐겨찾기</h3>
      <ul style={{ listStyle: "none", padding: 0 }}>
        {games.map((g) => (
          <li key={g.slug}>
            <button type="button" style={{ minHeight: 44 }}
              aria-pressed={favorites.includes(g.slug)} onClick={() => toggle(g.slug)}>
              {favorites.includes(g.slug) ? "★" : "☆"} {g.label}
            </button>
          </li>
        ))}
      </ul>

      {moderation.blockedAuthorIds.length > 0 && (
        <>
          <h3>차단한 작성자 {view.blockedCount}명</h3>
          <ul style={{ listStyle: "none", padding: 0 }}>
            {moderation.blockedAuthorIds.map((id) => (
              <li key={id}>
                <button type="button" style={{ minHeight: 44 }} onClick={() => {
                  setModeration((m) => unblockAuthor(m, id)); onUnblock?.(id);
                }}>차단 해제</button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
