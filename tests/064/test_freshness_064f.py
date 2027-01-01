#!/usr/bin/env python3
"""064-F 데이터 신선도: 코드센터·허브·캘린더 정합성 (오프라인)."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
fails = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)
shared = (ROOT/"site/static/js/nexa-shared-data.js").read_text()
codes = (ROOT/"site/extra/codes/index.html").read_text()
cal = (ROOT/"site/extra/calendar/index.html").read_text()
gen = (ROOT/"site/extra/genshin/index.html").read_text()
sr = (ROOT/"site/extra/starrail/index.html").read_text()

ok('VERIFIED_AT = "2027-01-01 03:00 KST"' in shared, "점검 시각 2027-01-01 03:00")
ok("14:12" not in shared+codes+cal, "옛 점검 시각 14:12 잔존 없음")
active = shared.split("var ACTIVE = [")[1].split("];")[0]
expired = shared.split("var EXPIRED = [")[1].split("];")[0]
# 261-A: 2027-01-01 재점검 — 신규 공식 2종(TSARITSA·HAPPYNEWYEAR) 추가 · 만료 확정 5종(QYJWFB784MFL·QYJW92K1DS3X·QYJW21ZVV5Z8·QYJWQVRI39BE·KHTQ9H12ZRJO) EXPIRED 이동 → 활성 35.
_n_active = active.count('"code":')
_ten_expired = '"code": "10M1NTRNR"' in expired and '"code": "10M1NTRNR"' not in active
ok(_n_active == 35,
   f"활성 35건 (2027-01-01 261-A 재점검 — 신규 공식 2종 추가 · 만료 확정 5종 이동 · #384 PJ2KEBRAYSRM · 205-A 10M1NTRNR 만료 전환) ({_n_active})")
ok("PJ2KEBRAYSRM" in expired and "PJ2KEBRAYSRM" not in active, "#384 PJ2KEBRAYSRM 만료(2026-12-30 00:00 KST) 반영")
for c in ["GS73XANLRT","GS73XANALH","QIZSPTZEZGVG","IVYY6F3FI6ZM","DVME2MOHOQJT"]:
    ok(c in active, f"신규 제보 코드 활성 등록 {c}")
for c in ["AZHGG7H2ZQZS","2BJ64QRZ7RT8"]:
    ok(c in expired and c not in active, f"2026-12-22 사용자 실측 만료 확정 {c}")
ok("AZHG3SKV31LU" in expired and "AZHG3SKV31LU" not in active, "AZHG3SKV31LU 만료 기록")
for c in ["TSARITSASCALLTOARMS","AMONGSNEZHNAYA","GS73XDGELU","ULBBS93Q1I7R","QIZSPTZEZGVG"]:
    ok(c in active, f"원신 허브 코드(공용 활성) {c}")
ok("splitCodes" in gen and "classifyCodeStatus" in gen, "원신 허브 SSOT 직접 렌더(252-B)")
ok("7.3 특별 방송 · 한 추적기는 2027-02-12" not in gen, "ANASTASYA 오표기 제거")
ok('code: "NS4DU8AAGXBP", reward: "성옥 50 · 신용 포인트 10,000", tag:' not in sr, "스타레일 허브 NS4 활성 제거")
ok("NS4DU8AAGXBP·AEONAHA" not in sr, "스타레일 FAQ NS4 생존 표기 제거")
ok("포푸니크(참가 보상)" in cal and "오오뉴라" not in cal, "글로벌 챌린지 보상 포푸니크")
ok('id: "t-next"' in cal and 'id: "l-next"' in cal, "TFT/LoL 다음 패치 일정")
ok("게임 8종" in cal, "캘린더 게임 수 8종")
# 버전 라벨 현행 유지 (패치 전 선반영 금지)
i18n = (ROOT/"data/i18n.json").read_text()
for v in ["4.0 개막 · 티어 3.8 기준","4.8 개막 · 티어 4.7 기준","버전 7.3 기준","패치 26.24 기준","패치 19.2b 기준","버전 2.12.0 · 티어 2.9.0 기준","1.2.422(4)"]:
    ok(v in i18n, f"버전 라벨 {v}")


def test_freshness_064f():
    """pytest 수집용 진입점. 스크립트 실행(python3 이 파일)은 아래 __main__ 블록이 처리한다."""
    assert not fails, "; ".join(fails)


if __name__ == "__main__":
    print(f"\n{len(fails)} failed")
    sys.exit(1 if fails else 0)
