import type { Priority } from "@/lib/api/registry";
import { LABELS } from "@/lib/text/registry";

/** 라벨 — 값은 백엔드 priority. 모르는 값이면 추측하지 않고 확인 필요 */
export default function Badge({ p }: { p: Priority | string }) {
  const known = (LABELS as Record<string, (typeof LABELS)[Priority]>)[p];
  const l = known || LABELS.need_check;
  return (
    <span className={`lb ${l.cls}`} title={known ? l.tip : "라벨 정보 없음"}>
      {l.icon && (
        <span className="ic" aria-hidden="true">
          {l.icon}
        </span>
      )}
      {l.text}
    </span>
  );
}
