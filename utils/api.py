"""TMDB API helpers for posters and backdrops. Never crash if the API is down."""

from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import requests
from dotenv import load_dotenv

load_dotenv()

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"
PLACEHOLDER_POSTER = "https://placehold.co/500x750/14141f/c9b6ff/png?text=MovieMind%20AI"
PLACEHOLDER_BACKDROP = "https://placehold.co/1280x720/0b0b12/7c5cff/png?text=MovieMind%20AI"
REQUEST_TIMEOUT = 6
RETRY_AFTER = 60  # seconds before a failed lookup is tried again
EXAMPLE_KEY = "your_tmdb_api_key_here"

_cache: dict[int, tuple[float, dict]] = {}  # id -> (expires at, payload)
_lock = Lock()


def _load_paths() -> dict[int, list[str | None]]:
    """Image paths collected by model/posters.py, so most films need no API call."""
    try:
        saved = json.loads((Path(__file__).resolve().parent.parent / "data" / "posters.json").read_text(encoding="utf-8"))
        return {int(movie_id): paths for movie_id, paths in saved.items()}
    except (OSError, ValueError):
        return {}


SAVED_PATHS = _load_paths()


def get_tmdb_api_key() -> str | None:
    key = os.getenv("TMDB_API_KEY", "").strip()
    return key if key and key != EXAMPLE_KEY else None


def api_is_configured() -> bool:
    return get_tmdb_api_key() is not None


def images_available() -> bool:
    return bool(SAVED_PATHS) or api_is_configured()


def _request_movie(tmdb_id: int, api_key: str) -> dict | None:
    """The payload, {} if TMDB has no such movie, or None on a temporary failure."""
    try:
        response = requests.get(
            f"{TMDB_API_BASE}/movie/{tmdb_id}",
            params={"api_key": api_key, "language": "en-US"},
            timeout=REQUEST_TIMEOUT,
        )
        if response.status_code == 404:
            return {}
        if response.status_code != 200:
            return None
        data = response.json()
        return data if isinstance(data, dict) else None
    except (requests.RequestException, ValueError):
        return None


def fetch_tmdb_movie(tmdb_id: int) -> dict:
    """Return the TMDB payload or an empty dict. Failures are retried after a minute."""
    api_key = get_tmdb_api_key()
    if not api_key or not tmdb_id:
        return {}
    tmdb_id = int(tmdb_id)
    with _lock:
        expires, payload = _cache.get(tmdb_id, (0.0, {}))
    if time.monotonic() < expires:
        return payload
    data = _request_movie(tmdb_id, api_key)
    expires = time.monotonic() + RETRY_AFTER if data is None else float("inf")
    with _lock:
        _cache[tmdb_id] = (expires, data or {})
    return data or {}


def prefetch_images(tmdb_ids: list[int]) -> None:
    """Warm the cache for a whole grid at once instead of one poster at a time."""
    missing = [tmdb_id for tmdb_id in tmdb_ids if tmdb_id not in SAVED_PATHS]
    if api_is_configured() and missing:
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(fetch_tmdb_movie, missing))


def _image_url(path: str | None, size: str, placeholder: str | None) -> str | None:
    return f"{TMDB_IMAGE_BASE}/{size}{path}" if path else placeholder


def get_image_urls(tmdb_id: int) -> dict[str, str | None]:
    """Real image URLs only; None where TMDB has nothing."""
    poster, backdrop = SAVED_PATHS.get(int(tmdb_id)) or (None, None)
    if not poster and not backdrop:
        data = fetch_tmdb_movie(tmdb_id)
        poster, backdrop = data.get("poster_path"), data.get("backdrop_path")
    return {"poster": _image_url(poster, "w500", None), "backdrop": _image_url(backdrop, "w1280", None)}


def get_images(tmdb_id: int) -> dict[str, str]:
    """Image URLs with placeholders, for the Streamlit app."""
    urls = get_image_urls(tmdb_id)
    return {
        "poster": urls["poster"] or PLACEHOLDER_POSTER,
        "backdrop": urls["backdrop"] or PLACEHOLDER_BACKDROP,
    }
