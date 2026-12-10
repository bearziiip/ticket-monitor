"""DAY6 Special Concert 'The Present' 취소표 모니터 (NOL 티켓)

- 상품: https://nol.yanolja.com/ticket/products/26016335  (goodsCode = 26016335)
- 알림: 텔레그램 (BOT_TOKEN, CHAT_ID 환경변수)
- TEST_MODE=1 이면 텔레그램 연결 테스트 메시지만 보냄
"""
import os
import sys
from datetime import datetime, timedelta, timezone

import requests

GOODS_CODE = "26016335"
PERF_URL = f"https://nol.yanolja.com/ticket/products/{GOODS_CODE}"
API_URL = "https://nol.yanolja.com/ticket/products/api/remaining-seats"

# 모니터링할 회차: playSeq -> 표시 이름
# ※ playSeq 번호와 날짜의 대응은 NOL 페이지에서 직접 확인해서 맞춰주세요.
PLAYS = {
    "001": "12월 18일(금) 19:00",
    "003": "12월 20일(일) 17:00",
}

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

HEADERS = {
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
    ),
    "accept": "application/json, text/plain, */*",
    "accept-language": "ko-KR,ko;q=0.9",
    "referer": PERF_URL,
}

KST = timezone(timedelta(hours=9))
END_AT = datetime(2026, 12, 20, 23, 59, tzinfo=KST)  # 마지막 공연일 이후엔 종료


def send_telegram(message: str) -> None:
    resp = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": message},
        timeout=10,
    )
    print(f"텔레그램 응답: {resp.status_code}")
    resp.raise_for_status()


def check_remain(play_seq: str):
    """회차별 잔여석 리스트 반환 (remainCnt > 0 인 것만). 조회 실패 시 None"""
    try:
        resp = requests.get(
            API_URL,
            params={"goodsCode": GOODS_CODE, "playSeq": play_seq},
            headers=HEADERS,
            timeout=10,
        )
        print(f"[{play_seq}] HTTP {resp.status_code}")
        resp.raise_for_status()
        seats = resp.json().get("remainSeat", [])
        return [s for s in seats if int(s.get("remainCnt", 0) or 0) > 0]
    except Exception as e:
        print(f"[{play_seq}] 조회 오류: {e}")
        return None


def main() -> None:
    if os.environ.get("TEST_MODE") == "1":
        send_telegram("✅ 취소표 알림봇 연결 테스트 성공!\nDAY6 The Present 12/18, 12/20 모니터링 준비 완료")
        return

    if datetime.now(KST) > END_AT:
        print("마지막 공연일이 지나 모니터링을 종료합니다.")
        return

    available, failed = [], 0
    for play_seq, label in PLAYS.items():
        remain = check_remain(play_seq)
        if remain is None:
            failed += 1
            continue
        print(f"[{play_seq} {label}] 잔여석: {remain}")
        if remain:
            lines = [f"  ✅ {s.get('seatGradeName', '?')} - 잔여: {s.get('remainCnt')}석" for s in remain]
            available.append(f"📅 {label}\n" + "\n".join(lines))

    # 전부 조회 실패면 '매진'이 아니라 '조회 실패'로 표시하고 실행을 실패 처리
    if failed == len(PLAYS):
        print("모든 회차 조회 실패 - API 주소/차단 여부를 확인하세요 (매진 아님)")
        sys.exit(1)

    if available:
        msg = "🚨 DAY6 The Present 취소표 발생!\n\n" + "\n\n".join(available) + f"\n\n🔗 {PERF_URL}"
        send_telegram(msg)
        print("텔레그램 알림 전송!")
    else:
        print("모두 매진 상태")


if __name__ == "__main__":
    main()
