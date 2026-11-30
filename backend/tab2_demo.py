"""탭 2 시연용 가상 데이터 (가상 화주 A사·B사, 가상 업소·실적만).

  python tab2_demo.py        # data/registry.db 의 탭 2 표를 비우고 가상 데이터로 다시 채운다
"""
import json
import os

import db
import tab2

FACTORIES = [
    ("CN00000001", "A", "VIRTUAL APPLIANCE FACTORY", "중국"),
    ("CN00000002", "B", "VIRTUAL KITCHENWARE", "중국"),
    ("CN00000003", "A", "VIRTUAL PARTS CO.", "베트남"),
    ("CN00000004", "B", "VIRTUAL KITCHENWARE 2", "태국"),
    ("CN00000005", "A", "VIRTUAL APPLIANCE FACTORY 2", "중국"),
    ("CN00000006", "A", "VIRTUAL SILICONE WORKS", "말레이시아"),
]
CHANGES = [("CN00000005", "2024-12-22", "CN00000095", "CN00000005", "갱신하면서 새 코드 발급(수입신고필증_A_1222.pdf)")]
RECORDS = [  # no, shipper, factory, product, samples, applied, superseded_by
    ("201600987654", "A", "CN00000006", "밥솥 뚜껑(M3)", [{"material": "폴리프로필렌", "part": "뚜껑", "color": "백색"}], "2016-11-14", "202200118745"),
    ("202200118745", "A", "CN00000006", "밥솥 뚜껑(M3)", [{"material": "폴리프로필렌", "part": "뚜껑", "color": "백색"}], "2021-11-22", None),
    ("202100112233", "A", "CN00000001", "전기밥솥(M1)", [{"material": "금속제(불소수지도장)", "part": "내솥", "color": "흑색"},
                                                     {"material": "폴리프로필렌", "part": "증기 캡", "color": "회색"}], "2021-12-10", None),
    ("202300445566", "A", "CN00000003", "내솥(M3)", [{"material": "스테인리스", "part": "내솥", "color": "은색"}], "2023-03-02", None),
    ("202400778899", "B", "CN00000002", "냄비(K2)", [{"material": "스테인리스", "part": "본체", "color": "은색"}], "2024-02-10", None),
    ("202100667788", "B", "CN00000004", "유리 용기(K4)", [{"material": "유리제", "part": "본체", "color": "투명"}], "2021-12-15", None),
]
FACTORY_HISTORY = [  # code, date, file, note   (CN00000003 은 등록일 없음 → 확인 필요)
    ("CN00000001", "2023-03-14", "수입신고필증_A_230314.pdf", ""),
    ("CN00000001", "2025-03-15", "수입신고필증_A_0315.pdf", ""),
    ("CN00000002", "2024-12-04", "수입신고필증_B_1204.pdf", ""),
    ("CN00000004", "2025-06-01", "수입신고필증_B_0601.pdf", ""),
    ("CN00000005", "2022-12-20", "수입신고필증_A_221220.pdf", "당시 코드 CN00000095"),
    ("CN00000005", "2024-12-22", "수입신고필증_A_1222.pdf", ""),
    ("CN00000006", "2025-08-01", "수입신고필증_A_0801.pdf", ""),
]
RECORD_HISTORY = [  # no, date, icode, file   (202300445566 은 승인일 없음 → 확인 필요)
    ("201600987654", "2016-12-08", "INS-2016-1102", "성적서_201600987654.pdf"),
    ("202200118745", "2021-12-10", "INS-2021-0412", "성적서_202200118745.pdf"),
    ("202100112233", "2021-12-31", "INS-2021-0577", "성적서_202100112233.pdf"),
    ("202400778899", "2024-03-02", "INS-2024-0081", "성적서_202400778899.pdf"),
    ("202100667788", "2022-01-07", "INS-2022-0009", "성적서_202100667788.pdf"),
]
TABLES = ("t2_factories", "t2_factory_changes", "t2_factory_history", "t2_records", "t2_record_history", "t2_uploads")


def seed(conn, user: str = "admin") -> None:
    tab2.init(conn)
    with conn:
        for t in TABLES:
            conn.execute(f"DELETE FROM {t}")
        conn.execute("DELETE FROM sqlite_sequence WHERE name LIKE 't2_%'")
        conn.executemany("INSERT INTO t2_factories (code, shipper, name, country) VALUES (?, ?, ?, ?)", FACTORIES)
        conn.executemany("INSERT INTO t2_factory_changes (code, date, from_code, to_code, note) VALUES (?, ?, ?, ?, ?)", CHANGES)
        conn.executemany("INSERT INTO t2_records (no, shipper, factory, product, samples, applied, superseded_by)"
                         " VALUES (?, ?, ?, ?, ?, ?, ?)",
                         [(n, s, f, p, json.dumps(sm, ensure_ascii=False), a, sb) for n, s, f, p, sm, a, sb in RECORDS])
        conn.executemany("INSERT INTO t2_factory_history (code, date, source, file, note, by, at)"
                         " VALUES (?, ?, '수입신고서', ?, ?, ?, ?)",
                         [(c, d, f, n, user, f"{d}T10:00:00") for c, d, f, n in FACTORY_HISTORY])
        conn.executemany("INSERT INTO t2_record_history (no, date, icode, source, file, note, by, at)"
                         " VALUES (?, ?, ?, '검사성적서', ?, '', ?, ?)",
                         [(n, d, i, f, user, f"{d}T10:00:00") for n, d, i, f in RECORD_HISTORY])


if __name__ == "__main__":
    path = os.getenv("REGISTRY_DB", db.DEFAULT_DB_PATH)
    seed(db.connect(path))
    print(f"탭 2 시연 데이터 생성: {path} (업소 {len(FACTORIES)}곳, 실적 {len(RECORDS)}건)")
