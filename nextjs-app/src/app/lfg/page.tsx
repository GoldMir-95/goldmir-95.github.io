/** 145-B 파티(LFG) 보드 페이지 + 152-B 게이트 기본 OFF.
 *  보드 동작은 components/LfgBoardClient(게임탭·목적 태그 랭크 듀오/증바람/
 *  보스 협동/초반 퀘스트·티어/마이크 필터·만료 카운트다운·10초 등록 모달·
 *  매너 배지·원클릭 신고/차단). 실시간 백엔드가 없어 등록 글은 이 기기에만
 *  저장되며, 그 사실을 화면에 명시한다(가짜 실시간 주장 금지).
 *  게이트: NEXT_PUBLIC_NEXA_LFG_ENABLED="1" 일 때만 보드 마운트.
 *  기본값(미설정)은 OFF — 보드 DOM 0, 타이머·localStorage 접근 없음.
 *  실시간 연동 계약은 docs/152b-lfg-overlay.md. */
import type { Metadata } from "next";
import { LfgBoardClient } from "../../components/LfgBoardClient";
import { ogMetadata } from "../_og";

// 150-B: og:title/description 헬퍼 경유(핵심 1줄·상한·twitter 동기화)
export const metadata: Metadata = ogMetadata({
  title: "파티 모집",
  description:
    "게임·목적·티어·마이크 여부로 파티 모집글을 좁혀 보고, 만료 전에 10초 만에 모집글을 등록하세요.",
});

/** 152-B 라우트 게이트: 명시적으로 "1"일 때만 ON, 그 외 전부 OFF(기본). */
const LFG_GATE_ENABLED =
  process.env.NEXT_PUBLIC_NEXA_LFG_ENABLED === "1";

export default function LfgPage() {
  return (
    <main style={{ maxWidth: 880, margin: "0 auto", padding: "24px 16px 48px" }}>
      <h1 style={{ fontSize: 28, margin: "0 0 8px" }}>파티 모집</h1>
      {LFG_GATE_ENABLED ? (
        <>
          <p style={{ margin: "0 0 20px", color: "var(--nx-muted, #4a5866)" }}>
            게임 탭과 목적 태그로 좁히고, 남은 시간(카운트다운)이 끝나기 전에
            같이 할 사람을 구하세요. 등록은 제목만 쓰면 10초면 끝나요.
            지금은 이 기기에만 저장되고 서버 실시간 공유는 연결 전입니다.
          </p>
          <LfgBoardClient enabled={LFG_GATE_ENABLED} />
        </>
      ) : (
        <p role="status" style={{ margin: "0 0 20px", color: "var(--nx-muted, #4a5866)" }}>
          파티 모집 보드는 준비 중입니다. 실시간 공유가 연결되면 이 페이지에서
          게임·목적·티어·마이크 조건으로 모집글을 찾을 수 있어요.
        </p>
      )}
    </main>
  );
}
