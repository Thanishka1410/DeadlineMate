"""Timezone, ISO-8601, and contextual relative deadline parsing helpers."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import re
from typing import Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

WEEKDAY_MAP = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}

AMBIGUOUS_DATE_PATTERNS = [
    r"\bsoon\b",
    r"\basap\b",
    r"\bshortly\b",
    r"\blater\b",
    r"\bsometime\b",
    r"\btbd\b",
    r"\bto be decided\b",
    r"\bnext week\b",
    r"\bthis week\b",
    r"\bupcoming week\b",
    r"\bend of (the )?(week|month|semester)\b",
    r"\bbefore (mon|monday|tue|tues|tuesday|wed|wednesday|thu|thurs|thursday|fri|friday|sat|saturday|sun|sunday)\b",
]


@dataclass
class ResolvedDeadline:
    """Result of contextual deadline resolution."""

    iso_utc: Optional[str]
    local_date_str: Optional[str]
    is_ambiguous: bool
    is_explicit: bool
    reason: Optional[str] = None


def get_zoneinfo(tz_name: str) -> ZoneInfo:
    """Resolve an IANA timezone string, falling back to UTC if invalid."""
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return utc_now().isoformat()


def parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    """Parse an ISO-8601 string into a timezone-aware UTC datetime."""
    if not value:
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_local_date_str(dt: datetime, tz_name: str) -> str:
    """Convert a datetime to YYYY-MM-DD in the given IANA timezone."""
    tz = get_zoneinfo(tz_name)
    aware = dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    return aware.astimezone(tz).date().isoformat()


def _extract_time_of_day(expr: str) -> Tuple[time, bool]:
    """Extract explicit time (e.g., 5:30 PM, 17:00) or return end-of-day 23:59."""
    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", expr, re.IGNORECASE)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        ampm = match.group(3).lower()
        if 1 <= hour <= 12 and 0 <= minute <= 59:
            if ampm == "pm" and hour != 12:
                hour += 12
            elif ampm == "am" and hour == 12:
                hour = 0
            return time(hour, minute, 0), True

    match_24 = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", expr)
    if match_24:
        return time(int(match_24.group(1)), int(match_24.group(2)), 0), True

    if re.search(r"\bmorning\b", expr, re.IGNORECASE):
        return time(9, 0, 0), True
    if re.search(r"\bafternoon\b", expr, re.IGNORECASE):
        return time(14, 0, 0), True
    if re.search(r"\bevening\b", expr, re.IGNORECASE):
        return time(18, 0, 0), True

    return time(23, 59, 0), False


def _combine_local(target_date: date, target_time: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(target_date, target_time, tzinfo=tz)


def resolve_contextual_deadline(
    raw_expr: Optional[str],
    reference_time: Optional[datetime] = None,
    tz_name: str = "Asia/Kolkata",
) -> ResolvedDeadline:
    """Resolve explicit or relative deadline text using announcement timestamp & timezone."""
    if not raw_expr or not raw_expr.strip():
        return ResolvedDeadline(
            iso_utc=None,
            local_date_str=None,
            is_ambiguous=True,
            is_explicit=False,
            reason="No deadline expression provided.",
        )

    expr = re.sub(r"\s+", " ", raw_expr.strip())
    lowered = expr.lower()
    tz = get_zoneinfo(tz_name)
    ref_utc = reference_time or utc_now()
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    local_ref = ref_utc.astimezone(tz)
    ref_date = local_ref.date()

    # 1. Explicit ISO date / datetime first
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", expr):
            parsed_d = date.fromisoformat(expr)
            local_dt = _combine_local(parsed_d, time(23, 59, 0), tz)
            return ResolvedDeadline(
                iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
                local_date_str=parsed_d.isoformat(),
                is_ambiguous=False,
                is_explicit=True,
            )
        if re.match(r"^\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}", expr):
            dt_norm = expr.replace(" ", "T")
            if dt_norm.endswith("Z"):
                dt_norm = dt_norm[:-1] + "+00:00"
            parsed_dt = datetime.fromisoformat(dt_norm)
            if parsed_dt.tzinfo is None:
                parsed_dt = parsed_dt.replace(tzinfo=tz)
            return ResolvedDeadline(
                iso_utc=parsed_dt.astimezone(timezone.utc).isoformat(),
                local_date_str=parsed_dt.astimezone(tz).date().isoformat(),
                is_ambiguous=False,
                is_explicit=True,
            )
    except ValueError:
        pass

    # 2. Check known ambiguous phrases BEFORE guessing
    for pattern in AMBIGUOUS_DATE_PATTERNS:
        if re.search(pattern, lowered):
            return ResolvedDeadline(
                iso_utc=None,
                local_date_str=None,
                is_ambiguous=True,
                is_explicit=False,
                reason=f"Ambiguous or incomplete deadline phrase: '{expr}'.",
            )

    target_time, _ = _extract_time_of_day(lowered)

    # 3. Simple relative keywords: today / tonight / tomorrow / day after tomorrow
    if re.search(r"\bday after tomorrow\b", lowered):
        target_d = ref_date + timedelta(days=2)
        local_dt = _combine_local(target_d, target_time, tz)
        return ResolvedDeadline(
            iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
            local_date_str=target_d.isoformat(),
            is_ambiguous=False,
            is_explicit=False,
        )

    if re.search(r"\btomorrow\b", lowered):
        target_d = ref_date + timedelta(days=1)
        local_dt = _combine_local(target_d, target_time, tz)
        return ResolvedDeadline(
            iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
            local_date_str=target_d.isoformat(),
            is_ambiguous=False,
            is_explicit=False,
        )

    if re.search(r"\b(today|tonight)\b", lowered):
        local_dt = _combine_local(ref_date, target_time, tz)
        return ResolvedDeadline(
            iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
            local_date_str=ref_date.isoformat(),
            is_ambiguous=False,
            is_explicit=False,
        )

    # 4. "in N days" / "in N weeks"
    in_days = re.search(r"\bin\s+(\d{1,3})\s+days?\b", lowered)
    if in_days:
        target_d = ref_date + timedelta(days=int(in_days.group(1)))
        local_dt = _combine_local(target_d, target_time, tz)
        return ResolvedDeadline(
            iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
            local_date_str=target_d.isoformat(),
            is_ambiguous=False,
            is_explicit=False,
        )

    # 5. "(next|this|on|by) <weekday>"
    wd_match = re.search(
        r"\b(?:(next|this|on|by)\s+)?(monday|mon|tuesday|tues|tue|wednesday|wed|thursday|thurs|thur|thu|friday|fri|saturday|sat|sunday|sun)\b",
        lowered,
    )
    if wd_match:
        qualifier = wd_match.group(1) or ""
        target_wd = WEEKDAY_MAP[wd_match.group(2)]
        ref_wd = ref_date.weekday()
        days_ahead = (target_wd - ref_wd) % 7
        if qualifier == "next" and days_ahead == 0:
            days_ahead = 7
        elif qualifier in ("", "by", "on") and days_ahead == 0:
            days_ahead = 0
        target_d = ref_date + timedelta(days=days_ahead)
        local_dt = _combine_local(target_d, target_time, tz)
        return ResolvedDeadline(
            iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
            local_date_str=target_d.isoformat(),
            is_ambiguous=False,
            is_explicit=False,
        )

    # 6. Month Name + Day (+ optional Year): "December 20", "Dec 20, 2026"
    month_names = "|".join(MONTH_MAP.keys())
    mdy_match = re.search(
        rf"\b({month_names})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{4}}))?\b",
        lowered,
    )
    if mdy_match:
        month_num = MONTH_MAP[mdy_match.group(1)]
        day_num = int(mdy_match.group(2))
        year_num = int(mdy_match.group(3)) if mdy_match.group(3) else ref_date.year
        try:
            candidate_d = date(year_num, month_num, day_num)
            if not mdy_match.group(3) and candidate_d < ref_date - timedelta(days=180):
                candidate_d = date(year_num + 1, month_num, day_num)
            local_dt = _combine_local(candidate_d, target_time, tz)
            return ResolvedDeadline(
                iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
                local_date_str=candidate_d.isoformat(),
                is_ambiguous=False,
                is_explicit=True,
            )
        except ValueError:
            pass

    # 7. Day + Month Name (+ optional Year): "20 December 2026"
    dmy_match = re.search(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_names})(?:\s*,?\s*(\d{{4}}))?\b",
        lowered,
    )
    if dmy_match:
        day_num = int(dmy_match.group(1))
        month_num = MONTH_MAP[dmy_match.group(2)]
        year_num = int(dmy_match.group(3)) if dmy_match.group(3) else ref_date.year
        try:
            candidate_d = date(year_num, month_num, day_num)
            if not dmy_match.group(3) and candidate_d < ref_date - timedelta(days=180):
                candidate_d = date(year_num + 1, month_num, day_num)
            local_dt = _combine_local(candidate_d, target_time, tz)
            return ResolvedDeadline(
                iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
                local_date_str=candidate_d.isoformat(),
                is_ambiguous=False,
                is_explicit=True,
            )
        except ValueError:
            pass

    # 8. Numeric DD/MM/YYYY or DD-MM-YYYY
    num_match = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", expr)
    if num_match:
        d_val, m_val, y_val = int(num_match.group(1)), int(num_match.group(2)), int(num_match.group(3))
        if y_val < 100:
            y_val += 2000
        try:
            candidate_d = date(y_val, m_val, d_val)
            local_dt = _combine_local(candidate_d, target_time, tz)
            return ResolvedDeadline(
                iso_utc=local_dt.astimezone(timezone.utc).isoformat(),
                local_date_str=candidate_d.isoformat(),
                is_ambiguous=False,
                is_explicit=True,
            )
        except ValueError:
            pass

    return ResolvedDeadline(
        iso_utc=None,
        local_date_str=None,
        is_ambiguous=True,
        is_explicit=False,
        reason=f"Could not parse unambiguous deadline from '{expr}'.",
    )
