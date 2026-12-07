"""Stage 3 — read every unique activity screenshot with the vision model.

Writes readings.json: {rel: "DATE=... | ACT=... | TITLE=... | MET=... | VIS=..."}
Already-cached entries are skipped, so re-runs only process new prints.
"""
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..prompts import ACTIVITY_PROMPT
from ..store import load_json, save_json
from ..vision import VisionClient
from .inventory import unique_files


def run(cfg, workers=None):
    index = load_json(cfg.json_path("index"), None)
    if index is None:
        raise SystemExit("run `inventory` first")
    readings = load_json(cfg.json_path("readings"), {})
    todo = [f for f in unique_files(cfg, index) if f["rel"] not in readings]
    if not todo:
        print(f"[activities] nothing to do ({len(readings)} cached)")
        return

    workers = workers or cfg["vision"].get("max_workers", 6)
    scale = cfg["vision"].get("image_scale", 0.6)
    client = VisionClient.from_cfg(cfg)
    print(f"[activities] {len(todo)} files (workers={workers}, model={client.model})")

    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        def work(f):
            url = client.encode_image(os.path.join(cfg.prints_path, f["rel"]), scale)
            return f["rel"], client.ask(ACTIVITY_PROMPT, url, max_tokens=170, timeout=90)

        futs = [ex.submit(work, f) for f in todo]
        for fut in as_completed(futs):
            try:
                rel, txt = fut.result()
            except Exception as exc:  # noqa: BLE001
                rel, txt = "?", f"__ERROR__ {exc}"
            readings[rel] = txt
            done += 1
            if done % 50 == 0:
                save_json(cfg.json_path("readings"), readings)
                print(f"  ... {done}/{len(todo)}")
    save_json(cfg.json_path("readings"), readings)
    print(f"[activities] done. cached: {len(readings)}")
