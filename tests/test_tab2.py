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
    assert r["total"] == 2 and r["criteria"]["urgent"] == 10       # 목록에 든 건수 (원래 화면과 같음)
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


def test_upload_pdf_excel_return_virtual_candidates(client):
    for doc, name, codes in (("import_decl", "수입신고필증.pdf", ["CN00000007", "CN00000003"]),
                             ("import_decl", "수입신고서.xlsx", ["CN00000007", "CN00000003"]),
                             ("test_report", "성적서.pdf", ["CN00000006", "CN00000007"])):
        r = client.post("/registry/v2/uploads", json={"doc_kind": doc, "shipper_id": "A", "file_name": name, "size": 10}).json()
        assert [x["code"] for x in r["rows"]] == codes
    r = client.post("/registry/v2/uploads", json={"doc_kind": "import_decl", "shipper_id": "A", "file_name": "수입신고서.xlsx"}).json()
    assert [x["priority"] for x in r["rows"]] == ["caution", "valid"]
    r = client.post("/registry/v2/uploads", json={"doc_kind": "test_report", "shipper_id": "A", "file_name": "성적서.xlsx"})
    assert r.json()["error"]["code"] == "unsupported_file"       # 검사성적서는 PDF·JSON 만


def test_bad_json_rows(client):
    up = client.post("/registry/v2/uploads", json={"doc_kind": "test_report", "shipper_id": "A", "file_name": "t.json",
                                                   "content": '{"rows":[{"code":"CN00000006","no":""}]}'}).json()
    r = client.post(f"/registry/v2/uploads/{up['id']}/commit", json={"rows": up["rows"]}).json()
    assert r["error"]["code"] == "code_required"


def test_web_page_served():
    r = TestClient(api.app).get("/app/")
    assert r.status_code == 200 and "registry/v2" in r.text and "Backend." not in r.text


def test_demo_modes_and_reset(client):
    def due(kind):
        return client.get("/registry/v2/due", params={"kind": kind, "shipper_id": "A"})
    assert client.post("/registry/v2/demo/mode", json={"mode": "partial"}).json() == {"mode": "partial"}
    assert due("factory").status_code == 200
    r = due("record")
    assert r.status_code == 500 and r.json()["error"]["code"] == "server"
    client.post("/registry/v2/demo/mode", json={"mode": "backend_off"})
    r = due("factory")
    assert r.status_code == 503 and r.json()["error"]["message"].startswith("서버에 연결할 수 없습니다")
    assert client.get("/registry/v2/judge", params={"kind": "factory", "date": "2026-11-29"}).status_code == 200  # 원래도 미리보기는 막지 않음
    client.post("/registry/v2/updates", json={"kind": "factory", "id": "CN00000005", "date": "2026-11-29"})  # 꺼짐 → 저장 안 됨
    r = client.post("/registry/v2/demo/reset").json()
    assert r["mode"] == "normal" and due("factory").status_code == 200
    assert client.get("/registry/v2/config").json()["demo_mode"] == "normal"


def test_demo_off(client, monkeypatch):
    monkeypatch.setenv("REGISTRY_DEMO", "0")
    assert client.post("/registry/v2/demo/reset").json()["error"]["code"] == "demo_off"


def test_window_month_end_boundary():
    """'1개월 이하' = 만료일 ≤ 오늘 + 1개월(말일 보정). 오늘 2/28 이면 3/28 까지만 1개월 이하."""
    t = date(2027, 2, 28)
    assert tab2.window_of(date(2027, 3, 28), t, (3, 1)) == 1
    assert tab2.window_of(date(2027, 3, 29), t, (3, 1)) == 3
    assert tab2.window_of(date(2027, 5, 28), t, (3, 1)) == 3
    assert tab2.window_of(date(2027, 5, 29), t, (3, 1)) is None
    assert tab2.window_of(date(2027, 2, 27), t, (3, 1)) is None          # 만료
    assert tab2.window_of(date(2026, 12, 31), date(2026, 11, 30), (3, 1)) == 3   # 11/30 + 1개월 = 12/30


def test_judge_upload_dates_exact():
    """서류 날짜 → 마감일(+2년/+5년)·남은 날·남은 영업일이 정확한지 (빈 DB 에서 올리는 흐름)."""
    j = tab2.judge("factory", "2024-12-20", TODAY, CFG, set())
    assert (j["due_date"], j["days_left"], j["bd_left"], j["priority"], j["window"]) == ("2026-12-20", 21, 15, "caution", 1)
    j = tab2.judge("record", "2021-12-31", TODAY, CFG, set())
    assert (j["due_date"], j["days_left"], j["bd_left"], j["window"]) == ("2026-12-31", 32, 24, 3)
    j = tab2.judge("record", "2021-12-31", TODAY, CFG, {date(2026, 12, 25)})
    assert j["bd_left"] == 23                                             # 공휴일 하루 빠짐
    j = tab2.judge("factory", "2024-02-29", TODAY, CFG, set())
    assert j["due_date"] == "2026-02-28" and j["priority"] == "expired" and j["window"] is None
    j = tab2.judge("factory", "2024-11-29", TODAY, CFG, set())
    assert (j["due_date"], j["days_left"], j["bd_left"], j["priority"]) == ("2026-11-29", 0, 0, "urgent")


def test_real_use_never_returns_virtual_candidates(client, monkeypatch):
    """REGISTRY_DEMO=0(실제 사용)이면 PDF·엑셀에 가상 후보를 만들지 않는다. 판독 JSON 은 그대로 읽는다."""
    monkeypatch.setenv("REGISTRY_DEMO", "0")
    for doc, name in (("import_decl", "수입신고필증.pdf"), ("import_decl", "수입신고서.xlsx"), ("test_report", "성적서.pdf")):
        r = client.post("/registry/v2/uploads", json={"doc_kind": doc, "shipper_id": "A", "file_name": name})
        assert r.status_code == 422 and r.json()["error"]["code"] == "parse_not_supported"
    content = '{"rows":[{"code":"CN11110001","name":"T","date":"2024-12-20"}]}'
    r = client.post("/registry/v2/uploads", json={"doc_kind": "import_decl", "shipper_id": "A", "file_name": "수입신고서.json",
                                                  "content": content}).json()
    assert [(x["code"], x["due_date"], x["days_left"]) for x in r["rows"]] == [("CN11110001", "2026-12-20", 21)]
