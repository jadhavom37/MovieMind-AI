"""TMDB client tests. No network access."""

import os
import unittest
from unittest import mock

import requests

from utils import api


class ApiTest(unittest.TestCase):
    def setUp(self):
        api._cache.clear()
        patcher = mock.patch.dict(os.environ, {"TMDB_API_KEY": "test"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_example_key_is_not_a_key(self):
        with mock.patch.dict(os.environ, {"TMDB_API_KEY": api.EXAMPLE_KEY}):
            self.assertFalse(api.api_is_configured())

    def test_failure_is_retried_later_and_success_is_cached(self):
        good = mock.Mock(status_code=200, json=lambda: {"poster_path": "/p.jpg"})
        with (
            mock.patch.object(api.requests, "get", side_effect=[requests.ConnectionError, good]) as get,
            mock.patch.object(api.time, "monotonic", return_value=1000.0) as clock,
        ):
            self.assertIsNone(api.get_image_urls(1)["poster"])
            self.assertIsNone(api.get_image_urls(1)["poster"])
            self.assertEqual(get.call_count, 1)
            clock.return_value += api.RETRY_AFTER + 1
            self.assertTrue(api.get_image_urls(1)["poster"].endswith("/p.jpg"))
            self.assertTrue(api.get_image_urls(1)["poster"])
            self.assertEqual(get.call_count, 2)


if __name__ == "__main__":
    unittest.main()
