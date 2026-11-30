"""시연용 DB 만들기 (가상 업소 5곳 + 정밀검사 기록 2건).

  python seed_demo.py            # data/registry.db 를 새로 만든다
  REGISTRY_DB=경로 python seed_demo.py
"""
import os
from datetime import date

import db
from api_client import load_from_file
from config import load_config

SAMPLE = os.path.join("tests", "sample_registry.json")
DEMO_INSPECTIONS = [
    ("TEST0004", date(2022, 2, 1), "INS-2022-014"),
    ("TEST0005", date(2021, 12, 20), "INS-2021-203"),
]


def seed(conn, cfg) -> dict:
    result = db.sync_factories(conn, load_from_file(SAMPLE), cfg.schedules())
    for code, on, ins_code in DEMO_INSPECTIONS:
        db.add_update(conn, "inspection", code, on, ins_code, "시연용 가상 기록", "demo")
    return result


if __name__ == "__main__":
    path = os.getenv("REGISTRY_DB", db.DEFAULT_DB_PATH)
    if os.path.exists(path):
        os.remove(path)
    res = seed(db.connect(path), load_config())
    print(f"시연 DB 생성: {path} (업소 {res['total']}곳, 폐업 {res['closed']}곳)")
