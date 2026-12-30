"""next-b2 깨진 표기 회귀 — 전부 '—'인 표 열 · '상한 미확인' 임시 표기 금지."""
import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parents[2]

def test_maplestory_core_cost_table_has_no_all_dash_column():
    t = (ROOT / "site/extra/maplestory/index.html").read_text(encoding="utf-8")
    seg = t.split("코어 종류별 비용")[1].split("</table>")[0]
    assert "<th>10레벨</th>" not in seg
    assert '<td class="num">—</td>' not in seg
    for keep in ("1레벨", "30레벨 누적", "150 / 4,500"):
        assert keep in seg

def test_arc_skill_cap_label_shows_points_not_unconfirmed():
    t = (ROOT / "site/extra/arc-raiders/index.html").read_text(encoding="utf-8")
    assert "상한 미확인" not in t
    assert "cap == null ? cur + 'pt'" in t
