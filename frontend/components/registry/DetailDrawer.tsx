"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, type DetailResponse, type Item, type Kind } from "@/lib/api/registry";
import { ddayText, dot, dtime, why } from "@/lib/text/registry";
import Badge from "./Badge";

function Table({ head, rows, empty }: { head: string[]; rows: ReactNode[]; empty: string }) {
  return rows.length ? (
    <div className="up-box">
      <div className="scroll">
        <table>
          <thead>
            <tr>{head.map((h) => <th key={h}>{h}</th>)}</tr>
          </thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
    </div>
  ) : (
    <div className="empty" style={{ border: "1px dashed var(--border)", borderRadius: 10 }}>{empty}</div>
  );
}

function Src({ it }: { it: Item }) {
  if (!it.base_source) return <>-</>;
  return (
    <>
      {it.base_source}
      {it.base_file ? ` · ${it.base_file}` : ""}
      {it.base_at && <span className="sub"> ({dtime(it.base_at)} 등록)</span>}
    </>
  );
}

/** 상세·이력 패널 (리스트를 눌렀을 때) */
export default function DetailDrawer({ kind, id, reloadKey, onClose, onRecord }: {
  kind: Kind; id: string | null; reloadKey: number; onClose: () => void; onRecord: (kind: Kind, it: Item) => void;
}) {
  const [d, setD] = useState<DetailResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const open = !!id;

  const load = useCallback(async () => {
    if (!id) return;
    setD(null);
    setErr(null);
    try {
      setD(await api.getDetail(kind, id));
    } catch (e) {
      setErr((e as Error).message);
    }
  }, [kind, id]);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && open && !document.querySelector("dialog[open]")) onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const it = d?.item;
  const ddayRow = it && (
    <>
      <dt>D-day</dt>
      <dd>
        {it.due_date ? (
          <>
            <b>{ddayText(it.days_left)}</b>{" "}
            <span className="sub">· {(it.bd_left ?? 0) < 0 ? `만료 후 ${-(it.bd_left ?? 0)}영업일 경과` : `남은 ${it.bd_left}영업일`}</span>
          </>
        ) : "계산 불가"}
      </dd>
    </>
  );

  return (
    <>
      <aside className={`drawer${open ? " open" : ""}`} id="drawer" aria-label="상세·이력" aria-hidden={!open}>
        <div className="drawer-head">
          <h2 id="drawerTitle">
            {it ? (
              <>
                <span className="mono">{it.code}</span> ({it.base_date ? dot(it.base_date) : kind === "factory" ? "등록일 없음" : "검사일 없음"})
              </>
            ) : id}
          </h2>
          <button className="x-btn" id="drawerClose" aria-label="닫기" title="닫기" onClick={onClose}>×</button>
        </div>
        <div className="drawer-body" id="drawerBody">
          {err && (
            <div className="notice err">
              {err} <button className="btn sm" onClick={() => void load()}>다시 시도</button>
            </div>
          )}
          {!it && !err && open && (
            <>
              <div className="skel" />
              <div className="skel" />
              <div className="skel" />
            </>
          )}
          {it && (
            <>
              <div className="d-status">
                <Badge p={it.priority} />
                <span>{why(it)}</span>
              </div>
              {kind === "factory" ? (
                <>
                  <dl className="kv2">
                    <dt>업소명</dt><dd>{it.name}</dd>
                    <dt>등록 코드</dt><dd><span className="mono">{it.code}</span></dd>
                    <dt>국가</dt><dd>{it.country}</dd>
                    <dt>갱신 마감일</dt>
                    <dd>{it.due_date ? <>{dot(it.due_date)} <span className="sub">(등록(갱신)일 + 2년, 당일까지 사용)</span></> : "계산 불가 — 등록(갱신)일 없음"}</dd>
                    {ddayRow}
                    <dt>마감 계산에 쓴 날짜</dt>
                    <dd>{it.base_date ? <>{dot(it.base_date)} <span className="sub">(등록(갱신)일)</span></> : "없음 — 수입신고서를 올리거나 갱신 기록을 넣으세요"}</dd>
                    <dt>출처</dt><dd><Src it={it} /></dd>
                  </dl>
                  <div className="sect">
                    <h3>이전 갱신 이력</h3>
                    <Table head={["갱신일", "출처", "파일·메모", "입력"]} empty="갱신 이력이 없습니다"
                      rows={(d.history || []).map((x, i) => (
                        <tr key={x.id}>
                          <td className="nw">{dot(x.date)}{i === 0 && <span className="tag">마감 계산에 사용</span>}</td>
                          <td className="nw">{x.source}</td>
                          <td>{[x.file, x.note].filter(Boolean).join(" · ") || "-"}</td>
                          <td className="nw">{x.by} · {dtime(x.at)}</td>
                        </tr>
                      ))} />
                  </div>
                  <div className="sect">
                    <h3>코드 변경 내역</h3>
                    <Table head={["변경일", "이전 코드", "새 코드", "메모"]} empty="코드 변경 내역이 없습니다"
                      rows={(d.changes || []).map((c, i) => (
                        <tr key={i}>
                          <td>{dot(c.date)}</td><td className="mono">{c.from}</td><td className="mono">{c.to}</td><td>{c.note || "-"}</td>
                        </tr>
                      ))} />
                  </div>
                  <div className="d-actions">
                    <button className="btn primary" id="recBtn" onClick={() => onRecord(kind, it)}>갱신 기록</button>
                  </div>
                </>
              ) : (
                <>
                  <dl className="kv2">
                    <dt>업소명</dt><dd>{it.name}</dd>
                    <dt>등록 코드</dt><dd><span className="mono">{it.factory_code}</span></dd>
                    <dt>만료되는 검사 실적</dt>
                    <dd>
                      <span className="mono">{it.code}</span> <span className="sub">· {it.product || "-"} · {it.materials}</span>
                      {d.superseded_by && <span className="tag">갱신됨 → {d.superseded_by}</span>}
                    </dd>
                    <dt>최근 검사일</dt><dd>{it.base_date ? dot(it.base_date) : "없음 — 검사성적서를 올리거나 재검사 기록을 넣으세요"}</dd>
                    <dt>정밀검사 코드</dt><dd>{it.icode ? <span className="mono">{it.icode}</span> : "-"}</dd>
                    <dt>재검사 마감일</dt>
                    <dd>{it.due_date ? <>{dot(it.due_date)} <span className="sub">(최근 검사일 + 5년, 당일까지 사용)</span></> : "계산 불가 — 검사일 없음"}</dd>
                    {ddayRow}
                    <dt>출처</dt><dd><Src it={it} /></dd>
                  </dl>
                  <div className="sect">
                    <h3>만료되는 실적의 검체 내역</h3>
                    <Table head={["재질", "부품", "색상"]} empty="검체 정보가 없습니다"
                      rows={(it.samples || []).map((s, i) => (
                        <tr key={i}><td>{s.material}</td><td>{s.part}</td><td>{s.color}</td></tr>
                      ))} />
                  </div>
                  <div className="sect">
                    <h3>이전 검사 이력</h3>
                    <Table head={["검사일", "정밀검사 코드", "실적접수번호", "재검사 마감일", "상태"]} empty="검사 이력이 없습니다"
                      rows={(d.inspections || []).map((x, i) => (
                        <tr key={x.id}>
                          <td className="nw" title={[x.source, x.file].filter(Boolean).join(" · ")}>
                            {dot(x.date)}
                            {i === 0 && <><br /><span className="tag" style={{ marginLeft: 0 }}>마감 계산에 사용</span></>}
                          </td>
                          <td className="mono">{x.icode || "-"}</td>
                          <td className="mono">{x.no}</td>
                          <td className="nw">{dot(x.due_date)}</td>
                          <td>{x.status}</td>
                        </tr>
                      ))} />
                  </div>
                  <div className="d-actions">
                    <button className="btn primary" id="recBtn" onClick={() => onRecord(kind, it)}>재검사 기록 (새 실적)</button>
                  </div>
                </>
              )}
            </>
          )}
        </div>
      </aside>
      <div className={`drawer-bg${open ? " open" : ""}`} id="drawerBg" onClick={onClose} />
    </>
  );
}
