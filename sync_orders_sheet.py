"""Supabase POS 판매 → 구글 시트(주문조회 · 상품별_주문) 동기화.

기본은 미리보기만 한다. 실제로 쓰려면 --apply.
시트 전체를 Supabase 기준으로 다시 맞춘다(취소·보정도 반영). 고객 이름·연락처는 넣지 않는다(전사 규칙 1부 5).
"""
import json, re, sys, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
import gspread

SHEET_ID = "1Yv658Sxn-5Mb_bbcr4pPQfya3qqEJQqEfiDa36cm4nM"
STORE = "chungcheong"
KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent

app = (ROOT / "app.js").read_text(encoding="utf-8")
SB_URL = re.search(r'SB_URL\s*=\s*"([^"]+)"', app).group(1)
SB_KEY = re.search(r'SB_KEY\s*=\s*"([^"]+)"', app).group(1)
MASTER = json.loads((ROOT / "data" / "product_master.json").read_text(encoding="utf-8"))
ALIAS = {}
for ean, m in MASTER.items():
    c = m["code"]
    ALIAS[c] = ean
    if c.isdigit():
        ALIAS[str(int(c))] = ean


def load_sales():
    req = urllib.request.Request(f"{SB_URL}/rest/v1/rpc/pos_load", method="POST",
        data=json.dumps({"p_pin": "urban-8rmn0h", "p_ver": 0}).encode(),
        headers={"apikey": SB_KEY, "Content-Type": "application/json"})
    docs = json.load(urllib.request.urlopen(req, timeout=30))["docs"]
    pre = f"s/{STORE}/sales/"
    sales = [d for p, d in docs if p.startswith(pre) and d and isinstance(d.get("items"), list)]
    sales = [s for s in sales if not str(s.get("orderNo", "")).startswith("TEST")]
    return sorted(sales, key=lambda s: s.get("ts", 0))


def status_of(s):
    if s.get("status") == "canceled":
        return "취소"
    refund = sum(c.get("refund", 0) for c in s.get("cancels") or [])
    if refund:
        return "취소" if refund >= (s.get("total") or 0) else "부분취소"
    return "판매"


def product(it):
    bc = str(it.get("bc", ""))
    ean = bc if bc in MASTER else ALIAS.get(bc, bc)
    m = MASTER.get(ean, {})
    return m.get("code", it.get("ez") or bc), m.get("name") or it.get("name", "")


TYPE = {"pickup": "현장수령", "ship": "택배", "pre": "사전"}


def rows(sales):
    orders, lines = [], []
    for s in sales:
        when = datetime.fromtimestamp(s["ts"] / 1000, KST).strftime("%Y-%m-%d %H:%M:%S")
        st, staff = status_of(s), s.get("by", "")
        names = [f"{product(i)[1]} {i.get('size', '')} ×{i.get('qty', 1)}" for i in s["items"]]
        types = " / ".join(sorted({TYPE.get(i.get("type", "pickup"), i.get("type")) for i in s["items"]}))
        orders.append([when, s.get("orderNo", ""), s.get("hyundaiReceiptNo", "") or "", staff,
                       "\n".join(names), types, s.get("total", 0), st])
        for i in s["items"]:
            code, name = product(i)
            lines.append([when, s.get("orderNo", ""), staff, code, name, i.get("net", i.get("price", 0)), st])
    return orders, lines


def main():
    apply = "--apply" in sys.argv
    sales = load_sales()
    orders, lines = rows(sales)
    print(f"판매 {len(sales)}건 → 주문조회 {len(orders)}행, 상품별_주문 {len(lines)}행, 합계 {sum(o[6] for o in orders):,}원")
    for r in orders[-3:]:
        print("  주문조회:", r)
    for r in lines[-3:]:
        print("  상품별_주문:", r)
    if not apply:
        print("미리보기만 했어요. 쓰려면 --apply")
        return
    gc = gspread.oauth(scopes=["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive.readonly"],
        credentials_filename=str(Path.home() / ".gspread" / "jh_oauth_client.json"),
        authorized_user_filename=str(Path.home() / ".gspread" / "jh_authorized_user.json"))
    sh = gc.open_by_key(SHEET_ID)
    for title, data, width in (("주문조회", orders, 8), ("상품별_주문", lines, 7)):
        ws = sh.worksheet(title)
        last = max(ws.row_count, len(data) + 1)
        ws.batch_clear([f"A2:{chr(64 + width)}{last}"])
        if data:
            ws.update(values=data, range_name=f"A2", value_input_option="USER_ENTERED")
    print(f"✅ {datetime.now(KST):%m/%d %H:%M} 동기화 완료")


if __name__ == "__main__":
    main()
