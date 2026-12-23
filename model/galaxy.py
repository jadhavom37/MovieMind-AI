"""3D positions for every film, so that similar films sit close together.

The layout takes a while to compute, so it is saved in data/galaxy.json.
Rebuild it after changing the catalog or the features: python -m model.galaxy
"""

from __future__ import annotations

import json

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.manifold import TSNE

from model.preprocess import DATA_DIR
from model.train_model import RecommendationModel

LAYOUT_FILE = DATA_DIR / "galaxy.json"


def compute_layout(model: RecommendationModel) -> dict[int, list[float]]:
    reduced = TruncatedSVD(50, random_state=0).fit_transform(model.features)
    points = TSNE(3, init="pca", perplexity=30, max_iter=500, random_state=0, n_jobs=4).fit_transform(reduced)
    points -= points.mean(axis=0)
    points /= np.percentile(np.linalg.norm(points, axis=1), 98)
    return {
        int(movie_id): [round(float(value), 3) for value in point]
        for movie_id, point in zip(model.movies["movie_id"], points)
    }


def save_layout(layout: dict[int, list[float]]) -> None:
    LAYOUT_FILE.write_text(json.dumps(layout, separators=(",", ":")), encoding="utf-8")


def load_layout(model: RecommendationModel) -> dict[int, list[float]]:
    """The saved layout, or a fresh one if it is missing or for another catalog."""
    try:
        saved = json.loads(LAYOUT_FILE.read_text(encoding="utf-8"))
        layout = {int(movie_id): point for movie_id, point in saved.items()}
        if layout.keys() == set(model.movies["movie_id"].astype(int)):
            return layout
    except (OSError, ValueError, AttributeError):
        pass
    print("Arranging the movie galaxy (first run only)...")
    layout = compute_layout(model)
    save_layout(layout)
    return layout


if __name__ == "__main__":
    from model.train_model import train_recommendation_model

    save_layout(compute_layout(train_recommendation_model()))
    print(f"Saved {LAYOUT_FILE}")
