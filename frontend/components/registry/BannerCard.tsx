import Link from "next/link";
import type { Kind, NoticeRow } from "@/lib/api/registry";
import { dday, dot } from "@/lib/format";
import { BASE_DATE_LABEL } from "@/lib/text/registry";

export default function BannerCard({ kind, row }: { kind: Kind; row: NoticeRow }) {
  const tip =
    `마감일 ${dot(row.due_date)} · ${BASE_DATE_LABEL[kind]} ${dot(row.base_date)}` +
    `${row.base_source === "api" ? " (API 기준일)" : ""} · ${dday(row.days_left)}`;
  const third = kind === "factory" ? row.country || "-" : row.inspection_code || "-";
  return (
    <Link className="bcard" href={`/registry/?tab=${kind}&code=${encodeURIComponent(row.code)}`} title={tip}>
      <div className="dd">
        {dday(row.days_left)}
        {row.days_left === 0 && " · 오늘 마감"}
      </div>
      <div className="info">
        <span className="mono">{row.code}</span> · {row.name || "-"} · <span className={kind === "inspection" ? "mono" : undefined}>{third}</span>
      </div>
    </Link>
  );
}
