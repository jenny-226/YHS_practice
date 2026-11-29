// 화면 문구 — 한곳에서 고친다.
import type { Kind } from "@/lib/api/registry";

export const KIND_LABEL: Record<Kind, string> = { factory: "해외제조업소", inspection: "정밀검사" };
export const KIND_CYCLE: Record<Kind, string> = { factory: "2년", inspection: "5년" };
export const RECORD_BUTTON: Record<Kind, string> = { factory: "갱신 기록", inspection: "검사 기록" };
export const BASE_DATE_LABEL: Record<Kind, string> = { factory: "최근 갱신일", inspection: "최근 검사일" };
export const DATE_INPUT_LABEL: Record<Kind, string> = { factory: "갱신일", inspection: "검사일" };
export const HISTORY_TITLE: Record<Kind, string> = {
  factory: "해외제조업소 갱신 이력 (2년)",
  inspection: "정밀검사 이력 (5년)",
};

export const T = {
  pageTitle: "해외제조업소 · 정밀검사 업데이트",
  pageDesc: "마감 3개월 전부터 미리 챙기고, 1개월 이하로 남은 것은 바로 처리합니다",
  overlapNote: "두 구간은 겹치지 않습니다. 1개월 이하로 들어오면 3개월 전 구간에서 1개월 이하 구간으로 옮겨집니다.",
  searchPlaceholder: "업소코드·업소명 검색",
  sync: "업소 정보 새로고침",
  syncFirst: "업소 정보 받기",
  syncing: "업소 정보를 받는 중…",
  noSync: "업소 정보가 아직 없습니다",
  noSyncDesc: "공공 API에서 해외제조업소 목록을 먼저 받아 오세요.",
  loadError: "목록을 불러오지 못했습니다",
  retry: "다시 시도",
  notConfigured: "공공데이터포털 인증키가 설정되지 않았습니다",
  notConfiguredDesc: "백엔드 .env 의 DATA_GO_KR_SERVICE_KEY 를 넣거나, 시연은 REGISTRY_SYNC_FILE 을 지정하세요.",
  clearSearch: "검색 지우기",
} as const;

export function stageTitle(months: number, isNearest: boolean): string {
  return isNearest ? `${months}개월 이하` : `${months}개월 전`;
}

export function stageSub(months: number, nextMonths: number | undefined, isNearest: boolean): string {
  if (isNearest) return `마감 ${months}개월 이내`;
  return `마감 ${nextMonths ?? 0}~${months}개월 남음`;
}

export function stageEmpty(months: number): string {
  return `${months}개월 안에 마감되는 업소가 없습니다`;
}

export function savedToast(kind: Kind, code: string, due: string): string {
  return `${code} ${kind === "factory" ? "갱신" : "검사"} 기록을 저장했습니다 · 다음 마감일 ${due}`;
}
