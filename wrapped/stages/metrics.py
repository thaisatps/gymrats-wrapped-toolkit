"""Stage 7 — metrics: everything a "Wrapped" brief needs, computed from the
consensus dataset + activity readings.

Outputs metrics.json with, per person:
  months (calibrated), cumulative, weekday counts, migue day + trains on it,
  longest streak (with dates), longest gaps (with dates), modalities (days + %)
and for the group:
  ranking, positions by month, pairwise rivalries (lead changes, closest pairs),
  hottest seat, perfect months, quarterly acceleration.
"""
import datetime
import re
from collections import Counter, defaultdict

from ..parse import duration_minutes, parse_date, weekday_name
from ..store import MONTHS_EN, MONTHS_NUM, days_in_month, load_json, save_json

# ---- modality classification: title first (apps mislabel), then activity type ----
# Edit freely: (regex, canonical name). First match wins.
TITLE_RULES = [
    (r"jiu|jitsu|faixa\b|tatame|kimono", "Jiu-Jitsu"),
    (r"beach|areia", "Beach Tennis"),
    (r"esqui|snowboard", "Ski/Snow"),
    (r"bike|bicicleta|pedal|cycl|🚲|🚴", "Bike"),
    (r"nata|nad[aei]|swim|piscin|pisc", "Swimming"),
    (r"corrida|correr|corri\b|run\b|trote", "Running"),
    (r"trilha|tilha", "Trail"),
    (r"caminh|andad|walk", "Walking"),
    (r"fut(ebol|sal)?\b|soccer", "Soccer"),
    (r"crossfit|cross fit", "CrossFit"),
    (r"dan[çc]|dance|zumba|jump|ritmo", "Dance"),
    (r"v[oô]lei|volley", "Volleyball"),
    (r"pilat|pila\b", "Pilates"),
    (r"yoga|ioga", "Yoga"),
    (r"ten[ií]s|tenni|tenin|tenis", "Tennis"),
    (r"muscula|strength|força|hipertrofia", "Strength"),
    (r"funcional", "Functional"),
    (r"badminton", "Badminton"),
    (r"ping", "Ping Pong"),
    (r"lpo\b", "Strength"),
]
ACT_MAP = [
    (r"strength|muscula", "Strength"), (r"walking|caminh", "Walking"),
    (r"swim|natac", "Swimming"), (r"dance|danc", "Dance"),
    (r"soccer|fut", "Soccer"), (r"crossfit", "CrossFit"),
    (r"running", "Running"), (r"tennis", "Tennis"), (r"badminton", "Badminton"),
    (r"pilate", "Pilates"), (r"yoga", "Yoga"), (r"bike|cycl", "Bike"),
    (r"functional", "Functional"), (r"beach", "Beach Tennis"),
]

DEFAULT_MINUTES = {"Strength": 60, "Walking": 40, "Functional": 60, "CrossFit": 60,
                   "Soccer": 80, "Running": 35, "Tennis": 60, "Beach Tennis": 80,
                   "Swimming": 50, "Dance": 50, "Pilates": 50, "Yoga": 50, "Bike": 45}


def title_act_fields(txt):
    t = re.search(r"TITLE=([^|]*)", txt or "")
    a = re.search(r"ACT=([^|]*)", txt or "")
    return (t.group(1).strip() if t else ""), (a.group(1).strip() if a else "")


def classify(txt):
    title, act = title_act_fields(txt)
    tl, al = title.lower(), act.lower()
    for pat, name in TITLE_RULES:
        if re.search(pat, tl):
            return name
    for pat, name in ACT_MAP:
        if re.search(pat, al):
            return name
    return None


def daylist(months, person, field="marked"):
    year = months["year"]
    out = []
    for key, v in months["people"].get(person, {}).items():
        mnum = MONTHS_NUM[key]
        for d in v[field]:
            if 1 <= d <= days_in_month(year, mnum):
                out.append(datetime.date(year, mnum, d))
    return sorted(out)


def streaks(days):
    out, cur, s0, prev = [], 0, None, None
    for d in days:
        if prev and (d - prev).days == 1:
            cur += 1
        else:
            if prev is not None:
                out.append((cur + 1, s0, prev))
            cur, s0 = 0, d
        prev = d
    if prev is not None:
        out.append((cur + 1, s0, prev))
    return sorted(out, key=lambda x: -x[0])


def gaps(days):
    out = []
    for i in range(1, len(days)):
        diff = (days[i] - days[i - 1]).days
        if diff > 1:
            out.append((diff - 1, days[i - 1] + datetime.timedelta(days=1),
                        days[i] - datetime.timedelta(days=1)))
    return sorted(out, key=lambda x: -x[0])


def run(cfg):
    months = load_json(cfg.json_path("monthly"), None)
    if months is None:
        raise SystemExit("run `consensus` first")
    year = months["year"]
    readings = load_json(cfg.json_path("readings"), {})
    official = months.get("official", {})
    weeks = months["weeks"]

    people = sorted(months["people"].keys())
    names = {p: cfg.person_name(p) for p in people}

    per_person = {}
    for p in people:
        row = months["calibrated"].get(p, {})
        cum, acc = {}, 0
        for k in MONTHS_EN:
            if k in row:
                acc += row[k]
                cum[k] = acc
        days = daylist(months, p, "marked")
        unc = daylist(months, p, "uncertain")

        # weekdays
        wc = Counter(weekday_name(year, d.month, d.day, "pt") for d in days)
        # absence profile (days without training per weekday, until Dec N)
        dec_days = cfg.get("december_days", 5)
        aus = Counter()
        for mnum in range(1, 13):
            maxd = dec_days if mnum == 12 else days_in_month(year, mnum)
            for d in range(1, maxd + 1):
                if datetime.date(year, mnum, d) not in set(days):
                    aus[weekday_name(year, mnum, d, "pt")] += 1
        migue_day = aus.most_common(1)[0][0] if aus else None

        # modalities
        mod_days = defaultdict(set)
        for rel, txt in readings.items():
            if rel.split("/")[0] != p:
                continue
            dt = parse_date(txt)
            if not dt:
                continue
            cat = classify(txt)
            if cat:
                mod_days[cat].add(dt)
        mods = sorted(((k, len(v)) for k, v in mod_days.items()), key=lambda x: -x[1])
        total_official = official.get(names[p])
        mod_pct = [(k, n, round(100 * n / total_official)) if total_official else (k, n, None)
                   for k, n in mods]

        st = streaks(days)
        gp = gaps(days)
        per_person[p] = {
            "name": names[p],
            "months": row,
            "cumulative": cum,
            "official_total": total_official,
            "days_count": len(days),
            "weekdays": dict(wc),
            "top_weekdays": wc.most_common(3),
            "migue_day": migue_day,
            "absences_by_weekday": dict(aus),
            "trained_on_migue_day": wc.get(migue_day, 0),
            "streaks": [{"days": n, "start": str(s), "end": str(e)} for n, s, e in st[:3]],
            "gaps": [{"days": n, "start": str(s), "end": str(e)} for n, s, e in gp[:5]],
            "modalities": mod_pct,
        }

    # ----- group: positions & rivalries -----
    order_all = sorted(people, key=lambda p: -sum(per_person[p]["months"].values()))
    pos_by_month = {}
    for k in MONTHS_EN:
        order = sorted(people, key=lambda p: -per_person[p]["cumulative"].get(k, 0))
        pos_by_month[k] = [names[p] for p in order]

    pairs = []
    for i in range(len(people)):
        for j in range(i + 1, len(people)):
            a, b = people[i], people[j]
            diffs = []
            for k in MONTHS_EN:
                diffs.append(abs(per_person[a]["cumulative"].get(k, 0)
                                 - per_person[b]["cumulative"].get(k, 0)))
            lead, ch = None, 0
            for k in MONTHS_EN:
                ca = per_person[a]["cumulative"].get(k, 0)
                cb = per_person[b]["cumulative"].get(k, 0)
                cur = a if ca > cb else (b if cb > ca else lead)
                if lead is None:
                    lead = cur
                elif cur != lead:
                    ch += 1
                    lead = cur
            pairs.append({
                "a": names[a], "b": names[b],
                "lead_changes": ch,
                "months_le5": sum(1 for d in diffs if d <= 5),
                "months_le10": sum(1 for d in diffs if d <= 10),
                "avg_diff": round(sum(diffs) / len(diffs), 1),
                "final_diff": diffs[-1],
                "diffs": diffs,
            })
    pairs.sort(key=lambda x: (-x["months_le5"], -x["months_le10"], x["avg_diff"]))

    # hottest seat: position whose occupant changed most across months
    seat_changes = {}
    for posn in range(1, len(people) + 1):
        occ = [pos_by_month[k][posn - 1] for k in MONTHS_EN]
        changes = sum(1 for i in range(1, len(occ)) if occ[i] != occ[i - 1])
        uniq = []
        for o in occ:
            if not uniq or uniq[-1] != o:
                uniq.append(o)
        seat_changes[posn] = {"changes": changes, "sequence": uniq}

    perfect = []
    for p in people:
        for k, v in months["people"].get(p, {}).items():
            mnum = MONTHS_NUM[k]
            if len(v["marked"]) >= days_in_month(year, mnum):
                perfect.append({"person": names[p], "month": k})

    # quarterly acceleration (trainings/week per quarter)
    quarters = {"Q1": ["Jan", "Feb", "Mar"], "Q2": ["Apr", "May", "Jun"],
                "Q3": ["Jul", "Aug", "Sep"], "Q4": ["Oct", "Nov", "Dec"]}
    accel = {}
    for p in people:
        vals = {}
        for q, ks in quarters.items():
            n = sum(per_person[p]["months"].get(k, 0) for k in ks)
            w = sum(weeks[k] for k in ks)
            vals[q] = round(n / w, 1) if w else 0
        accel[p] = {"name": names[p], **vals}

    out = {
        "year": year,
        "people": per_person,
        "group": {
            "ranking": [(names[p], sum(per_person[p]["months"].values())) for p in order_all],
            "positions_by_month": pos_by_month,
            "pairs": pairs,
            "seat_changes": seat_changes,
            "perfect_months": perfect,
            "quarterly_accel": accel,
        },
    }
    save_json(cfg.json_path("metrics"), out)
    print("[metrics] done -> metrics.json")
    print("  ranking: " + " · ".join(f"{n} {t}" for n, t in out["group"]["ranking"][:6]))
    if perfect:
        print("  perfect months: " + ", ".join(f"{x['person']} {x['month']}" for x in perfect))
