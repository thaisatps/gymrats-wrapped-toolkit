"""Stage 2 — OCR every unique print with tesseract (free). Keeps the raw OCR text,
which is later used to detect calendar screenshots and to enrich parsing."""
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..store import load_json, save_json
from .inventory import unique_files


def tesseract_text(path, lang="eng"):
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, "out")
        try:
            subprocess.run(
                ["tesseract", path, base, "--psm", "6", "-l", lang],
                capture_output=True, timeout=180,
            )
        except FileNotFoundError:
            raise SystemExit(
                "tesseract not found. Install it (brew install tesseract) or skip this stage."
            )
        txt = base + ".txt"
        if os.path.exists(txt):
            with open(txt, errors="replace") as f:
                return f.read()
    return ""


def run(cfg, workers=6):
    index = load_json(cfg.json_path("index"), None)
    if index is None:
        raise SystemExit("run `inventory` first")
    ocr = load_json(cfg.json_path("ocr"), {})
    todo = [f for f in unique_files(cfg, index) if f["rel"] not in ocr]
    if not todo:
        print(f"[ocr] nothing to do ({len(ocr)} cached)")
        return

    print(f"[ocr] {len(todo)} files to OCR (workers={workers})")
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(tesseract_text, os.path.join(cfg.prints_path, f["rel"])): f
                for f in todo}
        for fut in as_completed(futs):
            f = futs[fut]
            try:
                ocr[f["rel"]] = fut.result()
            except Exception as exc:  # noqa: BLE001
                ocr[f["rel"]] = f"__OCR_ERROR__ {exc}"
            done += 1
            if done % 100 == 0:
                print(f"  ... {done}/{len(todo)}")
        save_json(cfg.json_path("ocr"), ocr)
    save_json(cfg.json_path("ocr"), ocr)
    print(f"[ocr] done. cached: {len(ocr)}")
