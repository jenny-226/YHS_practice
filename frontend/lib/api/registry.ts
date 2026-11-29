// 백엔드(YHS_practice api.py) 연결 — 화면 컴포넌트는 fetch 대신 이 파일의 함수만 쓴다.

export type Kind = "factory" | "inspection";
export type Stage = number; // ALERT_MONTHS 값 (기본 3 | 1)

export interface NoticeRow {
  code: string;
  name: string;
  country: string;
  inspection_code: string | null; // 정밀검사 탭만
  base_date: string; // 최근 갱신일/검사일 (YYYY-MM-DD)
  base_source: "manual" | "api"; // "api" = 기록이 없어 공공 API 날짜를 쓴 것
  base_field: string | null;
  due_date: string;
  days_left: number;
  stage: Stage;
}

export interface NoticeStage {
  months: Stage;
  count: number;
  rows: NoticeRow[];
}

export interface NoticesResponse {
  kind: Kind;
  label: string;
  cycle_years: number;
  today: string;
  alert_months: Stage[]; // 큰 값부터, 예: [3, 1]
  synced_at: string | null;
  total: number; // 검색 전 그 탭 전체 건수
  stages: NoticeStage[];
}

export type CountsResponse = Record<Kind, Record<string, number>>;

export interface UpdateRecord {
  id: number;
  kind: Kind;
  factory_code: string;
  date: string;
  code: string | null;
  note: string;
  source: "manual" | "api";
  base_field: string | null;
  created_by: string | null;
  created_at: string;
}

export interface HistoryBlock {
  due_date: string | null;
  days_left: number | null;
  stage: Stage | null;
  records: UpdateRecord[]; // 최근 것부터
}

export interface HistoryResponse {
  factory: { code: string; name: string; country: string; closed: boolean };
  renewal: HistoryBlock;
  inspection: HistoryBlock;
}

export interface PreviewResponse {
  due_date: string;
  days_left: number;
  stage: Stage | null;
}

export interface UpdateInput {
  kind: Kind;
  factory_code: string;
  date: string;
  code?: string;
  note?: string;
}

export interface UpdateResult {
  record: UpdateRecord;
  due_date: string;
  stage: Stage | null;
}

export interface SyncResult {
  total: number;
  closed: number;
  synced_at: string;
}

export class RegistryApiError extends Error {
  constructor(public code: string, message: string, public status: number) {
    super(message);
    this.name = "RegistryApiError";
  }
}

export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(API_BASE + path, {
      credentials: "include",
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    });
  } catch {
    throw new RegistryApiError("network", `백엔드(${API_BASE})에 연결할 수 없습니다`, 0);
  }
  if (!res.ok) {
    let body: { error?: { code?: string; message?: string } } | null = null;
    try {
      body = await res.json();
    } catch {
      /* 본문 없음 */
    }
    throw new RegistryApiError(
      body?.error?.code || `http_${res.status}`,
      body?.error?.message || `요청이 실패했습니다 (${res.status})`,
      res.status,
    );
  }
  return (await res.json()) as T;
}

function qs(params: Record<string, string | number | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

export function getNotices(kind: Kind, opts: { q?: string; stage?: Stage } = {}) {
  return request<NoticesResponse>(`/registry/notices${qs({ kind, q: opts.q, stage: opts.stage })}`);
}

export function getCounts() {
  return request<CountsResponse>("/registry/counts");
}

export function getHistory(code: string) {
  return request<HistoryResponse>(`/registry/history/${encodeURIComponent(code)}`);
}

export function getPreview(kind: Kind, date: string) {
  return request<PreviewResponse>(`/registry/preview${qs({ kind, date })}`);
}

export function postUpdate(input: UpdateInput, user?: string) {
  return request<UpdateResult>("/registry/updates", {
    method: "POST",
    body: JSON.stringify(input),
    headers: user ? { "X-User": user } : undefined,
  });
}

export function postSync() {
  return request<SyncResult>("/registry/sync", { method: "POST" });
}
