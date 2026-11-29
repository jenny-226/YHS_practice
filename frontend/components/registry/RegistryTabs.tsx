"use client";

import type { CountsResponse, Kind } from "@/lib/api/registry";
import { KIND_CYCLE, KIND_LABEL } from "@/lib/text/registry";

const KINDS: Kind[] = ["factory", "inspection"];

export default function RegistryTabs({
  value,
  counts,
  nearest,
  onChange,
}: {
  value: Kind;
  counts: CountsResponse | null;
  nearest: number; // 가장 가까운 단계(1개월)
  onChange: (k: Kind) => void;
}) {
  return (
    <div className="subtabs" role="tablist" aria-label="하위 탭">
      {KINDS.map((k) => {
        const c = counts?.[k];
        const total = c ? Object.values(c).reduce((a, b) => a + b, 0) : null;
        const hasUrgent = !!c && (c[String(nearest)] ?? 0) > 0;
        return (
          <button
            key={k}
            id={`tab-${k}`}
            role="tab"
            type="button"
            className="subtab"
            aria-selected={value === k}
            aria-controls="registry-panel"
            onClick={() => onChange(k)}
          >
            {KIND_LABEL[k]} ({KIND_CYCLE[k]})
            <span className="count-pill" aria-label={total === null ? undefined : `${total}건`}>
              {hasUrgent && <span className="dot-urgent" aria-hidden="true" />}
              {total ?? "–"}
            </span>
          </button>
        );
      })}
    </div>
  );
}
