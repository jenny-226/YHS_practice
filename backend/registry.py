"""화면용 목록·이력 만들기. 마감일·구간은 expiry.py 를 그대로 쓰고, 기준일만 DB의 최근 기록으로 잡는다."""
from datetime import date

import db
from expiry import next_due, notice_stage

KINDS = ("factory", "inspection")


def schedule_for(cfg, kind: str):
    renewal, inspection = cfg.schedules()
    return renewal if kind == "factory" else inspection


def _due_info(records: list[dict], years: int, today: date, alert_months) -> dict:
    """최근 기록(records[0]) 기준 다음 마감일·남은 일수·구간."""
    if not records:
        return {"due_date": None, "days_left": None, "stage": None}
    base = date.fromisoformat(records[0]["date"])
    due = next_due(base, years, today)
    return {"due_date": due.isoformat(), "days_left": (due - today).days,
            "stage": notice_stage(due, today, alert_months)}


def _latest_code(records: list[dict]) -> str | None:
    return next((r["code"] for r in records if r["code"]), None)


def _matches(row, q: str) -> bool:
    q = q.strip().lower()
    return not q or q in row["code"].lower() or q in (row["name"] or "").lower()


def notices(conn, cfg, kind: str, today: date, q: str = "", stage: int | None = None) -> dict:
    sched = schedule_for(cfg, kind)
    months = list(cfg.alert_months)  # 큰 값부터
    buckets: dict[int, list[dict]] = {m: [] for m in months}
    total = 0
    for f in db.list_factories(conn):
        recs = db.history(conn, kind, f["code"])
        info = _due_info(recs, sched.years, today, cfg.alert_months)
        if info["stage"] is None:
            continue
        total += 1
        if not _matches(f, q):
            continue
        latest = recs[0]
        buckets[info["stage"]].append({
            "code": f["code"], "name": f["name"], "country": f["country"],
            "inspection_code": _latest_code(recs) if kind == "inspection" else None,
            "base_date": latest["date"], "base_source": latest["source"], "base_field": latest["base_field"],
            "due_date": info["due_date"], "days_left": info["days_left"], "stage": info["stage"],
        })
    stages = []
    for m in months:
        if stage is not None and m != stage:
            continue
        rows = sorted(buckets[m], key=lambda r: (r["due_date"], r["code"]))
        stages.append({"months": m, "count": len(rows), "rows": rows})
    return {
        "kind": kind, "label": sched.label, "cycle_years": sched.years,
        "today": today.isoformat(), "alert_months": months,
        "synced_at": db.get_meta(conn, "synced_at"), "total": total, "stages": stages,
    }


def counts(conn, cfg, today: date) -> dict:
    out = {}
    for kind in KINDS:
        res = notices(conn, cfg, kind, today)
        out[kind] = {str(s["months"]): s["count"] for s in res["stages"]}
    return out


def factory_history(conn, cfg, code: str, today: date) -> dict | None:
    f = db.get_factory(conn, code)
    if not f:
        return None
    blocks = {}
    for kind, key in (("factory", "renewal"), ("inspection", "inspection")):
        recs = db.history(conn, kind, code)
        blocks[key] = {**_due_info(recs, schedule_for(cfg, kind).years, today, cfg.alert_months),
                       "records": recs}
    return {"factory": {"code": f["code"], "name": f["name"], "country": f["country"],
                        "closed": bool(f["closed"])}, **blocks}


def preview(cfg, kind: str, on: date, today: date) -> dict:
    due = next_due(on, schedule_for(cfg, kind).years, today)
    return {"due_date": due.isoformat(), "days_left": (due - today).days,
            "stage": notice_stage(due, today, cfg.alert_months)}
