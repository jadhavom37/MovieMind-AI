"""Builds the TF-IDF model and saves it to disk.

Run:  python -m model.train_model
"""
from __future__ import annotations

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer

from model.preprocess import BASE_DIR, load_and_preprocess

ARTIFACT_DIR = BASE_DIR / "model" / "artifacts"
ARTIFACT_PATH = ARTIFACT_DIR / "moviemind.joblib"


def train(save: bool = True) -> dict:
    movies = load_and_preprocess()
    vectorizer = TfidfVectorizer(stop_words="english", max_features=20000, sublinear_tf=True)
    matrix = vectorizer.fit_transform(movies["tags"])
    artifacts = {"movies": movies, "vectorizer": vectorizer, "matrix": matrix}
    if save:
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(artifacts, ARTIFACT_PATH, compress=3)
    return artifacts


def load_artifacts() -> dict:
    return joblib.load(ARTIFACT_PATH)


def main() -> None:
    art = train(save=True)
    print(f"Trained on {len(art['movies'])} movies; TF-IDF matrix shape = {art['matrix'].shape}")
    print(f"Saved to {ARTIFACT_PATH}")


if __name__ == "__main__":
    main()
