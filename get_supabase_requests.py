#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Supabase에서 최신 요청 데이터 추출
"""
import requests
import json
from datetime import datetime

# Supabase 설정 (app.js에서 가져옴)
SB_URL = "https://owykoqnhwmdhpadxipes.supabase.co"
SB_KEY = "sb_publishable_Pgf79543Sk1FvB_PtWK5PA_2U9jlGbD"

def fetch_requests():
    """Supabase에서 모든 요청 데이터 가져오기"""
    try:
        url = f"{SB_URL}/rest/v1/requests"
        headers = {
            "apikey": SB_KEY,
            "Authorization": f"Bearer {SB_KEY}",
            "Content-Type": "application/json"
        }

        # 최신순 정렬, 모든 데이터 가져오기
        response = requests.get(url, headers=headers)

        if response.status_code == 200:
            requests_data = response.json()
            return requests_data
        else:
            print(f"❌ Supabase 에러: {response.status_code}")
            print(response.text)
            return []

    except Exception as e:
        print(f"❌ 에러: {e}")
        return []

def print_requests(requests_data):
    """요청 데이터 출력"""
    if not requests_data:
        print("❌ 요청 데이터가 없습니다")
        return

    print(f"\n📋 총 {len(requests_data)}개의 요청\n")
    print("=" * 120)

    for idx, req in enumerate(requests_data, 1):
        print(f"\n[{idx}] 요청ID: {req.get('id', '—')}")
        print(f"    요청자: {req.get('requestor', '—')}")
        print(f"    요청일시: {req.get('created_at', '—')}")
        print(f"    상태: {req.get('status', '—')}")
        print(f"    메모: {req.get('memo', '—')}")

        # 품목 정보
        items = req.get('items', [])
        if isinstance(items, str):
            try:
                items = json.loads(items)
            except:
                items = []

        if items:
            print(f"    품목 ({len(items)}개):")
            for item in items:
                if isinstance(item, dict):
                    print(f"      - {item.get('name', '—')} / {item.get('color', '—')} {item.get('size', '—')} × {item.get('qty', 0)}")

        print("    " + "-" * 116)

if __name__ == "__main__":
    print("🔄 Supabase에서 요청 데이터를 가져오는 중...")
    requests_data = fetch_requests()

    # 콘솔 출력
    print_requests(requests_data)

    # JSON 저장
    output_file = "supabase_requests_export.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(requests_data, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 데이터 저장 완료: {output_file}")
