"""143-A — 미니멀 UGC(한줄 팁·추천) 방어 모듈 (제안 구현 · 레퍼런스).

KPI 게이트(첫 검색 브라우저 >= 200 · 14일 KST 재검색률 >= 15.0%)를 통과해
선택 오픈된 게임의 **한줄 팁** 입력이 DB(`public.game_tips`)에 닿기 전에
서버(Edge Function)에서 거르는 결정론적 가드다. 저장소의 정적 사이트는 아직
DB·백엔드에 연결되어 있지 않으므로 이 파일은 레퍼런스 구현이고, 실제 Postgres
실행은 미검증이다(제안 초안).

방어 순서 (`validate_tip`)
--------------------------
1. 정규화 — 공백류(스페이스·탭·개행 등) 연속을 1칸으로, 앞뒤 trim. (빈 값 → 거부)
2. 길이 — 1~120자. 120자 초과는 잘라내지 않고 거부한다(팁은 사용자 원문 그대로 노출).
3. 제어문자 — NUL·벨 등 위험 제어문자 거부.
4. XSS — HTML 태그(`<...>`), 홑 화살괄호(`<`·`>`), `javascript:`/`vbscript:`/`data:` 스킴,
   `on*=` 이벤트 핸들러 속성 거부. 검사용 사본에만 NFKC 를 적용해 전각 `＜script＞` 도 잡는다.
5. PII — 이메일·전화(국내/국제)·URL(http/https/www)·주민등록번호·카드번호·긴 숫자열 거부.
   (116-A `scripts/search_pii_guard.py` 의 PII 패턴을 그대로 재사용한다.)
6. 금칙어 — 비속어·스팸/광고 유도 토큰. 단어 경계로만 비교해 `ㅅㅂㅍㄹㅅ`(실버 팰리스 초성),
   `시발점` 같은 정상 단어는 막지 않는다.
7. 레이트 리밋 — 브라우저/IP **해시**당 슬라이딩 윈도우 분당 3건 · 일당 10건.
   `check_submission()` 은 모든 시도를 먼저 레이트 리밋 창에 기록한다(내용 검사 전).

개인정보 최소화
---------------
원문 IP·브라우저 ID·이메일은 어디에도 저장하지 않는다. `hash_identity()` 가 만든
비가역 SHA-256 64-hex 만 `author_hash`/`voter_hash` 로 DB 에 남는다.
"""
from __future__ import annotations

import hashlib
import re
import time
import unicodedata
from collections import deque

try:  # scripts/ 가 sys.path 에 있으면 그대로, 아니면 같은 디렉터리를 추가한다.
    from search_pii_guard import pii_kinds as _search_pii_kinds
except ImportError:  # pragma: no cover
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from search_pii_guard import pii_kinds as _search_pii_kinds

__all__ = [
    "MAX_TIP_LEN",
    "MIN_TIP_LEN",
    "ALLOWED_STATUSES",
    "RATE_LIMIT_PER_MINUTE",
    "RATE_LIMIT_PER_DAY",
    "MINUTE_WINDOW_SECONDS",
    "DAY_WINDOW_SECONDS",
    "BANNED_WORDS",
    "normalize_tip",
    "control_char_kinds",
    "xss_kinds",
    "pii_kinds",
    "banned_words_in",
    "validate_tip",
    "sanitize_tip",
    "escape_html",
    "hash_identity",
    "SlidingWindowRateLimiter",
    "check_submission",
]

# --------------------------------------------------------------------------- #
# 상수 — DB CHECK(supabase/migrations/143a_ugc_tips.sql) · 문서 §3 과 같은 값
# --------------------------------------------------------------------------- #
MAX_TIP_LEN = 120
MIN_TIP_LEN = 1
ALLOWED_STATUSES = ("pending", "published", "hidden", "rejected")

RATE_LIMIT_PER_MINUTE = 3
RATE_LIMIT_PER_DAY = 10
MINUTE_WINDOW_SECONDS = 60
DAY_WINDOW_SECONDS = 86400

# 비속어 · 스팸/광고/거래 유도 금칙어. 전부 소문자 비교(NFKC).
#   주의: 'ㅅㅂ' 같은 짧은 초성은 게임 초성(ㅅㅂㅍㄹㅅ)과 겹쳐 넣지 않는다.
#         단어 경계 비교 덕분에 'ㅅㅂㅍㄹㅅ'·'시발점' 은 통과한다.
BANNED_WORDS = (
    # 비속어 (KO)
    "시발", "씨발", "시봘", "씨봘", "ㅆㅂ", "병신", "빙신", "개새끼", "개색끼",
    "좆", "좇", "ㅈㄴ", "지랄", "미친놈", "미친년", "꺼져", "죽어라",
    # 비속어 (EN)
    "fuck", "fucking", "shit", "bitch", "asshole", "bastard", "slut", "whore",
    "nigger", "faggot", "retard", "cunt", "dickhead",
    # 스팸 · 광고 · 거래 유도
    "광고", "홍보", "스팸", "도박", "베팅", "먹튀", "대리게임", "대리작업",
    "계정판매", "계정구매", "계정거래", "현금거래", "리셀", "장터", "카톡",
    "텔레그램", "오픈채팅", "비트코인", "코인판", "선물하기",
    "casino", "gambling", "betting", "crypto", "free nitro", "discord.gg",
    "t.me", "bit.ly", "onlyfans",
)

_WS_RE = re.compile(r"\s+")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HTML_TAG_RE = re.compile(r"<[^>]*>")
_ANGLE_RE = re.compile(r"[<>]")
_SCRIPT_SCHEME_RE = re.compile(r"(?:javascript|vbscript|data)\s*:", re.IGNORECASE)
_EVENT_HANDLER_RE = re.compile(
    r"(^|[^a-z0-9])on(?:click|dblclick|load|error|mouseover|mouseout|mousemove|"
    r"mousedown|mouseup|focus|blur|input|change|submit|keydown|keyup|keypress|"
    r"pointerdown|pointerover|pointerup|touchstart|touchmove|touchend|scroll|"
    r"wheel|animationstart|animationend|transitionend|toggle|contextmenu|copy|"
    r"cut|paste|drag|drop)[a-z]*\s*=",
    re.IGNORECASE,
)

# 한글·영문·숫자·자모가 바로 앞뒤에 붙어 있으면 단어 경계가 아니다.
_WORD_CHAR = r"가-힣ㄱ-ㅎㅏ-ㅣa-z0-9"
_HANGUL_RE = re.compile(r"[가-힣]")


def _banned_regex(word: str) -> re.Pattern:
    """앞 경계는 항상 요구한다. 뒤 경계는:
    - 한글 3자 이상 조사·합성어(예: '텔레그램으로', '계정판매합니다')는 붙어도 잡는다.
    - 그 외(2자 한글 '시발'·'광고' 와 라틴어 'fuck' 등)는 단어 경계를 요구해
      '시발점'·'fuckery' 같은 정상 단어를 막지 않는다.
    """
    prefix = r"(?<![" + _WORD_CHAR + r"])"
    if _HANGUL_RE.search(word) and len(word) >= 3:
        return re.compile(prefix + re.escape(word), re.IGNORECASE)
    return re.compile(prefix + re.escape(word) + r"(?![" + _WORD_CHAR + r"])", re.IGNORECASE)


_BANNED_RES = tuple((word, _banned_regex(word)) for word in BANNED_WORDS)


# --------------------------------------------------------------------------- #
# 정규화 · 개별 검사
# --------------------------------------------------------------------------- #
def normalize_tip(text) -> str | None:
    """공백류 연속을 1칸으로 줄이고 앞뒤를 trim. 비면 ``None``."""
    if text is None:
        return None
    value = _WS_RE.sub(" ", str(text)).strip()
    return value or None


def control_char_kinds(text) -> list[str]:
    """위험 제어문자(탭·개행 제외)가 있으면 ``["control_char"]``."""
    if text is None:
        return []
    return ["control_char"] if _CONTROL_RE.search(str(text)) else []


def xss_kinds(text) -> list[str]:
    """HTML/스크립트 주입 패턴 이름 목록. 비어 있으면 안전."""
    if text is None:
        return []
    probe = unicodedata.normalize("NFKC", str(text))
    found: list[str] = []
    if _HTML_TAG_RE.search(probe):
        found.append("html_tag")
    if _ANGLE_RE.search(probe) and "html_tag" not in found:
        found.append("angle_bracket")
    if _SCRIPT_SCHEME_RE.search(probe):
        found.append("script_scheme")
    if _EVENT_HANDLER_RE.search(probe):
        found.append("event_handler")
    return found


def pii_kinds(text) -> list[str]:
    """이메일·전화·URL·주민번호·카드·긴 숫자열 등 PII 패턴 이름 목록."""
    if text is None:
        return []
    return list(_search_pii_kinds(text))


def banned_words_in(text) -> list[str]:
    """금칙어와 일치한 토큰 목록(소문자·NFKC). 단어 경계 비교."""
    if text is None:
        return []
    probe = unicodedata.normalize("NFKC", str(text)).lower()
    if not probe:
        return []
    return [word for word, rx in _BANNED_RES if rx.search(probe) is not None]


def escape_html(text) -> str:
    """렌더링 방어층 — 표시할 때도 항상 HTML 이스케이프한다."""
    return (
        str(text if text is not None else "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


# --------------------------------------------------------------------------- #
# 종합 검증
# --------------------------------------------------------------------------- #
def validate_tip(text) -> dict:
    """한줄 팁 본문 검증 — ``{"ok", "value", "reason", "violations"}``.

    reason 우선순위: empty → too_long → control_chars → xss → pii → banned_word.
    실패 시 ``value`` 는 ``None``(저장하지 않는다). 성공 시 정규화된 본문.
    """
    clean = normalize_tip(text)
    if clean is None:
        return {"ok": False, "value": None, "reason": "empty", "violations": ["empty"]}
    if len(clean) < MIN_TIP_LEN or len(clean) > MAX_TIP_LEN:
        return {
            "ok": False,
            "value": None,
            "reason": "too_long" if len(clean) > MAX_TIP_LEN else "empty",
            "violations": [f"len:{len(clean)}/{MAX_TIP_LEN}"],
        }

    ctrl = control_char_kinds(text)
    if ctrl:
        return {"ok": False, "value": None, "reason": "control_chars", "violations": ctrl}

    xs = xss_kinds(clean)
    if xs:
        return {"ok": False, "value": None, "reason": "xss", "violations": [f"xss:{k}" for k in xs]}

    pii = pii_kinds(clean)
    if pii:
        return {"ok": False, "value": None, "reason": "pii", "violations": [f"pii:{k}" for k in pii]}

    banned = banned_words_in(clean)
    if banned:
        return {
            "ok": False,
            "value": None,
            "reason": "banned_word",
            "violations": [f"banned:{w}" for w in banned],
        }

    return {"ok": True, "value": clean, "reason": None, "violations": []}


def sanitize_tip(text) -> str | None:
    """검증을 통과하면 정규화된 본문, 아니면 ``None`` (저장 안 함)."""
    result = validate_tip(text)
    return result["value"] if result["ok"] else None


# --------------------------------------------------------------------------- #
# 익명 해시 · 슬라이딩 윈도우 레이트 리밋
# --------------------------------------------------------------------------- #
def hash_identity(raw: str, kind: str = "browser") -> str:
    """브라우저/IP 원문을 비가역 SHA-256 64-hex 로 바꾼다.

    ``kind`` 로 도메인을 분리한다(예: ``"browser"`` · ``"ip"``).
    원문은 반환값·로그 어디에도 남기지 않는다.
    """
    if raw is None or not str(raw).strip():
        raise ValueError("identity value is required")
    material = f"nexa-ugc-v1:{kind}:{str(raw).strip()}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


class SlidingWindowRateLimiter:
    """키(브라우저/IP 해시)별 슬라이딩 윈도우 레이트 리밋.

    - 기본: **분당 3건 · 일당 10건** (반열린 창: ``now - window < t <= now``).
    - 메모리 내 레퍼런스 구현. 실제 운영에서는 DB/Redis/Upstash 등 공유 저장소로 옮긴다.
    - 시계는 ``now`` 인자(초, epoch)로 주입해 결정론적으로 시험한다.
    """

    def __init__(
        self,
        per_minute: int = RATE_LIMIT_PER_MINUTE,
        per_day: int = RATE_LIMIT_PER_DAY,
        minute_seconds: int = MINUTE_WINDOW_SECONDS,
        day_seconds: int = DAY_WINDOW_SECONDS,
    ) -> None:
        if per_minute < 1 or per_day < 1:
            raise ValueError("rate limits must be >= 1")
        self.per_minute = int(per_minute)
        self.per_day = int(per_day)
        self.minute_seconds = int(minute_seconds)
        self.day_seconds = int(day_seconds)
        self._hits: dict[str, deque[float]] = {}

    def _now(self, now) -> float:
        return time.time() if now is None else float(now)

    def _prune(self, key: str, now: float) -> deque[float]:
        dq = self._hits.get(key)
        if dq is None:
            dq = deque()
            self._hits[key] = dq
        cut = now - self.day_seconds
        while dq and dq[0] <= cut:
            dq.popleft()
        return dq

    @staticmethod
    def _require_key(key) -> str:
        if key is None or not str(key).strip():
            raise ValueError("rate limit key is required")
        return str(key)

    def _counts(self, key: str, now: float) -> tuple[deque[float], int, int]:
        dq = self._hits.get(key)
        if not dq:
            return deque(), 0, 0
        cut_min = now - self.minute_seconds
        cut_day = now - self.day_seconds
        day_hits = [t for t in dq if t > cut_day]
        minute_hits = [t for t in day_hits if t > cut_min]
        return deque(day_hits), len(minute_hits), len(day_hits)

    def check(self, key: str, now=None) -> dict:
        """기록하지 않고 허용 여부만 판정."""
        key = self._require_key(key)
        t = self._now(now)
        dq, minute_count, day_count = self._counts(key, t)
        if minute_count >= self.per_minute:
            oldest = dq[0] if dq else t
            retry = max(0.0, (oldest + self.minute_seconds) - t)
            return {"allowed": False, "reason": "rate_limit_minute", "retry_after_s": retry}
        if day_count >= self.per_day:
            oldest = dq[0] if dq else t
            retry = max(0.0, (oldest + self.day_seconds) - t)
            return {"allowed": False, "reason": "rate_limit_day", "retry_after_s": retry}
        return {"allowed": True, "reason": None, "retry_after_s": 0}

    def record(self, key: str, now=None) -> None:
        """허용된 시도를 창에 기록한다."""
        key = self._require_key(key)
        t = self._now(now)
        dq = self._prune(key, t)
        dq.append(t)

    def hit(self, key: str, now=None) -> dict:
        """판정 → 허용이면 기록까지 한 번에."""
        key = self._require_key(key)
        t = self._now(now)
        result = self.check(key, t)
        if result["allowed"]:
            dq = self._prune(key, t)
            dq.append(t)
        return result

    def remaining(self, key: str, now=None) -> dict:
        """남은 허용 횟수(분/일)."""
        key = self._require_key(key)
        t = self._now(now)
        _, minute_count, day_count = self._counts(key, t)
        return {
            "minute": max(0, self.per_minute - minute_count),
            "day": max(0, self.per_day - day_count),
        }

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._hits.clear()
        else:
            self._hits.pop(str(key), None)


def check_submission(text, identity: str, limiter: SlidingWindowRateLimiter | None = None, now=None) -> dict:
    """한줄 팁 제출 1건을 종합 판정한다(레이트 리밋 → 본문 검증).

    - ``identity`` 는 브라우저/IP 원문 또는 이미 만든 해시. 결과에는 항상
      ``identity_hash``(64-hex)만 담고 원문은 남기지 않는다.
    - 레이트 리밋은 본문 검증보다 먼저 모든 시도를 기록한다(반복 시도 자체를 제한).
    - 반환: ``{"ok", "reason", "value", "violations", "identity_hash", "retry_after_s"}``
    """
    identity_hash = (
        identity
        if isinstance(identity, str) and re.fullmatch(r"[a-f0-9]{64}", identity or "")
        else hash_identity(identity)
    )
    retry_after = 0
    if limiter is not None:
        rl = limiter.hit(identity_hash, now=now)
        if not rl["allowed"]:
            return {
                "ok": False,
                "reason": rl["reason"],
                "value": None,
                "violations": [rl["reason"]],
                "identity_hash": identity_hash,
                "retry_after_s": rl["retry_after_s"],
            }
        retry_after = 0

    v = validate_tip(text)
    return {
        "ok": v["ok"],
        "reason": v["reason"],
        "value": v["value"],
        "violations": v["violations"],
        "identity_hash": identity_hash,
        "retry_after_s": retry_after,
    }
