import type { ReactNode } from "react";
import type { Counts, Item, Section } from "@/lib/api/registry";
import Badge from "./Badge";
import ItemCard from "./ItemCard";

export function CountChips({ c }: { c: Counts }) {
  return (
    <>
      <Badge p="urgent" />
      <b>{c.urgent}</b>
      <Badge p="caution" />
      <b>{c.caution}</b>
      {!!c.need_check && (
        <>
          <Badge p="need_check" />
          <b>{c.need_check}</b>
        </>
      )}
      {!!c.valid && (
        <>
          <Badge p="valid" />
          <b>{c.valid}</b>
        </>
      )}
    </>
  );
}

/** 구간 1개: 3개월 전(주황) / 1개월 이하(빨강) — 탭 2와 홈이 같은 모양 */
export default function StageSection({ sec, emptyText, selected, fresh, onOpen, foot }: {
  sec: Section; emptyText?: string; selected?: string | null; fresh?: Set<string>; onOpen: (it: Item) => void; foot?: ReactNode;
}) {
  const title = sec.months === 1 ? "1개월 이하 · 마감 1개월 이내" : "3개월 전 · 마감 1~3개월 남음";
  return (
    <section className={`stage s${sec.months}`} aria-label={title}>
      <div className="stage-head">
        <span className="st-title">
          {title} · {sec.count}건
        </span>
        <span className="st-counts">
          <CountChips c={sec.counts} />
        </span>
      </div>
      <div className="stage-body">
        {sec.items.length ? (
          sec.items.map((it) => (
            <ItemCard key={it.id} it={it} selected={selected === it.id} fresh={fresh?.has(it.id)} onOpen={onOpen} />
          ))
        ) : (
          <div className="empty">
            {emptyText || (sec.months === 1 ? "1개월 안에 마감되는 항목이 없습니다" : "1~3개월 안에 마감되는 항목이 없습니다")}
          </div>
        )}
      </div>
      {foot}
    </section>
  );
}
