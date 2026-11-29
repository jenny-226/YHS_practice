// 표시용 글자 바꾸기만 한다(날짜·D-day 계산은 백엔드).

/** "2026-12-15" → "2026.12.15" */
export function dot(iso: string | null | undefined): string {
  if (!iso) return "-";
  return iso.slice(0, 10).replaceAll("-", ".");
}

/** "2026-11-29T09:10:00" → "2026.11.29 09:10" */
export function dotTime(iso: string | null | undefined): string {
  if (!iso) return "-";
  const [d, t = ""] = iso.split("T");
  return `${dot(d)} ${t.slice(0, 5)}`.trim();
}

/** 16 → "D-16", 0 → "D-0", -3 → "D+3" */
export function dday(n: number | null | undefined): string {
  if (n === null || n === undefined) return "-";
  return n >= 0 ? `D-${n}` : `D+${-n}`;
}
