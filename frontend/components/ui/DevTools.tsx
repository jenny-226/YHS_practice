"use client";

import { useEffect, useState } from "react";
import { api, type DemoMode } from "@/lib/api/registry";
import { dot } from "@/lib/text/registry";
import { useApp } from "./AppProvider";

/** 프로토타입 도구 — 백엔드 상태는 서버가 실제로 그렇게 응답하도록 바꾼다. 시연 모드(REGISTRY_DEMO≠0)일 때만 보인다 */
export default function DevTools() {
  const { config, toast, reload } = useApp();
  const [mode, setMode] = useState<DemoMode>("normal");
  useEffect(() => {
    if (config?.demo_mode) setMode(config.demo_mode);
  }, [config]);
  if (!config?.demo) return null;

  async function change(m: DemoMode) {
    try {
      await api.setDemoMode(m);
      setMode(m);
      reload();
    } catch (e) {
      toast((e as Error).message, true);
      setMode("normal");
    }
  }
  async function reset() {
    try {
      await api.resetDemo();
      setMode("normal");
      reload();
      toast("가상 데이터를 처음 상태로 되돌렸습니다");
    } catch (e) {
      toast((e as Error).message, true);
    }
  }
  return (
    <div className="devtools">
      <strong>프로토타입 도구</strong> 백엔드 상태:
      <select id="devState" value={mode} onChange={(e) => void change(e.target.value as DemoMode)} aria-label="백엔드 상태">
        <option value="normal">정상</option>
        <option value="slow">느린 응답(로딩 보기)</option>
        <option value="partial">정밀검사 실적 응답만 실패</option>
        <option value="backend_off">백엔드 꺼짐</option>
      </select>
      <button className="btn sm" id="devReset" onClick={() => void reset()}>
        가상 데이터 처음으로
      </button>
      <span className="muted">
        · 기준일 {dot(config.today)} · 공휴일 {config.holidays_applied ? "반영" : "미반영(주말만 제외)"}
      </span>
    </div>
  );
}
