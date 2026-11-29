"use client";

import { useEffect, useState } from "react";
import { dotTime } from "@/lib/format";
import { T } from "@/lib/text/registry";

export default function RegistryToolbar({
  q,
  onSearch,
  syncedAt,
  syncing,
  onSync,
}: {
  q: string;
  onSearch: (q: string) => void;
  syncedAt: string | null | undefined;
  syncing: boolean;
  onSync: () => void;
}) {
  const [text, setText] = useState(q);
  useEffect(() => setText(q), [q]);
  useEffect(() => {
    if (text === q) return;
    const t = setTimeout(() => onSearch(text.trim()), 300);
    return () => clearTimeout(t);
  }, [text, q, onSearch]);

  return (
    <div className="toolbar">
      <div className="search">
        <label htmlFor="registry-search" className="muted small" style={{ position: "absolute", left: -9999 }}>
          {T.searchPlaceholder}
        </label>
        <input
          id="registry-search"
          className="input"
          type="search"
          placeholder={`🔍 ${T.searchPlaceholder}`}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </div>
      <div className="sync">
        {syncedAt && <span className="muted small">업소 정보 {dotTime(syncedAt)} 기준</span>}
        <button type="button" className="btn" onClick={onSync} disabled={syncing}>
          {syncing ? T.syncing : T.sync}
        </button>
      </div>
    </div>
  );
}
