import { Suspense } from "react";
import RegistryView from "@/components/registry/RegistryView";

export const metadata = { title: "해외제조업소 · 정밀검사 — YHS 업데이트 알림" };

export default function RegistryPage() {
  return (
    <Suspense fallback={<div className="skeleton" style={{ height: 320 }} />}>
      <RegistryView />
    </Suspense>
  );
}
