"""TMDB API helpers. Fails soft: no key / no network -> placeholder posters."""
from __future__ import annotations

import base64
import html
import os
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor

import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional at runtime
    pass

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"
REQUEST_TIMEOUT = 5
COOLDOWN_SECONDS = 60

_cache: dict[int, dict] = {}
_disabled_until = 0.0


def get_api_key() -> str | None:
    key = os.getenv("TMDB_API_KEY", "").strip()
    return None if not key or key.startswith("your_") else key


def is_api_configured() -> bool:
    return get_api_key() is not None


def fetch_images(tmdb_id: int) -> dict:
    """Return {'poster': url|None, 'backdrop': url|None}. Never raises."""
    global _disabled_until
    empty = {"poster": None, "backdrop": None}
    key = get_api_key()
    if key is None or time.time() < _disabled_until:
        return dict(empty)
    tmdb_id = int(tmdb_id)
    if tmdb_id in _cache:
        return _cache[tmdb_id]

    headers, params = {}, {}
    if len(key) > 40:  # v4 read-access token
        headers["Authorization"] = f"Bearer {key}"
    else:              # v3 api key
        params["api_key"] = key
    try:
        resp = requests.get(f"{TMDB_API_BASE}/movie/{tmdb_id}", params=params,
                            headers=headers, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 404:
            _cache[tmdb_id] = dict(empty)
            return dict(empty)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError):
        _disabled_until = time.time() + COOLDOWN_SECONDS  # back off, don't hammer a dead API
        return dict(empty)

    poster, backdrop = data.get("poster_path"), data.get("backdrop_path")
    result = {
        "poster": f"{TMDB_IMAGE_BASE}/w500{poster}" if poster else None,
        "backdrop": f"{TMDB_IMAGE_BASE}/w1280{backdrop}" if backdrop else None,
    }
    _cache[tmdb_id] = result
    return result


def fetch_many(tmdb_ids: list[int], max_workers: int = 8) -> dict[int, dict]:
    ids = [int(i) for i in tmdb_ids]
    if not is_api_configured() or not ids:
        return {i: {"poster": None, "backdrop": None} for i in ids}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return dict(zip(ids, pool.map(fetch_images, ids)))


def placeholder_poster(title: str, width: int = 300, height: int = 450) -> str:
    """Self-contained SVG data-URI poster shown when no real poster exists."""
    lines = textwrap.wrap(str(title or "Unknown"), 16)[:4] or ["Unknown"]
    start_y = height // 2 - (len(lines) - 1) * 16
    text = "".join(
        f'<text x="{width // 2}" y="{start_y + i * 32}" fill="#e8e9f3" font-family="Arial,sans-serif" '
        f'font-size="24" font-weight="bold" text-anchor="middle">{html.escape(line)}</text>'
        for i, line in enumerate(lines)
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#1a1440"/><stop offset="1" stop-color="#05060f"/></linearGradient></defs>'
        f'<rect width="{width}" height="{height}" fill="url(#g)"/>'
        f'<text x="{width // 2}" y="70" fill="#8b5cf6" font-size="40" text-anchor="middle">&#127916;</text>'
        f'{text}</svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
