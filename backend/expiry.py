"""갱신 주기(2년 등록 갱신 / 5년 정밀검사) 다음 마감일 계산과 단계별(3개월 전 / 1개월 전) 알림 분류."""
import calendar
from dataclasses import dataclass
from datetime import date, datetime

DATE_FORMATS = ("%Y%m%d", "%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d", "%Y%m%d%H%M%S", "%Y-%m-%d %H:%M:%S")

# 승인일(첫 시작일) 후보 필드 - 기준 필드를 따로 지정하지 않으면 이 순서로 값이 있는 첫 필드를 씀
APPROVAL_FIELD_CANDIDATES = ("FOOD_SLDT_BGNG_DT", "MARN_BGNG_DT", "CERT_INST_CERT_DT")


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


def add_months(d: date, months: int) -> date:
    """월 단위 더하기/빼기. 해당 월에 그 날짜가 없으면 말일로 (예: 5/31 - 3개월 = 2/28)."""
    total = d.year * 12 + (d.month - 1) + months
    y, m = divmod(total, 12)
    m += 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def add_years(d: date, years: int) -> date:
    """2/29 + n년이 윤년이 아니면 2/28로."""
    return add_months(d, years * 12)


def find_base_date(item: dict, preferred: str = "",
                   candidates: tuple[str, ...] = APPROVAL_FIELD_CANDIDATES) -> tuple[date | None, str | None]:
    """기준일과 그 값을 가져온 필드명. preferred 가 있으면 그 필드만 본다."""
    for f in ([preferred] if preferred else candidates):
        d = parse_date(item.get(f))
        if d:
            return d, f
    return None, None


def next_due(base: date, years: int, today: date) -> date:
    """기준일부터 years 년마다 돌아오는 마감일 중 오늘 이후(오늘 포함) 가장 가까운 날."""
    # 연도 차이로 시작점을 잡으면 (k-주기)번째 마감은 항상 오늘보다 앞서므로 앞으로만 진행하면 됨
    k = max(years, (today.year - base.year) // years * years)
    while add_years(base, k) < today:
        k += years
    return add_years(base, k)


def notice_stage(due: date, today: date, alert_months: tuple[int, ...] = (3, 1)) -> int | None:
    """오늘이 속한 알림 단계(개월). 각 단계는 겹치지 않는다.

    alert_months=(3, 1) 이면
      - 마감 1개월 전 ~ 마감일      → 1
      - 마감 3개월 전 ~ 1개월 전 직전 → 3
      - 그 밖                       → None
    """
    if due < today:
        return None
    for m in sorted(alert_months):  # 가까운 단계부터
        if today >= add_months(due, -m):
            return m
    return None


@dataclass(frozen=True)
class Schedule:
    key: str          # "renewal" | "inspection"
    label: str        # 화면 표시용 이름
    years: int        # 주기
    base_field: str = ""  # 비어 있으면 APPROVAL_FIELD_CANDIDATES 순서로 찾음


@dataclass
class Notice:
    code: str
    name: str
    country: str
    schedule: str       # Schedule.label
    cycle_years: int
    base_date: date
    base_field: str
    due_date: date
    days_left: int
    stage: int          # 몇 개월 전 단계인지 (3 / 1)


def is_closed(item: dict) -> bool:
    return str(item.get("DSCTN_YN", "")).upper() == "Y"


def evaluate(item: dict, schedule: Schedule, today: date,
             alert_months: tuple[int, ...] = (3, 1)) -> Notice | None:
    """한 업소 × 한 주기에 대해, 지금 알림 단계에 들어와 있으면 Notice, 아니면 None."""
    base, field = find_base_date(item, schedule.base_field)
    if not base:
        return None
    due = next_due(base, schedule.years, today)
    stage = notice_stage(due, today, alert_months)
    if stage is None:
        return None
    return Notice(
        code=str(item.get("OCTR_MNFT_BSSH_CD", "")),
        name=str(item.get("OCTR_MNFT_BSSH_NM", "")),
        country=str(item.get("NATN_NM", "")),
        schedule=schedule.label,
        cycle_years=schedule.years,
        base_date=base,
        base_field=field,
        due_date=due,
        days_left=(due - today).days,
        stage=stage,
    )


def build_notices(items: list[dict], schedules: list[Schedule], today: date | None = None,
                  alert_months: tuple[int, ...] = (3, 1)) -> dict[int, list[Notice]]:
    """단계별 알림 목록. {3: [...], 1: [...]} 형태, 각 목록은 마감 임박 순. 폐업 업소 제외."""
    today = today or date.today()
    result: dict[int, list[Notice]] = {m: [] for m in sorted(alert_months, reverse=True)}
    for it in items:
        if is_closed(it):
            continue
        for s in schedules:
            n = evaluate(it, s, today, alert_months)
            if n:
                result[n.stage].append(n)
    for lst in result.values():
        lst.sort(key=lambda n: (n.due_date, n.code, n.schedule))
    return result
