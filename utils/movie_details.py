"""Formatting helpers that turn a dataset row into display-ready values."""
from __future__ import annotations

import html


def format_year(value) -> str:
    try:
        return str(int(value))
    except (TypeError, ValueError):
        return "N/A"


def format_runtime(minutes) -> str:
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return "N/A"
    if m <= 0:
        return "N/A"
    h, rem = divmod(m, 60)
    return f"{h}h {rem:02d}m" if h else f"{rem}m"


def format_rating(value) -> str:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "N/A"
    return f"{v:.1f}/10" if v > 0 else "N/A"


def get_movie_details(row) -> dict:
    """Safe, display-ready dict for one movie (handles every missing field)."""
    genres = list(row.get("genres") or [])
    cast = list(row.get("cast") or [])
    return {
        "id": int(row["id"]),
        "title": row.get("title") or "Untitled",
        "tagline": row.get("tagline") or "",
        "year": format_year(row.get("release_year")),
        "runtime": format_runtime(row.get("runtime")),
        "rating": format_rating(row.get("vote_average")),
        "genres": genres,
        "overview": row.get("overview") or "No overview available.",
        "director": row.get("director") or "Unknown",
        "cast": cast,
    }


def chips_html(items: list[str], css_class: str = "mm-chip") -> str:
    return "".join(f'<span class="{css_class}">{html.escape(str(i))}</span>' for i in items)
