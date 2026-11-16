"""Train the TF-IDF content model used by MovieMind AI."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from model.preprocess import get_movie_catalog


@dataclass
class RecommendationModel:
    """In-memory TF-IDF model plus the cleaned movie catalog."""

    movies: pd.DataFrame
    vectorizer: TfidfVectorizer
    tfidf_matrix: object

    def similarity_for_index(self, index: int):
        """Cosine similarity of one movie against the full catalog."""
        return cosine_similarity(self.tfidf_matrix[index], self.tfidf_matrix).flatten()


def train_recommendation_model(movies: pd.DataFrame | None = None) -> RecommendationModel:
    """Fit TF-IDF on combined movie features. Call once and reuse."""
    catalog = movies.copy() if movies is not None else get_movie_catalog()
    vectorizer = TfidfVectorizer(
        stop_words="english",
        max_features=8000,
        ngram_range=(1, 2),
        min_df=2,
    )
    tfidf_matrix = vectorizer.fit_transform(catalog["soup"].fillna(""))
    return RecommendationModel(movies=catalog, vectorizer=vectorizer, tfidf_matrix=tfidf_matrix)
