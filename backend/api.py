"""탭 2 화면용 HTTP API (FastAPI).

실행:  uvicorn api:app --reload --port 8000
- 오늘 날짜를 고정하려면 REGISTRY_TODAY=2026-11-29
- 공공 API 대신 저장된 응답 파일로 동기화하려면 REGISTRY_SYNC_FILE=tests/sample_registry.json
"""
import os
from datetime import date
from typing import Literal

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

import api_tab2
import db
import registry
import tab2
from api_client import ApiError, fetch_all, load_from_file
from config import load_config

Kind = Literal["factory", "inspection"]


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def get_today() -> date:
    v = os.getenv("REGISTRY_TODAY", "").strip()
    return date.fromisoformat(v) if v else date.today()


def get_conn():
    """요청마다 연결을 새로 연다 (SQLite 연결은 여러 스레드가 함께 쓰면 안 됨)."""
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


def get_cfg():
    return load_config()


app = FastAPI(title="YHS 해외제조업소·정밀검사 업데이트 알림 API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("FRONTEND_ORIGIN", "http://localhost:3000").split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def _app_error(_: Request, e: AppError):
    return JSONResponse(status_code=e.status, content={"error": {"code": e.code, "message": e.message}})


@app.exception_handler(tab2.Tab2Error)
async def _tab2_error(_: Request, e: tab2.Tab2Error):
    return api_tab2.error_response(e)


app.include_router(api_tab2.router)

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


@app.get("/", include_in_schema=False)
def _root():
    return RedirectResponse("/app/")


@app.get("/app/", include_in_schema=False)
def _web_app():
    """홈·탭 2 화면 (web/registry_home.html). 같은 주소에서 API 를 부르므로 CORS 설정이 필요 없다."""
    return FileResponse(os.path.join(WEB_DIR, "registry_home.html"), media_type="text/html; charset=utf-8")


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, e: RequestValidationError):
    msg = "; ".join(f"{'.'.join(str(p) for p in err['loc'][1:])}: {err['msg']}" for err in e.errors())
    return JSONResponse(status_code=422, content={"error": {"code": "invalid_request", "message": msg}})


def _parse_date(v: str) -> date:
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise AppError(422, "invalid_date", "날짜 형식이 올바르지 않습니다 (YYYY-MM-DD)")


@app.get("/registry/notices")
def get_notices(kind: Kind, q: str = "", stage: int | None = None,
                conn=Depends(get_conn), cfg=Depends(get_cfg), today: date = Depends(get_today)):
    return registry.notices(conn, cfg, kind, today, q=q, stage=stage)


@app.get("/registry/counts")
def get_counts(conn=Depends(get_conn), cfg=Depends(get_cfg), today: date = Depends(get_today)):
    return registry.counts(conn, cfg, today)


@app.get("/registry/history/{code}")
def get_history(code: str, conn=Depends(get_conn), cfg=Depends(get_cfg), today: date = Depends(get_today)):
    res = registry.factory_history(conn, cfg, code, today)
    if res is None:
        raise AppError(404, "not_found", f"업소를 찾을 수 없습니다: {code}")
    return res


@app.get("/registry/preview")
def get_preview(kind: Kind, date: str, cfg=Depends(get_cfg), today=Depends(get_today)):  # noqa: A002
    on = _parse_date(date)
    if on > today:
        raise AppError(422, "invalid_date", "오늘 이후 날짜는 넣을 수 없습니다")
    return registry.preview(cfg, kind, on, today)


class UpdateInput(BaseModel):
    kind: Kind
    factory_code: str
    date: str
    code: str | None = None
    note: str | None = ""


@app.post("/registry/updates")
def post_update(body: UpdateInput, conn=Depends(get_conn), cfg=Depends(get_cfg),
                today: date = Depends(get_today), x_user: str | None = Header(default=None)):
    if not db.get_factory(conn, body.factory_code):
        raise AppError(404, "not_found", f"업소를 찾을 수 없습니다: {body.factory_code}")
    on = _parse_date(body.date)
    if on > today:
        raise AppError(422, "invalid_date", "오늘 이후 날짜는 넣을 수 없습니다")
    code = (body.code or "").strip() or None
    if body.kind == "inspection" and not code:
        raise AppError(422, "code_required", "정밀검사 코드를 넣으세요")
    record = db.add_update(conn, body.kind, body.factory_code, on, code, (body.note or "").strip(), x_user)
    p = registry.preview(cfg, body.kind, on, today)
    return {"record": record, "due_date": p["due_date"], "stage": p["stage"]}


@app.post("/registry/sync")
def post_sync(conn=Depends(get_conn), cfg=Depends(get_cfg)):
    path = os.getenv("REGISTRY_SYNC_FILE", "").strip()
    try:
        if path:
            items = load_from_file(path)
        else:
            if not cfg.service_key:
                raise AppError(400, "not_configured", "공공데이터포털 인증키(DATA_GO_KR_SERVICE_KEY)가 설정되지 않았습니다")
            items = list(fetch_all(cfg.api_url, cfg.service_key, cfg.num_of_rows))
    except ApiError as e:
        raise AppError(502, "mfds_api_error", str(e))
    except OSError as e:
        raise AppError(502, "mfds_api_error", f"업소 정보를 받지 못했습니다: {e}")
    return db.sync_factories(conn, items, cfg.schedules())
