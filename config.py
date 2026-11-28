"""환경 변수(.env) 읽기."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv


DEFAULT_API_URL = "https://apis.data.go.kr/1471000/IprtFoodOvseaMnftBsshInfoService02/getIprtFoodOvseaMnftBsshInfoInq02"


@dataclass(frozen=True)
class Config:
    service_key: str
    api_url: str
    expiry_base_field: str       # 2년 등록 갱신 기준 필드 (비면 승인일 후보 순서로 찾음)
    renewal_years: int
    inspection_base_field: str   # 5년 정밀검사 기준 필드 (비면 승인일 후보 순서로 찾음)
    inspection_years: int
    alert_months: tuple[int, ...]  # 알림 단계(개월 전), 큰 값부터. 예: (3, 1)
    num_of_rows: int

    def schedules(self):
        from expiry import Schedule
        return [
            Schedule("renewal", f"해외제조업소 갱신({self.renewal_years}년)", self.renewal_years,
                     self.expiry_base_field),
            Schedule("inspection", f"정밀검사({self.inspection_years}년)", self.inspection_years,
                     self.inspection_base_field),
        ]


def load_config() -> Config:
    load_dotenv()
    alert_months = tuple(
        sorted({int(x) for x in os.getenv("ALERT_MONTHS", "3,1").split(",") if x.strip()},
               reverse=True)
    )
    return Config(
        service_key=os.getenv("DATA_GO_KR_SERVICE_KEY", "").strip(),
        api_url=(os.getenv("API_URL") or DEFAULT_API_URL).strip(),
        expiry_base_field=os.getenv("EXPIRY_BASE_FIELD", "").strip(),
        renewal_years=int(os.getenv("RENEWAL_YEARS", "2")),
        inspection_base_field=os.getenv("INSPECTION_BASE_FIELD", "").strip(),
        inspection_years=int(os.getenv("INSPECTION_YEARS", "5")),
        alert_months=alert_months,
        num_of_rows=int(os.getenv("NUM_OF_ROWS", "100")),
    )
