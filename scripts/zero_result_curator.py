#!/usr/bin/env python3
"""129-A — 결과 0건 검색어 큐레이션 엔진 (규칙 기반·결정적·읽기 전용·draft 전용).

0건 검색어 집계(JSON/CSV/118-A 합성 표본)를 입력으로 받아
  `data/policies/129a-zero-result-curation-rules.json` 의 규칙으로
  4단계 트리아지(alias_add → faq_add → new_guide_draft → ignore_or_out_of_scope),
  P0/P1/P2 등급, draft 큐 JSON · Markdown 요약을 출력한다.

지키는 선 (정책 JSON 의 guardrails 와 같은 값)
  · 읽기 전용 — data/apps.json · data/guides/*.json · data/tool-pages.json ·
    data/game-data/silver-palace/missions.json · data/drafts/118a-zero-result-aliases.json
    를 읽기만 하고 어떤 원본 파일도 수정하지 않는다.
  · draft 전용 — 산출 항목의 status 는 항상 "draft", auto_publish 는 항상 False.
    사이트·검색 색인에 자동 반영하지 않는다.
  · PII 차단 — scripts/search_pii_guard.pii_kinds 로 검사(80자 절단 전)해 걸리면
    원문 전체를 "[PII:kind]" 로 치환하고 큐에서 제외한다. 원문·term_key 는 어떤 출력에도 남지 않는다.
  · 합성 표본 한계 — 실제 라이브 0건 원문은 아직 수집하지 않았다. 기본 표본은
    data/drafts/118a-zero-result-aliases.json 의 top20 합성 표본이다.

CLI 예
    python3 scripts/zero_result_curator.py \\
        --input data/drafts/118a-zero-result-aliases.json \\
        --out-json reports/129a-curation-sample.json \\
        --out-md reports/129a-curation-sample.md --as-of "2026-12-26T05:00:00+09:00" --strict

    python3 scripts/zero_result_curator.py --input weekly-zero-results.csv --format csv

출력 JSON 구조: schema_version · kind · policy · generated_at · input · index_snapshot ·
summary · queues{alias_add,faq_add,new_guide_draft,ignore_or_out_of_scope} · excluded ·
guardrails · limits.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Iterable

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import search_pii_guard as pii_guard  # noqa: E402

DEFAULT_RULES_PATH = "data/policies/129a-zero-result-curation-rules.json"
DEFAULT_PRIOR_DRAFT = "data/drafts/118a-zero-result-aliases.json"
CLASSIFICATIONS = ("alias_add", "faq_add", "new_guide_draft", "ignore_or_out_of_scope")
ACTIONABLE = ("alias_add", "faq_add", "new_guide_draft")
KST = dt.timezone(dt.timedelta(hours=9))

CHO = ["ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ", "ㅆ", "ㅇ",
       "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
JAMO_ONLY_RE = re.compile(r"^[\u3131-\u314e]+$")
SQUASH_RE = re.compile(r"[\s\u00a0·,./|(){}'\"’\-_·・:;+]+")


# --------------------------------------------------------------------------- #
# 문자열 정규화 — site/static/js/search.js 의 normalize/squish/initials 와 같은 규칙
# --------------------------------------------------------------------------- #
def normalize(value: Any) -> str:
    """소문자 + NFKC(호환 자모를 초성으로 복원) + 구두점→공백 + 공백 축약·trim."""
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKC", text.lower())
    text = "".join(CHO[ord(ch) - 0x1100] if 0x1100 <= ord(ch) <= 0x1112 else ch for ch in text)
    return SQUASH_RE.sub(" ", text).strip()


def squish(value: Any) -> str:
    return normalize(value).replace(" ", "")


def char_initial(ch: str) -> str:
    code = ord(ch)
    if 0xAC00 <= code <= 0xD7A3:
        return CHO[(code - 0xAC00) // 588]
    return ch


def initials(text: Any) -> str:
    out = []
    for ch in normalize(text):
        if ch == " ":
            continue
        out.append(char_initial(ch))
    return "".join(out)


def levenshtein(a: str, b: str, limit: int) -> int:
    """편집 거리 — limit 을 넘으면 limit+1 을 돌려준다."""
    if a == b:
        return 0
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        best = cur[0]
        for k in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[k - 1] else 1
            cur[k] = min(prev[k] + 1, cur[k - 1] + 1, prev[k - 1] + cost)
            if cur[k] < best:
                best = cur[k]
        if best > limit:
            return limit + 1
        prev = cur
    return prev[len(b)]


def collapse_ws(value: Any) -> str:
    return re.sub(r"\s+", " ", "" if value is None else str(value)).strip()


def digest(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- #
# 인덱스 스냅샷 (읽기 전용)
# --------------------------------------------------------------------------- #
@dataclass
class Target:
    id: str
    kind: str          # hub | tool | tool_page | guide | mission
    hub: str | None
    title: str
    keys: list[str]
    aliases: list[str] = field(default_factory=list)
    url: str | None = None
    proposal_file: str | None = None
    proposal_pointer: str | None = None
    slug: str | None = None

    def __post_init__(self) -> None:
        self.title_norm = normalize(self.title)
        self.title_squish = squish(self.title)
        self.title_words = {squish(w) for w in self.title_norm.split() if w.strip()}
        key_words: set[str] = set()
        for part in [self.title] + list(self.keys):
            for word in normalize(part).split():
                sw = word.replace(" ", "")
                if sw:
                    key_words.add(sw)
        self.key_words = key_words
        self.all_squish = squish(" ".join([self.title] + [str(k) for k in self.keys if k]))
        phrase_initials: set[str] = set()
        word_initials: set[str] = set()
        for part in [self.title] + list(self.keys):
            if not part:
                continue
            norm = normalize(part)
            if not norm:
                continue
            phrase_initials.add(initials(norm))
            for word in norm.split():
                if word:
                    word_initials.add(initials(word))
        self.phrase_initials = phrase_initials
        self.word_initials = word_initials
        self.initials_title = initials(self.title_norm)


@dataclass
class Index:
    targets: list[Target]
    hub_targets: dict[str, Target]
    hub_detect_keys: list[tuple[str, list[str]]]   # (slug, [squished key...]) in apps.json order
    hub_names: dict[str, str]
    counts: dict[str, int]
    source_hashes: dict[str, str | None]


def _dedupe(values: Iterable[Any]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(text)
    return out


def _langs(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [str(value.get(k) or "") for k in ("ko", "en", "zh-Hant") if value.get(k)]
    if value:
        return [str(value)]
    return []


def load_index(repo_root: pathlib.Path) -> Index:
    data_dir = repo_root / "data"
    apps_path = data_dir / "apps.json"
    apps = json.loads(apps_path.read_text(encoding="utf-8"))["apps"]

    targets: list[Target] = []
    hub_targets: dict[str, Target] = {}
    hub_detect_keys: list[tuple[str, list[str]]] = []
    hub_names: dict[str, str] = {}

    for slug, meta in apps.items():
        names = _langs(meta.get("name"))
        aliases = [str(a) for a in (meta.get("aliases") or [])]
        hub_keys = _dedupe(names + [slug] + aliases)
        hub = Target(
            id=f"hub:{slug}", kind="hub", hub=slug,
            title=(meta.get("name") or {}).get("ko") or slug,
            keys=hub_keys, aliases=aliases,
            url=f"/{slug}/",
            proposal_file="data/apps.json", proposal_pointer=f"apps.{slug}.aliases",
            slug=slug,
        )
        targets.append(hub)
        hub_targets[slug] = hub
        hub_names[slug] = hub.title
        detect = sorted({squish(k) for k in (names + aliases) if len(squish(k)) >= 2})
        hub_detect_keys.append((slug, detect))

        for tool in meta.get("tools") or []:
            href = str(tool.get("href") or "")
            label = (tool.get("label") or {}).get("ko") or href
            tool_aliases = [str(a) for a in (tool.get("aliases") or [])]
            keys = _dedupe(_langs(tool.get("label")) + tool_aliases + hub_keys)
            targets.append(Target(
                id=f"tool:{slug}{href}", kind="tool", hub=slug,
                title=label, keys=keys, aliases=tool_aliases,
                url=f"/{slug}/{href}",
                proposal_file="data/apps.json",
                proposal_pointer=f"apps.{slug}.tools[href={href}].aliases",
                slug=slug,
            ))

    guide_files = sorted((data_dir / "guides").glob("*.json"))
    for path in guide_files:
        guide = json.loads(path.read_text(encoding="utf-8"))
        game = guide.get("game")
        game_name = hub_names.get(game, "")
        title = _langs(guide.get("title"))
        keys = _dedupe(title + list(guide.get("tags") or []) + [game or "", game_name,
                                                             "가이드", "guide", "指南"])
        targets.append(Target(
            id=f"guide:{guide.get('slug')}", kind="guide", hub=game,
            title=(title[0] if title else str(guide.get("slug"))),
            keys=keys, aliases=[],
            url=f"/ko/guides/{guide.get('slug')}/",
            proposal_file=f"data/guides/{guide.get('slug')}.json", proposal_pointer="faq[]",
            slug=str(guide.get("slug")),
        ))

    tool_pages_path = data_dir / "tool-pages.json"
    tool_pages_count = 0
    if tool_pages_path.is_file():
        tool_pages = json.loads(tool_pages_path.read_text(encoding="utf-8")).get("tools") or []
        for tool in tool_pages:
            if tool.get("status") != "published":
                continue
            tool_pages_count += 1
            hub_slug = tool.get("hub")
            title = _langs(tool.get("title"))
            keys = _dedupe(title + list(tool.get("keywords") or []) + list(tool.get("aliases") or [])
                           + [str(hub_slug or "")])
            targets.append(Target(
                id=f"tool_page:{hub_slug}/{tool.get('slug')}", kind="tool_page", hub=hub_slug,
                title=(title[0] if title else str(tool.get("slug"))),
                keys=keys, aliases=list(tool.get("aliases") or []),
                url=f"/{hub_slug}/{tool.get('slug')}/",
                proposal_file="data/tool-pages.json",
                proposal_pointer=f"tools[id={tool.get('id')}].aliases",
                slug=str(tool.get("slug")),
            ))

    missions_path = data_dir / "game-data" / "silver-palace" / "missions.json"
    missions_count = 0
    if missions_path.is_file():
        rows = json.loads(missions_path.read_text(encoding="utf-8")).get("rows") or []
        for row in rows:
            if row.get("status") != "published":
                continue
            missions_count += 1
            aliases = [str(a) for a in (row.get("aliases") or [])]
            keys = _dedupe([row.get("title") or "", row.get("category") or "", hub_names.get("silver-palace", "")]
                           + aliases)
            targets.append(Target(
                id=f"mission:silver-palace/{row.get('slug')}", kind="mission", hub="silver-palace",
                title=str(row.get("title") or row.get("slug")),
                keys=keys, aliases=aliases, url="/silver-palace/#tab-missions",
                proposal_file="data/game-data/silver-palace/missions.json",
                proposal_pointer=f"rows[slug={row.get('slug')}].aliases",
                slug=str(row.get("slug")),
            ))

    counts = {
        "apps": len(apps),
        "hubs": len(hub_targets),
        "tools": sum(1 for t in targets if t.kind == "tool"),
        "guides": sum(1 for t in targets if t.kind == "guide"),
        "tool_pages_published": tool_pages_count,
        "missions_published": missions_count,
        "targets_total": len(targets),
    }
    hashes = {
        "data/apps.json": sha256_file(apps_path),
        "data/tool-pages.json": sha256_file(tool_pages_path) if tool_pages_path.is_file() else None,
        "data/game-data/silver-palace/missions.json": sha256_file(missions_path) if missions_path.is_file() else None,
    }
    return Index(targets=targets, hub_targets=hub_targets, hub_detect_keys=hub_detect_keys,
                 hub_names=hub_names, counts=counts, source_hashes=hashes)


def load_prior_draft(path: pathlib.Path | None) -> dict[str, dict]:
    if path is None or not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for entry in data.get("aliases") or []:
        key = squish(entry.get("term_key") or entry.get("term") or "")
        if not key:
            continue
        out[key] = {
            "rank": entry.get("rank"),
            "hub": entry.get("hub"),
            "action": entry.get("action"),
            "status": entry.get("status"),
            "target_url": (entry.get("target") or {}).get("url"),
            "id": entry.get("id"),
        }
    return out


# --------------------------------------------------------------------------- #
# 매칭 — search.js 의 tokenPlace 규칙을 데이터 인덱스에 적용
# --------------------------------------------------------------------------- #
class Matching:
    def __init__(self, rules: dict, index: Index):
        self.rules = rules["matching"]
        self.index = index
        self.typo_cfg = self.rules.get("typo") or {}
        limits = self.typo_cfg.get("max_edit_distance_by_len") or []
        self.typo_limits = [(int(item.get("max_len")), int(item.get("limit", 0))) for item in limits if item.get("max_len") is not None]
        self.typo_default = next((int(item.get("limit", 0)) for item in limits if item.get("max_len") is None), 0)
        self.min_word_len = int(self.typo_cfg.get("min_word_len") or 3)
        self.topic_modifiers = {squish(w) for w in (self.rules.get("topic_modifier_words") or []) if squish(w)}
        self.faq_patterns = [re.compile(p) for p in (self.rules.get("faq_intent_patterns") or [])]
        self.synonym_groups: list[tuple[str, list[str]]] = []
        self.synonym_lookup: dict[str, list[tuple[str, list[str]]]] = {}
        for group in self.rules.get("synonym_groups") or []:
            words = [squish(w) for w in (group.get("words") or []) if squish(w)]
            if not words:
                continue
            entry = (str(group.get("id") or ""), words)
            self.synonym_groups.append(entry)
            for word in words:
                self.synonym_lookup.setdefault(word, []).append(entry)
        self._typo_words_cache: dict[int, list[str]] = {}

    def typo_limit(self, token_len: int) -> int:
        for max_len, limit in self.typo_limits:
            if token_len <= max_len:
                return limit
        return self.typo_default

    def typo_words(self, target: Target) -> list[str]:
        key = id(target)
        if key not in self._typo_words_cache:
            words = []
            for word in (target.key_words | target.title_words):
                if len(word) >= self.min_word_len and not JAMO_ONLY_RE.match(word):
                    words.append(word)
            self._typo_words_cache[key] = sorted(words)
        return self._typo_words_cache[key]

    def is_topic_modifier(self, token: str) -> bool:
        sq = squish(token)
        if not sq:
            return False
        for mod in self.topic_modifiers:
            if sq == mod or (len(mod) >= 2 and sq.startswith(mod)):
                return True
        return False

    def faq_intent(self, term_display: str, term_norm: str) -> str | None:
        probe = f"{term_display.lower()} {term_norm}"
        for rx in self.faq_patterns:
            if rx.search(probe):
                return rx.pattern
        return None


def token_place(target: Target, token: str) -> str:
    t = normalize(token).replace(" ", "")
    if not t:
        return ""
    if t in target.title_words or target.title_squish == t:
        return "title"
    if t in target.key_words:
        return "alias"
    if target.title_squish.find(t) != -1:
        return "partial"
    if target.all_squish.find(t) != -1:
        return "desc"
    return ""


def _token_covers(target: Target, term_norm: str, tokens: list[str], jamo: bool, qs: str) -> bool:
    if jamo:
        if target.initials_title == qs or target.initials_title.startswith(qs):
            return True
        return qs in target.word_initials
    for token in tokens:
        if not token_place(target, token):
            return False
    return True


def find_cover(index: Index, term_norm: str) -> Target | None:
    qs = term_norm.replace(" ", "")
    if not qs:
        return None
    jamo = bool(JAMO_ONLY_RE.match(qs))
    tokens = term_norm.split()
    for target in index.targets:
        if _token_covers(target, term_norm, tokens, jamo, qs):
            return target
    return None


def detect_hub(index: Index, term_norm: str) -> tuple[str | None, str | None]:
    """허브 이름·별칭의 최장 부분 일치. 반환: (hub slug, matched key)."""
    term_sq = term_norm.replace(" ", "")
    if not term_sq or JAMO_ONLY_RE.match(term_sq):
        return None, None
    best: tuple[int, int, str, str] | None = None
    for order, (slug, keys) in enumerate(index.hub_detect_keys):
        for key in keys:
            if len(key) >= 2 and key in term_sq:
                cand = (len(key), -order, slug, key)
                if best is None or cand[:2] > best[:2]:
                    best = cand
    if best is None:
        return None, None
    return best[2], best[3]


def hub_tokens(index: Index, term_norm: str, hub: str) -> list[str]:
    hub = index.hub_targets.get(hub)
    if hub is None:
        return []
    keys = sorted({squish(k) for k in ([hub.title] + list(hub.keys)) if len(squish(k)) >= 2}, key=len, reverse=True)
    tokens = term_norm.split()
    out = []
    for token in tokens:
        ts = squish(token)
        if not ts:
            continue
        if any(k in ts or ts in k for k in keys):
            out.append(token)
    return out


def match_piece(target: Target, token: str, matching: Matching) -> dict | None:
    token_sq = squish(token)
    if not token_sq:
        return None
    place = token_place(target, token)
    if place:
        return {"kind": "direct", "detail": place}
    for grp_id, words in matching.synonym_lookup.get(token_sq, []):
        for word in words:
            if word == token_sq:
                continue
            if token_place(target, word):
                return {"kind": "synonym", "detail": grp_id, "via": word}
    if JAMO_ONLY_RE.match(token_sq):
        if (token_sq in target.word_initials or target.initials_title == token_sq
                or target.initials_title.startswith(token_sq)):
            return {"kind": "initial", "detail": "initials"}
    if len(token_sq) >= 2 and not JAMO_ONLY_RE.match(token_sq):
        for word in sorted(target.key_words | target.title_words):
            if len(word) > len(token_sq) + 1 and word.startswith(token_sq):
                return {"kind": "abbreviation", "detail": word}
    limit = matching.typo_limit(len(token_sq))
    if limit > 0:
        for word in matching.typo_words(target):
            if abs(len(word) - len(token_sq)) <= limit and levenshtein(token_sq, word, limit) <= limit:
                return {"kind": "typo", "detail": word}
    return None


def _has_non_hangul(text: str) -> bool:
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3 or 0x3131 <= code <= 0x318E:
            continue
        if ch.isalnum():
            return True
    return False


ALIAS_KIND_PRIORITY = {"tool": 4, "tool_page": 3, "mission": 2, "hub": 1}
ALIAS_TARGET_KINDS = ("tool", "tool_page", "mission", "hub")


def find_alias_candidate(index: Index, matching: Matching, hub: str | None,
                         remainder: list[str]) -> tuple[Target, list[tuple[str, dict]]] | None:
    if not remainder or any(matching.is_topic_modifier(tok) for tok in remainder):
        return None
    best: tuple[tuple, Target, list[tuple[str, dict]]] | None = None
    for target in index.targets:
        if target.kind not in ALIAS_TARGET_KINDS:
            continue
        if hub is not None and target.hub != hub:
            continue
        pieces: list[tuple[str, dict]] = []
        ok = True
        for token in remainder:
            piece = match_piece(target, token, matching)
            if piece is None:
                ok = False
                break
            pieces.append((token, piece))
        if not ok:
            continue
        quality = sum(2 if m["kind"] in ("direct", "synonym", "initial") else 1 for _, m in pieces)
        prio = ALIAS_KIND_PRIORITY.get(target.kind, 0)
        rank_key = (-quality, -prio, target.id)
        if best is None or rank_key < best[0]:
            best = (rank_key, target, pieces)
    if best is None:
        return None
    return best[1], best[2]


def alias_reason(pieces: list[tuple[str, dict]]) -> str:
    kinds = [m["kind"] for _, m in pieces]
    if "typo" in kinds:
        return "typo_variant"
    if "abbreviation" in kinds:
        return "abbreviation_variant"
    if "initial" in kinds:
        return "initial_consonant"
    if "synonym" in kinds:
        return "synonym_variant"
    if any(_has_non_hangul(tok) for tok, _ in pieces):
        return "language_variant"
    return "existing_entity_variant"


# --------------------------------------------------------------------------- #
# 입력 정리 — 필드 매핑·PII·is_test·1자·중복
# --------------------------------------------------------------------------- #
def _row_lookup(row: dict, rules: dict) -> dict[str, Any]:
    aliases = rules["input_contract"]["field_aliases"]
    norm_row = {}
    for key, value in row.items():
        if key is None:
            continue
        norm_row[str(key).strip().lower().replace(" ", "_").replace("-", "_")] = value
    out: dict[str, Any] = {}
    for field_name, names in aliases.items():
        value = None
        for name in names:
            key = str(name).strip().lower().replace(" ", "_")
            if key in norm_row and norm_row[key] not in (None, ""):
                value = norm_row[key]
                break
        out[field_name] = value
    return out


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() in ("true", "1", "yes", "y", "t")


def parse_count(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
    else:
        text = str(value).strip().replace(",", "")
        if not text:
            return None
        try:
            num = float(text)
        except ValueError:
            return None
    if num != num or num <= 0:
        return None
    return int(round(num))


def parse_rate(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    percent = text.endswith("%")
    if percent:
        text = text[:-1].strip()
    try:
        num = float(text)
    except ValueError:
        return None
    if percent or num > 1:
        num = num / 100.0
    return max(0.0, min(1.0, num))


def mask_pii(term: str, kinds: list[str]) -> str:
    """PII 감지 시 원문 전체를 마스킹 토큰으로 치환한다(부분 노출 0)."""
    unique: list[str] = []
    for kind in kinds:
        if kind not in unique:
            unique.append(kind)
    if len(unique) == 1:
        return f"[PII:{unique[0]}]"
    return f"[PII:{'+'.join(unique)}]"


def load_rows(path: pathlib.Path, fmt: str) -> tuple[list[dict], str]:
    """입력 파일 → (행 목록, 입력 형식). fmt: auto|json|csv|draft118a."""
    if fmt == "auto":
        if path.suffix.lower() == ".csv":
            fmt = "csv"
        else:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("top20"), list):
                fmt = "draft118a"
            elif isinstance(data, list):
                fmt = "json-list"
            else:
                fmt = "json-object"
    if fmt == "csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return [dict(r) for r in csv.DictReader(handle)], "csv"
    data = json.loads(path.read_text(encoding="utf-8"))
    if fmt == "draft118a" or (isinstance(data, dict) and isinstance(data.get("top20"), list)):
        return list(data.get("top20") or []), "draft118a-top20"
    if isinstance(data, list):
        return data, "json-list"
    for key in ("items", "rows", "data", "terms"):
        if isinstance(data, dict) and isinstance(data.get(key), list):
            return data[key], "json-object"
    return [], "json-object"


def preprocess(rows: list[dict], rules: dict) -> dict:
    """필터·PII 마스킹·1자 분리·중복 통합. 원문 PII 는 반환하지 않는다."""
    contract = rules["input_contract"]
    pre = contract["pre_filters"]
    records: dict[str, dict] = {}
    order: list[str] = []
    excluded = {
        "dropped_invalid": 0,
        "dropped_is_test": 0,
        "dropped_pii": [],
        "dropped_pii_rows": 0,
        "excluded_single_char": [],
        "duplicates_merged": 0,
    }
    pii_agg: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row, dict):
            excluded["dropped_invalid"] += 1
            continue
        fields = _row_lookup(row, rules)
        raw_term = fields.get("term")
        term_display = collapse_ws(raw_term)
        zero_count = parse_count(fields.get("zero_count"))
        if not term_display or zero_count is None:
            excluded["dropped_invalid"] += 1
            continue
        if parse_bool(fields.get("is_test")):
            excluded["dropped_is_test"] += 1
            continue
        kinds = pii_guard.pii_kinds(term_display)
        if kinds:
            masked = mask_pii(term_display, kinds)
            key = masked + "|" + "+".join(sorted(set(kinds)))
            if key not in pii_agg:
                pii_agg[key] = {"masked_term": masked, "pii_kinds": sorted(set(kinds)), "rows": 0, "zero_count": 0}
            pii_agg[key]["rows"] += 1
            pii_agg[key]["zero_count"] += zero_count
            excluded["dropped_pii_rows"] += 1
            continue
        if len(term_display) > pii_guard.MAX_LEN:
            term_display = term_display[: pii_guard.MAX_LEN].rstrip()
        # PII 검사 뒤 80자 절단 — 절단으로 PII 가 남는 일이 없게 truncate 전에 검사했다.
        term_norm = normalize(term_display)
        term_key = term_norm.replace(" ", "")
        if not term_norm:
            excluded["dropped_invalid"] += 1
            continue
        hub_val = fields.get("hub")
        hub = str(hub_val).strip() if isinstance(hub_val, str) and hub_val.strip() else None
        game_val = fields.get("game")
        game = str(game_val).strip() if game_val is not None else None
        ub = parse_count(fields.get("unique_browsers"))
        rate = parse_rate(fields.get("researched_rate"))
        rank = parse_count(fields.get("rank"))
        if len(term_key) < 2:
            excluded["excluded_single_char"].append({"term": term_display, "zero_count": zero_count})
            continue
        if term_key in records:
            rec = records[term_key]
            prev_zc = rec["zero_count"]
            rec["zero_count"] = prev_zc + zero_count
            if ub is not None:
                rec["unique_browsers"] = max(rec["unique_browsers"], ub) if rec["unique_browsers"] is not None else ub
            else:
                rec["ub_missing_rows"] += 1
            total = rec["zero_count"]
            # researched_rate: zero_count 가중 평균(없는 행은 0)
            rec["rate_weighted"] = rec["rate_weighted"] + (rate if rate is not None else 0.0) * zero_count
            rec["researched_rate"] = rec["rate_weighted"] / total if total else 0.0
            if rank is not None:
                rec["rank"] = rank if rec["rank"] is None else min(rec["rank"], rank)
            if not rec.get("hub") and hub:
                rec["hub"] = hub
            if not rec.get("game") and game:
                rec["game"] = game
            rec["rows"] += 1
            excluded["duplicates_merged"] += 1
            continue
        rec = {
            "term": term_display,
            "term_key": term_key,
            "term_norm": term_norm,
            "zero_count": zero_count,
            "unique_browsers": ub,
            "ub_missing_rows": 0 if ub is not None else 1,
            "researched_rate": rate if rate is not None else 0.0,
            "rate_weighted": (rate if rate is not None else 0.0) * zero_count,
            "hub": hub,
            "game": game,
            "rank": rank,
            "rows": 1,
        }
        records[term_key] = rec
        order.append(term_key)
    excluded["dropped_pii"] = sorted(pii_agg.values(), key=lambda e: (e["masked_term"], e["pii_kinds"]))
    ordered = [records[k] for k in order]
    for rec in ordered:
        if rec["unique_browsers"] is None:
            rec["unique_browsers_assumed"] = True
            rec["unique_browsers"] = rec["zero_count"]
        else:
            rec["unique_browsers_assumed"] = False
    return {"records": ordered, "excluded": excluded}


# --------------------------------------------------------------------------- #
# 점수·등급·분류
# --------------------------------------------------------------------------- #
def round_half_up(value: Decimal, digits: int) -> float:
    quant = Decimal(1).scaleb(-digits)
    return float(value.quantize(quant, rounding=ROUND_HALF_UP))


def score_record(rec: dict, scoring: dict) -> tuple[float, str]:
    weights = scoring["weights"]
    value = (
        Decimal(rec["zero_count"]) * Decimal(str(weights["zero_count"]))
        + Decimal(rec["unique_browsers"]) * Decimal(str(weights["unique_browsers"]))
        + Decimal(str(rec["researched_rate"])) * Decimal(str(weights["researched_rate"]))
    )
    score = round_half_up(value, int(scoring.get("round_digits", 2)))
    grade = scoring["grade_order"][-1]
    for entry in scoring["grades"]:
        if score >= float(entry["min_score"]):
            grade = entry["grade"]
            break
    return score, grade


def _item_id(classification: str, term_key: str) -> str:
    prefix = {"alias_add": "alias", "faq_add": "faq", "new_guide_draft": "guide",
              "ignore_or_out_of_scope": "ign"}[classification]
    return f"{prefix}-{digest(term_key)[:8]}"


def _base_item(rec: dict, rules: dict, classification: str, score: float, grade: str,
               hub: str | None, hub_source: str, reason: str | None, prior: dict | None) -> dict:
    item = {
        "id": _item_id(classification, rec["term_key"]),
        "classification": classification,
        "grade": grade,
        "score": score,
        "term": rec["term"],
        "term_key": rec["term_key"],
        "hub": hub,
        "hub_source": hub_source,
        "zero_count": rec["zero_count"],
        "unique_browsers": rec["unique_browsers"],
        "unique_browsers_assumed": rec["unique_browsers_assumed"],
        "researched_rate": round(rec["researched_rate"], 4),
        "merged_rows": rec["rows"],
        "reason": reason,
        "data_status": rules["data_status"]["label"],
    }
    if prior:
        item["prior"] = {"rank": prior.get("rank"), "action": prior.get("action"), "status": prior.get("status")}
    return item


def classify_record(rec: dict, rules: dict, index: Index, matching: Matching,
                    prior_map: dict[str, dict]) -> dict:
    scoring = rules["scoring"]
    triage = rules["triage"]
    score, grade = score_record(rec, scoring)
    prior = prior_map.get(rec["term_key"])
    prior_hub = prior.get("hub") if prior and prior.get("hub") in index.hub_targets else None

    derived_hub, hub_key = detect_hub(index, rec["term_norm"])
    if rec["hub"] and rec["hub"] in index.hub_targets:
        hub, hub_source = rec["hub"], "input"
    elif derived_hub:
        hub, hub_source = derived_hub, "derived"
    elif prior_hub:
        hub, hub_source = prior_hub, "prior_draft"
    else:
        hub, hub_source = None, "none"

    def ignore(reason: str, **extra) -> dict:
        item = _base_item(rec, rules, "ignore_or_out_of_scope", score, grade, hub, hub_source, reason, prior)
        item.update(extra)
        return item

    # 0) 이미 검색으로 해결되는 검색어
    cover = find_cover(index, rec["term_norm"])
    if cover is not None:
        return ignore("already_covered",
                      covered_by={"id": cover.id, "kind": cover.kind, "title": cover.title, "url": cover.url})

    # 1) 1회성 노이즈 게이트
    noise = triage["noise_gate"]
    if rec["zero_count"] <= int(noise["max_zero_count"]) and rec["unique_browsers"] <= int(noise["max_unique_browsers"]):
        return ignore("one_off_noise")

    # 2) Stage 1 — alias_add
    if hub is not None:
        hub_toks = hub_tokens(index, rec["term_norm"], hub)
        remainder = [tok for tok in rec["term_norm"].split() if tok not in hub_toks]
    else:
        remainder = rec["term_norm"].split()
    candidate = find_alias_candidate(index, matching, hub, remainder)
    if candidate is not None:
        target, pieces = candidate
        reason = alias_reason(pieces)
        item = _base_item(rec, rules, "alias_add", score, grade, hub, hub_source, reason, prior)
        item["target"] = {"id": target.id, "kind": target.kind, "title": target.title, "url": target.url}
        item["evidence"] = {
            "matched_tokens": [{"token": tok, "kind": m["kind"], "detail": m.get("detail"), "via": m.get("via")}
                               for tok, m in pieces],
            "hub_key": hub_key,
        }
        item["proposal"] = {
            "operation": "append_if_absent",
            "file": target.proposal_file,
            "pointer": target.proposal_pointer,
            "aliases_to_add": [rec["term"]],
            "requires_human_review": True,
        }
        item["status"] = "draft"
        item["auto_publish"] = False
        return item

    # 3) Stage 2 — faq_add
    faq_pattern = matching.faq_intent(rec["term"], rec["term_norm"])
    if faq_pattern:
        faq_target: Target | None = None
        if hub is not None:
            guides = [t for t in index.targets if t.kind == "guide" and t.hub == hub]
            for guide in guides:
                if any(token_place(guide, tok) for tok in remainder):
                    faq_target = guide
                    break
            if faq_target is None:
                faq_target = index.hub_targets.get(hub)
        else:
            for guide in index.targets:
                if guide.kind == "guide" and any(token_place(guide, tok) for tok in remainder):
                    faq_target = guide
                    break
        if faq_target is not None:
            item = _base_item(rec, rules, "faq_add", score, grade, hub, hub_source, "faq_intent", prior)
            item["target"] = {"id": faq_target.id, "kind": faq_target.kind, "title": faq_target.title, "url": faq_target.url}
            item["evidence"] = {"faq_intent_pattern": faq_pattern, "matched_tokens": remainder}
            if faq_target.kind == "guide":
                prop_file, pointer = f"data/guides/{faq_target.slug}.json", "faq[]"
            else:
                prop_file, pointer = "data/seo-related.json", f"faq.{hub}"
            item["proposal"] = {
                "operation": "append_faq_draft",
                "file": prop_file,
                "pointer": pointer,
                "draft_question": rec["term"],
                "answer_lines": [],
                "answer_status": rules["triage"]["stages"]["faq_add"].get("answer_status", "needs_official_source"),
                "requires_human_review": True,
            }
            item["status"] = "draft"
            item["auto_publish"] = False
            return item

    # 4) Stage 3 — new_guide_draft
    stage = triage["stages"]["new_guide_draft"]
    demand = stage["demand"]
    excluded_hubs = set(stage.get("guide_excluded_hubs") or [])
    if hub is None:
        return ignore("unrelated_keyword")
    if hub in excluded_hubs:
        return ignore("out_of_scope_hub")
    demand_ok = (
        rec["zero_count"] >= int(demand["min_zero_count"])
        and (score >= float(demand["min_score"]) or rec["researched_rate"] >= float(demand["or_min_researched_rate"]))
    )
    if not demand_ok:
        return ignore("low_demand")
    hold = bool(prior and prior.get("status") in (stage.get("hold_on_prior_statuses") or []))
    slug = f"zero-draft-{hub}-{digest(rec['term_key'])[:8]}"
    item = _base_item(rec, rules, "new_guide_draft", score, grade, hub, hub_source, "demand_threshold_met", prior)
    item["target"] = {"id": f"new:guide:{hub}", "kind": "new_guide", "title": index.hub_names.get(hub, hub), "url": None}
    item["evidence"] = {"hub_key": hub_key, "remainder_tokens": remainder}
    item["proposal"] = {
        "operation": "create_draft",
        "file": f"data/guides/{slug}.json",
        "slug_suggestion": slug,
        "title_suggestion": {"ko": f"{rec['term']} 가이드"},
        "status": "draft",
        "auto_publish": False,
        "hold": hold,
        "hold_reason": f"prior_118a_{prior.get('status')}" if hold else None,
        "requires_human_review": True,
    }
    item["status"] = "draft"
    item["auto_publish"] = False
    return item


# --------------------------------------------------------------------------- #
# 큐레이션 실행
# --------------------------------------------------------------------------- #
def curate(input_path: pathlib.Path, rules: dict, index: Index, prior_map: dict[str, dict],
           fmt: str = "auto", as_of: str | None = None) -> dict:
    rows, input_kind = load_rows(input_path, fmt)
    prep = preprocess(rows, rules)
    records = prep["records"]
    excluded = prep["excluded"]
    matching = Matching(rules, index)

    queues: dict[str, list[dict]] = {name: [] for name in CLASSIFICATIONS}
    for rec in records:
        item = classify_record(rec, rules, index, matching, prior_map)
        queues[item["classification"]].append(item)

    grade_rank = {g: i for i, g in enumerate(rules["scoring"]["grade_order"])}

    def sort_key(item: dict):
        return (grade_rank.get(item.get("grade"), 99), -float(item.get("score", 0.0)), item["term_key"])

    for name in CLASSIFICATIONS:
        queues[name].sort(key=sort_key)

    by_grade = {g: 0 for g in rules["scoring"]["grade_order"]}
    actionable_total = 0
    for name in ACTIONABLE:
        for item in queues[name]:
            actionable_total += 1
            by_grade[item["grade"]] = by_grade.get(item["grade"], 0) + 1
    ignore_reasons: dict[str, int] = {}
    for item in queues["ignore_or_out_of_scope"]:
        ignore_reasons[item["reason"]] = ignore_reasons.get(item["reason"], 0) + 1

    generated_at = as_of or dt.datetime.now(KST).replace(microsecond=0).isoformat()
    result = {
        "schema_version": "1.0.0",
        "kind": "nexa-zero-result-curation-queue",
        "policy": {
            "policy_id": rules["policy_id"],
            "revision": rules["revision"],
            "rules_path": DEFAULT_RULES_PATH,
            "execution_mode": rules["execution_mode"],
        },
        "status": "draft",
        "auto_publish": False,
        "generated_at": generated_at,
        "input": {
            "file": str(input_path.name),
            "format": input_kind,
            "rows": len(rows),
            "data_status": rules["data_status"]["label"],
            "live_zero_result_raw": rules["data_status"]["live_zero_result_raw"],
            "note": rules["data_status"]["note"],
        },
        "index_snapshot": {
            "read_only": True,
            "counts": index.counts,
            "source_sha256": index.source_hashes,
        },
        "summary": {
            "input_rows": len(rows),
            "triage_rows": len(records),
            "actionable_total": actionable_total,
            "by_classification": {name: len(queues[name]) for name in CLASSIFICATIONS},
            "by_grade_actionable": by_grade,
            "ignore_reasons": ignore_reasons,
            "dropped_invalid": excluded["dropped_invalid"],
            "dropped_is_test": excluded["dropped_is_test"],
            "dropped_pii_rows": excluded["dropped_pii_rows"],
            "excluded_single_char": len(excluded["excluded_single_char"]),
            "duplicates_merged": excluded["duplicates_merged"],
        },
        "queues": queues,
        "excluded": excluded,
        "guardrails": {
            "auto_publish": False,
            "draft_status_forced": "draft",
            "forbidden_statuses": rules["guardrails"].get("forbidden_statuses") or [],
            "mutates_source_data": False,
            "forbid_raw_pii_in_output": True,
            "requires_human_review": True,
        },
        "limits": list(rules.get("limits") or []),
    }
    return result


def check_guardrails(result: dict) -> list[str]:
    """산출물이 가드레일을 어겼는지 검사(빈 목록이면 통과)."""
    problems: list[str] = []
    if result.get("status") != "draft":
        problems.append(f"top-level status 가 draft 가 아님: {result.get('status')!r}")
    if result.get("auto_publish") is not False:
        problems.append("top-level auto_publish 가 false 가 아님")
    forbidden = set(result.get("guardrails", {}).get("forbidden_statuses") or [])
    for name in CLASSIFICATIONS:
        for item in (result.get("queues") or {}).get(name) or []:
            if name in ACTIONABLE:
                if item.get("status") != "draft":
                    problems.append(f"{item.get('id')}: status 가 draft 가 아님({item.get('status')!r})")
                if item.get("auto_publish") is not False:
                    problems.append(f"{item.get('id')}: auto_publish 가 false 가 아님")
            if item.get("status") in forbidden:
                problems.append(f"{item.get('id')}: 금지 status {item.get('status')!r}")
            if pii_guard.pii_kinds(item.get("term", "")):
                problems.append(f"{item.get('id')}: term 에 PII 패턴이 남음")
    for entry in (result.get("excluded") or {}).get("dropped_pii") or []:
        if pii_guard.pii_kinds(entry.get("masked_term", "")):
            problems.append("excluded.dropped_pii.masked_term 에 PII 패턴이 남음")
    return problems


# --------------------------------------------------------------------------- #
# Markdown 요약
# --------------------------------------------------------------------------- #
def _cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def markdown_summary(result: dict) -> str:
    summary = result["summary"]
    queues = result["queues"]
    rules_label = f"{result['policy']['policy_id']} · rev {result['policy']['revision']}"
    lines: list[str] = []
    lines.append("# 129-A — 0건 검색어 큐레이션 결과 (draft)")
    lines.append("")
    lines.append(f"- 정책: `{rules_label}` · 모드: **{result['policy']['execution_mode']}** · 생성: {result['generated_at']}")
    lines.append(f"- 입력: `{result['input']['file']}` ({result['input']['format']}, {result['input']['rows']}행) · "
                 f"데이터 상태: **{result['input']['data_status']}** (실측 0건 원문 {result['input']['live_zero_result_raw']})")
    lines.append(f"- 인덱스 스냅샷(읽기 전용): 허브 {result['index_snapshot']['counts']['hubs']} · 도구 {result['index_snapshot']['counts']['tools']} · "
                 f"가이드 {result['index_snapshot']['counts']['guides']} · 도구 페이지 {result['index_snapshot']['counts']['tool_pages_published']} · "
                 f"미션 {result['index_snapshot']['counts']['missions_published']}")
    lines.append("- **자동 공개 금지** — 산출 항목은 모두 `status: draft`, `auto_publish: false`. 이 엔진은 어떤 원본 데이터도 수정하지 않는다.")
    lines.append("")
    lines.append("## 1. 요약")
    lines.append("")
    lines.append("| 항목 | 수 |")
    lines.append("|---|---:|")
    lines.append(f"| 입력 행 | {summary['input_rows']} |")
    lines.append(f"| 트리아지 대상 | {summary['triage_rows']} |")
    lines.append(f"| 실행 큐 합계 (alias+faq+guide) | {summary['actionable_total']} |")
    for name in CLASSIFICATIONS:
        lines.append(f"| `{name}` | {summary['by_classification'].get(name, 0)} |")
    lines.append(f"| 제외: is_test | {summary['dropped_is_test']} |")
    lines.append(f"| 제외: PII 마스킹 | {summary['dropped_pii_rows']} |")
    lines.append(f"| 분리: 1자 검색어 | {summary['excluded_single_char']} |")
    lines.append(f"| 통합: 중복 행 | {summary['duplicates_merged']} |")
    lines.append(f"| 폐기: 잘못된 행 | {summary['dropped_invalid']} |")
    lines.append("")
    grades = summary["by_grade_actionable"]
    lines.append("실행 큐 등급 분포: " + " · ".join(f"**{g}** {grades.get(g, 0)}" for g in ("P0", "P1", "P2")))
    lines.append("")
    lines.append("## 2. 실행 큐")
    lines.append("")
    for name, heading in (("alias_add", "2.1 alias_add — 별칭 보강 제안"),
                          ("faq_add", "2.2 faq_add — FAQ 초안 큐"),
                          ("new_guide_draft", "2.3 new_guide_draft — 신규 가이드 초안 큐 (status=draft)")):
        lines.append(f"### {heading}")
        lines.append("")
        items = queues.get(name) or []
        if not items:
            lines.append("_해당 항목 없음_")
            lines.append("")
            continue
        lines.append("| 등급 | 점수 | 검색어 | 허브 | 사유 | 대상·제안 |")
        lines.append("|---|---:|---|---|---|---|")
        for item in items:
            target = item.get("target") or {}
            proposal = item.get("proposal") or {}
            if name == "alias_add":
                detail = f"{target.get('title')} ({target.get('id')}) ← 별칭 `{_cell(item.get('term'))}`"
            elif name == "faq_add":
                detail = f"{target.get('title')} FAQ ← 문항 초안 (답변 {proposal.get('answer_status')})"
            else:
                hold = " · HOLD " + str(proposal.get("hold_reason")) if proposal.get("hold") else ""
                detail = f"초안 슬러그 `{proposal.get('slug_suggestion')}`{hold}"
            lines.append(f"| {item['grade']} | {item['score']:.2f} | `{_cell(item.get('term'))}` | "
                         f"{item.get('hub') or '-'} | {item.get('reason')} | {_cell(detail)} |")
        lines.append("")
    lines.append("### 2.4 ignore_or_out_of_scope — 실행 제외")
    lines.append("")
    reasons = summary.get("ignore_reasons") or {}
    if not reasons:
        lines.append("_해당 항목 없음_")
    else:
        lines.append("| 사유 | 수 |")
        lines.append("|---|---:|")
        for reason, count in sorted(reasons.items()):
            lines.append(f"| `{reason}` | {count} |")
        lines.append("")
        lines.append("| 등급 | 점수 | 검색어 | 허브 | 사유 | 근거 |")
        lines.append("|---|---:|---|---|---|---|")
        for item in queues.get("ignore_or_out_of_scope") or []:
            evidence = ""
            if item.get("covered_by"):
                cb = item["covered_by"]
                evidence = f"이미 해결: {cb.get('title')} ({cb.get('id')})"
            lines.append(f"| {item['grade']} | {item['score']:.2f} | `{_cell(item.get('term'))}` | "
                         f"{item.get('hub') or '-'} | {item.get('reason')} | {_cell(evidence)} |")
    lines.append("")
    lines.append("## 3. 제외·분리 내역")
    lines.append("")
    pii_entries = result["excluded"].get("dropped_pii") or []
    lines.append(f"- is_test 제외: **{summary['dropped_is_test']}행**")
    lines.append(f"- PII 마스킹·제외: **{summary['dropped_pii_rows']}행** — 원문은 출력하지 않음"
                 + ((" · " + ", ".join(f"`{e['masked_term']}` ×{e['rows']}" for e in pii_entries)) if pii_entries else ""))
    single = result["excluded"].get("excluded_single_char") or []
    lines.append(f"- 1자 검색어 분리(트리아지 미포함): **{len(single)}건**"
                 + ((" · " + ", ".join(f"`{_cell(e['term'])}` ×{e['zero_count']}" for e in single[:20])) if single else ""))
    lines.append(f"- 중복 행 통합: **{summary['duplicates_merged']}행** · 잘못된 행 폐기: **{summary['dropped_invalid']}행**")
    lines.append("")
    lines.append("## 4. 가드레일")
    lines.append("")
    lines.append("- `auto_publish: false` · `status: draft` 강제 — 자동 공개·자동 병합 없음")
    lines.append("- 읽기 전용 — `data/apps.json` · `data/guides/*.json` · `data/tool-pages.json` · missions.json · 118-A 초안 무수정")
    lines.append("- PII — `scripts/search_pii_guard.pii_kinds` 검사(80자 절단 전) → 원문 전체를 `[PII:kind]` 로 치환하고 큐 제외")
    lines.append("")
    lines.append("## 5. 한계")
    lines.append("")
    for limit in result.get("limits") or []:
        lines.append(f"- {limit}")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NEXA 129-A 결과 0건 검색어 큐레이션 엔진 (draft 전용·읽기 전용)")
    parser.add_argument("--input", required=True, help="0건 검색어 집계 JSON/CSV 또는 118-A 초안(top20)")
    parser.add_argument("--format", default="auto", choices=("auto", "json", "csv", "draft118a"),
                        help="입력 형식 (기본 auto)")
    parser.add_argument("--rules", default=None, help=f"정책 JSON 경로 (기본 repo/{DEFAULT_RULES_PATH})")
    parser.add_argument("--repo-root", default=None, help="저장소 루트 (기본: 이 스크립트의 상위 폴더)")
    parser.add_argument("--prior-draft", default=None,
                        help=f"참고용 118-A 초안 경로 (기본 repo/{DEFAULT_PRIOR_DRAFT}; 'none' 이면 사용 안 함)")
    parser.add_argument("--out-json", default=None, help="draft 큐 JSON 출력 경로")
    parser.add_argument("--out-md", default=None, help="Markdown 요약 출력 경로")
    parser.add_argument("--as-of", default=None, help="generated_at 고정값 (ISO 8601, 재현용)")
    parser.add_argument("--strict", action="store_true", help="가드레일 위반 시 exit 1")
    parser.add_argument("--quiet", action="store_true", help="표준출력 요약 생략")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = pathlib.Path(args.repo_root).resolve() if args.repo_root else ROOT
    rules_path = pathlib.Path(args.rules) if args.rules else repo_root / DEFAULT_RULES_PATH
    if not rules_path.is_absolute():
        rules_path = repo_root / rules_path
    rules = json.loads(rules_path.read_text(encoding="utf-8"))

    input_path = pathlib.Path(args.input)
    if not input_path.is_absolute():
        input_path = (pathlib.Path.cwd() / input_path) if (pathlib.Path.cwd() / input_path).is_file() else repo_root / input_path

    prior_path: pathlib.Path | None
    if args.prior_draft == "none":
        prior_path = None
    elif args.prior_draft:
        prior_path = pathlib.Path(args.prior_draft)
        if not prior_path.is_absolute():
            prior_path = repo_root / prior_path
    else:
        prior_path = repo_root / DEFAULT_PRIOR_DRAFT
    prior_map = load_prior_draft(prior_path)

    index = load_index(repo_root)
    result = curate(input_path, rules, index, prior_map, fmt=args.format, as_of=args.as_of)
    markdown = markdown_summary(result)

    problems = check_guardrails(result)
    if problems and args.strict:
        for problem in problems:
            print(f"[guardrail] {problem}", file=sys.stderr)
        return 1

    if args.out_json:
        out_json = pathlib.Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.out_md:
        out_md = pathlib.Path(args.out_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(markdown, encoding="utf-8")
    if not args.quiet and not args.out_json and not args.out_md:
        print(markdown)
    elif not args.quiet:
        s = result["summary"]
        print(f"[129a] rows={s['input_rows']} triage={s['triage_rows']} actionable={s['actionable_total']} "
              f"alias={s['by_classification']['alias_add']} faq={s['by_classification']['faq_add']} "
              f"guide={s['by_classification']['new_guide_draft']} ignore={s['by_classification']['ignore_or_out_of_scope']} "
              f"pii={s['dropped_pii_rows']} single_char={s['excluded_single_char']} dup={s['duplicates_merged']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
