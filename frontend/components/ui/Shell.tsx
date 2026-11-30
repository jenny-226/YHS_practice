"use client";

import type { ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import DevTools from "./DevTools";

const TABS: { label: string; href?: string; page?: "home" | "registry" }[] = [
  { label: "홈", href: "/", page: "home" },
  { label: "1. 기업 설정" },
  { label: "2. 서류 등록·만료 알림", href: "/registry/", page: "registry" },
  { label: "3. 검역 리스트" },
  { label: "4. 재질·실적 판단" },
  { label: "5. 품목사항 엑셀" },
  { label: "6. 연결 설정" },
];

/** 화면 틀 — 파란 바탕 위 흰 판, 왼쪽 사이드바, 위 탭 줄, 아래 프로토타입 도구 */
export default function Shell({ children }: { children: ReactNode }) {
  const path = usePathname() || "/";
  const router = useRouter();
  const page = path.startsWith("/registry") ? "registry" : "home";
  return (
    <div className="shell">
      <div className="panel">
        <aside className="sidebar">
          <div className="brand">검역 신고 리스트</div>
          <div className="side-item">{page === "registry" ? "⏰ 해외제조업소·정밀검사" : "▦ 전체 현황"}</div>
        </aside>
        <div className="main">
          <nav className="topnav" aria-label="탭">
            {TABS.map((t) =>
              t.href ? (
                <button key={t.label} className={t.page === page ? "on" : undefined} onClick={() => router.push(t.href!)}>
                  {t.label}
                </button>
              ) : (
                <button key={t.label} disabled title="이 프로그램 범위 밖">
                  {t.label}
                </button>
              ),
            )}
          </nav>
          <div className="content">{children}</div>
          <DevTools />
        </div>
      </div>
    </div>
  );
}
