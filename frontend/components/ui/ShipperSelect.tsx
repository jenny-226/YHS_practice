"use client";

import { SHIPPER_OPTIONS } from "@/lib/text/registry";
import { useApp } from "./AppProvider";

export default function ShipperSelect({ id }: { id: string }) {
  const { shipper, setShipper } = useApp();
  return (
    <select id={id} aria-label="작업 화주" value={shipper} onChange={(e) => setShipper(e.target.value)}>
      {SHIPPER_OPTIONS.map((o) => (
        <option key={o.value} value={o.value}>
          {o.label}
        </option>
      ))}
    </select>
  );
}
