const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '../../..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');
let pass = 0, fail = 0;
const ok = (c, n) => { c ? pass++ : fail++; console.log((c ? 'ok' : 'FAIL') + ' - ' + n); };

const PLACEHOLDER = '<!--PRERENDER:SUMMARY-->';
const tft = read('site/extra/tft/index.html');
const build = read('scripts/build.py');
const check = read('scripts/check_build.py');
const css = read('site/static/css/nexa-chrome.css');
const apps = JSON.parse(read('data/apps.json')).apps;
const i18n = JSON.parse(read('data/i18n.json')).strings;

// 파일럿 범위: 자리표시자는 TFT 허브에만 1개 (점진 적용)
ok(tft.split(PLACEHOLDER).length - 1 === 1, 'TFT 자리표시자 1개');
const extraDir = path.join(root, 'site/extra');
const others = fs.readdirSync(extraDir).filter((slug) => slug !== 'tft' &&
  fs.existsSync(path.join(extraDir, slug, 'index.html')) &&
  fs.readFileSync(path.join(extraDir, slug, 'index.html'), 'utf8').includes(PLACEHOLDER));
ok(others.length === 0, '다른 허브에는 자리표시자 없음(파일럿 범위): ' + others.join(','));

// 빌더: 단일 소스(apps tools + i18n card/desc)에서 생성, 없는 허브는 로그 후 건너뜀
ok(build.includes('def prerender_summary(self, slug: str, lang: str)'), 'build.py prerender_summary');
ok(build.includes('PRERENDER_PLACEHOLDER = "<!--PRERENDER:SUMMARY-->"'), 'build.py 자리표시자 상수');
ok(build.includes('사전 렌더링 자리표시자 없음(건너뜀)'), '자리표시자 없는 허브 건너뜀 로그');
ok(build.includes('hub.{slug}.desc') && build.includes('hub.{slug}.card'), '요약 문단 i18n desc/card 단일 소스');
ok(build.includes('self.app_meta(slug).get("tools")'), '도구 목록 apps.json tools 단일 소스');

// 중복 렌더링 방지: TFT JS 가 섹션을 다시 그리지 않음
ok(!tft.includes('prerender-summary'), 'TFT JS/마크업이 prerender 섹션을 건드리지 않음');

// 도구 링크 앵커가 실제 탭 id 와 일치 (해시 동선으로 탭 전환)
const tools = apps.tft.tools || [];
ok(tools.length === 3, 'TFT 도구 3종: ' + tools.length);
ok(tools.every((t) => tft.includes(`id="${t.href.replace('#', '')}"`)), '도구 #앵커 대상 id 존재');
ok(tools.every((t) => t.label && t.label.ko), '도구 라벨 ko 존재');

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

// 빌드 산출물 검사 (빌드 후 PRERENDER_DIST=1 로 실행)
if (process.env.PRERENDER_DIST === '1') {
  const dist = read('dist/tft/index.html');
  ok(!dist.includes(PLACEHOLDER), 'dist 자리표시자 잔존 0');
  ok(dist.split('data-prerender-summary="tft"').length - 1 === 1, 'dist 섹션 1개(중복 없음)');
  const section = (dist.match(/<section class="prerender-summary[\s\S]*?<\/section>/) || [''])[0];
  ok(section.includes(i18n['hub.tft.card'].ko), 'dist 초기 HTML 에 요약 문단 포함');
  ok(tools.every((t) => section.includes(`href="/tft/${t.href}"`) && section.includes(t.label.ko)),
    'dist 초기 HTML 에 도구 링크 3종 포함');
  ok(section.includes('<noscript>'), 'dist noscript 안내 포함');
  const bodyText = dist.replace(/<(script|style)[^>]*>[\s\S]*?<\/\1>/gi, '')
    .replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  ok(bodyText.length > 3048, '가시 텍스트 증가(기준선 3048자): ' + bodyText.length);
}

console.log(pass + ' passed, ' + fail + ' failed');
process.exit(fail ? 1 : 0);
