"""Build the weighted content features used by MovieMind AI."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer

from model.preprocess import get_movie_catalog
from model.text import compact, normalize

# How much each kind of evidence contributes to similarity. Sums to 1, and each
# block is L2-normalised, so the dot product of two rows is a 0-1 score.
FEATURE_WEIGHTS = {
    "plot": 0.30,
    "keywords": 0.30,
    "genres": 0.20,
    "director": 0.10,
    "cast": 0.10,
}


@dataclass
class RecommendationModel:
    """In-memory feature matrix plus the cleaned movie catalog."""

    movies: pd.DataFrame
    features: csr_matrix
    quality: np.ndarray

    def similarity_for_index(self, index: int) -> np.ndarray:
        """Weighted similarity of one movie against the full catalog."""
        return (self.features @ self.features[index].T).toarray().ravel()


def bayesian_rating(movies: pd.DataFrame, prior_votes: float = 300) -> np.ndarray:
    """Pull ratings with few votes toward the catalog mean."""
    votes = movies["vote_count"].to_numpy(dtype=float)
    ratings = movies["vote_average"].to_numpy(dtype=float)
    mean = np.average(ratings, weights=votes) if votes.sum() else 0.0
    return (votes * ratings + prior_votes * mean) / (votes + prior_votes)


def _quality(movies: pd.DataFrame) -> np.ndarray:
    """0-1 score mixing how good a film is with how well known it is."""
    rating = movies["rating_score"].rank(pct=True).to_numpy()
    known = np.clip(np.log1p(movies["vote_count"].to_numpy(dtype=float)) / np.log(1000), 0, 1)
    return 0.4 * rating + 0.6 * known


def _tokens(values: list[str]) -> list[str]:
    return [token for token in map(compact, values) if token]


def _identity(tokens: list[str]) -> list[str]:
    return tokens


def train_recommendation_model(movies: pd.DataFrame | None = None) -> RecommendationModel:
    """Vectorise each feature group separately, then join them by weight."""
    catalog = (movies.copy() if movies is not None else get_movie_catalog()).reset_index(drop=True)
    catalog["rating_score"] = bayesian_rating(catalog)
    groups = {
        "keywords": catalog["keywords_list"],
        "genres": catalog["genres_list"],
        "cast": catalog["cast_list"],
        "director": catalog["director"].apply(lambda name: [name] if name else []),
    }
    plot = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    blocks = [plot.fit_transform(catalog["overview"].map(normalize)) * FEATURE_WEIGHTS["plot"] ** 0.5]
    for name, values in groups.items():
        vectorizer = TfidfVectorizer(analyzer=_identity)
        blocks.append(vectorizer.fit_transform(values.map(_tokens)) * FEATURE_WEIGHTS[name] ** 0.5)
    return RecommendationModel(
        movies=catalog,
        features=hstack(blocks, format="csr"),
        quality=_quality(catalog),
    )
