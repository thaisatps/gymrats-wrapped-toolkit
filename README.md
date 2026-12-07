# Wrapped from Prints

Turn a folder of fitness-app screenshots into a year-in-review **data brief** (JSON + Markdown), ready for a designer to build a "Wrapped"-style deck.

Born from a real project: 2,500+ screenshots (fitness app feed + calendar screens) → a full year-in-review for a group of 11 people. This toolkit packages the reusable pipeline.

## What it produces

From `prints_dir/` (one subfolder per person) it builds:

- **Data (objective, reusable every year):**
  - monthly check-in counts per person (consensus of multiple calendar reads, calibrated to the official yearly totals)
  - weekday profile: official training day, "biggest slacker day" (most absences) and how many times each person trained on both
  - longest streak (dates) and longest gap (dates)
  - modality breakdown per person (what, how many days, %)
  - month-by-month cumulative table (positions, gaps, head-to-heads), pairwise rivalries (lead changes, closest pairs, hottest seat)
  - auto-highlights *candidates*: perfect months, biggest comebacks, streaks, records found in activity data
- **Narrative (variable layer):** the "destaques"/stories are written by humans; the toolkit only proposes candidates with numbers.

## Pipeline

```
prints_dir/                 step                      data/
  Person A/  ──► 1. inventory (md5 dedup)      ──►  index.json
             ──► 2. ocr (tesseract, free)      ──►  ocr.json
             ──► 3. activities (vision LLM)    ──►  readings.json
             ──► 4. calendar geometry (vision) ──►  geometry.json
             ──► 5. calendar reads (crops)     ──►  calendar_reads.json
             ──► 6. consensus + calibration    ──►  monthly.json
             ──► 7. metrics                    ──►  metrics.json
             ──► 8. brief                      ──►  BRIEF.md
```

## Quick start

```bash
pip install -r requirements.txt
cp config.example.yaml config.yaml      # edit people, paths, year
export VISION_BASE_URL=https://api.openai.com/v1
export VISION_API_KEY=*** VISION_MODEL=gpt-4o-mini          # any vision model

python wrapped.py all                    # runs every stage
# or step by step:
python wrapped.py inventory
python wrapped.py activities
python wrapped.py calendar-read
python wrapped.py consensus
python wrapped.py metrics
python wrapped.py brief
```

## No-vision mode (hand-made data, zero API cost)

If you already have the data (or want to build it manually from the calendar
screens), skip every vision stage: write a `monthly.json` by hand (see
[`examples/monthly.example.json`](examples/monthly.example.json)) and run:

```bash
python wrapped.py import-monthly --file my_monthly.json
python wrapped.py metrics
python wrapped.py brief
```

The schema is dead simple: per person, per month, the `marked` days (and
optional `uncertain` days). Everything else (weekdays, migue, streaks, gaps,
positions, rivalries) is computed and validated for you.

## Anonymized example

`examples/demo/` contains a full run on real-world data (11 people, one year),
anonymized: `monthly.source.json` (input) plus the generated `BRIEF.md`,
`metrics.json` and `monthly.json`. It was produced entirely with the no-vision
mode: `import-monthly` → `metrics` → `brief`.


## Print collection guide (do this once a year)

1. **Calendar screens:** in the app, scroll the monthly calendar for the year; screenshot it so that **1-2 months are visible per screenshot**. Tools: screenshot the *whole* month area.
2. **Activity screens:** screenshot the post/feed for interesting activities (records, funny titles, milestones). These feed the "highlights".
3. **Folder structure:** one folder per person; drop everything there. Duplicates are auto-detected (md5).
4. Run the pipeline. Review `data/BRIEF.md`, fix what the automatic validation flags, and hand it to the designer.

## Design principles

- **Data first:** stories ("destaques") change every year; metrics are the stable core.
- **Multi-source consensus:** every calendar month is read from multiple overlapping screenshots; per-day votes are aggregated (M/E maps), never a single read.
- **Calibration:** monthly counts are scaled so the sum matches the official yearly total per person (the app shows it).
- **Everything cached:** every stage writes JSON and skips work already done. Re-runs are cheap.
- **Provider-agnostic vision:** any OpenAI-compatible endpoint or Anthropic. No lock-in.

## License

MIT
