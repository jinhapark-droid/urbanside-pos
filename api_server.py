#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import sys
sys.stdout.reconfigure(encoding='utf-8')

from http.server import HTTPServer, BaseHTTPRequestHandler
import gspread
from datetime import datetime

gc = gspread.oauth(
    scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive'],
    credentials_filename=r'C:\Users\hyoji\.gspread\jh_oauth_client.json',
    authorized_user_filename=r'C:\Users\hyoji\.gspread\jh_authorized_user.json'
)

# 사용자 Google Sheets ID (하드코딩)
SHEET_ID = "1Yv658Sxn-5Mb_bbcr4pPQfya3qqEJQqEfiDa36cm4nM"
existing_orders = set()

def get_sheet():
    global existing_orders
    sheet = gc.open_by_key(SHEET_ID)
    ws = sheet.get_worksheet(0)

    # 기존 주문번호 로드
    try:
        rows = ws.get_all_records()
        for row in rows:
            if row.get("주문번호"):
                existing_orders.add(row["주문번호"])
    except:
        pass

    return sheet

class PosHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/order":
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length)
            
            try:
                sale = json.loads(body)
                order_no = sale.get("orderNo", "")
                
                if order_no in existing_orders:
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "duplicate"}).encode())
                    return
                
                sheet = gc.open(SHEET_TITLE)
                ws = sheet.get_worksheet(0)
                
                status = "교환" if "_EX" in order_no else "판매"
                
                try:
                    dt = datetime.fromtimestamp(sale.get("ts", 0) / 1000)
                    date = dt.strftime("%Y-%m-%d")
                    time_str = dt.strftime("%H:%M:%S")
                except:
                    date = ""
                    time_str = ""
                
                items = sale.get("items", [])
                # 모든 상품을 줄바꿈으로 표시
                product_list = []
                for item in items:
                    item_name = item.get("name", "—")
                    if item_name and item_name != "—":
                        product_list.append(item_name)

                # 첫 상품 + 나머지 개수
                if product_list:
                    if len(product_list) == 1:
                        name = product_list[0]
                    else:
                        name = "\n".join(product_list) + f"\n({len(product_list)}개)"
                else:
                    name = "—"

                # 주문자 정보 (고객 이름 + 전화번호)
                cust_name = sale.get("custName", "—")
                cust_phone = sale.get("custPhone", "")
                cust_info = f"{cust_name} {cust_phone}".strip() if cust_name != "—" or cust_phone else "—"

                datetime_str = f"{date} {time_str}".strip() if date and time_str else ""

                # 상태 판정 (실매출 기준)
                # 1. 실매출이 0이면 취소
                if sale.get("total", 0) == 0:
                    status = "취소"
                # 2. cancels 배열에서 모든 상품이 취소되었는지 확인
                elif sale.get("cancels") and len(sale.get("cancels", [])) > 0:
                    cancels = sale.get("cancels", [])
                    total_qty = sum(item.get("qty", 0) for item in items)
                    # 취소된 상품의 총 개수를 계산
                    total_canceled = 0
                    for cancel in cancels:
                        for line in cancel.get("lines", []):
                            total_canceled += line.get("qty", 0)
                    if total_canceled >= total_qty and total_qty > 0:
                        status = "취소"
                    else:
                        status = "부분취소"
                elif "_EX" in order_no:
                    status = "교환"
                else:
                    status = "판매"

                # 실매출 계산: 판매금액 - 취소/환불금액
                total = sale.get("total", 0)
                refund = sum(cancel.get("refund", 0) for cancel in sale.get("cancels", []))
                net_sales = total - refund

                row_data = [
                    datetime_str,
                    order_no,
                    cust_info,
                    name,
                    total,          # 판매금액
                    net_sales,      # 실매출 (판매금액 - 환불)
                    status
                ]
                
                ws.append_row(row_data)
                existing_orders.add(order_no)
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok"}).encode())
                print(f"✅ {order_no} (PIN: {pin}) 추가됨")
                
            except Exception as e:
                print(f"❌ 오류: {e}")
                self.send_response(500)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode())
        elif self.path == "/upload-slip":
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length)

            try:
                import io
                from urllib.parse import parse_qs

                # FormData 파싱 (간단한 방식)
                boundary = self.headers.get('Content-Type').split('boundary=')[1].encode()
                parts = body.split(b'--' + boundary)

                filename = ""
                file_data = None

                for part in parts:
                    if b'filename=' in part:
                        # 파일명 추출
                        try:
                            start = part.find(b'filename="') + 10
                            end = part.find(b'"', start)
                            filename = part[start:end].decode()
                        except:
                            filename = "전표.xlsx"

                        # 파일 데이터 추출 (헤더와 경계 제거)
                        header_end = part.find(b'\r\n\r\n')
                        file_data = part[header_end+4:-2]  # 마지막 \r\n 제거

                if file_data and filename:
                    # Google Drive에 업로드
                    folder_id = "1LK5YfE9l_Fp1dzIY0jLaJ6mI-MlqGAoZ"  # 요청 전표 폴더 ID (변경 필요)

                    file_metadata = {
                        'name': filename,
                        'parents': [folder_id]
                    }

                    # Google Drive API 사용 (gspread의 underlying auth)
                    drive = gc.auth.client.files()
                    file_obj = drive.create(
                        body=file_metadata,
                        media_body=io.BytesIO(file_data),
                        media_mime_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                        fields='id'
                    ).execute()

                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        "status": "ok",
                        "file_id": file_obj.get('id'),
                        "filename": filename
                    }).encode())
                    print(f"📤 Google Drive 업로드: {filename}")
                else:
                    raise Exception("파일 데이터 없음")

            except Exception as e:
                print(f"❌ 업로드 오류: {e}")
                self.send_response(500)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode())
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        pass

get_sheet()

server = HTTPServer(('127.0.0.1', 9876), PosHandler)
print("🚀 POS API Server 시작: http://127.0.0.1:9876")
print(f"시트: {SHEET_ID}")
print("주문 완료 시 Google Sheets에 자동 기록 (담당자PIN 포함)\n")

try:
    server.serve_forever()
except KeyboardInterrupt:
    print("\n🛑 서버 중지")
