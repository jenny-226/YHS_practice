"use client";

import Card from "@/components/ui/Card";
import type { Kind, NoticeRow, NoticeStage } from "@/lib/api/registry";
import { stageEmpty, stageSub, stageTitle } from "@/lib/text/registry";
import NoticeTable from "./NoticeTable";

export default function StageSection({
  kind,
  stage,
  nextMonths,
  isNearest,
  total,
  searching,
  selectedCode,
  onOpenHistory,
  onRecord,
}: {
  kind: Kind;
  stage: NoticeStage;
  nextMonths?: number;
  isNearest: boolean;
  total: number;
  searching: boolean;
  selectedCode?: string | null;
  onOpenHistory: (row: NoticeRow) => void;
  onRecord: (row: NoticeRow) => void;
}) {
  const id = `stage-${stage.months}`;
  return (
    <Card className={`section ${isNearest ? "nearest" : ""}`} aria-labelledby={id}>
      <div className="section-head">
        <h2 id={id}>{stageTitle(stage.months, isNearest)}</h2>
        <span className="sub">{stageSub(stage.months, nextMonths, isNearest)}</span>
        <span className="cnt">
          {stage.count}건{searching && <span className="muted small"> / 전체 {total}건</span>}
        </span>
      </div>
      <div className="section-body">
        {stage.rows.length === 0 ? (
          <div className="empty-box muted">{searching ? "검색어에 맞는 업소가 없습니다" : stageEmpty(stage.months)}</div>
        ) : (
          <NoticeTable
            kind={kind}
            rows={stage.rows}
            selectedCode={selectedCode}
            onOpenHistory={onOpenHistory}
            onRecord={onRecord}
          />
        )}
      </div>
    </Card>
  );
}
