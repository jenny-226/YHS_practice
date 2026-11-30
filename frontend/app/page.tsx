"use client";

import ExpiryBanner from "@/components/registry/ExpiryBanner";
import { useApp } from "@/components/ui/AppProvider";
import ShipperSelect from "@/components/ui/ShipperSelect";

export default function HomePage() {
  const { shipper } = useApp();
  return (
    <>
      <div className="page-header">
        <div>
          <h1>전체 현황</h1>
          <p>오늘 할 일을 한눈에 봅니다</p>
        </div>
      </div>
      <div className="shipper-strip">
        작업 화주 · <ShipperSelect id="homeShipper" /> <span className="muted">· 화주 바꾸기 → 기업 설정</span>
      </div>
      {shipper ? (
        <>
          <ExpiryBanner />
          <div className="home-rest">
            <div className="ph"><b>1. 서류 등록·만료 알림</b>숫자 카드 (KHS 홈 기존 영역)</div>
            <div className="ph"><b>2. 검역 리스트</b>숫자 카드 (KHS 홈 기존 영역)</div>
            <div className="ph"><b>3. 재질·실적 판단</b>숫자 카드 (KHS 홈 기존 영역)</div>
            <div className="ph"><b>연결 상태 · 하루 작업 순서</b>(KHS 홈 기존 영역)</div>
          </div>
        </>
      ) : (
        <div className="notice info">기업 설정에서 작업할 화주를 먼저 고르면 탭별 현황이 보입니다</div>
      )}
    </>
  );
}
