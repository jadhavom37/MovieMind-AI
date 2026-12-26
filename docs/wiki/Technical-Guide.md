# Technical guide

How MovieMind AI works inside. For what it does, see the [Home page](https://github.com/jadhavom37/MovieMind-AI/wiki). For installation and the full endpoint list, see the [README](https://github.com/jadhavom37/MovieMind-AI#readme).

**Contents**

1. [Architecture](#architecture)
2. [Data](#data)
3. [Recommendation engine](#recommendation-engine)
4. [Search](#search)
5. [Daily film, games and galaxy](#daily-film-games-and-galaxy)
6. [Web server and API](#web-server-and-api)
7. [Website](#website)
8. [Security](#security)
9. [Testing and deployment](#testing-and-deployment)
10. [Design decisions](#design-decisions)
11. [Limitations](#limitations)

## Architecture

One Python process serves both the JSON API and the website. The film data and the features built from it stay in memory. There is no database.

```mermaid
flowchart LR
  subgraph Browser
    A[JavaScript modules] --- S[(localStorage)]
  end
  subgraph Server["Python process"]
    X[SecurityMiddleware] --> G[GZip] --> R[Routes in server.py]
    R --> E[MovieRecommender]
    E --- M[(Catalog and features in memory)]
  end
  A -->|"/api requests"| X
  R -->|JSON| A
  A -->|posters| T[TMDB image server]
```

**Startup**

1. `load_recommender()` reads `data/catalog.json.gz`.
2. `train_recommendation_model()` builds the feature matrix.
3. `create_app()` loads the galaxy and poster wall data and sets up the routes.
4. Uvicorn starts listening.

**One request, from click to screen**

```mermaid
sequenceDiagram
  participant B as app.js
  participant S as security.py
  participant R as server.py
  participant E as recommender.py
  B->>S: GET /api/movies/157336/similar
  S->>S: Check the rate limit
  S->>R: Pass it on
  R->>E: similar(), then explain()
  E-->>R: Films, scores and reasons
  R-->>B: JSON
  B->>B: Draw the film map
```

## Data

The source is the TMDB 5000 dataset, two CSV files that `model/preprocess.py` joins on the film ID. It parses the JSON lists inside the columns, keeps the first five cast members, finds the director, and fills in missing values. The result is 4,803 films, saved as `data/catalog.json.gz`.

| File | Contents | Built by |
| --- | --- | --- |
| `data/catalog.json.gz` | Cleaned film catalog | `python -m model.preprocess` |
| `data/galaxy.json` | 3D position of every film | `python -m model.galaxy` |
| `data/posters.json` | TMDB image paths | `python -m model.posters` |
| `data/wall.json`, `web/wall.jpg` | Order and thumbnails for the poster wall | `python -m model.posters` |

These files are in the repository, so a deployed site needs no API key and no CSV files.

## Recommendation engine

This is content-based filtering. It compares films by their own details and uses no viewing history from other people.

### 1. Turn each film into numbers

`model/train_model.py` makes a separate TF-IDF vector for each group of features. TF-IDF gives a rare word such as "wormhole" more weight than a common one.

| Feature | Weight |
| --- | --- |
| Plot | 0.30 |
| Keywords | 0.30 |
| Genres | 0.20 |
| Director | 0.10 |
| Cast | 0.10 |

- The plot uses single words and word pairs. The other groups treat each name as one token, so "Science Fiction" is never split.
- Every group is scaled to length 1 and multiplied by the square root of its weight. A dot product of two films is therefore a weighted average of their cosine similarities, from 0 to 1.
- The result is a sparse matrix of 4,803 rows and 38,985 columns. About 0.1% of it is filled, so it takes only a few megabytes.

### 2. Rank the candidates

`_rank()` in `model/recommender.py` mixes similarity with quality:

```text
quality = 0.4 × rating percentile + 0.6 × how well known the film is
score   = similarity × (0.65 + 0.35 × quality)
```

Ratings with few votes are first pulled toward the average (a Bayesian average with 300 prior votes), so a film with two perfect votes doesn't beat a classic.

### 3. Keep the list varied

From the best 80 candidates, films are chosen one at a time. Each candidate loses up to 25% of its score for resembling a film already chosen. This is a form of maximal marginal relevance.

### 4. Explain each pick

`explain()` lists what two films share, in this order: director, cast, the rarest shared themes, then genres.

### Taste profiles

`for_taste()` powers the For you page:

```text
taste = 0.6 × closest liked film + 0.4 × average of liked films − 0.4 × closest disliked film
```

The result goes through the same ranking steps.

### Evaluation

The dataset has no user ratings, so sequels act as the answer key: "Iron Man 2" should appear for "Iron Man". Titles are never used as a feature.

| | Sequels found in top 10 | Picks with under 50 votes |
| --- | --- | --- |
| Original model (one TF-IDF text per film) | 74.0% | 32.3% |
| Current model | 86.0% | 7.3% |

Run it with `python -m model.evaluate`. Finding sequels is only a stand-in for whether people like the recommendations.

## Search

`model/search.py` ignores case, accents and punctuation, then sorts matches into tiers: exact title, title without "The", start of the title, start of a word, any part of the title, and finally a director or actor. Popularity settles ties.

If nothing matches, it falls back to fuzzy search. Character groups of 2 to 4 letters find likely titles, and `SequenceMatcher` keeps those that are at least 72% similar.

## Daily film, games and galaxy

| Feature | Method |
| --- | --- |
| Movie of the day | 730 highly rated films, shuffled once with a fixed seed. The date picks the position, so no storage is needed |
| Guess the movie | The same method with 500 well-known films. The server checks guesses and names the answer only when the game ends |
| Movie battle | Elo ratings that start at 1000 with a K-factor of 48, kept in the browser |
| Movie galaxy | Features reduced to 50 dimensions with truncated SVD, then to 3 with t-SNE, and drawn with WebGL |
| Film map | A small force simulation. Distance from the middle follows the similarity score |

## Web server and API

`server.py` uses Starlette and Uvicorn. Most handlers are ordinary functions, which Starlette runs in a thread pool. `/api/for-you` is asynchronous because it reads a request body, and it sends the scoring to the thread pool.

| Endpoint | Used by |
| --- | --- |
| `GET /api/today` | Home page |
| `GET /api/search`, `GET /api/browse` | Search and Browse |
| `GET /api/movies/{id}` and `/similar`, `/images` | Film page |
| `GET /api/deck`, `POST /api/for-you` | For you |
| `GET /api/guess` | Guess the movie |
| `GET /api/galaxy`, `GET /api/wall` | Galaxy and poster wall |
| `GET /healthz` | Hosting health checks |

Errors have one shape, `{"error": "message"}`:

| Status | Meaning |
| --- | --- |
| 400 | Invalid input |
| 404 | Unknown film or endpoint |
| 413 | Request body over 32 KB |
| 429 | Too many requests |
| 500 | Unexpected error. Details go only to the server log |
| 503 | The poster wall data is missing |

## Website

The site is a single-page app in plain JavaScript modules, with no framework and no build step.

- **Routing:** `route()` in `web/app.js` matches the address to a view. Each view returns a title, its HTML and a `ready()` function that adds behaviour.
- **State:** `web/store.js` keeps likes, passes and the watchlist in `localStorage`. Games keep their own small records there.
- **Posters:** `web/art.js` draws an SVG poster for every film. The real one fades in over it when it nears the screen.
- **Galaxy and wall:** drawn on the graphics card, with WebGL and WebGL 2.
- **Fireplace room:** Blender rendered the room once per light source. `web/room.js` adds those images together live, so the fire, TV and tree lights change separately. The flames are frames from a Blender fire simulation.
- **Styles:** `web/style.css` starts with tokens for type, spacing, corners, colour and motion.

## Security

- `security.py` adds a Content Security Policy that only runs the site's own scripts, plus other protective headers.
- Each visitor gets a token bucket: a burst of 120 API requests, refilled at 15 per second. IPv6 visitors are grouped by /64 network.
- Request bodies are limited to 32 KB, counted while reading rather than trusting the `Content-Length` header.
- Text is escaped before it is put into a page.
- The container runs as an ordinary user and holds no secrets.
- The optional TMDB key belongs in `.env`, which Git ignores.

## Testing and deployment

There are 30 automated tests for the engine, a real HTTP server, the TMDB client and the older Streamlit interface. GitHub Actions runs them on every push and also builds the Docker image.

The site deploys as a Docker container. `render.yaml` describes the service for Render, with `TRUSTED_PROXIES=1` so rate limits see visitors rather than Render's proxy. In a local test the container used about 160 MB of memory.

## Design decisions

| Decision | Reason | Trade-off |
| --- | --- | --- |
| No database | The catalog is small and never changes while running | No accounts, and likes don't sync between devices |
| Features built at startup | Nothing extra to store or keep in step with the code | Startup takes several seconds |
| Similarity computed per request | Avoids storing 23 million film pairs, and takes a few hundredths of a second | More work on each request |
| Content-based filtering | Works without user ratings, and picks can be explained | Can't learn from what similar people enjoyed |
| TF-IDF instead of embeddings | Fast, light and easy to explain | Misses different words with the same meaning |
| Plain JavaScript | Few parts and no build step | More code written by hand than with a framework |

## Limitations

- The catalog ends in 2017.
- Rate limits are counted in one process, so running several copies would need a shared store such as Redis.
- The evaluation uses sequels, not real user feedback.
- Likes and scores live in one browser.

**Ideas for later:** collaborative filtering with MovieLens ratings, sentence embeddings for plots, and a newer catalog from the TMDB API.
