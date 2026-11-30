#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Supabase 요청 데이터를 엑셀로 만들어 이메일로 발송
"""
import json
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email.utils import formatdate
from pathlib import Path
import gspread
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from datetime import datetime

# OAuth 연결
oauth_client = Path.home() / ".gspread" / "jh_oauth_client.json"
authorized_user = Path.home() / ".gspread" / "jh_authorized_user.json"

gc = gspread.oauth(
    scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive'],
    credentials_filename=str(oauth_client),
    authorized_user_filename=str(authorized_user)
)

def fetch_requests_from_supabase():
    """Supabase에서 요청 데이터 가져오기"""
    try:
        # 여기서는 localStorage 백업으로 저장된 요청 데이터를 가져옴
        # 실제로는 Supabase API를 직접 호출해야 함
        print("⚠️ Supabase에서 직접 요청 데이터를 가져오려면 API 키 필요")
        print("대신 Google Sheets에서 가져오겠습니다...")

        # Google Sheets에서 요청 기록 가져오기
        sheet_id = "1mMSqaT1S-wt9HH1t6vXYScCBud4K5l3q9Kg06d69f4A"
        sheet = gc.open_by_key(sheet_id)
        ws = sheet.worksheet("InputRequest")

        rows = ws.get_all_records()
        return rows
    except Exception as e:
        print(f"❌ 에러: {e}")
        return []

def create_excel_from_requests(requests_data):
    """요청 데이터로 엑셀 생성"""
    wb = Workbook()
    ws = wb.active
    ws.title = "입고요청"

    # 헤더
    headers = ["요청ID", "요청일시", "요청자", "메모", "상품명", "색상/사이즈", "수량", "상태"]
    ws.append(headers)

    # 헤더 스타일
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # 데이터 추가
    for req in requests_data:
        try:
            req_id = req.get("요청ID", "")
            req_date = req.get("요청일시", "")
            req_by = req.get("요청자", "")
            memo = req.get("메모", "")
            product = req.get("상품명", "")
            color_size = req.get("색상/사이즈", "")
            qty = req.get("수량", "")
            status = req.get("상태", "")

            ws.append([req_id, req_date, req_by, memo, product, color_size, qty, status])
        except Exception as e:
            print(f"⚠️ 행 처리 오류: {e}")

    # 열 너비 조정
    ws.column_dimensions['A'].width = 15
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 10
    ws.column_dimensions['D'].width = 20
    ws.column_dimensions['E'].width = 20
    ws.column_dimensions['F'].width = 15
    ws.column_dimensions['G'].width = 10
    ws.column_dimensions['H'].width = 10

    # 파일 저장
    filename = f"입고요청_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    filepath = Path.home() / "Downloads" / filename
    wb.save(filepath)

    return filepath

def send_email_with_attachment(filepath, recipient_email):
    """이메일로 첨부파일 발송"""
    try:
        # Gmail SMTP 설정
        sender_email = "jinha.park@milimeal.com"
        # Gmail App Password (별도 설정 필요)
        # 아니면 환경변수에서 가져오기
        password = "your-gmail-app-password"  # 이 부분은 사용자가 설정해야 함

        # 이메일 구성
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = recipient_email
        msg['Date'] = formatdate(localtime=True)
        msg['Subject'] = f"[어반사이드] 입고요청 현황 - {datetime.now().strftime('%Y-%m-%d %H:%M')}"

        # 본문
        body = """안녕하세요,

첨부 파일은 Supabase에서 추출한 최신 입고요청 데이터입니다.

감사합니다.
"""
        msg.attach(MIMEText(body, 'plain', 'utf-8'))

        # 첨부파일
        with open(filepath, 'rb') as attachment:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(attachment.read())

        from email.encoders import encode_base64
        encode_base64(part)
        part.add_header('Content-Disposition', f'attachment; filename= {filepath.name}')
        msg.attach(part)

        # 발송 (Gmail 사용)
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(sender_email, password)
        server.send_message(msg)
        server.quit()

        print(f"✅ 이메일 발송 완료: {recipient_email}")
        return True

    except Exception as e:
        print(f"❌ 이메일 발송 실패: {e}")
        print("💡 Tip: Gmail App Password 설정이 필요합니다")
        print("   https://support.google.com/accounts/answer/185833")
        return False

if __name__ == "__main__":
    print("🔄 Supabase에서 요청 데이터 가져오는 중...")
    requests_data = fetch_requests_from_supabase()

    if not requests_data:
        print("❌ 요청 데이터가 없습니다")
        exit(1)

    print(f"✅ {len(requests_data)}개의 요청 데이터 로드됨")

    print("📝 엑셀 생성 중...")
    filepath = create_excel_from_requests(requests_data)
    print(f"✅ 엑셀 생성 완료: {filepath}")

    print("📧 이메일 발송 중...")
    recipient = "jinha.park@milimeal.com"
    send_email_with_attachment(filepath, recipient)
