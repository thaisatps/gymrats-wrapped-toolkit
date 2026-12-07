"""Tiny JSON store helpers + shared constants."""
import json
import os
from datetime import date

IMG_EXTS = (".png", ".jpg", ".jpeg", ".heic", ".webp")

MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_NUM = {m: i + 1 for i, m in enumerate(MONTHS_EN)}
# PT-BR month abbreviations for briefs
MONTHS_PT = {"Jan": "jan", "Feb": "fev", "Mar": "mar", "Apr": "abr", "May": "mai",
             "Jun": "jun", "Jul": "jul", "Aug": "ago", "Sep": "set", "Oct": "out",
             "Nov": "nov", "Dec": "dez"}


def load_json(path, default):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return default


def save_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def days_in_month(year, month):
    if month == 12:
        return 31
    d1 = date(year, month, 1)
    d2 = date(year + (month // 12), (month % 12) + 1, 1)
    return (d2 - d1).days
