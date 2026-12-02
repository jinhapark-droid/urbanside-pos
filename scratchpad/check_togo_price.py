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

# 헤더 행 (Row 3)
header = ws.row_values(3)
print('Header (Row 3):')
for col_idx, val in enumerate(header[:15], start=1):
    print(f'  Col {col_idx}: {val}')

print('\n')

# 테고 행 찾기
all_values = ws.get_all_values()
for row_idx, row in enumerate(all_values[3:], start=4):  # Row 3 헤더 이후
    if row and 'S04219' in str(row):
        print(f'테고 발견 - Row {row_idx}:')
        for col_idx, val in enumerate(row[:15], start=1):
            if val:
                col_letter = chr(64 + col_idx) if col_idx <= 26 else ''
                print(f'  Col {col_idx} ({col_letter}): {val}')

        # 모든 컬럼 확인
        print(f'\n전체 데이터:')
        for col_idx, val in enumerate(row, start=1):
            if val and col_idx <= 15:
                print(f'  Col {col_idx}: {val}')
        break
