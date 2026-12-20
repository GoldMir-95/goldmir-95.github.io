/* NEXA 공용 리딤 코드·일정 데이터 — /codes/ · /my/ · /calendar/ 과 게임 허브(genshin·wuwa·starrail)가 함께 읽는 단일 소스.
   048-E: 쿠폰 ACTIVE·EXPIRED(아래) + 일정 EVENTS(중간) + 허브용 hubCodes() · 일정 파생 buildEvents().
   VERIFIED_AT = 전체 데이터셋(페이지) 점검 시각(2026-12-17 09:20 KST).
   개별 코드의 마지막 확인 시점은 각 code.note 에 적힌 날짜(예: 11-25 확인, 12-16 공식 게시)를 따르며,
   이번 점검에서 다시 확인하지 않은 코드는 이전 확인 시점을 그대로 둡니다.

   5단계 상태(classifyCodeStatus 로 판정, 모든 화면 공통):
     official_active        공식 공지 확인 및 기한 내 — 기본 미사용 집계 대상
     user_reported_success  사용자 사용 성공 제보 (reported + report:"success")
     unverified             미검증 코드
     verifying_expiry       만료 확인 중 코드 (verify:true — 일부 사용자 오류 제보)
     expired                만료 확정 코드 (s:"dead" 또는 만료일 경과)
   기본 미사용 수(eligibleCount / eligible)에는 official_active 이고 사용 완료로 체크하지 않은 코드만 셉니다.
   공식 확인 코드라도 서버·계정·선착순·기간 등 사용 조건에 따라 실제 교환이 불가할 수 있습니다. */
(function (root) {
  "use strict";

  var VERIFIED_DATE = "2026-12-17";
  var VERIFIED_AT = "2026-12-17 09:20 KST";
  var USED_KEY = "nexa:codes:used";

  var GAMES = {
    silver: {"label": "실버 팰리스", "short": "실팰", "redeem": "https://silverpalace.elementagames.com/special/gift/", "redeemText": "공식 교환"},
    genshin: {"label": "원신", "short": "원신", "redeem": "https://genshin.hoyoverse.com/ko/gift", "redeemText": "공식 교환"},
    wuwa: {"label": "명조", "short": "명조", "redeem": "https://wutheringwaves.kurogames.com/", "redeemText": "게임 내 입력"},
    starrail: {"label": "스타레일", "short": "스타레일", "redeem": "https://hsr.hoyoverse.com/ko/gift", "redeemText": "공식 교환"},
    pokemon: {"label": "포켓몬 챔피언스", "short": "포켓몬", "redeem": "https://pokemonkorea.co.kr/pokemon_champions", "redeemText": "게임 내 입력"}
  };
  var STATUS = { official: { label: "공식 확인" }, reported: { label: "제보만" }, dead: { label: "만료" } };
  var STATE_ORDER = ["official_active", "user_reported_success", "unverified", "verifying_expiry", "expired"];
  var STATES = {
    official_active: { key: "official_active", label: "공식 확인", longLabel: "공식 공지 확인·기한 내", description: "공식 공지에서 확인했고 만료 기한 전인 코드", counted: true },
    user_reported_success: { key: "user_reported_success", label: "사용 성공 제보", longLabel: "사용자 사용 성공 제보", description: "공식 발표는 없지만 사용 성공 사례가 보고된 코드", counted: false },
    unverified: { key: "unverified", label: "미검증", longLabel: "미검증 코드", description: "출처는 있으나 공식 확인이나 사용 성공 확인이 없는 코드", counted: false },
    verifying_expiry: { key: "verifying_expiry", label: "만료 확인 중", longLabel: "만료 확인 중", description: "일부 사용자 오류 제보가 있어 만료 여부를 확인 중인 코드", counted: false },
    expired: { key: "expired", label: "만료", longLabel: "만료 확정", description: "만료된 코드", counted: false }
  };
  var ORDER = ["silver", "genshin", "wuwa", "starrail", "pokemon"];

  /* 활성 목록(만료 확정 EXPIRED 와 별도). ends = expireAt(정확한 시각) 또는 expireDate(날짜만) 또는 빈 값(미정).
     verify = 사용자 오류 제보로 확인 중 · report:"success" = 사용자 사용 성공 제보.
     상태는 아래 classifyCodeStatus 로 파생하므로 별도 상태 필드를 중복 저장하지 않습니다.
     (2026-12-20 재확인 기준 참고: 활성 37건 = 공식 확인 19 · 성공 제보 1 · 미검증 12 · 만료 확인 중 5 · 만료 0. 만료 확정 2건(2026HYFXOXO·REDVELVETFR1)은 EXPIRED로 이동)
     048-E: 구 원신 허브에만 있던 GS73XANALH·GS73XANLRT(제보)를 ACTIVE에, AZHG3SKV31LU·2BJ64QRZ7RT8(만료)을 EXPIRED에 흡수했습니다. */
  var ACTIVE = [
    {"g": "silver", "label": "실버 팰리스", "code": "SILVERPALACE1214", "reward": "리액터 결정 1,600 · 온스 30,000 · 〈만물 연구〉 입문편 40 · 음모의 종이 책갈피 40 · 본능의 비밀 상자 10 · 표준 중합 원액 4 · 런칭 장비 3종", "s": "official", "expireAt": "2026-12-22T00:59", "ends": "2026-12-22T00:59", "note": "엘리멘타 정식 출시 프리뷰(12-05) 발표 · 12-14 출시 후부터 · 캐릭터당 1회 · 원문 표기 12-21 23:59(UTC+8)", "src": "https://silverpalace.elementagames.com/ko-kr/news"},
    {"g": "silver", "label": "실버 팰리스", "code": "JPOOH", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "report": "success", "ends": "", "note": "GamesRadar+(12-15)·게임트렌드가 ‘동작 확인’으로 소개 · 아시아 서버 교환 사례 · 엘리멘타 공식 발표는 없음", "src": "https://www.gamesradar.com/games/action-rpg/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SP1214", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "ends": "", "note": "매체 보도만 된 코드 · 공식 발표·직접 사용 확인 없음 · 서버에 따라 막힐 수 있음", "src": "https://gametrends.co.kr/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SP777", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "ends": "", "note": "매체 보도만 된 코드 · 공식 발표 없음", "src": "https://gametrends.co.kr/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SP888", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "ends": "", "note": "매체 보도만 된 코드 · 공식 발표 없음", "src": "https://gametrends.co.kr/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SILVERGIFT", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "ends": "", "note": "매체 보도만 된 코드 · 공식 발표 없음", "src": "https://gametrends.co.kr/silver-palace-codes/"},
    {"g": "genshin", "label": "원신", "code": "PJ2KEBRAYSRM", "reward": "원석 60 · 모험가의 경험 5", "s": "official", "expireDate": "2026-12-30", "ends": "2026-12-30", "note": "만료 12-29~30일로 추적기마다 하루 차이 · 10월 배포 코드 · 12-17 GachaFeed는 12-29 표기", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "TSARITSASCALLTOARMS", "reward": "원석 40 · 모라 20,000 · 영웅의 경험 3", "s": "official", "expireAt": "2027-01-16T00:59", "ends": "2027-01-16T00:59", "note": "7.3 웹이벤트 〈여왕의 소집령〉(12-16~12-21) 참가 보상 코드 · 공식 공지 원문 \"valid until January 15, 2027, 23:59 (UTC+8)\" → 한국 시간 2027-01-16 00:59", "src": "https://genshin.hoyoverse.com/ko/news/detail/167688"},
    {"g": "genshin", "label": "원신", "code": "AMONGSNEZHNAYA", "reward": "모라 20,000 · 영웅의 경험 3 · 음식 2종(원문 표기 Rimecurrant Ice Cream·Mint Jelly)", "s": "official", "ends": "", "note": "12-16 공식 X 게시 · 7.3 배포 코드 · 만료일 미표기", "src": "https://gachafeed.moe/ko/genshin/codes/"},
    {"g": "genshin", "label": "원신", "code": "ULBBS93Q1I7R", "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 마법 광물 5 · 회복 음식 2종", "s": "reported", "ends": "", "note": "12-16 공식 게시 직후 추적기·팬 계정에서 확인된 코드 · 공식 목록에는 아직 없음 · 만료일 미표기 · 보상은 HoYoLAB 코드 목록 표기", "src": "https://www.hoyolab.com/article/47822476"},
    {"g": "genshin", "label": "원신", "code": "GENSHINGIFT", "reward": "원석 50 · 영웅의 경험 3", "s": "official", "ends": "", "note": "상시 코드 · 모험 등급 2 이상 · 계정당 1회", "src": "https://genshin.hoyoverse.com/ko/gift"},
    {"g": "genshin", "label": "원신", "code": "BDDXLL2RKD9S", "reward": "원석 60 · 모험가의 경험 5", "s": "official", "ends": "", "note": "7.3 기간 신규 코드 · 12-04 공식 게시 · 만료일 미표기", "src": "https://game8.co/games/Genshin-Impact/archives/642585"},
    {"g": "genshin", "label": "원신", "code": "GS73XOQOTQ", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "official", "ends": "", "note": "12-09 공식 게시 · 만료일 미표기 · 12-17 GachaFeed: GS73XIABBB와 보상 중복으로 한쪽만 적용된다는 제보 확인 중", "src": "https://genshin.hoyoverse.com/ko/news"},
    {"g": "genshin", "label": "원신", "code": "GS73XIABBB", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "official", "ends": "", "note": "12-10 발견 · 같은 묶음 코드 · 만료일 미표기 · 12-17 GachaFeed: GS73XOQOTQ와 보상이 같아 이미 쓴 계정에서는 무효라는 제보 확인 중", "src": "https://raoncommu.com/board/genshin-impact/985"},
    {"g": "genshin", "label": "원신", "code": "GS73XANALH", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "reported", "ends": "", "note": "12-09 발견 · GS73 묶음과 같은 보상 · 공식 게시 목록에는 없음 · 12-20 추적기(Genshin.im·Fyba·Ennead) 사용 가능 표기", "src": "https://genshin.im/codes"},
    {"g": "genshin", "label": "원신", "code": "GS73XANLRT", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "reported", "ends": "", "note": "12-09 발견 · GS73 묶음과 같은 보상 · 공식 게시 목록에는 없음 · 12-20 추적기(Genshin.im·Fyba·Ennead) 사용 가능 표기", "src": "https://genshin.im/codes"},
    {"g": "genshin", "label": "원신", "code": "ANASTASYA", "reward": "모라 20,000 · 영웅의 경험 2 · 정제용 마법 광물 2", "s": "official", "ends": "", "note": "7.3 신규 캐릭터 공개에 맞춰 배포 · 원석 대신 육성 재료", "src": "https://genshin.hoyoverse.com/ko/news"},
    {"g": "genshin", "label": "원신", "code": "QYJWFB784MFL", "reward": "원석 60 · 모험가의 경험 5", "s": "official", "ends": "", "note": "11-08 배포 · 만료일 미표기", "src": "https://raoncommu.com/board/genshin-impact/985"},
    {"g": "genshin", "label": "원신", "code": "AZHGG7H2ZQZS", "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 광물 5 · 회복 음식 2종", "s": "official", "ends": "", "verify": true, "note": "11-25 확인 · CDOF4X83H7X2와 보상 구성이 같지만 따로 입력해야 함 · 12-17 GachaFeed는 만료로 분류 · 공식 만료 공지 없음", "src": "https://gachafeed.moe/ko/genshin/codes/"},
    {"g": "genshin", "label": "원신", "code": "CDOF4X83H7X2", "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 광물 5 · 회복 음식 2종", "s": "official", "ends": "", "verify": true, "note": "11-04 확인 · 만료일 미표기 · 12-17 GachaFeed는 만료로 분류 · 공식 만료 공지 없음", "src": "https://gachafeed.moe/ko/genshin/codes/"},
    {"g": "genshin", "label": "원신", "code": "YSUQJBOHAYII", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "expireDate": "2027-02-12", "ends": "2027-02-12", "note": "한 추적기만 2027-02-12 만료로 표기 · 다른 곳은 미표기", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "QYJW92K1DS3X", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "ends": "", "note": "QYJW 묶음 제보 코드 · 한 곳에서만 확인", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "QYJW21ZVV5Z8", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "ends": "", "note": "QYJW 묶음 제보 코드 · 만료일 미표기", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "QYJWQVRI39BE", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "ends": "", "note": "QYJW 묶음 제보 코드 · 만료일 미표기", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "KHTQ9H12ZRJO", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "ends": "", "note": "제보만 · 원석 60 계열", "src": "https://www.digwow.net/"},
    {"g": "wuwa", "label": "명조", "code": "WUTHERINGGIFT", "reward": "별의 소리 50 · 특급 공명 촉진제 2 · 중급 소생 스프레이 2 · 중급 에너지팩 2 · 클램 코인 10,000", "s": "official", "ends": "", "note": "상시 코드 · 만료일 미공지 · 12-17 추적기 3곳(GachaFeed·Lawod·Wiki.gg) 모두 사용 가능 표기 · 일부 계정 제보 있음 · 연각 레벨 2 이상 · 게임 안에서만 입력", "src": "https://gachafeed.moe/ko/wuwa/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "7B4VU9SSYEVT", "reward": "성옥 50 · 신용 포인트 10,000", "s": "official", "ends": "", "note": "12-02 공식 게시 · 만료일 미표기", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "STARRAILGIFT", "reward": "성옥 50 · 여행 가이드 2 · 병 음료 5 · 신용 포인트 10,000", "s": "official", "ends": "", "note": "출시부터 이어진 상시 코드 · 계정당 1회", "src": "https://hsr.hoyoverse.com/ko/gift"},
    {"g": "starrail", "label": "스타레일", "code": "OMEGA", "reward": "성옥 60 · 연료 1", "s": "official", "ends": "", "note": "장기 유지 코드 · 우편에 짧은 메시지가 함께 옴", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "CREATIONNYMPH", "reward": "성옥 60 · 연료 1 · 영웅적 변수 1", "s": "official", "ends": "", "note": "장기 유지 코드 · 퀘스트 아이템 1개가 더 붙음", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "FAREWELL", "reward": "성옥 60 · 연료 1", "s": "official", "ends": "", "note": "장기 유지 코드 · 만료일 미표기", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "IFYOUAREREADINGTHIS", "reward": "성옥 60 · 연료 1", "s": "official", "ends": "", "note": "장기 유지 코드 · 만료일 미표기", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "AEONAHA", "reward": "여행 가이드 3 · 에이언즈 풍선 2", "s": "official", "ends": "", "note": "11-11 공식 게시 · 성옥은 없음", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "5S6ZHRWTDNJB", "reward": "성옥 60", "s": "reported", "ends": "", "verify": true, "note": "사이트마다 사용 가능·만료 판정이 갈림 · 9월부터 목록에 남아 있음", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "4TKSX77Y58QK", "reward": "성옥 30 · 여행 가이드 3 · 응축한 에테르 5 · 유실된 황금 파편 4 · 신용 포인트 20,000", "s": "reported", "ends": "", "verify": true, "note": "판정 갈림 · 재료 비중이 큰 코드", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "CTK5DRQVT48F", "reward": "보상 표기 없음", "s": "reported", "ends": "", "verify": true, "note": "판정 갈림 · 출처에 보상이 적히지 않음", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "10M1NTRNR", "reward": "퀵 쿠폰 100장", "s": "official", "expireDate": "2026-12-31", "ends": "2026-12-31", "note": "Serebii·PokéBase·Critical Hits 3곳 확인(일부 표기는 12-30) · 전 세계 공용 · 계정당 1회 · 보상은 메일 박스로", "src": "https://pokebase.app/pokemon-champions/mystery-codes"}
  ];

  /* 만료 확정 기록(참고용). 상태 판정은 classifyCodeStatus 가 s:"dead"·기한 경과로 계산합니다. */
  var EXPIRED = [
    {"g": "starrail", "label": "스타레일", "code": "2026HYFXOXO", "reward": "성옥 60", "s": "dead", "expireAt": "2026-12-18T00:59", "ends": "2026-12-18T00:59", "note": "12-11 공개 · 공식 표기 \"Valid until December 17, 2026, at 23:59 (UTC+8)\" → 한국 시간 12-18 00:59 · 일부 계정 오류 제보가 있었음 · 2026-12-20 재확인 기준 만료 확정", "src": "https://www.hoyolab.com/article/47760658"},
    {"g": "starrail", "label": "스타레일", "code": "REDVELVETFR1", "reward": "성옥 60", "s": "dead", "expireAt": "2026-12-18T00:59", "ends": "2026-12-18T00:59", "note": "12-11 공개 · 공식 표기 12-17 23:59(UTC+8) → 한국 시간 12-18 00:59 · 2026HYFXOXO와 같은 묶음 · 2026-12-20 재확인 기준 만료 확정", "src": "https://www.hoyolab.com/article/47760658"},
    {"g": "genshin", "label": "원신", "code": "POYMANSXF877", "reward": "원석 20 · 구현의 수정 160", "s": "dead", "expireAt": "2026-12-16T01:00", "ends": "2026-12-16T01:00", "note": "추적기 DIGWOW 표기 한국 시간 12-16 01:00 마감 · 12-16 01:00에 종료 · 10:00 확인 기준 만료 목록 · 다른 추적기는 기한 미정이었음", "src": "https://www.digwow.net/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SILVERPALACESPB", "reward": "〈만물 연구〉 확장편 3 · 재연의 도금 책갈피 3 · 온스 20,000", "s": "dead", "ends": "", "note": "일부 서버에서 더 이상 교환되지 않는다는 제보 · 12-17 기준 GamesRadar+는 사용 가능 목록에 넣음 · 엘리멘타 공식 발표 없음 · 판정 갈림", "src": "https://metahub.wiki/silver-palace/coupons/"},
    {"g": "genshin", "label": "원신", "code": "THEHEADMAID", "reward": "원석 100 · 모라 50,000", "s": "dead", "expireAt": "2026-12-07T13:00", "ends": "2026-12-07T13:00", "note": "7.3 특별 방송 · 12-07 13:00 만료", "src": "https://game8.co/games/Genshin-Impact/archives/642585"},
    {"g": "genshin", "label": "원신", "code": "CRYOARCHONAFS", "reward": "원석 100 · 영웅의 경험 5", "s": "dead", "expireAt": "2026-12-07T13:00", "ends": "2026-12-07T13:00", "note": "7.3 특별 방송 · 12-07 13:00 만료", "src": "https://game8.co/games/Genshin-Impact/archives/642585"},
    {"g": "genshin", "label": "원신", "code": "THEWORLDSHELOVES", "reward": "원석 100 · 정제용 마법 광물 10", "s": "dead", "expireAt": "2026-12-07T13:00", "ends": "2026-12-07T13:00", "note": "7.3 특별 방송 · 12-07 13:00 만료", "src": "https://game8.co/games/Genshin-Impact/archives/642585"},
    {"g": "genshin", "label": "원신", "code": "ARCHONSANSWERS", "reward": "원석 40 · 영웅의 경험 3 · 모라 30,000", "s": "dead", "expireDate": "2026-11-29", "ends": "2026-11-29", "note": "웹 이벤트 코드 · 이벤트 종료와 함께 마감", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "KEEPUPWITHMITYA", "reward": "미탸 재료 묶음", "s": "dead", "expireDate": "2026-11-16", "ends": "2026-11-16", "note": "공지된 유효 기간(11-16 00:00 UTC+8) 경과", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "PHOTOTIME", "reward": "원석 100 · 모라 50,000", "s": "dead", "expireDate": "2026-10-26", "ends": "2026-10-26", "note": "7.2 특별 방송 코드", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "EXPERTMITYA", "reward": "원석 100 · 영웅의 경험 5", "s": "dead", "expireDate": "2026-10-26", "ends": "2026-10-26", "note": "7.2 특별 방송 코드", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "HOUROFRUIN", "reward": "원석 100 · 정제용 마법 광물 10", "s": "dead", "expireDate": "2026-10-26", "ends": "2026-10-26", "note": "7.2 특별 방송 코드", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "MIJIQ23V2437", "reward": "모라 10,000 · 모험가의 경험 10 외", "s": "dead", "ends": "", "note": "코드 목록에서 사라짐 · 7.2 배포", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "AZHG3SKV31LU", "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 마법 광물 5 · 회복 음식 2종", "s": "dead", "expireDate": "2026-12-15", "ends": "2026-12-15", "note": "12-09 무렵 제보 · 12-15 만료 표기(Fyba·Oyun Qurdu)", "src": "https://www.fyba.app/genshin/codes"},
    {"g": "genshin", "label": "원신", "code": "2BJ64QRZ7RT8", "reward": "원석 60 · 모험가의 경험 5", "s": "dead", "expireDate": "2026-12-11", "ends": "2026-12-11", "note": "12-11 만료 표기(Genshin.im)", "src": "https://genshin.im/codes"},
    {"g": "wuwa", "label": "명조", "code": "NEWFEDERATION", "reward": "별의 소리 100 · 특급 공명 촉진제 3 · 고급 소생 스프레이 2", "s": "dead", "expireAt": "2026-12-14T01:00", "ends": "2026-12-14T01:00", "note": "4.0 프리뷰 방송(12-11) · 12-14 01:00(KST) 만료 · 원문 12-13 08:00 PT", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "CHAPTEROFTHEYEAR", "reward": "별의 소리 100 · 특급 습유물 밀봉 상자 III 2 · 클램 코인 40,000", "s": "dead", "expireAt": "2026-12-14T01:00", "ends": "2026-12-14T01:00", "note": "4.0 프리뷰 방송 · 12-14 01:00(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "MECHREADY", "reward": "별의 소리 100 · 특급 튜너 20 · 고급 밀봉 통 5", "s": "dead", "expireAt": "2026-12-14T01:00", "ends": "2026-12-14T01:00", "note": "4.0 프리뷰 방송 · 12-14 01:00(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "TRAINOFSOULS", "reward": "별의 소리 100", "s": "dead", "expireDate": "2026-11-09", "ends": "2026-11-09", "note": "3.8 특별 방송 · 11-09 00:59(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "BLOOMINGFLOWERS", "reward": "별의 소리 100 외", "s": "dead", "expireDate": "2026-11-09", "ends": "2026-11-09", "note": "3.8 특별 방송 · 11-09 00:59(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "SCHOOLLIFE", "reward": "별의 소리 100 외", "s": "dead", "expireDate": "2026-11-09", "ends": "2026-11-09", "note": "3.8 특별 방송 · 11-09 00:59(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "HT4DV8SBYFTB", "reward": "성옥 100 · 신용 포인트 50,000", "s": "dead", "expireAt": "2026-12-14T01:00", "ends": "2026-12-14T01:00", "note": "4.8 특별 방송 · 12-14 01:00(KST) 만료", "src": "https://www.polygon.com/honkai-star-rail-version-4-8-livestream-codes-redeem/"},
    {"g": "starrail", "label": "스타레일", "code": "7SLDDQTSZESF", "reward": "성옥 100 · 여행 가이드 5", "s": "dead", "expireAt": "2026-12-14T01:00", "ends": "2026-12-14T01:00", "note": "4.8 특별 방송 · 12-14 01:00(KST) 만료", "src": "https://www.polygon.com/honkai-star-rail-version-4-8-livestream-codes-redeem/"},
    {"g": "starrail", "label": "스타레일", "code": "4A5DU8BBHXT3", "reward": "성옥 100 · 정제한 에테르 4", "s": "dead", "expireAt": "2026-12-14T01:00", "ends": "2026-12-14T01:00", "note": "4.8 특별 방송 · 12-14 01:00(KST) 만료", "src": "https://www.polygon.com/honkai-star-rail-version-4-8-livestream-codes-redeem/"},
    {"g": "starrail", "label": "스타레일", "code": "NEVERGONNAGIVE", "reward": "성옥 100 · 신용 포인트 50,000", "s": "dead", "expireDate": "2026-11-01", "ends": "2026-11-01", "note": "4.7 특별 방송 · 11-01 00:59(KST) 만료", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "NEVERGONNAMAKE", "reward": "성옥 100 · 여행 가이드 5", "s": "dead", "expireDate": "2026-11-01", "ends": "2026-11-01", "note": "4.7 특별 방송 · 11-01 00:59(KST) 만료", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "AHABLESSYOU", "reward": "성옥 100 · 정제한 에테르 4", "s": "dead", "expireDate": "2026-11-01", "ends": "2026-11-01", "note": "4.7 특별 방송 · 11-01 00:59(KST) 만료", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "NS4DU8AAGXBP", "reward": "성옥 50 · 신용 포인트 10,000", "s": "dead", "expireDate": "2026-12-02", "ends": "2026-12-02", "note": "추적기 다수가 12-02 만료로 표기 · HoYoverse 공식 만료 공지는 확인되지 않음 · 12월 초 코드 목록에서 사라짐", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "LA1CTRA1N1NG27", "reward": "트레이닝 티켓 2장", "s": "dead", "expireDate": "2026-11-22", "ends": "2026-11-22", "note": "라틴아메리카 인터내셔널 기념 · 11-22 마감(매체별 12-11 표기 있음)", "src": "https://pokebase.app/pokemon-champions/mystery-codes"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "CHAMP10N", "reward": "괴력몬", "s": "dead", "expireDate": "2026-08-31", "ends": "2026-08-31", "note": "출시 기념 배포", "src": "https://game8.jp/pokemon-champions/778139"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "HAJ1MAR1G1FT", "reward": "퀵 쿠폰 100장", "s": "dead", "expireDate": "2026-08-31", "ends": "2026-08-31", "note": "8월 배포", "src": "https://game8.jp/pokemon-champions/778139"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "W0R1DCHAMP10NS26", "reward": "5,000 VP", "s": "dead", "expireDate": "2026-08-31", "ends": "2026-08-31", "note": "WCS 기념 배포", "src": "https://game8.jp/pokemon-champions/778139"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "ENJ0YW0RLDS26", "reward": "WCS2026 기념 의상", "s": "dead", "expireDate": "2026-09-04", "ends": "2026-09-04", "note": "WCS2026 기념 · 09-04 08:59 마감", "src": "https://game8.jp/pokemon-champions/778139"}
  ];

  /* ====================================================================== 일정 데이터 (048-E)
     calendar 와 my 가 함께 읽는 일정 단일 소스(SSOT).
     - 일반 일정은 아래 EVENTS 에 직접 적습니다.
     - 코드 만료 일정(t:"code")은 codes 로 어떤 쿠폰 묶음인지만 적고, start 는
       쿠폰 데이터(ACTIVE·EXPIRED)의 expireAt·expireDate 에서 파생합니다.
       묶음에 없는 공식 확인(official)·활성 쿠폰(만료일 있음)은 buildEvents() 가 자동으로 일정을 만듭니다.
     start/end: 한국 시간(KST) 표기. 'YYYY-MM-DD' 는 시각 미공지(종일). */
  var EVENTS = [
    {"id": "g-maint", "g": "genshin", "t": "maint", "short": "원신 7.3 점검", "checked": "2026-12-16 10:00 KST", "title": "원신 7.3 「그녀가 사랑한 세상」 업데이트 점검", "start": "2026-12-16T07:00", "end": "2026-12-16T12:00", "note": "예상 5시간 · 점검 보상 원석 300(점검 전 모험 등급 5 이상, 우편 30일) · 7.3부터 iOS 최소 사양 15 · 사전 다운로드 PC 약 10GB·모바일 약 4GB", "src": "https://gamepatchkr.com/board/genshin/7-3-12-16-07-300-2hpeu", "srcName": "원신 7.3 점검 예고 정리(공식 공지 인용)"},
    {"id": "g-open", "g": "genshin", "t": "patch", "short": "원신 7.3 개막", "checked": "2026-12-16 10:00 KST", "title": "원신 7.3 「그녀가 사랑한 세상」 개막 · 전반 기원 「극야의 첫 여명」", "start": "2026-12-16T12:00", "note": "아나스타샤(얼음·활)와 다니카(번개·양손검) 등장 · 버전 기간 2027-01-27까지 (한국 시간 기준)", "src": "https://www.pickupcal.com/games/genshin/", "srcName": "픽업캘린더 — 원신 7.3 기간"},
    {"id": "g-code1", "g": "genshin", "t": "code", "short": "POYMANSXF877 만료", "checked": "2026-12-16 10:00 KST", "codes": ["POYMANSXF877"], "title": "원신 POYMANSXF877 코드 만료", "note": "원석 20 · 구현의 수정 160 · 추적기·매체 공통 표기 마감 시각", "src": "https://www.digwow.net/", "srcName": "DIGWOW — 원신 리딤코드 목록"},
    {"id": "g-code2", "g": "genshin", "t": "code", "short": "PJ2KEBRAYSRM 만료", "checked": "2026-12-16 10:00 KST", "codes": ["PJ2KEBRAYSRM"], "title": "원신 PJ2KEBRAYSRM 코드 만료", "note": "원석 60 · 모험가의 경험 5 · 추적기마다 12-29~30으로 하루 차이 표기", "src": "https://www.digwow.net/", "srcName": "DIGWOW — 원신 리딤코드 목록"},
    {"id": "s-code", "g": "starrail", "t": "code", "short": "HYFXOXO 만료", "checked": "2026-12-20 14:04 KST", "codes": ["2026HYFXOXO", "REDVELVETFR1"], "title": "스타레일 2026HYFXOXO · REDVELVETFR1 코드 만료", "note": "성옥 60씩(합 120) · 12-11 공개 · 공식 표기 12-17 23:59(UTC+8) → 한국 시간 12-18 00:59 · 2026HYFXOXO는 일부 계정 오류 제보 있음", "src": "https://www.hoyolab.com/article/47760658", "srcName": "HoYoLAB — HoYoFair 코드 공지(12-11)"},
    {"id": "s-maint", "g": "starrail", "t": "maint", "short": "스타레일 4.8 점검", "checked": "2026-12-20 14:04 KST", "title": "스타레일 4.8 「필름에서 온 여행객」 업데이트 점검", "start": "2026-12-23T07:00", "end": "2026-12-23T12:00", "note": "점검 정확 시각은 공식 미공지(2026-12-20 재확인 기준) · 통상 패턴 기준 07:00~12:00(KST) 예상으로 표기 · 젠레스 존 제로 콜라보(엘렌·아스트라 야오), 4.8 기간 로그인 시 아스트라 야오 100% 지급", "src": "https://gachafans.com/hsr/community/yhpyrnq-honkai-star-rail-4-8-release-date-and-time-december-23-by-re", "srcName": "GachaFans — 4.8 지역별 출시 시각"},
    {"id": "s-open", "g": "starrail", "t": "patch", "short": "스타레일 4.8 개막", "checked": "2026-12-20 14:04 KST", "title": "스타레일 4.8 버전 개막", "start": "2026-12-23T12:00", "note": "4.7 종료 후 4.8 적용 · 젠레스 존 제로 콜라보 캐릭터가 플레이어블로 합류", "src": "https://www.gematsu.com/2026/12/honkai-star-rail-version-4-8-update-traveler-from-the-film-reel-launches-december-23", "srcName": "Gematsu — 4.8 업데이트 발표"},
    {"id": "w-maint", "g": "wuwa", "t": "maint", "short": "명조 4.0 점검", "checked": "2026-12-20 14:04 KST", "title": "명조 4.0 「저물어 가는 고향, 아물지 않은 상처」 업데이트 점검", "start": "2026-12-22T05:00", "end": "2026-12-22T12:00", "note": "공식 한국어 공지(12-15) 05:00~12:00(시간대 미표기, 7시간) · 영문 공식 공지(12-14) \"2026-12-22 04:00~11:00 (UTC+8)\" → UTC+9 환산 05:00~12:00으로 일치 · 점검 보상 별의 소리 300·결정 용제 2(12-22 05:00 전 캐릭터 생성·우편 해금 계정이 대상) · 사전 다운로드 12-20 11:00(KST, 영문 공지 10:00 UTC+8) · 연장 시 추가 공지 · 영문 공지: wutheringwaves.kurogames.com/en/main/news/detail/5930", "src": "https://game.naver.com/lounge/WutheringWaves/board/detail/8585476", "srcName": "명조 공식 라운지 — 4.0 업데이트 점검 사전 공지"},
    {"id": "w-open", "g": "wuwa", "t": "patch", "short": "명조 4.0 개막", "checked": "2026-12-20 14:04 KST", "title": "명조 4.0 개막 · 연간 대형 스토리 「영원을 밝힐 불씨」", "start": "2026-12-22T12:00", "note": "4.0 점검 종료(12-22 12:00 KST, 영문 공식 공지 11:00 UTC+8 환산) 시점 개막 · 신 연방·버팔로 산맥 지역, 스트라이더 메카슈트, 신규 캐릭터 안나·루시엘, 엣지러너 콜라보 튜닝 복각", "src": "https://wuwabase.com/updates/news/4-0-preview-recap/", "srcName": "WUWABASE — 4.0 프리뷰 방송 정리"},
    {"id": "p-code", "g": "silver", "t": "code", "short": "SILVERPALACE1214 만료", "checked": "2026-12-20 14:04 KST", "codes": ["SILVERPALACE1214"], "title": "실버 팰리스 SILVERPALACE1214 쿠폰 만료", "note": "리액터 결정 1,600 · 온스 30,000 · 육성 재료·런칭 장비 3종 · 원문 12-21 23:59(UTC+8) · 캐릭터당 1회 · 보상은 우편 30일", "src": "https://silverpalace.elementagames.com/ko-kr/news", "srcName": "실버 팰리스 공식 공지(출시 프리뷰)"},
    {"id": "p-banner", "g": "silver", "t": "banner", "short": "신데렐라 픽업 종료", "checked": "2026-12-16 10:00 KST", "title": "실버 팰리스 한정 공연 「개미의 복수」 종료 — 신데렐라", "start": "2027-01-04T11:59", "note": "100회 안에 픽업 5성 확정 · 시각은 서버 시간 표기 · 누적 횟수는 다음 한정 공연으로 이월", "src": "https://silverpalace.elementagames.com/ko-kr/news", "srcName": "실버 팰리스 공식 공지(1.0 공연 일정)"},
    {"id": "k-mc", "g": "pokemon", "t": "cup", "short": "월간 챌린지 개최", "checked": "2026-12-16 10:00 KST", "title": "포켓몬 챔피언스 Monthly Challenge Series 2026.12 개최", "start": "2026-12-18T11:00", "end": "2026-12-21T10:59", "note": "싱글·레귤레이션 M-D · 3전 이상 시 개굴닌자(유대변화)·퀵 쿠폰 100장·칭호 · 엔트리는 12-11 11:00부터", "src": "https://news.pokemon-home.com/ko/page/886.html", "srcName": "포켓몬 공식 뉴스 — Monthly Challenge 2026.12"},
    {"id": "k-gc", "g": "pokemon", "t": "cup", "short": "글로벌 챌린지 개최", "checked": "2026-12-16 10:00 KST", "title": "포켓몬 챔피언스 Global Challenge 2027 III 개최", "start": "2026-12-25T11:00", "end": "2026-12-28T10:59", "note": "더블·레귤레이션 M-D · 3전 이상 시 오오뉴라·칭호 · PTC2027 출전권 · 엔트리는 12-18 11:00부터", "src": "https://pokachamp.xyz/news/887", "srcName": "포카챔프 — Global Challenge 2027 III 공지 인용"},
    {"id": "k-code", "g": "pokemon", "t": "code", "short": "10M1NTRNR 만료", "checked": "2026-12-16 10:00 KST", "codes": ["10M1NTRNR"], "title": "포켓몬 챔피언스 10M1NTRNR 시리얼 코드 만료", "note": "퀵 쿠폰 100장 · 전 세계 공용 · 계정당 1회 · 보상은 메일 박스", "src": "https://pokebase.app/pokemon-champions/mystery-codes", "srcName": "PokéBase — Mystery Gift 코드"},
    {"id": "k-go", "g": "pokemon", "t": "event", "short": "GO 연동 캠페인 종료", "checked": "2026-12-16 10:00 KST", "title": "포켓몬 챔피언스 · Pokémon GO 연동 캠페인 종료", "start": "2026-12-18T23:59", "note": "GO에서 잡은 포켓몬을 HOME을 거쳐 원정 → 윌로우박사 코디웨어 세트·트레이닝 티켓 최대 10장 · 12-08 10:00 시작 · 원문 12-18 14:59 UTC", "src": "https://op.gg/ko/pokemon-champions/gift", "srcName": "OP.GG — 포켓몬 챔피언스 선물 목록"},
    {"id": "k-bp", "g": "pokemon", "t": "event", "short": "배틀패스 M-9 종료", "checked": "2026-12-16 10:00 KST", "title": "포켓몬 챔피언스 배틀패스 시즌 M-9 종료", "start": "2027-01-06T10:59", "note": "2026-12-02 11:00 시작 · 시즌 보상은 기간 안에 수령", "src": "https://www.pokeginer.com/ko/codes/mystery-gift/", "srcName": "Pokeginer — 시즌 M-9 배틀패스 기간"},
    {"id": "t-patch", "g": "tft", "t": "patch", "short": "TFT 19.2 패치", "checked": "2026-12-17 09:20 KST", "title": "롤토체스 19.2 패치 적용 (한국 서버)", "start": "2026-12-16", "note": "라이엇 공식 일정은 PT 12-15, 한국은 12-16 · 공식 패치 노트가 12-15 게시됐고 연말까지 다음 패치 없음(19.3은 1월) · 정확한 점검 시각은 사전 공지로 확정", "src": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/", "srcName": "롤토체스 공식 — 19.2 패치 노트"},
    {"id": "g-quest", "g": "genshin", "t": "event", "short": "7.3 Discord Quest", "checked": "2026-12-17 09:20 KST", "title": "원신 7.3 Discord Quest — PC에서 15분 플레이하고 원석 받기", "start": "2026-12-16T13:00", "end": "2026-12-31T00:59", "note": "공식 공지 표기 12-16 12:00~12-30 23:59(UTC+8) → 한국 시간 12-16 13:00~12-31 00:59 · 보상 원석 20·모라 20,000·정제용 마법 광물 5·영웅의 경험 3 · 90만 명 선착순 · 보상 수령은 2027-01-27 00:59(한국 시간)까지", "src": "https://genshin.hoyoverse.com/ko/news/detail/168399", "srcName": "원신 공식 — 7.3 버전 Discord Quest(12-16)"},
    {"id": "a-release", "g": "ananta", "t": "release", "short": "무한대 출시", "checked": "2026-12-16 10:00 KST", "title": "무한대(ANANTA) 전 세계 동시 출시", "start": "2027-01-15", "note": "PC·PS5·iOS·Android · 무료 플레이 · 중국 포함 동시 출시 · 출시 시각은 공식 미발표", "src": "https://prtimes.jp/main/html/rd/p/000000668.000071247.html", "srcName": "PR TIMES — 2027-01-15 발표"},
    {"id": "past-p-launch", "g": "silver", "t": "release", "short": "실버 팰리스 출시", "checked": "2026-12-16 10:00 KST", "title": "실버 팰리스 1.0 정식 출시", "start": "2026-12-14", "note": "글로벌 동시 출시 · 캐릭터 20명 · 활력 상한 240", "src": "https://silverpalace.elementagames.com/ko-kr/", "srcName": "실버 팰리스 공식 사이트"},
    {"id": "past-g-code", "g": "genshin", "t": "code", "short": "7.3 방송 코드 만료", "checked": "2026-12-16 10:00 KST", "codes": ["THEHEADMAID", "CRYOARCHONAFS", "THEWORLDSHELOVES"], "title": "원신 7.3 방송 코드 3종 만료", "note": "THEHEADMAID·CRYOARCHONAFS·THEWORLDSHELOVES · 원석 300 상당", "src": "https://game8.co/games/Genshin-Impact/archives/642585", "srcName": "Game8 — 7.3 코드"},
    {"id": "past-w-code", "g": "wuwa", "t": "code", "short": "4.0 방송 코드 만료", "checked": "2026-12-16 10:00 KST", "codes": ["NEWFEDERATION", "CHAPTEROFTHEYEAR", "MECHREADY"], "title": "명조 4.0 프리뷰 코드 3종 만료", "note": "NEWFEDERATION·CHAPTEROFTHEYEAR·MECHREADY · 별의 소리 300 상당", "src": "https://wuwawiki.com/ko/codes/", "srcName": "WuWa Wiki — 코드 기록"},
    {"id": "past-s-code", "g": "starrail", "t": "code", "short": "4.8 방송 코드 만료", "checked": "2026-12-16 10:00 KST", "codes": ["HT4DV8SBYFTB", "7SLDDQTSZESF", "4A5DU8BBHXT3"], "title": "스타레일 4.8 방송 코드 3종 만료", "note": "HT4DV8SBYFTB·7SLDDQTSZESF·4A5DU8BBHXT3 · 성옥 300 상당", "src": "https://www.polygon.com/honkai-star-rail-version-4-8-livestream-codes-redeem/", "srcName": "Polygon — 4.8 방송 코드"}
  ];

  /* 화면 목록 분리 — 같은 '지금' 하나로 활성 목록과 만료 목록을 나눕니다(이슈 #21).
     ACTIVE 는 확인된 사실 기록이고, 그중 기한이 지난 코드는 화면에서 활성 목록으로 그리지 않고
     만료 목록으로 옮겨 딱 한 번만 그립니다. 판정은 classifyCodeStatus 하나만 씁니다.
       - 기한 경과(s:"dead" 또는 만료 시각·날짜 경과) → 만료 목록
       - 확인 중(verify) · 기한 미정(만료일 없음) → 활성 목록 유지 (임의로 만료 처리하지 않음)
     같은 게임·코드가 양쪽 배열에 있어도 한 번만 남깁니다(만료 기록 우선). */
  function splitCodes(nowDate) {
    var now = nowDate || new Date();
    var active = [], expired = [], seen = {};
    function keep(list, c) {
      if (!c || !c.g || !c.code) return;
      var id = c.g + ":" + c.code;
      if (seen[id]) return;
      seen[id] = true;
      list.push(c);
    }
    for (var i = 0; i < EXPIRED.length; i++) keep(expired, EXPIRED[i]);
    for (var j = 0; j < ACTIVE.length; j++) {
      var c = ACTIVE[j];
      if (classifyCodeStatus(c, now) === "expired") keep(expired, c);
      else keep(active, c);
    }
    return { now: now, active: active, expired: expired };
  }

  /* 화면이 필요로 하는 한쪽 목록만 — splitCodes 와 같은 판정·같은 시각 기준입니다. */
  function activeCodes(nowDate) { return splitCodes(nowDate).active; }
  function expiredCodes(nowDate) { return splitCodes(nowDate).expired; }

  var KST_OFFSET_MS = 9 * 3600000;

  function pad(n) { return (n < 10 ? "0" : "") + n; }

  /* 한국 시간(KST) 부품 — KST는 일광 절약 시간이 없어 UTC+9 고정으로 계산해도 안전합니다. */
  function kstParts(date) {
    var d = new Date((date ? date.getTime() : Date.now()) + KST_OFFSET_MS);
    return {
      y: d.getUTCFullYear(), m: pad(d.getUTCMonth() + 1), d: pad(d.getUTCDate()),
      h: pad(d.getUTCHours()), mi: pad(d.getUTCMinutes()), dow: d.getUTCDay()
    };
  }

  function dayNumOf(y, m, d) { return Date.UTC(Number(y), Number(m) - 1, Number(d)); }
  function todayNum(date) {
    var p = kstParts(date);
    return dayNumOf(p.y, p.m, p.d);
  }

  /* "YYYY-MM-DDTHH:MM"(KST) 형식의 정확한 만료 시각만 Date 로 읽습니다. 날짜만 있으면 null. */
  function parseExact(str) {
    if (!str) return null;
    var s = String(str);
    if (!/T\d{2}:\d{2}/.test(s)) return null;
    var hasSec = /T\d{2}:\d{2}:\d{2}/.test(s);
    var hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(s);
    var d = new Date(s + (hasSec ? "" : ":00") + (hasZone ? "" : "+09:00"));
    return isNaN(d.getTime()) ? null : d;
  }

  function exactOf(code) {
    if (!code) return null;
    return parseExact(code.expireAt || (code.ends && String(code.ends).indexOf("T") > -1 ? code.ends : ""));
  }
  function dateOnlyOf(code) {
    if (!code) return "";
    if (code.expireDate) return String(code.expireDate).slice(0, 10);
    var ends = code.ends ? String(code.ends) : "";
    if (ends && ends.indexOf("T") === -1) return ends.slice(0, 10);
    return "";
  }

  /* 남은 시간 표기: "12시간 36분"처럼 사람이 읽는 한국어. */
  function durationKo(ms) {
    if (ms <= 0) return "0분";
    var totalMin = Math.floor(ms / 60000);
    if (totalMin < 1) return "1분 미만";
    var days = Math.floor(totalMin / 1440);
    var hh = Math.floor((totalMin % 1440) / 60);
    var mm = totalMin % 60;
    if (days > 0) {
      return days + "일" + (hh ? " " + hh + "시간" : "") + (mm && days < 2 ? " " + mm + "분" : "");
    }
    if (hh > 0) return hh + "시간" + (mm ? " " + mm + "분" : "");
    return mm + "분";
  }

  /*
   * 만료 표기 4단계
   *   1) 정확한 시각(expireAt) 확인: "12시간 36분 남음"
   *   2) 날짜(expireDate)만 확인: "YYYY-MM-DD 만료 예정 · 시각 미공지" (오늘/내일은 오늘·내일 만료 예정 · 시각 미공지)
   *   3) 만료일 미확인: "만료일 미정"
   *   4) 일부 사용자 오류 제보(verify): "사용 가능 여부 확인 중"
   */
  function expiryInfo(code, nowDate) {
    var now = nowDate || new Date();
    var tNum = todayNum(now);
    var exact = exactOf(code);
    var dateStr = dateOnlyOf(code);
    var out = {
      tier: "unknown", label: "만료일 미정", detail: "",
      hours: null, dday: null, urgency: "", expired: false,
      verify: !!(code && code.verify), dateLabel: "", countdownLabel: ""
    };

    if (exact) {
      var diffMs = exact.getTime() - now.getTime();
      var p = kstParts(exact);
      out.dateLabel = p.y + "-" + p.m + "-" + p.d + " " + p.h + ":" + p.mi;
      out.hours = diffMs / 3600000;
      out.dday = Math.round((dayNumOf(p.y, p.m, p.d) - tNum) / 86400000);
      if (diffMs <= 0) { out.expired = true; out.tier = "exact"; out.label = "만료됨"; }
      else { out.tier = "exact"; out.label = durationKo(diffMs) + " 남음"; }
      out.countdownLabel = out.label;
    } else if (dateStr) {
      var bits = dateStr.split("-");
      var expNum = dayNumOf(bits[0], bits[1], bits[2]);
      var dd = Math.round((expNum - tNum) / 86400000);
      out.dday = dd;
      out.dateLabel = dateStr;
      out.tier = "date";
      if (dd < 0) { out.expired = true; out.label = dateStr + " 만료 · 시각 미공지"; }
      else if (dd === 0) out.label = "오늘 만료 예정 · 시각 미공지";
      else if (dd === 1) out.label = "내일 만료 예정 · 시각 미공지";
      else out.label = dateStr + " 만료 예정 · 시각 미공지";
      out.countdownLabel = out.label;
    }

    if (!out.expired) {
      if (out.tier === "exact") {
        if (out.hours <= 48) out.urgency = "urgent";
        else if (out.hours <= 168) out.urgency = "soon";
      } else if (out.dday !== null) {
        if (out.dday <= 2) out.urgency = "urgent";
        else if (out.dday <= 7) out.urgency = "soon";
      }
    }

    if (out.verify && !out.expired) {
      out.tier = "check";
      out.detail = out.label;            /* 날짜 기준 안내를 보조 문구로 남깁니다 */
      out.label = "사용 가능 여부 확인 중";
    }
    return out;
  }

  /* 정렬용 만료 시각(ms). 날짜만 확인된 코드는 그날 23:59:59 KST, 미확인은 Infinity. */
  function sortTime(code, nowDate) {
    var exact = exactOf(code);
    if (exact) return exact.getTime();
    var dateStr = dateOnlyOf(code);
    if (dateStr) {
      var bits = dateStr.split("-");
      return new Date(dateStr + "T23:59:59+09:00").getTime();
    }
    return Infinity;
  }

  function isExpired(code, nowDate) { return expiryInfo(code, nowDate).expired; }

  /* 5단계 상태 판정 — 코드 센터·MY·홈(today.js/hub.js)이 모두 이 함수 하나를 씁니다.
     우선순위: 만료(s:"dead" 또는 기한 경과) → verifying_expiry(verify) → official_active(official)
               → user_reported_success(reported + report:"success") → unverified(그 밖의 reported·미분류). */
  function classifyCodeStatus(code, nowDate) {
    if (!code) return "unverified";
    var info = expiryInfo(code, nowDate);
    if (code.s === "dead" || info.expired) return "expired";
    if (code.verify) return "verifying_expiry";
    if (code.s === "official") return "official_active";
    if (code.s === "reported" && (code.report === "success" || code.success === true)) return "user_reported_success";
    return "unverified";
  }

  function isEligibleStatus(status) { return status === "official_active"; }

  /* 기본 '미사용' 집계 대상 — official_active 이면서 아직 사용 완료로 체크하지 않은 코드만. */
  function getEligibleCodes(usedMap, nowDate) {
    var used = usedMap || {};
    var now = nowDate || new Date();
    var out = [];
    for (var i = 0; i < ACTIVE.length; i++) {
      var c = ACTIVE[i];
      if (used[c.g + ":" + c.code]) continue;
      var st = classifyCodeStatus(c, now);
      if (st !== "official_active") continue;
      out.push({ code: c, info: expiryInfo(c, now), status: st });
    }
    out.sort(function (a, b) {
      var ta = sortTime(a.code, now), tb = sortTime(b.code, now);
      if (ta !== tb) return ta - tb;
      return ORDER.indexOf(a.code.g) - ORDER.indexOf(b.code.g);
    });
    return out;
  }

  /* 상태별 목록 — 사용 완료로 체크한 코드를 뺀 ACTIVE 코드를 5단계로 나눕니다(각 배열은 만료 임박 순).
     반환: { official_active: [{code, info, status}], user_reported_success: [...], unverified: [...],
             verifying_expiry: [...], expired: [...] } */
  function getCodesByStatus(usedMap, nowDate) {
    var used = usedMap || {};
    var now = nowDate || new Date();
    var out = {};
    for (var i = 0; i < STATE_ORDER.length; i++) out[STATE_ORDER[i]] = [];
    for (var j = 0; j < ACTIVE.length; j++) {
      var c = ACTIVE[j];
      if (used[c.g + ":" + c.code]) continue;
      var st = classifyCodeStatus(c, now);
      out[st].push({ code: c, info: expiryInfo(c, now), status: st });
    }
    for (var k = 0; k < STATE_ORDER.length; k++) {
      out[STATE_ORDER[k]].sort(function (a, b) {
        var ta = sortTime(a.code, now), tb = sortTime(b.code, now);
        if (ta !== tb) return ta - tb;
        return ORDER.indexOf(a.code.g) - ORDER.indexOf(b.code.g);
      });
    }
    return out;
  }

  function ddayText(dd) {
    if (dd === null || dd === undefined) return "만료일 미정";
    if (dd < 0) return "D+" + Math.abs(dd);
    if (dd === 0) return "오늘";
    if (dd === 1) return "내일";
    return "D-" + dd;
  }

  function usedId(code) { return code.g + ":" + code.code; }

  function normalizeUsed(raw) {
    var map = {};
    if (!raw) return map;
    if (typeof raw === "string") {
      try { raw = JSON.parse(raw); } catch (e) { return map; }
    }
    if (Array.isArray(raw)) {
      for (var i = 0; i < raw.length; i++) if (typeof raw[i] === "string" && raw[i]) map[raw[i]] = true;
      return map;
    }
    if (typeof raw === "object") {
      var keys = Object.keys(raw);
      for (var k = 0; k < keys.length; k++) if (raw[keys[k]]) map[keys[k]] = true;
    }
    return map;
  }

  function loadUsed() {
    try {
      if (typeof window !== "undefined" && window.localStorage) {
        return normalizeUsed(window.localStorage.getItem(USED_KEY));
      }
    } catch (e) {}
    return {};
  }
  function saveUsed(map) {
    var clean = {};
    if (map && typeof map === "object") {
      var keys = Object.keys(map);
      for (var i = 0; i < keys.length; i++) if (map[keys[i]]) clean[keys[i]] = true;
    }
    try {
      if (typeof window !== "undefined" && window.localStorage) {
        window.localStorage.setItem(USED_KEY, JSON.stringify(clean));
        return true;
      }
    } catch (e) {}
    return false;
  }

  /* 사용 완료를 뺀 활성 코드 — 만료된 항목은 제외하되 choice 로 포함할 수 있습니다. */
  function unusedList(usedMap, nowDate, includeExpired) {
    var used = usedMap || {};
    var now = nowDate || new Date();
    var out = [];
    for (var i = 0; i < ACTIVE.length; i++) {
      var c = ACTIVE[i];
      if (used[c.g + ":" + c.code]) continue;
      var info = expiryInfo(c, now);
      if (info.expired && !includeExpired) continue;
      out.push({ code: c, info: info });
    }
    out.sort(function (a, b) {
      var ta = sortTime(a.code, now), tb = sortTime(b.code, now);
      if (ta !== tb) return ta - tb;
      var oa = ORDER.indexOf(a.code.g), ob = ORDER.indexOf(b.code.g);
      return oa - ob;
    });
    return out;
  }

  /* 게임 범위 필터 — summarize 의 3번째 인자.
     "all"·null·undefined 이면 전체(기존 2인자 호출과 똑같이 동작),
     문자열이면 그 게임 하나, 배열이면 그 게임들만 집계합니다. */
  function gameFilterSet(gameFilter) {
    if (!gameFilter || gameFilter === "all") return null;
    var list;
    if (typeof gameFilter === "string") list = [gameFilter];
    else if (typeof gameFilter === "object" && typeof gameFilter.length === "number") list = gameFilter;
    else return null;
    var set = {}, n = 0;
    for (var i = 0; i < list.length; i++) {
      var g = list[i];
      if (!g || g === "all") return null;      /* "전체"가 섞이면 전체 집계 */
      var key = String(g);
      if (!set[key]) { set[key] = true; n += 1; }
    }
    return n ? set : null;
  }
  function inGameSet(code, set) { return !set || !!set[code.g]; }

  /* 전체 수량 요약 — /codes/ 와 /my/ 가 같은 숫자를 보여 주기 위한 계산.
     기존 필드(total·unused·official·reported·check…)는 이전 호출부 호환용으로 그대로 두고,
     011-B 부터 기본 '미사용' 집계는 eligible / eligibleCount (official_active 기준)를 씁니다.
     3번째 인자 gameFilter 를 주면 고른 게임 범위에서만 같은 기준으로 다시 셉니다(모든 필드가 범위 기준).
       total           : 범위 안 ACTIVE 코드 수 (gameFilter 없으면 ACTIVE 전체 · 만료 포함 원본 총계)
       active          : 범위 안 활성 코드 수 = total - byStatus.expired (만료 확정 코드 제외 · 사용 체크와 무관)
       activeCount     : active 와 같은 값(별칭) — 화면의 ‘활성’ 표시는 이 값을 씁니다
       expiredCount    : 범위 안 만료 확정 코드 수(byStatus.expired 와 같은 값)
       used            : 사용 완료로 체크한 코드 수(만료된 코드의 기록 포함 · 누적 보존)
       usedTotal/totalUsed : used 와 같은 값(별칭) — 저장된 사용 기록 전체
       activeUsed      : 사용 완료로 체크했고 아직 만료되지 않은 코드 수 — 사용률 분자는 이 값만 씁니다
       expiredUsed     : 사용 완료로 체크했지만 이미 만료된 코드 수(기록은 보존, 사용률에서는 제외)
       scope           : "all" 또는 범위 게임 id(","로 이어 붙인 문자열)
       scoped          : 게임 범위가 걸렸는지(true/false)
       eligible        : official_active 이고 사용 완료로 체크하지 않은 코드 수 (기본 미사용 수)
       eligibleCount   : eligible 과 같은 값(별칭)
       eligibleTotal   : official_active 전체 수 (사용 체크 여부와 무관)
       userReportedSuccess / unverified / verifyingExpiry : 각 상태의 미사용 코드 수(별도 분류)
       excluded        : 미검증 + 만료 확인 중 (기본 집계에서 제외되는 코드 수)
       notCounted      : 사용 성공 제보 + 미검증 + 만료 확인 중 (기본 집계에 들지 않는 미사용 코드 전체)
       byStatus        : 범위 안 ACTIVE 를 5단계로 센 수(사용 체크 포함) */
  function summarize(usedMap, nowDate, gameFilter) {
    var used = usedMap || {};
    var now = nowDate || new Date();
    var scope = gameFilterSet(gameFilter);
    var out = {
      total: 0, active: 0, activeCount: 0, expiredCount: 0, used: 0, activeUsed: 0, expiredUsed: 0, usedTotal: 0, totalUsed: 0,
      unused: 0, official: 0, reported: 0,
      scope: scope ? Object.keys(scope).join(",") : "all", scoped: !!scope,
      urgent: 0, soon: 0, check: 0, expiredActive: 0, unknownDate: 0,
      eligible: 0, eligibleCount: 0, eligibleTotal: 0,
      userReportedSuccess: 0, unverified: 0, verifyingExpiry: 0,
      excluded: 0, notCounted: 0,
      byStatus: { official_active: 0, user_reported_success: 0, unverified: 0, verifying_expiry: 0, expired: 0 }
    };
    for (var i = 0; i < ACTIVE.length; i++) {
      var c = ACTIVE[i];
      if (!inGameSet(c, scope)) continue;
      out.total += 1;
      var st = classifyCodeStatus(c, now);
      out.byStatus[st] += 1;
      if (st === "official_active") out.eligibleTotal += 1;
      if (used[c.g + ":" + c.code]) {
        /* 사용 완료 기록은 만료 여부와 상관없이 누적(used = usedTotal)으로 보존합니다.
           다만 사용률의 분자에 넣을 수 있는 것은 그중 아직 만료되지 않은 코드(activeUsed)뿐입니다.
           만료된 코드의 사용 기록(expiredUsed)까지 분자에 더하면 남은 코드를 하나도 쓰지 않았는데
           100%로 보이는 문제가 생깁니다. */
        out.used += 1;
        if (st === "expired") out.expiredUsed += 1;
        else out.activeUsed += 1;
        continue;
      }
      var info = expiryInfo(c, now);
      if (info.expired) { out.expiredActive += 1; continue; }
      out.unused += 1;
      if (c.s === "official") out.official += 1; else out.reported += 1;
      if (st === "official_active") out.eligible += 1;
      else if (st === "user_reported_success") out.userReportedSuccess += 1;
      else if (st === "unverified") out.unverified += 1;
      else if (st === "verifying_expiry") out.verifyingExpiry += 1;
      if (info.tier === "check") out.check += 1;
      if (info.tier === "unknown") out.unknownDate += 1;
      /* 만료 임박(urgent·soon) 집계는 공식 확인·미사용·기한 내 코드만 — 미검증·확인 중·사용 성공 제보는 제외합니다. */
      if (st === "official_active") {
        if (info.urgency === "urgent") out.urgent += 1;
        else if (info.urgency === "soon") out.soon += 1;
      }
    }
    /* 활성 코드 = 범위 안 총계에서 만료 확정(byStatus.expired)을 뺀 수.
       사용 완료 체크는 상태를 바꾸지 않으므로 활성 수를 줄이지 않습니다(체크는 미사용/사용 집계에만 영향). */
    out.expiredCount = out.byStatus.expired;
    out.active = out.total - out.byStatus.expired;
    out.activeCount = out.active;
    /* 누적 사용 기록 별칭 — 화면·외부 호출부가 읽기 쉬운 이름으로도 제공합니다. */
    out.usedTotal = out.used;
    out.totalUsed = out.used;
    out.eligibleCount = out.eligible;
    out.excluded = out.unverified + out.verifyingExpiry;
    out.notCounted = out.userReportedSuccess + out.excluded;
    return out;
  }

  /* ------------------------------------------------------------ 일정 파생 (048-E)
     EVENTS 의 코드 만료 일정(t:"code")은 codes 만 적혀 있고 start 가 없습니다.
     쿠폰 데이터의 expireAt·expireDate 에서 start 를 파생하고, 어느 묶음에도 없는
     공식 확인(official)·활성 쿠폰(만료일 있음)은 일정을 자동으로 만듭니다.
     제보(reported)만 있는 코드의 추적기 표기는 일정으로 올리지 않습니다. */
  function couponExpiryOf(c) {
    if (!c) return "";
    return c.expireAt || c.expireDate || c.ends || "";
  }

  function findCoupon(g, code) {
    for (var i = 0; i < EXPIRED.length; i++) {
      if (EXPIRED[i].g === g && EXPIRED[i].code === code) return EXPIRED[i];
    }
    for (var j = 0; j < ACTIVE.length; j++) {
      if (ACTIVE[j].g === g && ACTIVE[j].code === code) return ACTIVE[j];
    }
    return null;
  }

  function buildEvents() {
    var out = [];
    var covered = {};
    function clone(o) {
      var r = {};
      for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) r[k] = o[k];
      return r;
    }
    for (var i = 0; i < EVENTS.length; i++) {
      var e = EVENTS[i];
      var ev = clone(e);
      if (e.t === "code" && e.codes && e.codes.length) {
        var start = "";
        for (var ci = 0; ci < e.codes.length; ci++) {
          var cc = findCoupon(e.g, e.codes[ci]);
          covered[e.g + ":" + e.codes[ci]] = true;
          var x = couponExpiryOf(cc);
          if (x && (!start || x < start)) start = x;
        }
        if (!start) continue;   /* 만료일을 파생할 수 없는 코드 일정은 그리지 않습니다. */
        ev.start = start;
      }
      out.push(ev);
    }
    for (var a = 0; a < ACTIVE.length; a++) {
      var c = ACTIVE[a];
      if (c.s !== "official" || c.verify) continue;
      if (covered[c.g + ":" + c.code]) continue;
      var st = couponExpiryOf(c);
      if (!st) continue;
      var glabel = (GAMES[c.g] && GAMES[c.g].label) || c.label || c.g;
      out.push({
        id: "code-auto-" + c.g + "-" + c.code,
        g: c.g, t: "code",
        short: c.code + " 만료",
        checked: VERIFIED_AT,
        title: glabel + " " + c.code + " 코드 만료",
        start: st,
        note: (c.reward ? c.reward + " · " : "") + (c.note || ""),
        src: c.src || "",
        srcName: glabel + " 리딤 코드 출처"
      });
    }
    return out;
  }

  /* 허브 페이지용 — 한 게임의 쿠폰을 상태별로 나눠 돌려줍니다(048-E).
     active  : 공식 확인·만료 확인 중 (지금 써 볼 수 있다고 안내하는 코드)
     soft    : 사용 성공 제보·미검증 (동작 미확인)
     expired : 만료 확정
     각 항목은 { code, info, status } 이고 getCodesByStatus 와 같은 모양입니다. */
  function hubCodes(game, nowDate) {
    var now = nowDate || new Date();
    var split = splitCodes(now);
    var groups = { active: [], soft: [], expired: [] };
    function row(c) {
      return { code: c, info: expiryInfo(c, now), status: classifyCodeStatus(c, now) };
    }
    function order(a, b) {
      var ta = sortTime(a.code, now), tb = sortTime(b.code, now);
      if (ta !== tb) return ta - tb;
      return ACTIVE.indexOf(a.code) - ACTIVE.indexOf(b.code);
    }
    for (var i = 0; i < split.active.length; i++) {
      var c = split.active[i];
      if (c.g !== game) continue;
      var st = classifyCodeStatus(c, now);
      if (st === "official_active" || st === "verifying_expiry") groups.active.push(row(c));
      else groups.soft.push(row(c));
    }
    groups.active.sort(order);
    groups.soft.sort(order);
    for (var j = 0; j < split.expired.length; j++) {
      var e = split.expired[j];
      if (e.g === game) groups.expired.push(row(e));
    }
    return groups;
  }

  var API = {
    verifiedDate: VERIFIED_DATE,
    verifiedAt: VERIFIED_AT,
    usedKey: USED_KEY,
    games: GAMES,
    status: STATUS,
    states: STATES,
    stateOrder: STATE_ORDER,
    order: ORDER,
    active: ACTIVE,
    expired: EXPIRED,
    splitCodes: splitCodes,
    activeCodes: activeCodes,
    expiredCodes: expiredCodes,
    parseExact: parseExact,
    exactOf: exactOf,
    dateOnlyOf: dateOnlyOf,
    expiryInfo: expiryInfo,
    sortTime: sortTime,
    isExpired: isExpired,
    classifyCodeStatus: classifyCodeStatus,
    isEligibleStatus: isEligibleStatus,
    getEligibleCodes: getEligibleCodes,
    getCodesByStatus: getCodesByStatus,
    ddayText: ddayText,
    durationKo: durationKo,
    usedId: usedId,
    normalizeUsed: normalizeUsed,
    loadUsed: loadUsed,
    saveUsed: saveUsed,
    unusedList: unusedList,
    summarize: summarize,
    gameFilterSet: gameFilterSet,
    inGameSet: inGameSet,
    events: buildEvents(),
    buildEvents: buildEvents,
    couponExpiryOf: couponExpiryOf,
    hubCodes: hubCodes
  };

  root.NEXA_CODES = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof window !== "undefined" ? window : this);
