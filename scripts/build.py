#!/usr/bin/env python3
"""NEXA — 멀티게임 정보 플랫폼 정적 빌더.

게임을 플러그인처럼 끼워 넣는 구조입니다. 표준 라이브러리만 사용하며 `npm install`이 필요 없습니다.

    python3 scripts/build.py            # dist/ 생성
    python3 scripts/build.py --clean    # dist/ 비우고 새로 생성
    SITE_ORIGIN=https://example.com python3 scripts/build.py
    API_ORIGIN=https://api.example.com python3 scripts/build.py   # 검색·이벤트 meta 호스트(기본 구 Vercel)
    SITE_ORIGIN=https://tierq.pages.dev API_ORIGIN=https://tierq-api.vercel.app python3 scripts/build.py --clean  # TIERQ 원샷 전환
    SITE_BASE_PATH=/gmeta-hub python3 scripts/build.py --clean   # 서브패스 배포

입력
    config.json                    사이트 주소·언어·분석/광고 ID
    data/registry.json             등록된 게임 목록(상태·모듈·테마·검색 키워드)
    data/apps.json                 site/extra/ 독립 허브의 이름·별칭·도구·상태·대표 이미지
    data/i18n.json                 플랫폼 공통 UI 문구 (ko/en/zh-Hant)
    data/pages.json                정책·소개 페이지(about·contact·privacy·terms) 본문
    data/guides/*.json             가이드 글 한 편 = 파일 하나 (게임 연결·태그·섹션·출처)
    data/games/<slug>/game_meta.json   게임 메타 (필수)
    data/games/<slug>/i18n.json        게임 전용 문구 (선택, 플랫폼 문구를 덮어씀)
    data/games/<slug>/characters.json  캐릭터 DB   (characters 모듈)
    data/games/<slug>/weapons.json     무기 데이터 (calculator 모듈, 없으면 weapons_sample.json)
    data/games/<slug>/locations.json   지도 데이터 (map 모듈)
    data/games/<slug>/updates.json     소식·수집 소스
    site/templates/base.html       페이지 껍데기
    site/static/                   css, js, img
    site/extra/                    독립 허브 앱(공통 크롬만 공유) — dist/ 루트로 복사. {{ORIGIN}}·{{BASE}}·{{BUILD_ID}} 치환

출력
    dist/{lang}/                                  멀티게임 허브
    dist/{lang}/{game}/                           게임 랜딩 (active=풀 허브, upcoming=출시 전 안내)
    dist/{lang}/{game}/characters/                캐릭터 DB
    dist/{lang}/{game}/tools/calculator/           피해 계산기
    dist/{lang}/{game}/map/                       지도 허브
    dist/{lang}/guides/                           가이드 목록
    dist/{lang}/guides/{slug}/                    가이드 글
    dist/{lang}/about/ · contact/ · privacy/ · terms/   소개·문의·개인정보처리방침·이용약관
    dist/{game}/                                  언어 자동 선택 바로가기
    dist/silver-palace/                          실버 팰리스 공략 허브 (site/extra/ 사본)
    dist/sitemap.xml · robots.txt · feed.xml · 404.html · _headers · _redirects · .nojekyll
    dist/google<토큰>.html                        검색엔진 소유확인 파일 (config.json verification.google_html_file)
    dist/assets/data/search.json                  통합 검색 인덱스
    dist/data/...                                 PR #274(149-A) 데이터 산출물 6종 복사·JSON 검증 (154-A ·
                                                  파일이 아직 없으면 안내만 남기고 건너뜀)
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import hashlib
import html
import ipaddress
import json
import math
import os
import re
import shutil
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import base64  # noqa: E402  (073-F 공유 카드 번들 디코드)
import game_data  # noqa: E402  (게임 자료 SSOT 로더 — data/game-data/ → assets/data/game-data/)
import tool_content  # noqa: E402  (094-B 독립 도구 페이지 본문 렌더러)
import sync_calendar_ssot as calendar_ssot  # noqa: E402  (265-A 캘린더 일정 단일 SSOT → /feed/·/my/)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
GAMES_DIR = DATA / "games"
GUIDES_DIR = DATA / "guides"
SITE = ROOT / "site"
DIST = ROOT / "dist"
EXTRA_DIR = SITE / "extra"

# 140-A: 생성 데이터 정적 노출 — 홈 알림 배너(135-A data/generated/home-alerts-banner.json).
# 140-B(nexa-132b.js)가 홈에서 `../data/generated/home-alerts-banner.json` 을 fetch 하므로 이 경로가 표준이다.
HOME_ALERTS_BANNER_REL = "data/generated/home-alerts-banner.json"
HOME_ALERTS_BANNER_KIND = "nexa-home-alerts-banner"


def validate_home_alerts_banner(payload: object) -> str | None:
    """홈 알림 배너 JSON 무결성 검사 — 문제 없으면 None, 있으면 사유 문자열."""
    if not isinstance(payload, dict):
        return "최상위가 JSON 객체가 아닙니다"
    if payload.get("kind") != HOME_ALERTS_BANNER_KIND:
        return f"kind 가 {HOME_ALERTS_BANNER_KIND!r} 가 아닙니다({payload.get('kind')!r})"
    banners = payload.get("banners")
    if not isinstance(banners, list):
        return "banners 배열이 없습니다"
    for i, b in enumerate(banners):
        if not isinstance(b, dict) or not str(b.get("id") or "").strip():
            return f"banners[{i}] 가 id 있는 객체가 아닙니다"
    if not isinstance(payload.get("sections"), dict):
        return "sections 객체가 없습니다"
    return None


def empty_home_alerts_banner(reason: str, build_date: str) -> dict:
    """누락·손상 시 안전 폴백 — 배너 0개의 빈 구조(140-B 가 그대로 소비해도 레이아웃·콘솔 오류 0)."""
    return {
        "schema_version": "1.0",
        "kind": HOME_ALERTS_BANNER_KIND,
        "status": "fallback-empty",
        "generated_by": "scripts/build.py",
        "generated_at": str(build_date),
        "as_of": None,
        "timezone": "Asia/Seoul",
        "fallback": {"reason": reason, "source": HOME_ALERTS_BANNER_REL},
        "daily_reset": None,
        "windows": {},
        "sources": {},
        "summary": {"banner_count": 0},
        "banners": [],
        "sections": {
            "coupons_expiring": [], "coupons_unverified_expiring": [], "coupons_expired": [],
            "patch_upcoming": [], "patch_overdue": [], "updates_recent": [],
        },
        "guardrails": {"fallback": True},
    }

# P1-5: 운영 호스트는 config.json 의 site_origin 에서 뽑습니다(도메인을 config 한 곳에서 바꾸면
#   canonical·sitemap·독립 허브 호스트 가드가 함께 따라갑니다). site_origin 이 없을 때만
#   운영 기본 호스트를 씁니다.
# 255-A: 무광고 클린 모드 — 애드센스 스크립트·소유확인 메타·ads.txt 생성을 제거했습니다.
#   되살리지 않으려면 docs/255a-adsense-deferral.md 를 참고하세요.
DEFAULT_ORIGIN = "https://goldmir-95.github.io"


def origin_hostname(origin: str) -> str:
    """site_origin 에서 호스트만 뽑습니다(스킴·경로·끝 슬래시 무시)."""
    try:
        return urlsplit(str(origin or "").strip()).hostname or ""
    except ValueError:
        return ""


def _boot_config() -> dict:
    try:
        return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


PROD_HOST = origin_hostname(str(_boot_config().get("site_origin") or DEFAULT_ORIGIN))


# 091-A: GA4 도 '운영 호스트(config site_origin 의 호스트)'에서만 로드합니다(같은 운영 호스트 원칙).
# 로컬·미리보기·테스트 주소(127.0.0.1 · localhost · [::1] · 사설 IP · file: · *.local/*.test 등)에서는
# GA4 ID 가 설정되어 있어도 로더 스크립트도 수집 요청도 0건이어야 합니다.
GA4_SCRIPT_URL = "https://www.googletagmanager.com/gtag/js"
GA4_ID_RE = re.compile(r"G-[A-Z0-9]{4,}")
# 225-A: Cloudflare Pages 프로덕션 빌드(대시보드 env 없음)에서도 GA4 를 기본으로 켠다.
# 220-A 실측: Cloudflare Pages 빌드에는 NEXA_ANALYTICS_ENABLED/NEXA_GA4_ID 가 없어 tierq.pages.dev 에
# GA4 로더가 0건이었다. Cloudflare Pages 는 CF_PAGES=1 · CF_PAGES_BRANCH=<브랜치> 를 자동 제공하므로
# 프로덕션 브랜치(source)일 때만 기본 측정 ID 를 적용한다(미리보기·로컬·CI·테스트 빌드는 기본 OFF 유지).
# NEXA_ANALYTICS_ENABLED=false 를 명시하면 꺼지고, NEXA_GA4_ID 가 있으면 그 값을 우선한다.
PRODUCTION_DEFAULT_GA4_ID = "G-5X58P1V2B0"


def is_cloudflare_pages_production() -> bool:
    """Cloudflare Pages 프로덕션(source 브랜치) 빌드인지 판별합니다(225-A)."""
    return (os.environ.get("CF_PAGES", "").strip() == "1"
            and os.environ.get("CF_PAGES_BRANCH", "").strip() == "source")

ANALYTICS_PROD_HOST = origin_hostname(str(_boot_config().get("site_origin") or DEFAULT_ORIGIN))
# 로컬·테스트로 보는 호스트 이름 접미사 — 운영 호스트가 될 수 없습니다.
NON_PROD_HOST_SUFFIXES = (".localhost", ".local", ".test", ".example", ".invalid", ".internal")


def is_production_hostname(host: str) -> bool:
    """운영 호스트로 쓸 수 있는 이름인지 판별합니다 — 로컬·테스트·IP 리터럴은 제외합니다."""
    name = str(host or "").strip().lower().strip("[]").rstrip(".")
    if not name or name in {"localhost", "0.0.0.0", "::", "::1"}:
        return False
    if name.endswith(NON_PROD_HOST_SUFFIXES):
        return False
    try:
        ipaddress.ip_address(name)
        return False  # 127.0.0.1·::1·사설 IP 등 IP 리터럴은 운영 호스트가 아닙니다.
    except ValueError:
        pass
    # 점이 없는 단일 이름(localhost·devbox 등)도 운영 호스트로 보지 않습니다.
    return "." in name


# 092-A: 분석 동의(선택) 키 — gtag.js 는 사용자가 명시적으로 허용("granted")한 경우에만 로드합니다.
#  · nexa:analytics:consent = "granted" | "denied" (미설정 = 아직 선택 전 → 로더 0건 + 선택 배너)
#  · nexa:analytics:optout  = "1" (철회·거부 — 091-A 부터 쓰던 키 그대로, 로더 0건)
GA4_CONSENT_KEY = "nexa:analytics:consent"
GA4_OPTOUT_KEY = "nexa:analytics:optout"

# 207-A: 정적 사이트(GitHub Pages)의 헤더 통합검색 UI(site/static/js/nexa-175-176b.js)가
# Vercel 통합검색 API(705건 · 8/8 ok)를 부르도록 프로덕션 빌드의 <head> 에 이 meta 를 심습니다.
# 로컬·미리보기 빌드(--origin localhost 등 운영 호스트 아님)에서는 심지 않아 상대경로+로컬 색인 폴백을 유지합니다.
SEARCH_API_META_NAME = "nexa-search-api"
SEARCH_API_PROD_URL = "https://goldmir-95-github-io.vercel.app/api/search/unified"
# TIERQ: Cloudflare Pages 전환 준비 — API 호스트를 환경변수 API_ORIGIN 하나로 바꿉니다.
#   · API_ORIGIN=https://tierq-api.vercel.app → 검색 meta = {API_ORIGIN}/api/search/unified, 이벤트 meta = {API_ORIGIN}.
#   · 비어 있으면 기존 Vercel 기본값(goldmir-95-github-io.vercel.app) 그대로 — 구 도메인 병행 유지.
EVENTS_API_META_NAME = "nexa-events-api"
EVENTS_API_PROD_ORIGIN = "https://goldmir-95-github-io.vercel.app"


def api_origin_override() -> str:
    """환경변수 API_ORIGIN(끝 슬래시 제거) — 비어 있으면 빈 문자열."""
    return os.environ.get("API_ORIGIN", "").strip().rstrip("/")


def search_api_prod_url() -> str:
    api = api_origin_override()
    return f"{api}/api/search/unified" if api else SEARCH_API_PROD_URL


def events_api_prod_origin() -> str:
    return api_origin_override() or EVENTS_API_PROD_ORIGIN

# 인라인 로더 본문 (092-A) — __HOST__ · __GID__ 를 치환해 씁니다.
# 기본 빌드(analytics.enabled=false)에서는 이 스니펫 자체가 출력되지 않으므로 배너·버튼도 0개입니다.
_GA4_LOADER_TEMPLATE = r"""<script>(function(){try{
window.__NEXA_ANALYTICS_HOST__='__HOST__';window.__NEXA_ANALYTICS_CONFIGURED__=true;
if(location.protocol==='file:'||location.hostname!=='__HOST__')return;
var n=navigator||{};if(n.doNotTrack==='1'||window.doNotTrack==='1'||n.globalPrivacyControl===true)return;
var ls=null;try{ls=window.localStorage||null;}catch(e){ls=null;}if(!ls)return;
var CK='nexa:analytics:consent',OK='nexa:analytics:optout',DK='nexa:analytics:dismissed';
var LANG='';try{LANG=String((document.documentElement&&document.documentElement.getAttribute('lang'))||(document.body&&document.body.getAttribute('data-lang'))||'').toLowerCase();}catch(e){}
var TX=LANG.indexOf('ko')===0?{title:'\ubc29\ubb38 \ud1b5\uacc4 \uc124\uc815',msg:'\uc774 \uc0ac\uc774\ud2b8\ub294 \ud398\uc774\uc9c0 \uc870\ud68c·\ub3c4\uad6c \uc0ac\uc6a9 \uac19\uc740 \uc775\uba85 \uc9d1\uacc4\ub97c \uc704\ud574 Google Analytics\ub97c \uc0ac\uc6a9\ud560 \uc218 \uc788\uc2b5\ub2c8\ub2e4. \ud5c8\uc6a9\ud558\uba74 \ud398\uc774\uc9c0 \uc870\ud68c 1\uac74\uacfc \ub3c4\uad6c \uc0ac\uc6a9 \uac19\uc740 \uc9d1\uacc4 \uc774\ubca4\ud2b8\ub9cc \uc804\uc1a1\ud558\uba70, \uac80\uc0c9\uc5b4·\uc774\uba54\uc77c·\ud398\uc774\uc9c0 \uc8fc\uc18c\uc758 \ucffc\ub9ac·\ud574\uc2dc·\ucc38\uc870 URL\uc740 \ubcf4\ub0b4\uc9c0 \uc54a\uc2b5\ub2c8\ub2e4.',allow:'\ud5c8\uc6a9',deny:'\uac70\ubd80',open:'\ud1b5\uacc4 \uc124\uc815',on:'\ud604\uc7ac: \ud5c8\uc6a9\ub428',off:'\ud604\uc7ac: \uac70\ubd80\ub428',close:'\ub2eb\uae30'}:(LANG.indexOf('zh')===0?{title:'流量統計設定',msg:'本網站可使用 Google Analytics 進行頁面瀏覽與工具使用等匿名彙總統計。允許後僅傳送頁面瀏覽與工具使用等彙總事件，不會傳送搜尋字詞、電子郵件或網址的查詢字串、片段與參照網址。',allow:'允許',deny:'拒絕',open:'統計設定',on:'目前：已允許',off:'目前：已拒絕',close:'關閉'}:{title:'Analytics settings',msg:'This site may use Google Analytics for anonymous aggregate statistics such as page views and tool use. If allowed, only aggregate events are sent; search text, emails, URL query strings, fragments and referrer URLs are not sent.',allow:'Allow',deny:'Decline',open:'Analytics settings',on:'Current: allowed',off:'Current: declined',close:'Close'});
var PS='position:fixed;left:12px;right:12px;bottom:12px;z-index:2147483000;max-width:440px;margin:0 auto;background:#17202e;color:#fff;font:13px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;padding:12px 14px;border-radius:12px;box-shadow:0 6px 24px rgba(0,0,0,.32);display:flex;flex-direction:column;gap:8px';
var BS='padding:7px 12px;border:0;border-radius:8px;color:#fff;cursor:pointer;font-weight:600';
function get(k){try{return ls.getItem(k);}catch(e){return null;}}
function set(k,v){try{ls.setItem(k,v);}catch(e){}}
function del(k){try{ls.removeItem(k);}catch(e){}}
function sget(k){try{var ss=window.sessionStorage||null;return ss?ss.getItem(k):null;}catch(e){return null;}}
function sset(k,v){try{var ss=window.sessionStorage||null;if(ss)ss.setItem(k,v);}catch(e){}}
function sdel(k){try{var ss=window.sessionStorage||null;if(ss)ss.removeItem(k);}catch(e){}if(k===DK)dismissedMem=false;}
var dismissedMem=false;
function dismissed(){return dismissedMem||sget(DK)==='1';}
function dismiss(){dismissedMem=true;sset(DK,'1');render();}
function state(){if(get(OK)==='1')return 'denied';var c=get(CK);if(c==='granted')return 'granted';if(c==='denied')return 'denied';return 'undecided';}
function load(){if(window.__NEXA_GA4_LOADED__)return;window.__NEXA_GA4_LOADED__=true;window.dataLayer=window.dataLayer||[];window.gtag=window.gtag||function(){window.dataLayer.push(arguments);};window.gtag('set',{send_page_view:false,page_location:location.origin+location.pathname,page_referrer:''});window.gtag('js',new Date());var s=document.createElement('script');s.async=true;s.src='https://www.googletagmanager.com/gtag/js?id=__GID__';document.head.appendChild(s);window.gtag('config','__GID__',{send_page_view:false});}
function sendPv(){if(window.__NEXA_PV_FORWARDED__)return;try{if(window.NEXA_ANALYTICS&&typeof window.NEXA_ANALYTICS.onConsentGranted==='function'){window.NEXA_ANALYTICS.onConsentGranted();return;}}catch(e){}window.__NEXA_PV_FORWARDED__=true;if(typeof window.gtag==='function'){var loc='';try{loc=(location.origin||'')+(location.pathname||'/');}catch(e){}var p={page_location:loc,page_referrer:''};if(LANG)p.lang=LANG;window.gtag('event','page_view',p);}}
function revoke(){window.__NEXA_ANALYTICS_REVOKED__=true;try{if(typeof window.gtag==='function')window.gtag('consent','update',{analytics_storage:'denied'});}catch(e){}}
function grant(){sdel(DK);set(CK,'granted');del(OK);window.__NEXA_ANALYTICS_REVOKED__=false;try{if(window.NEXA_ANALYTICS&&typeof window.NEXA_ANALYTICS.setEnabled==='function'&&!window.NEXA_ANALYTICS.enabled())window.NEXA_ANALYTICS.setEnabled(true);}catch(e){}load();sendPv();render();}
function deny(){sdel(DK);set(CK,'denied');set(OK,'1');revoke();try{if(window.NEXA_ANALYTICS&&typeof window.NEXA_ANALYTICS.setEnabled==='function')window.NEXA_ANALYTICS.setEnabled(false);}catch(e){}render();}
function el(tag,style,text){var e=document.createElement(tag);if(style)e.setAttribute('style',style);if(text)e.textContent=text;return e;}
function on(e,fn){try{e.addEventListener('click',fn,false);}catch(x){}}
var root=null;
function clear(){if(root&&root.parentNode){try{root.parentNode.removeChild(root);}catch(e){}}root=null;}
function panel(st){var box=el('div',PS,'');box.setAttribute('id','nx-consent');box.setAttribute('data-component','AnalyticsOptOutToggle');box.setAttribute('role','region');box.setAttribute('aria-label',TX.title);var p=el('p','margin:0',TX.msg);var row=el('div','display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap','');var a=el('button',BS+';background:#ff2e63',TX.allow);a.setAttribute('id','nx-consent-allow');a.setAttribute('type','button');a.setAttribute('aria-pressed',st==='granted'?'true':'false');on(a,grant);var d=el('button',BS+';background:#3a4658',TX.deny);d.setAttribute('id','nx-consent-deny');d.setAttribute('type','button');d.setAttribute('aria-pressed',st==='denied'?'true':'false');on(d,deny);var c=el('button',BS+';background:transparent;border:1px solid rgba(255,255,255,.35)',TX.close);c.setAttribute('id','nx-consent-close');c.setAttribute('type','button');on(c,dismiss);row.appendChild(a);row.appendChild(d);row.appendChild(c);box.appendChild(p);if(st!=='undecided'){box.appendChild(el('p','margin:0;opacity:.8',st==='granted'?TX.on:TX.off));}box.appendChild(row);return box;}
function render(){try{clear();var b=document.body;if(!b||typeof document.createElement!=='function')return;var st=state();if(st==='undecided'&&!dismissed()){root=panel('undecided');b.appendChild(root);return;}var btn=el('button','position:fixed;left:12px;bottom:12px;z-index:2147483000;background:rgba(23,32,46,.78);color:#fff;border:0;border-radius:999px;padding:6px 10px;font:12px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer;opacity:.75',TX.open);btn.setAttribute('id','nx-consent-open');btn.setAttribute('data-component','AnalyticsOptOutToggle');btn.setAttribute('type','button');on(btn,function(){clear();root=panel(state());try{document.body.appendChild(root);}catch(e){}});root=btn;b.appendChild(btn);}catch(e){}}
window.__NEXA_ANALYTICS_CONSENT__={grant:grant,deny:deny,state:state};
if(state()==='granted')load();
render();
if(window.__NEXA_GA4_LOADED__&&typeof window.addEventListener==='function'){window.addEventListener('load',function(){try{if(!window.__NEXA_PV_FORWARDED__)sendPv();}catch(e){}});}
}catch(e){}})();</script>"""


def ga4_loader_snippet(ga4_id: str, host: str | None = None) -> str:
    """운영 호스트에서만, 사용자가 명시적으로 허용한 경우에만 gtag.js 를 주입하는 인라인 로더 (091-A·092-A).

    - 로컬·미리보기·테스트 주소(file: 포함)에서는 로더 스크립트·dataLayer·gtag·동의 배너를 만들지 않습니다(요청 0건).
    - DNT·GPC 가 켜져 있으면 배너도 띄우지 않고 gtag.js 도 받지 않습니다.
    - 분석 동의 전(키 없음)·거부(consent=denied)·철회(optout=1)에는 gtag.js 요청 0건.
       · 미선택 상태에서만 하단 선택 배너(허용/거부)를 띄우고, 선택이 저장되면 작은 '통계 설정' 버튼으로 접힙니다.
       · 기본 빌드(analytics.enabled=false)에서는 스니펫이 아예 없어 배너·버튼 0개입니다.
    - 허용(consent=granted)일 때만 gtag.js 1회 로드 + send_page_view:false.
      page_view 는 chrome.js 가 문서당 1회, 쿼리·해시를 뺀 page_location 으로 보냅니다. 동의 직후 1회 보정.
    """
    prod_host = host if host is not None else ANALYTICS_PROD_HOST
    gid = esc(ga4_id)
    h = esc(prod_host)
    return (_GA4_LOADER_TEMPLATE
            .replace("__HOST__", h)
            .replace("__GID__", gid))

# P1-5: 브랜드명 일괄 변경 — 데이터 문구(i18n·가이드·정책·FAQ·앱 메타)의 독립 단어 NEXA 를
# config.json site_name 으로 바꿔 넣습니다. NEXA_CODES · nexa-* 같은 식별자는 앞뒤 단어 경계
# 규칙으로 건드리지 않습니다. site_name 이 "NEXA" 면 아무것도 바뀌지 않습니다(결정적 빌드 유지).
BRAND_WORD_RE = re.compile(r"(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])")


def brandify(value, site_name: str):
    """중첩된 데이터(문자열·목록·사전)의 독립 단어 NEXA 를 site_name 으로 치환합니다."""
    if not site_name or site_name == "NEXA":
        return value
    if isinstance(value, str):
        return BRAND_WORD_RE.sub(site_name, value)
    if isinstance(value, list):
        return [brandify(v, site_name) for v in value]
    if isinstance(value, dict):
        return {k: brandify(v, site_name) for k, v in value.items()}
    return value


# 검색 별칭 — 게임 제목과 따로, 사람들이 실제로 입력하는 이름을 검색 인덱스에 더합니다.
# (예: 넷이즈 한국 공식 표기는 '무한대'라서 '무한대'로도 허브·계산기·지도가 잡혀야 합니다.)
# 초성(ㄹ·ㅇㅅ)·띄어쓰기 무시·간단한 오타 보정은 static/js/search.js 가 처리하므로 여기엔
# 사람들이 실제로 치는 '다른 이름'만 적습니다. 독립 허브(site/extra/)의 별칭은 data/apps.json 에 있습니다.
GAME_SEARCH_ALIASES = {
    "ananta": ["무한대", "무한대(ANANTA)", "무한대 아난타", "아난타", "ananta", "無限大", "노바시티", "project mugen"],
    "palworld-mobile": ["팰월드", "팰월드 모바일", "팰월드모바일", "palworld", "palworld mobile", "幻獸帕魯", "크래프톤"],
    "dednet": ["데드넷", "배그", "pubg", "배틀그라운드", "dednet", "ded.net", "pubg ded.net", "로그라이트"],
    "gta-6": ["gta", "gta6", "gta 6", "지타", "지티에이", "그타", "grand theft auto", "바이스시티", "vice city", "俠盜獵車手"],
}

# 게임별 대표 이미지 — site/static/img/games/<slug>.webp 한 장씩. 없으면 카드가 글자 타일로 물러납니다.
COVER_DIR = "img/games"

# NEXA 독자 심볼·공용 OG 이미지 — 허브·정책 페이지는 공용 한 장, 게임·가이드·
# 독립 허브는 타이틀별 카드(img/og/<slug>.jpg)를 씁니다(073-F).
# og-default.png 는 scripts/make_og.py, 게임별 카드는 scripts/make_share_assets.py 가 만듭니다.
# 076: 브랜드 로고는 A안 「프리즘 넥서스」 세트 — scripts/make_brand_assets.py 가
# 원본에서 site/static/img/brand/ 로 뽑습니다(헤더 가로 로고 light/dark · 심볼 · 파비콘).
# 옛 nexa-mark.svg·favicon.svg 는 기존 링크·허브 내부 아이콘용으로 남겨 둡니다.
BRAND_LOGO_LIGHT_PATH = "/assets/img/brand/nexa-logo-light.png"
BRAND_LOGO_DARK_PATH = "/assets/img/brand/nexa-logo-dark.png"
BRAND_MARK_PATH = "/assets/img/brand/nexa-mark.png"
FAVICON_PATH = "/assets/img/brand/favicon-32.png"
FAVICON_64_PATH = "/assets/img/brand/favicon-64.png"
APPLE_TOUCH_ICON_PATH = "/assets/img/apple-touch-icon.png"
OG_IMAGE_DEFAULT = "/assets/img/og-default.png"
# config.json 의 og_image_path 가 예전 기본값(og.png)이거나 비어 있으면 새 기본값을 씁니다.
OG_IMAGE_LEGACY = ("", "/assets/img/og.png", "assets/img/og.png")
OG_IMAGE_LEGACY_ALIAS = "/assets/img/og.png"
OG_CARD_DIR = "/assets/img/og"  # 073-F 타이틀별 공유 카드(<slug>.jpg, 1200×630)

# site/extra/ 독립 허브는 공통 템플릿을 쓰지 않으므로, build_extra() 가 아래 마크업을 같은 모양으로 바꿔 넣습니다.
# 076: 글자 N 마크 → A안 가로 로고(light/dark 두 장, data-theme 로 전환) · 파비콘 PNG 세트.
BRAND_LOGO_WIDTH = 85
BRAND_LOGO_HEIGHT = 28
BRAND_MARK_OLD = '<span class="nx-brand-mark" aria-hidden="true">N</span>'


def brand_mark_new(site_name: str = "NEXA") -> str:
    """글자 N 마크 자리에 넣는 A안 가로 로고 — alt 는 config.json site_name 을 따릅니다."""
    alt = html.escape(str(site_name), quote=True)
    return (
        f'<img class="nx-brand-logo nx-brand-logo--light" src="{{{{BASE}}}}{BRAND_LOGO_LIGHT_PATH}"'
        f' alt="{alt}" width="{BRAND_LOGO_WIDTH}" height="{BRAND_LOGO_HEIGHT}" decoding="async">'
        f'<img class="nx-brand-logo nx-brand-logo--dark" src="{{{{BASE}}}}{BRAND_LOGO_DARK_PATH}"'
        f' alt="{alt}" width="{BRAND_LOGO_WIDTH}" height="{BRAND_LOGO_HEIGHT}" decoding="async">')


BRAND_MARK_NEW = brand_mark_new()
ICON_LINK_OLD = '<link rel="icon" href="{{BASE}}/assets/img/favicon.svg" type="image/svg+xml">'
ICON_LINK_NEW = (
    f'<link rel="icon" href="{{{{BASE}}}}{FAVICON_PATH}" sizes="32x32" type="image/png">'
    f'\n<link rel="icon" href="{{{{BASE}}}}{FAVICON_64_PATH}" sizes="64x64" type="image/png">'
    f'\n<link rel="apple-touch-icon" href="{{{{BASE}}}}{APPLE_TOUCH_ICON_PATH}">')

# 정적 사전 렌더링(046-A 파일럿) — 독립 허브 원본에 이 자리표시자를 둔 허브만
# build_extra() 가 요약 문단+도구 링크 목록으로 바꿔 넣습니다. 없는 허브는 건너뛰고
# 빌드 로그에 남겨 점진 적용합니다. JS 는 이 섹션을 건드리지 않으므로 중복 렌더링이 없습니다.
PRERENDER_PLACEHOLDER = "<!--PRERENDER:SUMMARY-->"

# 게임 상태(game) ≠ 데이터 상태(data). 두 값을 따로 적어 카드·출시 일정·상세가 같은 값을 쓰게 합니다.
STATE_GAME_VALUES = ("live", "upcoming", "prereg")
STATE_DATA_VALUES = ("live", "preview")
# 카드의 NEW/UPDATED 배지 기준(일). since 는 허브·게임 공개일, updated 는 데이터를 마지막으로 손본 날.
NEW_WINDOW_DAYS = 21
UPDATED_WINDOW_DAYS = 2

# 게임 타이틀이 아니라 NEXA 가 직접 굴리는 플랫폼 도구 — 홈 통계의 '게임' 수,
# 킥커의 타이틀 수, '출시 일정' 표에서 제외합니다(카드·검색·네비에는 그대로 노출).
# 카드의 상태 표기도 게임과 다릅니다 — '도구 · 상시 운영' / '데이터 · 실시간·정기 갱신'.
PLATFORM_TOOLS = ("codes", "calendar", "my", "feed")

# '오늘의 NEXA'(P1 #08) — site/extra/ 독립 허브가 쓰는 게임 태그와 사이트 slug 가 다른 경우.
GAME_TAG_SLUG = {"silver": "silver-palace"}
# 숙제 목록(TASKS)이 있는 게임 중 MY NEXA 가 처음에 켜 두는 기본값 — my/index.html 의 DEFAULT_TASK_GAMES 와 같습니다.
TASK_DEFAULT_GAMES = ("silver-palace", "genshin", "wuwa", "starrail")
# 홈 '인기 게임'(⑤) 노출 순서 — 상단 메뉴에서 내려온 개별 게임을 앞에 둡니다.
POPULAR_GAMES = ("silver-palace", "lol", "ananta", "genshin", "starrail", "wuwa", "pokemon", "tft")
# 첫 방문 온보딩(#07)에 보여 줄 게임 — 대표 이미지가 있는 타이틀부터.
ONBOARD_GAMES = ("silver-palace", "lol", "ananta", "genshin", "starrail", "wuwa", "pokemon", "tft",
                 "arc-raiders", "maplestory", "sts2", "palworld-mobile")

# NEXA 공통 틀을 쓰지 않고 site/extra/ 에 통째로 두는 독립 허브 앱.
# build_extra() 가 dist/ 루트로 복사하며 {{ORIGIN}}·{{BASE}} 자리표시자를 실제 값으로 바꿉니다.
# card 는 허브 게임 그리드에 같은 모양으로 끼워 넣기 위한 정보입니다.
EXTRA_APPS = {
    "silver-palace": {
        "lang": "ko", "sitemap": True, "label_key": "nav.silver",
        "title_en": "Silver Palace",
        "release": "2026-12-14",
        "accent": "#d9b779",
        "mark": "S",
        "mods": [
            ("hub.silver.mod.roster", "#tab-roster"),
            ("hub.silver.mod.search", "#tab-search"),
            ("hub.silver.mod.routine", "#tab-routine"),
        ],
    },
    "lol": {
        "lang": "ko", "sitemap": True, "label_key": "nav.lol",
        "title_en": "League of Legends",
        "release_note_key": "hub.lol.release",
        "accent": "#c8aa6e",
        "mark": "L",
        "mods": [
            ("hub.lol.mod.mayhem", "#tab-mayhem"),
            ("hub.lol.mod.augments", "#tab-augments"),
            ("hub.lol.mod.solo", "#tab-solo"),
            ("hub.lol.mod.guide", "#tab-guide"),
        ],
    },
    "pokemon": {
        "lang": "ko", "sitemap": True, "label_key": "nav.pokemon",
        "title_en": "Pokémon Champions",
        "release_note_key": "hub.pokemon.release",
        "accent": "#f5c542",
        "mark": "P",
        "mods": [
            ("hub.pokemon.mod.rank", "#tab-rank"),
            ("hub.pokemon.mod.type", "#tab-type"),
            ("hub.pokemon.mod.team", "#tab-team"),
            ("hub.pokemon.mod.guide", "#tab-guide"),
        ],
    },
    "tft": {
        "lang": "ko", "sitemap": True, "label_key": "nav.tft",
        "title_en": "Teamfight Tactics",
        "release_note_key": "hub.tft.release",
        "accent": "#eab308",
        "mark": "TF",
        # mods 의 #앵커는 site/extra/tft/index.html 의 탭 버튼 id 와 같아야 합니다.
        "mods": [
            ("hub.tft.mod.decks", "#tab-decks"),
            ("hub.tft.mod.items", "#tab-items"),
            ("hub.tft.mod.aug", "#tab-aug"),
            ("hub.tft.mod.guide", "#tab-guide"),
        ],
    },
    "arc-raiders": {
        "lang": "ko", "sitemap": True, "label_key": "nav.arc-raiders",
        "title_en": "ARC Raiders",
        "release_note_key": "hub.arc-raiders.release",
        "accent": "#f97316",
        "mark": "AR",
        "mods": [
            ("hub.arc-raiders.mod.weapons", "#tab-weapons"),
            ("hub.arc-raiders.mod.planner", "#tab-planner"),
            ("hub.arc-raiders.mod.maps", "#tab-maps"),
            ("hub.arc-raiders.mod.guide", "#tab-guide"),
        ],
    },
    "wuwa": {
        "lang": "ko", "sitemap": True, "label_key": "nav.wuwa",
        "title_en": "Wuthering Waves",
        "release_note_key": "hub.wuwa.release",
        "accent": "#4fd3e0",
        "mark": "W",
        "mods": [
            ("hub.wuwa.mod.roster", "#tab-roster"),
            ("hub.wuwa.mod.tower", "#tab-tower"),
            ("hub.wuwa.mod.codes", "#tab-codes"),
        ],
    },
    "genshin": {
        "lang": "ko", "sitemap": True, "label_key": "nav.genshin",
        "title_en": "Genshin Impact",
        "release_note_key": "hub.genshin.release",
        "accent": "#60a5fa",
        "mark": "G",
        "mods": [
            ("hub.genshin.mod.roster", "#tab-roster"),
            ("hub.genshin.mod.reactions", "#tab-reactions"),
            ("hub.genshin.mod.codes", "#tab-codes"),
        ],
    },
    "starrail": {
        "lang": "ko", "sitemap": True, "label_key": "nav.starrail",
        "title_en": "Honkai: Star Rail",
        "release_note_key": "hub.starrail.release",
        "accent": "#d9b45a",
        "mark": "SR",
        "mods": [
            ("hub.starrail.mod.roster", "#tab-roster"),
            ("hub.starrail.mod.endgame", "#tab-endgame"),
            ("hub.starrail.mod.codes", "#tab-codes"),
        ],
    },
    "maplestory": {
        "lang": "ko", "sitemap": True, "label_key": "nav.maplestory",
        "title_en": "MapleStory",
        "release_note_key": "hub.maplestory.release",
        "accent": "#f0a83c",
        "mark": "M",
        "mods": [
            ("hub.maplestory.mod.jobs", "#tab-jobs"),
            ("hub.maplestory.mod.boss", "#tab-boss"),
            ("hub.maplestory.mod.starforce", "#tab-starforce"),
        ],
    },
    "sts2": {
        "lang": "ko", "sitemap": True, "label_key": "nav.sts2",
        "title_en": "Slay the Spire 2",
        "release_note_key": "hub.sts2.release",
        "accent": "#e3a03c",
        "mark": "S2",
        "mods": [
            ("hub.sts2.mod.cards", "#tab-cards"),
            ("hub.sts2.mod.builds", "#tab-builds"),
            ("hub.sts2.mod.patch", "#tab-patch"),
        ],
    },
    # 플랫폼 도구 — 게임 타이틀이 아니라 NEXA 가 직접 굴리는 유틸리티 허브.
    # 장르 묶음은 data/genres.json 의 "tools" 이고, 카드·검색 메타는 data/apps.json 에 있습니다.
    "codes": {
        "lang": "ko", "sitemap": True, "label_key": "nav.codes",
        "title_en": "Redeem Code Center",
        "release_note_key": "hub.codes.note",
        "accent": "#3ddc97",
        "mark": "RC",
        "mods": [
            ("hub.codes.mod.active", "#tab-active"),
            ("hub.codes.mod.expired", "#tab-expired"),
            ("hub.codes.mod.howto", "#tab-howto"),
        ],
    },
    "calendar": {
        "lang": "ko", "sitemap": True, "label_key": "nav.calendar",
        "title_en": "Game Calendar",
        "release_note_key": "hub.calendar.note",
        "accent": "#7ba6ff",
        "mark": "CAL",
        "mods": [
            ("hub.calendar.mod.list", "#tab-list"),
            ("hub.calendar.mod.month", "#tab-month"),
            ("hub.calendar.mod.info", "#tab-info"),
        ],
    },
    "my": {
        "lang": "ko", "sitemap": True, "label_key": "nav.my",
        "title_en": "My NEXA",
        "release_note_key": "hub.my.note",
        "accent": "#a78bfa",
        "mark": "MY",
        "mods": [
            ("hub.my.mod.overview", "#tab-overview"),
            ("hub.my.mod.tasks", "#tab-tasks"),
            ("hub.my.mod.roster", "#tab-roster"),
            ("hub.my.mod.codes", "#tab-codes"),
            ("hub.my.mod.advisor", "#tab-advisor"),
        ],
    },
    "feed": {
        "lang": "ko", "sitemap": True, "label_key": "nav.feed",
        "title_en": "Update Feed",
        "release_note_key": "hub.feed.note",
        "accent": "#3ddc97",
        "mark": "FD",
        # mods 의 #앵커는 site/extra/feed/index.html 의 탭 버튼 id 와 같아야 합니다.
        "mods": [
            ("hub.feed.mod.timeline", "#tab-all"),
            ("hub.feed.mod.week", "#tab-week"),
            ("hub.feed.mod.game", "#tab-game"),
        ],
    },
}

# 178-B: VideoGame JSON-LD genre — slug → 언어별 장르 표기.
# 공식 출처로 확인된 장르만 적습니다(178-A 실측: 노드 102개 전부 genre 누락).
# ananta·gta-6 는 178-A 공식 매핑안 그대로, dednet·palworld-mobile 은
# data/games/<slug>/game_meta.json 의 genres 라벨(플랫폼 표기 '콘솔 우선'·
# '모바일' 제외), silver-palace·genshin 은 공식 스토어 설명(open-world
# detective action RPG / 오픈월드+액션 RPG), lol 은 Riot 공식 MOBA 표기,
# maplestory 는 2D 횡스크롤 MMORPG 입니다. 여기 없는 slug 는 genre 를
# 추측해 채우지 않고 생략합니다.
VIDEO_GAME_GENRES: dict[str, dict[str, list[str]]] = {
    "ananta": {"ko": ["어반 오픈 월드 RPG"], "en": ["Urban open world RPG"],
               "zh-Hant": ["都市題材開放世界 RPG"]},
    "gta-6": {"ko": ["액션 어드벤처"], "en": ["Action Adventure"],
              "zh-Hant": ["動作與冒險"]},
    "dednet": {"ko": ["멀티플레이 FPS", "로그라이트"],
               "en": ["Multiplayer FPS", "Roguelite"],
               "zh-Hant": ["多人 FPS", "Roguelite"]},
    "palworld-mobile": {"ko": ["팰 수집", "오픈월드 생존"],
                        "en": ["Creature collection", "Open-world survival"],
                        "zh-Hant": ["幻獸收集", "開放世界生存"]},
    "silver-palace": {"ko": ["오픈월드 추리 액션 RPG"],
                      "en": ["Open-world detective action RPG"],
                      "zh-Hant": ["開放世界推理動作 RPG"]},
    "genshin": {"ko": ["오픈월드 액션 RPG"], "en": ["Open-world action RPG"],
                "zh-Hant": ["開放世界動作 RPG"]},
    "lol": {"ko": ["MOBA"], "en": ["MOBA"], "zh-Hant": ["MOBA"]},
    "maplestory": {"ko": ["2D 횡스크롤 MMORPG"],
                   "en": ["2D side-scrolling MMORPG"],
                   "zh-Hant": ["2D 橫向捲軸 MMORPG"]},
}


def video_game_genre(slug: str | None, lang: str) -> list[str] | None:
    """178-B: 확인된 장르만 반환 — 매핑에 없는 slug 는 None(genre 생략)."""
    genres = VIDEO_GAME_GENRES.get(slug or "")
    if not genres:
        return None
    values = genres.get(lang) or genres.get("en") or []
    return list(values) or None


# 허브 첫 화면에서 바로 눌러 들어가는 실전 도구. (i18n 키, 게임 slug 또는 None, href)
HUB_TOOLS = [
    ("lol-aug", "lol", "#tab-mayhem"),
    ("lol-build", "lol", "#tab-mayhem"),
    ("pkm-type", "pokemon", "#tab-type"),
    ("pkm-rank", "pokemon", "#tab-rank"),
    ("sp-roster", "silver-palace", "#tab-roster"),
    ("sp-stamina", "silver-palace", "#tab-routine"),
    ("sp-search", "silver-palace", "#tab-search"),
    ("sp-cipher", "silver-palace", "#tab-cipher"),
    ("tft-decks", "tft", "#tab-decks"),
    ("tft-items", "tft", "#tab-items"),
    ("arc-weapons", "arc-raiders", "#tab-weapons"),
    ("arc-loadout", "arc-raiders", "#tab-planner"),
    ("wuwa-roster", "wuwa", "#tab-roster"),
    ("wuwa-tower", "wuwa", "#tab-tower"),
    ("ananta-calc", "ananta", "tools/calculator/"),
    ("ananta-map", "ananta", "map/"),
    ("ananta-chars", "ananta", "characters/"),
]

# 허브 첫 화면 오른쪽 바로가기. (i18n 키, 게임 slug 또는 None, href)
# 앞의 HUB_QUICK_VISIBLE 개만 펼친 채로 두고 나머지는 '더 보기' 뒤에 접어 둡니다 — 첫 화면에서
# 게임 목록이 보이도록 세로 길이를 줄이는 것이 목적입니다(P1 #06).
HUB_QUICK_VISIBLE = 5
HUB_QUICK_LINKS = [
    ("lol-aug", "lol", "#tab-mayhem"),
    ("pkm-type", "pokemon", "#tab-type"),
    ("sp-roster", "silver-palace", "#tab-roster"),
    ("tft-items", "tft", "#tab-items"),
    ("ananta-calc", "ananta", "tools/calculator/"),
    ("sp-stamina", "silver-palace", "#tab-routine"),
    ("arc-loadout", "arc-raiders", "#tab-planner"),
    ("wuwa-tower", "wuwa", "#tab-tower"),
    ("ananta-map", "ananta", "map/"),
]

# 074-E 홈 Section 2 '바로 쓰는 인기 도구' 6개 — (i18n 키, 게임 slug, href).
# 30개 도구 나열을 걷어내고 가장 활용도 높은 6개만 3열 그리드에 둡니다.
HUB_POPULAR_TOOLS = [
    ("lol-aug", "lol", "#tab-mayhem"),
    ("sp-roster", "silver-palace", "#tab-roster"),
    ("pkm-type", "pokemon", "#tab-type"),
    ("tft-items", "tft", "#tab-items"),
    ("wuwa-roster", "wuwa", "#tab-roster"),
    # night-c: 미출시 게임(ananta) 도구가 '인기 도구'에 출시작과 동급으로 서지 않게
    # 출시작(arc-raiders) 도구로 교체 — i18n·앵커(#tab-weapons)는 기존 것 재사용.
    ("arc-weapons", "arc-raiders", "#tab-weapons"),
]

# 110-A: 결과 0건 안내의 고정 CTA 3종(운영팩 2번) — 리딤 코드 센터 · 실버 팰리스 DB · LoL 증바람 3택 비교기.
# 별칭·0건 안내 문구는 data/apps.json · data/i18n.json 에서 관리합니다.
SEARCH_EMPTY_CTAS = (
    ("search.empty_cta.codes", "codes"),
    ("search.empty_cta.silver", "silver-palace"),
    ("search.empty_cta.lol", "lol"),
)

# 087-C: 홈 게임 카드 기능 칩 상한 — 2개까지 노출하고 나머지는 '+N'으로 접습니다.
HOME_CARD_CHIPS = 2

# 074-E 홈 Section 1 카테고리 필터 탭 — (필터 id, i18n 키).
# upcoming 은 장르가 아니라 data-state="upcoming" 카드를 거릅니다.
HUB_CATEGORY_TABS = [
    ("all", "genre.all"),
    ("rpg", "hub.tab.rpg"),
    ("battle", "hub.tab.battle"),
    ("shooter", "hub.tab.shooter"),
    ("upcoming", "hub.tab.upcoming"),
]

# 게임과 무관한 플랫폼 페이지: id -> 언어 루트 기준 경로
STATIC_PAGES = {
    "guides": "guides/",
    "about": "about/",
    "contact": "contact/",
    "privacy": "privacy/",
    "terms": "terms/",
}

# page id -> 하위 경로 (게임 루트 기준)
PAGES = {
    "home": "",
    "characters": "characters/",
    "calculator": "tools/calculator/",
    "map": "map/",
}
MODULES = ["characters", "calculator", "map"]  # home은 항상 생성
PAGE_MODULE_FILE = {
    "characters": "characters.json",
    "calculator": "weapons.json",
    "map": "locations.json",
}
NAV_KEY = {"home": "nav.home", "characters": "nav.characters",
           "calculator": "nav.calculator", "map": "nav.map"}
TOOL_KEY = {"characters": "tool.characters", "calculator": "tool.calculator", "map": "tool.map"}
# 검색 드롭다운의 카테고리 배지 — 도감·터어표는 '통계', 계산기·지도는 '도구'.
PAGE_CAT = {"characters": "stats", "calculator": "tool", "map": "tool"}
PAGE_CAT_FALLBACK = "tool"

RAW_STRING_KEYS = {"calc.formula.html", "map.roadmap.html"}
OG_LOCALES = {"ko": "ko_KR", "en": "en_US", "zh-Hant": "zh_TW"}
HTML_LANGS = {"ko": "ko", "en": "en", "zh-Hant": "zh-Hant"}


# --------------------------------------------------------------------------- #
# 기반 유틸
# --------------------------------------------------------------------------- #
def load_json(path: Path, *, optional: bool = False, label: str = "") -> dict:
    try:
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        if optional:
            return {}
        die(f"데이터 파일을 찾을 수 없습니다: {label or path.relative_to(ROOT)}")
    except json.JSONDecodeError as exc:
        die(f"JSON 문법 오류 — {label or path.relative_to(ROOT)}: {exc}")
    return {}


def die(message: str) -> None:
    print(f"[build] 오류: {message}", file=sys.stderr)
    raise SystemExit(1)


def warn(message: str) -> None:
    print(f"[build] 경고: {message}", file=sys.stderr)


# --------------------------------------------------------------------------- #
# 147-A: ANANTA 미니멀 허브(PR #266 · 뮤즈 site/extra/ananta/index.html) 예약 등록 + 안전 가드
# --------------------------------------------------------------------------- #
# PR #266 은 뮤즈 소유의 39줄 미니멀 페이지(site/extra/ananta/index.html)를 추가하지만, 그 페이지는
# 아직 공통 크롬 계약(data-nx-nav-toggle 등 — unify_extra_chrome 이 요구)과 check_build 의 독립 허브
# 계약(hreflang·JSON-LD dateModified·애드센스 소유확인·탭 앵커 등)을 채우지 못했다. 그대로 EXTRA_APPS
# 에 넣으면 build.py --clean 이 그 파일에서 die 한다. 또 지금 source 에는 그 파일 자체가 없다.
#   → 예약 정의(PENDING_EXTRA_APPS)로 보관하고, 원본 HTML 이 생겨 계약을 모두 충족할 때만
#     EXTRA_APPS 에 자동 편입한다(빌드 안전 가드 — 계약 미충족이면 안내만 남기고 빌드는 그대로 진행).
#   · 표시 메타(이름·별칭·도구·상태, status "upcoming")는 data/apps.json `pending_apps.ananta`.
#   · 출시 예정 게임 → states.game = "upcoming" (registry game_meta states.game=prereg 와 같은 의미).
ANANTA_EXTRA_HUB = {
    "lang": "ko", "sitemap": True, "label_key": "nav.ananta",
    "title_en": "ANANTA",
    "accent": "#1d4ed8",
    "mark": "A",
    # 미니멀 허브(탭 없음) — mods 는 빈 목록. 도구 링크는 data/apps.json pending_apps.ananta.tools.
    "mods": [],
    "status": "upcoming",
}
PENDING_EXTRA_APPS: dict[str, dict] = {"ananta": ANANTA_EXTRA_HUB}

# 예약 허브 원본 HTML 이 갖춰야 하는 계약 표지 — (라벨, 정규식 후보들).
EXTRA_APP_PENDING_CONTRACT: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("공통 크롬(data-nx-nav-toggle 또는 data-nx-lang)",
     (r"data-nx-lang", r"<button\b[^>]*data-nx-nav-toggle[^>]*>")),
    ("canonical", (r'<link rel="canonical"',)),
    ("og:title", (r'<meta property="og:title"',)),
    ("og:image", (r'<meta property="og:image"',)),
    ("hreflang", (r'hreflang="{lang}"',)),
    ("JSON-LD", (r'<script type="application/ld\+json">',)),
    ("JSON-LD dateModified", (r'"dateModified"',)),
    ("허브 홈 링크", (r'href="\{\{BASE\}\}/{lang}/"',)),
    ("탭 앵커(id=\"tab-…\")", (r'id="tab-[A-Za-z0-9_-]+"',)),
)
_EXTRA_APP_KNOWN_PLACEHOLDERS = ("ORIGIN", "BASE", "SITE_NAME", "BUILD_DATE", "BUILD_ID", "NAV")


def extra_app_contract_missing(slug: str) -> list[str]:
    """예약 독립 허브(slug)가 EXTRA_APPS 에 편입되기까지 아직 못 채운 조건 목록(빈 목록 = 편입 가능).

    · site/extra/<slug>/index.html 실재
    · 공통 크롬 계약 — unify_extra_chrome 이 data-nx-lang 이 없을 때 data-nx-nav-toggle 을 요구
    · check_build 의 독립 허브 표지 — canonical · og:title/image · hreflang · JSON-LD(dateModified) ·
      애드센스 소유확인 메타 · 언어 홈 링크({{BASE}}/<lang>/) · 탭 앵커(검색 색인 하위 툴)
    · 치환되지 않을 미지의 {{PLACEHOLDER}} 없음
    · data/apps.json pending_apps.<slug> 메타(이름·별칭·도구·상태, #tab- 앵커 도구 1개 이상) 실재
    · data/i18n.json hub.<slug>.card 또는 .desc 3언어 키 실재(120-A I18nCoverageTests)
    """
    meta = PENDING_EXTRA_APPS.get(slug) or {}
    lang = str(meta.get("lang") or "ko")
    page = EXTRA_DIR / slug / "index.html"
    if not page.is_file():
        return [f"site/extra/{slug}/index.html 없음 (뮤즈 PR #266 병합 대기)"]
    text = page.read_text(encoding="utf-8")
    missing: list[str] = []
    for label, patterns in EXTRA_APP_PENDING_CONTRACT:
        if not any(re.search(p.replace("{lang}", re.escape(lang)), text) for p in patterns):
            missing.append(f"source HTML: {label}")
    unknown = sorted(set(re.findall(r"\{\{([A-Za-z_]+)\}\}", text)) - set(_EXTRA_APP_KNOWN_PLACEHOLDERS))
    if unknown:
        missing.append("source HTML: 미지의 자리표시자 " + ", ".join("{{" + name + "}}" for name in unknown))
    apps_raw = load_json(DATA / "apps.json", optional=True)
    pending_meta = (apps_raw.get("pending_apps") or {}).get(slug)
    if not isinstance(pending_meta, dict):
        missing.append(f"data/apps.json pending_apps.{slug} 없음")
    else:
        for field in ("name", "aliases", "tools", "states", "status"):
            if not pending_meta.get(field):
                missing.append(f"data/apps.json pending_apps.{slug}.{field} 없음")
        tools = pending_meta.get("tools") or []
        if not any(isinstance(t, dict) and str(t.get("href") or "").startswith("#tab-") for t in tools):
            missing.append(f"data/apps.json pending_apps.{slug}.tools: #tab- 앵커 도구 없음")
    # 120-A I18nCoverageTests: EXTRA_APPS 허브는 hub.<slug>.card 또는 .desc 키를 가져야 합니다.
    i18n_strings = load_json(DATA / "i18n.json", optional=True).get("strings") or {}
    if f"hub.{slug}.card" not in i18n_strings and f"hub.{slug}.desc" not in i18n_strings:
        missing.append(f"data/i18n.json hub.{slug}.card(또는 .desc) 3언어 키 없음")
    return missing


def register_ready_extra_apps() -> list[str]:
    """예약 독립 허브 중 계약을 모두 채운 것만 EXTRA_APPS 에 편입한다. 반환 = 이번에 편입된 slug 목록."""
    activated: list[str] = []
    for slug, meta in PENDING_EXTRA_APPS.items():
        if slug in EXTRA_APPS:
            continue
        if extra_app_contract_missing(slug):
            continue
        EXTRA_APPS[slug] = meta
        activated.append(slug)
    return activated


EXTRA_APP_ACTIVATED = register_ready_extra_apps()


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)



# 094-B: content.renderer 허용 목록. redeem-codes 는 쿠폰 모듈(scripts/coupon_pages.py)이
# register_coupon_pages(site) 로 렌더러를 등록하는 예약 이름입니다.
TOOL_CONTENT_RENDERERS = ("tft-item-combiner", "genshin-reactions", "pokemon-type-chart",
                         "genshin-resin-calculator", "starrail-trailblaze-power-calculator",
                         "wuwa-waveplate-calculator", "pokemon-speed-calculator",
                         "maplestory-boss-crystal-calculator", "lol-aram-augment-tier",
                         "arc-raiders-weapon-loadout-tier", "sts2-card-character-tier",
                         "genshin-pity-calculator", "starrail-warp-calculator",
                         "maplestory-starforce-calculator", "wuwa-convene-calculator")
TOOL_CONTENT_RESERVED = ("redeem-codes",)


def maybe_register_coupon_pages(site) -> bool:
    """쿠폰 페이지 연결점 — scripts/coupon_pages.py 가 있을 때만 1회 호출합니다.

    모듈이 없으면 아무 일도 하지 않습니다. 모듈이 있는데 import·함수·실행이
    실패하면 오류를 숨기지 않고 그대로 올려 빌드를 멈춥니다.
    register_coupon_pages(site) 는 쿠폰 페이지 레코드(site.coupon_pages 에도
    저장)를 반환합니다. 095-B 글루: 모듈이 자체 멱등 플래그
    (_coupon_pages_registered)를 쓰므로 빌더가 먼저 세우면 등록이 빈 목록으로
    끝나 쿠폰 페이지가 조용히 사라집니다 — 빌더는 별도 플래그만 씁니다.
    반환 레코드는 도구(tool_pages)가 아니므로 id 있는 항목만 도구로 봅니다.
    """
    if getattr(site, "_coupon_hook_done", False):
        return False
    if "coupon_pages" not in sys.modules and importlib.util.find_spec("coupon_pages") is None:
        site._coupon_hook_done = True
        return False
    module = importlib.import_module("coupon_pages")
    register = module.register_coupon_pages  # 없으면 AttributeError 그대로
    result = register(site)
    site._coupon_hook_done = True
    if not getattr(site, "coupon_pages", None) and not result:
        die("coupon_pages.register_coupon_pages: 쿠폰 페이지 레코드가 비었습니다 "
            "(등록 플래그 충돌로 페이지가 사라지는 것을 막기 위해 빌드 중단).")
    if isinstance(result, (list, tuple)):
        known = {tool.get("id") for tool in site.tool_pages}
        for tool in result:
            if isinstance(tool, dict) and tool.get("id") and tool.get("id") not in known:
                site.tool_pages.append(tool)
                known.add(tool.get("id"))
    seen_ids, seen_urls = set(), set()
    for tool in site.tool_pages:
        if not isinstance(tool, dict) or not tool.get("id") or not tool.get("url"):
            die("coupon_pages.register_coupon_pages: tool_pages 항목에 id/url 이 없습니다.")
        if tool["id"] in seen_ids or tool["url"] in seen_urls:
            die(f"coupon_pages.register_coupon_pages: id/url 중복 — {tool['id']} {tool['url']}")
        seen_ids.add(tool["id"])
        seen_urls.add(tool["url"])
    return True

def tr(value, lang: str) -> str:
    """{ko,en,zh-Hant} 사전이면 해당 언어를, 문자열이면 그대로 돌려줍니다."""
    if isinstance(value, dict):
        if lang in value:
            return value[lang]
        if "en" in value:
            return value["en"]
        for v in value.values():
            return v
        return ""
    return "" if value is None else str(value)


def tpl(template: str, **values) -> str:
    out = template
    for key, value in values.items():
        out = out.replace("{" + key + "}", str(value))
    return out


def multi(value, lang: str, label: str) -> str:
    """{ko,en,zh-Hant} 사전에서 해당 언어만 꺼냅니다. 비어 있으면 빌드를 멈춥니다."""
    if isinstance(value, dict):
        text = value.get(lang)
        if not text:
            die(f"{label}: {lang} 번역이 없습니다.")
        return str(text)
    if value is None:
        return ""
    return str(value)


def require_langs(value, languages: list[str], label: str) -> None:
    """사전이면 모든 언어가 채워져 있는지 확인합니다(문자열은 통과)."""
    if isinstance(value, dict):
        for lang in languages:
            if not value.get(lang):
                die(f"{label}: {lang} 번역이 없습니다.")


def dedupe_keys(text: str) -> str:
    """검색 keys — registry 키워드와 별칭이 겹쳐도 한 번만 남김이나다(색인 크기 줄이기)."""
    seen: set[str] = set()
    out: list[str] = []
    for part in str(text or "").split():
        low = part.lower()
        if low in seen:
            continue
        seen.add(low)
        out.append(part)
    return " ".join(out)


def block_texts(block: dict) -> list:
    """블록 하나에 들어 있는 모든 다국어 값(검증·읽기 시간 계산용)."""
    values: list = []
    if not isinstance(block, dict):
        return values
    if "text" in block:
        values.append(block["text"])
    for item in block.get("items", []) or []:
        values.append(item)
    for cell in block.get("head", []) or []:
        values.append(cell)
    for row in block.get("rows", []) or []:
        for cell in row:
            values.append(cell)
    return values


def render_blocks(blocks: list, lang: str, label: str) -> str:
    """가이드·정책 페이지가 함께 쓰는 작은 본문 블록 렌더러.

    블록 타입: p · h3 · note · ul/ol(list) · table
    """
    out: list[str] = []
    for index, block in enumerate(blocks):
        where = f"{label} blocks[{index}]"
        if not isinstance(block, dict):
            die(f"{where}: 객체가 아닙니다.")
        kind = block.get("type")
        if kind == "p":
            out.append(f"<p>{esc(multi(block.get('text'), lang, where))}</p>")
        elif kind == "h3":
            out.append(f"<h3>{esc(multi(block.get('text'), lang, where))}</h3>")
        elif kind == "note":
            out.append(f'<div class="note-block">{esc(multi(block.get("text"), lang, where))}</div>')
        elif kind in ("list", "ul", "ol"):
            ordered = kind == "ol" or bool(block.get("ordered"))
            tag = "ol" if ordered else "ul"
            items = block.get("items") or []
            if not items:
                die(f"{where}: list 에 items 가 없습니다.")
            body = "".join(f"<li>{esc(multi(item, lang, where))}</li>" for item in items)
            out.append(f"<{tag}>{body}</{tag}>")
        elif kind == "table":
            head = block.get("head") or []
            rows = block.get("rows") or []
            if not head or not rows:
                die(f"{where}: table 에 head/rows 가 필요합니다.")
            head_html = "".join(f"<th>{esc(multi(cell, lang, where))}</th>" for cell in head)
            rows_html = "".join(
                "<tr>" + "".join(f"<td>{esc(multi(cell, lang, where))}</td>" for cell in row) + "</tr>"
                for row in rows
            )
            out.append('<div class="table-wrap"><table class="data"><thead><tr>'
                       + head_html + "</tr></thead><tbody>" + rows_html + "</tbody></table></div>")
        else:
            die(f"{where}: 알 수 없는 블록 type {kind!r} — p, h3, note, list, table 만 씁니다.")
    return "\n".join(out)


def text_length(value) -> int:
    if isinstance(value, dict):
        return sum(len(str(v)) for v in value.values() if v)
    return len(str(value or ""))


def reading_minutes(value, lang: str) -> int:
    """언어별 글자 수로 대략적인 읽기 시간(분)을 계산합니다."""
    per_minute = {"ko": 480, "en": 1050, "zh-Hant": 620}.get(lang, 900)
    return max(1, round(text_length(value) / per_minute))


def fmt_int(n) -> str:
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "—"


def fmt_num(value, decimals: int = 2) -> str:
    if value is None:
        return "—"
    number = round(float(value), decimals)
    if decimals == 0:
        return f"{int(number):,}"
    return f"{number:,}"


def slugify_lang(lang: str) -> str:
    return {"zh-Hant": "zh-hant"}.get(lang, lang.lower())


def normalize_base_path(value: str | None) -> str:
    """서브패스 배포용 접두사. '' 또는 '/gmeta-hub' 형태로 정리합니다."""
    text = (value or "").strip()
    if not text or text == "/":
        return ""
    if "://" in text:
        die(f"base_path 는 경로만 넣으세요 (예: /gmeta-hub). 지금: {text!r}")
    if not text.startswith("/"):
        text = "/" + text
    return text.rstrip("/")


def build_id(paths: list[Path]) -> str:
    digest = hashlib.sha1()
    for path in sorted(paths):
        digest.update(str(path.relative_to(ROOT)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


# --------------------------------------------------------------------------- #
# 154-A: PR #274(149-A) 데이터 산출물 — 정적 빌드 복사·JSON 검증
# --------------------------------------------------------------------------- #
PR274_META_DATA_FILES: tuple[str, ...] = (
    "data/generated/meta-deltas.json",
    "data/lol/daily-honey-champs.json",
    "data/lol/synergy-counter-meta.json",
    "data/game-data/silver-palace/district-time-clues.json",
    "data/game-data/silver-palace/growth-roadmap-1-30.json",
    "data/games/arc-raiders/loadout-compare-v2.json",
)


def copy_pr274_meta_data(root: Path = ROOT, dist: Path = DIST,
                         files: tuple[str, ...] = PR274_META_DATA_FILES) -> dict:
    """PR #274(149-A) 데이터 산출물 6종을 JSON 검증 후 dist/<같은 경로> 로 복사한다.

    - 파일이 아직 없으면(PR #274 병합 전) 빌드를 멈추지 않고
      `[build] 안내: PR #274 데이터 대기 — <경로>` 만 남기고 통과한다.
    - 파일이 있으면 UTF-8 JSON 파싱(최상위 객체/배열) 검증에 성공한 것만 복사하고,
      손상된 JSON 이면 die() 로 빌드를 실패시킨다(해당 파일은 복사하지 않음).
    """
    copied: list[str] = []
    waiting: list[str] = []
    for rel in files:
        src = root / rel
        if not src.is_file():
            waiting.append(rel)
            print(f"[build] 안내: PR #274 데이터 대기 — {rel}")
            continue
        try:
            parsed = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            die(f"PR #274 데이터 JSON 검증 실패 — {rel}: {exc}")
            continue
        if not isinstance(parsed, (dict, list)):
            die(f"PR #274 데이터 JSON 검증 실패 — {rel}: 최상위가 객체/배열이 아닙니다")
        dst = dist / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied.append(rel)
    if copied:
        print(f"[build] 안내: PR #274 데이터 복사 — {len(copied)}/{len(files)}종 → dist/data/")
    return {"copied": copied, "waiting": waiting}


def copy_tft_items_json(root: Path = ROOT, dist: Path = DIST) -> bool:
    """213-C: TFT 아이템 계약(data/tft/items.json)을 JSON 검증 후 dist/tft/items.json 으로 복사."""
    src = root / "data" / "tft" / "items.json"
    tft_dir = dist / "tft"
    if not src.exists() or not tft_dir.is_dir():
        return False
    try:
        parsed = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        die(f"TFT 아이템 계약 JSON 검증 실패 — data/tft/items.json: {exc}")
        return False
    if not isinstance(parsed, dict):
        die("TFT 아이템 계약 JSON 검증 실패 — data/tft/items.json: 최상위가 객체가 아닙니다")
        return False
    dst = tft_dir / "items.json"
    shutil.copyfile(src, dst)
    print("[build] 안내: TFT 아이템 계약 복사 → dist/tft/items.json")
    return True


# --------------------------------------------------------------------------- #
# 214-A: LoL 증바람 SSOT JSON(data/lol/*.json) → dist/lol/ 정적 복사
# --------------------------------------------------------------------------- #
LOL_DATA_FILES: tuple[str, ...] = (
    "aram-augments.json",
    "aram-augment-scores.json",
    "champion-live-tier.json",
    "solo-snapshot.json",
    "duo-synergy.json",
    "synergy-counter-meta.json",
    "daily-honey-champs.json",
)


def copy_lol_data_json(root: Path = ROOT, dist: Path = DIST,
                       files: tuple[str, ...] = LOL_DATA_FILES) -> dict:
    """214-A: LoL 증바람 데이터 SSOT(data/lol/*.json)를 JSON 검증 후 dist/lol/<파일> 로 복사한다.

    - `dist/lol/` 이 없으면 만들고, 최상위 객체(JSON) 검증에 성공한 파일만 복사한다.
    - 손상된 JSON 이면 die() 로 빌드를 멈춘다(추정으로 넘기지 않음).
    - 파일이 아직 없으면 missing 에 정직하게 남기고 계속한다.
    """
    copied: list[str] = []
    missing: list[str] = []
    lol_dir = dist / "lol"
    for name in files:
        src = root / "data" / "lol" / name
        if not src.is_file():
            missing.append(name)
            continue
        try:
            parsed = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            die(f"LoL 데이터 JSON 검증 실패 — data/lol/{name}: {exc}")
            continue
        if not isinstance(parsed, dict):
            die(f"LoL 데이터 JSON 검증 실패 — data/lol/{name}: 최상위가 객체가 아닙니다")
            continue
        lol_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, lol_dir / name)
        copied.append(name)
    if copied:
        print(f"[build] 안내: LoL 데이터 복사 — {len(copied)}/{len(files)}종 → dist/lol/")
    return {"copied": copied, "missing": missing}


# --------------------------------------------------------------------------- #
# 217-A: ARC Raiders 스킬 트리 SSOT(data/games/arc-raiders/skill-tree.json) → dist/arc-raiders/ 정적 복사
# --------------------------------------------------------------------------- #
ARC_SKILL_DATA_FILES: tuple[str, ...] = (
    "skill-tree.json",
)


def copy_arc_skill_tree_json(root: Path = ROOT, dist: Path = DIST,
                             files: tuple[str, ...] = ARC_SKILL_DATA_FILES) -> dict:
    """217-A: ARC Raiders 스킬 트리 SSOT 를 JSON 검증 후 dist/arc-raiders/<파일> 로 복사한다.

    - `dist/arc-raiders/` 가 없으면 만든다.
    - 최상위 객체(JSON) 검증에 성공한 파일만 복사하고, 손상된 JSON 이면 die() 로 빌드를 멈춘다.
    - 파일이 아직 없으면 missing 에 정직하게 남기고 계속한다.
    """
    copied: list[str] = []
    missing: list[str] = []
    arc_dir = dist / "arc-raiders"
    for name in files:
        src = root / "data" / "games" / "arc-raiders" / name
        if not src.is_file():
            missing.append(name)
            continue
        try:
            parsed = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            die(f"ARC 데이터 JSON 검증 실패 — data/games/arc-raiders/{name}: {exc}")
            continue
        if not isinstance(parsed, dict):
            die(f"ARC 데이터 JSON 검증 실패 — data/games/arc-raiders/{name}: 최상위가 객체가 아닙니다")
            continue
        arc_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, arc_dir / name)
        copied.append(name)
    if copied:
        print(f"[build] 안내: ARC 스킬 트리 데이터 복사 — {len(copied)}/{len(files)}종 → dist/arc-raiders/")
    return {"copied": copied, "missing": missing}


# --------------------------------------------------------------------------- #
# 235-A: 메이플스토리 통합검색 사본(data/maplestory/maple-data.json) → dist/assets/data/maplestory/ 안전 복사
# --------------------------------------------------------------------------- #
MAPLE_DATA_REL = "data/maplestory/maple-data.json"
MAPLE_DATA_DIST_REL = "assets/data/maplestory/maple-data.json"


def copy_maple_data_json(root: Path = ROOT, dist: Path = DIST) -> dict:
    """235-A: data/maplestory/maple-data.json 을 JSON 검증 후 dist/assets/data/maplestory/ 로 복사한다.

    - 파일이 아직 없으면(사본 미생성) 빌드를 멈추지 않고 missing 으로 남기고 건너뛴다.
    - 최상위 객체(JSON) 검증에 성공한 파일만 복사하고, 손상된 JSON 이면 die() 로 빌드를 멈춘다.
    - copy_static() 이 dist/assets 를 통째로 다시 쓰므로 반드시 그 뒤에 호출한다.
    """
    src = root / MAPLE_DATA_REL
    if not src.is_file():
        print(f"[build] 안내: 메이플 데이터 사본 없음 — 건너뜀 ({MAPLE_DATA_REL})")
        return {"copied": False, "missing": True, "dist_rel": None}
    try:
        parsed = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        die(f"메이플 데이터 JSON 검증 실패 — {MAPLE_DATA_REL}: {exc}")
        return {"copied": False, "missing": False, "dist_rel": None}
    if not isinstance(parsed, dict):
        die(f"메이플 데이터 JSON 검증 실패 — {MAPLE_DATA_REL}: 최상위가 객체가 아닙니다")
        return {"copied": False, "missing": False, "dist_rel": None}
    dst = dist / MAPLE_DATA_DIST_REL
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    print(f"[build] 안내: 메이플 데이터 사본 복사 → dist/{MAPLE_DATA_DIST_REL}")
    return {"copied": True, "missing": False, "dist_rel": MAPLE_DATA_DIST_REL}


# --------------------------------------------------------------------------- #
# 246-A: TFT 실시간 메타 정적 폴백 — dist/assets/data/tft/live-meta.json · meta-deltas.json
# --------------------------------------------------------------------------- #
TFT_LIVE_META_REL = "data/generated/tft-live-meta.json"
TFT_LIVE_META_DIST_REL = "assets/data/tft/live-meta.json"
TFT_META_DELTAS_REL = "data/generated/meta-deltas.json"
TFT_META_DELTAS_DIST_REL = "assets/data/tft/meta-deltas.json"


def copy_tft_live_meta_json(root: Path = ROOT, dist: Path = DIST) -> dict:
    """246-A: TFT 실시간 메타 정적 폴백(live-meta.json)과 델타(meta-deltas.json)를 dist/assets/data/tft/ 로 복사한다.

    - API 장애·오프라인 시에도 /tft/ 화면이 같은 계약 스키마로 100% 동작하도록 하는 정적 폴백이다.
    - 원본이 없으면 빌드를 멈추지 않고 missing 으로 남기고 건너뛴다(JSON 손상이면 die).
    - 최상위 JSON 객체 검증에 성공한 파일만 복사한다.
    - copy_static() 이 dist/assets 를 통째로 다시 쓰므로 반드시 그 뒤에 호출한다.
    """
    copied: list[str] = []
    missing: list[str] = []
    for rel, dist_rel, label in (
        (TFT_LIVE_META_REL, TFT_LIVE_META_DIST_REL, "TFT 실시간 메타 정적 폴백"),
        (TFT_META_DELTAS_REL, TFT_META_DELTAS_DIST_REL, "TFT 메타 델타"),
    ):
        src = root / rel
        if not src.is_file():
            missing.append(rel)
            print(f"[build] 안내: {label} 없음 — 건너뜀 ({rel})")
            continue
        try:
            parsed = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            die(f"{label} JSON 검증 실패 — {rel}: {exc}")
            continue
        if not isinstance(parsed, dict):
            die(f"{label} JSON 검증 실패 — {rel}: 최상위가 객체가 아닙니다")
            continue
        dst = dist / dist_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied.append(dist_rel)
    if copied:
        print(f"[build] 안내: TFT 실시간 메타 정적 복사 — {len(copied)}/{len(copied) + len(missing)}종 → dist/assets/data/tft/")
    return {"copied": copied, "missing": missing}


# --------------------------------------------------------------------------- #
# 259-A: TFT 메타 SSOT(data/tft/meta.json) → dist/assets/data/tft/meta.json 정적 공개
# --------------------------------------------------------------------------- #
TFT_META_REL = "data/tft/meta.json"
TFT_META_DIST_REL = "assets/data/tft/meta.json"


def copy_tft_meta_json(root: Path = ROOT, dist: Path = DIST) -> dict:
    """259-A: data/tft/meta.json 을 JSON 검증 후 dist/assets/data/tft/meta.json 으로 복사한다.

    - 고정 공개 주소 https://tierq.pages.dev/assets/data/tft/meta.json 로 전 11덱 team_code·9개 SSOT 필드를 노출한다.
    - 235-A copy_maple_data_json 과 같은 패턴: 원본이 없으면 빌드를 멈추지 않고 missing 으로 남기고 건너뛴다.
    - 최상위 객체(JSON) 검증에 성공한 파일만 복사하고, 손상된 JSON 이면 die() 로 빌드를 멈춘다.
    - copy_static() 이 dist/assets 를 통째로 다시 쓰므로 반드시 그 뒤에 호출한다.
    """
    src = root / TFT_META_REL
    if not src.is_file():
        print(f"[build] 안내: TFT 메타 SSOT 없음 — 건너뜀 ({TFT_META_REL})")
        return {"copied": False, "missing": True, "dist_rel": None}
    try:
        parsed = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        die(f"TFT 메타 JSON 검증 실패 — {TFT_META_REL}: {exc}")
        return {"copied": False, "missing": False, "dist_rel": None}
    if not isinstance(parsed, dict):
        die(f"TFT 메타 JSON 검증 실패 — {TFT_META_REL}: 최상위가 객체가 아닙니다")
        return {"copied": False, "missing": False, "dist_rel": None}
    dst = dist / TFT_META_DIST_REL
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    print(f"[build] 안내: TFT 메타 SSOT 복사 → dist/{TFT_META_DIST_REL}")
    return {"copied": True, "missing": False, "dist_rel": TFT_META_DIST_REL}


# --------------------------------------------------------------------------- #
# 260-A: TFT 경량 메타(data/tft/meta.json → dist/assets/data/tft/meta-light.json)
# --------------------------------------------------------------------------- #
TFT_META_LIGHT_DIST_REL = "assets/data/tft/meta-light.json"
TFT_META_LIGHT_SCHEMA_VERSION = "1.0"
TFT_META_LIGHT_SSOT_FIELDS = (
    "playstyle", "difficulty", "when_to_play", "leveling_steps", "early_board",
    "mid_board", "item_alternatives", "positioning_tip", "recommended_augments",
)
TFT_META_LIGHT_STAT_KEYS = ("avg_place", "top4_rate", "win_rate", "pick_rate", "games")


def build_tft_meta_light(meta: dict) -> dict:
    """data/tft/meta.json → 모바일 카드/리스트 소비용 경량 메타를 결정론적으로 추린다.

    - 11덱 `team_code`·`team_code_status` · 9개 SSOT 필드는 원문 그대로(값이 없으면 null — 지어내지 않는다).
    - 카드/리스트 표시에 필요한 최소 필드(id·name·tier·tempo·carry·traits short_label·units·stats)만 싣는다.
    - 아이콘 URL·traits_meta 상세·sample_boards·audit·diff·sources 처럼 무거운 필드는 싣지 않는다.
    - 원본 146KB meta.json 은 그대로 유지되며 이 함수는 새 파일만 만든다(빌드 시각 등 비결정 값 없음).
    """
    decks_src = meta.get("decks")
    if not isinstance(decks_src, list) or not decks_src:
        raise ValueError("meta.decks[] 가 없습니다")
    decks: list[dict] = []
    for deck in decks_src:
        if not isinstance(deck, dict) or not deck.get("id"):
            raise ValueError("meta.decks[] 항목이 id 있는 객체가 아닙니다")
        stats = deck.get("stats") if isinstance(deck.get("stats"), dict) else {}
        light = {
            "id": deck.get("id"),
            "name": deck.get("name"),
            "tier": deck.get("tier"),
            "tempo": deck.get("tempo"),
            "carry": deck.get("carry"),
            "team_code": deck.get("team_code"),
            "team_code_status": deck.get("team_code_status"),
            "traits": [t.get("short_label") for t in (deck.get("traits_meta") or [])
                       if isinstance(t, dict) and t.get("short_label")],
            "units": [
                {"name": u.get("name"), "cost": u.get("cost"), "star": u.get("star"),
                 "items": list(u.get("items") or [])}
                for u in (deck.get("units") or []) if isinstance(u, dict)
            ],
            "stats": {key: stats.get(key) for key in TFT_META_LIGHT_STAT_KEYS},
        }
        for field in TFT_META_LIGHT_SSOT_FIELDS:
            light[field] = deck.get(field)  # 없으면 None — 자리만 두고 지어내지 않는다
        decks.append(light)
    team_code_set = next((d.get("team_code_set") for d in decks_src
                          if isinstance(d, dict) and d.get("team_code_set")), None)
    verified = sum(1 for d in decks
                   if d.get("team_code_status") == "verified" and isinstance(d.get("team_code"), str))
    return {
        "schema_version": TFT_META_LIGHT_SCHEMA_VERSION,
        "kind": "tft-meta-light",
        "game": "tft",
        "source": TFT_META_REL,
        "patch_version": meta.get("patch_version"),
        "augment_patch": meta.get("augment_patch"),
        "meta_checked": meta.get("meta_checked"),
        "updated_at": meta.get("updated_at"),
        "team_code_set": team_code_set,
        "counts": {"decks": len(decks), "team_code_verified": verified},
        "decks": decks,
    }


def copy_tft_meta_light_json(root: Path = ROOT, dist: Path = DIST) -> dict:
    """260-A: data/tft/meta.json 에서 경량 메타를 생성해 dist/assets/data/tft/meta-light.json 으로 쓴다.

    - 원본 meta.json(146KB)은 그대로 공개 경로에 남고, 모바일 카드/리스트는 이 경량본을 쓴다.
    - 원본이 없으면 빌드를 멈추지 않고 missing 으로 남기고 건너뛴다(copy_tft_meta_json 동일 패턴).
    - 손상된 JSON·decks 누락이면 die() 로 빌드를 멈춘다.
    - copy_static() 이 dist/assets 를 통째로 다시 쓰므로 반드시 그 뒤에 호출한다.
    """
    src = root / TFT_META_REL
    if not src.is_file():
        print(f"[build] 안내: TFT 경량 메타 원본 없음 — 건너뜀 ({TFT_META_REL})")
        return {"copied": False, "missing": True, "dist_rel": None}
    try:
        parsed = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        die(f"TFT 경량 메타 JSON 검증 실패 — {TFT_META_REL}: {exc}")
        return {"copied": False, "missing": False, "dist_rel": None}
    if not isinstance(parsed, dict):
        die(f"TFT 경량 메타 JSON 검증 실패 — {TFT_META_REL}: 최상위가 객체가 아닙니다")
        return {"copied": False, "missing": False, "dist_rel": None}
    try:
        light = build_tft_meta_light(parsed)
    except ValueError as exc:
        die(f"TFT 경량 메타 생성 실패 — {TFT_META_REL}: {exc}")
        return {"copied": False, "missing": False, "dist_rel": None}
    raw = (json.dumps(light, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    dst = dist / TFT_META_LIGHT_DIST_REL
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(raw)
    print(f"[build] 안내: TFT 경량 메타 생성 → dist/{TFT_META_LIGHT_DIST_REL} "
          f"({len(light['decks'])}덱 · {len(raw):,}B)")
    return {"copied": True, "missing": False, "dist_rel": TFT_META_LIGHT_DIST_REL,
            "bytes": len(raw), "decks": len(light["decks"]),
            "team_code_verified": light["counts"]["team_code_verified"]}


# --------------------------------------------------------------------------- #
# 다국어 문자열
# --------------------------------------------------------------------------- #
class Strings:
    """여러 문구 파일을 우선순위대로 합칩니다(뒤 파일이 앞 파일을 덮어씀)."""

    def __init__(self, payloads: list[dict], languages: list[str]):
        self.languages = languages
        self.raw: dict[str, dict] = {}
        for payload in payloads:
            self.raw.update(payload.get("strings", {}))

    def has(self, key: str) -> bool:
        return key in self.raw

    def get(self, key: str, lang: str) -> str:
        entry = self.raw.get(key)
        if entry is None:
            die(f"i18n 키가 없습니다: {key}")
        text = tr(entry, lang)
        if not text:
            die(f"i18n 번역이 비어 있습니다: {key} ({lang})")
        return text

    def raw_value(self, key: str, lang: str) -> str:
        if key not in RAW_STRING_KEYS:
            die(f"{key}는 raw 허용 목록에 없습니다.")
        return self.get(key, lang)

    def validate(self, label: str) -> list[str]:
        problems = []
        for key, entry in self.raw.items():
            if not isinstance(entry, dict):
                problems.append(f"{label}: {key} — 사전이 아님")
                continue
            for lang in self.languages:
                if not entry.get(lang):
                    problems.append(f"{label}: {key} — {lang} 번역 없음")
        return problems


# --------------------------------------------------------------------------- #
# 게임 (플러그인 단위)
# --------------------------------------------------------------------------- #
class Game:
    def __init__(self, entry: dict, platform_languages: list[str]):
        self.slug: str = entry["slug"]
        self.status: str = entry.get("status", "upcoming")
        self.order: int = entry.get("order", 99)
        self.modules: list[str] = list(entry.get("modules", ["home"]))
        self.theme: dict = entry.get("theme", {})
        self.keywords: list[str] = entry.get("search_keywords", [])
        self.dir = ROOT / entry["data_dir"]

        self.meta = load_json(self.dir / "game_meta.json", label=f"data/games/{self.slug}/game_meta.json")
        self.i18n_payload = load_json(self.dir / "i18n.json", optional=True)

        self.characters = load_json(self.dir / "characters.json", optional=True)
        self.locations = load_json(self.dir / "locations.json", optional=True)
        self.updates = load_json(self.dir / "updates.json", optional=True)
        self.home = load_json(self.dir / "home.json", optional=True)
        weapons_path = self.dir / "weapons.json"
        if weapons_path.exists():
            self.weapons = load_json(weapons_path)
            self.weapons_source = "weapons.json"
        else:
            self.weapons = load_json(self.dir / "weapons_sample.json", optional=True)
            self.weapons_source = "weapons_sample.json"

        self.S = Strings([self.i18n_payload], platform_languages)

        if not self.meta:
            die(f"data/games/{self.slug}/game_meta.json 이 비어 있습니다.")

    # ---- 표시값 ---- #
    def title(self, lang: str) -> str:
        return tr(self.meta.get("titles"), lang) or self.slug

    def title_en(self) -> str:
        return tr(self.meta.get("titles"), "en")

    def release_display(self, lang: str) -> str:
        display = self.meta.get("release_date_display")
        if display:
            return tr(display, lang)
        window = self.meta.get("release_window") or {}
        if window.get("year_start"):
            year = window["year_start"]
            if window.get("year_end") and window["year_end"] != year:
                return f"{year}–{window['year_end']}"
            return str(year)
        return ""

    def release_iso(self) -> str:
        return self.meta.get("release_date") or ""

    def genres(self, lang: str) -> str:
        out = []
        for genre in self.meta.get("genres", []):
            out.append(tr(genre.get("label"), lang) if isinstance(genre, dict) else str(genre))
        return ", ".join(g for g in out if g)

    def theme_value(self, key: str, fallback: str) -> str:
        return self.theme.get(key) or fallback

    def modules_active(self) -> list[str]:
        return ["home"] + [m for m in MODULES if m in self.modules]

    def has_weapons_data(self) -> bool:
        return bool(self.weapons.get("weapons"))

    # ---- 검증 ---- #
    def validate(self) -> list[str]:
        warnings: list[str] = []
        if self.status not in ("active", "upcoming"):
            die(f"{self.slug}: status 는 active 또는 upcoming 이어야 합니다 (지금: {self.status!r})")
        unknown = [m for m in self.modules if m not in ["home"] + MODULES]
        if unknown:
            die(f"{self.slug}: 알 수 없는 모듈 {unknown} — 사용 가능: home, {', '.join(MODULES)}")

        for module in MODULES:
            if module not in self.modules:
                continue
            if module == "calculator":
                if not self.has_weapons_data():
                    die(f"{self.slug}: calculator 모듈을 켰지만 data/games/{self.slug}/weapons(.json|_sample.json) 에 무기 데이터가 없습니다.")
                continue
            path = self.dir / PAGE_MODULE_FILE[module]
            if not path.exists():
                die(f"{self.slug}: {module} 모듈을 켰지만 {path.relative_to(ROOT)} 가 없습니다.")

        if self.meta.get("slug") and self.meta["slug"] != self.slug:
            die(f"{self.slug}: game_meta.json 의 slug({self.meta['slug']})가 registry와 다릅니다.")

        if self.status == "active":
            release = self.release_iso()
            if not release:
                die(f"{self.slug}: active 게임은 game_meta.release_date 가 필요합니다.")
            try:
                datetime.fromisoformat(release.replace("Z", "+00:00"))
            except ValueError:
                die(f"{self.slug}: release_date 형식이 올바르지 않습니다: {release!r}")

        for fact in self.meta.get("facts", []):
            if not fact.get("source_url"):
                warnings.append(f"{self.slug}: fact {fact.get('id')} — source_url 없음")
            if not fact.get("verified_at"):
                warnings.append(f"{self.slug}: fact {fact.get('id')} — verified_at 없음")

        legend = self.characters.get("status_legend", {})
        for person in self.characters.get("characters", []):
            if legend and person.get("status") not in legend:
                die(f"{self.slug}/characters.json: {person.get('id')} 의 status가 status_legend에 없습니다.")
            if not person.get("source_url"):
                warnings.append(f"{self.slug}: character {person.get('id')} — source_url 없음")

        for item in self.updates.get("items", []):
            url = str(item.get("url") or "")
            if not url:
                warnings.append(f"{self.slug}: update {item.get('id')} — url 없음")
            elif any(ch.isspace() or ord(ch) > 0x7E for ch in url):
                # 130-B: RSS <link> 로 나가는 URL 에 공백·비ASCII 문자가 남으면 깨진 링크가 된다.
                warnings.append(f"{self.slug}: update {item.get('id')} — URL 에 공백/비ASCII 문자(퍼센트 인코딩 필요)")

        for weapon in self.weapons.get("weapons", []):
            if not weapon.get("sample") and self.weapons_source == "weapons_sample.json":
                warnings.append(f"{self.slug}: weapon {weapon.get('id')} — sample 플래그 없음(샘플 파일)")

        problems = self.S.validate(f"data/games/{self.slug}/i18n.json")
        if problems:
            die("게임 문구 검증 실패:\n  - " + "\n  - ".join(problems[:20]))
        return warnings

    # ---- 검색 인덱스 ---- #
    def search_entries(self, lang: str, url_for, t) -> list[dict]:
        name = self.title(lang)
        status_label = t(f"badge.{self.status}", lang, self)
        keys = [name, self.title_en(), self.slug, self.meta.get("developer", ""),
                self.meta.get("publisher", "")] + self.keywords
        entries = [{
            "kind": "game",
            "cat": "game",
            "title": name,
            "sub": tr(self.meta.get("card", {}).get("summary"), lang) or t(f"status.{self.status}", lang, self),
            "url": url_for(lang, self, "home"),
            "badge": status_label,
            "keys": " ".join(k for k in keys if k),
        }]
        for module in MODULES:
            if module not in self.modules:
                continue
            entries.append({
                "kind": "page",
                "cat": PAGE_CAT.get(module, PAGE_CAT_FALLBACK),
                "title": f"{name} · {t(NAV_KEY[module], lang, self)}",
                "sub": t(f"{TOOL_KEY[module]}.desc", lang, self),
                "url": url_for(lang, self, module),
                "badge": t("search.kind.page", lang, self),
                "keys": " ".join(k for k in [name, t(NAV_KEY[module], lang, self),
                                             t(f"{TOOL_KEY[module]}.title", lang, self),
                                             module] + self.keywords if k),
            })
        for person in self.characters.get("characters", []):
            person_name = tr(person.get("name"), lang)
            entries.append({
                "kind": "character",
                "cat": "character",
                "title": person_name,
                "sub": tr(person.get("role"), lang),
                "url": url_for(lang, self, "characters") + f"#char-{person['id']}",
                "badge": t("search.kind.character", lang, self),
                "keys": " ".join(filter(None, [
                    person_name, tr(person.get("name"), "en"), tr(person.get("name"), "ko"),
                    tr(person.get("role"), lang), person.get("affiliation", ""),
                    tr(person.get("weapon"), lang), name,
                ])),
            })
        return entries


# --------------------------------------------------------------------------- #
# 가이드 (글 한 편 = JSON 파일 하나)
# --------------------------------------------------------------------------- #
class Guide:
    """data/guides/<slug>.json 하나를 읽어 한 편의 글로 다룹니다.

    새 글은 파일을 하나 더 넣고 다시 빌드하면 됩니다(코드 수정 없음).
    """

    def __init__(self, path: Path, languages: list[str], game_slugs: set[str]):
        self.path = path
        self.languages = languages
        label = f"data/guides/{path.name}"
        payload = load_json(path, label=label)
        if not isinstance(payload, dict) or not payload:
            die(f"{label}: 내용이 비어 있습니다.")
        self.data = payload
        self.slug = str(payload.get("slug") or "")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", self.slug):
            die(f"{label}: slug 는 소문자·숫자·하이픈만 쓸 수 있습니다 (지금: {self.slug!r})")
        if self.slug != path.stem:
            die(f"{label}: 파일 이름과 slug({self.slug})가 다릅니다.")
        self.game = payload.get("game") or None
        # 140-A D-10: 가이드 game 은 registry 게임 또는 독립 허브(EXTRA_APPS — lol·silver-palace 등) slug 를 쓸 수 있습니다.
        if self.game and self.game not in game_slugs and self.game not in EXTRA_APPS:
            die(f"{label}: game({self.game})이 registry.json 또는 EXTRA_APPS 에 없습니다.")
        self.published_at = str(payload.get("published_at") or "")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.published_at):
            die(f"{label}: published_at 은 YYYY-MM-DD 형식이어야 합니다.")
        self.updated_at = str(payload.get("updated_at") or self.published_at)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.updated_at):
            die(f"{label}: updated_at 은 YYYY-MM-DD 형식이어야 합니다.")
        self.tags = [str(t) for t in (payload.get("tags") or [])]
        self.sections = payload.get("sections") or []
        self.faq = payload.get("faq") or []
        self.sources = payload.get("sources") or []
        self._label = label

    # ---- 표시값 ---- #
    def title(self, lang: str) -> str:
        return multi(self.data.get("title"), lang, f"{self._label} title")

    def summary(self, lang: str) -> str:
        return multi(self.data.get("summary"), lang, f"{self._label} summary")

    def minutes(self, lang: str) -> int:
        return reading_minutes(self.body_texts(lang), lang)

    def body_texts(self, lang: str) -> list:
        """한 언어의 본문 글자 수를 세기 위한 문자열 목록."""
        raw: list = [self.data.get("title"), self.data.get("summary")]
        for section in self.sections:
            raw.append(section.get("title"))
            for block in section.get("blocks", []):
                raw.extend(block_texts(block))
        for item in self.faq:
            raw.append(item.get("q"))
            raw.append(item.get("a"))
        texts = []
        for value in raw:
            if isinstance(value, dict):
                texts.append(value.get(lang) or "")
            elif value:
                texts.append(str(value))
        return texts

    def search_blob(self, lang: str) -> str:
        return " ".join(filter(None, [self.title(lang), " ".join(self.tags),
                                     self.data.get("title", {}).get("en", "")]))

    # ---- 검증 ---- #
    def validate(self) -> list[str]:
        warnings: list[str] = []
        label = self._label
        for key in ("title", "summary"):
            if not isinstance(self.data.get(key), dict):
                die(f"{label}: {key} 는 {{ko,en,zh-Hant}} 사전이어야 합니다.")
            require_langs(self.data.get(key), self.languages, f"{label} {key}")
        if not self.sections:
            die(f"{label}: sections 가 비어 있습니다.")
        ids: set[str] = set()
        for index, section in enumerate(self.sections):
            where = f"{label} sections[{index}]"
            section_id = str(section.get("id") or "")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", section_id):
                die(f"{where}: id 는 소문자·숫자·하이픈만 쓸 수 있습니다 (지금: {section_id!r})")
            if section_id in ids:
                die(f"{where}: section id 중복 — {section_id}")
            ids.add(section_id)
            if not section.get("title"):
                die(f"{where}: title 이 없습니다.")
            require_langs(section.get("title"), self.languages, f"{where} title")
            blocks = section.get("blocks") or []
            if not blocks:
                die(f"{where}: blocks 가 비어 있습니다.")
            for block in blocks:
                for value in block_texts(block):
                    require_langs(value, self.languages, f"{where} block")
        for index, item in enumerate(self.faq):
            require_langs(item.get("q"), self.languages, f"{label} faq[{index}] q")
            require_langs(item.get("a"), self.languages, f"{label} faq[{index}] a")
        for index, source in enumerate(self.sources):
            if not source.get("url"):
                die(f"{label} sources[{index}]: url 이 없습니다.")
            if not source.get("verified_at"):
                warnings.append(f"{label} sources[{index}]: verified_at 없음")
        if not self.sources:
            warnings.append(f"{label}: sources 가 없습니다 — 근거 링크를 넣어 주세요.")
        return warnings


# --------------------------------------------------------------------------- #
# 278-A: 검색 스니펫 '표시 폭' 눈금 — 전각(한글·한자·가나)=2, 영문·숫자·기호=1.
#   277-A 감사(scripts/audit_seo_growth.py)의 80(하한)·200(상한)폭 기준과 같은 단위입니다.
# --------------------------------------------------------------------------- #
DESC_MIN_DISPLAY_WIDTH = 80
DESC_SENTENCE_END = ".!?…。！？"
DESC_SENTENCE_CLOSE = "”’\"'」』】）)]"
DESC_CJK_SENTENCE_END = "。！？"
DESC_TERMINAL_PUNCT = (".", "!", "?", "…", "。", "！", "？", "”", "’", "\"", "'",
                       "」", "』", "】", ")", "）", "]")
DESC_TRAILING_TRIM = ",;:·—–-、/（「『《〈([{“‘，：；・"


def _desc_has_han_only(text: str) -> bool:
    """278-A: 한자·가나 글(띄어쓰기로 단어가 나뉘지 않는 CJK) 문장이고 한글이 없는가."""
    has_cjk = any("\u3040" <= c <= "\u30ff" or "\u3400" <= c <= "\u4dbf" or "\u4e00" <= c <= "\u9fff"
                  for c in text)
    has_hangul = any("\uac00" <= c <= "\ud7a3" or "\u1100" <= c <= "\u11ff" for c in text)
    return has_cjk and not has_hangul


def _desc_cut_splits_word(left: str, right: str) -> bool:
    """278-A: 글자 경계가 영문 단어·한글 어절의 중간인가."""
    if left.isascii() and right.isascii() and left.isalnum() and right.isalnum():
        return True
    hangul_l = "\uac00" <= left <= "\ud7a3" or "\u1100" <= left <= "\u11ff"
    hangul_r = "\uac00" <= right <= "\ud7a3" or "\u1100" <= right <= "\u11ff"
    return hangul_l and hangul_r


# --------------------------------------------------------------------------- #
# 사이트
# --------------------------------------------------------------------------- #
class Site:
    def __init__(self, origin: str, base_path: str | None = None):
        self.config = load_json(ROOT / "config.json")
        # 093-B: 운영 측정값은 커밋하지 않고 배포 빌드 env로만 주입(빈 값=명시적 끔).
        _an = self.config.setdefault("analytics", {})
        if "NEXA_GA4_ID" in os.environ:
            _an["ga4_id"] = os.environ["NEXA_GA4_ID"].strip()
        if "NEXA_ANALYTICS_ENABLED" in os.environ:
            _an["enabled"] = os.environ["NEXA_ANALYTICS_ENABLED"].strip().lower() in {"1","true","yes"}
        elif is_cloudflare_pages_production():
            # 225-A: Cloudflare Pages 프로덕션(source) 빌드는 대시보드 env 없이도 기본 ON.
            _an["enabled"] = True
        if _an.get("enabled") is True and not str(_an.get("ga4_id") or "").strip() and is_cloudflare_pages_production():
            _an["ga4_id"] = PRODUCTION_DEFAULT_GA4_ID
        _vf = self.config.setdefault("verification", {})
        # 빈 env 값은 config.json 의 네이버 소유확인 값을 지우지 않습니다(secret 미설정 빌드 보호).
        _naver_env = os.environ.get("NEXA_NAVER_SITE_VERIFICATION")
        if _naver_env is not None and _naver_env.strip():
            _vf["naver"] = _naver_env.strip()
        if _an.get("enabled") is True and "NEXA_ANALYTICS_ENABLED" in os.environ:
            if not GA4_ID_RE.fullmatch(str(_an.get("ga4_id") or "").strip().upper()):
                die("NEXA_ANALYTICS_ENABLED=true 인데 GA4 측정 ID가 없거나 형식이 아닙니다.")
        self.registry = load_json(ROOT / self.config.get("registry_path", "data/registry.json"))
        self.languages: list[str] = self.config.get("languages", ["ko", "en", "zh-Hant"])
        self.default_lang: str = self.config.get("default_language", "en")
        self.slugs: dict[str, str] = self.config.get("lang_slugs", {})
        self.site_name = self.config.get("site_name", "NEXA")
        self.origin = origin.rstrip("/")
        self.base_path = normalize_base_path(
            base_path if base_path is not None else
            (os.environ["SITE_BASE_PATH"] if "SITE_BASE_PATH" in os.environ
             else self.config.get("base_path"))
        )
        self.contact_email = (self.config.get("contact_email") or "").strip()
        # P1-5: 독립 허브 호스트 가드 치환에 쓰는 운영 호스트 — config.json site_origin 에서 파생합니다.
        self.prod_host = origin_hostname(str(self.config.get("site_origin") or self.origin))
        # 091-A: GA4 도 같은 운영 호스트에서만 — 로컬·미리보기·테스트 주소에서는 로더·수집 0건.
        self.analytics_prod_host = origin_hostname(str(self.config.get("site_origin") or self.origin))
        # 246-A: build_date 기본값을 UTC → KST(UTC+9)로 전환(066-G DateModified↔sitemap lastmod 타임존 불일치 영구 해소).
        #   한국 시간 자정~09:00 사이에 UTC 날짜가 하루 뒤처져 “오늘 날짜” 데이터가 build_date 보다 미래가 되던 문제.
        #   코드 내부 비교(_real_lastmod = min(max(날짜), build_date))는 날짜 문자열(YYYY-MM-DD) 비교이므로 KST 기준일과
        #   같은 타임존의 데이터 기준일을 쓴다. BUILD_DATE 환경변수는 그대로 최우선.
        self.build_date = os.environ.get("BUILD_DATE") or datetime.now(
            timezone(timedelta(hours=9))).strftime("%Y-%m-%d")
        # 220-A: sitemap lastmod·JSON-LD 신선도 — 선언 갱신일 외에 실제 데이터 기준일
        # (patch-pipeline checked_at · data/ 파일의 checked_at/updated)을 함께 봅니다.
        self.patch_pipeline = load_json(DATA / "patch-pipeline.json", optional=True)
        self._fresh_date_cache: dict[tuple[str, ...], list[str]] = {}

        self.platform_payload = brandify(load_json(DATA / "i18n.json"), self.site_name)
        self.P = Strings([self.platform_payload], self.languages)

        entries = self.registry.get("games", [])
        if not entries:
            die("data/registry.json 에 게임이 하나도 없습니다.")
        self.games: list[Game] = [Game(e, self.languages) for e in entries]
        seen: set[str] = set()
        for game in self.games:
            if game.slug in seen:
                die(f"registry.json: slug 중복 — {game.slug}")
            seen.add(game.slug)
        self.games.sort(key=lambda g: g.order)
        self.default_game = self.registry.get("default_game") or self.games[0].slug
        if self.default_game not in seen:
            die(f"registry.json: default_game({self.default_game})이 등록된 게임이 아닙니다.")
        self.by_slug = {g.slug: g for g in self.games}

        # 장르 묶음 — 상단 '전체 게임' 드롭다운과 홈 장르 필터가 이 한 목록을 같이 씁니다.
        self.genres_data = load_json(DATA / "genres.json", label="data/genres.json")
        self.genre_groups = self.resolve_genres()
        self.genre_of = {item["slug"]: group["id"]
                         for group in self.genre_groups for item in group["items"]
                         if item["kind"] == "game"}
        self.nav_quick = self.resolve_nav_quick()

        self.pages_data = brandify(load_json(DATA / "pages.json", label="data/pages.json"), self.site_name)
        # site/extra/ 독립 허브의 검색·표시 메타 (없으면 EXTRA_APPS 값으로 최소 정보만 만듭니다)
        # 147-A: data/apps.json `pending_apps` 는 예약 허브가 가드 통과로 EXTRA_APPS 에 편입된 뒤에만 합칩니다.
        #   (편입 전에는 self.apps_meta 에 넣지 않아 기존 허브 목록·해시 테스트·검색 색인이 그대로 유지됩니다.)
        apps_payload = load_json(DATA / "apps.json", optional=True)
        apps_merged: dict = dict(apps_payload.get("apps") or {})
        for pending_slug, pending_meta in (apps_payload.get("pending_apps") or {}).items():
            if pending_slug in EXTRA_APPS and pending_slug not in apps_merged and isinstance(pending_meta, dict):
                apps_merged[pending_slug] = pending_meta
        self.apps_meta: dict = brandify(apps_merged, self.site_name)
        # P1-5: 출처 라벨 대조표도 site_name 과 같은 브랜드 단어를 씁니다 — 키·값 모두 brandify 해야
        #   가이드 sources[].label(brandify 된 값)과 정확히 일치해 en/zh 대조가 유지됩니다.
        raw_source_labels = load_json(DATA / "source-labels.json", optional=True).get("labels") or {}
        self.source_labels = {brandify(k, self.site_name): brandify(v, self.site_name)
                              for k, v in raw_source_labels.items()}
        # 061-A 검색 유입: 독립 허브 관련 링크·FAQ 단일 소스(data/seo-related.json).
        self.seo_related = brandify(load_json(DATA / "seo-related.json", label="data/seo-related.json"), self.site_name)
        for slug in self.seo_related.get("codes_for") or []:
            if slug not in EXTRA_APPS:
                die(f"data/seo-related.json codes_for: {slug} 는 EXTRA_APPS 에 없는 허브입니다.")
        for slug, faq in (self.seo_related.get("faq") or {}).items():
            if slug not in EXTRA_APPS:
                die(f"data/seo-related.json faq: {slug} 는 EXTRA_APPS 에 없는 허브입니다.")
            if not faq or any(not str(i.get("q") or "").strip() or not str(i.get("a") or "").strip()
                              for i in faq):
                die(f"data/seo-related.json faq.{slug}: q/a 가 빈 항목이 있습니다.")
        # P1-5: 데이터 문구의 브랜드 단어를 site_name 으로 맞춥니다(기본 NEXA 면 무변경).
        if self.site_name != "NEXA":
            for game in self.games:
                game.meta = brandify(game.meta, self.site_name)
                game.home = brandify(game.home, self.site_name)
                game.characters = brandify(game.characters, self.site_name)
                game.weapons = brandify(game.weapons, self.site_name)
                game.locations = brandify(game.locations, self.site_name)
                game.updates = brandify(game.updates, self.site_name)
                game.i18n_payload = brandify(game.i18n_payload, self.site_name)
                game.S = Strings([game.i18n_payload], self.languages)
        self.guides: list[Guide] = []
        if GUIDES_DIR.exists():
            for path in sorted(GUIDES_DIR.glob("*.json")):
                guide = Guide(path, self.languages, set(self.by_slug))
                if self.site_name != "NEXA":
                    guide.data = brandify(guide.data, self.site_name)
                    guide.sections = guide.data.get("sections") or []
                    guide.faq = guide.data.get("faq") or []
                    guide.sources = guide.data.get("sources") or []
                    guide.tags = [str(t) for t in (guide.data.get("tags") or [])]
                self.guides.append(guide)
        guide_slugs: set[str] = set()
        for guide in self.guides:
            if guide.slug in guide_slugs:
                die(f"data/guides: slug 중복 — {guide.slug}")
            guide_slugs.add(guide.slug)
        self.guides.sort(key=lambda g: (g.published_at, g.slug), reverse=True)

        # P1-2/P1-4: 게임별 도구의 독립 URL 선언(data/tool-pages.json). published 항목만 페이지·sitemap·색인에 반영합니다.
        # NEXA_TOOL_PAGES_FILE 은 구조 테스트가 더미 선언을 넣어 볼 때만 쓰는 선택 덮어쓰기입니다.
        tp_override = os.environ.get("NEXA_TOOL_PAGES_FILE")
        if tp_override:
            self.tool_pages_raw = load_json(Path(tp_override), label=tp_override)
        else:
            self.tool_pages_raw = load_json(DATA / "tool-pages.json", optional=True) or {}
        self.tool_content_renderers: dict = {}
        self._tool_content_cache: dict = {}
        self.tool_pages: list[dict] = self.resolve_tool_pages(self.tool_pages_raw)
        maybe_register_coupon_pages(self)

        assets = list((SITE / "static").rglob("*")) + list(DATA.rglob("*.json")) + [ROOT / "config.json"]
        self.build_id = build_id([p for p in assets if p.is_file()])
        self.template = (SITE / "templates" / "base.html").read_text(encoding="utf-8")
        self.warnings: list[str] = []

    # ---------------- 경로 ---------------- #
    def slug(self, lang: str) -> str:
        return self.slugs.get(lang, slugify_lang(lang))

    def site_url(self, lang: str, path: str = "") -> str:
        """언어 루트 기준 내부 주소. base_path(서브패스 배포)를 앞에 붙입니다."""
        return f"{self.base_path}/{self.slug(lang)}/{path}"

    def url(self, lang: str, game: Game | None, page: str) -> str:
        if page == "hub" or game is None:
            return self.site_url(lang)
        return self.site_url(lang, f"{game.slug}/" + PAGES[page])

    def static_url(self, lang: str, page_id: str) -> str:
        return self.site_url(lang, STATIC_PAGES[page_id])

    def guide_url(self, lang: str, guide: Guide) -> str:
        return self.site_url(lang, f"guides/{guide.slug}/")

    def asset_url(self, path: str) -> str:
        return f"{self.base_path}/{path.lstrip('/')}"

    def og_image_path(self, slug: str = "") -> str:
        """OG 대표 이미지 경로 — 타이틀 카드가 있으면 그 카드, 없으면 공용 이미지.

        073-F: 전 페이지가 공용 한 장이면 카카오·디스코드·검색 미리보기에서
        게임 구분이 안 됩니다. 카드 파일이 실제로 있을 때만 쓰고, 없으면
        공용 이미지로 물러나 깨진 미리보기를 만들지 않습니다.
        config.json 이 예전 기본값이면 새 기본값(og-default.png)을 씁니다.
        """
        # 카드 원본은 바이너리 push 불가로 base64 번들에 보관(copy_static이 풂).
        try:
            import share_assets_data as _share
            _has_card = f"img/og/{slug}.jpg" in _share.ASSETS
        except Exception:
            _has_card = False
        if slug and (_has_card or (SITE / "static" / "img" / "og" / f"{slug}.jpg").exists()):
            return f"{OG_CARD_DIR}/{slug}.jpg"
        configured = str(self.config.get("og_image_path") or "").strip()
        if configured in OG_IMAGE_LEGACY:
            return OG_IMAGE_DEFAULT
        return configured if configured.startswith("/") else "/" + configured

    def og_image_url(self, slug: str = "") -> str:
        return f"{self.origin}{self.asset_url(self.og_image_path(slug))}"

    def rss_url(self, lang: str) -> str:
        """073-F: 언어별 RSS 주소. 루트 /feed.xml 은 기본 언어판 호환용으로 유지."""
        return f"{self.base_path}/{self.slug(lang)}/feed.xml"

    def logo_url(self) -> str:
        """조직 로고(정사각) — OG 카드(1200×630)를 로고로 쓰면 검색 결과에서 잘립니다."""
        return f"{self.origin}{self.asset_url(APPLE_TOUCH_ICON_PATH)}"

    def url_by_lang(self, build) -> dict[str, str]:
        return {lang: build(lang) for lang in self.languages}

    def abs_url(self, lang: str, game: Game | None, page: str) -> str:
        return f"{self.origin}{self.url(lang, game, page)}"

    # ---------------- 장르 묶음 ---------------- #
    def resolve_genres(self) -> list[dict]:
        """data/genres.json 을 게임 객체로 풀어 둡니다. 빠지거나 겹친 게임은 빌드를 멈춥니다."""
        data = self.genres_data
        soon_map = data.get("soon") or {}
        groups: list[dict] = []
        placed: dict[str, str] = {}
        for entry in data.get("genres") or []:
            genre_id = str(entry.get("id") or "")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", genre_id):
                die(f"data/genres.json: genre id 는 소문자·숫자·하이픈으로 지정하세요 (지금: {genre_id!r})")
            items: list[dict] = []
            for raw in entry.get("games") or []:
                if raw.get("slug"):
                    slug = str(raw["slug"])
                    game = self.by_slug.get(slug)
                    if game is None and slug not in EXTRA_APPS:
                        die(f"data/genres.json: 등록되지 않은 게임 {slug} — registry 또는 EXTRA_APPS 에 먼저 등록하세요.")
                    if slug in placed:
                        die(f"data/genres.json: {slug} 가 {placed[slug]} 와 {genre_id} 두 장르에 있습니다.")
                    placed[slug] = genre_id
                    items.append({"kind": "game", "slug": slug, "genre": genre_id, "game": game})
                elif raw.get("soon"):
                    key = str(raw["soon"])
                    meta = soon_map.get(key) or {}
                    if not meta.get("name_key"):
                        die(f"data/genres.json: soon.{key} 에 name_key 가 없습니다.")
                    items.append({"kind": "soon", "slug": key, "genre": genre_id, "meta": meta})
                else:
                    die(f"data/genres.json: genres.{genre_id} 의 games 항목에는 slug 또는 soon 이 필요합니다.")
            groups.append({"id": genre_id, "items": items})
        if not groups:
            die("data/genres.json: genres 배열이 비어 있습니다.")
        missing = [slug for slug in list(self.by_slug) + list(EXTRA_APPS) if slug not in placed]
        if missing:
            die(f"data/genres.json: 장르가 정해지지 않은 게임 {', '.join(missing)}")
        return groups

    def resolve_nav_quick(self) -> list[dict]:
        """상단에 고정으로 남길 바로가기 — data/genres.json 의 nav_quick.

        계획서(#06)에 따라 개별 게임 대신 플랫폼 도구(my·codes·calendar·feed)를 둡니다.
        icon 은 화면에만 보이는 글자입니다(aria-hidden).
        """
        quick = []
        for raw in self.genres_data.get("nav_quick") or []:
            slug = str(raw.get("slug") or "")
            if slug not in self.by_slug and slug not in EXTRA_APPS:
                die(f"data/genres.json: nav_quick 의 {slug} 는 등록된 게임이 아닙니다.")
            key = str(raw.get("label_key") or "")
            if not key:
                die(f"data/genres.json: nav_quick 의 {slug} 에 label_key 가 없습니다.")
            quick.append({"slug": slug, "label_key": key, "icon": str(raw.get("icon") or "")})
        return quick

    def genre_items(self) -> list[dict]:
        return [item for group in self.genre_groups for item in group["items"]]

    def soon_items(self) -> list[dict]:
        return [item for item in self.genre_items() if item["kind"] == "soon"]

    def game_href(self, lang: str, slug: str) -> str:
        """게임 홈 주소 — 독립 허브(site/extra/)는 언어 없는 루트 주소를 씁니다."""
        if slug in EXTRA_APPS:
            return self.extra_app_href(slug)
        return self.url(lang, self.by_slug[slug], "home")

    def game_nav_label(self, lang: str, slug: str) -> str:
        if slug in EXTRA_APPS:
            return self.P.get(EXTRA_APPS[slug].get("label_key", f"nav.{slug}"), lang)
        key = f"nav.{slug.replace('-', '')}"
        return self.P.get(key, lang) if self.P.has(key) else self.by_slug[slug].title(lang)

    def genre_label(self, genre_id: str, lang: str) -> str:
        return self.P.get(f"genre.{genre_id}", lang)
    def genre_sub(self, genre_id: str, lang: str) -> str:
        return self.P.get(f"genre.{genre_id}.sub", lang)

    # ---------------- 독립 허브 메타 (data/apps.json) ---------------- #
    def app_meta(self, slug: str) -> dict:
        return self.apps_meta.get(slug) or {}

    def app_label(self, slug: str, lang: str) -> str:
        """상단 네비·카드에 쓰는 이름 — data/apps.json 의 name 이 있으면 그것을 씁니다."""
        name = self.app_meta(slug).get("name")
        if isinstance(name, dict) and tr(name, lang):
            return tr(name, lang)
        return self.P.get(EXTRA_APPS[slug].get("label_key", f"nav.{slug}"), lang)

    def app_name_en(self, slug: str) -> str:
        name = self.app_meta(slug).get("name")
        if isinstance(name, dict) and name.get("en"):
            return str(name["en"])
        return brandify(EXTRA_APPS[slug].get("title_en", ""), self.site_name)

    def app_accent(self, slug: str) -> str:
        return EXTRA_APPS[slug].get("accent", "#d9b779")

    def cover_url(self, slug: str) -> str:
        """게임별 대표 이미지 — site/static/img/games/<slug>.webp 가 있을 때만."""
        if (SITE / "static" / COVER_DIR / f"{slug}.webp").is_file():
            return self.asset_url(f"/assets/{COVER_DIR}/{slug}.webp")
        return ""

    # ---- 상태(게임 ≠ 데이터) ---- #
    def _days_since(self, value: str) -> int | None:
        """기준일에서 오늘(빌드 날짜)까지 지난 일수. 날짜가 아니면 None."""
        text = str(value or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return None
        try:
            then = datetime.strptime(text, "%Y-%m-%d").date()
            today = datetime.strptime(str(self.build_date)[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
        return (today - then).days

    def game_states(self, game: Game) -> tuple[str, str]:
        """(게임 상태, 데이터 상태). game_meta.states 를 먼저 보고, 없으면 발매일·모듈로 정합니다."""
        states = game.meta.get("states") or {}
        game_state = states.get("game")
        if game_state not in STATE_GAME_VALUES:
            release = game.release_iso()
            if game.status == "active" and release:
                days = self._days_since(release)
                if days is not None and days >= 0:
                    game_state = "live"
                elif (game.meta.get("preregistration") or {}).get("status") == "confirmed":
                    game_state = "prereg"
                else:
                    game_state = "upcoming"
            else:
                game_state = "upcoming"
        data_state = states.get("data")
        if data_state not in STATE_DATA_VALUES:
            data_state = "live" if any(m in game.modules for m in MODULES) else "preview"
        return game_state, data_state

    def app_states(self, slug: str) -> tuple[str, str]:
        states = self.app_meta(slug).get("states") or {}
        game_state = states.get("game") if states.get("game") in STATE_GAME_VALUES else "live"
        data_state = states.get("data") if states.get("data") in STATE_DATA_VALUES else "live"
        return game_state, data_state

    def app_state_text(self, slug: str, lang: str) -> str:
        """검색 결과 부제용 상태 두 값 — 플랫폼 도구는 도구 전용 라벨을 씁니다."""
        game_state, data_state = self.app_states(slug)
        if slug in PLATFORM_TOOLS:
            return (f'{self._tool_state_text("state.tool", game_state, "state.game", lang)} · '
                    f'{self._tool_state_text("state.tool.data", data_state, "state.data", lang)}')
        return (f'{self.P.get("state.game." + game_state, lang)} · '
                f'{self.P.get("state.data." + data_state, lang)}')

    def _tool_state_text(self, key_prefix: str, value: str, fallback_prefix: str, lang: str) -> str:
        """도구 전용 상태 문구가 있으면 그것을, 없으면 게임 상태 문구를 그대로 씁니다."""
        key = f"{key_prefix}.{value}"
        return self.P.get(key if self.P.has(key) else f"{fallback_prefix}.{value}", lang)

    def state_pair(self, game_state: str, data_state: str, lang: str, *, cls: str = "",
                   tool: bool = False) -> str:
        """게임 상태와 데이터 상태를 라벨과 함께 따로 보여 줍니다(카드·출시 일정·상세가 같은 값 사용).

        tool=True 는 플랫폼 도구(codes·calendar·my) 카드용 — '게임 상태 · 정식 출시' 대신
        '도구 · 상시 운영' / '데이터 · 실시간·정기 갱신' 으로 적습니다.
        """
        if tool:
            cells = (
                ("game", game_state, self.P.get("state.label.tool", lang),
                 self._tool_state_text("state.tool", game_state, "state.game", lang)),
                ("data", data_state, self.P.get("state.label.data", lang),
                 self._tool_state_text("state.tool.data", data_state, "state.data", lang)),
            )
        else:
            cells = (
                ("game", game_state, self.P.get("state.label.game", lang), self.P.get(f"state.game.{game_state}", lang)),
                ("data", data_state, self.P.get("state.label.data", lang), self.P.get(f"state.data.{data_state}", lang)),
            )
        body = "".join(
            f'<span class="state-chip" data-state="{esc(value)}" data-kind="{kind}">'
            f'<i>{esc(label)}</i><b>{esc(text)}</b></span>'
            for kind, value, label, text in cells
        )
        return f'<span class="state-pair{" " + cls if cls else ""}">{body}</span>'

    def card_badge(self, since: str, updated: str) -> str:
        """NEW / UPDATED 배지 — 공개 직후는 NEW, 최근에 데이터를 손봤으면 UPDATED."""
        days_new = self._days_since(since)
        if days_new is not None and 0 <= days_new <= NEW_WINDOW_DAYS:
            return "new"
        days_upd = self._days_since(updated)
        if days_upd is not None and 0 <= days_upd <= UPDATED_WINDOW_DAYS:
            return "updated"
        return ""

    def game_badge(self, game: Game) -> str:
        return self.card_badge(game.release_iso(), str(game.meta.get("updated_at") or ""))

    def app_badge(self, slug: str) -> str:
        meta = self.app_meta(slug)
        return self.card_badge(str(meta.get("since") or ""), str(meta.get("updated") or ""))

    def badge_tag(self, kind: str, lang: str) -> str:
        if not kind:
            return ""
        return f'<span class="card-badge card-badge--{esc(kind)}">{esc(self.P.get("badge." + kind, lang))}</span>'

    def t(self, key: str, lang: str, game: Game | None = None) -> str:
        if game is not None and game.S.has(key):
            return game.S.get(key, lang)
        return self.P.get(key, lang)

    def source_label(self, label, lang: str) -> str:
        """가이드 출처 라벨 — 한국어 문자열이면 en/zh 대조표를 거쳐 보여 줍니다."""
        text = label if isinstance(label, str) else tr(label, lang)
        if lang == "ko":
            return text
        mapped = self.source_labels.get(text)
        if mapped:
            return tr(mapped, lang) or text
        return text

    def t_opt(self, key: str, lang: str, game: Game | None = None) -> str | None:
        if game is not None and game.S.has(key):
            return game.S.get(key, lang)
        if self.P.has(key):
            return self.P.get(key, lang)
        return None

    # ---------------- 검증 ---------------- #
    def validate(self) -> None:
        problems = self.P.validate("data/i18n.json")
        if problems:
            die("플랫폼 문구 검증 실패:\n  - " + "\n  - ".join(problems[:20]))
        for lang in self.languages:
            if lang not in self.slugs:
                die(f"config.json: lang_slugs 에 {lang} 이 없습니다.")
        if self.default_lang not in self.languages:
            die("config.json: default_language 가 languages 안에 없습니다.")
        for game in self.games:
            self.warnings.extend(game.validate())
        self.validate_policy_pages()
        self.validate_genres()
        for guide in self.guides:
            self.warnings.extend(guide.validate())

    def validate_genres(self) -> None:
        """장르 이름·부제·순차 오픈 이름·네비 라벨이 3개 언어로 모두 있는지 확인합니다."""
        for group in self.genre_groups:
            for key in (f"genre.{group['id']}", f"genre.{group['id']}.sub"):
                if not self.P.has(key):
                    die(f"data/genres.json: data/i18n.json 에 {key} 가 없습니다.")
            for item in group["items"]:
                if item["kind"] == "soon" and not self.P.has(item["meta"]["name_key"]):
                    die(f"data/genres.json: data/i18n.json 에 {item['meta']['name_key']} 가 없습니다.")
        for key in ("nav.all_games", "nav.all_by_genre", "genre.all", "genre.label",
                    "genre.view_all", "badge.soon", "hub.soon.note", "hub.soon.desc"):
            if not self.P.has(key):
                die(f"data/i18n.json 에 {key} 가 없습니다.")
        for item in self.nav_quick:
            if not self.P.has(item["label_key"]):
                die(f"data/i18n.json 에 nav_quick 라벨 {item['label_key']} 가 없습니다.")

    def validate_policy_pages(self) -> None:
        """애드센스 심사를 위해 항상 있어야 하는 페이지(소개·문의·개인정보·약관)."""
        pages = self.pages_data.get("pages") or {}
        for page_id in ("about", "contact", "privacy", "terms"):
            entry = pages.get(page_id)
            if not entry:
                die(f"data/pages.json: pages.{page_id} 가 없습니다.")
            label = f"data/pages.json pages.{page_id}"
            for key in ("title", "description", "summary"):
                if not entry.get(key):
                    die(f"{label}: {key} 가 없습니다.")
                require_langs(entry.get(key), self.languages, f"{label} {key}")
            sections = entry.get("sections") or []
            if not sections:
                die(f"{label}: sections 가 비어 있습니다.")
            ids: set[str] = set()
            for index, section in enumerate(sections):
                where = f"{label} sections[{index}]"
                section_id = str(section.get("id") or "")
                if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", section_id):
                    die(f"{where}: id 를 소문자·숫자·하이픈으로 지정하세요 (지금: {section_id!r})")
                if section_id in ids:
                    die(f"{where}: section id 중복 — {section_id}")
                ids.add(section_id)
                require_langs(section.get("title"), self.languages, f"{where} title")
                blocks = section.get("blocks") or []
                if not blocks:
                    die(f"{where}: blocks 가 비어 있습니다.")
                for block in blocks:
                    for value in block_texts(block):
                        require_langs(value, self.languages, f"{where} block")
        if "{email}" in json.dumps(self.pages_data, ensure_ascii=False) and not self.contact_email:
            die("data/pages.json 이 {email} 자리표시자를 쓰지만 config.json 의 contact_email 이 비어 있습니다.")

    # ---------------- 공통 조각 ---------------- #
    # 게임 링크의 순서·묶음은 data/genres.json 한 곳에서 정합니다.
    # site/extra/ 독립 허브도 build_extra() 가 같은 nav() 결과를 받아 씁니다.

    def switcher_badge(self, slug: str, lang: str) -> tuple[str, str]:
        """122-B: 스위처 상태 배지 단일 규칙 — live+live=LIVE, live+preview=BETA, 그 외=예정."""
        if slug in EXTRA_APPS:
            game_state, data_state = self.app_states(slug)
        elif slug in self.by_slug:
            game_state, data_state = self.game_states(self.by_slug[slug])
        else:
            game_state, data_state = "upcoming", "preview"
        if game_state == "live" and data_state == "live":
            return "live", "LIVE"
        if game_state == "live":
            return "beta", "BETA"
        return "planned", {"ko": "예정", "en": "SOON", "zh-Hant": "預定"}.get(lang, "SOON")

    def nav(self, lang: str, page: str, game: Game | None = None) -> str:
        """상단 탐색 — 게임 목록 · '전체 게임' 장르 드롭다운 · 핵심 허브 · 가이드/소개.

        게임이 12종을 넘어도 헤더 한 줄이 넘치지 않도록, 개별 게임 링크는 드롭다운 안에서
        장르별로 묶습니다. base.html 페이지와 site/extra/ 독립 허브가 이 함수 하나를 같이 씁니다.
        """
        hub_url = self.url(lang, None, "hub")
        current_slug = game.slug if game is not None else (page if page in EXTRA_APPS else None)
        quick_slugs = [item["slug"] for item in self.nav_quick]
        total = len(self.genre_items())

        columns = []
        for group in self.genre_groups:
            genre_id = group["id"]
            rows = []
            for item in group["items"]:
                if item["kind"] == "game":
                    current = ' aria-current="page"' if item["slug"] == current_slug else ""
                    kind, label = self.switcher_badge(item["slug"], lang)
                    rows.append(f'<li><a href="{self.game_href(lang, item["slug"])}"{current} '
                                f'data-component="GameSwitcherItem" data-state-kind="{kind}">'
                                f'<span class="nx-switcher-name">{esc(self.game_nav_label(lang, item["slug"]))}</span>'
                                f'<span class="nx-state-badge nx-state-badge--{kind}">{esc(label)}</span></a></li>')
                else:
                    rows.append(f'<li><span class="nx-mega-soon" data-component="GameSwitcherItem" data-state-kind="planned">'
                                f'<span class="nx-switcher-name">{esc(self.P.get(item["meta"]["name_key"], lang))}</span>'
                                f'<span class="nx-state-badge nx-state-badge--planned">{esc(self.switcher_badge("", lang)[1])}</span></span></li>')
            # 074-E: 홈 카테고리 탭(전체·오픈월드 RPG·전략·배틀·슈터·출시 예정)에 맞춰 전체 보기 링크를 보냅니다.
            # 탭이 없는 묶음(로그라이크)은 전체 게임(#games), 도구는 인기 도구(#tools)로 보냅니다.
            if genre_id in ("rpg", "battle", "shooter"):
                view_all_href = f"{hub_url}?genre={genre_id}#games"
            elif genre_id == "tools":
                view_all_href = f"{hub_url}#tools"
            else:
                view_all_href = f"{hub_url}#games"
            rows.append(f'<li><a class="nx-mega-all" href="{view_all_href}">'
                        f'{esc(self.P.get("genre.view_all", lang))} →</a></li>')
            columns.append(
                '<details class="nx-mega-col" open>'
                f'<summary class="nx-mega-head"><span>{esc(self.genre_label(genre_id, lang))}</span>'
                f'<small>{esc(self.genre_sub(genre_id, lang))}</small></summary>'
                f'<ul class="nx-mega-list">{"".join(rows)}</ul></details>'
            )

        mega_current = " is-current" if current_slug and current_slug not in quick_slugs else ""
        mega = (
            '<div class="nx-mega" data-nx-mega data-component="GameSwitcherMenu">'
            f'<button class="nx-mega-btn{mega_current}" type="button" data-nx-mega-btn '
            'aria-expanded="false" aria-controls="nx-mega-panel">'
            f'<span>{esc(self.P.get("nav.all_games", lang))}</span>'
            f'<span class="nx-mega-count" aria-hidden="true">{total}</span>'
            '<span class="nx-mega-caret" aria-hidden="true">▾</span></button>'
            '<div class="nx-mega-panel" id="nx-mega-panel" data-nx-mega-panel hidden>'
            # 045-A: 즐겨찾기·최근 방문이 있으면 chrome.js 가 이 행을 채워 어느 페이지에서든
            # 내 게임으로 한 번에 이동하게 합니다(없으면 hidden 유지 — 빈 행을 보여 주지 않음).
            f'<div class="nx-mega-mine" data-nx-mega-mine hidden '
            f'data-label-my="{esc(self.P.get("hub.fav.title", lang))}" '
            f'data-label-visited="{esc(self.P.get("hub.recent.title", lang))}"></div>'
            f'<div class="nx-mega-grid">{"".join(columns)}</div>'
            f'<p class="nx-mega-foot"><a href="{hub_url}#games">'
            f'{esc(self.P.get("nav.all_by_genre", lang))} →</a></p>'
            '</div></div>'
        )

        nav_svgs = {
            "my": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
            "codes": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"/></svg>',
            "calendar": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>',
            "feed": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
        }
        out = [mega]
        for item in self.nav_quick:
            current = ' aria-current="page"' if item["slug"] == current_slug else ""
            svg = nav_svgs.get(item["slug"])
            icon = (f'<span class="nx-quick-ic" aria-hidden="true">{svg}</span>'
                    if svg else (f'<span class="nx-quick-ic" aria-hidden="true">{esc(item["icon"])}</span>' if item.get("icon") else ""))
            out.append(f'<a class="nx-quick" data-component="GameSwitcherQuick" href="{self.game_href(lang, item["slug"])}"{current}>'
                       f'{icon}<span>{esc(self.P.get(item["label_key"], lang))}</span></a>')
        out.append('<span class="nx-games-sep" aria-hidden="true"></span>')
        guides_current = ' aria-current="page"' if page in ("guides", "guide") else ""
        out.append(f'<a class="nx-guides-link" href="{self.static_url(lang, "guides")}"{guides_current}>'
                   f'{esc(self.P.get("nav.guides", lang))}</a>')
        return (f'<nav class="nx-games" id="nx-games" data-component="GameSwitcher" aria-label="{esc(self.P.get("nav.label", lang))}">'
                + "".join(out) + '</nav>')

    def lang_home_url(self, lang: str) -> str:
        return self.url(lang, None, "hub")

    def brand_title(self, lang: str, game: Game | None, page: str) -> str:
        """헤더 브랜드 옆에 붙는 현재 위치 — 게임 페이지면 게임 이름."""
        if game is not None:
            return game.title(lang)
        if page == "hub":
            return self.P.get("brand.hub", lang)
        if page == "guide":
            return self.P.get("nav.guides", lang)
        key = f"nav.{page}"
        if self.P.has(key):
            return self.P.get(key, lang)
        return self.site_name

    def lang_switch(self, url_by_lang: dict[str, str], lang: str) -> str:
        cur_label = self.P.get(f"lang.{lang.lower()}", lang)
        cur_short = self.P.get(f"lang.short.{lang.lower()}", lang) if self.P.has(f"lang.short.{lang.lower()}") else lang.upper()
        globe = ('<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" '
                 'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                 '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/>'
                 '<path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>')
        items = []
        for other in self.languages:
            current = ' aria-current="true"' if other == lang else ""
            label = self.P.get(f"lang.{other.lower()}", lang)
            items.append(f'<a href="{url_by_lang[other]}" hreflang="{other}" role="menuitem"{current}>{esc(label)}</a>')
        return (
            f'<button class="nx-lang-btn" type="button" data-nx-lang-btn aria-expanded="false" aria-haspopup="menu">'
            f'{globe}<span class="nx-lang-full">{esc(cur_label)}</span>'
            f'<span class="nx-lang-short">{esc(cur_short)}</span>'
            f'<span class="nx-lang-caret" aria-hidden="true">▾</span></button>'
            f'<div class="nx-lang-menu" data-nx-lang-menu role="menu" hidden>{"".join(items)}</div>'
        )

    def lang_switch_wrap(self, url_by_lang: dict[str, str], lang: str) -> str:
        """공통 언어 전환기 전체 마크업 — base.html 과 site/extra/ 독립 허브가 같은 것을 씁니다."""
        label = esc(self.P.get("label.language", lang))
        return (f'<div class="nx-lang" data-nx-lang data-component="HeaderSwitcher" role="group" aria-label="{label}">'
                f'{self.lang_switch(url_by_lang, lang)}</div>')

    def extra_lang_urls(self, slug: str, lang: str) -> dict[str, str]:
        """독립 허브(site/extra/, 언어 접두사 없는 루트 주소)의 언어 전환 주소.

        허브 자체는 등록 언어(ko)판만 있으므로 현재 언어는 허브 주소(/<slug>/)를
        유지하고, 다른 언어는 그 언어의 홈(/{lang}/)으로 보냅니다.
        """
        return {other: (self.extra_app_href(slug) if other == lang
                        else self.lang_home_url(other))
                for other in self.languages}

    def hreflang_links(self, url_by_lang: dict[str, str]) -> str:
        lines = [f'<link rel="alternate" hreflang="{lang}" href="{self.origin}{url_by_lang[lang]}">'
                 for lang in self.languages]
        lines.append(f'<link rel="alternate" hreflang="x-default" '
                     f'href="{self.origin}{url_by_lang[self.default_lang]}">')
        return "\n".join(lines)

    def subnav(self, lang: str, game: Game, page: str) -> str:
        """게임 안 서브탭 — 독립 허브의 탭 바와 같은 높이·같은 모양(nx-tabbar)."""
        if game is not None and game.slug == "gta-6":
            # 084-A: GTA 6 허브는 단일 페이지 허브 — 아직 없는 기능의 '준비 중' 탭을
            # 상단에 늘어놓지 않고, 섹션 탭(nx-seg) 하나만 남깁니다.
            return ""
        if game is not None and game.status == "upcoming":
            # 086-C: 미출시 게임은 활성 모듈이 홈뿐 — 없는 모듈의 '준비 중' 탭을
            # 늘어놓지 않고, 한 줄뿐인 탭 바 자체를 두지 않습니다.
            return ""
        if game is not None and game.slug == "ananta" and page == "home":
            # 086-C: ananta 허브도 GTA 6처럼 섹션 탭(nx-seg) 하나만 둡니다.
            # 캐릭터 DB·계산기·지도 모듈 페이지에서는 기존 탭 바를 그대로 씁니다.
            return ""
        tabs = []
        for module in game.modules_active():
            href = self.url(lang, game, module)
            current = ' aria-current="page"' if module == page else ""
            tabs.append(f'<a class="nx-tab" href="{href}"{current}>{esc(self.t(NAV_KEY[module], lang, game))}</a>')
        back = f'<a class="nx-tab nx-tab--back" href="{self.url(lang, None, "hub")}">← {esc(self.t("game.back", lang, game))}</a>'
        return (f'<div class="nx-tabbar"><div class="nx-shell nx-tabbar-inner" role="navigation" '
                f'aria-label="{esc(self.t("game.switch", lang, game))}">'
                f'<div class="nx-tabs">{"".join(tabs)}</div>{back}</div></div>')

    def breadcrumb(self, lang: str, game: Game | None, page: str) -> str:
        if game is None:
            return ""
        parts = [f'<a href="{self.url(lang, None, "hub")}">{esc(self.t("game.breadcrumb.hub", lang, game))}</a>',
                 f'<a href="{self.url(lang, game, "home")}">{esc(game.title(lang))}</a>']
        if page != "home":
            parts.append(f'<span aria-current="page">{esc(self.t(NAV_KEY[page], lang, game))}</span>')
        return f'<nav class="breadcrumb" aria-label="Breadcrumb">{"<span>/</span>".join(parts)}</nav>'

    def theme_css(self, game: Game | None, page: str = "") -> str:
        if game is None:
            return ""
        accent = game.theme_value("accent", "#ff2e63")
        soft = game.theme_value("accent_soft", "rgba(255,46,99,.14)")
        line = game.theme_value("accent_line", "rgba(255,46,99,.32)")
        gradient = game.theme_value("gradient", "linear-gradient(140deg,#ff2e63,#7a1030)")
        css = (f"<style>:root{{--accent:{accent};--accent-soft:{soft};"
               f"--accent-line:{line};--accent-gradient:{gradient};}}</style>")
        # 086-C: ananta 허브·미출시 허브는 이 페이지에서만 쓰는 스타일을 따로 붙입니다
        # (공용 CSS 파일을 건드리지 않고 build.py 출력 안에만 둡니다).
        if page == "home" and game.slug == "ananta":
            css += self._ananta_hub_css()
        if page == "home" and game.status == "upcoming":
            css += self._upcoming_hub_css(game)
        return css

    def footer_links(self, game: Game | None, lang: str) -> str:
        links = []
        if game is None:
            return (f'<li><a href="{self.asset_url("sitemap.xml")}">sitemap.xml</a></li>\n      '
                    f'<li><a href="{self.rss_url(lang)}">feed.xml</a></li>\n      '
                    f'<li><a href="{self.asset_url("robots.txt")}">robots.txt</a></li>')
        meta = game.meta
        for link in meta.get("official_links", [])[:4]:
            links.append(
                f'<li><a href="{esc(link["url"])}" rel="noopener nofollow" target="_blank">'
                f"{esc(tr(link['label'], lang))}</a></li>"
            )
        return "\n      ".join(links)

    def footer_policy_links(self, lang: str) -> str:
        """푸터에서 언어별로 항상 열리는 정책·소개 링크 (애드센스 심사 요건)."""
        items = [
            ("footer.guides", self.static_url(lang, "guides")),
            ("footer.about", self.static_url(lang, "about")),
            ("footer.contact", self.static_url(lang, "contact")),
            ("footer.privacy", self.static_url(lang, "privacy")),
            ("footer.terms", self.static_url(lang, "terms")),
        ]
        links = [f'<li><a href="{href}">{esc(self.P.get(key, lang))}</a></li>' for key, href in items]
        links.append(
            f'<li><button type="button" class="nx-footer-optout" data-component="FooterOptOutToggle" '
            f'aria-pressed="false" data-label-off="{esc(self.P.get("footer.analytics_off", lang))}" '
            f'data-label-on="{esc(self.P.get("footer.analytics_on", lang))}">'
            f'{esc(self.P.get("footer.analytics_off", lang))}</button></li>')
        return "\n      ".join(links)

    def footer_games(self, lang: str) -> str:
        items = [f'<li><a href="{self.url(lang, g, "home")}">{esc(g.title(lang))}</a></li>'
                 for g in self.games]
        items += [f'<li><a href="{self.extra_app_href(slug)}">'
                  f'{esc(self.P.get(meta.get("label_key", f"nav.{slug}"), lang))}</a></li>'
                  for slug, meta in EXTRA_APPS.items()]
        return "\n        ".join(items)

    def render_page(self, *, lang: str, game: Game | None, page: str, title: str, description: str,
                    body: str, scripts: str = "", jsonld: dict | None = None,
                    noindex: bool = False, urls: dict[str, str] | None = None,
                    og_type: str = "website", article_published: str = "",
                    article_modified: str = "", article_section: str = "",
                    article_tags: tuple[str, ...] = (), og_slug: str = "",
                    hreflang: str | None = None, extra_css: str = "") -> str:
        if not title or not description:
            die(f"{page}: title/description 이 비었습니다.")
        # 071-F: 설명 상한(160자, 058-B)을 호출부마다가 아니라 여기서 강제합니다.
        # 가이드만 meta_description 을 거치고 허브·정적 페이지는 163~192자까지
        # 새어 나가 검색 스니펫이 임의 위치에서 잘렸습니다.
        # 278-A: 상한을 '표시 폭 160'으로 바꿨습니다. 도구 페이지(data/tool-pages.json) 설명은
        # 235-A 가 원문 일치를 요구하는 수기 문구(최대 193폭)라 200폭 상한만 적용해 보존합니다.
        description = self.meta_description(description, 200 if page == "tool" else 160)
        urls = urls or self.url_by_lang(lambda other: self.url(other, game, page))
        canonical = f"{self.origin}{urls[lang]}"
        og_image = self.og_image_path(og_slug or (game.slug if game else ""))
        values = {
            "HTML_LANG": HTML_LANGS.get(lang, lang),
            "LANG": lang,
            "LANG_SLUG": self.slug(lang),
            "BASE": self.base_path,
            "GAME_SLUG": game.slug if game else "",
            "GAME_NAME": esc(game.title(lang)) if game else "",
            "PAGE_ID": page,
            "TITLE": esc(title),
            "DESC": esc(description),
            "CANONICAL": canonical,
            "HREFLANG": hreflang if hreflang is not None else self.hreflang_links(urls),
            "SITE_NAME": esc(self.site_name),
            "OG_IMAGE": f"{self.origin}{self.asset_url(og_image)}",
            "OG_IMAGE_TYPE": "image/jpeg" if og_image.endswith(".jpg") else "image/png",
            # 143-B: 소셜 카드 미리보기에서 잘리지 않게 og/twitter 전용 길이 상한.
            "OG_TITLE": esc(title if len(title) <= 60 else title[:59].rstrip() + "…"),
            # 197-B: og:description 말줄임(…) 금지 — 문장/단어 경계에서 깨끗이 자릅니다.
            # 278-A: 표시 폭 전환 뒤에도 143-B 의 "소셜 카드 110자 상한"을 글자 수 그대로 지킵니다.
            "OG_DESC": esc(self.meta_description_social(description, 110)),
            "RSS_URL": self.rss_url(lang),
            "OG_LOCALE": OG_LOCALES.get(lang, "en_US"),
            # 069-A: 다른 언어판 locale 을 alternate 로 알려 공유·검색 미리보기 언어 선택을 돕습니다.
            "OG_LOCALE_ALT": "\n".join(
                f'<meta property="og:locale:alternate" content="{OG_LOCALES.get(other, "en_US")}">'
                for other in self.languages if other != lang),
            # 088-C: 홈도 다른 페이지처럼 모바일 드로어(.nx-games)를 갖습니다.
            # 데스크톱에서는 HOME_DRAWER_CSS 가 드로어 몸통을 숨기고 핵심 메뉴 3개(.nh-nav)만 보입니다.
            "NAV": (self.hub_nav(lang) + self.nav(lang, page, game)) if page == "hub"
                   else self.nav(lang, page, game),
            # 074-E: 홈은 56px 슬림 고정 헤더(로고 + 통합 검색창 + 핵심 메뉴 3 + 언어).
            # 다른 페이지는 기존 헤더(검색 버튼·테마 토글·게임 메가 메뉴)를 그대로 씁니다.
            "HEADER_CLASS": "nx-top nh-top" if page == "hub" else "nx-top",
            "HTML_THEME": "dark" if page == "hub" else "light",
            "HTML_THEME_ATTR": ' data-theme-fixed="dark"' if page == "hub" else "",
            "HEADER_SEARCH": (self.search_box(lang, variant="inline") if page == "hub"
                              else self.header_search_button(lang)),
            "THEME_BTN": "" if page == "hub" else self.theme_toggle_button(lang),
            "NAV_TOGGLE": self.nav_toggle_button(lang),
            "PAGE_CSS": ((f'<link rel="stylesheet" href="{self.asset_url("/assets/css/nexa-home-dark.css")}?v={self.build_id}">\n'
                          + HOME_DRAWER_CSS + "\n"
                          if page == "hub" else "")
                         + (f'<link rel="stylesheet" href="{self.asset_url("/assets/css/gta6-hub.css")}?v={self.build_id}">\n'
                            if game is not None and game.slug == "gta-6" and page == "home" else "")
                         + extra_css),
            "BRAND_TITLE": esc(self.brand_title(lang, game, page)),
            "HOME_URL": urls and self.lang_home_url(lang),            "NAV_MENU": esc(self.P.get("nav.menu", lang)),
            "NAV_LABEL": esc(self.P.get("nav.label", lang)),
            "LANG_LABEL": esc(self.P.get("label.language", lang)),
            "LANG_SWITCH": self.lang_switch_wrap(urls, lang),
            "SEARCH_LABEL": esc(self.P.get("search.open", lang)),
            "THEME_LABEL": esc(self.P.get("label.theme", lang)),
            "BACK_TOP_LABEL": esc(self.P.get("label.back_top", lang)),
            "SEARCH_PLACEHOLDER": esc(self.P.get("search.placeholder", lang)),
            "SEARCH_HINT": esc(self.P.get("search.hint", lang)),
            "SEARCH_RESULTS_LABEL": esc(self.P.get("search.results", lang)),
            "SEARCH_LOADING": esc(self.P.get("search.loading", lang)),
            "SEARCH_EMPTY": esc(self.P.get("search.empty", lang) if self.P.has("search.empty") else self.P.get("hub.search.empty", lang)),
            "SEARCH_CLOSE": esc(self.P.get("search.close", lang)),
            "SEARCH_CLEAR_QUERY": esc(self.P.get("search.clear_query", lang)),
            "SEARCH_EMPTY_SUGGEST": esc(self.P.get("search.empty_suggest", lang)),
            "SEARCH_LABEL_EMPTY_TOOLS": esc(self.P.get("search.empty_tools", lang)),
            "SEARCH_EMPTY_CTAS": self.search_empty_ctas(lang),
            "SEARCH_LABEL_EMPTY_PII": esc(self.P.get("search.empty_pii", lang)),
            "SEARCH_REPORT_URL": esc(self.static_url(lang, "contact")),
            "SEARCH_LABEL_REPORT": esc(self.P.get("search.empty_report", lang)),
            "SEARCH_LOAD_FAILED": esc(self.P.get("search.load_failed", lang)),
            "SEARCH_RETRY": esc(self.P.get("search.retry", lang)),
            "SEARCH_INDEX_URL": self.search_index_url(),
            "SEARCH_POPULAR": "|".join(esc(self.P.get(f"search.pop.{n}", lang)) for n in range(1, 6)),
            "SEARCH_POPULAR_GAMES": "|".join(esc(slug) for slug in POPULAR_GAMES),
            "SEARCH_POPULAR_TOOLS": "|".join(esc(self.hub_tool_href(lang, slug, href))
                                              for _, slug, href in HUB_POPULAR_TOOLS),
            "SEARCH_LABEL_POPULAR_GAMES": esc(self.P.get("hub.home.popular_games", lang)),
            "SEARCH_LABEL_POPULAR_TOOLS": esc(self.P.get("hub.home.popular_tools", lang)),
            "SEARCH_RECENT_LABEL": esc(self.P.get("search.recent", lang)),
            "SEARCH_MY_LABEL": esc(self.P.get("hub.fav.title", lang)),
            "SEARCH_VISITED_LABEL": esc(self.P.get("hub.recent.title", lang)),
            "SEARCH_POPULAR_LABEL": esc(self.P.get("search.popular", lang)),
            "SEARCH_CLEAR_ALL": esc(self.P.get("search.recent.clear", lang)),
            "SEARCH_TIP": esc(self.P.get("search.tip", lang)),
            "SEARCH_COUNT": esc(self.P.get("search.count", lang)),
            "SEARCH_FILTER_ALL": esc(self.P.get("search.filter.all", lang)),
            "SEARCH_REMOVE_RECENT": esc(self.P.get("search.recent.remove", lang)),
            "SEARCH_CAT_LABELS": "|".join(
                f"{cat}:{esc(self.P.get(f'search.cat.{cat}', lang))}"
                for cat in ("action", "game", "tool", "stats", "guide", "character", "related")),
            "SEARCH_ACTIONS": self.search_actions(lang),
            "SEARCH_KEYS_HINT": esc(self.P.get("search.keys_hint", lang)),
            "SEARCH_UPDATED_LABEL": esc(self.P.get("search.updated", lang)),
            "SEARCH_SHARE_LABEL": esc(self.P.get("search.share", lang)),
            "SEARCH_COPIED_LABEL": esc(self.P.get("search.copied", lang)),
            "SEARCH_CORRECTED_LABEL": esc(self.P.get("search.corrected", lang)),
            "SEARCH_FAV_LABEL": esc(self.P.get("hub.card.fav", lang)),
            "SEARCH_FAV_ON_LABEL": esc(self.P.get("hub.card.fav_on", lang)),
            "SKIP": esc(self.P.get("a11y.skip", lang)),
            "SUBNAV": self.subnav(lang, game, page) if game else "",
            "BREADCRUMB": self.breadcrumb(lang, game, page),
            "THEME_CSS": self.theme_css(game, page),
            # NXS 스크립트는 커버 슬롯이 있는 홈(허브)에서만 로드 — 나머지 페이지는 CSS만(검색 썸네일 대체 타일) (018-B)
            "NXS_JS": (f'<script src="{self.asset_url("/assets/js/nexa-image-system.js")}?v={self.build_id}" defer></script>\n'
                       if page == "hub" else ""),
            "BODY": body,
            "SCRIPTS": scripts,
            "FOOTER_DISCLAIMER": esc(self.P.get("footer.disclaimer", lang)),
            "FOOTER_POLICY": esc(self.P.get("footer.data_policy", lang)),
            "FOOTER_BUILT": esc(self.P.get("footer.built", lang)),
            "FOOTER_LINKS": self.footer_links(game, lang),
            "FOOTER_POLICY_LINKS": self.footer_policy_links(lang),
            "CONTACT_EMAIL": esc(self.contact_email),
            "FOOTER_GAMES": self.footer_games(lang),
            "BUILD_ID": self.build_id,
            "BUILD_DATE": self.build_date,
            "OG_TYPE": esc(og_type),
            # 070-F: 가이드 글은 og:type=article + 발행/수정 시각을 JSON-LD·
            # sitemap lastmod 와 같은 날짜로 내보내 신선도 신호를 맞춥니다.
            # 071-F: article:section/tag 까지 — 공유·검색 분류 신호를
            # 화면 배지·JSON-LD keywords 와 같은 재료로 맞춥니다.
            "ARTICLE_META": "\n".join(filter(None, [
                *(f'<meta property="article:{kind}_time" content="{esc(value)}">'
                  for kind, value in (("published", article_published),
                                      ("modified", article_modified)) if value),
                (f'<meta property="article:section" content="{esc(article_section)}">'
                 if article_section else ""),
                *(f'<meta property="article:tag" content="{esc(tag)}">'
                  for tag in article_tags if tag),
            ])),
            "JSONLD": self.jsonld_tag(jsonld) if jsonld else "",
            "VERIFY": self.verify_tags(),
            # 069-A: 색인 페이지는 큰 이미지·긴 스니펫 미리보기를 허용합니다.
            "NOINDEX": ('<meta name="robots" content="noindex,follow">' if noindex else
                        '<meta name="robots" content="index,follow,max-image-preview:large,'
                        'max-snippet:-1,max-video-preview:-1">'),
        }
        out = self.template
        for key, value in values.items():
            out = out.replace("{{" + key + "}}", value)
        leftover = re.findall(r"\{\{[A-Za-z_]+\}\}", out)
        if leftover:
            die(f"base.html에 채우지 못한 자리표시자가 있습니다: {sorted(set(leftover))}")
        out = self.inject_search_api_meta(out)
        return out

    # 091-A: 검색엔진 소유확인 메타 — 값이 있을 때만 출력하고 빈값(공백 포함)은 절대 내보내지 않습니다.
    VERIFY_META_NAMES = (
        ("google", "google-site-verification"),
        ("naver", "naver-site-verification"),
        ("bing", "msvalidate.01"),
    )

    def verify_meta_items(self) -> list[tuple[str, str]]:
        """(meta name, content) 목록 — config.verification 의 비어 있지 않은 값만."""
        verification = self.config.get("verification", {}) or {}
        items: list[tuple[str, str]] = []
        for key, meta_name in self.VERIFY_META_NAMES:
            value = str(verification.get(key) or "").strip()
            if value:
                items.append((meta_name, value))
        return items

    def verify_tags(self) -> str:
        return "\n".join(f'<meta name="{name}" content="{esc(value)}">'
                         for name, value in self.verify_meta_items())

    # ---------------- 207-A 통합검색 API meta ---------------- #
    def search_api_meta(self) -> str:
        """207-A: 프로덕션(운영 호스트) 빌드에서만 통합검색 API meta 를 돌려줍니다."""
        if not is_production_hostname(origin_hostname(self.origin)):
            return ""
        return f'<meta name="{SEARCH_API_META_NAME}" content="{esc(search_api_prod_url())}">'

    def events_api_meta(self) -> str:
        """TIERQ: chrome.js 이벤트 API 호스트 meta — 프로덕션(운영 호스트) 빌드에서만."""
        if not is_production_hostname(origin_hostname(self.origin)):
            return ""
        return f'<meta name="{EVENTS_API_META_NAME}" content="{esc(events_api_prod_origin())}">'

    def inject_search_api_meta(self, text: str) -> str:
        """207-A/TIERQ: <head> 에 통합검색 API meta·이벤트 API meta 를 각 1회만 심습니다(이미 있으면 그대로)."""
        tags = []
        for name, build_tag in ((SEARCH_API_META_NAME, self.search_api_meta),
                                (EVENTS_API_META_NAME, self.events_api_meta)):
            if f'name="{name}"' in text:
                continue
            tag = build_tag()
            if tag:
                tags.append(tag)
        if not tags or "</head>" not in text:
            return text
        return text.replace("</head>", "\n".join(tags) + "\n</head>", 1)

    def inject_verify_tags(self, text: str) -> str:
        """base.html 을 쓰지 않는 루트 index·독립 허브 HTML 의 <head>에도 소유확인 메타를 넣습니다(091-A).

        원본에 같은 이름의 메타가 이미 있으면 그대로 두고(기존 방식 보존), 빈값은 넣지 않습니다.
        """
        items = [(name, value) for name, value in self.verify_meta_items()
                 if f'name="{name}"' not in text]
        if not items or "</head>" not in text:
            return text
        block = "\n".join(f'<meta name="{name}" content="{esc(value)}">' for name, value in items)
        return text.replace("</head>", block + "\n</head>", 1)

    def jsonld_tag(self, payload: dict) -> str:
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        return f'<script type="application/ld+json">{data}</script>'

    def ga4_snippet(self) -> str:
        """091-A: 선택적 GA4 로더 — 기본 비활성, 운영 호스트(config site_origin)에서만.

        analytics.enabled 가 true 이고 ga4_id 가 GA4 측정 ID 형식(G-XXXXXXXXXX)이며
        사이트의 운영 호스트가 로컬·테스트 주소가 아닐 때만 호스트 가드 인라인 로더를 돌려줍니다.
        """
        analytics = self.config.get("analytics", {}) or {}
        ga4 = str(analytics.get("ga4_id") or "").strip().upper()
        ga4_enabled = analytics.get("enabled") is True
        if ga4 and not GA4_ID_RE.fullmatch(ga4):
            warn(f"analytics.ga4_id 형식이 GA4 측정 ID(G-XXXXXXXXXX)와 다릅니다: {ga4!r} — 스니펫을 넣지 않습니다.")
            ga4 = ""
        if not (ga4_enabled and ga4):
            return ""
        host = self.analytics_prod_host
        if not is_production_hostname(host):
            warn(f"analytics.ga4_id 가 설정됐지만 site_origin 호스트({host!r})가 운영 호스트가 아니라 "
                 "GA4 로더를 넣지 않습니다 — 로컬·미리보기·테스트 주소에서는 수집하지 않습니다.")
            return ""
        return ga4_loader_snippet(ga4, host)

    def analytics_snippet(self) -> str:
        """P1-6: 선택적 분석 도구 연결 — 기본은 비활성.

        config.json analytics.enabled 가 true 이고 ga4_id 가 GA4 측정 ID 형식(G-XXXXXXXXXX)일 때만
        운영 호스트 전용 GA4 로더를 넣습니다. 스니펫은 send_page_view:false 로 자동 페이지뷰를 끄고,
        페이지뷰·이벤트는 chrome.js 가 sanitize 를 거쳐 문서당 1회만 보냅니다(036·P1-6·091-A).
        """
        bits = []
        analytics = self.config.get("analytics", {}) or {}
        ga4 = self.ga4_snippet()
        if ga4:
            bits.append(ga4)
        cf = (analytics.get("cloudflare_token") or "").strip()
        if cf:
            bits.append(
                '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
                f'data-cf-beacon=\'{{"token":"{esc(cf)}"}}\'></script>'
            )
        # 255-A: 무광고 클린 모드 — 애드센스 로더를 넣지 않습니다.
        return "\n".join(bits)

    # ---------------- 검색 ---------------- #
    def search_actions(self, lang: str) -> str:
        """066-A 커맨드 팔레트식 빠른 이동 — 빈 검색/의도 검색어(쿠폰·일정 등)에서
        결과 맨 위에 뜨는 고정 액션. 형식: 이름~설명~주소~키워드 를 | 로 연결."""
        # 키워드는 페이지 언어만 — 타 언어 문자가 번역 검사를 깨지 않게 합니다.
        keys_by_lang = {
            "ko": ["쿠폰 코드 리딤 codes redeem", "일정 패치 이벤트 calendar",
                   "업데이트 소식 피드 feed news", "마이 내게임 즐겨찾기 숙제 my",
                   "가이드 공략 초보 guide"],
            "en": ["codes redeem coupon gift", "calendar schedule patch event",
                   "feed news update", "my favorites tasks saved",
                   "guides howto beginner"],
            "zh-Hant": ["兌換碼 禮包碼 codes", "行事曆 活動 改版 calendar",
                        "更新 動態 feed", "我的 收藏 任務 my",
                        "指南 攻略 guide"],
        }
        keys = keys_by_lang.get(lang, keys_by_lang["en"])
        rows = [
            ("hub.hero.shortcut.codes", "hub.hero.shortcut.codes_sub",
             self.extra_app_href("codes"), keys[0]),
            ("hub.hero.shortcut.calendar", "hub.hero.shortcut.calendar_sub",
             self.extra_app_href("calendar"), keys[1]),
            ("hub.hero.shortcut.feed", "hub.hero.shortcut.feed_sub",
             self.extra_app_href("feed"), keys[2]),
            ("hub.hero.shortcut.my", "hub.hero.shortcut.my_new",
             self.extra_app_href("my"), keys[3]),
            ("guides.title", "hub.guides.sub",
             self.static_url(lang, "guides"), keys[4]),
        ]
        return "|".join(
            "~".join([esc(self.P.get(t, lang)), esc(self.P.get(s, lang)), esc(href), esc(keys)])
            for t, s, href, keys in rows)

    def search_empty_ctas(self, lang: str) -> str:
        """110-A: 결과 0건일 때 보여 주는 고정 CTA 3종. 형식: 이름~주소 를 | 로 연결."""
        return "|".join(
            "~".join([esc(self.P.get(key, lang)), esc(self.extra_app_href(slug))])
            for key, slug in SEARCH_EMPTY_CTAS)

    def search_box(self, lang: str, *, variant: str) -> str:
        placeholder = esc(self.P.get("hub.search.placeholder" if variant == "inline" else "search.placeholder", lang))
        label = esc(self.P.get("hub.search.label" if variant == "inline" else "search.open", lang))
        hint = esc(self.P.get("hub.search.hint" if variant == "inline" else "search.hint", lang))
        empty = esc(self.P.get("hub.search.empty" if variant == "inline" else "search.empty", lang)
                    if (variant == "inline" or self.P.has("search.empty")) else self.P.get("hub.search.empty", lang))
        popular = "|".join(esc(self.P.get(f"search.pop.{n}", lang)) for n in range(1, 6))
        # 074-E: 검색어를 치기 전에는 '인기 게임 / 자주 쓰는 도구'를 보여 줍니다.
        popular_games = "|".join(esc(slug) for slug in POPULAR_GAMES)
        popular_tools = "|".join(esc(self.hub_tool_href(lang, slug, href))
                                   for _, slug, href in HUB_POPULAR_TOOLS)
        return f"""
      <form class="quick-search quick-search--{variant}" role="search" data-search-box data-component="SearchBox" data-variant="{variant}" autocomplete="off"
            data-popular="{popular}"
            data-popular-games="{popular_games}"
            data-popular-tools="{popular_tools}"
            data-label-popular-games="{esc(self.P.get('hub.home.popular_games', lang))}"
            data-label-popular-tools="{esc(self.P.get('hub.home.popular_tools', lang))}"
            data-label-recent="{esc(self.P.get('search.recent', lang))}"
            data-label-popular="{esc(self.P.get('search.popular', lang))}"
            data-label-clear="{esc(self.P.get('search.recent.clear', lang))}"
            data-label-tip="{esc(self.P.get('search.tip', lang))}"
            data-label-empty-suggest="{esc(self.P.get('search.empty_suggest', lang))}"
            data-label-empty-tools="{esc(self.P.get('search.empty_tools', lang))}"
            data-empty-ctas="{self.search_empty_ctas(lang)}"
            data-label-empty-pii="{esc(self.P.get('search.empty_pii', lang))}"
            data-report-url="{esc(self.static_url(lang, 'contact'))}"
            data-label-report="{esc(self.P.get('search.empty_report', lang))}"
            data-label-load-failed="{esc(self.P.get('search.load_failed', lang))}"
            data-label-my="{esc(self.P.get('hub.fav.title', lang))}"
            data-label-visited="{esc(self.P.get('hub.recent.title', lang))}"
            data-label-retry="{esc(self.P.get('search.retry', lang))}"
            data-label-count="{esc(self.P.get('search.count', lang))}"
            data-label-filter-all="{esc(self.P.get('search.filter.all', lang))}"
            data-label-remove-recent="{esc(self.P.get('search.recent.remove', lang))}"
            data-cat-labels="{'|'.join(f"{cat}:{esc(self.P.get(f'search.cat.{cat}', lang))}" for cat in ('action', 'game', 'tool', 'stats', 'guide', 'character', 'related'))}"
            data-actions="{self.search_actions(lang)}"
            data-label-updated="{esc(self.P.get('search.updated', lang))}"
            data-label-share="{esc(self.P.get('search.share', lang))}"
            data-label-copied="{esc(self.P.get('search.copied', lang))}"
            data-label-more="{esc(self.P.get('search.more', lang))}"
            data-label-group-mine="{esc(self.P.get('search.group.mine', lang))}"
            data-label-group-featured="{esc(self.P.get('search.group.featured', lang))}"
            data-label-pin="{esc(self.P.get('search.pin', lang))}"
            data-label-unpin="{esc(self.P.get('search.unpin', lang))}"
            data-label-corrected="{esc(self.P.get('search.corrected', lang))}"
            data-label-fav="{esc(self.P.get('hub.card.fav', lang))}"
            data-label-fav-on="{esc(self.P.get('hub.card.fav_on', lang))}"{f' data-placeholder-examples="{popular}"' if variant == "inline" else ""}>
        <label class="visually-hidden" for="q-{variant}">{label}</label>
        <div class="quick-search-field">
          <span class="quick-search-icon" aria-hidden="true"><svg class="nx-svg" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg></span>
          <input id="q-{variant}" type="search" name="q" data-search-input data-component="SearchInput" placeholder="{placeholder}"
                 aria-label="{label}" aria-expanded="false" aria-controls="q-{variant}-results" role="combobox" aria-autocomplete="list">
          <button class="quick-search-clear" type="button" data-search-clear hidden aria-label="{esc(self.P.get('search.clear_query', lang))}">×</button>
          {f'<kbd class="nh-slash" aria-hidden="true">/</kbd>' if variant == "inline" else ""}
        </div>
        <p class="quick-search-hint">{hint}</p>
        <div class="quick-search-panel" data-search-panel hidden>
          <div class="quick-search-chips" data-search-chips hidden></div>
          <div class="quick-search-filters" data-search-filters hidden></div>
          <p class="quick-search-status" data-search-status role="status" aria-live="polite" hidden>{esc(self.P.get("search.loading", lang))}</p>
          <ul class="quick-search-list" id="q-{variant}-results" role="listbox" aria-label="{esc(self.P.get('search.results', lang))}" data-search-results></ul>
          <div class="quick-search-empty" data-search-empty data-component="SearchEmptyState" hidden>{empty}</div>
          <p class="quick-search-keys" aria-hidden="true">{esc(self.P.get('search.keys_hint', lang))}</p>
        </div>
      </form>"""

    # ---------------- 페이지: 허브 ---------------- #
    def fav_button(self, slug: str, title: str, url: str, color: str, cover: str, lang: str, feat: str = "") -> str:
        """게임 카드의 별표 — localStorage 에 쌓이는 '내 즐겨찾기' 토글(P1 #08).

        접근성(018-B): 버튼 영역은 44×44px, 접근성 이름에 게임명을 포함해 어느 카드의 ★인지 읽힌다.
        """
        star_svg = ('<svg class="nx-svg nx-star-svg" width="16" height="16" viewBox="0 0 24 24" fill="none" '
                    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                    '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>')
        feat_attr = f' data-fav-feat="{esc(feat)}"' if feat else ""
        fav_label = self.P.get("hub.card.fav", lang)
        fav_label_on = self.P.get("hub.card.fav_on", lang)
        label = f"{title} — {fav_label}" if title else fav_label
        label_on = f"{title} — {fav_label_on}" if title else fav_label_on
        return (f'<button class="game-fav" type="button" data-fav-toggle="{esc(slug)}" '
                f'data-fav-name="{esc(title)}" data-fav-url="{esc(url)}" '
                f'data-fav-color="{esc(color)}" data-fav-img="{esc(cover)}"{feat_attr} '
                f'data-fav-label="{esc(label)}" '
                f'data-fav-label-on="{esc(label_on)}" '
                f'aria-pressed="false" aria-label="{esc(label)}" '
                f'title="{esc(label)}">'
                f'{star_svg}</button>')

    def cover_fallback(self, name: str, mark: str, compact: bool = False) -> str:
        """대표 이미지가 없거나 로딩에 실패했을 때 같은 박스를 채우는 자체 제작 대체 타일(018-B)."""
        name_html = "" if compact else f'<span class="cover-fallback-name">{esc(name)}</span>'
        return (f'<span class="cover-fallback" aria-hidden="true">'
                f'<span class="cover-fallback-mark">{esc(mark)}</span>{name_html}</span>')

    def cover_img(self, cover: str, loading: str = "lazy", priority: bool = False) -> str:
        """허용된 로컬 대표 이미지 <img> — 크기·지연·비동기·onerror 대체(coverFail) 속성을 항상 붙인다.

        073-F: 첫 화면 대표 표지 한 장에만 fetchpriority=high 를 붙여
        LCP 후보가 CSS·JS 뒤로 밀리지 않게 합니다(전부 high 면 무의미).
        """
        if not cover:
            return ""
        fetch = ' fetchpriority="high"' if priority else ""
        return (f'<img src="{esc(cover)}" alt="" width="720" height="405" '
                f'loading="{"eager" if priority else loading}" decoding="async"{fetch} onerror="window.NXS&amp;&amp;NXS.coverFail(this)">')

    def card_cover(self, cover: str, mark: str, color: str, tags: str, slug: str = "", name: str = "") -> str:
        """게임별 대표 이미지 — 없거나 실패하면 같은 박스의 자체 제작 대체 타일(.cover-fallback)로 물러납니다(P1 #07, 018-B)."""
        inner = self.cover_img(cover) if cover else ""
        fb = self.cover_fallback(name or slug, mark)
        return (f'<span class="game-card-cover{"" if cover else " is-mark"}" '
                f'data-cover-slot="{esc(slug)}" data-cover-name="{esc(name)}" '
                f'style="--cover-accent:{esc(color)}">{fb}{inner}'
                f'<span class="game-card-cover-tags">{tags}</span></span>')

    def game_card(self, game: Game, lang: str) -> str:
        accent = game.theme_value("accent", "#ff2e63")
        mark = game.theme_value("mark", game.slug[:1].upper())
        name = game.title(lang)
        name_en = game.title_en()
        sub = "" if (lang == "en" or name == name_en) else f"<small>{esc(name_en)}</small>"
        release = game.release_display(lang)
        genre_id = self.genre_of.get(game.slug, "")
        genre_chip = (f'<span class="nx-tag nx-tag--genre">{esc(self.genre_label(genre_id, lang))}</span>'
                      if genre_id else "")
        game_state, data_state = self.game_states(game)
        if game_state == "live" or release:
            release_line = f'{esc(self.t("hub.card.release", lang))} · {esc(release)}'
        else:
            window = game.meta.get("release_window") or {}
            release_line = tpl(self.t("upcoming.release_tbd", lang), year=window.get("year_start", "")) if window else ""
        mods = []
        for module in game.modules_active():
            mods.append(f'<span>{esc(self.t(NAV_KEY[module], lang, game))}</span>')
        # 191-B: 없는 모듈은 카드에도 나열하지 않는다 (빈 방 표기 금지)
        cta = tr(game.meta.get("card", {}).get("cta"), lang) or self.t("hub.card.open", lang, game)
        summary = tr(game.meta.get("card", {}).get("summary"), lang)
        url = self.url(lang, game, "home")
        tags = genre_chip + self.badge_tag(self.game_badge(game), lang)
        return f"""
      <article class="card game-card" data-genre-card data-genre="{esc(genre_id)}" data-slug="{esc(game.slug)}" data-name="{esc(name)}" data-state="{'live' if game_state == 'live' else 'upcoming'}" data-updated="{esc(str(game.meta.get('updated_at') or '')[:10])}" style="--card-accent:{esc(accent)}">
        {self.fav_button(game.slug, name, url, accent, self.cover_url(game.slug), lang)}
        <a class="game-card-main" href="{url}">
          {self.card_cover(self.cover_url(game.slug), mark, accent, tags, game.slug, name)}
          <div class="game-card-text">
            <h3 class="game-card-name">{esc(name)}{sub}</h3>
            <p class="game-card-release">{release_line}</p>
            <p class="game-card-summary">{esc(summary)}</p>
            <div class="game-card-mods">{''.join(mods)}</div>
            <div class="game-card-foot">
              {self.state_pair(game_state, data_state, lang)}
              <span class="go">{esc(cta)} →</span>
            </div>
          </div>
        </a>
      </article>"""

    def kr_badge(self, lang: str, is_extra: bool = True, cls: str = "nx-lang-badge") -> str:
        """한국어 전용 독립 허브(site/extra)로 이동하는 비한국어(en·zh-Hant) 링크에 사전 언어 배지를 표시합니다."""
        if lang == "ko" or not is_extra:
            return ""
        badge = self.P.get("hub.kr_badge", lang)
        tip = self.P.get("hub.kr_tooltip", lang)
        if not badge:
            return ""
        return f'<span class="{cls}" title="{esc(tip)}" aria-label="{esc(tip)}">{esc(badge)}</span>'

    def extra_game_card(self, slug: str, lang: str) -> str:
        """site/extra/ 독립 허브를 게임 그리드에 같은 모양으로 끼워 넣는 카드."""
        meta = EXTRA_APPS[slug]
        accent = self.app_accent(slug)
        mark = meta.get("mark", slug[:1].upper())
        name = self.app_label(slug, lang)
        name_en = self.app_name_en(slug)
        sub = "" if (lang == "en" or not name_en or name == name_en) else f"<small>{esc(name_en)}</small>"
        mods = "".join(f"<span>{esc(self.P.get(key, lang))}</span>" for key, _ in meta.get("mods", []))
        release = meta.get("release", "")
        note = (self.P.get(meta["release_note_key"], lang)
                if meta.get("release_note_key") else meta.get("release_note", ""))
        release_line = esc(note) if note else (
            f'{esc(self.P.get("hub.card.release", lang))} · {esc(release)}' if release else "")
        genre_id = self.genre_of.get(slug, "")
        genre_chip = (f'<span class="nx-tag nx-tag--genre">{esc(self.genre_label(genre_id, lang))}</span>'
                      if genre_id else "")
        game_state, data_state = self.app_states(slug)
        url = self.extra_app_href(slug)
        tags = genre_chip + self.badge_tag(self.app_badge(slug), lang) + self.kr_badge(lang, True, cls="nx-tag nx-tag--kr")
        lang_note = (f'<span class="game-card-langnote">{esc(self.P.get("hub.card.offline_note", lang))}</span>'
                     if lang != "ko" else "")
        return f"""
      <article class="card game-card" data-genre-card data-genre="{esc(genre_id)}" data-slug="{esc(slug)}" data-name="{esc(name)}" data-state="{'live' if game_state == 'live' else 'upcoming'}" data-updated="{esc(str(self.app_meta(slug).get('updated') or '')[:10])}" style="--card-accent:{esc(accent)}">
        {self.fav_button(slug, name, url, accent, self.cover_url(slug), lang)}
        <a class="game-card-main" href="{url}">
          {self.card_cover(self.cover_url(slug), mark, accent, tags, slug, name)}
          <div class="game-card-text">
            <h3 class="game-card-name">{esc(name)}{sub}</h3>
            <p class="game-card-release">{release_line}</p>
            <p class="game-card-summary">{esc(self.P.get(f'hub.{slug}.card', lang))}</p>
            {lang_note}
            <div class="game-card-mods">{mods}</div>
            <div class="game-card-foot">
              {self.state_pair(game_state, data_state, lang, tool=slug in PLATFORM_TOOLS)}
              <span class="go">{esc(self.P.get('hub.extra.cta', lang))} →</span>
            </div>
          </div>
        </a>
      </article>"""

    def soon_card(self, item: dict, lang: str) -> str:
        """허브가 아직 없는 게임 — 링크 없는 카드로 장르 묶음 안에 자리만 집아 둡니다(404 링크 금지)."""
        meta = item["meta"]
        genre_id = item["genre"]
        name = self.P.get(meta["name_key"], lang)
        name_en = self.P.get(meta["name_key"], "en")
        sub = "" if (lang == "en" or name == name_en) else f"<small>{esc(name_en)}</small>"
        color = meta.get('accent', '#8b93a7')
        return f"""
      <div class="card game-card game-card--soon" data-genre-card data-genre="{esc(genre_id)}" data-slug="{esc(item['slug'])}" data-name="{esc(name)}" data-state="upcoming" data-updated="" style="--card-accent:{esc(color)}">
        <div class="game-card-main">
          {self.card_cover("", meta.get('mark') or name[:1], color, f'<span class="nx-tag nx-tag--genre">{esc(self.genre_label(genre_id, lang))}</span>', "", name)}
          <div class="game-card-text">
            <h3 class="game-card-name">{esc(name)}{sub}</h3>
            <p class="game-card-summary">{esc(self.P.get('hub.soon.desc', lang))}</p>
            <div class="game-card-foot">
              {self.state_pair("upcoming", "preview", lang)}
              <span class="go is-soon">{esc(self.P.get('badge.soon', lang))}</span>
            </div>
          </div>
        </div>
      </div>"""

    def hub_tool_href(self, lang: str, game_slug: str | None, href: str) -> str:
        if game_slug in EXTRA_APPS:
            # 147-A: 이중 허브(독립 허브 + registry 게임 — 예: ANANTA)는 레지스트리 모듈 페이지
            # (/ko/ananta/tools/calculator/ 등)가 그대로 남으므로 해시가 아닌 도구 href 는 그쪽으로 보냅니다.
            if not href.startswith("#") and game_slug in self.by_slug:
                return self.site_url(lang, f"{game_slug}/{href.lstrip('/')}")
            return self.extra_app_href(game_slug) + href
        if game_slug:
            return self.site_url(lang, f"{game_slug}/{href.lstrip('/')}")
        return self.site_url(lang)

    # ---------------- 오늘의 NEXA (P1 #08) ---------------- #
    def extra_js_block(self, slug: str, marker: str, opener: str = "[", path: Path | None = None) -> str:
        """site/extra/<slug>/index.html (또는 지정한 파일) 안의 JS 배열·객체 리터럴 내용을 읽어 옵니다.

        독립 허브가 들고 있는 데이터(쿠폰·일정·숙제·피드)를 고치지 않고 읽기만 합니다.
        모양이 바뀌면 빈 문자열이 돌아오고, 부르는 쪽이 그 항목을 감춥니다(추측값 금지).
        """
        target = path or (SITE / "extra" / slug / "index.html")
        if not target.is_file():
            return ""
        close = {"[": "]", "{": "}"}.get(opener, "]")
        text = target.read_text(encoding="utf-8")
        start = text.find(marker)
        if start < 0:
            return ""
        begin = text.find(opener, start)
        if begin < 0:
            return ""
        depth = 0
        for index in range(begin, len(text)):
            char = text[index]
            if char == opener:
                depth += 1
            elif char == close:
                depth -= 1
                if depth == 0:
                    return text[begin + 1:index]
        return ""

    @staticmethod
    def json_items(block: str) -> list | None:
        """JSON 그대로 적힌 배열([{...}, {...}])이면 리스트로, 아니면 None.

        독립 허브가 공용 데이터(src=static/js/nexa-shared-data.js)로 옮겨 가도 같은 값을 읽도록
        두 모양(JSON 객체 / JS 객체 리터럴)을 모두 받습니다.
        """
        if not block.strip():
            return None
        text = "[" + block.strip().rstrip(",") + "]"
        try:
            value = json.loads(text)
        except json.JSONDecodeError:
            return None
        return value if isinstance(value, list) else None

    def today_stats(self) -> dict:
        """'오늘의 NEXA'가 세는 값의 원본 — 쿠폰 · 오늘 일정 · 숙제 · 신규 소식.

        모두 사이트가 이미 들고 있는 데이터에서 세고, 읽지 못한 항목은 None 으로 둡니다.
        """
        today = str(self.build_date)[:10]

        def slug_of(tag: str) -> str:
            return GAME_TAG_SLUG.get(tag, tag)

        data: dict = {"date": today, "codes": None, "events": None, "news": None,
                      "tasks": None, "taskDefault": list(TASK_DEFAULT_GAMES)}

        # 쿠폰 — 공식 확인(s == "official", verify 미설정)이며 만료일이 지나지 않은 코드만 집계.
        # 상태(s)가 비어 있거나 official 이 아닌 항목은 미확인으로 제외하고, 정확한 만료 시각(expireAt)과 상태 원문을 보존해
        # 브라우저(today.js)가 현재 시각 기준으로 실시간 재판정할 수 있게 합니다(B-19).
        shared = SITE / "static" / "js" / "nexa-shared-data.js"
        def read_codes(block: str) -> list | None:
            """JSON 으로 적힌 코드 배열 → [[태그, slug, 코드, 만료시각/일, 상태], ...]. JS 리터럴이면 None."""
            items = self.json_items(block)
            if items is None:
                return None
            rows = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                status = str(item.get("s") or "").strip()
                if status != "official":
                    continue
                if item.get("verify"):
                    continue
                tag = str(item.get("g") or "").strip()
                code = str(item.get("code") or "").strip()
                ends = str(item.get("expireAt") or item.get("ends") or item.get("expireDate") or "").strip()
                if not tag or not code:
                    continue
                if ends and ends[:10] < today:
                    continue
                rows.append([tag, slug_of(tag), code, ends, status])
            return rows

        codes = None
        if shared.is_file():
            codes = read_codes(self.extra_js_block("codes", "var ACTIVE = [", path=shared))
        if codes is None:
            block = self.extra_js_block("codes", "var ACTIVE = [")
            codes = read_codes(block)
            if codes is None and block:
                # 예전 모양: { g: "silver", code: "...", s: "official", ends: "..." } 한 줄짜리 JS 리터럴
                codes = []
                for match in re.finditer(r'\{[^\n]*?g:\s*"([^"]+)"[^\n]*?code:\s*"([^"]+)"[^\n]*?\}', block):
                    line = match.group(0)
                    if 's: "official"' not in line and 's:"official"' not in line:
                        continue
                    if re.search(r'\bverify:\s*true\b', line):
                        continue
                    tag, code = match.group(1), match.group(2)
                    ends_m = re.search(r'(?:expireAt|ends|expireDate):\s*"([^"]*)"', line)
                    ends = ends_m.group(1).strip() if ends_m else ""
                    if ends and ends[:10] < today:
                        continue
                    codes.append([tag, slug_of(tag), code, ends, "official"])
        if codes is not None:
            data["codes"] = codes

        # 일정 — 오늘 하루에 걸린 일정(진행 중 포함, 유형 t 보존)
        block = self.extra_js_block("calendar", "var EVENTS = [")
        if block:
            events: list = []
            items = self.json_items(block)
            if items is not None:
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    tag = str(item.get("g") or "")
                    start = str(item.get("start") or "")
                    end = str(item.get("end") or "")
                    kind = str(item.get("t") or "")
                    if not tag or not start:
                        continue
                    start_day = start[:10]
                    end_day = end[:10] if end else start_day
                    if start_day <= today <= end_day:
                        events.append([slug_of(tag), start, end_day, kind])
            else:
                for match in re.finditer(r'\{ id: "([^"]+)"(.*?)(?=\n    \{ id:|\Z)', block, re.S):
                    segment = match.group(2)
                    tag = re.search(r'g: "([^"]+)"', segment)
                    kind_m = re.search(r't: "([^"]+)"', segment)
                    start = re.search(r'start: "([^"]+)"', segment)
                    end = re.search(r'end: "([^"]+)"', segment)
                    if not tag or not start:
                        continue
                    start_day = start.group(1)[:10]
                    end_day = end.group(1)[:10] if end else start_day
                    if start_day <= today <= end_day:
                        events.append([slug_of(tag.group(1)), start.group(1), end_day, kind_m.group(1) if kind_m else ""])
            data["events"] = events

        # 신규 소식 — 오늘 날짜로 올라온 업데이트
        block = self.extra_js_block("feed", "var ITEMS = [")
        if block:
            news: list = []
            items = self.json_items(block)
            if items is not None:
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    tag = str(item.get("g") or "")
                    date = str(item.get("date") or "")
                    if tag and date[:10] == today:
                        news.append([slug_of(tag), date])
            else:
                for match in re.finditer(r'\{\s*id: "([^"]+)", g: "([^"]+)", t: "([^"]+)", date: "([^"]+)"', block):
                    if match.group(4)[:10] == today:
                        news.append([slug_of(match.group(2)), match.group(4)])
            data["news"] = news

        # 숙제 — MY NEXA 가 들고 있는 게임별 일일·주간 목록의 키
        block = self.extra_js_block("my", "var TASKS = {", opener="{")
        if block:
            tasks = {}
            for match in re.finditer(r'^    "([a-z0-9-]+)": \{', block, re.M):
                segment = block[match.end():]
                daily = re.search(r'daily: \[(.*?)\n      \]', segment, re.S)
                weekly = re.search(r'weekly: \[(.*?)\n      \]', segment, re.S)
                tasks[match.group(1)] = {
                    "d": re.findall(r'\{ k: "([^"]+)"', daily.group(1)) if daily else [],
                    "w": re.findall(r'\{ k: "([^"]+)"', weekly.group(1)) if weekly else [],
                }
            data["tasks"] = tasks
        return data

    def today_counts(self, data: dict) -> dict:
        """서버가 그리는 초기 숫자 — 즐겨찾기가 없을 때의 '전체' 기준값."""
        codes = data.get("codes")
        events = data.get("events")
        news = data.get("news")
        tasks = data.get("tasks")
        task_total = None
        if tasks is not None:
            task_total = 0
            for slug in data.get("taskDefault") or []:
                catalog = tasks.get(slug) or {}
                task_total += len(catalog.get("d") or []) + len(catalog.get("w") or [])
        today = str(data.get("date") or self.build_date)[:10]
        try:
            soon_limit = (datetime.fromisoformat(today) + timedelta(days=7)).strftime("%Y-%m-%d")
        except ValueError:
            soon_limit = ""
        code_count = None
        expiring_soon = 0
        if codes is not None:
            code_count = 0
            for row in codes:
                status = str(row[4]).strip() if len(row) > 4 else ""
                if status != "official":
                    continue
                ends_raw = str(row[3] if len(row) > 3 else "").strip()
                ends_day = ends_raw[:10]
                if ends_day and ends_day < today:
                    continue
                code_count += 1
                if soon_limit and ends_day and today <= ends_day <= soon_limit:
                    expiring_soon += 1
        ongoing_events = 0
        if events is not None:
            for row in events:
                kind = str(row[3] if len(row) > 3 else "")
                if kind in ("event", "banner"):
                    ongoing_events += 1
        return {
            "codes": code_count,
            "events": len(events) if events is not None else None,
            "tasks": task_total,
            "news": len(news) if news is not None else None,
            "expiring": expiring_soon,
            "ongoing": ongoing_events,
        }

    # ---------------- 홈 074-E: 4섹션(Header + 3) 고밀도 다크 ---------------- #
    def hub_game_items(self) -> list[dict]:
        """홈 게임 허브에 세울 게임 — 장르 묶음에서 도구(tools) 그룹을 뺀 것만.

        게임이 아닌 도구 4종(리딤 코드·캘린더·MY NEXA·업데이트 피드)은 게임 목록에서 뺍니다.
        """
        items: list[dict] = []
        for group in self.genre_groups:
            if group["id"] == "tools":
                continue
            for item in group["items"]:
                if item["slug"] in PLATFORM_TOOLS:
                    continue
                items.append(item)
        return items

    def hub_game_card(self, item: dict, lang: str, *, priority: bool = False) -> str:
        """074-E 게임 카드 — 16:9 썸네일 + 게임명 + 핵심 바로가기 칩 최대 3개.

        · '게임 상태: 정식 출시' 같은 내부 관리 문구는 넣지 않습니다. 출시 예정 카드만 '예정' 뱃지 1개.
        · 하위 도구가 없는 카드(데이터 없는 2027 출시 예정 포함)는 빈 껍데기 링크 대신 버튼 1개만.
        """
        genre_id = item["genre"]
        chips: list[tuple[str, str]] = []
        if item["kind"] == "soon":
            slug = item["slug"]
            meta = item["meta"]
            name = self.P.get(meta["name_key"], lang)
            accent = meta.get("accent", "#8b93a7")
            cover, url, date = "", "", ""
            live = False
        elif item["slug"] in EXTRA_APPS:
            slug = item["slug"]
            meta = EXTRA_APPS[slug]
            name = self.app_label(slug, lang)
            accent = self.app_accent(slug)
            cover = self.cover_url(slug)
            url = self.extra_app_href(slug)
            live = self.app_states(slug)[0] == "live"
            date = str(self.app_meta(slug).get("updated") or "")[:10]
            chips = [(self.P.get(key, lang), url + anchor)
                     for key, anchor in (meta.get("mods") or [])][:3]
        else:
            slug = item["slug"]
            game = item["game"]
            name = game.title(lang)
            accent = game.theme_value("accent", "#ff2e63")
            cover = self.cover_url(slug)
            url = self.url(lang, game, "home")
            live = self.game_states(game)[0] == "live"
            date = str(game.meta.get("updated_at") or "")[:10]
            chips = [(self.t(NAV_KEY[module], lang, game), self.url(lang, game, module))
                     for module in game.modules_active() if module != "home"][:3]

        if chips:
            # 087-C: 기능 칩은 최대 2개 + 나머지는 +N 한 줄로 압축(2열 카드에서 알약 과밀 해소).
            shown = chips[:HOME_CARD_CHIPS]
            rest = len(chips) - len(shown)
            chip_items = []
            for label, href in shown:
                kr = self.kr_badge(lang, True) if (slug in EXTRA_APPS and lang != "ko") else ""
                chip_items.append(f'<a class="nh-chip" href="{esc(href)}">{esc(label)}{kr}</a>')
            if rest > 0:
                chip_items.append(f'<span class="nh-extra" aria-hidden="true">+{rest}</span>')
            extra = f'<div class="nh-chips">{"".join(chip_items)}</div>'
        elif url:
            # 하위 링크가 없는 카드 — 출시 예정은 '출시 정보 보기', 이미 나온 게임은 '열기' 버튼 1개만.
            cta_key = "hub.card.open" if live else "hub.card.release_info"
            extra = (f'<div class="nh-chips nh-chips--cta">'
                     f'<a class="nh-cta" href="{esc(url)}">{esc(self.P.get(cta_key, lang))}</a></div>')
        else:
            # 허브가 아직 없는 순차 오픈 카드 — 404 로 가는 링크 없이 안내 라벨만.
            extra = (f'<div class="nh-chips nh-chips--cta">'
                     f'<span class="nh-cta is-soon">{esc(self.P.get("badge.soon", lang))}</span></div>')

        # 104-B: 알파벳 모노그램 배지 삭제 — 대체 커버는 빈 그라데이션만.
        # night-c: 미출시 카드가 출시작과 동급 타일로 보이지 않게 썸네일 좌하단에
        # '출시 예정' 배지 1개만 되살린다(신선도 배지 우상단·즐겨찾기 좌상단과 겹치지 않음).
        soon = ("" if live else
                f'<span class="nh-upcoming-badge">{esc(self.P.get("state.game.upcoming", lang))}</span>')
        fallback = '<span class="nh-cover-fallback" aria-hidden="true"></span>' 
        img = self.cover_img(cover, priority=priority) if cover else ""
        fav = self.fav_button(slug, name, url, accent, cover, lang) if url else ""
        link_tag = "a" if url else "span"
        href_attr = f' href="{esc(url)}"' if url else ""
        return f"""
      <article class="nh-card" data-component="GameCard" data-genre-card data-genre="{esc(genre_id)}" data-slug="{esc(slug)}" data-name="{esc(name)}" data-state="{'live' if live else 'upcoming'}" data-updated="{esc(date)}" style="--nh-accent:{esc(accent)}">
        {fav}
        <{link_tag} class="nh-card-link"{href_attr}>
          <span class="nh-thumb" data-cover-slot="{esc(slug)}" data-cover-name="{esc(name)}" style="--cover-accent:{esc(accent)}">{fallback}{img}{soon}</span>
          <span class="nh-card-name">{esc(name)}</span>
        </{link_tag}>
        {extra}
      </article>"""

    def hub_tools_teaser(self, lang: str) -> str:
        """Section 3 — 인기 도구 정확히 6개(104-B: 리딤 코드 타일 제거, 헤더 링크로 유지)."""
        cards = []
        for key, game_slug, href in HUB_POPULAR_TOOLS:
            if game_slug in EXTRA_APPS:
                accent = self.app_accent(game_slug)
            elif game_slug in self.by_slug:
                accent = self.by_slug[game_slug].theme_value("accent", "#ff2e63")
            else:
                accent = "#ff2e63"
            cards.append(
                f'<a class="nh-tool" href="{esc(self.hub_tool_href(lang, game_slug, href))}" style="--nh-accent:{esc(accent)}">'
                f'<span class="nh-tool-tag">{esc(self.P.get(f"hub.tool.{key}.tag", lang))}</span>'
                f'<strong class="nh-tool-title">{esc(self.P.get(f"hub.tool.{key}.title", lang))}</strong>'
                f'<span class="nh-tool-desc">{esc(self.P.get(f"hub.tool.{key}.desc", lang))}</span>'
                f'</a>')
        return f"""
<section class="nh-sec nh-tools" id="tools">
  <div class="nh-wrap">
    <div class="nh-sec-head">
      <h2>{esc(self.P.get('hub.home.tools_title', lang))}</h2>
    </div>
    <div class="nh-tool-grid">{''.join(cards)}</div>
  </div>
</section>"""

    def hub_guides_teaser(self, lang: str) -> str:
        """Section 3 — 최신 공략 가이드 최대 4개: [게임 태그 + 제목(최대 2줄) + 날짜]만."""
        rows = []
        for guide in self.guides[:4]:
            gslug = self.guide_game_slug(guide)
            if gslug in EXTRA_APPS:
                tag = self.app_label(gslug, lang)
            elif gslug in self.by_slug:
                tag = self.by_slug[gslug].title(lang)
            elif guide.tags:
                tag = self.guide_tag_label(guide.tags[0], lang)
            else:
                tag = self.site_name
            rows.append(
                f'<li><a class="nh-guide" href="{esc(self.guide_url(lang, guide))}">'
                f'<span class="nh-guide-tag">{esc(tag)}</span>'
                f'<span class="nh-guide-title">{esc(guide.title(lang))}</span>'
                f'<time class="nh-guide-date" datetime="{esc(guide.published_at)}">{esc(guide.published_at)}</time>'
                f'</a></li>')
        return f"""
<section class="nh-sec nh-guides" id="guides">
  <div class="nh-wrap">
    <div class="nh-sec-head">
      <h2>{esc(self.P.get('hub.home.guides_title', lang))}</h2>
      <a class="nh-more" href="{esc(self.static_url(lang, 'guides'))}">{esc(self.P.get('guides.more', lang))} →</a>
    </div>
    <ul class="nh-guide-list">{''.join(rows)}</ul>
  </div>
</section>"""

    def hub_body(self, lang: str) -> str:
        """104-B 홈 4섹션 — 내 고정 게임(즐겨찾기 있을 때만) · 게임 · 인기 도구 6 · 가이드 4."""
        items = self.hub_game_items()
        # night-c: 화면 첫 카드(132b CSS order -3 = tft)에만 LCP 우선순위 — DOM 첫 카드(lol)와 불일치 해소.
        visual_first = next((it["slug"] for it in items if it["slug"] == "tft"),
                            items[0]["slug"] if items else "")
        cards = "".join(self.hub_game_card(item, lang, priority=(item["slug"] == visual_first))
                        for item in items)
        counts = {tab: 0 for tab, _ in HUB_CATEGORY_TABS}
        counts["all"] = len(items)
        for item in items:
            if item["kind"] == "game":
                gid = item["genre"]
                if gid in counts:
                    counts[gid] += 1
                live = (self.app_states(item["slug"])[0] == "live"
                        if item["slug"] in EXTRA_APPS
                        else self.game_states(item["game"])[0] == "live")
            else:
                live = False
            if not live:
                counts["upcoming"] += 1
        tabs = "".join(
            f'<button type="button" role="tab" aria-selected="{"true" if tab == "all" else "false"}" '
            f'data-genre-filter="{tab}">{esc(self.P.get(key, lang))}<small>{counts[tab]}</small></button>'
            for tab, key in HUB_CATEGORY_TABS)
        # night-c: 홈 신선도 신호 — 카드 data-updated(JS 배지)만으로는 첫 화면·JS 전에는
        # 갱신일이 안 보였다. 카드와 같은 실제 날짜들의 최댓값을 서버 렌더링으로 1줄만.
        # 날짜가 없거나 미래뿐이면 만들지 않는다(날조 금지). 31일+면 점 색만 주의로.
        fresh_dates = []
        for item in items:
            if item["kind"] == "soon":
                continue
            raw = (str(self.app_meta(item["slug"]).get("updated") or "")
                   if item["slug"] in EXTRA_APPS
                   else str(item["game"].meta.get("updated_at") or ""))
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw[:10]) and raw[:10] <= self.build_date:
                fresh_dates.append(raw[:10])
        fresh_html = ""
        if fresh_dates:
            latest = max(fresh_dates)
            age = (date.fromisoformat(self.build_date) - date.fromisoformat(latest)).days
            fresh_html = (
                f'<span class="nh-fresh{" is-stale" if age > 30 else ""}" data-home-fresh>'
                f'<span class="nh-fresh-dot" aria-hidden="true"></span>'
                f'<time datetime="{esc(latest)}">'
                f'{esc(tpl(self.P.get("search.updated", lang), date=latest))}</time></span>')
        return f"""
<div class="nh-home">
<nav class="nh-jump" aria-label="{esc(self.P.get('hub.home.games_title', lang))}">
  <a href="#games">{esc(self.P.get('hub.home.games_title', lang))}</a>
  <a href="#tools">{esc(self.P.get('hub.home.tools_title', lang))}</a>
  <a href="#guides">{esc(self.P.get('hub.home.guides_title', lang))}</a>
</nav>
<section class="nh-sec nh-pinned" id="my-games" data-component="PinnedGamesBar" data-pinned-section data-label-remove-aria="{esc(self.P.get('hub.fav.remove_label', lang))}" hidden>
  <div class="nh-wrap">
    <div class="nh-sec-head">
      <h2>{esc(self.P.get('hub.home.pinned_title', lang))}</h2>
    </div>
    <ul class="nh-pinned-list" data-pinned-list></ul>
  </div>
</section>
<section class="nh-sec nh-games" id="games">
  <div class="nh-wrap">
    <div class="nh-sec-head nh-sec-head--games">
      <h1 class="nh-h1">{esc(self.P.get('hub.home.games_title', lang))}</h1>
      {fresh_html}
      <span class="nh-count" data-game-count data-count-tpl="{esc(self.P.get('hub.games.count', lang))}" aria-hidden="true" hidden>{esc(tpl(self.P.get('hub.games.count', lang), n=len(items)))}</span>
    </div>
    <div class="nh-tabs" role="tablist" aria-label="{esc(self.P.get('genre.label', lang))}">{tabs}</div>
    <div class="nh-grid" data-genre-blocks>{cards}
    </div>
    <p class="nh-empty" data-game-empty hidden>{esc(self.P.get('hub.games.empty', lang))}</p>
  </div>
</section>
<!-- 189-B: 172 onboarding slot moved below #games (was above: h1 774px/first card
     1032px @390 for new users). Slot+reserve min-height unchanged, so no CLS;
     JS still fills it in place. -->
<section class="nx172b nx172b-slot" data-nx172b-slot aria-hidden="true"></section>
{self.hub_tools_teaser(lang)}
{self.hub_guides_teaser(lang)}
</div>"""

    def hub_nav(self, lang: str) -> str:
        """074-E 홈 슬림 헤더 — 핵심 메뉴 3개(리딤 코드 · 캘린더 · MY NEXA)."""
        svgs = {
            "codes": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"/></svg>',
            "calendar": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>',
            "my": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
        }
        # 197-B: 104-B가 리딤 타일을 지우며 [data-home-codes-badge] DOM까지 사라져
        # hub.js syncCodesBadge 가 no-op 이던 것 수리 — 헤더 리딤 링크 안에 마운트.
        # 도구 6개·타일 금지(check_build) 유지, 값은 hub.js 가 NEXA_CODES 로 채움.
        badge = (
            f'<span class="nh-tool-badge nh-nav-badge" data-home-codes-badge hidden'
            f' data-badge-unused="{esc(self.P.get("hub.tool.codes.badge", lang))}"'
            f' data-badge-zero="{esc(self.P.get("hub.tool.codes.badge_zero", lang))}"'
            f' data-badge-title="{esc(self.P.get("hub.tool.codes.badge_title", lang))}"></span>')
        links = "".join(
            f'<a class="nh-nav-link nh-nav-link--{slug}" href="{esc(self.game_href(lang, slug))}">'
            f'<span class="nh-nav-ic" aria-hidden="true">{svgs[slug]}</span>'
            f'<span class="nh-nav-t">{esc(self.P.get(key, lang))}</span>'
            f'{badge if slug == "codes" else ""}</a>'
            for slug, key in (("codes", "hub.nav.codes"),
                              ("calendar", "hub.nav.calendar"),
                              ("my", "hub.nav.my")))
        return (f'<nav class="nh-nav" aria-label="{esc(self.P.get("nav.label", lang))}">'
                f'{links}</nav>')

    def header_search_button(self, lang: str) -> str:
        """비(非)허브 페이지 헤더의 검색 버튼(검색 모달을 엽니다) — base.html 원래 마크업 그대로."""
        label = esc(self.P.get("search.open", lang))
        return (f'<button class="nx-chip nx-search-btn" type="button" data-search-open aria-label="{label}">\n'
                '        <svg class="nx-ic" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>\n'
                f'        <span class="nx-search-label">{label}</span><kbd class="nx-kbd" aria-hidden="true">Ctrl K</kbd>\n'
                '      </button>')

    def theme_toggle_button(self, lang: str) -> str:
        label = esc(self.P.get("label.theme", lang))
        return (f'<button class="nx-icon-btn nx-theme-btn" type="button" data-theme-toggle aria-label="{label}" title="{label}" aria-pressed="true">\n'
                '        <svg class="nx-theme-moon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>\n'
                '        <svg class="nx-theme-sun" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>\n'
                '      </button>')

    def nav_toggle_button(self, lang: str) -> str:
        return ('<button class="nx-icon-btn nx-nav-toggle" type="button" data-nx-nav-toggle\n'
                f'              aria-expanded="false" aria-controls="nx-games" aria-label="{esc(self.P.get("nav.menu", lang))}">\n'
                '        <span aria-hidden="true"></span>\n'
                '      </button>')

    # ---------------- 페이지: 액티브 게임 홈 ---------------- #
    def _release_state(self, game: Game) -> tuple[bool, int]:
        """(출시일이 지났는지, 남은/지난 일수). 한국 날짜(KST 자정) 기준 달력 일수.

        남은 시간을 24시간 단위로 내림하면 출시일까지의 달력 일수보다 하루 적게
        표시되므로(예: 12-18 → 1-15 출시가 D-27), 날짜 차이로 계산합니다.
        """
        try:
            target = datetime.fromisoformat(game.release_iso().replace("Z", "+00:00"))
        except ValueError:
            return False, 0
        kst = timezone(timedelta(hours=9))
        if target.tzinfo is None:
            target_date = target.date()
        else:
            target_date = target.astimezone(kst).date()
        today = datetime.now(kst).date()
        diff = (target_date - today).days
        if diff <= 0:
            return True, -diff
        return False, diff

    def _rail_href(self, lang: str, game: Game, url: str) -> tuple[str, bool]:
        """home.json 의 rail 링크 — '/characters/' 는 같은 게임 페이지, 나머지는 바깥 링크."""
        if url.startswith("/"):
            path = url.strip("/")
            if path in MODULES:
                return self.url(lang, game, path), False
            if path in STATIC_PAGES:
                return self.static_url(lang, path), False
            return self.url(lang, game, "home"), False
        return url, True

    def _kpi_cells(self, home: dict, lang: str) -> str:
        cells = []
        for kpi in home.get("kpis", []):
            raw = kpi.get("value")
            value = tr(raw, lang) if isinstance(raw, dict) else str(raw or "")
            label = tr(kpi.get("label"), lang)
            if not value or not label:
                continue
            cells.append(f'<div><b>{esc(value)}</b><span>{esc(label)}</span></div>')
        return f'<div class="nx-kpis">{"".join(cells)}</div>' if cells else ""

    def _strip_chips(self, game: Game, lang: str, released: bool, days: int) -> str:
        chips = []
        for platform in game.meta.get("platforms", []):
            label = platform.get("label", "")
            code = {"PlayStation 5": "PS5", "Xbox Series X|S": "XBOX", "PC": "PC",
                    "Steam": "STEAM", "iOS": "iOS", "Android": "ANDROID",
                    "PC (Steam)": "STEAM"}.get(label, label)
            chips.append(f'<li><b>{esc(code)}</b>{esc(label)}</li>')
        price = game.meta.get("price_badge") or ""
        if price:
            chips.append(f'<li><b>{esc(price)}</b>{esc(self.t("home.meta.price", lang, game))}</li>')
        if game.release_iso():
            if released:
                value, note = f"D+{days}", self.P.get("home.countdown.since", lang)
            else:
                value, note = f"D-{days}", self.t("home.countdown.label", lang, game)
            chips.insert(0, f'<li><b>{esc(value)}</b>{esc(note)}</li>')
        return f'<ul class="nx-strip-art">{"".join(chips)}</ul>' if chips else ""

    def _kv_rows(self, rows: list[tuple[str, str]]) -> str:
        body = "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in rows if v)
        return f'<dl class="nx-kv">{body}</dl>' if body else ""

    def _card(self, title: str, body_html: str, *, sub: str = "") -> str:
        head = f"<h2>{title}</h2>"
        if sub:
            head += f'<span class="nx-sp">{sub}</span>'
        return f'<section class="nx-card"><div class="nx-ch">{head}</div><div class="nx-cb">{body_html}</div></section>'

    def _inner_card(self, title: str, body_html: str) -> str:
        return (f'<section class="nx-card"><div class="nx-ch"><h3>{title}</h3></div>'
                f'<div class="nx-cb">{body_html}</div></section>')

    # ---- 패널 렌더러 (각각 카드 묶음을 돌려주고, 바깥에서 nx-panel 로 감쌉니다) ---- #
    def _panel_overview(self, game: Game, lang: str, panel: dict) -> str:
        out = []
        cards = ""
        for card in panel.get("cards", []):
            extra_cls = " nx-tile--accent" if card.get("tag_kind") == "accent" else ""
            tag = ""
            if card.get("tag"):
                tag = (f'<div class="nx-tag-row"><span class="nx-tag nx-tag--{esc(card.get("tag_kind", "mute"))}">'
                       f'{esc(tr(card.get("tag"), lang))}</span></div>')
            cards += (f'<article class="nx-tile{extra_cls}">'
                      f'<h3>{esc(tr(card.get("title"), lang))}</h3>'
                      f'<p>{esc(tr(card.get("text"), lang))}</p>{tag}</article>')
        if cards:
            out.append(f'<div class="nx-grid nx-grid--2">{cards}</div>')

        for section in panel.get("sections", []):
            title = esc(tr(section.get("title"), lang))
            if section.get("kind") == "editions":
                items = ""
                for item in section.get("items", []):
                    rows = "".join(f"<li>{esc(tr(entry, lang))}</li>" for entry in item.get("items", []))
                    items += ('<div class="nx-tile"><div class="nx-tag-row">'
                              f'<span class="nx-tag nx-tag--accent">{esc(item.get("name", ""))}</span>'
                              f'<span class="nx-tag">{esc(item.get("price", ""))}</span></div>'
                              f'<ul class="nx-dotlist">{rows}</ul></div>')
                note = tr(section.get("note"), lang)
                note_html = ""
                if note:
                    link = ""
                    if section.get("source_url"):
                        link = (f' · <a href="{esc(section["source_url"])}" rel="noopener nofollow" '
                                f'target="_blank">{esc(section.get("source_label", "source"))}</a>')
                    note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}{link}</p>'
                out.append(self._inner_card(title,
                                            f'<div class="nx-grid nx-grid--2">{items}</div>{note_html}'))
            elif section.get("kind") == "status":
                rows = ""
                for row in section.get("rows", []):
                    rows += (f'<tr><td>{esc(tr(row.get("item"), lang))}</td>'
                             f'<td>{esc(tr(row.get("value"), lang))}</td>'
                             f'<td class="nx-nowrap"><span class="nx-tag nx-tag--{esc(row.get("kind", "mute"))}">'
                             f'{esc(tr(row.get("status"), lang))}</span></td></tr>')
                head = (f'<thead><tr><th>{esc(self.P.get("home.facts.col", lang))}</th>'
                        f'<th>{esc(self.P.get("label.value", lang))}</th>'
                        f'<th>{esc(self.P.get("label.status", lang))}</th></tr></thead>')
                out.append(self._inner_card(title,
                                            f'<div class="nx-table-wrap"><table class="nx-table">{head}'
                                            f'<tbody>{rows}</tbody></table></div>'))
        return "".join(out)

    def _panel_checklist(self, game: Game, lang: str, panel: dict) -> str:
        storage = panel.get("storage", f"{game.slug}-board-v1")
        groups = ""
        total = 0
        for group in panel.get("groups", []):
            items = ""
            for item in group.get("items", []):
                total += 1
                items += ('<label class="nx-check">'
                          f'<input type="checkbox" data-check-id="{esc(item.get("id", ""))}">'
                          '<span class="nx-check-body">'
                          f'<strong>{esc(tr(item.get("label"), lang))}</strong>'
                          f'<span>{esc(tr(item.get("detail"), lang))}</span></span></label>')
            groups += ('<h3 class="nx-check-head">'
                       f'{esc(tr(group.get("title"), lang))}</h3>'
                       f'<div class="nx-checklist">{items}</div>')
        meter = ('<div class="nx-meter" data-nx-meter="' + esc(storage) + '">'
                 '<div class="nx-meter-bar"><span></span></div>'
                 f'<b>0/{total}</b>'
                 f'<button type="button" class="nx-reset" data-nx-reset="{esc(storage)}">'
                 f'{esc(self.P.get("home.board.reset", lang))}</button></div>')
        note = f'<p class="nx-note" style="margin-top:10px">{esc(self.P.get("home.board.saved", lang))}</p>'
        body = f'<div data-nx-check="{esc(storage)}">{meter}{groups}</div>{note}'
        return self._card(esc(tr(panel.get("title"), lang)), body,
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_regions(self, game: Game, lang: str, panel: dict) -> str:
        cards = ""
        for item in panel.get("items", []):
            cards += ('<article class="nx-tile"><div class="nx-tag-row">'
                      f'<span class="nx-tag nx-tag--accent">{esc(tr(item.get("grid"), lang))}</span></div>'
                      f'<h3 style="margin-top:6px">{esc(tr(item.get("name"), lang))}</h3>'
                      f'<p>{esc(tr(item.get("desc"), lang))}</p></article>')
        body = [f'<div class="nx-grid nx-grid--3">{cards}</div>'] if cards else []
        for table in panel.get("tables", []):
            head = "".join(f"<th>{esc(tr(cell, lang))}</th>" for cell in table.get("head", []))
            rows = "".join("<tr>" + "".join(f"<td>{esc(tr(cell, lang))}</td>" for cell in row) + "</tr>"
                           for row in table.get("rows", []))
            note = tr(table.get("note"), lang)
            note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}</p>' if note else ""
            body.append(self._inner_card(esc(tr(table.get("title"), lang)),
                                         f'<div class="nx-table-wrap"><table class="nx-table">{head and "<thead><tr>" + head + "</tr></thead>"}'
                                         f'<tbody>{rows}</tbody></table></div>{note_html}'))
        if panel.get("source_url"):
            body.append(f'<p class="nx-note">{esc(self.P.get("label.source", lang))} · '
                        f'<a href="{esc(panel["source_url"])}" rel="noopener nofollow" target="_blank">'
                        f'{esc(panel.get("source_label", "source"))}</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)), "".join(body),
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_facts(self, game: Game, lang: str, panel: dict) -> str:
        rows = ""
        for fact in game.meta.get("facts", []):
            rows += (f'<tr><td>{esc(tr(fact.get("label"), lang))}</td>'
                     f'<td><a href="{esc(fact.get("source_url"))}" rel="noopener nofollow" target="_blank">'
                     f'{esc(fact.get("source_label", "source"))}</a></td>'
                     f'<td class="nx-nowrap mono">{esc(fact.get("verified_at", ""))}</td></tr>')
        table = ('<div class="nx-table-wrap"><table class="nx-table"><thead><tr>'
                 f'<th>{esc(self.t("home.facts.col", lang, game))}</th>'
                 f'<th>{esc(self.t("label.source", lang, game))}</th>'
                 f'<th>{esc(self.t("label.verified_at", lang, game))}</th></tr></thead>'
                 f'<tbody>{rows}</tbody></table></div>')
        faq_html = ""
        if panel.get("faq"):
            items = "".join(
                f"<details><summary>{esc(tr(item.get('q'), lang))}</summary>"
                f"<p>{esc(tr(item.get('a'), lang))}</p></details>"
                for item in panel["faq"]
            )
            faq_html = f'<div class="nx-faq" style="margin-top:12px">{items}</div>'
        return self._card(esc(tr(panel.get("title"), lang)), table + faq_html,
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_guides(self, game: Game, lang: str, panel: dict) -> str:
        guides = self.guides_for(game.slug)
        if not guides:
            return self._card(esc(tr(panel.get("title"), lang)),
                              f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        cards = "".join(self.guide_card(guide, lang) for guide in guides)
        more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.static_url(lang, "guides")}">'
                f'{esc(self.P.get("guides.more", lang))}</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="guide-grid">{cards}</div>{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_roster(self, game: Game, lang: str, panel: dict) -> str:
        legend = game.characters.get("status_legend", {})
        kinds = {"official_playable": "ok", "reported": "wait", "npc": "mute"}
        tiles = ""
        for person in game.characters.get("characters", []):
            tiles += (f'<a class="nx-tile" href="{self.url(lang, game, "characters")}#char-{esc(person.get("id", ""))}">'
                      '<div class="nx-tag-row">'
                      f'<span class="nx-tag nx-tag--{kinds.get(person.get("status"), "mute")}">'
                      f'{esc(tr(legend.get(person.get("status"), {}), lang))}</span></div>'
                      f'<h3 style="margin-top:6px">{esc(tr(person.get("name"), lang))}</h3>'
                      f'<p>{esc(tr(person.get("role"), lang))}</p></a>')
        if not tiles:
            return self._card(esc(tr(panel.get("title"), lang)),
                              f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.url(lang, game, "characters")}">'
                f'{esc(self.t("nav.characters", lang, game))} →</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="nx-grid nx-grid--3">{tiles}</div>{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_cities(self, game: Game, lang: str, panel: dict) -> str:
        tiles = ""
        for city in game.locations.get("cities", []):
            districts = "".join(
                f'<span class="nx-tag{" nx-tag--accent" if district.get("status") == "confirmed" else ""}">'
                f'{esc(tr(district.get("name"), lang))}</span>'
                for district in city.get("districts", [])
            )
            tiles += (f'<article class="nx-tile"><h3>{esc(tr(city.get("name"), lang))}</h3>'
                      f'<div class="nx-tag-row">{districts}</div></article>')
        if not tiles:
            empty_title = esc(tr(panel.get("title"), lang))
            return self._card(empty_title, f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        note = self.t("map.placeholder_notice", lang, game) if game.S.has("map.placeholder_notice") else ""
        note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}</p>' if note else ""
        more = ""
        if "map" in game.modules:
            more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.url(lang, game, "map")}">'
                    f'{esc(self.t("nav.map", lang, game))} →</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="nx-grid nx-grid--2">{tiles}</div>{note_html}{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _rail(self, game: Game, lang: str, home: dict, released: bool, days: int) -> str:
        meta = game.meta
        cards = []

        if game.release_iso():
            label = self.P.get("home.countdown.since" if released else "home.countdown.label", lang)
            big = f'<div class="nx-big"><b>{"D+" + str(days) if released else "D-" + str(days)}</b>' \
                  f'<span>{esc(label)}</span></div>'
            note = self.t("home.countdown.note", lang, game) if game.S.has("home.countdown.note") else ""
            release_text = game.release_display(lang)
            if note and release_text and release_text in note:
                summary = esc(note)
            else:
                summary = esc(release_text) + ((" · " + esc(note)) if note else "")
            cards.append(self._card(esc(self.P.get("home.rail.status", lang)),
                                    f'{big}<p class="nx-note" style="margin-top:9px">{summary}</p>'
                                    f'{self.state_pair(*self.game_states(game), lang, cls="state-pair--rail")}'))

        rows = [
            (self.t("home.meta.release", lang, game), esc(game.release_display(lang))),
            (self.t("home.meta.price", lang, game),
             esc(self.t_opt("home.meta.price_value", lang, game) or (meta.get("price_badge") or ""))),
            (self.t("home.meta.regions", lang, game), esc(self.t_opt("home.meta.regions_value", lang, game) or "")),
            (self.t("home.meta.developer", lang, game),
             esc(f'{meta.get("developer", "")} / {meta.get("publisher", "")}')),
            (self.P.get("home.meta.platforms", lang),
             esc(" · ".join(p.get("label", "") for p in meta.get("platforms", [])))),
        ]
        cards.append(self._card(esc(self.P.get("home.rail.facts", lang)), self._kv_rows(rows)))

        links = []
        for module, nav_key in (("characters", "nav.characters"), ("calculator", "nav.calculator"), ("map", "nav.map")):
            if module in game.modules:
                links.append((self.t(nav_key, lang, game), self.url(lang, game, module), "→"))
        for guide in self.guides_for(game.slug)[:3]:
            links.append((guide.title(lang), self.guide_url(lang, guide), guide.published_at))
        if links:
            items = "".join(
                f'<li><a href="{href}"><span>{esc(label)}</span><span class="nx-sp">{esc(tag)}</span></a></li>'
                for label, href, tag in links
            )
            cards.append(self._card(esc(self.P.get("home.rail.jump", lang)),
                                    f'<ul class="nx-linklist">{items}</ul>'))

        rail_links = (home.get("rail") or {}).get("links", [])
        if rail_links:
            items = ""
            for link in rail_links:
                href, external = self._rail_href(lang, game, link.get("url", ""))
                target = ' rel="noopener nofollow" target="_blank"' if external else ""
                items += (f'<li><a href="{href}"{target}><span>{esc(tr(link.get("label"), lang))}</span>'
                          f'<span class="nx-sp">↗</span></a></li>')
            cards.append(self._card(esc(self.P.get("home.rail.official", lang)),
                                    f'<ul class="nx-linklist">{items}</ul>'))

        note = tr((home.get("rail") or {}).get("note"), lang)
        if note:
            cards.append(f'<section class="nx-card"><div class="nx-cb"><p class="nx-note">{esc(note)}</p></div></section>')

        label = esc(self.P.get("home.rail.label", lang))
        return f'<aside class="nx-rail" aria-label="{label}">{"".join(cards)}</aside>'

    def game_home_body(self, game: Game, lang: str) -> str:
        if game.slug == "gta-6":
            # 084-A: GTA 6 허브는 중복 정보를 걷어낸 전용 레이아웃으로 렌더링합니다.
            return self.gta6_home_body(game, lang)
        if game.slug == "ananta":
            # 086-C: ananta 허브도 GTA 6와 같은 단일 스펙 그리드·단일 섹션 탭으로 정리합니다.
            return self.ananta_home_body(game, lang)
        meta = game.meta
        home = game.home or {}
        name = game.title(lang)
        release_display = game.release_display(lang)
        released, days = self._release_state(game)

        kicker = self.t_opt("home.kicker", lang, game) or (
            f"{release_display} · " + " · ".join(p["label"] for p in meta.get("platforms", []))).strip(" ·")
        title_name = self.t_opt("home.title_name", lang, game) or name
        title_line = self.t_opt("home.title", lang, game) or tr(meta.get("tagline"), lang)
        hero_sub = self.t_opt("home.sub", lang, game) or tr(meta.get("card", {}).get("summary"), lang)

        crumb = (f'<nav class="nx-crumb" aria-label="Breadcrumb">'
                 f'<a href="{self.url(lang, None, "hub")}">{esc(self.t("game.breadcrumb.hub", lang, game))}</a>'
                 f'<span aria-hidden="true">/</span><span aria-current="page">{esc(name)}</span></nav>')

        strip = f"""
<section class="nx-strip">
  <div class="nx-shell nx-strip-inner">
    <div>
      {crumb}
      <p class="nx-eyebrow">{esc(kicker)}</p>
      <h1><em>{esc(title_name)}</em> {esc(title_line)}</h1>
      <p class="nx-lede">{esc(hero_sub)}</p>
      {self._kpi_cells(home, lang)}
    </div>
    <div class="nx-strip-side">
      {self._strip_chips(game, lang, released, days)}
      {self.state_pair(*self.game_states(game), lang, cls="state-pair--strip")}
    </div>
  </div>
</section>
"""

        renderers = {
            "overview": self._panel_overview,
            "checklist": self._panel_checklist,
            "regions": self._panel_regions,
            "facts": self._panel_facts,
            "guides": self._panel_guides,
            "roster": self._panel_roster,
            "cities": self._panel_cities,
        }
        panels = [panel for panel in home.get("panels", []) if panel.get("type") in renderers]
        if not panels:
            panels = [
                {"id": "facts", "label": {"ko": "출시 정보", "en": "Facts", "zh-Hant": "上市資訊"},
                 "type": "facts", "title": {"ko": "확인된 사실", "en": "Verified facts", "zh-Hant": "確認事實"}, "sub": ""},
                {"id": "guides", "label": {"ko": "가이드", "en": "Guides", "zh-Hant": "攻略"},
                 "type": "guides", "title": {"ko": "가이드", "en": "Guides", "zh-Hant": "攻略"}, "sub": ""},
            ]

        tabs = "".join(
            f'<button type="button" role="tab" data-nx-tab="{esc(panel.get("id", ""))}" '
            f'aria-selected="{"true" if index == 0 else "false"}">{esc(tr(panel.get("label"), lang))}</button>'
            for index, panel in enumerate(panels)
        )
        bodies = []
        for index, panel in enumerate(panels):
            hidden = " hidden" if index else ""
            bodies.append(f'<div class="nx-panel" data-nx-panel="{esc(panel.get("id", ""))}"{hidden}>'
                          + renderers[panel["type"]](game, lang, panel) + "</div>")

        layout = f"""
<div class="nx-shell nx-layout">
  <div class="nx-main">
    <div class="nx-seg" data-nx-tabs role="tablist" aria-label="{esc(name)}">{tabs}</div>
    {''.join(bodies)}
  </div>
  {self._rail(game, lang, home, released, days)}
</div>
"""
        # 064-C: 게임 홈 끝 관련 내부링크(FAQ 는 패널 화면+JSON-LD).
        return strip + layout + self.game_related_section(game, lang, "home")

    # ---------------- 페이지: GTA 6 허브 (084-A 전면 정리) ---------------- #
    def _gta6_panel_overview(self, game: Game, lang: str, panel: dict) -> str:
        """GTA 6 첫 탭 — 핵심 카드 4장과 에디션 비교."""
        blocks = []
        cards = ""
        for card in panel.get("cards", []):
            badge = ""
            if card.get("tag"):
                badge = (f'<span class="g6-badge g6-badge--{esc(card.get("tag_kind", "mute"))}">'
                         f'{esc(tr(card.get("tag"), lang))}</span>')
            cards += ('<article class="g6-card">'
                      f'<div class="g6-card-head"><h3>{esc(tr(card.get("title"), lang))}</h3>{badge}</div>'
                      f'<p>{esc(tr(card.get("text"), lang))}</p></article>')
        if cards:
            title = tr(panel.get("title"), lang)
            blocks.append('<section class="g6-block">'
                          + (f'<h2 class="g6-block-title">{esc(title)}</h2>' if title else "")
                          + f'<div class="g6-cards">{cards}</div></section>')
        for section in panel.get("sections", []):
            if section.get("kind") != "editions":
                continue
            editions = ""
            for item in section.get("items", []):
                rows = "".join(f"<li>{esc(tr(entry, lang))}</li>" for entry in item.get("items", []))
                editions += ('<article class="g6-edition">'
                             f'<div class="g6-edition-head"><h3>{esc(item.get("name", ""))}</h3>'
                             f'<b>{esc(item.get("price", ""))}</b></div>'
                             f'<ul class="g6-list">{rows}</ul></article>')
            note = tr(section.get("note"), lang)
            note_html = ""
            if note:
                link = ""
                if section.get("source_url"):
                    link = (f' · <a href="{esc(section["source_url"])}" rel="noopener nofollow" target="_blank">'
                            f'{esc(section.get("source_label", "source"))}</a>')
                note_html = f'<p class="g6-note">{esc(note)}{link}</p>'
            blocks.append('<section class="g6-block">'
                          f'<h2 class="g6-block-title">{esc(tr(section.get("title"), lang))}</h2>'
                          f'<div class="g6-editions">{editions}</div>{note_html}</section>')
        return "".join(blocks)

    def _gta6_rail(self, game: Game, lang: str, home: dict) -> str:
        """GTA 6 오른쪽 패널 — 히어로 스펙과 겹치는 상태·핵심 정보 카드는 두지 않고
        바로가기·공식 링크·데이터 출처 주석만 남깁니다."""
        cards = []
        guides = self.guides_for(game.slug)[:3]
        if guides:
            items = "".join(
                f'<li><a href="{self.guide_url(lang, guide)}"><span>{esc(guide.title(lang))}</span>'
                f'<span class="g6-link-meta">{esc(guide.published_at)}</span></a></li>'
                for guide in guides)
            cards.append(
                '<section class="g6-side-card">'
                f'<h2 class="g6-side-title">{esc(self.P.get("home.rail.jump", lang))}</h2>'
                f'<ul class="g6-linklist">{items}</ul></section>')
        rail_links = (home.get("rail") or {}).get("links", [])
        if rail_links:
            items = ""
            for link in rail_links:
                href, external = self._rail_href(lang, game, link.get("url", ""))
                target = ' rel="noopener nofollow" target="_blank"' if external else ""
                items += (f'<li><a href="{href}"{target}><span>{esc(tr(link.get("label"), lang))}</span>'
                          f'<span class="g6-link-go" aria-hidden="true">↗</span></a></li>')
            cards.append(
                '<section class="g6-side-card">'
                f'<h2 class="g6-side-title">{esc(self.P.get("home.rail.official", lang))}</h2>'
                f'<ul class="g6-linklist">{items}</ul></section>')
        notice = tr(home.get("notice"), lang)
        note = tr((home.get("rail") or {}).get("note"), lang)
        notes = "".join(f'<p>{esc(part)}</p>' for part in (note, notice) if part)
        if notes:
            cards.append(f'<section class="g6-side-note">{notes}</section>')
        label = esc(self.P.get("home.rail.label", lang))
        return f'<aside class="nx-rail g6-rail" aria-label="{label}">{"".join(cards)}</aside>'

    def gta6_home_body(self, game: Game, lang: str) -> str:
        """084-A: GTA 6 허브 — 한눈에 들어오는 제목·부제·설명과 4칸 스펙 그리드.

        · 정보는 한 번만: 출시일·플랫폼·가격·플레이 형태를 스펙 4칸으로 통합하고
          상태 배지·KPI 칩·오른쪽 '현재 상태/핵심 정보' 중복 카드는 없앱니다.
        · 데이터 기준일은 작은 주석 한 줄로 내립니다.
        """
        meta = game.meta
        home = game.home or {}
        name = game.title(lang)
        hero = home.get("hero") or {}
        subtitle = tr(hero.get("subtitle"), lang)
        lede = tr(hero.get("lede"), lang)
        updated = str(home.get("updated_at") or meta.get("updated_at") or "")[:10]
        footnote = tr(hero.get("footnote"), lang)
        if footnote:
            footnote = footnote.replace("{date}", updated) if updated else footnote.replace(" {date}", "").replace("{date}", "")

        specs_html = ""
        for spec in hero.get("specs", []):
            label = tr(spec.get("label"), lang)
            value = tr(spec.get("value"), lang)
            note = tr(spec.get("note"), lang)
            if not (label and value):
                continue
            specs_html += ('<div class="g6-spec">'
                           f'<dt>{esc(label)}</dt>'
                           f'<dd><b>{esc(value)}</b>' + (f'<span>{esc(note)}</span>' if note else '') + '</dd>'
                           '</div>')

        crumb = (f'<nav class="nx-crumb g6-crumb" aria-label="Breadcrumb">'
                 f'<a href="{self.url(lang, None, "hub")}">{esc(self.t("game.breadcrumb.hub", lang, game))}</a>'
                 f'<span aria-hidden="true">/</span><span aria-current="page">{esc(name)}</span></nav>')

        hero_html = f"""
<section class="g6-hero">
  <div class="nx-shell">
    {crumb}
    <h1 class="g6-title">{esc(name)}</h1>
    {f'<p class="g6-subtitle">{esc(subtitle)}</p>' if subtitle else ''}
    {f'<p class="g6-lede">{esc(lede)}</p>' if lede else ''}
    {f'<dl class="g6-specs">{specs_html}</dl>' if specs_html else ''}
    {f'<p class="g6-footnote">{esc(footnote)}</p>' if footnote else ''}
  </div>
</section>
"""

        renderers = {
            "overview": self._gta6_panel_overview,
            "checklist": self._panel_checklist,
            "regions": self._panel_regions,
            "facts": self._panel_facts,
            "guides": self._panel_guides,
        }
        panels = [panel for panel in home.get("panels", []) if panel.get("type") in renderers]
        tabs = "".join(
            f'<button type="button" role="tab" data-nx-tab="{esc(panel.get("id", ""))}" '
            f'aria-selected="{"true" if index == 0 else "false"}">{esc(tr(panel.get("label"), lang))}</button>'
            for index, panel in enumerate(panels))
        bodies = []
        for index, panel in enumerate(panels):
            hidden = " hidden" if index else ""
            bodies.append(f'<div class="nx-panel" data-nx-panel="{esc(panel.get("id", ""))}"{hidden}>'
                          + renderers[panel["type"]](game, lang, panel) + "</div>")

        layout = f"""
<div class="nx-shell nx-layout g6-layout">
  <div class="nx-main g6-main">
    <div class="nx-seg g6-tabs" data-nx-tabs role="tablist" aria-label="{esc(name)}">{tabs}</div>
    {''.join(bodies)}
  </div>
  {self._gta6_rail(game, lang, home)}
</div>
"""
        return hero_html + layout + self.game_related_section(game, lang, "home")

    # ---------------- 페이지: ANANTA 허브 (086-C 전면 정리) ---------------- #
    # 084-B 감사(12/40)에서 나온 문제를 GTA 6(084-A)와 같은 모양으로 정리합니다.
    #  · 같은 사실 4중 반복(eyebrow·KPI·strip-art·현재 상태·핵심 정보·확인 상태 표) → 스펙 4칸 + 단일 확인 그리드
    #  · 상태 알약(state_pair)·KPI·strip-art 제거, 2중 탭 바(nx-tabbar) 제거, 파스텔 핑크/크림슨 → 절제된 파랑 1색
    #  · 70px 표 열 세로 붕괴 → 2열(모바일 1열) 카드 그리드
    def _ananta_hub_css(self) -> str:
        return "<style>" + ANANTA_HUB_CSS + "</style>"

    def _upcoming_hub_css(self, game: Game) -> str:
        """086-C: 미출시 허브(dednet·palworld-mobile) 히어로·섹션 다듬기 — 이 페이지에서만."""
        palette = UPCOMING_ACCENTS.get(game.slug) or {
            "light": ("#1d4ed8", "rgba(29,78,216,.07)", "rgba(29,78,216,.26)"),
            "dark": ("#93c5fd", "rgba(147,197,253,.12)", "rgba(147,197,253,.34)"),
        }
        css = (UPCOMING_HUB_CSS.replace("__SLUG__", game.slug)
               .replace("__LS__", palette["light"][1]).replace("__LL__", palette["light"][2])
               .replace("__L__", palette["light"][0])
               .replace("__DS__", palette["dark"][1]).replace("__DL__", palette["dark"][2])
               .replace("__D__", palette["dark"][0]))
        return "<style>" + css + "</style>"

    def _ananta_hero(self, game: Game, lang: str, home: dict) -> str:
        hero = home.get("hero") or {}
        name = game.title(lang)
        subtitle = tr(hero.get("subtitle"), lang) or self.t("home.title", lang, game)
        lede = tr(hero.get("lede"), lang) or self.t("home.sub", lang, game)
        updated = str(home.get("updated_at") or game.meta.get("updated_at") or "")[:10]
        footnote = tr(hero.get("footnote"), lang)
        footnote_html = ""
        if footnote:
            if "{date}" in footnote:
                before, after = footnote.split("{date}", 1)
                footnote_html = (esc(before) + (f'<span class="an-date">{esc(updated)}</span>' if updated else "")
                                 + esc(after))
            else:
                footnote_html = esc(footnote)
        specs_html = ""
        for spec in hero.get("specs", []):
            label = tr(spec.get("label"), lang)
            value = tr(spec.get("value"), lang)
            note = tr(spec.get("note"), lang)
            if spec.get("id") == "platforms" and game.meta.get("platforms"):
                # 088-C: 086-C 스펙 그리드의 플랫폼이 'PC · PS5 · 모바일'로 줄어 Android가
                # 빠지던 문제 — game_meta.platforms(SSOT)의 전체 플랫폼을 그대로 나열합니다.
                value = " · ".join(p.get("label", "") for p in game.meta["platforms"]
                                   if p.get("label"))
                note = ""
            if not (label and value):
                continue
            specs_html += ('<div class="an-spec">'
                           f'<dt>{esc(label)}</dt>'
                           f'<dd><b>{esc(value)}</b>' + (f'<span>{esc(note)}</span>' if note else '') + '</dd>'
                           '</div>')
        crumb = (f'<nav class="nx-crumb an-crumb" aria-label="Breadcrumb">'
                 f'<a href="{self.url(lang, None, "hub")}">{esc(self.t("game.breadcrumb.hub", lang, game))}</a>'
                 f'<span aria-hidden="true">/</span><span aria-current="page">{esc(name)}</span></nav>')
        return f"""
<section class="nx-strip">
  <div class="nx-shell an-hero">
    {crumb}
    <h1 class="an-title">{esc(name)}</h1>
    {f'<p class="an-subtitle">{esc(subtitle)}</p>' if subtitle else ''}
    {f'<p class="an-lede">{esc(lede)}</p>' if lede else ''}
    {f'<dl class="an-specs">{specs_html}</dl>' if specs_html else ''}
    {f'<p class="an-footnote"><span>{footnote_html}</span></p>' if footnote_html else ''}
  </div>
</section>
"""

    def _ananta_tools(self, game: Game, lang: str, home: dict) -> str:
        items = ""
        for tool in home.get("tools") or []:
            module = tool.get("module", "")
            if module not in game.modules:
                continue
            label = tr(tool.get("label"), lang) or self.t(NAV_KEY.get(module, module), lang, game)
            note = tr(tool.get("note"), lang)
            items += (f'<a class="an-tool" href="{self.url(lang, game, module)}">'
                      f'<b>{esc(label)}</b>' + (f'<span>{esc(note)}</span>' if note else '') + '</a>')
        return f'<div class="an-tools">{items}</div>' if items else ""

    def _ananta_panel_overview(self, game: Game, lang: str, panel: dict) -> str:
        """ananta 첫 탭 — 핵심 카드 4장과 '아직 확인되지 않은 항목' 단일 사실 그리드."""
        blocks = []
        cards = ""
        for card in panel.get("cards", []):
            badge = ""
            if card.get("tag"):
                badge = (f'<span class="an-badge an-badge--{esc(card.get("tag_kind", "mute"))}">'
                         f'{esc(tr(card.get("tag"), lang))}</span>')
            cards += ('<article class="an-card">'
                      f'<div class="an-card-head"><h3>{esc(tr(card.get("title"), lang))}</h3>{badge}</div>'
                      f'<p>{esc(tr(card.get("text"), lang))}</p></article>')
        if cards:
            title = tr(panel.get("title"), lang)
            blocks.append('<section class="an-block">'
                          + (f'<h2 class="an-block-title">{esc(title)}</h2>' if title else "")
                          + f'<div class="an-cards">{cards}</div></section>')
        for section in panel.get("sections", []):
            if section.get("kind") != "status":
                continue
            rows = ""
            for row in section.get("rows", []):
                rows += ('<div class="an-fact">'
                         f'<dt><span>{esc(tr(row.get("item"), lang))}</span>'
                         f'<span class="an-badge an-badge--{esc(row.get("kind", "mute"))}">'
                         f'{esc(tr(row.get("status"), lang))}</span></dt>'
                         f'<dd>{esc(tr(row.get("value"), lang))}</dd></div>')
            title = tr(section.get("title"), lang)
            blocks.append('<section class="an-block">'
                          + (f'<h2 class="an-block-title">{esc(title)}</h2>' if title else "")
                          + (f'<dl class="an-facts">{rows}</dl>' if rows else "") + '</section>')
        return "".join(blocks)

    def _ananta_rail(self, game: Game, lang: str, home: dict) -> str:
        """ananta 오른쪽 패널 — 히어로·확인 그리드와 겹치는 상태·핵심 정보 카드는 두지 않고
        도구·가이드 바로가기, 공식 링크, 출처 주석만 남깁니다."""
        cards = []
        links = []
        for module, nav_key in (("characters", "nav.characters"), ("calculator", "nav.calculator"), ("map", "nav.map")):
            if module in game.modules:
                links.append((self.t(nav_key, lang, game), self.url(lang, game, module), "→"))
        for guide in self.guides_for(game.slug)[:3]:
            links.append((guide.title(lang), self.guide_url(lang, guide), guide.published_at))
        if links:
            items = ""
            for label, href, tag in links:
                cls = "an-link-go" if tag == "→" else "an-link-meta"
                items += (f'<li><a href="{href}"><span>{esc(label)}</span>'
                          f'<span class="{cls}">{esc(tag)}</span></a></li>')
            cards.append('<section class="an-side-card">'
                         f'<h2 class="an-side-title">{esc(self.P.get("home.rail.jump", lang))}</h2>'
                         f'<ul class="an-linklist">{items}</ul></section>')
        rail_links = (home.get("rail") or {}).get("links", [])
        if rail_links:
            items = ""
            for link in rail_links:
                href, external = self._rail_href(lang, game, link.get("url", ""))
                target = ' rel="noopener nofollow" target="_blank"' if external else ""
                items += (f'<li><a href="{href}"{target}><span>{esc(tr(link.get("label"), lang))}</span>'
                          f'<span class="an-link-go" aria-hidden="true">↗</span></a></li>')
            cards.append('<section class="an-side-card">'
                         f'<h2 class="an-side-title">{esc(self.P.get("home.rail.official", lang))}</h2>'
                         f'<ul class="an-linklist">{items}</ul></section>')
        notice = tr(home.get("notice"), lang)
        note = tr((home.get("rail") or {}).get("note"), lang)
        notes = "".join(f'<p>{esc(part)}</p>' for part in (note, notice) if part)
        if notes:
            cards.append(f'<section class="an-side-note">{notes}</section>')
        label = esc(self.P.get("home.rail.label", lang))
        return f'<aside class="nx-rail an-rail" aria-label="{label}">{"".join(cards)}</aside>'

    def ananta_home_body(self, game: Game, lang: str) -> str:
        """086-C: ANANTA 허브 — 084-A GTA 6 수준으로 중복·알약·2중 탭을 걷어냅니다.

        · 히어로: 제목·부제·설명과 4칸 스펙(출시일·플랫폼·가격·사전예약) 한 번만.
        · 탭: 섹션 탭(nx-seg) 하나만, 그 아래 모듈 도구 3개 바로가기.
        · 본문: 카드 4장 + 70px 표 대신 '아직 확인되지 않은 항목' 카드 그리드(모바일 1열).
        · 오른쪽 패널: 바로가기·공식 링크·출처 주석만.
        """
        home = game.home or {}
        name = game.title(lang)
        hero_html = self._ananta_hero(game, lang, home)
        renderers = {
            "overview": self._ananta_panel_overview,
            "checklist": self._panel_checklist,
            "regions": self._panel_regions,
            "facts": self._panel_facts,
            "guides": self._panel_guides,
            "roster": self._panel_roster,
            "cities": self._panel_cities,
        }
        panels = [panel for panel in home.get("panels", []) if panel.get("type") in renderers]
        tabs = "".join(
            f'<button type="button" role="tab" data-nx-tab="{esc(panel.get("id", ""))}" '
            f'aria-selected="{"true" if index == 0 else "false"}">{esc(tr(panel.get("label"), lang))}</button>'
            for index, panel in enumerate(panels))
        bodies = []
        for index, panel in enumerate(panels):
            hidden = " hidden" if index else ""
            bodies.append(f'<div class="nx-panel" data-nx-panel="{esc(panel.get("id", ""))}"{hidden}>'
                          + renderers[panel["type"]](game, lang, panel) + "</div>")
        layout = f"""
<div class="nx-shell nx-layout an-layout">
  <div class="nx-main an-main">
    <div class="nx-seg" data-nx-tabs role="tablist" aria-label="{esc(name)}">{tabs}</div>
    {self._ananta_tools(game, lang, home)}
    {''.join(bodies)}
  </div>
  {self._ananta_rail(game, lang, home)}
</div>
"""
        return hero_html + layout + self.game_related_section(game, lang, "home")

    def news_item(self, item: dict, lang: str, game: Game) -> str:
        date = (item.get("published_at") or "")[:10]
        title = tr(item.get("display_title") or item.get("title"), lang) or item.get("title", "")
        summary = tr(item.get("summary"), lang)
        kind = item.get("type") if item.get("type") in ("news", "notice", "patch") else "news"
        type_label = self.t(f"home.news.type.{kind}", lang, game)
        if item.get("source") == "editorial":
            source_label = self.t("home.news.editorial", lang, game)
        else:
            source_label = item.get("source_label") or item.get("source", "")
        original_lang = item.get("lang", "")
        lang_note = ""
        if original_lang and original_lang != "en" and original_lang != lang[:2]:
            lang_note = f'<span class="small muted">{esc(self.t("home.news.original_lang", lang, game).replace("{lang}", original_lang))}</span>'
        return f"""
      <article class="card news-item">
        <div class="news-date">{esc(date)}</div>
        <div>
          <h3 class="news-title"><a href="{esc(item.get('url'))}" rel="noopener nofollow" target="_blank">{esc(title)}</a></h3>
          <p class="news-summary">{esc(summary)}</p>
          <div class="news-meta">
            <span class="badge">{esc(type_label)}</span>
            <span class="small muted">{esc(source_label)}</span>
            {lang_note}
          </div>
        </div>
      </article>"""

    # ---------------- 페이지: 출시 전 게임 ---------------- #
    def upcoming_body(self, game: Game, lang: str) -> str:
        """086-C/191-B: 출시 전 허브 — 죽은 '준비 중' 탭·상태 알약·중복 알약과
        '출시 후 열릴 도구'·'아직 모르는 것(미확인)' 빈 방 섹션을 걷어내고
        GTA 6·ananta와 같은 '제목 → 부제 → 설명 → 4칸 스펙 → 주석' 히어로로 정리합니다."""
        meta = game.meta
        home = game.home or {}
        hero = home.get("hero") or {}
        name = game.title(lang)
        window = meta.get("release_window") or {}
        release = (tpl(self.t("upcoming.release_tbd", lang, game), year=window.get("year_start", ""))
                   if window else tr(meta.get("release_date_display"), lang) or "")
        subtitle = tr(hero.get("subtitle"), lang) or tr(meta.get("tagline"), lang)
        lede = tr(hero.get("lede"), lang) or tr(meta.get("release_note"), lang)
        updated = str(home.get("updated_at") or meta.get("updated_at") or "")[:10]
        footnote = tr(hero.get("footnote"), lang)
        footnote_html = ""
        if footnote:
            if "{date}" in footnote:
                before, after = footnote.split("{date}", 1)
                footnote_html = (esc(before) + (f'<span class="up-date">{esc(updated)}</span>' if updated else "")
                                 + esc(after))
            else:
                footnote_html = esc(footnote)
        spec_rows = [(tr(spec.get("label"), lang), tr(spec.get("value"), lang), tr(spec.get("note"), lang))
                     for spec in hero.get("specs", [])]
        if not spec_rows:
            spec_rows = [
                (self.t("home.meta.release", lang, game), release, ""),
                (self.t("home.meta.platforms", lang, game),
                 " · ".join(p.get("label", "") for p in meta.get("platforms", [])), ""),
                (self.t("game.developer", lang, game), meta.get("developer", ""), meta.get("publisher", "")),
                (self.t("game.genre", lang, game), game.genres(lang), ""),
            ]
        specs_html = ""
        for label, value, note in spec_rows:
            if not (label and value):
                continue
            specs_html += ('<div class="up-spec">'
                           f'<dt>{esc(label)}</dt>'
                           f'<dd><b>{esc(value)}</b>' + (f'<span>{esc(note)}</span>' if note else "") + '</dd></div>')
        official = (meta.get("official_links") or [{}])[0].get("url", "")

        what = "".join(
            f"""
        <li class="know-item">
          <span class="badge {'official' if item.get('status') == 'confirmed' else 'reported'}">
            {esc(self.t('badge.confirmed' if item.get('status') == 'confirmed' else 'badge.reported', lang, game))}
          </span>
          <div>
            <p class="know-label">{esc(tr(item.get('label'), lang))}</p>
            {f'<a class="src-link" href="{esc(item.get("source_url"))}" rel="noopener nofollow" target="_blank">{esc(item.get("source_label", "source"))}</a>' if item.get('source_url') else ''}
          </div>
        </li>"""
            for item in meta.get("what_we_know", [])
        )

        facts_rows = "".join(
            f"""
          <tr>
            <td data-label="{esc(self.t("home.facts.col", lang, game))}">{esc(tr(fact.get("label"), lang))}</td>
            <td data-label="{esc(self.t("label.source", lang, game))}"><a class="src-link" href="{esc(fact.get("source_url"))}" rel="noopener nofollow" target="_blank">{esc(fact.get("source_label", "source"))}</a></td>
            <td data-label="{esc(self.t("label.verified_at", lang, game))}" class="nowrap mono">{esc(fact.get("verified_at", ""))}</td>
          </tr>"""
            for fact in meta.get("facts", [])
        )

        timeline = "".join(
            f"""
        <li class="timeline-item">
          <span class="timeline-date mono">{esc(entry.get('date', ''))}</span>
          <span class="timeline-label">{esc(tr(entry.get('label'), lang))}</span>
          {f'<a class="src-link" href="{esc(entry.get("source_url"))}" rel="noopener nofollow" target="_blank">{esc(self.t("label.source", lang, game))}</a>' if entry.get('source_url') else ''}
        </li>"""
            for entry in meta.get("timeline", [])
        )

        official_links = "".join(
            f'<li><a class="src-link" href="{esc(link["url"])}" rel="noopener nofollow" target="_blank">'
            f'{esc(link["label"])}</a><span class="small muted">{esc(link.get("verified_at", ""))}</span></li>'
            for link in meta.get("official_links", [])
        )

        return f"""
<section class="hero hero--upcoming">
  <div class="wrap">
    {self.breadcrumb(lang, game, "home")}
    <p class="eyebrow up-eyebrow">{esc(self.t("upcoming.badge", lang, game))}</p>
    <h1 class="up-title"><span class="h1-name">{esc(name)}</span>{f'<span class="h1-line up-subtitle">{esc(subtitle)}</span>' if subtitle else ''}</h1>
    {f'<p class="up-lede">{esc(lede)}</p>' if lede else ''}
    {f'<dl class="up-specs">{specs_html}</dl>' if specs_html else ''}
    {f'<p class="up-footnote"><span>{footnote_html}</span></p>' if footnote_html else ''}
    <div class="up-notice">
      <strong>{esc(self.t("upcoming.notice.title", lang, game))}</strong> — {esc(self.t("upcoming.notice.body", lang, game))}
    </div>
    <div class="hero-cta up-cta">
      {f'<a class="btn btn--primary" href="{esc(official)}" rel="noopener nofollow" target="_blank">{esc(self.t("upcoming.cta", lang, game))} ↗</a>' if official else ''}
      <a class="btn" href="{self.url(lang, None, "hub")}">{esc(self.t("upcoming.back", lang, game))}</a>
    </div>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.t("upcoming.what.title", lang, game))}</h2>
      <p>{esc(self.t("upcoming.what.sub", lang, game))}</p>
    </div>
    <ul class="know-list">{what}
    </ul>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.t("upcoming.timeline.title", lang, game))}</h2>
      <p>{esc(self.t("upcoming.timeline.sub", lang, game))}</p>
    </div>
    <ol class="timeline">{timeline}
    </ol>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.t("upcoming.facts.title", lang, game))}</h2>
      <p>{esc(self.t("upcoming.facts.sub", lang, game))}</p>
    </div>
    <div class="table-wrap">
      <table class="data up-facts">
        <thead>
          <tr>
            <th>{esc(self.t("home.facts.col", lang, game))}</th>
            <th>{esc(self.t("label.source", lang, game))}</th>
            <th>{esc(self.t("label.verified_at", lang, game))}</th>
          </tr>
        </thead>
        <tbody>{facts_rows}
        </tbody>
      </table>
    </div>
  </div>
</section>



<section class="section">
  <div class="wrap">
    <div class="card card-pad">
      <h2 style="font-size:1.05rem">{esc(self.t("game.official_links", lang, game))}</h2>
      <ul class="official-links">
        {official_links}
      </ul>
    </div>
  </div>
</section>
{self.faq_section(self.game_faq(game, lang), lang)}
{self.game_related_section(game, lang, "home")}
"""

    # ---------------- 페이지: 캐릭터 ---------------- #
    def characters_body(self, game: Game, lang: str) -> str:
        chars = game.characters
        legend = chars.get("status_legend", {})
        people = chars.get("characters", [])
        filters = [("all", self.t("characters.filter.all", lang, game), len(people))]
        for status_key in ("official_playable", "reported", "npc"):
            count = sum(1 for c in people if c.get("status") == status_key)
            filters.append((status_key, self.t(f"characters.filter.{self._filter_key(status_key)}", lang, game), count))
        chips = "".join(
            f'<button class="chip" type="button" data-status-filter="{key}" aria-pressed="{"true" if key == "all" else "false"}">'
            f"{esc(label)} {count}</button>"
            for key, label, count in filters
        )
        cards = "".join(self.character_card(person, lang, game) for person in people)
        total_note = f'{len(people)}'
        return f"""
<section class="section">
  <div class="wrap">
    {self.breadcrumb(lang, game, "characters")}
    <div class="section-head">
      <h1>{esc(self.t("characters.title", lang, game))} <span class="h1-count">{total_note}</span></h1>
      <p>{esc(self.t("characters.sub", lang, game))}</p>
    </div>
    <div class="notice notice--info" style="margin-bottom:1.25rem">
      <div><strong>{esc(self.t("characters.note_title", lang, game))}</strong> — {esc(self.t("characters.note", lang, game))}</div>
    </div>
    <div class="filters">
      {chips}
      <input class="search-input" type="search" data-char-search placeholder="{esc(self.t("characters.search", lang, game))}" aria-label="{esc(self.t("characters.search", lang, game))}">
      <span class="filter-count" data-char-count data-template="{esc(self.t("characters.count", lang, game))}"></span>
    </div>
    <div class="char-grid">{cards}
    </div>
    <p class="char-empty" data-char-empty hidden>{esc(self.t("characters.empty", lang, game))}</p>
    <p class="small muted" style="margin-top:1.25rem">{esc(self.t("characters.stats_note", lang, game))}</p>
  </div>
</section>
{self.game_related_section(game, lang, "characters")}
"""

    @staticmethod
    def _filter_key(status: str) -> str:
        return {"official_playable": "official", "reported": "reported", "npc": "npc"}.get(status, status)

    def character_card(self, person: dict, lang: str, game: Game) -> str:
        status = person.get("status", "reported")
        badge_class = {"official_playable": "official", "reported": "reported", "npc": "npc"}.get(status, "")
        badge_label = self.t(f"characters.filter.{self._filter_key(status)}", lang, game)
        name = tr(person.get("name"), lang)
        name_en = tr(person.get("name"), "en")
        sub = "" if (lang == "en" or name == name_en) else f"<small>{esc(name_en)}</small>"
        weapon = tr(person.get("weapon"), lang) or self.t("characters.weapon_unknown", lang, game)
        playable = person.get("playable")
        play_badge = ""
        if playable is True:
            play_badge = f'<span class="badge official">{esc(self.t("characters.playable_yes", lang, game))}</span>'
        elif playable is None:
            play_badge = f'<span class="badge reported">{esc(self.t("characters.playable_unknown", lang, game))}</span>'
        note = tr(person.get("name_note"), lang)
        search_blob = " ".join(
            filter(None, [tr(person.get("name"), "en"), name, tr(person.get("role"), lang),
                          person.get("affiliation", ""), weapon, tr(person.get("weapon"), "en")])
        ).lower()
        return f"""
      <article class="card char-card" id="char-{esc(person['id'])}" data-char-card data-status="{esc(status)}" data-search="{esc(search_blob)}">
        <div class="char-top">
          <h3 class="char-name">{esc(name)}{sub}</h3>
          <span class="badge {badge_class}">{esc(badge_label)}</span>
        </div>
        <p class="char-role">{esc(tr(person.get("role"), lang))}</p>
        <div class="char-row"><span class="k">{esc(self.t("characters.col.affiliation", lang, game))}</span><span>{esc(person.get("affiliation", "—"))}</span></div>
        <div class="char-row"><span class="k">{esc(self.t("characters.col.weapon", lang, game))}</span><span>{esc(weapon)}</span></div>
        {f'<p class="char-note">{esc(note)}</p>' if note else ""}
        <div class="char-foot">
          {play_badge}
          <span>{esc(person.get("verified_at", ""))}</span>
          <a class="src-link" href="{esc(person.get("source_url") or (game.meta.get("official_links") or [{}])[0].get("url", "#"))}" rel="noopener nofollow" target="_blank">{esc(self.t("common.view_source", lang, game))}</a>
        </div>
      </article>"""

    # ---------------- 페이지: 계산기 ---------------- #
    def calculator_body(self, game: Game, lang: str) -> str:
        w = game.weapons
        weapons = w.get("weapons", [])
        targets = w.get("targets", [])
        k_default = w.get("formula", {}).get("defense_constant_default", 1000)
        first_w = weapons[0] if weapons else {"id": "", "base_damage": 0, "rpm": 0, "crit_rate": 0, "crit_multiplier": 1, "pellet_count": 1}
        first_t = targets[0] if targets else {"hp": 1, "defense": 0, "resistance": 0}

        preset_options = "".join(
            f'<option value="{esc(x["id"])}">{esc(tr(x.get("name"), lang))}</option>' for x in weapons
        )
        target_options = "".join(
            f'<option value="{esc(t["id"])}">{esc(tr(t.get("name"), lang))}</option>' for t in targets
        )

        def field(label_key, input_id, value, step="1", minimum="0", extra=""):
            return (
                '<div class="field">'
                f'<label for="{input_id}">{esc(self.t(label_key, lang, game))}</label>'
                f'<input id="{input_id}" type="number" inputmode="decimal" value="{value}" step="{step}" min="{minimum}"{extra}>'
                "</div>"
            )

        unit = self.t("calc.sec", lang, game)
        shared = {
            "defense": first_t.get("defense", 0),
            "k": k_default,
            "resistance": first_t.get("resistance", 0),
            "hp": first_t.get("hp", 1),
        }

        def stats_for(weapon: dict) -> dict:
            return compute_stats(
                base=weapon.get("base_damage", 0), pellets=weapon.get("pellet_count", 1),
                rpm=weapon.get("rpm", 0), crit_rate=weapon.get("crit_rate", 0),
                crit_mult=weapon.get("crit_multiplier", 1), **shared,
            )

        active = stats_for(first_w)
        output_values = {
            "out-effective": fmt_num(active["eff_dps"]),
            "out-ttk": fmt_num(active["ttk"]) + (f" {unit}" if active["ttk"] is not None else ""),
            "out-expected": fmt_num(active["expected_dps"]),
            "out-noncrit": fmt_num(active["non_crit_dps"]),
            "out-shots": fmt_num(active["shots"], 0),
            "out-mitigation": f'{active["mitigation"] * 100:.1f}%',
        }
        outputs = [
            ("out-effective", "calc.out.dps_effective", True),
            ("out-ttk", "calc.out.ttk", True),
            ("out-expected", "calc.out.dps_expected", False),
            ("out-noncrit", "calc.out.dps_raw", False),
            ("out-shots", "calc.out.stk", False),
            ("out-mitigation", "calc.out.mitigation", False),
        ]
        output_html = "".join(
            f'<div class="output{" primary" if primary else ""}"><div class="k">{esc(self.t(key_out, lang, game))}</div>'
            f'<div class="v"><span id="{oid}">{esc(output_values[oid])}</span></div></div>'
            for oid, key_out, primary in outputs
        )

        preset_stats = [(weapon, stats_for(weapon)) for weapon in weapons]
        max_ttk = max([s["ttk"] for _, s in preset_stats if s["ttk"] is not None] or [0])
        preset_rows, chart_rows = [], []
        for weapon, stat in preset_stats:
            is_active = weapon.get("id") == first_w.get("id")
            preset_rows.append(
                f"\n          <tr{' class=\"is-active\"' if is_active else ''}>"
                f"<td>{esc(tr(weapon.get('name'), lang))}</td>"
                f'<td class="num">{fmt_int(weapon.get("base_damage", 0) * weapon.get("pellet_count", 1))}</td>'
                f'<td class="num">{fmt_int(weapon.get("rpm", 0))}</td>'
                f'<td class="num">{round(weapon.get("crit_rate", 0) * 100)}% / {weapon.get("crit_multiplier", 1):.1f}x</td>'
                f'<td class="num">{fmt_num(stat["eff_dps"])}</td>'
                f'<td class="num">{fmt_num(stat["ttk"]) + (" " + unit if stat["ttk"] is not None else "")}</td>'
                "</tr>"
            )
            width = max(2.0, (stat["ttk"] / max_ttk) * 100) if (stat["ttk"] is not None and max_ttk) else 0
            chart_rows.append(
                f"\n          <div class=\"chart-row{' is-active' if is_active else ''}\">"
                f'<span class="chart-label">{esc(tr(weapon.get("name"), lang))}</span>'
                f'<span class="chart-track"><span class="chart-bar" style="width:{width:.1f}%"></span></span>'
                f'<span class="chart-value">{esc(fmt_num(stat["ttk"]) + (" " + unit if stat["ttk"] is not None else ""))}</span>'
                "</div>"
            )

        sample_label = (tr(w.get("sample_label"), lang) if isinstance(w.get("sample_label"), dict)
                        else self.t("badge.sample_long", lang, game))
        sample_notice = self.t_opt("calc.sample_notice", lang, game) or ""

        calc_payload = {
            "defenseConstant": k_default,
            "unit": unit,
            "activeId": first_w.get("id", ""),
            "weapons": [
                {
                    "id": x["id"],
                    "name": tr(x.get("name"), lang),
                    "base": x.get("base_damage", 0),
                    "pellets": x.get("pellet_count", 1),
                    "rpm": x.get("rpm", 0),
                    "critRate": x.get("crit_rate", 0),
                    "critMult": x.get("crit_multiplier", 1),
                }
                for x in weapons
            ],
            "targets": [
                {"id": t["id"], "name": tr(t.get("name"), lang), "hp": t.get("hp", 1),
                 "defense": t.get("defense", 0), "resistance": t.get("resistance", 0)}
                for t in targets
            ],
        }

        return f"""
<section class="section">
  <div class="wrap">
    {self.breadcrumb(lang, game, "calculator")}
    <div class="section-head">
      <h1>{esc(self.t("calc.title", lang, game))} <span class="h1-count">{esc(game.title(lang))}</span></h1>
      <p>{esc(self.t("calc.sub", lang, game))}</p>
    </div>
    <div class="notice" style="margin-bottom:1.25rem">
      <div><strong>{esc(sample_label)}</strong><br>{esc(sample_notice)}</div>
    </div>

    <div class="calc-layout">
      <form class="card card-pad" id="calc-form" onsubmit="return false">
        <div class="field">
          <label for="in-preset">{esc(self.t("calc.in.preset", lang, game))}</label>
          <select id="in-preset">{preset_options}</select>
        </div>
        <div class="field-pair">
          {field("calc.in.base_damage", "in-base", first_w.get("base_damage", 0), step="0.1")}
          {field("calc.in.pellets", "in-pellets", first_w.get("pellet_count", 1))}
        </div>
        <div class="field-pair">
          {field("calc.in.rpm", "in-rpm", first_w.get("rpm", 0), step="1")}
          {field("calc.in.crit_rate", "in-crit-rate", round(first_w.get("crit_rate", 0) * 100, 1), step="0.1", minimum="0")}
        </div>
        <div class="field-pair">
          {field("calc.in.crit_mult", "in-crit-mult", first_w.get("crit_multiplier", 1), step="0.05", minimum="1")}
          {field("calc.in.defense_k", "in-k", k_default, step="10", minimum="1")}
        </div>
        <hr style="border:0;border-top:1px solid var(--border);margin:1rem 0">
        <div class="field">
          <label for="in-target">{esc(self.t("calc.in.target", lang, game))}</label>
          <select id="in-target">{target_options}</select>
        </div>
        <div class="field-pair">
          {field("calc.in.defense", "in-defense", first_t.get("defense", 0), step="10")}
          {field("calc.in.resistance", "in-resistance", round(first_t.get("resistance", 0) * 100, 1), step="0.5")}
        </div>
        {field("calc.in.target_hp", "in-hp", first_t.get("hp", 1), step="100", minimum="1")}
        <div class="meta-row" style="margin-top:.4rem">
          <button class="btn" type="button" id="btn-reset">{esc(self.t("calc.reset", lang, game))}</button>
        </div>
      </form>

      <div>
        <div class="output-grid">{output_html}</div>
        <p class="small muted" style="margin:.7rem 0 0">{esc(self.t("calc.hint", lang, game))}</p>

        <div class="card card-pad" style="margin-top:1.25rem">
          <h2 style="font-size:1.05rem">{esc(self.t("calc.chart.title", lang, game))}</h2>
          <p class="small muted" style="margin-top:-.3rem">{esc(self.t("calc.chart.note", lang, game))}</p>
          <div class="chart" id="chart">{''.join(chart_rows)}
          </div>
        </div>
      </div>
    </div>

    <div class="section-head" style="margin-top:2.5rem">
      <h2>{esc(self.t("calc.compare.title", lang, game))}</h2>
      <p>{esc(self.t("calc.compare.sub", lang, game))}</p>
    </div>
    <div class="table-wrap">
      <table class="data">
        <thead>
          <tr>
            <th>{esc(self.t("calc.compare.col.weapon", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.base", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.rpm", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.crit", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.dps", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.ttk", lang, game))}</th>
          </tr>
        </thead>
        <tbody id="compare-body">{''.join(preset_rows)}
        </tbody>
      </table>
    </div>

    <div class="card card-pad" style="margin-top:1.5rem">
      <h2 style="font-size:1.05rem">{esc(self.t("calc.formula.title", lang, game))}</h2>
      <div class="formula">{self.t("calc.formula.html", lang, game) if game.S.has("calc.formula.html") else self.P.raw_value("calc.formula.html", lang)}</div>
    </div>
  </div>
</section>
<script>window.__CALC__ = {json.dumps(calc_payload, ensure_ascii=False)};</script>
{self.game_related_section(game, lang, "calculator")}
"""

    # ---------------- 페이지: 지도 ---------------- #
    def map_body(self, game: Game, lang: str) -> str:
        loc = game.locations
        districts = []
        for city in loc.get("cities", []):
            for district in city.get("districts", []):
                districts.append((district["id"], f'{tr(city.get("name"), lang)} · {tr(district.get("name"), lang)}'))
        district_options = f'<option value="all">{esc(self.t("map.district.all", lang, game))}</option>' + "".join(
            f'<option value="{esc(did)}">{esc(label)}</option>' for did, label in districts
        )
        district_map = {did: label for did, label in districts}

        layers = loc.get("layers", [])
        layer_buttons = (
            f'<button class="chip" type="button" data-layer-filter="all" aria-pressed="true">'
            f'{esc(self.t("map.layer.all", lang, game))}</button>'
        ) + "".join(
            f'<button class="chip" type="button" data-layer-filter="{esc(layer["id"])}" aria-pressed="false">'
            f'{esc(tr(layer.get("label"), lang))}</button>'
            for layer in layers
        )
        layer_map = {layer["id"]: tr(layer.get("label"), lang) for layer in layers}

        types = loc.get("marker_types", [])
        legend = "".join(
            f'<li><span class="legend-dot" style="background:{esc(t.get("color", "#888"))}"></span>{esc(tr(t.get("label"), lang))}</li>'
            for t in types
        )
        type_map = {t["id"]: t for t in types}

        markers = loc.get("markers", [])
        pins = "".join(
            f'<button class="map-pin" type="button" data-marker-id="{esc(m["id"])}" '
            f'data-district="{esc(m["district"])}" data-layer="{esc(m["layer"])}" '
            f'style="left:{m["x"]}%;top:{m["y"]}%;background:{esc(type_map.get(m["type"], {}).get("color", "#888"))}" '
            f'aria-label="{esc(tr(m.get("name"), lang))}" title="{esc(tr(m.get("name"), lang))}"></button>'
            for m in markers
        )

        marker_items = "".join(
            f"""
        <li class="marker-item" data-marker-item="{esc(m["id"])}" data-district="{esc(m["district"])}" data-layer="{esc(m["layer"])}">
          <span class="dot" style="background:{esc(type_map.get(m["type"], {}).get("color", "#888"))}"></span>
          <span class="name">{esc(tr(m.get("name"), lang))}</span>
          <span class="where">{esc(district_map.get(m["district"], ""))} · {esc(layer_map.get(m["layer"], ""))}</span>
          <input type="checkbox" aria-label="{esc(self.t("map.progress.label", lang, game))}">
        </li>"""
            for m in markers
        )

        blob_layout = {
            "downtown": (6, 10, 28, 34), "residential": (38, 8, 26, 30),
            "financial": (10, 52, 32, 34), "nightlife": (46, 44, 20, 42),
            "longqi-village": (70, 12, 26, 32), "temple-district": (72, 52, 24, 32),
        }
        blobs = ""
        for city in loc.get("cities", []):
            for district in city.get("districts", []):
                box = blob_layout.get(district["id"])
                if not box:
                    continue
                x, y, width, height = box
                blobs += (
                    f'<div class="map-blob" style="left:{x}%;top:{y}%;width:{width}%;height:{height}%">'
                    f'<span>{esc(tr(district.get("name"), lang))}</span></div>'
                )

        sample_label = (tr(loc.get("sample_label"), lang) if isinstance(loc.get("sample_label"), dict)
                        else self.t("badge.sample_long", lang, game))
        placeholder_note = self.t_opt("map.placeholder_notice", lang, game) or self.t("map.sub", lang, game)
        roadmap_html = self.t("map.roadmap.html", lang, game) if game.S.has("map.roadmap.html") else self.P.raw_value("map.roadmap.html", lang)

        return f"""
<section class="section">
  <div class="wrap">
    {self.breadcrumb(lang, game, "map")}
    <div class="section-head">
      <h1>{esc(self.t("map.title", lang, game))}</h1>
      <p>{esc(self.t("map.sub", lang, game))}</p>
    </div>
    <div class="notice" style="margin-bottom:1.25rem">
      <div><strong>{esc(sample_label)}</strong> — {esc(placeholder_note)}</div>
    </div>

    <div class="map-layout">
      <div class="card" style="padding:.6rem">
        <div class="map-stage" role="group" aria-label="{esc(self.t("map.title", lang, game))}">
          {blobs}
          {pins}
        </div>
        <p class="small muted" style="margin:.7rem .4rem .2rem">{esc(self.t("map.markers.placeholder", lang, game))} · {esc(sample_label)}</p>
      </div>

      <aside>
        <div class="card card-pad">
          <div class="field">
            <label for="in-district">{esc(self.t("map.district.title", lang, game))}</label>
            <select id="in-district" data-filter-district>{district_options}</select>
          </div>
          <div class="field" style="margin-bottom:.4rem">
            <span class="k small muted">{esc(self.t("map.layer.title", lang, game))}</span>
            <div class="layer-tabs" style="margin-top:.35rem">{layer_buttons}</div>
          </div>
        </div>

        <div class="card card-pad" style="margin-top:1rem">
          <h2 style="font-size:.95rem">{esc(self.t("map.legend.title", lang, game))}</h2>
          <ul class="map-legend">{legend}</ul>
        </div>

        <div class="card card-pad" style="margin-top:1rem">
          <h2 style="font-size:.95rem">{esc(self.t("map.markers.title", lang, game))}</h2>
          <div class="progress-bar"><span data-progress-bar style="width:0%"></span></div>
          <p class="small muted" data-progress-text data-template="{esc(self.t("map.progress.count", lang, game))}">{esc(self.t("map.progress.count", lang, game).replace("{done}", "0").replace("{total}", str(len(markers))))}</p>
          <ul class="marker-list" style="list-style:none;padding:0;margin:.4rem 0 0">{marker_items}
          </ul>
          <p class="small muted" data-map-empty hidden style="margin:.6rem 0 0">{esc(self.t("map.markers.empty", lang, game))}</p>
          <p class="small" style="color:var(--muted-2);margin:.5rem 0 .6rem">{esc(self.t("map.progress.saved", lang, game))}</p>
          <button class="btn" type="button" data-progress-reset>{esc(self.t("map.progress.reset", lang, game))}</button>
        </div>
      </aside>
    </div>

    <div class="card card-pad" style="margin-top:1.5rem">
      <h2 style="font-size:1.05rem">{esc(self.t("map.roadmap.title", lang, game))}</h2>
      <div class="formula">{roadmap_html}</div>
    </div>
  </div>
</section>
<script>window.__MAP__ = {json.dumps({"storageKey": f"gmeta:{game.slug}:visited:v1"}, ensure_ascii=False)};</script>
{self.game_related_section(game, lang, "map")}
"""

    # ---------------- 가이드·정책 페이지 ---------------- #
    def guides_for(self, game_slug: str | None) -> list[Guide]:
        if game_slug is None:
            return list(self.guides)
        return [guide for guide in self.guides if guide.game == game_slug]

    def guide_tag_label(self, tag: str, lang: str) -> str:
        key = f"guide.tag.{tag}"
        if self.P.has(key):
            return self.P.get(key, lang)
        return tag.replace("-", " ")

    def guide_card(self, guide: Guide, lang: str, *, index: bool = False) -> str:
        """가이드 카드. index=True 는 가이드 목록 전용(087-C) — 그룹 안에서 게임 태그·
        '읽기 →' 반복을 빼고, 요약을 110자로 자르지 않고 그대로 보여 줍니다."""
        summary_text = guide.summary(lang) if index else self.meta_description(guide.summary(lang), 110)
        min_label = esc(tpl(self.P.get("guides.min", lang), n=guide.minutes(lang)))
        date_label = esc(guide.published_at)
        if index:
            return f"""
      <a class="card guide-card guide-card--index" href="{self.guide_url(lang, guide)}">
        <h3 class="guide-card-title">{esc(guide.title(lang))}</h3>
        <p class="guide-card-summary">{esc(" ".join(summary_text.split()))}</p>
        <div class="guide-card-foot">
          <span class="mono">{date_label}</span>
          <span class="guide-min">{min_label}</span>
        </div>
      </a>"""
        game_name = ""
        if guide.game and guide.game in self.by_slug:
            game_name = self.by_slug[guide.game].title(lang)
        else:
            # 독립 허브(site/extra/)에서 다루는 게임의 글은 그 게임 이름을 붙입니다.
            for app_slug, app_meta in EXTRA_APPS.items():
                if guide.slug.startswith(app_slug + "-"):
                    game_name = self.P.get(app_meta.get("label_key", f"nav.{app_slug}"), lang)
                    break
        badge = (f'<span class="guide-game">{esc(game_name)}</span>' if game_name
                 else f'<span class="guide-game is-platform">{esc(self.site_name)}</span>')
        return f"""
      <a class="card guide-card" href="{self.guide_url(lang, guide)}">
        <div class="guide-card-top">
          {badge}
          <span class="guide-min">{min_label}</span>
        </div>
        <h3 class="guide-card-title">{esc(guide.title(lang))}</h3>
        <p class="guide-card-summary">{esc(summary_text)}</p>
        <div class="guide-card-foot">
          <span class="mono">{date_label}</span>
          <span class="go">{esc(self.P.get('guides.read', lang))} →</span>
        </div>
      </a>"""

    def guides_section(self, lang: str, guides: list[Guide], *, section_id: str,
                       title_key: str, sub_key: str, more_href: str | None = None,
                       fold_limit: int = 0) -> str:
        if not guides:
            return ""
        cards = "".join(self.guide_card(guide, lang) for guide in guides)
        extra = max(0, len(guides) - fold_limit) if fold_limit > 0 else 0
        fold_attrs = f' data-fold-wrap="guides" data-fold-limit="{fold_limit}" data-fold-mobile-only="true"' if extra > 0 else ""
        fold_btn = (
            f'\n      <button class="btn btn--sm section-fold-btn section-fold-btn--mobile" type="button" data-fold-toggle="guides" aria-expanded="false" '
            f'data-more="{esc(tpl(self.P.get("hub.fold.more_guides", lang), n=extra))}" '
            f'data-less="{esc(self.P.get("hub.fold.less", lang))}" hidden>'
            f'{esc(tpl(self.P.get("hub.fold.more_guides", lang), n=extra))} <span aria-hidden="true">▾</span></button>'
            if extra > 0 else ""
        )
        more_link = (f'<a class="btn" href="{more_href}">'
                     f'{esc(self.P.get("guides.more", lang))}</a>') if more_href else ""
        more = (f'\n      <div class="section-more">{fold_btn}{more_link}</div>') if (more_link or fold_btn) else ""
        return f"""
<section class="section" id="{esc(section_id)}">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.P.get(title_key, lang))}</h2>
      <p>{esc(self.P.get(sub_key, lang))}</p>
    </div>
    <div class="guide-grid"{fold_attrs}>{cards}
    </div>{more}
  </div>
</section>"""

    def guide_game_slug(self, guide: Guide) -> str | None:
        """가이드가 속한 게임 — registry 게임이거나 slug 접두사의 독립 허브(062-B).

        실버 팰리스 가이드는 game 이 비어 있어(독립 허브) 예전에는 관련 글이
        전체 가이드에서 뽑혔고, 목록의 게임별 묶음에도 안 잡혔습니다.
        """
        if guide.game:
            return guide.game
        for app_slug in EXTRA_APPS:
            if guide.slug.startswith(app_slug + "-"):
                return app_slug
        return None

    def guide_game_label(self, guide: Guide, lang: str) -> str:
        """가이드의 게임 표시 이름 — registry 게임 → 독립 허브 라벨(140-A: game=EXTRA_APPS slug 지원)."""
        if guide.game and guide.game in self.by_slug:
            return self.by_slug[guide.game].title(lang)
        slug = self.guide_game_slug(guide)
        if slug and slug in EXTRA_APPS:
            return self.app_label(slug, lang)
        return ""

    def related_guides(self, guide: Guide, limit: int = 3) -> list[Guide]:
        """같은 게임 가이드만 관련 글로 — 게임 없는 글은 최신 글에서(062-B).

        063-A: 공통 태그가 많은 글을 먼저 보여 줍니다.
        065-G: 태그만 보면 인기 글 몇 편에 링크가 몰리고(최대 10개) 받는
        링크가 0개인 글이 생겨, 이미 배정된 링크 수만큼 감점해 내부링크를
        고르게 나눕니다(결정적 탐욕 배정, 언어와 무관하게 같은 결과).
        같은 게임 글이 모자란 단일 글 그룹(GTA 6 등)은 게임 없는 일반
        가이드로 채워 관련 글 블록이 비지 않게 합니다.
        """
        cache = getattr(self, "_related_guides_cache", None)
        if cache is None:
            cache = {}
            indegree: dict[str, int] = {}
            order = {g.slug: i for i, g in enumerate(self.guides)}
            for src in self.guides:
                group = self.guide_game_slug(src)
                pool = [g for g in self.guides if g.slug != src.slug
                        and (group is None or self.guide_game_slug(g) == group)]
                if len(pool) < 3:
                    # 채움 후보는 전체 가이드 — 태그 겹침 정렬이 release·
                    # platform 같은 공통 주제로 골라 줍니다.
                    pool += [g for g in self.guides
                             if g.slug != src.slug and g not in pool]
                tags = set(src.tags)
                pool.sort(key=lambda g: (
                    indegree.get(g.slug, 0) - 1.5 * len(tags & set(g.tags)),
                    order[g.slug]))
                picked = pool[:3]
                cache[src.slug] = picked
                for g in picked:
                    indegree[g.slug] = indegree.get(g.slug, 0) + 1
            self._related_guides_cache = cache
        return cache.get(guide.slug, [])[:limit]

    def guide_index_faq(self, lang: str) -> list[dict]:
        """063-A: 가이드 목록 FAQ — 화면과 FAQPage JSON-LD 가 같은 문장."""
        return [{"q": self.P.get(f"guides.index_faq.{n}.q", lang),
                 "a": self.P.get(f"guides.index_faq.{n}.a", lang)}
                for n in (1, 2, 3)]

    # 064-C 검색 유입: FAQ 가 없던 홈·게임 콘텐츠 페이지 FAQ + 관련 내부링크.
    # 화면 문장과 FAQPage JSON-LD 는 아래 단일 소스를 함께 씁니다.
    def faq_section(self, items: list[dict], lang: str) -> str:
        if not items:
            return ""
        details = "".join(
            f'<details><summary>{esc(item["q"])}</summary>'
            f'<p>{esc(item["a"])}</p></details>'
            for item in items
        )
        return (f'\n<section class="section" data-seo-faq>\n  <div class="wrap">\n'
                f'    <div class="section-head"><h2>{esc(self.P.get("guides.faq", lang))}</h2></div>\n'
                f'    <div class="nx-faq">{details}</div>\n  </div>\n</section>')

    @staticmethod
    def faq_jsonld_node(items: list[dict]) -> dict | None:
        if not items:
            return None
        return {
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": item["q"],
                 "acceptedAnswer": {"@type": "Answer", "text": item["a"]}}
                for item in items
            ],
        }

    def game_faq(self, game: Game, lang: str) -> list[dict]:
        """게임 홈 FAQ 단일 소스(064-C).

        액티브 게임은 이미 화면에 있는 패널 FAQ(home.json)를 그대로 쓰고
        (지금까지 JSON-LD 만 없었습니다), 출시 전 게임은 확인된 메타
        (상태·출시 메모·플랫폼·개발/퍼블리싱)만으로 답을 만듭니다.
        새 수치를 만들지 않습니다.
        """
        for panel in (game.home or {}).get("panels", []):
            faq = panel.get("faq") or []
            if faq:
                return [{"q": tr(item.get("q"), lang), "a": tr(item.get("a"), lang)}
                        for item in faq
                        if tr(item.get("q"), lang) and tr(item.get("a"), lang)]
        if game.status != "upcoming":
            return []
        name = game.title(lang)
        release_a = " ".join(filter(None, [
            tr(game.meta.get("status_label"), lang),
            tr(game.meta.get("release_note"), lang),
        ]))
        platforms = " · ".join(p.get("label", "") for p in game.meta.get("platforms", [])
                               if p.get("label"))
        items = []
        if release_a:
            items.append({"q": tpl(self.P.get("game.faq.release.q", lang), game=name),
                          "a": release_a})
        if platforms:
            items.append({
                "q": tpl(self.P.get("game.faq.platform.q", lang), game=name),
                "a": tpl(self.P.get("game.faq.platform.a", lang), platforms=platforms,
                         developer=game.meta.get("developer", ""),
                         publisher=game.meta.get("publisher", "")),
            })
        items.append({"q": tpl(self.P.get("game.faq.official.q", lang), game=name),
                      "a": self.P.get("game.faq.official.a", lang)})
        return items

    def game_related_section(self, game: Game, lang: str, page: str = "home") -> str:
        """게임 페이지 끝 관련 내부링크(064-C) — 다른 게임·모듈·가이드 목록.

        앵커는 게임명만 쓰지 않고 '공략 허브'까지 붙여 검색어에 가깝게 합니다.
        """
        links: list[tuple[str, str]] = []
        if page != "home":
            links.append((self._seo_anchor(game.slug, game.title(lang), lang),
                          self.url(lang, game, "home")))
            for module in ("characters", "calculator", "map"):
                if module in game.modules and module != page:
                    links.append((f"{game.title(lang)} {self.t(NAV_KEY[module], lang, game)}",
                                  self.url(lang, game, module)))
        for other in self.games:
            if other.slug != game.slug:
                links.append((self._seo_anchor(other.slug, other.title(lang), lang),
                              self.url(lang, other, "home")))
        links.append((self.P.get("seo.related.guides", lang),
                      self.static_url(lang, "guides")))
        items = "".join(f'<li><a href="{esc(href)}">{esc(label)}</a></li>'
                        for label, href in links)
        return (f'\n<section class="section" data-seo-related-game="{esc(game.slug)}">\n'
                f'  <div class="wrap">\n'
                f'    <div class="section-head"><h2>{esc(self.P.get("seo.related.title", lang))}</h2></div>\n'
                f'    <ul class="guide-stats">{items}</ul>\n  </div>\n</section>')

    def guide_index_body(self, lang: str) -> str:
        # 087-C: 25장 한 덩어리 목록 → 게임별 그룹 헤딩 + 필터 칩(전체·실버 팰리스·무한대·GTA 6·비교).
        # 목록 카드는 index=True 변형 — 게임 태그·'읽기 →' 반복 없이 카드 전체 클릭,
        # 요약은 110자 절단·2줄 클램프 없이 그대로 보여 줍니다.
        order: list[str] = []
        grouped: dict[str, list[Guide]] = {}
        for guide in self.guides:
            key = self.guide_game_slug(guide) or "_platform"
            if key not in grouped:
                grouped[key] = []
                order.append(key)
            grouped[key].append(guide)
        # 글 수 많은 게임 먼저, 같은 수면 처음 등장 순 — 게임 아닌 비교 글은 맨 뒤.
        order.sort(key=lambda k: (-len(grouped[k]), 1 if k == "_platform" else 0))

        def group_meta(key: str) -> tuple[str, str]:
            if key == "_platform":
                return self.guide_tag_label("comparison", lang), ""
            if key in EXTRA_APPS:
                return self.app_label(key, lang), self.extra_app_href(key)
            game = self.by_slug.get(key)
            if game is not None:
                return game.title(lang), self.url(lang, game, "home")
            return key, ""

        filter_label = {"ko": "게임별 가이드 필터", "en": "Filter guides by game",
                        "zh-Hant": "依遊戲篩選指南"}.get(lang, "Filter guides")
        chips = [f'<button type="button" class="guide-filter-btn" data-guide-filter="all" aria-pressed="true">'
                 f'{esc(self.P.get("genre.all", lang))} <span>{len(self.guides)}</span></button>']
        blocks: list[str] = []
        entries: list[str] = []
        for key in order:
            guides = grouped[key]
            label, href = group_meta(key)
            dom_key = "compare" if key == "_platform" else key
            # 칩은 한 줄에 들어가도록 "무한대(ANANTA)" 같은 괄호 병기명은 줄임.
            chip_label = label.split("(")[0].strip() or label
            chips.append(f'<button type="button" class="guide-filter-btn" data-guide-filter="{esc(dom_key)}" aria-pressed="false">'
                         f'{esc(chip_label)} <span>{len(guides)}</span></button>')
            if href:
                entries.append(f'<li><a href="{esc(href)}">{esc(label)}</a><span>{len(guides)}</span></li>')
            head = f'<a href="{esc(href)}">{esc(label)}</a>' if href else esc(label)
            cards = "".join(self.guide_card(guide, lang, index=True) for guide in guides)
            blocks.append(f'''
    <section class="guide-group" data-guide-group="{esc(dom_key)}" id="guide-group-{esc(dom_key)}">
      <h2 class="guide-group-head">{head}<span>{len(guides)}</span></h2>
      <div class="guide-grid guide-grid--index">{cards}
      </div>
    </section>''')
        groups_html = "".join(blocks)
        empty = "" if self.guides else f'<p class="muted">{esc(self.P.get("guides.empty", lang))}</p>'
        # 061-A: 가이드 목록에서 쿠폰·일정·업데이트로 가는 내부링크.
        # 062-B: 앵커는 짧은 네비 이름 대신 페이지 이름(리딤 코드 센터)으로.
        tool_links = "".join(
            f'<li><a href="{self.extra_app_href(app)}">{esc(self.app_label(app, lang))}</a></li>'
            for app in ("codes", "calendar", "feed"))
        by_game = "".join(entries)
        # 063-A: 검색으로 처음 온 방문자용 짧은 FAQ(화면=JSON-LD 같은 문장).
        faq_rows = "".join(
            f'<details><summary>{esc(item["q"])}</summary>'
            f'<p class="prerender-summary-text">{esc(item["a"])}</p></details>'
            for item in self.guide_index_faq(lang))
        return f"""
<section class="hero hero--hub guides-hero">
  <div class="wrap">
    <p class="eyebrow">{esc(self.P.get('guides.kicker', lang))}</p>
    <h1><span class="h1-name">{esc(self.P.get('guides.title', lang))}</span> <span class="h1-line">{esc(self.P.get('guides.sub', lang))}</span></h1>
    <div class="guide-filter" role="group" data-guide-filter-bar aria-label="{esc(filter_label)}">{''.join(chips)}</div>
  </div>
</section>

<section class="section guides-index">
  <div class="wrap">
    <div class="guide-groups" data-guide-groups>{groups_html}
    </div>
    {empty}
    <section class="guide-section guide-index-links">
      <h2>{esc(self.P.get('seo.related.title', lang))}</h2>
      <ul class="guide-stats">{by_game}</ul>
      <ul class="guide-stats">{tool_links}</ul>
    </section>
    <section class="guide-section guide-faq" id="faq">
      <h2>{esc(self.P.get('guides.faq', lang))}</h2>
      {faq_rows}
    </section>
  </div>
</section>
<script>
(function () {{
  var bar = document.querySelector('[data-guide-filter-bar]');
  if (!bar) return;
  var btns = Array.prototype.slice.call(bar.querySelectorAll('[data-guide-filter]'));
  var groups = Array.prototype.slice.call(document.querySelectorAll('[data-guide-group]'));
  function apply(key) {{
    btns.forEach(function (b) {{ b.setAttribute('aria-pressed', b.getAttribute('data-guide-filter') === key ? 'true' : 'false'); }});
    groups.forEach(function (g) {{ g.hidden = !(key === 'all' || g.getAttribute('data-guide-group') === key); }});
  }}
  btns.forEach(function (b) {{ b.addEventListener('click', function () {{ apply(b.getAttribute('data-guide-filter')); }}); }});
}})();
</script>"""

    def guide_body(self, guide: Guide, lang: str) -> str:
        game = self.by_slug.get(guide.game) if guide.game else None
        hub = self.static_url(lang, "guides")
        crumbs = [f'<a href="{self.url(lang, None, "hub")}">{esc(self.P.get("game.breadcrumb.hub", lang))}</a>',
                  f'<a href="{hub}">{esc(self.P.get("guides.title", lang))}</a>',
                  f'<span aria-current="page">{esc(guide.title(lang))}</span>']
        crumb_html = f'<nav class="breadcrumb" aria-label="Breadcrumb">{"<span>/</span>".join(crumbs)}</nav>'

        eyebrow = self.P.get("guides.badge", lang)
        if game is not None:
            eyebrow = f'{eyebrow} · {game.title(lang)}'
        game_link = (f'<a href="{self.url(lang, game, "home")}">{esc(game.title(lang))}</a>' if game else "")
        if not game_link:
            # 061-A: 독립 허브 게임의 가이드(실버 팰리스 등)는 game 이 비어 있어
            # 허브·쿠폰으로 돌아가는 내부링크가 없었다 — slug 접두사로 연결합니다.
            for app_slug in EXTRA_APPS:
                if guide.slug.startswith(app_slug + "-"):
                    game_link = (f'<a href="{self.extra_app_href(app_slug)}">'
                                 f'{esc(self.app_label(app_slug, lang))}</a>')
                    if app_slug in (self.seo_related.get("codes_for") or []):
                        game_link += (f'<a href="{self.extra_app_href("codes")}">'
                                      f'{esc(self.app_label("codes", lang))}</a>')
                    break

        toc = "".join(
            f'<li><a href="#{esc(section["id"])}">{esc(multi(section.get("title"), lang, guide._label))}</a></li>'
            for section in guide.sections
        )

        def section_anchor(section_id: str, title: str) -> str:
            # night-0330: 긴 가이드 섹션 제목 옆 앵커 — 클릭 시 해당 섹션
            # 링크 복사(app.js), JS 없으면 일반 #앵커 이동으로 동작.
            label = tpl(self.P.get("guides.anchor_copy", lang), title=title)
            copied = self.P.get("guides.anchor_copied", lang)
            return (f'<a class="guide-anchor" href="#{esc(section_id)}" data-guide-anchor '
                    f'data-copied-label="{esc(copied)}" aria-label="{esc(label)}" '
                    f'title="{esc(label)}"><span aria-hidden="true">#</span></a>')

        body_sections = "".join(
            f'<section class="guide-section" id="{esc(section["id"])}">\n'
            f'  <h2>{esc(multi(section.get("title"), lang, guide._label))}'
            f'{section_anchor(section["id"], multi(section.get("title"), lang, guide._label))}</h2>\n'
            f'  {render_blocks(section.get("blocks", []), lang, f"{guide._label} {section["id"]}")}\n</section>'
            for section in guide.sections
        )

        faq = ""
        if guide.faq:
            rows = "".join(
                f'<div class="faq-item">\n      <h3>{esc(multi(item.get("q"), lang, guide._label))}</h3>\n'
                f'      <p>{esc(multi(item.get("a"), lang, guide._label))}</p>\n    </div>'
                for item in guide.faq
            )
            faq = (f'<section class="guide-section guide-faq" id="faq">\n'
                   f'  <h2>{esc(self.P.get("guides.faq", lang))}'
                   f'{section_anchor("faq", self.P.get("guides.faq", lang))}</h2>\n    {rows}\n</section>')

        sources = "".join(
            f'<li><a class="src-link" href="{esc(source["url"])}" rel="noopener nofollow" target="_blank">'
            f'{esc(self.source_label(source.get("label", source["url"]), lang))}</a>'
            f'<time class="small muted mono" datetime="{esc(source.get("verified_at", ""))}">'
            f'{esc(source.get("verified_at", ""))}</time></li>'
            for source in guide.sources
        )
        source_block = ""
        if sources:
            source_block = (f'<section class="card card-pad guide-sources">\n'
                            f'  <h2>{esc(self.P.get("guides.sources", lang))}</h2>\n'
                            f'  <ul class="source-list">{sources}</ul>\n</section>')

        # 108-B: 가이드→도구 동선(tool-pages.json guides 선언의 역방향).
        guide_tools = [t for t in self.tool_pages_published()
                       if t["lang"] == lang and guide.slug in (t.get("guides") or [])]
        tools_block = ""
        if guide_tools:
            tool_items = "".join(
                f'<li><a href="{esc(t["url"])}">{esc(t["title"])} →</a></li>'
                for t in guide_tools)
            tools_block = (f'<section class="card card-pad guide-tools" data-guide-tools="1" data-component="RelatedTools">'
                           f'<h2>{esc(self.P.get("guides.tools", lang))}</h2>'
                           f'<ul class="guide-tool-links">{tool_items}</ul></section>')
        related = self.related_guides(guide)  # 062-B: 같은 게임 글만
        related_block = ""
        if related:
            cards = "".join(self.guide_card(other, lang) for other in related)
            # 063-A: 글 끝에서 게임 허브·쿠폰으로 이어지는 내부링크(검색 앵커).
            group = self.guide_game_slug(guide)
            next_links = ""
            if group:
                label = (self.app_label(group, lang) if group in EXTRA_APPS
                         else self.by_slug[group].title(lang))
                next_links = (f'<li><a href="{esc(self.game_href(lang, group))}">'
                              f'{esc(self._seo_anchor(group, label, lang))}</a></li>')
                if group in (self.seo_related.get("codes_for") or []):
                    next_links += (f'<li><a href="{esc(self.extra_app_href("codes"))}">'
                                   f'{esc(self.app_label("codes", lang))}</a></li>')
            next_block = (f'\n    <ul class="guide-stats">{next_links}</ul>'
                          if next_links else "")
            related_block = (f'\n<section class="section" data-component="RelatedGuides">\n  <div class="wrap">\n'
                             f'    <div class="section-head"><h2>{esc(self.P.get("guides.related", lang))}</h2></div>\n'
                             f'    <div class="guide-grid">{cards}\n    </div>{next_block}\n  </div>\n</section>')

        # 071-F: 발행/수정일을 <time datetime> 으로 — 화면 날짜와
        # article:*_time·JSON-LD 가 같은 값임을 기계가 읽을 수 있게.
        meta_bits = [
            f'<span>{esc(self.P.get("guides.published", lang))} <time class="mono" datetime="{esc(guide.published_at)}">{esc(guide.published_at)}</time></span>',
            f'<span>{esc(self.P.get("guides.updated", lang))} <time class="mono" datetime="{esc(guide.updated_at)}">{esc(guide.updated_at)}</time></span>',
            f'<span>{esc(tpl(self.P.get("guides.min", lang), n=guide.minutes(lang)))}</span>',
        ]
        if game_link:
            meta_bits.append(game_link)
        def _norm_tag(value: str) -> str:
            return re.sub(r"[\s\-_·.,()/]+", "", str(value)).lower()

        game_names = {_norm_tag(slug) for slug in EXTRA_APPS}
        for game in self.games:
            game_names.add(_norm_tag(game.slug))
            for lang_code in self.languages:
                game_names.add(_norm_tag(game.title(lang_code)))

        title_norm = _norm_tag(guide.title(lang))

        def _tag_is_game(tag: str) -> bool:
            """게임 이름이나 글 제목 앞머리를 되풀이하는 태그는 배지에서 뺍니다."""
            norm = _norm_tag(tag)
            return (norm in game_names or title_norm.startswith(norm)
                    or norm.endswith("공략") or norm.endswith("guide"))

        tag_list, seen_tags = [], set()
        for tag in guide.tags:
            norm = _norm_tag(tag)
            if _tag_is_game(tag) or norm in seen_tags:
                continue
            seen_tags.add(norm)
            tag_list.append(tag)
            if len(tag_list) == 4:
                break
        tags = "".join(
            f'<span class="badge guide-tag">{esc(self.guide_tag_label(tag, lang))}</span>'
            for tag in tag_list
        )

        return f"""
<section class="section guide-page">
  <div class="wrap">
    {crumb_html}
    <article class="guide">
      <header class="guide-head">
        <p class="eyebrow">{esc(eyebrow)}</p>
        <h1>{esc(guide.title(lang))}</h1>
        <p class="hero-sub guide-summary" data-component="GuideSummary">{esc(guide.summary(lang))}</p>
        <div class="guide-meta">{''.join(meta_bits)}</div>
        <div class="meta-row" style="margin-top:.6rem">{tags}</div>
      </header>
      <div class="guide-layout">
        <aside class="card card-pad guide-toc" data-component="GuideToc">
          <p class="guide-toc-title">{esc(self.P.get("guides.toc", lang))}</p>
          <ol>{toc}</ol>
          <p class="small muted" style="margin:.9rem 0 0">{esc(self.P.get("footer.data_policy", lang))}</p>
        </aside>
        <div class="guide-body prose">
          {body_sections}
          {faq}
        </div>
      </div>
      {tools_block}
      {source_block}
    </article>
  </div>
</section>{related_block}
"""

    def static_body(self, page_id: str, lang: str) -> str:
        pages = self.pages_data.get("pages") or {}
        entry = pages[page_id]
        label = f"data/pages.json pages.{page_id}"
        sections = "".join(
            f'<section class="guide-section" id="{esc(section["id"])}">\n'
            f'  <h2>{esc(multi(section.get("title"), lang, label))}</h2>\n'
            f'  {render_blocks(section.get("blocks", []), lang, f"{label} {section["id"]}")}\n</section>'
            for section in entry.get("sections", [])
        )
        updated = str(entry.get("updated_at") or self.build_date)
        crumbs = [f'<a href="{self.url(lang, None, "hub")}">{esc(self.P.get("game.breadcrumb.hub", lang))}</a>',
                  f'<span aria-current="page">{esc(multi(entry.get("title"), lang, label))}</span>']
        crumb_html = f'<nav class="breadcrumb" aria-label="Breadcrumb">{"<span>/</span>".join(crumbs)}</nav>'
        contact = ""
        if page_id == "contact" and self.contact_email:
            contact = (f'<div class="card card-pad contact-card">\n'
                       f'  <p class="guide-toc-title">{esc(self.P.get("contact.email_label", lang))}</p>\n'
                       f'  <p><a class="btn btn--primary" href="mailto:{esc(self.contact_email)}">'
                       f'{esc(self.contact_email)}</a></p>\n'
                       f'  <p class="small muted" style="margin:.6rem 0 0">{esc(self.P.get("contact.email_note", lang))}</p>\n'
                       f'</div>')
        body = f"""
<section class="section guide-page">
  <div class="wrap">
    {crumb_html}
    <article class="guide prose" style="max-width:none">
      <header class="guide-head">
        <p class="eyebrow">{esc(self.site_name)}</p>
        <h1>{esc(multi(entry.get("title"), lang, label))}</h1>
        <p class="hero-sub">{esc(multi(entry.get("summary"), lang, label))}</p>
        <div class="guide-meta">
          <span>{esc(self.P.get("guides.updated", lang))} <time class="mono" datetime="{esc(updated)}">{esc(updated)}</time></span>
        </div>
      </header>
      {sections}
      {contact}
    </article>
  </div>
</section>
"""
        return body.replace("{email}", self.contact_email)

    def guide_jsonld(self, guide: Guide, lang: str) -> dict:
        game = self.by_slug.get(guide.game) if guide.game else None
        url = f"{self.origin}{self.guide_url(lang, guide)}"
        items = [
            {"@type": "ListItem", "position": 1, "name": self.P.get("game.breadcrumb.hub", lang),
             "item": f"{self.origin}{self.url(lang, None, 'hub')}"},
            {"@type": "ListItem", "position": 2, "name": self.P.get("guides.title", lang),
             "item": f"{self.origin}{self.static_url(lang, 'guides')}"},
            {"@type": "ListItem", "position": 3, "name": guide.title(lang), "item": url},
        ]
        article = {
            "@type": "Article",
            "headline": guide.title(lang)[:110],
            "description": guide.summary(lang),
            "url": url,
            "mainEntityOfPage": {"@type": "WebPage", "@id": url},
            "inLanguage": HTML_LANGS.get(lang, lang),
            "datePublished": guide.published_at,
            "dateModified": guide.updated_at,
            "author": {"@type": "Organization", "name": self.site_name,
                       "url": f"{self.origin}{self.url(lang, None, 'hub')}"},
            "publisher": {"@type": "Organization", "name": self.site_name,
                          "url": f"{self.origin}{self.url(lang, None, 'hub')}",
                          "logo": {"@type": "ImageObject", "url": self.logo_url()}},
            "image": self.og_image_url(self.guide_game_slug(guide) or ""),
            "isAccessibleForFree": True,
        }
        if game is not None:
            article["about"] = {"@type": "VideoGame", "name": game.title(lang),
                               "url": f"{self.origin}{self.url(lang, game, 'home')}"}
            # 178-B: 확인된 장르만 genre 로(매핑 없으면 생략).
            genre = video_game_genre(game.slug, lang)
            if genre:
                article["about"]["genre"] = genre
        else:
            # 063-A: 독립 허브 게임(실버 팰리스 등) 가이드도 about 을 붙입니다.
            group = self.guide_game_slug(guide)
            if group in EXTRA_APPS:
                article["about"] = {"@type": "VideoGame",
                                    "name": self.app_label(group, lang),
                                    "url": f"{self.origin}{self.extra_app_href(group)}"}
                genre = video_game_genre(group, lang)
                if genre:
                    article["about"]["genre"] = genre
        if guide.tags:
            article["keywords"] = ", ".join(guide.tags)
        graph = [article, {"@type": "BreadcrumbList", "itemListElement": items}]
        if guide.faq:
            # 061-A: 화면에 이미 있는 FAQ 를 구조화 데이터로도 냅니다(같은 문장).
            graph.append({
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question",
                     "name": multi(item.get("q"), lang, guide._label),
                     "acceptedAnswer": {"@type": "Answer",
                                        "text": multi(item.get("a"), lang, guide._label)}}
                    for item in guide.faq
                ],
            })
        return {"@context": "https://schema.org", "@graph": graph}

    def guide_index_jsonld(self, lang: str) -> dict:
        return {
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "CollectionPage",
                 "name": self.P.get("guides.title", lang),
                 "description": self.P.get("meta.guides.desc", lang),
                 "url": f"{self.origin}{self.static_url(lang, 'guides')}",
                 "inLanguage": HTML_LANGS.get(lang, lang),
                 # 072-F: sitemap lastmod(가이드 최신 갱신일)와 같은 재료.
                 # 220-A: guide_updated 와 같은 재료(updated_at ∪ sources verified_at).
                 "dateModified": self.guides_updated()},
                # 072-F: 가이드 글에는 있던 BreadcrumbList 를 목록에도.
                {"@type": "BreadcrumbList", "itemListElement": [
                    {"@type": "ListItem", "position": 1,
                     "name": self.P.get("game.breadcrumb.hub", lang),
                     "item": f"{self.origin}{self.url(lang, None, 'hub')}"},
                    {"@type": "ListItem", "position": 2,
                     "name": self.P.get("guides.title", lang),
                     "item": f"{self.origin}{self.static_url(lang, 'guides')}"},
                ]},
                {"@type": "ItemList",
                 "numberOfItems": len(self.guides),
                 "itemListElement": [
                     {"@type": "ListItem", "position": index, "name": guide.title(lang),
                      "url": f"{self.origin}{self.guide_url(lang, guide)}"}
                     for index, guide in enumerate(self.guides, start=1)
                 ]},
                # 063-A: 목록 화면 FAQ 와 같은 문장의 FAQPage.
                {"@type": "FAQPage",
                 "mainEntity": [
                     {"@type": "Question", "name": item["q"],
                      "acceptedAnswer": {"@type": "Answer", "text": item["a"]}}
                     for item in self.guide_index_faq(lang)
                 ]},
            ],
        }

    def static_jsonld(self, page_id: str, lang: str) -> dict:
        pages = self.pages_data.get("pages") or {}
        entry = pages[page_id]
        label = f"data/pages.json pages.{page_id}"
        url = f"{self.origin}{self.static_url(lang, page_id)}"
        name = multi(entry.get("title"), lang, label)
        # 072-F: 정책 페이지도 dateModified(sitemap lastmod 와 같은 재료)와
        # BreadcrumbList 를 갖춥니다 — sitemap 등재 페이지 중 이 둘만 비어 있었습니다.
        return {
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "WebPage",
                 "name": name,
                 "description": multi(entry.get("description"), lang, label),
                 "url": url,
                 "inLanguage": HTML_LANGS.get(lang, lang),
                 "dateModified": self._lastmod(str(entry.get("updated_at") or "")),
                 "isPartOf": {"@type": "WebSite", "name": self.site_name,
                              "url": f"{self.origin}{self.url(lang, None, 'hub')}"}},
                {"@type": "BreadcrumbList", "itemListElement": [
                    {"@type": "ListItem", "position": 1,
                     "name": self.P.get("game.breadcrumb.hub", lang),
                     "item": f"{self.origin}{self.url(lang, None, 'hub')}"},
                    {"@type": "ListItem", "position": 2, "name": name,
                     "item": url},
                ]},
            ],
        }

    # ---------------- JSON-LD ---------------- #
    def hub_jsonld(self, lang: str) -> dict:
        # 064-C: ItemList 를 화면 게임 목록과 맞춤 — 레지스트리 게임만이 아니라
        # 독립 허브 게임(플랫폼 도구 제외)까지 담습니다(기존 4개 → 전체 타이틀).
        game_items = [(game.title(lang), self.abs_url(lang, game, "home"))
                      for game in self.games]
        game_items += [(self.app_label(slug, lang),
                        f"{self.origin}{self.extra_app_href(slug)}")
                       for slug in EXTRA_APPS if slug not in PLATFORM_TOOLS]
        return {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Organization",
                    "@id": self.abs_url(lang, None, "hub") + "#org",
                    "name": self.site_name,
                    "url": self.abs_url(lang, None, "hub"),
                    "logo": {"@type": "ImageObject", "url": self.logo_url()},
                },
                {
                    "@type": "WebSite",
                    "@id": self.abs_url(lang, None, "hub") + "#website",
                    "name": self.site_name,
                    # 069-A: 언어별 표기(넥사/NEXA)를 alternateName 으로 함께 알립니다.
                    # en/zh 페이지에 한국어 잔재가 남지 않게 ko에서만 한글 표기를 넣습니다.
                    "alternateName": (sorted({self.P.get("site.name", other)
                                              for other in self.languages} - {self.site_name})
                                      if lang == "ko" else []),
                    "publisher": {"@id": self.abs_url(lang, None, "hub") + "#org"},
                    "url": self.abs_url(lang, None, "hub"),
                    "inLanguage": HTML_LANGS.get(lang, lang),
                    "description": self.P.get("meta.hub.desc", lang),
                    # 069-A: 실제 데이터 갱신일 중 최신값만 dateModified 로(빌드일 아님).
                    "dateModified": self.hub_updated(),
                    "potentialAction": {
                        "@type": "SearchAction",
                        "target": self.abs_url(lang, None, "hub") + "?q={search_term_string}",
                        "query-input": "required name=search_term_string",
                    },
                },
                {
                    "@type": "ItemList",
                    "name": self.P.get("hub.games.title", lang),
                    "numberOfItems": len(game_items),
                    "itemListElement": [
                        {"@type": "ListItem", "position": index,
                         "name": name, "url": url}
                        for index, (name, url) in enumerate(game_items, start=1)
                    ],
                },
            ],
        }

    def game_jsonld(self, game: Game, lang: str, page: str) -> dict:
        meta = game.meta
        release = meta.get("release_date")
        video_game = {
            "@type": "VideoGame",
            "name": game.title(lang),
            "url": self.abs_url(lang, game, page),
            "image": self.og_image_url(game.slug),
            "description": self.page_description(game, page, lang),
            "applicationCategory": "Game",
            # 072-F: sitemap lastmod(게임 메타 updated_at)와 같은 재료.
            # 220-A: game_updated 와 같은 재료(game_meta ∪ data/games/<slug>/ 실제 갱신일).
            "dateModified": self.game_updated(game),
            "inLanguage": self.languages,
            "publisher": {"@type": "Organization", "name": meta.get("publisher", "")},
            "author": {"@type": "Organization", "name": meta.get("developer", "")},
            "gamePlatform": [p.get("label", "") for p in meta.get("platforms", [])],
        }
        # 178-B: 확인된 장르만 genre 로(매핑 없으면 생략).
        genre = video_game_genre(game.slug, lang)
        if genre:
            video_game["genre"] = genre
        if game.title_en() != game.title(lang):
            video_game["alternateName"] = [game.title_en()]
        for key in ("publisher", "author"):
            if not video_game[key]["name"]:
                del video_game[key]
        video_game["gamePlatform"] = [p for p in video_game["gamePlatform"] if p]
        if release:
            video_game["releaseDate"] = release[:10]
        items = [
            {"@type": "ListItem", "position": 1, "name": self.P.get("nav.hub", lang),
             "item": self.abs_url(lang, None, "hub")},
            {"@type": "ListItem", "position": 2, "name": game.title(lang),
             "item": self.abs_url(lang, game, "home")},
        ]
        if page != "home":
            items.append({"@type": "ListItem", "position": 3, "name": self.t(NAV_KEY[page], lang, game),
                          "item": self.abs_url(lang, game, page)})
        graph = [video_game, {"@type": "BreadcrumbList", "itemListElement": items}]
        if page == "home":
            # 064-C: 화면 FAQ(패널/출시 전 섹션)와 같은 문장의 FAQPage.
            faq_node = self.faq_jsonld_node(self.game_faq(game, lang))
            if faq_node:
                graph.append(faq_node)
        return {"@context": "https://schema.org", "@graph": graph}

    # ---------------- 메타 ---------------- #
    def page_title(self, game: Game | None, page: str, lang: str) -> str:
        if game is None:
            return f"{self.site_name} · {self.P.get('site.title_line', lang)}"
        name = game.title(lang)
        if game.status == "upcoming" and page == "home":
            title = tpl(self.P.get("meta.upcoming.title", lang), game=name)
        else:
            title = (game.S.get(f"meta.game.{page}.title", lang) if game.S.has(f"meta.game.{page}.title")
                     else tpl(self.P.get(f"meta.page.{page}", lang), game=name))
        return f"{title} · {self.site_name}"

    @staticmethod
    def desc_display_width(text: str) -> int:
        """278-A: 검색 스니펫 표시 폭 — 전각(한글·한자·가나) 2, 그 밖(영문·숫자·기호) 1."""
        return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)

    @staticmethod
    def meta_description_social(text: str, chars: int = 110) -> str:
        """143-B: 소셜 카드(og:description 용) — 글자 수 110자 상한을 표시 폭으로 환산해 넘깁니다.

        278-A 로 meta_description 의 limit 이 표시 폭 단위가 되면서 한글·한자 설명이
        110폭(≈ 55자)로 반토막 나는 것을 막습니다. 영문은 110폭 = 110자로 그대로입니다.
        """
        norm = " ".join(text.split())
        return Site.meta_description(text, max(chars, Site.desc_display_width(norm[:chars])))

    @staticmethod
    def meta_description(text: str, limit: int = 160) -> str:
        """검색 결과용 설명 — 278-A: 글자 수가 아닌 '표시 폭' 기준으로 문장/단어 경계에서 자릅니다.

        058-B 의 글자 수 160 상한은 한글 160자(≈ 표시 폭 320)를 허용해 구글·네이버 SERP
        (200폭)에서 스니펫이 임의로 잘렸습니다(277-A 감사: too_long 44 · truncated 29).
        이제 limit 은 표시 폭 상한입니다(한글 80자 ≈ 영문 160자).
        - 문장 경계(종결부호+공백)가 상한 안에 있고 최소 폭(80) 이상이면 그 문장까지 자릅니다.
        - 없으면 단어 경계에서 자르고 종결부호로 마감합니다(197-B: 말줄임 … 금지 유지).
        """
        text = " ".join(text.split())
        if Site.desc_display_width(text) <= limit:
            return text
        widths: list[int] = []
        acc = 0
        for ch in text:
            acc += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
            widths.append(acc)
        n = len(text)
        best_end = 0
        i = 0
        while i < n:
            ch = text[i]
            if ch not in DESC_SENTENCE_END:
                i += 1
                continue
            j = i + 1
            while j < n and text[j] in DESC_SENTENCE_CLOSE:
                j += 1
            i = j
            if j < n and not text[j].isspace() and ch not in DESC_CJK_SENTENCE_END:
                continue  # 소수점·버전·약어(7.2 · v0.111.1)는 문장 끝이 아닙니다.
            end = j
            while end > 0 and text[end - 1].isspace():
                end -= 1
            if widths[end - 1] <= limit:
                best_end = end
            else:
                break  # 표시 폭은 뒤로 갈수록 커지므로 이후 문장 끝은 모두 상한 초과
        if best_end and widths[best_end - 1] >= DESC_MIN_DISPLAY_WIDTH:
            return text[:best_end]
        # 문장 경계가 없거나 너무 짧음(80폭 미만): 단어 경계에서 자르고 종결부호로 마감.
        budget = limit - 2  # 종결부호(전각 。 = 2폭)까지 상한 안에 들어오도록 2폭 예약
        token_cut = 0
        start = 0
        for tok in text.split(" "):
            end = start + len(tok)
            if widths[end - 1] <= budget:
                token_cut = end
            else:
                break
            start = end + 1
        # 공백 단위(영문 단어·한글 어절) 경계가 예산의 75% 이상을 채우면 그 경계를 씁니다.
        # 아니면(띄어쓰기가 드문 한자·가나 문장) 표시 폭 예산을 꽉 채우는 글자 경계로 갑니다.
        if token_cut and widths[token_cut - 1] >= int(budget * 0.75):
            cut = token_cut
        else:
            cut = 0
            for idx in range(1, n + 1):
                if widths[idx - 1] <= budget:
                    cut = idx
                else:
                    break
            cut = cut or 1
            # 영문 단어·한글 어절(공백으로 나뉘는 단어) 중간이면 직전 공백 경계로 후퇴합니다.
            if cut < n and _desc_cut_splits_word(text[cut - 1], text[cut]):
                space = text.rfind(" ", 0, cut)
                cut = space if space > 0 else cut
        # 다음 토큰이 숫자(단위·수치)로 이어지면 꼬리에 붙은 서양 문자 토막을 덜어냅니다.
        #   예) "…5 星基礎機率 0.8%、UP" | "0.4%…" → "…5 星基礎機率 0.8%"
        if 0 < cut < n and text[cut + 1:cut + 2].isdigit():
            tail_word = re.search(r"[A-Za-z]+$", text[:cut])
            if tail_word:
                cut = tail_word.start()
        # 한자·가나 문장이 숫자 뒤에 붙을 명사를 잃고 숫자만 남으면(예 "…附上 10") 앞 토큰으로 후퇴합니다.
        if 0 < cut < n and text[cut:cut + 1] == " ":
            last_tok = text[:cut].rsplit(" ", 1)[-1]
            if re.fullmatch(r"[0-9][0-9.,%:：]*", last_tok):
                back = text.rfind(" ", 0, cut - len(last_tok))
                probe_back = text[:back] if back > 0 else ""
                if (probe_back and Site.desc_display_width(probe_back) >= DESC_MIN_DISPLAY_WIDTH
                        and _desc_has_han_only(probe_back)):
                    cut = back
        # 닫히지 않은 괄호가 걸린 채 끝나면 괄호 바로 앞까지 후퇴합니다.
        while cut > 0:
            probe = text[:cut]
            if probe.count("(") <= probe.count(")") and probe.count("（") <= probe.count("）"):
                break
            opener = max(probe.rfind("("), probe.rfind("（"))
            if opener <= 0:
                break
            cut = opener
        seg = text[:cut].rstrip().rstrip(DESC_TRAILING_TRIM).rstrip()
        if not seg:
            seg = text[:cut]
        if not seg.endswith(DESC_TERMINAL_PUNCT):
            has_hangul = any("\uac00" <= c <= "\ud7a3" or "\u1100" <= c <= "\u11ff" for c in seg)
            has_han = any("\u3400" <= c <= "\u4dbf" or "\u4e00" <= c <= "\u9fff" for c in seg)
            seg += "。" if (has_han and not has_hangul) else "."
        return seg

    def page_description(self, game: Game | None, page: str, lang: str) -> str:
        if game is None:
            return self.P.get("meta.hub.desc", lang)
        name = game.title(lang)
        if game.status == "upcoming" and page == "home":
            return tpl(self.P.get("meta.upcoming.desc", lang), game=name)
        if game.S.has(f"meta.game.{page}.desc"):
            return game.S.get(f"meta.game.{page}.desc", lang)
        return tpl(self.P.get(f"meta.page.{page}", lang), game=name)

    # ---------------- 파일 생성 ---------------- #
    def write(self, rel: str, content: str) -> None:
        path = DIST / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not content.endswith("\n"):
            content += "\n"
        path.write_text(content, encoding="utf-8")

    def html_rel(self, url: str) -> str:
        """내부 주소를 dist/ 안의 파일 경로로 바꿉니다(base_path 접두사 제거)."""
        path = url
        if self.base_path and path.startswith(self.base_path):
            path = path[len(self.base_path):]
        path = path.strip("/")
        return path + "/index.html" if path else "index.html"

    def build_pages(self) -> int:
        count = 0
        analytics = self.analytics_snippet()
        for lang in self.languages:
            pages: list[tuple[Game | None, str, str, str, str, dict]] = [
                (None, "hub", self.page_title(None, "hub", lang), self.page_description(None, "hub", lang),
                 self.hub_body(lang), self.hub_jsonld(lang)),
            ]
            for game in self.games:
                pages.append((game, "home", self.page_title(game, "home", lang), self.page_description(game, "home", lang),
                              self.game_home_body(game, lang) if game.status == "active" else self.upcoming_body(game, lang),
                              self.game_jsonld(game, lang, "home")))
                if "characters" in game.modules:
                    pages.append((game, "characters", self.page_title(game, "characters", lang),
                                  self.page_description(game, "characters", lang), self.characters_body(game, lang),
                                  self.game_jsonld(game, lang, "characters")))
                if "calculator" in game.modules:
                    pages.append((game, "calculator", self.page_title(game, "calculator", lang),
                                  self.page_description(game, "calculator", lang), self.calculator_body(game, lang),
                                  self.game_jsonld(game, lang, "calculator")))
                if "map" in game.modules:
                    pages.append((game, "map", self.page_title(game, "map", lang),
                                  self.page_description(game, "map", lang), self.map_body(game, lang),
                                  self.game_jsonld(game, lang, "map")))

            for game, page, title, desc, body, jsonld in pages:
                scripts = ""
                if page == "hub":
                    # 074-E: 홈은 genre.js(카테고리 탭·즐겨찾기 우선 정렬) + hub.js(★ 토글)만 씁니다.
                    # 082: 홈 '리딤 코드' 타일의 실시간 미사용 뱃지가 NEXA_CODES.summarize 를
                    #      읽도록 공용 데이터(nexa-shared-data.js)를 먼저 불러옵니다.
                    scripts = (f'<script src="{self.asset_url("/assets/js/nexa-shared-data.js")}?v={self.build_id}" defer></script>'
                               f'\n<script src="{self.asset_url("/assets/js/genre.js")}?v={self.build_id}" defer></script>'
                               f'\n<script src="{self.asset_url("/assets/js/hub.js")}?v={self.build_id}" defer></script>')
                elif page == "home" and game.status == "active":
                    scripts = (f'<script>window.__RELEASE__ = {json.dumps({"iso": game.release_iso(), "liveLabel": self.t("home.countdown.live", lang, game)}, ensure_ascii=False)};</script>'
                               f'\n<script src="{self.asset_url("/assets/js/hub-tools.js")}?v={self.build_id}" defer></script>')
                elif page == "characters":
                    scripts = f'<script src="{self.asset_url("/assets/js/characters.js")}?v={self.build_id}" defer></script>'
                elif page == "calculator":
                    scripts = f'<script src="{self.asset_url("/assets/js/calculator.js")}?v={self.build_id}" defer></script>'
                elif page == "map":
                    scripts = f'<script src="{self.asset_url("/assets/js/map.js")}?v={self.build_id}" defer></script>'
                if analytics:
                    scripts = (scripts + "\n" + analytics).strip()
                html_out = self.render_page(lang=lang, game=game, page=page, title=title,
                                            description=desc, body=body, scripts=scripts, jsonld=jsonld)
                self.write(self.html_rel(self.url(lang, game, page)), html_out)
                count += 1
        return count

    def build_static_pages(self) -> int:
        """가이드 허브·가이드 글·소개·문의·개인정보처리방침·이용약관."""
        count = 0
        analytics = self.analytics_snippet()
        pages_data = self.pages_data.get("pages") or {}
        for lang in self.languages:
            for page_id in STATIC_PAGES:
                urls = self.url_by_lang(lambda other, pid=page_id: self.static_url(other, pid))
                if page_id == "guides":
                    # 063-A: '가이드'만으로는 검색 제목이 약해 게임명을 붙입니다.
                    title = f"{self.P.get('meta.guides.title', lang)} · {self.site_name}"
                    desc = self.P.get("meta.guides.desc", lang)
                    body = self.guide_index_body(lang)
                    jsonld = self.guide_index_jsonld(lang)
                else:
                    entry = pages_data[page_id]
                    label = f"data/pages.json pages.{page_id}"
                    title = f"{multi(entry.get('title'), lang, label)} · {self.site_name}"
                    desc = multi(entry.get("description"), lang, label)
                    body = self.static_body(page_id, lang)
                    jsonld = self.static_jsonld(page_id, lang)
                scripts = analytics or ""
                html_out = self.render_page(lang=lang, game=None, page=page_id, title=title,
                                            description=desc, body=body, scripts=scripts,
                                            jsonld=jsonld, urls=urls)
                self.write(self.html_rel(urls[lang]), html_out)
                count += 1

            for guide in self.guides:
                urls = self.url_by_lang(lambda other, g=guide: self.guide_url(other, g))
                scripts = analytics or ""
                # 065-G: 긴 가이드 제목은 검색 결과에서 잘리므로, 62자를
                # 넘으면 사이트명 접미사를 빼 핵심 키워드가 먼저 보이게 합니다.
                guide_title = guide.title(lang)
                if len(guide_title) + len(self.site_name) + 3 <= 62:
                    guide_title = f"{guide_title} · {self.site_name}"
                html_out = self.render_page(lang=lang, game=None, page="guide",
                                            title=guide_title,
                                            description=self.meta_description(guide.summary(lang)), body=self.guide_body(guide, lang),
                                            scripts=scripts, jsonld=self.guide_jsonld(guide, lang), urls=urls,
                                            og_type="article",
                                            article_published=guide.published_at,
                                            article_modified=guide.updated_at,
                                            article_section=(
                                                self.by_slug[guide.game].title(lang)
                                                if guide.game in self.by_slug
                                                else self.app_label(self.guide_game_slug(guide), lang)
                                                if self.guide_game_slug(guide) in EXTRA_APPS
                                                else self.P.get("guides.title", lang)),
                                            article_tags=tuple(
                                                self.guide_tag_label(tag, lang)
                                                for tag in guide.tags[:4]),
                                            og_slug=self.guide_game_slug(guide) or "")
                self.write(self.html_rel(urls[lang]), html_out)
                count += 1
        return count

    def build_root(self) -> None:
        """`/` — 루트 진입 페이지(220-A).

        검색엔진이 사이트 루트를 색인 가능한 첫 페이지로 읽도록 noindex 를 걷어내고
        lang="ko" · canonical `/` · hreflang(ko/en/zh-Hant/x-default)을 맞춥니다.
        브라우저 언어에 따른 /ko/ · /en/ · /zh-hant/ 이동은 그대로 둡니다.
        """
        root_lang = "ko" if "ko" in self.languages else self.default_lang
        links = "".join(
            f'<li><a href="{self.url(lang, None, "hub")}" hreflang="{lang}">'
            f'{esc(self.P.get("lang." + lang.lower(), lang))}</a></li>'
            for lang in self.languages
        )
        # 루트는 외부 링크가 가장 많이 닿는 주소라, 언어 링크만 두면 크롤러가
        # 허브들로 퍼지는 내부링크 신호를 받지 못합니다. JS 리다이렉트가 없는
        # 환경(크롤러·noscript)에서도 주요 허브로 바로 이어지게 링크를 둡니다.
        hub_links = "".join(
            f'<li><a href="{self.extra_app_href(slug)}">'
            f'{esc(self.app_label(slug, EXTRA_APPS[slug].get("lang", "ko")))}</a></li>'
            for slug in EXTRA_APPS
        )
        map_js = ", ".join(f'"{lang}":"{self.url(lang, None, "hub")}"' for lang in self.languages)
        root_urls = self.url_by_lang(lambda other: self.url(other, None, "hub"))
        root_url = f"{self.origin}{self.base_path}/"
        # 235-A: 루트 `/` 는 브랜드·전역 포털 성격의 한 줄로 차별화한다 — /ko/ 허브와 같은
        # meta.hub.desc 를 쓰면 151-A `description_duplicate(index.html, ko/index.html)` 가 된다.
        # 문구 단일 소스는 data/seo-related.json `root.description`([ko/en/zh-Hant])이고,
        # `{brand}` 는 config.json site_name 으로 치환한다. 없거나 허브 설명과 같으면 빌드를 멈춘다.
        hub_desc = self.P.get("meta.hub.desc", root_lang)
        root_entry = (self.seo_related.get("root") or {}).get("description") if isinstance(self.seo_related, dict) else None
        root_desc = tr(root_entry, root_lang).replace("{brand}", self.site_name).strip() if root_entry else ""
        if not root_desc:
            die("data/seo-related.json root.description 이 비었습니다 — 루트 `/` description 차별화(235-A)")
        if root_desc == hub_desc:
            die("data/seo-related.json root.description 이 meta.hub.desc 와 같습니다 — 루트 `/` 와 /ko/ 설명 중복(235-A)")
        desc = self.meta_description(root_desc)
        title = self.P.get("meta.hub.title", root_lang) if self.P.has("meta.hub.title") else f"{self.site_name}"
        alternates = [f'<link rel="alternate" hreflang="{lang}" href="{self.origin}{root_urls[lang]}">'
                      for lang in self.languages]
        alternates.append(f'<link rel="alternate" hreflang="x-default" href="{root_url}">')
        root_jsonld = json.dumps({
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "WebSite", "name": self.site_name, "url": root_url,
                 "inLanguage": HTML_LANGS.get(root_lang, root_lang),
                 "description": desc,
                 # 235-A: 루트도 sitemap 등재 페이지 — sitemap lastmod 와 같은 실제 갱신일(hub_updated).
                 "dateModified": self.hub_updated()},
                {"@type": "Organization", "@id": root_url + "#org",
                 "name": self.site_name, "url": root_url},
            ],
        }, ensure_ascii=False)
        root = f"""<!DOCTYPE html>
<html lang="{HTML_LANGS.get(root_lang, root_lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index,follow">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{self.og_image_url()}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(title)}">
<meta property="og:url" content="{root_url}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{self.og_image_url()}">
<meta name="twitter:image:alt" content="{esc(title)}">
<meta name="theme-color" content="#f7f8fa">
<link rel="manifest" href="{self.base_path}/manifest.webmanifest">
<link rel="alternate" type="application/rss+xml" title="{esc(self.site_name)}" href="{self.base_path}/feed.xml">
<link rel="canonical" href="{root_url}">
<link rel="icon" href="{self.asset_url(FAVICON_PATH)}" sizes="32x32" type="image/png">
<link rel="icon" href="{self.asset_url(FAVICON_64_PATH)}" sizes="64x64" type="image/png">
<link rel="apple-touch-icon" href="{self.asset_url(APPLE_TOUCH_ICON_PATH)}">
<noscript><meta http-equiv="refresh" content="0; url={self.url(root_lang, None, "hub")}"></noscript>
{chr(10).join(alternates)}
<script type="application/ld+json">{root_jsonld}</script>
<style>body{{margin:0;background:#f7f8fa;color:#17202e;font:16px/1.6 -apple-system,"Noto Sans KR",sans-serif;display:grid;place-items:center;min-height:100vh}}
ul{{list-style:none;padding:0;display:flex;gap:1rem}} a{{color:#ff2e63;text-decoration:none;font-weight:700}}</style>
</head>
<body>
<main>
<h1>{esc(self.site_name)}</h1>
<ul>{links}</ul>
<ul>{hub_links}</ul>
</main>
<script>var m=navigator.language||"{root_lang}",s={json.dumps(self.languages)},t=s.filter(function(x){{return m.toLowerCase().indexOf(x.toLowerCase().slice(0,2))===0}})[0]||"{root_lang}";var u={{{map_js}}}[t]||"{self.url(root_lang, None, "hub")}";if(location.pathname==="{self.base_path}/"||location.pathname==="{self.base_path}")location.replace(u);</script>
</body>
</html>
"""
        root = self.inject_verify_tags(root)
        root = self.inject_search_api_meta(root)
        self.write("index.html", root)

    def build_game_shortcuts(self) -> int:
        """`/{slug}` — 언어를 고르지 않고 게임 이름만으로 들어오는 짧은 주소."""
        count = 0
        for game in self.games:
            if game.slug in EXTRA_APPS:
                # 147-A: 이중 허브(독립 허브 + registry 게임 — 예: ANANTA)는 /{slug}/ 가 독립 허브
                # 본편이므로 registry 용 짧은 주소(meta refresh)를 만들지 않습니다. 안 만들면 build_extra 가
                # 같은 경로에 쓰는 독립 허브 페이지를 덮어쓰지 않습니다.
                continue
            target_map = ", ".join(f'"{lang}":"{self.url(lang, game, "home")}"' for lang in self.languages)
            game_urls = self.url_by_lang(lambda other, g=game: self.url(other, g, "home"))
            links = "".join(
                f'<li><a href="{self.url(lang, game, "home")}" hreflang="{lang}">'
                f'{esc(self.P.get("lang." + lang.lower(), lang))}</a></li>'
                for lang in self.languages
            )
            page = f"""<!DOCTYPE html>
<html lang="{HTML_LANGS.get(self.default_lang, self.default_lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(game.title(self.default_lang))} · {esc(self.site_name)}</title>
<meta name="description" content="{esc(self.meta_description(self.page_description(game, "home", self.default_lang)))}">
<meta name="robots" content="noindex,follow">
<link rel="icon" href="{self.asset_url(FAVICON_PATH)}" sizes="32x32" type="image/png">
<link rel="icon" href="{self.asset_url(FAVICON_64_PATH)}" sizes="64x64" type="image/png">
<link rel="apple-touch-icon" href="{self.asset_url(APPLE_TOUCH_ICON_PATH)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(self.site_name)}">
<meta property="og:title" content="{esc(game.title(self.default_lang))} · {esc(self.site_name)}">
<meta property="og:description" content="{esc(self.meta_description(self.page_description(game, "home", self.default_lang)))}">
<meta property="og:url" content="{self.abs_url(self.default_lang, game, "home")}">
<meta property="og:image" content="{self.og_image_url(game.slug)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:alt" content="{esc(game.title(self.default_lang))} · {esc(self.site_name)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(game.title(self.default_lang))} · {esc(self.site_name)}">
<meta name="twitter:description" content="{esc(self.meta_description(self.page_description(game, "home", self.default_lang)))}">
<meta name="twitter:image" content="{self.og_image_url(game.slug)}">
<meta name="twitter:image:alt" content="{esc(game.title(self.default_lang))} · {esc(self.site_name)}">
<meta name="theme-color" content="#f7f8fa">
<link rel="manifest" href="{self.base_path}/manifest.webmanifest">
<link rel="alternate" type="application/rss+xml" title="{esc(self.site_name)}" href="{self.base_path}/feed.xml">
<noscript><meta http-equiv="refresh" content="0; url={self.url(self.default_lang, game, "home")}"></noscript>
<link rel="canonical" href="{self.abs_url(self.default_lang, game, "home")}">
{self.hreflang_links(game_urls)}
<style>body{{margin:0;background:#f7f8fa;color:#17202e;font:16px/1.6 -apple-system,"Noto Sans KR",sans-serif;display:grid;place-items:center;min-height:100vh}}
ul{{list-style:none;padding:0;display:flex;gap:1rem}} a{{color:{esc(game.theme_value('accent', '#ff2e63'))};text-decoration:none;font-weight:700}}</style>
</head>
<body>
<main>
<h1>{esc(game.title(self.default_lang))}</h1>
<ul>{links}</ul>
</main>
<script>var m=navigator.language||"en",s={json.dumps(self.languages)},t=s.filter(function(x){{return m.toLowerCase().indexOf(x.toLowerCase().slice(0,2))===0}})[0]||"{self.default_lang}";var u={{{target_map}}}[t]||"{self.url(self.default_lang, game, "home")}";location.replace(u);</script>
</body>
</html>
"""
            self.write(self.html_rel("/" + game.slug + "/"), page)
            count += 1
        return count

    # 220-A: 신선도(sitemap lastmod·JSON-LD dateModified) — 선언 갱신일만 보지 않고
    # 실제 데이터의 기준일(data checked_at/updated)을 반영합니다.
    _FRESH_DATE_KEYS = ("updated_at", "updated", "checked_at", "patch_checked_at",
                        "data_checked", "meta_checked", "verified_at", "generated_at",
                        "as_of_date", "source_ssot_verified_date")
    _FRESH_DATA_DIRS = {
        "lol": ("data/lol",),
        "tft": ("data/tft",),
        "arc-raiders": ("data/games/arc-raiders",),
        "silver-palace": ("data/game-data/silver-palace",),
        "codes": ("data/codes",),
    }

    @staticmethod
    def _fresh_date(value: object) -> str:
        match = re.match(r"^\d{4}-\d{2}-\d{2}", str(value or "").strip())
        return match.group(0) if match else ""

    @classmethod
    def _scan_fresh_dates(cls, payload: object, out: list[str]) -> None:
        if isinstance(payload, dict):
            for key, value in payload.items():
                if key in cls._FRESH_DATE_KEYS and not isinstance(value, (dict, list)):
                    day = cls._fresh_date(value)
                    if day:
                        out.append(day)
                cls._scan_fresh_dates(value, out)
        elif isinstance(payload, list):
            for item in payload:
                cls._scan_fresh_dates(item, out)

    def _dir_fresh_dates(self, *dirs: str) -> list[str]:
        cached = self._fresh_date_cache.get(tuple(dirs))
        if cached is not None:
            return cached
        out: list[str] = []
        for rel in dirs:
            base = ROOT / rel
            if not base.is_dir():
                continue
            for path in sorted(base.rglob("*.json")):
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                self._scan_fresh_dates(payload, out)
        self._fresh_date_cache[tuple(dirs)] = out
        return out

    def hub_data_dates(self, slug: str) -> list[str]:
        """220-A: 허브·게임의 실제 데이터 기준일 — patch-pipeline checked_at + data/ 파일의 checked_at/updated."""
        dates: list[str] = []
        games = self.patch_pipeline.get("games") if isinstance(self.patch_pipeline, dict) else None
        pipe = (games or {}).get(slug) if isinstance(games, dict) else None
        if isinstance(pipe, dict):
            day = self._fresh_date(pipe.get("checked_at"))
            if day:
                dates.append(day)
        dirs = self._FRESH_DATA_DIRS.get(slug)
        if dirs:
            dates += self._dir_fresh_dates(*dirs)
        if slug in self.by_slug:
            dates += self._dir_fresh_dates(f"data/games/{slug}")
        return dates

    def extra_hub_updated(self, slug: str) -> str:
        """220-A: 독립 허브 갱신일 = apps.json updated ∪ 실제 데이터 기준일."""
        return self._lastmod(str(self.app_meta(slug).get("updated") or ""), *self.hub_data_dates(slug))

    def game_updated(self, game: "Game") -> str:
        """220-A: 등록 게임 갱신일 = game_meta.updated_at ∪ data/games/<slug>/ 실제 갱신일."""
        return self._lastmod(str(game.meta.get("updated_at") or ""), *self.hub_data_dates(game.slug))

    def guide_updated(self, guide: "Guide") -> str:
        """220-A: 가이드 갱신일 = updated_at ∪ 출처 verified_at."""
        verified = [str(s.get("verified_at") or "") for s in guide.sources if isinstance(s, dict)]
        return self._lastmod(guide.updated_at, *verified)

    def hub_updated(self) -> str:
        """220-A: 언어 허브 갱신일 — 모든 허브·게임·가이드의 실제 최신 갱신일."""
        return self._lastmod(
            *[self.extra_hub_updated(slug) for slug in self.apps_meta],
            *[self.game_updated(game) for game in self.games],
            *[self.guide_updated(guide) for guide in self.guides])

    def guides_updated(self) -> str:
        """220-A: 가이드 목록 갱신일."""
        return self._lastmod(*[self.guide_updated(g) for g in self.guides])

    def _lastmod(self, *values: str) -> str:
        """sitemap lastmod(062-B) — 실제 갱신일 중 가장 최근 값.

        예전에는 전 페이지가 빌드 날짜라, 빌드할 때마다 128개 URL 이 전부
        '오늘 수정'으로 보여 검색엔진이 lastmod 를 신뢰하기 어려웠습니다.
        날짜가 없거나 미래면 빌드 날짜로 맞춥니다.
        """
        return self._real_lastmod(*values) or self.build_date

    def _real_lastmod(self, *values: str) -> str:
        """실제 갱신일이 있을 때만 돌려줍니다(없으면 빈 문자열).

        sitemap lastmod 는 이 값을 쓰고, 비어 있으면 <lastmod> 자체를 생략합니다.
        갱신일을 모르는 페이지를 빌드 날짜로 채우면 빌드할 때마다 '오늘 수정'
        으로 보여 검색엔진이 lastmod 전체를 신뢰하지 않게 됩니다.
        """
        dates = [str(v)[:10] for v in values
                 if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v or "")[:10])]
        if not dates:
            return ""
        return min(max(dates), self.build_date)

    def url_groups(self) -> list[tuple[dict[str, str], str]]:
        """같은 페이지의 언어별 주소 묶음 + 실제 갱신일(sitemap lastmod)."""
        # 070-F: hub_jsonld dateModified 와 같은 재료(게임 메타 포함)를 써서
        # sitemap lastmod 와 구조화 데이터 수정일이 어긋나지 않게 합니다.
        # 220-A: apps.json updated·game_meta.updated_at 선언값만 보지 않고
        # 실제 데이터 기준일(data checked_at/updated · patch-pipeline checked_at)까지 반영합니다.
        hub_mod = self.hub_updated()
        groups = [(self.url_by_lang(lambda lang: self.url(lang, None, "hub")), hub_mod)]
        for game in self.games:
            mod = self.game_updated(game)
            for module in game.modules_active():
                groups.append((self.url_by_lang(
                    lambda lang, g=game, m=module: self.url(lang, g, m)), mod))
        pages_data = self.pages_data.get("pages") or {}
        for page_id in STATIC_PAGES:
            if page_id == "guides":
                mod = self.guides_updated()
            else:
                mod = self._real_lastmod(str((pages_data.get(page_id) or {}).get("updated_at") or ""))
            groups.append((self.url_by_lang(
                lambda lang, pid=page_id: self.static_url(lang, pid)), mod))
        for guide in self.guides:
            groups.append((self.url_by_lang(
                lambda lang, g=guide: self.guide_url(lang, g)),
                self.guide_updated(guide)))
        return groups

    def sitemap_image(self, path: str) -> str:
        """069-A sitemap 이미지 확장 — 페이지 대표 이미지가 확실할 때만 넣습니다.

        허브는 공용 OG, 게임/독립 허브는 타이틀별 OG 카드(073-F — 페이지
        og:image 와 같은 1200×630 이미지라 이미지 검색 신호가 갈라지지
        않습니다). 가이드·정책 페이지는 넣지 않습니다(중복 신호 방지)."""
        parts = [p for p in path.split("/") if p]
        if len(parts) == 1 and parts[0] in {self.slug(l) for l in self.languages}:
            return self.og_image_url()
        for part in parts:
            if part in EXTRA_APPS or part in self.by_slug:
                card = self.og_image_path(part)
                if card != self.og_image_path():
                    return f"{self.origin}{self.asset_url(card)}"
                cover = self.cover_url(part)
                return f"{self.origin}{cover}" if cover else ""
        return ""

    def build_sitemap(self) -> None:
        entries = []
        # 235-A: 루트 `/` 도 220-A 부터 색인 가능(index,follow·자기 canonical `/`)이라
        # sitemap 에 없으면 151-A `indexable_missing_from_sitemap(<origin>/)` 가 남는다.
        # 기존 /ko/·/en/·/zh-hant/ 허브 묶음은 그대로 두고, 루트는 자기 자신과 언어별 허브를
        # hreflang 으로 묶는다(x-default = 루트). lastmod 는 언어 허브와 같은 실제 갱신일(hub_updated).
        root_url = f"{self.origin}{self.base_path}/"
        root_alternates = "".join(
            f'\n      <xhtml:link rel="alternate" hreflang="{lang}" '
            f'href="{self.origin}{self.url(lang, None, "hub")}"/>'
            for lang in self.languages
        ) + (f'\n      <xhtml:link rel="alternate" hreflang="x-default" href="{root_url}"/>')
        entries.append(
            f"  <url>\n    <loc>{root_url}</loc>\n"
            f"    <lastmod>{self.hub_updated()}</lastmod>"
            f"{root_alternates}\n  </url>"
        )
        for app in self.extra_app_urls():
            if not app["sitemap"]:
                continue
            image = self.sitemap_image(app["url"])
            image_xml = (f"    <image:image><image:loc>{image}</image:loc></image:image>\n"
                         if image else "")
            entries.append(
                f"  <url>\n    <loc>{self.origin}{app['url']}</loc>\n"
                f"    <lastmod>{self.extra_hub_updated(app['slug'])}</lastmod>\n"
                f"{image_xml}"
                f'      <xhtml:link rel="alternate" hreflang="{app["lang"]}" '
                f'href="{self.origin}{app["url"]}"/>\n'
                f'      <xhtml:link rel="alternate" hreflang="x-default" '
                f'href="{self.origin}{app["url"]}"/>\n  </url>'
            )
        for tool in self.tool_pages_published():
            entries.append(self.tool_sitemap_entry(tool))
        for group, lastmod in self.url_groups():
            alternates = "".join(
                f'\n      <xhtml:link rel="alternate" hreflang="{other}" href="{self.origin}{group[other]}"/>'
                for other in self.languages
            )
            alternates += (f'\n      <xhtml:link rel="alternate" hreflang="x-default" '
                           f'href="{self.origin}{group[self.default_lang]}"/>')
            for lang in self.languages:
                image = self.sitemap_image(group[lang])
                image_xml = (f"\n    <image:image><image:loc>{image}</image:loc></image:image>"
                             if image else "")
                entries.append(
                    f"  <url>\n    <loc>{self.origin}{group[lang]}</loc>\n"
                    + (f"    <lastmod>{lastmod}</lastmod>" if lastmod else "")
                    + f"{image_xml}{alternates}\n  </url>"
                )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml" '
            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
            + "\n".join(entries) + "\n</urlset>"
        )
        self.write("sitemap.xml", xml)

    def build_robots(self) -> None:
        self.write("robots.txt",
                   f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {self.origin}{self.base_path}/sitemap.xml\n")

    def build_ads_txt(self) -> None:
        """ads.txt — 255-A 무광고 클린 모드: 보류 상태(주석만).

        CI(deploy-pages.yml)가 dist/ads.txt 존재를 요구하므로(워크플로 무수정),
        게시자 레코드 없이 보류 주석만 있는 파일을 만든다.
        재연동 시 docs/255a-adsense-deferral.md §5 를 참고한다.
        """
        self.write("ads.txt", (
            f"# {self.site_name} — ads.txt (255-A 무광고 클린 모드 · 보류)\n"
            "# 광고를 싣지 않는 동안 게시자 레코드는 없습니다.\n"
            "# 독립 도메인 확보 + 일 1,000명 이상 도달 후 docs/255a-adsense-deferral.md 절차로 재연동합니다.\n"
        ))

    def build_nojekyll(self) -> None:
        """GitHub Pages 가 Jekyll 처리를 거치지 않도록 빈 표지 파일을 만듭니다."""
        (DIST / ".nojekyll").write_text("", encoding="utf-8")

    def build_google_verification_file(self) -> str | None:
        """Google Search Console 소유확인 HTML 파일을 dist/ 루트에 만듭니다.

        Google 은 <meta> 태그(config.json 의 verification.google)와 HTML 파일 업로드 방식을
        모두 받습니다. 파일 방식은 https://도메인/google<토큰>.html 이
        "google-site-verification: <파일명>" 한 줄을 정확히 돌려줘야 하므로,
        dist/ 를 --clean 으로 지웠다가 다시 빌드해도 사라지지 않도록 여기서 매번 생성합니다.
        파일은 도메인 루트(/)에서만 확인되므로 base_path 와 무관하게 dist/ 바로 아래에 씁니다.
        """
        verification = self.config.get("verification") or {}
        token = (verification.get("google_html_file") or "").strip()
        if not token:
            return None
        if not re.fullmatch(r"google[0-9a-f]{16}", token):
            warn(f"verification.google_html_file 형식이 이상합니다: {token!r} — 소유확인 파일을 만들지 않습니다.")
            return None
        rel = f"{token}.html"
        # Google 이 요구하는 본문: 'google-site-verification: <파일명>' 한 줄. 원본과 같게 끝 개행 없이 씁니다.
        (DIST / rel).write_text(f"google-site-verification: {rel}", encoding="utf-8")
        return rel

    def build_feed(self) -> None:
        """073-F: 언어별 RSS(/ko/feed.xml 등) + 루트 /feed.xml(기본 언어 호환).

        예전에는 영어판 하나뿐이라 한국어 페이지의 RSS 발견 링크까지
        영어 피드를 가리켰습니다. 가이드 제목·요약은 이미 3개 언어로
        있어 같은 재료로 언어판만 나눕니다. 기본 언어 guid 는 그대로
        둬 기존 구독자가 같은 글을 새 글로 다시 받지 않게 합니다.
        """
        for lang in self.languages:
            self.write(f"{self.slug(lang)}/feed.xml", self.feed_xml(lang))
        self.write("feed.xml", self.feed_xml(self.default_lang, root=True))

    def feed_xml(self, lang: str, *, root: bool = False) -> str:
        items = []
        for game in self.games:
            for item in game.updates.get("items", []):
                display = item.get("display_title") or {}
                summary = item.get("summary") or {}
                title = f"[{game.title(lang)}] " + (
                    display.get(lang) or display.get(self.default_lang)
                    or item.get("title", ""))
                desc = summary.get(lang) or summary.get("en") or ""
                guid = item.get("id") or ""
                if guid and lang != self.default_lang:
                    guid = f"{guid}-{self.slug(lang)}"
                items.append({
                    "published": item.get("published_at", ""),
                    "title": title,
                    "link": item.get("url", self.origin),
                    "guid": guid,
                    "category": game.title(lang),
                    "desc": desc,
                })
        for guide in self.guides:
            published = guide.published_at
            guid = f"guide-{guide.slug}"
            if lang != self.default_lang:
                guid = f"{guid}-{self.slug(lang)}"
            items.append({
                "published": f"{published}T09:00:00Z",
                "title": f"[{self.P.get('guides.badge', lang)}] {guide.title(lang)}",
                "link": f"{self.origin}{self.guide_url(lang, guide)}",
                "guid": guid,
                "category": (self.guide_game_label(guide, lang)
                             or self.P.get("guides.title", lang)),
                "desc": guide.summary(lang),
            })
        # 066-G: RSS 2.0 날짜는 RFC 822 형식이어야 합니다. ISO 문자열을 그대로
        # 내보내면 검증기가 실패하고 일부 리더가 신선도 정렬을 못 합니다.
        def parse_dt(value: str) -> datetime | None:
            text = str(value or "").strip()
            if not text:
                return None
            try:
                parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                return None
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)

        for entry in items:
            entry["_dt"] = parse_dt(entry["published"])
        items.sort(key=lambda entry: entry["_dt"] or datetime.min.replace(
            tzinfo=timezone.utc), reverse=True)
        entries = []
        for entry in items[:20]:
            pub = (f"      <pubDate>{format_datetime(entry['_dt'], usegmt=True)}</pubDate>\n"
                   if entry["_dt"] else "")
            entries.append(
                "    <item>\n"
                f"      <title>{esc(entry['title'])}</title>\n"
                f"      <link>{esc(entry['link'])}</link>\n"
                f"      <guid isPermaLink=\"false\">{esc(entry['guid'] or entry['link'])}</guid>\n"
                + pub +
                f"      <category>{esc(entry['category'])}</category>\n"
                f"      <description>{esc(entry['desc'])}</description>\n"
                "    </item>"
            )
        build_dt = parse_dt(self.build_date) or datetime.now(timezone.utc)
        self_href = (f"{self.origin}{self.base_path}/feed.xml" if root
                     else f"{self.origin}{self.rss_url(lang)}")
        hub_href = f"{self.origin}{self.url(lang, None, 'hub')}"
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
            f"    <title>{esc(self.site_name)}</title>\n"
            f"    <link>{hub_href}</link>\n"
            f'    <atom:link href="{self_href}"'
            ' rel="self" type="application/rss+xml"/>\n'
            f"    <description>{esc(self.P.get('meta.hub.desc', lang))}</description>\n"
            f"    <language>{HTML_LANGS.get(lang, lang)}</language>\n"
            f"    <lastBuildDate>{format_datetime(build_dt, usegmt=True)}</lastBuildDate>\n"
            "    <image>\n"
            f"      <url>{self.logo_url()}</url>\n"
            f"      <title>{esc(self.site_name)}</title>\n"
            f"      <link>{hub_href}</link>\n"
            "    </image>\n"
            + "\n".join(entries) + "\n</channel></rss>"
        )

    def build_manifest(self) -> None:
        """070-F: 웹 앱 매니페스트 — 홈 화면 추가·설치 시 이름·아이콘·테마를
        밝은 기본 테마(#f7f8fa)로 맞춥니다. 시작 주소는 주 사용 언어(ko)
        허브입니다. 073-F: 설치 프롬프트 기준인 192/512 아이콘과 안전
        영역을 지킨 maskable 아이콘을 추가했습니다(make_share_assets.py)."""
        start_lang = "ko" if "ko" in self.languages else self.default_lang
        manifest = {
            "name": self.P.get("meta.hub.title", start_lang),
            "short_name": self.site_name,
            "description": self.P.get("meta.hub.desc", start_lang),
            "lang": HTML_LANGS.get(start_lang, start_lang),
            "start_url": self.url(start_lang, None, "hub"),
            "scope": f"{self.base_path}/",
            "display": "standalone",
            "background_color": "#0b0d12",
            "theme_color": "#0b0d12",
            "categories": ["games", "entertainment"],
            "icons": [
                {"src": self.asset_url("/assets/img/icon-192.png"),
                 "sizes": "192x192", "type": "image/png", "purpose": "any"},
                {"src": self.asset_url("/assets/img/icon-512.png"),
                 "sizes": "512x512", "type": "image/png", "purpose": "any"},
                {"src": self.asset_url("/assets/img/icon-maskable-512.png"),
                 "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
                {"src": self.asset_url(APPLE_TOUCH_ICON_PATH),
                 "sizes": "180x180", "type": "image/png", "purpose": "any"},
                # 076: A안 프리즘 넥서스 파비콘 — manifest 에도 PNG 32/64 를 등록합니다.
                {"src": self.asset_url(FAVICON_PATH),
                 "sizes": "32x32", "type": "image/png", "purpose": "any"},
                {"src": self.asset_url(FAVICON_64_PATH),
                 "sizes": "64x64", "type": "image/png", "purpose": "any"},
            ],
        }
        self.write("manifest.webmanifest",
                   json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    def _notfound_localized_chrome(self, block_lang: str) -> str:
        """083: 404 단일 파일에 심을 언어별 헤더·건너뛰기·푸터·검색 오버레이를 뽑습니다.

        render_page(page="hub")로 그 언어의 404 페이지를 한 번 더 그린 뒤,
        문서 틀(헤더·skip link·푸터·검색 오버레이)만 잘라냅니다. 404 본문(nf-*)과
        h1 은 기존 언어 블록을 그대로 쓰고, 여기서는 브라우저 틀만 바꿔 끼웁니다.
        """
        page = self.render_page(
            lang=block_lang, game=None, page="hub",
            title=f"404 · {self.site_name}",
            description=self.P.get("notfound.sub", block_lang),
            body="", noindex=True)
        a = page.find('<a class="nx-skip"')
        b = page.find("</header>", a)
        c = page.find('<footer class="site-footer"')
        d = page.find("</footer>", c)
        e = page.find('<div class="search-overlay"')
        f = page.find('<button class="nx-back-top"', e)
        g = page.find("</button>", f)
        if min(a, c, e) < 0 or b < 0 or d < 0 or f < 0 or g < 0:
            die(f"404 {block_lang}: 언어별 헤더·푸터·검색 오버레이를 추출하지 못했습니다.")
        return (page[a:b + len("</header>")] + "\n"
                + page[c:d + len("</footer>")] + "\n" + page[e:g + len("</button>")])

    def build_404(self) -> None:
        """404 복구 동선(073-F → 082 리디자인 → 083 언어별 헤더) — 막다른 길 대신 원클릭 복귀·인기 허브·가이드로 보냅니다.

        082: A안 NEXA 로고(다크용 가로 로고) + 짧은 안내 + 원클릭 복귀 버튼 4개
        (홈 · 리딤 코드 · 캘린더 · MY NEXA)를 다크 프리즘 톤으로 정돈하고, 아래에
        인기 게임 허브와 가이드·게임 목록 링크를 칩으로 둡니다.
        083: GitHub Pages 는 404를 한 파일로만 주므로 3개 언어 블록을 모두 넣고 주소 앞부분
        (/ko/·/zh-hant/)으로 골라 보여 줍니다. 본문뿐 아니라 상단 헤더(주요 메뉴·검색창
        placeholder)·건너뛰기 링크·푸터·검색 오버레이도 같은 언어로 즉시 바꿔 끼웁니다.
        기본값은 기본 언어(en)이며, 스크립트가 없어도 링크는 그대로 동작합니다.
        """
        lang = self.default_lang
        popular = [slug for slug in POPULAR_GAMES if slug in EXTRA_APPS] + ["codes"]
        quick_tools = (
            ("hub.nav.codes", self.extra_app_href("codes")),
            ("hub.nav.calendar", self.extra_app_href("calendar")),
            ("hub.nav.my", self.extra_app_href("my")),
        )
        blocks = []
        for block_lang in self.languages:
            quick = "".join(
                f'<li><a class="nf-btn" href="{esc(href)}">{esc(self.P.get(label_key, block_lang))}</a></li>'
                for label_key, href in quick_tools)
            chips = "".join(
                f'<li><a class="nf-chip" href="{self.extra_app_href(slug)}">'
                f'{esc(self.app_label(slug, block_lang))}'
                f'{" (KO)" if block_lang != "ko" else ""}</a></li>'
                for slug in popular)
            game_links = "".join(
                f'<li><a class="nf-chip" href="{self.url(block_lang, game, "home")}">'
                f'{esc(game.title(block_lang))}</a></li>' for game in self.games)
            hidden = "" if block_lang == lang else " hidden"
            blocks.append(f"""
    <div class="nf-lang" data-notfound-lang="{esc(block_lang)}" data-notfound-title="{esc(self.P.get("notfound.title", block_lang))}"{hidden}>
      <p class="nf-sub">{esc(self.P.get("notfound.sub", block_lang))}</p>
      <ul class="nf-quick" aria-label="{esc(self.P.get("notfound.quick", block_lang))}">
        <li><a class="nf-btn nf-btn--primary" href="{self.url(block_lang, None, "hub")}">{esc(self.P.get("notfound.cta", block_lang))}</a></li>{quick}
      </ul>
      <div class="nf-more">
        <p class="nf-label">{esc(self.P.get("hub.popular.title", block_lang))}</p>
        <ul class="nf-chips">{chips}</ul>
        <p class="nf-label">{esc(self.P.get("guides.title", block_lang))} · {esc(self.P.get("notfound.games", block_lang))}</p>
        <ul class="nf-chips"><li><a class="nf-chip" href="{self.static_url(block_lang, "guides")}">{esc(self.P.get("guides.title", block_lang))}</a></li>{game_links}</ul>
      </div>
    </div>""")
        logo_src = self.asset_url("/assets/img/brand/nexa-logo-dark.png")
        # 083: ko·zh-Hant 문서 틀(헤더·검색창·건너뛰기·푸터·검색 오버레이)을 <template>에
        # 미리 렌더해 두고, 본문 끝 스크립트가 주소의 언어 접두사에 맞춰 즉시 갈아끼웁니다.
        variants = "".join(
            f'<template data-nf-variant="{esc(block_lang)}">'
            f'{self._notfound_localized_chrome(block_lang)}</template>'
            for block_lang in self.languages if block_lang != lang)
        body = f"""
<div class="nf-page">
  <div class="nf-inner">
    <img class="nf-logo" src="{logo_src}" alt="{esc(self.site_name)}" width="117" height="38" decoding="async">
    <p class="nf-code" aria-hidden="true">404</p>
    <h1 data-notfound-heading>{esc(self.P.get("notfound.title", lang))}</h1>{''.join(blocks)}
  </div>
</div>{variants}"""
        # 본문 뒤(문서 끝, defer 스크립트보다 먼저 실행)에서 언어를 고르고 틀을 바꿔 끼웁니다.
        lang_script = f"""<script>
(function () {{
  var path = location.pathname;
  var lower = path.toLowerCase();
  if (path !== lower) {{
    location.replace(lower + location.search + location.hash);
    return;
  }}
  var lang = path.indexOf("{self.base_path}/ko/") === 0 ? "ko"
    : path.indexOf("{self.base_path}/zh-hant/") === 0 ? "zh-Hant" : "{lang}";
  var blocks = document.querySelectorAll("[data-notfound-lang]");
  for (var i = 0; i < blocks.length; i++) {{
    var show = blocks[i].getAttribute("data-notfound-lang") === lang;
    blocks[i].hidden = !show;
    if (show) {{
      var heading = document.querySelector("[data-notfound-heading]");
      if (heading) heading.textContent = blocks[i].getAttribute("data-notfound-title");
    }}
  }}
  if (lang !== "{lang}") {{
    var tpl = document.querySelector('template[data-nf-variant="' + lang + '"]');
    if (tpl && tpl.content) {{
      var swap = function (selector) {{
        var old = document.querySelector(selector);
        var fresh = tpl.content.querySelector(selector);
        if (old && fresh && old.parentNode) old.parentNode.replaceChild(fresh, old);
      }};
      swap("a.nx-skip");
      swap("header.nx-top");
      swap("footer.site-footer");
      swap(".search-overlay");
      swap("button.nx-back-top");
      if (document.body) document.body.setAttribute("data-lang", lang);
    }}
  }}
  document.documentElement.lang = lang === "zh-Hant" ? "zh-Hant" : lang;
}})();
</script>"""
        jsonld = {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": self.P.get("notfound.title", lang),
            "description": self.P.get("notfound.sub", lang),
        }
        self.write("404.html", self.render_page(
            lang=lang, game=None, page="hub", title=f"404 · {self.site_name}",
            description=self.P.get("notfound.sub", lang), body=body, jsonld=jsonld,
            noindex=True, scripts=lang_script))

    def build_headers(self) -> None:
        self.write("_headers", (
            "/assets/data/*\n  Cache-Control: public, max-age=300\n"
            "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n"
            "/sitemap.xml\n  Cache-Control: public, max-age=0, must-revalidate\n"
            "  Content-Type: application/xml; charset=utf-8\n"
            "/robots.txt\n  Cache-Control: public, max-age=0, must-revalidate\n"
            "  Content-Type: text/plain; charset=utf-8\n"
            "/*\n  X-Content-Type-Options: nosniff\n"
            "  Referrer-Policy: strict-origin-when-cross-origin\n"
            "  X-Frame-Options: SAMEORIGIN\n"
        ))

    def build_redirects(self) -> None:
        """220-A: Cloudflare Pages `_redirects` — site/_redirects 원본을 dist/ 루트로 복사합니다.

        `/ko/<게임>/` 처럼 예상하지만 실제로 없는 경로를 존재하는 허브(`/<게임>/`)로 301 보냅니다.
        `{{ORIGIN}}`·`{{BASE}}` 자리표시자는 config.json site_origin·base_path 로 치환됩니다.
        """
        src = ROOT / "site" / "_redirects"
        if not src.is_file():
            return
        text = (src.read_text(encoding="utf-8")
                    .replace("{{ORIGIN}}", self.origin)
                    .replace("{{BASE}}", self.base_path))
        leftover = sorted(set(re.findall(r"\{\{[A-Za-z_]+\}\}", text)))
        if leftover:
            die(f"site/_redirects: 치환되지 않은 자리표시자 {', '.join(leftover)}")
        self.write("_redirects", text)

    def app_search_entries(self, slug: str, lang: str) -> list[dict]:
        """독립 허브 한 개의 검색 항목 — 게임 한 건 + 하위 탭/도구 전부.

        허브 자체는 한국어 화면이라 언어별로 같은 주소를 넣고 titles 만 번역합니다.
        (영문 검색어로도 들어갈 수 있게 하는 것이 목적입니다.)
        """
        meta = self.app_meta(slug)
        name = self.app_label(slug, lang)
        name_en = self.app_name_en(slug)
        url = self.extra_app_href(slug)
        cover = self.cover_url(slug)
        color = self.app_accent(slug)
        genre = self.genre_of.get(slug, "")
        nav_label = self.P.get(EXTRA_APPS[slug].get("label_key", f"nav.{slug}"), lang)
        aliases = [str(a) for a in (meta.get("aliases") or [])]
        card_key = f"hub.{slug}.card"
        summary = self.P.get(card_key, lang) if self.P.has(card_key) else ""
        state_text = self.app_state_text(slug, lang)
        entries = [{
            "kind": "game", "cat": "game", "slug": slug, "title": name,
            "sub": summary or state_text,
            "url": url,
            "badge": self.P.get("search.cat.game", lang),
            "img": cover, "color": color, "genre": genre, "ui": "ko",
            "related_badge": self.P.get("search.cat.related", lang),
            "state": state_text,
            # 069-A: 검색 결과 신선도 칩 재료(실제 갱신일만).
            "updated": str(meta.get("updated") or "")[:10],
            "keys": dedupe_keys(" ".join(filter(None, [name, name_en, nav_label, slug, "hub", "허브"] + aliases))),
        }]
        for tool in meta.get("tools") or []:
            title = tr(tool.get("label"), lang)
            if not title:
                continue
            href = str(tool.get("href") or "")
            if not href.startswith("#"):
                continue
            cat = str(tool.get("cat") or "tool")
            entries.append({
                "kind": "tool", "cat": cat, "slug": slug, "title": title,
                "sub": name,
                "url": url + href,
                "badge": self.P.get(f"search.cat.{cat}", lang),
                "updated": str(meta.get("updated") or "")[:10],
                "img": cover, "color": color, "genre": genre, "ui": "ko",
                "keys": dedupe_keys(" ".join(filter(None, [title, name, name_en, slug]
                                                   + aliases
                                                   + [str(a) for a in (tool.get("aliases") or [])]))),
            })
        return entries

    def search_index(self) -> dict:
        entries = []
        for lang in self.languages:
            entries.append({
                "kind": "hub", "cat": "game", "lang": lang, "title": self.site_name,
                "sub": self.P.get("site.tagline", lang), "url": self.url(lang, None, "hub"),
                "badge": self.P.get("search.kind.hub", lang),
                "img": "", "color": "#ff2e63", "genre": "",
                "keys": " ".join(["gmeta", "티어큐", self.site_name, "hub", "허브",
                                  "games", "게임 목록", "홈", "home"]),
            })
            for game in self.games:
                aliases = " ".join(GAME_SEARCH_ALIASES.get(game.slug, []))
                cover = self.cover_url(game.slug)
                accent = game.theme_value("accent", "#ff2e63")
                genre = self.genre_of.get(game.slug, "")
                game_state, data_state = self.game_states(game)
                for entry in game.search_entries(lang, self.url, self.t):
                    entry["slug"] = game.slug
                    entry["lang"] = lang
                    entry["img"] = cover
                    entry["color"] = accent
                    entry["genre"] = genre
                    entry["updated"] = str(game.meta.get("updated_at") or "")[:10]
                    entry.setdefault("cat", "game")
                    if entry["kind"] == "game":
                        # 카드·출시 일정과 같은 상태 두 값을 검색 결과 부제로도 보여 줍니다.
                        entry["badge"] = self.P.get(f"search.cat.game", lang)
                        entry["related_badge"] = self.P.get("search.cat.related", lang)
                        entry["state"] = f'{self.P.get("state.game." + game_state, lang)} · '\
                                        f'{self.P.get("state.data." + data_state, lang)}'
                    else:
                        entry["badge"] = self.P.get(f"search.cat.{entry['cat']}", lang) \
                            if entry["cat"] in ("game", "tool", "stats", "guide", "related") \
                            else self.P.get("search.kind.character", lang)
                    if aliases:
                        entry["keys"] = " ".join(filter(None, [entry.get("keys", ""), aliases]))
                    entry["keys"] = dedupe_keys(entry.get("keys", ""))
                    entries.append(entry)
            for slug in EXTRA_APPS:
                for entry in self.app_search_entries(slug, lang):
                    entry["lang"] = lang
                    entries.append(entry)
            for tool in self.tool_pages_published():
                if tool["lang"] != lang:
                    continue
                hub_slug = tool["hub"]
                entries.append({
                    "kind": "tool", "cat": tool["cat"], "slug": hub_slug, "lang": lang,
                    "title": tool["title"], "sub": self.app_label(hub_slug, lang),
                    "url": tool["url"], "badge": self.P.get(f"search.cat.{tool['cat']}", lang),
                    "updated": tool["updated"], "img": self.cover_url(hub_slug),
                    "color": self.app_accent(hub_slug), "genre": self.genre_of.get(hub_slug, ""),
                    "ui": "ko",
                    "keys": dedupe_keys(" ".join(filter(None, [tool["title"]] + tool["keywords"]
                                                               + tool["aliases"] + [hub_slug]))),
                })
            for page_id in STATIC_PAGES:
                if page_id == "guides":
                    title = self.P.get("guides.title", lang)
                    sub = self.P.get("guides.sub", lang)
                    keys = " ".join([title, "guide", "guides", "가이드", "指南", "how to", "공략"])
                    cat = "guide"
                else:
                    entry_data = (self.pages_data.get("pages") or {})[page_id]
                    label = f"data/pages.json pages.{page_id}"
                    title = multi(entry_data.get("title"), lang, label)
                    sub = multi(entry_data.get("summary"), lang, label)
                    keys = " ".join([title, page_id, self.site_name])
                    cat = "guide"
                entries.append({
                    "kind": "page", "cat": cat, "lang": lang, "title": title, "sub": sub,
                    "url": self.static_url(lang, page_id),
                    "badge": self.P.get(f"search.cat.{cat}", lang), "keys": dedupe_keys(keys),
                    "img": "", "color": "#8b93a7", "genre": "",
                })
            for guide in self.guides:
                game_name = self.guide_game_label(guide, lang) or self.site_name
                in_registry = bool(guide.game) and guide.game in self.by_slug
                entries.append({
                    "kind": "guide", "cat": "guide", "slug": guide.game or "", "lang": lang, "title": guide.title(lang),
                    "updated": guide.updated_at,
                    "sub": guide.summary(lang), "url": self.guide_url(lang, guide),
                    "badge": self.P.get("search.cat.guide", lang),
                    "img": self.cover_url(guide.game) if guide.game else "",
                    "color": self.by_slug[guide.game].theme_value("accent", "#ff2e63") if in_registry else "#8b93a7",
                    "genre": self.genre_of.get(guide.game, "") if guide.game else "",
                    "keys": dedupe_keys(" ".join(filter(None, [guide.search_blob(lang), game_name,
                                                              " ".join(guide.tags), "가이드", "guide", "指南"]))),
                })
        return {"generated_at": self.build_date, "build_id": self.build_id, "entries": entries}

    def search_index_url(self) -> str:
        return self.asset_url(f"/assets/data/search-{self.build_id}.json")

    def extra_app_urls(self) -> list[dict]:
        """독립 허브 앱의 주소 목록 (sitemap·검증이 공유)."""
        items = []
        for slug, meta in EXTRA_APPS.items():
            items.append({
                "slug": slug,
                "url": f"{self.base_path}/{slug}/",
                "lang": meta.get("lang", self.default_lang),
                "sitemap": bool(meta.get("sitemap", True)),
            })
        return items

    def extra_app_href(self, slug: str) -> str:
        return f"{self.base_path}/{slug}/"

    # ---------------- P1-2/P1-4: 독립 도구 URL (선언형) ---------------- #
    def resolve_tool_pages(self, payload: dict, *, source: str = "data/tool-pages.json") -> list[dict]:
        """data/tool-pages.json 의 tools[] 를 검증·해석합니다.

        공통 정적 빌드 구조: 게임별 세부 콘텐츠는 각 허브 담당이지만, 독립 주소·메타·sitemap·
        JSON-LD·허브 내부링크는 이 선언 하나로 builder 가 같은 규칙으로 만듭니다.
        """
        # 208-A: 도구 페이지 표시 문구(title·description·lede)의 독립 단어 NEXA 를 site_name 으로 맞춥니다.
        payload = brandify(payload, self.site_name)
        if not payload:
            return []
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            die(f"{source}: schema_version 은 1 이어야 합니다.")
        tools = payload.get("tools")
        if tools is None:
            return []
        if not isinstance(tools, list):
            die(f"{source}: tools 는 배열이어야 합니다.")
        resolved: list[dict] = []
        seen_ids: set[str] = set()
        seen_urls: set[str] = set()
        reserved = (set(EXTRA_APPS) | set(self.by_slug) | set(STATIC_PAGES)
                    | {self.slug(lang) for lang in self.languages})
        for raw in tools:
            if not isinstance(raw, dict):
                die(f"{source}: tools 항목은 객체여야 합니다.")
            label = f"{source} tools[{raw.get('id') or '?'}]"
            tid = str(raw.get("id") or "").strip()
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", tid):
                die(f"{label}: id 는 소문자·숫자·하이픈만 씁니다 (지금: {tid!r})")
            if tid in seen_ids:
                die(f"{label}: id 중복 — {tid}")
            seen_ids.add(tid)
            hub = str(raw.get("hub") or "").strip()
            if hub not in EXTRA_APPS:
                die(f"{label}: hub({hub!r}) 가 EXTRA_APPS 에 없습니다.")
            status = str(raw.get("status") or "draft").strip()
            if status not in ("draft", "published"):
                die(f"{label}: status 는 draft 또는 published 여야 합니다 (지금: {status!r})")
            lang = str(raw.get("lang") or EXTRA_APPS[hub].get("lang", self.default_lang)).strip()
            if lang not in self.languages:
                die(f"{label}: lang({lang!r}) 이 config languages 에 없습니다.")
            slug = str(raw.get("slug") or tid).strip()
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
                die(f"{label}: slug 는 소문자·숫자·하이픈만 씁니다 (지금: {slug!r})")
            if slug in reserved:
                die(f"{label}: slug({slug!r}) 가 기존 주소와 겹칩니다.")
            url = f"{self.base_path}/{hub}/{slug}/"
            if url in seen_urls:
                die(f"{label}: 주소 중복 — {url}")
            seen_urls.add(url)
            anchor = str(raw.get("anchor") or "").strip()
            if anchor and not anchor.startswith("#"):
                anchor = "#" + anchor
            if status == "published" and not anchor:
                die(f"{label}: published 도구는 허브 안 도구를 가리키는 anchor(예: #tab-type)가 필요합니다.")

            def _localized(field: str) -> str:
                value = raw.get(field)
                if isinstance(value, dict):
                    for key in (lang, "ko", "en"):
                        text = value.get(key)
                        if text:
                            return str(text).strip()
                    return ""
                return str(value or "").strip()

            title = _localized("title")
            desc = _localized("description")
            lede = _localized("lede") or desc
            updated = str(raw.get("updated") or "").strip()[:10]
            if status == "published":
                if not title or not desc:
                    die(f"{label}: published 도구는 title·description 이 필요합니다.")
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", updated):
                    die(f"{label}: published 도구는 updated(YYYY-MM-DD) 가 필요합니다.")
            updated = updated if re.fullmatch(r"\d{4}-\d{2}-\d{2}", updated) else self.build_date
            cat = str(raw.get("cat") or "tool").strip()
            if cat not in ("tool", "stats", "guide"):
                die(f"{label}: cat 은 tool·stats·guide 중 하나여야 합니다 (지금: {cat!r})")
            # 094-B content 인터페이스: 선언은 렌더러와 원본 위치만 말하고 데이터는 복사하지 않습니다.
            content = raw.get("content")
            if status == "published" and not content:
                die(f"{label}: published 도구는 content(renderer+source)가 필요합니다 "
                    "(초기 HTML 표·예시 없는 얇은 랜딩 방지).")
            content_resolved = None
            if content is not None:
                if not isinstance(content, dict):
                    die(f"{label}: content 는 객체여야 합니다.")
                renderer = str(content.get("renderer") or "").strip()
                allowed = (set(TOOL_CONTENT_RENDERERS) | set(TOOL_CONTENT_RESERVED)
                           | set(getattr(self, "tool_content_renderers", {}) or {}))
                if renderer not in allowed:
                    die(f"{label}: content.renderer({renderer!r}) 가 허용 목록에 없습니다 "
                        f"({sorted(allowed)}).")
                source = content.get("source") or {}
                if not isinstance(source, dict):
                    die(f"{label}: content.source 는 객체여야 합니다.")
                source_hub = str(source.get("hub") or hub).strip()
                if source_hub not in EXTRA_APPS:
                    die(f"{label}: content.source.hub({source_hub!r}) 가 EXTRA_APPS 에 없습니다.")
                block = str(source.get("block") or "").strip()
                if renderer in TOOL_CONTENT_RENDERERS and not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", block):
                    die(f"{label}: content.source.block(JSON 블록 id)이 필요합니다.")
                content_resolved = {"renderer": renderer,
                                    "source": {"hub": source_hub, "block": block}}
            # 108-B: 도구↔가이드 상호 연결 선언 — 가이드 slug 가 실재해야 빌드됩니다.
            guide_slugs = [str(g).strip() for g in (raw.get("guides") or []) if str(g).strip()]
            known_guides = {g.slug for g in getattr(self, "guides", [])}
            for gslug in guide_slugs:
                if known_guides and gslug not in known_guides:
                    die(f"{label}: guides 의 {gslug!r} 가 data/guides 에 없습니다.")
            keywords = [str(k).strip() for k in (raw.get("keywords") or []) if str(k).strip()]
            aliases = [str(k).strip() for k in (raw.get("aliases") or []) if str(k).strip()]
            resolved.append({
                "id": tid, "hub": hub, "slug": slug, "lang": lang, "status": status,
                "url": url, "anchor": anchor, "title": title, "description": desc,
                "lede": lede, "updated": updated, "cat": cat,
                "keywords": keywords, "aliases": aliases, "guides": guide_slugs,
                "content": content_resolved,
            })

        # 앵커 호환(P1-3): 기존 #해시 동선이 실제로 있는 id 를 가리키는지 확인합니다.
        for tool in resolved:
            if not tool["anchor"]:
                continue
            src = SITE / "extra" / tool["hub"] / "index.html"
            if not src.exists():
                die(f"{source} {tool['id']}: site/extra/{tool['hub']}/index.html 이 없습니다.")
            hub_html = src.read_text(encoding="utf-8")
            target_id = tool["anchor"][1:]
            if f'id="{target_id}"' not in hub_html and f"id='{target_id}'" not in hub_html:
                die(f"{source} {tool['id']}: anchor {tool['anchor']} 가 site/extra/{tool['hub']}/index.html 에 없습니다.")
        return resolved

    def tool_pages_published(self) -> list[dict]:
        return [tool for tool in getattr(self, "tool_pages", []) if tool.get("status") == "published"]

    def tool_page_title(self, tool: dict) -> str:
        return f"{tool['title']} · {self.app_label(tool['hub'], tool['lang'])} · {self.site_name}"

    def tool_page_jsonld(self, tool: dict) -> dict:
        """독립 도구 URL 의 구조화 데이터 — WebApplication + BreadcrumbList.

        dateModified 는 sitemap lastmod·화면 갱신일과 같은 값(tool.updated)입니다.
        """
        lang = tool["lang"]
        canonical = f"{self.origin}{tool['url']}"
        home_url = f"{self.origin}{self.url(lang, None, 'hub')}"
        hub_url = f"{self.origin}{self.extra_app_href(tool['hub'])}"
        hub_label = self.app_label(tool["hub"], lang)
        webapp = {
            "@type": "WebApplication",
            "@id": canonical + "#app",
            "name": tool["title"],
            "description": tool["description"],
            "url": canonical,
            "applicationCategory": "GameApplication",
            "operatingSystem": "Web",
            "isAccessibleForFree": True,
            "inLanguage": HTML_LANGS.get(lang, lang),
            "dateModified": tool["updated"],
            "isPartOf": {"@type": "WebSite", "name": self.site_name,
                         "url": f"{self.origin}{self.base_path}/"},
            "publisher": {"@type": "Organization", "name": self.site_name,
                          "logo": {"@type": "ImageObject", "url": self.logo_url()}},
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        }
        if tool["keywords"]:
            webapp["keywords"] = ", ".join(tool["keywords"])
        breadcrumb = {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": self.site_name, "item": home_url},
                {"@type": "ListItem", "position": 2, "name": hub_label, "item": hub_url},
                {"@type": "ListItem", "position": 3, "name": tool["title"], "item": canonical},
            ],
        }
        graph = [webapp, breadcrumb]
        faq = self.tool_faq(tool)
        if faq:
            # 097-B: 화면 FAQ 와 같은 문장을 FAQPage 로도 싣습니다(단일 원본).
            graph.append({"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": item["q"],
                 "acceptedAnswer": {"@type": "Answer", "text": item["a"]}}
                for item in faq]})
        return {"@context": "https://schema.org", "@graph": graph}

    # 097-B/098-B: 문서 마커 블록이 원본인 도구 — 렌더러별 (문서, 마커 접두사).
    _DOC_TOOL_SOURCES = {
        "genshin-resin-calculator": ("096a-next-seo-data.md", "096A"),
        "starrail-trailblaze-power-calculator": ("096a-next-seo-data.md", "096A"),
        "wuwa-waveplate-calculator": ("097a-next-seo-data.md", "097A"),
        "pokemon-speed-calculator": ("097a-next-seo-data.md", "097A"),
        "maplestory-boss-crystal-calculator": ("099a-next-seo-data.md", "099A"),
        "lol-aram-augment-tier": ("099a-next-seo-data.md", "099A"),
        "arc-raiders-weapon-loadout-tier": ("100a-next-seo-data.md", "100A"),
        "sts2-card-character-tier": ("100a-next-seo-data.md", "100A"),
        "genshin-pity-calculator": ("101a-next-seo-data.md", "101A"),
        "starrail-warp-calculator": ("101a-next-seo-data.md", "101A"),
        "maplestory-starforce-calculator": ("105b-starforce-convene-data.md", "102A"),
        "wuwa-convene-calculator": ("105b-starforce-convene-data.md", "102A"),
    }

    def _doc_source(self, tool: dict) -> tuple[dict, list]:
        """문서 원본 도구(레진·개척력·웨이브플레이트·스피드)의 데이터·FAQ."""
        renderer = (tool.get("content") or {}).get("renderer") or tool["id"]
        doc_name, prefix = self._DOC_TOOL_SOURCES[renderer]
        cache = getattr(self, "_tool_content_cache", None)
        if cache is None:
            cache = self._tool_content_cache = {}
        key = (doc_name, tool["id"])
        if key not in cache:
            doc = ROOT / "docs" / doc_name
            label = f"독립 도구 {tool['id']} (docs/{doc_name})"
            if not doc.exists():
                die(f"{label}: 원본 문서가 없습니다.")
            try:
                cache[key] = tool_content.extract_doc_blocks(
                    doc.read_text(encoding="utf-8"), tool["id"], label,
                    prefix=prefix, doc_name=f"docs/{doc_name}")
            except tool_content.ToolContentError as exc:
                die(str(exc))
        return cache[key]

    def _stamina_source(self, tool: dict) -> tuple[dict, list]:
        return self._doc_source(tool)

    def tool_faq(self, tool: dict) -> list:
        content = tool.get("content") or {}
        if content.get("renderer") in tool_content.DOC_FAQ_RENDERERS:
            # 097-B/098-B: 화면 FAQ 와 같은 문장을 FAQPage 로도 싣습니다(단일 원본).
            return brandify(self._doc_source(tool)[1], self.site_name)
        return []

    def tool_content_html(self, tool: dict) -> str:
        """094-B: content.renderer 로 초기 HTML 본문(표·예시·계산기)을 생성합니다.

        원본은 content.source 의 허브 JSON 블록 하나뿐입니다. 렌더러가 없거나
        원본이 깨지면 빈 본문으로 내보내지 않고 빌드를 멈춥니다.
        쿠폰 모듈이 등록한 렌더러(site.tool_content_renderers)도 같은 통로를 씁니다.
        208-A: 표시 문구의 독립 단어 NEXA 를 config.json site_name 으로 치환합니다.
        """
        return brandify(self._tool_content_html(tool), self.site_name)

    def _tool_content_html(self, tool: dict) -> str:
        content = tool.get("content")
        if not content:
            return ""
        renderer = content.get("renderer") or ""
        custom = (getattr(self, "tool_content_renderers", {}) or {}).get(renderer)
        if custom is not None:
            return custom(self, tool)
        if renderer not in TOOL_CONTENT_RENDERERS:
            die(f"독립 도구 {tool['id']}: content.renderer({renderer!r}) 렌더러가 등록되지 않았습니다. "
                "쿠폰 페이지는 coupon_pages.register_coupon_pages(site) 에서 "
                "site.tool_content_renderers 에 렌더러를 등록해야 합니다.")
        if renderer in tool_content.STAMINA_RENDERERS + (tool_content.WAVEPLATE_RENDERER,) + tool_content.PITY_RENDERERS + (
                tool_content.STARFORCE_RENDERER, tool_content.CONVENE_RENDERER):
            data, faq = self._doc_source(tool)
            doc_name = self._DOC_TOOL_SOURCES[renderer][0]
            label = f"독립 도구 {tool['id']} (docs/{doc_name})"
            try:
                render = {"genshin-resin-calculator": tool_content.render_resin,
                          "starrail-trailblaze-power-calculator": tool_content.render_trailblaze,
                          "wuwa-waveplate-calculator": tool_content.render_waveplate,
                          "genshin-pity-calculator": tool_content.render_genshin_pity,
                          "starrail-warp-calculator": tool_content.render_starrail_warp,
                          "maplestory-starforce-calculator": tool_content.render_starforce,
                          "wuwa-convene-calculator": tool_content.render_convene}[renderer]
                return render(data, faq, hub_href=self.extra_app_href(tool["hub"]), label=label)
            except tool_content.ToolContentError as exc:
                die(str(exc))
        source = content.get("source") or {}
        source_hub = source.get("hub") or tool["hub"]
        block = source.get("block") or ""
        label = f"독립 도구 {tool['id']} (site/extra/{source_hub}/index.html {block})"
        cache = getattr(self, "_tool_content_cache", None)
        if cache is None:
            cache = self._tool_content_cache = {}
        key = (source_hub, block)
        if key not in cache:
            src = SITE / "extra" / source_hub / "index.html"
            if not src.exists():
                die(f"{label}: 원본 허브 파일이 없습니다.")
            hub_html = src.read_text(encoding="utf-8")
            try:
                data = tool_content.extract_json_block(hub_html, block, label)
                icons = (tool_content.parse_tft_icons(hub_html, label)
                         if renderer == "tft-item-combiner" else None)
            except tool_content.ToolContentError as exc:
                die(str(exc))
            cache[key] = (data, icons)
        data, icons = cache[key]
        hub_href = self.extra_app_href(tool["hub"])
        try:
            if renderer == "tft-item-combiner":
                return tool_content.render_tft(data, icons, hub_href=hub_href, label=label)
            if renderer == "genshin-reactions":
                return tool_content.render_genshin(data, hub_href=hub_href, label=label)
            if renderer == tool_content.SPEED_RENDERER:
                # 종족값은 허브 #pkm-data, 산식·FAQ 는 docs/097a 원본입니다.
                doc_data, faq = self._doc_source(tool)
                return tool_content.render_pokemon_speed(
                    data, doc_data, faq, hub_href=hub_href, label=label)
            if renderer == tool_content.MAPLE_BOSS_RENDERER:
                # 보스 가격은 허브 #maple-data, 규칙·예시·FAQ 는 docs/099a 원본입니다.
                doc_data, faq = self._doc_source(tool)
                return tool_content.render_maple_boss(
                    data, doc_data, faq, hub_href=hub_href, label=label)
            if renderer == tool_content.LOL_AUG_RENDERER:
                # 증강·챔피언 점수는 허브 #lol-data, 예시·출처·FAQ 는 docs/099a 원본입니다.
                doc_data, faq = self._doc_source(tool)
                return tool_content.render_lol_aug(
                    data, doc_data, faq, hub_href=hub_href, label=label, site_name=self.site_name)
            if renderer == tool_content.ARC_RENDERER:
                # 무기 수치는 허브 #arc-data, 플래너 옵션·예시·FAQ 는 docs/100a 원본입니다.
                doc_data, faq = self._doc_source(tool)
                return tool_content.render_arc(
                    data, doc_data, faq, hub_href=hub_href, label=label, site_name=self.site_name)
            if renderer == tool_content.STS2_RENDERER:
                # 캐릭터·카드는 허브 #st-data, 버전·출처·FAQ 는 docs/100a 원본입니다.
                doc_data, faq = self._doc_source(tool)
                return tool_content.render_sts2(
                    data, doc_data, faq, hub_href=hub_href, label=label, site_name=self.site_name)
            return tool_content.render_pokemon(data, hub_href=hub_href, label=label)
        except tool_content.ToolContentError as exc:
            die(str(exc))

    def tool_page_body(self, tool: dict) -> str:
        lang = tool["lang"]
        hub = tool["hub"]
        hub_href = self.extra_app_href(hub)
        hub_label = self.app_label(hub, lang)
        home_href = self.url(lang, None, "hub")
        anchor_href = hub_href + tool["anchor"]
        related = [t for t in self.tool_pages_published()
                   if t["hub"] == hub and t["id"] != tool["id"]]
        related_html = ""
        if related:
            items = "".join(f'<li><a href="{esc(t["url"])}">{esc(t["title"])}</a></li>' for t in related)
            related_html = (
                f'<section class="nx-card" id="tool-related" data-tool-related="1" data-component="ToolRelated">'
                f'<div class="nx-ch"><h2>{esc(self.P.get("toolpage.related", lang))}</h2></div>'
                f'<div class="nx-cb"><ul class="nx-linklist">{items}</ul></div></section>')
        links = "".join(
            f'<li><a href="{esc(href)}">{esc(label)}</a></li>'
            for href, label in self.extra_seo_links(hub, lang))
        # 108-B: 도구→가이드 동선. 선언된 가이드가 없으면 가이드 목록으로 잇습니다.
        by_guide_slug = {g.slug: g for g in self.guides}
        guide_items = "".join(
            f'<li><a href="{esc(self.guide_url(lang, by_guide_slug[gs]))}">'
            f'{esc(by_guide_slug[gs].title(lang))}</a></li>'
            for gs in tool.get("guides") or [] if gs in by_guide_slug)
        guide_items += (f'<li><a href="{esc(self.static_url(lang, "guides"))}">'
                        f'{esc(self.P.get("toolpage.guides_all", lang))} →</a></li>')
        guides_html = (
            f'<section class="nx-card" id="tool-guides" data-tool-guides="1" data-component="ToolGuides">'
            f'<div class="nx-ch"><h2>{esc(self.P.get("toolpage.guides", lang))}</h2></div>'
            f'<div class="nx-cb"><ul class="nx-linklist">{guide_items}</ul></div></section>')
        # 094-B: content 가 있으면 이 페이지에서 계산이 끝나고, 허브 링크는 아래 보조 동선입니다.
        content_html = self.tool_content_html(tool)
        if content_html:
            head_extra = ""
            hub_cta = f"""
  <section class="nx-card" data-tool-hub-cta="1" data-component="ToolHubCta">
    <div class="nx-cb">
      <p><a class="nx-chip" href="{esc(anchor_href)}">{esc(self.P.get("toolpage.open", lang))} →</a></p>
      <p><a href="{esc(hub_href)}">{esc(self.P.get("toolpage.back", lang))}</a></p>
    </div>
  </section>"""
        else:
            note = tpl(self.P.get("toolpage.standalone_note", lang), hub=hub_label)
            head_extra = f"""
      <p class="nx-note">{esc(note)}</p>
      <p><a class="nx-chip" href="{esc(anchor_href)}">{esc(self.P.get("toolpage.open", lang))} →</a></p>
      <p><a href="{esc(hub_href)}">{esc(self.P.get("toolpage.back", lang))}</a></p>"""
            hub_cta = ""
        return f"""
<div class="nx-shell">
  <nav class="nx-crumb" aria-label="Breadcrumb">
    <a href="{esc(home_href)}">{esc(self.site_name)}</a>
    <span aria-hidden="true">/</span>
    <a href="{esc(hub_href)}">{esc(hub_label)}</a>
    <span aria-hidden="true">/</span>
    <span aria-current="page">{esc(tool["title"])}</span>
  </nav>
  <section class="nx-card" data-tool-page="{esc(tool["id"])}">
    <div class="nx-cb">
      <p class="nx-eyebrow">{esc(hub_label)}</p>
      <h1>{esc(tool["title"])}</h1>
      <p class="nx-lede">{esc(tool["lede"])}</p>{head_extra}
      <p class="nx-note">{esc(self.P.get("toolpage.updated", lang))} <time datetime="{esc(tool["updated"])}">{esc(tool["updated"])}</time></p>
      <nav class="tc-quicknav" data-component="ToolQuickNav" aria-label="{esc(hub_label)}">
        <a href="{esc(hub_href)}">{esc(hub_label)} →</a>
        <a href="#tool-guides">{esc(self.P.get("toolpage.guides", lang))} →</a>
        <a href="{esc(anchor_href)}">{esc(self.P.get("toolpage.open", lang))} →</a>
      </nav>
    </div>
  </section>
  {content_html}
  {hub_cta}
  {guides_html}
  {related_html}
  <section class="nx-card" data-seo-related="{esc(hub)}">
    <div class="nx-ch"><h2>{esc(self.seo_related.get("related_title") or "함께 보면 좋아요")}</h2></div>
    <div class="nx-cb"><ul class="nx-linklist">{links}</ul></div>
  </section>
</div>
"""

    def render_tool_page(self, tool: dict) -> str:
        """독립 도구 URL 한 장 — 고유 title·description·canonical·OG·JSON-LD 를 공통 템플릿으로 생성."""
        lang = tool["lang"]
        canonical = f"{self.origin}{tool['url']}"
        urls = {other: (tool["url"] if other == lang else self.lang_home_url(other))
                for other in self.languages}
        hreflang = (f'<link rel="alternate" hreflang="{lang}" href="{canonical}">\n'
                    f'<link rel="alternate" hreflang="x-default" href="{canonical}">')
        scripts = self.analytics_snippet() or ""
        extra_css = ""
        if tool.get("content"):
            # 094-B: 도구 전용 JS/CSS 는 content 가 있는 도구 페이지에만 싣습니다.
            scripts += (f'<script src="{self.asset_url("/assets/js/tool-pages.js")}'
                        f'?v={self.build_id}" defer></script>\n')
            extra_css = (f'<link rel="stylesheet" href="{self.asset_url("/assets/css/tool-pages.css")}'
                         f'?v={self.build_id}">\n')
        return self.render_page(
            lang=lang, game=None, page="tool",
            title=self.tool_page_title(tool),
            description=tool["description"],
            body=self.tool_page_body(tool), scripts=scripts,
            jsonld=self.tool_page_jsonld(tool), urls=urls,
            og_slug=tool["hub"], hreflang=hreflang, extra_css=extra_css,
        )

    def tool_sitemap_entry(self, tool: dict) -> str:
        """독립 도구 URL 의 sitemap 항목 — url_groups() 와 같은 규칙(단일 언어 + x-default)."""
        loc = f"{self.origin}{tool['url']}"
        image = self.sitemap_image(self.extra_app_href(tool["hub"]))
        image_xml = (f"\n    <image:image><image:loc>{image}</image:loc></image:image>"
                     if image else "")
        return (
            f"  <url>\n    <loc>{loc}</loc>\n"
            f"    <lastmod>{tool['updated']}</lastmod>{image_xml}\n"
            f'      <xhtml:link rel="alternate" hreflang="{tool["lang"]}" href="{loc}"/>\n'
            f'      <xhtml:link rel="alternate" hreflang="x-default" href="{loc}"/>\n'
            f"  </url>"
        )

    def build_tool_pages(self) -> int:
        """published 독립 도구 URL 페이지를 dist/ 에 생성합니다(0개면 아무 것도 하지 않음)."""
        count = 0
        for tool in self.tool_pages_published():
            self.write(self.html_rel(tool["url"]), self.render_tool_page(tool))
            count += 1
        return count

    def prerender_summary(self, slug: str, lang: str) -> str:
        """독립 허브 초기 HTML 에 넣을 정적 요약+도구 링크 목록(046-A 파일럿).

        data/apps.json 의 tools[] 와 data/i18n.json 의 hub.<slug>.desc/card 를
        단일 소스로 씁니다(JS 전용 도구 목록이 초기 HTML 에도 있게). 허브 JS 는
        이 섹션을 건드리지 않고, 도구 링크는 기존 #tab- 해시 동선을 그대로 타므로
        중복 렌더링 없이 탭 전환이 됩니다. 자료가 없으면 빈 섹션을 내보내지 않고
        빌드를 멈춥니다.
        """
        if slug not in EXTRA_APPS:
            die(f"사전 렌더링: {slug} 는 EXTRA_APPS 에 없는 허브입니다.")
        name = self.app_label(slug, lang)
        desc = ""
        for key in (f"hub.{slug}.desc", f"hub.{slug}.card"):
            if self.P.has(key):
                desc = self.P.get(key, lang)
                break
        meta_bits = [self.P.get(f"hub.{slug}.{part}", lang)
                     for part in ("genre", "release") if self.P.has(f"hub.{slug}.{part}")]
        items = []
        for tool in self.app_meta(slug).get("tools") or []:
            label = tr(tool.get("label"), lang)
            href = str(tool.get("href") or "")
            if not label or not href:
                continue
            if href.startswith("#"):
                href = self.extra_app_href(slug) + href
            elif not href.startswith(("http://", "https://", "/")):
                href = self.extra_app_href(slug) + href.lstrip("/")
            items.append(f'        <li><a href="{esc(href)}">{esc(label)}</a></li>')
        if not desc and not items:
            die(f"site/extra/{slug}/: 사전 렌더링 자료가 없습니다 — "
                f"data/i18n.json hub.{slug}.card 와 data/apps.json tools[] 를 확인하세요.")
        title = tpl(self.P.get("hub.prerender.title", lang), name=name)
        lines = [
            f'<section class="prerender-summary nx-card" data-prerender-summary="{esc(slug)}" '
            f'aria-labelledby="prerender-{esc(slug)}-title">',
            '  <div class="nx-ch">',
            f'    <h2 id="prerender-{esc(slug)}-title">{esc(title)}</h2>',
        ]
        if meta_bits:
            lines.append(f'    <small>{esc(" · ".join(meta_bits))}</small>')
        lines.append('  </div>')
        lines.append('  <div class="nx-cb">')
        if desc:
            lines.append(f'    <p class="prerender-summary-text">{esc(desc)}</p>')
        if items:
            lines.append('    <ul class="nx-linklist">')
            lines.extend(items)
            lines.append('    </ul>')
        lines.append(f'    <noscript><p class="nx-note">'
                     f'{esc(self.P.get("hub.prerender.noscript", lang))}</p></noscript>')
        lines.append('  </div>')
        lines.append('</section>')
        return "\n".join(lines)

    @staticmethod
    def _seo_anchor(slug: str, label: str, lang: str) -> str:
        """062-B: 관련 링크 앵커를 검색어에 가깝게 — '원신'보다 '원신 공략 허브'.

        플랫폼 도구(쿠폰·캘린더 등)는 이름 자체가 설명이라 그대로 둡니다.
        """
        if lang == "ko" and slug not in PLATFORM_TOOLS and not label.endswith("허브"):
            return f"{label} 공략 허브"
        return label

    @staticmethod
    def extra_faq_from_jsonld(text: str) -> list[dict]:
        """독립 허브 원본의 FAQPage JSON-LD 에서 Q&A 를 그대로 뽑습니다(062-B).

        calendar·codes·genshin·silver-palace·starrail·wuwa 는 FAQPage 만 있고
        화면에는 Q&A 가 없어, 구조화 데이터가 화면에 없는 내용을 주장했습니다.
        빌드가 같은 문장을 화면에도 렌더링해 둘을 일치시킵니다(원본 무수정).
        """
        found: list[dict] = []
        seen: set[str] = set()
        for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            try:
                payload = json.loads(raw)
            except ValueError:
                continue
            nodes = payload.get("@graph") if isinstance(payload, dict) else None
            for node in nodes if isinstance(nodes, list) else [payload]:
                if not isinstance(node, dict) or node.get("@type") != "FAQPage":
                    continue
                for entry in node.get("mainEntity") or []:
                    if not isinstance(entry, dict):
                        continue
                    q = str(entry.get("name") or "").strip()
                    a = str((entry.get("acceptedAnswer") or {}).get("text") or "").strip()
                    if q and a and q not in seen:
                        seen.add(q)
                        found.append({"q": q, "a": a})
        return found

    def extra_seo_links(self, slug: str, lang: str) -> list[tuple[str, str]]:
        """061-A: 독립 허브 하단 내부링크 — 같은 장르 형제 허브 + 쿠폰/가이드/일정.

        장르는 data/genres.json 단일 소스를 따르고, 쿠폰 링크는
        data/seo-related.json codes_for 에 있는 게임에만 붙입니다.
        """
        links: list[tuple[str, str]] = []
        seen = {slug}
        # P1-2: 이 허브에 공개된 독립 도구 URL 이 있으면 관련 링크 맨 앞에 둡니다(내부 링크 유입).
        for tool in self.tool_pages_published():
            if tool["hub"] == slug:
                links.append((tool["url"], tool["title"]))
        if slug == "codes":
            # 쿠폰 센터에서 각 게임 허브로 — 검색 유입이 게임 페이지로 이어지게.
            for other in self.seo_related.get("codes_for") or []:
                seen.add(other)
                links.append((self.extra_app_href(other),
                              self._seo_anchor(other, self.app_label(other, lang), lang)))
        for group in self.genre_groups:
            slugs = [i["slug"] for i in group["items"] if i["kind"] == "game"]
            if slug not in slugs:
                continue
            for other in slugs:
                if other in seen or len(links) >= 3:
                    continue
                seen.add(other)
                links.append((self.game_href(lang, other),
                              self._seo_anchor(other, self.game_nav_label(lang, other), lang)))
        if slug in (self.seo_related.get("codes_for") or []) and "codes" not in seen:
            links.append((self.extra_app_href("codes"), self.app_label("codes", lang)))
            seen.add("codes")
        for app in ("calendar", "feed"):
            if app not in seen and slug not in PLATFORM_TOOLS:
                links.append((self.extra_app_href(app), self.app_label(app, lang)))
                seen.add(app)
        # 063-A: '가이드'보다 검색어에 가까운 앵커.
        guides_label = ("게임 공략 가이드" if lang == "ko"
                        else self.P.get("nav.guides", lang))
        links.append((self.static_url(lang, "guides"), guides_label))
        return links[:7]

    def extra_seo_block(self, slug: str, lang: str, *, has_faq: bool,
                        visible_faq: list[dict] | None = None) -> str:
        """관련 링크 + 짧은 FAQ. 기존 nx-card 재사용.

        FAQ 는 두 경우만 화면에 냅니다: ①원본 FAQPage 의 Q&A 를 그대로(062-B,
        visible_faq) ②FAQPage 가 없는 허브의 seo-related.json Q&A(061-A).
        """
        items = "".join(
            f'        <li><a href="{esc(href)}">{esc(label)}</a></li>\n'
            for href, label in self.extra_seo_links(slug, lang))
        lines = [
            # 푸터 앞(셸 밖)에 붙으므로 본문과 같은 폭으로 맞춥니다(CSS 파일 무수정).
            f'<section class="prerender-summary nx-card" data-seo-related="{esc(slug)}" '
            f'aria-labelledby="seo-related-{esc(slug)}-title" '
            f'style="width:min(var(--nx-shell,1180px),calc(100% - var(--nx-gutter,36px)));'
            f'margin:24px auto 0">',
            '  <div class="nx-ch">',
            f'    <h2 id="seo-related-{esc(slug)}-title">'
            f'{esc(self.seo_related.get("related_title") or "함께 보면 좋아요")}</h2>',
            '  </div>',
            '  <div class="nx-cb">',
            '    <ul class="nx-linklist">',
            items.rstrip("\n"),
            '    </ul>',
        ]
        # 072-F: 허브 데이터 갱신일을 화면에도 — JSON-LD dateModified·
        # sitemap lastmod 와 같은 재료입니다(220-A: apps.json updated ∪ 실제 데이터 기준일).
        updated = self.extra_hub_updated(slug)
        lines.append(
            f'    <p class="prerender-summary-text">데이터 갱신일 '
            f'<time datetime="{updated}">{updated}</time></p>')
        faq = visible_faq or ([] if has_faq
                              else (self.seo_related.get("faq") or {}).get(slug) or [])
        if faq:
            lines.append(f'    <h3>{esc(self.seo_related.get("faq_title") or "자주 묻는 질문")}</h3>')
            for item in faq:
                lines.append(f'    <details><summary>{esc(item["q"])}</summary>'
                             f'<p class="prerender-summary-text">{esc(item["a"])}</p></details>')
        lines += ['  </div>', '</section>', '']
        return "\n".join(lines)

    def extra_seo_faq_jsonld(self, slug: str) -> str:
        """화면 FAQ 와 같은 문장의 FAQPage JSON-LD(061-A). 자료 없으면 빈 문자열."""
        faq = (self.seo_related.get("faq") or {}).get(slug) or []
        if not faq:
            return ""
        return self.jsonld_tag({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": item["q"],
                 "acceptedAnswer": {"@type": "Answer", "text": item["a"]}}
                for item in faq
            ],
        })

    def extra_seo_inject(self, text: str, slug: str, lang: str) -> str:
        """독립 허브 index 에 관련 링크·FAQ 를 푸터 앞, FAQPage 를 </head> 앞에 넣습니다.

        이미 FAQPage 가 있는 허브는 FAQ 를 중복으로 넣지 않고 링크만 붙입니다.
        원본(site/extra/)은 건드리지 않고 빌드 결과에만 넣습니다(extra_seo_inject 와 같은 방식).
        """
        if 'data-seo-related="' in text:
            return text
        has_faq = '"FAQPage"' in text
        block = self.extra_seo_block(
            slug, lang, has_faq=has_faq,
            visible_faq=self.extra_faq_from_jsonld(text) if has_faq else None)
        match = re.search(r"^([ \t]*)<footer\b[^>]*>", text, re.M)
        if match:
            indent = match.group(1)
            if indent:
                block = "\n".join(indent + line if line.strip() else line
                                  for line in block.split("\n"))
            text = text[:match.start()] + block + text[match.start():]
        else:
            close = text.rfind("</body>")
            if close == -1:
                return text
            text = text[:close] + block + text[close:]
        if not has_faq:
            tag = self.extra_seo_faq_jsonld(slug)
            if tag and "</head>" in text:
                text = text.replace("</head>", tag + "\n</head>", 1)
        return text

    def extra_social_meta(self, text: str, slug: str = "") -> str:
        """066-G: 독립 허브에 twitter:title/description 이 없으면 og 값으로 채웁니다.

        본체 템플릿(base.html)은 둘 다 내보내지만 site/extra/ 허브 14종은
        twitter:card/image만 있어 공유 카드 제목·설명이 비어 보일 수 있습니다.
        원본은 건드리지 않고 빌드 결과에만 넣으며, 이미 있으면 그대로 둡니다.
        """
        if 'property="og:' not in text:
            return text
        # 073-F: 독립 허브 공유 이미지를 공용 한 장에서 타이틀별 카드로
        # 바꿉니다(원본 무수정, 빌드 결과만). 자리표시자 형태를 유지해
        # 뒤의 {{ORIGIN}}/{{BASE}} 치환이 그대로 동작합니다.
        card = self.og_image_path(slug) if slug else ""
        has_card = bool(card) and card != self.og_image_path()
        if has_card:
            card_ref = "{{ORIGIN}}{{BASE}}" + card
            text = re.sub(
                r'(<meta (?:property="og:image"|name="twitter:image") content=")[^"]*(")',
                lambda m: m.group(1) + card_ref + m.group(2), text)
            text = text.replace(
                '<meta property="og:image:type" content="image/png">',
                '<meta property="og:image:type" content="image/jpeg">')
        additions = []
        # 069-A: 본체(base.html)와 같은 미리보기 허용·이미지 메타를 독립 허브에도.
        if 'name="robots"' not in text:
            additions.append(
                '<meta name="robots" content="index,follow,max-image-preview:large,'
                'max-snippet:-1,max-video-preview:-1">')
        if 'property="og:image"' in text and 'property="og:image:type"' not in text:
            additions.append('<meta property="og:image:type" content="'
                             + ("image/jpeg" if has_card else "image/png") + '">')
        # 070-F: 본체(base.html)와 같은 OG 이미지 크기·대체텍스트, RSS·manifest
        # 발견 링크를 독립 허브에도 채웁니다(원본 site/extra/ 는 건드리지 않음).
        if 'property="og:image"' in text and 'property="og:image:width"' not in text:
            additions.append('<meta property="og:image:width" content="1200">')
            additions.append('<meta property="og:image:height" content="630">')
        # 071-F: alt 는 사이트명이 아니라 페이지 제목 — 전 페이지 alt 가
        # "NEXA" 하나면 공유 카드·이미지 검색에서 페이지 구분이 안 됩니다.
        og_title_m = re.search(r'<meta property="og:title" content="([^"]*)"', text)
        title_m = re.search(r"<title>([^<]+)</title>", text)
        share_alt = (og_title_m.group(1) if og_title_m
                     else esc(title_m.group(1).strip()) if title_m else esc(self.site_name))
        if 'property="og:image"' in text and 'property="og:image:alt"' not in text:
            additions.append(f'<meta property="og:image:alt" content="{share_alt}">')
        else:
            text = text.replace(
                '<meta property="og:image:alt" content="NEXA">',
                f'<meta property="og:image:alt" content="{share_alt}">').replace(
                f'<meta property="og:image:alt" content="{esc(self.site_name)}">',
                f'<meta property="og:image:alt" content="{share_alt}">')
        # 073-F: 허브 언어판 RSS 를 가리킵니다(한국어 허브 → /ko/feed.xml).
        hub_lang = EXTRA_APPS.get(slug, {}).get("lang", "ko") if slug else "ko"
        if 'application/rss+xml' not in text:
            additions.append(
                f'<link rel="alternate" type="application/rss+xml" title="{esc(self.site_name)}" '
                f'href="{self.rss_url(hub_lang)}">')
        else:
            text = re.sub(
                r'(<link rel="alternate" type="application/rss\+xml"[^>]*href=")[^"]*(")',
                lambda m: m.group(1) + self.rss_url(hub_lang) + m.group(2), text)
        if 'rel="manifest"' not in text:
            additions.append(
                f'<link rel="manifest" href="{self.base_path}/manifest.webmanifest">')
        if 'name="twitter:image:alt"' not in text:
            additions.append(f'<meta name="twitter:image:alt" content="{share_alt}">')
        else:
            text = text.replace(
                '<meta name="twitter:image:alt" content="NEXA">',
                f'<meta name="twitter:image:alt" content="{share_alt}">')
        # 071-F: 독립 허브 설명도 본체와 같은 160자 상한(문장 경계 절단).
        # description·og·twitter 셋을 함께 맞춰 스니펫이 갈라지지 않게 합니다.
        def _cap_desc(match: re.Match) -> str:
            raw = html.unescape(match.group(2))
            return match.group(1) + esc(self.meta_description(raw)) + '"'
        text = re.sub(
            r'(<meta (?:name="description"|property="og:description"|'
            r'name="twitter:description") content=")([^"]*)"',
            _cap_desc, text)
        if 'property="og:locale:alternate"' not in text:
            additions.append('<meta property="og:locale:alternate" content="en_US">')
            additions.append('<meta property="og:locale:alternate" content="zh_TW">')
        # 141-B: 공유 프리뷰 보강 — secure_url/twitter:url 은 기존 og 값 그대로 복사
        if 'property="og:image:secure_url"' not in text:
            m_img = re.search(r'<meta property="og:image" content="([^"]*)"', text)
            if m_img:
                additions.append(
                    f'<meta property="og:image:secure_url" content="{m_img.group(1)}">')
        if 'name="twitter:url"' not in text:
            m_url = re.search(r'<meta property="og:url" content="([^"]*)"', text)
            if m_url:
                additions.append(f'<meta name="twitter:url" content="{m_url.group(1)}">')
        for twitter_name, og_name in (("twitter:title", "og:title"),
                                      ("twitter:description", "og:description")):
            if f'name="{twitter_name}"' in text:
                continue
            match = re.search(
                rf'<meta property="{og_name}" content="([^"]*)"', text)
            if match:
                additions.append(
                    f'<meta name="{twitter_name}" content="{match.group(1)}">')
        if "</head>" not in text:
            return text
        if not additions:
            return text  # alt 교체·설명 절단만 반영된 경우
        return text.replace("</head>", "\n".join(additions) + "\n</head>", 1)

    def extra_date_modified(self, text: str, slug: str) -> str:
        """072-F: 독립 허브 WebApplication JSON-LD 에 dateModified 를 채웁니다.

        재료는 sitemap lastmod 와 같은 data/apps.json updated 입니다.
        허브 14종 모두 이 값이 없어, 검색엔진이 보는 신선도 신호가
        sitemap 에만 있고 페이지 자체에는 없었습니다. 이미 있으면
        원본 값을 존중하고, 원본 파일은 건드리지 않습니다.
        """
        updated = self.extra_hub_updated(slug)

        def fill(match: re.Match) -> str:
            try:
                payload = json.loads(match.group(1))
            except ValueError:
                return match.group(0)
            nodes = payload.get("@graph") if isinstance(payload, dict) else None
            changed = False
            for node in nodes if isinstance(nodes, list) else [payload]:
                if (isinstance(node, dict)
                        and node.get("@type") == "WebApplication"
                        and "dateModified" not in node):
                    node["dateModified"] = updated
                    changed = True
            if not changed:
                return match.group(0)
            data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            return f'<script type="application/ld+json">{data}</script>'

        return re.sub(r'<script type="application/ld\+json">(.*?)</script>',
                      fill, text, flags=re.S)

    def unify_brand_assets(self, text: str) -> str:
        """독립 허브 HTML 의 글자 로고·OG 주소를 브랜드 심볼로 바꿉니다.

        site/extra/ 파일은 다른 작업이 함께 쓰므로 직접 고치지 않습니다.
        여기서 바꾸는 것은 빌드 결과(dist/)뿐입니다.
        P1-5: 로고 alt 브랜드명과 독립 허브 호스트 가드는 config.json 값을 따릅니다.
        """
        text = text.replace(BRAND_MARK_OLD, brand_mark_new(self.site_name))
        text = text.replace(ICON_LINK_OLD, ICON_LINK_NEW)
        # 독립 허브의 호스트 가드를 config site_origin 의 호스트로 맞춥니다(도메인 일괄 변경 대비).
        text = re.sub(r"location\.hostname==='[^']*'",
                      f"location.hostname==='{self.prod_host}'", text)
        # OG 대표 이미지 — 옛 주소(og.png)를 쓰는 허브도 새 공용 이미지를 가리키게 합니다.
        for old in (f"{{{{BASE}}}}{OG_IMAGE_LEGACY_ALIAS}", f"{{{{ORIGIN}}}}{{{{BASE}}}}{OG_IMAGE_LEGACY_ALIAS}"):
            text = text.replace(old, old.replace(OG_IMAGE_LEGACY_ALIAS, OG_IMAGE_DEFAULT))
        return text

    def unify_extra_chrome(self, text: str, slug: str, lang: str) -> str:
        """독립 허브 14종의 헤더·푸터에 공통 크롬 요소를 빌드 시 주입합니다 (088-C).

        site/extra/ 원본은 다른 작업과 공유하므로 직접 고치지 않고 빌드 결과만 바꿉니다.
        1) 헤더에 data-nx-header 표시.
        2) 언어 전환기·검색(?q= 딥링크) 이 없으면 모바일 메뉴 토글(data-nx-nav-toggle)
           바로 앞에 넣습니다. 언어 전환기는 본체와 같은 lang_switch_wrap() 단일 소스.
        3) 푸터에 nx-footer 클래스·data-nx-footer 표시를 더하고, 정책 링크 5종
           (가이드·소개·문의·개인정보·약관) 중 푸터에 없는 것만 공통 정책 내비로 보충합니다.
        이미 적용된 마크업은 다시 넣지 않습니다(멱등).
        """
        header = re.search(r'<header\b[^>]*class="[^"]*\bnx-top\b[^"]*"[^>]*>', text)
        if header and "data-nx-header" not in header.group(0):
            tag = header.group(0)[:-1] + ' data-nx-header data-component="SiteHeader">'
            text = text[:header.start()] + tag + text[header.end():]
        if EXTRA_CHROME_CSS not in text and "</head>" in text:
            text = text.replace("</head>", EXTRA_CHROME_CSS + "\n</head>", 1)
        if "data-nx-lang" not in text:
            toggle = re.search(r'<button\b[^>]*data-nx-nav-toggle[^>]*>', text)
            if not toggle:
                die(f"site/extra/{slug}/index.html: 공통 크롬 계약 위반 — "
                    "모바일 메뉴 토글(data-nx-nav-toggle)이 없어 언어 전환기를 넣을 자리가 없습니다.")
            wrap = self.lang_switch_wrap(self.extra_lang_urls(slug, lang), lang)
            # 검색 진입: 허브는 search.js 를 싣지 않으므로 홈 인라인 검색(?q= 딥링크)으로 연결합니다.
            label = esc(self.P.get("search.open", lang))
            search_link = (
                f'<a class="nx-search-btn" href="{self.lang_home_url(lang)}?q=" '
                f'aria-label="{label}" title="{label}">'
                '<svg class="nx-ic" width="14" height="14" viewBox="0 0 24 24" fill="none" '
                'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                'stroke-linejoin="round" aria-hidden="true">'
                '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>'
                f'<span class="nx-search-label">{label}</span></a>')
            text = text[:toggle.start()] + search_link + wrap + text[toggle.start():]
        footer = re.search(r'<footer\b[^>]*>', text)
        if footer:
            tag = footer.group(0)
            if "data-nx-footer" not in tag:
                if 'class="' in tag:
                    tag = re.sub(r'class="([^"]*)"',
                                 lambda m: 'class="' + m.group(1) + ' nx-footer"'
                                 if "nx-footer" not in m.group(1).split() else m.group(0),
                                 tag, count=1)
                else:
                    tag = tag[:-1] + ' class="nx-footer">'
                tag = tag[:-1] + ' data-nx-footer data-component="SiteFooter">'
                text = text[:footer.start()] + tag + text[footer.end():]
            footer = re.search(r'<footer\b[^>]*>', text)
            close = text.rfind("</footer>")
            if footer and close != -1 and 'class="nx-footer-policy"' not in text:
                foot_html = text[footer.start():close]
                missing = []
                for key, page_id in (("footer.guides", "guides"), ("footer.about", "about"),
                                     ("footer.contact", "contact"),
                                     ("footer.privacy", "privacy"), ("footer.terms", "terms")):
                    href = self.static_url(lang, page_id)
                    if f"/{self.slug(lang)}/{STATIC_PAGES[page_id]}" not in foot_html:
                        missing.append(f'<li><a href="{href}">{esc(self.P.get(key, lang))}</a></li>')
                if missing:
                    nav = ('<nav class="nx-footer-policy" aria-label="사이트 정책">'
                           f'<ul>{"".join(missing)}</ul></nav>')
                    text = text[:close] + nav + text[close:]
                    close = text.rfind("</footer>")
            if close != -1 and 'data-component="FooterOptOutToggle"' not in text:
                optout = (f'<p class="nx-footer-optout-row"><button type="button" class="nx-footer-optout" '
                          f'data-component="FooterOptOutToggle" aria-pressed="false" '
                          f'data-label-off="{esc(self.P.get("footer.analytics_off", lang))}" '
                          f'data-label-on="{esc(self.P.get("footer.analytics_on", lang))}">'
                          f'{esc(self.P.get("footer.analytics_off", lang))}</button></p>')
                text = text[:close] + optout + text[close:]
        return text

    @staticmethod
    def strip_dead_comments_css(text: str) -> str:
        """P1-1: site/extra/ 플랫폼 허브(codes·calendar·feed·my)에 남은 giscus 댓글 전용 CSS 규칙을
        빌드 결과에서만 걷어냅니다. 원본(site/extra/)은 건드리지 않습니다.
        제거 대상은 .nx-comments-* 셀렉터만 가리키는 규칙이므로 다른 화면에는 영향이 없습니다."""
        if ".nx-comments" not in text:
            return text
        # 쉼표로 묶인 셀렉터 목록에서 댓글 전용 항목만 뺍니다(예: ".a, .nx-comments-foot, .nx-comments-foot a, .b").
        text = re.sub(r",\s*\.nx-comments-foot a(?=[,\s{])", "", text)
        text = re.sub(r",\s*\.nx-comments-foot(?=[,\s{])", "", text)
        text = re.sub(r"\.nx-comments-foot a\s*,\s*", "", text)
        text = re.sub(r"\.nx-comments-foot\s*,\s*", "", text)
        # 댓글 셀렉터만으로 된 한 줄 규칙을 지웁니다.
        out = []
        for line in text.splitlines(keepends=True):
            stripped = line.strip()
            if (".nx-comments" in stripped and "{" in stripped and "}" in stripped
                    and re.fullmatch(r"(?:html\[[^\]]*\]\s*)?\.nx-comments[\w-]*(?:\s+a)?\s*\{[^{}]*\}",
                                     stripped)):
                continue
            if ".nx-comments" in stripped and "{" in stripped and "}" in stripped and stripped.endswith("}"):
                # 셀렉터가 .nx-comments* 로만 이뤄진 경우만 제거(다른 셀렉터가 섞이면 보존).
                sel = stripped.split("{", 1)[0]
                parts = [s.strip() for s in sel.split(",")]
                if parts and all(".nx-comments" in s for s in parts):
                    continue
            out.append(line)
        return "".join(out)

    def build_extra(self) -> int:
        """site/extra/ 아래 파일을 dist/ 루트로 복사하고 자리표시자를 치환합니다.

        {{NAV}} 는 이 사이트의 nav() 결과로 바뀝니다 — 독립 허브도 본체와 같은
        게임 드롭다운·현재 페이지 표시를 쓰도록 마크업을 한 곳에서 내려 줍니다.
        """
        if not EXTRA_DIR.exists():
            return 0
        count = 0
        # EXTRA_APPS 에 아직 등록되지 않은 폴더(다른 작업이 만드는 중인 허브)는 경고만 남기고 건너뜁니다.
        # 등록하면 다음 빌드부터 자동으로 dist/ 루트에 올라갑니다.
        skipped: set[str] = set()
        prerender_skipped: list[str] = []
        for path in sorted(EXTRA_DIR.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(EXTRA_DIR).as_posix()
            top = rel.split("/")[0] if "/" in rel else ""
            if top not in EXTRA_APPS:
                if top not in skipped:
                    print(f"[build] 안내: site/extra/{top}/ 는 EXTRA_APPS 에 없어 건너뜁니다 — 등록하면 함께 배포됩니다.")
                    skipped.add(top)
                continue
            text = path.read_text(encoding="utf-8")
            lang = self.default_lang
            if "{{NAV}}" in text:
                slug = rel.split("/")[0]
                lang = EXTRA_APPS[slug].get("lang", self.default_lang)
                text = text.replace("{{NAV}}", self.nav(lang, slug, None))
            # 독립 허브의 상단 로고·파비콘·OG 이미지를 본체와 같은 NEXA 심볼로 맞춥니다.
            # (site/extra/ 원본은 건드리지 않고, 빌드 결과만 바꿉니다.)
            text = self.unify_brand_assets(text)
            if rel == f"{top}/index.html":
                # 088-C: 독립 허브 14종에 공통 언어 전환기·검색 ?q= 링크·정책 링크 5종을 주입합니다.
                text = self.unify_extra_chrome(text, top, EXTRA_APPS[top].get("lang", self.default_lang))
            if rel == "feed/index.html":
                # 265-A: /feed/ 정적 일정 목록(이번 주 확인할 것·noscript)을 캘린더 EVENTS(단일 SSOT)에서
                #   빌드일(KST) 기준으로 다시 그립니다(원본 사본이 낡아도 산출물은 항상 캘린더와 드리프트 0).
                text = calendar_ssot.inject_feed(text, self.build_date)
            elif rel == "my/index.html":
                # 265-A: /my/ EVENTS 를 캘린더 EVENTS(단일 SSOT)에서 다시 그립니다.
                text = calendar_ssot.inject_my(text, self.build_date)
            # 정적 사전 렌더링(046-A): 자리표시자를 둔 허브만 요약 섹션으로 치환하고,
            # 없는 허브 index 는 건너뛴 목록으로 로그에 남깁니다(점진 적용).
            if PRERENDER_PLACEHOLDER in text:
                if text.count(PRERENDER_PLACEHOLDER) != 1:
                    die(f"site/extra/{rel}: {PRERENDER_PLACEHOLDER} 가 "
                        f"{text.count(PRERENDER_PLACEHOLDER)}개입니다 — 1개만 두세요.")
                slug = rel.split("/")[0]
                lang = EXTRA_APPS[slug].get("lang", self.default_lang)
                text = text.replace(PRERENDER_PLACEHOLDER, self.prerender_summary(slug, lang))
            elif rel == f"{top}/index.html":
                prerender_skipped.append(top)
            if rel == f"{top}/index.html":
                lang = EXTRA_APPS.get(top, {}).get("lang", lang)
                text = self.extra_social_meta(text, top)
                text = self.extra_date_modified(text, top)
                text = self.extra_seo_inject(text, top, lang)
                text = self.inject_search_api_meta(text)
            if rel.endswith(".html"):
                text = self.strip_dead_comments_css(text)
                # 091-A: 소유확인 메타·GA4 로더도 base.html 페이지와 같은 규칙으로 넣습니다.
                # (기본 분석 비활성이면 GA4 로더는 빈 문자열이라 산출물 변화 0)
                text = self.inject_verify_tags(text)
                ga4 = self.ga4_snippet()
                if ga4 and "</body>" in text and "googletagmanager.com/gtag" not in text:
                    text = text.replace("</body>", ga4 + "\n</body>", 1)
            text = brandify(text, self.site_name)
            text = (text.replace("{{ORIGIN}}", self.origin)
                        .replace("{{BASE}}", self.base_path)
                        .replace("{{SITE_NAME}}", self.site_name)
                        .replace("{{BUILD_DATE}}", self.build_date)
                        .replace("{{BUILD_ID}}", self.build_id))
            leftover = re.findall(r"\{\{[A-Za-z_]+\}\}", text)
            if leftover:
                die(f"site/extra/{rel}: 치환되지 않은 자리표시자 {', '.join(sorted(set(leftover)))}")
            if PRERENDER_PLACEHOLDER in text:
                die(f"site/extra/{rel}: 치환되지 않은 {PRERENDER_PLACEHOLDER} 가 남아 있습니다.")
            self.write(rel, text)
            if rel == "lol/index.html":
                # 225-A: 빌드 산출물(dist/lol/index.html)만 580KB → ~69KB 로 경량화 —
                #   인라인 <style> 2블록 · #lol-data JSON · 메인 <script> 를 /assets/ 정적 파일로 분리.
                #   원본 site/extra/lol/index.html 은 SSOT 로 그대로 두어 #lol-data 를 읽는 소비처를 깨지 않는다.
                self.externalize_lol_hub()
            count += 1
        if prerender_skipped:
            print(f"[build] 안내: 사전 렌더링 자리표시자 없음(건너뜀): {', '.join(prerender_skipped)}")
        return count

    def externalize_lol_hub(self) -> None:
        """225-A: dist/lol/index.html 의 인라인 자산을 /assets/ 외부 파일로 분리합니다.

        · <style> 블록(2개) → /assets/css/lol-hub.css?v=<BUILD_ID> (<link> 1개, 순서 유지)
        · <script id="lol-data" type="application/json"> → /assets/js/lol-data.js (window.__LOL_DATA__=…)
        · #lol-data 바로 뒤 메인 <script> → /assets/js/lol-hub.js (동기 클래식 스크립트, 실행 순서 유지)
        원본 HTML 은 손대지 않고 빌드 산출물에서만 분리하므로, source 의 #lol-data 를 정규식으로 읽는
        감사·테스트 소비처(four_games_integrity_audit · compute_meta_deltas · 123a/149a/154a 등)는 그대로 동작합니다.
        """
        path = DIST / "lol" / "index.html"
        if not path.is_file():
            return
        html = path.read_text(encoding="utf-8")
        base, v = self.base_path, self.build_id

        # 1) <style> 블록 → 외부 CSS. 사이트 공통 스타일시트(nexa-chrome.css 등)가 중간에 끼어 있어
        #    캐스케이드 순서를 지키려고 첫 블록(lol-hub.css)과 나머지(lol-hub-2.css)를 원래 위치에 각각 링크한다.
        styles: list[str] = []

        def _take_style(m: re.Match) -> str:
            styles.append(m.group(1))
            if len(styles) == 1:
                return f'<link rel="stylesheet" href="{base}/assets/css/lol-hub.css?v={v}">'
            if len(styles) == 2:
                return f'<link rel="stylesheet" href="{base}/assets/css/lol-hub-2.css?v={v}">'
            return ""

        html, n_styles = re.subn(r"<style>(.*?)</style>", _take_style, html, flags=re.S)
        if not n_styles:
            die("site/extra/lol/index.html: 인라인 <style> 블록이 없습니다 — 분리 대상 확인 필요")
        self.write("assets/css/lol-hub.css", styles[0].strip() + "\n")
        if n_styles > 1:
            self.write("assets/css/lol-hub-2.css", "\n".join(x.strip() for x in styles[1:]) + "\n")

        # 2) #lol-data JSON → 외부 JS (window.__LOL_DATA__)
        m = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', html, re.S)
        if not m:
            die("site/extra/lol/index.html: #lol-data 블록이 없습니다 — 분리 대상 확인 필요")
        json_text = m.group(1).strip()
        if not (json_text.startswith("{") and json_text.endswith("}")):
            die("site/extra/lol/index.html: #lol-data 가 JSON 객체가 아닙니다")
        self.write("assets/js/lol-data.js", "window.__LOL_DATA__=" + json_text + ";\n")
        data_tag = f'<script src="{base}/assets/js/lol-data.js?v={v}"></script>'
        html = html[:m.start()] + data_tag + html[m.end():]

        # 3) #lol-data 바로 뒤 메인 스크립트 → 외부 JS (동기 실행 순서 유지)
        idx = html.find(data_tag)
        tail = html[idx + len(data_tag):]
        m2 = re.match(r"\s*<script>(.*?)</script>", tail, re.S)
        if not m2:
            die("site/extra/lol/index.html: #lol-data 뒤 메인 <script> 를 찾지 못했습니다")
        body = m2.group(1)
        data_expr = "JSON.parse(document.getElementById('lol-data').textContent)"
        if data_expr not in body:
            die("site/extra/lol/index.html: 메인 스크립트에서 #lol-data 파싱 구문을 찾지 못했습니다")
        body = body.replace(data_expr, "(window.__LOL_DATA__||" + data_expr + ")")
        self.write("assets/js/lol-hub.js", body.strip() + "\n")
        hub_tag = f'<script src="{base}/assets/js/lol-hub.js?v={v}"></script>'
        html = html[:idx + len(data_tag)] + tail[:m2.start()] + hub_tag + tail[m2.end():]

        path.write_text(html, encoding="utf-8")
        print(f"[build] 안내: /lol/ 인라인 분리 — CSS {len(styles)}블록 · #lol-data {len(json_text):,}자 · 메인 JS {len(body):,}자 "
              f"→ dist/assets/ (HTML {len(html.encode('utf-8')):,}B)")

    def build_search_index(self) -> None:
        path = self.search_index_url()
        if self.base_path and path.startswith(self.base_path):
            path = path[len(self.base_path):]
        payload = json.dumps(self.search_index(), ensure_ascii=False, separators=(",", ":"))
        self.write(path.lstrip("/"), payload)
        # 104-A: 해시 없는 고정 주소(search.json)도 함께 씁니다. config.search_index_path 이자
        # search.js 의 하위 경로(null) 후보 — meta 가 없는 페이지나 /ko/ 같은 하위 경로에서도
        # 같은 검색 색인을 찾을 수 있게 합니다(해시 파일은 캐시 무효화용으로 유지).
        alias = str(self.config.get("search_index_path") or "/assets/data/search.json")
        if self.base_path and alias.startswith(self.base_path):
            alias = alias[len(self.base_path):]
        alias_rel = alias.lstrip("/")
        if alias_rel != path.lstrip("/"):
            self.write(alias_rel, payload)

    def build_generated_data(self) -> int:
        """140-A: 생성 데이터(data/generated/home-alerts-banner.json)를 dist/data/generated/ 로 노출한다.

        - 정상: 원본 바이트 그대로 복사(135-A 스냅샷과 바이트 일치 유지).
        - 누락·손상(JSON 아님·kind 불일치·banners 배열 없음): 경고를 남기고 빈 배너 안전 폴백을 쓴다.
          (빌드는 실패시키지 않고, 140-B 가 fetch 해도 404·파싱 오류가 나지 않게 한다.)
        """
        rel = HOME_ALERTS_BANNER_REL
        src = ROOT / rel
        out_path = DIST / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        reason: str | None
        if not src.is_file():
            reason = f"원본 파일 없음: {rel}"
        else:
            try:
                raw = src.read_text(encoding="utf-8")
                payload = json.loads(raw)
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                reason = f"JSON 읽기/파싱 오류: {type(exc).__name__}: {exc}"
            else:
                reason = validate_home_alerts_banner(payload)
                if reason is None:
                    out_path.write_text(raw, encoding="utf-8")
                    return 1
        self.warnings.append(
            f"{rel} — {reason} → 빈 배너 안전 폴백을 dist/{rel} 에 씁니다 (140-A 빌드 가드)")
        fallback = empty_home_alerts_banner(reason, self.build_date)
        out_path.write_text(json.dumps(fallback, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 1

    def copy_static(self) -> int:
        src = SITE / "static"
        dst = DIST / "assets"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        # P1-5: 정적 JS/CSS 안의 표시용 브랜드 단어도 config site_name 을 따릅니다(기본 NEXA 면 무변경).
        if self.site_name != "NEXA":
            for asset in dst.rglob("*"):
                if asset.is_file() and asset.suffix.lower() in (".js", ".css"):
                    try:
                        original = asset.read_text(encoding="utf-8")
                    except UnicodeDecodeError:
                        continue
                    changed = brandify(original, self.site_name)
                    if changed != original:
                        asset.write_text(changed, encoding="utf-8")
        # 073-F: 공유 카드·PWA 아이콘은 base64 번들(scripts/share_assets_data.py)에서 풉니다.
        try:
            import share_assets_data as _share
            for _rel, _b64 in _share.ASSETS.items():
                _out = dst / _rel
                _out.parent.mkdir(parents=True, exist_ok=True)
                _out.write_bytes(base64.b64decode(_b64))
        except Exception:
            pass
        self.write_og_alias(dst)
        # 게임 자료 SSOT(data/game-data/)를 assets/ 아래 번들로 만듭니다(B-2).
        # copy_static 이 assets/ 를 통째로 지우므로 반드시 그 뒤에 씁니다.
        game_data.write_bundles(DIST)
        return sum(1 for p in dst.rglob("*") if p.is_file())

    def write_og_alias(self, dst: Path) -> None:
        """옛 OG 주소(/assets/img/og.png)로 이미 공유된 링크가 404 가 되지 않게 별칭을 둡니다."""
        canonical = dst / OG_IMAGE_DEFAULT.lstrip("/").removeprefix("assets/")
        alias = dst / OG_IMAGE_LEGACY_ALIAS.lstrip("/").removeprefix("assets/")
        if canonical.exists() and not alias.exists():
            shutil.copyfile(canonical, alias)


# --------------------------------------------------------------------------- #
# 계산기 수식 (site/static/js/calculator.js 와 동일)
# --------------------------------------------------------------------------- #
def compute_stats(*, base: float, pellets: int = 1, rpm: float, crit_rate: float,
                  crit_mult: float, defense: float, k: float, resistance: float,
                  hp: float) -> dict:
    dmg = float(base) * int(pellets or 1)
    crit_factor = 1 + float(crit_rate) * (float(crit_mult) - 1)
    mitigation = float(defense) / (float(defense) + float(k)) if (float(defense) + float(k)) else 0.0
    non_crit_dps = dmg * (float(rpm) / 60)
    expected_dps = non_crit_dps * crit_factor
    mult = (1 - mitigation) * (1 - float(resistance))
    eff_per_shot = dmg * crit_factor * mult
    eff_dps = expected_dps * mult
    ttk = hp / eff_dps if eff_dps > 0 else None
    shots = math.ceil(hp / eff_per_shot) if eff_per_shot > 0 else None
    return {"mitigation": mitigation, "non_crit_dps": non_crit_dps, "expected_dps": expected_dps,
            "eff_dps": eff_dps, "ttk": ttk, "shots": shots}


# 088-C: 홈(허브) 56px 슬림 헤더의 모바일 드로어.
# 공용 CSS(nexa-chrome.css·nexa-home-dark.css)는 건드리지 않고 홈 페이지에만 <style>로 붙입니다.
HOME_DRAWER_CSS = """<style>
.nh-top .nx-games { display: none; }
.nh-top .nx-nav-toggle { order: 5; }
.nh-top .nx-games.is-open { overscroll-behavior: contain; }
@media (max-width: 1100px) {
  .nh-top .nx-games.is-open {
    display: flex;
    top: var(--nx-header-h);
    background: var(--bg, #0B0D12);
  }
}
@media (max-width: 760px) {
  .nh-top .nh-nav { display: none; }
}
</style>"""

# 088-C: 독립 허브에 주입하는 공통 크롬 보조 스타일 — 공용 CSS 는 건드리지 않고 빌드 결과에만 붙입니다.
# · 푸터 정책 링크 내비(.nx-footer-policy): 44px 터치 타깃
# · 좁은 화면(≤1250px)에서 헤더 데이터 칩을 숨기고, 검색 44px 아이콘·언어 짧은 코드·
#   브랜드 폭 자동으로 주입한 요소들이 한 줄에 들어가게 합니다
#   (nexa-chrome.css 의 .nx-chip--data 숨김 규칙이 뒤에 선언된 .nx-chip display:inline-flex 에 밀려 있던 것).
EXTRA_CHROME_CSS = (
    "<style>.nx-footer-policy{margin-top:12px}"
    ".nx-footer-policy ul{list-style:none;display:flex;flex-wrap:wrap;gap:4px 18px;margin:0;padding:0}"
    ".nx-footer-policy a{display:inline-flex;align-items:center;min-height:44px;font-size:12.5px;"
    "font-weight:650;color:var(--text-2,var(--muted));text-decoration:none}"
    ".nx-footer-policy a:hover{color:var(--gold-2,var(--accent))}"
    ".nx-top .nx-search-label{display:none}"
    ".nx-top .nx-search-btn{display:inline-flex;align-items:center;justify-content:center;"
    "width:44px;height:44px;min-height:44px;padding:0;border-radius:8px;"
    "border:1px solid var(--line,var(--border));background:var(--panel,var(--surface));"
    "color:var(--text-2,var(--muted));text-decoration:none}"
    ".nx-top .nx-search-btn:hover{color:var(--gold-2,var(--accent));border-color:var(--line-2,var(--border-strong))}"
    ".nx-top .nx-lang-full{display:none}"
    ".nx-top .nx-lang-short{display:inline}"
    ".nx-top .nx-lang-btn{padding:0 8px;gap:4px}"
    ".nx-top .nx-brand{width:auto}"
    ".nx-top .nx-brand-title{max-width:170px}"
    "@media (max-width:1250px){.nx-top .nx-chip--data{display:none}}"
    "@media (max-width:1200px){.nx-top .nx-utils{gap:6px}.nx-top .nx-top-inner{gap:10px}}"
    "</style>")

# --------------------------------------------------------------------------- #
# 086-C: ANANTA 허브 + 미출시 허브 — 이 페이지에서만 쓰는 스코프 스타일
#   공용 CSS(nexa-chrome.css·style.css)를 건드리지 않도록 body[data-game][data-page] 로
#   한정하고, build.py가 <style> 로 페이지 head 에 붙입니다.
# --------------------------------------------------------------------------- #

ANANTA_HUB_CSS = r"""
body[data-game="ananta"][data-page="home"]{--an-accent:#1d4ed8;--an-accent-soft:rgba(29,78,216,.07);--an-accent-line:rgba(29,78,216,.26);--an-ok:#047857;--an-ok-bg:rgba(4,120,87,.08);--an-ok-line:rgba(4,120,87,.22);--an-wait:#92400e;--an-wait-bg:rgba(180,83,9,.08);--an-wait-line:rgba(180,83,9,.22);--accent:var(--an-accent);--accent-soft:var(--an-accent-soft);--accent-line:var(--an-accent-line);--gold:var(--an-accent);--gold-2:var(--an-accent);--gold-soft:var(--an-accent-soft);--gold-line:var(--an-accent-line);--nx-tabbar-h:0px}
html:not([data-theme="light"]) body[data-game="ananta"][data-page="home"]{--an-accent:#93c5fd;--an-accent-soft:rgba(147,197,253,.12);--an-accent-line:rgba(147,197,253,.34);--an-ok:#6ee7b7;--an-ok-bg:rgba(110,231,183,.10);--an-ok-line:rgba(110,231,183,.28);--an-wait:#fbbf24;--an-wait-bg:rgba(251,191,36,.10);--an-wait-line:rgba(251,191,36,.26)}
body[data-game="ananta"][data-page="home"] .nx-strip{background:none;padding:0}
body[data-game="ananta"][data-page="home"] .an-hero{padding:20px 0 22px}
body[data-game="ananta"][data-page="home"] .an-crumb{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 10px;font-size:12px;line-height:1.4;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-crumb a{display:inline-flex;align-items:center;min-height:0;font-size:inherit;color:inherit;text-decoration:none}
body[data-game="ananta"][data-page="home"] .an-crumb a:hover{color:var(--text)}
body[data-game="ananta"][data-page="home"] .an-crumb span[aria-current]{color:var(--text-2,var(--muted));font-weight:600}
body[data-game="ananta"][data-page="home"] .an-title{margin:0;font-size:clamp(32px,4.2vw,44px);line-height:1.05;font-weight:850;letter-spacing:-.04em;color:var(--text)}
body[data-game="ananta"][data-page="home"] .an-subtitle{margin:10px 0 0;font-size:clamp(15px,1.4vw,17px);font-weight:700;letter-spacing:-.01em;line-height:1.45;color:var(--text-2,var(--muted));word-break:keep-all}
body[data-game="ananta"][data-page="home"] .an-lede{display:block;-webkit-line-clamp:unset;overflow:visible;margin:12px 0 0;max-width:74ch;font-size:14px;line-height:1.68;color:var(--text-2,var(--muted));word-break:keep-all;overflow-wrap:break-word}
body[data-game="ananta"][data-page="home"] .an-specs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:18px 0 0;padding:0}
body[data-game="ananta"][data-page="home"] .an-spec{min-width:0;padding:12px 14px 13px;border:1px solid var(--line,var(--border));border-radius:12px;background:var(--panel,var(--surface));box-shadow:0 1px 2px rgba(15,23,42,.03)}
body[data-game="ananta"][data-page="home"] .an-spec dt{font-size:11.5px;font-weight:700;letter-spacing:.04em;line-height:1.4;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-spec dd{margin:5px 0 0;min-width:0}
body[data-game="ananta"][data-page="home"] .an-spec dd b{display:block;font-size:clamp(16px,1.5vw,19px);font-weight:800;line-height:1.25;letter-spacing:-.02em;color:var(--text);font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
body[data-game="ananta"][data-page="home"] .an-spec dd span{display:block;margin-top:3px;font-size:12px;line-height:1.4;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-footnote{display:flex;align-items:center;gap:7px;margin:12px 0 0;font-size:12px;line-height:1.5;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-footnote::before{content:"";flex:none;width:6px;height:6px;border-radius:50%;background:var(--an-accent);opacity:.8}
body[data-game="ananta"][data-page="home"] .an-date{white-space:nowrap}
body[data-game="ananta"][data-page="home"] .an-layout{gap:20px;padding:18px 0 40px;align-items:start}
body[data-game="ananta"][data-page="home"] .an-main{gap:14px;min-width:0}
body[data-game="ananta"][data-page="home"] .an-rail{gap:12px}
body[data-game="ananta"][data-page="home"] .nx-seg{display:flex;gap:2px;padding:4px;border:1px solid var(--line,var(--border));border-radius:12px;background:color-mix(in srgb,var(--panel,var(--surface)) 55%,transparent);overflow-x:auto;scrollbar-width:none}
body[data-game="ananta"][data-page="home"] .nx-seg::-webkit-scrollbar{display:none}
body[data-game="ananta"][data-page="home"] .nx-seg button{flex:1 0 auto;justify-content:center;min-height:40px;padding:8px 14px;border-radius:9px;border:1px solid transparent;background:transparent;color:var(--text-2,var(--muted));font-family:inherit;font-size:13.5px;font-weight:700;line-height:1.3;white-space:nowrap;cursor:pointer}
body[data-game="ananta"][data-page="home"] .nx-seg button:hover{color:var(--text);background:color-mix(in srgb,var(--text) 6%,transparent)}
body[data-game="ananta"][data-page="home"] .nx-seg button[aria-selected="true"]{color:var(--an-accent);background:var(--panel,var(--surface));border-color:var(--line-2,var(--border-strong));box-shadow:0 1px 2px rgba(15,23,42,.06);font-weight:800}
body[data-game="ananta"][data-page="home"] .an-tools{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
body[data-game="ananta"][data-page="home"] .an-tool{display:flex;flex-direction:column;gap:2px;min-width:0;padding:10px 12px;border:1px solid var(--line,var(--border));border-radius:11px;background:var(--panel,var(--surface));text-decoration:none}
body[data-game="ananta"][data-page="home"] .an-tool b{font-size:13px;font-weight:800;line-height:1.35;color:var(--text)}
body[data-game="ananta"][data-page="home"] .an-tool span{font-size:11.5px;line-height:1.4;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-tool:hover{border-color:var(--an-accent-line)}
body[data-game="ananta"][data-page="home"] .an-tool:hover b{color:var(--an-accent)}
body[data-game="ananta"][data-page="home"] .an-block{display:flex;flex-direction:column;gap:10px}
body[data-game="ananta"][data-page="home"] .an-block-title{margin:2px 0 0;font-size:15px;font-weight:800;letter-spacing:-.015em;line-height:1.4;color:var(--text)}
body[data-game="ananta"][data-page="home"] .an-cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
body[data-game="ananta"][data-page="home"] .an-card{min-width:0;padding:14px 16px 15px;border:1px solid var(--line,var(--border));border-radius:12px;background:var(--panel,var(--surface));box-shadow:0 1px 2px rgba(15,23,42,.03)}
body[data-game="ananta"][data-page="home"] .an-card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:8px}
body[data-game="ananta"][data-page="home"] .an-card h3{margin:0;font-size:14.5px;font-weight:800;letter-spacing:-.01em;line-height:1.35;color:var(--text)}
body[data-game="ananta"][data-page="home"] .an-card p{margin:6px 0 0;font-size:13.5px;line-height:1.68;color:var(--text-2,var(--muted));word-break:keep-all;overflow-wrap:break-word}
body[data-game="ananta"][data-page="home"] .an-badge{flex:none;display:inline-flex;align-items:center;margin-top:1px;padding:2px 8px;border-radius:999px;border:1px solid var(--line-2,var(--border-strong));background:transparent;font-size:11.5px;font-weight:700;line-height:1.6;white-space:nowrap;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-badge--ok{color:var(--an-ok);border-color:var(--an-ok-line);background:var(--an-ok-bg)}
body[data-game="ananta"][data-page="home"] .an-badge--wait{color:var(--an-wait);border-color:var(--an-wait-line);background:var(--an-wait-bg)}
body[data-game="ananta"][data-page="home"] .an-badge--mute{color:var(--text-3,var(--muted-2));border-color:var(--line-2,var(--border-strong))}
body[data-game="ananta"][data-page="home"] .an-facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:0;padding:0}
body[data-game="ananta"][data-page="home"] .an-fact{min-width:0;padding:12px 14px 13px;border:1px solid var(--line,var(--border));border-radius:12px;background:var(--panel,var(--surface));box-shadow:0 1px 2px rgba(15,23,42,.03)}
body[data-game="ananta"][data-page="home"] .an-fact dt{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px;font-weight:700;line-height:1.4;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-fact dd{margin:5px 0 0;font-size:13.5px;font-weight:600;line-height:1.5;color:var(--text);word-break:keep-all;overflow-wrap:break-word}
body[data-game="ananta"][data-page="home"] .an-side-card{padding:14px 15px;border:1px solid var(--line,var(--border));border-radius:14px;background:var(--panel,var(--surface))}
body[data-game="ananta"][data-page="home"] .an-side-title{margin:0 0 4px;font-size:12px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-linklist{list-style:none;margin:0;padding:0;display:grid}
body[data-game="ananta"][data-page="home"] .an-linklist li+li{border-top:1px solid var(--line,var(--border))}
body[data-game="ananta"][data-page="home"] .an-linklist a{display:flex;align-items:center;gap:8px;min-height:40px;padding:8px 2px;font-size:13px;font-weight:600;line-height:1.45;color:var(--text);text-decoration:none}
body[data-game="ananta"][data-page="home"] .an-linklist a>span:first-child{flex:1;min-width:0;overflow-wrap:anywhere}
body[data-game="ananta"][data-page="home"] .an-linklist a:hover{color:var(--an-accent)}
body[data-game="ananta"][data-page="home"] .an-link-meta{flex:none;font-size:11.5px;font-weight:600;color:var(--text-3,var(--muted-2));font-variant-numeric:tabular-nums}
body[data-game="ananta"][data-page="home"] .an-link-go{flex:none;font-size:12px;color:var(--text-3,var(--muted-2))}
body[data-game="ananta"][data-page="home"] .an-side-note{padding:12px 14px;border:1px solid var(--line,var(--border));border-radius:12px;background:color-mix(in srgb,var(--text) 3%,transparent);font-size:11.5px;line-height:1.62;color:var(--text-3,var(--muted-2));word-break:keep-all;overflow-wrap:break-word}
body[data-game="ananta"][data-page="home"] .an-side-note p{margin:0}
body[data-game="ananta"][data-page="home"] .an-side-note p+p{margin-top:8px}
body[data-game="ananta"][data-page="home"] .nx-card{border-radius:14px}
body[data-game="ananta"][data-page="home"] .nx-ch h2{font-size:15px;letter-spacing:-.015em}
body[data-game="ananta"][data-page="home"] .nx-ch .nx-sp{font-size:12px;line-height:1.5}
body[data-game="ananta"][data-page="home"] .nx-cb{padding:15px 16px}
body[data-game="ananta"][data-page="home"] .nx-tile{padding:13px 14px;border-radius:10px}
body[data-game="ananta"][data-page="home"] .nx-tile h3{font-size:14px}
body[data-game="ananta"][data-page="home"] .nx-tile p{display:block;-webkit-line-clamp:unset;overflow:visible;font-size:13px;line-height:1.62}
@media (max-width:760px){
body[data-game="ananta"][data-page="home"] .an-specs{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:14px}
body[data-game="ananta"][data-page="home"] .an-spec{padding:11px 12px 12px}
body[data-game="ananta"][data-page="home"] .an-spec dd b{font-size:15.5px}
}
@media (max-width:640px){
body[data-game="ananta"][data-page="home"] .an-hero{padding:14px 0 16px}
body[data-game="ananta"][data-page="home"] .an-title{font-size:30px}
body[data-game="ananta"][data-page="home"] .an-subtitle{margin-top:7px;font-size:14px}
body[data-game="ananta"][data-page="home"] .an-lede{margin-top:9px;font-size:13.5px;line-height:1.62}
body[data-game="ananta"][data-page="home"] .an-spec dd b{font-size:15px}
body[data-game="ananta"][data-page="home"] .an-layout{gap:14px;padding:14px 0 36px}
body[data-game="ananta"][data-page="home"] .nx-seg{border-radius:11px}
body[data-game="ananta"][data-page="home"] .nx-seg button{padding:8px 10px;font-size:13px}
body[data-game="ananta"][data-page="home"] .an-cards,body[data-game="ananta"][data-page="home"] .an-facts,body[data-game="ananta"][data-page="home"] .nx-grid--2,body[data-game="ananta"][data-page="home"] .nx-grid--3{grid-template-columns:1fr}
body[data-game="ananta"][data-page="home"] .an-card{padding:13px 14px 14px}
body[data-game="ananta"][data-page="home"] .an-card h3{font-size:14px}
body[data-game="ananta"][data-page="home"] .an-card p{font-size:13px;line-height:1.62}
body[data-game="ananta"][data-page="home"] .nx-cb{padding:13px 14px}
}
@media (max-width:400px){
body[data-game="ananta"][data-page="home"] .nx-seg{gap:0}
body[data-game="ananta"][data-page="home"] .nx-seg button{padding:8px 6px;font-size:12.5px}
}
@media (max-width:360px){
body[data-game="ananta"][data-page="home"] .an-spec dd b{font-size:14px}
body[data-game="ananta"][data-page="home"] .nx-seg button{padding:8px 5px;font-size:12px}
}
"""

# 미출시 허브(086-C) — 게임별 포인트 색은 registry 색을 라이트/다크 대비에 맞게 조정
UPCOMING_ACCENTS = {
    "dednet": {"light": ("#0e7490", "rgba(14,116,144,.07)", "rgba(14,116,144,.26)"),
               "dark": ("#67e8f9", "rgba(103,232,249,.12)", "rgba(103,232,249,.34)")},
    "palworld-mobile": {"light": ("#047857", "rgba(4,120,87,.07)", "rgba(4,120,87,.26)"),
                        "dark": ("#6ee7b7", "rgba(110,231,183,.12)", "rgba(110,231,183,.34)")},
}

UPCOMING_HUB_CSS = r"""
body[data-game="__SLUG__"][data-page="home"]{--up-accent:__L__;--up-accent-soft:__LS__;--up-accent-line:__LL__;--up-ok:#047857;--up-wait:#92400e;--accent:var(--up-accent);--accent-soft:var(--up-accent-soft);--accent-line:var(--up-accent-line);--gold:var(--up-accent);--gold-2:var(--up-accent);--gold-soft:var(--up-accent-soft);--gold-line:var(--up-accent-line);--nx-tabbar-h:0px}
html:not([data-theme="light"]) body[data-game="__SLUG__"][data-page="home"]{--up-accent:__D__;--up-accent-soft:__DS__;--up-accent-line:__DL__;--up-ok:#6ee7b7;--up-wait:#fbbf24}
body[data-game="__SLUG__"][data-page="home"] .hero--upcoming{padding:22px 0 20px}
body[data-game="__SLUG__"][data-page="home"] .hero--upcoming::after{display:none}
body[data-game="__SLUG__"][data-page="home"] .up-eyebrow{display:block;margin:0 0 8px;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--up-accent)}
body[data-game="__SLUG__"][data-page="home"] .up-eyebrow::before{display:none}
body[data-game="__SLUG__"][data-page="home"] .up-title{margin:0;font-size:clamp(24px,3.4vw,38px);line-height:1.1;font-weight:850;letter-spacing:-.04em;color:var(--text)}
body[data-game="__SLUG__"][data-page="home"] .up-subtitle{display:block;margin-top:8px;font-size:clamp(15px,1.5vw,18px);font-weight:650;line-height:1.45;letter-spacing:-.01em;color:var(--text-2,var(--muted));word-break:keep-all;text-wrap:balance}
body[data-game="__SLUG__"][data-page="home"] .up-lede{margin:10px 0 0;max-width:74ch;font-size:14px;line-height:1.68;color:var(--text-2,var(--muted));word-break:keep-all;overflow-wrap:break-word}
body[data-game="__SLUG__"][data-page="home"] .up-specs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:16px 0 0;padding:0}
body[data-game="__SLUG__"][data-page="home"] .up-spec{min-width:0;padding:12px 14px 13px;border:1px solid var(--line,var(--border));border-radius:12px;background:var(--panel,var(--surface));box-shadow:0 1px 2px rgba(15,23,42,.03)}
body[data-game="__SLUG__"][data-page="home"] .up-spec dt{font-size:11.5px;font-weight:700;letter-spacing:.04em;line-height:1.4;color:var(--text-3,var(--muted-2))}
body[data-game="__SLUG__"][data-page="home"] .up-spec dd{margin:5px 0 0;min-width:0}
body[data-game="__SLUG__"][data-page="home"] .up-spec dd b{display:block;font-size:clamp(15px,1.4vw,18px);font-weight:800;line-height:1.28;letter-spacing:-.02em;color:var(--text);overflow-wrap:anywhere}
body[data-game="__SLUG__"][data-page="home"] .up-spec dd span{display:block;margin-top:3px;font-size:12px;line-height:1.4;color:var(--text-3,var(--muted-2))}
body[data-game="__SLUG__"][data-page="home"] .up-footnote{display:flex;align-items:center;gap:7px;margin:12px 0 0;font-size:12px;line-height:1.5;color:var(--text-3,var(--muted-2))}
body[data-game="__SLUG__"][data-page="home"] .up-footnote::before{content:"";flex:none;width:6px;height:6px;border-radius:50%;background:var(--up-accent);opacity:.8}
body[data-game="__SLUG__"][data-page="home"] .up-date{white-space:nowrap}
body[data-game="__SLUG__"][data-page="home"] .up-notice{margin:14px 0 0;padding:11px 13px;border:1px solid var(--line,var(--border));border-radius:11px;background:color-mix(in srgb,var(--text) 3%,transparent);font-size:12.5px;line-height:1.6;color:var(--text-2,var(--muted));word-break:keep-all;overflow-wrap:break-word}
body[data-game="__SLUG__"][data-page="home"] .up-notice strong{color:var(--text);font-weight:800}
body[data-game="__SLUG__"][data-page="home"] .up-cta{margin-top:14px;gap:8px}
body[data-game="__SLUG__"][data-page="home"] .up-cta .btn{min-height:44px;padding:9px 16px;font-size:13.5px;border-radius:10px}
body[data-game="__SLUG__"][data-page="home"] .up-cta .btn--primary{background:var(--up-accent);border-color:transparent;color:#fff;box-shadow:none}
html:not([data-theme="light"]) body[data-game="__SLUG__"][data-page="home"] .up-cta .btn--primary{color:#0b1220}
body[data-game="__SLUG__"][data-page="home"] .section{padding:28px 0}
body[data-game="__SLUG__"][data-page="home"] .section-head{margin-bottom:14px;gap:4px}
body[data-game="__SLUG__"][data-page="home"] .section-head h2{font-size:19px;letter-spacing:-.02em}
body[data-game="__SLUG__"][data-page="home"] .section-head p{font-size:13px}
body[data-game="__SLUG__"][data-page="home"] .badge{display:inline-flex;align-items:center;gap:6px;padding:0;border:0;border-radius:0;background:none!important;font-size:12px;font-weight:700;letter-spacing:0;color:var(--text-2,var(--muted))}
body[data-game="__SLUG__"][data-page="home"] .badge::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor;opacity:.85;flex:none}
body[data-game="__SLUG__"][data-page="home"] .badge.official{color:var(--up-ok)}
body[data-game="__SLUG__"][data-page="home"] .badge.reported{color:var(--up-accent)}
body[data-game="__SLUG__"][data-page="home"] .know-list{gap:8px}
body[data-game="__SLUG__"][data-page="home"] .know-item{padding:12px 14px;border-radius:11px;background:var(--panel,var(--surface));border:1px solid var(--line,var(--border));gap:10px}
body[data-game="__SLUG__"][data-page="home"] .know-item>.badge{min-width:0;margin-top:2px}
body[data-game="__SLUG__"][data-page="home"] .know-label{margin:0;font-size:13.5px;line-height:1.55;word-break:keep-all;overflow-wrap:break-word}
body[data-game="__SLUG__"][data-page="home"] .official-links li{flex-wrap:wrap}
@media (max-width:760px){
body[data-game="__SLUG__"][data-page="home"] .up-specs{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:14px}
body[data-game="__SLUG__"][data-page="home"] .up-spec{padding:11px 12px 12px}
body[data-game="__SLUG__"][data-page="home"] .up-spec dd b{font-size:15px}
}
@media (max-width:640px){
body[data-game="__SLUG__"][data-page="home"] .hero--upcoming{padding:14px 0 14px}
body[data-game="__SLUG__"][data-page="home"] .up-title{font-size:24px}
body[data-game="__SLUG__"][data-page="home"] .up-subtitle{margin-top:6px;font-size:14px}
body[data-game="__SLUG__"][data-page="home"] .up-lede{margin-top:8px;font-size:13.5px;line-height:1.62}
body[data-game="__SLUG__"][data-page="home"] .section{padding:20px 0}
body[data-game="__SLUG__"][data-page="home"] .timeline-item{grid-template-columns:86px minmax(0,1fr);gap:4px 10px}
body[data-game="__SLUG__"][data-page="home"] .timeline-item .src-link{grid-column:2}
body[data-game="__SLUG__"][data-page="home"] .tool-grid{grid-template-columns:1fr}
body[data-game="__SLUG__"][data-page="home"] .up-facts{min-width:0}
body[data-game="__SLUG__"][data-page="home"] .up-facts thead{display:none}
body[data-game="__SLUG__"][data-page="home"] .up-facts,body[data-game="__SLUG__"][data-page="home"] .up-facts tbody,body[data-game="__SLUG__"][data-page="home"] .up-facts tr,body[data-game="__SLUG__"][data-page="home"] .up-facts td{display:block;width:100%}
body[data-game="__SLUG__"][data-page="home"] .table-wrap:has(.up-facts){overflow-x:visible;border:0;border-radius:0;display:grid;gap:8px}
body[data-game="__SLUG__"][data-page="home"] .up-facts tr{border:1px solid var(--line,var(--border));border-radius:11px;background:var(--panel,var(--surface));padding:10px 12px}
body[data-game="__SLUG__"][data-page="home"] .up-facts td{border:0;padding:2px 0;font-size:13px;line-height:1.55;word-break:keep-all;overflow-wrap:anywhere}
body[data-game="__SLUG__"][data-page="home"] .up-facts td:first-child{font-weight:700;color:var(--text)}
body[data-game="__SLUG__"][data-page="home"] .up-facts td::before{content:attr(data-label) " · ";font-size:11.5px;font-weight:700;color:var(--text-3,var(--muted-2))}
body[data-game="__SLUG__"][data-page="home"] .up-facts td:first-child::before{display:block}
}
"""


# --------------------------------------------------------------------------- #
# 진입점
# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="NEXA 멀티게임 정적 사이트 빌드")
    parser.add_argument("--clean", action="store_true", help="dist/를 지우고 새로 만듭니다")
    parser.add_argument("--origin", default=None, help="사이트 주소 (config.json의 site_origin 덮어쓰기)")
    parser.add_argument("--base-path", default=None,
                        help="서브패스 배포용 경로 (예: /Partner). 환경변수 SITE_BASE_PATH 보다 우선합니다")
    args = parser.parse_args()

    config = load_json(ROOT / "config.json")
    origin = args.origin or os.environ.get("SITE_ORIGIN") or config.get("site_origin") or ""
    if not origin:
        die("config.json의 site_origin을 채워 주세요.")
    if origin.endswith("/"):
        origin = origin.rstrip("/")

    site = Site(origin, args.base_path)
    site.validate()

    if args.clean and DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True, exist_ok=True)

    pages = site.build_pages()
    static_pages = site.build_static_pages()
    site.build_root()
    shortcuts = site.build_game_shortcuts()
    site.build_sitemap()
    site.build_robots()
    site.build_feed()
    site.build_manifest()
    site.build_404()
    site.build_headers()
    site.build_redirects()
    site.build_ads_txt()
    site.build_nojekyll()
    verification_file = site.build_google_verification_file()
    assets = site.copy_static()
    extra = site.build_extra()
    tool_pages = site.build_tool_pages()
    site.build_search_index()
    # 154-A: PR #274 데이터 산출물 6종을 검증 후 dist/data/... 로 복사(없으면 안내만).
    copy_pr274_meta_data()
    # 213-C: TFT 아이템 계약(data/tft/items.json)을 dist/tft/items.json 으로 복사(404 해소·별칭 검색 연결).
    copy_tft_items_json(ROOT, DIST)
    # 214-A: LoL 증바람 SSOT JSON(data/lol/*.json) → dist/lol/ 정적 복사.
    copy_lol_data_json(ROOT, DIST)
    # 217-A: ARC Raiders 스킬 트리 SSOT(data/games/arc-raiders/skill-tree.json) → dist/arc-raiders/ 정적 복사.
    copy_arc_skill_tree_json(ROOT, DIST)
    # 235-A: 메이플스토리 데이터 사본(data/maplestory/maple-data.json) → dist/assets/data/maplestory/ 안전 복사.
    copy_maple_data_json(ROOT, DIST)
    # 246-A: TFT 실시간 메타 정적 폴백 → dist/assets/data/tft/live-meta.json · meta-deltas.json.
    copy_tft_live_meta_json(ROOT, DIST)
    # 259-A: TFT 메타 SSOT → dist/assets/data/tft/meta.json (공개 fetch 주소로 team_code·9필드 노출).
    copy_tft_meta_json(ROOT, DIST)
    # 260-A: 모바일 경량 메타 → dist/assets/data/tft/meta-light.json (원본 meta.json 은 그대로 유지).
    copy_tft_meta_light_json(ROOT, DIST)
    generated = site.build_generated_data()
    # 168-B: 데이터 매니페스트(dist/data/manifest.json) — 168-A 스크립트 병합 전에는 건너뛴다.
    if importlib.util.find_spec("build_data_manifest") is not None:
        import build_data_manifest; build_data_manifest.write_manifest()  # 168-A 가이드 1줄
    else:
        print("[build] 안내: scripts/build_data_manifest.py 없음 — 데이터 매니페스트 건너뜀 (168-A 병합 후 자동 생성)")

    files = sum(1 for p in DIST.rglob("*") if p.is_file())
    print(f"[build] 완료 — 콘텐츠 페이지 {pages}개 (게임 {len(site.games)} × 언어 {len(site.languages)}), "
          f"가이드·정책 페이지 {static_pages}개 (가이드 {len(site.guides)}편 × 언어 {len(site.languages)} + 정책 5종), "
          f"바로가기 {shortcuts}개, 독립 허브 {extra}개 파일, 독립 도구 페이지 {tool_pages}개, "
          f"생성 데이터 {generated}개, 파일 {files}개, 에셋 {assets}개 → dist/")
    print(f"[build] 기준 주소 {site.origin}{site.base_path or '/'} · build id {site.build_id} · {site.build_date}")
    if verification_file:
        print(f"[build]   · /{verification_file} — 검색엔진 소유확인 파일 (Google Search Console)")
    for app in site.extra_app_urls():
        print(f"[build]   · {app['url']} — site/extra/{app['slug']}/ ({app['lang']})")
    # 147-A: 예약 독립 허브(ANANTA) — 계약 미충족으로 아직 EXTRA_APPS 에 편입하지 않았으면 안내만 남긴다.
    for pending_slug in PENDING_EXTRA_APPS:
        if pending_slug in EXTRA_APPS:
            print(f"[build]   · 예약 허브 {pending_slug} 편입됨 — EXTRA_APPS (147-A)")
            continue
        reasons = extra_app_contract_missing(pending_slug)
        shown = "; ".join(reasons[:3]) + (f" 외 {len(reasons) - 3}건" if len(reasons) > 3 else "")
        print(f"[build] 안내: 예약 허브 {pending_slug} 등록 보류 — {shown}")
    for tool in site.tool_pages_published():
        print(f"[build]   · {tool['url']} — 독립 도구 URL ({tool['hub']} {tool['anchor']})")
    for game in site.games:
        print(f"[build]   · /{{lang}}/{game.slug}/ — {game.status}, 모듈 {', '.join(game.modules_active())}")
    for guide in site.guides:
        print(f"[build]   · /{{lang}}/guides/{guide.slug}/ — {guide.published_at}, "
              f"게임 {guide.game or '플랫폼'}")
    for warning in site.warnings:
        print(f"[build] 경고: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
