/** 145-B 파티(LFG) 보드 페이지 — 정보 찾고 → 같이 할 사람까지 10초.
 *  보드 동작은 components/LfgBoardClient(게임탭·목적태그·마이크 필터·
 *  만료 카운트다운·10초 등록 모달). 백엔드·실시간 매칭은 게이트 뒤라
 *  등록 글은 이 기기에만 저장되며, 그 사실을 화면에 명시한다. */
import type { Metadata } from "next";
import { LfgBoardClient } from "../../components/LfgBoardClient";

export const metadata: Metadata = {
  title: "파티 모집",
  description:
    "게임·목적·마이크 여부로 파티 모집글을 좁혀 보고, 만료 전에 10초 만에 모집글을 등록하세요.",
};

export default function LfgPage() {
  return (
    <main style={{ maxWidth: 880, margin: "0 auto", padding: "24px 16px 48px" }}>
      <h1 style={{ fontSize: 28, margin: "0 0 8px" }}>파티 모집</h1>
      <p style={{ margin: "0 0 20px", color: "var(--nx-muted, #4a5866)" }}>
        게임 탭과 목적 태그로 좁히고, 남은 시간(카운트다운)이 끝나기 전에
        같이 할 사람을 구하세요. 등록은 제목만 쓰면 10초면 끝나요.
      </p>
      <LfgBoardClient />
    </main>
  );
}
