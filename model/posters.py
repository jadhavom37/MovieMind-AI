"""Collect TMDB image paths and build the thumbnail sheet for the poster wall.

Needs TMDB_API_KEY and requirements-dev.txt. Run: python -m model.posters
Writes data/posters.json, web/wall.jpg and data/wall.json.
"""

from __future__ import annotations

import io
import json
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from PIL import Image

from model.preprocess import DATA_DIR, ROOT_DIR, get_movie_catalog
from utils.api import TMDB_IMAGE_BASE, _request_movie, get_tmdb_api_key

COLUMNS, ROWS = 70, 69
TILE = (36, 54)


def with_retries(action, attempts: int = 4):
    for attempt in range(attempts):
        result = action()
        if result is not None:
            return result
        time.sleep(1.5 * (attempt + 1))
    return None


def thumbnail(path: str | None) -> Image.Image | None:
    def download():
        try:
            response = requests.get(f"{TMDB_IMAGE_BASE}/w92{path}", timeout=10)
            return response.content if response.ok else None
        except requests.RequestException:
            return None

    content = with_retries(download) if path else None
    return Image.open(io.BytesIO(content)).convert("RGB").resize(TILE, Image.LANCZOS) if content else None


def main() -> None:
    key = get_tmdb_api_key()
    if not key:
        raise SystemExit("Set TMDB_API_KEY first")
    movies = get_movie_catalog().sort_values("vote_count", ascending=False)
    ids = [int(movie_id) for movie_id in movies["movie_id"]]
    with ThreadPoolExecutor(12) as pool:
        payloads = list(pool.map(lambda i: with_retries(lambda: _request_movie(i, key)) or {}, ids))
        paths = {i: [p.get("poster_path"), p.get("backdrop_path")] for i, p in zip(ids, payloads)}
        (DATA_DIR / "posters.json").write_text(json.dumps(paths, separators=(",", ":")), encoding="utf-8")
        thumbs = dict(zip(ids, pool.map(lambda i: thumbnail(paths[i][0]), ids)))

    # The best-known films sit in the middle. Films without a poster are left out.
    usable = [i for i in ids if thumbs[i]]
    middle = ((COLUMNS - 1) / 2, (ROWS - 1) / 2)
    slots = sorted(range(COLUMNS * ROWS), key=lambda s: (s % COLUMNS - middle[0]) ** 2 + (s // COLUMNS - middle[1]) ** 2 * 2.25)
    order = [0] * len(slots)
    sheet = Image.new("RGB", (COLUMNS * TILE[0], ROWS * TILE[1]))
    for rank, slot in enumerate(slots):
        order[slot] = usable[rank % len(usable)]
        sheet.paste(thumbs[order[slot]], (slot % COLUMNS * TILE[0], slot // COLUMNS * TILE[1]))
    sheet.save(ROOT_DIR / "web" / "wall.jpg", quality=72, optimize=True)
    (DATA_DIR / "wall.json").write_text(json.dumps({"columns": COLUMNS, "rows": ROWS, "ids": order}, separators=(",", ":")))
    print(f"{len(usable)} of {len(ids)} films have posters")


if __name__ == "__main__":
    main()
