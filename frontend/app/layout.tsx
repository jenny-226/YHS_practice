import type { Metadata } from "next";
import "./globals.css";
import TopNav from "@/components/ui/TopNav";

export const metadata: Metadata = {
  title: "YHS 업데이트 알림",
  description: "해외제조업소 2년 갱신 · 정밀검사 5년 마감 알림",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body>
        <header className="topbar">
          <div className="topbar-in">
            <span className="brandname">YHS 업데이트 알림</span>
            <TopNav />
          </div>
        </header>
        <main className="main">{children}</main>
      </body>
    </html>
  );
}
