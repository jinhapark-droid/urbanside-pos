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


CLOSING_DIR = Path(r"G:\공유 드라이브\milimeal drive (Y25)\밀리밀_클로드TF\01_어반사이드\JH_어반사이드팝업운영\03_더현대충청\6_포스시스템\마감일지")
_DOCS = None


def load_docs():
    global _DOCS
    if _DOCS is None:
        req = urllib.request.Request(f"{SB_URL}/rest/v1/rpc/pos_load", method="POST",
            data=json.dumps({"p_pin": "urban-8rmn0h", "p_ver": 0}).encode(),
            headers={"apikey": SB_KEY, "Content-Type": "application/json"})
        _DOCS = json.load(urllib.request.urlopen(req, timeout=30))["docs"]
    return _DOCS


def load_sales():
    docs = load_docs()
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


WEEK = "월화수목금토일"


def day_stats():
    """POS dailyRows()와 같은 기준: 주문일 기준, 같은 취소 id는 한 번만, TEST 제외."""
    pre = f"s/{STORE}/sales/"
    st = {}
    for p, s in load_docs():
        if not (p.startswith(pre) and s and isinstance(s.get("items"), list) and s.get("day")) \
                or str(s.get("orderNo", "")).startswith("TEST"):
            continue
        d = st.setdefault(s["day"], {"n": 0, "qty": 0, "net": 0, "cn": 0})
        d["n"] += 1
        d["qty"] += s.get("qty") or 0
        d["net"] += s.get("total") or 0
        seen = set()
        for c in s.get("cancels") or []:
            if c.get("id") in seen:
                continue
            seen.add(c.get("id"))
            d["net"] -= c.get("refund") or 0
            d["cn"] += 1
    return st


def export_closing(sales, apply):
    notes = next((d for p, d in load_docs() if p == f"s/{STORE}/closingNotes/data"), None) or {}
    stats = day_stats()
    print(f"마감일지 {len(notes)}일치 → {CLOSING_DIR}")
    if not apply or not notes:
        return
    CLOSING_DIR.mkdir(exist_ok=True)
    table = []
    for day in sorted(notes):
        n = notes[day] or {}
        dt = datetime.strptime(day, "%Y-%m-%d")
        s = stats.get(day, {"n": 0, "qty": 0, "net": 0, "cn": 0})
        saved = datetime.fromtimestamp(n["ts"] / 1000, KST).strftime("%Y-%m-%d %H:%M") if n.get("ts") else ""
        cancel = f" · 취소 {s['cn']}건" if s["cn"] else ""
        md = (f"# {dt:%m.%d} ({WEEK[dt.weekday()]}) 마감일지\n\n"
              f"- 작성: {n.get('by', '')} · 저장 {saved}\n"
              f"- 판매: {s['n']}건 · {s['qty']}개{cancel} · 순매출 {s['net']:,}원\n\n"
              f"## 1. 오늘 흐름 (혼잡도 · 고객층 · 유입 경로)\n\n{n.get('flow', '').strip() or '-'}\n\n"
              f"## 2. 고객 및 상품 반응\n\n{n.get('reaction', '').strip() or '-'}\n\n"
              f"## 3. 운영 이슈 · 요청 · 내일 액션\n\n{n.get('issue', '').strip() or '-'}\n\n"
              f"---\n자동 생성: POS(Supabase) 마감일지에서 매일 08:00 갱신. 고치려면 POS에서 고치세요.\n")
        (CLOSING_DIR / f"자동_{dt:%y%m%d}_마감일지.md").write_text(md, encoding="utf-8")
        table.append([day, WEEK[dt.weekday()], n.get("by", ""), s["n"], s["qty"], s["cn"], s["net"],
                      n.get("flow", ""), n.get("reaction", ""), n.get("issue", ""), saved])
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment
    wb = Workbook(); ws = wb.active; ws.title = "마감일지"
    ws.append(["날짜", "요일", "작성", "판매건수", "판매수량", "취소건수", "순매출", "오늘 흐름", "고객·상품 반응", "이슈·요청·내일 액션", "저장 시각"])
    for r in table:
        ws.append(r)
    for c in ws[1]:
        c.font = Font(name="Arial", bold=True)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font = Font(name="Arial"); c.alignment = Alignment(wrap_text=True, vertical="top")
        row[6].number_format = "#,##0"
    for col, w in zip("ABCDEFGHIJK", [11, 5, 10, 8, 8, 8, 12, 60, 60, 45, 16]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    wb.save(CLOSING_DIR / "자동_마감일지_전체.xlsx")
    print(f"✅ 마감일지 {len(table)}일치 저장")


def main():
    apply = "--apply" in sys.argv
    sales = load_sales()
    export_closing(sales, apply)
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
