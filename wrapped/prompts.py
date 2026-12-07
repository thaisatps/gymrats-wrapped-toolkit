"""Prompts for the vision stages. Tuned on real screenshots (iOS fitness app, PT-BR)."""
# Activity screenshot -> one structured line. Keep short to avoid filler.
ACTIVITY_PROMPT = """Fitness app screenshot. Output ONE line with fields:
DATE=<post date & time if visible> | ACT=<activity type from footer> | TITLE=<caption/title, max 14 words> | MET=<duration, km, cals> | VIS=<what the photo shows, max 10 words>
For missing fields write -. No other output."""

# Whole calendar screenshot -> month geometry (which months appear, in which vertical range)
CALENDAR_GEOMETRY_PROMPT = """This is a dark-themed fitness app calendar screenshot (scrolling months).
List EVERY month section visible, from top to bottom.
Output one line per month: MONTH_YEAR: y=TOP_PIXEL
Use the actual pixel Y (full image coordinates) where each month TITLE starts.
Then one last line: IMG_H=<image height in pixels>.
No other text. Example:
May 2026: y=120
Jun 2026: y=980
IMG_H=2400"""

# Calendar month crop -> per-day marked/empty map (M = has a photo marker/icon)
CALENDAR_MONTH_MAP_PROMPT = """Dark-themed fitness app calendar month crop. For EACH day cell visible, classify:
M = cell contains a small photo/icon marker; E = empty (day number only).
Output ONLY a compact map like: 1E 2M 3M 4E 5M ...
Cover every visible day. No other text, no words."""

# Focused question about a single day cell (for tie-breaks)
DAY_CHECK_PROMPT = """Dark-theme fitness calendar crop, month {month}. Look at DAY {day} cell.
Does it contain a small photo marker/icon or is it empty (just the number)?
Answer exactly: DAY{d}_MARKED / DAY{d}_EMPTY / UNCLEAR + max 6 words."""


def day_check(month_name, day):
    return DAY_CHECK_PROMPT.format(month=month_name, day=day, d=day)
