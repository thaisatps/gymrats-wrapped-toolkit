"""Stage 6 — consensus: fuse every calendar read into one dataset.

Per (person, month, day): collect votes from every read that covers that month
(M = marker present, E = empty). Majority wins; ties stay 'uncertain'.
Then (optionally) calibrate each person's monthly counts so the yearly sum
matches the official total from the app's ranking screen.

Writes monthly.json:
{
  "people": { "Alice": { "Jan": {"marked": [..], "uncertain": [..]}, ... } },
  "calibrated": { "Alice": { "Jan": 14, "Feb": 18, ... } },
  "official": { "Alice": 166 },
  "weeks": { "Jan": 4.43, ... , "Dec": 0.71 }
}
"""
from collections import Counter, defaultdict
from datetime import date

from ..parse import day_map_from_text, marked_from_text, MONTH_ALIASES
from ..store import MONTHS_EN, MONTHS_NUM, days_in_month, load_json, save_json


def _owner(cfg, rel):
    return rel.split("/")[0]


def build_votes(cfg):
    reads = load_json(cfg.json_path("calendar_reads"), {})
    year = cfg["year"]
    # person -> month -> day -> Counter(votes)
    votes = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))

    for rel, month_reads in reads.items():
        person = _owner(cfg, rel)
        for r in month_reads:
            mnum = MONTH_ALIASES.get(str(r["month"]).lower()[:3])
            if not mnum:
                continue
            key = MONTHS_EN[mnum - 1]
            max_day = days_in_month(year, mnum)
            text = r.get("text", "")
            # format 1: per-day map like "1E 2M 3M"
            dmap = day_map_from_text(text, max_day)
            if dmap:
                for d, v in dmap.items():
                    votes[person][key][d][v] += 1
                continue
            # format 2: "marked=4,11-12; empty=1-3,..."
            mk, em = marked_from_text(text, max_day)
            for d in mk:
                votes[person][key][d]["M"] += 1
            for d in em:
                if d not in mk:
                    votes[person][key][d]["E"] += 1
    return votes


def run(cfg, calibrate=True):
    year = cfg["year"]
    votes = build_votes(cfg)

    people_out = {}
    for person, months in sorted(votes.items()):
        people_out[person] = {}
        for key, days in sorted(months.items(), key=lambda kv: MONTHS_NUM[kv[0]]):
            mnum = MONTHS_NUM[key]
            max_day = days_in_month(year, mnum)
            marked, uncertain = [], []
            for d in range(1, max_day + 1):
                c = days.get(d, Counter())
                if c["M"] > c["E"]:
                    marked.append(d)
                elif c["E"] > c["M"]:
                    pass
                else:
                    uncertain.append(d)
            people_out[person][key] = {"marked": marked, "uncertain": uncertain}

    # ----- calibration -----
    calibrated = {}
    official = cfg.get("official_totals", {})
    for person, months in people_out.items():
        total = sum(len(v["marked"]) for v in months.values())
        name = cfg.person_name(person)
        off = official.get(name) or official.get(person)
        factor = (off / total) if (calibrate and off and total) else 1.0
        row = {}
        for key, v in months.items():
            mnum = MONTHS_NUM[key]
            row[key] = min(round(len(v["marked"]) * factor), days_in_month(year, mnum))
        calibrated[person] = row

    # ----- weeks weighting (December partial) -----
    dec_days = cfg.get("december_days", 5)
    weeks = {}
    for key in MONTHS_EN:
        mnum = MONTHS_NUM[key]
        d = dec_days if key == "Dec" else days_in_month(year, mnum)
        weeks[key] = d / 7.0

    out = {
        "year": year,
        "people": people_out,
        "calibrated": calibrated,
        "official": official,
        "weeks": weeks,
    }
    save_json(cfg.json_path("monthly"), out)

    print("[consensus] dataset built")
    for person, row in calibrated.items():
        name = cfg.person_name(person)
        off = official.get(name)
        tot = sum(row.values())
        tag = f" (official {off}, factor {off/tot:.2f})" if off else ""
        print(f"  {name}: {tot} check-ins{tag}: " +
              " ".join(f"{k}:{row[k]}" for k in MONTHS_EN if k in row))
