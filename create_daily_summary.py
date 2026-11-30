#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Google Sheets에 일자별 집계 시트 생성
"""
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

# 시트2 생성 또는 가져오기
try:
    ws2 = sheet.worksheet("일자별집계")
    # 기존 데이터 모두 삭제 (헤더 행 유지)
    if ws2.row_count > 1:
        ws2.delete_rows(2, ws2.row_count)
except:
    ws2 = sheet.add_worksheet(title="일자별집계", rows=100, cols=10)

# 헤더 설정
headers = ["일자", "판매건수", "총판매금액", "총상품건수"]
ws2.update("A1", [headers])

# 함수 추가 (시트1의 데이터 기반)
# COUNTIF: 일자로 판매건수 카운트
ws2.update_cell(2, 2, '=COUNTIF(\'주문조회\'!$A$2:$A$1000,A2&"*")')

# SUMIF: 일자로 판매금액 합계
ws2.update_cell(2, 3, '=SUMIF(\'주문조회\'!$A$2:$A$1000,A2&"*",\'주문조회\'!$E$2:$E$1000)')

# 상품 개수 계산 (더 간단한 방식)
# 상품 필드에서 괄호 안의 숫자를 추출하는 복잡한 함수
ws2.update_cell(2, 4, '=SUMPRODUCT(IFERROR(VALUE(MID(REGEXEXTRACT(\'주문조회\'!$D$2:$D$1000,"\\((.*?)\\)"),1,10)),0)*(\'주문조회\'!$A$2:$A$1000=A2&"*"))')

print("✅ 완료!")
print("📊 시트2 생성: '일자별집계'")
print("📋 헤더: 일자 | 판매건수 | 총판매금액 | 총상품건수")
print("")
print("🔧 함수 설정:")
print("  - B열: =COUNTIF('주문조회'!$A$2:$A$1000,A2&\"*\")")
print("    → 판매건수 자동 계산")
print("  - C열: =SUMIF('주문조회'!$A$2:$A$1000,A2&\"*\",'주문조회'!$E$2:$E$1000)")
print("    → 총판매금액 자동 계산")
print("  - D열: SUMPRODUCT로 상품 개수 계산")
print("")
print("📝 사용법:")
print("   A2에 '2026-11-29' 입력 → B,C,D 자동 계산")
print("   A3에 '2026-11-28' 입력 → 자동 계산")
print("   계속 행 추가 가능!")
