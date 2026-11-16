"""Normalize movie rows into dictionaries the Streamlit UI can render."""

from __future__ import annotations

import pandas as pd

from utils.api import get_images


def movie_to_dict(row: pd.Series, include_images: bool = True) -> dict:
    movie_id = int(row["movie_id"])
    payload = {
        "movie_id": movie_id,
        "title": str(row.get("title") or "Untitled"),
        "year": str(row.get("year_display") or "Unknown"),
        "overview": str(row.get("overview") or "No overview available."),
        "genres": str(row.get("genres_display") or "Unknown"),
        "genres_list": list(row.get("genres_list") or []),
        "rating": float(row.get("vote_average") or 0),
        "vote_count": int(row.get("vote_count") or 0),
        "runtime": int(row.get("runtime") or 0),
        "director": str(row.get("director") or "Unknown"),
        "cast": str(row.get("cast_display") or "Unknown"),
        "popularity": float(row.get("popularity") or 0),
        "tagline": str(row.get("tagline") or ""),
        "poster": "",
        "backdrop": "",
    }
    if include_images:
        images = get_images(movie_id)
        payload["poster"] = images["poster"]
        payload["backdrop"] = images["backdrop"]
        if images.get("tagline") and not payload["tagline"]:
            payload["tagline"] = images["tagline"]
    return payload


def format_runtime(minutes: int) -> str:
    if not minutes:
        return "Unknown"
    hours, mins = divmod(int(minutes), 60)
    if hours and mins:
        return f"{hours}h {mins}m"
    if hours:
        return f"{hours}h"
    return f"{mins}m"


def similarity_percent(score: float) -> str:
    return f"{max(0.0, min(score, 1.0)) * 100:.1f}%"
