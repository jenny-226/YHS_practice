import Link from "next/link";
import Card from "@/components/ui/Card";
import PageHeader from "@/components/ui/PageHeader";
import ExpiryBanner from "@/components/registry/ExpiryBanner";

export default function HomePage() {
  return (
    <>
      <PageHeader title="전체 현황" desc="마감이 1개월 안으로 들어온 해외제조업소 갱신·정밀검사를 먼저 확인하세요" />
      <ExpiryBanner />
      <div className="home-grid">
        <Card>
          <strong>2. 해외제조업소 · 정밀검사</strong>
          <p className="muted small" style={{ margin: "6px 0 10px" }}>
            3개월 전 · 1개월 이하 구간, 갱신·검사 기록과 이력
          </p>
          <Link href="/registry/">화면 열기 →</Link>
        </Card>
      </div>
    </>
  );
}
