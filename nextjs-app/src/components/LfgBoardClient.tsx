"use client";
/** 145-B 파티(LFG) 보드 클라이언트 — 세부계획 반영.
 *  게임탭 · 목적태그 · 마이크 필터 · 만료 카운트다운 · 10초 등록 모달.
 *  prototypes/party-profile(party-logic.js/PartyBoard.tsx) 규칙 재사용:
 *  만료·신고·차단 글 항상 제외, 만료 임박순, 제목 60자·연락처(PII) 거부,
 *  모집 시간 15/30/60분. 백엔드·실서비스·KPI 실측은 게이트 뒤라 없음 —
 *  내가 등록한 글만 이 기기(localStorage)에 저장되고, 서버 전송은 하지 않는다.
 *  외부에서 받은 모집글은 props(posts)로만 주입받는다(샘플·날조 데이터 없음).
 *  150-B Feature Flag 게이트: enabled=false 또는 enabledGames=[] 면 DOM 0
 *  (내부 컴포넌트 자체를 마운트하지 않아 타이머·localStorage 접근도 없음).
 *  enabledGames 를 주면 비활성 게임은 탭·모집글·등록 모달 옵션에서 전부 빠진다.
 *  enabledGames 미지정(undefined)은 기존 동작(전 게임 활성)이다.
 *  152-B: 목적 태그(랭크 듀오/증바람/보스 협동/초반 퀘스트)·티어 필터·
 *  매너 배지(주입 글의 mannerScore 있을 때만, 자체 산정·날조 없음)·
 *  원클릭 신고/차단(즉시 숨김 + 되돌리기). 실시간 백엔드는 없어
 *  서버 전송·실시간 수신 주장을 하지 않는다(연동 계약은 docs/152b-*).
 *  라우트(app/lfg/page.tsx) 게이트는 기본 OFF라 enabled 를 명시로
 *  켜기 전에는 이 컴포넌트 DOM이 0이다. */
import { useCallback, useEffect, useMemo, useRef, useState,
  type KeyboardEvent as ReactKeyboardEvent } from "react";

export interface LfgPost {
  id: string;
  game: string;
  server?: string;
  purpose: string;
  /** 티어 slug(LFG_TIERS). 없으면 티어 무관 글. */
  tier?: string;
  /** 매너 점수 0~100. 외부(서버) 주입 글에만 있을 수 있고, 없으면 배지 없음. */
  mannerScore?: number;
  mic: boolean;
  title: string;
  authorId: string;
  createdAt: number;
  expiresAt: number;
  mine?: boolean;
}

export const LFG_GAMES: { slug: string; label: string }[] = [
  { slug: "lol", label: "리그 오브 레전드" },
  { slug: "tft", label: "전략적 팀 전투" },
  { slug: "wuwa", label: "명조" },
  { slug: "genshin", label: "원신" },
  { slug: "starrail", label: "붕괴: 스타레일" },
  { slug: "maplestory", label: "메이플스토리" },
  { slug: "arc-raiders", label: "ARC Raiders" },
  { slug: "pokemon", label: "포켓몬 챔피언스" },
  { slug: "silver-palace", label: "실버 팰리스" },
  { slug: "sts2", label: "슬레이 더 스파이어 2" },
];

/** 152-B 목적 태그(칩·등록 모달 노출). 구 태그는 주입 글 표시용으로만 유지. */
export const PURPOSE_TAGS: { slug: string; label: string }[] = [
  { slug: "ranked-duo", label: "랭크 듀오" },
  { slug: "aram", label: "증바람" },
  { slug: "boss-coop", label: "보스 협동" },
  { slug: "early-quest", label: "초반 퀘스트" },
];
export const PURPOSE_LABELS: Record<string, string> = {
  ...Object.fromEntries(PURPOSE_TAGS.map((t) => [t.slug, t.label])),
  duo: "듀오", ranked: "랭크", casual: "캐주얼",
  quest: "퀘스트", raid: "레이드", trade: "거래",
};
/** 티어 필터/등록 옵션(게임 공통 표기). "" = 티어 무관. */
export const LFG_TIERS: { slug: string; label: string }[] = [
  { slug: "bronze", label: "브론즈" },
  { slug: "silver", label: "실버" },
  { slug: "gold", label: "골드" },
  { slug: "platinum", label: "플래티넘" },
  { slug: "emerald", label: "에메랄드" },
  { slug: "diamond", label: "다이아몬드" },
  { slug: "master-plus", label: "마스터 이상" },
];
export const tierLabel = (slug?: string) =>
  LFG_TIERS.find((t) => t.slug === slug)?.label;

/** 매너 배지: 주입된 점수가 있을 때만. 점수 자체를 만들지 않는다. */
export function mannerBadge(score?: number): string | null {
  if (typeof score !== "number" || !Number.isFinite(score)) return null;
  if (score >= 90) return "매너 우수";
  if (score >= 70) return "매너 좋음";
  return null;
}
export const TTL_OPTIONS_MIN = [15, 30, 60];
export const TITLE_MAX = 60;
const PII_RE = /[\w.+-]+@[\w-]+\.[\w.]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;
const STORE_KEY = "nexa:lfg:v1";

export type MicFilter = "any" | "on" | "off";

export function isExpired(post: LfgPost, now: number): boolean {
  return typeof post.expiresAt !== "number" || post.expiresAt <= now;
}

/** 만료 카운트다운 표기: 1시간 이상 h:mm:ss, 미만 mm:ss. */
export function formatCountdown(ms: number): string {
  if (ms <= 0) return "만료됨";
  const s = Math.ceil(ms / 1000);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const mm = h > 0 ? String(m).padStart(2, "0") : String(m);
  const ss = String(sec).padStart(2, "0");
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

export function validateLfgTitle(title: string): string | null {
  const t = title.trim();
  if (!t) return "제목을 입력해 주세요.";
  if (t.length > TITLE_MAX) return `제목은 ${TITLE_MAX}자까지 쓸 수 있어요.`;
  if (PII_RE.test(t)) return "연락처(전화번호·이메일)는 제목에 쓸 수 없어요.";
  return null;
}

export function filterLfgPosts(
  posts: LfgPost[],
  f: { game?: string; purpose?: string; tier?: string; mic?: MicFilter;
       favoritesOnly?: boolean; favoriteGames?: string[];
       hiddenIds?: string[]; blockedAuthorIds?: string[] },
  now: number,
): LfgPost[] {
  return posts
    .filter((p) => !isExpired(p, now))
    .filter((p) => !(f.hiddenIds ?? []).includes(p.id))
    .filter((p) => !(f.blockedAuthorIds ?? []).includes(p.authorId))
    .filter((p) => !f.game || p.game === f.game)
    .filter((p) => !f.purpose || p.purpose === f.purpose)
    .filter((p) => !f.tier || p.tier === f.tier)
    .filter((p) => f.mic !== "on" || p.mic)
    .filter((p) => f.mic !== "off" || !p.mic)
    .filter((p) => !f.favoritesOnly || (f.favoriteGames ?? []).includes(p.game))
    .sort((a, b) => a.expiresAt - b.expiresAt);
}

interface StoredState {
  myPosts: LfgPost[];
  hiddenIds: string[];
  blockedAuthorIds: string[];
}

function loadStored(): StoredState {
  try {
    const raw = window.localStorage.getItem(STORE_KEY);
    if (!raw) return { myPosts: [], hiddenIds: [], blockedAuthorIds: [] };
    const v = JSON.parse(raw) as Partial<StoredState>;
    return {
      myPosts: Array.isArray(v.myPosts) ? v.myPosts : [],
      hiddenIds: Array.isArray(v.hiddenIds) ? v.hiddenIds : [],
      blockedAuthorIds: Array.isArray(v.blockedAuthorIds) ? v.blockedAuthorIds : [],
    };
  } catch {
    return { myPosts: [], hiddenIds: [], blockedAuthorIds: [] };
  }
}

const gameLabel = (slug: string) =>
  LFG_GAMES.find((g) => g.slug === slug)?.label ?? slug;

export interface LfgBoardProps {
  posts?: LfgPost[];
  favoriteGames?: string[];
  initialGame?: string;
  /** Feature Flag: false 면 DOM 0. */
  enabled?: boolean;
  /** 활성 게임 slug 목록. [] = 전부 비활성(DOM 0), undefined = 전 게임 활성. */
  enabledGames?: string[];
}

export function LfgBoardClient(props: LfgBoardProps) {
  const { enabled = true, enabledGames } = props;
  if (!enabled || (enabledGames !== undefined && enabledGames.length === 0)) {
    return null; // 비활성: DOM 0, 내부 훅·타이머·저장소 접근 없음
  }
  const games = enabledGames === undefined
    ? LFG_GAMES
    : LFG_GAMES.filter((g) => enabledGames.includes(g.slug));
  if (games.length === 0) return null; // 알 수 없는 slug만 준 경우도 DOM 0
  return <LfgBoardInner {...props} games={games} />;
}

function LfgBoardInner({
  posts: injected = [],
  favoriteGames: favoriteGamesProp = [],
  initialGame: initialGameProp,
  games,
}: LfgBoardProps & { games: { slug: string; label: string }[] }) {
  const gameSlugs = useMemo(() => new Set(games.map((g) => g.slug)), [games]);
  const favoriteGames = favoriteGamesProp.filter((g) => gameSlugs.has(g));
  const initialGame = initialGameProp && gameSlugs.has(initialGameProp)
    ? initialGameProp : undefined;
  const [now, setNow] = useState(() => Date.now());
  const [game, setGame] = useState<string>(initialGame ?? "");
  const [purpose, setPurpose] = useState<string>("");
  const [tier, setTier] = useState<string>("");
  const [mic, setMic] = useState<MicFilter>("any");
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [stored, setStored] = useState<StoredState>({
    myPosts: [], hiddenIds: [], blockedAuthorIds: [],
  });
  // 원클릭 신고/차단 직후 되돌리기용 마지막 동작 1건
  const [lastAction, setLastAction] = useState<
    { kind: "report"; postId: string } | { kind: "block"; authorId: string } | null
  >(null);
  const [modalOpen, setModalOpen] = useState(false);

  // 이 기기에 저장된 내 글·신고/차단 상태 복원 + ?game= 딥링크(프로필에서 진입)
  useEffect(() => {
    setStored(loadStored());
    if (!initialGame) {
      const g = new URLSearchParams(window.location.search).get("game");
      if (g && games.some((x) => x.slug === g)) setGame(g);
    }
    setNow(Date.now());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const persist = useCallback((next: StoredState) => {
    setStored(next);
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(next));
    } catch { /* 저장 실패 시에도 화면 상태는 유지 */ }
  }, []);

  const allPosts = useMemo(
    () => [...stored.myPosts, ...injected].filter((p) => gameSlugs.has(p.game)),
    [stored.myPosts, injected, gameSlugs],
  );
  const visible = useMemo(
    () => filterLfgPosts(allPosts, {
      game: game || undefined, purpose: purpose || undefined,
      tier: tier || undefined, mic,
      favoritesOnly, favoriteGames,
      hiddenIds: stored.hiddenIds, blockedAuthorIds: stored.blockedAuthorIds,
    }, now),
    [allPosts, game, purpose, tier, mic, favoritesOnly, favoriteGames, stored, now],
  );

  // 만료 카운트다운: 활성 글이 있을 때만 1초 틱, 만료 글은 자동 숨김+내 글 정리
  const hasActive = allPosts.some((p) => !isExpired(p, now));
  useEffect(() => {
    if (!hasActive) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [hasActive]);
  useEffect(() => {
    const alive = stored.myPosts.filter((p) => !isExpired(p, now));
    if (alive.length !== stored.myPosts.length) {
      persist({ ...stored, myPosts: alive });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [now]);

  const counts = useMemo(() => {
    const m = new Map<string, number>();
    for (const p of allPosts) {
      if (!isExpired(p, now)) m.set(p.game, (m.get(p.game) ?? 0) + 1);
    }
    return m;
  }, [allPosts, now]);

  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const tabs = ["", ...games.map((g) => g.slug)];
  const onTabKey = (e: ReactKeyboardEvent<HTMLButtonElement>, idx: number) => {
    let next: number | null = null;
    if (e.key === "ArrowRight") next = (idx + 1) % tabs.length;
    else if (e.key === "ArrowLeft") next = (idx - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = tabs.length - 1;
    if (next !== null) {
      e.preventDefault();
      setGame(tabs[next]);
      tabRefs.current[next]?.focus();
    }
  };

  return (
    <section className="nx-lfg" aria-label="파티 모집 보드">
      <style>{LFG_CSS}</style>

      {/* 게임탭 */}
      <div role="tablist" aria-label="게임" className="nx-lfg__tabs">
        {tabs.map((slug, i) => (
          <button
            key={slug || "all"}
            ref={(el) => { tabRefs.current[i] = el; }}
            type="button" role="tab"
            aria-selected={game === slug}
            tabIndex={game === slug ? 0 : -1}
            className="nx-lfg__tab"
            onClick={() => setGame(slug)}
            onKeyDown={(e) => onTabKey(e, i)}
          >
            {slug ? gameLabel(slug) : "전체"}
            {slug && counts.get(slug) ? ` ${counts.get(slug)}` : ""}
          </button>
        ))}
      </div>

      {/* 목적태그 + 마이크 필터 */}
      <div className="nx-lfg__filters">
        <div role="group" aria-label="목적 태그" className="nx-lfg__chips">
          <button type="button" className="nx-lfg__chip" aria-pressed={!purpose}
            onClick={() => setPurpose("")}>전체 목적</button>
          {PURPOSE_TAGS.map(({ slug: v, label }) => (
            <button key={v} type="button" className="nx-lfg__chip"
              aria-pressed={purpose === v}
              onClick={() => setPurpose(purpose === v ? "" : v)}>
              #{label}
            </button>
          ))}
        </div>
        <div role="group" aria-label="티어 필터" className="nx-lfg__chips">
          <button type="button" className="nx-lfg__chip" aria-pressed={!tier}
            onClick={() => setTier("")}>티어 무관</button>
          {LFG_TIERS.map(({ slug: v, label }) => (
            <button key={v} type="button" className="nx-lfg__chip"
              aria-pressed={tier === v}
              onClick={() => setTier(tier === v ? "" : v)}>
              {label}
            </button>
          ))}
        </div>
        <div role="group" aria-label="마이크 필터" className="nx-lfg__chips">
          {([["any", "마이크 무관"], ["on", "마이크 켜짐"], ["off", "마이크 없음"]] as
            [MicFilter, string][]).map(([v, label]) => (
            <button key={v} type="button" className="nx-lfg__chip"
              aria-pressed={mic === v} onClick={() => setMic(v)}>
              {label}
            </button>
          ))}
          {favoriteGames.length > 0 && (
            <button type="button" className="nx-lfg__chip"
              aria-pressed={favoritesOnly}
              onClick={() => setFavoritesOnly(!favoritesOnly)}>
              내 게임만
            </button>
          )}
        </div>
        <button type="button" className="nx-lfg__create"
          onClick={() => setModalOpen(true)}>
          + 10초 만에 모집하기
        </button>
      </div>

      {lastAction && (
        <p role="status" className="nx-lfg__notice">
          {lastAction.kind === "report"
            ? "신고한 글을 숨겼어요. (이 기기에만 적용)"
            : "작성자를 차단했어요. (이 기기에만 적용)"}{" "}
          <button type="button" className="nx-lfg__linkbtn" onClick={() => {
            persist(lastAction.kind === "report"
              ? { ...stored, hiddenIds: stored.hiddenIds.filter(
                  (id) => id !== (lastAction as { postId: string }).postId) }
              : { ...stored, blockedAuthorIds: stored.blockedAuthorIds.filter(
                  (id) => id !== (lastAction as { authorId: string }).authorId) });
            setLastAction(null);
          }}>되돌리기</button>
        </p>
      )}

      {visible.length === 0 ? (
        <p role="status" className="nx-lfg__empty">
          조건에 맞는 모집이 없어요. 필터를 줄이거나 직접 모집해 보세요.
        </p>
      ) : (
        <ul className="nx-lfg__list">
          {visible.map((p) => {
            const remain = p.expiresAt - now;
            return (
              <li key={p.id} className="nx-lfg__post">
                <div className="nx-lfg__postmain">
                  <strong>{p.title}</strong>
                  <span className="nx-lfg__meta">
                    {gameLabel(p.game)}
                    {p.server ? ` · ${p.server}` : ""}
                    {` · #${PURPOSE_LABELS[p.purpose] ?? p.purpose}`}
                    {tierLabel(p.tier) ? ` · ${tierLabel(p.tier)}` : ""}
                    {p.mic ? " · 마이크 켜짐" : " · 마이크 없음"}
                    {mannerBadge(p.mannerScore) && (
                      <span className="nx-lfg__manner"
                        aria-label={`매너 배지 ${mannerBadge(p.mannerScore)}`}>
                        {mannerBadge(p.mannerScore)}
                      </span>
                    )}
                    {p.mine ? " · 내 모집" : ""}
                  </span>
                </div>
                <span
                  className={remain < 5 * 60000
                    ? "nx-lfg__count nx-lfg__count--urgent" : "nx-lfg__count"}
                  aria-label={`만료까지 ${formatCountdown(remain)} 남음`}
                >
                  {formatCountdown(remain)}
                </span>
                {p.mine ? (
                  <button type="button" className="nx-lfg__smallbtn" onClick={() =>
                    persist({ ...stored,
                      myPosts: stored.myPosts.filter((x) => x.id !== p.id) })}>
                    마감
                  </button>
                ) : (
                  <>
                    {/* 원클릭: 확인 단계 없이 즉시 적용 + 위 되돌리기 */}
                    <button type="button" className="nx-lfg__smallbtn" onClick={() => {
                      persist({ ...stored, hiddenIds: [...stored.hiddenIds, p.id] });
                      setLastAction({ kind: "report", postId: p.id });
                    }}>신고</button>
                    <button type="button" className="nx-lfg__smallbtn" onClick={() => {
                      persist({ ...stored,
                        blockedAuthorIds: [...stored.blockedAuthorIds, p.authorId] });
                      setLastAction({ kind: "block", authorId: p.authorId });
                    }}>차단</button>
                  </>
                )}
              </li>
            );
          })}
        </ul>
      )}

      <p className="nx-lfg__foot">
        등록한 모집글은 이 기기에만 저장돼요. 서버 공유·실시간 수신은 아직
        연결되지 않았어요(연동 계약만 준비됨).
      </p>

      {modalOpen && (
        <CreateModal
          games={games}
          initialGame={(game && gameSlugs.has(game) ? game : "")
            || favoriteGames[0] || games[0].slug}
          initialPurpose={PURPOSE_TAGS.some((t) => t.slug === purpose)
            ? purpose : "ranked-duo"}
          initialTier={tier}
          initialMic={mic === "on"}
          onClose={() => setModalOpen(false)}
          onCreate={(draft) => {
            persist({ ...stored, myPosts: [draft, ...stored.myPosts] });
            setGame(draft.game);
            setModalOpen(false);
            setNow(Date.now());
          }}
        />
      )}
    </section>
  );
}

/** 10초 등록 모달: 현재 탭/필터 값을 미리 채워 제목만 쓰면 등록 끝.
 *  Esc·배경 클릭으로 닫고, 닫으면 열기 전 포커스로 반환한다. */
function CreateModal({ games, initialGame, initialPurpose, initialTier, initialMic, onClose, onCreate }: {
  games: { slug: string; label: string }[];
  initialGame: string;
  initialPurpose: string;
  initialTier: string;
  initialMic: boolean;
  onClose: () => void;
  onCreate: (post: LfgPost) => void;
}) {
  const [title, setTitle] = useState("");
  const [game, setGame] = useState(initialGame);
  const [purpose, setPurpose] = useState(initialPurpose);
  const [tier, setTier] = useState(initialTier);
  const [mic, setMic] = useState(initialMic);
  const [ttlMin, setTtlMin] = useState(30);
  const [error, setError] = useState("");
  const titleRef = useRef<HTMLInputElement>(null);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    titleRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); onClose(); }
      if (e.key === "Tab" && boxRef.current) {
        const focusables = boxRef.current.querySelectorAll<HTMLElement>(
          "button, input, select, [tabindex]:not([tabindex='-1'])");
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault(); last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault(); first.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      prev?.focus?.();
    };
  }, [onClose]);

  const submit = () => {
    const err = validateLfgTitle(title);
    if (err) { setError(err); titleRef.current?.focus(); return; }
    const now = Date.now();
    onCreate({
      id: `mine-${now.toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
      game, purpose, tier: tier || undefined, mic, title: title.trim(),
      authorId: "me", createdAt: now,
      expiresAt: now + ttlMin * 60000, mine: true,
    });
  };

  return (
    <div className="nx-lfg__backdrop" onClick={onClose}>
      <div ref={boxRef} role="dialog" aria-modal="true"
        aria-labelledby="nx-lfg-create-title" className="nx-lfg__modal"
        onClick={(e) => e.stopPropagation()}>
        <h2 id="nx-lfg-create-title">모집하기</h2>
        <label className="nx-lfg__field">
          제목
          <input ref={titleRef} value={title} maxLength={TITLE_MAX}
            onChange={(e) => setTitle(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") submit(); }}
            placeholder="예: 듀오 같이 하실 분" />
        </label>
        <div className="nx-lfg__row">
          <label className="nx-lfg__field">
            게임
            <select value={game} onChange={(e) => setGame(e.target.value)}>
              {games.map((g) => (
                <option key={g.slug} value={g.slug}>{g.label}</option>
              ))}
            </select>
          </label>
          <label className="nx-lfg__field">
            목적
            <select value={purpose} onChange={(e) => setPurpose(e.target.value)}>
              {PURPOSE_TAGS.map(({ slug: v, label }) => (
                <option key={v} value={v}>{label}</option>
              ))}
            </select>
          </label>
          <label className="nx-lfg__field">
            티어 (선택)
            <select value={tier} onChange={(e) => setTier(e.target.value)}>
              <option value="">티어 무관</option>
              {LFG_TIERS.map(({ slug: v, label }) => (
                <option key={v} value={v}>{label}</option>
              ))}
            </select>
          </label>
          <label className="nx-lfg__field">
            모집 시간
            <select value={ttlMin} onChange={(e) => setTtlMin(Number(e.target.value))}>
              {TTL_OPTIONS_MIN.map((m) => (
                <option key={m} value={m}>{m}분</option>
              ))}
            </select>
          </label>
        </div>
        <label className="nx-lfg__check">
          <input type="checkbox" checked={mic}
            onChange={(e) => setMic(e.target.checked)} />
          마이크 켜고 해요
        </label>
        {error && <p role="alert" className="nx-lfg__error">{error}</p>}
        <div className="nx-lfg__row nx-lfg__row--end">
          <button type="button" className="nx-lfg__smallbtn" onClick={onClose}>
            취소 (Esc)
          </button>
          <button type="button" className="nx-lfg__create" onClick={submit}>
            등록
          </button>
        </div>
      </div>
    </div>
  );
}

const LFG_CSS = `
.nx-lfg{color:var(--nx-text,#17202b);max-width:880px}
.nx-lfg button{font:inherit;cursor:pointer}
.nx-lfg :focus-visible{outline:2px solid var(--nx-accent,#0b6e4f);outline-offset:2px}
.nx-lfg__tabs{display:flex;gap:4px;flex-wrap:wrap;border-bottom:1px solid var(--nx-border,#d8dee6)}
.nx-lfg__tab{min-height:44px;padding:0 14px;border:0;background:transparent;color:inherit;border-bottom:3px solid transparent}
.nx-lfg__tab[aria-selected="true"]{font-weight:700;border-bottom-color:var(--nx-accent,#0b6e4f)}
.nx-lfg__filters{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0}
.nx-lfg__chips{display:flex;flex-wrap:wrap;gap:6px}
.nx-lfg__chip{min-height:44px;padding:0 14px;border-radius:999px;border:1px solid var(--nx-border,#c9d2dd);background:transparent;color:inherit}
.nx-lfg__chip[aria-pressed="true"]{background:var(--nx-accent,#0b6e4f);color:var(--nx-on-accent,#fff);border-color:transparent;font-weight:700}
.nx-lfg__create{min-height:44px;padding:0 18px;border-radius:999px;border:0;background:var(--nx-accent,#0b6e4f);color:var(--nx-on-accent,#fff);font-weight:700;margin-left:auto}
.nx-lfg__notice,.nx-lfg__empty{padding:12px 0}
.nx-lfg__linkbtn,.nx-lfg__smallbtn{min-height:44px;padding:0 12px;border-radius:8px;border:1px solid var(--nx-border,#c9d2dd);background:transparent;color:inherit}
.nx-lfg__list{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.nx-lfg__post{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:10px 12px;border:1px solid var(--nx-border,#d8dee6);border-radius:12px}
.nx-lfg__postmain{flex:1;min-width:200px;display:grid;gap:2px}
.nx-lfg__meta{color:var(--nx-muted,#4a5866);font-size:14px}
.nx-lfg__count{font-variant-numeric:tabular-nums;font-weight:700;min-width:64px;text-align:right}
.nx-lfg__count--urgent{color:#b3261e}
.nx-lfg__manner{display:inline-block;margin-left:6px;padding:1px 8px;border-radius:999px;background:var(--nx-accent,#0b6e4f);color:var(--nx-on-accent,#fff);font-size:12px;font-weight:700;vertical-align:1px}
.nx-lfg__foot{color:var(--nx-muted,#4a5866);font-size:14px;margin-top:16px}
.nx-lfg__backdrop{position:fixed;inset:0;background:rgba(10,16,24,.55);display:grid;place-items:center;padding:16px;z-index:60}
.nx-lfg__modal{background:var(--nx-bg,#fff);color:var(--nx-text,#17202b);border-radius:16px;padding:20px;width:min(480px,100%);max-height:calc(100dvh - 32px);overflow:auto}
.nx-lfg__modal h2{margin:0 0 12px;font-size:20px}
.nx-lfg__field{display:grid;gap:4px;flex:1;min-width:120px;font-size:14px}
.nx-lfg__field input,.nx-lfg__field select{min-height:44px;font-size:16px;padding:0 10px;border:1px solid var(--nx-border,#c9d2dd);border-radius:8px;background:transparent;color:inherit;width:100%;box-sizing:border-box}
.nx-lfg__row{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.nx-lfg__row--end{justify-content:flex-end}
.nx-lfg__check{display:flex;align-items:center;gap:8px;min-height:44px;margin-top:6px}
.nx-lfg__error{color:#b3261e}
`;
