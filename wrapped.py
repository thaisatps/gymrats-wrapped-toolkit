#!/usr/bin/env python3
"""wrapped.py — CLI for the Wrapped from Prints pipeline.

Stages (each reads/writes JSON under out_dir, and skips work already done):

  inventory         scan prints, md5-dedup, write index.json
  ocr               tesseract OCR every unique print (free, cached)
  activities        vision-read every unique print (date / activity / title / metrics)
  calendar-geometry locate month sections inside calendar screenshots
  calendar-read     crop each month, read marked/empty day maps per month
  consensus         fuse all calendar reads per person/month/day -> monthly.json
  metrics           weekday / migue / streaks / gaps / modalities / rivalries
  brief             render BRIEF.md (data + auto-highlight candidates)
  all               run everything (except 'activities' unless --with-activities)

Usage examples:
  python wrapped.py all
  python wrapped.py activities --workers 8
  python wrapped.py consensus --no-calibrate
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from wrapped import config as cfg_mod
from wrapped.stages import inventory, ocr, activities, calendar, consensus, metrics
from wrapped.stages import import_monthly as import_monthly_stage
from wrapped import brief as brief_mod


def load_cfg(args):
    return cfg_mod.load(args.config)


def cmd_inventory(args):
    cfg = load_cfg(args)
    inventory.run(cfg)


def cmd_ocr(args):
    cfg = load_cfg(args)
    ocr.run(cfg, workers=args.workers)


def cmd_activities(args):
    cfg = load_cfg(args)
    activities.run(cfg, workers=args.workers)


def cmd_calendar_geometry(args):
    cfg = load_cfg(args)
    calendar.run_geometry(cfg, workers=args.workers)


def cmd_calendar_read(args):
    cfg = load_cfg(args)
    calendar.run_reads(cfg, workers=args.workers)


def cmd_consensus(args):
    cfg = load_cfg(args)
    consensus.run(cfg, calibrate=not args.no_calibrate)


def cmd_metrics(args):
    cfg = load_cfg(args)
    metrics.run(cfg)


def cmd_brief(args):
    cfg = load_cfg(args)
    brief_mod.run(cfg)


def cmd_all(args):
    cfg = load_cfg(args)
    inventory.run(cfg)
    ocr.run(cfg, workers=args.workers)
    if args.with_activities:
        activities.run(cfg, workers=args.workers)
    calendar.run_geometry(cfg, workers=args.workers)
    calendar.run_reads(cfg, workers=args.workers)
    consensus.run(cfg, calibrate=True)
    metrics.run(cfg)
    brief_mod.run(cfg)


def main():
    ap = argparse.ArgumentParser(description="Wrapped from Prints pipeline")
    ap.add_argument("--config", default="config.yaml", help="path to config.yaml")
    ap.add_argument("--workers", type=int, default=None, help="override max workers")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name, fn in [
        ("inventory", cmd_inventory),
        ("ocr", cmd_ocr),
        ("activities", cmd_activities),
        ("calendar-geometry", cmd_calendar_geometry),
        ("calendar-read", cmd_calendar_read),
        ("metrics", cmd_metrics),
        ("brief", cmd_brief),
    ]:
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)

    p = sub.add_parser("consensus")
    p.add_argument("--no-calibrate", action="store_true", help="skip scaling to official totals")
    p.set_defaults(fn=cmd_consensus)

    p = sub.add_parser("import-monthly")
    p.add_argument("--file", required=True, help="hand-made monthly.json (no-vision mode)")
    p.set_defaults(fn=lambda a: import_monthly_stage.run(load_cfg(a), a.file))

    p = sub.add_parser("all")
    p.add_argument("--with-activities", action="store_true", help="also read activity screenshots (slower, pricier)")
    p.set_defaults(fn=cmd_all)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
