"use client";
/** 141-B HeaderSwitcher: 게임 허브 전환. 허브 목록은 호출자 주입(데이터 발명 없음),
 *  현재 허브 aria-current, 44px 터치, 가로 스크롤 한 줄. */
export interface HubItem { slug: string; label: string; href?: string }

export function HeaderSwitcher({ hubs, current, onSelect }: {
  hubs: HubItem[];
  current: string;
  onSelect?: (slug: string) => void;
}) {
  return (
    <header data-component="HeaderSwitcher">
      <nav aria-label="게임 허브 전환"
        style={{ display: "flex", gap: 8, overflowX: "auto", padding: 8, scrollbarWidth: "none" }}>
        {hubs.map((hub) => hub.href ? (
          <a key={hub.slug} href={hub.href} className="nx-chip"
            aria-current={hub.slug === current ? "page" : undefined}
            onClick={() => onSelect?.(hub.slug)}>{hub.label}</a>
        ) : (
          <button key={hub.slug} type="button" className="nx141-btn"
            aria-current={hub.slug === current ? "page" : undefined}
            onClick={() => onSelect?.(hub.slug)}>
            {hub.label}
          </button>
        ))}
      </nav>
    </header>
  );
}
