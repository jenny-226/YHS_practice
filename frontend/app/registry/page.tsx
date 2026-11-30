import { Suspense } from "react";
import RegistryView from "@/components/registry/RegistryView";

export const metadata = { title: "해외제조업소 · 정밀검사 — 홈·탭 2 업데이트 알림" };

export default function RegistryPage() {
  return (
    <Suspense fallback={<div className="skel" style={{ height: 120 }} />}>
      <RegistryView />
    </Suspense>
  );
}
