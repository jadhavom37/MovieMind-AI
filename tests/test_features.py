"""New feature tests for taste profile, mood search, feedback, explanations."""
import numpy as np
import pytest

from model.preprocess import DatasetNotFoundError
from model.recommender import (
    MovieNotFoundError,
    MovieRecommender,
    build_explanation,
    parse_mood_query,
)


@pytest.fixture(scope="session")
def rec():
    try:
        return MovieRecommender.from_artifacts(rebuild=False)
    except DatasetNotFoundError as exc:
        pytest.skip(str(exc))
    except Exception:
        try:
            return MovieRecommender.from_artifacts(rebuild=True)
        except DatasetNotFoundError as exc:
            pytest.skip(str(exc))


def _id_for(rec, title: str) -> int:
    return int(rec.movies.iloc[rec.get_index(title)]["id"])


def test_taste_profile_excludes_seeds_and_sorted(rec):
    seeds = [
        _id_for(rec, "Interstellar"),
        _id_for(rec, "The Dark Knight"),
        _id_for(rec, "Inception"),
    ]
    out = rec.taste_profile(seeds, top_n=10)
    assert 0 < len(out) <= 10
    seed_ids = set(seeds)
    assert all(int(i) not in seed_ids for i in out["id"])
    sims = out["similarity"].to_numpy()
    assert np.all(sims > 0)
    assert np.all(np.diff(sims) <= 1e-9)


def test_taste_profile_rejects_empty_and_unknown(rec):
    with pytest.raises(MovieNotFoundError):
        rec.taste_profile([], top_n=5)
    with pytest.raises(MovieNotFoundError):
        rec.taste_profile([999999999], top_n=5)


def test_mood_parse_runtime_decade_rating_negated_genre():
    parsed = parse_mood_query("dark sci-fi under 2 hours, highly rated, not horror")
    f = parsed["filters"]
    assert f["max_runtime"] == 120
    assert f["min_rating"] == 7.0
    assert "Science Fiction" in (f["genres"] or [])
    assert "Horror" in (f["exclude_genres"] or [])
    assert "dark" in parsed["matched_terms"] or "sci-fi" in parsed["matched_terms"]

    nineties = parse_mood_query("funny family movie from the 90s")
    assert nineties["filters"]["year_min"] == 1990
    assert nineties["filters"]["year_max"] == 1999


def test_mood_search_returns_results(rec):
    assert rec.vectorizer is not None
    out, parsed = rec.mood_search("dark sci-fi under 2 hours", top_n=8)
    assert "filters" in parsed
    if len(out):
        assert "similarity" in out.columns
        assert np.all(out["runtime"].dropna() <= 120)
        assert "explanation" in out.columns


def test_feedback_exclusion_removes_ids(rec):
    seed = _id_for(rec, "Interstellar")
    base = rec.taste_profile([seed], top_n=8)
    assert len(base) > 0
    banned = [int(base.iloc[0]["id"]), int(base.iloc[min(1, len(base) - 1)]["id"])]
    filtered = rec.taste_profile([seed], top_n=8, exclude_ids=banned)
    assert all(int(i) not in set(banned) for i in filtered["id"])

    mood, _ = rec.mood_search(
        "space adventure",
        top_n=8,
        exclude_ids=banned,
    )
    if len(mood):
        assert all(int(i) not in set(banned) for i in mood["id"])


def test_explanations_only_shared_metadata(rec):
    src = rec.movies.iloc[rec.get_index("The Dark Knight")]
    out = rec.recommend(title="The Dark Knight", top_n=5)
    assert "explanation" in out.columns
    for _, row in out.iterrows():
        exp = row["explanation"]
        src_genres = set(src["genres"])
        cand_genres = set(row["genres"] if isinstance(row["genres"], list) else [])
        for g in exp["shared_genres"]:
            assert g in src_genres and g in cand_genres
        if exp["shared_director"]:
            assert exp["shared_director"] == src["director"] == row["director"]
        src_cast = set(src["cast"])
        cand_cast = set(row["cast"] if isinstance(row["cast"], list) else [])
        for c in exp["shared_cast"]:
            assert c in src_cast and c in cand_cast
        src_kw = set(src["keywords"])
        cand_kw = set(row["keywords"] if isinstance(row["keywords"], list) else [])
        for k in exp["shared_keywords"]:
            assert k in src_kw and k in cand_kw


def test_build_explanation_empty_sources_mood():
    cand = {
        "genres": ["Drama"],
        "cast": [],
        "keywords": [],
        "director": "",
        "title": "X",
    }
    import pandas as pd
    series = pd.Series(cand)
    exp = build_explanation(
        series,
        [],
        mood_terms=["dark", "sci-fi"],
        applied_filters={"max_runtime": 120},
    )
    assert "dark" in exp["summary"] or "matched mood" in exp["summary"]
    assert exp["shared_genres"] == []


def test_popular_and_search_filter_before_limit(rec):
    horror = rec.popular(n=5, genres=["Horror"])
    assert len(horror) <= 5
    assert all("Horror" in g for g in horror["genres"])

    filtered = rec.search("the", limit=5, genres=["Comedy"], min_rating=7)
    assert len(filtered) <= 5
    for g in filtered["genres"]:
        assert "Comedy" in g
    if len(filtered):
        assert (filtered["vote_average"] >= 7).all()
