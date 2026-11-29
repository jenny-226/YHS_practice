from datetime import date

import pytest
from fastapi.testclient import TestClient

import api
import db
from config import Config
from seed_demo import seed

TODAY = date(2026, 11, 29)
CFG = Config(service_key="", api_url="", expiry_base_field="", renewal_years=2,
             inspection_base_field="", inspection_years=5, alert_months=(3, 1), num_of_rows=100)


@pytest.fixture
def client(monkeypatch):
    conn = db.connect(":memory:")
    seed(conn, CFG)
    api.app.dependency_overrides[api.get_conn] = lambda: conn
    api.app.dependency_overrides[api.get_cfg] = lambda: CFG
    api.app.dependency_overrides[api.get_today] = lambda: TODAY
    monkeypatch.delenv("REGISTRY_SYNC_FILE", raising=False)
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def rows(res, months):
    return [(r["code"], r["days_left"]) for s in res["stages"] if s["months"] == months for r in s["rows"]]


def test_factory_notices_two_stages(client):
    res = client.get("/registry/notices", params={"kind": "factory"}).json()
    assert res["alert_months"] == [3, 1]
    assert [s["months"] for s in res["stages"]] == [3, 1]
    assert rows(res, 3) == [("TEST0001", 33)]
    assert rows(res, 1) == [("TEST0002", 16)]
    row = res["stages"][1]["rows"][0]
    assert row["base_source"] == "api" and row["base_field"] == "MARN_BGNG_DT"
    assert row["due_date"] == "2026-12-15"


def test_inspection_notices_use_latest_record_code(client):
    res = client.get("/registry/notices", params={"kind": "inspection"}).json()
    assert rows(res, 3) == [("TEST0004", 64)]
    assert rows(res, 1) == [("TEST0005", 21)]
    assert res["stages"][0]["rows"][0]["inspection_code"] == "INS-2022-014"
    assert res["stages"][1]["rows"][0]["base_source"] == "manual"


def test_closed_factory_excluded(client):
    for kind in ("factory", "inspection"):
        res = client.get("/registry/notices", params={"kind": kind}).json()
        assert all(r["code"] != "TEST0003" for s in res["stages"] for r in s["rows"])


def test_stage_filter_and_search(client):
    res = client.get("/registry/notices", params={"kind": "factory", "stage": 1}).json()
    assert [s["months"] for s in res["stages"]] == [1]
    res = client.get("/registry/notices", params={"kind": "factory", "q": "sample"}).json()
    assert rows(res, 3) == [("TEST0001", 33)] and rows(res, 1) == []
    assert res["total"] == 2


def test_counts(client):
    assert client.get("/registry/counts").json() == {
        "factory": {"3": 1, "1": 1}, "inspection": {"3": 1, "1": 1}}


def test_save_update_moves_out_and_keeps_history(client):
    p = client.get("/registry/preview", params={"kind": "factory", "date": "2026-11-29"}).json()
    assert p["due_date"] == "2028-11-29"
    r = client.post("/registry/updates", json={"kind": "factory", "factory_code": "TEST0002",
                                                "date": "2026-11-29", "note": "갱신 완료"},
                    headers={"X-User": "yhs"})
    assert r.status_code == 200
    body = r.json()
    assert body["due_date"] == "2028-11-29" and body["stage"] is None
    assert body["record"]["created_by"] == "yhs"
    res = client.get("/registry/notices", params={"kind": "factory"}).json()
    assert rows(res, 1) == []
    hist = client.get("/registry/history/TEST0002").json()
    assert [(x["date"], x["source"]) for x in hist["renewal"]["records"]] == [
        ("2026-11-29", "manual"), ("2024-12-15", "api")]
    assert hist["renewal"]["due_date"] == "2028-11-29"


def test_update_errors(client):
    def err(**kw):
        body = {"kind": "inspection", "factory_code": "TEST0005", "date": "2026-11-29", **kw}
        return client.post("/registry/updates", json=body).json()["error"]["code"]
    assert err() == "code_required"
    assert err(code="X", date="2026-12-01") == "invalid_date"
    assert err(code="X", date="2026/11/01") == "invalid_date"
    assert err(code="X", factory_code="NOPE") == "not_found"
    assert client.get("/registry/history/NOPE").json()["error"]["code"] == "not_found"


def test_sync_without_key_is_not_configured(client):
    r = client.post("/registry/sync")
    assert r.status_code == 400 and r.json()["error"]["code"] == "not_configured"


def test_sync_from_file_keeps_manual_records(client, monkeypatch):
    monkeypatch.setenv("REGISTRY_SYNC_FILE", "tests/sample_registry.json")
    r = client.post("/registry/sync").json()
    assert r["total"] == 5 and r["closed"] == 1
    hist = client.get("/registry/history/TEST0004").json()
    assert [x["source"] for x in hist["inspection"]["records"]] == ["manual", "api"]


def test_parallel_requests_use_separate_connections(tmp_path, monkeypatch):
    """홈 띠처럼 두 목록을 동시에 불러도 오류가 없어야 한다 (요청마다 DB 연결)."""
    from concurrent.futures import ThreadPoolExecutor
    path = str(tmp_path / "reg.db")
    seed(db.connect(path), CFG)
    monkeypatch.setenv("REGISTRY_DB", path)
    api.app.dependency_overrides[api.get_cfg] = lambda: CFG
    api.app.dependency_overrides[api.get_today] = lambda: TODAY
    try:
        c = TestClient(api.app)
        kinds = ["factory", "inspection"] * 10
        with ThreadPoolExecutor(max_workers=8) as ex:
            codes = list(ex.map(lambda k: c.get("/registry/notices", params={"kind": k, "stage": 1}).status_code, kinds))
        assert codes == [200] * len(kinds)
    finally:
        api.app.dependency_overrides.clear()
