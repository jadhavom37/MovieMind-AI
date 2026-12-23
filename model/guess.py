"""Guess the movie: a daily puzzle whose clues grow with each wrong guess."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from model.daily import DailyPicker
from model.text import normalize

MAX_GUESSES = 6
POOL_SIZE = 500  # only widely seen films make fair puzzles


class GuessGame:
    def __init__(self, movies: pd.DataFrame, daily: DailyPicker):
        famous = movies[movies["cast_list"].str.len().ge(4) & movies["director"].ne("") & movies["year"].notna()]
        famous = famous.sort_values(["vote_count", "movie_id"], ascending=[False, True]).head(POOL_SIZE)
        self.order = [int(i) for i in np.random.RandomState(1902).permutation(np.sort(famous["movie_id"]))]
        self.daily = daily

    def pick(self, day: date) -> int:
        index = day.toordinal() % len(self.order)
        answer = self.order[index]
        # The home page would give the answer away if both picks matched.
        return self.order[index - 1] if answer == self.daily.pick(day) else answer


def clues(answer: pd.Series) -> list[dict[str, str]]:
    """One clue per guess, from vague to nearly giving it away."""
    title_words = {word for word in normalize(answer["title"]).split() if len(word) > 3}
    themes = [word for word in answer["keywords_list"] if not title_words & set(normalize(word).split())]
    cast = answer["cast_list"]
    return [
        {"label": "Decade", "text": f"{int(answer['year']) // 10 * 10}s"},
        {"label": "Genres", "text": ", ".join(answer["genres_list"]) or "Not listed"},
        {"label": "Themes", "text": ", ".join(themes[:4]) or "Not listed"},
        {"label": "Also starring", "text": ", ".join(cast[2:4])},
        {"label": "Director", "text": answer["director"]},
        {"label": "Lead star", "text": cast[0]},
    ]


def compare(guess: pd.Series, answer: pd.Series) -> dict:
    """What a wrong guess has in common with the answer."""
    year = ""
    if pd.notna(guess["year"]):
        gap = int(answer["year"]) - int(guess["year"])
        year = "same" if gap == 0 else "later" if gap > 0 else "earlier"
    return {
        "correct": int(guess["movie_id"]) == int(answer["movie_id"]),
        "year": year,
        "genres": [name for name in guess["genres_list"] if name in answer["genres_list"]],
        "director": bool(guess["director"]) and guess["director"] == answer["director"],
        "cast": [name for name in guess["cast_list"] if name in answer["cast_list"]],
    }
