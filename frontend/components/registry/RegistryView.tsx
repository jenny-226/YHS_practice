"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api, type DueResponse, type Item, type Kind } from "@/lib/api/registry";
import { dot, KIND, T } from "@/lib/text/registry";
import { useApp } from "@/components/ui/AppProvider";
import ShipperSelect from "@/components/ui/ShipperSelect";
import Badge from "./Badge";
import DetailDrawer from "./DetailDrawer";
import RecordDialog from "./RecordDialog";
import StageSection from "./StageSection";
import UploadDialog from "./UploadDialog";

const KINDS: Kind[] = ["factory", "record"];

/** 탭 2 — PageHeader(화주 선택 + [서류 올리기]) → 하위 탭 → 검색·범례 → 3개월 전 · 1개월 이하 두 구간(카드) */
export default function RegistryView() {
  const sp = useSearchParams();
  const router = useRouter();
  const { shipper, cfg, setCriteria, toast, reloadKey } = useApp();
  const tab: Kind = sp.get("tab") === "record" ? "record" : "factory";
  const q = sp.get("q") || "";
  const code = sp.get("code");

  const [data, setData] = useState<Record<Kind, DueResponse | null>>({ factory: null, record: null });
  const [err, setErr] = useState<Record<Kind, Error | null>>({ factory: null, record: null });
  const [qText, setQText] = useState(q);
  const [fresh, setFresh] = useState<Set<string>>(new Set());
  const [dialog, setDialog] = useState<{ kind: Kind; it: Item } | null>(null);
  const [upOpen, setUpOpen] = useState(false);
  const [detailKey, setDetailKey] = useState(0);

  const go = useCallback((p: Record<string, string | null | undefined>) => {
    const s = new URLSearchParams(Object.entries(p).filter(([, v]) => v) as [string, string][]).toString();
    router.replace(`/registry/${s ? `?${s}` : ""}`, { scroll: false });
  }, [router]);

  useEffect(() => setQText(q), [q]);
  useEffect(() => setData({ factory: null, record: null }), [shipper]);

  const load = useCallback(async () => {
    if (!shipper) return;
    const res = await Promise.allSettled(KINDS.map((k) => api.getDue(k, { shipper, q })));
    res.forEach((r, i) => {
      const k = KINDS[i];
      if (r.status === "fulfilled") {
        setData((d) => ({ ...d, [k]: r.value }));
        setErr((e) => ({ ...e, [k]: null }));
        setCriteria(k, r.value.criteria, r.value.today);
      } else setErr((e) => ({ ...e, [k]: r.reason as Error }));   // 이미 보이던 카드는 남김
    });
  }, [shipper, q, setCriteria]);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  const markFresh = (ids: string[]) => {
    setFresh(new Set(ids));
    setTimeout(() => setFresh(new Set()), 3000);
  };

  const d = data[tab];
  const e = err[tab];
  const c = d?.criteria || cfg[tab];
  const tabBtn = (t: Kind) => {
    const x = data[t];
    const hot = !!x && (x.sections.find((s) => s.months === 1)?.counts.urgent || 0) > 0;
    return (
      <button key={t} className="subtab" role="tab" aria-selected={tab === t} data-tab={t}
        onClick={() => { if (tab !== t) go({ tab: t, q }); }}>
        {KIND[t].tab}
        <span className="num">{hot && <span className="dot" aria-hidden="true" />}{x ? x.items.length : "…"}</span>
      </button>
    );
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1>해외제조업소 · 정밀검사 업데이트</h1>
          <p>마감 3개월 전부터 미리 챙기고, 1개월 이하로 남은 것은 바로 처리합니다 — 기준일은 등록된 수입신고서·검사성적서에서 옵니다</p>
        </div>
        <div className="head-actions">
          <label className="shipper">화주 <ShipperSelect id="regShipper" /></label>
          <button className="btn primary" id="upBtn" disabled={!shipper} onClick={() => setUpOpen(true)}>📄 서류 올리기</button>
        </div>
      </div>
      {!shipper ? (
        <div className="notice info">
          {T.noShipper} <button className="btn sm" onClick={() => toast("기업 설정 화면(/settings)으로 이동합니다")}>기업 설정에서 화주 고르기</button>
        </div>
      ) : (
        <div id="regBody">
          <div className="subtabs" role="tablist">{KINDS.map(tabBtn)}</div>
          <div className="toolbar" style={{ marginTop: 14 }}>
            <form className="search" onSubmit={(ev) => { ev.preventDefault(); go({ tab, q: qText.trim() }); }}>
              <input id="q" type="search" aria-label="검색" value={qText} onChange={(ev) => setQText(ev.target.value)}
                placeholder={`🔍 ${tab === "factory" ? "업소코드·업소명" : "실적번호·업소명·재질"} 검색`} />
              <button className="btn" type="submit">검색</button>
              {q && <button className="btn" type="button" onClick={() => go({ tab })}>검색 지우기</button>}
            </form>
            <span className="chips">
              <span className="muted">라벨(영업일): {T.crit(c)}</span>
              <Badge p="urgent" /><Badge p="caution" /><Badge p="need_check" /><Badge p="valid" />
              <span className="info-i" title={T.legendTip} tabIndex={0} aria-label="라벨 설명">i</span>
            </span>
          </div>
          {d && (
            <div className="legend" style={{ marginTop: 14 }}>
              기준일 {dot(d.today)} · 구간은 만료일까지 달력 기준(1개월 이하 · 3개월 전), 라벨은 남은 영업일 기준입니다. 두 구간은 겹치지 않습니다.
              마감이 1개월 안으로 들어오면 3개월 전 구간에서 1개월 이하 구간으로 옮겨집니다. 등록일·승인일이 없는 항목은 1개월 이하 맨 아래에 확인 필요로 둡니다.
            </div>
          )}
          <div style={{ display: "grid", gap: 14, marginTop: 14 }}>
            {e && (
              <div className="notice err">
                목록을 불러오지 못했습니다 · {e.message} <button className="btn sm" onClick={() => void load()}>다시 시도</button>
              </div>
            )}
            {d && q && d.items.length === 0 && (
              <div className="notice info">
                &apos;{q}&apos;에 맞는 항목이 없습니다 <button className="btn sm" onClick={() => go({ tab })}>검색 지우기</button>
              </div>
            )}
            <div className="stages">
              {!d
                ? [0, 1].map((i) => (
                    <section className="stage" key={i}>
                      <div className="stage-body"><div className="skel" style={{ height: 86 }} /><div className="skel" style={{ height: 86 }} /></div>
                    </section>
                  ))
                : d.sections.map((sec) => (
                    <StageSection key={sec.months} sec={sec} selected={code} fresh={fresh}
                      onOpen={(it) => go({ tab: it.kind, q, code: it.id })} />
                  ))}
            </div>
          </div>
        </div>
      )}

      <DetailDrawer kind={tab} id={shipper ? code : null} reloadKey={detailKey}
        onClose={() => go({ tab, q })} onRecord={(k, it) => setDialog({ kind: k, it })} />
      <RecordDialog target={dialog} onClose={() => setDialog(null)}
        onSaved={(it) => {
          setDialog(null);
          markFresh([it.id]);
          void load();
          if (it.id !== code) go({ tab, q, code: it.id });
          else setDetailKey((n) => n + 1);
        }} />
      <UploadDialog open={upOpen} onClose={() => setUpOpen(false)}
        onView={(k, id) => go({ tab: k, code: id })}
        onCommitted={(k, rows) => {
          markFresh(rows.map((r) => r.id));
          if (tab !== k) go({ tab: k });
          else void load();
        }} />
    </>
  );
}
