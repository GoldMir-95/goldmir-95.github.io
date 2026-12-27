#!/usr/bin/env python3
"""172-A — 신규 게임 허브 1-Click 스캐폴더 (10분 온보딩).

    python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II"
    python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II" --zh "黑帝斯 II"
    python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II" --dry-run
    python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II" --out-dir /tmp/nexa-new-game

1명령으로 만드는 것 (out-dir 기준 · 기본값 = 이 저장소 루트):
  ① data/games/<slug>/ SSOT 템플릿
       - game_meta.json            게임 메타 초안(schema_version 2.0.0 · status upcoming · 3언어 titles)
       - registry_entry.draft.json data/registry.json 에 붙일 항목 + genres/cover 체크리스트 (초안 · 빌드 미사용)
       - SCAFFOLD.md               10분 온보딩 체크리스트
  ② data/games/<slug>/missions_sheet.draft.tsv
       Google Sheets 10열(status·slug·title·aliases·next_action·location_or_requirement·steps·
       game_version·verified_at·source_url) draft TSV 시드 — 115-A `scripts/validate_missions_sheet.py`
       의 SHEET_COLUMNS 와 같은 순서, 같은 셀 직렬화(`aliases` 는 `|`, `steps` 는 `\\n`).
  ③ data/games/<slug>/i18n.draft.json
       ko / en / zh-Hant i18n 키 초안 (data/i18n.json 플랫폼 키 + data/games/<slug>/i18n.json 게임 덮어쓰기 키)
  ④ tests/<slug>/test_<slug>_integrity.py
       기본 무결성 테스트 스캐폴드(unittest · pytest 호환) — 생성물 4종을 검증한다.

안전장치
  · 슬러그 검증: ^[a-z0-9-]+$ (소문자·숫자·하이픈만). 위반 시 exit 2 · 아무것도 쓰지 않는다.
  · 기존 파일 덮어쓰기 차단: 대상 파일이 하나라도 있으면 --force 없이는 exit 2 · 아무것도 쓰지 않는다.
  · --dry-run: 쓸 파일 목록·크기만 출력하고 아무것도 쓰지 않는다(충돌 검사는 동일하게 수행).
  · --out-dir: 기본값은 이 스크립트의 상위 폴더(저장소 루트). 없는 폴더는 만든다.
  · --force: 기존 파일을 덮어쓴다.
  · --date: 초안의 verified_at·updated_at 날짜(YYYY-MM-DD · 기본 오늘 KST).

생성된 것은 전부 **초안**이다. 공식 출처로 확인한 값만 채운 뒤 registry/genres 등록 → 빌드.
종료 코드: 0 성공 · 2 입력 오류/충돌 · 1 예기치 못한 오류.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

try:  # 115-A 10열 정본 — 같은 순서·같은 셀 직렬화를 그대로 쓴다(단일 출처).
    import validate_missions_sheet as _missions
    SHEET_COLUMNS: tuple[str, ...] = tuple(_missions.SHEET_COLUMNS)
    _encode_list = _missions.encode_list
except Exception:  # pragma: no cover - 방어용 사본(115-A 스크립트가 없을 때만)
    _missions = None
    SHEET_COLUMNS = (
        "status", "slug", "title", "aliases", "next_action", "location_or_requirement",
        "steps", "game_version", "verified_at", "source_url",
    )

    def _encode_list(values, sep):  # type: ignore[misc]
        return sep.join(str(v) for v in values)

ROOT = _SCRIPT_DIR.parent
KST = dt.timezone(dt.timedelta(hours=9))

SLUG_RE = re.compile(r"^[a-z0-9-]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LANGUAGES: tuple[str, ...] = ("ko", "en", "zh-Hant")
TASK = "172-A"
# data/registry.json 의 modules 허용값 (scripts/build.py MODULES + 항상 켜지는 home)
ALLOWED_MODULES = ("home", "characters", "calculator", "map")


class ScaffoldError(Exception):
    """입력 오류 · 충돌 — exit 2 로 끝내고 아무 파일도 쓰지 않는다."""


# --------------------------------------------------------------------------- 입력 검증
def validate_slug(slug: str) -> str:
    value = (slug or "").strip()
    if not value or not SLUG_RE.fullmatch(value):
        raise ScaffoldError(
            f"slug {slug!r} 는 ^[a-z0-9-]+$ (소문자·숫자·하이픈만) 이어야 합니다."
        )
    return value


def validate_name(label: str, value: str | None, *, required: bool) -> str | None:
    if value is None:
        if required:
            raise ScaffoldError(f"--{label} 값이 필요합니다.")
        return None
    cleaned = value.strip()
    if required and not cleaned:
        raise ScaffoldError(f"--{label} 값이 비어 있습니다.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ScaffoldError(f"--{label} 에 줄바꿈·제어문자를 넣을 수 없습니다.")
    if len(cleaned) > 120:
        raise ScaffoldError(f"--{label} 이 너무 깁니다(120자 이하).")
    return cleaned


def parse_date(value: str | None) -> str:
    if value is None:
        return dt.datetime.now(KST).date().isoformat()
    if not DATE_RE.fullmatch(value):
        raise ScaffoldError(f"--date {value!r} 는 YYYY-MM-DD 형식이어야 합니다.")
    try:
        dt.date.fromisoformat(value)
    except ValueError as exc:
        raise ScaffoldError(f"--date {value!r} 는 실제 달력 날짜가 아닙니다.") from exc
    return value


# --------------------------------------------------------------------------- 초안 조각
def nav_key(slug: str) -> str:
    """registry 게임의 플랫폼 nav 키 — build.py Game.nav_label 과 같은 규칙(하이픈 제거)."""
    return f"nav.{slug.replace('-', '')}"


def short_key(slug: str) -> str:
    return f"nav.short.{slug}"


def mark_for(slug: str, en: str) -> str:
    for ch in en:
        if ch.isalnum():
            return ch.upper()
    return slug[0].upper()


def _json_text(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build_game_meta(slug: str, ko: str, en: str, zh: str, date_iso: str) -> dict:
    return {
        "schema_version": "2.0.0",
        "updated_at": f"{date_iso}T00:00:00Z",
        "slug": slug,
        "status": "upcoming",
        "states": {"game": "upcoming", "data": "preview"},
        "titles": {"ko": ko, "en": en, "zh-Hant": zh},
        "title_romanized": en,
        "status_label": {
            "ko": "출시 전 · 공식 정보 확인 중",
            "en": "Pre-launch · official info pending",
            "zh-Hant": "上市前 · 官方資訊確認中",
        },
        "developer": "",
        "publisher": "",
        "genres": [],
        "platforms": [],
        "release_date": None,
        "release_date_status": "unconfirmed",
        "release_note": {
            "ko": "공식 출처로 확인되지 않았습니다. 확인된 출시일만 적습니다.",
            "en": "Not confirmed by an official source. Only a confirmed release date is written.",
            "zh-Hant": "尚未經官方來源確認。只填寫已確認的發售日。",
        },
        "tagline": {
            "ko": f"{ko} 한 줄 소개 (초안 — 공식 출처로 교체)",
            "en": f"{en} one-line intro (draft — replace with official wording)",
            "zh-Hant": f"{zh} 一句介紹（草案 — 以官方資料替換）",
        },
        "card": {
            "summary": {
                "ko": "출시 전 · 공식 정보 확인 중",
                "en": "Pre-launch · official info pending",
                "zh-Hant": "上市前 · 官方資訊確認中",
            },
            "cta": {
                "ko": "출시 전 정보 보기",
                "en": "See pre-launch info",
                "zh-Hant": "查看上市前資訊",
            },
        },
        "data_policy": {
            "rule": "공식 확인 사실만 facts 에 넣고, 확인되지 않은 값은 status=unconfirmed 로 남긴다. 샘플 수치는 sample=true 로 표시한다.",
            "sample_label": "샘플/테스트 데이터 (출시 후 자동 갱신 예정)",
        },
        "scaffold": {
            "task": TASK,
            "status": "draft",
            "created_at": date_iso,
            "note": "172-A 스캐폴더 초안이다. 공식 출처로 확인한 값만 채운 뒤 scaffold.status 를 verified 로 바꾼다.",
        },
    }


def build_i18n_draft(slug: str, ko: str, en: str, zh: str, date_iso: str, zh_fallback: bool) -> dict:
    def tri(ko_v: str, en_v: str, zh_v: str) -> dict:
        return {"ko": ko_v, "en": en_v, "zh-Hant": zh_v}

    strings = {
        nav_key(slug): tri(ko, en, zh),
        short_key(slug): tri(ko, en, zh),
        "home.kicker": tri("출시 전 · 공식 정보 확인 중", "Pre-launch · official info pending", "上市前 · 官方資訊確認中"),
        "home.title_name": tri(ko, en, zh),
        "home.title": tri(f"{ko} 공식 정보와 공략", f"{en} official info and guides", f"{zh} 官方資訊與攻略"),
        "home.sub": tri(
            f"{ko}의 출시일·플랫폼·공략을 공식 출처로 확인한 범위만 정리합니다.",
            f"Release date, platforms and guides for {en}, limited to what official sources confirm.",
            f"只整理經官方來源確認的{zh}發售日、平台與攻略。",
        ),
        "meta.game.home.title": tri(f"{ko} 출시일·공략·정보", f"{en} release date, guides and info", f"{zh} 發售日・攻略・資訊"),
        "meta.game.home.desc": tri(
            f"{ko} 출시일·플랫폼·캐릭터·공략을 공식 확인 사실만 정리한 NEXA 허브입니다.",
            f"NEXA hub for {en}: release date, platforms, characters and guides kept to confirmed facts.",
            f"整理{zh}發售日、平台、角色與攻略的 NEXA 樞紐，只收錄已確認的事實。",
        ),
    }
    return {
        "schema_version": "1.0.0",
        "updated_at": date_iso,
        "task": TASK,
        "status": "draft",
        "languages": list(LANGUAGES),
        "zh_fallback": bool(zh_fallback),
        "note": (
            "172-A i18n 키 초안. platform_nav_keys 는 data/i18n.json 의 strings 에, "
            "game_i18n_keys 는 data/games/<slug>/i18n.json 의 strings 에 넣는다(같은 키가 있으면 게임 파일이 이긴다)."
            + (" --zh 미지정이라 zh-Hant 는 en 값으로 임시 채웠다(zh_fallback=true) — 번체 번역으로 교체한다."
               if zh_fallback else "")
        ),
        "placement": {
            "platform_nav_keys": [nav_key(slug), short_key(slug)],
            "game_i18n_keys": [k for k in strings if k not in (nav_key(slug), short_key(slug))],
        },
        "strings": strings,
    }


def build_registry_draft(slug: str, ko: str, en: str) -> dict:
    keywords: list[str] = []
    for kw in (slug, ko, en):
        if kw and kw not in keywords:
            keywords.append(kw)
    return {
        "schema_version": "1.0.0",
        "task": TASK,
        "status": "draft",
        "note": "data/registry.json games[] 에 붙일 초안 · 이 파일은 빌드가 읽지 않는다(빌더는 data/registry.json 만 읽는다).",
        "registry_entry": {
            "slug": slug,
            "status": "upcoming",
            "order": 99,
            "modules": ["home"],
            "data_dir": f"data/games/{slug}",
            "theme": {
                "accent": "#a78bfa",
                "accent_soft": "rgba(167, 139, 250, 0.14)",
                "accent_line": "rgba(167, 139, 250, 0.32)",
                "gradient": "linear-gradient(140deg, #a78bfa, #4c1d95)",
                "mark": mark_for(slug, en),
            },
            "search_keywords": keywords,
        },
        "genres_entry": {
            "where": "data/genres.json — 해당 장르 genres[].games[]",
            "add": {"slug": slug},
            "note": "누락하면 build.py 가 멈춘다(BUGS.md). registry 와 같은 커밋에서 넣는다.",
        },
        "cover": {"path": f"site/static/img/games/{slug}.webp", "size": "720x405"},
        "apps_entry_note": "독립 허브(site/extra/<slug>/index.html)를 따로 만들 때만 data/apps.json 에도 항목을 넣는다.",
    }


def sheet_seed_row(slug: str, ko: str, date_iso: str) -> dict:
    """Google Sheets 10열 draft 시드 1행 (셀 값은 모두 문자열)."""
    steps = [f"TODO: {ko} 첫 단계 — 공식 출처로 확인한 내용으로 교체"]
    return {
        "status": "draft",
        "slug": f"{slug}-first-mission",
        "title": f"[초안] {ko} 첫 공략 제목",
        "aliases": "",
        "next_action": "TODO: 공식 출처로 확인한 첫 행동 한 줄",
        "location_or_requirement": "TODO: 장소 또는 조건",
        "steps": _encode_list(steps, "\n"),
        "game_version": "TODO: 기준 버전/패치",
        "verified_at": date_iso,
        "source_url": "",
    }


def _tsv_cell(value: str) -> str:
    if any(ch in value for ch in ("\t", "\n", "\r")):
        raise ScaffoldError("TSV 셀에 탭·줄바꿈을 넣을 수 없습니다.")
    return value


def build_sheet_tsv(slug: str, ko: str, date_iso: str) -> str:
    row = sheet_seed_row(slug, ko, date_iso)
    header = "\t".join(_tsv_cell(c) for c in SHEET_COLUMNS)
    cells = "\t".join(_tsv_cell(str(row.get(col, ""))) for col in SHEET_COLUMNS)
    return header + "\n" + cells + "\n"


def build_scaffold_md(slug: str, ko: str, en: str, date_iso: str) -> str:
    return f"""# {ko} ({en}) — 신규 게임 허브 10분 온보딩 ({slug})

172-A 스캐폴더가 {date_iso} KST 에 만든 초안입니다. 아래 순서대로 확인·등록하면 허브가 열립니다.
공식 출처로 확인되지 않은 값은 지어내지 말고 비워 두거나 "미확인"으로 남깁니다(AGENTS.md §7).

## 1. 게임 메타 채우기 — `data/games/{slug}/game_meta.json`
- `titles` 3언어 · `tagline` · `card.summary` 의 초안 문구를 공식 표기로 교체
- `developer` · `publisher` · `genres` · `platforms` · `release_date`(+`release_date_status`) 확인값만 기재
- 다 채우면 `scaffold.status` 를 `verified` 로 변경

## 2. 등록 (같은 커밋에서 3파일)
1. `data/registry.json` → `games[]` 에 `registry_entry.draft.json` 의 `registry_entry` 추가
2. `data/genres.json` → 해당 장르 `games[]` 에 `{{"slug": "{slug}"}}` 추가 (누락 시 빌드 중단)
3. 표지 `site/static/img/games/{slug}.webp` (720×405) — 없으면 모노그램으로 대체 노출

## 3. 문구 초안 반영 — `data/games/{slug}/i18n.draft.json`
- `placement.platform_nav_keys` → `data/i18n.json` 의 `strings`
- `placement.game_i18n_keys` → `data/games/{slug}/i18n.json` 의 `strings` (같은 키는 게임 파일이 우선)
- 반영 뒤 `i18n.draft.json` 삭제

## 4. Google Sheets 10열 시트 시드 — `data/games/{slug}/missions_sheet.draft.tsv`
- 헤더 10열: `{"`, `".join(SHEET_COLUMNS)}`
- `시트에 붙여넣기` → 초안 1행(`status=draft`)을 채운 뒤 `status` 를 `published` 로 바꿔 게시
- 정합성 검사: `python3 scripts/validate_missions_sheet.py --path <시트 JSON 경로>`

## 5. 검증
```bash
python3 -m pytest tests/{slug}/ -q
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 tests/run_js_tests.py
```
"""


def build_integrity_test(slug: str, ko: str, en: str) -> str:
    """tests/<slug>/test_<slug>_integrity.py — 생성물 4종을 검증하는 기본 테스트(unittest)."""
    return f'''#!/usr/bin/env python3
"""{ko} ({en}) 게임 허브 무결성 테스트 — 172-A 스캐폴더가 만든 기본 테스트.

    python3 -m pytest tests/{slug}/test_{slug}_integrity.py -v
    python3 tests/{slug}/test_{slug}_integrity.py

검증 대상 (data/games/{slug}/):
  · game_meta.json            slug·3언어 titles·status·states·card.summary
  · i18n.draft.json           모든 키에 ko / en / zh-Hant 값
  · missions_sheet.draft.tsv  Google Sheets 10열 헤더·열 수·draft 행·날짜
  · registry_entry.draft.json data_dir·modules
  · data/registry.json · data/genres.json 등록(등록된 경우에만 강제)
"""
from __future__ import annotations

import csv
import datetime as _dt
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = {slug!r}
GAME_DIR = ROOT / "data" / "games" / SLUG

SLUG_RE = re.compile(r"^[a-z0-9-]+$")
MISSION_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\\d{{4}}-\\d{{2}}-\\d{{2}}$")
LANGS = ("ko", "en", "zh-Hant")
SHEET_COLUMNS = [
    "status", "slug", "title", "aliases", "next_action", "location_or_requirement",
    "steps", "game_version", "verified_at", "source_url",
]
ALLOWED_MODULES = ("home", "characters", "calculator", "map")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class TestGameMeta(unittest.TestCase):
    def setUp(self):
        self.meta = _load_json(GAME_DIR / "game_meta.json")

    def test_slug_and_titles(self):
        self.assertEqual(self.meta.get("slug"), SLUG)
        self.assertTrue(SLUG_RE.fullmatch(SLUG))
        titles = self.meta.get("titles") or {{}}
        for lang in LANGS:
            self.assertIsInstance(titles.get(lang), str)
            self.assertTrue(titles[lang].strip(), f"titles.{{lang}} 이 비어 있습니다")

    def test_status_and_states(self):
        self.assertIn(self.meta.get("status"), ("active", "upcoming"))
        states = self.meta.get("states") or {{}}
        self.assertIn(states.get("game"), ("live", "upcoming", "prereg"))
        self.assertIn(states.get("data"), ("live", "preview"))

    def test_card_and_tagline_three_languages(self):
        for field in ("tagline", "card"):
            self.assertIsInstance(self.meta.get(field), dict, f"{{field}} 누락")
        summary = (self.meta.get("card") or {{}}).get("summary") or {{}}
        for lang in LANGS:
            self.assertTrue(str(summary.get(lang) or "").strip(), f"card.summary.{{lang}} 누락")
            self.assertTrue(str((self.meta.get("tagline") or {{}}).get(lang) or "").strip())

    def test_release_date_is_iso_when_present(self):
        release = self.meta.get("release_date")
        if release is not None:
            _dt.datetime.fromisoformat(str(release).replace("Z", "+00:00"))

    def test_verified_scaffold_has_no_todo(self):
        scaffold = self.meta.get("scaffold") or {{}}
        if scaffold.get("status") == "verified":
            tsv = (GAME_DIR / "missions_sheet.draft.tsv").read_text(encoding="utf-8")
            self.assertNotIn("TODO", tsv, "scaffold.status=verified 인데 시트 초안에 TODO 가 남아 있습니다")
            self.assertNotIn("초안", json.dumps(self.meta.get("tagline") or {{}}, ensure_ascii=False))


class TestI18nDraft(unittest.TestCase):
    def test_every_key_has_three_languages(self):
        data = _load_json(GAME_DIR / "i18n.draft.json")
        self.assertEqual(data.get("languages"), list(LANGS))
        strings = data.get("strings") or {{}}
        self.assertTrue(strings, "strings 가 비어 있습니다")
        for key, value in strings.items():
            self.assertIsInstance(value, dict, key)
            for lang in LANGS:
                self.assertTrue(str(value.get(lang) or "").strip(), f"{{key}}.{{lang}} 누락")
        placement = data.get("placement") or {{}}
        listed = set(placement.get("platform_nav_keys") or []) | set(placement.get("game_i18n_keys") or [])
        self.assertEqual(listed, set(strings), "placement 와 strings 키가 어긋납니다")


class TestSheetSeed(unittest.TestCase):
    def setUp(self):
        text = (GAME_DIR / "missions_sheet.draft.tsv").read_text(encoding="utf-8")
        self.rows = list(csv.reader(text.splitlines(), delimiter="\\t"))

    def test_ten_column_header(self):
        self.assertEqual(self.rows[0], SHEET_COLUMNS)
        self.assertEqual(len(set(SHEET_COLUMNS)), 10)

    def test_every_row_has_ten_cells(self):
        self.assertGreaterEqual(len(self.rows), 2, "헤더 + draft 1행이 필요합니다")
        for idx, row in enumerate(self.rows):
            self.assertEqual(len(row), 10, f"행 {{idx}} 열 수 {{len(row)}}")

    def test_draft_row_values(self):
        header = self.rows[0]
        drafts = [dict(zip(header, r)) for r in self.rows[1:] if dict(zip(header, r)).get("status") == "draft"]
        self.assertTrue(drafts, "status=draft 인 시드 행이 없습니다")
        seen = set()
        for row in drafts:
            self.assertIn(row["status"], ("published", "draft"))
            self.assertRegex(row["slug"], MISSION_SLUG_RE)
            self.assertNotIn(row["slug"], seen, "slug 중복")
            seen.add(row["slug"])
            self.assertTrue(row["title"].strip())
            self.assertRegex(row["verified_at"], DATE_RE)
            _dt.date.fromisoformat(row["verified_at"])
            self.assertTrue(row["steps"].strip())


class TestRegistryDraft(unittest.TestCase):
    def test_registry_draft_entry(self):
        draft = _load_json(GAME_DIR / "registry_entry.draft.json")
        entry = draft.get("registry_entry") or {{}}
        self.assertEqual(entry.get("slug"), SLUG)
        self.assertEqual(entry.get("data_dir"), f"data/games/{{SLUG}}")
        self.assertIn(entry.get("status"), ("active", "upcoming"))
        self.assertIn("home", entry.get("modules") or [])
        for module in entry.get("modules") or []:
            self.assertIn(module, ALLOWED_MODULES)

    def test_registry_and_genres_when_registered(self):
        registry_path = ROOT / "data" / "registry.json"
        genres_path = ROOT / "data" / "genres.json"
        if not registry_path.exists() or not genres_path.exists():
            self.skipTest("registry.json / genres.json 없음 — 스캐폴드 단독 검증")
        registry = _load_json(registry_path)
        games = registry.get("games") or []
        if not any(isinstance(g, dict) and g.get("slug") == SLUG for g in games):
            self.skipTest("아직 data/registry.json 에 등록되지 않았다(등록 후 활성화)")
        entry = next(g for g in games if isinstance(g, dict) and g.get("slug") == SLUG)
        self.assertEqual(entry.get("data_dir"), f"data/games/{{SLUG}}")
        self.assertTrue((ROOT / entry["data_dir"] / "game_meta.json").exists())
        genres = _load_json(genres_path)
        slugs = {{item.get("slug") for group in genres.get("genres", []) for item in group.get("games", []) if isinstance(item, dict)}}
        self.assertIn(SLUG, slugs, "data/genres.json 장르 묶음에 slug 가 없습니다")


if __name__ == "__main__":
    unittest.main()
'''


def build_outputs(slug: str, ko: str, en: str, zh: str, zh_fallback: bool, date_iso: str) -> dict[str, str]:
    """상대 경로 → 파일 텍스트(문자열). 순수 함수 — 파일시스템을 건드리지 않는다."""
    base = f"data/games/{slug}"
    return {
        f"{base}/game_meta.json": _json_text(build_game_meta(slug, ko, en, zh, date_iso)),
        f"{base}/i18n.draft.json": _json_text(build_i18n_draft(slug, ko, en, zh, date_iso, zh_fallback)),
        f"{base}/registry_entry.draft.json": _json_text(build_registry_draft(slug, ko, en)),
        f"{base}/missions_sheet.draft.tsv": build_sheet_tsv(slug, ko, date_iso),
        f"{base}/SCAFFOLD.md": build_scaffold_md(slug, ko, en, date_iso),
        f"tests/{slug}/test_{slug}_integrity.py": build_integrity_test(slug, ko, en),
    }


# --------------------------------------------------------------------------- 쓰기
def plan_files(out_dir: Path, outputs: dict[str, str], force: bool) -> tuple[list[tuple[Path, str]], list[Path]]:
    targets: list[tuple[Path, str]] = []
    conflicts: list[Path] = []
    for rel, text in outputs.items():
        path = out_dir / rel
        if path.exists() and not force:
            conflicts.append(path)
        targets.append((path, text))
    return targets, conflicts


def write_files(targets: list[tuple[Path, str]]) -> list[Path]:
    written: list[Path] = []
    for path, text in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="scaffold_new_game_hub.py",
        description="172-A — 신규 게임 허브 1-Click 스캐폴더 (game_meta · 10열 시트 TSV · i18n 초안 · 무결성 테스트)",
    )
    parser.add_argument("--slug", required=True, help="게임 slug (^[a-z0-9-]+$, 예: hades-2)")
    parser.add_argument("--ko", required=True, help="한국어 게임 이름")
    parser.add_argument("--en", required=True, help="영어 게임 이름")
    parser.add_argument("--zh", default=None, help="번체 중국어 게임 이름(선택 · 없으면 en 값으로 임시 채움)")
    parser.add_argument("--out-dir", default=str(ROOT), help="출력 루트(기본: 이 저장소 루트)")
    parser.add_argument("--dry-run", action="store_true", help="쓸 파일 목록만 출력하고 아무것도 쓰지 않는다")
    parser.add_argument("--force", action="store_true", help="기존 파일 덮어쓰기 허용")
    parser.add_argument("--date", default=None, help="초안 날짜 YYYY-MM-DD (기본: 오늘 KST)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        slug = validate_slug(args.slug)
        ko = validate_name("ko", args.ko, required=True) or ""
        en = validate_name("en", args.en, required=True) or ""
        zh_raw = validate_name("zh", args.zh, required=False)
        zh_fallback = not bool(zh_raw)
        zh = zh_raw or en
        date_iso = parse_date(args.date)
        out_dir = Path(args.out_dir).expanduser().resolve()
        outputs = build_outputs(slug, ko, en, zh, zh_fallback, date_iso)
        targets, conflicts = plan_files(out_dir, outputs, args.force)
    except ScaffoldError as exc:
        print(f"[scaffold] error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"[scaffold] error: {exc}", file=sys.stderr)
        return 1

    if conflicts:
        print(f"[scaffold] error: 기존 파일 {len(conflicts)}개가 있어 덮어쓰지 않습니다 (--force 로 허용):", file=sys.stderr)
        for path in conflicts:
            print(f"  - {path}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(f"[scaffold] dry-run — slug={slug} · out-dir={out_dir} · 파일 {len(targets)}개 (쓰지 않음)")
        for path, text in targets:
            print(f"  would write {path} ({len(text.encode('utf-8'))} bytes)")
        return 0

    try:
        written = write_files(targets)
    except OSError as exc:
        print(f"[scaffold] error: {exc}", file=sys.stderr)
        return 1

    print(f"[scaffold] created {len(written)} files for '{slug}' under {out_dir}")
    for path in written:
        print(f"  + {path}")
    if zh_fallback:
        print("[scaffold] note: --zh 미지정 — zh-Hant 를 en 값으로 채웠습니다(zh_fallback=true). 번체 번역으로 교체하세요.")
    print(f"[scaffold] next: python3 -m pytest tests/{slug}/ -q && python3 scripts/build.py --clean && python3 scripts/check_build.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
