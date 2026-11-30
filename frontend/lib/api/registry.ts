// lib/api/registry.ts — 백엔드(YHS_practice api.py, /registry/v2) 연결. 화면은 이 함수들만 부른다.
// 마감일·남은 영업일·라벨·구간은 모두 서버가 계산한다. 화면은 계산하지 않는다.

export type Kind = "factory" | "record";
export type Priority = "urgent" | "caution" | "need_check" | "valid" | "expired";
export type DocKind = "import_decl" | "test_report";
export type DemoMode = "normal" | "slow" | "partial" | "backend_off";

export interface Criteria { years: number; urgent: number; caution: number; process: string }
export interface Sample { material: string; part: string; color: string }

export interface Judge {
  base_date: string | null;
  due_date: string | null;
  bd_left: number | null;
  days_left?: number | null;
  priority: Priority;
  window?: number | null;
}

export interface Item extends Judge {
  kind: Kind;
  id: string;
  shipper: string;
  code: string;
  name: string;
  country?: string;
  factory_code?: string;
  materials?: string;
  product?: string;
  samples?: Sample[];
  applied?: string | null;
  icode?: string | null;
  base_source: string | null;
  base_file: string | null;
  base_at: string | null;
  process: string;
  action?: string;
}

export interface Counts { urgent: number; caution: number; need_check: number; valid: number }
export interface Section { months: number; count: number; counts: Counts; items: Item[] }
export interface DueResponse {
  kind: Kind; today: string; criteria: Criteria; holidays_applied: boolean;
  total: number; counts: Counts; sections: Section[]; items: Item[];
}

export interface FactoryHistory { id: number; code: string; date: string; source: string; file: string | null; note: string; by: string | null; at: string }
export interface CodeChange { date: string; from: string; to: string; note: string }
export interface Inspection { id: number; no: string; date: string; icode: string | null; source: string; file: string | null; note: string; by: string | null; at: string; status: string; due_date: string }
export interface DetailResponse {
  item: Item;
  history?: FactoryHistory[];
  changes?: CodeChange[];
  superseded_by?: string | null;
  inspections?: Inspection[];
}

/** 등록 후보 한 줄 (판독 결과). 화면에서 날짜·실적번호를 고칠 수 있다. */
export interface CandRow extends Judge {
  code: string; name?: string; country?: string; product?: string; material?: string; check?: string;
  no?: string; icode?: string | null; samples?: Sample[]; materials?: string; applied?: string | null; date: string;
}
export interface UploadResponse { id: number; doc_kind: DocKind; file_name: string; rows: CandRow[] }
export interface RecentUpload { id: number; doc_kind: DocKind; shipper: string; file_name: string; size: number; status: string; at: string }
export interface ConfigResponse {
  today: string; criteria: Record<Kind, Criteria>; alert_months: number[];
  holidays_applied: boolean; demo: boolean; demo_mode: DemoMode;
}
export interface UpdateInput { kind: Kind; id: string; date: string; new_code?: string; icode?: string; note?: string }

export class ApiError extends Error {
  constructor(public code: string, message: string, public status = 0) {
    super(message);
    this.name = "ApiError";
  }
}

export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000").replace(/\/$/, "");

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/registry/v2${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init.headers || {}) },
    });
  } catch {
    throw new ApiError("network", `서버에 연결할 수 없습니다 (${API_BASE.replace(/^https?:\/\//, "")})`);
  }
  if (!res.ok) {
    let body: { error?: { code?: string; message?: string } } | null = null;
    try {
      body = await res.json();
    } catch {
      /* 본문 없음 */
    }
    throw new ApiError(body?.error?.code || `http_${res.status}`, body?.error?.message || `${res.status} ${res.statusText}`, res.status);
  }
  return (await res.json()) as T;
}

function qs(o: Record<string, string | number | null | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(o)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const t = p.toString();
  return t ? `?${t}` : "";
}

export const api = {
  getConfig: () => request<ConfigResponse>("/config"),
  // GET /registry/v2/due?kind=factory|record&shipper_id=&q=&within=1m
  getDue: (kind: Kind, o: { shipper: string; q?: string; within?: "1m" | null }) =>
    request<DueResponse>(`/due${qs({ kind, shipper_id: o.shipper, q: o.q, within: o.within })}`),
  getDetail: (kind: Kind, id: string) => request<DetailResponse>(`/detail/${kind}/${encodeURIComponent(id)}`),
  // 날짜를 넣으면 마감일·남은 영업일·라벨 미리보기
  getPreview: (kind: Kind, date: string) => request<Judge>(`/judge${qs({ kind, date })}`),
  postUpdate: (input: UpdateInput) => request<{ item: Item }>("/updates", { method: "POST", body: JSON.stringify(input) }),
  // 판독 JSON 은 내용을 함께 보낸다(PDF·엑셀 판독은 서버에 아직 없음)
  postUpload: async (docKind: DocKind, file: File, shipper: string) => {
    const content = /\.json$/i.test(file.name) ? await file.text() : null;
    return request<UploadResponse>("/uploads", {
      method: "POST",
      body: JSON.stringify({ doc_kind: docKind, shipper_id: shipper, file_name: file.name, size: file.size, content }),
    });
  },
  commitUpload: (id: number, rows: CandRow[]) =>
    request<{ rows: Item[] }>(`/uploads/${id}/commit`, { method: "POST", body: JSON.stringify({ rows }) }),
  cancelUpload: (id: number) => request<object>(`/uploads/${id}/cancel`, { method: "POST" }),
  getRecentUploads: (shipper: string) => request<RecentUpload[]>(`/uploads${qs({ shipper_id: shipper, limit: 5 })}`),
  setDemoMode: (mode: DemoMode) => request<{ mode: DemoMode }>("/demo/mode", { method: "POST", body: JSON.stringify({ mode }) }),
  resetDemo: () => request<{ ok: boolean }>("/demo/reset", { method: "POST" }),
};
