# MovieMind AI

MovieMind AI is an animated movie discovery website. It picks a movie of the day, maps the films around it, and recommends more based on what you like. It is built with Python, scikit-learn, Starlette, and plain JavaScript, with no build step.

![Movie of the day](docs/screenshots/movie-of-the-day.jpg)

**Contents:** [Features](#features) · [Screenshots](#screenshots) · [Quick start](#quick-start) · [How recommendations work](#how-recommendations-work) · [How the games and galaxy work](#how-the-games-and-galaxy-work) · [API](#api) · [Tests](#tests) · [Project structure](#project-structure) · [Troubleshooting](#troubleshooting)

## Features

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

| Movie galaxy | Film map |
| --- | --- |
| ![Movie galaxy](docs/screenshots/movie-galaxy.jpg) | ![Film map](docs/screenshots/film-map.jpg) |

| Guess the movie | Movie battle |
| --- | --- |
| ![Guess the movie](docs/screenshots/guess-the-movie.jpg) | ![Movie battle](docs/screenshots/movie-battle.jpg) |

## Built with

| Part | Tools |
| --- | --- |
| Recommendations | Python, pandas, NumPy, SciPy, scikit-learn |
| Web server | Starlette, Uvicorn |
| Website | HTML, CSS, JavaScript modules, SVG, WebGL |
| Posters | TMDB API |
| Original interface | Streamlit |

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

**3. Add the dataset**

Download the [TMDB 5000 Movie Dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata) from Kaggle and put these two files in `data/`:

- `tmdb_5000_movies.csv`
- `tmdb_5000_credits.csv`

**4. Turn on real posters (optional)**

Without a key, the site draws its own illustrated poster for every film. For real ones, create a free key in your [TMDB API settings](https://www.themoviedb.org/settings/api), then put the short **API Key** in a `.env` file:

```powershell
Copy-Item .env.example .env
notepad .env
```

`.env` is git-ignored. Never commit your key.

**5. Start the site**

```powershell
.\.venv\Scripts\python.exe server.py
```

Open http://localhost:8000. Press Ctrl+C in the terminal to stop.

### Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `TMDB_API_KEY` | none | Real posters and backdrops |
| `PORT` | `8000` | Port the site runs on |
| `HOST` | `127.0.0.1` | Address to listen on. The default only accepts connections from your own computer |

`TMDB_API_KEY` can go in `.env`. Set `PORT` and `HOST` in the terminal, for example `$env:PORT = "9000"`.

### Streamlit version

The original interface still works and uses the same engine:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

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
| `GET /api/galaxy` | Every film with its 3D position |
| `POST /api/for-you` | Picks for `{"liked": [], "disliked": [], "exclude": []}` |

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest
```

The tests need the dataset files but no API key.

### Rebuilding the galaxy

After changing the catalog or the feature weights, rebuild the galaxy with `python -m model.galaxy`. It takes a few minutes.

## Project structure

| Path | Purpose |
| --- | --- |
| `server.py` | Web server and JSON API |
| `web/` | The website: `app.js` (pages), `map.js` (film map), `art.js` (drawn posters), `guess.js`, `battle.js`, `galaxy.js`, `store.js` (saved data) |
| `model/preprocess.py` | Load, merge and clean the CSV files |
| `model/train_model.py` | Build the weighted features |
| `model/recommender.py` | Similar films, taste profiles and explanations |
| `model/search.py` | Title and people search |
| `model/daily.py` | Movie of the day |
| `model/guess.py` | Daily puzzle and its clues |
| `model/galaxy.py` | 3D layout (t-SNE), saved in `data/galaxy.json` |
| `model/evaluate.py` | Comparison with the original model |
| `utils/api.py` | TMDB poster and backdrop lookup |
| `app.py` | Streamlit interface |
| `docs/screenshots/` | Images in this README |
| `tests/` | Engine, server, Streamlit and TMDB client tests |

## Troubleshooting

| Problem | Fix |
| --- | --- |
| "TMDB dataset files are missing" | Put both CSV files in `data/`, unzipped |
| Posters are drawings, not real ones | Add your key to `.env` and restart the server |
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
