/* 166~167-B: TFT 빌드업·초밥 / 포켓몬 싱글 TOP10 / ARC 무기 핵심 지표.
   데이터는 A 단계 SSOT에서 추려 내장(166-A data/tft/meta.json buildup·carousel_priority,
   167-A singles-top10·weapons-loadouts-maps-v3). 표본 부족 레벨은 배지로 표기,
   충돌·미확인 ARC 지표는 숨김. 경쟁 브랜드 전면 표기 없음(출처는 작은 링크만). */
(function () {
  "use strict";
  var DATA = {"tft": [{"id": "ashe", "name": "전쟁기계 애쉬 리롤", "tier": "S", "levels": {"4": ["코부코", "타릭", "직스", "애쉬"], "5": ["타릭", "직스", "애니", "애쉬", "룰루"], "6": ["타릭", "직스", "애니", "애쉬", "룰루", "신드라"], "7": ["타릭", "직스", "애니", "애쉬", "룰루", "신드라", "자크"]}, "ok": {"4": true, "5": true, "6": true, "7": true}, "carousel": ["곡궁", "여신의 눈물", "쇠사슬 조끼", "연습용 장갑"], "carouselOk": true, "url": "https://op.gg/ko/tft/meta-trends/comps/juggernaut-ashe"}, {"id": "jhin", "name": "클래식 진", "tier": "S", "levels": {"4": ["카타리나", "나서스", "레나타 글라스크", "사미라"], "5": ["카타리나", "나서스", "레나타 글라스크", "사미라", "크산테"], "6": ["나서스", "레나타 글라스크", "사미라", "갈리오", "크산테", "쓰레쉬"], "7": ["루시안", "나서스", "레나타 글라스크", "사미라", "갈리오", "크산테", "쓰레쉬"]}, "ok": {"4": true, "5": true, "6": true, "7": true}, "carousel": ["B.F. 대검", "여신의 눈물", "쓸데없이 큰 지팡이", "쇠사슬 조끼"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/classical-jhin"}, {"id": "kayle", "name": "케일 패스트 8", "tier": "S", "levels": {"4": ["나르", "올라프", "타릭", "카서스"], "5": ["나르", "올라프", "카서스", "갈리오", "스웨인"], "6": ["나르", "올라프", "카서스", "바드", "갈리오", "스웨인"], "7": ["올라프", "바드", "갈리오", "스웨인", "케일", "멜", "요릭"]}, "ok": {"4": true, "5": false, "6": true, "7": true}, "carousel": ["쓸데없이 큰 지팡이", "거인의 허리띠", "곡궁", "쇠사슬 조끼"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/swiftstriker-kayle"}, {"id": "qiyana", "name": "True Damage 키아나 리롤", "tier": "S", "levels": {"4": ["케넨", "그라가스", "키아나", "이블린"], "5": ["케넨", "그라가스", "키아나", "에코", "이블린"], "6": ["케넨", "그라가스", "키아나", "에코", "이블린", "크산테"], "7": ["케넨", "그라가스", "키아나", "에코", "이블린", "크산테", "그레이브즈"]}, "ok": {"4": true, "5": true, "6": true, "7": true}, "carousel": ["B.F. 대검", "쇠사슬 조끼", "연습용 장갑", "여신의 눈물"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/renegade-qiyana"}, {"id": "morde", "name": "펜타킬 모데카이저 패스트 8", "tier": "A", "levels": {"4": ["나르", "올라프", "타릭", "카서스"], "5": ["나르", "올라프", "애니", "카서스", "비에고"], "6": ["나르", "올라프", "카밀", "카서스", "스웨인", "비에고"], "7": ["나르", "올라프", "카서스", "스웨인", "비에고", "케일", "모데카이저"]}, "ok": {"4": true, "5": false, "6": false, "7": false}, "carousel": ["연습용 장갑", "곡궁", "쓸데없이 큰 지팡이", "쇠사슬 조끼"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/pentakill-kayle"}, {"id": "draven", "name": "일류 비트 드레이븐 리롤", "tier": "S", "levels": {"4": ["나르", "올라프", "타릭", "드레이븐"], "5": ["올라프", "일라오이", "브라움", "드레이븐", "카이사"], "6": ["올라프", "일라오이", "브라움", "드레이븐", "카이사", "스웨인"], "7": ["올라프", "일라오이", "브라움", "드레이븐", "카이사", "스웨인", "베인"]}, "ok": {"4": true, "5": true, "6": true, "7": true}, "carousel": ["B.F. 대검", "곡궁", "연습용 장갑", "여신의 눈물"], "carouselOk": true, "url": "https://op.gg/ko/tft/meta-trends/comps/illbeats-draven-kaisa"}, {"id": "jax", "name": "잭스 슬로우 롤", "tier": "A", "levels": {"4": ["케넨", "릴리아", "잭스", "세라핀"], "5": ["케넨", "릴리아", "잭스", "나서스", "세라핀"], "6": ["케넨", "릴리아", "잭스", "나서스", "크산테", "세라핀"], "7": ["케넨", "릴리아", "잭스", "나서스", "크산테", "레오나", "세라핀"]}, "ok": {"4": true, "5": true, "6": true, "7": true}, "carousel": ["여신의 눈물", "B.F. 대검", "곡궁", "쇠사슬 조끼"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/bodyguard-jax"}, {"id": "viego", "name": "학살자 비에고 리롤", "tier": "A", "levels": {"4": ["카타리나", "케인", "카밀", "비에고"], "5": ["카타리나", "케인", "카밀", "아무무", "비에고"], "6": ["카타리나", "케인", "카밀", "아무무", "브라이어", "비에고"], "7": ["케인", "카밀", "아무무", "브라이어", "비에고", "야스오", "요네"]}, "ok": {"4": true, "5": true, "6": true, "7": true}, "carousel": ["B.F. 대검", "거인의 허리띠", "쇠사슬 조끼", "연습용 장갑"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/slayer-viego"}, {"id": "malzahar", "name": "신동 말자하", "tier": "A", "levels": {"4": ["니코", "럭스", "아무무", "말자하"], "5": ["니코", "럭스", "아무무", "에코", "말자하"], "6": ["니코", "럭스", "아무무", "브라움", "에코", "말자하"], "7": ["니코", "럭스", "아무무", "브라움", "에코", "말자하", "알룬"]}, "ok": {"4": false, "5": true, "6": true, "7": true}, "carousel": ["쓸데없이 큰 지팡이", "여신의 눈물", "거인의 허리띠", "B.F. 대검"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/prodigy-malzahar"}, {"id": "ahri", "name": "아리 패스트 8", "tier": "A", "levels": {"4": ["나르", "올라프", "타릭", "카서스"], "5": ["엘리스", "니코", "애니", "럭스", "브라움"], "6": ["릴리아", "니코", "그라가스", "에코", "크산테", "말자하"], "7": ["크산테", "말자하", "아리", "알룬", "가렌", "레오나", "요네"]}, "ok": {"4": false, "5": false, "6": false, "7": false}, "carousel": ["쓸데없이 큰 지팡이", "연습용 장갑", "B.F. 대검", "여신의 눈물"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/choreographer-ahri"}, {"id": "vayne", "name": "베인 패스트 8", "tier": "A", "levels": {"4": ["나르", "올라프", "타릭", "카서스"], "5": ["나르", "올라프", "타릭", "카서스", "사미라"], "6": ["나르", "올라프", "타릭", "애니", "카서스", "사미라"], "7": ["나르", "올라프", "타릭", "그레이브즈", "베인", "요릭", "자크"]}, "ok": {"4": true, "5": true, "6": false, "7": false}, "carousel": ["곡궁", "쇠사슬 조끼", "거인의 허리띠", "연습용 장갑"], "carouselOk": false, "url": "https://op.gg/ko/tft/meta-trends/comps/juggernaut-vayne"}], "pokemon": [{"rank": 1, "ko": "누리레느", "types": ["물", "페어리"], "bst": 530, "speed": 60, "ability": ["급류", 95.1], "move": ["문포스", 99.1], "item": ["돌격조끼", 62.1]}, {"rank": 2, "ko": "한카리아스", "types": ["드래곤", "땅"], "bst": 600, "speed": 102, "ability": ["까칠한피부", 99.2], "move": ["지진", 73.3], "item": ["한카리아스나이트Z", 32.7]}, {"rank": 3, "ko": "갑주무사", "types": ["벌레", "물"], "bst": 530, "speed": 40, "ability": ["위기회피", 100.0], "move": ["기습", 69.1], "item": ["갑주무사나이트", 98.7]}, {"rank": 4, "ko": "히드런", "types": ["불꽃", "강철"], "bst": 600, "speed": 77, "ability": ["타오르는불꽃", 89.1], "move": ["대지의힘", 88.2], "item": ["풍선", 62.4]}, {"rank": 5, "ko": "보만다", "types": ["드래곤", "비행"], "bst": 600, "speed": 100, "ability": ["위협", 99.3], "move": ["지진", 80.9], "item": ["보만다나이트", 96.9]}, {"rank": 6, "ko": "라티오스", "types": ["드래곤", "에스퍼"], "bst": 600, "speed": 110, "ability": ["부유", 100.0], "move": ["러스터퍼지", 95.7], "item": ["구애안경", 58.0]}, {"rank": 7, "ko": "마스카나", "types": ["풀", "악"], "bst": 530, "speed": 123, "ability": ["변환자재", 93.6], "move": ["트리플악셀", 90.2], "item": ["구애스카프", 33.7]}, {"rank": 8, "ko": "고릴타", "types": ["풀"], "bst": 530, "speed": 85, "ability": ["그래스메이커", 99.8], "move": ["그래스슬라이더", 98.3], "item": ["구애머리띠", 45.6]}, {"rank": 9, "ko": "망나뇽", "types": ["드래곤", "비행"], "bst": 600, "speed": 80, "ability": ["멀티스케일", 99.2], "move": ["신속", 75.1], "item": ["약점보험", 45.2]}, {"rank": 10, "ko": "하마돈", "types": ["땅"], "bst": 525, "speed": 47, "ability": ["모래날림", 99.8], "move": ["지진", 97.4], "item": ["자뭉열매", 57.2]}], "arc": [{"name": "Kettle", "cls": "돌격소총", "pvp": "B", "pve": "C", "dmg": 8.5, "rpm": 450.0, "mag": 20, "range": "42.8m", "dps": 63.8}, {"name": "Rattler", "cls": "돌격소총", "pvp": "C", "pve": "B", "dmg": 9.0, "rpm": 500.0, "mag": 12, "range": "56.2m", "dps": 75.0}, {"name": "Arpeggio", "cls": "돌격소총", "pvp": "C", "pve": "B", "dmg": 9.5, "rpm": null, "mag": 24, "range": "55.9m", "dps": null}, {"name": "Tempest", "cls": "돌격소총", "pvp": "S", "pve": "B", "dmg": 10.0, "rpm": 550.0, "mag": 25, "range": "55.9m", "dps": 91.7}, {"name": "Bettina", "cls": "돌격소총", "pvp": "A", "pve": "S", "dmg": 16.0, "rpm": 273.0, "mag": 22, "range": null, "dps": 72.8}, {"name": "Ferro", "cls": "전투소총", "pvp": "A", "pve": "A", "dmg": 40.0, "rpm": null, "mag": 1, "range": "53.1m", "dps": null}, {"name": "Stiletto", "cls": "전투소총", "pvp": "B", "pve": "C", "dmg": 19.0, "rpm": 175.0, "mag": 10, "range": "51.8m", "dps": 55.4}, {"name": "Renegade", "cls": "전투소총", "pvp": "S", "pve": "A", "dmg": 35.0, "rpm": 45.0, "mag": 8, "range": "68.8m", "dps": 26.2}, {"name": "Aphelion", "cls": "전투소총", "pvp": "B", "pve": "A", "dmg": 25.0, "rpm": null, "mag": 10, "range": "76m", "dps": null}, {"name": "Stitcher", "cls": "SMG", "pvp": "A", "pve": "C", "dmg": 6.5, "rpm": 680.0, "mag": 20, "range": "42.1m", "dps": 73.7}, {"name": "Canto", "cls": "SMG", "pvp": "A", "pve": "C", "dmg": 6.5, "rpm": 850.0, "mag": 18, "range": "51m", "dps": 92.1}, {"name": "Bobcat", "cls": "SMG", "pvp": "S", "pve": "C", "dmg": 6.0, "rpm": 1000.0, "mag": 20, "range": "44m", "dps": 100.0}, {"name": "Il Toro", "cls": "산탄총", "pvp": "A", "pve": "C", "dmg": 63.0, "rpm": 38.0, "mag": 5, "range": "20m", "dps": 39.9}, {"name": "Vulcano", "cls": "산탄총", "pvp": "S", "pve": "C", "dmg": 49.5, "rpm": 120.0, "mag": 6, "range": "26m", "dps": 99.0}, {"name": "Dolabra", "cls": "산탄총", "pvp": "S", "pve": "A", "dmg": 50.0, "rpm": 55.0, "mag": 8, "range": "20/100m", "dps": 45.8}, {"name": "Hairpin", "cls": "권총", "pvp": "C", "pve": "C", "dmg": 20.0, "rpm": null, "mag": 8, "range": "38.6m", "dps": null}, {"name": "Burletta", "cls": "권총", "pvp": "B", "pve": "C", "dmg": 10.0, "rpm": 500.0, "mag": 12, "range": "41.7m", "dps": 83.3}, {"name": "Venator", "cls": "권총", "pvp": "A", "pve": "B", "dmg": 16.0, "rpm": null, "mag": 10, "range": "48.4m", "dps": null}, {"name": "Bantam", "cls": "핸드캐논", "pvp": "B", "pve": "B", "dmg": 24.0, "rpm": 200.0, "mag": 8, "range": "32.4m", "dps": 80.0}, {"name": "Anvil", "cls": "핸드캐논", "pvp": "S", "pve": "S", "dmg": 40.0, "rpm": 40.0, "mag": 6, "range": "50.2m", "dps": 26.7}, {"name": "Torrente", "cls": "LMG", "pvp": "B", "pve": "A", "dmg": 8.0, "rpm": null, "mag": 60, "range": "49.9m", "dps": null}, {"name": "Osprey", "cls": "저격소총", "pvp": "A", "pve": "B", "dmg": 45.0, "rpm": 32.0, "mag": 8, "range": "80.3m", "dps": 24.0}, {"name": "Jupiter", "cls": "저격소총", "pvp": "B", "pve": "S", "dmg": 60.0, "rpm": null, "mag": 5, "range": "71.7m", "dps": null}, {"name": "Rascal", "cls": "특수", "pvp": "✗", "pve": "A", "dmg": 75.0, "rpm": 13.7, "mag": 1, "range": "28.3m", "dps": 17.1}, {"name": "Hullcracker", "cls": "특수", "pvp": "✗", "pve": "S", "dmg": 100.0, "rpm": 20.3, "mag": 5, "range": "38.9m", "dps": 33.8}, {"name": "Equalizer", "cls": "특수", "pvp": "C", "pve": "S", "dmg": 8.0, "rpm": null, "mag": 50, "range": null, "dps": null}]};
  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  var TFT_DD = "https://ddragon.leagueoflegends.com/cdn/16.24.1/img/";
  var TFT_ONLY = { "Smeech": "DA_Smeech19", "Alune": "DA_Alune19", "Kobuko": "DA_Kobuko19" };
  var TFT_CHAMPS = {"가렌":["Garen",4],"갈리오":["Galio",3],"그라가스":["Gragas",0],"그레이브즈":["Graves",4],"나르":["Gnar",1],"나서스":["Nasus",2],"니코":["Neeko",1],"드레이븐":["Draven",3],"럭스":["Lux",2],"레나타 글라스크":["Renata",0],"레오나":["Leona",4],"루시안":["Lucian",2],"룰루":["Lulu",2],"릴리아":["Lillia",1],"말자하":["Malzahar",3],"멜":["Mel",4],"모데카이저":["Mordekaiser",5],"바드":["Bard",3],"베인":["Vayne",4],"브라움":["Braum",3],"브라이어":["Briar",3],"비에고":["Viego",3],"사미라":["Samira",2],"세라핀":["Seraphine",2],"스웨인":["Swain",3],"신드라":["Syndra",3],"쓰레쉬":["Thresh",4],"아리":["Ahri",4],"아무무":["Amumu",3],"알룬":["Alune",4],"애니":["Annie",2],"애쉬":["Ashe",2],"야스오":["Yasuo",4],"에코":["Ekko",3],"엘리스":["Elise",0],"올라프":["Olaf",1],"요네":["Yone",4],"요릭":["Yorick",4],"이블린":["Evelynn",0],"일라오이":["Illaoi",2],"자크":["Zac",4],"잭스":["Jax",2],"직스":["Ziggs",1],"카밀":["Camille",2],"카서스":["Karthus",2],"카이사":["Kaisa",3],"카타리나":["Katarina",0],"케넨":["Kennen",1],"케인":["Kayn",1],"케일":["Kayle",4],"코부코":["Kobuko",0],"크산테":["KSante",3],"키아나":["Qiyana",2],"타릭":["Taric",1]};
  var TFT_COMPS = {"B.F. 대검":"DA_Component_BFSword","곡궁":"DA_Component_RecurveBow","쓸데없이 큰 지팡이":"DA_Component_NeedlesslyLargeRod","여신의 눈물":"DA_Component_TearOfTheGoddess","쇠사슬 조끼":"DA_Component_ChainVest","음전자 망토":"DA_Component_NegatronCloak","거인의 허리띠":"DA_Component_GiantsBelt","연습용 장갑":"DA_Component_SparringGloves"};
  var POKE_KEYS = {"누리레느":"primarina","한카리아스":"garchomp","갑주무사":"golisopod","히드런":"heatran","보만다":"salamence","라티오스":"latios","마스카나":"meowscarada","고릴타":"rillaboom","망나뇽":"dragonite","하마돈":"hippowdon"};
  var POKE_TYPE_COLOR = {"물":"#2f7ee0","페어리":"#d966a3","드래곤":"#5c59d6","땅":"#c28b3c","벌레":"#7c9c26","불꽃":"#de5c33","강철":"#6d8299","비행":"#5c95d6","에스퍼":"#d94f7a","풀":"#3b9e56","악":"#54485c"};
  var ARC_KO = {"Kettle":"케틀","Rattler":"래틀러","Arpeggio":"아르페지오","Tempest":"템페스트","Bettina":"베티나","Ferro":"페로","Stiletto":"스틸레토","Renegade":"레니게이드","Aphelion":"아펠리온","Stitcher":"스티처","Canto":"칸토","Bobcat":"밥캣","Il Toro":"일 토로","Vulcano":"불카노","Dolabra":"돌라브라","Hairpin":"헤어핀","Burletta":"부를레타","Venator":"베나토르","Bantam":"밴텀","Anvil":"앤빌","Torrente":"토렌테","Osprey":"오스프레이","Jupiter":"주피터","Rascal":"라스칼","Hullcracker":"헐크래커","Equalizer":"이퀄라이저"};
  function tftChampUrl(name) {
    var info = TFT_CHAMPS[name];
    if (!info || !info[0]) return "";
    return TFT_ONLY[info[0]] ? (TFT_DD + "tft-champion/" + TFT_ONLY[info[0]] + ".png") : (TFT_DD + "champion/" + info[0] + ".png");
  }
  function tftUnitTile(name) {
    var info = TFT_CHAMPS[name] || [null, 0];
    var costCls = info[1] ? " cost-" + info[1] : "";
    var src = tftChampUrl(name);
    var init = esc(String(name).charAt(0));
    var media = src
      ? '<img src="' + esc(src) + '" alt="' + esc(name) + '" width="34" height="34" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">'
      : "";
    return '<span class="nx166-unit' + costCls + '" title="' + esc(name) + '">'
      + '<span class="nx166-uico" data-l="' + init + '">' + media + '</span>'
      + '<span class="nx166-uname">' + esc(name) + '</span></span>';
  }
  function tftCompTile(name, rank) {
    var id = TFT_COMPS[name];
    var src = id ? (TFT_DD + "tft-item/" + id + ".png") : "";
    var media = src
      ? '<img src="' + esc(src) + '" alt="' + esc(name) + '" width="26" height="26" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">'
      : "";
    return '<span class="nx166-citem"><b class="nx166-crank">' + rank + '</b>'
      + '<span class="nx166-cico">' + media + '</span>'
      + '<span>' + esc(name) + '</span></span>';
  }
  function tierCls(t) {
    if (t === "S") return "is-s";
    if (t === "A") return "is-a";
    if (t === "B") return "is-b";
    if (t === "C") return "is-c";
    return "is-x";
  }
  /* 166-B TFT: 덱 선택 -> 4~7레벨 보드(실제 초상화) + 초밥 재료 상위 4(실제 아이템 아이콘) */
  function tftDeckHtml(d) {
    var rows = ["4", "5", "6", "7"].map(function (lv) {
      var badge = d.ok[lv] ? "" : '<span class="nx166-badge">표본 적음</span>';
      return '<div class="nx166-row"><div class="nx166-lv"><b>' + lv + "레벨</b>" + badge + '</div>'
        + '<div class="nx166-chips nx166-units">' + d.levels[lv].map(tftUnitTile).join("") + "</div></div>";
    }).join("");
    var car = '<div class="nx166-row"><div class="nx166-lv"><b>초밥 우선</b>'
      + (d.carouselOk ? "" : '<span class="nx166-badge">추천 순서</span>') + '</div>'
      + '<div class="nx166-chips nx166-car">' + d.carousel.map(function (c, i) {
          return (i ? '<span class="nx166-sep" aria-hidden="true">›</span>' : '') + tftCompTile(c, i + 1);
        }).join("") + "</div></div>";
    return rows + car;
  }
  function tftHtml() {
    var opts = DATA.tft.map(function (d, i) {
      return '<option value="' + i + '">' + esc(d.tier) + " · " + esc(d.name) + "</option>";
    }).join("");
    return '<section class="nx166" data-166b="tft-buildup" aria-label="레벨별 빌드업과 초밥 우선순위">' +
      '<div class="nx166-head"><h2>레벨별 빌드업 · 초밥 우선</h2>' +
      '<label class="nx166-sel"><span>덱</span><select id="nx166-deck" aria-label="덱 선택">' + opts + "</select></label></div>" +
      '<div id="nx166-deck-body">' + tftDeckHtml(DATA.tft[0]) + "</div>" +
      '<p class="nx166-src">19.2b · 2026-12-27 수집 · 레벨별 최다 플레이 보드(표본 200판 미만은 표본 적음) · ' +
      '<a href="' + esc(DATA.tft[0].url) + '" target="_blank" rel="noopener nofollow" id="nx166-src-link">원본</a></p></section>';
  }
  /* 167-B 포켓몬: 싱글 TOP10 핵심만 (공식 아트워크 + 타입 컬러 배지 + 1위 기술·도구·특성 채용률) */
  function pokemonHtml() {
    var icons = (typeof window !== "undefined" && window.POKEMON_ICONS) || {};
    var cards = DATA.pokemon.map(function (m) {
      var key = POKE_KEYS[m.ko] || "";
      var uri = key && icons[key];
      var rankCls = m.rank <= 3 ? " is-r" + m.rank : "";
      var imgHtml = uri
        ? '<img src="' + uri + '" alt="' + esc(m.ko) + '" width="48" height="48" loading="lazy" decoding="async">'
        : "";
      var types = m.types.map(function (tp) {
        var bg = POKE_TYPE_COLOR[tp] || "#64748b";
        return '<span class="nx166-tp" style="background:' + bg + '">' + esc(tp) + '</span>';
      }).join("");
      return '<article class="nx166-card">'
        + '<div class="nx166-phead">'
        + '<span class="nx166-pthumb" data-poke-key="' + esc(key) + '" data-l="' + esc(m.ko.charAt(0)) + '">' + imgHtml + '</span>'
        + '<div class="nx166-pmeta"><div class="nx166-card-top"><span class="nx166-prank' + rankCls + '">' + m.rank + '위</span><b>' + esc(m.ko) + '</b></div>'
        + '<div class="nx166-tps">' + types + '</div></div></div>'
        + '<div class="nx166-pstats">'
        + '<span><em>기술</em> ' + esc(m.move[0]) + ' <b>' + m.move[1] + '%</b></span>'
        + '<span><em>도구</em> ' + esc(m.item[0]) + ' <b>' + m.item[1] + '%</b></span>'
        + '<span><em>특성</em> ' + esc(m.ability[0]) + ' <b>' + m.ability[1] + '%</b></span>'
        + '<span class="nx166-pbase">종족값 ' + m.bst + ' · 스피드 ' + m.speed + '</span></div></article>';
    }).join("");
    return '<section class="nx166" data-167b="pokemon-top10" aria-label="싱글 TOP 10 핵심 지표">' +
      '<div class="nx166-head"><h2>싱글 TOP 10 핵심</h2></div>' +
      '<div class="nx166-grid nx166-pgrid">' + cards + "</div>" +
      '<p class="nx166-src">시즌 M-9 · 공식 랭크배틀 싱글 순위 2026-12-15 20:09 KST · 채용률은 같은 시점 스냅샷 · ' +
      '<a href="https://champions-helper.com/battle-data/" target="_blank" rel="noopener nofollow">원본</a></p></section>';
  }
  /* 167-B ARC: 무기 26종 핵심 지표 (실제 무기 썸네일 + 공식 한글명 + 티어 배지, 충돌·미확인 지표는 숨김) */
  function arcHtml() {
    var icons = (typeof window !== "undefined" && window.ARC_WEAPON_ICONS) || {};
    var cards = DATA.arc.map(function (w) {
      var slug = w.name.toLowerCase().replace(/ /g, "_");
      var ko = ARC_KO[w.name] || w.name;
      var uri = icons[slug];
      var imgHtml = uri
        ? '<img src="' + uri + '" alt="' + esc(ko) + '" width="76" height="38" loading="lazy" decoding="async">'
        : "";
      var pills = ['<span><em>피해</em> <b>' + esc(w.dmg) + '</b></span>', '<span><em>탄창</em> <b>' + esc(w.mag) + '</b></span>'];
      if (w.rpm != null) pills.push('<span><em>RPM</em> <b>' + esc(w.rpm) + '</b></span>');
      if (w.dps != null) pills.push('<span><em>DPS</em> <b>' + esc(w.dps) + '</b></span>');
      if (w.range) pills.push('<span><em>사거리</em> <b>' + esc(w.range) + '</b></span>');
      return '<article class="nx166-card" data-arc-weapon="' + esc(w.name) + '" role="button" tabindex="0" aria-label="' + esc(ko) + ' 상세 보기">'
        + '<div class="nx166-whead">'
        + '<span class="nx166-wthumb" data-arc-slug="' + esc(slug) + '" data-l="' + esc(ko.charAt(0)) + '">' + imgHtml + '</span>'
        + '<div class="nx166-wmeta"><b>' + esc(ko) + '</b><span class="nx166-en">' + esc(w.name) + ' · ' + esc(w.cls) + '</span>'
        + '<div class="nx166-wtiers"><span class="nx166-tbadge ' + tierCls(w.pve) + '">PvE ' + esc(w.pve) + '</span>'
        + '<span class="nx166-tbadge ' + tierCls(w.pvp) + '">PvP ' + esc(w.pvp) + '</span></div></div></div>'
        + '<div class="nx166-wpills">' + pills.join("") + '</div></article>';
    }).join("");
    return '<section class="nx166" data-167b="arc-weapons" aria-label="무기 핵심 지표">' +
      '<div class="nx166-head"><h2>무기 핵심 지표</h2><span class="nx166-subhint">카드 클릭 → 상세 파츠·스펙</span></div>' +
      '<div class="nx166-grid nx166-wgrid">' + cards + "</div>" +
      '<p class="nx166-src">패치 2.11.0 · 2026-12-27 교차 확인 · 출처가 갈리거나 확인 안 된 지표는 숨김 · ' +
      '<a href="https://arcraiders.wiki/wiki/Weapons" target="_blank" rel="noopener nofollow">원본</a></p></section>';
  }
  function hydrateDeferredIcons() {
    if (typeof document === "undefined" || typeof window === "undefined") return;
    if (window.POKEMON_ICONS) {
      document.querySelectorAll(".nx166-pthumb[data-poke-key]").forEach(function (el) {
        if (el.querySelector("img")) return;
        var key = el.getAttribute("data-poke-key");
        var uri = key && window.POKEMON_ICONS[key];
        if (uri) el.innerHTML = '<img src="' + uri + '" alt="" width="48" height="48" loading="lazy" decoding="async">';
      });
    }
    if (window.ARC_WEAPON_ICONS) {
      document.querySelectorAll(".nx166-wthumb[data-arc-slug]").forEach(function (el) {
        if (el.querySelector("img")) return;
        var slug = el.getAttribute("data-arc-slug");
        var uri = slug && window.ARC_WEAPON_ICONS[slug];
        if (uri) el.innerHTML = '<img src="' + uri + '" alt="" width="76" height="38" loading="lazy" decoding="async">';
      });
    }
  }
  function mount() {
    var game = document.documentElement.getAttribute("data-nxs-game") || "";
    var conf = { "tft": ["view-decks", tftHtml], "pokemon": ["view-rank", pokemonHtml], "arc-raiders": ["view-weapons", arcHtml] }[game];
    if (!conf || document.querySelector(".nx166")) return;
    var host = document.getElementById(conf[0]) || document.getElementById("main");
    if (!host) return;
    var wrap = document.createElement("div");
    wrap.innerHTML = conf[1]();
    /* 183-B: 예약 슬롯이 있으면 그 자리에서 교체한다. 포켓몬은 슬롯 바로 뒤
       파서 블로킹 스크립트로 실행돼 아래 콘텐츠 파싱 전에 섹션이 들어가므로
       스크립트 도착이 늦어도(간헐 CLS 0.72 스파이크) 시프트가 0이다. */
    var slot = host.querySelector("[data-nx166-slot]");
    if (slot && slot.parentNode) slot.parentNode.replaceChild(wrap.firstChild, slot);
    else host.appendChild(wrap.firstChild);
    hydrateDeferredIcons();
    var sel = document.getElementById("nx166-deck");
    if (sel) sel.addEventListener("change", function () {
      var d = DATA.tft[Number(sel.value)] || DATA.tft[0];
      document.getElementById("nx166-deck-body").innerHTML = tftDeckHtml(d);
      document.getElementById("nx166-src-link").href = d.url;
    });
    if (game === "arc-raiders") {
      var sec = document.querySelector('[data-167b="arc-weapons"]');
      if (sec) {
        var openArc = function (card) {
          var nm = card && card.getAttribute("data-arc-weapon");
          if (nm && typeof window.openDetail === "function") window.openDetail(nm);
        };
        sec.addEventListener("click", function (e) {
          var card = e.target && e.target.closest && e.target.closest("[data-arc-weapon]");
          if (card) openArc(card);
        });
        sec.addEventListener("keydown", function (e) {
          if (e.key !== "Enter" && e.key !== " ") return;
          var card = e.target && e.target.closest && e.target.closest("[data-arc-weapon]");
          if (card) { e.preventDefault(); openArc(card); }
        });
      }
    }
  }
  if (typeof document !== "undefined") {
    /* 183-B: 슬롯이 이미 파싱됐으면 DCL을 기다리지 않고 즉시 마운트한다
       (기다리면 아래 콘텐츠가 먼저 그려져 시프트가 재발). 슬롯 없는
       페이지(tft·arc)는 기존처럼 DCL/즉시 마운트. */
    if (document.querySelector("[data-nx166-slot]")) mount();
    else if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
    else mount();
    document.addEventListener("DOMContentLoaded", hydrateDeferredIcons);
    if (typeof window !== "undefined") window.addEventListener("load", hydrateDeferredIcons);
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { DATA: DATA, tftHtml: tftHtml, tftDeckHtml: tftDeckHtml, pokemonHtml: pokemonHtml, arcHtml: arcHtml };
  }
})();
