"""Provider-agnostic vision client (OpenAI-compatible or Anthropic), via plain HTTP."""
import base64
import io
import os
import time

import requests

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


class VisionClient:
    def __init__(self, provider="openai", base_url="https://api.openai.com/v1",
                 model="gpt-4o-mini", api_key=None, max_retries=3):
        self.provider = provider
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.max_retries = max_retries

    @classmethod
    def from_cfg(cls, cfg, api_key=None):
        v = cfg["vision"]
        key = api_key or os.environ.get(v.get("api_key_env", "VISION_API_KEY"), "")
        return cls(provider=v.get("provider", "openai"),
                   base_url=v.get("base_url", "https://api.openai.com/v1"),
                   model=v.get("model", "gpt-4o-mini"),
                   api_key=key)

    # ----- image helpers -----
    @staticmethod
    def encode_image(path, scale=0.6, quality=85):
        """Return a data URL (jpeg, downscaled) for the image at path."""
        if Image is None:
            raise RuntimeError("Pillow is required: pip install pillow")
        img = Image.open(path).convert("RGB")
        if scale and scale != 1.0:
            w, h = img.size
            img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

    # ----- chat -----
    def ask(self, prompt, image_data_url, max_tokens=400, timeout=120):
        last_err = None
        for attempt in range(self.max_retries):
            try:
                if self.provider == "anthropic":
                    return self._ask_anthropic(prompt, image_data_url, max_tokens, timeout)
                return self._ask_openai(prompt, image_data_url, max_tokens, timeout)
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"vision call failed after {self.max_retries} tries: {last_err}")

    def _ask_openai(self, prompt, data_url, max_tokens, timeout):
        r = requests.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                }],
            },
            timeout=timeout,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()

    def _ask_anthropic(self, prompt, data_url, max_tokens, timeout):
        b64 = data_url.split(",", 1)[1]
        r = requests.post(
            f"{self.base_url}/messages",
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {
                            "type": "base64", "media_type": "image/jpeg", "data": b64}},
                        {"type": "text", "text": prompt},
                    ],
                }],
            },
            timeout=timeout,
        )
        r.raise_for_status()
        return r.json()["content"][0]["text"].strip()
