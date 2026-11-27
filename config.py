"""환경 변수(.env) 읽기."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv


DEFAULT_API_URL = "https://apis.data.go.kr/1471000/IprtFoodOvseaMnftBsshInfoService02/getIprtFoodOvseaMnftBsshInfoInq02"


@dataclass(frozen=True)
class Config:
    service_key: str
    api_url: str
    expiry_base_field: str
    renewal_years: int
    alert_days: tuple[int, ...]
    num_of_rows: int


def load_config() -> Config:
    load_dotenv()
    alert_days = tuple(
        sorted((int(x) for x in os.getenv("ALERT_DAYS", "90,60,30").split(",") if x.strip()),
               reverse=True)
    )
    return Config(
        service_key=os.getenv("DATA_GO_KR_SERVICE_KEY", "").strip(),
        api_url=(os.getenv("API_URL") or DEFAULT_API_URL).strip(),
        expiry_base_field=os.getenv("EXPIRY_BASE_FIELD", "").strip(),
        renewal_years=int(os.getenv("RENEWAL_YEARS", "2")),
        alert_days=alert_days,
        num_of_rows=int(os.getenv("NUM_OF_ROWS", "100")),
    )
