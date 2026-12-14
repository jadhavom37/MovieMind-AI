
"""Data loading and preprocessing for MovieMind AI.

Loads the TMDB 5000 movies + credits CSVs, merges them on movie id, parses the
JSON-like columns (genres, keywords, cast, crew) and builds one text column
("tags") that the TF-IDF vectorizer consumes.
"""
from __future__ import annotations

import ast
import json
import os
import re
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("MOVIEMIND_DATA_DIR", BASE_DIR / "data"))
MOVIES_CSV = DATA_DIR / "tmdb_5000_movies.csv"
CREDITS_CSV = DATA_DIR / "tmdb_5000_credits.csv"

KAGGLE_URL = "https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata"
TOP_CAST = 5

# Repeating genre tokens gives genre matches more influence in TF-IDF.
GENRE_WEIGHT = 8


class DatasetNotFoundError(FileNotFoundError):
    """Raised when the TMDB CSV files are missing."""


def _parse_list(value) -> list:
    """Parse a JSON/Python-literal list stored as a string. Never raises."""
    if isinstance(value, list):
        return value

    if not isinstance(value, str) or not value.strip():
        return []

    for parser in (json.loads, ast.literal_eval):
        try:
            parsed = parser(value)
            return parsed if isinstance(parsed, list) else []
        except (ValueError, SyntaxError):
            continue

    return []


def _names(value, limit: int | None = None) -> list[str]:
    names = [
        d["name"]
        for d in _parse_list(value)
        if isinstance(d, dict) and d.get("name")
    ]
    return names[:limit] if limit else names


def _director(crew) -> str:
    for member in _parse_list(crew):
        if (
            isinstance(member, dict)
            and member.get("job") == "Director"
            and member.get("name")
        ):
            return member["name"]

    return ""


def _clean_text(text: str) -> str:
    return re.sub(
        r"\s+",
        " ",
        re.sub(r"[^a-z0-9\s]", " ", str(text).lower())
    ).strip()


def _squash(name: str) -> str:
    """'Sam Worthington' -> 'samworthington' so each person/genre is ONE token."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def load_raw() -> tuple[pd.DataFrame, pd.DataFrame]:
    missing = [
        p for p in (MOVIES_CSV, CREDITS_CSV)
        if not p.exists()
    ]

    if missing:
        names = ", ".join(p.name for p in missing)
        raise DatasetNotFoundError(
            f"Missing dataset file(s): {names}. Download the TMDB 5000 Movie "
            f"Dataset from {KAGGLE_URL} and place both CSV files in: {DATA_DIR}"
        )

    return pd.read_csv(MOVIES_CSV), pd.read_csv(CREDITS_CSV)


def preprocess(movies: pd.DataFrame, credits: pd.DataFrame) -> pd.DataFrame:
    """Merge, clean and engineer features. Returns one row per movie."""
    credits = credits.rename(
        columns={"movie_id": "id"}
    )[["id", "cast", "crew"]]

    df = movies.merge(
        credits,
        on="id",
        how="inner"
    ).drop_duplicates(subset="id")

    df = df.dropna(subset=["title"]).copy()

    df["overview"] = df["overview"].fillna("")
    df["tagline"] = (
        df["tagline"].fillna("") if "tagline" in df else ""
    )

    df["genres"] = df["genres"].apply(_names)
    df["keywords"] = df["keywords"].apply(_names)
    df["director"] = df["crew"].apply(_director)
    df["cast"] = df["cast"].apply(
        lambda v: _names(v, TOP_CAST)
    )

    df["release_year"] = pd.to_datetime(
        df["release_date"],
        errors="coerce"
    ).dt.year.astype("Int64")

    for col in ("vote_average", "vote_count", "popularity"):
        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        ).fillna(0.0)

    df["runtime"] = pd.to_numeric(
        df["runtime"],
        errors="coerce"
    )

    def build_tags(row) -> str:
        # Movie overview
        parts = [_clean_text(row["overview"])]

        # Give genres additional weight in the recommendation model.
        genre_tokens = [
            _squash(g) for g in row["genres"]
        ]
        parts += genre_tokens * GENRE_WEIGHT

        # Other movie information
        parts += [
            _squash(k) for k in row["keywords"]
        ]

        parts += [
            _squash(c) for c in row["cast"]
        ]

        director = _squash(row["director"])
        parts += [director, director]

        return " ".join(p for p in parts if p)

    df["tags"] = df.apply(build_tags, axis=1)
    df = df[df["tags"].str.len() > 0]

    keep = [
        "id",
        "title",
        "overview",
        "tagline",
        "genres",
        "keywords",
        "cast",
        "director",
        "release_year",
        "vote_average",
        "vote_count",
        "runtime",
        "popularity",
        "tags",
    ]

    return df[keep].reset_index(drop=True)


def load_and_preprocess() -> pd.DataFrame:
    movies, credits = load_raw()
    return preprocess(movies, credits)
