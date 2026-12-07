"""Stage 0 (optional) — import a hand-made monthly.json, skipping all vision stages.

Use this for the "no-vision mode": build monthly.json yourself (see
examples/monthly.example.json) and run:

    python wrapped.py import-monthly --file my_monthly.json
    python wrapped.py metrics
    python wrapped.py brief

Accepted schema (fields optional except people):

{
  "year": 2026,
  "people": { "Alice": { "Jan": {"marked": [2,3,6], "uncertain": [9]}, ... } },
  "calibrated": { "Alice": { "Jan": 3 } },        # optional: computed from 'marked'
  "official": { "Alice": 150 },                   # optional: used for % and sanity
  "weeks": { "Jan": 4.43, ... "Dec": 0.71 }       # optional: computed with december_days
}
"""
import json

from ..parse import MONTH_ALIASES
from ..store import MONTHS_EN, MONTHS_NUM, days_in_month, load_json, save_json


def validate_monthly(data, cfg):
    if "people" not in data or not isinstance(data["people"], dict):
        raise SystemExit("monthly.json must contain a 'people' object")
    year = data.get("year", cfg["year"])
    clean = {"year": year, "people": {}, "calibrated": {}, "official": {}, "weeks": {}}

    for person, months in data["people"].items():
        clean["people"][person] = {}
        for key, v in months.items():
            mnum = MONTH_ALIASES.get(str(key).lower()[:3])
            if not mnum:
                print(f"  ! skipping unknown month '{key}' for {person}")
                continue
            k = MONTHS_EN[mnum - 1]
            max_day = days_in_month(year, mnum)
            marked = sorted({int(d) for d in v.get("marked", []) if 1 <= int(d) <= max_day})
            uncertain = sorted({int(d) for d in v.get("uncertain", []) if 1 <= int(d) <= max_day})
            clean["people"][person][k] = {"marked": marked, "uncertain": uncertain}
        # calibrated: provided or computed
        prov = (data.get("calibrated") or {}).get(person)
        if prov:
            clean["calibrated"][person] = {k: int(prov.get(k, 0)) for k in clean["people"][person]}
        else:
            clean["calibrated"][person] = {k: len(v["marked"])
                                           for k, v in clean["people"][person].items()}

    clean["official"] = data.get("official", cfg.get("official_totals", {}))
    dec_days = cfg.get("december_days", 5)
    if data.get("weeks"):
        clean["weeks"] = data["weeks"]
    else:
        for k in MONTHS_EN:
            mnum = MONTHS_NUM[k]
            d = dec_days if k == "Dec" else days_in_month(year, mnum)
            clean["weeks"][k] = d / 7.0
    return clean


def run(cfg, file_path):
    if not file_path:
        raise SystemExit("provide --file <monthly.json>")
    with open(file_path) as f:
        data = json.load(f)
    clean = validate_monthly(data, cfg)
    save_json(cfg.json_path("monthly"), clean)
    print(f"[import-monthly] validated and saved: {len(clean['people'])} people")
    for person, months in clean["calibrated"].items():
        tot = sum(months.values())
        off = clean["official"].get(cfg.person_name(person)) or clean["official"].get(person)
        tag = f" (official {off})" if off else ""
        print(f"  {cfg.person_name(person)}: {tot}{tag}")
    print("next: python wrapped.py metrics && python wrapped.py brief")
