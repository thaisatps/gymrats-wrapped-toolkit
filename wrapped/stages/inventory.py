"""Stage 1 — inventory: scan prints, md5-dedup, write index.json."""
import hashlib
import os
from collections import defaultdict

from ..store import IMG_EXTS, load_json, save_json


def md5_file(path, chunk=1 << 20):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def run(cfg):
    root = cfg.prints_path
    index = load_json(cfg.json_path("index"), {"files": [], "md5_groups": {}})
    known = {f["rel"] for f in index["files"]}

    added = 0
    for person in sorted(os.listdir(root)):
        pdir = os.path.join(root, person)
        if not os.path.isdir(pdir):
            continue
        for dirpath, _, files in os.walk(pdir):
            for fn in sorted(files):
                if not fn.lower().endswith(IMG_EXTS):
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, root)
                if rel in known:
                    continue
                index["files"].append({
                    "person": person,
                    "rel": rel,
                    "md5": md5_file(full),
                    "size": os.path.getsize(full),
                })
                known.add(rel)
                added += 1

    groups = defaultdict(list)
    for f in index["files"]:
        groups[f["md5"]].append(f["rel"])
    index["md5_groups"] = {k: v for k, v in groups.items() if len(v) > 1}
    index["unique_count"] = len(index["md5_groups"]) + sum(
        1 for f in index["files"] if f["md5"] not in index["md5_groups"]
    )
    save_json(cfg.json_path("index"), index)

    dups = sum(len(v) - 1 for v in index["md5_groups"].values())
    print(f"[inventory] {len(index['files'])} files ({added} new) | "
          f"{index['unique_count']} unique | {dups} duplicate copies")

    for md5, rels in list(index["md5_groups"].items())[:5]:
        print(f"  dup: {len(rels)}x  ex: {rels[0]}")


def unique_files(cfg, index):
    """One representative file per md5 (first path wins)."""
    seen = set()
    out = []
    for f in index["files"]:
        if f["md5"] in seen:
            continue
        seen.add(f["md5"])
        out.append(f)
    return out
