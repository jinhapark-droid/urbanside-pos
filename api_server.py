#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import sys
sys.stdout.reconfigure(encoding='utf-8')

from http.server import HTTPServer, BaseHTTPRequestHandler
import gspread
from datetime import datetime
import requests

gc = gspread.oauth(
    scopes=['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive'],
    credentials_filename=r'C:\Users\hyoji\.gspread\jh_oauth_client.json',
    authorized_user_filename=r'C:\Users\hyoji\.gspread\jh_authorized_user.json'
)

# 사용자 Google Sheets ID (하드코딩)
SHEET_ID = "1Yv658Sxn-5Mb_bbcr4pPQfya3qqEJQqEfiDa36cm4nM"
existing_orders = set()

# Supabase 설정
SB_URL = "https://owykoqnhwmdhpadxipes.supabase.co"
SB_KEY = "sb_publishable_Pgf79543Sk1FvB_PtWK5PA_2U9jlGbD"

def fetch_sale_from_supabase(order_id):
    """Supabase에서 특정 주문 조회 (RPC 사용으로 더 안정적)"""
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
            # sales 데이터에서 주문 ID로 검색
            for path, doc in docs:
                if path.startswith('s/chungcheong/sales/') and doc and doc.get('id') == order_id:
                    return doc
        return None
    except Exception as e:
        print(f"❌ Supabase 조회 오류: {e}")
        return None

def sale_to_sheet_row(sale):
    """Supabase 주문 데이터를 Sheets 행으로 변환"""
    if not sale:
        return None

    try:
        from datetime import datetime as dt
        ts = sale.get('ts', 0)
        datetime_obj = dt.fromtimestamp(ts / 1000)
        datetime_str = datetime_obj.strftime("%Y-%m-%d %H:%M:%S")

        orderNo = sale.get('orderNo', '')
        hyundaiReceiptNo = sale.get('hyundaiReceiptNo', '') or ''
        custName = sale.get('custName', '—')
        custPhone = sale.get('custPhone', '') or ''
        cust_info = f"{custName} {custPhone}".strip() if custName != '—' or custPhone else '—'

        # 모든 상품 명시
        items = sale.get('items', [])
        product_list = [item.get('name', '—') for item in items if item.get('name')]
        if product_list:
            name = "\n".join(product_list)
        else:
            name = "—"

        total = sale.get('total', 0)

        # 유형 (pickup/ship/pre)
        type_set = set(item.get('type', 'pickup') for item in items)
        type_map = {'pickup': '현장수령', 'ship': '택배', 'pre': '사전'}
        type_str = " / ".join(type_map.get(t, t) for t in sorted(type_set))

        # 상태 판정 (Supabase 기반)
        status = sale.get('status', 'done')

        # 1. status가 canceled면 취소
        if status == 'canceled':
            status = '취소'
        # 2. cancels 배열이 있으면 취소/부분취소 판정
        elif sale.get('cancels') and len(sale.get('cancels', [])) > 0:
            cancels = sale.get('cancels', [])
            total_refund = sum(c.get('refund', 0) for c in cancels)
            # 환불이 전체 금액이면 취소, 아니면 부분취소
            if total_refund >= total and total > 0:
                status = '취소'
            else:
                status = '부분취소'
        # 3. 기본값
        elif status == 'done':
            status = '판매'
        else:
            status = '판매'

        return [datetime_str, orderNo, hyundaiReceiptNo, cust_info, name, type_str, total, status]
    except Exception as e:
        print(f"❌ 행 변환 오류: {e}")
        return None

def sale_to_product_rows(sale):
    """Supabase 주문 데이터를 상품별 Sheets 행으로 변환 (상품 1개당 1행)"""
    if not sale:
        return []

    try:
        from datetime import datetime as dt
        ts = sale.get('ts', 0)
        datetime_obj = dt.fromtimestamp(ts / 1000)
        datetime_str = datetime_obj.strftime("%Y-%m-%d %H:%M:%S")

        orderNo = sale.get('orderNo', '')
        total = sale.get('total', 0)

        # 주문자 정보 ✅
        custName = sale.get('custName', '—')
        custPhone = sale.get('custPhone', '') or ''
        cust_info = f"{custName} {custPhone}".strip() if custName != '—' or custPhone else '—'

        # 상태 판정 (Supabase 기반)
        status = sale.get('status', 'done')
        if status == 'canceled':
            status = '취소'
        elif sale.get('cancels') and len(sale.get('cancels', [])) > 0:
            cancels = sale.get('cancels', [])
            total_refund = sum(c.get('refund', 0) for c in cancels)
            if total_refund >= total and total > 0:
                status = '취소'
            else:
                status = '부분취소'
        elif status == 'done':
            status = '판매'
        else:
            status = '판매'

        # 상품별로 행 생성
        items = sale.get('items', [])
        rows = []
        for item in items:
            bc = item.get('bc', '—')
            name = item.get('name', '—')
            item_price = item.get('price', 0)  # ✅ 개별 상품 가격

            rows.append([datetime_str, orderNo, cust_info, bc, name, item_price, status])

        return rows if rows else []
    except Exception as e:
        print(f"❌ 상품행 변환 오류: {e}")
        return []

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
                data = json.loads(body)
                order_id = data.get("id", "")
                order_no = data.get("orderNo", "")

                if order_no in existing_orders:
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "duplicate"}).encode())
                    return

                # Supabase에서 주문 조회
                sale = fetch_sale_from_supabase(order_id)
                if not sale:
                    raise Exception(f"Supabase에서 주문 {order_id}을 찾을 수 없어요.")

                sheet = gc.open_by_key(SHEET_ID)

                # ✅ 상품별_주문 탭에 상품별 행 추가
                ws_products = sheet.worksheet("상품별_주문")
                product_rows = sale_to_product_rows(sale)

                if not product_rows:
                    raise Exception("상품별 데이터 변환 실패")

                for prow in product_rows:
                    ws_products.append_row(prow)

                # ✅ 주문조회 탭에 주문-수준 행 추가 (있으면)
                try:
                    ws_orders = sheet.worksheet("주문조회")
                    order_row = sale_to_sheet_row(sale)
                    if order_row:
                        ws_orders.append_row(order_row)
                except Exception as e:
                    print(f"⚠️ 주문조회 탭 추가 실패: {e}")

                existing_orders.add(order_no)

                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok"}).encode())
                print(f"✅ {order_no} 추가됨 · 상품 {len(product_rows)}개 행")
                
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
