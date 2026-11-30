// lib/text/registry.ts — 화면 문구와 표시 함수(글자 바꾸기만, 계산은 서버)
import type { Criteria, Item, Judge, Kind, Priority } from "@/lib/api/registry";

export const SHIPPER: Record<string, string> = { A: "A사", B: "B사" };
export const SHIPPER_OPTIONS = [
  { value: "", label: "선택 안 함" },
  { value: "A", label: "A사(가전)" },
  { value: "B", label: "B사(주방용품)" },
];

export const dot = (s?: string | null) => (s ? s.slice(0, 10).replaceAll("-", ".") : "-");
export const dtime = (s?: string | null) => (s ? `${dot(s)} ${s.slice(11, 16)}` : "-");
export const ddayText = (n?: number | null) =>
  n == null ? "-" : n === 0 ? "D-0 (오늘 마감)" : n > 0 ? `D-${n}` : `D+${-n}`;

export const LABELS: Record<Priority, { icon: string; text: string; cls: string; tip: string }> = {
  urgent: { icon: "●", text: "긴급", cls: "lb-urgent", tip: "지금 처리를 시작해야 만료 전에 끝남 — 업소코드 10영업일 이내 · 실적 15영업일 이내" },
  caution: { icon: "▲", text: "주의", cls: "lb-caution", tip: "곧 긴급이 됨, 미리 준비 — 업소코드 11~20영업일 · 실적 16~30영업일" },
  need_check: { icon: "", text: "확인 필요", cls: "lb-check", tip: "등록일·승인일이 없어 남은 영업일을 셀 수 없음 — 서류를 올리거나 날짜를 넣으면 바뀜" },
  valid: { icon: "", text: "유효", cls: "lb-valid", tip: "업소코드 21영업일 이상 · 실적 31영업일 이상 남음" },
  expired: { icon: "", text: "만료", cls: "lb-check", tip: "만료일이 지남" },
};

export const KIND: Record<Kind, { tab: string; short: string; btn: string }> = {
  factory: { tab: "해외제조업소 (2년)", short: "해외제조업소", btn: "갱신" },
  record: { tab: "정밀검사 (5년)", short: "정밀검사", btn: "재검사" },
};

export const DEFAULT_CFG: Record<Kind, Criteria> = {
  factory: { years: 2, urgent: 10, caution: 20, process: "갱신 처리 3영업일" },
  record: { years: 5, urgent: 15, caution: 30, process: "정밀검사 10영업일" },
};

type WhyInput = Pick<Judge, "priority" | "bd_left"> & { kind: Kind; process: string };

/** 라벨 옆 근거 한 줄 — 단위는 영업일 */
export function why(it: WhyInput): string {
  if (it.priority === "need_check") return it.kind === "factory" ? "등록일 없음" : "승인일 없음";
  if (it.priority === "expired") return `만료 후 ${-(it.bd_left ?? 0)}영업일 경과`;
  if (it.bd_left === 0) return "남은 0영업일 · 오늘 만료";
  return it.priority === "valid" ? `남은 ${it.bd_left}영업일` : `남은 ${it.bd_left}영업일 · ${it.process}`;
}

export function tip(it: Item): string {
  const baseName = it.kind === "factory" ? "등록(갱신)일" : "승인일";
  return it.due_date
    ? `만료일 ${dot(it.due_date)} · ${baseName} ${dot(it.base_date)}(${it.base_source}) · ${why(it)}`
    : `${baseName} 없음 — 서류를 올리거나 상세에서 날짜를 넣으세요`;
}

export const T = {
  noShipper: "기업 설정에서 작업할 화주를 먼저 고르세요",
  crit: (c: Criteria) => `긴급 ≤${c.urgent} · 주의 ${c.urgent + 1}~${c.caution}영업일`,
  legendTip:
    "● 긴급  지금 처리를 시작해야 만료 전에 끝남 — 업소코드 10영업일 이내 · 실적 15영업일 이내\n▲ 주의  곧 긴급이 됨, 미리 준비 — 업소코드 11~20영업일 · 실적 16~30영업일\n확인 필요  등록일·승인일이 없어 계산 못 함\n유효  업소코드 21영업일 이상 · 실적 31영업일 이상 남음(3개월 전 구간에 나올 수 있음)\n※ 구간(1개월 이하 · 3개월 전)은 달력 기준, 라벨은 영업일 기준\n※ 남은 영업일 = 내일부터 만료일까지 주말·공휴일을 뺀 날 수\n※ 기준일은 등록된 수입신고서(등록·갱신일)·검사성적서(승인일)에서 오고, 마감일은 서버가 계산합니다",
};

export const UP = {
  import_decl: {
    name: "수입신고서", accept: [".pdf", ".xlsx", ".xls", ".json"], acceptText: "PDF · 엑셀 · 판독 JSON",
    reads: "제품·재질·해외제조업소 코드·검사 종류·등록(갱신)일", goes: "해외제조업소 탭", kind: "factory" as Kind,
    looks: /수입신고|신고필증|import/i,
  },
  test_report: {
    name: "검사성적서", accept: [".pdf", ".json"], acceptText: "PDF · 판독 JSON (수입식품정보마루에서 내려받은 파일)",
    reads: "실적접수번호·정밀검사 코드·업소코드·검체(재질·부품·색상)·신청일·승인일", goes: "정밀검사 탭", kind: "record" as Kind,
    looks: /성적서|시험|test.?report/i,
  },
} as const;
