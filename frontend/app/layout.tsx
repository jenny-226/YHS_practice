import type { Metadata } from "next";
import "./globals.css";
import AppProvider from "@/components/ui/AppProvider";
import Shell from "@/components/ui/Shell";

export const metadata: Metadata = {
  title: "홈·탭 2 업데이트 알림",
  description: "해외제조업소 2년 갱신 · 정밀검사 5년 만료 알림",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body>
        <AppProvider>
          <Shell>{children}</Shell>
        </AppProvider>
      </body>
    </html>
  );
}
