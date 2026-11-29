"""탭 2 화면(web/registry_home.html)용 API — /registry/v2/..."""
import os
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel

import db
import tab2
import tab2_demo
from config import load_config

Kind = Literal["factory", "record"]
router = APIRouter(prefix="/registry/v2", tags=["탭 2"])


def get_today() -> date:
    v = os.getenv("REGISTRY_TODAY", "").strip()
    return date.fromisoformat(v) if v else date.today()


def get_conn():
    conn = db.connect()
    tab2.init(conn)
    try:
        yield conn
    finally:
        conn.close()


def get_cfg():
    return load_config()


def get_holidays():
    return tab2.load_holidays()


def get_user(x_user: str | None = Header(default=None)) -> str:
    return (x_user or os.getenv("REGISTRY_USER", "admin")).strip() or "admin"


def error_response(e: tab2.Tab2Error) -> JSONResponse:
    return JSONResponse(status_code=e.status, content={"error": {"code": e.code, "message": e.message}})


def _need_shipper(shipper_id: str) -> str:
    s = (shipper_id or "").strip()
    if not s:
        raise tab2.Tab2Error(400, "shipper_required", "작업 화주(shipper_id)를 고르세요")
    return s


@router.get("/config")
def get_config(cfg=Depends(get_cfg), today: date = Depends(get_today), holidays=Depends(get_holidays)):
    return {"today": today.isoformat(), "criteria": tab2.criteria(cfg), "alert_months": list(cfg.alert_months),
            "holidays_applied": bool(holidays), "demo": os.getenv("REGISTRY_DEMO") == "1"}


@router.get("/due")
def get_due(kind: Kind, shipper_id: str = "", q: str = "", within: str | None = None,
            conn=Depends(get_conn), cfg=Depends(get_cfg), today: date = Depends(get_today),
            holidays=Depends(get_holidays)):
    return tab2.due(conn, kind, _need_shipper(shipper_id), today, cfg, holidays, q=q, within=within)


@router.get("/detail/{kind}/{id_}")
def get_detail(kind: Kind, id_: str, conn=Depends(get_conn), cfg=Depends(get_cfg),
               today: date = Depends(get_today), holidays=Depends(get_holidays)):
    return tab2.detail(conn, kind, id_, today, cfg, holidays)


@router.get("/judge")
def get_judge(kind: Kind, date: str = "", cfg=Depends(get_cfg), today=Depends(get_today),  # noqa: A002
              holidays=Depends(get_holidays)):
    d = tab2._check_date(date or None, today)
    return tab2.judge(kind, d, today, cfg, holidays)


class UpdateIn(BaseModel):
    kind: Kind
    id: str
    date: str = ""
    new_code: str | None = ""
    icode: str | None = ""
    note: str | None = ""


@router.post("/updates")
def post_update(body: UpdateIn, conn=Depends(get_conn), cfg=Depends(get_cfg), today: date = Depends(get_today),
                holidays=Depends(get_holidays), user: str = Depends(get_user)):
    return tab2.update(conn, body.model_dump(), today, cfg, holidays, user)


class UploadIn(BaseModel):
    doc_kind: Literal["import_decl", "test_report"]
    shipper_id: str
    file_name: str
    size: int = 0
    content: str | None = None      # 판독 JSON 파일 내용(텍스트). PDF·엑셀은 비움


@router.post("/uploads")
def post_upload(body: UploadIn, conn=Depends(get_conn), cfg=Depends(get_cfg), today: date = Depends(get_today),
                holidays=Depends(get_holidays)):
    return tab2.upload(conn, body.doc_kind, _need_shipper(body.shipper_id), body.file_name, body.size,
                       body.content, today, cfg, holidays)


class CommitIn(BaseModel):
    rows: list[dict]


@router.post("/uploads/{upload_id}/commit")
def post_commit(upload_id: int, body: CommitIn, conn=Depends(get_conn), cfg=Depends(get_cfg),
                today: date = Depends(get_today), holidays=Depends(get_holidays), user: str = Depends(get_user)):
    return tab2.commit(conn, upload_id, body.rows, today, cfg, holidays, user)


@router.post("/uploads/{upload_id}/cancel")
def post_cancel(upload_id: int, conn=Depends(get_conn)):
    return tab2.cancel(conn, upload_id)


@router.get("/uploads")
def get_uploads(shipper_id: str = "", limit: int = 5, conn=Depends(get_conn)):
    return tab2.recent_uploads(conn, _need_shipper(shipper_id), max(1, min(limit, 50)))


@router.post("/demo/reset")
def post_demo_reset(conn=Depends(get_conn)):
    if os.getenv("REGISTRY_DEMO") != "1":
        raise tab2.Tab2Error(403, "demo_off", "시연 모드(REGISTRY_DEMO=1)에서만 되돌릴 수 있습니다")
    tab2_demo.seed(conn)
    return {"ok": True}
