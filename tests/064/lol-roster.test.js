// 064 LoL 전체 챔피언 도감 정적 검증
const fs=require('fs');const s=fs.readFileSync('site/extra/lol/index.html','utf8');
const must=['id="tab-roster"','id="view-roster"','id="roster-grid"','id="roster-q"','id="roster-filters"',
 "data/ko_KR/champion.json",'ddragon.leagueoflegends.com/cdn/','/img/champion/','champion/splash/',
 'loadRoster','openRosterDetail','setRosterTag','onRosterQ','전체 챔피언 도감'];
let fail=0;for(const m of must){if(!s.includes(m)){console.error('missing',m);fail++}}
if(!s.includes("'mayhem', 'solo', 'roster'")){console.error('roster tab not registered');fail++} // 074-A 탭 순서: 증바람/협곡/전체 챔피언
console.log(fail?'FAIL':'ok lol-roster '+must.length);process.exit(fail?1:0);
