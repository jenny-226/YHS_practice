"use client";

import { useEffect } from "react";

export interface ToastMsg {
  id: number;
  text: string;
  tone?: "info" | "error";
}

export default function Toast({ msg, onDone }: { msg: ToastMsg | null; onDone: () => void }) {
  useEffect(() => {
    if (!msg) return;
    const t = setTimeout(onDone, 4000);
    return () => clearTimeout(t);
  }, [msg, onDone]);
  if (!msg) return null;
  return (
    <div className={`toast ${msg.tone === "error" ? "error" : ""}`} role="status" aria-live="polite">
      {msg.text}
    </div>
  );
}
