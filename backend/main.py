"""해외제조업소 2년 갱신 / 5년 정밀검사 업데이트 알림.

마감 3개월 전 단계에 들어온 것(먼저 업데이트)과 1개월 전 단계에 들어온 것을 따로 띄운다.
두 단계는 겹치지 않는다: 1개월 이내로 들어오면 3개월 목록에서 빠지고 1개월 목록으로 옮겨진다.

사용 예)
  python main.py --ping                 # 1페이지만 불러 연결 확인
  python main.py --inspect              # 날짜 필드 값 확인 (기준 필드 고르기)
  python main.py                        # 랜덤 3개 업소: 이름/승인일/다음 갱신·정밀검사일/코드 (기본)
  python main.py -n 5                   # 랜덤 5개
  python main.py --all                  # 전체 조회 → 3개월 전 / 1개월 전 업데이트 대상 출력
  python main.py --all --code ABC123    # 특정 업소 코드만
  python main.py --all --csv output/result.csv
  python main.py --from-file tests/sample_response.json   # 오프라인 테스트
"""
import argparse
import csv
import os
import random
import sys

from api_client import ApiError, fetch_all, fetch_page, load_from_file
from config import load_config
from datetime import date

from expiry import build_notices, find_base_date, is_closed, next_due, parse_date

# 응답 필드 중 날짜로 보이는 것들
DATE_FIELDS = [
    "FCLT_RTRCN_DT", "CERT_INST_CERT_DT", "CERT_INST_EXPRN_DT", "DSCTN_DT",
    "FOOD_SLDT_BGNG_DT", "FOOD_SLDT_END_DT", "MARN_BGNG_DT",
]


def pick_random_items(args, cfg, n):
    """폐업하지 않은 업소 n개를 랜덤으로 뽑는다. 전체를 받지 않고 랜덤 위치만 1건씩 조회."""
    if args.from_file:
        pool = [it for it in load_from_file(args.from_file) if not is_closed(it)]
        return random.sample(pool, min(n, len(pool)))
    require_settings(cfg)
    _, total = fetch_page(cfg.api_url, cfg.service_key, 1, 1)
    picked, seen = [], set()
    for _ in range(n * 5):  # 폐업 업소에 걸리면 다시 뽑기
        if len(picked) >= n or len(seen) >= total:
            break
        idx = random.randint(1, total)
        if idx in seen:
            continue
        seen.add(idx)
        items, _ = fetch_page(cfg.api_url, cfg.service_key, idx, 1)
        if items and not is_closed(items[0]):
            picked.append(items[0])
    return picked


def cmd_random(args, cfg):
    items = pick_random_items(args, cfg, args.n)
    if not items:
        print("가져온 업소가 없습니다.")
        return
    today = date.today()
    for it in items:
        print("[")
        print(f"해외제조업소명: {it.get('OCTR_MNFT_BSSH_NM') or '-'}")
        for s in cfg.schedules():
            base, field = find_base_date(it, s.base_field)
            due = next_due(base, s.years, today) if base else None
            print(f"{s.label} 기준일: {base or '정보 없음'}" + (f"  ({field})" if field else ""))
            print(f"{s.label} 다음 마감일: {due or '계산 불가'}"
                  + (f"  ({format_dday((due - today).days)})" if due else ""))
        print(f"해외제조업소코드: {it.get('OCTR_MNFT_BSSH_CD') or '-'}")
        print("]")


def require_settings(cfg):
    missing = [n for n, v in (("DATA_GO_KR_SERVICE_KEY", cfg.service_key), ("API_URL", cfg.api_url)) if not v]
    if missing:
        sys.exit(f"[설정 오류] .env 에 {', '.join(missing)} 값을 넣어주세요. (.env.example 참고)")


def format_dday(days_left):
    if days_left is None:
        return ""
    return f"D-{days_left}" if days_left >= 0 else f"D+{-days_left}"


def get_items(args, cfg, max_pages=None):
    if args.from_file:
        return load_from_file(args.from_file)
    require_settings(cfg)
    return list(fetch_all(cfg.api_url, cfg.service_key, cfg.num_of_rows, max_pages=max_pages))


def cmd_ping(args, cfg):
    if args.from_file:
        items = load_from_file(args.from_file)
        total = len(items)
    else:
        require_settings(cfg)
        items, total = fetch_page(cfg.api_url, cfg.service_key, 1, 3)
    print(f"[OK] 연결 성공 - 전체 {total}건, 샘플 {min(3, len(items))}건")
    for it in items[:3]:
        print(f"  - {it.get('OCTR_MNFT_BSSH_CD')} | {it.get('OCTR_MNFT_BSSH_NM')} | {it.get('NATN_NM')}")


def cmd_raw(args, cfg):
    import requests
    require_settings(cfg)
    resp = requests.get(cfg.api_url, params={"serviceKey": cfg.service_key, "pageNo": 1,
                                             "numOfRows": 1, "type": "json"}, timeout=20)
    print(resp.text[:3000])


def cmd_inspect(args, cfg):
    items = get_items(args, cfg, max_pages=1)
    print(f"샘플 {min(5, len(items))}건의 날짜 필드 값 (총 {len(items)}건 중 값이 채워진 비율)\n")
    for f in DATE_FIELDS:
        filled = sum(1 for it in items if parse_date(it.get(f)))
        samples = [str(it.get(f) or "") for it in items[:5]]
        print(f"  {f:<20} 채움 {filled}/{len(items)}  예: {samples}")
    print("\n→ 2년 갱신 기준 필드는 EXPIRY_BASE_FIELD, 5년 정밀검사 기준 필드는 INSPECTION_BASE_FIELD 에 넣으세요.")


def stage_title(months, is_first):
    return f"마감 {months}개월 전 - {'먼저 ' if is_first else ''}업데이트 대상"


def cmd_run(args, cfg):
    items = get_items(args, cfg)
    if args.code:
        items = [it for it in items if str(it.get("OCTR_MNFT_BSSH_CD", "")).strip() == args.code]
    today = date.today()
    print(f"조회 {len(items)}건 (기준일 {today}, 폐업 제외)")

    notices = build_notices(items, cfg.schedules(), today, cfg.alert_months)
    for i, (months, lst) in enumerate(notices.items()):
        print(f"\n=== {stage_title(months, i == 0)} : {len(lst)}건 ===")
        if not lst:
            print("  (없음)")
            continue
        print(f"{'구분':<20}{'업소코드':<14}{'업소명':<30}{'국가':<10}{'기준일':<12}{'마감일':<12}{'D-day':>7}")
        for n in lst:
            print(f"{n.schedule:<20}{n.code:<14}{n.name[:28]:<30}{n.country[:8]:<10}"
                  f"{str(n.base_date):<12}{str(n.due_date):<12}{format_dday(n.days_left):>7}")

    if args.csv:
        os.makedirs(os.path.dirname(args.csv) or ".", exist_ok=True)
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["알림단계", "구분", "업소코드", "업소명", "국가", "기준일", "기준필드", "마감일", "남은일수"])
            for months, lst in notices.items():
                for n in lst:
                    w.writerow([f"{months}개월 전", n.schedule, n.code, n.name, n.country,
                                n.base_date, n.base_field, n.due_date, n.days_left])
        print(f"\nCSV 저장: {args.csv}")


def main():
    p = argparse.ArgumentParser(description="해외제조업소 2년 갱신 / 5년 정밀검사 업데이트 알림")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--ping", action="store_true", help="1페이지만 불러 연결 확인")
    g.add_argument("--inspect", action="store_true", help="날짜 필드 값 확인")
    g.add_argument("--raw", action="store_true", help="API 원본 응답 1건 출력 (구조 확인용)")
    g.add_argument("--all", action="store_true", help="전체 조회 후 3개월 전 / 1개월 전 업데이트 대상 출력")
    p.add_argument("-n", type=int, default=3, help="랜덤으로 보여줄 업소 수 (기본 3)")
    p.add_argument("--code", help="특정 해외제조업소 코드만 보기")
    p.add_argument("--csv", help="결과를 CSV로 저장할 경로")
    p.add_argument("--from-file", help="API 대신 저장된 응답 JSON 파일 사용")
    args = p.parse_args()
    cfg = load_config()
    try:
        if args.ping:
            cmd_ping(args, cfg)
        elif args.raw:
            cmd_raw(args, cfg)
        elif args.inspect:
            cmd_inspect(args, cfg)
        elif args.all or args.code or args.csv:
            cmd_run(args, cfg)
        else:
            cmd_random(args, cfg)
    except ApiError as e:
        sys.exit(f"[API 오류] {e}")


if __name__ == "__main__":
    main()
