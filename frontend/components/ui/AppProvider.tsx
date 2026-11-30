"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, type ConfigResponse, type Criteria, type Kind } from "@/lib/api/registry";
import { DEFAULT_CFG } from "@/lib/text/registry";

interface AppState {
  shipper: string;
  setShipper: (s: string) => void;
  config: ConfigResponse | null;
  today: string;
  cfg: Record<Kind, Criteria>;
  setCriteria: (k: Kind, c: Criteria, today: string) => void;
  toast: (msg: string, err?: boolean) => void;
  /** 백엔드 상태를 바꾸거나 되돌린 뒤 화면이 다시 불러오게 하는 숫자 */
  reloadKey: number;
  reload: () => void;
}

const Ctx = createContext<AppState | null>(null);
export const useApp = () => {
  const v = useContext(Ctx);
  if (!v) throw new Error("AppProvider 안에서 써야 합니다");
  return v;
};

const localToday = () => {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
};

export default function AppProvider({ children }: { children: ReactNode }) {
  const [shipper, setShipper] = useState("A");
  const [config, setConfig] = useState<ConfigResponse | null>(null);
  const [today, setToday] = useState(localToday);
  const [cfg, setCfg] = useState<Record<Kind, Criteria>>(DEFAULT_CFG);
  const [reloadKey, setReloadKey] = useState(0);
  const [t, setT] = useState<{ msg: string; err: boolean; show: boolean }>({ msg: "", err: false, show: false });
  const timer = useRef<ReturnType<typeof setTimeout>>();

  useEffect(() => {
    api.getConfig().then((c) => {
      setConfig(c);
      setToday(c.today);
      setCfg(c.criteria);
    }).catch(() => {});
  }, []);

  const toast = useCallback((msg: string, err = false) => {
    setT({ msg, err, show: true });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setT((x) => ({ ...x, show: false })), 3200);
  }, []);
  const setCriteria = useCallback((k: Kind, c: Criteria, d: string) => {
    setCfg((x) => ({ ...x, [k]: c }));
    setToday(d);
  }, []);
  const reload = useCallback(() => setReloadKey((n) => n + 1), []);

  return (
    <Ctx.Provider value={{ shipper, setShipper, config, today, cfg, setCriteria, toast, reloadKey, reload }}>
      {children}
      <div className={`toast${t.show ? " show" : ""}${t.err ? " err" : ""}`} role="status" aria-live="polite">
        {t.msg}
      </div>
    </Ctx.Provider>
  );
}
