"""Title and people search that tolerates accents, punctuation, and typos."""

from __future__ import annotations

from difflib import SequenceMatcher

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from model.text import compact, normalize


def _without_article(text: str) -> str:
    return text[4:] if text.startswith("the ") else text


class TitleSearch:
    def __init__(self, movies: pd.DataFrame):
        self.titles = movies["title"].map(normalize).tolist()
        self.compacted = [title.replace(" ", "") for title in self.titles]
        self.people = [
            " " + " | ".join(normalize(name) for name in [director, *cast]) + " "
            for director, cast in zip(movies["director"], movies["cast_list"])
        ]
        self.popularity = movies["popularity"].to_numpy(dtype=float)
        self._vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
        self._matrix = self._vectorizer.fit_transform(self.titles)

    def _tier(self, index: int, query: str, squashed: str) -> int:
        title = self.titles[index]
        if query == title or squashed == self.compacted[index]:
            return 6
        if query == _without_article(title):
            return 5
        if _without_article(title).startswith(query) or title.startswith(query):
            return 4
        if f" {query}" in title:
            return 3
        if query in title or (len(squashed) >= 4 and squashed in self.compacted[index]):
            return 2
        if len(squashed) >= 4 and f" {query} " in self.people[index]:
            return 1
        return 0

    def rank(self, query: str) -> list[int]:
        """Catalog positions, best match first. Falls back to fuzzy matching."""
        normalized = normalize(query)
        if not normalized:
            return []
        squashed = compact(query)
        hits = [(self._tier(i, normalized, squashed), i) for i in range(len(self.titles))]
        hits = [hit for hit in hits if hit[0]]
        if hits:
            hits.sort(key=lambda hit: (-hit[0], -self.popularity[hit[1]]))
            return [index for _, index in hits]
        return self._fuzzy(normalized, squashed) if len(squashed) >= 4 else []

    def _fuzzy(self, query: str, squashed: str) -> list[int]:
        scores = (self._matrix @ self._vectorizer.transform([query]).T).toarray().ravel()
        matches = []
        for index in np.argsort(-scores)[:60]:
            ratio = SequenceMatcher(None, squashed, self.compacted[index]).ratio()
            if ratio >= 0.72:
                matches.append((ratio, self.popularity[index], int(index)))
        return [index for _, _, index in sorted(matches, reverse=True)]
