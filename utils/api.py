"""TMDB API helpers for posters and backdrops. Never crash if the API is down."""

from __future__ import annotations

import os
from functools import lru_cache

import requests
from dotenv import load_dotenv

load_dotenv()

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"
PLACEHOLDER_POSTER = (
    "https://placehold.co/500x750/14141f/c9b6ff/png?text=MovieMind%20AI"
)
PLACEHOLDER_BACKDROP = (
    "https://placehold.co/1280x720/0b0b12/7c5cff/png?text=MovieMind%20AI"
)
REQUEST_TIMEOUT = 6


def get_tmdb_api_key() -> str | None:
    key = os.getenv("TMDB_API_KEY", "").strip()
    return key or None


def api_is_configured() -> bool:
    return get_tmdb_api_key() is not None


@lru_cache(maxsize=512)
def fetch_tmdb_movie(tmdb_id: int) -> dict:
    """Return TMDB movie payload or an empty dict on any failure."""
    api_key = get_tmdb_api_key()
    if not api_key or not tmdb_id:
        return {}
    try:
        response = requests.get(
            f"{TMDB_API_BASE}/movie/{int(tmdb_id)}",
            params={"api_key": api_key, "language": "en-US"},
            timeout=REQUEST_TIMEOUT,
        )
        if response.status_code != 200:
            return {}
        data = response.json()
        return data if isinstance(data, dict) else {}
    except (requests.RequestException, ValueError, TypeError):
        return {}


def _image_url(path: str | None, size: str, placeholder: str) -> str:
    if not path:
        return placeholder
    return f"{TMDB_IMAGE_BASE}/{size}{path}"


def get_poster_url(tmdb_id: int, size: str = "w500") -> str:
    data = fetch_tmdb_movie(int(tmdb_id))
    return _image_url(data.get("poster_path"), size, PLACEHOLDER_POSTER)


def get_backdrop_url(tmdb_id: int, size: str = "w1280") -> str:
    data = fetch_tmdb_movie(int(tmdb_id))
    return _image_url(data.get("backdrop_path"), size, PLACEHOLDER_BACKDROP)


def get_images(tmdb_id: int) -> dict[str, str]:
    data = fetch_tmdb_movie(int(tmdb_id))
    return {
        "poster": _image_url(data.get("poster_path"), "w500", PLACEHOLDER_POSTER),
        "backdrop": _image_url(data.get("backdrop_path"), "w1280", PLACEHOLDER_BACKDROP),
        "tagline": str(data.get("tagline") or ""),
        "homepage": str(data.get("homepage") or ""),
    }
