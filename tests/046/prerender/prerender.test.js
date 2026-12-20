const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '../../..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');
let pass = 0, fail = 0;
const ok = (c, n) => { c ? pass++ : fail++; console.log((c ? 'ok' : 'FAIL') + ' - ' + n); };

const PLACEHOLDER = '<!--PRERENDER:SUMMARY-->';
const build = read('scripts/build.py');
const check = read('scripts/check_build.py');
const css = read('site/static/css/nexa-chrome.css');
const apps = JSON.parse(read('data/apps.json')).apps;
const i18n = JSON.parse(read('data/i18n.json')).strings;

// 적용 범위: 046 파일럿(TFT) + 047-A 확대 9개(쿠폰/티어 도구 중심 게임 허브 + codes).
// 제외: calendar·feed·my(플랫폼/개인화 도구), silver-palace(정적 가시 텍스트 이미 풍부).
const EXPANDED = ['tft', 'genshin', 'wuwa', 'starrail', 'lol', 'codes',
  'pokemon', 'arc-raiders', 'maplestory', 'sts2'];
const EXCLUDED = ['calendar', 'feed', 'my', 'silver-palace'];
const source = {};
for (const slug of [...EXPANDED, ...EXCLUDED]) {
  source[slug] = read(`site/extra/${slug}/index.html`);
}
for (const slug of EXPANDED) {
  ok(source[slug].split(PLACEHOLDER).length - 1 === 1, `${slug} 자리표시자 1개`);
  // 중복 렌더링 방지: 허브 JS/마크업이 섹션을 다시 그리지 않음
  ok(!source[slug].includes('prerender-summary'), `${slug} JS/마크업이 prerender 섹션을 건드리지 않음`);
  const tools = apps[slug].tools || [];
  ok(tools.length >= 3, `${slug} 도구 ${tools.length}종`);
  ok(tools.every((t) => source[slug].includes(`id="${t.href.replace('#', '')}"`)),
    `${slug} 도구 #앵커 대상 id 존재`);
  ok(tools.every((t) => t.label && t.label.ko), `${slug} 도구 라벨 ko 존재`);
  const desc = (i18n[`hub.${slug}.desc`] || i18n[`hub.${slug}.card`] || {}).ko;
  ok(!!desc, `${slug} 요약 문단 i18n 존재`);
}
for (const slug of EXCLUDED) {
  ok(!source[slug].includes(PLACEHOLDER), `${slug} 자리표시자 없음(이번 확대 제외)`);
}
// 자리표시자가 있는 허브는 위 목록이 전부 (미등록 확대 방지)
const extraDir = path.join(root, 'site/extra');
const withPlaceholder = fs.readdirSync(extraDir).filter((slug) =>
  fs.existsSync(path.join(extraDir, slug, 'index.html')) &&
  fs.readFileSync(path.join(extraDir, slug, 'index.html'), 'utf8').includes(PLACEHOLDER));
ok(JSON.stringify(withPlaceholder.sort()) === JSON.stringify([...EXPANDED].sort()),
  '자리표시자 허브 목록 일치: ' + withPlaceholder.join(','));

// 빌더: 단일 소스(apps tools + i18n card/desc)에서 생성, 없는 허브는 로그 후 건너뜀
ok(build.includes('def prerender_summary(self, slug: str, lang: str)'), 'build.py prerender_summary');
ok(build.includes('PRERENDER_PLACEHOLDER = "<!--PRERENDER:SUMMARY-->"'), 'build.py 자리표시자 상수');
ok(build.includes('사전 렌더링 자리표시자 없음(건너뜀)'), '자리표시자 없는 허브 건너뜀 로그');
ok(build.includes('hub.{slug}.desc') && build.includes('hub.{slug}.card'), '요약 문단 i18n desc/card 단일 소스');
ok(build.includes('self.app_meta(slug).get("tools")'), '도구 목록 apps.json tools 단일 소스');

// i18n 제목·noscript 3언어
for (const key of ['hub.prerender.title', 'hub.prerender.noscript']) {
  ok(i18n[key] && i18n[key].ko && i18n[key].en && i18n[key]['zh-Hant'], key + ' 3언어');
}
ok(i18n['hub.tft.card'].ko.includes('19.2'), 'TFT 카드 요약 문단 존재');

// 검사 게이트 + 스타일
ok(check.includes('def check_prerender(site:'), 'check_build check_prerender');
ok(check.includes('사전 렌더링 링크가 sitemap URL 과 다름'), 'check_build sitemap URL 일치 검사');
ok(css.includes('.prerender-summary .nx-linklist a') && css.includes('min-height: 44px'),
  'prerender 링크 터치 영역 44px');
ok(css.includes('.content > .prerender-summary'), 'main.content 허브(LoL·포켓몬) 위 간격');

// 빌드 산출물 검사 (빌드 후 PRERENDER_DIST=1 로 실행)
if (process.env.PRERENDER_DIST === '1') {
  for (const slug of EXPANDED) {
    const dist = read(`dist/${slug}/index.html`);
    ok(!dist.includes(PLACEHOLDER), `${slug} dist 자리표시자 잔존 0`);
    ok(dist.split(`data-prerender-summary="${slug}"`).length - 1 === 1,
      `${slug} dist 섹션 1개(중복 없음)`);
    const section = (dist.match(/<section class="prerender-summary[\s\S]*?<\/section>/) || [''])[0];
    const desc = (i18n[`hub.${slug}.desc`] || i18n[`hub.${slug}.card`]).ko;
    ok(section.includes(desc), `${slug} dist 초기 HTML 에 요약 문단 포함`);
    const tools = apps[slug].tools || [];
    ok(tools.every((t) => section.includes(`href="/${slug}/${t.href}"`) && section.includes(t.label.ko)),
      `${slug} dist 초기 HTML 에 도구 링크 ${tools.length}종 포함`);
    ok(section.includes('<noscript>'), `${slug} dist noscript 안내 포함`);
  }
  for (const slug of EXCLUDED) {
    const dist = read(`dist/${slug}/index.html`);
    ok(!dist.includes('data-prerender-summary'), `${slug} dist 섹션 없음(제외 유지)`);
  }
  const tftDist = read('dist/tft/index.html');
  const bodyText = tftDist.replace(/<(script|style)[^>]*>[\s\S]*?<\/\1>/gi, '')
    .replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  ok(bodyText.length > 3048, 'TFT 가시 텍스트 증가(기준선 3048자): ' + bodyText.length);
}

console.log(pass + ' passed, ' + fail + ' failed');
process.exit(fail ? 1 : 0);
