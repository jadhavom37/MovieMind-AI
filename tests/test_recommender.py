"""Smoke tests for the MovieMind AI recommendation engine."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from model.recommender import load_recommender


SAMPLE_TITLES = [
    "Interstellar",
    "Titanic",
    "The Dark Knight",
    "Finding Nemo",
    "The Conjuring",
]


def main() -> int:
    engine = load_recommender()
    print(f"Catalog loaded: {len(engine.movies)} movies")

    rec_sets: dict[str, list[str]] = {}
    for title in SAMPLE_TITLES:
        selected, recs, error = engine.recommend(title=title, top_n=8)
        assert selected is not None, f"{title} should exist in the TMDB 5000 catalog"
        assert error is None
        assert recs, f"{title} should produce recommendations"
        assert all(rec.title.lower() != title.lower() for rec in recs)
        assert recs == sorted(recs, key=lambda item: item.similarity, reverse=True)
        assert 0 <= recs[0].similarity <= 1
        rec_sets[title] = [rec.title for rec in recs]
        print(f"\n{title} ->")
        for rec in recs[:5]:
            print(f"  {rec.similarity * 100:5.1f}%  {rec.title} ({rec.year})")

    assert rec_sets["Interstellar"] != rec_sets["Finding Nemo"]
    assert rec_sets["The Dark Knight"] != rec_sets["Titanic"]

    selected, recs, error = engine.recommend(title="This Movie Does Not Exist 12345")
    assert selected is None and not recs and error
    print("\nInvalid title handled:", error)

    matches = engine.search_titles("dark knight")
    assert not matches.empty
    print(f"Partial search 'dark knight' -> {len(matches)} hits")

    print("\nAll recommendation engine checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
