import type { Item } from "@/lib/api/registry";
import { SHIPPER, tip, why } from "@/lib/text/registry";
import Badge from "./Badge";

/** 공통 카드 — 맨 위 라벨 + 근거, 아래 화주 · 코드 / 업소명 / (실적) 재질 */
export default function ItemCard({ it, selected, fresh, onOpen }: {
  it: Item; selected?: boolean; fresh?: boolean; onOpen: (it: Item) => void;
}) {
  return (
    <button className={`item${selected ? " sel" : ""}${fresh ? " fresh" : ""}`} data-kind={it.kind} data-id={it.id}
      title={tip(it)} onClick={() => onOpen(it)}>
      <span className="top">
        <Badge p={it.priority} />
        <span className="why">{why(it)}</span>
      </span>
      <span className="who">
        <b>{SHIPPER[it.shipper] || "-"}</b> · <span className="mono">{it.code}</span>
      </span>
      <span className="fac">{it.name}</span>
      {it.kind === "record" && <span className="mat">{it.materials}</span>}
    </button>
  );
}
