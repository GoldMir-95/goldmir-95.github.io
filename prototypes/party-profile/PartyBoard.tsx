"use client";
/** 145-B 미니멀 파티(Duo/LFG) 모집 보드 (운영 미노출, KPI 게이트 뒤).
 *  144-B LfgBoard 델타: 목적 기반 필터(게임/서버/목적/마이크/만료 임박),
 *  만료 자동 숨김(다음 만료 시점 타이머 재렌더), 신고/차단 UI 상태(내 화면 숨김+되돌리기).
 *  실서비스·백엔드·제재 전송은 게이트 미충족이라 없음 — 콜백 계약만 둔다. */
import { useEffect, useMemo, useState } from "react";
import {
  PURPOSE_LABELS, TTL_OPTIONS_MIN, TITLE_MAX,
  createModerationState, reportPost, undoReport, blockAuthor,
  filterPosts, filterOptions, nextExpiryMs, remainingLabel, validateCreateInput,
  type PartyPost, type PartyFilters, type ModerationState,
} from "./party-logic";

const chip = (active: boolean): React.CSSProperties => ({
  minHeight: 44, padding: "0 14px", borderRadius: 999,
  border: "1px solid var(--nx-border, #ddd)",
  background: active ? "var(--nx-accent, #111)" : "transparent",
  color: active ? "var(--nx-on-accent, #fff)" : "var(--nx-text)",
});

export function PartyBoard({ kpiGatePassed, posts, favoriteGames = [], initialFilters = {},
  onCreate, onReport, onBlock }: {
  kpiGatePassed: boolean;
  posts: PartyPost[];
  favoriteGames?: string[];
  initialFilters?: PartyFilters;
  onCreate?: (draft: Omit<PartyPost, "id" | "authorId">) => void;
  onReport?: (postId: string) => void;
  onBlock?: (authorId: string) => void;
}) {
  const [now, setNow] = useState(() => Date.now());
  const [filters, setFilters] = useState<PartyFilters>(initialFilters);
  const [moderation, setModeration] = useState<ModerationState>(createModerationState);
  const [lastReported, setLastReported] = useState<string | null>(null);
  const [confirmBlock, setConfirmBlock] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [purpose, setPurpose] = useState("duo");
  const [mic, setMic] = useState(false);
  const [ttlMin, setTtlMin] = useState(30);
  const [createError, setCreateError] = useState("");

  // 만료 자동 숨김: 다음 만료 시점에 맞춰 재렌더(폴링 없음).
  useEffect(() => {
    const wait = nextExpiryMs(posts, now);
    if (wait === null) return;
    const t = setTimeout(() => setNow(Date.now()), Math.min(wait + 50, 2147483647));
    return () => clearTimeout(t);
  }, [posts, now]);

  const options = useMemo(() => filterOptions(posts, now, moderation), [posts, now, moderation]);
  const visible = useMemo(
    () => filterPosts(posts, { ...filters, favoriteGames }, now, moderation),
    [posts, filters, favoriteGames, now, moderation]);

  if (!kpiGatePassed) return null;
  const set = (patch: PartyFilters) => setFilters((f) => ({ ...f, ...patch }));

  return (
    <section data-component="PartyBoard" aria-label="파티 모집" style={{ color: "var(--nx-text)" }}>
      <div role="group" aria-label="목적 필터" style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <button type="button" style={chip(!filters.purpose)} aria-pressed={!filters.purpose}
          onClick={() => set({ purpose: undefined })}>전체</button>
        {options.purposes.map((p) => (
          <button key={p} type="button" style={chip(filters.purpose === p)}
            aria-pressed={filters.purpose === p}
            onClick={() => set({ purpose: filters.purpose === p ? undefined : p })}>
            {PURPOSE_LABELS[p] ?? p}
          </button>
        ))}
        <button type="button" style={chip(!!filters.favoritesOnly)}
          aria-pressed={!!filters.favoritesOnly} disabled={favoriteGames.length === 0}
          onClick={() => set({ favoritesOnly: !filters.favoritesOnly })}>내 게임만</button>
        <button type="button" style={chip(filters.mic === "on")} aria-pressed={filters.mic === "on"}
          onClick={() => set({ mic: filters.mic === "on" ? "any" : "on" })}>마이크</button>
        <button type="button" style={chip(filters.expiresWithinMin === 30)}
          aria-pressed={filters.expiresWithinMin === 30}
          onClick={() => set({ expiresWithinMin: filters.expiresWithinMin === 30 ? null : 30 })}>
          30분 안에 시작
        </button>
      </div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
        <select aria-label="게임" value={filters.game ?? ""} style={{ minHeight: 44, fontSize: 16 }}
          onChange={(e) => set({ game: e.target.value || undefined })}>
          <option value="">모든 게임</option>
          {options.games.map((g) => <option key={g} value={g}>{g}</option>)}
        </select>
        <select aria-label="서버" value={filters.server ?? ""} style={{ minHeight: 44, fontSize: 16 }}
          onChange={(e) => set({ server: e.target.value || undefined })}>
          <option value="">모든 서버</option>
          {options.servers.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>

      {lastReported && (
        <p role="status">신고한 글을 숨겼어요.{" "}
          <button type="button" style={{ minHeight: 44 }}
            onClick={() => { setModeration((m) => undoReport(m, lastReported)); setLastReported(null); }}>
            되돌리기
          </button>
        </p>
      )}

      {visible.length === 0
        ? <p role="status">조건에 맞는 모집이 없어요. 필터를 줄이거나 직접 모집해 보세요.</p>
        : (
          <ul style={{ listStyle: "none", padding: 0 }}>
            {visible.map((p) => (
              <li key={p.id} style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                <span style={{ flex: 1, minWidth: 200 }}>
                  {p.title} · {p.game}{p.server ? ` · ${p.server}` : ""}
                  {` · ${PURPOSE_LABELS[p.purpose] ?? p.purpose}`}
                  {p.mic ? " · 마이크" : ""} · {remainingLabel(p, now)}
                </span>
                <button type="button" style={{ minHeight: 44 }} onClick={() => {
                  setModeration((m) => reportPost(m, p.id));
                  setLastReported(p.id); onReport?.(p.id);
                }}>신고</button>
                {confirmBlock === p.id ? (
                  <button type="button" style={{ minHeight: 44 }} onClick={() => {
                    setModeration((m) => blockAuthor(m, p.authorId));
                    setConfirmBlock(null); onBlock?.(p.authorId);
                  }}>이 작성자 차단 확정</button>
                ) : (
                  <button type="button" style={{ minHeight: 44 }}
                    onClick={() => setConfirmBlock(p.id)}>차단</button>
                )}
              </li>
            ))}
          </ul>
        )}

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 }}>
        <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={TITLE_MAX}
          aria-label="모집 제목" placeholder="예: 듀오 같이 하실 분"
          style={{ flex: 1, minWidth: 200, minHeight: 44, fontSize: 16 }} />
        <select aria-label="목적" value={purpose} style={{ minHeight: 44, fontSize: 16 }}
          onChange={(e) => setPurpose(e.target.value)}>
          {Object.entries(PURPOSE_LABELS).map(([v, label]) =>
            <option key={v} value={v}>{label}</option>)}
        </select>
        <select aria-label="모집 시간" value={ttlMin} style={{ minHeight: 44, fontSize: 16 }}
          onChange={(e) => setTtlMin(Number(e.target.value))}>
          {TTL_OPTIONS_MIN.map((m) => <option key={m} value={m}>{m}분</option>)}
        </select>
        <label style={{ display: "flex", alignItems: "center", gap: 6, minHeight: 44 }}>
          <input type="checkbox" checked={mic} onChange={(e) => setMic(e.target.checked)} /> 마이크
        </label>
        <button type="button" style={{ minHeight: 44 }} onClick={() => {
          const r = validateCreateInput(
            { title, game: filters.game ?? favoriteGames[0] ?? "", server: filters.server,
              purpose, mic, ttlMin }, Date.now());
          if (!r.ok) { setCreateError(r.reason); return; }
          setCreateError(""); onCreate?.(r.draft); setTitle("");
        }}>모집하기</button>
      </div>
      {createError && <p role="alert">모집글을 만들 수 없어요: {createError}</p>}
    </section>
  );
}
