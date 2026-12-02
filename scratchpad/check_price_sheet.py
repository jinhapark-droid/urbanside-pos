#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import gspread
import json

# OAuth 연결
gc = gspread.oauth(
    scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive.readonly'],
    credentials_filename=r'C:\Users\hyoji\.gspread\jh_oauth_client.json',
    authorized_user_filename=r'C:\Users\hyoji\.gspread\jh_authorized_user.json'
)

# 시트 열기
sheet_id = '1elpoQQ3CW4aNpcZfFJbu8q3ShUGKhNoZT2p3dGw4MFA'
sheet = gc.open_by_key(sheet_id)

print(f'Sheet name: {sheet.title}')
print(f'Available tabs: {[ws.title for ws in sheet.worksheets()]}\n')

# [국내_온라인] 어패럴_PriceTable 탭 확인
ws = sheet.worksheet('[국내_온라인] 어패럴_PriceTable')

print(f'Tab: [국내_온라인] 어패럴_PriceTable')
print(f'Rows: {ws.row_count}, Cols: {ws.col_count}\n')

# 헤더 행 확인
header = ws.row_values(1)
print(f'Header (Row 1): {header}\n')

# 테고 찾기
all_values = ws.get_all_values()
print('데이터 행:')
for row_idx, row in enumerate(all_values[1:], start=2):  # 헤더 제외
    if row and ('테고' in str(row) or '04219' in str(row) or 'S04219' in str(row)):
        print(f'  Row {row_idx}: {row}')

# 처음 20개 행 출력
print(f'\n처음 20개 행:')
for row_idx, row in enumerate(all_values[:20], start=1):
    if row:
        print(f'  Row {row_idx}: {row[:5]}...' if len(row) > 5 else f'  Row {row_idx}: {row}')
