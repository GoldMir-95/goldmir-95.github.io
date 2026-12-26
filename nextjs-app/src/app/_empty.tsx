/** 142-B 0건 상태 공용: 준비중 안내 + 공식 출처 링크(주입 시에만, URL 추측 금지). */
export function EmptyState({ label, officialSourceUrl, officialSourceLabel = "공식 출처에서 확인하기" }: {
  label: string;
  officialSourceUrl?: string;
  officialSourceLabel?: string;
}) {
  return (
    <div data-component="EmptyState" role="status"
      style={{ border: "1px dashed var(--nx-border-strong-solid)", borderRadius: 12, padding: 16, color: "var(--nx-muted)" }}>
      <p style={{ margin: "0 0 6px", color: "var(--nx-text)" }}>{label} 준비 중이에요.</p>
      <p style={{ margin: 0, fontSize: 13 }}>확인된 정보만 채워 넣을게요. 그전까지는 공식 출처를 확인해 주세요.</p>
      {officialSourceUrl ? (
        <a href={officialSourceUrl} target="_blank" rel="noreferrer"
          style={{ display: "inline-flex", alignItems: "center", minHeight: 44 }}>
          {officialSourceLabel}
        </a>
      ) : null}
    </div>
  );
}
