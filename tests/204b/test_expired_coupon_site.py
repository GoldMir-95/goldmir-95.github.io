"""204-B 묶음 C: 만료 쿠폰 SILVERPALACE1214(2026-12-22 00:59 만료)가
유저 화면 소스(site/**)에 활성처럼 남아 있지 않은지 전수 검사한다.
허용: 만료 표기가 같은 줄에 있는 역사 기록, 공용 데이터의 dead 상태뿐."""
import pathlib, re

root = pathlib.Path(__file__).resolve().parents[2]
CODE = "SILVERPALACE1214"
hits = []
for p in sorted((root / "site").rglob("*")):
    if p.is_file() and p.suffix in (".html", ".js", ".json", ".css", ".txt", ".xml"):
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if CODE in line:
                hits.append((p.relative_to(root).as_posix(), i, line))

assert hits, "잔존 기록 자체가 사라지면 이 테스트 전제를 다시 봐야 한다"
for path, i, line in hits:
    assert "만료" in line or '"s": "dead"' in line, f"{path}:{i} 활성처럼 읽히는 잔존: {line.strip()[:160]}"
    assert "?code=" + CODE not in line, f"{path}:{i} 만료 쿠폰 교환 링크 잔존"
    assert CODE + " 마감" not in line and "00:59까지" not in line, f"{path}:{i} 활성 마감 표기 잔존"

feed = (root / "site/extra/feed/index.html").read_text(encoding="utf-8")
rail = re.search(r'id="rail-week-static">(.*?)</ul>', feed, re.S).group(1)
assert CODE not in rail, "피드 '이번 주 확인할 것' 정적 목록에 만료 쿠폰 잔존"
assert "SILVERPALACE1214 만료" in feed and "지금은 입력할 수 없습니다" in feed

shared = (root / "site/static/js/nexa-shared-data.js").read_text(encoding="utf-8")
assert re.search(r'"code": "SILVERPALACE1214"[^}]*"s": "dead"', shared), "공용 데이터에서 dead 아님"

for rel in ("site/extra/calendar/index.html", "site/extra/my/index.html"):
    s = (root / rel).read_text(encoding="utf-8")
    assert "SILVERPALACE1214 만료" in s, f"{rel} 만료 표기 없음"

print(f"204b-c expired coupon site ok ({len(hits)} hits, all expired-labelled)")
