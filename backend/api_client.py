"""공공데이터포털 해외제조업소 API 호출."""
import json
from typing import Iterator

import requests

SUCCESS_CODES = {"00", "0", "INFO-000"}


class ApiError(RuntimeError):
    pass


def _unwrap(entry):
    """{"item": {...}} 처럼 한 겹 더 감싼 경우 벗기고, 필드명은 대문자로 통일."""
    if isinstance(entry, dict) and set(entry) == {"item"} and isinstance(entry["item"], dict):
        entry = entry["item"]
    if not isinstance(entry, dict):
        return None
    return {str(k).upper(): v for k, v in entry.items()}


def normalize_items(body: dict) -> list[dict]:
    """items 가 아래 어떤 모양이든 업소 dict 의 list 로 맞춘다.
    - {"item": {...}}            (1건)
    - {"item": [{...}, ...]}     (여러 건)
    - [{"item": {...}}, ...]     (식약처 API에서 흔한 모양)
    - [{...}, ...] / "" / None
    """
    items = body.get("items")
    if not items:
        return []
    if isinstance(items, dict):
        items = items.get("item", [])
        if isinstance(items, dict):
            items = [items]
    return [x for x in (_unwrap(e) for e in (items or [])) if x]


def parse_response(data: dict) -> tuple[list[dict], int]:
    """응답 JSON → (업소 목록, 전체 건수). 오류 응답이면 ApiError."""
    if "response" in data:  # 일부 API는 response 로 한 번 감싸서 줌
        data = data["response"]
    header = data.get("header", {})
    code = str(header.get("resultCode", "")).strip()
    if code not in SUCCESS_CODES:
        raise ApiError(f"API 오류 resultCode={code!r} resultMsg={header.get('resultMsg')!r}")
    body = data.get("body", {}) or {}
    return normalize_items(body), int(body.get("totalCount") or 0)


def fetch_page(api_url: str, service_key: str, page_no: int, num_of_rows: int,
               extra_params: dict | None = None, timeout: int = 20) -> tuple[list[dict], int]:
    params = {"serviceKey": service_key, "pageNo": page_no, "numOfRows": num_of_rows, "type": "json"}
    if extra_params:
        params.update(extra_params)
    resp = requests.get(api_url, params=params, timeout=timeout)
    resp.raise_for_status()
    try:
        data = resp.json()
    except json.JSONDecodeError as e:
        # 키 오류 등은 JSON 요청에도 XML로 오는 경우가 많음
        raise ApiError(f"JSON이 아닌 응답(키/주소 확인 필요): {resp.text[:300]}") from e
    return parse_response(data)


def fetch_all(api_url: str, service_key: str, num_of_rows: int = 100,
              extra_params: dict | None = None, max_pages: int | None = None) -> Iterator[dict]:
    page = 1
    while True:
        items, total = fetch_page(api_url, service_key, page, num_of_rows, extra_params)
        yield from items
        if not items or page * num_of_rows >= total or (max_pages and page >= max_pages):
            break
        page += 1


def load_from_file(path: str) -> list[dict]:
    """저장해 둔 응답 JSON 파일로 오프라인 테스트."""
    with open(path, encoding="utf-8") as f:
        items, _ = parse_response(json.load(f))
    return items
