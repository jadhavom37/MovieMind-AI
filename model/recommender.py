"""Content-based recommendation engine (no Streamlit code in here)."""
from __future__ import annotations

import difflib
import sys

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from model.preprocess import CREDITS_CSV, MOVIES_CSV
from model.train_model import ARTIFACT_PATH, load_artifacts, train


class MovieNotFoundError(ValueError):
    """Raised for unknown / empty titles or ids. Carries close-match suggestions."""

    def __init__(self, message: str, suggestions: list[str] | None = None):
        super().__init__(message)
        self.suggestions = suggestions or []


class MovieRecommender:
    def __init__(self, movies: pd.DataFrame, matrix):
        self.movies = movies.reset_index(drop=True)
        self.matrix = matrix
        self._titles_lower = self.movies["title"].str.lower().str.strip().to_numpy()
        self._id_to_idx = {int(i): n for n, i in enumerate(self.movies["id"])}
        self._genre_sets = [set(g) for g in self.movies["genres"]]

    @classmethod
    def from_artifacts(cls, rebuild: bool = False) -> "MovieRecommender":
        """Load the saved model, (re)training if missing or older than the CSVs."""
        stale = True
        if ARTIFACT_PATH.exists() and not rebuild:
            newest_csv = max(p.stat().st_mtime for p in (MOVIES_CSV, CREDITS_CSV) if p.exists()) \
                if MOVIES_CSV.exists() and CREDITS_CSV.exists() else 0
            stale = ARTIFACT_PATH.stat().st_mtime < newest_csv
        art = train(save=True) if stale else load_artifacts()
        return cls(art["movies"], art["matrix"])

    # ---------- lookup ----------
    def get_movie(self, movie_id: int) -> pd.Series:
        try:
            return self.movies.iloc[self._id_to_idx[int(movie_id)]]
        except (KeyError, TypeError, ValueError):
            raise MovieNotFoundError(f"No movie with id {movie_id!r}.")

    def get_movies(self, ids: list[int]) -> pd.DataFrame:
        idx = [self._id_to_idx[int(i)] for i in ids if int(i) in self._id_to_idx]
        return self.movies.iloc[idx]

    def _title_of(self, lowered: str) -> str:
        return self.movies.iloc[int(np.flatnonzero(self._titles_lower == lowered)[0])]["title"]

    def get_index(self, title: str) -> int:
        if not isinstance(title, str) or not title.strip():
            raise MovieNotFoundError("Please enter a movie title.")
        t = title.lower().strip()
        hits = np.flatnonzero(self._titles_lower == t)
        if hits.size == 0:
            close = difflib.get_close_matches(t, list(self._titles_lower), n=5, cutoff=0.6)
            raise MovieNotFoundError(f"Movie '{title}' was not found in the dataset.",
                                     [self._title_of(c) for c in close])
        return int(hits[np.argmax(self.movies["popularity"].to_numpy()[hits])])  # most popular if duplicates

    def search(self, query: str, limit: int = 20) -> pd.DataFrame:
        """Partial, case-insensitive title search. Empty query -> empty result."""
        if not isinstance(query, str) or not query.strip():
            return self.movies.iloc[0:0]
        q = query.lower().strip()
        mask = pd.Series(self._titles_lower).str.contains(q, regex=False).to_numpy()
        found = self.movies[mask].copy()
        found["_starts"] = [t.startswith(q) for t in self._titles_lower[mask]]
        found = found.sort_values(["_starts", "popularity"], ascending=[False, False])
        return found.drop(columns="_starts").head(limit)

    def suggest_titles(self, query: str, n: int = 5) -> list[str]:
        close = difflib.get_close_matches(str(query).lower().strip(), list(self._titles_lower), n=n, cutoff=0.5)
        return [self._title_of(c) for c in close]

    def popular(self, n: int = 10) -> pd.DataFrame:
        return self.movies.sort_values("popularity", ascending=False).head(n)

    def random_movie(self) -> pd.Series:
        return self.movies.iloc[int(np.random.randint(len(self.movies)))]

    # ---------- recommendation ----------
    def recommend(self, title: str | None = None, movie_id: int | None = None,
                  top_n: int = 10, genres: list[str] | None = None) -> pd.DataFrame:
        """Return the top_n most similar movies (selected movie excluded) with a
        `similarity` column in [0, 1], sorted high -> low. `genres` keeps only
        movies having at least one of the given genres."""
        if movie_id is not None:
            self.get_movie(movie_id)
            idx = self._id_to_idx[int(movie_id)]
        else:
            idx = self.get_index(title)

        scores = cosine_similarity(self.matrix[idx], self.matrix).ravel()
        scores[idx] = -1.0  # never recommend the selected movie
        if genres:
            wanted = set(genres)
            allowed = np.array([bool(g & wanted) for g in self._genre_sets])
            scores = np.where(allowed, scores, -1.0)

        order = np.argsort(-scores)[: max(int(top_n), 0)]
        order = [i for i in order if scores[i] > 0]
        result = self.movies.iloc[order].copy()
        result["similarity"] = scores[order]
        return result.reset_index(drop=True)


if __name__ == "__main__":
    rec = MovieRecommender.from_artifacts()
    titles = sys.argv[1:] or ["Interstellar", "Titanic", "The Dark Knight", "Finding Nemo", "The Conjuring"]
    for t in titles:
        try:
            out = rec.recommend(title=t, top_n=5)
            print(f"\n== {t} ==")
            for _, r in out.iterrows():
                print(f"  {r['similarity']*100:5.1f}%  {r['title']} ({r['release_year']})")
        except MovieNotFoundError as e:
            print(f"\n== {t} ==\n  {e} Suggestions: {e.suggestions}")
