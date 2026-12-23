"""Engine tests against the real TMDB 5000 catalog. Run: python -m unittest"""

import unittest
from datetime import date, timedelta

from model.guess import GuessGame, clues
from model.recommender import load_recommender

SAMPLE_TITLES = ["Interstellar", "Titanic", "The Dark Knight", "Finding Nemo", "The Conjuring"]


class EngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = load_recommender()

    def first(self, query):
        return self.engine.search_titles(query, 1)["title"].tolist()

    def id_of(self, title):
        return int(self.engine.get_movie_by_title(title)["movie_id"])

    def test_recommendations_for_well_known_films(self):
        results = {}
        for title in SAMPLE_TITLES:
            selected, recs, error = self.engine.recommend(title=title, top_n=8)
            self.assertIsNotNone(selected, title)
            self.assertIsNone(error)
            self.assertEqual(len(recs), 8)
            self.assertNotIn(title, [rec.title for rec in recs])
            self.assertEqual(recs, sorted(recs, key=lambda rec: rec.similarity, reverse=True))
            self.assertTrue(all(0 <= rec.similarity <= 1 and rec.reasons for rec in recs))
            results[title] = [rec.title for rec in recs]
        self.assertNotEqual(results["Interstellar"], results["Finding Nemo"])
        self.assertNotEqual(results["The Dark Knight"], results["Titanic"])

    def test_unknown_title(self):
        selected, recs, error = self.engine.recommend(title="This Movie Does Not Exist 12345")
        self.assertIsNone(selected)
        self.assertFalse(recs)
        self.assertTrue(error)

    def test_search_puts_exact_titles_first(self):
        for title in ("Up", "Her", "Alien"):
            self.assertEqual(self.first(title), [title])

    def test_search_tolerates_accents_punctuation_and_typos(self):
        cases = {
            "spiderman": "Spider-Man",
            "spider man": "Spider-Man",
            "amelie": "Amélie",
            "wall-e": "WALL·E",
            "intersteller": "Interstellar",
            "The Matrx": "The Matrix",
        }
        for query, title in cases.items():
            self.assertEqual(self.first(query), [title], query)
        for query in ("", "!!!", "zzzzqqq"):
            self.assertEqual(self.first(query), [], query)

    def test_genre_filter_applies_before_limit(self):
        results = self.engine.search_titles("the", 30, "Horror")
        self.assertEqual(len(results), 30)
        self.assertTrue(all("Horror" in names for names in results["genres_list"]))

    def test_punctuated_director_names_count(self):
        reasons = self.engine.explain(
            self.engine.index_of(self.id_of("Star Trek")),
            self.engine.index_of(self.id_of("Super 8")),
        )
        self.assertIn("Both directed by J.J. Abrams", reasons)

    def test_daily_pick_is_stable_and_does_not_repeat(self):
        daily = self.engine.daily
        start = date(2026, 1, 1)
        picks = [daily.pick(start + timedelta(days=i)) for i in range(len(daily.order))]
        self.assertEqual(len(set(picks)), len(picks))
        self.assertGreaterEqual(len(picks), 365)
        self.assertEqual(daily.pick(start), picks[0])

    def test_guess_never_matches_the_movie_of_the_day(self):
        game = GuessGame(self.engine.movies, self.engine.daily)
        days = [date(2026, 1, 1) + timedelta(days=i) for i in range(3000)]
        self.assertFalse([day for day in days if game.pick(day) == self.engine.daily.pick(day)])
        for movie_id in game.order:
            answer = self.engine.get_movie_by_id(movie_id)
            self.assertTrue(all(clue["text"] for clue in clues(answer)), answer["title"])

    def test_taste_profile_skips_rated_films(self):
        liked, disliked, seen = self.id_of("Interstellar"), self.id_of("Titanic"), self.id_of("The Martian")
        hits = self.engine.for_taste([liked, 999999999], [disliked], 20, [seen])
        ids = {int(self.engine.movies["movie_id"].iloc[index]) for index, _, _ in hits}
        self.assertEqual(len(ids), 20)
        self.assertFalse(ids & {liked, disliked, seen})
        self.assertEqual(self.engine.for_taste([], [disliked]), [])


if __name__ == "__main__":
    unittest.main()
