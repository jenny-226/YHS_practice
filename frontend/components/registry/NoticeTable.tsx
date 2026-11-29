"use client";

import type { Kind, NoticeRow } from "@/lib/api/registry";
import { dday, dot } from "@/lib/format";
import { BASE_DATE_LABEL, RECORD_BUTTON } from "@/lib/text/registry";

export default function NoticeTable({
  kind,
  rows,
  selectedCode,
  onOpenHistory,
  onRecord,
}: {
  kind: Kind;
  rows: NoticeRow[];
  selectedCode?: string | null;
  onOpenHistory: (row: NoticeRow) => void;
  onRecord: (row: NoticeRow) => void;
}) {
  return (
    <table className="table">
      <thead>
        <tr>
          <th scope="col">업소코드</th>
          <th scope="col">업소명</th>
          <th scope="col">{kind === "factory" ? "국가" : "정밀검사 코드"}</th>
          <th scope="col">{BASE_DATE_LABEL[kind]}</th>
          <th scope="col">다음 마감일</th>
          <th scope="col" style={{ textAlign: "right" }}>D-day</th>
          <th scope="col"><span style={{ position: "absolute", left: -9999 }}>기록</span></th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr
            key={r.code}
            className={`clickable ${selectedCode === r.code ? "selected" : ""}`}
            onClick={() => onOpenHistory(r)}
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter") onOpenHistory(r);
            }}
            aria-label={`${r.code} 이력 보기`}
          >
            <td className="mono">{r.code}</td>
            <td className="name" title={r.name}>{r.name || "-"}</td>
            <td className={kind === "inspection" ? "mono" : undefined}>
              {kind === "factory" ? r.country || "-" : r.inspection_code || "-"}
            </td>
            <td className="num" title={r.base_source === "api" ? `공공 API 기준일 (${r.base_field ?? "-"})` : "직접 입력한 기록"}>
              {dot(r.base_date)}
              {r.base_source === "api" && <span className="api-tag">(API)</span>}
            </td>
            <td className="num">{dot(r.due_date)}</td>
            <td className="dd">{dday(r.days_left)}</td>
            <td style={{ textAlign: "right" }}>
              <button
                type="button"
                className="btn btn-sm"
                onClick={(e) => {
                  e.stopPropagation();
                  onRecord(r);
                }}
              >
                {RECORD_BUTTON[kind]}
              </button>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
