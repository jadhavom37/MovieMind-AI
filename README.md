# MovieMind AI

MovieMind AI is an animated movie discovery website. It picks a movie of the day, maps the films around it, and recommends more based on what you like. It is built with Python, scikit-learn, Starlette, and plain JavaScript, with no build step.

![Movie of the day](docs/screenshots/movie-of-the-day.jpg)

**Contents:** [Features](#features) · [Screenshots](#screenshots) · [Tech stack](#tech-stack) · [Quick start](#quick-start) · [How recommendations work](#how-recommendations-work) · [How the games and galaxy work](#how-the-games-and-galaxy-work) · [API](#api) · [Tests](#tests) · [Project structure](#project-structure) · [Troubleshooting](#troubleshooting)

## Features

- **Fireplace room:** a 3D winter room behind the site, with a TV over the fire. Move the mouse to look around, click the TV to change film, the fire to stoke it, or the tree for its lights. A button at the bottom of the page turns it off.
- **Poster wall:** every film with a poster in one endless wall, with a lens that follows your pointer. Drag, zoom, filter by genre, or let it pick for you.
- **Movie of the day:** one pick per calendar date, the same for everyone, with a film-leader countdown, a timer to the next film, and the past week's picks. No film repeats for two years.
- **Film map:** similar films orbit the one you chose. Drag them around, or select one to see what connects them.
- **For you:** swipe right or left on films you know, and picks update after every swipe.
- **Guess the movie:** a daily puzzle with six tries at a blurred poster that sharpens as clues appear.
- **Movie battle:** pick the better of two films. Elo scores build your personal top 10.
- **Movie galaxy:** every film as a star in 3D, with similar films close together.
- **Search:** handles typos, accents and punctuation, and finds directors and actors. Press `/` anywhere.
- **Browse:** filter by genre and decade, and sort by popularity, rating or date.
- **Likes and watchlist:** kept in your browser between visits.
- Works on phones and with a keyboard, and turns animation off if your system asks for reduced motion.

## Screenshots

![Poster wall](docs/screenshots/poster-wall.jpg)

| Movie galaxy | Film map |
| --- | --- |
| ![Movie galaxy](docs/screenshots/movie-galaxy.jpg) | ![Film map](docs/screenshots/film-map.jpg) |

| Guess the movie | Movie battle |
| --- | --- |
| ![Guess the movie](docs/screenshots/guess-the-movie.jpg) | ![Movie battle](docs/screenshots/movie-battle.jpg) |

## Tech stack

| Area | Technology | Used for |
| --- | --- | --- |
| Language | Python 3.11+, JavaScript (ES modules), HTML, CSS | Server and engine, website |
| Data | pandas, NumPy | Cleaning and holding the film catalog |
| Machine learning | scikit-learn, SciPy | TF-IDF features, sparse similarity, SVD and t-SNE for the galaxy |
| Web server | Starlette, Uvicorn | JSON API and static files |
| Graphics | WebGL, WebGL 2, SVG, Canvas | Fireplace, galaxy, poster wall, drawn posters |
| 3D art | Blender | Rendering the fireplace room and its flames |
| Storage | Browser localStorage | Likes, watchlist and scores. There is no database |
| External service | TMDB | Posters and backdrops |
| Testing | unittest, GitHub Actions | 30 tests, run on every push |
| Deployment | Docker, Render | Container image and hosting setup |
| Original interface | Streamlit | The first version, still included |

## Quick start

You need [Python](https://www.python.org/downloads/) 3.11 or newer and [Git](https://git-scm.com/downloads). The commands are for Windows PowerShell.

**1. Get the code**

```powershell
git clone https://github.com/jadhavom37/MovieMind-AI.git
cd MovieMind-AI
```

**2. Install the packages**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**3. Start the site**

```powershell
.\.venv\Scripts\python.exe server.py
```

Open http://localhost:8000. Press Ctrl+C in the terminal to stop.

### Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `TMDB_API_KEY` | none | Optional. Looks up images missing from `data/posters.json` |
| `PORT` | `8000` | Port the site runs on |
| `HOST` | `127.0.0.1` | Address to listen on. The default only accepts connections from your own computer |
| `TRUSTED_PROXIES` | `0` | How many proxies stand in front of the site, so rate limits see the real visitor. Render needs `1` |
| `HTTPS_ONLY` | off | Set to `1` on an HTTPS host to send the HSTS header |

`TMDB_API_KEY` can go in `.env`, which is git-ignored (copy `.env.example`). Never commit your key. Set `PORT` and `HOST` in the terminal, for example `$env:PORT = "9000"`.

### Streamlit version

The original interface still works and uses the same engine:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
```

## Deploy

The repository holds everything the site needs, so a host needs no dataset and no API key.

**Render:** push to GitHub, then in Render choose **New > Blueprint** and pick this repository. `render.yaml` sets up the rest. Free services sleep when idle, so the first visit after a break is slow.

**Any Docker host:**

```powershell
docker build -t moviemind .
docker run -p 8000:8000 moviemind
```

It uses about 150 MB of memory. `/healthz` answers health checks.

### Security

- A strict Content Security Policy and other protective headers on every response
- Rate limits per visitor and a 32 KB limit on request bodies
- A container that runs as an ordinary user and holds no secrets
- No accounts, cookies or database, so there is no visitor data to leak

## How recommendations work

1. Plot, keywords, genres, director and cast are each turned into their own TF-IDF vector, then joined with fixed weights (`FEATURE_WEIGHTS` in `model/train_model.py`).
2. Cosine similarity finds candidates.
3. Candidates are re-ranked by rating and vote count, so obscure or poorly rated films need a stronger match.
4. A diversity step avoids lists of near-identical films.
5. Each result lists the director, cast, themes or genres it shares.

This is content-based filtering: it uses film metadata, not other people's ratings.

### Evaluation

`python -m model.evaluate` compares this with the original single-text TF-IDF model. The dataset has no user ratings, so sequels stand in as the answer key. Titles are never used as a feature.

| | Sequels found in top 10 | Picks with under 50 votes |
| --- | --- | --- |
| Original model | 74.0% | 32.3% |
| Current model | 86.0% | 7.3% |

Finding sequels is only a stand-in for whether people like the recommendations.

## How the games and galaxy work

- **Movie of the day:** the 730 best-rated films with enough votes are shuffled once with a fixed seed, and the date picks the position. Every visitor gets the same film without a database.
- **Guess the movie:** works the same way, using the 500 most-voted films. The server checks guesses and only sends the answer when the game ends.
- **Movie battle:** each choice updates two Elo scores, as in chess rankings. Beating a highly ranked film counts for more.
- **Movie galaxy:** the film features are reduced to 50 dimensions with SVD, then to 3 with t-SNE. The browser draws the result with WebGL.
- **For you:** films are scored by closeness to your likes, minus closeness to your dislikes.

Likes, streaks, scores and the watchlist stay in the browser's local storage. There are no accounts, and clearing site data erases them.

## API

All endpoints return JSON.

| Endpoint | Returns |
| --- | --- |
| `GET /api/meta` | Film count, genres, decades, and whether posters are on |
| `GET /api/today?date=2026-01-31` | Movie of the day and the six before it |
| `GET /api/search?q=nolan&genre=Drama&limit=10` | Films matching a title or person |
| `GET /api/browse?genre=Horror&decade=1980&sort=rated&page=0` | One page of the catalog. `sort` is `popular`, `rated`, `newest` or `oldest` |
| `GET /api/movies/157336` | One film |
| `GET /api/movies/157336/similar?limit=12` | Similar films with reasons, and the links between them |
| `GET /api/movies/157336/images` | Poster and backdrop URLs |
| `GET /api/movies?ids=157336,27205` | Several films |
| `GET /api/random?genre=Comedy` | A random film |
| `GET /api/deck` | 40 well-known films to rate |
| `GET /api/guess?date=2026-01-31&ids=27205,0` | Puzzle state after those guesses (0 is a skip) |
| `GET /api/wall` | Films in the order they appear on the poster wall |
| `GET /healthz` | `{"ok": true}` when the site is up |
| `GET /api/galaxy` | Every film with its 3D position |
| `POST /api/for-you` | Picks for `{"liked": [], "disliked": [], "exclude": []}` |

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest
```

The tests need `requirements-dev.txt` but no API key. GitHub Actions runs them on every push.

### Rebuilding the galaxy

After changing the catalog or the feature weights, rebuild the galaxy with `python -m model.galaxy`. It takes a few minutes.

### Rebuilding the catalog and posters

The site reads `data/catalog.json.gz`. To rebuild it, put `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` from the [TMDB 5000 Movie Dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata) in `data/` and run `python -m model.preprocess`. Then run `python -m model.posters` with `TMDB_API_KEY` set, to refresh the image paths and the poster wall.

### Rebuilding the fireplace room

The room and its flames were made in [Blender](https://www.blender.org/) 4. The site adds up one image per light source, so the fire, TV and tree lights stay live. To change it, edit the scripts in `art/`, then run:

```powershell
blender -b --python art/room.py -- renders/room
blender -b --python art/exr_to_npy.py -- renders/room
blender -b --python art/fire.py -- renders/fire
python art/pack.py renders/room renders/fire
```

## Project structure

| Path | Purpose |
| --- | --- |
| `server.py` | Web server and JSON API |
| `security.py` | Headers, rate limits and request size limit |
| `web/` | The website: `app.js` (pages), `room.js` (fireplace room), `wall.js` (poster wall), `map.js` (film map), `art.js` (drawn posters), `guess.js`, `battle.js`, `galaxy.js`, `store.js` (saved data), `icons.js`, `doors/` (game card pictures) |
| `art/` | Blender scripts for the fireplace room |
| `model/preprocess.py` | Load, merge and clean the CSV files |
| `model/train_model.py` | Build the weighted features |
| `model/recommender.py` | Similar films, taste profiles and explanations |
| `model/search.py` | Title and people search |
| `model/daily.py` | Movie of the day |
| `model/guess.py` | Daily puzzle and its clues |
| `model/galaxy.py` | 3D layout (t-SNE), saved in `data/galaxy.json` |
| `model/posters.py` | Image paths and the poster wall sheet |
| `model/evaluate.py` | Comparison with the original model |
| `utils/api.py` | TMDB poster and backdrop lookup |
| `app.py` | Streamlit interface |
| `docs/screenshots/` | Images in this README |
| `docs/wiki/` | Source of the GitHub wiki pages |
| `tests/` | Engine, server, Streamlit and TMDB client tests |

## Troubleshooting

| Problem | Fix |
| --- | --- |
| "TMDB dataset files are missing" | `data/catalog.json.gz` is gone. Restore it from the repository |
| The site feels slow | Turn off the fireplace room at the bottom of the page |
| Posters are drawings, not real ones | Check that `image.tmdb.org` is not blocked on your network |
| Port 8000 is in use | Run `$env:PORT = "9000"`, then start the server again |
| The galaxy page says 3D graphics are off | Turn on hardware acceleration in your browser |
| The first start takes minutes | `data/galaxy.json` is missing or doesn't match the catalog, so it is being rebuilt once |

## Ideas for later

- Collaborative filtering with MovieLens ratings
- Sentence embeddings for plot similarity
- A newer catalog from the TMDB API (the dataset ends in 2017)

## Credits and license

- Film data: [TMDB 5000 Movie Dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata) on Kaggle.
- Posters and backdrops: [TMDB](https://www.themoviedb.org/). This product uses the TMDB API but is not endorsed or certified by TMDB. Artwork belongs to its owners.

This project is intended for education and portfolio use. Movie metadata belongs to [TMDB](https://www.themoviedb.org/documentation/api). Please follow TMDB and Kaggle terms when redistributing data.
