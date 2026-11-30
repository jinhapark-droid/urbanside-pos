#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Supabase의 과거 주문을 Google Sheets에 일괄 임포트
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import requests
import json
from datetime import datetime
from pathlib import Path
import gspread
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

# Supabase 설정
SB_URL = "https://owykoqnhwmdhpadxipes.supabase.co"
SB_KEY = "sb_publishable_Pgf79543Sk1FvB_PtWK5PA_2U9jlGbD"

# Google Sheets 설정 (새 깔끔한 시트)
SHEET_ID = "1Yv658Sxn-5Mb_bbcr4pPQfya3qqEJQqEfiDa36cm4nM"

# OAuth 연결
oauth_client = Path.home() / ".gspread" / "jh_oauth_client.json"
authorized_user = Path.home() / ".gspread" / "jh_authorized_user.json"

gc = gspread.oauth(
    scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive'],
    credentials_filename=str(oauth_client),
    authorized_user_filename=str(authorized_user)
)

def fetch_sales_from_supabase():
    """Supabase에서 모든 판매 데이터 가져오기"""
    try:
        url = f"{SB_URL}/rest/v1/rpc/pos_load"
        headers = {
            "apikey": SB_KEY,
            "Authorization": f"Bearer {SB_KEY}",
            "Content-Type": "application/json"
        }

        body = {"p_pin": "urban-8rmn0h", "p_ver": 0}
        response = requests.post(url, headers=headers, json=body)

        if response.status_code == 200:
            data = response.json()
            docs = data.get('docs', [])

            # 판매 항목 필터링
            sales = []
            for path, doc in docs:
                if path.startswith('s/chungcheong/sales/') and doc:
                    sales.append(doc)

            print(f"OK: Got {len(sales)} orders from Supabase")
            return sales
        else:
            print(f"ERROR: Supabase returned {response.status_code}")
            return []

    except Exception as e:
        print(f"ERROR: {e}")
        return []

def append_to_sheets(sales):
    """Google Sheets에 주문 데이터 추가"""
    try:
        sheet = gc.open_by_key(SHEET_ID)
        ws = sheet.get_worksheet(0)

        # 현재 행 수 확인
        last_row = len(ws.get_all_records()) + 1
        print(f"Starting row: {last_row + 1}")

        # 각 주문을 행으로 추가
        for idx, sale in enumerate(sales):
            orderNo = sale.get('orderNo', '')
            date = sale.get('day', '')
            ts = sale.get('ts', 0)

            # 시간 계산
            try:
                from datetime import datetime
                dt = datetime.fromtimestamp(ts / 1000)
                datetime_str = f"{date} {dt.strftime('%H:%M:%S')}"
            except:
                datetime_str = date if date else ""

            # 모든 상품을 줄바꿈으로 표시
            items = sale.get('items', [])
            product_list = []
            for item in items:
                item_name = item.get('name', '—')
                if item_name and item_name != '—':
                    product_list.append(item_name)

            if product_list:
                if len(product_list) == 1:
                    name = product_list[0]
                else:
                    name = "\n".join(product_list) + f"\n({len(product_list)}개)"
            else:
                name = "—"

            # 주문자 정보
            cust_name = sale.get('custName', '—')
            cust_phone = sale.get('custPhone', '')
            cust_info = f"{cust_name} {cust_phone}".strip() if cust_name != '—' or cust_phone else '—'

            total = sale.get('total', 0) or sale.get('sale', 0)
            status = sale.get('status', '판매')

            # 상태 변환: done→판매, canceled→취소
            if status == 'done':
                status = '판매'
            elif status == 'canceled':
                status = '취소'

            # 실매출: POS와 동일 로직
            # 판매금액 - 환불금액 (cancels 배열의 refund 합)
            refund = sum(cancel.get('refund', 0) for cancel in sale.get('cancels', []))
            net_sales = max(0, total - refund)

            # 한 행 추가 (새 시트 형식: 판매금액 | 실매출 | 상태)
            row_data = [datetime_str, orderNo, cust_info, name, total, net_sales, status]
            ws.append_row(row_data)

            if (idx + 1) % 5 == 0:
                print(f"  {idx + 1}/{len(sales)} added...")

        print(f"All orders added to Google Sheets!")

    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    print("Loading past orders from Supabase...\n")

    sales = fetch_sales_from_supabase()

    if sales:
        print(f"\nFound {len(sales)} orders")
        print("Adding to Google Sheets...\n")
        append_to_sheets(sales)
        print("\nDone!")
    else:
        print("No orders found")
