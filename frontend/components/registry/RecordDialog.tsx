"use client";

import { useEffect, useRef, useState } from "react";
import { api, ApiError, type Item, type Judge, type Kind } from "@/lib/api/registry";
import { dot, LABELS, why } from "@/lib/text/registry";
import { useApp } from "@/components/ui/AppProvider";
import Badge from "./Badge";

/** 갱신 기록 / 새 실적(재검사) 기록 대화상자 */
export default function RecordDialog({ target, onClose, onSaved }: {
  target: { kind: Kind; it: Item } | null; onClose: () => void; onSaved: (it: Item) => void;
}) {
  const { today, cfg, toast } = useApp();
  const ref = useRef<HTMLDialogElement>(null);
  const [date, setDate] = useState(today);
  const [code, setCode] = useState("");
  const [icode, setIcode] = useState("");
  const [note, setNote] = useState("");
  const [prev, setPrev] = useState<Judge | null>(null);
  const [err, setErr] = useState<{ date?: string; code?: string; icode?: string; form?: string }>({});
  const [saving, setSaving] = useState(false);
  const isF = target?.kind === "factory";

  useEffect(() => {
    const dlg = ref.current;
    if (!dlg) return;
    if (target) {
      setDate(today);
      setCode(target.kind === "factory" ? target.it.code : "");
      setIcode("");
      setNote("");
      setErr({});
      setPrev(null);
      if (!dlg.open) dlg.showModal();
    } else if (dlg.open) dlg.close();
  }, [target, today]);

  useEffect(() => {
    if (!target) return;
    let alive = true;
    const t = setTimeout(() => {
      api.getPreview(target.kind, date)
        .then((r) => {
          if (!alive) return;
          setPrev(r);
          setErr((e) => ({ ...e, date: undefined }));
        })
        .catch((e: unknown) => {
          if (!alive) return;
          setPrev(null);
          if (e instanceof ApiError && e.code === "invalid_date") setErr((x) => ({ ...x, date: e.message }));
        });
    }, 300);
    return () => {
      alive = false;
      clearTimeout(t);
    };
  }, [target, date]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!target) return;
    setSaving(true);
    setErr({});
    try {
      const res = await api.postUpdate({ kind: target.kind, id: target.it.code, date, new_code: code, icode: isF ? "" : icode, note });
      toast(`${res.item.code} 기록을 저장했습니다 · ${LABELS[res.item.priority].text} · ${why(res.item)}`);
      onSaved(res.item);
    } catch (x) {
      const er = x as ApiError;
      if (er.code === "icode_required") setErr({ icode: er.message });
      else if (er.code === "code_required" || er.code === "duplicate") setErr({ code: er.message });
      else if (er.code === "invalid_date") setErr({ date: er.message });
      else setErr({ form: er.message });
    }
    setSaving(false);
  }

  const k = target?.kind ?? "factory";
  return (
    <dialog ref={ref} id="dlg" onClose={onClose} onCancel={onClose}>
      <form onSubmit={submit} noValidate>
        <div className="dlg-head">
          {target && (isF ? `해외제조업소 갱신 기록 · ${target.it.code}` : `재검사 기록 · ${target.it.code} 갱신`)}
        </div>
        <div className="dlg-body">
          <label htmlFor="fDate">{isF ? "갱신일" : "검사일(승인일)"} <span className="req">*</span></label>
          <input id="fDate" type="date" max={today} value={date} aria-invalid={!!err.date} onChange={(e) => setDate(e.target.value)} />
          {err.date && <div className="under ferr">{err.date}</div>}
          <label htmlFor="fCode">{isF ? "해외제조업소 코드" : <>새 실적접수번호 <span className="req">*</span></>}</label>
          <input id="fCode" value={code} placeholder={isF ? undefined : "2026xxxxxxxx"} aria-invalid={!!err.code}
            onChange={(e) => { setCode(e.target.value); setErr((x) => ({ ...x, code: undefined })); }} />
          {isF && !err.code && <div className="under hint">바뀌었으면 새 코드 — 코드 변경 내역에 남습니다</div>}
          {err.code && <div className="under ferr">{err.code}</div>}
          {!isF && (
            <>
              <label htmlFor="fICode">정밀검사 코드 <span className="req">*</span></label>
              <input id="fICode" value={icode} placeholder="INS-2026-____" aria-invalid={!!err.icode}
                onChange={(e) => { setIcode(e.target.value); setErr((x) => ({ ...x, icode: undefined })); }} />
              {err.icode && <div className="under ferr">{err.icode}</div>}
            </>
          )}
          <label htmlFor="fNote">메모</label>
          <input id="fNote" value={note} onChange={(e) => setNote(e.target.value)} />
          <div className="preview" id="fPrev">
            {prev ? (
              <>
                저장하면 <Badge p={prev.priority} /> <span>{why({ ...prev, kind: k, process: cfg[k].process })}</span>{" "}
                <span className="muted">· 만료일 {dot(prev.due_date)}</span>
              </>
            ) : "저장하면: -"}
          </div>
          {err.form && <div className="error">{err.form}</div>}
        </div>
        <div className="dlg-foot">
          <button type="button" className="btn" onClick={onClose}>취소</button>
          <button type="submit" className="btn primary" id="dlgSave" disabled={saving}>저장</button>
        </div>
      </form>
    </dialog>
  );
}
