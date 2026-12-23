"""Content-based movie recommendation engine."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from model.daily import DailyPicker
from model.preprocess import DatasetNotFoundError, GENRE_OPTIONS, get_movie_catalog
from model.search import TitleSearch
from model.text import normalize
from model.train_model import RecommendationModel, train_recommendation_model

QUALITY_SHARE = 0.35  # how much of a score depends on ratings and votes
DIVERSITY = 0.25  # penalty for resembling a film that is already in the list
CANDIDATES = 80


@dataclass
class Recommendation:
    movie_id: int
    title: str
    similarity: float
    year: str
    genres: str
    vote_average: float
    overview: str
    director: str
    reasons: list[str] = field(default_factory=list)


class MovieRecommender:
    """Search movies, find similar titles, and score films against a taste profile."""

    def __init__(self, model: RecommendationModel):
        self.model = model
        self.movies = model.movies
        self.search = TitleSearch(self.movies)
        self.daily = DailyPicker(self.movies)
        self._index_by_id = {int(movie_id): i for i, movie_id in enumerate(self.movies["movie_id"])}
        self._keyword_counts = self.movies["keywords_list"].explode().value_counts().to_dict()

    @classmethod
    def load(cls) -> "MovieRecommender":
        return cls(train_recommendation_model(get_movie_catalog()))

    def index_of(self, movie_id: int) -> int | None:
        return self._index_by_id.get(int(movie_id))

    def search_titles(self, query: str, limit: int = 20, genre: str | None = None) -> pd.DataFrame:
        """Best matches first. The genre filter applies before the limit."""
        results = self.movies.iloc[self.search.rank(query)]
        return self.filter_by_genre(results, genre).head(limit)

    def get_movie_by_id(self, movie_id: int) -> pd.Series | None:
        index = self.index_of(movie_id)
        return None if index is None else self.movies.iloc[index]

    def get_movie_by_title(self, title: str) -> pd.Series | None:
        """Exact title, ignoring case and punctuation. Popularity settles duplicates."""
        key = normalize(title)
        ranked = self.search.rank(title)
        if key and ranked and self.search.titles[ranked[0]] == key:
            return self.movies.iloc[ranked[0]]
        return None

    def featured_movies(self, limit: int = 12) -> pd.DataFrame:
        return self.movies.sort_values(
            by=["popularity", "vote_count", "vote_average"], ascending=False
        ).head(limit)

    def random_movie(self, genre: str | None = None) -> pd.Series:
        """A random film that enough people have rated to be worth suggesting."""
        pool = self.filter_by_genre(self.movies, genre)
        if pool.empty:
            pool = self.movies
        known = pool[pool["vote_count"] >= 100]
        return (known if not known.empty else pool).sample(1).iloc[0]

    def filter_by_genre(self, frame: pd.DataFrame, genre: str | None) -> pd.DataFrame:
        if not genre or genre == "All":
            return frame
        return frame[frame["genres_list"].map(lambda names: genre in names).astype(bool)]

    def explain(self, source: int, other: int) -> list[str]:
        """Short reasons two films are related, strongest first."""
        a, b = self.movies.iloc[source], self.movies.iloc[other]
        reasons = []
        if a["director"] and a["director"] == b["director"]:
            reasons.append(f"Both directed by {a['director']}")
        shared_cast = [name for name in a["cast_list"] if name in b["cast_list"]]
        if shared_cast:
            reasons.append(f"Both star {' and '.join(shared_cast[:2])}")
        shared = {word for word in a["keywords_list"] if word in b["keywords_list"]}
        if shared:
            rarest = sorted(shared, key=lambda word: (self._keyword_counts[word], word))[:3]
            reasons.append(f"Shared themes: {', '.join(rarest)}")
        genres = [name for name in a["genres_list"] if name in b["genres_list"]]
        if genres:
            reasons.append(f"Same genre: {', '.join(genres[:2])}")
        return reasons or ["Similar plot description"]

    def _rank(self, similarity: np.ndarray, exclude: set[int], top_n: int, genre: str | None) -> list[tuple[int, float]]:
        """Blend similarity with quality, then pick a varied top_n."""
        scores = np.clip(similarity, 0, None) * (1 - QUALITY_SHARE + QUALITY_SHARE * self.model.quality)
        allowed = np.ones(len(scores), dtype=bool)
        allowed[list(exclude)] = False
        if genre and genre != "All":
            allowed &= self.movies["genres_list"].map(lambda names: genre in names).to_numpy(dtype=bool)
        pool = [int(i) for i in np.argsort(-scores) if allowed[i] and scores[i] > 0][:max(CANDIDATES, top_n)]
        if not pool:
            return []
        block = self.model.features[pool]
        between = (block @ block.T).toarray()
        chosen: list[int] = []
        penalty = np.zeros(len(pool))
        remaining = set(range(len(pool)))
        while remaining and len(chosen) < top_n:
            best = max(remaining, key=lambda i: (scores[pool[i]] * (1 - DIVERSITY * penalty[i]), -i))
            chosen.append(best)
            remaining.remove(best)
            penalty = np.maximum(penalty, between[best])
        return sorted(((pool[i], float(scores[pool[i]])) for i in chosen), key=lambda hit: -hit[1])

    def similar(self, movie_id: int, top_n: int = 10, genre: str | None = None) -> list[tuple[int, float]]:
        """(catalog position, score) pairs for films like this one."""
        index = self.index_of(movie_id)
        if index is None:
            return []
        return self._rank(self.model.similarity_for_index(index), {index}, top_n, genre)

    def for_taste(
        self, liked: list[int], disliked: list[int], top_n: int = 20, exclude: list[int] | None = None
    ) -> list[tuple[int, float, int]]:
        """(position, score, position of the liked film that explains it) for a taste profile."""
        def positions(ids):
            return [i for i in dict.fromkeys(map(self.index_of, ids or [])) if i is not None]

        likes, dislikes = positions(liked), positions(disliked)
        if not likes:
            return []
        features = self.model.features
        to_likes = (features @ features[likes].T).toarray()
        taste = 0.6 * to_likes.max(axis=1) + 0.4 * to_likes.mean(axis=1)
        if dislikes:
            taste -= 0.4 * (features @ features[dislikes].T).toarray().max(axis=1)
        ranked = self._rank(taste, {*likes, *dislikes, *positions(exclude)}, top_n, None)
        return [(index, score, likes[int(to_likes[index].argmax())]) for index, score in ranked]

    def recommend(
        self,
        title: str | None = None,
        movie_id: int | None = None,
        top_n: int = 10,
        genre: str | None = None,
    ) -> tuple[pd.Series | None, list[Recommendation], str | None]:
        """Return (selected_movie, recommendations, error_message)."""
        selected = self.get_movie_by_id(movie_id) if movie_id is not None else self.get_movie_by_title(title or "")
        if selected is None:
            query = title or (str(movie_id) if movie_id is not None else "")
            return None, [], f'No movie found for "{query}". Try a partial title search.'

        source = int(selected.name)
        recommendations = []
        for index, score in self.similar(int(selected["movie_id"]), top_n, genre):
            row = self.movies.iloc[index]
            recommendations.append(
                Recommendation(
                    movie_id=int(row["movie_id"]),
                    title=str(row["title"]),
                    similarity=score,
                    year=str(row["year_display"]),
                    genres=str(row["genres_display"]),
                    vote_average=float(row["vote_average"]),
                    overview=str(row["overview"]),
                    director=str(row["director"]),
                    reasons=self.explain(source, index),
                )
            )
        if not recommendations:
            label = f"{genre} " if genre and genre != "All" else ""
            return selected, [], f'No similar {label}movies were found for "{selected["title"]}".'
        return selected, recommendations, None


def load_recommender() -> MovieRecommender:
    """Entry point used by the web server, the Streamlit app, and the tests."""
    return MovieRecommender.load()


__all__ = [
    "DatasetNotFoundError",
    "GENRE_OPTIONS",
    "MovieRecommender",
    "Recommendation",
    "load_recommender",
]
