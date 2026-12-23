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
    names = {it["n"] for it in data["items"]}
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
    <div class="tc-scroll"><table class="tc-table" data-tc-matrix="{len(comps) * len(comps)}">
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
DOC_FAQ_RENDERERS = STAMINA_RENDERERS + (WAVEPLATE_RENDERER, SPEED_RENDERER)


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
