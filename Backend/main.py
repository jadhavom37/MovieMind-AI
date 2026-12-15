
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from model.recommender import MovieRecommender, MovieNotFoundError
from utils.api import (
    fetch_many,
    is_api_configured,
    placeholder_poster,
)

app = FastAPI(
    title="MovieMind AI API",
    description="AI-powered movie discovery and recommendation backend",
    version="2.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

recommender: MovieRecommender | None = None


class TasteProfileRequest(BaseModel):
    movie_ids: list[int] = Field(..., min_length=1, max_length=10)
    limit: int = Field(default=12, ge=1, le=50)
    exclude_ids: list[int] = Field(default_factory=list)
    liked_ids: list[int] = Field(default_factory=list)
    disliked_ids: list[int] = Field(default_factory=list)
    genres: list[str] | None = None
    min_rating: float | None = None
    max_runtime: float | None = None
    year_min: int | None = None
    year_max: int | None = None
    sort_by: str = "relevance"


class MoodSearchRequest(BaseModel):
    query: str
    limit: int = Field(default=12, ge=1, le=50)
    exclude_ids: list[int] = Field(default_factory=list)
    liked_ids: list[int] = Field(default_factory=list)
    disliked_ids: list[int] = Field(default_factory=list)
    sort_by: str = "relevance"


def get_recommender() -> MovieRecommender:
    global recommender

    if recommender is None:
        recommender = MovieRecommender.from_artifacts()

    return recommender


def clean_value(value: Any) -> Any:
    if value is None:
        return None

    if isinstance(value, dict):
        return {str(k): clean_value(v) for k, v in value.items()}

    if isinstance(value, (list, tuple)):
        return [clean_value(v) for v in value]

    if isinstance(value, np.ndarray):
        return [clean_value(v) for v in value.tolist()]

    if isinstance(value, np.integer):
        return int(value)

    if isinstance(value, (np.floating, float)):
        number = float(value)
        return number if math.isfinite(number) else None

    if isinstance(value, np.bool_):
        return bool(value)

    if pd.isna(value):
        return None

    return value


def serialize_movie(movie: pd.Series) -> dict:
    return {
        str(key): clean_value(value)
        for key, value in movie.to_dict().items()
    }


def enrich_movies(movies: list[dict]) -> list[dict]:
    if not movies:
        return []

    tmdb_ids = []

    for movie in movies:
        try:
            tmdb_ids.append(int(movie["id"]))
        except (KeyError, TypeError, ValueError):
            pass

    images = {}

    if is_api_configured() and tmdb_ids:
        images = fetch_many(tmdb_ids)

    for movie in movies:
        try:
            movie_id = int(movie["id"])
        except (KeyError, TypeError, ValueError):
            movie_id = None

        image_data = images.get(
            movie_id,
            {"poster": None, "backdrop": None},
        )

        poster = image_data.get("poster")
        backdrop = image_data.get("backdrop")

        movie["poster_url"] = (
            poster or placeholder_poster(movie.get("title", "Unknown"))
        )
        movie["backdrop_url"] = backdrop
        movie["has_poster"] = poster is not None

    return movies


def dataframe_to_movies(dataframe: pd.DataFrame) -> list[dict]:
    movies = [
        serialize_movie(row)
        for _, row in dataframe.iterrows()
    ]

    return enrich_movies(movies)


def filter_kwargs(
    genres: list[str] | None = None,
    min_rating: float | None = None,
    max_runtime: float | None = None,
    year_min: int | None = None,
    year_max: int | None = None,
    sort_by: str = "relevance",
) -> dict:
    return {
        "genres": genres,
        "min_rating": min_rating,
        "max_runtime": max_runtime,
        "year_min": year_min,
        "year_max": year_max,
        "sort_by": sort_by or "relevance",
    }


@app.get("/")
def home():
    return {
        "message": "Welcome to MovieMind AI API",
        "status": "running",
        "application": "MovieMind AI",
    }


@app.get("/api/health")
def health_check():
    try:
        model = get_recommender()

        return {
            "status": "healthy",
            "application": "MovieMind AI",
            "model_loaded": True,
            "dataset_count": len(model.movies),
            "tmdb_configured": is_api_configured(),
        }

    except Exception as error:
        return {
            "status": "error",
            "application": "MovieMind AI",
            "model_loaded": False,
            "error": str(error),
        }


@app.get("/api/movies/popular")
def get_popular_movies(
    limit: int = Query(default=20, ge=1, le=100),
    genres: list[str] | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0, le=10),
    max_runtime: float | None = Query(default=None, ge=1),
    year_min: int | None = Query(default=None, ge=1900, le=2100),
    year_max: int | None = Query(default=None, ge=1900, le=2100),
    sort_by: str = Query(default="relevance"),
):
    model = get_recommender()
    movies = model.popular(
        n=limit,
        **filter_kwargs(genres, min_rating, max_runtime, year_min, year_max, sort_by),
    )

    return {
        "total": len(movies),
        "movies": dataframe_to_movies(movies),
    }


@app.get("/api/movies/random")
def get_random_movie():
    model = get_recommender()

    movie = model.random_movie()

    return enrich_movies([serialize_movie(movie)])[0]


@app.get("/api/movies/search")
def search_movies(
    q: str = Query(default=""),
    limit: int = Query(default=20, ge=1, le=100),
    genres: list[str] | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0, le=10),
    max_runtime: float | None = Query(default=None, ge=1),
    year_min: int | None = Query(default=None, ge=1900, le=2100),
    year_max: int | None = Query(default=None, ge=1900, le=2100),
    sort_by: str = Query(default="relevance"),
):
    model = get_recommender()

    if not q.strip():
        return {
            "query": q,
            "total": 0,
            "movies": [],
        }

    results = model.search(
        q,
        limit=limit,
        **filter_kwargs(genres, min_rating, max_runtime, year_min, year_max, sort_by),
    )

    return {
        "query": q,
        "total": len(results),
        "movies": dataframe_to_movies(results),
    }


@app.get("/api/movies/genres")
def get_genres():
    model = get_recommender()

    genres = sorted({
        genre
        for movie_genres in model.movies["genres"]
        if isinstance(movie_genres, list)
        for genre in movie_genres
    })

    return {"genres": genres}


@app.get("/api/movies/{movie_id}/recommendations")
def get_recommendations(
    movie_id: int,
    limit: int = Query(default=10, ge=1, le=50),
    genres: list[str] | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0, le=10),
    max_runtime: float | None = Query(default=None, ge=1),
    year_min: int | None = Query(default=None, ge=1900, le=2100),
    year_max: int | None = Query(default=None, ge=1900, le=2100),
    sort_by: str = Query(default="relevance"),
    exclude_ids: list[int] | None = Query(default=None),
):
    model = get_recommender()

    try:
        selected_movie = model.get_movie(movie_id)

        results = model.recommend(
            movie_id=movie_id,
            top_n=limit,
            genres=genres,
            min_rating=min_rating,
            max_runtime=max_runtime,
            year_min=year_min,
            year_max=year_max,
            sort_by=sort_by,
            exclude_ids=exclude_ids,
        )

        return {
            "selected_movie": serialize_movie(selected_movie),
            "total": len(results),
            "recommendations": dataframe_to_movies(results),
        }

    except MovieNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail={
                "message": str(error),
                "suggestions": error.suggestions,
            },
        )


@app.get("/api/movies/{movie_id}")
def get_movie_details(movie_id: int):
    model = get_recommender()

    try:
        movie = model.get_movie(movie_id)
        result = enrich_movies([serialize_movie(movie)])

        return result[0]

    except MovieNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )


@app.get("/api/suggestions")
def get_title_suggestions(
    q: str = Query(default=""),
):
    model = get_recommender()

    if not q.strip():
        return {"suggestions": []}

    return {
        "suggestions": model.suggest_titles(q, n=5),
    }


@app.post("/api/recommendations/taste-profile")
def taste_profile_recommendations(body: TasteProfileRequest):
    model = get_recommender()

    try:
        results = model.taste_profile(
            body.movie_ids,
            top_n=body.limit,
            exclude_ids=body.exclude_ids,
            liked_ids=body.liked_ids,
            disliked_ids=body.disliked_ids,
            genres=body.genres,
            min_rating=body.min_rating,
            max_runtime=body.max_runtime,
            year_min=body.year_min,
            year_max=body.year_max,
            sort_by=body.sort_by,
        )
        seeds = dataframe_to_movies(model.get_movies(body.movie_ids))
        return {
            "seeds": seeds,
            "total": len(results),
            "recommendations": dataframe_to_movies(results),
        }
    except MovieNotFoundError as error:
        raise HTTPException(
            status_code=400,
            detail={
                "message": str(error),
                "suggestions": error.suggestions,
            },
        )


@app.post("/api/movies/mood-search")
def mood_search_movies(body: MoodSearchRequest):
    model = get_recommender()

    if not body.query.strip():
        return {
            "query": body.query,
            "applied_filters": {},
            "matched_terms": [],
            "total": 0,
            "movies": [],
        }

    results, parsed = model.mood_search(
        body.query,
        top_n=body.limit,
        exclude_ids=body.exclude_ids,
        liked_ids=body.liked_ids,
        disliked_ids=body.disliked_ids,
        sort_by=body.sort_by,
    )

    applied = {k: v for k, v in parsed.get("filters", {}).items() if v is not None}

    return {
        "query": body.query,
        "applied_filters": applied,
        "matched_terms": parsed.get("matched_terms", []),
        "total": len(results),
        "movies": dataframe_to_movies(results),
    }
