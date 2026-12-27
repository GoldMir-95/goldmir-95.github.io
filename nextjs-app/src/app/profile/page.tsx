"use client";
/** 145-B 크로스게임 통합 프로필 — 고정게임 · 즐겨찾기 · KST 05:00 루틴 체크리스트.
 *  prototypes/party-profile(PartyProfile.tsx) 규칙 재사용: 루틴 스트립 최대 6개,
 *  즐겨찾기 토글, 개인정보 없음(게임 slug만). 저장은 이 기기 localStorage만,
 *  서버 동기화·계정은 게이트 뒤. 개인 페이지라 클라이언트 컴포넌트로 둔다(noindex 대상). */
import { useCallback, useEffect, useMemo, useState } from "react";
import { LFG_GAMES } from "../../components/LfgBoardClient";
import { GamerCard } from "../../components/GamerCard"; // 151-B 게이머 명함(게이트 기본 OFF)

const PINNED_MAX = 6;
const STORE_KEY = "nexa:profile:v1";
const KST_OFFSET_MS = 9 * 3600_000;
const RESET_HOUR_KST = 5;

/** 루틴 하루의 키: KST 05:00에 날짜가 바뀐다.
 *  예) KST 2026-12-27 04:59 → "2026-12-26", 05:00 → "2026-12-27". */
function routineDayKey(now: number): string {
  const shifted = new Date(now + KST_OFFSET_MS - RESET_HOUR_KST * 3600_000);
  return shifted.toISOString().slice(0, 10);
}

/** 다음 KST 05:00 초기화까지 남은 ms. */
function msUntilRoutineReset(now: number): number {
  const kst = new Date(now + KST_OFFSET_MS);
  const next = Date.UTC(
    kst.getUTCFullYear(), kst.getUTCMonth(), kst.getUTCDate(),
    RESET_HOUR_KST, 0, 0, 0,
  );
  const nextUtc = next - KST_OFFSET_MS;
  return (nextUtc > now ? nextUtc : nextUtc + 24 * 3600_000) - now;
}

function formatResetIn(ms: number): string {
  const min = Math.ceil(ms / 60000);
  if (min < 60) return `${min}분 뒤`;
  return `${Math.floor(min / 60)}시간 ${min % 60}분 뒤`;
}

interface ProfileState {
  pinned: string[];
  favorites: string[];
  checks: { day: string; done: string[] };
}

const EMPTY: ProfileState = { pinned: [], favorites: [], checks: { day: "", done: [] } };

function loadProfile(now: number): ProfileState {
  try {
    const raw = window.localStorage.getItem(STORE_KEY);
    if (!raw) return { ...EMPTY, checks: { day: routineDayKey(now), done: [] } };
    const v = JSON.parse(raw) as Partial<ProfileState>;
    const day = routineDayKey(now);
    return {
      pinned: Array.isArray(v.pinned) ? v.pinned.slice(0, PINNED_MAX) : [],
      favorites: Array.isArray(v.favorites) ? v.favorites : [],
      // 루틴 날짜가 바뀌었으면 체크는 자동 초기화(KST 05:00 리셋)
      checks: v.checks && v.checks.day === day && Array.isArray(v.checks.done)
        ? { day, done: v.checks.done }
        : { day, done: [] },
    };
  } catch {
    return { ...EMPTY, checks: { day: routineDayKey(now), done: [] } };
  }
}

const gameLabel = (slug: string) =>
  LFG_GAMES.find((g) => g.slug === slug)?.label ?? slug;

export default function ProfilePage() {
  const [now, setNow] = useState(() => Date.now());
  const [profile, setProfile] = useState<ProfileState>(EMPTY);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    setProfile(loadProfile(Date.now()));
    setNow(Date.now());
  }, []);

  // KST 05:00 경계에서 체크리스트 자동 리셋(폴링 없이 경계 타이머 1개)
  useEffect(() => {
    const wait = msUntilRoutineReset(now) + 50;
    const t = setTimeout(() => {
      const tNow = Date.now();
      setNow(tNow);
      setProfile((p) => p.checks.day === routineDayKey(tNow)
        ? p
        : { ...p, checks: { day: routineDayKey(tNow), done: [] } });
    }, Math.min(wait, 2147483647));
    return () => clearTimeout(t);
  }, [now]);

  const persist = useCallback((next: ProfileState) => {
    setProfile(next);
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(next));
    } catch { /* 저장 실패 시에도 화면 상태는 유지 */ }
  }, []);


  const togglePinned = (slug: string) => {
    if (profile.pinned.includes(slug)) {
      persist({ ...profile, pinned: profile.pinned.filter((s) => s !== slug) });
      setNotice("");
    } else if (profile.pinned.length >= PINNED_MAX) {
      setNotice(`고정게임은 최대 ${PINNED_MAX}개까지예요. 하나를 해제하고 다시 고정해 주세요.`);
    } else {
      persist({ ...profile, pinned: [...profile.pinned, slug] });
      setNotice("");
    }
  };

  const toggleFavorite = (slug: string) => {
    persist({
      ...profile,
      favorites: profile.favorites.includes(slug)
        ? profile.favorites.filter((s) => s !== slug)
        : [...profile.favorites, slug],
    });
  };

  // 루틴 체크리스트 항목: 고정게임 우선, 없으면 즐겨찾기(게임별 일일 루틴 날조 없음)
  const routineGames = useMemo(
    () => (profile.pinned.length > 0 ? profile.pinned : profile.favorites)
      .filter((slug) => LFG_GAMES.some((g) => g.slug === slug)),
    [profile.pinned, profile.favorites],
  );
  const doneCount = routineGames
    .filter((slug) => profile.checks.done.includes(slug)).length;

  // 163-B 게이머 명함 1클릭 요약 복사: 게임 이름·개수만, 개인정보 없음
  const copyCardSummary = async () => {
    const lines = [
      "[NEXA 게이머 명함]",
      `고정게임: ${profile.pinned.map(gameLabel).join(", ") || "미정"}`,
      `즐겨찾기: ${profile.favorites.map(gameLabel).join(", ") || "없음"}`,
      `오늘 루틴: ${doneCount}/${routineGames.length} 완료`,
    ];
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      setNotice("명함 요약을 복사했어요. 개인정보는 포함되지 않아요.");
    } catch {
      setNotice("복사에 실패했어요. 다시 눌러 주세요.");
    }
  };

  const toggleCheck = (slug: string) => {
    const done = profile.checks.done.includes(slug)
      ? profile.checks.done.filter((s) => s !== slug)
      : [...profile.checks.done, slug];
    persist({ ...profile, checks: { day: routineDayKey(Date.now()), done } });
  };

  return (
    <main className="nx-profile">
      <style>{PROFILE_CSS}</style>
      <h1>내 프로필</h1>
      <p className="nx-profile__sub">
        고정게임과 즐겨찾기는 이 기기에만 저장돼요. 계정 동기화는 준비 중입니다.
      </p>

      {/* 151-B 명함: 게이트 플래그 기본 OFF 라 통과 전에는 DOM 0.
          켤 때는 <GamerCard enabled /> 로 바꾸고 추천 파티를 주입한다. */}
      <GamerCard />

      <section aria-labelledby="nx-profile-card-summary">
        <h2 id="nx-profile-card-summary">게이머 명함 요약</h2>
        <p className="nx-profile__sub">
          고정게임·즐겨찾기·오늘 루틴만 한 번에 복사해요. 개인정보는 들어가지 않아요.
        </p>
        <button type="button" onClick={() => void copyCardSummary()}>
          명함 요약 1클릭 복사
        </button>
        {notice && <p role="status" className="nx-profile__sub">{notice}</p>}
      </section>

      <section aria-labelledby="nx-profile-pinned">
        <h2 id="nx-profile-pinned">고정게임</h2>
        {profile.pinned.length === 0 ? (
          <p role="status">아래 목록에서 게임을 고정하면 루틴 체크리스트가 만들어져요.</p>
        ) : (
          <nav aria-label="고정게임 바로가기" className="nx-profile__strip">
            {profile.pinned.map((slug) => (
              <span key={slug} className="nx-profile__pin">
                <a href={`/${slug}/`}>{gameLabel(slug)}</a>
                <a href={`/lfg/?game=${slug}`}
                  aria-label={`${gameLabel(slug)} 파티 모집 보기`}>파티</a>
              </span>
            ))}
          </nav>
        )}
        {notice && <p role="alert" className="nx-profile__error">{notice}</p>}
      </section>

      <section aria-labelledby="nx-profile-routine">
        <h2 id="nx-profile-routine">오늘의 루틴 체크리스트</h2>
        <p className="nx-profile__sub">
          매일 KST 05:00에 초기화돼요 · 다음 초기화 {formatResetIn(msUntilRoutineReset(now))}
          {routineGames.length > 0 && ` · ${doneCount}/${routineGames.length} 완료`}
        </p>
        {routineGames.length === 0 ? (
          <p role="status">고정게임이나 즐겨찾기를 정하면 오늘의 루틴이 여기에 떠요.</p>
        ) : (
          <>
            <div className="nx-profile__bar" role="progressbar"
              aria-valuemin={0} aria-valuemax={routineGames.length}
              aria-valuenow={doneCount} aria-label="루틴 진행률">
              <span style={{ width: `${(doneCount / routineGames.length) * 100}%` }} />
            </div>
            <ul className="nx-profile__checks">
              {routineGames.map((slug) => (
                <li key={slug}>
                  <label>
                    <input type="checkbox"
                      checked={profile.checks.done.includes(slug)}
                      onChange={() => toggleCheck(slug)} />
                    <span className={profile.checks.done.includes(slug)
                      ? "nx-profile__done" : undefined}>
                      {gameLabel(slug)} 오늘의 루틴
                    </span>
                  </label>
                  <a href={`/${slug}/`}>열기</a>
                </li>
              ))}
            </ul>
            {doneCount === routineGames.length && (
              <p role="status">오늘 루틴을 다 끝냈어요. 내일 KST 05:00에 새로 시작해요.</p>
            )}
          </>
        )}
      </section>

      <section aria-labelledby="nx-profile-games">
        <h2 id="nx-profile-games">게임 고정 · 즐겨찾기</h2>
        <ul className="nx-profile__games">
          {LFG_GAMES.map((g) => (
            <li key={g.slug}>
              <span className="nx-profile__gamename">{g.label}</span>
              <button type="button" aria-pressed={profile.pinned.includes(g.slug)}
                onClick={() => togglePinned(g.slug)}>
                {profile.pinned.includes(g.slug) ? "고정 해제" : "고정"}
              </button>
              <button type="button" aria-pressed={profile.favorites.includes(g.slug)}
                aria-label={`${g.label} 즐겨찾기`}
                onClick={() => toggleFavorite(g.slug)}>
                {profile.favorites.includes(g.slug) ? "★ 즐겨찾기" : "☆ 즐겨찾기"}
              </button>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}

const PROFILE_CSS = `
.nx-profile{max-width:880px;margin:0 auto;padding:24px 16px 48px;color:var(--nx-text,#17202b)}
.nx-profile h1{font-size:28px;margin:0 0 8px}
.nx-profile h2{font-size:20px;margin:28px 0 10px}
.nx-profile button{font:inherit;cursor:pointer;min-height:44px;padding:0 14px;border-radius:999px;border:1px solid var(--nx-border,#c9d2dd);background:transparent;color:inherit}
.nx-profile button[aria-pressed="true"]{background:var(--nx-accent,#0b6e4f);color:var(--nx-on-accent,#fff);border-color:transparent;font-weight:700}
.nx-profile :focus-visible{outline:2px solid var(--nx-accent,#0b6e4f);outline-offset:2px}
.nx-profile__sub{color:var(--nx-muted,#4a5866);margin:0 0 12px}
.nx-profile__error{color:#b3261e}
.nx-profile__strip{display:flex;gap:8px;flex-wrap:wrap}
.nx-profile__pin{display:inline-flex;gap:10px;align-items:center;min-height:44px;padding:0 14px;border:1px solid var(--nx-border,#d8dee6);border-radius:999px}
.nx-profile__pin a{color:inherit}
.nx-profile__bar{height:8px;border-radius:99px;background:var(--nx-border,#e2e8f0);overflow:hidden;margin-bottom:10px}
.nx-profile__bar span{display:block;height:100%;background:var(--nx-accent,#0b6e4f);transition:width .2s ease}
@media (prefers-reduced-motion:reduce){.nx-profile__bar span{transition:none}}
.nx-profile__checks{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.nx-profile__checks li{display:flex;align-items:center;gap:10px;min-height:44px;padding:4px 12px;border:1px solid var(--nx-border,#d8dee6);border-radius:12px}
.nx-profile__checks label{flex:1;display:flex;align-items:center;gap:10px;min-height:44px;cursor:pointer}
.nx-profile__checks input{width:20px;height:20px}
.nx-profile__done{text-decoration:line-through;color:var(--nx-muted,#4a5866)}
.nx-profile__games{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.nx-profile__games li{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.nx-profile__gamename{flex:1;min-width:160px}
`;
