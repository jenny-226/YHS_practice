"""만료일 계산과 알림 단계 판정."""
from dataclasses import dataclass
from datetime import date, datetime

DATE_FORMATS = ("%Y%m%d", "%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d", "%Y%m%d%H%M%S", "%Y-%m-%d %H:%M:%S")


def parse_date(value) -> date | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def add_years(d: date, years: int) -> date:
    """2/29 + n년이 윤년이 아니면 2/28로."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def alert_level(days_left: int, alert_days: tuple[int, ...]) -> str:
    if days_left < 0:
        return "만료됨"
    level = "정상"
    for n in sorted(alert_days, reverse=True):
        if days_left <= n:
            level = f"{n}일 이내"
    return level


@dataclass
class ExpiryResult:
    code: str
    name: str
    country: str
    base_date: date | None
    expiry_date: date | None
    days_left: int | None
    level: str
    closed: bool  # 폐업(DSCTN_YN=Y) 여부


def evaluate(item: dict, base_field: str, years: int, alert_days: tuple[int, ...],
             today: date | None = None) -> ExpiryResult:
    today = today or date.today()
    base = parse_date(item.get(base_field)) if base_field else None
    expiry = add_years(base, years) if base else None
    days_left = (expiry - today).days if expiry else None
    level = alert_level(days_left, alert_days) if days_left is not None else "기준일 없음"
    return ExpiryResult(
        code=str(item.get("OCTR_MNFT_BSSH_CD", "")),
        name=str(item.get("OCTR_MNFT_BSSH_NM", "")),
        country=str(item.get("NATN_NM", "")),
        base_date=base,
        expiry_date=expiry,
        days_left=days_left,
        level=level,
        closed=str(item.get("DSCTN_YN", "")).upper() == "Y",
    )
