"""Movie of the day: one shared pick per calendar date."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

POOL_SIZE = 730  # two years without a repeat


class DailyPicker:
    """Walks a fixed shuffle of well-loved films, so a date always gives the same film."""

    def __init__(self, movies: pd.DataFrame):
        eligible = movies[
            (movies["vote_count"] >= 300) & movies["overview"].ne("") & movies["runtime"].gt(0)
        ]
        pool = eligible.sort_values(["rating_score", "movie_id"], ascending=[False, True]).head(POOL_SIZE)
        if pool.empty:
            raise ValueError("No movie in the catalog qualifies for movie of the day")
        ids = np.sort(pool["movie_id"].to_numpy())
        self.order = [int(movie_id) for movie_id in np.random.RandomState(1895).permutation(ids)]

    def pick(self, day: date) -> int:
        return self.order[day.toordinal() % len(self.order)]
