"""Compare the recommender with the original single-text TF-IDF baseline.

There is no rating data in the TMDB 5000 set, so sequels act as the answer key:
"Iron Man 2" should appear when you ask for films like "Iron Man". Titles are
never used as a feature, which keeps the comparison fair.

Run with: python -m model.evaluate
"""

from __future__ import annotations

import re
from collections import defaultdict

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from model.recommender import load_recommender
from model.text import normalize

TOP_N = 10


def franchises(titles) -> list[list[int]]:
    """Group numbered or subtitled sequels, such as "Saw", "Saw II", "Saw: ..."."""
    groups = defaultdict(list)
    for index, title in enumerate(titles):
        base = re.split(r"[:]| - ", title)[0]
        base = re.sub(r"\s+(part\s+)?(\d{1,2}|[ivx]+)$", "", normalize(base))
        if len(base) >= 3:
            groups[base].append(index)
    return [group for group in groups.values() if len(group) > 1]


def baseline_matrix(movies):
    def old_token(name):
        return re.sub(r"\s+", "", name).lower()

    def soup(row):
        director = [old_token(row["director"])] if row["director"] else []
        return " ".join(
            [old_token(name) for name in row["genres_list"]] * 3
            + [old_token(name) for name in row["keywords_list"][:12]] * 2
            + [old_token(name) for name in row["cast_list"][:4]]
            + director * 3
            + [re.sub(r"[^a-z0-9\s]", " ", row["overview"].lower())]
        )

    vectorizer = TfidfVectorizer(stop_words="english", max_features=8000, ngram_range=(1, 2), min_df=2)
    return vectorizer.fit_transform(movies.apply(soup, axis=1))


def main() -> None:
    engine = load_recommender()
    movies = engine.movies
    old = baseline_matrix(movies)

    def baseline(index):
        scores = (old @ old[index].T).toarray().ravel()
        genres = set(movies["genres_list"].iloc[index])
        order = [int(i) for i in np.argsort(-scores)[:200] if i != index]
        shared = [i for i in order if genres & set(movies["genres_list"].iloc[i])]
        return (shared or order)[:TOP_N]

    def current(index):
        return [i for i, _ in engine.similar(int(movies["movie_id"].iloc[index]), TOP_N)]

    groups = franchises(movies["title"])
    queries = [(index, set(group) - {index}) for group in groups for index in group]
    sample = np.random.RandomState(0).choice(len(movies), 400, replace=False)
    votes = movies["vote_count"].to_numpy()

    print(f"{len(queries)} sequel queries from {len(groups)} franchises, 400 sampled films")
    print(f"{'':10}{'recall@10':>12}{'under 50 votes':>18}")
    for name, method in (("baseline", baseline), ("current", current)):
        recall = np.mean([len(want & set(method(i))) / min(len(want), TOP_N) for i, want in queries])
        obscure = np.mean([votes[i] < 50 for source in sample for i in method(source)])
        print(f"{name:10}{recall:>12.1%}{obscure:>18.1%}")


if __name__ == "__main__":
    main()
