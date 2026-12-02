#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import gspread

# OAuth 연결
gc = gspread.oauth(
    scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive.readonly'],
    credentials_filename=r'C:\Users\hyoji\.gspread\jh_oauth_client.json',
    authorized_user_filename=r'C:\Users\hyoji\.gspread\jh_authorized_user.json'
)

# 시트 열기
sheet_id = '1elpoQQ3CW4aNpcZfFJbu8q3ShUGKhNoZT2p3dGw4MFA'
sheet = gc.open_by_key(sheet_id)
ws = sheet.worksheet('[국내_온라인] 어패럴_PriceTable')

# 테고 찾기 (여러 방법)
all_values = ws.get_all_values()
print('테고 찾기:\n')

togo_row = None
for row_idx, row in enumerate(all_values, start=1):
    row_str = ' '.join(str(v) for v in row)
    if '테고' in row_str or '8800374202053' in row_str:
        print(f'Row {row_idx}: {row[:10]}')
        togo_row = row_idx

if togo_row:
    print(f'\n테고 행 {togo_row}의 모든 데이터:')
    row_data = ws.row_values(togo_row)
    for col_idx, val in enumerate(row_data, start=1):
        if val:
            col_letter = chr(64 + col_idx) if col_idx <= 26 else f'A{chr(64 + col_idx - 26)}'
            print(f'  Col {col_idx} ({col_letter}): {val}')
