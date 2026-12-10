"""DAY6 Special Concert 'The Present' 취소표 모니터 (NOL 티켓 / 인터파크 API)

- 대상: https://nol.yanolja.com/ticket/products/26016335  (goodsCode = 26016335)
- 날짜: 2026-12-18, 2026-12-20
- 알림: 텔레그램 (BOT_TOKEN, CHAT_ID 환경변수)
- TEST_MODE=1 이면 텔레그램 연결 테스트 메시지만 보냄
"""
import os
import sys
from datetime import datetime, timedelta, timezone

import requests

GOODS_CODE = "26016335"
PERF_URL = f"https://nol.yanolja.com/ticket/products/{GOODS_CODE}"
BASE_URL = "https://api-ticketfront.interpark.com"

# 모니터링할 날짜 (YYYYMMDD)
PLAY_DATES = ["20261218", "20261220"]

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

# sec-ch-ua 헤더가 없으면 403이 날 수 있음
HEADERS = {
    "sec-ch-ua-platform": '"macOS"',
    "referer": "https://tickets.interpark.com/",
    "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "accept": "application/json, text/plain, */*",
    "sec-ch-ua": '"HeadlessChrome";v="141", "Not?A_Brand";v="8", "Chromium";v="141"',
    "accept-language": "ko-KR",
    "sec-ch-ua-mobile": "?0",
}

KST = timezone(timedelta(hours=9))


def send_telegram(message: str) -> None:
    resp = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": message},
        timeout=10,
    )
    print(f"텔레그램 응답: {resp.status_code}")
    resp.raise_for_status()


def get_grade_map() -> dict:
    """좌석 등급 번호 -> 등급명 (예: {"1": "스탠딩", "2": "지정석"})"""
    url = f"{BASE_URL}/v1/goods/{GOODS_CODE}/bestprices/group"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        return {
            str(g.get("seatGrade")): g.get("seatGradeName", "?")
            for g in resp.json().get("data", [])
            if g.get("seatGrade")
        }
    except Exception as e:
        print(f"등급 조회 오류: {e}")
        return {}


def check_remain(play_date: str):
    """잔여석 리스트 반환. 빈 리스트=매진, 항목 있으면 취소표. 실패 시 None"""
    url = f"{BASE_URL}/v1/goods/{GOODS_CODE}/playSeq/PlayDate/{play_date}/ALL"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        print(f"[{play_date}] HTTP {resp.status_code}")
        resp.raise_for_status()
        return resp.json().get("data", {}).get("remainSeat", [])
    except Exception as e:
        print(f"[{play_date}] 조회 오류: {e}")
        return None


def main() -> None:
    if os.environ.get("TEST_MODE") == "1":
        send_telegram("✅ 취소표 알림봇 연결 테스트 성공!\nDAY6 The Present 12/18, 12/20 모니터링 준비 완료")
        return

    today = datetime.now(KST).strftime("%Y%m%d")
    dates = [d for d in PLAY_DATES if d >= today]
    if not dates:
        print("모니터링할 날짜가 모두 지났습니다.")
        return

    grade_map = get_grade_map()
    print(f"등급 정보: {grade_map}")

    available, failed = [], 0
    for date in dates:
        remain = check_remain(date)
        label = f"{date[:4]}년 {date[4:6]}월 {date[6:]}일"
        if remain is None:
            failed += 1
            continue
        print(f"[{label}] remainSeat: {remain}")
        if remain:
            lines = []
            for r in remain:
                grade = grade_map.get(str(r.get("seatGrade", "")), r.get("seatGradeName", "?"))
                lines.append(f"  ✅ {grade} - 잔여: {r.get('remainCnt', '?')}석 ({r.get('playSeqName', '')})")
            available.append(f"📅 {label}\n" + "\n".join(lines))

    if available:
        msg = "🚨 DAY6 The Present 취소표 발생!\n\n" + "\n\n".join(available) + f"\n\n🔗 {PERF_URL}"
        send_telegram(msg)
        print("텔레그램 알림 전송!")
    else:
        print("모두 매진 상태")

    # 전부 조회 실패(403 등)면 Actions 실행을 실패로 표시해서 눈에 띄게 함
    if failed == len(dates):
        sys.exit(1)


if __name__ == "__main__":
    main()
