from datetime import date

import pytest
from fastapi.testclient import TestClient

import api
import api_tab2
import db
import tab2
import tab2_demo
from config import Config

TODAY = date(2026, 11, 29)
CFG = Config(service_key="", api_url="", expiry_base_field="", renewal_years=2,
             inspection_base_field="", inspection_years=5, alert_months=(3, 1), num_of_rows=100)
HOLIDAYS = tab2.load_holidays("tests/holidays_demo.txt")


@pytest.fixture
def client(monkeypatch):
    conn = db.connect(":memory:")
    tab2_demo.seed(conn)
    o = api.app.dependency_overrides
    o[api_tab2.get_conn] = lambda: conn
    o[api_tab2.get_cfg] = lambda: CFG
    o[api_tab2.get_today] = lambda: TODAY
    o[api_tab2.get_holidays] = lambda: HOLIDAYS
    yield TestClient(api.app)
    o.clear()


def items(res, months):
    return [(i["code"], i["priority"], i["bd_left"]) for s in res["sections"] if s["months"] == months for i in s["items"]]


def test_business_days():
    h = {date(2026, 12, 25)}
    assert tab2.business_days_left(date(2026, 11, 29), TODAY, h) == 0          # 오늘 만료 = 0
    assert tab2.business_days_left(date(2026, 12, 5), TODAY, h) == 5           # 월~금
    assert tab2.business_days_left(date(2026, 12, 28), date(2026, 12, 24), h) == 1  # 25 공휴일·주말 제외
    assert tab2.business_days_left(date(2026, 11, 28), TODAY, h) == -1         # 지남 → 최소 −1


def test_due_sections_match_prototype(client):
    r = client.get("/registry/v2/due", params={"kind": "factory", "shipper_id": "A"}).json()
    assert [s["months"] for s in r["sections"]] == [3, 1]
    assert items(r, 3) == []
    assert items(r, 1) == [("CN00000005", "caution", 17), ("CN00000003", "need_check", None)]
    assert r["total"] == 4 and r["criteria"]["urgent"] == 10
    r = client.get("/registry/v2/due", params={"kind": "record", "shipper_id": "A"}).json()
    assert items(r, 3) == [("202100112233", "caution", 23)]
    assert items(r, 1) == [("202200118745", "urgent", 9), ("202300445566", "need_check", None)]


def test_home_within_1m_excludes_need_check(client):
    r = client.get("/registry/v2/due", params={"kind": "record", "shipper_id": "A", "within": "1m"}).json()
    assert [s["months"] for s in r["sections"]] == [1]
    assert [i["code"] for i in r["items"]] == ["202200118745"]


def test_shipper_required_and_search(client):
    r = client.get("/registry/v2/due", params={"kind": "factory"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "shipper_required"
    r = client.get("/registry/v2/due", params={"kind": "record", "shipper_id": "A", "q": "스테인리스"}).json()
    assert [i["code"] for i in r["items"]] == ["202300445566"]


def test_detail_record_chain_and_factory_changes(client):
    d = client.get("/registry/v2/detail/record/202200118745").json()
    assert [(i["no"], i["status"]) for i in d["inspections"]] == [
        ("202200118745", "현재 실적"), ("201600987654", "갱신됨 → 202200118745")]
    d = client.get("/registry/v2/detail/factory/CN00000005").json()
    assert d["changes"][0]["from"] == "CN00000095" and len(d["history"]) == 2
    assert client.get("/registry/v2/detail/factory/NOPE").json()["error"]["code"] == "not_found"


def test_judge_preview(client):
    j = client.get("/registry/v2/judge", params={"kind": "factory", "date": "2026-11-29"}).json()
    assert j["due_date"] == "2028-11-29" and j["priority"] == "valid"
    assert client.get("/registry/v2/judge", params={"kind": "factory", "date": "2026-12-01"}).json()["error"]["code"] == "invalid_date"


def test_factory_update_with_code_change(client):
    r = client.post("/registry/v2/updates", json={"kind": "factory", "id": "CN00000005", "date": "2026-11-29",
                                                 "new_code": "CN00000055", "note": "새 코드"}, headers={"X-User": "yhs"})
    assert r.status_code == 200 and r.json()["item"]["code"] == "CN00000055"
    d = client.get("/registry/v2/detail/factory/CN00000055").json()
    assert d["history"][0]["by"] == "yhs" and len(d["history"]) == 3
    assert d["changes"][0] == {"date": "2026-11-29", "from": "CN00000005", "to": "CN00000055", "note": "새 코드"}
    r = client.get("/registry/v2/due", params={"kind": "factory", "shipper_id": "A"}).json()
    assert "CN00000055" not in [i["code"] for i in r["items"]]       # 2년 연장 → 목록에서 빠짐
    err = client.post("/registry/v2/updates", json={"kind": "factory", "id": "CN00000001", "date": "2026-11-29",
                                                   "new_code": "CN00000002"}).json()["error"]["code"]
    assert err == "duplicate"


def test_record_reinspection_errors_and_success(client):
    def post(**kw):
        return client.post("/registry/v2/updates", json={"kind": "record", "id": "202200118745", "date": "2026-11-29", **kw})
    assert post().json()["error"]["code"] == "code_required"
    assert post(new_code="202100112233", icode="X").json()["error"]["code"] == "duplicate"
    assert post(new_code="202600999999").json()["error"]["code"] == "icode_required"
    r = post(new_code="202600999999", icode="INS-2026-1000")
    assert r.status_code == 200 and r.json()["item"]["priority"] == "valid"
    d = client.get("/registry/v2/detail/record/202600999999").json()
    assert [i["no"] for i in d["inspections"]] == ["202600999999", "202200118745", "201600987654"]


def test_upload_commit_flow(client):
    content = open("samples/test_report_A.json", encoding="utf-8").read()
    up = client.post("/registry/v2/uploads", json={"doc_kind": "test_report", "shipper_id": "A",
                                                   "file_name": "test_report_A.json", "size": len(content), "content": content}).json()
    assert [r["priority"] for r in up["rows"]] == ["valid", "need_check"]
    assert client.get("/registry/v2/uploads", params={"shipper_id": "A"}).json()[0]["status"] == "후보 확인 중"
    res = client.post(f"/registry/v2/uploads/{up['id']}/commit", json={"rows": up["rows"]}).json()
    assert [r["action"] for r in res["rows"]] == ["202200118745 갱신", "등록"]
    assert client.get("/registry/v2/uploads", params={"shipper_id": "A"}).json()[0]["status"] == "등록 완료 2건"
    again = client.post(f"/registry/v2/uploads/{up['id']}/commit", json={"rows": up["rows"]}).json()
    assert again["error"]["code"] == "already_done"


def test_upload_pdf_not_supported_and_bad_rows(client):
    r = client.post("/registry/v2/uploads", json={"doc_kind": "import_decl", "shipper_id": "A", "file_name": "수입신고필증.pdf"})
    assert r.json()["error"]["code"] == "unsupported_file"
    up = client.post("/registry/v2/uploads", json={"doc_kind": "test_report", "shipper_id": "A", "file_name": "t.json",
                                                   "content": '{"rows":[{"code":"CN00000006","no":""}]}'}).json()
    r = client.post(f"/registry/v2/uploads/{up['id']}/commit", json={"rows": up["rows"]}).json()
    assert r["error"]["code"] == "code_required"


def test_web_page_served():
    r = TestClient(api.app).get("/app/")
    assert r.status_code == 200 and "registry/v2" in r.text and "Backend." not in r.text
