"""업소 목록과 해외제조업소 갱신·정밀검사 이력을 저장하는 SQLite DB.

- factories          : 공공 API에서 받은 업소 (동기화 때마다 덮어씀)
- factory_updates    : 해외제조업소 코드 갱신 이력 (추가만 함)
- inspection_updates : 정밀검사 이력 (추가만 함)
- meta               : 마지막 동기화 시각 등
"""
import json
import os
import sqlite3
from datetime import date, datetime

from expiry import find_base_date, is_closed

DEFAULT_DB_PATH = os.path.join("data", "registry.db")

KIND_TABLE = {"factory": "factory_updates", "inspection": "inspection_updates"}
KIND_DATE_COL = {"factory": "updated_on", "inspection": "inspected_on"}
KIND_CODE_COL = {"factory": "new_code", "inspection": "inspection_code"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS factories (
    code       TEXT PRIMARY KEY,
    name       TEXT NOT NULL DEFAULT '',
    country    TEXT NOT NULL DEFAULT '',
    address    TEXT NOT NULL DEFAULT '',
    closed     INTEGER NOT NULL DEFAULT 0,
    raw_json   TEXT NOT NULL DEFAULT '{}',
    synced_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS factory_updates (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    factory_code TEXT NOT NULL,
    updated_on   TEXT NOT NULL,
    new_code     TEXT,
    note         TEXT NOT NULL DEFAULT '',
    source       TEXT NOT NULL CHECK (source IN ('manual', 'api')),
    base_field   TEXT,
    created_by   TEXT,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inspection_updates (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    factory_code    TEXT NOT NULL,
    inspected_on    TEXT NOT NULL,
    inspection_code TEXT,
    note            TEXT NOT NULL DEFAULT '',
    source          TEXT NOT NULL CHECK (source IN ('manual', 'api')),
    base_field      TEXT,
    created_by      TEXT,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_factory_updates_code ON factory_updates (factory_code);
CREATE INDEX IF NOT EXISTS ix_inspection_updates_code ON inspection_updates (factory_code);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or os.getenv("REGISTRY_DB", DEFAULT_DB_PATH)
    if path != ":memory:":
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def get_meta(conn, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def sync_factories(conn, items: list[dict], schedules, now: str | None = None) -> dict:
    """공공 API 업소 목록을 factories 에 반영한다.
    해당 주기 기록이 하나도 없는 업소에는 API 기준일로 source='api' 기록을 1건 만든다."""
    now = now or _now()
    total = closed = 0
    by_kind = {"factory": schedules[0], "inspection": schedules[1]}
    with conn:
        for it in items:
            code = str(it.get("OCTR_MNFT_BSSH_CD", "")).strip()
            if not code:
                continue
            total += 1
            is_c = is_closed(it)
            closed += int(is_c)
            conn.execute(
                """INSERT INTO factories (code, name, country, address, closed, raw_json, synced_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(code) DO UPDATE SET name=excluded.name, country=excluded.country,
                     address=excluded.address, closed=excluded.closed, raw_json=excluded.raw_json,
                     synced_at=excluded.synced_at""",
                (code, str(it.get("OCTR_MNFT_BSSH_NM") or ""), str(it.get("NATN_NM") or ""),
                 str(it.get("OCTR_MNFT_BSSH_ADDR") or ""), int(is_c),
                 json.dumps(it, ensure_ascii=False), now),
            )
            for kind, sched in by_kind.items():
                table = KIND_TABLE[kind]
                has = conn.execute(f"SELECT 1 FROM {table} WHERE factory_code = ? LIMIT 1", (code,)).fetchone()
                if has:
                    continue
                base, field = find_base_date(it, sched.base_field)
                if base:
                    conn.execute(
                        f"INSERT INTO {table} (factory_code, {KIND_DATE_COL[kind]}, source, base_field, created_at)"
                        " VALUES (?, ?, 'api', ?, ?)",
                        (code, base.isoformat(), field, now),
                    )
        conn.execute("INSERT INTO meta (key, value) VALUES ('synced_at', ?)"
                     " ON CONFLICT(key) DO UPDATE SET value=excluded.value", (now,))
    return {"total": total, "closed": closed, "synced_at": now}


def get_factory(conn, code: str):
    return conn.execute("SELECT * FROM factories WHERE code = ?", (code,)).fetchone()


def list_factories(conn, include_closed: bool = False):
    sql = "SELECT * FROM factories" + ("" if include_closed else " WHERE closed = 0")
    return conn.execute(sql + " ORDER BY code").fetchall()


def add_update(conn, kind: str, factory_code: str, on: date, code: str | None = None,
               note: str = "", created_by: str | None = None) -> dict:
    table = KIND_TABLE[kind]
    with conn:
        cur = conn.execute(
            f"INSERT INTO {table} (factory_code, {KIND_DATE_COL[kind]}, {KIND_CODE_COL[kind]},"
            " note, source, created_by, created_at) VALUES (?, ?, ?, ?, 'manual', ?, ?)",
            (factory_code, on.isoformat(), code or None, note or "", created_by, _now()),
        )
    return get_record(conn, kind, cur.lastrowid)


def _record(kind: str, row) -> dict:
    return {
        "id": row["id"],
        "kind": kind,
        "factory_code": row["factory_code"],
        "date": row[KIND_DATE_COL[kind]],
        "code": row[KIND_CODE_COL[kind]],
        "note": row["note"],
        "source": row["source"],
        "base_field": row["base_field"],
        "created_by": row["created_by"],
        "created_at": row["created_at"],
    }


def get_record(conn, kind: str, record_id: int) -> dict:
    row = conn.execute(f"SELECT * FROM {KIND_TABLE[kind]} WHERE id = ?", (record_id,)).fetchone()
    return _record(kind, row)


def history(conn, kind: str, factory_code: str) -> list[dict]:
    """그 업소의 기록 전체, 최근 것부터 (날짜가 같으면 나중에 넣은 것부터)."""
    col = KIND_DATE_COL[kind]
    rows = conn.execute(
        f"SELECT * FROM {KIND_TABLE[kind]} WHERE factory_code = ? ORDER BY {col} DESC, id DESC",
        (factory_code,),
    ).fetchall()
    return [_record(kind, r) for r in rows]
