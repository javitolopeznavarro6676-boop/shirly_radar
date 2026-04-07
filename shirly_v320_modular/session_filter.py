from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Madrid")

@dataclass(frozen=True)
class DayPolicy:
    name: str
    mode: str              # "SILENT" | "OBSERVE" | "EXPAND"
    alerts_multiplier: float
    allow_signals: bool

def get_day_policy(now: datetime | None = None) -> DayPolicy:

    if now is None:
        now = datetime.now(TZ)
    else:
        if now.tzinfo is None:
            now = now.replace(tzinfo=TZ)
        else:
            now = now.astimezone(TZ)

    wd = now.weekday()  # 0=Lun ... 6=Dom

    if wd in (5, 6):
        return DayPolicy("WEEKEND", "SILENT", 999.0, False)

    if wd == 0:
        return DayPolicy("MONDAY", "OBSERVE", 1.5, False)

    if wd in (1, 2, 3):
        return DayPolicy("MIDWEEK", "EXPAND", 1.0, True)

    return DayPolicy("FRIDAY", "OBSERVE", 1.3, False)

def should_emit_alert(base_threshold_pct: float, now: datetime | None = None) -> float:
    policy = get_day_policy(now)
    return base_threshold_pct * policy.alerts_multiplier