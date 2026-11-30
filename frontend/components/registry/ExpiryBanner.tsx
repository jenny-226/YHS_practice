"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, type DueResponse, type Kind } from "@/lib/api/registry";
import { dot, KIND } from "@/lib/text/registry";
import { useApp } from "@/components/ui/AppProvider";
import StageSection from "./StageSection";

type Res = PromiseSettledResult<DueResponse>;
const OPEN_KEY = "dl_home_expiry_open";
const readOpen = () => {
  try {
    return localStorage.getItem(OPEN_KEY) !== "0";
  } catch {
    return true;
  }
};

/** 홈 — ExpiryBanner: 탭 2와 같은 리스트, 1개월 이하 구간만. 해외제조업소 · 정밀검사 두 열 */
export default function ExpiryBanner() {
  const { shipper, setCriteria, reloadKey } = useApp();
  const router = useRouter();
  const [res, setRes] = useState<{ factory: Res; record: Res } | null>(null);
  const [open, setOpen] = useState(true);
  const go = (q: Record<string, string>) => router.push(`/registry/?${new URLSearchParams(q)}`);

  const load = useCallback(async () => {
    setRes(null);
    const [f, r] = await Promise.allSettled([
      api.getDue("factory", { shipper, within: "1m" }),
      api.getDue("record", { shipper, within: "1m" }),
    ]);
    if (f.status === "fulfilled") setCriteria("factory", f.value.criteria, f.value.today);
    if (r.status === "fulfilled") setCriteria("record", r.value.criteria, r.value.today);
    setRes({ factory: f, record: r });
  }, [shipper, setCriteria]);

  useEffect(() => setOpen(readOpen()), []);
  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  function toggle() {
    const v = !open;
    setOpen(v);
    try {
      localStorage.setItem(OPEN_KEY, v ? "1" : "0");
    } catch {
      /* 저장 못 해도 동작 */
    }
  }

  if (!res) {
    return (
      <section className="banner" id="banner" aria-label="만료 알림">
        <div className="alert-line">
          <div className="skel" style={{ width: 340, maxWidth: "60%" }} />
        </div>
        <div className="hcols">
          <div className="skel" style={{ height: 160 }} />
          <div className="skel" style={{ height: 160 }} />
        </div>
      </section>
    );
  }
  const { factory: f, record: r } = res;
  const ok = (x: Res): x is PromiseFulfilledResult<DueResponse> => x.status === "fulfilled";
  if (!ok(f) && !ok(r)) {
    return (
      <section className="banner" id="banner" aria-label="만료 알림">
        <div className="alert-line">
          <span className="msg hot">만료 정보를 불러오지 못함</span>
          <button className="btn sm" onClick={() => void load()}>다시 시도</button>
        </div>
      </section>
    );
  }
  const got = [f, r].filter(ok).map((x) => x.value);
  const today = got[0].today;
  if (got.length === 2 && got.every((d) => d.total === 0)) {
    return (
      <section className="banner" id="banner" aria-label="만료 알림">
        <div className="alert-line">
          <span className="msg" style={{ fontWeight: 600 }}>
            등록된 해외제조업소·실적이 없습니다 —{" "}
            <button className="linkbtn" onClick={() => router.push("/registry/")}>탭 2에서 서류 올리기</button>
          </span>
        </div>
      </section>
    );
  }
  const a = ok(f) ? f.value.items.length : 0;
  const b = ok(r) ? r.value.items.length : 0;
  const n = a + b;
  const partial = !ok(f) || !ok(r);
  if (n === 0 && !partial) {
    return (
      <section className="banner" id="banner" aria-label="만료 알림">
        <div className="alert-line">
          <span className="msg" style={{ fontWeight: 600 }}>1개월 안에 업데이트할 해외제조업소·정밀검사 없음</span>
          <span className="meta">기준일 {dot(today)}</span>
        </div>
      </section>
    );
  }
  return (
    <section className="banner" id="banner" aria-label="만료 알림">
      <div className="alert-line">
        <button className="msg hot" id="bMsg" onClick={() => go({ tab: b > a ? "record" : "factory" })}>
          🔔 가장 급하게 업데이트할 항목 {n}건 남음 — 해외제조업소 {a} · 정밀검사 {b}
          {partial ? " (일부만 표시)" : ""}
        </button>
        <span className="meta">
          마감 1개월 이내 · 기준일 {dot(today)}{" "}
          <button className="btn sm" id="bToggle" aria-expanded={open} title={open ? "접기" : "펼치기"} onClick={toggle}>
            {open ? "▾ 접기" : "▸ 펼치기"}
          </button>
        </span>
      </div>
      {open && (
        <div className="hcols">
          {(["factory", "record"] as Kind[]).map((k) => {
            const x = k === "factory" ? f : r;
            return (
              <div className={`hcol k-${k}`} key={k}>
                <div className="hcol-title">
                  <h3>{KIND[k].tab}</h3>
                  <button className="linkbtn" onClick={() => go({ tab: k })}>탭 2에서 보기 →</button>
                </div>
                {ok(x) ? (
                  <StageSection sec={x.value.sections[0]} emptyText="1개월 안 마감 없음"
                    onOpen={(it) => go({ tab: it.kind, code: it.id })} />
                ) : (
                  <div className="notice err">
                    불러오지 못함 <button className="btn sm" onClick={() => void load()}>다시 시도</button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
