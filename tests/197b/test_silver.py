import pathlib, re, json
root = pathlib.Path(__file__).resolve().parents[2]
s = (root / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")

# 만료 쿠폰 코드 잔존 0 (본문·JSON-LD·JS·링크 전부)
assert s.count("SILVERPALACE1214") == 0
assert "data-coupon-copy" not in s.split("</style>")[-1] or "copyText('SILVER" not in s
assert "gift/?code=" not in s

# JSON-LD 유효 + 쿠폰 FAQ 제거
ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', s, re.S).group(1))
faq = [g for g in ld["@graph"] if g["@type"] == "FAQPage"][0]
assert all("쿠폰" not in q["name"] for q in faq["mainEntity"]), faq

# 만료 표기 유지, 활성 표기 없음 (본문 기준)
body = re.sub(r"<script.*?</script>", "", s.split("</style>", 1)[-1], flags=re.S)
assert "활성 쿠폰" not in body
assert "만료된 쿠폰" in body and "더 이상 입력할 수 없습니다" in body

# 195-B meta 보존
desc = re.search(r'name="description" content="([^"]+)"', s).group(1)
assert len(desc) <= 120 and "쿠폰" not in desc
print("197b silver ok")
