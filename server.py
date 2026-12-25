"""MovieMind AI web server: a JSON API plus the single-page site in web/.

Run with: python server.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.convertors import Convertor, register_url_convertor
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from model.galaxy import load_layout
from model.guess import MAX_GUESSES, GuessGame, clues, compare
from model.preprocess import DATA_DIR, DatasetNotFoundError
from model.recommender import MovieRecommender, load_recommender
from security import SecurityMiddleware
from utils.api import SAVED_PATHS, get_image_urls, images_available

WEB_DIR = Path(__file__).resolve().parent / "web"
PAGE_SIZE = 30
MAX_IDS = 300
SORTS = {
    "popular": ("popularity", False),
    "rated": ("rating_score", False),
    "newest": ("release_date", False),
    "oldest": ("release_date", True),
}


class MovieIdConvertor(Convertor):
    """Film ids in URLs. The length limit keeps absurdly long numbers from raising an error."""

    regex = "[0-9]{1,9}"

    def convert(self, value: str) -> int:
        return int(value)

    def to_string(self, value: int) -> str:
        return str(value)


register_url_convertor("movie", MovieIdConvertor())


class FreshStaticFiles(StaticFiles):
    """Makes browsers check for a newer copy, so site edits show up on reload."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


def bad_request(message: str) -> HTTPException:
    return HTTPException(400, message)


def int_param(request: Request, name: str, default: int, low: int, high: int) -> int:
    try:
        value = int(request.query_params.get(name, default))
    except ValueError:
        raise bad_request(f"{name} must be a whole number") from None
    return max(low, min(high, value))


def id_list(values) -> list[int]:
    if not isinstance(values, list) or len(values) > MAX_IDS:
        raise bad_request(f"Expected a list of at most {MAX_IDS} movie ids")
    try:
        return [int(value) for value in values]
    except (TypeError, ValueError, OverflowError):
        raise bad_request("Movie ids must be whole numbers") from None


def card(row) -> dict:
    """The fields every poster needs."""
    return {
        "id": int(row["movie_id"]),
        "title": str(row["title"]),
        "year": str(row["year_display"]),
        "genres": list(row["genres_list"]),
        "rating": round(float(row["vote_average"]), 1),
    }


def detail(row) -> dict:
    return {
        **card(row),
        "votes": int(row["vote_count"]),
        "runtime": int(row["runtime"]),
        "overview": str(row["overview"]),
        "tagline": str(row["tagline"]),
        "director": str(row["director"]),
        "cast": list(row["cast_list"]),
        "keywords": list(row["keywords_list"][:8]),
    }


def cards(frame) -> list[dict]:
    return [card(row) for _, row in frame.iterrows()]


def load_wall(engine: MovieRecommender) -> dict | None:
    try:
        saved = json.loads((DATA_DIR / "wall.json").read_text(encoding="utf-8"))
        rows = [engine.get_movie_by_id(movie_id) for movie_id in saved["ids"]]
    except (OSError, ValueError, KeyError):
        return None
    if any(row is None for row in rows) or not (WEB_DIR / "wall.jpg").exists():
        return None
    films = [
        [int(r["movie_id"]), str(r["title"]), str(r["year_display"]), list(r["genres_list"]), (SAVED_PATHS.get(int(r["movie_id"])) or [None])[0]]
        for r in rows
    ]
    return {"columns": saved["columns"], "rows": saved["rows"], "films": films}


def create_app(engine: MovieRecommender) -> Starlette:
    movies = engine.movies
    genres = sorted({genre for names in movies["genres_list"] for genre in names})
    game = GuessGame(movies, engine.daily)
    layout = load_layout(engine.model)
    galaxy_body = {
        "films": [
            [
                int(row["movie_id"]),
                str(row["title"]),
                str(row["year_display"]),
                list(row["genres_list"]),
                int(row["vote_count"]),
                *layout[int(row["movie_id"])],
            ]
            for _, row in movies.iterrows()
        ]
    }
    wall_body = load_wall(engine)
    decades = sorted({int(year) // 10 * 10 for year in movies["year"].dropna()}, reverse=True)

    def find(request: Request):
        row = engine.get_movie_by_id(request.path_params["movie_id"])
        if row is None:
            raise HTTPException(404, "That movie is not in the catalog")
        return row

    def genre_param(request: Request) -> str | None:
        genre = request.query_params.get("genre") or None
        if genre and genre not in genres:
            raise bad_request("Unknown genre")
        return genre

    def meta(request: Request):
        return JSONResponse(
            {"count": len(movies), "genres": genres, "decades": decades, "images": images_available()}
        )

    def today(request: Request):
        """Movie of the day for the visitor's own date, with the six before it."""
        text = request.query_params.get("date")
        try:
            day = date.fromisoformat(text) if text else date.today()
            days = [day - timedelta(days=offset) for offset in range(7)]
        except (ValueError, OverflowError):
            raise bad_request("date must look like 2026-01-31") from None
        picks = [(when, engine.get_movie_by_id(engine.daily.pick(when))) for when in days]
        return JSONResponse(
            {
                "date": day.isoformat(),
                "movie": detail(picks[0][1]),
                "previous": [{"date": when.isoformat(), **card(row)} for when, row in picks[1:]],
            }
        )

    def search(request: Request):
        query = request.query_params.get("q", "")[:100]
        limit = int_param(request, "limit", 24, 1, 60)
        return JSONResponse({"movies": cards(engine.search_titles(query, limit, genre_param(request)))})

    def browse(request: Request):
        frame = engine.filter_by_genre(movies, genre_param(request))
        decade = int_param(request, "decade", 0, 0, 3000)
        if decade:
            frame = frame[frame["year"].between(decade, decade + 9).fillna(False).astype(bool)]
        sort = request.query_params.get("sort", "popular")
        if sort not in SORTS:
            raise bad_request("Unknown sort")
        column, ascending = SORTS[sort]
        if column == "release_date":
            frame = frame[frame["release_date"].ne("")]
        frame = frame.sort_values([column, "movie_id"], ascending=[ascending, True])
        start = int_param(request, "page", 0, 0, 1000) * PAGE_SIZE
        return JSONResponse(
            {
                "movies": cards(frame.iloc[start : start + PAGE_SIZE]),
                "total": len(frame),
                "more": start + PAGE_SIZE < len(frame),
            }
        )

    def by_ids(request: Request):
        raw = request.query_params.get("ids", "")
        rows = [engine.get_movie_by_id(i) for i in id_list(raw.split(",") if raw else [])]
        return JSONResponse({"movies": [card(row) for row in rows if row is not None]})

    def movie(request: Request):
        return JSONResponse(detail(find(request)))

    def similar(request: Request):
        """Similar films with reasons, plus the links between them for the map."""
        row = find(request)
        source = int(row.name)
        hits = engine.similar(int(row["movie_id"]), int_param(request, "limit", 12, 1, 30), genre_param(request))
        block = engine.model.features[[index for index, _ in hits]]
        between = (block @ block.T).toarray()
        links = [
            [a, b]
            for a in range(len(hits))
            for b in range(a + 1, len(hits))
            if between[a, b] >= 0.2
        ]
        found = [
            {**card(movies.iloc[index]), "score": round(score, 4), "reasons": engine.explain(source, index)}
            for index, score in hits
        ]
        return JSONResponse({"movies": found, "links": links})

    def surprise(request: Request):
        return JSONResponse(card(engine.random_movie(genre_param(request))))

    def images(request: Request):
        return JSONResponse(get_image_urls(int(find(request)["movie_id"])))

    async def for_you(request: Request):
        try:
            body = await request.json()
        except (ValueError, RecursionError):  # RecursionError: nested too deeply
            raise bad_request("Expected a JSON body") from None
        if not isinstance(body, dict):
            raise bad_request("Expected a JSON object")
        liked, disliked, seen = (id_list(body.get(key, [])) for key in ("liked", "disliked", "exclude"))
        hits = await run_in_threadpool(engine.for_taste, liked, disliked, 20, seen)
        return JSONResponse(
            {
                "movies": [
                    {**card(movies.iloc[index]), "because": str(movies["title"].iloc[like])}
                    for index, _, like in hits
                ]
            }
        )

    def guess(request: Request):
        """The day's puzzle after the given guesses. An id of 0 is a skipped turn."""
        try:
            day = date.fromisoformat(request.query_params.get("date", ""))
        except ValueError:
            raise bad_request("date must look like 2026-01-31") from None
        if day > date.today() + timedelta(days=1):  # time zones can be a day ahead
            raise bad_request("That puzzle isn't out yet")
        raw = request.query_params.get("ids", "")
        ids = id_list(raw.split(",") if raw else [])
        if len(ids) > MAX_GUESSES:
            raise bad_request(f"There are only {MAX_GUESSES} guesses")
        answer = engine.get_movie_by_id(game.pick(day))
        guesses = []
        for movie_id in ids:
            row = engine.get_movie_by_id(movie_id) if movie_id else None
            if movie_id and row is None:
                raise bad_request("That movie is not in the catalog")
            guesses.append({"skipped": True} if row is None else {**card(row), **compare(row, answer)})
        solved = any(entry.get("correct") for entry in guesses)
        over = solved or len(guesses) == MAX_GUESSES
        return JSONResponse(
            {
                "guesses": guesses,
                "max": MAX_GUESSES,
                "clues": clues(answer)[: MAX_GUESSES if over else len(guesses) + 1],
                "poster": get_image_urls(int(answer["movie_id"]))["poster"],
                "solved": solved,
                "answer": card(answer) if over else None,
            }
        )

    cached = {"Cache-Control": "public, max-age=3600"}

    def galaxy(request: Request):
        return JSONResponse(galaxy_body, headers=cached)

    def wall(request: Request):
        """Films in the order their thumbnails appear in web/wall.jpg."""
        if wall_body is None:
            raise HTTPException(503, "The poster wall has not been built. Run: python -m model.posters")
        return JSONResponse(wall_body, headers=cached)

    def health(request: Request):
        return JSONResponse({"ok": True})

    def deck(request: Request):
        """Well-known films to rate, mixed so the first few cover different tastes."""
        known = movies.sort_values("vote_count", ascending=False).head(250).sample(40)
        return JSONResponse({"movies": cards(known)})

    async def http_error(request: Request, exc: HTTPException):
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    def api_missing(request: Request):
        raise HTTPException(404, "No such endpoint")

    def page(request: Request):
        return FileResponse(WEB_DIR / "index.html")

    return Starlette(
        routes=[
            Route("/api/meta", meta),
            Route("/api/today", today),
            Route("/api/search", search),
            Route("/api/browse", browse),
            Route("/api/deck", deck),
            Route("/api/guess", guess),
            Route("/api/galaxy", galaxy),
            Route("/api/wall", wall),
            Route("/healthz", health),
            Route("/api/random", surprise),
            Route("/api/for-you", for_you, methods=["POST"]),
            Route("/api/movies", by_ids),
            Route("/api/movies/{movie_id:movie}", movie),
            Route("/api/movies/{movie_id:movie}/similar", similar),
            Route("/api/movies/{movie_id:movie}/images", images),
            Route("/api/{rest:path}", api_missing),
            Mount("/static", FreshStaticFiles(directory=WEB_DIR)),
            Route("/{rest:path}", page),
        ],
        middleware=[Middleware(SecurityMiddleware), Middleware(GZipMiddleware, minimum_size=2000)],
        exception_handlers={HTTPException: http_error},
    )


def main() -> int:
    print("Loading the movie catalog...")
    try:
        engine = load_recommender()
    except DatasetNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 1
    port = int(os.getenv("PORT", "8000"))
    print(f"MovieMind AI is ready at http://localhost:{port}")
    uvicorn.run(
        create_app(engine),
        host=os.getenv("HOST", "127.0.0.1"),
        port=port,
        log_level="warning",
        server_header=False,
        proxy_headers=False,  # security.py reads the forwarded address itself
        limit_concurrency=200,
        timeout_keep_alive=10,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
