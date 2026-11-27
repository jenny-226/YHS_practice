from datetime import date

from api_client import normalize_items, parse_response, ApiError
from expiry import add_years, alert_level, evaluate, parse_date

import pytest


def test_parse_date_formats():
    assert parse_date("20250101") == date(2025, 1, 1)
    assert parse_date("2025-01-01") == date(2025, 1, 1)
    assert parse_date("") is None
    assert parse_date(None) is None
    assert parse_date("abc") is None


def test_add_years_leap_day():
    assert add_years(date(2024, 2, 29), 2) == date(2026, 2, 28)
    assert add_years(date(2025, 3, 1), 2) == date(2027, 3, 1)


def test_alert_level():
    days = (90, 60, 30)
    assert alert_level(-1, days) == "만료됨"
    assert alert_level(0, days) == "30일 이내"
    assert alert_level(45, days) == "60일 이내"
    assert alert_level(90, days) == "90일 이내"
    assert alert_level(91, days) == "정상"


def test_evaluate():
    item = {"OCTR_MNFT_BSSH_CD": "X1", "MARN_BGNG_DT": "20250101", "DSCTN_YN": "N"}
    r = evaluate(item, "MARN_BGNG_DT", 2, (90, 60, 30), today=date(2026, 11, 27))
    assert r.expiry_date == date(2027, 1, 1)
    assert r.days_left == 35
    assert r.level == "60일 이내"
    assert not r.closed


def test_evaluate_without_base_field():
    r = evaluate({"OCTR_MNFT_BSSH_CD": "X1"}, "", 2, (30,))
    assert r.level == "기준일 없음" and r.expiry_date is None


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
