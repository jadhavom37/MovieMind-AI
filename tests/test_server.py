"""HTTP tests against a real server on a free local port."""

import threading
import time
import unittest
from unittest import mock

import requests
import uvicorn

from model.recommender import load_recommender
from security import MAX_BODY, RateLimiter, client_address, rate_key
from server import create_app


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = uvicorn.Config(create_app(load_recommender()), host="127.0.0.1", port=0, log_level="warning", server_header=False)
        cls.server = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()
        deadline = time.time() + 20
        while not cls.server.started:
            if time.time() > deadline:
                raise RuntimeError("The test server did not start")
            time.sleep(0.05)
        cls.base = f"http://127.0.0.1:{cls.server.servers[0].sockets[0].getsockname()[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(10)

    def get(self, path, status=200):
        response = requests.get(self.base + path, timeout=10)
        self.assertEqual(response.status_code, status, path)
        return response.json()

    def test_today_is_the_same_for_everyone_and_changes_daily(self):
        first = self.get("/api/today?date=2026-12-22")
        self.assertEqual(first, self.get("/api/today?date=2026-12-22"))
        following = self.get("/api/today?date=2026-12-23")
        self.assertNotEqual(first["movie"]["id"], following["movie"]["id"])
        self.assertEqual(following["previous"][0]["id"], first["movie"]["id"])
        self.assertEqual(len(first["previous"]), 6)

    def test_bad_input_is_rejected(self):
        for path in (
            "/api/today?date=nope",
            "/api/today?date=0001-01-01",
            "/api/browse?genre=Nope",
            "/api/browse?sort=nope",
            "/api/browse?page=x",
            "/api/movies?ids=1,x",
        ):
            self.assertIn("error", self.get(path, 400))
        self.get("/api/movies/1", 404)
        self.get("/api/nope", 404)
        for body in ("nope", "[]", '{"liked": "x"}', '{"liked": [null]}'):
            response = requests.post(self.base + "/api/for-you", data=body, timeout=10)
            self.assertEqual(response.status_code, 400, body)

    def test_browse_pages_and_filters(self):
        first = self.get("/api/browse?genre=Horror&decade=1980")
        second = self.get("/api/browse?genre=Horror&decade=1980&page=1")
        self.assertTrue(all("Horror" in m["genres"] and m["year"].startswith("198") for m in first["movies"]))
        self.assertFalse({m["id"] for m in first["movies"]} & {m["id"] for m in second["movies"]})
        for sort in ("popular", "rated", "newest", "oldest"):
            self.assertEqual(len(self.get(f"/api/browse?sort={sort}")["movies"]), 30)

    def test_movie_similar_and_taste(self):
        movie = self.get("/api/search?q=interstellar")["movies"][0]
        self.assertEqual(self.get(f"/api/movies/{movie['id']}")["director"], "Christopher Nolan")
        similar = self.get(f"/api/movies/{movie['id']}/similar?limit=10")
        self.assertEqual(len(similar["movies"]), 10)
        self.assertTrue(all(0 <= a < b < 10 for a, b in similar["links"]))
        response = requests.post(self.base + "/api/for-you", json={"liked": [movie["id"]]}, timeout=10)
        self.assertEqual({m["because"] for m in response.json()["movies"]}, {"Interstellar"})
        self.assertEqual(self.get(f"/api/movies?ids={movie['id']},1")["movies"][0]["title"], "Interstellar")
        self.assertEqual(len(self.get("/api/deck")["movies"]), 40)
        self.assertIn("id", self.get("/api/random?genre=Comedy"))

    def test_every_movie_page_can_load(self):
        """Films with sparse data must not break the detail or similar endpoints."""
        for title in ("America Is Still the Place", "Star Trek"):
            for movie in self.get(f"/api/search?q={title}")["movies"][:3]:
                self.get(f"/api/movies/{movie['id']}")
                self.get(f"/api/movies/{movie['id']}/similar")

    def test_guess_reveals_clues_but_not_the_answer(self):
        start = self.get("/api/guess?date=2026-01-01")
        self.assertEqual((len(start["clues"]), start["answer"], start["solved"]), (1, None, False))
        later = self.get("/api/guess?date=2026-01-01&ids=0,0")
        self.assertEqual((len(later["clues"]), later["answer"]), (3, None))
        lost = self.get("/api/guess?date=2026-01-01&ids=0,0,0,0,0,0")
        self.assertFalse(lost["solved"])
        won = self.get(f"/api/guess?date=2026-01-01&ids=0,{lost['answer']['id']}")
        self.assertTrue(won["solved"])
        self.assertEqual(won["answer"], lost["answer"])
        for query in ("date=2999-01-01", "date=x", "date=2026-01-01&ids=1", "date=2026-01-01&ids=0,0,0,0,0,0,0"):
            self.get(f"/api/guess?{query}", 400)

    def test_galaxy_places_every_film(self):
        films = self.get("/api/galaxy")["films"]
        self.assertEqual(len(films), self.get("/api/meta")["count"])
        self.assertTrue(all(len(film) == 8 for film in films))

    def test_wall_matches_its_thumbnail_sheet(self):
        wall = self.get("/api/wall")
        self.assertEqual(len(wall["films"]), wall["columns"] * wall["rows"])

    def test_responses_are_protected(self):
        for path in ("/", "/api/meta", "/api/nope", "/static/app.js", "/healthz"):
            headers = requests.get(self.base + path, timeout=10).headers
            self.assertIn("script-src 'self';", headers["Content-Security-Policy"])
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
            self.assertNotIn("Server", headers)
        for path in ("/static/../server.py", "/static/%2e%2e/.env", "/static/..%5c.env"):
            self.assertNotIn("TMDB_API_KEY", requests.get(self.base + path, timeout=10).text)

    def test_hostile_input_is_handled(self):
        self.assertEqual(requests.get(self.base + "/api/movies/" + "9" * 5000, timeout=10).status_code, 404)
        response = requests.post(self.base + "/api/for-you", data="[" * 30000, timeout=10)
        self.assertEqual(response.status_code, 400)

    def test_crashes_stay_private_and_protected(self):
        with mock.patch("server.get_image_urls", side_effect=RuntimeError("secret detail")), self.assertLogs("moviemind"):
            response = requests.get(self.base + "/api/movies/157336/images", timeout=10)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("secret", response.text)
        self.assertIn("Content-Security-Policy", response.headers)

    def test_large_bodies_are_refused(self):
        response = requests.post(self.base + "/api/for-you", data=b"x" * (MAX_BODY + 1), timeout=10)
        self.assertEqual(response.status_code, 413)

    def test_pages_and_static_files(self):
        for path in ("/", "/movie/157336", "/static/app.js", "/static/style.css"):
            self.assertEqual(requests.get(self.base + path, timeout=10).status_code, 200, path)


class LimitTest(unittest.TestCase):
    def test_rate_limit_is_per_visitor(self):
        limiter = RateLimiter(per_second=0.001, burst=3, remember=2)
        self.assertEqual([limiter.allow("a") for _ in range(4)], [True, True, True, False])
        self.assertTrue(limiter.allow("b"))
        limiter.allow("c")
        self.assertEqual(len(limiter.buckets), 2)

    def test_ipv6_network_counts_as_one_visitor(self):
        self.assertEqual(rate_key("2001:db8:1:2:a::1"), rate_key("2001:db8:1:2:b::9"))
        self.assertNotEqual(rate_key("2001:db8:1:2::1"), rate_key("2001:db8:1:3::1"))
        self.assertEqual(rate_key("1.2.3.4"), "1.2.3.4")

    def test_forged_addresses_are_ignored(self):
        scope = {"client": ("10.0.0.1", 1), "headers": [(b"x-forwarded-for", b"6.6.6.6, 1.2.3.4")]}
        self.assertEqual(client_address(scope, 0), "10.0.0.1")
        self.assertEqual(client_address(scope, 1), "1.2.3.4")


if __name__ == "__main__":
    unittest.main()
