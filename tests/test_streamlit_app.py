"""Regression tests for the Streamlit interface."""

import os
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


class StreamlitTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"TMDB_API_KEY": ""})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.app = AppTest.from_file(APP, default_timeout=60).run()

    def test_every_sidebar_click_navigates(self):
        for page in ("Search", "Favorites", "Watchlist", "Home"):
            self.app.sidebar.radio[0].set_value(page).run()
            self.assertEqual(self.app.session_state.page, page)
            self.assertFalse(self.app.exception)

    def test_every_slider_move_counts(self):
        for value in (6, 7, 8):
            self.app.sidebar.slider[0].set_value(value).run()
            self.assertEqual(self.app.session_state.top_n, value)

    def test_view_details_opens_the_movie(self):
        next(button for button in self.app.button if button.label == "View details").click().run()
        self.assertEqual(self.app.session_state.page, "Movie Details")
        self.assertEqual(self.app.sidebar.radio[0].value, "Movie Details")
        self.assertFalse(self.app.exception)


if __name__ == "__main__":
    unittest.main()
