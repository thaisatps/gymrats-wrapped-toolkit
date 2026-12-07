"""Parsers shared across stages: dates, duration, marked-day lists, M/E maps."""
import re

from .store import MONTHS_NUM

DATE_RE = re.compile(
    r"DATE=((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2})",
    re.I,
)
DATE_RE2 = re.compile(
    r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*)\.?\s+(\d{1,2}),\s*\d{1,2}:"
)

MONTH_ALIASES = {m.lower()[:3]: n for m, n in MONTHS_NUM.items()}
MONTH_ALIASES.update({"fev": 2, "abr": 4, "mai": 5, "ago": 8, "set": 9, "out": 10, "dez": 12})


def parse_date(text):
    """Find a screenshot date like 'May 25, 7:41am' or 'DATE=May 25'; returns (month, day)."""
    m = DATE_RE.search(text)
    if not m:
        m = DATE_RE2.search(text)
    if not m:
        return None
    blobs = m.groups()
    if len(blobs) == 2:
        mname, day = blobs[0], int(blobs[1])
    else:  # single blob like 'May 25'
        parts = blobs[0].split()
        mname, day = parts[0], int(parts[1])
    month = MONTH_ALIASES.get(mname.lower()[:3])
    if not month:
        return None
    return month, day


def duration_minutes(text):
    """'1 hr 35 min 32 s' -> 95 ; '50 min 01 s' -> 50 ; '-' -> None."""
    if not text:
        return None
    m = re.search(r"(\d{1,2})\s*hr\s*(\d{1,2})?", text)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2) or 0)
    m = re.search(r"(\d{1,2})\s*min", text)
    if m:
        return int(m.group(1))
    return None


def marked_days(s, max_day=31):
    """Parse '3,7-9,12?' -> {3,7,8,9,12}. Handles PT/EN separators and ranges."""
    if not s:
        return set()
    s = str(s).strip().lower().replace('"', "")
    s = s.replace("none", "")
    s = re.sub(r"\b(beyond|all|unclear|partially|visible|not fully|shown)\b.*$", "", s)
    out = set()
    for part in re.split(r"[,;]", s):
        part = re.sub(r"\(.*?\)", "", part).strip().rstrip(".").replace("?", "").strip()
        m = re.match(r"(\d{1,2})\s*[-–]\s*(\d{1,2})", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a <= b:
                out.update(d for d in range(a, b + 1) if d <= max_day)
        elif re.match(r"^\d{1,2}$", part):
            d = int(part)
            if 1 <= d <= max_day:
                out.add(d)
    return out


def marked_from_text(text, max_day=31):
    """Extract marked=... (and optionally empty=...) from a calendar read line."""
    mk = re.search(r"marked\s*[:=]\s*(.+?)(?:;|$)", text)
    em = re.search(r"empty\s*[:=]\s*(.+?)(?:;|$)", text)
    return (marked_days(mk.group(1), max_day) if mk else set(),
            marked_days(em.group(1), max_day) if em else set())


def day_map_from_text(text, max_day=31):
    """Parse '1E 2M 3M' / '1:E,2:M' style maps -> {day: 'M'|'E'}."""
    out = {}
    for m in re.finditer(r"(\d{1,2})\s*[:=]?\s*([ME])\b", text, re.I):
        d = int(m.group(1))
        if 1 <= d <= max_day:
            out[d] = m.group(2).upper()
    return out


def weekday_name(year, month, day, lang="en"):
    import datetime
    wd = datetime.date(year, month, day).weekday()
    en = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    pt = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
    return (pt if lang == "pt" else en)[wd]
