"""Content-based movie recommendation engine."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from model.preprocess import DatasetNotFoundError, GENRE_OPTIONS, get_movie_catalog
from model.train_model import RecommendationModel, train_recommendation_model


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
    poster_path: str | None = None


class MovieRecommender:
    """Search movies and return similar titles using TF-IDF + cosine similarity."""

    def __init__(self, model: RecommendationModel):
        self.model = model
        self.movies = model.movies
        self._title_lookup = self._build_title_lookup()

    @classmethod
    def load(cls) -> "MovieRecommender":
        catalog = get_movie_catalog()
        model = train_recommendation_model(catalog)
        return cls(model)

    def _build_title_lookup(self) -> dict[str, int]:
        lookup: dict[str, int] = {}
        for index, title in enumerate(self.movies["title"].astype(str)):
            lookup[title.lower().strip()] = index
        return lookup

    def find_index(self, title: str) -> int | None:
        if not title or not str(title).strip():
            return None
        key = str(title).lower().strip()
        if key in self._title_lookup:
            return self._title_lookup[key]
        matches = self.search_titles(title, limit=1)
        if len(matches) == 1 and matches.iloc[0]["title"].lower().strip() == key:
            return int(matches.index[0])
        return None

    def search_titles(self, query: str, limit: int = 20) -> pd.DataFrame:
        """Case-insensitive partial title search."""
        query = (query or "").strip()
        if not query:
            return self.movies.head(0)
        mask = self.movies["title"].str.contains(query, case=False, na=False, regex=False)
        results = self.movies.loc[mask].copy()
        exact = results["title"].str.lower() == query.lower()
        results = pd.concat([results.loc[exact], results.loc[~exact]]).drop_duplicates(
            subset=["movie_id"]
        )
        results = results.sort_values(
            by=["popularity", "vote_count"],
            ascending=False,
        )
        return results.head(limit)

    def get_movie_by_id(self, movie_id: int) -> pd.Series | None:
        matches = self.movies[self.movies["movie_id"] == movie_id]
        if matches.empty:
            return None
        return matches.iloc[0]

    def get_movie_by_title(self, title: str) -> pd.Series | None:
        index = self.find_index(title)
        if index is None:
            return None
        return self.movies.iloc[index]

    def featured_movies(self, limit: int = 12) -> pd.DataFrame:
        ranked = self.movies.sort_values(
            by=["popularity", "vote_count", "vote_average"],
            ascending=False,
        )
        return ranked.head(limit)

    def random_movie(self, genre: str | None = None) -> pd.Series:
        pool = self.movies
        if genre:
            pool = self._filter_by_genre(pool, genre)
            if pool.empty:
                pool = self.movies
        return pool.sample(1, random_state=None).iloc[0]

    def filter_by_genre(self, frame: pd.DataFrame, genre: str) -> pd.DataFrame:
        if not genre or genre == "All":
            return frame
        return frame[frame["genres_list"].apply(lambda names: genre in names)]

    def _filter_by_genre(self, frame: pd.DataFrame, genre: str) -> pd.DataFrame:
        return self.filter_by_genre(frame, genre)

    def recommend(
        self,
        title: str | None = None,
        movie_id: int | None = None,
        top_n: int = 10,
        genre: str | None = None,
    ) -> tuple[pd.Series | None, list[Recommendation], str | None]:
        """
        Return (selected_movie, recommendations, error_message).
        Excludes the selected movie and optionally filters by genre.
        """
        selected: pd.Series | None = None
        if movie_id is not None:
            selected = self.get_movie_by_id(movie_id)
        elif title:
            selected = self.get_movie_by_title(title)

        if selected is None:
            query = title or (str(movie_id) if movie_id is not None else "")
            return None, [], f'No movie found for "{query}". Try a partial title search.'

        index = int(selected.name)
        scores = self.model.similarity_for_index(index)
        ranked_indices = np.argsort(scores)[::-1]
        selected_genres = set(selected["genres_list"] or [])

        def to_recommendation(row, other_index: int) -> Recommendation:
            return Recommendation(
                movie_id=int(row["movie_id"]),
                title=str(row["title"]),
                similarity=float(scores[other_index]),
                year=str(row["year_display"]),
                genres=str(row["genres_display"]),
                vote_average=float(row["vote_average"]),
                overview=str(row["overview"]),
                director=str(row["director"]),
            )

        overlapping: list[Recommendation] = []
        fallback: list[Recommendation] = []
        for other_index in ranked_indices:
            if other_index == index:
                continue
            row = self.movies.iloc[int(other_index)]
            if genre and genre != "All" and genre not in row["genres_list"]:
                continue
            rec = to_recommendation(row, int(other_index))
            row_genres = set(row["genres_list"] or [])
            if selected_genres and row_genres.intersection(selected_genres):
                overlapping.append(rec)
            else:
                fallback.append(rec)
            if len(overlapping) >= top_n:
                break

        recommendations = overlapping[:top_n]
        if len(recommendations) < top_n:
            recommendations.extend(fallback[: top_n - len(recommendations)])

        if genre and genre != "All" and not recommendations:
            return (
                selected,
                [],
                f'No similar {genre} movies were found for "{selected["title"]}". Try another genre.',
            )
        return selected, recommendations, None


def load_recommender() -> MovieRecommender:
    """Entry point used by the Streamlit app and tests."""
    return MovieRecommender.load()


__all__ = [
    "DatasetNotFoundError",
    "GENRE_OPTIONS",
    "MovieRecommender",
    "Recommendation",
    "load_recommender",
]
