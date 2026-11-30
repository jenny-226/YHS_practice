from datetime import date

from api_client import normalize_items, parse_response, ApiError
from expiry import (Schedule, add_months, add_years, build_notices, evaluate, find_base_date,
                    next_due, notice_stage, parse_date)

import pytest

RENEWAL = Schedule("renewal", "해외제조업소 갱신(2년)", 2)
INSPECTION = Schedule("inspection", "정밀검사(5년)", 5)


def test_parse_date_formats():
    assert parse_date("20250101") == date(2025, 1, 1)
    assert parse_date("2025-01-01") == date(2025, 1, 1)
    assert parse_date("") is None
    assert parse_date(None) is None
    assert parse_date("abc") is None


def test_add_years_leap_day():
    assert add_years(date(2024, 2, 29), 2) == date(2026, 2, 28)
    assert add_years(date(2025, 3, 1), 2) == date(2027, 3, 1)


def test_add_months_clamps_to_month_end():
    assert add_months(date(2026, 5, 31), -3) == date(2026, 2, 28)
    assert add_months(date(2027, 1, 15), -1) == date(2026, 12, 15)
    assert add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)


def test_next_due_rolls_forward_by_cycle():
    today = date(2026, 11, 28)
    assert next_due(date(2025, 1, 1), 2, today) == date(2027, 1, 1)
    assert next_due(date(2016, 1, 1), 2, today) == date(2028, 1, 1)   # 2018,…,2026 지나감
    assert next_due(date(2016, 12, 1), 2, today) == date(2026, 12, 1)
    assert next_due(date(2022, 2, 1), 5, today) == date(2027, 2, 1)
    assert next_due(date(2021, 11, 28), 5, today) == date(2026, 11, 28)  # 마감 당일 포함
    assert next_due(date(2026, 11, 28), 2, today) == date(2028, 11, 28)  # 승인 당일은 첫 주기 뒤


def test_notice_stage_is_exclusive():
    due = date(2027, 2, 28)
    assert notice_stage(due, date(2026, 11, 27)) is None   # 3개월 전 하루 전
    assert notice_stage(due, date(2026, 11, 28)) == 3      # 정확히 3개월 전
    assert notice_stage(due, date(2027, 1, 27)) == 3       # 1개월 전 하루 전
    assert notice_stage(due, date(2027, 1, 28)) == 1       # 정확히 1개월 전 → 1개월 목록으로 이동
    assert notice_stage(due, date(2027, 2, 28)) == 1       # 마감 당일
    assert notice_stage(due, date(2027, 3, 1)) is None     # 지남


def test_evaluate_returns_notice_only_in_stage():
    item = {"OCTR_MNFT_BSSH_CD": "X1", "MARN_BGNG_DT": "20250101"}
    s = Schedule("renewal", "갱신", 2, "MARN_BGNG_DT")
    n = evaluate(item, s, date(2026, 11, 27))
    assert n.due_date == date(2027, 1, 1) and n.days_left == 35 and n.stage == 3
    assert evaluate(item, s, date(2026, 12, 1)).stage == 1
    assert evaluate(item, s, date(2026, 9, 1)) is None


def test_evaluate_without_base_date():
    assert evaluate({"OCTR_MNFT_BSSH_CD": "X1"}, RENEWAL, date(2026, 11, 28)) is None


def test_find_base_date_fallback_order():
    item = {"MARN_BGNG_DT": "20200101", "CERT_INST_CERT_DT": "20190101"}
    assert find_base_date(item) == (date(2020, 1, 1), "MARN_BGNG_DT")
    assert find_base_date(item, "CERT_INST_CERT_DT") == (date(2019, 1, 1), "CERT_INST_CERT_DT")
    assert find_base_date(item, "FOOD_SLDT_BGNG_DT") == (None, None)


def test_build_notices_splits_by_stage_and_schedule():
    today = date(2026, 11, 28)
    items = [
        {"OCTR_MNFT_BSSH_CD": "A", "MARN_BGNG_DT": "20250115"},  # 갱신 2027-01-15 → 3개월
        {"OCTR_MNFT_BSSH_CD": "B", "MARN_BGNG_DT": "20241215"},  # 갱신 2026-12-15 → 1개월
        {"OCTR_MNFT_BSSH_CD": "C", "MARN_BGNG_DT": "20220201"},  # 정밀검사 2027-02-01 → 3개월 (갱신 2028-02-01 없음)
        {"OCTR_MNFT_BSSH_CD": "D", "MARN_BGNG_DT": "20241215", "DSCTN_YN": "Y"},  # 폐업 제외
        {"OCTR_MNFT_BSSH_CD": "E", "MARN_BGNG_DT": "20250601"},  # 해당 없음
    ]
    out = build_notices(items, [RENEWAL, INSPECTION], today)
    assert list(out) == [3, 1]
    assert [(n.code, n.schedule) for n in out[3]] == [("A", RENEWAL.label), ("C", INSPECTION.label)]
    assert [(n.code, n.schedule) for n in out[1]] == [("B", RENEWAL.label)]


def test_normalize_single_item_dict():
    assert normalize_items({"items": {"item": {"a": 1}}}) == [{"A": 1}]
    assert normalize_items({"items": ""}) == []
    assert normalize_items({"items": {"item": [{"a": 1}, {"a": 2}]}}) == [{"A": 1}, {"A": 2}]


def test_parse_response_error():
    with pytest.raises(ApiError):
        parse_response({"header": {"resultCode": "30", "resultMsg": "SERVICE KEY IS NOT REGISTERED"}})


def test_normalize_mfds_wrapped_list():
    body = {"items": [{"item": {"OCTR_MNFT_BSSH_CD": "A1"}}, {"item": {"octr_mnft_bssh_nm": "B"}}]}
    assert normalize_items(body) == [{"OCTR_MNFT_BSSH_CD": "A1"}, {"OCTR_MNFT_BSSH_NM": "B"}]
