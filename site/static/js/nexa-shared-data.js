/* NEXA 공용 리딤 코드 데이터 — /codes/ 와 /my/ 가 함께 읽는 단일 소스.
   VERIFIED_AT = 전체 데이터셋(페이지) 점검 시각(2027-01-01 03:00 KST).
   개별 코드의 마지막 확인 시점은 각 code.note 에 적힌 날짜(예: 11-25 확인, 12-16 공식 게시)를 따르며,
   이번 점검에서 다시 확인하지 않은 코드는 이전 확인 시점을 그대로 둡니다.

   5단계 상태(classifyCodeStatus 로 판정, 모든 화면 공통):
     official_active        공식 공지 확인 및 기한 내 — 기본 미사용 집계 대상
     user_reported_success  사용자 사용 성공 제보 (reported + report:"success")
     unverified             미검증 코드
     verifying_expiry       만료 확인 중 코드 (verify:true — 일부 사용자 오류 제보)
     expired                만료 확정 코드 (s:"dead" 또는 만료일 경과)
   기본 미사용 수(eligibleCount / eligible)에는 official_active 이고 사용 완료로 체크하지 않은 코드만 셉니다.
   공식 확인 코드라도 서버·계정·선착순·기간 등 사용 조건에 따라 실제 교환이 불가할 수 있습니다.

   079: 브라우저 로컬 ‘만료됨’ 제보(nexa:codes:reportedExpired) — 사용자가 교환해 보니 코드 자체가
   만료됐다고 확인한 코드는 사용 완료(내가 씀)와 구분해 활성 목록·미사용 집계·다음 미사용 바에서 뺍니다.
   이 기능을 쓰는 호출부는 splitCodes/summarize/getEligibleCodes… 에 reportedMap 을 함께 넘깁니다. */
(function (root) {
  "use strict";

  var VERIFIED_DATE = "2027-01-01";
  var VERIFIED_AT = "2027-01-01 03:00 KST";
  var USED_KEY = "nexa:codes:used";
  var REPORTED_KEY = "nexa:codes:reportedExpired";

  /* redeemCodeParam: 공식 교환 페이지가 ?code= 쿼리로 코드 입력칸을 미리 채워 주는지(2026-12-22 실제 페이지로 확인).
     · 원신 genshin.hoyoverse.com/ko/gift?code=… — 입력칸 자동 채움(리딤 확인 버튼만 누르면 됨)
     · 스타레일 hsr.hoyoverse.com/gift?code=… — 언어 경로(/ko/gift)는 404, 언어 없는 /gift 로 열림
     · 실버 팰리스 silverpalace.elementagames.com/special/gift/?code=… — 입력칸 자동 채움(대문자 변환)
     · 명조·포켓몬 챔피언스는 웹 교환 페이지가 없어 게임 안에서만 입력 — 가짜 ?code= 를 붙이지 않습니다. */
  var GAMES = {
    silver: {"label": "실버 팰리스", "short": "실팰", "redeem": "https://silverpalace.elementagames.com/special/gift/", "redeemText": "공식 교환", "redeemCodeParam": true},
    genshin: {"label": "원신", "short": "원신", "redeem": "https://genshin.hoyoverse.com/ko/gift", "redeemText": "공식 교환", "redeemCodeParam": true},
    wuwa: {"label": "명조", "short": "명조", "redeem": "https://wutheringwaves.kurogames.com/", "redeemText": "게임 내 입력", "redeemCodeParam": false},
    starrail: {"label": "스타레일", "short": "스타레일", "redeem": "https://hsr.hoyoverse.com/gift", "redeemText": "공식 교환", "redeemCodeParam": true},
    pokemon: {"label": "포켓몬 챔피언스", "short": "포켓몬", "redeem": "https://pokemonkorea.co.kr/pokemon_champions", "redeemText": "게임 내 입력", "redeemCodeParam": false}
  };

  /* 게임·코드에 맞는 공식 교환 URL — 자동 입력을 지원하는 게임만 ?code= 를 붙입니다. */
  function redeemUrl(game, code) {
    var info = GAMES[game];
    if (!info || !info.redeem) return "";
    var clean = String(code == null ? "" : code).replace(/\s+/g, "");
    if (info.redeemCodeParam && clean) {
      return info.redeem + (info.redeem.indexOf("?") > -1 ? "&" : "?") + "code=" + encodeURIComponent(clean);
    }
    return info.redeem;
  }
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
     (2026-12-22 사용자 실측 반영: 원신 AZHGG7H2ZQZS·2BJ64QRZ7RT8 은 만료됨이 확인돼 EXPIRED 로 이동 → 활성 40건.
     064-F: GS73XANLRT·GS73XANALH·QIZSPTZEZGVG·IVYY6F3FI6ZM(원신)·DVME2MOHOQJT(명조, 판정 갈림) 미검증/확인 중으로 등록) */
  var ACTIVE = [
    {"g": "silver", "label": "실버 팰리스", "code": "JPOOH", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "report": "success", "ends": "", "note": "GamesRadar+(12-15)·게임트렌드가 ‘동작 확인’으로 소개 · 아시아 서버 교환 사례 · 엘리멘타 공식 발표는 없음 · 12-21 확인(추적기 목록 대조) · 12-25 확인: GamesRadar+(12-23 갱신)·Game8(12-21)·정리 글(12-23)은 만료 분류, gametory(12-25)·silverpalace.life(12-22·tooltip.gg 12-20 인게임 확인)는 활성 표기 → 판정 갈림, 미검증 상태 유지 · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·hakosilverpalace 활성 / GamesRadar(12-23)·Game8(12-21)·Hypewire(12-30)·tooltip.gg(12-31) 만료 분류 → 판정 갈림, 사용 성공 제보 상태 유지", "src": "https://www.gamesradar.com/games/action-rpg/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SP1214", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "ends": "", "note": "매체 보도만 된 코드 · 공식 발표·직접 사용 확인 없음 · 서버에 따라 막힐 수 있음 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·Prydwen(12-28)·GamesRadar(12-23)·Hypewire(12-30) 활성 · 엘리멘타 공지 미기재(제보 유지)", "src": "https://gametrends.co.kr/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SP777", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "ends": "", "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·Prydwen(12-28)·GamesRadar(12-23)·Hypewire(12-30) 활성 · 엘리멘타 공지 미기재(제보 유지)", "src": "https://gametrends.co.kr/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SP888", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "ends": "", "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·Prydwen(12-28)·GamesRadar(12-23)·Hypewire(12-30) 활성 · 엘리멘타 공지 미기재(제보 유지)", "src": "https://gametrends.co.kr/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SILVERGIFT", "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2", "s": "reported", "ends": "", "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·Prydwen(12-28)·GamesRadar(12-23)·Hypewire(12-30) 활성 · 엘리멘타 공지 미기재(제보 유지)", "src": "https://gametrends.co.kr/silver-palace-codes/"},
    {"g": "silver", "label": "실버 팰리스", "code": "SILVERPALACESPB", "reward": "〈만물 연구〉 확장편 3 · 재연의 도금 책갈피 3 · 온스 20,000", "s": "reported", "ends": "", "verify": true, "note": "일부 서버에서 교환되지 않는다는 제보와 12-20 확인 추적기 다수의 사용 가능 표기가 갈림 · 엘리멘타 공식 발표 없음 · 12-21 확인(판정 갈림 유지) · 12-25 확인: GamesRadar+(12-23 갱신)·Game8(12-21)·GachaFeed는 만료 분류, gametory(12-25)·silverpalace.life(12-22)는 활성 표기 → 판정 갈림 유지 · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·tooltip.gg(12-31)·Hypewire(12-30)·silverpalace.life(12-29) 만료 분류 / GamsGo(12-31) 판정 갈림 → 만료 확인 중 유지", "src": "https://gamecodestoday.com/silver-palace-codes"},
    {"g": "genshin", "label": "원신", "code": "TSARITSASCALLTOARMS", "reward": "원석 40 · 모라 20,000 · 영웅의 경험 3", "s": "official", "expireAt": "2027-01-16T00:59", "ends": "2027-01-16T00:59", "note": "7.3 웹이벤트 〈여왕의 소집령〉(12-16~12-21) 참가 보상 코드 · 공식 공지 원문 \"valid until January 15, 2027, 23:59 (UTC+8)\" → 한국 시간 2027-01-16 00:59 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): 공식 공지 2027-01-16 00:59까지 유효 · hoyo-codes OK·GachaFeed(12-31)·kaption(12-31)·gacha.gg(12-30) 활성", "src": "https://genshin.hoyoverse.com/ko/news/detail/167688"},
    {"g": "genshin", "label": "원신", "code": "TSARITSA", "reward": "원석 30 · 영웅의 경험 2 · 모라 20,000", "s": "official", "expireAt": "2027-01-31T01:00", "ends": "2027-01-31T01:00", "note": "12-29 공식 게시(HoYoLAB 공식 글 〈And the Snow Falls〉 MV) · 공식 원문 \"expire on January 30, 2027 11:00:00 (UTC-5)\" → 한국 시간 2027-01-31 01:00 · 12-31 확인(UTC): hoyo-codes OK·Prydwen(12-30)·GachaFeed(12-31)·kaption(12-31) 활성", "src": "https://www.hoyolab.com/article/47989075"},
    {"g": "genshin", "label": "원신", "code": "HAPPYNEWYEAR", "reward": "모라 20,000 · 영웅의 경험 3 · Grace of Everwinter 1 · Order of the Morning 1 · Hoarfrost Soup 1 · Iridescent Aria 1 · Energy-Replenishing Meal 1", "s": "official", "expireAt": "2027-01-10T01:00", "ends": "2027-01-10T01:00", "note": "12-28 공식 X @GenshinImpact 게시(\"Redemption Code: HappyNewYear\") · 공식 공지 〈New Year's Blessings from the Land of Snow〉 원문 \"valid until January 10, 2027, 00:00:00 (UTC+8)\" → 한국 시간 2027-01-10 01:00 · 12-31 확인(UTC): hoyo-codes OK·GachaFeed(12-31)·kaption(12-31)·Prydwen(12-30) 활성", "src": "https://genshin.hoyoverse.com/en/news/detail/168500"},
    {"g": "genshin", "label": "원신", "code": "AMONGSNEZHNAYA", "reward": "모라 20,000 · 영웅의 경험 3 · 음식 2종(원문 표기 Rimecurrant Ice Cream·Mint Jelly)", "s": "official", "ends": "", "note": "12-16 공식 X @GenshinImpact 게시 · 만료일 미표기 · 전 서버(중국 제외) · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): GachaFeed(12-31)·kaption(12-31)·gacha.gg(12-30)·Prydwen(12-30) 활성 · ennead 비활성 표기 판정 갈림", "src": "https://genshin.hoyoverse.com/ko/gift?code=AMONGSNEZHNAYA"},
    {"g": "genshin", "label": "원신", "code": "ULBBS93Q1I7R", "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 마법 광물 5 · 회복 음식 2종", "s": "reported", "ends": "", "note": "12-16 공식 게시 직후 추적기·팬 계정에서 확인된 코드 · 공식 목록에는 아직 없음 · 만료일 미표기 · 보상은 HoYoLAB 코드 목록 표기 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): hoyo-codes OK·GachaFeed(12-31)·kaption(12-31)·gacha.gg(12-30) 활성 · 공식 게시 원문 미확인 → 제보 유지", "src": "https://www.hoyolab.com/article/47822476"},
    {"g": "genshin", "label": "원신", "code": "BDDXLL2RKD9S", "reward": "원석 60 · 모험가의 경험 5", "s": "official", "ends": "", "note": "12-04 공식 게시(추적기·커뮤니티 체크리스트) · 만료일 미표기 · 전 서버(중국 제외) · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): hoyo-codes OK·GachaFeed(12-31)·kaption(12-31)·gacha.gg(12-30) 활성", "src": "https://genshin.hoyoverse.com/ko/gift?code=BDDXLL2RKD9S"},
    {"g": "genshin", "label": "원신", "code": "GS73XOQOTQ", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "official", "ends": "", "note": "12-09 공식 게시 · 만료일 미표기 · GS73X 묶음은 계정당 1개만 적용 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·Fandom 위키·Prydwen(12-30) 활성 / ennead·Fyba 비활성 표기 판정 갈림", "src": "https://genshin.hoyoverse.com/ko/news"},
    {"g": "genshin", "label": "원신", "code": "GS73XIABBB", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "official", "ends": "", "note": "12-09 공식 X(엘라 머스크 계정) 게시 · GS73X 묶음 중 계정당 1개만 사용 가능 · 만료일 미표기 · 전 서버(중국 제외) · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): gacha.gg(12-30)·Fandom 위키·allthings(12-30) 활성 / GachaFeed(12-31)·Fyba 만료 표기 판정 갈림", "src": "https://genshin.hoyoverse.com/ko/gift?code=GS73XIABBB"},
    {"g": "genshin", "label": "원신", "code": "GS73XDGELU", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "official", "ends": "", "note": "12-16 공식 X @GenshinImpact 게시 · GS73X 묶음 중 계정당 1개만 사용 가능 · 만료일 미표기 · 전 서버(중국 제외) · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): Fandom 위키·gamertagmythras(12-30)·Prydwen(12-30) 활성 / ennead·Fyba 비활성 표기 판정 갈림", "src": "https://genshin.hoyoverse.com/ko/gift?code=GS73XDGELU"},
    {"g": "genshin", "label": "원신", "code": "ANASTASYA", "reward": "모라 20,000 · 영웅의 경험 2 · 정제용 마법 광물 2", "s": "official", "ends": "", "note": "12-04 공식 X 게시 · 만료일 미표기 · 전 서버(중국 제외) · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): hoyo-codes OK·GachaFeed(12-31)·kaption(12-31)·gacha.gg(12-30)·Prydwen(12-30) 활성", "src": "https://genshin.hoyoverse.com/ko/gift?code=ANASTASYA"},
    {"g": "genshin", "label": "원신", "code": "CDOF4X83H7X2", "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 광물 5 · 회복 음식 2종", "s": "reported", "ends": "", "verify": true, "note": "11-04 발견(추적기) · 12-16 추적기 목록에서 제외 · 12-23 GachaFeed 만료 분류(목록에서 사라짐) · 공식 만료 공지 없음 · 일부 한국 추적기는 활성 표기 · 12-23 확인(판정 갈림 유지) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30) 만료 분류 / Prydwen(12-30) 활성 표기 → 판정 갈림 유지", "src": "https://gachafeed.moe/ko/genshin/codes/"},
    {"g": "genshin", "label": "원신", "code": "YSUQJBOHAYII", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "expireDate": "2027-02-12", "ends": "2027-02-12", "note": "한 추적기만 2027-02-12 만료로 표기 · 다른 곳은 미표기 · 12-31 확인(UTC): ennead 활성(BDDXLL2RKD9S 변형 묶음)·Prydwen(12-30) 활성 / dogdrip·Fyba 만료 표기 판정 갈림", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "GS73XANLRT", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "reported", "ends": "", "note": "12-09 발견 · GS73X 묶음은 계정당 1개만 적용 · 공식 게시 미확인 · 일부 추적기는 12-24 만료로 표기, 다른 목록은 만료일 미표기 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): Fandom 위키·gamertagmythras(12-30) 활성 / gacha.gg(12-30)·dogdrip 만료 표기 판정 갈림", "src": "https://timesaver.gg/blog/genshin-impact-codes-october-2026"},
    {"g": "genshin", "label": "원신", "code": "GS73XANALH", "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5", "s": "reported", "ends": "", "note": "12-09 발견 · GS73X 묶음은 계정당 1개만 적용 · 공식 게시 미확인 · 만료일 미표기 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): Fandom 위키·gamertagmythras(12-30) 활성 / ennead·Fyba 비활성 표기 판정 갈림", "src": "https://codes.andxo.com/genshin-impact/codes"},
    {"g": "genshin", "label": "원신", "code": "QIZSPTZEZGVG", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "ends": "", "note": "12-19 단일 피드에서 처음 확인 · 공식 게시·사용 성공 확인 없음 · 만료일 미표기 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): ennead 활성(BDDXLL2RKD9S 변형 묶음)·Prydwen(12-30) 활성 / dogdrip 만료 표기 판정 갈림", "src": "https://gamertagmythras.com/blog/genshin-impact/genshin-impact-codes"},
    {"g": "genshin", "label": "원신", "code": "IVYY6F3FI6ZM", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "ends": "", "note": "12-19 단일 피드에서 처음 확인 · 공식 게시·사용 성공 확인 없음 · 만료일 미표기 · 12-21 확인(추적기 목록 대조) · 12-31 확인(UTC): ennead 활성(BDDXLL2RKD9S 변형 묶음) / Fyba 만료 표기 판정 갈림", "src": "https://gamertagmythras.com/blog/genshin-impact/genshin-impact-codes"},
    {"g": "genshin", "label": "원신", "code": "IVYY41SS212I", "reward": "원석 60 · 모험가의 경험 5", "s": "reported", "ends": "", "note": "12-24~25 추적기(GachaFeed 12-25 05:06 UTC·Fyba·Oculi·GameSkim)·HoYoLAB 코드 목록에서 확인 · 공식 게시 원문 미확인 · 만료일 미표기 · 12-25 확인 · 12-31 확인(UTC): hoyo-codes OK·GachaFeed(12-31)·gacha.gg(12-30)·Prydwen(12-30) 활성 · 보상 표기는 추적기마다 달라 미확정", "src": "https://gachafeed.moe/ko/genshin/codes/"},
    {"g": "wuwa", "label": "명조", "code": "WUTHERINGGIFT", "reward": "별의 소리 50 · 특급 공명 촉진제 2 · 중급 소생 스프레이 2 · 중급 에너지팩 2 · 클램 코인 10,000", "s": "official", "ends": "", "note": "출시(2024-05-23) 기념 상시 코드 — 런칭 당시 공식·플랫폼 배포 · 만료일 미공지 · 전 서버 · 계정당 1회 · 게임 내 입력(연각 레벨 2) · 일부 계정 제보 있음 · 12-23 확인(추적기·팬 위키 활성) · 12-31 확인(UTC): GachaFeed(12-31)·GachaHaven(12-31)·tooltip.gg(12-31) 활성(상시·게임 내 입력)", "src": "https://wutheringwaves.kurogames.com/"},
    {"g": "wuwa", "label": "명조", "code": "DVME2MOHOQJT", "reward": "별의 소리 20 · 클램 코인 20,000", "s": "reported", "ends": "", "verify": true, "note": "추적기 1곳만 활성 표기(12-16 확인), 다른 추적기는 만료로 분류해 판정 갈림 · 공식 게시 없음 · 12-21 확인(판정 갈림 유지) · 12-31 확인(UTC): KodeGG만 활성 표기(단일 출처) · GachaFeed·tooltip.gg·GachaHaven 미등재 → 만료 확인 중 유지", "src": "https://levelrig.com/guides/wuthering-waves-codes"},
    {"g": "starrail", "label": "스타레일", "code": "STARRAILZZZERO", "reward": "여행 가이드 ×3 · ≪복슬복슬호≫ 다기능 응원봉 ×2", "s": "official", "ends": "", "note": "12-23 HoYoLAB 공식 계정 게시(스타레일×젠레스 존 제로 콜라보) · 보상은 추적기 표기(영문 The Fluffy Multi-Functional Fan Glowstick ×2) · 이벤트 12/30 22:59(UTC+8) · 코드 만료일 미표기 · 12-24 확인 · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·GachaHaven(12-31)·kaption(12-31) 활성", "src": "https://www.hoyolab.com/article/47913275"},
    {"g": "starrail", "label": "스타레일", "code": "5A5VAMGNBAV3", "reward": "성옥 50 · 신용 포인트 10,000", "s": "reported", "ends": "", "note": "12-24 공식 게시 직후 추적기·팬 X에서 확인(GachaFeed·GNET·Fyba·GachaHaven·HoYoLAB 목록) · 공식 게시 원문 페이지 미확인 · 만료일 미표기 · 12-25 확인 · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·GachaHaven(12-31) 활성 · 공식 게시 원문 미확인 → 제보 유지", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "STARRAILGIFT", "reward": "성옥 50 · 여행 가이드 2 · 병 음료 5 · 신용 포인트 10,000", "s": "official", "ends": "", "note": "출시부터 이어진 상시 코드 · 계정당 1회 · 공식 교환 페이지 안내 · 모든 서버 · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·GachaHaven(12-31)·kaption(12-31) 활성", "src": "https://hsr.hoyoverse.com/ko/gift"},
    {"g": "starrail", "label": "스타레일", "code": "OMEGA", "reward": "성옥 60 · 연료 1", "s": "official", "ends": "", "note": "2025-11-07 공식 배포(3.7 패치 기념) · 장기 유지 코드 · 우편에 짧은 메시지가 함께 옴 · 만료일 미표기 · 모든 서버 · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·GachaHaven(12-31)·kaption(12-31) 활성", "src": "https://hsr.hoyoverse.com/gift?code=OMEGA"},
    {"g": "starrail", "label": "스타레일", "code": "CREATIONNYMPH", "reward": "성옥 60 · 연료 1 · 영웅적 변수 1", "s": "official", "ends": "", "note": "2025-07-02 발견 · 공식 게임 내 이스터에그(오크헤마 금빛 번데기 ROT13) 유래 장기 코드 · 퀘스트 아이템 1개가 더 붙음 · 만료일 미표기 · 모든 서버 · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·GachaHaven(12-31)·kaption(12-31) 활성", "src": "https://hsr.hoyoverse.com/gift?code=CREATIONNYMPH"},
    {"g": "starrail", "label": "스타레일", "code": "FAREWELL", "reward": "성옥 60 · 연료 1", "s": "official", "ends": "", "note": "2025-04-10 발견 · 공식 게임 내 이스터에그(스틱시아 용뼈 도시) 유래 장기 코드 · 만료일 미표기 · 모든 서버 · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·GachaHaven(12-31)·kaption(12-31) 활성", "src": "https://hsr.hoyoverse.com/gift?code=FAREWELL"},
    {"g": "starrail", "label": "스타레일", "code": "IFYOUAREREADINGTHIS", "reward": "성옥 60 · 연료 1", "s": "official", "ends": "", "note": "2025-01-16 발견 · 공식 게임 내 모스 부호 이스터에그 유래 장기 코드 · 만료일 미표기 · 모든 서버 · 12-23 확인(추적기·위키 활성) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·GachaHaven(12-31)·kaption(12-31) 활성", "src": "https://hsr.hoyoverse.com/gift?code=IFYOUAREREADINGTHIS"},
    {"g": "starrail", "label": "스타레일", "code": "5S6ZHRWTDNJB", "reward": "성옥 60", "s": "reported", "ends": "", "verify": true, "note": "사이트마다 사용 가능·만료 판정이 갈림 · 9월부터 목록에 남아 있음 · 12-18 확인 추적기 2곳은 활성, 다른 목록은 만료 · 12-21 확인(판정 갈림 유지) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·dogdrip(1-01)·Gamizm(12-31) 활성 / GachaHaven 미등재 → 판정 갈림 유지", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "4TKSX77Y58QK", "reward": "성옥 30 · 여행 가이드 3 · 응축한 에테르 5 · 유실된 황금 파편 4 · 신용 포인트 20,000", "s": "reported", "ends": "", "verify": true, "note": "판정 갈림 · 재료 비중이 큰 코드 · 12-18 확인 추적기 2곳은 활성, 다른 목록은 만료·누락 · 12-21 확인(판정 갈림 유지) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·GachaHaven(12-31)·tooltip.gg 활성 → 판정 갈림 유지", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "CTK5DRQVT48F", "reward": "보상 표기 없음", "s": "reported", "ends": "", "verify": true, "note": "판정 갈림 · 출처에 보상이 적히지 않음 · 12-20 확인 목록 1곳에만 활성 표기 · 12-21 확인(판정 갈림 유지) · 12-31 확인(UTC): GachaFeed(12-31)·gacha.gg(12-30)·dogdrip(1-01) 활성 → 판정 갈림 유지", "src": "https://gachafeed.moe/ko/hsr/codes/"},
  ];

  /* 만료 확정 기록(참고용). 상태 판정은 classifyCodeStatus 가 s:"dead"·기한 경과로 계산합니다. */
  var EXPIRED = [
    {"g": "genshin", "label": "원신", "code": "AZHGG7H2ZQZS", "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 광물 5 · 회복 음식 2종", "s": "dead", "ends": "", "note": "11-25 확인 · 12-16 추적기 목록에서 제외돼 만료 분류와 활성 표기가 갈렸음 · 공식 만료 공지 없음 · 2026-12-22 사용자 실측 만료 확인(교환 시 만료됨) → 만료 확정", "src": "https://gachafeed.moe/ko/genshin/codes/"},
    {"g": "genshin", "label": "원신", "code": "PJ2KEBRAYSRM", "reward": "원석 60 · 모험가의 경험 5", "s": "dead", "expireDate": "2026-12-29", "ends": "2026-12-29", "note": "10-23 공식 게시(추적기 기록) · 만료 12-29로 적은 추적기 다수, 12-30 표기도 있어 하루 차이(시각 미공지) · 공식 만료 공지 없음 · 전 서버(중국 제외) · 12-23 확인(추적기·위키 활성) · 2026-12-30 00:00 KST 만료 처리", "src": "https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM"},
    {"g": "genshin", "label": "원신", "code": "2BJ64QRZ7RT8", "reward": "원석 60 · 모험가의 경험 5", "s": "dead", "ends": "", "note": "7월 발견 · 위키 목록에는 활성으로 남아 있었으나 공식 게시 미확인 · 2026-12-22 사용자 실측 만료 확인(교환 시 만료됨) → 만료 확정", "src": "https://genshin-impact.fandom.com/wiki/Promotional_Code"},
    {"g": "silver", "label": "실버 팰리스", "code": "SILVERPALACE1214", "reward": "리액터 결정 1,600 · 온스 30,000 · 〈만물 연구〉 입문편 40 · 음모의 종이 책갈피 40 · 본능의 비밀 상자 10 · 표준 중합 원액 4 · 런칭 장비 3종", "s": "dead", "expireAt": "2026-12-22T00:59", "ends": "2026-12-22T00:59", "note": "엘리멘타 정식 출시 프리뷰(12-05) 발표 · 12-14 출시 후부터 · 캐릭터당 1회 · 원문 표기 12-21 23:59(UTC+8) · 12-21 확인(추적기 목록 대조) · 2026-12-22 자동 강등(만료일 경과)", "src": "https://silverpalace.elementagames.com/ko-kr/news"},
    {"g": "genshin", "label": "원신", "code": "AZHG3SKV31LU", "reward": "모라·요리 계열(보상 표기 갈림)", "s": "dead", "expireDate": "2026-12-16", "ends": "2026-12-16", "note": "12-15~12-16에만 목록에서 확인되고 이후 사라짐 · 064-F에서 만료 기록으로 이동", "src": "https://dogdrip.com/coupon/genshin"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "10M1NTRNR", "reward": "퀵 쿠폰 100장", "s": "dead", "expireDate": "2026-12-31", "ends": "2026-12-31", "note": "Serebii(THE POKÉMON COMPANY 공용 시리얼 코드·인도 Blinkit 제휴·2026-09-09~12-31)·PokéBase·GameRant·GamesRadar+·Nintendo Life·Game8·ChampDex 등 확인(일부 표기 12-30) · 100 퀵 쿠폰·전 지역 공용·계정당 1회·보상은 메일 박스로 · Blinkit(인도) 제휴 배포 포장에 인쇄된 코드로 알려짐 · 공식 홈페이지·공지 원문 확인 불가(공식 사이트 소식 목록에 없음) · 12-24 확인(2026-12-24 기준·공식 웹 출처 미확인 → 제보로 분류) · 2027-01-01 00:00 KST 만료 처리", "src": "https://www.serebii.net/pokemonchampions/serialcode.shtml"},
    {"g": "starrail", "label": "스타레일", "code": "2026HYFXOXO", "reward": "성옥 60", "s": "dead", "expireAt": "2026-12-18T00:59", "ends": "2026-12-18T00:59", "note": "12-11 공개 · 공식 표기 \"Valid until December 17, 2026, at 23:59 (UTC+8)\" → 한국 시간 12-18 00:59 · 일부 계정 오류 제보가 있었음 · 2026-12-20 재확인 기준 만료 확정", "src": "https://www.hoyolab.com/article/47760658"},
    {"g": "starrail", "label": "스타레일", "code": "REDVELVETFR1", "reward": "성옥 60", "s": "dead", "expireAt": "2026-12-18T00:59", "ends": "2026-12-18T00:59", "note": "12-11 공개 · 공식 표기 12-17 23:59(UTC+8) → 한국 시간 12-18 00:59 · 2026HYFXOXO와 같은 묶음 · 2026-12-20 재확인 기준 만료 확정", "src": "https://www.hoyolab.com/article/47760658"},
    {"g": "genshin", "label": "원신", "code": "POYMANSXF877", "reward": "원석 20 · 구현의 수정 160", "s": "dead", "expireAt": "2026-12-16T01:00", "ends": "2026-12-16T01:00", "note": "추적기 DIGWOW 표기 한국 시간 12-16 01:00 마감 · 12-16 01:00에 종료 · 10:00 확인 기준 만료 목록 · 다른 추적기는 기한 미정이었음", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "THEHEADMAID", "reward": "원석 100 · 모라 50,000", "s": "dead", "expireDate": "2026-12-07", "ends": "2026-12-07", "note": "7.3 특별 방송 · 12-07 13:00 만료", "src": "https://game8.co/games/Genshin-Impact/archives/642585"},
    {"g": "genshin", "label": "원신", "code": "CRYOARCHONAFS", "reward": "원석 100 · 영웅의 경험 5", "s": "dead", "expireDate": "2026-12-07", "ends": "2026-12-07", "note": "7.3 특별 방송 · 12-07 13:00 만료", "src": "https://game8.co/games/Genshin-Impact/archives/642585"},
    {"g": "genshin", "label": "원신", "code": "THEWORLDSHELOVES", "reward": "원석 100 · 정제용 마법 광물 10", "s": "dead", "expireDate": "2026-12-07", "ends": "2026-12-07", "note": "7.3 특별 방송 · 12-07 13:00 만료", "src": "https://game8.co/games/Genshin-Impact/archives/642585"},
    {"g": "genshin", "label": "원신", "code": "ARCHONSANSWERS", "reward": "원석 40 · 영웅의 경험 3 · 모라 30,000", "s": "dead", "expireDate": "2026-11-29", "ends": "2026-11-29", "note": "웹 이벤트 코드 · 이벤트 종료와 함께 마감", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "KEEPUPWITHMITYA", "reward": "미탸 재료 묶음", "s": "dead", "expireDate": "2026-11-16", "ends": "2026-11-16", "note": "공지된 유효 기간(11-16 00:00 UTC+8) 경과", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "PHOTOTIME", "reward": "원석 100 · 모라 50,000", "s": "dead", "expireDate": "2026-10-26", "ends": "2026-10-26", "note": "7.2 특별 방송 코드", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "EXPERTMITYA", "reward": "원석 100 · 영웅의 경험 5", "s": "dead", "expireDate": "2026-10-26", "ends": "2026-10-26", "note": "7.2 특별 방송 코드", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "HOUROFRUIN", "reward": "원석 100 · 정제용 마법 광물 10", "s": "dead", "expireDate": "2026-10-26", "ends": "2026-10-26", "note": "7.2 특별 방송 코드", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "MIJIQ23V2437", "reward": "모라 10,000 · 모험가의 경험 10 외", "s": "dead", "ends": "", "note": "코드 목록에서 사라짐 · 7.2 배포", "src": "https://www.digwow.net/"},
    {"g": "wuwa", "label": "명조", "code": "NEWFEDERATION", "reward": "별의 소리 100 · 특급 공명 촉진제 3 · 고급 소생 스프레이 2", "s": "dead", "expireDate": "2026-12-14", "ends": "2026-12-14", "note": "4.0 프리뷰 방송(12-11) · 12-14 01:00(KST) 만료 · 원문 12-13 08:00 PT", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "CHAPTEROFTHEYEAR", "reward": "별의 소리 100 · 특급 습유물 밀봉 상자 III 2 · 클램 코인 40,000", "s": "dead", "expireDate": "2026-12-14", "ends": "2026-12-14", "note": "4.0 프리뷰 방송 · 12-14 01:00(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "MECHREADY", "reward": "별의 소리 100 · 특급 튜너 20 · 고급 밀봉 통 5", "s": "dead", "expireDate": "2026-12-14", "ends": "2026-12-14", "note": "4.0 프리뷰 방송 · 12-14 01:00(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "TRAINOFSOULS", "reward": "별의 소리 100", "s": "dead", "expireDate": "2026-11-09", "ends": "2026-11-09", "note": "3.8 특별 방송 · 11-09 00:59(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "BLOOMINGFLOWERS", "reward": "별의 소리 100 외", "s": "dead", "expireDate": "2026-11-09", "ends": "2026-11-09", "note": "3.8 특별 방송 · 11-09 00:59(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "wuwa", "label": "명조", "code": "SCHOOLLIFE", "reward": "별의 소리 100 외", "s": "dead", "expireDate": "2026-11-09", "ends": "2026-11-09", "note": "3.8 특별 방송 · 11-09 00:59(KST) 만료", "src": "https://wuwawiki.com/ko/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "HT4DV8SBYFTB", "reward": "성옥 100 · 신용 포인트 50,000", "s": "dead", "expireDate": "2026-12-14", "ends": "2026-12-14", "note": "4.8 특별 방송 · 12-14 01:00(KST) 만료", "src": "https://www.polygon.com/honkai-star-rail-version-4-8-livestream-codes-redeem/"},
    {"g": "starrail", "label": "스타레일", "code": "7SLDDQTSZESF", "reward": "성옥 100 · 여행 가이드 5", "s": "dead", "expireDate": "2026-12-14", "ends": "2026-12-14", "note": "4.8 특별 방송 · 12-14 01:00(KST) 만료", "src": "https://www.polygon.com/honkai-star-rail-version-4-8-livestream-codes-redeem/"},
    {"g": "starrail", "label": "스타레일", "code": "4A5DU8BBHXT3", "reward": "성옥 100 · 정제한 에테르 4", "s": "dead", "expireDate": "2026-12-14", "ends": "2026-12-14", "note": "4.8 특별 방송 · 12-14 01:00(KST) 만료", "src": "https://www.polygon.com/honkai-star-rail-version-4-8-livestream-codes-redeem/"},
    {"g": "starrail", "label": "스타레일", "code": "NEVERGONNAGIVE", "reward": "성옥 100 · 신용 포인트 50,000", "s": "dead", "expireDate": "2026-11-01", "ends": "2026-11-01", "note": "4.7 특별 방송 · 11-01 00:59(KST) 만료", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "NEVERGONNAMAKE", "reward": "성옥 100 · 여행 가이드 5", "s": "dead", "expireDate": "2026-11-01", "ends": "2026-11-01", "note": "4.7 특별 방송 · 11-01 00:59(KST) 만료", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "AHABLESSYOU", "reward": "성옥 100 · 정제한 에테르 4", "s": "dead", "expireDate": "2026-11-01", "ends": "2026-11-01", "note": "4.7 특별 방송 · 11-01 00:59(KST) 만료", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "starrail", "label": "스타레일", "code": "NS4DU8AAGXBP", "reward": "성옥 50 · 신용 포인트 10,000", "s": "dead", "ends": "", "note": "12월 초 코드 목록에서 사라짐", "src": "https://gachafeed.moe/ko/hsr/codes/"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "LA1CTRA1N1NG27", "reward": "트레이닝 티켓 2장", "s": "dead", "expireDate": "2026-11-22", "ends": "2026-11-22", "note": "라틴아메리카 인터내셔널 기념 · 11-22 마감(매체별 12-11 표기 있음)", "src": "https://pokebase.app/pokemon-champions/mystery-codes"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "CHAMP10N", "reward": "괴력몬", "s": "dead", "expireDate": "2026-08-31", "ends": "2026-08-31", "note": "출시 기념 배포", "src": "https://game8.jp/pokemon-champions/778139"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "HAJ1MAR1G1FT", "reward": "퀵 쿠폰 100장", "s": "dead", "expireDate": "2026-08-31", "ends": "2026-08-31", "note": "8월 배포", "src": "https://game8.jp/pokemon-champions/778139"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "W0R1DCHAMP10NS26", "reward": "5,000 VP", "s": "dead", "expireDate": "2026-08-31", "ends": "2026-08-31", "note": "WCS 기념 배포", "src": "https://game8.jp/pokemon-champions/778139"},
    {"g": "pokemon", "label": "포켓몬 챔피언스", "code": "ENJ0YW0RLDS26", "reward": "WCS2026 기념 의상", "s": "dead", "expireDate": "2026-09-04", "ends": "2026-09-04", "note": "WCS2026 기념 · 09-04 08:59 마감", "src": "https://game8.jp/pokemon-champions/778139"},
    {"g": "genshin", "label": "원신", "code": "GENSHINGIFT", "reward": "원석 50 · 영웅의 경험 3", "s": "dead", "ends": "", "note": "상시 코드로 알려졌으나 2026-05-20 사용 한도 도달로 만료(위키 기록 · 2021년에도 한도 후 복구 사례 있음) · 12-23 확인(위키 만료 분류·GachaFeed 활성 목록 제외)", "src": "https://genshin.hoyoverse.com/ko/gift"},
    {"g": "starrail", "label": "스타레일", "code": "7B4VU9SSYEVT", "reward": "성옥 50 · 신용 포인트 10,000", "s": "dead", "ends": "", "note": "12-02 공식 게시 · 12-22 만료 분류(Game8·GachaFeed 등 추적기 다수, 4.8 개막 전 목록에서 제외) · 일부 목록은 12-23에도 활성 표기 · 12-23 확인", "src": "https://hsr.hoyoverse.com/gift?code=7B4VU9SSYEVT"},
    {"g": "starrail", "label": "스타레일", "code": "AEONAHA", "reward": "여행 가이드 3 · 에이언즈 풍선 2", "s": "dead", "ends": "", "note": "11-11 공식 게시(아하의 선물) · 원문 이벤트 11-17 종료 · 12-22 만료 분류(Game8·GachaFeed 등 추적기 다수) · 일부 목록은 활성 표기 · 12-23 확인", "src": "https://hsr.hoyoverse.com/gift?code=AEONAHA"},
    {"g": "genshin", "label": "원신", "code": "QYJWFB784MFL", "reward": "원석 60 · 모험가의 경험 5", "s": "dead", "ends": "", "note": "11-08~14 추적기·커뮤니티 등재 · 공식 계정 게시 확인 안 됨(위키는 X 게시를 인용) · 만료일 미표기 · 12-23 확인(추적기 활성) · 12-31 확인(UTC): GachaFeed(12-31)·Kaption(12-31, 12-29 18:00 UTC 만료)·gacha.gg(12-30)·Fandom History(12-29 만료)·gamertagmythras(12-30 만료 이동)·ennead inactive·dogdrip 만료 목록·hoyo-codes 비활성 → 만료 확정(2027-01-01 재점검 반영)", "src": "https://raoncommu.com/board/genshin-impact/985"},
    {"g": "genshin", "label": "원신", "code": "QYJW92K1DS3X", "reward": "원석 60 · 모험가의 경험 5", "s": "dead", "ends": "", "note": "QYJW 묶음 제보 코드 · 한 곳에서만 확인 · 12-31 확인(UTC): ennead inactive·dogdrip 만료 목록·Fyba(12-25 만료)·KodeGG(12-30 만료)·hoyo-codes 비활성 → 만료 확정(2027-01-01 재점검 반영)", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "QYJW21ZVV5Z8", "reward": "원석 60 · 모험가의 경험 5", "s": "dead", "ends": "", "note": "QYJW 묶음 제보 코드 · 만료일 미표기 · 12-31 확인(UTC): ennead inactive·dogdrip 만료 목록·Fyba(12-25 만료)·KodeGG(12-30 만료)·hoyo-codes 비활성 → 만료 확정(2027-01-01 재점검 반영)", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "QYJWQVRI39BE", "reward": "원석 60 · 모험가의 경험 5", "s": "dead", "ends": "", "note": "QYJW 묶음 제보 코드 · 만료일 미표기 · 12-31 확인(UTC): ennead inactive·dogdrip 만료 목록·Fyba(12-25 만료)·KodeGG(12-30 만료)·hoyo-codes 비활성 → 만료 확정(2027-01-01 재점검 반영)", "src": "https://www.digwow.net/"},
    {"g": "genshin", "label": "원신", "code": "KHTQ9H12ZRJO", "reward": "원석 60 · 모험가의 경험 5", "s": "dead", "ends": "", "note": "제보만 · 원석 60 계열 · 12-31 확인(UTC): ennead inactive·dogdrip 만료 목록·Fyba(12-25 만료)·KodeGG(12-30 만료)·hoyo-codes 비활성 → 만료 확정(2027-01-01 재점검 반영)", "src": "https://www.digwow.net/"},
  ];

  /* 화면 목록 분리 — 같은 '지금' 하나로 활성 목록과 만료 목록을 나눕니다(이슈 #21).
     ACTIVE 는 확인된 사실 기록이고, 그중 기한이 지난 코드는 화면에서 활성 목록으로 그리지 않고
     만료 목록으로 옮겨 딱 한 번만 그립니다. 판정은 classifyCodeStatus 하나만 씁니다.
       - 기한 경과(s:"dead" 또는 만료 시각·날짜 경과) → 만료 목록
       - 확인 중(verify) · 기한 미정(만료일 없음) → 활성 목록 유지 (임의로 만료 처리하지 않음)
     같은 게임·코드가 양쪽 배열에 있어도 한 번만 남깁니다(만료 기록 우선). */
  function splitCodes(nowDate, reportedMap) {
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
      /* 079: 사용자가 ‘만료됨’으로 제보한 코드도 만료 목록으로 보냅니다. */
      if (reportedMap && reportedMap[c.g + ":" + c.code]) keep(expired, c);
      else if (classifyCodeStatus(c, now) === "expired") keep(expired, c);
      else keep(active, c);
    }
    return { now: now, active: active, expired: expired };
  }

  /* 화면이 필요로 하는 한쪽 목록만 — splitCodes 와 같은 판정·같은 시각 기준입니다. */
  function activeCodes(nowDate, reportedMap) { return splitCodes(nowDate, reportedMap).active; }
  function expiredCodes(nowDate, reportedMap) { return splitCodes(nowDate, reportedMap).expired; }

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
  function getEligibleCodes(usedMap, nowDate, reportedMap) {
    var used = usedMap || {};
    var now = nowDate || new Date();
    var out = [];
    for (var i = 0; i < ACTIVE.length; i++) {
      var c = ACTIVE[i];
      if (used[c.g + ":" + c.code]) continue;
      if (reportedMap && reportedMap[c.g + ":" + c.code]) continue;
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
  function getCodesByStatus(usedMap, nowDate, reportedMap) {
    var used = usedMap || {};
    var now = nowDate || new Date();
    var out = {};
    for (var i = 0; i < STATE_ORDER.length; i++) out[STATE_ORDER[i]] = [];
    for (var j = 0; j < ACTIVE.length; j++) {
      var c = ACTIVE[j];
      if (used[c.g + ":" + c.code]) continue;
      var st = classifyCodeStatus(c, now);
      if (reportedMap && reportedMap[c.g + ":" + c.code] && st !== "expired") st = "expired";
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
  /* 079: 브라우저 로컬 ‘만료됨’ 제보 저장 — 사용 완료(nexa:codes:used)와 분리된 키. */
  function loadReportedExpired() {
    try {
      if (typeof window !== "undefined" && window.localStorage) {
        return normalizeUsed(window.localStorage.getItem(REPORTED_KEY));
      }
    } catch (e) {}
    return {};
  }
  function saveReportedExpired(map) {
    var clean = {};
    if (map && typeof map === "object") {
      var keys = Object.keys(map);
      for (var i = 0; i < keys.length; i++) if (map[keys[i]]) clean[keys[i]] = true;
    }
    try {
      if (typeof window !== "undefined" && window.localStorage) {
        window.localStorage.setItem(REPORTED_KEY, JSON.stringify(clean));
        return true;
      }
    } catch (e) {}
    return false;
  }

  /* 사용 완료를 뺀 활성 코드 — 만료된 항목은 제외하되 choice 로 포함할 수 있습니다. */
  function unusedList(usedMap, nowDate, includeExpired, reportedMap) {
    var used = usedMap || {};
    var now = nowDate || new Date();
    var out = [];
    for (var i = 0; i < ACTIVE.length; i++) {
      var c = ACTIVE[i];
      if (used[c.g + ":" + c.code]) continue;
      if (reportedMap && reportedMap[c.g + ":" + c.code]) continue;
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
  function summarize(usedMap, nowDate, gameFilter, reportedMap) {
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
      /* 079: ‘만료됨’ 제보 코드는 활성 집계에서 빼고 만료로 셉니다(사용 기록은 expiredUsed 로 보존). */
      if (reportedMap && reportedMap[c.g + ":" + c.code] && st !== "expired") st = "expired";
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
      if (info.expired || st === "expired") { out.expiredActive += 1; continue; }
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

  var API = {
    verifiedDate: VERIFIED_DATE,
    verifiedAt: VERIFIED_AT,
    usedKey: USED_KEY,
    reportedKey: REPORTED_KEY,
    loadReportedExpired: loadReportedExpired,
    saveReportedExpired: saveReportedExpired,
    games: GAMES,
    redeemUrl: redeemUrl,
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
    inGameSet: inGameSet
  };

  root.NEXA_CODES = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof window !== "undefined" ? window : this);
