"""Load, merge, and clean the TMDB 5000 movies and credits datasets."""

from __future__ import annotations

import ast
import gzip
import json
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
MOVIES_CSV = DATA_DIR / "tmdb_5000_movies.csv"
CREDITS_CSV = DATA_DIR / "tmdb_5000_credits.csv"
CATALOG_FILE = DATA_DIR / "catalog.json.gz"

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


def extract_director(crew_value) -> str:
    for person in _parse_json_column(crew_value):
        if isinstance(person, dict) and person.get("job") == "Director":
            return str(person.get("name", "")).strip()
    return ""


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


def _add_display_columns(df: pd.DataFrame) -> pd.DataFrame:
    df["genres_display"] = df["genres_list"].apply(lambda names: ", ".join(names) if names else "Unknown")
    df["cast_display"] = df["cast_list"].apply(lambda names: ", ".join(names) if names else "Unknown")
    df["year"] = (
        pd.to_datetime(df["release_date"], errors="coerce").dt.year.astype("Int64")
    )
    df["year_display"] = df["year"].apply(lambda value: str(int(value)) if pd.notna(value) else "Unknown")
    return df


def preprocess_movies(raw: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return a cleaned catalog ready for feature building."""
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
    df = df[df["title"].str.strip().ne("")].reset_index(drop=True)
    return _add_display_columns(df)


def _stored_columns(catalog: pd.DataFrame) -> pd.DataFrame:
    columns = ["movie_id", "title", "overview", "tagline", "release_date", "vote_average", "vote_count",
               "popularity", "runtime", "genres_list", "keywords_list", "cast_list", "director"]
    return catalog[columns]


def save_catalog(catalog: pd.DataFrame) -> None:
    """Write the compact copy that deployments use in place of the 45 MB of CSV files."""
    payload = _stored_columns(catalog).to_dict("list")
    CATALOG_FILE.write_bytes(gzip.compress(json.dumps(payload, ensure_ascii=False).encode("utf-8"), 9, mtime=0))


def get_movie_catalog() -> pd.DataFrame:
    """The compact catalog, or one built from the Kaggle files when it is missing."""
    if CATALOG_FILE.exists():
        return _add_display_columns(pd.DataFrame(json.loads(gzip.decompress(CATALOG_FILE.read_bytes()))))
    return preprocess_movies()


if __name__ == "__main__":
    save_catalog(preprocess_movies())
    print(f"Saved {CATALOG_FILE}")
