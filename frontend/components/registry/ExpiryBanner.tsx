"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import Card from "@/components/ui/Card";
import { getNotices, RegistryApiError, type Kind, type NoticesResponse } from "@/lib/api/registry";
import { dot } from "@/lib/format";
import { KIND_CYCLE, KIND_LABEL, T } from "@/lib/text/registry";
import BannerCard from "./BannerCard";

const KINDS: Kind[] = ["factory", "inspection"];
const NEAREST = 1; // 1개월 이하 구간
const OPEN_KEY = "dl_home_expiry_open";

type Result = { ok: true; data: NoticesResponse } | { ok: false; error: RegistryApiError };

function readOpen(): boolean {
  try {
    return localStorage.getItem(OPEN_KEY) !== "0";
  } catch {
    return true;
  }
}

export default function ExpiryBanner({ refreshKey = 0 }: { refreshKey?: number }) {
  const [res, setRes] = useState<Record<Kind, Result> | null>(null);
  const [open, setOpen] = useState(true);

  const load = useCallback(async () => {
    setRes(null);
    const settled = await Promise.allSettled(KINDS.map((k) => getNotices(k, { stage: NEAREST })));
    const out = {} as Record<Kind, Result>;
    settled.forEach((s, i) => {
      out[KINDS[i]] =
        s.status === "fulfilled"
          ? { ok: true, data: s.value }
          : {
              ok: false,
              error:
                s.reason instanceof RegistryApiError ? s.reason : new RegistryApiError("unknown", String(s.reason), 0),
            };
    });
    setRes(out);
  }, []);

  useEffect(() => {
    setOpen(readOpen());
  }, []);
  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  function toggle() {
    setOpen((v) => {
      try {
        localStorage.setItem(OPEN_KEY, v ? "0" : "1");
      } catch {
        /* 무시 */
      }
      return !v;
    });
  }

  if (!res) {
    return (
      <Card className="banner" aria-busy="true">
        <div className="skeleton" style={{ height: 22, width: "60%" }} />
        <div className="banner-cols">
          <div className="skeleton" style={{ height: 120 }} />
          <div className="skeleton" style={{ height: 120 }} />
        </div>
      </Card>
    );
  }

  const okList = KINDS.filter((k) => res[k].ok);
  if (okList.length === 0) {
    const e = (res.factory as { error: RegistryApiError }).error;
    return (
      <Card className="banner">
        <div className="error-box" role="alert" style={{ margin: 0 }}>
          <div>
            <strong>{e.code === "not_configured" ? T.notConfigured : "만료 정보를 불러오지 못함"}</strong>
            <div className="small">{e.message}</div>
          </div>
          <button type="button" className="btn btn-sm" onClick={() => void load()}>
            {T.retry}
          </button>
        </div>
      </Card>
    );
  }

  const data = (k: Kind) => (res[k].ok ? (res[k] as { data: NoticesResponse }).data : null);
  const first = data(okList[0])!;
  if (first.synced_at === null) {
    return (
      <Card className="banner">
        <span className="muted">
          {T.noSync} — <Link href="/registry/">탭 2에서 {T.syncFirst}</Link>
        </span>
      </Card>
    );
  }

  const count = (k: Kind) => data(k)?.stages[0]?.count ?? 0;
  const a = count("factory");
  const b = count("inspection");
  const n = a + b;
  const partial = okList.length < KINDS.length;
  const target: Kind = b > a ? "inspection" : "factory";

  return (
    <Card className="banner" aria-label="만료 알림">
      <div className="banner-alert">
        {n > 0 ? (
          <Link className="msg" href={`/registry/?tab=${target}`}>
            🔔 가장 급하게 업데이트할 항목 {n}건 남음 — 해외제조업소 {a} · 정밀검사 {b}
            {partial && " (일부만 표시)"}
          </Link>
        ) : (
          <span className="msg calm">
            1개월 안에 업데이트할 해외제조업소·정밀검사 없음{partial && " (일부만 표시)"}
          </span>
        )}
        <span className="meta">
          <span className="muted small">마감 1개월 이내 · 기준일 {dot(first.today)}</span>
          {n > 0 && (
            <button type="button" className="btn btn-sm" onClick={toggle} aria-expanded={open}>
              {open ? "접기 ▴" : "펼치기 ▾"}
            </button>
          )}
        </span>
      </div>

      {n > 0 && open && (
        <div className="banner-cols">
          {KINDS.map((k) => {
            const r = res[k];
            return (
              <section className="bcol" key={k} aria-label={`${KIND_LABEL[k]} 1개월 이하`}>
                <div className="bcol-head">
                  <h3>
                    {KIND_LABEL[k]} ({KIND_CYCLE[k]}) — 1개월 이하
                  </h3>
                  <strong className="num">{r.ok ? `${count(k)}건` : ""}</strong>
                </div>
                <div className="bcol-list">
                  {!r.ok ? (
                    <div className="small">
                      불러오지 못함{" "}
                      <button type="button" className="btn btn-sm" onClick={() => void load()}>
                        {T.retry}
                      </button>
                    </div>
                  ) : count(k) === 0 ? (
                    <div className="muted small">1개월 안 마감 없음</div>
                  ) : (
                    r.data.stages[0].rows.map((row) => <BannerCard key={row.code} kind={k} row={row} />)
                  )}
                </div>
                <div className="bcol-foot">
                  <Link className="small" href={`/registry/?tab=${k}`}>
                    탭 2 {KIND_LABEL[k]} →
                  </Link>
                </div>
              </section>
            );
          })}
        </div>
      )}
    </Card>
  );
}
