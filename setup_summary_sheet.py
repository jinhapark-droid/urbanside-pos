#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding='utf-8')

import gspread
from pathlib import Path

oauth_client = Path.home() / ".gspread" / "jh_oauth_client.json"
authorized_user = Path.home() / ".gspread" / "jh_authorized_user.json"

gc = gspread.oauth(
    scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive'],
    credentials_filename=str(oauth_client),
    authorized_user_filename=str(authorized_user)
)

SHEET_ID = "1Yv658Sxn-5Mb_bbcr4pPQfya3qqEJQqEfiDa36cm4nM"
sheet = gc.open_by_key(SHEET_ID)

# 주문조회 시트 확인
try:
    ws1 = sheet.worksheet("주문조회")
    print("OK: 주문조회 sheet found")
except Exception as e:
    print(f"ERROR: {e}")
    exit(1)

# 시트2 생성 또는 가져오기
try:
    ws2 = sheet.worksheet("summary")
    print("OK: summary sheet exists")
except:
    ws2 = sheet.add_worksheet(title="summary", rows=50, cols=5)
    print("OK: summary sheet created")

# 헤더 설정
ws2.update_cell(1, 1, "일자")
ws2.update_cell(1, 2, "판매건수")
ws2.update_cell(1, 3, "총판매금액")
ws2.update_cell(1, 4, "총상품건수")
print("OK: Headers set")

# 함수 추가 (2행부터 시작)
# COUNTIF: 일자로 판매건수 카운트
ws2.update_cell(2, 2, '=COUNTIF(\'주문조회\'!$A$2:$A$1000,A2&"*")')

# SUMIF: 일자로 판매금액 합계
ws2.update_cell(2, 3, '=SUMIF(\'주문조회\'!$A$2:$A$1000,A2&"*",\'주문조회\'!$E$2:$E$1000)')

# 상품 개수는 나중에 수정
ws2.update_cell(2, 4, '0')
print("OK: Formulas set")

print("\nDone! Sheet ready for dates in column A")
