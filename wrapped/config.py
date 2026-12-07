"""Config loading: config.yaml -> dict-like object with defaults."""
import os

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


DEFAULTS = {
    "year": 2026,
    "prints_dir": "./prints",
    "out_dir": "./data",
    "people": [],
    "official_totals": {},
    "december_days": 5,
    "vision": {
        "provider": "openai",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "api_key_env": "VISION_API_KEY",
        "max_workers": 6,
        "image_scale": 0.6,
    },
}

MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


class Config(dict):
    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    @property
    def prints_path(self):
        return os.path.abspath(self["prints_dir"])

    @property
    def out_path(self):
        p = os.path.abspath(self["out_dir"])
        os.makedirs(p, exist_ok=True)
        return p

    def person_folder(self, person):
        for p in self["people"]:
            if p["folder"] == person or p["name"] == person:
                return p["folder"]
        return person

    def person_name(self, folder):
        for p in self["people"]:
            if p["folder"] == folder:
                return p["name"]
        return folder

    def json_path(self, name):
        return os.path.join(self.out_path, f"{name}.json")


def deep_merge(base, override):
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load(path="config.yaml"):
    if not os.path.exists(path):
        raise SystemExit(
            f"config not found: {path}\nCopy config.example.yaml to config.yaml and edit it."
        )
    if yaml is None:
        raise SystemExit("PyYAML is required: pip install pyyaml")
    with open(path) as f:
        user = yaml.safe_load(f) or {}
    return Config(deep_merge(DEFAULTS, user))
