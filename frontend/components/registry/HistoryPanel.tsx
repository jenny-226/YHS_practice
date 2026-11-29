"use client";

import { useCallback, useEffect, useState } from "react";
import { getHistory, RegistryApiError, type HistoryBlock, type HistoryResponse, type Kind } from "@/lib/api/registry";
import { dday, dot, dotTime } from "@/lib/format";
import { HISTORY_TITLE, RECORD_BUTTON, T } from "@/lib/text/registry";
import type { RecordTarget } from "./UpdateDialog";

export default function HistoryPanel({
  code,
  kind,
  reloadKey,
  onClose,
  onRecord,
}: {
  code: string;
  kind: Kind;
  reloadKey: number;
  onClose: () => void;
  onRecord: (kind: Kind, target: RecordTarget) => void;
}) {
  const [data, setData] = useState<HistoryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    getHistory(code)
      .then(setData)
      .catch((e: unknown) => {
        setData(null);
        setError(e instanceof RegistryApiError && e.code === "not_found" ? "업소를 찾을 수 없습니다" : (e as Error).message);
      });
  }, [code]);

  useEffect(() => {
    load();
  }, [load, reloadKey]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const order: Kind[] = kind === "factory" ? ["factory", "inspection"] : ["inspection", "factory"];

  return (
    <aside className="panel" aria-label={`${code} 이력`}>
      <div className="panel-head">
        <div>
          <h3 className="mono">{code}</h3>
          {data && (
            <div className="muted">
              {data.factory.name || "-"} · {data.factory.country || "-"}
              {data.factory.closed && " · 폐업"}
            </div>
          )}
        </div>
        <button type="button" className="btn btn-sm" onClick={onClose}>
          닫기
        </button>
      </div>
      <div className="panel-body">
        {error && (
          <div className="error-box">
            <span>{error}</span>
            <button type="button" className="btn btn-sm" onClick={load}>
              {T.retry}
            </button>
          </div>
        )}
        {!data && !error && <div className="skeleton" style={{ height: 160, marginTop: 12 }} />}
        {data &&
          order.map((k) => {
            const block: HistoryBlock = k === "factory" ? data.renewal : data.inspection;
            return (
              <section className="hblock" key={k}>
                <h4>
                  {HISTORY_TITLE[k]}
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() =>
                      onRecord(k, { code, name: data.factory.name, latestDate: block.records[0]?.date ?? null })
                    }
                  >
                    {RECORD_BUTTON[k]}
                  </button>
                </h4>
                <div className="muted small num">
                  다음 마감일 {dot(block.due_date)} ({dday(block.days_left)})
                </div>
                {block.records.length === 0 ? (
                  <p className="muted small">기록 없음 (기준일을 알 수 없어 마감일을 계산하지 않음)</p>
                ) : (
                  <ul className="hlist">
                    {block.records.map((r) => (
                      <li key={r.id}>
                        <div className="top">
                          <strong className="num">{dot(r.date)}</strong>
                          <span className="muted small">
                            {r.source === "api"
                              ? `API 기준일 (${r.base_field ?? "-"})`
                              : `직접 입력${r.created_by ? ` · ${r.created_by}` : ""}`}
                          </span>
                        </div>
                        {r.code && (
                          <div className="small">
                            {k === "factory" ? "새 업소코드 " : "정밀검사 코드 "}
                            <span className="mono">{r.code}</span>
                          </div>
                        )}
                        {r.note && <div className="small">{r.note}</div>}
                        <div className="muted small">저장 {dotTime(r.created_at)}</div>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            );
          })}
      </div>
    </aside>
  );
}
