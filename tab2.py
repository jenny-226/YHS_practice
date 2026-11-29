"""탭 2(서류 등록·만료 알림) 저장소와 판정.

- 해외제조업소(등록(갱신)일 + 2년)와 정밀검사 실적(승인일 + 5년)을 화주별로 저장한다.
- 갱신·검사 기록, 코드 변경, 올린 서류는 모두 추가로 쌓는다(지우지 않음).
- 마감일은 expiry.add_years, 구간(1개월 이하 / 3개월 전)은 expiry.notice_stage 를 그대로 쓴다.
- 라벨(긴급·주의·유효·만료·확인 필요)은 남은 영업일(주말·공휴일 제외)로 정한다.
"""
import json
import os
from datetime import date, datetime, timedelta

from expiry import add_months, add_years

KINDS = ("factory", "record")

SCHEMA = """
CREATE TABLE IF NOT EXISTS t2_factories (
    code    TEXT PRIMARY KEY,
    shipper TEXT NOT NULL,
    name    TEXT NOT NULL DEFAULT '',
    country TEXT NOT NULL DEFAULT '-'
);
CREATE TABLE IF NOT EXISTS t2_factory_changes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    code      TEXT NOT NULL,          -- 지금 코드 (코드가 또 바뀌면 함께 바뀜)
    date      TEXT NOT NULL,
    from_code TEXT NOT NULL,
    to_code   TEXT NOT NULL,
    note      TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS t2_factory_history (     -- 해외제조업소 등록(갱신)일 기록
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    code   TEXT NOT NULL,
    date   TEXT NOT NULL,
    source TEXT NOT NULL,             -- 수입신고서 | 직접 입력
    file   TEXT,
    note   TEXT NOT NULL DEFAULT '',
    by     TEXT,
    at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS t2_records (            -- 정밀검사 실적
    no            TEXT PRIMARY KEY,
    shipper       TEXT NOT NULL,
    factory       TEXT NOT NULL,
    product       TEXT NOT NULL DEFAULT '',
    samples       TEXT NOT NULL DEFAULT '[]',   -- [{material, part, color}]
    applied       TEXT,
    superseded_by TEXT
);
CREATE TABLE IF NOT EXISTS t2_record_history (     -- 정밀검사(승인일) 기록
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    no     TEXT NOT NULL,
    date   TEXT NOT NULL,
    icode  TEXT,
    source TEXT NOT NULL,             -- 검사성적서 | 직접 입력
    file   TEXT,
    note   TEXT NOT NULL DEFAULT '',
    by     TEXT,
    at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS t2_uploads (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_kind  TEXT NOT NULL,          -- import_decl | test_report
    shipper   TEXT NOT NULL,
    file_name TEXT NOT NULL,
    size      INTEGER NOT NULL DEFAULT 0,
    status    TEXT NOT NULL,
    rows      TEXT NOT NULL DEFAULT '[]',
    at        TEXT NOT NULL
);
"""


class Tab2Error(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def init(conn) -> None:
    conn.executescript(SCHEMA)


def now_iso(today: date) -> str:
    return f"{today.isoformat()}T{datetime.now().strftime('%H:%M:%S')}"


# ---------------------------------------------------------------- 설정 ----

def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def criteria(cfg) -> dict:
    """라벨 기준 (설정값). 영업일 숫자는 실무 추정 — 최신본 확인 필요."""
    fp, rp = _int_env("FACTORY_PROCESS_BD", 3), _int_env("RECORD_INSPECTION_BD", 10)
    return {
        "factory": {"years": cfg.renewal_years, "urgent": _int_env("FACTORY_URGENT_BD", 10),
                    "caution": _int_env("FACTORY_CAUTION_BD", 20), "process": f"갱신 처리 {fp}영업일"},
        "record": {"years": cfg.inspection_years, "urgent": _int_env("RECORD_URGENT_BD", 15),
                   "caution": _int_env("RECORD_CAUTION_BD", 30), "process": f"정밀검사 {rp}영업일"},
    }


def load_holidays(path: str | None = None) -> set[date]:
    """공휴일 목록 파일(한 줄에 YYYY-MM-DD, # 주석). 없으면 빈 목록 = 주말만 뺌."""
    path = path if path is not None else os.getenv("REGISTRY_HOLIDAYS_FILE", "")
    out: set[date] = set()
    if not path or not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.split("#", 1)[0].strip()
            if s:
                out.add(date.fromisoformat(s))
    return out


# ---------------------------------------------------------------- 판정 ----

def business_days_left(due: date, today: date, holidays: set[date]) -> int:
    """(오늘, 만료일] 영업일 수. 만료일이 지났으면 −(만료일, 오늘] 영업일 수(최소 −1)."""
    def is_biz(d: date) -> bool:
        return d.weekday() < 5 and d not in holidays

    if due >= today:
        return sum(1 for i in range(1, (due - today).days + 1) if is_biz(today + timedelta(days=i)))
    n = sum(1 for i in range(1, (today - due).days + 1) if is_biz(due + timedelta(days=i)))
    return -max(n, 1)


def window_of(due: date, today: date, alert_months) -> int | None:
    """구간(달력 기준, 원래 화면과 같은 정의): 만료일 ≤ 오늘 + 1개월 → 1, ≤ 오늘 + 3개월 → 3.
    만료(만료일 < 오늘)·3개월 밖은 None. 월 더하기는 말일 보정(expiry.add_months)."""
    if due < today:
        return None
    for m in sorted(alert_months):
        if due <= add_months(today, m):
            return m
    return None


def judge(kind: str, base: str | None, today: date, cfg, holidays: set[date]) -> dict:
    """기준일 → 마감일·남은 영업일·남은 날·라벨·구간."""
    if not base:
        return {"base_date": None, "due_date": None, "bd_left": None, "days_left": None,
                "priority": "need_check", "window": 1}
    c = criteria(cfg)[kind]
    b = date.fromisoformat(base)
    due = add_years(b, c["years"])          # 당일까지 사용, 다음 날부터 만료
    bd = business_days_left(due, today, holidays)
    priority = ("expired" if bd < 0 else "urgent" if bd <= c["urgent"]
                else "caution" if bd <= c["caution"] else "valid")
    return {"base_date": base, "due_date": due.isoformat(), "bd_left": bd, "days_left": (due - today).days,
            "priority": priority, "window": window_of(due, today, cfg.alert_months)}


def mat_text(samples: list[dict]) -> str:
    seen: list[str] = []
    for s in samples:
        for v in (s.get("material"), s.get("color")):
            if v and v not in seen:
                seen.append(v)
    return " · ".join(seen)


def _history_row(r) -> dict:
    return dict(r)


def _latest(conn, table: str, key: str, value: str):
    return conn.execute(f"SELECT * FROM {table} WHERE {key} = ? ORDER BY date DESC, at DESC, id DESC LIMIT 1",
                        (value,)).fetchone()


def factory_item(conn, f, today, cfg, holidays) -> dict:
    h = _latest(conn, "t2_factory_history", "code", f["code"])
    return {"kind": "factory", "id": f["code"], "shipper": f["shipper"], "code": f["code"], "name": f["name"],
            "country": f["country"] or "-", "base_source": h["source"] if h else None,
            "base_file": h["file"] if h else None, "base_at": h["at"] if h else None,
            "process": criteria(cfg)["factory"]["process"],
            **judge("factory", h["date"] if h else None, today, cfg, holidays)}


def _factory_name(conn, code: str) -> str:
    row = conn.execute("SELECT name FROM t2_factories WHERE code = ?", (code,)).fetchone()
    return row["name"] if row else "-"


def record_item(conn, r, today, cfg, holidays) -> dict:
    h = _latest(conn, "t2_record_history", "no", r["no"])
    samples = json.loads(r["samples"] or "[]")
    return {"kind": "record", "id": r["no"], "shipper": r["shipper"], "code": r["no"], "factory_code": r["factory"],
            "name": _factory_name(conn, r["factory"]), "materials": mat_text(samples), "product": r["product"],
            "samples": samples, "applied": r["applied"], "icode": h["icode"] if h else None,
            "base_source": h["source"] if h else None, "base_file": h["file"] if h else None,
            "base_at": h["at"] if h else None, "process": criteria(cfg)["record"]["process"],
            **judge("record", h["date"] if h else None, today, cfg, holidays)}


def _counts(items: list[dict]) -> dict:
    c = {"urgent": 0, "caution": 0, "need_check": 0, "valid": 0}
    for it in items:
        c[it["priority"]] = c.get(it["priority"], 0) + 1
    return c


def _match(it: dict, q: str) -> bool:
    return not q or any(v and q in str(v).lower() for v in (it["code"], it["name"], it.get("factory_code"),
                                                            it.get("materials")))


# ---------------------------------------------------------------- 조회 ----

def due(conn, kind: str, shipper: str, today: date, cfg, holidays, q: str = "", within: str | None = None) -> dict:
    """하위 탭 목록. 구간: 1개월 이하 / 3개월 전(겹치지 않음). 만료·3개월 밖은 빠짐.
    날짜 없는 확인 필요는 1개월 이하 맨 아래. within=1m(홈)이면 1개월 이하 중 날짜 있는 것만."""
    if kind == "factory":
        rows = conn.execute("SELECT * FROM t2_factories WHERE shipper = ? ORDER BY code", (shipper,)).fetchall()
        mine = [factory_item(conn, r, today, cfg, holidays) for r in rows]
    else:
        rows = conn.execute("SELECT * FROM t2_records WHERE shipper = ? AND superseded_by IS NULL ORDER BY no",
                            (shipper,)).fetchall()
        mine = [record_item(conn, r, today, cfg, holidays) for r in rows]
    months = list(cfg.alert_months)            # 큰 값부터 [3, 1]
    nearest = min(months)
    key = q.strip().lower()
    mine = [it for it in mine if it["window"]]  # 만료·3개월 밖은 빠짐 (total 도 이 건수)
    items = [it for it in mine if _match(it, key)
             and (within != "1m" or (it["window"] == nearest and it["due_date"]))]
    items.sort(key=lambda it: (0 if it["due_date"] else 1,
                               it["bd_left"] if it["bd_left"] is not None else 10**9, it["code"]))
    show = [nearest] if within == "1m" else months
    sections = []
    for m in show:
        lst = [it for it in items if it["window"] == m]
        sections.append({"months": m, "count": len(lst), "counts": _counts(lst), "items": lst})
    return {"kind": kind, "today": today.isoformat(), "criteria": criteria(cfg)[kind],
            "holidays_applied": bool(holidays), "total": len(mine), "counts": _counts(items),
            "sections": sections, "items": items}


def detail(conn, kind: str, id_: str, today: date, cfg, holidays) -> dict:
    if kind == "factory":
        f = conn.execute("SELECT * FROM t2_factories WHERE code = ?", (id_,)).fetchone()
        if not f:
            raise Tab2Error(404, "not_found", "업소를 찾을 수 없습니다")
        hist = conn.execute("SELECT * FROM t2_factory_history WHERE code = ? ORDER BY date DESC, at DESC, id DESC",
                            (id_,)).fetchall()
        changes = conn.execute("SELECT date, from_code AS 'from', to_code AS 'to', note FROM t2_factory_changes"
                               " WHERE code = ? ORDER BY date DESC, id DESC", (id_,)).fetchall()
        return {"item": factory_item(conn, f, today, cfg, holidays), "history": [_history_row(h) for h in hist],
                "changes": [dict(c) for c in changes]}
    r = conn.execute("SELECT * FROM t2_records WHERE no = ?", (id_,)).fetchone()
    if not r:
        raise Tab2Error(404, "not_found", "실적을 찾을 수 없습니다")
    chain, seen, cur = [r], {r["no"]}, r      # 이 실적 + 이 실적으로 갱신된 예전 실적들
    while True:
        prev = conn.execute("SELECT * FROM t2_records WHERE superseded_by = ?", (cur["no"],)).fetchone()
        if not prev or prev["no"] in seen:
            break
        chain.append(prev)
        seen.add(prev["no"])
        cur = prev
    inspections = []
    for c in chain:
        status = (f"갱신됨 → {r['superseded_by']}" if r["superseded_by"] else "현재 실적") if c["no"] == r["no"] \
            else f"갱신됨 → {c['superseded_by']}"
        for h in conn.execute("SELECT * FROM t2_record_history WHERE no = ?", (c["no"],)).fetchall():
            inspections.append({**dict(h), "status": status,
                                "due_date": judge("record", h["date"], today, cfg, holidays)["due_date"]})
    inspections.sort(key=lambda x: (x["date"], x["at"], x["id"]), reverse=True)
    return {"item": record_item(conn, r, today, cfg, holidays), "superseded_by": r["superseded_by"],
            "inspections": inspections}


# ---------------------------------------------------------------- 쓰기 ----

def _check_date(d: str | None, today: date, who: str = "") -> str | None:
    if not d:
        return None
    try:
        v = date.fromisoformat(d)
    except ValueError:
        raise Tab2Error(422, "invalid_date", f"{who}날짜 형식이 올바르지 않습니다 (YYYY-MM-DD)")
    if v > today:
        raise Tab2Error(422, "invalid_date", f"{who}오늘 이후 날짜는 넣을 수 없습니다")
    return v.isoformat()


def update(conn, inp: dict, today: date, cfg, holidays, user: str | None) -> dict:
    """해외제조업소 갱신 기록 / 재검사(새 실적) 기록."""
    kind, id_ = inp.get("kind"), (inp.get("id") or "").strip()
    note, new_code = (inp.get("note") or "").strip(), (inp.get("new_code") or "").strip()
    d = _check_date(inp.get("date"), today)
    if not d:
        raise Tab2Error(422, "invalid_date", "날짜를 넣으세요")
    at = now_iso(today)
    with conn:
        if kind == "factory":
            f = conn.execute("SELECT * FROM t2_factories WHERE code = ?", (id_,)).fetchone()
            if not f:
                raise Tab2Error(404, "not_found", "업소를 찾을 수 없습니다")
            code = id_
            if new_code and new_code != id_:
                if conn.execute("SELECT 1 FROM t2_factories WHERE code = ?", (new_code,)).fetchone():
                    raise Tab2Error(409, "duplicate", "이미 있는 해외제조업소 코드입니다")
                conn.execute("UPDATE t2_factory_history SET note = ? WHERE code = ? AND note = ''", (f"당시 코드 {id_}", id_))
                conn.execute("UPDATE t2_factory_history SET code = ? WHERE code = ?", (new_code, id_))
                conn.execute("UPDATE t2_records SET factory = ? WHERE factory = ?", (new_code, id_))
                conn.execute("UPDATE t2_factory_changes SET code = ? WHERE code = ?", (new_code, id_))
                conn.execute("UPDATE t2_factories SET code = ? WHERE code = ?", (new_code, id_))
                conn.execute("INSERT INTO t2_factory_changes (code, date, from_code, to_code, note) VALUES (?,?,?,?,?)",
                             (new_code, d, id_, new_code, note or "직접 입력"))
                code = new_code
            conn.execute("INSERT INTO t2_factory_history (code, date, source, file, note, by, at)"
                         " VALUES (?, ?, '직접 입력', NULL, ?, ?, ?)",
                         (code, d, note or (f"코드 변경 {id_} → {code}" if code != id_ else ""), user, at))
            f = conn.execute("SELECT * FROM t2_factories WHERE code = ?", (code,)).fetchone()
            return {"item": factory_item(conn, f, today, cfg, holidays)}
        if kind != "record":
            raise Tab2Error(422, "invalid_request", "kind 는 factory 또는 record 입니다")
        r = conn.execute("SELECT * FROM t2_records WHERE no = ?", (id_,)).fetchone()
        if not r:
            raise Tab2Error(404, "not_found", "실적을 찾을 수 없습니다")
        if not new_code:
            raise Tab2Error(422, "code_required", "새 실적접수번호를 넣으세요")
        if conn.execute("SELECT 1 FROM t2_records WHERE no = ?", (new_code,)).fetchone():
            raise Tab2Error(409, "duplicate", "이미 있는 실적접수번호입니다")
        icode = (inp.get("icode") or "").strip()
        if not icode:
            raise Tab2Error(422, "icode_required", "정밀검사 코드를 넣으세요")
        conn.execute("INSERT INTO t2_records (no, shipper, factory, product, samples, applied, superseded_by)"
                     " VALUES (?, ?, ?, ?, ?, NULL, NULL)", (new_code, r["shipper"], r["factory"], r["product"], r["samples"]))
        conn.execute("UPDATE t2_records SET superseded_by = ? WHERE no = ?", (new_code, id_))
        conn.execute("INSERT INTO t2_record_history (no, date, icode, source, file, note, by, at)"
                     " VALUES (?, ?, ?, '직접 입력', NULL, ?, ?, ?)", (new_code, d, icode, note or f"{id_} 갱신", user, at))
        nr = conn.execute("SELECT * FROM t2_records WHERE no = ?", (new_code,)).fetchone()
        return {"item": record_item(conn, nr, today, cfg, holidays)}


DOC_KIND = {"import_decl": "factory", "test_report": "record"}
ACCEPT = {"import_decl": (".pdf", ".xlsx", ".xls", ".json"), "test_report": (".pdf", ".json")}

# PDF·엑셀 판독은 아직 없으므로, 원래 화면(프로토타입)과 같은 가상 판독 결과를 등록 후보로 돌려준다.
VIRTUAL_ROWS = {
    "import_decl": [
        {"code": "CN00000007", "name": "VIRTUAL STEEL WORKS", "country": "중국", "product": "전기밥솥(M7)",
         "material": "금속제(불소수지도장)", "check": "정밀", "date": "2024-12-15"},
        {"code": "CN00000003", "name": "VIRTUAL PARTS CO.", "product": "내솥(M3)", "material": "스테인리스",
         "check": "서류", "date": "2025-02-10"},
    ],
    "test_report": [
        {"no": "202600123456", "icode": "INS-2026-0931", "code": "CN00000006", "name": "VIRTUAL SILICONE WORKS",
         "product": "밥솥 뚜껑(M3)", "samples": [{"material": "폴리프로필렌", "part": "뚜껑", "color": "백색"}],
         "applied": "2026-10-02", "date": "2026-11-20"},
        {"no": "202600133377", "icode": "INS-2026-0977", "code": "CN00000007", "name": "VIRTUAL STEEL WORKS",
         "product": "전기밥솥(M7)", "samples": [{"material": "스테인리스", "part": "내솥", "color": "은색"}],
         "applied": "2026-11-03", "date": ""},
    ],
}


def parse_upload(doc_kind: str, file_name: str, content: str | None, allow_virtual: bool = True) -> list[dict]:
    """판독 결과 = 등록 후보.
    - 판독 JSON({"rows": [...]} 또는 [...]) 은 그 내용을 읽는다.
    - PDF·엑셀은 실제 판독이 아직 없다. 시연(allow_virtual)일 때만 원래 화면과 같은 가상 판독 결과를 돌려주고,
      실제 사용에서는 지어낸 값을 보이지 않도록 오류를 낸다."""
    ext = os.path.splitext(file_name)[1].lower()
    if ext not in ACCEPT[doc_kind]:
        raise Tab2Error(422, "unsupported_file", f"받을 수 없는 파일 형식입니다 ({file_name})")
    if ext != ".json" or content is None:
        if not allow_virtual:
            raise Tab2Error(422, "parse_not_supported",
                            "PDF·엑셀 판독은 아직 없습니다 — 판독 JSON(.json)을 올리세요 (가상 결과를 보이지 않음)")
        return json.loads(json.dumps(VIRTUAL_ROWS[doc_kind]))     # 깊은 복사
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        raise Tab2Error(422, "invalid_file", f"JSON 을 읽지 못했습니다: {e.msg}")
    rows = data.get("rows") if isinstance(data, dict) else data
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise Tab2Error(422, "invalid_file", "판독 JSON 에 rows 목록이 없습니다")
    need = ("code",) if doc_kind == "import_decl" else ("code", "no")
    out = []
    for i, r in enumerate(rows, 1):
        if not str(r.get("code", "")).strip():
            raise Tab2Error(422, "invalid_file", f"{i}번째 줄에 업소코드(code)가 없습니다")
        row = {k: r.get(k) for k in r}
        for k in need:
            row[k] = str(row.get(k) or "").strip()
        row["date"] = str(row.get("date") or "")
        if doc_kind == "test_report":
            row["samples"] = row.get("samples") or []
        out.append(row)
    return out


def upload(conn, doc_kind: str, shipper: str, file_name: str, size: int, content: str | None,
           today: date, cfg, holidays, allow_virtual: bool = True) -> dict:
    if doc_kind not in DOC_KIND:
        raise Tab2Error(422, "invalid_request", "doc_kind 는 import_decl 또는 test_report 입니다")
    rows = parse_upload(doc_kind, file_name, content, allow_virtual)
    k = DOC_KIND[doc_kind]
    for r in rows:
        if r.get("samples") is not None and k == "record":
            r["materials"] = mat_text(r["samples"])
        r.update(judge(k, r["date"] or None, today, cfg, holidays))
    with conn:
        cur = conn.execute("INSERT INTO t2_uploads (doc_kind, shipper, file_name, size, status, rows, at)"
                           " VALUES (?, ?, ?, ?, '후보 확인 중', ?, ?)",
                           (doc_kind, shipper, file_name, size, json.dumps(rows, ensure_ascii=False), now_iso(today)))
    return {"id": cur.lastrowid, "doc_kind": doc_kind, "file_name": file_name, "rows": rows}


def commit(conn, upload_id: int, rows: list[dict], today: date, cfg, holidays, user: str | None) -> dict:
    up = conn.execute("SELECT * FROM t2_uploads WHERE id = ?", (upload_id,)).fetchone()
    if not up:
        raise Tab2Error(404, "not_found", "올린 파일을 찾을 수 없습니다")
    if up["status"] != "후보 확인 중":
        raise Tab2Error(409, "already_done", f"이미 처리된 파일입니다 ({up['status']})")
    k = DOC_KIND[up["doc_kind"]]
    for r in rows:
        _check_date(r.get("date"), today, f"{r.get('no') or r.get('code')}: ")
        if k == "record" and not str(r.get("no") or "").strip():
            raise Tab2Error(422, "code_required", f"{r.get('code')}: 실적접수번호가 비어 있습니다")
    at, out = now_iso(today), []
    with conn:
        for r in rows:
            code = str(r.get("code") or "").strip()
            f = conn.execute("SELECT * FROM t2_factories WHERE code = ?", (code,)).fetchone()
            if not f:
                conn.execute("INSERT INTO t2_factories (code, shipper, name, country) VALUES (?, ?, ?, ?)",
                             (code, up["shipper"], r.get("name") or "", r.get("country") or "-"))
                f = conn.execute("SELECT * FROM t2_factories WHERE code = ?", (code,)).fetchone()
            if k == "factory":
                if r.get("date"):
                    conn.execute("INSERT INTO t2_factory_history (code, date, source, file, note, by, at)"
                                 " VALUES (?, ?, '수입신고서', ?, '', ?, ?)", (code, r["date"], up["file_name"], user, at))
                out.append({**factory_item(conn, f, today, cfg, holidays), "action": "등록"})
                continue
            no = str(r["no"]).strip()
            samples = r.get("samples") or []
            rec, action = conn.execute("SELECT * FROM t2_records WHERE no = ?", (no,)).fetchone(), "등록"
            if not rec:
                prev = next((x for x in conn.execute("SELECT * FROM t2_records WHERE factory = ? AND superseded_by IS NULL",
                                                     (code,)).fetchall()
                             if mat_text(json.loads(x["samples"])) == mat_text(samples)), None)
                conn.execute("INSERT INTO t2_records (no, shipper, factory, product, samples, applied, superseded_by)"
                             " VALUES (?, ?, ?, ?, ?, ?, NULL)", (no, up["shipper"], code, r.get("product") or "",
                                                                  json.dumps(samples, ensure_ascii=False), r.get("applied") or None))
                if prev and r.get("date"):
                    conn.execute("UPDATE t2_records SET superseded_by = ? WHERE no = ?", (no, prev["no"]))
                    action = f"{prev['no']} 갱신"
                rec = conn.execute("SELECT * FROM t2_records WHERE no = ?", (no,)).fetchone()
            if r.get("date"):
                conn.execute("INSERT INTO t2_record_history (no, date, icode, source, file, note, by, at)"
                             " VALUES (?, ?, ?, '검사성적서', ?, '', ?, ?)", (no, r["date"], r.get("icode") or None,
                                                                          up["file_name"], user, at))
            out.append({**record_item(conn, rec, today, cfg, holidays), "action": action})
        conn.execute("UPDATE t2_uploads SET status = ?, rows = ? WHERE id = ?",
                     (f"등록 완료 {len(out)}건", json.dumps(rows, ensure_ascii=False), upload_id))
    return {"rows": out}


def cancel(conn, upload_id: int) -> dict:
    with conn:
        conn.execute("UPDATE t2_uploads SET status = '취소됨' WHERE id = ? AND status = '후보 확인 중'", (upload_id,))
    return {}


def recent_uploads(conn, shipper: str, limit: int = 5) -> list[dict]:
    rows = conn.execute("SELECT id, doc_kind, shipper, file_name, size, status, at FROM t2_uploads"
                        " WHERE shipper = ? ORDER BY id DESC LIMIT ?", (shipper, limit)).fetchall()
    return [dict(r) for r in rows]
