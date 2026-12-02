#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import gspread

gc = gspread.oauth(
    scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive.readonly'],
    credentials_filename=r'C:\Users\hyoji\.gspread\jh_oauth_client.json',
    authorized_user_filename=r'C:\Users\hyoji\.gspread\jh_authorized_user.json'
)

sheet_id = '1elpoQQ3CW4aNpcZfFJbu8q3ShUGKhNoZT2p3dGw4MFA'
sheet = gc.open_by_key(sheet_id)

# 헤더 (Row 3)
ws = sheet.worksheet('[국내_온라인] 어패럴_PriceTable')
header = ws.row_values(3)

# 테고 (Row 2667)
togo_data = ws.row_values(2667)

print('Header vs Togo Data:\n')
for col_idx in range(min(len(header), len(togo_data))):
    h = header[col_idx] if col_idx < len(header) else ''
    d = togo_data[col_idx] if col_idx < len(togo_data) else ''
    if h or d:
        col_letter = chr(65 + col_idx)
        print(f'{col_letter:2s} ({col_idx+1:2d}): {h:20s} = {d}')
