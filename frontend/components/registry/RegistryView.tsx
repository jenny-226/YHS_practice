"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Card from "@/components/ui/Card";
import PageHeader from "@/components/ui/PageHeader";
import Toast, { type ToastMsg } from "@/components/ui/Toast";
import {
  getCounts,
  getNotices,
  postSync,
  RegistryApiError,
  type CountsResponse,
  type Kind,
  type NoticeRow,
  type NoticesResponse,
  type UpdateResult,
} from "@/lib/api/registry";
import { dot } from "@/lib/format";
import { savedToast, T } from "@/lib/text/registry";
import HistoryPanel from "./HistoryPanel";
import RegistryTabs from "./RegistryTabs";
import RegistryToolbar from "./RegistryToolbar";
import StageSection from "./StageSection";
import UpdateDialog, { type RecordTarget } from "./UpdateDialog";

export default function RegistryView() {
  const sp = useSearchParams();
  const router = useRouter();
  const tab: Kind = sp.get("tab") === "inspection" ? "inspection" : "factory";
  const q = sp.get("q") ?? "";
  const openCode = sp.get("code");

  const [notices, setNotices] = useState<NoticesResponse | null>(null);
  const [counts, setCounts] = useState<CountsResponse | null>(null);
  const [error, setError] = useState<RegistryApiError | null>(null);
  const [loading, setLoading] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [dialog, setDialog] = useState<{ kind: Kind; target: RecordTarget } | null>(null);
  const [historyKey, setHistoryKey] = useState(0);
  const [toast, setToast] = useState<ToastMsg | null>(null);

  const setParams = useCallback(
    (patch: Record<string, string | null>) => {
      const p = new URLSearchParams(sp.toString());
      for (const [k, v] of Object.entries(patch)) {
        if (v) p.set(k, v);
        else p.delete(k);
      }
      const s = p.toString();
      router.replace(s ? `/registry/?${s}` : "/registry/", { scroll: false });
    },
    [sp, router],
  );

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [n, c] = await Promise.all([getNotices(tab, { q }), getCounts()]);
      setNotices(n);
      setCounts(c);
      setError(null);
    } catch (e) {
      setError(e instanceof RegistryApiError ? e : new RegistryApiError("unknown", String(e), 0));
    } finally {
      setLoading(false);
    }
  }, [tab, q]);

  useEffect(() => {
    void load();
  }, [load]);

  const showToast = useCallback((text: string, tone: ToastMsg["tone"] = "info") => {
    setToast({ id: Date.now(), text, tone });
  }, []);
  const clearToast = useCallback(() => setToast(null), []);

  async function sync() {
    setSyncing(true);
    try {
      const r = await postSync();
      showToast(`업소 정보를 받았습니다 · 업소 ${r.total}곳 (폐업 ${r.closed}곳)`);
      await load();
    } catch (e) {
      const msg = e instanceof RegistryApiError ? e.message : String(e);
      showToast(`업소 정보를 받지 못했습니다: ${msg}`, "error");
    } finally {
      setSyncing(false);
    }
  }

  function onSaved(res: UpdateResult) {
    setDialog(null);
    showToast(savedToast(res.record.kind, res.record.factory_code, dot(res.due_date)));
    setHistoryKey((k) => k + 1);
    void load();
  }

  const openRecord = (kind: Kind, target: RecordTarget) => setDialog({ kind, target });
  const fromRow = (row: NoticeRow): RecordTarget => ({ code: row.code, name: row.name, latestDate: row.base_date });

  const current = notices && notices.kind === tab ? notices : null; // 탭을 바꾼 직후 이전 탭 목록을 보이지 않음
  const months = current?.alert_months ?? [3, 1];
  const nearest = Math.min(...months);
  const today = current?.today ?? new Date().toISOString().slice(0, 10);

  return (
    <div className={openCode ? "with-panel" : undefined}>
      <PageHeader title={T.pageTitle} desc={T.pageDesc} />
      <RegistryTabs value={tab} counts={counts} nearest={nearest} onChange={(k) => setParams({ tab: k, code: null })} />

      <div id="registry-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        <RegistryToolbar
          q={q}
          onSearch={(v) => setParams({ q: v || null })}
          syncedAt={current?.synced_at}
          syncing={syncing}
          onSync={() => void sync()}
        />
        <p className="note-line">
          기준일 {dot(today)} · {T.overlapNote}
        </p>

        {error && (
          <div className="error-box" role="alert">
            <div>
              <strong>{error.code === "not_configured" ? T.notConfigured : T.loadError}</strong>
              <div className="small">{error.code === "not_configured" ? T.notConfiguredDesc : error.message}</div>
            </div>
            <button type="button" className="btn btn-sm" onClick={() => void load()}>
              {T.retry}
            </button>
          </div>
        )}

        {current && current.synced_at === null ? (
          <Card className="empty-box">
            <p style={{ margin: "0 0 4px", fontWeight: 600 }}>{T.noSync}</p>
            <p className="muted" style={{ margin: "0 0 12px" }}>{T.noSyncDesc}</p>
            <button type="button" className="btn btn-primary" onClick={() => void sync()} disabled={syncing}>
              {syncing ? T.syncing : T.syncFirst}
            </button>
          </Card>
        ) : current ? (
          <>
            {q && current.stages.every((s) => s.count === 0) && (
              <div className="error-box" style={{ borderColor: "var(--line)", background: "var(--soft)" }}>
                <span>&apos;{q}&apos;에 맞는 업소가 없습니다</span>
                <button type="button" className="btn btn-sm" onClick={() => setParams({ q: null })}>
                  {T.clearSearch}
                </button>
              </div>
            )}
            <div className="sections" aria-busy={loading}>
              {current.stages.map((s, i) => (
                <StageSection
                  key={s.months}
                  kind={tab}
                  stage={s}
                  nextMonths={current.stages[i + 1]?.months}
                  isNearest={s.months === nearest}
                  total={current.total}
                  searching={!!q}
                  selectedCode={openCode}
                  onOpenHistory={(row) => setParams({ code: row.code })}
                  onRecord={(row) => openRecord(tab, fromRow(row))}
                />
              ))}
            </div>
          </>
        ) : (
          !error && (
            <div className="sections">
              <div className="skeleton" style={{ height: 220 }} />
              <div className="skeleton" style={{ height: 220 }} />
            </div>
          )
        )}
      </div>

      {openCode && (
        <HistoryPanel
          code={openCode}
          kind={tab}
          reloadKey={historyKey}
          onClose={() => setParams({ code: null })}
          onRecord={openRecord}
        />
      )}
      {dialog && (
        <UpdateDialog
          kind={dialog.kind}
          target={dialog.target}
          today={today}
          onClose={() => setDialog(null)}
          onSaved={onSaved}
        />
      )}
      <Toast msg={toast} onDone={clearToast} />
    </div>
  );
}
