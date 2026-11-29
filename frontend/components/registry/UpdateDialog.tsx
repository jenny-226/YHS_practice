"use client";

import { useEffect, useRef, useState } from "react";
import Card from "@/components/ui/Card";
import {
  getPreview,
  postUpdate,
  RegistryApiError,
  type Kind,
  type PreviewResponse,
  type UpdateResult,
} from "@/lib/api/registry";
import { dday, dot } from "@/lib/format";
import { DATE_INPUT_LABEL, KIND_LABEL, RECORD_BUTTON } from "@/lib/text/registry";

export interface RecordTarget {
  code: string;
  name: string;
  latestDate: string | null; // 지금 기준이 되는 최근 기록 날짜
}

const USER_KEY = "yhs_registry_user";

function readUser(): string {
  try {
    return localStorage.getItem(USER_KEY) || "";
  } catch {
    return "";
  }
}

function writeUser(v: string) {
  try {
    localStorage.setItem(USER_KEY, v);
  } catch {
    /* 저장 못 해도 동작에는 문제없음 */
  }
}

export default function UpdateDialog({
  kind,
  target,
  today,
  onClose,
  onSaved,
}: {
  kind: Kind;
  target: RecordTarget;
  today: string;
  onClose: () => void;
  onSaved: (res: UpdateResult) => void;
}) {
  const [date, setDate] = useState(today);
  const [code, setCode] = useState("");
  const [note, setNote] = useState("");
  const [user, setUser] = useState("");
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [errors, setErrors] = useState<{ date?: string; code?: string; form?: string }>({});
  const [saving, setSaving] = useState(false);
  const dateRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setUser(readUser());
    dateRef.current?.focus();
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    if (!date) {
      setPreview(null);
      return;
    }
    let alive = true;
    const t = setTimeout(() => {
      getPreview(kind, date)
        .then((p) => {
          if (!alive) return;
          setPreview(p);
          setErrors((e) => ({ ...e, date: undefined }));
        })
        .catch((err: unknown) => {
          if (!alive) return;
          setPreview(null);
          if (err instanceof RegistryApiError && err.code === "invalid_date") {
            setErrors((e) => ({ ...e, date: err.message }));
          }
        });
    }, 300);
    return () => {
      alive = false;
      clearTimeout(t);
    };
  }, [kind, date]);

  const olderThanLatest = !!target.latestDate && !!date && date < target.latestDate;

  async function save() {
    const next: typeof errors = {};
    if (!date) next.date = "날짜를 넣으세요";
    if (kind === "inspection" && !code.trim()) next.code = "정밀검사 코드를 넣으세요";
    setErrors(next);
    if (next.date || next.code) return;
    setSaving(true);
    try {
      const newCode = code.trim();
      const res = await postUpdate(
        {
          kind,
          factory_code: target.code,
          date,
          code: kind === "inspection" ? newCode : newCode && newCode !== target.code ? newCode : undefined,
          note: note.trim(),
        },
        user.trim() || undefined,
      );
      if (user.trim()) writeUser(user.trim());
      onSaved(res);
    } catch (err) {
      if (err instanceof RegistryApiError) {
        if (err.code === "invalid_date") setErrors({ date: err.message });
        else if (err.code === "code_required") setErrors({ code: err.message });
        else setErrors({ form: err.message });
      } else {
        setErrors({ form: "저장하지 못했습니다" });
      }
    } finally {
      setSaving(false);
    }
  }

  const titleId = "update-dialog-title";
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <Card className="dialog" role="dialog" aria-modal="true" aria-labelledby={titleId}>
        <h3 id={titleId}>
          {kind === "factory" ? "해외제조업소 갱신 기록" : "정밀검사 기록"} · {target.code} {target.name}
        </h3>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void save();
          }}
        >
          <div className="field">
            <label htmlFor="ud-date">{DATE_INPUT_LABEL[kind]} *</label>
            <input
              id="ud-date"
              ref={dateRef}
              className="input"
              type="date"
              max={today}
              value={date}
              onChange={(e) => setDate(e.target.value)}
              required
            />
            {errors.date && <span className="err">{errors.date}</span>}
            {!errors.date && olderThanLatest && (
              <span className="warn">최근 기록({dot(target.latestDate)})보다 이전 날짜입니다</span>
            )}
          </div>
          <div className="field">
            <label htmlFor="ud-code">
              {kind === "factory" ? "해외제조업소 코드 (바뀌었으면 새 코드)" : "정밀검사 코드 *"}
            </label>
            <input
              id="ud-code"
              className="input mono"
              value={code}
              placeholder={kind === "factory" ? target.code : "예: INS-2026-001"}
              onChange={(e) => setCode(e.target.value)}
            />
            {errors.code && <span className="err">{errors.code}</span>}
          </div>
          <div className="field">
            <label htmlFor="ud-note">메모</label>
            <input id="ud-note" className="input" value={note} onChange={(e) => setNote(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="ud-user">입력자</label>
            <input id="ud-user" className="input" value={user} onChange={(e) => setUser(e.target.value)} />
          </div>
          <div className="preview">
            저장하면 다음 마감일:{" "}
            <strong className="num">{preview ? `${dot(preview.due_date)} (${dday(preview.days_left)})` : "-"}</strong>
          </div>
          {errors.form && <p className="err" style={{ color: "var(--urgent)" }}>{errors.form}</p>}
          <div className="actions">
            <button type="button" className="btn" onClick={onClose}>
              취소
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "저장 중…" : "저장"}
            </button>
          </div>
        </form>
        <p className="muted small" style={{ margin: "10px 0 0" }}>
          {KIND_LABEL[kind]} {RECORD_BUTTON[kind]}은 지우지 않고 이력에 쌓입니다.
        </p>
      </Card>
    </div>
  );
}
