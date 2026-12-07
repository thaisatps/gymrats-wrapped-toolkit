"""Stage 4/5 — calendar screenshots: locate month sections, then read each month
crop as a per-day marked/empty map. Multiple screenshots may cover the same month;
consensus (next stage) fuses them.

Candidates for the geometry pass: screenshots whose OCR text mentions >= 2 month
names (calendar screens show several month headers). You can also force files by
putting them in a subfolder named 'calendar'.
"""
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..prompts import CALENDAR_GEOMETRY_PROMPT, CALENDAR_MONTH_MAP_PROMPT
from ..store import load_json, save_json
from ..vision import VisionClient
from .inventory import unique_files

MONTH_WORDS = ("january", "february", "march", "april", "may", "june", "july",
               "august", "september", "october", "november", "december",
               "janeiro", "fevereiro", "março", "abril", "maio", "junho",
               "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")

GEOM_RE = re.compile(r"([A-Za-zÀ-ú]+)\s+(\d{4})?\s*[:=]\s*y\s*=\s*(\d+)", re.I)
H_RE = re.compile(r"IMG_H\s*[:=]\s*(\d+)", re.I)


def is_calendar_candidate(cfg, f, ocr):
    if os.sep + "calendar" + os.sep in f["rel"] + os.sep:
        return True
    text = (ocr.get(f["rel"]) or "").lower()
    hits = sum(1 for w in MONTH_WORDS if w in text)
    return hits >= 2


def parse_geometry(text):
    months = []
    for m in GEOM_RE.finditer(text):
        name = m.group(1).lower()[:3]
        y = int(m.group(3))
        months.append([y, name])
    h = H_RE.search(text)
    return {"months": months, "H": int(h.group(1)) if h else None}


def run_geometry(cfg, workers=None):
    index = load_json(cfg.json_path("index"), None)
    if index is None:
        raise SystemExit("run `inventory` first")
    ocr = load_json(cfg.json_path("ocr"), {})
    geom = load_json(cfg.json_path("geometry"), {})

    todo = [f for f in unique_files(cfg, index)
            if f["rel"] not in geom and is_calendar_candidate(cfg, f, ocr)]
    if not todo:
        print(f"[calendar-geometry] nothing to do ({len(geom)} cached)")
        return

    workers = workers or cfg["vision"].get("max_workers", 6)
    scale = cfg["vision"].get("image_scale", 0.6)
    client = VisionClient.from_cfg(cfg)
    print(f"[calendar-geometry] {len(todo)} candidates")

    with ThreadPoolExecutor(max_workers=workers) as ex:
        def work(f):
            url = client.encode_image(os.path.join(cfg.prints_path, f["rel"]), scale)
            txt = client.ask(CALENDAR_GEOMETRY_PROMPT, url, max_tokens=250, timeout=90)
            return f["rel"], parse_geometry(txt)

        futs = [ex.submit(work, f) for f in todo]
        for fut in as_completed(futs):
            try:
                rel, g = fut.result()
            except Exception as exc:  # noqa: BLE001
                print(f"  !! geometry failed: {exc}")
                continue
            if g["months"]:
                geom[rel] = g
                save_json(cfg.json_path("geometry"), geom)
    save_json(cfg.json_path("geometry"), geom)
    print(f"[calendar-geometry] done. {len(geom)} calendar screenshots mapped")


def month_crops(cfg, rel, g):
    """Yield (month_name, y0, y1) crops for one calendar screenshot geometry."""
    ms = g["months"]
    H = g.get("H") or 3000
    for i, (y, name) in enumerate(ms):
        y0 = max(0, y - 30)
        y1 = (ms[i + 1][0] - 30) if i + 1 < len(ms) else H
        if y1 - y0 < 150:
            continue
        yield name, y0, y1


def run_reads(cfg, workers=None):
    from PIL import Image

    geom = load_json(cfg.json_path("geometry"), {})
    reads = load_json(cfg.json_path("calendar_reads"), {})
    jobs = []
    for rel, g in geom.items():
        done_months = {r["month"] for r in reads.get(rel, [])}
        for name, y0, y1 in month_crops(cfg, rel, g):
            if name in done_months:
                continue
            jobs.append((rel, name, y0, y1))
    if not jobs:
        print(f"[calendar-read] nothing to do")
        return

    workers = workers or cfg["vision"].get("max_workers", 6)
    scale = cfg["vision"].get("image_scale", 0.9)
    client = VisionClient.from_cfg(cfg)
    print(f"[calendar-read] {len(jobs)} month crops")

    def work(job):
        rel, name, y0, y1 = job
        img = Image.open(os.path.join(cfg.prints_path, rel)).convert("RGB")
        crop = img.crop((0, y0, img.size[0], y1))
        tmp = os.path.join(cfg.out_path, "_tmp_crop.jpg")
        crop.save(tmp, "JPEG", quality=90)
        url = client.encode_image(tmp, scale=scale, quality=90)
        txt = client.ask(CALENDAR_MONTH_MAP_PROMPT, url, max_tokens=400, timeout=100)
        return rel, name, y0, y1, txt

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, j) for j in jobs]
        for fut in as_completed(futs):
            try:
                rel, name, y0, y1, txt = fut.result()
            except Exception as exc:  # noqa: BLE001
                print(f"  !! read failed: {exc}")
                continue
            reads.setdefault(rel, []).append(
                {"month": name, "y0": y0, "y1": y1, "text": txt})
            save_json(cfg.json_path("calendar_reads"), reads)
    tmp = os.path.join(cfg.out_path, "_tmp_crop.jpg")
    if os.path.exists(tmp):
        os.remove(tmp)
    save_json(cfg.json_path("calendar_reads"), reads)
    print(f"[calendar-read] done. {sum(len(v) for v in reads.values())} month reads")
