---
name: wrapped-from-prints
description: Build a year-in-review ("Wrapped") DATA BRIEF from fitness-app screenshots. Use when someone has a folder of app screenshots (calendar screens + activity posts) and wants structured yearly stats per person — check-ins per month, official day, slacker day, streaks, gaps, modalities, monthly race/positions, rivalries — plus a Markdown brief for a designer. The stories ("highlights") are a separate, human layer on top of these numbers.
---

# Wrapped from Prints

Turn a folder of fitness-app screenshots into a year-in-review data brief.

## When to use

- Someone wants a "Wrapped"-style year summary for a group or person, and their
  data lives in app screenshots (not an API/export).
- They need objective yearly metrics: check-ins/month, official training day,
  slacker (migue) day, longest streak & gap, modalities, monthly ranking race,
  pairwise rivalries, perfect months.

## Pipeline (8 stages, all cached in JSON)

```
python wrapped.py inventory          # scan + md5 dedup            -> index.json
python wrapped.py ocr                # tesseract (free)            -> ocr.json
python wrapped.py activities         # vision: one line per post   -> readings.json
python wrapped.py calendar-geometry  # find months in screenshots  -> geometry.json
python wrapped.py calendar-read      # read each month crop        -> calendar_reads.json
python wrapped.py consensus          # fuse votes + calibrate      -> monthly.json
python wrapped.py metrics            # all the stats               -> metrics.json
python wrapped.py brief              # Markdown for the designer   -> BRIEF.md
```

`python wrapped.py all` runs everything (add `--with-activities` to include the
vision pass over activity screenshots).

**No-vision mode:** if the data already exists (or the calendar screens were
transcribed by hand), skip all vision stages: write `monthly.json` (schema in
`examples/monthly.example.json`) and run `import-monthly --file ...` → `metrics`
→ `brief`. Zero API cost. See `examples/demo/` for a full anonymized run.

## Setup

- `config.yaml`: people (folder -> display name), prints_dir, year,
  `official_totals` (from the app's ranking screen — used to calibrate),
  vision provider (any OpenAI-compatible endpoint or Anthropic).
- Prints layout: `prints/<Person>/...`; put calendar screens anywhere
  (auto-detected) or inside a `calendar/` subfolder to force them.

## Key design decisions (learned the hard way)

1. **Consensus, never a single read.** Calendar months usually appear in more
   than one screenshot; read each and vote per day (M/E). Ties = uncertain.
2. **Calibrate to the official total.** Per-person yearly totals are exact on the
   app's ranking screen; scale monthly counts so the sum matches.
3. **Dedup by md5** before any expensive step; re-runs only process new prints.
4. **December is partial** when the brief is generated early — weight weeks by
   real elapsed days (`december_days` in config).
5. **Modality comes from the TITLE first** (apps mislabel: "Running" for beach
   tennis, "Walking" for bike). Edit `TITLE_RULES` in `wrapped/stages/metrics.py`
   per app/gym vocabulary.
6. **Highlights are a human layer.** The toolkit proposes candidates (perfect
   months, biggest quarterly accelerations, closest rivals, top streaks/gaps);
   the stories themselves are written by people. Keep it that way.
7. **Always validate the headline numbers** against the app's own screens
   (ranking totals, records screens) before publishing.

## Verification habits

- Compare each person's calibrated total against the official total (±2).
- Spot-check 2-3 months by opening the original screenshot.
- For tie-break days, do a focused re-read (crop the specific day cell).
- Flag every "records" claim with its source screenshot.

## Files it produces

- `data/*.json` — machine-readable, re-runnable.
- `data/BRIEF.md` — the hand-off doc: ranking, positions by month, rivalries,
  hottest seat, perfect months, quarterly pace, per-person metrics.
