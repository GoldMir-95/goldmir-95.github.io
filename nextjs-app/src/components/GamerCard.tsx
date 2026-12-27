"use client";
/** 151-B 크로스 플랫폼 게이머 명함 카드 (/profile).
 *  주력 게임 최대 4개 · 게임별 UID 원클릭 복사 · 보유 캐릭터 기반 추천 파티 연동 ·
 *  공유 가능한 공개 프로필 토글. 실제 백엔드/Auth 없음: 저장은 이 기기
 *  localStorage(nexa:gamer-card:v1)만, 공유는 공개 토글이 켜졌을 때만
 *  명함 내용을 담은 링크(?card=)로 한다(서버 공개 아님을 화면에 명시).
 *  추천 파티는 props 주입값만 매칭해 보여 주고(날조 없음), 주입이 없으면
 *  주력 게임별 파티 모집(/lfg/) 링크로 연동한다.
 *  게이트 플래그 기본 OFF(enabled=false): 내부 컴포넌트를 마운트하지 않아
 *  DOM 0 + localStorage 접근도 없다. 통과 후 호출자가 enabled 를 켠다. */
import { useEffect, useMemo, useState } from "react";
import { LFG_GAMES } from "./LfgBoardClient";

export const MAIN_GAMES_MAX = 4;
const NICKNAME_MAX = 20;
const UID_MAX = 32;
const OWNED_MAX = 30;
const STORE_KEY = "nexa:gamer-card:v1";
const PII_RE = /[^\s@]+@[^\s@]+\.[^\s@]+|01[016789][-\s]?\d{3,4}[-\s]?\d{4}/;
const SLUG_RE = /^[a-z0-9-]{1,40}$/;

export interface RecommendedParty {
  id: string;
  game: string;
  title: string;
  href: string;
  /** 이 파티가 찾는 보유 캐릭터(주입값만). */
  needsCharacters?: string[];
}

export interface GamerCardState {
  nickname: string;
  mainGames: string[];
  uids: Record<string, string>;
  ownedCharacters: string[];
  publicProfile: boolean;
}

const EMPTY: GamerCardState = {
  nickname: "", mainGames: [], uids: {}, ownedCharacters: [], publicProfile: false,
};

/** 보유 캐릭터와 겹치는 파티를 앞세운다. 주력 게임 파티 우선, 겹침 많은 순. */
export function matchRecommendedParties(
  parties: RecommendedParty[],
  ownedCharacters: string[],
  mainGames: string[],
): { party: RecommendedParty; matched: string[] }[] {
  const owned = new Set(ownedCharacters.map((c) => c.trim().toLowerCase()).filter(Boolean));
  return parties
    .map((party) => ({
      party,
      matched: (party.needsCharacters ?? [])
        .filter((c) => owned.has(c.trim().toLowerCase())),
    }))
    .sort((a, b) =>
      Number(mainGames.includes(b.party.game)) - Number(mainGames.includes(a.party.game))
      || b.matched.length - a.matched.length);
}

/** 공개 토글이 켜진 명함만 공유 링크로 인코딩한다(꺼져 있으면 빈 문자열). */
export function encodeSharedCard(card: GamerCardState): string {
  if (!card.publicProfile) return "";
  const payload = {
    v: 1,
    nickname: card.nickname.slice(0, NICKNAME_MAX),
    mainGames: card.mainGames.slice(0, MAIN_GAMES_MAX),
    uids: Object.fromEntries(card.mainGames
      .filter((g) => card.uids[g])
      .map((g) => [g, card.uids[g].slice(0, UID_MAX)])),
    ownedCharacters: card.ownedCharacters.slice(0, OWNED_MAX),
  };
  return btoa(unescape(encodeURIComponent(JSON.stringify(payload))))
    .replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

/** 공유 링크 디코딩: 형식이 어긋나면 null(부분·날조 명함을 만들지 않는다). */
export function decodeSharedCard(encoded: string): GamerCardState | null {
  try {
    const b64 = encoded.replace(/-/g, "+").replace(/_/g, "/");
    const v = JSON.parse(decodeURIComponent(escape(atob(b64)))) as Partial<GamerCardState>;
    if (!Array.isArray(v.mainGames)) return null;
    const mainGames = v.mainGames
      .filter((g): g is string => typeof g === "string" && SLUG_RE.test(g))
      .slice(0, MAIN_GAMES_MAX);
    const uids: Record<string, string> = {};
    if (v.uids && typeof v.uids === "object") {
      for (const g of mainGames) {
        const uid = (v.uids as Record<string, unknown>)[g];
        if (typeof uid === "string" && uid && !PII_RE.test(uid)) {
          uids[g] = uid.slice(0, UID_MAX);
        }
      }
    }
    return {
      nickname: typeof v.nickname === "string" ? v.nickname.slice(0, NICKNAME_MAX) : "",
      mainGames,
      uids,
      ownedCharacters: Array.isArray(v.ownedCharacters)
        ? v.ownedCharacters
          .filter((c): c is string => typeof c === "string" && !!c.trim())
          .map((c) => c.trim().slice(0, 40)).slice(0, OWNED_MAX)
        : [],
      publicProfile: true,
    };
  } catch {
    return null;
  }
}

/** 163-B 명함 1클릭 요약: 닉네임·주력 게임·보유 캐릭터만.
 *  UID·이메일·전화번호 등 개인정보는 요약에 넣지 않는다(PII 없음). */
export function buildCardSummary(
  card: GamerCardState,
  labelOf: (slug: string) => string,
): string {
  const clean = (s: string) => (PII_RE.test(s) ? "" : s.trim());
  const lines = [
    `[NEXA 게이머 명함] ${clean(card.nickname) || "게이머"}`,
    `주력 게임: ${card.mainGames.map(labelOf).join(", ") || "미정"}`,
  ];
  const owned = card.ownedCharacters.map(clean).filter(Boolean);
  if (owned.length) lines.push(`보유 캐릭터: ${owned.join(", ")}`);
  return lines.join("\n");
}

function loadCard(): GamerCardState {
  try {
    const raw = window.localStorage.getItem(STORE_KEY);
    if (!raw) return EMPTY;
    const v = JSON.parse(raw) as Partial<GamerCardState>;
    return {
      nickname: typeof v.nickname === "string" ? v.nickname.slice(0, NICKNAME_MAX) : "",
      mainGames: Array.isArray(v.mainGames)
        ? v.mainGames.filter((g) => LFG_GAMES.some((x) => x.slug === g))
          .slice(0, MAIN_GAMES_MAX)
        : [],
      uids: v.uids && typeof v.uids === "object" ? v.uids : {},
      ownedCharacters: Array.isArray(v.ownedCharacters)
        ? v.ownedCharacters.filter((c) => typeof c === "string").slice(0, OWNED_MAX)
        : [],
      publicProfile: v.publicProfile === true,
    };
  } catch {
    return EMPTY;
  }
}

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

export function GamerCard({ enabled = false, recommendedParties = [] }: {
  /** 게이트 플래그: 기본 OFF — false 면 DOM 0(localStorage 접근도 없음). */
  enabled?: boolean;
  /** 보유 캐릭터 매칭용 추천 파티(주입값만, 없으면 파티 모집 링크로 연동). */
  recommendedParties?: RecommendedParty[];
}) {
  if (!enabled) return null;
  return <GamerCardInner recommendedParties={recommendedParties} />;
}

function GamerCardInner({ recommendedParties }: { recommendedParties: RecommendedParty[] }) {
  const [card, setCard] = useState<GamerCardState>(EMPTY);
  const [shared, setShared] = useState<GamerCardState | null>(null);
  const [ownedDraft, setOwnedDraft] = useState("");
  const [toast, setToast] = useState("");

  useEffect(() => {
    const param = new URLSearchParams(window.location.search).get("card");
    const decoded = param ? decodeSharedCard(param) : null;
    if (decoded) { setShared(decoded); return; }
    const loaded = loadCard();
    setCard(loaded);
    setOwnedDraft(loaded.ownedCharacters.join(", "));
  }, []);

  const persist = (next: GamerCardState) => {
    setCard(next);
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(next));
    } catch { /* 저장 실패 시에도 화면 상태는 유지 */ }
  };

  const gameLabel = (slug: string) =>
    LFG_GAMES.find((g) => g.slug === slug)?.label ?? slug;

  const copyUid = async (slug: string, uid: string) => {
    setToast(await copyText(uid)
      ? `${gameLabel(slug)} UID를 복사했어요.`
      : "복사에 실패했어요. UID를 길게 눌러 직접 복사해 주세요.");
  };

  const matched = useMemo(
    () => matchRecommendedParties(recommendedParties, card.ownedCharacters, card.mainGames),
    [recommendedParties, card.ownedCharacters, card.mainGames],
  );

  // 공유 링크로 들어온 경우: 읽기 전용 명함만 보여 준다(내 저장값은 건드리지 않음)
  if (shared) {
    return (
      <section data-component="GamerCard" aria-label="공유된 게이머 명함" className="nx-card">
        <h2 style={{ fontSize: 18, margin: "0 0 4px" }}>{shared.nickname || "게이머"}</h2>
        <p style={{ margin: "0 0 10px", color: "var(--nx-muted)", fontSize: 13 }}>
          공유 링크로 열린 공개 명함이에요.
        </p>
        <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 6 }}>
          {shared.mainGames.map((slug) => (
            <li key={slug} style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
              <strong>{gameLabel(slug)}</strong>
              {shared.uids[slug] ? (
                <>
                  <span>UID {shared.uids[slug]}</span>
                  <button type="button" style={{ minHeight: 44 }}
                    aria-label={`${gameLabel(slug)} UID 복사`}
                    onClick={() => void copyUid(slug, shared.uids[slug])}>
                    UID 복사
                  </button>
                </>
              ) : null}
              <a href={`/lfg/?game=${slug}`} style={{ minHeight: 44, display: "inline-flex", alignItems: "center" }}>
                파티 모집 보기
              </a>
            </li>
          ))}
        </ul>
        {shared.ownedCharacters.length > 0 ? (
          <p style={{ margin: "10px 0 0", fontSize: 13 }}>
            보유 캐릭터: {shared.ownedCharacters.join(", ")}
          </p>
        ) : null}
        <p style={{ margin: "12px 0 0" }}>
          <a href="/profile/">내 명함 만들기</a>
        </p>
        <div aria-live="polite" role="status" style={{ minHeight: 20, fontSize: 13, color: "var(--nx-muted)" }}>
          {toast}
        </div>
      </section>
    );
  }

  const toggleMainGame = (slug: string) => {
    if (card.mainGames.includes(slug)) {
      persist({ ...card, mainGames: card.mainGames.filter((g) => g !== slug) });
      setToast("");
    } else if (card.mainGames.length >= MAIN_GAMES_MAX) {
      setToast(`주력 게임은 최대 ${MAIN_GAMES_MAX}개까지예요. 하나를 해제하고 다시 골라 주세요.`);
    } else {
      persist({ ...card, mainGames: [...card.mainGames, slug] });
      setToast("");
    }
  };

  const shareLink = card.publicProfile && encodeSharedCard(card)
    ? `${window.location.origin}${window.location.pathname}?card=${encodeSharedCard(card)}`
    : "";

  return (
    <section data-component="GamerCard" aria-labelledby="nx-gamer-card-title">
      <h2 id="nx-gamer-card-title">게이머 명함</h2>
      <p className="nx-profile__sub">
        주력 게임과 UID를 한 장에 모아 두는 명함이에요. 이 기기에만 저장되고,
        공개를 켜면 링크로만 공유돼요(서버에 올라가지 않아요).
      </p>

      <div className="nx-card" aria-label="내 게이머 명함 미리보기">
        <strong style={{ fontSize: 18 }}>{card.nickname || "닉네임을 입력해 보세요"}</strong>
        {card.mainGames.length === 0 ? (
          <p role="status" style={{ margin: "8px 0 0", color: "var(--nx-muted)" }}>
            아래에서 주력 게임을 고르면 명함에 떠요.
          </p>
        ) : (
          <ul style={{ listStyle: "none", margin: "10px 0 0", padding: 0, display: "grid", gap: 6 }}>
            {card.mainGames.map((slug, i) => (
              <li key={slug} style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                <span aria-hidden="true">{i + 1}</span>
                <strong>{gameLabel(slug)}</strong>
                {card.uids[slug] ? <span>UID {card.uids[slug]}</span> : null}
                <button type="button" disabled={!card.uids[slug]}
                  aria-label={`${gameLabel(slug)} UID 복사`}
                  onClick={() => void copyUid(slug, card.uids[slug] ?? "")}>
                  UID 복사
                </button>
              </li>
            ))}
          </ul>
        )}
        {card.ownedCharacters.length > 0 ? (
          <p style={{ margin: "10px 0 0", fontSize: 13 }}>
            보유 캐릭터: {card.ownedCharacters.join(", ")}
          </p>
        ) : null}
      </div>

      <label style={{ display: "grid", gap: 4, marginTop: 14 }}>
        닉네임
        <input value={card.nickname} maxLength={NICKNAME_MAX}
          aria-label="명함 닉네임" placeholder="명함에 보일 닉네임"
          style={{ minHeight: 44, fontSize: 16 }}
          onChange={(e) => {
            const nickname = e.target.value;
            if (PII_RE.test(nickname)) {
              setToast("이메일·전화번호는 닉네임에 넣을 수 없어요.");
              return;
            }
            persist({ ...card, nickname });
          }} />
      </label>

      <h3 style={{ fontSize: 15, margin: "16px 0 8px" }}>
        주력 게임 (최대 {MAIN_GAMES_MAX}개)
      </h3>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {LFG_GAMES.map((g) => (
          <button key={g.slug} type="button" aria-pressed={card.mainGames.includes(g.slug)}
            onClick={() => toggleMainGame(g.slug)}>
            {g.label}
          </button>
        ))}
      </div>

      {card.mainGames.map((slug) => (
        <label key={slug} style={{ display: "grid", gap: 4, marginTop: 10 }}>
          {gameLabel(slug)} UID
          <input value={card.uids[slug] ?? ""} maxLength={UID_MAX}
            aria-label={`${gameLabel(slug)} UID`} placeholder="게임 안 UID"
            style={{ minHeight: 44, fontSize: 16 }}
            onChange={(e) => {
              const uid = e.target.value.trim();
              if (PII_RE.test(uid)) {
                setToast("이메일·전화번호는 UID에 넣을 수 없어요.");
                return;
              }
              persist({ ...card, uids: { ...card.uids, [slug]: uid } });
            }} />
        </label>
      ))}

      <label style={{ display: "grid", gap: 4, marginTop: 14 }}>
        보유 캐릭터 (쉼표로 구분)
        <input value={ownedDraft} aria-label="보유 캐릭터"
          placeholder="예: 캐릭터 이름, 캐릭터 이름"
          style={{ minHeight: 44, fontSize: 16 }}
          onChange={(e) => setOwnedDraft(e.target.value)}
          onBlur={() => persist({
            ...card,
            ownedCharacters: ownedDraft.split(",")
              .map((c) => c.trim()).filter(Boolean).slice(0, OWNED_MAX),
          })} />
      </label>

      <h3 style={{ fontSize: 15, margin: "16px 0 8px" }}>보유 캐릭터 기반 추천 파티</h3>
      {matched.length > 0 ? (
        <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 6 }}>
          {matched.slice(0, 5).map(({ party, matched: hit }) => (
            <li key={party.id}>
              <a href={party.href} style={{ minHeight: 44, display: "inline-flex", alignItems: "center", gap: 8 }}>
                <span>{gameLabel(party.game)} · {party.title}</span>
                {hit.length > 0 ? (
                  <span style={{ fontSize: 12, color: "var(--nx-muted)" }}>
                    보유 캐릭터와 맞아요: {hit.join(", ")}
                  </span>
                ) : null}
              </a>
            </li>
          ))}
        </ul>
      ) : card.mainGames.length > 0 ? (
        <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 6 }}>
          {card.mainGames.map((slug) => (
            <li key={slug}>
              <a href={`/lfg/?game=${slug}`}
                style={{ minHeight: 44, display: "inline-flex", alignItems: "center" }}>
                {gameLabel(slug)} 파티 모집에서 찾기
              </a>
            </li>
          ))}
        </ul>
      ) : (
        <p role="status" style={{ margin: 0, color: "var(--nx-muted)" }}>
          주력 게임과 보유 캐릭터를 정하면 맞는 파티를 여기서 바로 찾을 수 있어요.
        </p>
      )}

      <div style={{ marginTop: 16 }}>
        <button type="button"
          onClick={async () => setToast(await copyText(buildCardSummary(card, gameLabel))
            ? "명함 요약을 복사했어요. UID·개인정보는 포함되지 않아요."
            : "복사에 실패했어요.")}>
          명함 요약 1클릭 복사
        </button>
      </div>
      <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginTop: 16 }}>
        <button type="button" role="switch" aria-checked={card.publicProfile}
          onClick={() => persist({ ...card, publicProfile: !card.publicProfile })}>
          공개 프로필 {card.publicProfile ? "켜짐" : "꺼짐"}
        </button>
        {card.publicProfile ? (
          <button type="button"
            onClick={async () => setToast(await copyText(shareLink)
              ? "공개 명함 링크를 복사했어요. 링크를 받은 사람은 닉네임·주력 게임·UID를 볼 수 있어요."
              : "링크 복사에 실패했어요.")}>
            공개 명함 링크 복사
          </button>
        ) : (
          <span style={{ fontSize: 13, color: "var(--nx-muted)" }}>
            공개가 꺼져 있어 명함은 이 기기에만 있어요.
          </span>
        )}
      </div>
      <div aria-live="polite" role="status"
        style={{ minHeight: 20, fontSize: 13, color: "var(--nx-muted)", marginTop: 6 }}>
        {toast}
      </div>
    </section>
  );
}
