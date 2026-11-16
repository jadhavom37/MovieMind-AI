"""Load, merge, and clean the TMDB 5000 movies and credits datasets."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
MOVIES_CSV = DATA_DIR / "tmdb_5000_movies.csv"
CREDITS_CSV = DATA_DIR / "tmdb_5000_credits.csv"

GENRE_OPTIONS = [
    "Action",
    "Adventure",
    "Comedy",
    "Drama",
    "Horror",
    "Romance",
    "Science Fiction",
    "Thriller",
    "Animation",
]


class DatasetNotFoundError(FileNotFoundError):
    """Raised when the TMDB CSV files are missing."""


def _parse_json_column(value):
    """Parse TMDB JSON-like list columns into Python objects."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    if isinstance(value, list):
        return value
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return []
    for loader in (json.loads, ast.literal_eval):
        try:
            parsed = loader(text)
            return parsed if isinstance(parsed, list) else []
        except (json.JSONDecodeError, ValueError, SyntaxError, TypeError, MemoryError):
            continue
    return []


def _names_from_records(value, key: str = "name", limit: int | None = None) -> list[str]:
    records = _parse_json_column(value)
    names: list[str] = []
    for record in records:
        if not isinstance(record, dict):
            continue
        name = str(record.get(key, "")).strip()
        if name:
            names.append(name)
        if limit is not None and len(names) >= limit:
            break
    return names


def _collapse_token(text: str) -> str:
    """Remove spaces so multi-word names stay one TF-IDF token."""
    return re.sub(r"\s+", "", text)


def extract_director(crew_value) -> str:
    for person in _parse_json_column(crew_value):
        if isinstance(person, dict) and person.get("job") == "Director":
            return str(person.get("name", "")).strip()
    return ""


def _clean_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def build_soup(row: pd.Series) -> str:
    genres = [_collapse_token(name).lower() for name in row["genres_list"]]
    keywords = [_collapse_token(name).lower() for name in row["keywords_list"][:12]]
    cast = [_collapse_token(name).lower() for name in row["cast_list"][:4]]
    director = _collapse_token(row["director"]).lower() if row["director"] else ""
    overview = _clean_text(str(row.get("overview") or ""))
    parts: list[str] = []
    parts.extend(genres * 3)
    parts.extend(keywords * 2)
    parts.extend(cast)
    if director:
        parts.extend([director] * 3)
    if overview:
        parts.append(overview)
    return " ".join(parts)


def load_raw_movies() -> pd.DataFrame:
    """Load and merge movies + credits on TMDB movie id."""
    if not MOVIES_CSV.exists() or not CREDITS_CSV.exists():
        missing = [str(path) for path in (MOVIES_CSV, CREDITS_CSV) if not path.exists()]
        raise DatasetNotFoundError(
            "TMDB dataset files are missing: "
            + ", ".join(missing)
            + ". Download tmdb_5000_movies.csv and tmdb_5000_credits.csv from "
            "https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata "
            "and place them in the data/ folder."
        )

    movies = pd.read_csv(MOVIES_CSV)
    credits = pd.read_csv(CREDITS_CSV)

    movies = movies.rename(columns={"id": "movie_id"})
    if "title" in credits.columns:
        credits = credits.drop(columns=["title"])

    merged = movies.merge(credits, on="movie_id", how="inner")
    merged = merged.drop_duplicates(subset=["movie_id"]).reset_index(drop=True)
    return merged


def preprocess_movies(raw: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return a cleaned catalog with a combined text feature column."""
    df = load_raw_movies() if raw is None else raw.copy()

    text_cols = ["overview", "tagline", "title", "release_date"]
    for column in text_cols:
        if column in df.columns:
            df[column] = df[column].fillna("")

    numeric_defaults = {
        "vote_average": 0.0,
        "vote_count": 0,
        "popularity": 0.0,
        "runtime": 0.0,
    }
    for column, default in numeric_defaults.items():
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce").fillna(default)

    df["genres_list"] = df["genres"].apply(_names_from_records)
    df["keywords_list"] = df.get("keywords", "").apply(_names_from_records)
    df["cast_list"] = df["cast"].apply(lambda value: _names_from_records(value, limit=5))
    df["director"] = df["crew"].apply(extract_director)
    df["genres_display"] = df["genres_list"].apply(lambda names: ", ".join(names) if names else "Unknown")
    df["cast_display"] = df["cast_list"].apply(lambda names: ", ".join(names) if names else "Unknown")
    df["year"] = (
        pd.to_datetime(df["release_date"], errors="coerce").dt.year.astype("Int64")
    )
    df["year_display"] = df["year"].apply(lambda value: str(int(value)) if pd.notna(value) else "Unknown")
    df["soup"] = df.apply(build_soup, axis=1)
    df = df[df["title"].str.strip().ne("")].copy()
    df = df[df["soup"].str.strip().ne("")].reset_index(drop=True)
    return df


def get_movie_catalog() -> pd.DataFrame:
    """Convenience wrapper used by the trainer and recommender."""
    return preprocess_movies()
