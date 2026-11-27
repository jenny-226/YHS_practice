"""해외제조업소 코드 조회 + 2년 갱신 만료일 알림.

사용 예)
  python main.py --ping                 # 1페이지만 불러 연결 확인
  python main.py --inspect              # 날짜 필드 값 확인 (만료일 기준 필드 고르기)
  python main.py                        # 전체 조회 → 만료 임박 순 출력
  python main.py --code ABC123          # 특정 업소 코드만
  python main.py --csv output/result.csv
  python main.py --from-file tests/sample_response.json   # 오프라인 테스트
"""
import argparse
import csv
import os
import sys

from api_client import ApiError, fetch_all, fetch_page, load_from_file
from config import load_config
from expiry import evaluate, parse_date

# 응답 필드 중 날짜로 보이는 것들
DATE_FIELDS = [
    "FCLT_RTRCN_DT", "CERT_INST_CERT_DT", "CERT_INST_EXPRN_DT", "DSCTN_DT",
    "FOOD_SLDT_BGNG_DT", "FOOD_SLDT_END_DT", "MARN_BGNG_DT",
]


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


def cmd_inspect(args, cfg):
    items = get_items(args, cfg, max_pages=1)
    print(f"샘플 {min(5, len(items))}건의 날짜 필드 값 (총 {len(items)}건 중 값이 채워진 비율)\n")
    for f in DATE_FIELDS:
        filled = sum(1 for it in items if parse_date(it.get(f)))
        samples = [str(it.get(f) or "") for it in items[:5]]
        print(f"  {f:<20} 채움 {filled}/{len(items)}  예: {samples}")
    print("\n→ 2년 갱신 기준일에 해당하는 필드를 .env 의 EXPIRY_BASE_FIELD 에 넣으세요.")


def cmd_run(args, cfg):
    items = get_items(args, cfg)
    if args.code:
        items = [it for it in items if str(it.get("OCTR_MNFT_BSSH_CD", "")).strip() == args.code]
    print(f"조회 {len(items)}건")
    if not cfg.expiry_base_field:
        print("[안내] EXPIRY_BASE_FIELD 가 비어 있어 만료일을 계산하지 않았습니다. "
              "`python main.py --inspect` 로 기준 필드를 확인하세요.")
    results = [evaluate(it, cfg.expiry_base_field, cfg.renewal_years, cfg.alert_days) for it in items]
    results.sort(key=lambda r: (r.days_left is None, r.days_left if r.days_left is not None else 0))

    print(f"\n{'업소코드':<14}{'업소명':<30}{'국가':<10}{'기준일':<12}{'만료일':<12}{'D-day':>7}  상태")
    for r in results:
        dday = format_dday(r.days_left)
        print(f"{r.code:<14}{r.name[:28]:<30}{r.country[:8]:<10}{str(r.base_date or ''):<12}"
              f"{str(r.expiry_date or ''):<12}{dday:>7}  {r.level}{' (폐업)' if r.closed else ''}")

    alerts = [r for r in results if r.days_left is not None and r.level != "정상" and not r.closed]
    print(f"\n알림 대상 {len(alerts)}건 (만료 {cfg.alert_days[0]}일 전부터, 폐업 제외)")

    if args.csv:
        os.makedirs(os.path.dirname(args.csv) or ".", exist_ok=True)
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["업소코드", "업소명", "국가", "기준일", "만료일", "남은일수", "상태", "폐업"])
            for r in results:
                w.writerow([r.code, r.name, r.country, r.base_date or "", r.expiry_date or "",
                            "" if r.days_left is None else r.days_left, r.level, "Y" if r.closed else ""])
        print(f"CSV 저장: {args.csv}")


def main():
    p = argparse.ArgumentParser(description="해외제조업소 코드 조회 + 2년 갱신 만료 알림")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--ping", action="store_true", help="1페이지만 불러 연결 확인")
    g.add_argument("--inspect", action="store_true", help="날짜 필드 값 확인")
    p.add_argument("--code", help="특정 해외제조업소 코드만 보기")
    p.add_argument("--csv", help="결과를 CSV로 저장할 경로")
    p.add_argument("--from-file", help="API 대신 저장된 응답 JSON 파일 사용")
    args = p.parse_args()
    cfg = load_config()
    try:
        if args.ping:
            cmd_ping(args, cfg)
        elif args.inspect:
            cmd_inspect(args, cfg)
        else:
            cmd_run(args, cfg)
    except ApiError as e:
        sys.exit(f"[API 오류] {e}")


if __name__ == "__main__":
    main()
