"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type CandRow, type DocKind, type Item, type RecentUpload, type UploadResponse } from "@/lib/api/registry";
import { dot, dtime, SHIPPER, UP, why } from "@/lib/text/registry";
import { useApp } from "@/components/ui/AppProvider";
import Badge from "./Badge";

type Choice = "auto" | DocKind;
type Msg = { type: "warn" | "err"; text: string; actions?: { act: string; label: string }[] };
type Result = { file_name: string; rows: (Item & { window?: number | null })[] };

const detectKind = (name: string): DocKind | null => {
  const a = UP.import_decl.looks.test(name), b = UP.test_report.looks.test(name);
  return a && !b ? "import_decl" : b && !a ? "test_report" : null;
};

/** 서류 올리기 (하나의 버튼 → 대화상자에서 종류 고르기) */
export default function UploadDialog({ open, onClose, onCommitted, onView }: {
  open: boolean; onClose: () => void; onCommitted: (kind: "factory" | "record", rows: Item[]) => void;
  onView: (kind: "factory" | "record", id: string) => void;
}) {
  const { shipper, today, cfg, toast } = useApp();
  const ref = useRef<HTMLDialogElement>(null);
  const [choice, setChoice] = useState<Choice>("auto");
  const [kind, setKind] = useState<DocKind | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [cand, setCand] = useState<UploadResponse | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [msg, setMsg] = useState<Msg | null>(null);
  const [pending, setPending] = useState<{ file: File; kind?: DocKind } | null>(null);
  const [recent, setRecent] = useState<RecentUpload[]>([]);
  const [over, setOver] = useState(false);
  const [badNo, setBadNo] = useState<Set<number>>(new Set());
  const [badDate, setBadDate] = useState<Set<number>>(new Set());

  const loadRecent = useCallback(async () => {
    try {
      setRecent(await api.getRecentUploads(shipper));
    } catch {
      /* 최근 파일은 못 받아도 계속 */
    }
  }, [shipper]);

  useEffect(() => {
    const dlg = ref.current;
    if (!dlg) return;
    if (open) {
      setChoice("auto"); setKind(null); setBusy(null); setCand(null); setResult(null); setMsg(null); setPending(null);
      void loadRecent();
      if (!dlg.open) dlg.showModal();
    } else if (dlg.open) dlg.close();
  }, [open, loadRecent]);

  function close() {
    if (cand) void api.cancelUpload(cand.id).then(loadRecent);
    onClose();
  }

  async function readFile(file: File, k: DocKind, again = false) {
    const c = UP[k];
    const ext = (file.name.match(/\.[^.]+$/) || [""])[0].toLowerCase();
    setMsg(null);
    setPending(null);
    if (!(c.accept as readonly string[]).includes(ext)) {
      setMsg({ type: "err", text: `${c.name}는 ${c.acceptText.split(" (")[0]}만 올릴 수 있습니다 (${file.name})` });
      return;
    }
    const dup = recent.find((r) => r.file_name === file.name && r.size === file.size && r.status !== "취소됨");
    if (dup && !again) {
      setPending({ file, kind: k });
      setMsg({ type: "warn", text: `이미 올린 파일입니다 (${dot(dup.at)} · ${dup.status})`, actions: [{ act: "again", label: "다시 읽기" }] });
      return;
    }
    setKind(k);
    setBusy(file.name);
    try {
      setCand(await api.postUpload(k, file, shipper));
      setBadNo(new Set()); setBadDate(new Set());
    } catch (e) {
      setMsg({ type: "err", text: `서류 판독 실패 - 파일 확인 필요 (${file.name}) · ${(e as Error).message}` });
    }
    setBusy(null);
    void loadRecent();
  }

  function handleFiles(files: FileList) {
    const file = files[0];
    setMsg(null);
    if (files.length > 1) toast("한 번에 한 파일씩 올립니다 — 첫 파일만 읽습니다");
    const found = detectKind(file.name);
    if (choice === "auto" && !found) {
      setPending({ file });
      setMsg({ type: "warn", text: `파일 이름으로 서류 종류를 알 수 없습니다 (${file.name}) — 종류를 골라 주세요`,
        actions: [{ act: "asDecl", label: "수입신고서로 읽기" }, { act: "asReport", label: "검사성적서로 읽기" }] });
      return;
    }
    const k = choice === "auto" ? (found as DocKind) : choice;
    if (choice !== "auto" && found && found !== k) {
      setPending({ file });
      setMsg({ type: "warn", text: `이 파일은 ${UP[found].name}로 보입니다`,
        actions: [{ act: found === "import_decl" ? "asDecl" : "asReport", label: `${UP[found].name}로 읽기` },
                  { act: k === "import_decl" ? "asDecl" : "asReport", label: "이대로 읽기" }] });
      return;
    }
    void readFile(file, k);
  }

  async function editDate(i: number, v: string) {
    if (!cand || !kind) return;
    const k = UP[kind].kind;
    const rows = cand.rows.slice();
    rows[i] = { ...rows[i], date: v };
    setCand({ ...cand, rows });
    try {
      const j = await api.getPreview(k, v);
      setCand((c) => (c ? { ...c, rows: c.rows.map((r, x) => (x === i ? { ...r, ...j, date: v } : r)) } : c));
      setBadDate((s) => { const n = new Set(s); n.delete(i); return n; });
    } catch (e) {
      setBadDate((s) => new Set(s).add(i));
      toast((e as Error).message, true);
    }
  }

  async function action(act: string) {
    if (act === "asDecl" && pending) return readFile(pending.file, "import_decl");
    if (act === "asReport" && pending) return readFile(pending.file, "test_report");
    if (act === "again" && pending) return readFile(pending.file, pending.kind as DocKind, true);
    if (act === "again") { setResult(null); setMsg(null); return; }
    if (act === "cancel" && cand) { await api.cancelUpload(cand.id); setCand(null); return loadRecent(); }
    if (act === "commit" && cand && kind) {
      setMsg(null);
      const k = UP[kind].kind;
      try {
        const res = await api.commitUpload(cand.id, cand.rows);
        const due = await api.getDue(k, { shipper });          // 들어간 구간 알려 주기
        const rows = res.rows.map((it) => ({ ...it, window: due.items.find((x) => x.id === it.id)?.window ?? null }));
        setResult({ file_name: cand.file_name, rows });
        setCand(null);
        toast(`${UP[kind].name} 등록 완료 — ${rows.length}건`);
        void loadRecent();
        onCommitted(k, res.rows);
      } catch (e) {
        const er = e as ApiError;
        setMsg({ type: "err", text: er.message });                // 후보 입력값은 그대로
        if (er.code === "code_required") setBadNo(new Set(cand.rows.map((r, i) => (!(r.no || "").trim() ? i : -1)).filter((i) => i >= 0)));
      }
    }
  }

  const sel = choice === "auto" ? null : UP[choice];
  const where = (it: Result["rows"][number]) =>
    it.priority === "expired" ? `목록에 나오지 않음(이미 만료 — 만료일 ${dot(it.due_date)})`
      : it.window === 1 || it.priority === "need_check" ? "1개월 이하 구간"
      : it.window === 3 ? "3개월 전 구간" : "목록에 나오지 않음(마감 3개월 넘게 남음)";
  const decl = kind === "import_decl";
  const k = kind ? UP[kind].kind : "factory";
  const head = decl ? ["라벨", "업소코드", "업소명", "제품(모델)", "재질", "검사 종류", "등록(갱신)일"]
    : ["라벨", "실적접수번호", "정밀검사 코드", "업소코드", "업소명", "검체(재질·색상)", "신청일", "승인일"];
  const lab = (r: CandRow) => (
    <span><Badge p={r.priority} /> <span className="muted">{why({ ...r, kind: k, process: cfg[k].process })}</span></span>
  );

  return (
    <dialog ref={ref} id="upDlg" className="wide" onCancel={(e) => { e.preventDefault(); close(); }}>
      <div className="dlg-head">
        <span id="upTitle">📄 서류 올리기 · {SHIPPER[shipper] || ""}</span>
        <button className="btn sm" id="upClose" type="button" onClick={close}>닫기</button>
      </div>
      <div className="dlg-body block" id="upBody">
        {!cand && !result && (
          <>
            <div className="seg" role="radiogroup" aria-label="서류 종류">
              {([["auto", "자동 판별(파일 이름)"], ["import_decl", "수입신고서"], ["test_report", "검사성적서"]] as [Choice, string][]).map(([v, l]) => (
                <label className="seg-opt" key={v}>
                  <input type="radio" name="upKind" value={v} checked={choice === v} onChange={() => { setChoice(v); setMsg(null); }} /> {l}
                </label>
              ))}
            </div>
            <label className={`drop${over ? " over" : ""}`} id="drop"
              onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
              onDrop={(e) => { e.preventDefault(); setOver(false); if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files); }}>
              여기에 파일을 끌어 놓거나<span className="pick">파일 고르기</span>
              <input type="file" hidden id="upFile" accept={sel ? sel.accept.join(",") : ".pdf,.xlsx,.xls,.json"}
                onChange={(e) => { if (e.target.files?.length) handleFiles(e.target.files); e.target.value = ""; }} />
            </label>
            <div className="up-meta">
              {sel ? `받는 파일: ${sel.acceptText} · 읽는 값: ${sel.reads} → ${sel.goes}`
                : `수입신고서(${UP.import_decl.acceptText}) → 해외제조업소 탭 · 검사성적서(${UP.test_report.acceptText}) → 정밀검사 탭`}
            </div>
          </>
        )}
        {msg && (
          <div className={`up-msg ${msg.type}`}>
            {msg.text}
            {(msg.actions || []).map((a) => (
              <button key={a.act} className="btn sm" data-act={a.act} onClick={() => void action(a.act)}>{a.label}</button>
            ))}
          </div>
        )}
        {busy && <div className="up-msg busy">⏳ 판독 중… {busy}</div>}
        {cand && kind && (
          <>
            <div className="up-box">
              <div className="up-box-head">
                등록 후보 · {UP[kind].name} · {cand.file_name} · {cand.rows.length}건 — 날짜를 고치면 서버가 마감일·라벨을 다시 계산합니다
              </div>
              <div className="scroll">
                <table>
                  <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
                  <tbody>
                    {cand.rows.map((r, i) => {
                      const dateIn = (
                        <input type="date" max={today} value={r.date} aria-label={head[head.length - 1]} aria-invalid={badDate.has(i)}
                          onChange={(e) => void editDate(i, e.target.value)} />
                      );
                      return decl ? (
                        <tr key={i}>
                          <td>{lab(r)}</td><td className="mono">{r.code}</td><td>{r.name}</td><td>{r.product}</td>
                          <td>{r.material}</td><td>{r.check}</td><td>{dateIn}</td>
                        </tr>
                      ) : (
                        <tr key={i}>
                          <td>{lab(r)}</td>
                          <td>
                            <input value={r.no || ""} aria-label="실적접수번호" aria-invalid={badNo.has(i)}
                              onChange={(e) => {
                                const v = e.target.value;
                                setCand((c) => (c ? { ...c, rows: c.rows.map((x, j) => (j === i ? { ...x, no: v } : x)) } : c));
                                setBadNo((s) => { const n = new Set(s); n.delete(i); return n; });
                              }} />
                          </td>
                          <td className="mono">{r.icode || "-"}</td><td className="mono">{r.code}</td><td>{r.name}</td>
                          <td>{r.materials}</td><td>{dot(r.applied)}</td><td>{dateIn}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="dlg-foot" style={{ padding: 0 }}>
              <button className="btn" data-act="cancel" onClick={() => void action("cancel")}>취소</button>
              <button className="btn primary" data-act="commit" onClick={() => void action("commit")}>등록</button>
            </div>
          </>
        )}
        {result && kind && (
          <>
            <div className="up-box">
              <div className="up-box-head">등록 완료 · {UP[kind].name} · {result.file_name} · {result.rows.length}건</div>
              {result.rows.map((it) => (
                <div className="up-res" key={it.id}>
                  <Badge p={it.priority} /> <span className="muted">{why(it)}</span> <b>{SHIPPER[it.shipper]}</b> ·{" "}
                  <span className="mono">{it.code}</span> · {it.name}
                  <span className="up-meta">{it.action || ""} → {UP[kind].goes} · {where(it)}</span>
                  <button className="linkbtn" onClick={() => { onClose(); onView(it.kind, it.id); }}>상세</button>
                </div>
              ))}
            </div>
            <div className="dlg-foot" style={{ padding: 0 }}>
              <button className="btn" data-act="again" onClick={() => void action("again")}>다른 파일 올리기</button>
            </div>
          </>
        )}
        <div className="up-meta">
          <b>최근 올린 파일</b>{" "}
          {recent.length ? recent.map((r) => (
            <span key={r.id}><br />{r.file_name} · {r.doc_kind === "import_decl" ? "수입신고서" : "검사성적서"} · {r.status} · {dtime(r.at)}</span>
          )) : "없음"}
        </div>
      </div>
    </dialog>
  );
}
