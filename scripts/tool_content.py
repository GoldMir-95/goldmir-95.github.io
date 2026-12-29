#!/usr/bin/env python3
"""094-B: 독립 도구 페이지 본문 렌더러 (content 인터페이스).

data/tool-pages.json 의 content.renderer 가 가리키는 렌더러가, 빌드 시점에
허브 원본의 JSON 블록(tft-data / genshin-data / pkm-data)만 읽어 초기 HTML
표·예시·계산기 마크업과 인페이지 계산용 축소 데이터를 생성합니다.
선언이나 이 모듈에 아이템·반응·상성 데이터를 다시 적지 않습니다.
원본이 깨지면 ToolContentError 로 빌드를 멈춥니다(빈 표를 조용히 내보내지 않음).
"""
from __future__ import annotations

import html
import json
import re


class ToolContentError(ValueError):
    pass


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def extract_json_block(hub_html: str, block: str, label: str) -> dict:
    m = re.search(
        r'<script[^>]*\bid="' + re.escape(block) + r'"[^>]*>(.*?)</script>',
        hub_html, re.S)
    if not m:
        raise ToolContentError(f"{label}: id=\"{block}\" JSON 블록이 없습니다.")
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError as exc:
        raise ToolContentError(f"{label}: {block} JSON 파싱 오류: {exc}") from exc
    if not isinstance(data, dict):
        raise ToolContentError(f"{label}: {block} 은 객체여야 합니다.")
    return data


def embed_json(element_id: str, payload) -> str:
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # JSON-in-HTML: </script> 조기 종료와 <!-- 를 막습니다.
    text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f'<script type="application/json" id="{esc(element_id)}">{text}</script>'


def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise ToolContentError(msg)


# 208-A: 표시 문구의 독립 단어 NEXA 를 config.json site_name 으로 치환합니다.
# NEXA_CODES · nexa:* · nexa-*.png 같은 내부 식별자는 단어 경계 규칙으로 건드리지 않습니다.
_BRAND_WORD_RE = re.compile(r"(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])")


def brandify(value, site_name: str = "NEXA"):
    """표시용 독립 단어 NEXA 를 사이트명으로 바꿉니다(site_name 이 NEXA 면 무변경).

    문자열·목록·사전을 재귀 처리합니다(빌드의 build.brandify 와 같은 규칙).
    """
    if not site_name or site_name == "NEXA":
        return value
    if isinstance(value, str):
        return _BRAND_WORD_RE.sub(site_name, value)
    if isinstance(value, list):
        return [brandify(v, site_name) for v in value]
    if isinstance(value, dict):
        return {k: brandify(v, site_name) for k, v in value.items()}
    return value


# --------------------------------------------------------------------- TFT

def parse_tft_icons(hub_html: str, label: str) -> dict:
    """허브 itemImages 매핑과 아이콘 CDN 버전을 원본에서 읽습니다(수기 복제 금지)."""
    m = re.search(r"var itemImages = \{(.*?)\};", hub_html, re.S)
    _need(bool(m), f"{label}: itemImages 매핑을 찾지 못했습니다.")
    icons = dict(re.findall(r'"([^"]+)":\s*"([A-Za-z0-9_]+)"', m.group(1)))
    v = re.search(r"ddragon\.leagueoflegends\.com/cdn/([0-9.]+)/img/tft-item/", hub_html)
    _need(bool(v), f"{label}: 아이템 아이콘 CDN 버전을 찾지 못했습니다.")
    return {"version": v.group(1), "map": icons}


def tft_usage(data: dict, label: str) -> dict:
    # 세트 순회 순서는 빌드마다 달라(PYTHONHASHSEED) dist JSON 키 순서가 흔들리므로 원본 순서를 유지합니다.
    names = list(dict.fromkeys(it["n"] for it in data["items"]))
    usage = {name: {"units": 0, "decks": 0, "examples": []} for name in names}
    for deck in data.get("decks") or []:
        seen_in_deck: set[str] = set()
        for unit in deck.get("units") or []:
            # 유닛 수 정의: 한 유닛이 같은 완성템을 2개 들어도 1곳으로 셉니다(칸 수와 구분).
            for name in dict.fromkeys(unit.get("items") or []):
                _need(name in names,
                      f"{label}: 덱 {deck.get('name')} 이(가) 없는 완성템 {name!r} 을 참조합니다.")
                usage[name]["units"] += 1
                seen_in_deck.add(name)
                if len(usage[name]["examples"]) < 4:
                    usage[name]["examples"].append(
                        {"unit": unit.get("n", ""), "deck": deck.get("name", ""),
                         "deck_id": deck.get("id", "")})
            for name in unit.get("itemAlt") or []:
                _need(name in names,
                      f"{label}: 덱 {deck.get('name')} 대체템 {name!r} 이 완성템에 없습니다.")
        for name in seen_in_deck:
            usage[name]["decks"] += 1
    return usage


def validate_tft(data: dict, icons: dict, label: str) -> dict:
    comps = data.get("components") or []
    items = data.get("items") or []
    _need(comps and items, f"{label}: components/items 가 비었습니다.")
    keys = [c.get("k") for c in comps]
    _need(len(keys) == len(set(keys)) and all(keys), f"{label}: 재료 키가 중복/빈 값입니다.")
    key_set = set(keys)
    pairs = set()
    for it in items:
        _need(it.get("a") in key_set and it.get("b") in key_set,
              f"{label}: 완성템 {it.get('n')!r} 의 재료 키가 재료 목록에 없습니다.")
        _need(bool(str(it.get("e") or "").strip()) and bool(str(it.get("why") or "").strip()),
              f"{label}: 완성템 {it.get('n')!r} 의 효과/이유가 비었습니다.")
        pairs.add(tuple(sorted((it["a"], it["b"]))))
    n = len(comps)
    _need(len(items) == n * (n + 1) // 2 and len(pairs) == len(items),
          f"{label}: 재료 {n}종 조합 {n * (n + 1) // 2}개와 완성템 {len(items)}개가 맞지 않습니다(중복/누락).")
    names = [it["n"] for it in items]
    _need(len(names) == len(set(names)), f"{label}: 완성템 이름이 중복됩니다.")
    icon_names = set((icons.get("map") or {}).keys())
    expect = {c["n"] for c in comps} | set(names)
    _need(icon_names == expect,
          f"{label}: 아이콘 매핑이 재료+완성템과 다릅니다(누락 {sorted(expect - icon_names)}, "
          f"잉여 {sorted(icon_names - expect)}).")
    return {"components": comps, "items": items, "usage": tft_usage(data, label)}


def _tft_icon(icons: dict, name: str) -> str:
    file = (icons.get("map") or {}).get(name)
    if not file:
        return ""
    src = (f"https://ddragon.leagueoflegends.com/cdn/{icons['version']}"
           f"/img/tft-item/{file}.png")
    return (f'<img class="tc-ico" src="{esc(src)}" alt="" width="28" height="28" '
            f'loading="lazy" decoding="async">')


def _tft_usage_text(u: dict) -> str:
    if not u["units"]:
        return "현재 메타 덱 사용 없음"
    return f"메타 덱 유닛 {u['units']}곳 · {u['decks']}개 덱"


def render_tft(data: dict, icons: dict, *, hub_href: str, label: str) -> str:
    v = validate_tft(data, icons, label)
    comps, items, usage = v["components"], v["items"], v["usage"]
    by_pair = {tuple(sorted((it["a"], it["b"]))): it for it in items}
    comp_name = {c["k"]: c["n"] for c in comps}
    patch = data.get("patch") or {}
    # 대표 예시: 선언 lede 와 같은 곡궁+지팡이. 없으면 첫 조합으로 대체하지 않고 중단.
    example = by_pair.get(tuple(sorted(("bow", "rod"))))
    _need(example is not None, f"{label}: 대표 예시(bow+rod) 조합이 없습니다.")

    def comp_buttons(side: str, selected: str) -> str:
        return "".join(
            f'<button type="button" class="tc-pick" data-tc-tft-side="{side}" '
            f'data-key="{esc(c["k"])}" aria-pressed="{"true" if c["k"] == selected else "false"}">'
            f'{_tft_icon(icons, c["n"])}<span>{esc(c["n"])}</span>'
            f'<small>{esc(c.get("stat", ""))}</small></button>'
            for c in comps)

    ex_usage = usage[example["n"]]
    ex_examples = " · ".join(
        f'{esc(e["unit"])}({esc(e["deck"])})' for e in ex_usage["examples"])
    matrix_rows = []
    for row in comps:
        cells = [f'<th scope="row">{esc(row["n"])}</th>']
        for col in comps:
            it = by_pair[tuple(sorted((row["k"], col["k"])))]
            cells.append(
                f'<td data-tc-matrix-cell="{esc(row["k"])}+{esc(col["k"])}">'
                f'<a href="#item-{esc(it["i"])}">{esc(it["n"])}</a></td>')
        matrix_rows.append("<tr>" + "".join(cells) + "</tr>")
    detail_rows = []
    for it in items:
        u = usage[it["n"]]
        detail_rows.append(
            f'<tr id="item-{esc(it["i"])}" data-tc-item-row="{esc(it["i"])}">'
            f'<td>{_tft_icon(icons, comp_name[it["a"]])}{esc(comp_name[it["a"]])} + '
            f'{_tft_icon(icons, comp_name[it["b"]])}{esc(comp_name[it["b"]])}</td>'
            f'<td><strong>{_tft_icon(icons, it["n"])}{esc(it["n"])}</strong></td>'
            f'<td>{esc(it["e"])}</td><td>{esc(it["why"])}</td>'
            f'<td>{esc(_tft_usage_text(u))}</td></tr>')
    inv_rows = "".join(
        f'<div class="tc-stepper"><span>{_tft_icon(icons, c["n"])}{esc(c["n"])}</span>'
        f'<button type="button" data-tc-inv-dec="{esc(c["k"])}" aria-label="{esc(c["n"])} 줄이기">−</button>'
        f'<output data-tc-inv-count="{esc(c["k"])}">0</output>'
        f'<button type="button" data-tc-inv-inc="{esc(c["k"])}" aria-label="{esc(c["n"])} 늘리기">+</button></div>'
        for c in comps)
    payload = {"patch": patch, "components": comps, "items": items,
               "usage": usage, "icons": icons, "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="tft-item-combiner">
  <div class="nx-cb">
    <p class="tc-meta">패치 {esc(patch.get("currentVersion", ""))} · 재료 {len(comps)}종 · 완성템 {len(items)}종 · {esc(patch.get("checked", ""))} 확인 · 메타 덱 {len(data.get("decks") or [])}종 기준</p>
    <h2>조합 계산기</h2>
    <p class="tc-note">재료 2개를 고르면 이 페이지에서 바로 완성템·효과·사용처를 계산합니다. 같은 재료를 다시 누르면 그쪽만 해제됩니다.</p>
    <div class="tc-calc" id="calc">
      <div><h3>재료 1</h3><div class="tc-picks" role="group" aria-label="재료 1 선택">{comp_buttons("a", "bow")}</div></div>
      <div><h3>재료 2</h3><div class="tc-picks" role="group" aria-label="재료 2 선택">{comp_buttons("b", "rod")}</div></div>
      <div class="tc-result" data-tc-tft-result aria-live="polite">
        <p class="tc-answer"><strong>{esc(comp_name["bow"])} + {esc(comp_name["rod"])} = {_tft_icon(icons, example["n"])}{esc(example["n"])}</strong></p>
        <p>{esc(example["e"])}</p><p class="tc-note">{esc(example["why"])}</p>
        <p class="tc-note">{esc(_tft_usage_text(ex_usage))}{(" — " + ex_examples) if ex_examples else ""}</p>
      </div>
      <p><button type="button" class="tc-btn" data-tc-tft-reset>선택 초기화</button>
      <button type="button" class="tc-btn" data-tc-tft-share>조합 링크 복사</button></p>
    </div>
    <h2 id="matrix">조합표 {len(comps)}×{len(comps)}</h2>
    <div class="tc-scroll"><table class="tc-table tc-matrix" data-tc-matrix="{len(comps) * len(comps)}">
      <caption>행·열은 재료, 칸은 완성템입니다. 칸을 누르면 상세표로 이동하고, 계산이 켜져 있으면 계산기에 담깁니다.</caption>
      <thead><tr><th scope="col">재료</th>{''.join(f'<th scope="col">{esc(c["n"])}</th>' for c in comps)}</tr></thead>
      <tbody>{''.join(matrix_rows)}</tbody></table></div>
    <h2 id="items">완성템 {len(items)}종 상세</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-item-rows="{len(items)}">
      <caption>재료 조합·효과·쓰는 이유·현재 메타 덱 사용처(유닛 수와 덱 수)입니다.</caption>
      <thead><tr><th scope="col">재료</th><th scope="col">완성템</th><th scope="col">효과</th><th scope="col">왜 쓰나</th><th scope="col">메타 사용처</th></tr></thead>
      <tbody>{''.join(detail_rows)}</tbody></table></div>
    <h2 id="inventory">보유 재료로 만들 수 있는 템</h2>
    <p class="tc-note">예: 곡궁 1 · 연습용 장갑 1 → 최후의 속삭임. 개수를 바꾸면 만들 수 있는 완성템과 “하나만 더 있으면” 목록을 이 페이지에서 계산합니다. 개수는 허브와 같은 저장 키를 씁니다.</p>
    <div class="tc-inv">{inv_rows}</div>
    <div class="tc-result" data-tc-inv-result aria-live="polite"><p class="tc-note">보유 재료를 넣으면 결과가 여기에 나옵니다.</p></div>
    <p><button type="button" class="tc-btn" data-tc-inv-reset>보유 개수 초기화</button></p>
    <p class="tc-note">범위: 세트 크래프트 조합 {len(items)}종만 다룹니다. 상징·유물·찬란 등 비조합 아이템은 이 표에 없습니다. 사용처는 현재 메타 덱 {len(data.get("decks") or [])}종의 코어 아이템 기준입니다.</p>
  </div>
  {embed_json("tft-combiner-data", payload)}
</section>"""


# ------------------------------------------------------------------ 원신

GENSHIN_KINDS = ("증폭", "격화", "격변", "상태")


def validate_genshin(data: dict, label: str) -> dict:
    elements = data.get("elements") or {}
    order = data.get("element_order") or []
    _need(len(elements) == 7 and sorted(order) == sorted(elements),
          f"{label}: 원소 7종과 element_order 가 맞지 않습니다.")
    reactions = data.get("reactions") or []
    _need(reactions, f"{label}: reactions 가 비었습니다.")
    ids = [r.get("id") for r in reactions]
    _need(len(ids) == len(set(ids)) and all(ids), f"{label}: 반응 id 중복/빈 값입니다.")
    for r in reactions:
        _need(r.get("kind") in GENSHIN_KINDS, f"{label}: 반응 {r.get('name')} 종류가 잘못됐습니다.")
        _need(all(el in elements for el in r.get("els") or []),
              f"{label}: 반응 {r.get('name')} 원소가 잘못됐습니다.")
        for field in ("requires", "counterparts"):
            _need(all(el in elements for el in r.get(field) or []),
                  f"{label}: 반응 {r.get('name')} {field} 원소가 잘못됐습니다.")
        if r["kind"] == "증폭":
            _need(len(r.get("orders") or []) == 2
                  and all(isinstance(o.get("mult"), (int, float)) for o in r["orders"])
                  and all(o.get("aura") in elements and o.get("trigger") in elements
                          for o in r["orders"]),
                  f"{label}: 증폭 반응 {r.get('name')} orders(부착→공격·배율)가 필요합니다.")
        elif r["kind"] in ("격화", "격변"):
            _need(isinstance(r.get("coef"), (int, float)),
                  f"{label}: {r['kind']} 반응 {r.get('name')} coef 가 필요합니다.")
        else:
            _need("coef" not in r and "orders" not in r,
                  f"{label}: 상태 반응 {r.get('name')} 에는 배율/계수가 없어야 합니다.")
    resonance = data.get("resonance") or []
    _need(len(resonance) == 8, f"{label}: 원소 공명은 8종이어야 합니다(지금 {len(resonance)}).")
    _need(bool(data.get("lunar_stellar")), f"{label}: lunar_stellar 가 비었습니다.")
    em = data.get("em_bonus") or {}
    for key in ("amplifying", "transformative", "catalytic"):
        spec = em.get(key) or {}
        _need(isinstance(spec.get("coef"), (int, float))
              and isinstance(spec.get("denom"), (int, float)),
              f"{label}: em_bonus.{key} coef/denom 이 필요합니다.")
    return {"elements": elements, "order": order, "reactions": reactions,
            "resonance": resonance, "lunar": data["lunar_stellar"], "em": em}


def genshin_possible(data: dict, present: set) -> list:
    out = []
    for r in data["reactions"]:
        if not set(r.get("requires") or []) <= present:
            continue
        els = r.get("els") or []
        if len(els) == 2:
            if set(els) <= present:
                out.append(r)
        elif els and els[0] in present and set(r.get("counterparts") or []) & present:
            out.append(r)
    return out


def genshin_resonance(data: dict, party: list) -> list:
    if len(party) != 4:
        return []
    counts = {el: party.count(el) for el in set(party)}
    active = [r for r in data["resonance"] if r.get("el") and counts.get(r["el"], 0) >= 2]
    if not active and len(counts) == 4:
        active = [r for r in data["resonance"] if not r.get("el")]
    return active


def _fmt_num(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text or "0"


def render_genshin(data: dict, *, hub_href: str, label: str) -> str:
    v = validate_genshin(data, label)
    elements, order, reactions = v["elements"], v["order"], v["reactions"]
    meta = data.get("meta") or {}
    em = v["em"]

    def el_name(key: str) -> str:
        return elements.get(key, key)

    def combo_text(r: dict) -> str:
        els = r.get("els") or []
        if r.get("counterparts"):
            return (f'{el_name(els[0])} + '
                    + "·".join(el_name(k) for k in r["counterparts"]))
        return " + ".join(el_name(k) for k in els)

    def value_text(r: dict) -> str:
        if r["kind"] == "증폭":
            return " · ".join(
                f'{el_name(o["aura"])} 부착→{el_name(o["trigger"])} {_fmt_num(o["mult"])}배'
                for o in r["orders"])
        if r["kind"] == "상태":
            return "배율 없음"
        return f'계수 {_fmt_num(r["coef"])}'

    quick_rows = "".join(
        f'<tr data-tc-quick-row="{esc(r["id"])}"><td>{esc(el_name(o["aura"]))}</td>'
        f'<td>{esc(el_name(o["trigger"]))}</td><td><strong>{esc(r["name"])}</strong></td>'
        f'<td>{_fmt_num(o["mult"])}배</td></tr>'
        for r in reactions if r["kind"] == "증폭" for o in r["orders"])
    kind_sections = []
    kind_notes = {
        "증폭": "반응을 일으킨 타격 피해에 배율이 곱해집니다. 부착 순서가 바뀌면 배율도 바뀝니다.",
        "격화": "타격 배율이 아닙니다. 피해 계수에 레벨·원소 마스터리 고정 피해가 합연산됩니다. 촉진·발산은 활성 상태의 적에게 번개/풀을 붙이는 쪽으로 갈리는 대안이라 동시에 발동하지 않습니다.",
        "격변": "타격 배율이 아닙니다. 레벨 계수와 원소 마스터리로 정해지는 별도 피해입니다(치명타 없음·방어 무시·내성 적용).",
        "상태": "피해 반응이 아니라 상태/보호막 계열이라 배율이 없습니다.",
    }
    for kind in GENSHIN_KINDS:
        rows = "".join(
            f'<tr data-tc-reaction-row="{esc(r["id"])}"><td><strong>{esc(r["name"])}</strong></td>'
            f'<td>{esc(combo_text(r))}</td><td>{esc(value_text(r))}</td>'
            f'<td>{esc(r.get("requires_note") or "")}{" " if r.get("requires_note") else ""}{esc(r.get("desc", ""))}</td></tr>'
            for r in reactions if r["kind"] == kind)
        kind_sections.append(
            f'<h3>{kind} 반응</h3><p class="tc-note">{esc(kind_notes[kind])}</p>'
            f'<div class="tc-scroll"><table class="tc-table"><caption>{kind} 반응 표</caption>'
            f'<thead><tr><th scope="col">반응</th><th scope="col">원소 조합</th>'
            f'<th scope="col">배율·계수</th><th scope="col">설명·전제</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')
    lunar_rows = "".join(
        f'<tr data-tc-lunar-row="{esc(x["name"])}"><td><strong>{esc(x["name"])}</strong></td>'
        f'<td>{esc(x.get("base", ""))}</td><td>{esc(x.get("desc", ""))}</td></tr>'
        for x in v["lunar"])
    resonance_rows = "".join(
        f'<tr data-tc-resonance-row="{esc(r["name"])}"><td><strong>{esc(r["name"])}</strong></td>'
        f'<td>{esc(r.get("cond", ""))}</td><td>{esc(r.get("eff", ""))}</td></tr>'
        for r in v["resonance"])
    # 대표 예시(사전 렌더링): 물 부착→불 증발, EM 200, 기본 피해 10,000.
    amp = em["amplifying"]
    bonus = amp["coef"] * 200 / (200 + amp["denom"])
    ex_mult = next(o["mult"] for r in reactions if r["id"] == "vaporize"
                   for o in r["orders"] if o["aura"] == "hydro" and o["trigger"] == "pyro")
    ex_final = 10000 * ex_mult * (1 + bonus)
    party = ["pyro", "pyro", "hydro", "anemo"]
    party_res = genshin_resonance(v, party)
    party_rx = genshin_possible(v, set(party))

    def el_options(selected: str, *, empty: bool = False) -> str:
        opts = '<option value="">없음</option>' if empty else ""
        return opts + "".join(
            f'<option value="{esc(k)}"{" selected" if k == selected else ""}>{esc(el_name(k))}</option>'
            for k in order)

    party_selects = "".join(
        f'<label>{i + 1}번 원소 <select data-tc-party="{i}">{el_options(el, empty=True)}</select></label>'
        for i, el in enumerate(party))
    payload = {"elements": elements, "element_order": order, "reactions": reactions,
               "resonance": v["resonance"], "lunar_stellar": v["lunar"],
               "em_bonus": em, "meta": meta, "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="genshin-reactions">
  <div class="nx-cb">
    <p class="tc-meta">반응 {len(reactions)}종 · 공명 {len(v["resonance"])}종 · 달빛·별빛 {len(v["lunar"])}종 · {esc(meta.get("verified_at", ""))} 확인 · {esc(meta.get("note", ""))}</p>
    <h2>빠른 답 — 증폭 반응 순서표</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-quick-rows="4">
      <caption>부착 원소와 공격 원소의 순서를 바꾸면 배율이 바뀝니다.</caption>
      <thead><tr><th scope="col">부착 원소</th><th scope="col">공격 원소</th><th scope="col">반응</th><th scope="col">배율</th></tr></thead>
      <tbody>{quick_rows}</tbody></table></div>
    <h2>반응 계산기</h2>
    <p class="tc-note">부착·공격 원소와 원소 마스터리(EM)를 넣으면 이 페이지에서 반응과 보너스를 계산합니다. 성유물 등 반응 피해 보너스는 포함하지 않습니다.</p>
    <div class="tc-form">
      <label>부착 원소 <select data-tc-aura>{el_options("hydro")}</select></label>
      <label>공격 원소 <select data-tc-trigger>{el_options("pyro")}</select></label>
      <label>원소 마스터리 <input type="number" data-tc-em value="200" min="0" max="3000" step="1"></label>
      <label>반응 전 타격 피해 <input type="number" data-tc-base value="10000" min="0" step="100"></label>
    </div>
    <div class="tc-result" data-tc-genshin-result aria-live="polite">
      <p class="tc-answer"><strong>물 부착 → 불 공격 = 증발 {_fmt_num(ex_mult)}배</strong></p>
      <p>EM 200 증폭 보너스 +{bonus * 100:.2f}% ({esc(amp.get("label", ""))} = {bonus:.4f})를 적용하면
      {_fmt_num(ex_mult)} × {_fmt_num(1 + bonus)} ≈ {_fmt_num(ex_mult * (1 + bonus))}배,
      기본 피해 10,000 기준 약 {ex_final:,.0f}입니다.</p>
    </div>
    <h2>파티 원소로 반응·공명 확인</h2>
    <p class="tc-note">예시: 불·불·물·바람(향릉·베넷·행추·카즈하 구성) → 공명 열정의 불, 가능한 반응 증발·확산. 공명은 4인 파티에서만 발동합니다. 캐릭터별 파티 빌더는 허브에서 이어서 쓸 수 있습니다.</p>
    <div class="tc-form">{party_selects}</div>
    <div class="tc-result" data-tc-party-result aria-live="polite">
      <p class="tc-answer"><strong>공명: {esc(" + ".join(r["name"] for r in party_res) or "없음")}</strong></p>
      <p>가능한 반응: {esc(" · ".join(r["name"] for r in party_rx) or "없음")}</p>
    </div>
    <h2>반응표 {len(reactions)}종</h2>
    {''.join(kind_sections)}
    <h2>달빛·별빛 반응 {len(v["lunar"])}종</h2>
    <p class="tc-note">전환 특성을 가진 캐릭터가 파티에 있어야 발동합니다. 원소 조합만으로는 켜지지 않으며, 위 파티 계산은 달빛·별빛 전환을 계산하지 않습니다.</p>
    <div class="tc-scroll"><table class="tc-table" data-tc-lunar-rows="{len(v["lunar"])}">
      <caption>달빛·별빛 전환 반응</caption>
      <thead><tr><th scope="col">반응</th><th scope="col">전환 대상</th><th scope="col">핵심</th></tr></thead>
      <tbody>{lunar_rows}</tbody></table></div>
    <h2>원소 공명 {len(v["resonance"])}종</h2>
    <p class="tc-note">4인 전용입니다. 서로 다른 공명은 동시에 발동할 수 있고(예: 불 2 + 얼음 2), 4원소가 모두 다르면 뒤엉킨 수호가 켜집니다.</p>
    <div class="tc-scroll"><table class="tc-table" data-tc-resonance-rows="{len(v["resonance"])}">
      <caption>원소 공명 조건과 효과</caption>
      <thead><tr><th scope="col">공명</th><th scope="col">조건</th><th scope="col">효과</th></tr></thead>
      <tbody>{resonance_rows}</tbody></table></div>
    <h2>원소 마스터리 보너스 공식</h2>
    <ul class="tc-list">
      <li>증폭: {esc(em["amplifying"].get("label", ""))} — 분수값이 곧 비율입니다(EM 200이면 +{bonus * 100:.2f}%).</li>
      <li>격변·확산: {esc(em["transformative"].get("label", ""))}</li>
      <li>격화: {esc(em["catalytic"].get("label", ""))}</li>
    </ul>
    <p class="tc-note">격변·격화의 절대 피해는 레벨 계수표가 원본에 없어 만들지 않습니다. 계수 비교와 EM 보너스까지만 계산합니다.</p>
  </div>
  {embed_json("genshin-reactions-data", payload)}
</section>"""


# ---------------------------------------------------------------- 포켓몬

def validate_pokemon(data: dict, label: str) -> dict:
    types = data.get("types") or []
    chart = data.get("chart") or {}
    names = [t.get("ko") for t in types]
    _need(len(names) == 18 and len(set(names)) == 18 and all(names),
          f"{label}: 타입은 18종이어야 합니다(지금 {len(names)}).")
    for t in types:
        _need(bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", str(t.get("color") or ""))),
              f"{label}: 타입 {t.get('ko')} 색상 형식이 잘못됐습니다.")
    _need(set(chart) == set(names), f"{label}: chart 방어 행이 타입 18종과 다릅니다.")
    for defense, row in chart.items():
        _need(set(row) == set(names), f"{label}: chart[{defense}] 공격 열이 타입 18종과 다릅니다.")
        _need(all(v in (0, 0.5, 1, 2) for v in row.values()),
              f"{label}: chart[{defense}] 배율은 0/0.5/1/2 만 허용합니다.")
    return {"types": types, "names": names, "chart": chart}


def pokemon_buckets(chart: dict, names: list, defense: list) -> dict:
    buckets: dict[float, list] = {4: [], 2: [], 1: [], 0.5: [], 0.25: [], 0: []}
    for atk in names:
        mult = 1.0
        for d in defense:
            mult *= chart[d][atk]
        buckets[mult].append(atk)
    return buckets


def pokemon_offense(chart: dict, names: list, stab: list) -> dict:
    strong, blocked = [], []
    for defense in names:
        best = max(chart[defense][s] for s in stab)
        if best >= 2:
            strong.append(defense)
        elif best <= 0.5:
            blocked.append(defense)
    return {"strong": strong, "blocked": blocked}


_MULT_LABEL = {4: "×4", 2: "×2", 1: "×1", 0.5: "×½", 0.25: "×¼", 0: "×0"}


def _bucket_html(buckets: dict) -> str:
    return "".join(
        f'<li><strong>{_MULT_LABEL[m]}</strong> {esc("·".join(buckets[m]) or "없음")}</li>'
        for m in (4, 2, 1, 0.5, 0.25, 0))


def render_pokemon(data: dict, *, hub_href: str, label: str) -> str:
    v = validate_pokemon(data, label)
    types, names, chart = v["types"], v["names"], v["chart"]
    color = {t["ko"]: t["color"] for t in types}

    def chip(name: str) -> str:
        return (f'<span class="tc-type" style="--tc-type:{esc(color[name])}">{esc(name)}</span>')

    def example(defense: list, note: str) -> str:
        buckets = pokemon_buckets(chart, names, defense)
        return (f'<div class="tc-example"><h3>{"·".join(map(esc, defense))} 방어{esc(note)}</h3>'
                f'<ul class="tc-list">{_bucket_html(buckets)}</ul></div>')

    defense_rows = []
    for defense in names:
        weak = [a for a in names if chart[defense][a] == 2]
        resist = [a for a in names if chart[defense][a] == 0.5]
        immune = [a for a in names if chart[defense][a] == 0]
        defense_rows.append(
            f'<tr data-tc-defense-row="{esc(defense)}"><th scope="row">{chip(defense)}</th>'
            f'<td>{esc("·".join(weak) or "—")}</td><td>{esc("·".join(resist) or "—")}</td>'
            f'<td>{esc("·".join(immune) or "—")}</td></tr>')
    matrix_rows = []
    for defense in names:
        cells = [f'<th scope="row">{chip(defense)}</th>']
        for atk in names:
            mult = chart[defense][atk]
            text = {2: "×2", 0.5: "×½", 0: "×0", 1: "·"}[mult]
            cells.append(f'<td data-tc-cell="{esc(defense)}|{esc(atk)}|{mult:g}">{text}</td>')
        matrix_rows.append("<tr>" + "".join(cells) + "</tr>")
    first = ["물", "페어리"]
    first_buckets = pokemon_buckets(chart, names, first)
    first_offense = pokemon_offense(chart, names, first)

    def type_options(selected: str, *, empty: bool = False) -> str:
        opts = f'<option value=""{" selected" if not selected else ""}>없음</option>' if empty else ""
        return opts + "".join(
            f'<option value="{esc(n)}"{" selected" if n == selected else ""}>{esc(n)}</option>'
            for n in names)

    payload = {"types": types, "chart": chart, "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="pokemon-type-chart">
  <div class="nx-cb">
    <p class="tc-meta">18타입 상성표는 PokeAPI 타입 상성 데이터와 전수 대조해 검증했습니다(불일치 0건). 특성·도구·테라스탈 등 타입 외 보정은 반영하지 않습니다.</p>
    <h2>상성 계산기</h2>
    <p class="tc-note">방어 타입 1~2개를 고르면 이 페이지에서 18개 공격 타입의 배율과 자속 공격 상성을 계산합니다.</p>
    <div class="tc-form">
      <label>방어 타입 1 <select data-tc-type1>{type_options("물")}</select></label>
      <label>방어 타입 2 <select data-tc-type2>{type_options("페어리", empty=True)}</select></label>
    </div>
    <div class="tc-result" data-tc-pokemon-result aria-live="polite">
      <p class="tc-answer"><strong>물·페어리 방어</strong> — 전기·풀·독 공격에 ×2, 드래곤 공격에 ×0입니다.</p>
      <ul class="tc-list">{_bucket_html(first_buckets)}</ul>
      <p class="tc-note">자속 공격이 ×2로 찌르는 방어 타입: {esc("·".join(first_offense["strong"]) or "없음")} · 막힘(≤×½): {esc("·".join(first_offense["blocked"]) or "없음")}</p>
    </div>
    <h2>대표 예시</h2>
    {example(["물", "페어리"], " (누리레느 타입)")}
    {example(["드래곤", "땅"], " (한카리아스 타입)")}
    <h2>방어 타입별 상성표</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-defense-rows="{len(names)}">
      <caption>행은 방어 타입입니다. ×1(보통)은 생략했습니다.</caption>
      <thead><tr><th scope="col">방어 타입</th><th scope="col">×2 약점</th><th scope="col">×½ 반감</th><th scope="col">×0 무효</th></tr></thead>
      <tbody>{''.join(defense_rows)}</tbody></table></div>
    <h2>전체 18×18 상성표</h2>
    <details><summary>매트릭스 펼치기 (행=방어, 열=공격)</summary>
    <div class="tc-scroll"><table class="tc-table tc-matrix" data-tc-matrix-cells="{len(names) * len(names)}">
      <caption>행은 방어 타입, 열은 공격 타입입니다. · 는 ×1입니다.</caption>
      <thead><tr><th scope="col">방어＼공격</th>{''.join(f'<th scope="col">{esc(n)}</th>' for n in names)}</tr></thead>
      <tbody>{''.join(matrix_rows)}</tbody></table></div></details>
    <h2>복합 타입 읽는 법</h2>
    <ul class="tc-list">
      <li>방어 배율은 곱셈입니다. 예: 드래곤·땅은 얼음 ×2×2=×4입니다.</li>
      <li>×0은 지배적입니다. 한쪽이 무효면 다른 쪽이 약점이어도 ×0입니다(예: 비행·땅 방어는 전기 ×0).</li>
      <li>타입 순서는 결과에 영향이 없습니다. 자속 공격 상성은 곱셈이 아니라 두 자속 중 큰 값을 씁니다.</li>
      <li>부유·저수 같은 특성, 도구, 테라스탈, 날씨·필드 보정은 반영하지 않으니 선출 참고용으로 보세요.</li>
    </ul>
  </div>
  {embed_json("pokemon-type-data", payload)}
</section>"""


# ------------------------------------------------- 097-B 레진·개척력 계산기
# 원본은 docs/096a-next-seo-data.md 의 기계 판독 블록(096A-DATA/FAQ) 하나입니다.
# 수치를 이 모듈·선언에 다시 적지 않고, 허브 계산기 상수와의 대조는 check_build 가 합니다.

STAMINA_RENDERERS = ("genshin-resin-calculator", "starrail-trailblaze-power-calculator")
# 098-B: 명조 웨이브플레이트·포켓몬 스피드도 docs 마커 블록이 FAQ·수치 원본입니다.
# 포켓몬 종족값만은 허브 #pkm-data mons[].s[5] 가 SSOT 입니다(문서에 복사하지 않음).
WAVEPLATE_RENDERER = "wuwa-waveplate-calculator"
SPEED_RENDERER = "pokemon-speed-calculator"
# 099-C: 메이플 결정석·LoL 증바람 증강도 허브 JSON(#maple-data/#lol-data) SSOT + docs/099a FAQ·출처.
MAPLE_BOSS_RENDERER = "maplestory-boss-crystal-calculator"
LOL_AUG_RENDERER = "lol-aram-augment-tier"
# 101-B: ARC 무기·로드아웃 / STS2 카드·캐릭터도 허브 SSOT + docs/100a 마커 원본입니다.
ARC_RENDERER = "arc-raiders-weapon-loadout-tier"
STS2_RENDERER = "sts2-card-character-tier"
# 105-B: 스타포스·명조 튜닝도 docs/105b 확정 블록이 FAQ·수치 원본입니다.
STARFORCE_RENDERER = "maplestory-starforce-calculator"
CONVENE_RENDERER = "wuwa-convene-calculator"
DOC_FAQ_RENDERERS = STAMINA_RENDERERS + (
    WAVEPLATE_RENDERER, SPEED_RENDERER, MAPLE_BOSS_RENDERER, LOL_AUG_RENDERER,
    ARC_RENDERER, STS2_RENDERER, STARFORCE_RENDERER, CONVENE_RENDERER,
    "genshin-pity-calculator", "starrail-warp-calculator"
)


def extract_doc_blocks(md_text: str, tool_id: str, label: str, *,
                       prefix: str = "096A",
                       doc_name: str = "docs/096a-next-seo-data.md") -> tuple[dict, list]:
    """docs 마커 블록에서 데이터·FAQ JSON 을 뽑습니다(없으면 빌드 중단)."""
    out = []
    for kind in ("DATA", "FAQ"):
        m = re.search(r"<!--\s*" + re.escape(prefix) + "-" + kind + r":" + re.escape(tool_id)
                      + r"\s*-->\s*```json\s*\n(.*?)\n```", md_text, re.S)
        _need(bool(m), f"{label}: {doc_name} 에 {prefix}-{kind}:{tool_id} 블록이 없습니다.")
        try:
            out.append(json.loads(m.group(1)))
        except json.JSONDecodeError as exc:
            raise ToolContentError(
                f"{label}: {prefix}-{kind}:{tool_id} JSON 파싱 오류: {exc}") from exc
    data, faq = out
    _need(isinstance(data, dict) and isinstance(faq, list),
          f"{label}: {prefix} 블록 형식이 잘못됐습니다(데이터 객체·FAQ 배열).")
    return data, faq


def _fact(data: dict, key: str, label: str):
    fact = (data.get("facts") or {}).get(key)
    _need(isinstance(fact, dict) and "value" in fact,
          f"{label}: facts.{key}.value 가 필요합니다.")
    return fact


def stamina_calc(now, cap: int, minutes_per: int) -> dict:
    """허브 calcResin/calcPlate 와 같은 식. 음수·초과·비수치는 0~상한으로 자릅니다."""
    try:
        v = int(float(now))
    except (TypeError, ValueError):
        v = 0
    v = max(0, min(cap, v))
    need = cap - v
    minutes = need * minutes_per
    return {"now": v, "cap": cap, "need": need, "minutes": minutes,
            "hours": minutes // 60, "mins": minutes % 60, "full": need == 0}


def _duration_label(minutes: int) -> str:
    if minutes == 0:
        return "가득"
    h, m = divmod(minutes, 60)
    return (f"{h}시간 " if h else "") + f"{m}분"


def validate_stamina(data: dict, faq: list, *, tool_id: str, label: str) -> dict:
    _need(data.get("id") == tool_id, f"{label}: 데이터 id 가 {tool_id} 가 아닙니다.")
    checked = str(data.get("checked_at") or "")
    _need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked)),
          f"{label}: checked_at(YYYY-MM-DD)이 필요합니다.")
    cap = _fact(data, "cap", label)["value"]
    minutes_per = _fact(data, "minutes_per_point", label)["value"]
    daily = _fact(data, "daily_regen", label)["value"]
    full_minutes = _fact(data, "full_from_zero_minutes", label)["value"]
    _need(isinstance(cap, int) and cap > 0 and isinstance(minutes_per, int) and minutes_per > 0,
          f"{label}: cap·minutes_per_point 는 양의 정수여야 합니다.")
    _need(daily == 1440 // minutes_per and 1440 % minutes_per == 0,
          f"{label}: daily_regen({daily})이 1440/{minutes_per} 와 다릅니다.")
    _need(full_minutes == cap * minutes_per,
          f"{label}: full_from_zero_minutes({full_minutes})가 cap×회복간격과 다릅니다.")
    costs = (data.get("facts") or {}).get("costs") or {}
    _need(bool(costs), f"{label}: facts.costs 가 비었습니다.")
    for key, fact in costs.items():
        _need(isinstance(fact, dict) and isinstance(fact.get("value"), int) and fact["value"] > 0,
              f"{label}: costs.{key}.value 는 양의 정수여야 합니다.")
    examples = (data.get("rules") or {}).get("examples") or []
    _need(len(examples) >= 3, f"{label}: rules.examples 가 3개 이상 필요합니다.")
    for ex in examples:
        calc = stamina_calc(ex.get("now"), cap, minutes_per)
        _need(ex.get("cap") == cap and ex.get("need") == calc["need"]
              and ex.get("minutes") == calc["minutes"],
              f"{label}: 예시 now={ex.get('now')} 의 need/minutes 가 계산과 다릅니다.")
    _need(len(faq) >= 5, f"{label}: FAQ 가 5문항 이상 필요합니다(지금 {len(faq)}).")
    for item in faq:
        _need(bool(str(item.get("q") or "").strip()) and bool(str(item.get("a") or "").strip()),
              f"{label}: FAQ 질문/답변이 비었습니다.")
        sources = item.get("sources") or []
        _need(bool(sources) and all(str(s).startswith("https://") for s in sources),
              f"{label}: FAQ {item.get('q')!r} 공식 출처 URL 이 필요합니다.")
        _need(item.get("checked") == checked,
              f"{label}: FAQ {item.get('q')!r} 확인일이 checked_at 과 다릅니다.")
    return {"checked": checked, "cap": cap, "minutes_per": minutes_per,
            "daily": daily, "full_minutes": full_minutes, "costs": costs,
            "examples": examples}


def _faq_html(faq: list) -> str:
    items = []
    for item in faq:
        # 098-B official 구분: True 만 공식 문서 확인, False 는 커뮤니티·게임 표시 기준.
        # official 키가 없는 097-B FAQ 는 종전대로 공식 출처로 표기합니다.
        official = item.get("official")
        first = "출처" if official is False else "공식 출처"
        basis = ("공식 문서 확인" if official is True else
                 "공식 문서 미확인 수치 포함 — 커뮤니티·게임 표시 기준" if official is False
                 else "")
        links = " · ".join(
            f'<a href="{esc(s)}" rel="noopener" target="_blank">{first}</a>'
            if i == 0 else f'<a href="{esc(s)}" rel="noopener" target="_blank">출처 {i + 1}</a>'
            for i, s in enumerate(item["sources"]))
        items.append(
            f'<details data-tc-faq><summary>{esc(item["q"])}</summary>'
            f'<p>{esc(item["a"])}</p>'
            f'<p class="tc-note">{links} · {esc(item["checked"])} 확인'
            f'{" · " + basis if basis else ""}</p></details>')
    return f'<h2>자주 묻는 질문</h2>{"".join(items)}'


def _source_list(data: dict, title: str = "공식 출처 목록") -> str:
    urls: list[str] = []
    def collect(node):
        if isinstance(node, dict):
            for s in node.get("sources") or []:
                if s not in urls:
                    urls.append(s)
            for v in node.values():
                collect(v)
    collect(data.get("facts") or {})
    items = "".join(
        f'<li><a href="{esc(u)}" rel="noopener" target="_blank">{esc(u)}</a></li>' for u in urls)
    return (f'<details><summary>{esc(title)} ({len(urls)}건)</summary>'
            f'<ul class="tc-list tc-sources">{items}</ul></details>')


def _stamina_tables(v: dict, cost_labels: dict, run_keys: list) -> str:
    cap, minutes_per = v["cap"], v["minutes_per"]
    example_rows = []
    for ex in v["examples"]:
        calc = stamina_calc(ex["now"], cap, minutes_per)
        runs = " · ".join(
            f'{esc(cost_labels[k])} {calc["need"] // v["costs"][k]["value"]}회' for k in run_keys)
        example_rows.append(
            f'<tr data-tc-example-row="{ex["now"]}"><td>{ex["now"]}</td><td>{calc["need"]}</td>'
            f'<td>{esc(_duration_label(calc["minutes"]))}</td><td>{runs}</td></tr>')
    step = cap // 5
    band_rows = []
    for now in range(0, cap + 1, step):
        calc = stamina_calc(now, cap, minutes_per)
        band_rows.append(
            f'<tr data-tc-band-row="{now}"><td>{now}</td><td>{calc["need"]}</td>'
            f'<td>{esc(_duration_label(calc["minutes"]))}</td></tr>')
    cost_rows = []
    for key, name in cost_labels.items():
        fact = v["costs"][key]
        basis = ("공식 문서 확인" if fact.get("official")
                 else "커뮤니티·게임 표시 기준(공식 문서 미확인)")
        cost_rows.append(
            f'<tr data-tc-cost-row="{esc(key)}"><td>{esc(name)}</td>'
            f'<td>{fact["value"]}</td><td>{basis}</td></tr>')
    return f"""
    <h2>계산 예시</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-example-rows="{len(example_rows)}">
      <caption>보유량별 남은 양·가득까지 시간·채워지는 양으로 할 수 있는 횟수입니다.</caption>
      <thead><tr><th scope="col">보유량</th><th scope="col">남은 양</th><th scope="col">가득까지</th><th scope="col">채워지는 양 기준</th></tr></thead>
      <tbody>{''.join(example_rows)}</tbody></table></div>
    <details><summary>보유량 구간별 가득까지 시간표</summary>
    <div class="tc-scroll"><table class="tc-table" data-tc-band-rows="{len(band_rows)}">
      <caption>{minutes_per}분에 1씩 회복 기준입니다.</caption>
      <thead><tr><th scope="col">보유량</th><th scope="col">남은 양</th><th scope="col">가득까지</th></tr></thead>
      <tbody>{''.join(band_rows)}</tbody></table></div></details>
    <details><summary>콘텐츠별 소모량표</summary>
    <div class="tc-scroll"><table class="tc-table" data-tc-cost-rows="{len(cost_rows)}">
      <caption>1회 소모량과 확인 근거입니다.</caption>
      <thead><tr><th scope="col">콘텐츠</th><th scope="col">소모량</th><th scope="col">근거</th></tr></thead>
      <tbody>{''.join(cost_rows)}</tbody></table></div></details>"""


def render_resin(data: dict, faq: list, *, hub_href: str, label: str) -> str:
    v = validate_stamina(data, faq, tool_id="genshin-resin-calculator", label=label)
    cap, minutes_per = v["cap"], v["minutes_per"]
    legacy = _fact(data, "cap_legacy", label)["value"]
    refill = _fact(data, "refill_item", label)["value"]
    primo = _fact(data, "primogem_costs", label)["value"]
    _need(isinstance(legacy, int) and 0 < legacy < cap, f"{label}: cap_legacy 가 잘못됐습니다.")
    _need(isinstance(refill, int) and refill > 0 and isinstance(primo, list) and primo,
          f"{label}: refill_item·primogem_costs 가 잘못됐습니다.")
    cost_labels = {"domain": "비경", "ley_line": "지맥의 꽃", "field_boss": "필드 보스",
                   "weekly_boss_first3": "주간 보스(주 3회까지)",
                   "weekly_boss_after": "주간 보스(4회째부터)",
                   "condensed_craft": "농축 레진 제작"}
    _need(set(cost_labels) <= set(v["costs"]), f"{label}: 소모량 항목이 부족합니다.")
    ex = stamina_calc(150, cap, minutes_per)
    payload = {"kind": "resin", "cap": cap, "capLegacy": legacy,
               "minutesPer": minutes_per, "refill": refill, "primogemCosts": primo,
               "costs": {k: v["costs"][k]["value"] for k in cost_labels},
               "storage": {"now": "gi_resin", "cap": "gi_cap"}, "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="genshin-resin-calculator">
  <div class="nx-cb">
    <p class="tc-meta">상한 {cap}(4.7 이전 {legacy}) · {minutes_per}분에 1 회복 · 하루 {v["daily"]} · 0에서 가득까지 {esc(_duration_label(v["full_minutes"]))} · 데이터 기준일 {esc(v["checked"])} (공식 출처 확인)</p>
    <h2>레진 계산기</h2>
    <p class="tc-note">지금 보유량을 넣으면 이 페이지에서 바로 가득 차는 시각(한국 시간)과 소모 횟수를 계산합니다. 입력값은 허브와 같은 저장 키(gi_resin·gi_cap)에 이 브라우저에만 저장됩니다.</p>
    <div class="tc-form">
      <label>지금 보유량 <input type="number" data-tc-stamina-now value="150" min="0" max="{cap}" step="1" inputmode="numeric"></label>
      <label>상한 <select data-tc-stamina-cap>
        <option value="{cap}" selected>{cap} (현재)</option>
        <option value="{legacy}">{legacy} (4.7 이전)</option>
      </select></label>
    </div>
    <div class="tc-result" data-tc-stamina-result aria-live="polite">
      <p class="tc-answer"><strong>보유 150 → {ex["need"]} 남음, {esc(_duration_label(ex["minutes"]))} 뒤 가득</strong></p>
      <p>지금 보유로 비경 {150 // v["costs"]["domain"]["value"]}회 · 필드 보스 {150 // v["costs"]["field_boss"]["value"]}회 · 주간 보스 {150 // v["costs"]["weekly_boss_first3"]["value"]}회(주 3회까지 30)를 할 수 있습니다. 약한 레진 {refill} 회복 기준으로는 {(ex["need"] + refill - 1) // refill}개면 가득 찹니다.</p>
    </div>
    {_stamina_tables(v, cost_labels, ["domain", "field_boss", "weekly_boss_first3"])}
    <h2>보충 비용</h2>
    <ul class="tc-list">
      <li>약한 레진·단기 레진 1개 = 퓨어 레진 {refill} 회복</li>
      <li>원석 보충은 1회 {refill}씩 하루 {len(primo)}회까지, 원석 {"·".join(str(p) for p in primo)} 순서로 듭니다.</li>
      <li>농축 레진은 제작에 {v["costs"]["condensed_craft"]["value"]}이 들고 최대 {v["costs"]["condensed_cap"]["value"]}개까지 보유할 수 있어, 가득 찬 레진을 미리 바꿔 두는 용도로 씁니다.</li>
    </ul>
    {_faq_html(faq)}
    {_source_list(data)}
    <p class="tc-note">비공식 팬 도구입니다. 상한·회복 속도는 공식 출처 기준이며, 패치로 바뀌면 데이터 기준일과 함께 갱신합니다.</p>
  </div>
  {embed_json("genshin-resin-data", payload)}
</section>"""


def render_trailblaze(data: dict, faq: list, *, hub_href: str, label: str) -> str:
    v = validate_stamina(data, faq, tool_id="starrail-trailblaze-power-calculator", label=label)
    cap, minutes_per = v["cap"], v["minutes_per"]
    reserve_per = _fact(data, "reserve_minutes_per_point", label)["value"]
    reserve_cap = _fact(data, "reserve_cap", label)["value"]
    withdraw = _fact(data, "reserve_withdraw_max", label)["value"]
    _need(all(isinstance(x, int) and x > 0 for x in (reserve_per, reserve_cap, withdraw)),
          f"{label}: 예비 개척력 수치가 잘못됐습니다.")
    cost_labels = {"cavern_relic": "유물 동굴", "planar_ornament": "차원 장신구",
                   "echo_of_war_weekly": "전쟁의 여운(주간 보스)"}
    _need(set(cost_labels) <= set(v["costs"]), f"{label}: 소모량 항목이 부족합니다.")
    ex = stamina_calc(180, cap, minutes_per)
    payload = {"kind": "trailblaze", "cap": cap, "minutesPer": minutes_per,
               "reservePer": reserve_per, "reserveCap": reserve_cap,
               "withdrawMax": withdraw,
               "costs": {k: v["costs"][k]["value"] for k in cost_labels},
               "storage": {"now": "sr_plate"}, "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="starrail-trailblaze-power-calculator">
  <div class="nx-cb">
    <p class="tc-meta">상한 {cap} · {minutes_per}분에 1 회복 · 하루 {v["daily"]} · 0에서 가득까지 {esc(_duration_label(v["full_minutes"]))} · 예비 개척력 {reserve_per}분에 1(최대 {reserve_cap:,}) · 데이터 기준일 {esc(v["checked"])} (공식 출처 확인)</p>
    <h2>개척력 계산기</h2>
    <p class="tc-note">지금 보유량을 넣으면 이 페이지에서 바로 가득 차는 시각(한국 시간)과 소모 횟수를 계산합니다. 입력값은 허브와 같은 저장 키(sr_plate)에 이 브라우저에만 저장됩니다.</p>
    <div class="tc-form">
      <label>지금 보유량 <input type="number" data-tc-stamina-now value="180" min="0" max="{cap}" step="1" inputmode="numeric"></label>
      <label>예비 개척력 보유량 <input type="number" data-tc-reserve-now value="0" min="0" max="{reserve_cap}" step="1" inputmode="numeric"></label>
    </div>
    <div class="tc-result" data-tc-stamina-result aria-live="polite">
      <p class="tc-answer"><strong>보유 180 → {ex["need"]} 남음, {esc(_duration_label(ex["minutes"]))} 뒤 가득</strong></p>
      <p>지금 보유로 유물 동굴 {180 // v["costs"]["cavern_relic"]["value"]}회 · 전쟁의 여운 {180 // v["costs"]["echo_of_war_weekly"]["value"]}회분을 할 수 있습니다. 가득 찬 뒤에는 예비 개척력이 {reserve_per}분에 1씩 쌓여 하루 {1440 // reserve_per}까지 모입니다.</p>
    </div>
    {_stamina_tables(v, cost_labels, ["cavern_relic", "echo_of_war_weekly"])}
    <h2>예비 개척력</h2>
    <ul class="tc-list">
      <li>개척력이 상한 {cap}에 닿으면 자연 회복이 멈추고 예비 개척력이 {reserve_per}분에 1씩 최대 {reserve_cap:,}까지 쌓입니다.</li>
      <li>예비 개척력은 같은 양의 개척력으로 바꿀 수 있고 한 번에 최대 {withdraw}까지 꺼낼 수 있습니다.</li>
      <li>가득 상태로 하루를 두면 보통 회복 {v["daily"]} 대신 예비 {1440 // reserve_per}만 쌓이므로, 하루 한 번은 {cap} 아래로 내려 두는 편이 좋습니다.</li>
    </ul>
    {_faq_html(faq)}
    {_source_list(data)}
    <p class="tc-note">비공식 팬 도구입니다. 상한·회복 속도는 공식 출처 기준이며, 패치로 바뀌면 데이터 기준일과 함께 갱신합니다.</p>
  </div>
  {embed_json("starrail-trailblaze-data", payload)}
</section>"""


# ------------------------------------------- 098-B 웨이브플레이트·스피드 계산기
# 원본은 docs/097a-next-seo-data.md 의 기계 판독 블록(097A-DATA/FAQ)입니다.
# 포켓몬 종족값 스피드만은 허브 #pkm-data mons[].s[5] 를 SSOT 로 읽습니다.
# official:false 수치는 화면에서도 커뮤니티·게임 표시 기준으로 구분해 적습니다.

def _validate_doc_faq(faq: list, checked: str, label: str, *, exact: int = 5) -> None:
    _need(len(faq) == exact, f"{label}: FAQ 가 {exact}문항이어야 합니다(지금 {len(faq)}).")
    for item in faq:
        _need(bool(str(item.get("q") or "").strip()) and bool(str(item.get("a") or "").strip()),
              f"{label}: FAQ 질문/답변이 비었습니다.")
        _need(isinstance(item.get("official"), bool),
              f"{label}: FAQ {item.get('q')!r} official 구분(true/false)이 필요합니다.")
        sources = item.get("sources") or []
        _need(bool(sources) and all(str(s).startswith("https://") for s in sources),
              f"{label}: FAQ {item.get('q')!r} 출처 URL 이 필요합니다.")
        _need(item.get("checked") == checked,
              f"{label}: FAQ {item.get('q')!r} 확인일이 checked_at 과 다릅니다.")


def _checked_at(data: dict, tool_id: str, label: str) -> str:
    _need(data.get("id") == tool_id, f"{label}: 데이터 id 가 {tool_id} 가 아닙니다.")
    checked = str(data.get("checked_at") or "")
    _need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked)),
          f"{label}: checked_at(YYYY-MM-DD)이 필요합니다.")
    return checked


def waveplate_calc(now, crystal, cap: int, minutes_per: int,
                   crystal_per: int, crystal_cap: int) -> dict:
    """허브 calcPlate 와 같은 식 + 결정 적립. 음수·초과·비수치는 0~상한으로 자릅니다."""
    base = stamina_calc(now, cap, minutes_per)
    c = stamina_calc(crystal, crystal_cap, crystal_per)
    return {**base, "crystal": c["now"], "crystal_cap": crystal_cap,
            "crystal_need": c["need"], "crystal_minutes": c["minutes"],
            "crystal_full": c["full"],
            "total_minutes": base["minutes"] + c["minutes"]}


def validate_waveplate(data: dict, faq: list, *, label: str) -> dict:
    checked = _checked_at(data, WAVEPLATE_RENDERER, label)
    _validate_doc_faq(faq, checked, label)
    cap = _fact(data, "cap", label)["value"]
    minutes_per = _fact(data, "minutes_per_point", label)["value"]
    full_minutes = _fact(data, "full_from_zero_minutes", label)["value"]
    crystal_per = _fact(data, "crystal_minutes_per_point", label)["value"]
    crystal_cap = _fact(data, "crystal_cap", label)["value"]
    crystal_full = _fact(data, "crystal_full_from_zero_minutes", label)["value"]
    solvent = _fact(data, "crystal_solvent", label)["value"]
    _need(all(isinstance(x, int) and x > 0 for x in
              (cap, minutes_per, crystal_per, crystal_cap, solvent)),
          f"{label}: 상한·회복 간격·결정 수치는 양의 정수여야 합니다.")
    _need(full_minutes == cap * minutes_per,
          f"{label}: full_from_zero_minutes({full_minutes})가 cap×회복간격과 다릅니다.")
    _need(crystal_full == crystal_cap * crystal_per,
          f"{label}: crystal_full_from_zero_minutes({crystal_full})가 결정 상한×간격과 다릅니다.")
    for key in ("cap", "minutes_per_point", "crystal_minutes_per_point", "crystal_cap",
                "crystal_solvent"):
        _need(isinstance(_fact(data, key, label).get("official"), bool),
              f"{label}: facts.{key}.official 구분이 필요합니다.")
    daily = (data.get("facts") or {}).get("daily_activity_spend") or {}
    _need(isinstance(daily.get("spend"), int) and isinstance(daily.get("points"), int)
          and daily.get("official") is True,
          f"{label}: daily_activity_spend(spend·points·official)가 필요합니다.")
    costs = (data.get("facts") or {}).get("costs") or {}
    cost_labels = {"simulation": "시뮬레이션 도전", "forgery": "연성 도전",
                   "boss": "보스 도전", "weekly": "주간 도전", "tacet_field": "테이싯 필드"}
    _need(set(costs) == set(cost_labels), f"{label}: 소모량 항목이 {sorted(cost_labels)} 와 다릅니다.")
    for key, fact in costs.items():
        _need(isinstance(fact, dict) and isinstance(fact.get("value"), int)
              and fact["value"] > 0 and isinstance(fact.get("official"), bool),
              f"{label}: costs.{key} value·official 이 필요합니다.")
    _need(data.get("local_storage_keys") == ["wu_plate"],
          f"{label}: local_storage_keys 는 허브와 같은 wu_plate 여야 합니다.")
    examples = (data.get("rules") or {}).get("examples") or []
    _need(len(examples) >= 3, f"{label}: rules.examples 가 3개 이상 필요합니다.")
    for ex in examples:
        calc = waveplate_calc(ex.get("now"), 0, cap, minutes_per, crystal_per, crystal_cap)
        _need(ex.get("need") == calc["need"] and ex.get("minutes") == calc["minutes"]
              and ex.get("label") == _duration_label(calc["minutes"]),
              f"{label}: 예시 now={ex.get('now')} 의 need/minutes/label 이 계산과 다릅니다.")
        if "runs40" in ex:
            _need(ex["runs40"] == calc["need"] // costs["forgery"]["value"]
                  and ex.get("runs60") == calc["need"] // costs["boss"]["value"],
                  f"{label}: 예시 now={ex.get('now')} 의 runs40/runs60 이 계산과 다릅니다.")
    crystal_examples = (data.get("rules") or {}).get("crystal_examples") or []
    _need(bool(crystal_examples), f"{label}: rules.crystal_examples 가 비었습니다.")
    for ex in crystal_examples:
        got = min(crystal_cap, int(ex.get("elapsed_hours") or 0) * 60 // crystal_per)
        _need(ex.get("crystals") == got,
              f"{label}: 결정 예시 {ex.get('elapsed_hours')}시간이 계산과 다릅니다.")
    return {"checked": checked, "cap": cap, "minutes_per": minutes_per,
            "full_minutes": full_minutes, "crystal_per": crystal_per,
            "crystal_cap": crystal_cap, "crystal_full": crystal_full,
            "solvent": solvent, "daily": daily, "costs": costs,
            "cost_labels": cost_labels, "examples": examples,
            "crystal_examples": crystal_examples}


def render_waveplate(data: dict, faq: list, *, hub_href: str, label: str) -> str:
    v = validate_waveplate(data, faq, label=label)
    cap, minutes_per = v["cap"], v["minutes_per"]
    ex = waveplate_calc(180, 0, cap, minutes_per, v["crystal_per"], v["crystal_cap"])
    zero = waveplate_calc(0, 0, cap, minutes_per, v["crystal_per"], v["crystal_cap"])
    forgery, boss = v["costs"]["forgery"]["value"], v["costs"]["boss"]["value"]
    crystal_rows = []
    for hours in (0, 12, 24, 48, v["crystal_full"] // 60):
        crystals = min(v["crystal_cap"], hours * 60 // v["crystal_per"])
        crystal_rows.append(
            f'<tr data-tc-crystal-row="{hours}"><td>{hours}시간</td><td>{crystals}</td>'
            f'<td>{esc(_duration_label(max(0, v["crystal_full"] - hours * 60)))}</td></tr>')
    payload = {"kind": "waveplate", "cap": cap, "minutesPer": minutes_per,
               "crystalPer": v["crystal_per"], "crystalCap": v["crystal_cap"],
               "solvent": v["solvent"],
               "costs": {k: v["costs"][k]["value"] for k in v["cost_labels"]},
               "storage": {"now": "wu_plate"}, "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="wuwa-waveplate-calculator">
  <div class="nx-cb">
    <p class="tc-meta">상한 {cap} · {minutes_per}분에 1 회복 · 0에서 가득까지 {esc(_duration_label(v["full_minutes"]))} · 결정 {v["crystal_per"]}분에 1개(최대 {v["crystal_cap"]}) · 데이터 기준일 {esc(v["checked"])} · 상한·회복 속도와 소모량은 커뮤니티·게임 표시 기준(공식 문서 미확인), 결정 적립·상한과 결정 용제는 공식 문서 확인</p>
    <h2>웨이브플레이트 계산기</h2>
    <p class="tc-note">지금 보유량을 넣으면 이 페이지에서 바로 가득 차는 시각(한국 시간)과 소모 횟수를 계산합니다. 입력값은 허브와 같은 저장 키(wu_plate)에 이 브라우저에만 저장됩니다.</p>
    <div class="tc-form">
      <label>지금 보유량 <input type="number" data-tc-stamina-now value="180" min="0" max="{cap}" step="1" inputmode="numeric"></label>
      <label>웨이브플레이트 결정 보유량 <input type="number" data-tc-crystal-now value="0" min="0" max="{v["crystal_cap"]}" step="1" inputmode="numeric"></label>
    </div>
    <div class="tc-result" data-tc-stamina-result aria-live="polite">
      <p class="tc-answer"><strong>보유 180 → {ex["need"]} 남음, {esc(_duration_label(ex["minutes"]))} 뒤 가득</strong></p>
      <p>0에서 시작하면 {esc(_duration_label(zero["minutes"]))} 걸립니다. 지금 보유로 연성 도전 {180 // forgery}회 · 보스 {180 // boss}회분을 할 수 있고, 채워지는 {ex["need"]}으로는 연성 {ex["need"] // forgery}회 또는 보스 {ex["need"] // boss}회분이 됩니다. 가득 찬 뒤에는 결정이 {v["crystal_per"]}분에 1개씩 최대 {v["crystal_cap"]}개까지 쌓입니다.</p>
    </div>
    {_stamina_tables(v, v["cost_labels"], ["forgery", "boss"])}
    <h2>웨이브플레이트 결정</h2>
    <ul class="tc-list">
      <li>상한 {cap}에 닿으면 웨이브플레이트 대신 결정이 {v["crystal_per"]}분에 1개씩 최대 {v["crystal_cap"]}개까지 쌓입니다(공식 문서 확인). 0개에서 {v["crystal_cap"]}개까지 {esc(_duration_label(v["crystal_full"]))} 걸립니다.</li>
      <li>결정은 웨이브플레이트와 동등한 가치로 교환합니다(공식 문구). 1:1이라는 비율 숫자는 위키 표기이며 공식 문서에서 확인하지 못했습니다.</li>
      <li>결정 용제 1개 = 웨이브플레이트 {v["solvent"]} 회복(공식 문서 확인).</li>
      <li>일일 활동: 웨이브플레이트 {v["daily"]["spend"]}개 소모 시 활동 점수 {v["daily"]["points"]}점(공식 문서 확인).</li>
    </ul>
    <details><summary>결정 적립 시간표</summary>
    <div class="tc-scroll"><table class="tc-table" data-tc-crystal-rows="{len(crystal_rows)}">
      <caption>가득 찬 상태로 둔 시간과 쌓이는 결정, 결정 최대까지 남은 시간입니다.</caption>
      <thead><tr><th scope="col">가득 상태로 둔 시간</th><th scope="col">결정</th><th scope="col">결정 최대까지</th></tr></thead>
      <tbody>{''.join(crystal_rows)}</tbody></table></div></details>
    {_faq_html(faq)}
    {_source_list(data, "출처 목록(공식·커뮤니티)")}
    <p class="tc-note">비공식 팬 도구입니다. 공식 문서로 확인한 수치와 커뮤니티·게임 표시 기준 수치를 구분해 적었고, 패치로 바뀌면 데이터 기준일과 함께 갱신합니다.</p>
  </div>
  {embed_json("wuwa-waveplate-data", payload)}
</section>"""


SPEED_ALIGN_TENTHS = (11, 10, 9)
SPEED_RANK_FRACTIONS = {-6: (1, 4), -5: (2, 7), -4: (1, 3), -3: (2, 5), -2: (1, 2),
                        -1: (2, 3), 0: (1, 1), 1: (3, 2), 2: (2, 1), 3: (5, 2),
                        4: (3, 1), 5: (7, 2), 6: (4, 1)}


def _clamp_int(value, lo: int, hi: int) -> int:
    try:
        v = int(float(value))
    except (TypeError, ValueError):
        v = lo
    return max(lo, min(hi, v))


def pokemon_speed(base, sp, align, offset: int = 20, sp_max: int = 32) -> int:
    """floor((종족값+20+SP)×성격 보정). 보정은 1.1/1.0/0.9 만, 그 외는 1.0.

    부동소수 오차를 피하려고 보정을 10분율 정수(11/10/9)로 계산합니다.
    음수·초과·비수치 입력은 범위로 자릅니다.
    """
    b = _clamp_int(base, 0, 255)
    s = _clamp_int(sp, 0, sp_max)
    try:
        tenths = int(round(float(align) * 10))
    except (TypeError, ValueError):
        tenths = 10
    if tenths not in SPEED_ALIGN_TENTHS:
        tenths = 10
    return (b + offset + s) * tenths // 10


def pokemon_speed_rank(speed, rank) -> int:
    """스피드 랭크 보정(소수점 버림). 랭크는 -6~+6 으로 자릅니다."""
    v = _clamp_int(speed, 0, 100000)
    r = _clamp_int(rank, -6, 6)
    num, den = SPEED_RANK_FRACTIONS[r]
    return v * num // den


def validate_speed(pkm_data: dict, data: dict, faq: list, *, label: str) -> dict:
    checked = _checked_at(data, SPEED_RENDERER, label)
    _validate_doc_faq(faq, checked, label)
    mons = pkm_data.get("mons") or []
    _need(bool(mons), f"{label}: #pkm-data mons 가 비었습니다.")
    seen = set()
    rows = []
    for mon in mons:
        ko, en, stats = mon.get("ko"), mon.get("en"), mon.get("s") or []
        _need(bool(ko) and bool(en) and ko not in seen,
              f"{label}: mons 이름이 비었거나 중복됩니다({ko!r}).")
        seen.add(ko)
        _need(len(stats) == 6 and all(isinstance(x, int) and 1 <= x <= 255 for x in stats),
              f"{label}: {ko} 종족값 s[0..5] 형식이 잘못됐습니다.")
        rows.append({"k": mon.get("k") or ko, "ko": ko, "en": en, "base": stats[5]})
    offset = _fact(data, "base_offset", label)["value"]
    sp_max = _fact(data, "sp_max_per_stat", label)["value"]
    sp_total = _fact(data, "sp_total", label)["value"]
    level = _fact(data, "battle_level", label)["value"]
    aligns = _fact(data, "alignment_multipliers", label)["value"]
    _need(all(isinstance(x, int) and x > 0 for x in (offset, sp_max, sp_total, level)),
          f"{label}: offset·SP·레벨 수치는 양의 정수여야 합니다.")
    _need(sp_total >= sp_max, f"{label}: SP 합계가 능력치 상한보다 작습니다.")
    _need(isinstance(aligns, dict)
          and sorted(aligns.values()) == [0.9, 1.0, 1.1],
          f"{label}: 성격 보정은 1.1/1.0/0.9 여야 합니다.")
    for key in ("formula", "base_offset", "sp_max_per_stat", "sp_total",
                "alignment_multipliers", "battle_level", "regulation_m_d"):
        _need(isinstance(_fact(data, key, label).get("official"), bool),
              f"{label}: facts.{key}.official 구분이 필요합니다.")
    meta = data.get("data_meta") or {}
    hub_meta = pkm_data.get("meta") or {}
    _need(meta.get("mon_count") == len(rows),
          f"{label}: 문서 mon_count({meta.get('mon_count')})가 #pkm-data {len(rows)}종과 다릅니다.")
    _need(meta.get("season") == hub_meta.get("season")
          and meta.get("regulation") == hub_meta.get("reg"),
          f"{label}: 문서 시즌·레귤레이션이 #pkm-data meta 와 다릅니다.")
    by_ko = {r["ko"]: r for r in rows}
    reference = data.get("reference") or []
    _need(bool(reference), f"{label}: reference 가 비었습니다.")
    for ref in reference:
        mon = by_ko.get(ref.get("ko"))
        _need(mon is not None and mon["base"] == ref.get("base"),
              f"{label}: reference {ref.get('ko')} 종족값이 #pkm-data s[5] 와 다릅니다.")
        base = mon["base"]
        expect = {"neutral0": pokemon_speed(base, 0, 1.0, offset, sp_max),
                  "max_neutral": pokemon_speed(base, sp_max, 1.0, offset, sp_max),
                  "max_boost": pokemon_speed(base, sp_max, 1.1, offset, sp_max),
                  "min": pokemon_speed(base, 0, 0.9, offset, sp_max)}
        for key, want in expect.items():
            _need(ref.get(key) == want,
                  f"{label}: reference {ref.get('ko')} {key}={ref.get(key)} (계산 {want}).")
    ssot = data.get("base_speed_ssot") or {}
    fastest = max(rows, key=lambda r: r["base"])
    slowest = min(rows, key=lambda r: r["base"])
    _need((ssot.get("fastest") or {}).get("base") == fastest["base"]
          and (ssot.get("slowest") or {}).get("base") == slowest["base"],
          f"{label}: 문서 최속·최저 종족값이 #pkm-data 와 다릅니다.")
    rank_fact = _fact(data, "rank_multipliers", label)["value"]
    _need(isinstance(rank_fact, dict), f"{label}: rank_multipliers 가 필요합니다.")
    for rank, (num, den) in SPEED_RANK_FRACTIONS.items():
        got = rank_fact.get(f"{rank:+d}") if rank else rank_fact.get("0", 1.0)
        if rank == 0:
            continue
        _need(isinstance(got, (int, float)) and abs(got - num / den) < 0.001,
              f"{label}: 랭크 {rank:+d} 배율이 문서와 다릅니다.")
    rows_sorted = sorted(rows, key=lambda r: (-r["base"], r["ko"]))
    return {"checked": checked, "mons": rows, "sorted": rows_sorted, "by_ko": by_ko,
            "offset": offset, "sp_max": sp_max, "sp_total": sp_total, "level": level,
            "meta": meta, "reference": reference}


def render_pokemon_speed(pkm_data: dict, data: dict, faq: list, *,
                         hub_href: str, label: str) -> str:
    v = validate_speed(pkm_data, data, faq, label=label)
    offset, sp_max, sp_total = v["offset"], v["sp_max"], v["sp_total"]
    garchomp = v["by_ko"].get("한카리아스")
    _need(garchomp is not None, f"{label}: 대표 예시 한카리아스가 #pkm-data 에 없습니다.")
    base = garchomp["base"]
    neutral0 = pokemon_speed(base, 0, 1.0, offset, sp_max)
    jun = pokemon_speed(base, sp_max, 1.0, offset, sp_max)
    choi = pokemon_speed(base, sp_max, 1.1, offset, sp_max)
    charizard = v["by_ko"].get("리자몽")
    rival_text = ""
    if charizard:
        rival = pokemon_speed(charizard["base"], sp_max, 1.1, offset, sp_max)
        rival_text = f' 리자몽 최속 {rival}보다 {"빠릅니다" if choi > rival else "느립니다"}.'

    def mon_options(selected: str) -> str:
        return "".join(
            f'<option value="{esc(r["ko"])}"{" selected" if r["ko"] == selected else ""}>'
            f'{esc(r["ko"])} (종족값 {r["base"]})</option>' for r in v["sorted"])

    def speed_cells(r: dict) -> str:
        return (f'<td>{r["base"]}</td>'
                f'<td>{pokemon_speed(r["base"], 0, 1.0, offset, sp_max)}</td>'
                f'<td>{pokemon_speed(r["base"], sp_max, 1.0, offset, sp_max)}</td>'
                f'<td>{pokemon_speed(r["base"], sp_max, 1.1, offset, sp_max)}</td>')

    ref_rows = "".join(
        f'<tr data-tc-ref-row="{esc(r["ko"])}"><th scope="row">{esc(r["ko"])}</th>'
        f'{speed_cells(v["by_ko"][r["ko"]])}</tr>' for r in v["reference"])
    all_rows = "".join(
        f'<tr data-tc-speed-row="{esc(r["ko"])}"><th scope="row">{esc(r["ko"])}</th>'
        f'{speed_cells(r)}</tr>' for r in v["sorted"])
    rank_options = "".join(
        f'<option value="{r}"{" selected" if r == 0 else ""}>{r:+d}</option>'
        if r else '<option value="0" selected>0</option>'
        for r in range(-6, 7))
    payload = {"kind": "pokemon-speed", "offset": offset, "spMax": sp_max,
               "spTotal": sp_total, "mons": v["sorted"], "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="pokemon-speed-calculator">
  <div class="nx-cb">
    <p class="tc-meta">시즌 {esc(v["meta"].get("season", ""))} · 레귤레이션 {esc(v["meta"].get("regulation", ""))}({esc(v["meta"].get("regulation_period", ""))}) · 허브 {len(v["mons"])}종 종족값 기준 · 데이터 기준일 {esc(v["checked"])} · 레벨 {v["level"]} 자동 보정과 레귤레이션은 공식 문서 확인, 실수치 산식·SP 상한은 커뮤니티·위키 기준(공식 문서 미확인)</p>
    <h2>스피드 계산기</h2>
    <p class="tc-note">공식은 floor((스피드 종족값 + {offset} + 스피드 SP) × 성격 보정)입니다. SP는 능력치마다 0~{sp_max}, 한 마리 합계 {sp_total}까지입니다. 종족값은 허브와 같은 원본을 읽습니다.</p>
    <div class="tc-form">
      <label>포켓몬 <select data-tc-speed-mon>{mon_options("한카리아스")}</select></label>
      <label>스피드 SP <input type="number" data-tc-speed-sp value="{sp_max}" min="0" max="{sp_max}" step="1" inputmode="numeric"></label>
      <label>성격 보정 <select data-tc-speed-align>
        <option value="1.1" selected>스피드 상승 ×1.1</option>
        <option value="1">무보정 ×1</option>
        <option value="0.9">스피드 하락 ×0.9</option>
      </select></label>
      <label>다른 능력치 SP 합계 <input type="number" data-tc-speed-other value="0" min="0" max="{sp_total}" step="1" inputmode="numeric"></label>
      <label>스피드 랭크 <select data-tc-speed-rank>{rank_options}</select></label>
      <label>비교 대상(최속 기준) <select data-tc-speed-rival>{mon_options("리자몽")}</select></label>
    </div>
    <div class="tc-result" data-tc-speed-result aria-live="polite">
      <p class="tc-answer"><strong>한카리아스 종족값 {base} · {sp_max} SP · 상승 성격 = {choi}</strong></p>
      <p>무투자 무보정 {neutral0} · 준속({sp_max} SP 무보정) {jun} · 최속({sp_max} SP 상승) {choi}.{esc(rival_text)} 남은 SP는 {sp_total - sp_max}입니다.</p>
    </div>
    <h2>대표 예시</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-ref-rows="{len(v["reference"])}">
      <caption>종족값과 무투자·준속·최속 실수치입니다.</caption>
      <thead><tr><th scope="col">포켓몬</th><th scope="col">종족값</th><th scope="col">무투자</th><th scope="col">준속</th><th scope="col">최속</th></tr></thead>
      <tbody>{ref_rows}</tbody></table></div>
    <details><summary>{len(v["mons"])}종 스피드표 (종족값순)</summary>
    <div class="tc-scroll"><table class="tc-table" data-tc-speed-rows="{len(v["mons"])}">
      <caption>허브에 실린 {len(v["mons"])}종의 종족값·무투자·준속·최속입니다. 목록 밖 포켓몬은 허브 데이터가 먼저 필요합니다.</caption>
      <thead><tr><th scope="col">포켓몬</th><th scope="col">종족값</th><th scope="col">무투자</th><th scope="col">준속</th><th scope="col">최속</th></tr></thead>
      <tbody>{all_rows}</tbody></table></div></details>
    <h2>읽는 법</h2>
    <ul class="tc-list">
      <li>준속은 무보정 성격 {sp_max} SP, 최속은 상승 성격 {sp_max} SP입니다. 소수점은 버립니다.</li>
      <li>스피드 랭크 +1은 ×1.5, +2는 ×2, -1은 ×⅔처럼 적용하고 소수점을 버립니다. 최종 스피드가 같으면 선공이 확률로 갈립니다.</li>
      <li>순풍·마비·구애스카프 같은 배틀 중 보정은 이 계산기에 넣지 않았습니다. 랭크까지만 반영합니다.</li>
    </ul>
    {_faq_html(faq)}
    {_source_list(data, "출처 목록(공식·커뮤니티)")}
    <p class="tc-note">비공식 팬 도구입니다. 종족값은 허브 원본(PokeAPI 표기) 기준이며, 시즌·레귤레이션이 바뀌면 데이터 기준일과 함께 갱신합니다.</p>
  </div>
  {embed_json("pokemon-speed-data", payload)}
</section>"""


# ---------------------------------------------------------------------------
# 099-C: 메이플스토리 주간 보스 결정석 계산기 · LoL 증바람 증강 티어/3택 비교
# 허브 JSON(#maple-data · #lol-data)을 SSOT로 읽고 FAQ·출처·공식 구분은
# docs/099a-next-seo-data.md 마커 블록에서 읽습니다.

def format_meso(value) -> str:
    """허브 meso() 와 같은 표기 (1억 이상 'N억 M만', 1만 이상 'M만')."""
    n = int(round(float(value)))
    if n >= 100_000_000:
        eok = n // 100_000_000
        man = round((n % 100_000_000) / 10_000)
        if man >= 10_000:
            eok += 1
            man -= 10_000
        return f"{eok}억 {man:,}만" if man > 0 else f"{eok}억"
    if n >= 10_000:
        return f"{n // 10_000:,}만"
    return f"{n:,}"


def maple_boss_divisor(boss: dict, party: int) -> int:
    p = max(1, min(6, int(party)))
    cap = boss.get("max")
    return min(p, int(cap)) if cap else p


def maple_compute_boss(bosses: list, picked_indices: list, party: int = 1) -> dict:
    """주간 상위 12종 합산 + 제외 목록 + 월간 검은 마법사 분리 합산."""
    week, month = [], []
    seen = set()
    for raw_i in picked_indices:
        try:
            i = int(raw_i)
        except (TypeError, ValueError):
            continue
        if i in seen or i < 0 or i >= len(bosses):
            continue
        seen.add(i)
        b = bosses[i]
        share = float(b["v"]) / maple_boss_divisor(b, party)
        entry = {"i": i, "b": b, "v": share}
        (month if b.get("cyc") == "month" else week).append(entry)
    week.sort(key=lambda x: (-x["v"], x["i"]))
    month.sort(key=lambda x: (-x["v"], x["i"]))
    top, cut = week[:12], week[12:]
    return {
        "party": max(1, min(6, int(party))),
        "week_count": len(week),
        "top": top,
        "cut": cut,
        "month": month,
        "sum_week": sum(x["v"] for x in top),
        "sum_month": sum(x["v"] for x in month),
    }


def _099a_source_list(doc_data: dict, title: str) -> str:
    seen = set()
    items = []
    for fact in (doc_data.get("facts") or {}).values():
        if not isinstance(fact, dict):
            continue
        official = bool(fact.get("official"))
        for url in fact.get("sources") or []:
            if not url or not str(url).startswith("https://") or url in seen:
                continue
            seen.add(url)
            tag = "공식" if official else "참고"
            items.append(
                f'<li><span class="tc-badge" data-official="{"true" if official else "false"}">{tag}</span> '
                f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(url)}</a></li>'
            )
    notes = "".join(f'<li>{esc(n)}</li>' for n in (doc_data.get("source_notes") or []))
    notes_html = f'<ul class="tc-list">{notes}</ul>' if notes else ""
    return (
        f'<details><summary>{esc(title)} ({len(items)}건)</summary>'
        f'{notes_html}'
        f'<ul class="tc-list tc-sources">{"".join(items)}</ul></details>'
    )


def validate_maple_boss(maple_data: dict, doc_data: dict, faq: list, *, label: str) -> dict:
    _need(doc_data.get("id") == MAPLE_BOSS_RENDERER,
          f"{label}: 데이터 id 가 {MAPLE_BOSS_RENDERER} 가 아닙니다.")
    checked = str(doc_data.get("checked_at") or "")
    _need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked)),
          f"{label}: checked_at(YYYY-MM-DD)이 필요합니다.")
    bosses = maple_data.get("bosses")
    _need(isinstance(bosses, list) and len(bosses) >= 50,
          f"{label}: #maple-data bosses 배열이 비었거나 부족합니다.")
    for idx, b in enumerate(bosses):
        _need(isinstance(b, dict) and b.get("n") and b.get("d")
              and isinstance(b.get("v"), (int, float)) and b["v"] > 0,
              f"{label}: bosses[{idx}] 형식 오류")
    _need(isinstance(faq, list) and len(faq) >= 5, f"{label}: FAQ 5문항 이상이 필요합니다.")
    for i, item in enumerate(faq):
        _need(isinstance(item, dict) and item.get("q") and item.get("a"),
              f"{label}: faq[{i}] q/a 누락")
    examples = (doc_data.get("rules") or {}).get("examples") or []
    _need(len(examples) >= 3, f"{label}: rules.examples 3건 이상이 필요합니다.")
    by_key = {(b["n"], b["d"]): i for i, b in enumerate(bosses)}
    weekly_cnt = sum(1 for b in bosses if b.get("cyc") != "month")
    monthly_cnt = len(bosses) - weekly_cnt
    unverified_cnt = int((doc_data.get("facts") or {}).get("community_only_prices_count", {}).get("value", 8))
    return {
        "checked": checked,
        "patch": (maple_data.get("patch") or {}).get("current") or (maple_data.get("patch") or {}).get("ver") or "",
        "bosses": bosses,
        "by_key": by_key,
        "weekly_cnt": weekly_cnt,
        "monthly_cnt": monthly_cnt,
        "official_cnt": len(bosses) - unverified_cnt,
        "unverified_cnt": unverified_cnt,
        "examples": examples,
    }


def render_maple_boss(maple_data: dict, doc_data: dict, faq: list, *,
                      hub_href: str, label: str) -> str:
    v = validate_maple_boss(maple_data, doc_data, faq, label=label)
    bosses, by_key = v["bosses"], v["by_key"]
    # 기본 예시: 099-A "주간 13종 솔플 — 단가 낮은 1종 제외"
    ex13 = next((ex for ex in v["examples"] if ex.get("weekly_count") == 13), v["examples"][0])
    default_picked = [by_key[tuple(p)] for p in (ex13.get("picked") or []) if tuple(p) in by_key]
    init_res = maple_compute_boss(bosses, default_picked, int(ex13.get("party") or 1))
    cut_text = ", ".join(f'{x["b"]["n"]} {x["b"]["d"]}' for x in init_res["cut"]) or "없음"

    def boss_checkbox(i: int, b: dict) -> str:
        chk = " checked" if i in default_picked else ""
        cyc = "월간" if b.get("cyc") == "month" else "주간"
        cap = f' · 최대 {b["max"]}인' if b.get("max") else ""
        return (
            f'<label class="tc-boss-item" data-tc-boss-item="{i}" data-cyc="{esc(b.get("cyc") or "week")}" '
            f'data-name="{esc(b["n"] + " " + b["d"])}">'
            f'<input type="checkbox" value="{i}" data-tc-maple-boss{chk}>'
            f'<span class="tc-boss-name"><b>{esc(b["n"])}</b> <small>{esc(b["d"])}{esc(cap)}</small></span>'
            f'<span class="tc-boss-price">{esc(format_meso(b["v"]))}</span>'
            f'<span class="tc-sr">{cyc}</span></label>'
        )

    weekly_list = [(i, b) for i, b in enumerate(bosses) if b.get("cyc") != "month"]
    monthly_list = [(i, b) for i, b in enumerate(bosses) if b.get("cyc") == "month"]
    weekly_html = "".join(boss_checkbox(i, b) for i, b in weekly_list)
    monthly_html = "".join(boss_checkbox(i, b) for i, b in monthly_list)

    ex_rows = "".join(
        f'<tr data-tc-example-row="{idx}">'
        f'<th scope="row">{esc(ex.get("scenario", ""))}</th>'
        f'<td>{esc(str(ex.get("party", 1)))}인</td>'
        f'<td><strong>{esc(str(ex.get("label", "")))} 메소</strong></td>'
        f'<td>{esc(ex.get("note", ""))}</td></tr>'
        for idx, ex in enumerate(v["examples"])
    )
    price_rows = "".join(
        f'<tr data-tc-boss-row="{i}"><th scope="row">{esc(b["n"])}</th>'
        f'<td>{esc(b["d"])}</td><td>{"월간" if b.get("cyc") == "month" else "주간"}</td>'
        f'<td>Lv.{esc(str(b.get("lv", "")))}</td>'
        f'<td>{esc(str(b.get("max", 6)))}인</td>'
        f'<td>{int(b["v"]):,}</td></tr>'
        for i, b in enumerate(bosses)
    )
    payload = {
        "kind": "maple-boss",
        "storageKey": "nexa:maple:boss",
        "weeklyLimit": 12,
        "defaultPicked": default_picked,
        "bosses": [
            {"n": b["n"], "d": b["d"], "lv": b.get("lv", 0), "v": int(b["v"]),
             "max": b.get("max"), "cyc": b.get("cyc") or "week"}
            for b in bosses
        ],
        "hub": hub_href,
    }
    return f"""
<section class="nx-card tc" data-tool-content="maplestory-boss-crystal-calculator">
  <div class="nx-cb">
    <p class="tc-meta">보스 {len(bosses)}종(주간 {v["weekly_cnt"]} · 월간 {v["monthly_cnt"]}) · 공식 표 일치 {v["official_cnt"]}종 / 커뮤니티 기준 {v["unverified_cnt"]}종 · 패치 {esc(v["patch"])} · 데이터 기준일 {esc(v["checked"])}</p>
    <h2>주간 보스 결정석 계산기</h2>
    <p class="tc-note">잡을 주간 보스를 체크하면 단가가 높은 <strong>상위 12종만 합산</strong>합니다. 월간 검은 마법사는 주간 한도와 따로 합산하며, 파티 분배는 보스 최대 인원(예: 림보 익스트림 최대 3인)까지만 나눕니다.</p>
    <div class="tc-bar">
      <label class="tc-inline-field">파티 인원
        <select data-tc-maple-party aria-label="파티 인원">
          <option value="1" selected>1인 (솔플)</option>
          <option value="2">2인</option>
          <option value="3">3인</option>
          <option value="4">4인</option>
          <option value="5">5인</option>
          <option value="6">6인</option>
        </select>
      </label>
      <label class="tc-inline-field tc-grow">보스 검색
        <input type="search" data-tc-maple-q placeholder="예: 진 힐라, 루시드, 하드" aria-label="보스 검색">
      </label>
    </div>
    <div class="tc-bar tc-actions">
      <button type="button" class="tc-btn" data-tc-maple-preset="ex13">예시 13종</button>
      <button type="button" class="tc-btn" data-tc-maple-preset="top12">주간 상위 12종</button>
      <button type="button" class="tc-btn" data-tc-maple-preset="clear">초기화</button>
      <a class="tc-btn tc-link-btn" href="{esc(hub_href)}#tab-boss">허브 보스 탭 ↗</a>
    </div>
    <div class="tc-result" data-tc-maple-result aria-live="polite">
      <p class="tc-answer"><strong>주간 상위 12종 합계: {esc(format_meso(init_res["sum_week"]))} 메소</strong></p>
      <p>체크한 주간 보스 {init_res["week_count"]}종 중 {len(init_res["top"])}종 반영 ({init_res["party"]}인 기준). 제외 {len(init_res["cut"])}종: {esc(cut_text)}.</p>
      <p>월간(검은 마법사): {esc(format_meso(init_res["sum_month"]))} 메소 (주간 12종 한도와 별도).</p>
    </div>
    <details open><summary>주간 보스 체크 ({v["weekly_cnt"]}종)</summary>
      <div class="tc-boss-grid" data-tc-maple-weekly>{weekly_html}</div>
    </details>
    <details><summary>월간 보스 체크 — 검은 마법사 ({v["monthly_cnt"]}종)</summary>
      <div class="tc-boss-grid" data-tc-maple-monthly>{monthly_html}</div>
    </details>
    <h2>대표 예시</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-example-rows="{len(v["examples"])}">
      <caption>2026-09-17 개편 표 기준 대표 계산 결과입니다.</caption>
      <thead><tr><th scope="col">시나리오</th><th scope="col">인원</th><th scope="col">수익</th><th scope="col">비고</th></tr></thead>
      <tbody>{ex_rows}</tbody></table></div>
    <details><summary>전체 보스 결정석 가격표 ({len(bosses)}종)</summary>
      <div class="tc-scroll"><table class="tc-table" data-tc-boss-rows="{len(bosses)}">
        <caption>단가는 1인(솔플) 기준 메소입니다.</caption>
        <thead><tr><th scope="col">보스</th><th scope="col">난이도</th><th scope="col">주기</th><th scope="col">레벨</th><th scope="col">최대 인원</th><th scope="col">단가(메소)</th></tr></thead>
        <tbody>{price_rows}</tbody></table></div></details>
    {_faq_html(faq)}
    {_099a_source_list(doc_data, "출처 목록(공식 KMS 공지·참고)")}
    <p class="tc-note">비공식 팬 도구입니다. 공식 공지 표({v["official_cnt"]}종)와 커뮤니티 기준 값({v["unverified_cnt"]}종)·처치/파티 규칙을 구분해 표기했습니다. 패치로 가격·판매 한도가 바뀌면 기준일과 함께 갱신합니다.</p>
  </div>
  {embed_json("maple-boss-data", payload)}
</section>"""


def lol_grade_of(score: int) -> str:
    return "S+" if score >= 94 else "S" if score >= 88 else "A" if score >= 80 else "B"


def lol_compare_3pick(champ: dict | None, picks: list, aug_map: dict) -> dict:
    filled = [p for p in picks if p]
    if not champ:
        return {"state": "no-champ", "ranked": [], "missing": filled}
    if len(filled) < 3:
        return {"state": "incomplete", "missing_count": 3 - len(filled), "ranked": [], "missing": []}
    scores = champ.get("augScores") or {}
    rows = [{"name": n, "score": scores.get(n), "aug": aug_map.get(n)} for n in picks[:3]]
    scored = sorted([r for r in rows if isinstance(r["score"], (int, float))],
                    key=lambda r: -r["score"])
    missing = [r for r in rows if not isinstance(r["score"], (int, float))]
    if not scored:
        return {"state": "no-basis", "rows": rows, "ranked": [], "missing": missing}
    best_score = scored[0]["score"]
    best = [r["name"] for r in scored if r["score"] == best_score]
    return {
        "state": "ok",
        "rows": rows,
        "ranked": scored,
        "missing": missing,
        "best": best,
        "ties": len(best) > 1,
    }


def validate_lol_aug(lol_data: dict, doc_data: dict, faq: list, *, label: str) -> dict:
    _need(doc_data.get("id") == LOL_AUG_RENDERER,
          f"{label}: 데이터 id 가 {LOL_AUG_RENDERER} 가 아닙니다.")
    checked = str(doc_data.get("checked_at") or "")
    _need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked)),
          f"{label}: checked_at(YYYY-MM-DD)이 필요합니다.")
    augs = lol_data.get("augments")
    champs = lol_data.get("champs")
    _need(isinstance(augs, list) and len(augs) >= 50, f"{label}: augments 배열이 부족합니다.")
    _need(isinstance(champs, list) and len(champs) >= 20, f"{label}: champs 배열이 부족합니다.")
    _need(isinstance(faq, list) and len(faq) >= 5, f"{label}: FAQ 5문항 이상이 필요합니다.")
    for i, item in enumerate(faq):
        _need(isinstance(item, dict) and item.get("q") and item.get("a"),
              f"{label}: faq[{i}] q/a 누락")
    examples = (doc_data.get("rules") or {}).get("compare_examples") or []
    _need(len(examples) >= 2, f"{label}: rules.compare_examples 2건 이상이 필요합니다.")
    aug_map = {a["name"]: a for a in augs if isinstance(a, dict) and a.get("name")}
    champ_map = {c["name"]: c for c in champs if isinstance(c, dict) and c.get("name")}
    dc = lol_data.get("dataChecked")
    dc_date = str(dc.get("date") or "") if isinstance(dc, dict) else str(dc or "")
    dc_patch = str(dc.get("patch") or "") if isinstance(dc, dict) else ""
    return {
        "checked": checked,
        "version": str(lol_data.get("version") or ""),
        "data_checked": dc_date,
        "mode_patch": dc_patch,
        "augments": augs,
        "champs": champs,
        "aug_map": aug_map,
        "champ_map": champ_map,
        "examples": examples,
    }


def render_lol_aug(lol_data: dict, doc_data: dict, faq: list, *,
                   hub_href: str, label: str, site_name: str = "NEXA") -> str:
    v = validate_lol_aug(lol_data, doc_data, faq, label=label)
    augs, champs = v["augments"], v["champs"]
    aug_sorted = sorted(augs, key=lambda a: (-(a.get("pick") or 0), a.get("name", "")))
    ex0 = v["examples"][0]
    default_champ = ex0.get("champ", "애쉬")
    default_picks = list(ex0.get("picks") or ["보석 건틀릿", "양손잡이", "되풀이"])[:3]
    init_cmp = lol_compare_3pick(v["champ_map"].get(default_champ), default_picks, v["aug_map"])
    if init_cmp["state"] == "ok":
        lead = " · ".join(f'{n} {v["champ_map"][default_champ]["augScores"][n]}점' for n in init_cmp["best"])
        tie_lbl = " 공동 1위" if init_cmp["ties"] else " 1위"
        init_headline = f'{esc(default_champ)}: {esc(lead)}{tie_lbl}'
        init_sub = " · ".join(f'{r["name"]} {r["score"]}점({lol_grade_of(r["score"])})' for r in init_cmp["ranked"])
    else:
        init_headline = "챔피언과 증강 3개를 선택하세요"
        init_sub = ""

    champ_opts = "".join(
        f'<option value="{esc(c["name"])}"{" selected" if c["name"] == default_champ else ""}>{esc(c["name"])} ({esc(c.get("tier", ""))})</option>'
        for c in champs
    ) + '<option value="__other__">그 외 챔피언 (상세 24명 밖)</option>'

    def aug_opts(selected: str) -> str:
        return "".join(
            f'<option value="{esc(a["name"])}"{" selected" if a["name"] == selected else ""}>'
            f'{esc(a["name"])} ({esc(a.get("grade", ""))} · {esc(a.get("tier", ""))})</option>'
            for a in aug_sorted
        )

    pick_sels = "".join(
        f'<label class="tc-inline-field">증강 {idx + 1}'
        f'<select data-tc-lol-pick="{idx}" aria-label="증강 {idx + 1}">{aug_opts(default_picks[idx])}</select></label>'
        for idx in range(3)
    )
    aug_rows = "".join(
        f'<tr data-tc-aug-row="{esc(a["name"])}">'
        f'<th scope="row">{esc(a["name"])}</th>'
        f'<td><span class="tc-badge">{esc(a.get("grade", ""))}</span></td>'
        f'<td><span class="tc-badge" data-tier="{esc(a.get("tier", ""))}">{esc(a.get("tier", ""))}</span></td>'
        f'<td class="tc-num">{float(a.get("pick") or 0):.1f}%</td>'
        f'<td>{esc(a.get("cat", ""))}</td>'
        f'<td>{esc(a.get("effect", ""))}</td></tr>'
        for a in aug_sorted
    )
    ex_rows = "".join(
        f'<tr data-tc-example-row="{idx}"><th scope="row">{esc(ex.get("champ", ""))}</th>'
        f'<td>{esc(" · ".join(ex.get("picks") or []))}</td>'
        f'<td>{esc(ex.get("note", ""))}</td></tr>'
        for idx, ex in enumerate(v["examples"])
    )
    payload = {
        "kind": "lol-aug",
        "version": v["version"],
        "augments": [
            {"name": a["name"], "grade": a.get("grade", ""), "tier": a.get("tier", ""),
             "pick": float(a.get("pick") or 0), "cat": a.get("cat", ""),
             "effect": a.get("effect", ""), "why": a.get("why", ""),
             "aliases": a.get("aliases") or []}
            for a in aug_sorted
        ],
        "champs": [
            {"id": c.get("id", ""), "name": c["name"], "tier": c.get("tier", ""),
             "bestAug": c.get("bestAug", ""), "augScores": c.get("augScores") or {},
             "aliases": c.get("aliases") or []}
            for c in champs
        ],
        "hub": hub_href,
    }
    patch_lbl = f'{v["mode_patch"]} ({v["version"]})' if v.get("mode_patch") else v["version"]
    return brandify(f"""
<section class="nx-card tc" data-tool-content="lol-aram-augment-tier" data-augments-src="/lol/aram-augments.json" data-scores-src="/lol/aram-augment-scores.json" data-live-tier-src="/lol/champion-live-tier.json">
  <div class="nx-cb">
    <p class="tc-meta">허브 증강 {len(augs)}종 · 상세 챔피언 {len(champs)}명 · 패치 {esc(patch_lbl)} · 데이터 기준일 {esc(v["checked"])} (허브 확인 {esc(v["data_checked"])}) · 공식 패치 노트 변경점과 커뮤니티 참고 티어·NEXA 추천 점수를 구분 표기</p>
    <h2>증바람 증강 3택 비교기</h2>
    <p class="tc-note">챔피언을 고르고 게임에 뜬 증강 3개를 선택하면 NEXA 추천 점수 순위를 보여줍니다. 24명 상세 밖 챔피언이나 점수 없는 증강은 우열을 단정하지 않고 등급·효과·픽률만 표시합니다.</p>
    <div class="tc-form">
      <label class="tc-inline-field">챔피언 <select data-tc-lol-champ aria-label="챔피언 선택">{champ_opts}</select></label>
      {pick_sels}
    </div>
    <div class="tc-result" data-tc-lol-result aria-live="polite">
      <p class="tc-answer"><strong>{init_headline}</strong></p>
      <p>{esc(init_sub)}</p>
      <p class="tc-note">※ 추천 점수는 실경기 승률이 아닙니다.</p>
    </div>
    <h2>아수라장 증강 티어표 ({len(augs)}종)</h2>
    <div class="tc-bar">
      <label class="tc-inline-field tc-grow">검색 <input type="search" data-tc-lol-q placeholder="증강명 · 초성 별칭 · 효과" aria-label="증강 검색"></label>
      <label class="tc-inline-field">등급 <select data-tc-lol-grade aria-label="등급 필터">
        <option value="전체">전체</option><option value="프리즘">프리즘</option><option value="골드">골드</option><option value="실버">실버</option>
      </select></label>
      <label class="tc-inline-field">티어 <select data-tc-lol-tier aria-label="티어 필터">
        <option value="전체">전체</option><option value="S">S</option><option value="A">A</option><option value="B">B</option><option value="C">C</option><option value="D">D</option>
      </select></label>
      <label class="tc-inline-field">정렬 <select data-tc-lol-sort aria-label="정렬 기준">
        <option value="pick">픽률순</option><option value="tier">티어순</option><option value="name">이름순</option>
      </select></label>
    </div>
    <div class="tc-bar tc-actions">
      <span class="tc-count" data-tc-lol-count>{len(augs)}종 표시</span>
      <a class="tc-btn tc-link-btn" href="{esc(hub_href)}#tab-augments">허브 증강 탭 ↗</a>
    </div>
    <div class="tc-scroll tc-aug-scroll"><table class="tc-table">
      <caption>허브 등록 {len(augs)}종 기준(전체 239종의 부분 집합). 티어·픽률은 공개 참고 자료 기준이며 Riot 공식 승률이 아닙니다.</caption>
      <thead><tr><th scope="col">증강</th><th scope="col">등급</th><th scope="col">티어</th><th scope="col">픽률</th><th scope="col">분류</th><th scope="col">효과</th></tr></thead>
      <tbody data-tc-lol-rows>{aug_rows}</tbody></table></div>
    <details><summary>3택 비교 대표 예시 ({len(v["examples"])}건)</summary>
      <div class="tc-scroll"><table class="tc-table" data-tc-example-rows="{len(v["examples"])}">
        <thead><tr><th scope="col">챔피언</th><th scope="col">후보 3개</th><th scope="col">결과</th></tr></thead>
        <tbody>{ex_rows}</tbody></table></div></details>
    {_faq_html(faq)}
    {_099a_source_list(doc_data, "출처 목록(Riot 공식 패치 노트·참고)")}
    <p class="tc-note">비공식 팬 도구입니다. 챔피언 점수는 NEXA 추천이며 실경기 표본 승률이 아닙니다. 패치 26.24에서 변경된 증강 중 허브에 없는 5종은 추후 대조 후 반영합니다.</p>
  </div>
  {embed_json("lol-aug-data", payload)}
</section>""", site_name)



# ------------------------------------------------- 101-B ARC·STS2 도구
# 허브 JSON(#arc-data/#st-data)이 SSOT, docs/100a 마커가 규칙·예시·FAQ·출처 원본입니다.
# 수치를 이 모듈에 다시 적지 않고, 예시는 원본 재계산과 대조해 검증합니다.

import math as _math


def _doc_faq_check(faq: list, label: str) -> None:
    _need(isinstance(faq, list) and len(faq) >= 5, f"{label}: FAQ 5문항 이상이 필요합니다.")
    for i, item in enumerate(faq):
        _need(isinstance(item, dict) and item.get("q") and item.get("a"),
              f"{label}: faq[{i}] q/a 누락")


def arc_num_of(value):
    m = re.search(r"[0-9]+(?:\.[0-9]+)?", str(value if value is not None else ""))
    return float(m.group(0)) if m else None


def arc_dps(w: dict):
    dmg, rpm = arc_num_of(w.get("dmg")), arc_num_of(w.get("rpm"))
    if dmg is None or rpm is None:
        return None
    return round(dmg * rpm / 60 * 10) / 10


def arc_mag_dmg(w: dict):
    dmg, mag = arc_num_of(w.get("dmg")), arc_num_of(w.get("mag"))
    if dmg is None or mag is None:
        return None
    return round(dmg * mag * 10) / 10


def _arc_metric(w: dict, metric: str):
    if metric == "dps":
        return arc_dps(w)
    if metric == "magdmg":
        return arc_mag_dmg(w)
    if metric == "range":
        v = w.get("range")
        return float(v) if isinstance(v, (int, float)) else None
    if metric == "dmg":
        return arc_num_of(w.get("dmg"))
    return None


def _arc_conditional(w: dict, metric: str) -> bool:
    fields = {"dps": ("dmg", "rpm"), "magdmg": ("dmg", "mag"),
              "dmg": ("dmg",), "range": ()}.get(metric, ())
    return any("(" in str(w.get(f) or "") for f in fields)


def arc_compare(picked: list, metric: str, weapon_map: dict) -> dict:
    """허브 cmpWinner() 규칙: 2정 미만 lt2 · 괄호 조건부 conditional · 결측 missing · 동률 tie."""
    names = [n for n in (picked or []) if n]
    if len(names) < 2:
        return {"state": "lt2", "winner": None, "diff": None, "values": {}}
    a, b = names[0], names[1]
    wa, wb = weapon_map.get(a), weapon_map.get(b)
    if not wa or not wb:
        return {"state": "missing", "winner": None, "diff": None, "values": {}}
    values = {a: _arc_metric(wa, metric), b: _arc_metric(wb, metric)}
    if _arc_conditional(wa, metric) or _arc_conditional(wb, metric):
        return {"state": "conditional", "winner": None, "diff": None, "values": values}
    if values[a] is None or values[b] is None:
        return {"state": "missing", "winner": None, "diff": None, "values": values}
    if values[a] == values[b]:
        return {"state": "tie", "winner": None, "diff": 0.0, "values": values}
    winner = a if values[a] > values[b] else b
    return {"state": "ok", "winner": winner,
            "diff": round(abs(values[a] - values[b]) * 10) / 10, "values": values}


def arc_loadout(planner: dict, weapon_map: dict, aug_id: str, shield_id: str,
                w1: str, w2: str, ammo_count) -> dict:
    augs = {a["id"]: a for a in planner.get("augments") or []}
    shields = {s["id"]: s for s in planner.get("shields") or []}
    ammo_map = planner.get("ammo") or {}
    aug, shield = augs.get(aug_id), shields.get(shield_id)
    primary, secondary = weapon_map.get(w1), weapon_map.get(w2)
    if not aug or not shield or not primary:
        return {"state": "missing"}
    try:
        count = max(0, min(100000, int(ammo_count)))
    except (TypeError, ValueError):
        count = 0
    ammo = ammo_map.get(primary.get("ammo")) or {}
    weight = round(count * float(ammo.get("w") or 0) * 100) / 100
    stack = int(ammo.get("stack") or 0)
    stacks = _math.ceil(count / stack) if stack and count else 0
    compatible = shield_id in (aug.get("shields") or [])
    limit = float(aug.get("limit") or 0)
    warn = "incompatible" if not compatible else (
        "weight" if limit and weight > limit * 0.7 else "none")
    return {
        "state": "ok", "aug": aug, "shield": shield, "primary": primary,
        "secondary": secondary, "ammo": count, "ammo_info": ammo,
        "limit": aug.get("limit"), "slots": aug.get("slots"),
        "weight": weight, "stacks": stacks, "compatible": compatible,
        "warn": warn,
        "secondary_ammo_differs": bool(secondary)
        and secondary.get("ammo") != primary.get("ammo"),
    }


_ARC_TIER_RANK = {"S": 0, "A": 1, "B": 2, "C": 3, "✗": 4}


def arc_filter_weapons(weapons: list, *, q: str = "", cls: str = "",
                       ammo: str = "", pvp: str = "", pve: str = "",
                       sort: str = "dps") -> list:
    query = str(q or "").strip().lower()
    out = []
    for w in weapons or []:
        if cls and cls != "전체" and w.get("cls") != cls:
            continue
        if ammo and ammo != "전체" and w.get("ammo") != ammo:
            continue
        if pvp and pvp != "전체" and w.get("pvp") != pvp:
            continue
        if pve and pve != "전체" and w.get("pve") != pve:
            continue
        if query:
            hay = " ".join(str(w.get(k) or "") for k in ("n", "cls", "ammo", "rar")).lower()
            if query not in hay:
                continue
        out.append(w)
    if sort == "name":
        out.sort(key=lambda w: str(w.get("n") or ""))
    elif sort in ("pvp", "pve"):
        out.sort(key=lambda w: (_ARC_TIER_RANK.get(w.get(sort), 9),
                                -(arc_dps(w) or 0), str(w.get("n") or "")))
    elif sort == "range":
        out.sort(key=lambda w: (-(w["range"] if isinstance(w.get("range"), (int, float)) else -1),
                                str(w.get("n") or "")))
    elif sort == "magdmg":
        out.sort(key=lambda w: (-(arc_mag_dmg(w) or 0), str(w.get("n") or "")))
    else:
        out.sort(key=lambda w: (-(arc_dps(w) or 0), str(w.get("n") or "")))
    return out


def validate_arc(arc_data: dict, doc_data: dict, faq: list, *, label: str) -> dict:
    _need(doc_data.get("id") == ARC_RENDERER,
          f"{label}: 데이터 id 가 {ARC_RENDERER} 가 아닙니다.")
    checked = str(doc_data.get("checked_at") or "")
    _need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked)),
          f"{label}: checked_at(YYYY-MM-DD)이 필요합니다.")
    weapons = arc_data.get("weapons")
    _need(isinstance(weapons, list) and len(weapons) == 26,
          f"{label}: #arc-data weapons 26종이 필요합니다.")
    for idx, w in enumerate(weapons):
        _need(isinstance(w, dict) and w.get("n") and w.get("cls") and w.get("ammo")
              and w.get("pvp") and w.get("pve"),
              f"{label}: weapons[{idx}] 형식 오류")
    _doc_faq_check(faq, label)
    planner = doc_data.get("planner_options") or {}
    _need(len(planner.get("augments") or []) == 10
          and len(planner.get("shields") or []) == 3
          and len(planner.get("ammo") or {}) == 6
          and len(planner.get("quick") or []) == 10,
          f"{label}: planner_options 증강10·방패3·탄약6·퀵10 이 필요합니다.")
    weapon_map = {w["n"]: w for w in weapons}
    # 문서 weapon_table 이 허브 재계산과 같은지 대조 (날조·드리프트 방지)
    table = doc_data.get("weapon_table") or []
    _need(len(table) == 26, f"{label}: weapon_table 26행이 필요합니다.")
    for row in table:
        hub_w = weapon_map.get(row.get("n"))
        _need(hub_w is not None, f"{label}: weapon_table {row.get('n')} 허브에 없음")
        _need(row.get("pvp") == hub_w.get("pvp") and row.get("pve") == hub_w.get("pve"),
              f"{label}: {row.get('n')} 티어가 허브와 다릅니다.")
        _need(abs(float(row.get("dps")) - (arc_dps(hub_w) or 0)) < 0.05
              and abs(float(row.get("magdmg")) - (arc_mag_dmg(hub_w) or 0)) < 0.05,
              f"{label}: {row.get('n')} DPS/탄창피해 재계산 불일치")
    compare_examples = doc_data.get("compare_examples") or []
    planner_examples = doc_data.get("planner_examples") or []
    _need(len(compare_examples) >= 4 and len(planner_examples) >= 4,
          f"{label}: 비교·플래너 예시가 부족합니다.")
    for ex in compare_examples:
        res = arc_compare(ex.get("weapons") or [], ex.get("metric") or "dps", weapon_map)
        _need(res["state"] == ex.get("state") and res["winner"] == ex.get("winner"),
              f"{label}: compare_examples {ex.get('weapons')} 재계산 불일치")
        if ex.get("diff") is not None:
            _need(abs(float(res["diff"]) - float(ex["diff"])) < 0.05,
                  f"{label}: compare_examples {ex.get('weapons')} diff 불일치")
    for ex in planner_examples:
        res = arc_loadout(planner, weapon_map, ex.get("aug"), ex.get("shield"),
                          ex.get("w1"), ex.get("w2"), ex.get("ammo"))
        _need(res.get("state") == "ok"
              and abs(float(res["weight"]) - float(ex["weight"])) < 0.005
              and res["stacks"] == ex["stacks"]
              and res["compatible"] == ex["compatible"]
              and res["warn"] == ex["warn"]
              and res["secondary_ammo_differs"] == ex["secondary_ammo_differs"],
              f"{label}: planner_examples {ex.get('name')} 재계산 불일치")
    meta = doc_data.get("data_meta") or {}
    return {
        "checked": checked, "weapons": weapons, "weapon_map": weapon_map,
        "planner": planner, "compare_examples": compare_examples,
        "planner_examples": planner_examples,
        "basis_version": str(meta.get("hub_basis_version") or ""),
        "basis_date": str(meta.get("hub_basis_date") or ""),
        "tier_basis": str(meta.get("hub_tier_basis") or ""),
        "dual_s": list(meta.get("dual_s_tier_weapons") or []),
        "default": meta.get("planner_default") or {},
    }


def _fmt1(value) -> str:
    if value is None:
        return "—"
    return f"{float(value):.1f}"


def render_arc(arc_data: dict, doc_data: dict, faq: list, *,
               hub_href: str, label: str, site_name: str = "NEXA") -> str:
    v = validate_arc(arc_data, doc_data, faq, label=label)
    weapons, planner = v["weapons"], v["planner"]
    ammo_map = planner["ammo"]
    ordered = arc_filter_weapons(weapons, sort="dps")
    init_cmp = arc_compare(["Torrente", "Bobcat"], "dps", v["weapon_map"])
    dflt = v["default"]
    init_plan = arc_loadout(planner, v["weapon_map"], dflt.get("aug", "loot1"),
                            dflt.get("shield", "light"), dflt.get("w1", "Ferro"),
                            dflt.get("w2", "Stitcher"), dflt.get("ammo", 120))

    def weapon_opts(selected: str) -> str:
        return "".join(
            f'<option value="{esc(w["n"])}"{" selected" if w["n"] == selected else ""}>'
            f'{esc(w["n"])} ({esc(w["cls"])})</option>' for w in weapons)

    def tier_badge(tier: str) -> str:
        return f'<span class="tc-badge" data-tier="{esc(tier)}">{esc(tier)}</span>'

    rows = "".join(
        f'<tr data-tc-weapon-row="{esc(w["n"])}"><th scope="row">{esc(w["n"])}</th>'
        f'<td>{esc(w["cls"])}</td>'
        f'<td>{esc((ammo_map.get(w["ammo"]) or {}).get("label", w["ammo"]))}'
        f' <small>관통 {esc((ammo_map.get(w["ammo"]) or {}).get("pen", ""))}</small></td>'
        f'<td>{esc(w.get("rar", ""))}</td>'
        f'<td>{tier_badge(w["pvp"])}</td><td>{tier_badge(w["pve"])}</td>'
        f'<td class="tc-num">{esc(w.get("dmg", ""))}</td>'
        f'<td class="tc-num">{esc(w.get("rpm", ""))}</td>'
        f'<td class="tc-num">{esc(w.get("mag", ""))}</td>'
        f'<td class="tc-num">{_fmt1(arc_dps(w))}</td>'
        f'<td class="tc-num">{_fmt1(arc_mag_dmg(w))}</td>'
        f'<td class="tc-num">{_fmt1(w.get("range"))}</td></tr>'
        for w in ordered)
    classes = sorted({w["cls"] for w in weapons})
    cls_opts = '<option value="전체">전체</option>' + "".join(
        f'<option value="{esc(c)}">{esc(c)}</option>' for c in classes)
    ammo_opts = '<option value="전체">전체</option>' + "".join(
        f'<option value="{esc(k)}">{esc(info.get("label", k))}</option>'
        for k, info in ammo_map.items())
    aug_opts = "".join(
        f'<option value="{esc(a["id"])}"{" selected" if a["id"] == dflt.get("aug") else ""}>'
        f'{esc(a["n"])} (한도 {esc(a["limit"])} · {esc(a["slots"])}칸)</option>'
        for a in planner["augments"])
    shield_opts = "".join(
        f'<option value="{esc(s["id"])}"{" selected" if s["id"] == dflt.get("shield") else ""}>'
        f'{esc(s["n"])} (충전 {esc(s["charge"])} · 경감 {esc(s["mit"])})</option>'
        for s in planner["shields"])
    metric_labels = {"dps": "이론 DPS", "magdmg": "한 탄창 피해",
                     "range": "사거리", "dmg": "피해"}
    ex_rows = "".join(
        f'<tr data-tc-example-row="{idx}"><th scope="row">'
        f'{esc(" vs ".join(ex.get("weapons") or []))}</th>'
        f'<td>{esc(metric_labels.get(ex.get("metric"), ex.get("metric", "")))}</td>'
        f'<td>{esc(ex.get("winner") or {"conditional": "조건부 수치라 판정 없음",
                                        "lt2": "2정 미만이라 판정 없음"}.get(ex.get("state"), "판정 없음"))}'
        f'{(" +" + _fmt1(ex.get("diff"))) if ex.get("diff") is not None else ""}</td></tr>'
        for idx, ex in enumerate(v["compare_examples"]))
    aug_names = {a["id"]: a["n"] for a in planner["augments"]}
    shield_names = {s["id"]: s["n"] for s in planner["shields"]}
    plan_rows = "".join(
        f'<tr data-tc-plan-row="{idx}"><th scope="row">{esc(ex.get("name", ""))}</th>'
        f'<td>{esc(aug_names.get(ex.get("aug"), ex.get("aug", "")))} · '
        f'{esc(shield_names.get(ex.get("shield"), ex.get("shield", "")))}</td>'
        f'<td>{esc(ex.get("w1", ""))} + {esc(ex.get("w2", ""))}</td>'
        f'<td class="tc-num">{esc(ex.get("ammo", ""))}발 · {_fmt1(ex.get("weight"))} / '
        f'중량 한도 {esc(ex.get("limit", ""))} · {esc(ex.get("stacks", ""))}스택</td>'
        f'<td>{esc({"none": "경고 없음", "weight": "무게 경고",
                    "incompatible": "방패 호환 오류"}.get(ex.get("warn"), ex.get("warn", "")))}</td></tr>'
        for idx, ex in enumerate(v["planner_examples"]))
    payload = {
        "kind": "arc-weapon-loadout",
        "weapons": [
            {"n": w["n"], "cls": w["cls"], "ammo": w["ammo"],
             "ammoLabel": (ammo_map.get(w["ammo"]) or {}).get("label", w["ammo"]),
             "pen": (ammo_map.get(w["ammo"]) or {}).get("pen", ""),
             "rar": w.get("rar", ""), "pvp": w["pvp"], "pve": w["pve"],
             "dmg": w.get("dmg", ""), "rpm": w.get("rpm", ""), "mag": w.get("mag", ""),
             "range": w.get("range"), "dps": arc_dps(w), "magdmg": arc_mag_dmg(w)}
            for w in weapons],
        "planner": planner,
        "default": dflt,
        "hub": hub_href,
    }
    dual_s = " · ".join(v["dual_s"]) or "없음"
    return brandify(f"""
<section class="nx-card tc" data-tool-content="arc-raiders-weapon-loadout-tier">
  <div class="nx-cb">
    <p class="tc-meta">무기 {len(weapons)}종 · PvP·PvE 동시 S티어 {esc(dual_s)} · <span class="tc-badge" data-official="true">공식</span> {esc(v["basis_version"])} ({esc(v["basis_date"])}) 패치 기준 · <span class="tc-badge" data-official="false">참고</span> 티어·수치는 {esc(v["tier_basis"])} 기준 커뮤니티 집계 편집값 · 데이터 기준일 {esc(v["checked"])}</p>
    <h2>무기 2정 스펙 비교</h2>
    <p class="tc-note">이론 DPS는 전탄 명중·재장전 제외 값입니다. 괄호 조건부 수치(예: 16 (8×2))가 섞이면 우열을 단정하지 않습니다.</p>
    <div class="tc-bar">
      <label class="tc-inline-field">무기 1 <select data-tc-arc-cmp="0" aria-label="비교 무기 1">{weapon_opts("Torrente")}</select></label>
      <label class="tc-inline-field">무기 2 <select data-tc-arc-cmp="1" aria-label="비교 무기 2">{weapon_opts("Bobcat")}</select></label>
      <label class="tc-inline-field">기준 <select data-tc-arc-metric aria-label="비교 기준">
        <option value="dps" selected>이론 DPS</option><option value="magdmg">한 탄창 피해</option>
        <option value="range">사거리</option><option value="dmg">피해</option></select></label>
    </div>
    <div class="tc-result" data-tc-arc-cmp-result aria-live="polite">
      <p class="tc-answer"><strong>Torrente 이론 DPS {_fmt1(init_cmp["values"].get("Torrente"))} · Bobcat {_fmt1(init_cmp["values"].get("Bobcat"))} — Torrente +{_fmt1(init_cmp["diff"])}</strong></p>
      <p>한 탄창 피해는 Renegade 280.0이 Anvil 240.0보다 큽니다. PvP·PvE 모두 S티어는 {esc(dual_s)}뿐입니다.</p>
    </div>
    <h2>무기 티어표 ({len(weapons)}종)</h2>
    <div class="tc-bar">
      <label class="tc-inline-field tc-grow">검색 <input type="search" data-tc-arc-q placeholder="무기명 · 분류 · 탄약" aria-label="무기 검색"></label>
      <label class="tc-inline-field">분류 <select data-tc-arc-cls aria-label="분류 필터">{cls_opts}</select></label>
      <label class="tc-inline-field">탄약 <select data-tc-arc-ammo aria-label="탄약 필터">{ammo_opts}</select></label>
      <label class="tc-inline-field">PvP <select data-tc-arc-pvp aria-label="PvP 티어 필터">
        <option value="전체">전체</option><option value="S">S</option><option value="A">A</option>
        <option value="B">B</option><option value="C">C</option><option value="✗">✗</option></select></label>
      <label class="tc-inline-field">PvE <select data-tc-arc-pve aria-label="PvE 티어 필터">
        <option value="전체">전체</option><option value="S">S</option><option value="A">A</option>
        <option value="B">B</option><option value="C">C</option></select></label>
      <label class="tc-inline-field">정렬 <select data-tc-arc-sort aria-label="정렬 기준">
        <option value="dps">DPS순</option><option value="magdmg">탄창 피해순</option>
        <option value="range">사거리순</option><option value="pvp">PvP 티어순</option>
        <option value="pve">PvE 티어순</option><option value="name">이름순</option></select></label>
    </div>
    <div class="tc-bar tc-actions">
      <span class="tc-count" data-tc-arc-count>{len(weapons)}종 표시</span>
      <a class="tc-btn tc-link-btn" href="{esc(hub_href)}#tab-weapons">허브 무기 탭 ↗</a>
    </div>
    <div class="tc-scroll tc-long-scroll"><table class="tc-table">
      <caption>PvP ✗는 PvP 사용 불가 표기입니다. 티어·수치는 공식 통계가 아닌 참고용 NEXA 값입니다.</caption>
      <thead><tr><th scope="col">무기</th><th scope="col">분류</th><th scope="col">탄약</th>
      <th scope="col">희귀도</th><th scope="col">PvP</th><th scope="col">PvE</th>
      <th scope="col">피해</th><th scope="col">연사</th><th scope="col">탄창</th>
      <th scope="col">DPS</th><th scope="col">탄창 피해</th><th scope="col">사거리</th></tr></thead>
      <tbody data-tc-arc-rows>{rows}</tbody></table></div>
    <h2>로드아웃 무게·방패·탄약 호환 계산기</h2>
    <p class="tc-note">주무기 탄약 무게만 계산합니다(보조무기 탄약 미포함). 한도의 70%를 넘으면 무게 경고, 증강과 방패가 맞지 않으면 호환 오류를 먼저 보여줍니다.</p>
    <div class="tc-bar">
      <label class="tc-inline-field">증강 <select data-tc-arc-aug aria-label="증강 선택">{aug_opts}</select></label>
      <label class="tc-inline-field">방패 <select data-tc-arc-shield aria-label="방패 선택">{shield_opts}</select></label>
      <label class="tc-inline-field">주무기 <select data-tc-arc-w1 aria-label="주무기 선택">{weapon_opts(dflt.get("w1", "Ferro"))}</select></label>
      <label class="tc-inline-field">보조무기 <select data-tc-arc-w2 aria-label="보조무기 선택">{weapon_opts(dflt.get("w2", "Stitcher"))}</select></label>
      <label class="tc-inline-field">주무기 탄약(발) <input type="number" min="0" step="10" value="{esc(dflt.get("ammo", 120))}" data-tc-arc-ammo-count aria-label="주무기 탄약 수"></label>
    </div>
    <div class="tc-result" data-tc-arc-plan-result aria-live="polite">
      <p class="tc-answer"><strong>{esc(dflt.get("w1", "Ferro"))} 탄약 {esc(dflt.get("ammo", 120))}발 무게 {_fmt1(init_plan.get("weight"))} · 중량 한도 {esc(init_plan.get("limit"))} · {esc(init_plan.get("stacks"))}스택</strong></p>
      <p>방패 호환 정상 · 경고 없음. 보조무기 {esc(dflt.get("w2", "Stitcher"))}는 탄약 종류가 달라 별도 탄약이 필요합니다.</p>
    </div>
    <details><summary>비교·로드아웃 대표 예시 ({len(v["compare_examples"]) + len(v["planner_examples"])}건)</summary>
      <div class="tc-scroll"><table class="tc-table">
        <thead><tr><th scope="col">비교</th><th scope="col">기준</th><th scope="col">결과</th></tr></thead>
        <tbody>{ex_rows}</tbody></table></div>
      <div class="tc-scroll"><table class="tc-table">
        <thead><tr><th scope="col">로드아웃</th><th scope="col">증강 · 방패</th><th scope="col">무기</th>
        <th scope="col">탄약 무게</th><th scope="col">경고</th></tr></thead>
        <tbody>{plan_rows}</tbody></table></div>
      <p class="tc-note">퀵 슬롯 후보: {esc(" · ".join(planner["quick"]))}</p>
    </details>
    {_faq_html(faq)}
    {_099a_source_list(doc_data, "출처 목록(공식 패치 노트·참고)")}
    <p class="tc-note">비공식 팬 도구입니다. 공식 패치 버전·일자와 커뮤니티 참고 티어·수치를 배지로 구분했습니다. 패치로 수치가 바뀌면 기준일과 함께 갱신합니다.</p>
  </div>
  {embed_json("arc-weapon-data", payload)}
</section>""", site_name)


_STS2_TIER_RANK = {"S": 0, "A": 1, "B": 2, "-": 3}


def sts2_flat_cards(chars: list) -> list:
    out = []
    for c in chars or []:
        for card in c.get("cards") or []:
            row = dict(card)
            row["char"] = c.get("id", "")
            row["charKo"] = c.get("ko", "")
            row["beta"] = bool(c.get("beta"))
            out.append(row)
    return out


def sts2_filter_cards(cards: list, *, q: str = "", char: str = "",
                      tier: str = "", kind: str = "", cost: str = "",
                      sort: str = "tier") -> list:
    query = str(q or "").strip().lower()
    out = []
    for card in cards or []:
        if char and char != "전체" and card.get("char") != char:
            continue
        if tier and tier != "전체" and card.get("t") != tier:
            continue
        if kind and kind != "전체" and card.get("k") != kind:
            continue
        if cost and cost != "전체" and str(card.get("c")) != str(cost):
            continue
        if query:
            hay = " ".join(str(card.get(k) or "")
                           for k in ("n", "charKo", "k", "r", "d")).lower()
            if query not in hay:
                continue
        out.append(card)
    if sort == "name":
        out.sort(key=lambda c: str(c.get("n") or ""))
    elif sort == "cost":
        def cost_key(c):
            v = arc_num_of(c.get("c"))
            return (99 if v is None else v, _STS2_TIER_RANK.get(c.get("t"), 9),
                    str(c.get("n") or ""))
        out.sort(key=cost_key)
    else:
        out.sort(key=lambda c: (_STS2_TIER_RANK.get(c.get("t"), 9),
                                str(c.get("charKo") or ""), str(c.get("n") or "")))
    return out


def sts2_deck_summary(char: dict, arche_id: str = "") -> dict:
    if not char:
        return {"state": "missing"}
    arche_list = char.get("arche") or []
    arche = next((a for a in arche_list if a.get("id") == arche_id),
                 arche_list[0] if arche_list else None)
    cards = char.get("cards") or []
    tier_counts = {t: sum(1 for c in cards if c.get("t") == t)
                   for t in ("S", "A", "B", "-")}
    return {
        "state": "ok", "char": char, "arche": arche,
        "s_cards": [c["n"] for c in cards if c.get("t") == "S"],
        "tier_counts": tier_counts, "card_count": len(cards),
    }


def validate_sts2(st_data: dict, doc_data: dict, faq: list, *, label: str) -> dict:
    _need(doc_data.get("id") == STS2_RENDERER,
          f"{label}: 데이터 id 가 {STS2_RENDERER} 가 아닙니다.")
    checked = str(doc_data.get("checked_at") or "")
    _need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked)),
          f"{label}: checked_at(YYYY-MM-DD)이 필요합니다.")
    chars = list(st_data.get("chars") or [])
    fool = st_data.get("fool")
    _need(len(chars) == 5 and isinstance(fool, dict),
          f"{label}: #st-data 정식 캐릭터 5명+더 풀 베타가 필요합니다.")
    all_chars = chars + [fool]
    cards = sts2_flat_cards(all_chars)
    arche_count = sum(len(c.get("arche") or []) for c in all_chars)
    relic_count = sum(len(c.get("relics") or []) for c in all_chars)
    _need(len(cards) == 71, f"{label}: 카드 71항목이 필요합니다(현재 {len(cards)}).")
    _need(arche_count == 22, f"{label}: 아키타입 22종이 필요합니다(현재 {arche_count}).")
    _need(relic_count == 48, f"{label}: 유물 48항목이 필요합니다(현재 {relic_count}).")
    _doc_faq_check(faq, label)
    meta = st_data.get("meta") or {}
    doc_meta = doc_data.get("data_meta") or {}
    _need(str(meta.get("main") or "") == str(doc_meta.get("main_version") or "")
          and str(meta.get("beta") or "") == str(doc_meta.get("beta_version") or ""),
          f"{label}: 허브 meta 버전이 문서와 다릅니다.")
    doc_chars = {c.get("id"): c for c in doc_data.get("characters") or []}
    _need(len(doc_chars) == 6, f"{label}: 문서 characters 6명이 필요합니다.")
    for c in all_chars:
        dc = doc_chars.get(c.get("id"))
        _need(dc is not None and dc.get("hp") == c.get("hp")
              and dc.get("card_count") == len(c.get("cards") or [])
              and dc.get("archetype_count") == len(c.get("arche") or []),
              f"{label}: {c.get('id')} 문서·허브 불일치")
        s_cards = [x["n"] for x in c.get("cards") or [] if x.get("t") == "S"]
        _need(dc.get("s_cards") == s_cards,
              f"{label}: {c.get('id')} S카드 목록 불일치")
    return {
        "checked": checked, "chars": chars, "fool": fool, "all_chars": all_chars,
        "cards": cards, "arche_count": arche_count, "relic_count": relic_count,
        "meta": meta, "doc_meta": doc_meta,
        "discrepancies": doc_data.get("discrepancies") or [],
    }


def render_sts2(st_data: dict, doc_data: dict, faq: list, *,
                hub_href: str, label: str, site_name: str = "NEXA") -> str:
    v = validate_sts2(st_data, doc_data, faq, label=label)
    all_chars, cards = v["all_chars"], v["cards"]
    ordered = sts2_filter_cards(cards, sort="tier")
    init = sts2_deck_summary(all_chars[0])

    def tier_badge(tier: str) -> str:
        label_text = "미평가" if tier == "-" else tier
        return f'<span class="tc-badge" data-tier="{esc(tier)}">{esc(label_text)}</span>'

    char_rows = "".join(
        f'<tr data-tc-char-row="{esc(c["id"])}"><th scope="row">{esc(c["ko"])} '
        f'<small>{esc(c.get("en", ""))}</small>'
        f'{" <span class=\"tc-badge\" data-official=\"false\">베타</span>" if c.get("beta") else ""}</th>'
        f'<td>{esc(c.get("tag", ""))}</td>'
        f'<td class="tc-num">{esc(c.get("hp", ""))} ({esc(c.get("hp2", ""))})</td>'
        f'<td class="tc-num">{esc(c.get("energy", ""))}</td>'
        f'<td>{esc((c.get("relic") or {}).get("n", ""))}</td>'
        f'<td>{esc(c.get("unlock", ""))}</td>'
        f'<td>{esc(" · ".join(x["n"] for x in c.get("cards") or [] if x.get("t") == "S") or "미평가")}</td></tr>'
        for c in all_chars)
    card_rows = "".join(
        f'<tr data-tc-card-row="{esc(c["n"])}"><th scope="row">{esc(c["n"])}</th>'
        f'<td>{esc(c["charKo"])}{" (베타)" if c.get("beta") else ""}</td>'
        f'<td>{tier_badge(c.get("t", "-"))}</td>'
        f'<td class="tc-num">{esc(c.get("c", ""))}</td>'
        f'<td>{esc(c.get("k", ""))}</td><td>{esc(c.get("r", ""))}</td>'
        f'<td>{esc(c.get("d", ""))}</td></tr>'
        for c in ordered)
    arche_rows = "".join(
        f'<tr data-tc-arche-row="{esc(c["id"])}:{esc(a.get("id", ""))}">'
        f'<th scope="row">{esc(c["ko"])}</th><td><strong>{esc(a.get("name", ""))}</strong>'
        f' <small>{esc(a.get("lvl", ""))}</small></td>'
        f'<td>{esc(a.get("win", ""))}</td>'
        f'<td>{esc(" · ".join(a.get("core") or []))}</td>'
        f'<td>{esc(" · ".join(a.get("ext") or []))}</td></tr>'
        for c in all_chars for a in c.get("arche") or [])
    char_opts = '<option value="전체">전체</option>' + "".join(
        f'<option value="{esc(c["id"])}">{esc(c["ko"])}{" (베타)" if c.get("beta") else ""}</option>'
        for c in all_chars)
    deck_char_opts = "".join(
        f'<option value="{esc(c["id"])}"{" selected" if c["id"] == all_chars[0]["id"] else ""}>'
        f'{esc(c["ko"])}{" (베타)" if c.get("beta") else ""}</option>'
        for c in all_chars)
    arche_opts = "".join(
        f'<option value="{esc(a.get("id", ""))}">{esc(a.get("name", ""))}</option>'
        for a in all_chars[0].get("arche") or [])
    costs = sorted({str(c.get("c")) for c in cards},
                   key=lambda x: (99 if arc_num_of(x) is None else arc_num_of(x), x))
    cost_opts = '<option value="전체">전체</option>' + "".join(
        f'<option value="{esc(c)}">{esc(c)}</option>' for c in costs)
    discrepancy_note = ""
    if v["discrepancies"]:
        names = " · ".join(str(d.get("card")) for d in v["discrepancies"])
        discrepancy_note = (
            f'<p class="tc-note"><span class="tc-badge" data-official="false">참고</span> '
            f'더 풀 카드 {esc(names)}는 허브 수치가 공식 베타 패치 공지와 어긋나 '
            f'아래 표는 허브 기준값 그대로입니다. 공식 공지를 함께 확인하세요.</p>')
    payload = {
        "kind": "sts2-card-character",
        "characters": [
            {"id": c["id"], "ko": c["ko"], "en": c.get("en", ""),
             "beta": bool(c.get("beta")), "tag": c.get("tag", ""),
             "hp": c.get("hp"), "hp2": c.get("hp2"), "energy": c.get("energy"),
             "relic": (c.get("relic") or {}).get("n", ""),
             "unlock": c.get("unlock", ""), "deck": c.get("deck") or [],
             "arche": c.get("arche") or []}
            for c in all_chars],
        "cards": [
            {"n": c["n"], "char": c["char"], "charKo": c["charKo"],
             "beta": c["beta"], "t": c.get("t", "-"), "c": str(c.get("c", "")),
             "k": c.get("k", ""), "r": c.get("r", ""), "d": c.get("d", "")}
            for c in cards],
        "hub": hub_href,
    }
    init_arche = init.get("arche") or {}
    return brandify(f"""
<section class="nx-card tc" data-tool-content="sts2-card-character-tier">
  <div class="nx-cb">
    <p class="tc-meta">캐릭터 {len(all_chars)}명(정식 {len(v["chars"])}명 + 더 풀 베타) · 핵심 카드 {len(cards)}항목 · 아키타입 {v["arche_count"]}종 · 유물 {v["relic_count"]}항목 · <span class="tc-badge" data-official="true">공식</span> 정식 {esc(v["meta"].get("main", ""))} · 베타 {esc(v["meta"].get("beta", ""))} · <span class="tc-badge" data-official="false">참고</span> 카드 티어는 NEXA 평가 · 데이터 기준일 {esc(v["checked"])}</p>
    <h2>캐릭터·아키타입 덱 요약</h2>
    <div class="tc-bar">
      <label class="tc-inline-field">캐릭터 <select data-tc-sts2-deck-char aria-label="덱 요약 캐릭터">{deck_char_opts}</select></label>
      <label class="tc-inline-field">아키타입 <select data-tc-sts2-deck-arche aria-label="덱 요약 아키타입">{arche_opts}</select></label>
    </div>
    <div class="tc-result" data-tc-sts2-deck-result aria-live="polite">
      <p class="tc-answer"><strong>{esc(all_chars[0]["ko"])} · {esc(init_arche.get("name", ""))} — {esc(init_arche.get("win", ""))}</strong></p>
      <p>S티어 카드: {esc(" · ".join(init["s_cards"]))}. 핵심 카드 {esc(" · ".join(init_arche.get("core") or []))}.</p>
      <p>{esc(init_arche.get("tip", ""))}</p>
    </div>
    <h2>캐릭터 도감 ({len(all_chars)}명)</h2>
    <div class="tc-scroll"><table class="tc-table">
      <caption>체력은 일반(승천) 표기입니다. 더 풀은 베타 전용이며 카드 티어는 미평가입니다.</caption>
      <thead><tr><th scope="col">캐릭터</th><th scope="col">특성</th><th scope="col">체력</th>
      <th scope="col">에너지</th><th scope="col">시작 유물</th><th scope="col">해금</th>
      <th scope="col">S티어 핵심 카드</th></tr></thead>
      <tbody>{char_rows}</tbody></table></div>
    <h2>카드 티어·도감 ({len(cards)}항목)</h2>
    <div class="tc-bar">
      <label class="tc-inline-field tc-grow">검색 <input type="search" data-tc-sts2-q placeholder="카드명 · 효과 · 캐릭터" aria-label="카드 검색"></label>
      <label class="tc-inline-field">캐릭터 <select data-tc-sts2-char aria-label="캐릭터 필터">{char_opts}</select></label>
      <label class="tc-inline-field">티어 <select data-tc-sts2-tier aria-label="티어 필터">
        <option value="전체">전체</option><option value="S">S</option><option value="A">A</option>
        <option value="B">B</option><option value="-">미평가</option></select></label>
      <label class="tc-inline-field">유형 <select data-tc-sts2-kind aria-label="유형 필터">
        <option value="전체">전체</option><option value="Attack">Attack</option>
        <option value="Skill">Skill</option><option value="Power">Power</option></select></label>
      <label class="tc-inline-field">코스트 <select data-tc-sts2-cost aria-label="코스트 필터">{cost_opts}</select></label>
      <label class="tc-inline-field">정렬 <select data-tc-sts2-sort aria-label="정렬 기준">
        <option value="tier">티어순</option><option value="cost">코스트순</option>
        <option value="name">이름순</option></select></label>
    </div>
    <div class="tc-bar tc-actions">
      <span class="tc-count" data-tc-sts2-count>{len(cards)}항목 표시</span>
      <a class="tc-btn tc-link-btn" href="{esc(hub_href)}#tab-cards">허브 카드 탭 ↗</a>
    </div>
    {discrepancy_note}
    <div class="tc-scroll tc-long-scroll"><table class="tc-table">
      <caption>캐릭터별 핵심 카드만 담은 추천 목록이며 전체 카드 풀이 아닙니다. 효과 문구는 영문 원문입니다.</caption>
      <thead><tr><th scope="col">카드</th><th scope="col">캐릭터</th><th scope="col">티어</th>
      <th scope="col">코스트</th><th scope="col">유형</th><th scope="col">희귀도</th>
      <th scope="col">효과</th></tr></thead>
      <tbody data-tc-sts2-rows>{card_rows}</tbody></table></div>
    <details><summary>아키타입 {v["arche_count"]}종 덱 방향</summary>
      <div class="tc-scroll"><table class="tc-table">
        <thead><tr><th scope="col">캐릭터</th><th scope="col">아키타입</th>
        <th scope="col">승리 방향</th><th scope="col">핵심 카드</th><th scope="col">확장 카드</th></tr></thead>
        <tbody>{arche_rows}</tbody></table></div>
    </details>
    {_faq_html(faq)}
    {_099a_source_list(doc_data, "출처 목록(공식 스팀 공지·참고)")}
    <p class="tc-note">비공식 팬 도구입니다. 공식 버전·베타 일정과 추천 티어·아키타입 해설을 배지로 구분했습니다. 얼리 액세스 중이라 패치로 카드 수치가 바뀔 수 있습니다.</p>
  </div>
  {embed_json("sts2-card-data", payload)}
</section>""", site_name)


# 103-B: 원신 기원·스타레일 워프 천장 계산기. 원본은 docs/101a 마커 블록.
PITY_RENDERERS = ("genshin-pity-calculator", "starrail-warp-calculator")

def pity_calc(pity, guaranteed, owned, hard_pity, cost=160, featured=True):
    try: p=int(float(pity))
    except (TypeError,ValueError): p=0
    p=max(0,min(hard_pity-1,p))
    try: o=max(0,int(float(owned)))
    except (TypeError,ValueError): o=0
    remaining=hard_pity-p
    max_wishes=remaining if (guaranteed or not featured) else remaining+hard_pity
    affordable=o//cost
    shortfall=max(0,max_wishes-affordable)
    return {"pity":p,"remaining":remaining,"max_wishes":max_wishes,
            "max_currency":max_wishes*cost,"affordable":affordable,
            "shortfall_wishes":shortfall,"shortfall_currency":shortfall*cost}

def validate_pity(data, faq, *, tool_id, label):
    _need(data.get("id")==tool_id, f"{label}: 데이터 id 불일치")
    checked=str(data.get("checked_at") or "")
    _need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}",checked)), f"{label}: checked_at 필요")
    examples=(data.get("rules") or {}).get("examples") or []
    _need(len(examples)>=3, f"{label}: 예시 3개 이상 필요")
    return {"checked":checked,"examples":examples}

def _render_pity(data, faq, *, hub_href, label, tool_id, currency, types, note):
    _need(data.get("id")==tool_id, f"{label}: 데이터 id 불일치")
    checked=str(data.get("checked_at") or "")
    _need(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}",checked)), f"{label}: checked_at 필요")
    _need(len(faq)>=5, f"{label}: FAQ 5문항 이상 필요")
    for item in faq:
        _need(bool(str(item.get("q") or "").strip()) and bool(str(item.get("a") or "").strip()),
              f"{label}: FAQ 비어 있음")
        _need(bool(item.get("sources")), f"{label}: FAQ 출처 필요")
    examples=(data.get("rules") or {}).get("examples") or []
    _need(len(examples)>=3, f"{label}: 예시 3개 이상 필요")
    hard={k:v[0] for k,v in types.items()}
    rows=[]
    for ex in examples:
        t=ex.get("wish_type") or ex.get("warp_type")
        _need(t in hard, f"{label}: 예시 종류 {t} 알 수 없음")
        owned=ex.get("primogems_owned", ex.get("stellar_jade_owned",0))
        c=pity_calc(ex.get("pity"), bool(ex.get("guaranteed")), owned, hard[t], featured=(t!="standard"))
        _need(ex.get("remaining_to_5star")==c["remaining"] and
              ex.get("max_wishes_featured",ex.get("max_warps_featured"))==c["max_wishes"],
              f"{label}: 예시 {ex.get('scenario')} 계산 불일치")
        rows.append(f'<tr><td>{esc(ex.get("scenario"))}</td><td>{c["remaining"]}회</td>'
                    f'<td>{c["max_wishes"]}회 · {c["max_currency"]:,}{currency}</td>'
                    f'<td>{c["shortfall_wishes"]}회 · {c["shortfall_currency"]:,}{currency}</td></tr>')
    type_rows="".join(
        f'<tr><td>{esc(name)}</td><td>{hp}회</td><td>{esc(rate)}</td><td>{esc(feat)}</td></tr>'
        for hp,name,rate,feat in types.values())
    options="".join(f'<option value="{k}">{esc(v[1])} (천장 {v[0]}회)</option>' for k,v in types.items())
    payload={"kind":tool_id,"currency":currency,
             "types":{k:{"hardPity":v[0],"label":v[1],"featured":k!="standard"} for k,v in types.items()},
             "cost":160,"storage":f"nexa:{tool_id}:v1","hub":hub_href}
    first=list(types.values())[0]
    ex=pity_calc(62,False,4480,first[0]) if tool_id.startswith("genshin") else pity_calc(55,False,5600,first[0])
    return f"""
<section class="nx-card tc" data-tool-content="{tool_id}">
  <div class="nx-cb">
    <p class="tc-meta">1회 {160}{currency} · 데이터 기준일 {esc(checked)} (공식 규칙 확인, 소프트 천장은 추정으로 구분)</p>
    <h2>천장 계산기</h2>
    <p class="tc-note">현재 천장 횟수·확정 여부·보유 {currency}를 넣으면 5성까지 남은 횟수와 픽업 최악 횟수를 계산합니다. 입력값은 이 브라우저에만 저장됩니다. {esc(note)}</p>
    <div class="tc-form">
      <label>종류 <select data-tc-pity-type>{options}</select></label>
      <label>현재 천장 횟수 <input type="number" data-tc-pity-now value="{ex['pity']}" min="0" max="89" step="1" inputmode="numeric"></label>
      <label>확정 여부 <select data-tc-pity-guaranteed><option value="0" selected>비확정</option><option value="1">확정</option></select></label>
      <label>보유 {currency} <input type="number" data-tc-pity-owned value="{4480 if tool_id.startswith('genshin') else 5600}" min="0" step="160" inputmode="numeric"></label>
    </div>
    <div class="tc-result" data-tc-pity-result aria-live="polite">
      <p class="tc-answer"><strong>5성까지 {ex['remaining']}회, 픽업 최악 {ex['max_wishes']}회 · {ex['max_currency']:,}{currency}</strong></p>
      <p>보유분으로 {ex['affordable']}회 가능하고, 최악 기준 부족분은 {ex['shortfall_wishes']}회 · {ex['shortfall_currency']:,}{currency}입니다.</p>
    </div>
    <h2>종류별 천장·확률</h2>
    <div class="tc-scroll"><table class="tc-table"><thead><tr><th scope="col">종류</th><th scope="col">5성 천장</th><th scope="col">기본 확률</th><th scope="col">픽업 규칙</th></tr></thead>
    <tbody>{type_rows}</tbody></table></div>
    <h2>계산 예시</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-example-rows="{len(rows)}"><thead><tr><th scope="col">상황</th><th scope="col">5성까지</th><th scope="col">픽업 최악</th><th scope="col">부족분</th></tr></thead>
    <tbody>{''.join(rows)}</tbody></table></div>
    {_faq_html(faq)}
    {_source_list(data)}
    <p class="tc-note">비공식 팬 도구입니다. 소프트 천장 구간은 공식 수치가 아닌 추정이라 최악 횟수 계산에는 쓰지 않습니다.</p>
  </div>
  {embed_json(tool_id+"-data", payload)}
</section>"""

def render_genshin_pity(data, faq, *, hub_href, label):
    return _render_pity(data, faq, hub_href=hub_href, label=label,
        tool_id="genshin-pity-calculator", currency="원석",
        types={"character_event":(90,"캐릭터 이벤트 기원","5성 0.600% (종합 1.600%)","50:50 · 별빛 포착 포함 종합 55% · 실패 시 다음 5성 확정"),
               "weapon_event":(80,"무기 이벤트 기원","5성 0.700% (종합 1.850%)","75:25 · 실패 시 다음 5성 확정"),
               "standard":(90,"일반 기원","5성 0.600% (종합 1.600%)","픽업 없음")},
        note="두 캐릭터 이벤트 기원은 천장을 공유하고 무기·일반 기원은 따로 셉니다. 별빛 포착은 최악 횟수를 줄이지 않습니다.")

def render_starrail_warp(data, faq, *, hub_href, label):
    return _render_pity(data, faq, hub_href=hub_href, label=label,
        tool_id="starrail-warp-calculator", currency="성옥",
        types={"character_event":(90,"캐릭터 이벤트 워프","5성 0.600% (종합 1.600%)","50:50 · 실패 시 다음 5성 확정"),
               "light_cone_event":(80,"광추 이벤트 워프","5성 0.800% (종합 1.870%)","75:25 · 실패 시 다음 5성 확정"),
               "standard":(90,"뭇별의 워프","5성 0.600%","픽업 없음")},
        note="워프 종류가 다르면 천장 횟수는 따로 셉니다.")

# 105-B: 메이플 스타포스·명조 튜닝(천장) — docs/105b 확정 블록(PR #179 7차 SEO)이 원본.


def _validate_faq_min(faq: list, checked: str, label: str) -> None:
    _need(len(faq) >= 5, f"{label}: FAQ 가 5문항 이상 필요합니다(지금 {len(faq)}).")
    for item in faq:
        _need(bool(str(item.get("q") or "").strip()) and bool(str(item.get("a") or "").strip()),
              f"{label}: FAQ 질문/답변이 비었습니다.")
        _need(isinstance(item.get("official"), bool),
              f"{label}: FAQ {item.get('q')!r} official 구분(true/false)이 필요합니다.")
        sources = item.get("sources") or []
        _need(bool(sources) and all(str(s).startswith("https://") for s in sources),
              f"{label}: FAQ {item.get('q')!r} 출처 URL 이 필요합니다.")
        _need(item.get("checked") == checked,
              f"{label}: FAQ {item.get('q')!r} 확인일이 checked_at 과 다릅니다.")


def starforce_calc(table: dict, divisors: dict, level, frm, to, opts: dict) -> dict:
    """허브 calcSF()/rates()/attemptCost() 와 같은 식(105-B).

    table: {from_star: (성공%, 유지%, 파괴%)}, divisors: {star: 제수, 'default': 200}.
    스타캐치는 파괴가 있는 단계에서만 성공 1.05배로 조정합니다(허브 starCatch() 동일).
    """
    import math
    lv = _clamp_int(level, 140, 250)
    lo = _clamp_int(frm, 10, 29)
    hi = _clamp_int(to, lo + 1, 30)
    cost = dest = tries = 0.0
    safe = 1.0
    rows = []
    for s in range(lo, hi):
        p, m, d = (float(x) for x in table[s])
        if opts.get("starCatch") and d > 0:
            add = p * 0.05
            d = d - add * (d / (d + m))
            p += add
        if opts.get("destroy30") and s <= 21 and d > 0:
            d *= 0.7
        if opts.get("safeguard") and 15 <= s <= 17:
            d = 0.0
        m = 100 - p - d
        base = 1000 + lv ** 3 * (s + 1) ** 2.7 / divisors.get(s, divisors.get("default", 200))
        total = base * (0.7 if opts.get("shining") else 1)
        if opts.get("safeguard") and 15 <= s <= 17:
            total += base * 2
        attempt = math.floor(total / 10 + 0.5) * 10
        pf, df = p / 100, d / 100
        cost += attempt / pf
        dest += df / pf
        tries += 1 / pf
        safe *= pf / (pf + df) if df > 0 else 1
        rows.append({"from": s, "success_pct": p, "maintain_pct": m, "destroy_pct": d,
                     "attempt_cost": attempt, "expected_cost": attempt / pf,
                     "expected_destroy": df / pf})
    return {"level": lv, "from": lo, "to": hi, "cost": cost, "destroy": dest,
            "tries": tries, "safe_pct": safe * 100, "rows": rows}


def validate_starforce(data: dict, faq: list, *, label: str) -> dict:
    checked = _checked_at(data, STARFORCE_RENDERER, label)
    _validate_faq_min(faq, checked, label)
    table_rows = data.get("starforce_table") or []
    _need(len(table_rows) == 20, f"{label}: starforce_table 은 10~29성 20행이어야 합니다.")
    table = {}
    for r in table_rows:
        _need(abs(r["success_pct"] + r["maintain_pct"] + r["destroy_pct"] - 100) < 0.01,
              f"{label}: {r.get('from')}성 확률 합이 100이 아닙니다.")
        _need(isinstance(r.get("official"), bool),
              f"{label}: {r.get('from')}성 official 구분이 필요합니다.")
        _need(r["official"] is (r["from"] >= 15),
              f"{label}: {r.get('from')}성 official 은 15성 이상만 true 여야 합니다.")
        table[r["from"]] = (r["success_pct"], r["maintain_pct"], r["destroy_pct"])
    _need(sorted(table) == list(range(10, 30)), f"{label}: starforce_table 구간이 10~29가 아닙니다.")
    divisors = {int(k): v for k, v in (data.get("cost_divisors") or {}).items() if k != "default"}
    divisors["default"] = (data.get("cost_divisors") or {}).get("default", 200)
    _need(all(isinstance(v, int) and v > 0 for v in divisors.values()),
          f"{label}: cost_divisors 는 양의 정수여야 합니다.")
    examples = (data.get("rules") or {}).get("examples") or []
    _need(len(examples) >= 3, f"{label}: rules.examples 가 3개 이상 필요합니다.")
    for ex in examples:
        calc = starforce_calc(table, divisors, ex["level"], ex["from"], ex["to"],
                              ex.get("options") or {})
        _need(round(calc["cost"]) == ex["expected_cost_meso"]
              and round(calc["destroy"], 2) == ex["expected_destroy"]
              and round(calc["tries"]) == ex["expected_tries"]
              and round(calc["safe_pct"], 1) == ex["reach_without_destroy_pct"],
              f"{label}: 예시 {ex.get('scenario')!r} 가 재계산과 다릅니다.")
    return {"checked": checked, "table": table, "table_rows": table_rows,
            "divisors": divisors, "examples": examples,
            "stat_table": data.get("stat_table") or {}}


def render_starforce(data: dict, faq: list, *, hub_href: str, label: str) -> str:
    v = validate_starforce(data, faq, label=label)
    ex = starforce_calc(v["table"], v["divisors"], 160, 17, 22, {"starCatch": True})
    level_opts = "".join(
        f'<option value="{lv}"{" selected" if lv == 160 else ""}>{lv}제</option>'
        for lv in (140, 150, 160, 200, 250))
    from_opts = "".join(
        f'<option value="{s}"{" selected" if s == 17 else ""}>{s}성</option>' for s in range(10, 30))
    to_opts = "".join(
        f'<option value="{s}"{" selected" if s == 22 else ""}>{s}성</option>' for s in range(11, 31))
    rate_rows = "".join(
        f'<tr data-tc-sf-rate-row="{r["from"]}"><td>{r["from"]} → {r["to"]}성</td>'
        f'<td>{r["success_pct"]:g}%</td><td>{r["maintain_pct"]:g}%</td>'
        f'<td>{r["destroy_pct"]:g}%</td>'
        f'<td>{"공식 문서 확인" if r["official"] else "커뮤니티·허브 기준(공식 문서 미확인)"}</td></tr>'
        for r in v["table_rows"])
    example_rows = "".join(
        f'<tr data-tc-example-row="{i}"><td>{esc(e["scenario"])}</td>'
        f'<td>{esc(e["expected_cost_label"])} 메소</td><td>{e["expected_destroy"]:.2f}회</td>'
        f'<td>{e["expected_tries"]}회</td><td>{e["reach_without_destroy_pct"]:.1f}%</td></tr>'
        for i, e in enumerate(v["examples"]))
    payload = {"kind": "starforce",
               "table": {str(k): list(val) for k, val in v["table"].items()},
               "divisors": {str(k): val for k, val in v["divisors"].items()},
               "storage": "nexa:maple:sf", "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="maplestory-starforce-calculator">
  <div class="nx-cb">
    <p class="tc-meta">15~29성 확률·하락 없음·파괴 방지 200%·썬데이 파괴 -30%는 공식 문서 확인(1.2.401) · 10~14성 확률·비용 공식·기대값 모델은 커뮤니티·허브 기준(공식 문서 미확인) · 데이터 기준일 {esc(v["checked"])}</p>
    <h2>스타포스 기대비용 계산기</h2>
    <p class="tc-note">장비 레벨과 시작·목표 성을 고르면 단계별 기대비용 합산으로 기대 메소·기대 파괴·파괴 없이 도달할 확률을 이 페이지에서 바로 계산합니다. 기대값은 시행마다 달라지는 평균이며, 파괴 뒤 복구 비용은 더하지 않습니다. 입력값은 허브와 같은 저장 키(nexa:maple:sf)에 이 브라우저에만 저장됩니다.</p>
    <div class="tc-form">
      <label>장비 레벨 <select data-tc-sf-level>{level_opts}</select></label>
      <label>시작 성 <select data-tc-sf-from>{from_opts}</select></label>
      <label>목표 성 <select data-tc-sf-to>{to_opts}</select></label>
      <label><input type="checkbox" data-tc-sf-opt="starCatch" checked> 스타캐치</label>
      <label><input type="checkbox" data-tc-sf-opt="safeguard"> 파괴 방지(15~17성)</label>
      <label><input type="checkbox" data-tc-sf-opt="shining"> 샤이닝 30% 할인</label>
      <label><input type="checkbox" data-tc-sf-opt="destroy30"> 썬데이 파괴 -30%(21성 이하)</label>
    </div>
    <div class="tc-result" data-tc-sf-result aria-live="polite">
      <p class="tc-answer"><strong>160제 17→22성 · 스타캐치: 기대비용 {esc(format_meso(ex["cost"]))} 메소, 기대 파괴 {ex["destroy"]:.2f}회, 파괴 없이 도달 {ex["safe_pct"]:.1f}%</strong></p>
      <p>평균 시도 {round(ex["tries"])}회 기준입니다. 옵션을 바꾸면 결과가 바로 다시 계산됩니다.</p>
    </div>
    <h2>계산 예시</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-example-rows="{len(v["examples"])}">
      <caption>확정 데이터의 예시 시나리오와 기대값입니다.</caption>
      <thead><tr><th scope="col">시나리오</th><th scope="col">기대비용</th><th scope="col">기대 파괴</th><th scope="col">평균 시도</th><th scope="col">파괴 없이 도달</th></tr></thead>
      <tbody>{example_rows}</tbody></table></div>
    <details><summary>단계별 성공·유지·파괴 확률표(10~29성)</summary>
    <div class="tc-scroll"><table class="tc-table" data-tc-sf-rate-rows="{len(v["table_rows"])}">
      <caption>옵션 적용 전 기본 확률입니다. 15성 이상은 공식 문서 확인, 10~14성은 커뮤니티·허브 기준입니다.</caption>
      <thead><tr><th scope="col">단계</th><th scope="col">성공</th><th scope="col">유지</th><th scope="col">파괴</th><th scope="col">근거</th></tr></thead>
      <tbody>{rate_rows}</tbody></table></div></details>
    {_faq_html(faq)}
    {_source_list(data, "출처 목록(공식·커뮤니티)")}
    <p class="tc-note">비공식 팬 도구입니다. 공식 문서로 확인한 수치와 커뮤니티·허브 기준 수치를 구분해 적었고, 패치로 바뀌면 데이터 기준일과 함께 갱신합니다.</p>
  </div>
  {embed_json("maplestory-starforce-data", payload)}
</section>"""


def convene_calc(pity, guaranteed: bool, goal: str, hard_pity: int = 80,
                 astrite_per_pull: int = 160) -> dict:
    """명조 튜닝 최대 필요량(천장 보장 기준). 소프트 천장 추정은 쓰지 않습니다."""
    p = _clamp_int(pity, 0, hard_pity - 1)
    if goal == "featured_weapon":
        pulls = hard_pity - p
    elif goal == "any_5star":
        pulls = hard_pity - p
    else:  # featured_resonator
        pulls = (hard_pity - p) + (0 if guaranteed else hard_pity)
    return {"pity": p, "guaranteed": bool(guaranteed), "goal": goal,
            "max_pulls": pulls, "astrite": pulls * astrite_per_pull}


def validate_convene(data: dict, faq: list, *, label: str) -> dict:
    checked = _checked_at(data, CONVENE_RENDERER, label)
    _validate_faq_min(faq, checked, label)
    base = _fact(data, "five_star_base_rate", label)
    avg = _fact(data, "five_star_average_rate", label)
    hard = _fact(data, "five_star_hard_pity", label)
    astrite = _fact(data, "astrite_per_pull_160", label)
    soft = _fact(data, "soft_pity_start_around_66", label)
    _need(base["value"] == 0.8 and base.get("official") is True,
          f"{label}: 5성 기본 확률 0.8%(공식)가 필요합니다.")
    _need(avg["value"] == 1.8 and avg.get("official") is True,
          f"{label}: 5성 평균 확률 1.8%(공식)가 필요합니다.")
    _need(hard["value"] == 80 and hard.get("official") is True,
          f"{label}: 80회 천장(공식)이 필요합니다.")
    _need(astrite["value"] == 160 and astrite.get("official") is False,
          f"{label}: 별의 소리 160 교환비는 official:false 여야 합니다.")
    _need(soft["value"] == 66 and soft.get("official") is False,
          f"{label}: 소프트 천장 66 추정은 official:false 여야 합니다.")
    examples = (data.get("rules") or {}).get("examples") or []
    _need(len(examples) >= 3, f"{label}: rules.examples 가 3개 이상 필요합니다.")
    for ex in examples:
        goal = ex.get("goal")
        if goal in ("featured_resonator", "featured_weapon", "any_5star"):
            calc = convene_calc(ex.get("pity"), ex.get("guaranteed"), goal)
            _need(calc["max_pulls"] == ex["max_pulls"] and calc["astrite"] == ex["astrite"],
                  f"{label}: 예시 {ex.get('scenario')!r} 가 재계산과 다릅니다.")
        elif goal in ("novice_5star", "target_resonator"):
            _need(ex["astrite"] == ex["max_pulls"] * 160,
                  f"{label}: 예시 {ex.get('scenario')!r} 별의 소리가 다릅니다.")
    return {"checked": checked, "base": base["value"], "avg": avg["value"],
            "hard": hard["value"], "astrite_per_pull": astrite["value"],
            "soft": soft["value"], "examples": examples}


def render_convene(data: dict, faq: list, *, hub_href: str, label: str) -> str:
    v = validate_convene(data, faq, label=label)
    ex = convene_calc(0, False, "featured_resonator")
    example_rows = "".join(
        f'<tr data-tc-example-row="{i}"><td>{esc(e["scenario"])}</td>'
        f'<td>{e["max_pulls"]}뽑</td><td>{e["astrite"]:,} 별의 소리</td></tr>'
        for i, e in enumerate(v["examples"]))
    payload = {"kind": "convene", "hardPity": v["hard"],
               "astritePerPull": v["astrite_per_pull"], "softPity": v["soft"],
               "storage": "nexa:wuwa:convene:v1", "hub": hub_href}
    return f"""
<section class="nx-card tc" data-tool-content="wuwa-convene-calculator">
  <div class="nx-cb">
    <p class="tc-meta">5성 기본 {v["base"]}%·평균 {v["avg"]}%·{v["hard"]}회 천장·캐릭터 50/50·무기 100% 확정은 공식 문서 확인 · 별의 소리 {v["astrite_per_pull"]} 교환비와 소프트 천장 약 {v["soft"]}회는 추정·참고(공식 문서 미확인) · 데이터 기준일 {esc(v["checked"])}</p>
    <h2>명조 튜닝(천장) 확률·별의 소리 계산기</h2>
    <p class="tc-note">현재 천장 진행과 50/50 상태를 넣으면 픽업 캐릭터·무기를 확정하는 데 필요한 최대 뽑기와 별의 소리를 이 페이지에서 바로 계산합니다. 소프트 천장 추정은 보장 계산에 쓰지 않습니다. 입력값은 이 브라우저에만 저장됩니다(nexa:wuwa:convene:v1).</p>
    <div class="tc-form">
      <label>목표 <select data-tc-convene-goal>
        <option value="featured_resonator" selected>픽업 캐릭터</option>
        <option value="featured_weapon">픽업 무기(100% 확정)</option>
        <option value="any_5star">아무 5성</option></select></label>
      <label>현재 천장 진행(0~79) <input type="number" data-tc-convene-pity value="0" min="0" max="79" step="1" inputmode="numeric"></label>
      <label><input type="checkbox" data-tc-convene-guaranteed> 다음 5성 픽업 확정(50/50 패배 뒤)</label>
    </div>
    <div class="tc-result" data-tc-convene-result aria-live="polite">
      <p class="tc-answer"><strong>새 계정 · 50/50 미해결 · 픽업 캐릭터: 최대 {ex["max_pulls"]}뽑, 별의 소리 {ex["astrite"]:,}</strong></p>
      <p>무기는 5성마다 픽업 확정이라 최대 80뽑(별의 소리 12,800)입니다. 별의 소리 160 교환비는 공식이 아닌 참고값입니다.</p>
    </div>
    <h2>계산 예시</h2>
    <div class="tc-scroll"><table class="tc-table" data-tc-example-rows="{len(v["examples"])}">
      <caption>확정 데이터의 예시 시나리오와 최대 필요량입니다.</caption>
      <thead><tr><th scope="col">시나리오</th><th scope="col">최대 뽑기</th><th scope="col">별의 소리(참고)</th></tr></thead>
      <tbody>{example_rows}</tbody></table></div>
    <details><summary>천장 규칙 요약</summary>
    <ul class="tc-list">
      <li>캐릭터: 5성 획득 시 50% 확률로 픽업, 비픽업이면 다음 5성은 픽업 확정(공식 문서 확인).</li>
      <li>무기: 5성 무기를 얻을 때마다 픽업 한정 무기 확정, 50/50 없음(공식 문서 확인).</li>
      <li>천장 진행은 같은 종류 배너끼리 이월되고 5성을 얻으면 초기화됩니다(공식 문서 확인).</li>
      <li>소프트 천장 약 {v["soft"]}회부터 확률이 오른다는 것은 추정이며, 회차별 확률 곡선은 공식 공개가 없어 만들지 않았습니다.</li>
    </ul></details>
    {_faq_html(faq)}
    {_source_list(data, "출처 목록(공식·참고)")}
    <p class="tc-note">비공식 팬 도구입니다. 공식 문서로 확인한 규칙과 추정·참고 수치를 구분해 적었고, 패치로 바뀌면 데이터 기준일과 함께 갱신합니다.</p>
  </div>
  {embed_json("wuwa-convene-data", payload)}
</section>"""