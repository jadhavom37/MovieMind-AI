"""Run with:  pytest -v   (requires the real TMDB CSVs in data/)."""
import numpy as np
import pytest

from model.preprocess import DatasetNotFoundError
from model.recommender import MovieNotFoundError, MovieRecommender

TITLES = ["Interstellar", "Titanic", "The Dark Knight", "Finding Nemo", "The Conjuring"]


@pytest.fixture(scope="session")
def rec():
    try:
        return MovieRecommender.from_artifacts(rebuild=True)
    except DatasetNotFoundError as exc:
        pytest.skip(str(exc))


@pytest.mark.parametrize("title", TITLES)
def test_recommendations_basic(rec, title):
    out = rec.recommend(title=title, top_n=10)
    assert 0 < len(out) <= 10
    assert title.lower() not in out["title"].str.lower().tolist()          # selected movie excluded
    sims = out["similarity"].to_numpy()
    assert np.all(sims > 0) and np.all(sims <= 1.0 + 1e-9)                   # valid cosine range
    assert np.all(np.diff(sims) <= 1e-12)                                     # sorted descending


@pytest.mark.parametrize("title", TITLES)
def test_recommendations_are_relevant(rec, title):
    source = set(rec.movies.iloc[rec.get_index(title)]["genres"])
    out = rec.recommend(title=title, top_n=10)
    shared = sum(bool(source & set(g)) for g in out["genres"])
    assert shared >= 5, "at least half of the results should share a genre"


def test_dark_knight_returns_batman_films(rec):
    titles = " ".join(rec.recommend(title="The Dark Knight", top_n=10)["title"])
    assert "Batman" in titles


def test_different_movies_give_different_results(rec):
    lists = [tuple(rec.recommend(title=t, top_n=10)["title"]) for t in TITLES]
    assert len(set(lists)) == len(TITLES)


def test_similarity_score_matches_manual_cosine(rec):
    i = rec.get_index("Interstellar")
    out = rec.recommend(title="Interstellar", top_n=1).iloc[0]
    j = rec.get_index(out["title"])
    a, b = rec.matrix[i].toarray().ravel(), rec.matrix[j].toarray().ravel()
    manual = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
    assert out["similarity"] == pytest.approx(manual, abs=1e-6)


def test_genre_filter(rec):
    out = rec.recommend(title="Titanic", top_n=10, genres=["Romance"])
    assert len(out) > 0 and all("Romance" in g for g in out["genres"])


@pytest.mark.parametrize("bad", ["", "   ", "zzzz not a movie", None, 123])
def test_invalid_titles_handled(rec, bad):
    with pytest.raises(MovieNotFoundError):
        rec.recommend(title=bad)


def test_partial_search(rec):
    assert not rec.search("inter").empty
    assert rec.search("").empty
    assert rec.search("qqqqqzzzz").empty
