"""DAY6 Special Concert 'The Present' 취소표 모니터 (NOL 티켓)

- 상품: https://nol.yanolja.com/ticket/products/26016335  (goodsCode = 26016335)
- 알림: 텔레그램 (BOT_TOKEN, CHAT_ID 환경변수)
- 같은 잔여석은 다시 알리지 않고, 수량이 늘었거나 새로 생긴 등급만 알림
  (지난 상태는 state.json 에 저장되고, 워크플로가 repo에 커밋해서 유지)
- TEST_MODE=1 이면 텔레그램 연결 테스트 메시지만 보냄
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import requests

GOODS_CODE = "26016335"
PERF_URL = f"https://nol.yanolja.com/ticket/products/{GOODS_CODE}"
API_URL = "https://nol.yanolja.com/ticket/products/api/remaining-seats"
STATE_FILE = "state.json"

# 모니터링할 회차: playSeq -> 표시 이름
# ※ playSeq 번호와 날짜의 대응은 NOL 페이지에서 직접 확인해서 맞춰주세요.
PLAYS = {
    "001": "12월 18일(금) 19:00",
    "002": "12월 19일(토) 18:00",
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


def load_state() -> dict:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(state: dict) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2, sort_keys=True)


def check_remain(play_seq: str):
    """회차별 현재 잔여석 {등급키: (등급명, 수량)} 반환. 조회 실패 시 None"""
    try:
        resp = requests.get(
            API_URL,
            params={"goodsCode": GOODS_CODE, "playSeq": play_seq},
            headers=HEADERS,
            timeout=10,
        )
        print(f"[{play_seq}] HTTP {resp.status_code}")
        resp.raise_for_status()
        result = {}
        for s in resp.json().get("remainSeat", []):
            cnt = int(s.get("remainCnt", 0) or 0)
            if cnt > 0:
                name = s.get("seatGradeName", "?")
                key = str(s.get("seatGrade") or name)
                result[key] = (name, cnt)
        return result
    except Exception as e:
        print(f"[{play_seq}] 조회 오류: {e}")
        return None


def main() -> None:
    if os.environ.get("TEST_MODE") == "1":
        send_telegram("✅ 취소표 알림봇 연결 테스트 성공!\nDAY6 The Present 12/18, 12/19, 12/20 모니터링 준비 완료")
        return

    if datetime.now(KST) > END_AT:
        print("마지막 공연일이 지나 모니터링을 종료합니다.")
        return

    old_state = load_state()
    new_state = dict(old_state)  # 조회에 실패한 회차는 이전 상태 유지
    alerts, summaries, failed = [], [], 0

    for play_seq, label in PLAYS.items():
        current = check_remain(play_seq)
        if current is None:
            failed += 1
            continue
        print(f"[{play_seq} {label}] 잔여석: {current}")

        prev = old_state.get(play_seq, {})
        lines = []
        for key, (name, cnt) in current.items():
            before = int(prev.get(key, 0))
            if cnt > before:  # 새로 생겼거나 늘어난 경우만 알림
                note = "신규" if before == 0 else f"{before}→{cnt}석으로 증가"
                lines.append(f"  ✅ {name} - 잔여: {cnt}석 ({note})")
                short_date = " ".join(label.split()[:2])
                summaries.append(f"{short_date} {name} {cnt}석")
        if lines:
            alerts.append(f"📅 {label}\n" + "\n".join(lines))

        # 현재 상태 저장 (줄어들거나 사라진 것도 반영해야 다시 생길 때 알림이 옴)
        new_state[play_seq] = {key: cnt for key, (_, cnt) in current.items()}

    # 전부 조회 실패면 '매진'이 아니라 '조회 실패'로 표시하고 실행을 실패 처리
    if failed == len(PLAYS):
        print("모든 회차 조회 실패 - API 주소/차단 여부를 확인하세요 (매진 아님)")
        sys.exit(1)

    if alerts:
        head = " / ".join(summaries[:2])
        if len(summaries) > 2:
            head += f" 외 {len(summaries) - 2}건"
        msg = (
            f"🚨 {head}\n\n"
            "DAY6 The Present 취소표 발생!\n\n"
            + "\n\n".join(alerts)
            + f"\n\n🔗 {PERF_URL}"
        )
        send_telegram(msg)  # 전송 실패 시 예외 → 상태 저장 안 함 → 다음 실행에서 재시도
        print("텔레그램 알림 전송!")
    else:
        print("새로 생기거나 늘어난 잔여석 없음 (알림 없음)")

    save_state(new_state)


if __name__ == "__main__":
    main()
