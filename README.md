# MovieMind AI

An AI-powered, content-based movie recommendation system by **Aniruddha Rath** and **Om Jadhav**.

Primary UI: **React + Vite** frontend talking to a **FastAPI** backend. A **Streamlit** UI (`app.py`) remains available and uses the same model package.

Search any movie, open details, get similar-movie recommendations with match %, build a taste profile, or describe a mood in natural language — all offline against the TMDB 5000 dataset (optional TMDB API key only for posters).

## Features

### Core discovery
- Search by (partial) title with **autocomplete suggestions** (debounced, keyboard-accessible)
- Popular movies on the home page, random Discover
- Movie **detail modal**: poster/backdrop, tagline, overview, genres, keywords, cast, director, year, runtime, rating, vote count, popularity
- Top AI recommendations with posters, genres, years and match %
- "Find Similar" on any card to keep exploring
- Watchlist (browser `localStorage`, no accounts)

### Filters and sorting (backend-applied before limits)
- Genre chips from the dataset
- Minimum rating, max runtime (including Under 2 hours), decade
- Sort by relevance/popularity, highest rated, newest, oldest, shortest runtime
- Works on Trending, Search Results, and Recommendations
- Reset filters + empty state when nothing matches

### Smarter AI
- **"Why this movie?"** deterministic explanations (shared genres / director / cast / keywords — never invented text)
- **Taste profile**: pick 3–5 favourites; average their TF-IDF vectors; ranked recommendations with explanations
- **Mood / natural-language search**: e.g. `dark sci-fi under 2 hours` — synonym expansion + parsed runtime/decade/rating/genre/negation filters; no external LLM
- **Like / Dislike / Watched** feedback in `localStorage`; watched and disliked excluded from results; liked/disliked centroids lightly re-rank POST endpoints (match % still shows base cosine similarity)

### Resilience
- Works without a TMDB API key (SVG placeholder posters); never crashes on API failure

## Technologies
Python · Pandas · NumPy · Scikit-learn (TF-IDF, cosine similarity) · FastAPI · React · Vite · Streamlit · TMDB dataset + optional API · Docker Compose

## Machine learning methodology
1. **Merge** `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` on movie id.
2. **Extract** genres, keywords, overview, top-5 cast and director (JSON columns parsed safely).
3. **Clean** text (lowercase, strip punctuation). Names/genres become single tokens (`Sam Worthington` → `samworthington`). Directors are repeated twice for extra weight; genres are weighted.
4. **Combine** everything into one `tags` column per movie.
5. **TF-IDF** (`TfidfVectorizer`, English stop-words, 20k features, sublinear TF) turns each movie into a sparse vector. The **vectorizer is retained** in artifacts for mood query transforms.
6. **Cosine similarity** between the selected movie (or taste/mood query vector) and all others; self/seeds excluded; optional filters applied **before** taking top N.

### Taste profile
Seed movie TF-IDF rows are averaged and L2-normalised; catalogue movies are ranked by cosine similarity to that profile vector.

### Mood search
Query text is synonym-expanded and transformed with the saved vectorizer into the same space as movie tags. Simple constraints (runtime, decade/year, rating, genres, `not`/`no` genres) are parsed and applied as filters. Matched terms and applied filters are returned for the UI.

### Feedback re-rank (POST endpoints only)
Displayed match % is always **base** cosine similarity. Ranking adjustment (documented in code):

`score = 0.85 * base + 0.15 * sim(liked_centroid) - 0.10 * sim(disliked_centroid)` (clamped ≥ 0)

`GET /api/movies/{id}/recommendations` stays backward compatible; optional `exclude_ids` can drop watched/disliked before the limit. Liked blending is used on taste-profile and mood-search POSTs.

## Dataset
Download **TMDB 5000 Movie Dataset**: https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata  
Unzip and place `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` inside `data/`.

## Installation (Windows PowerShell)
```powershell
cd MovieMind-AI
python -m venv venv
.\venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
pip install -r Backend\requirements.txt
cd Frontend
npm install
cd ..
```

### Optional: TMDB poster API key
Get a free key at https://www.themoviedb.org/settings/api, then:
```powershell
Copy-Item .env.example .env
notepad .env                     # set TMDB_API_KEY=your_key
```

## Run with Docker (recommended for React + API)
```powershell
docker compose up -d --build
```
- Frontend: http://localhost:5173  
- Backend: http://localhost:8000  
- API docs: http://localhost:8000/docs  
- Health: http://localhost:8000/api/health  

## Run without Docker
```powershell
python -m model.train_model      # optional: builds the model (apps also do this automatically)
uvicorn Backend.main:app --reload --port 8000
# other terminal:
cd Frontend
npm run dev
```

Streamlit UI (legacy, still supported):
```powershell
streamlit run app.py
```

Quick terminal test of the engine: `python -m model.recommender "Interstellar" "Titanic"`

## API surface

### Existing (extended with optional filter/sort params; defaults preserve old behaviour)
| Method | Path | Notes |
|--------|------|--------|
| GET | `/api/health` | Model + dataset status |
| GET | `/api/movies/popular` | Optional: `genres`, `min_rating`, `max_runtime`, `year_min`, `year_max`, `sort_by`, `limit` |
| GET | `/api/movies/search` | `q` + same optional filters/sort |
| GET | `/api/movies/random` | One random title |
| GET | `/api/movies/genres` | Unique genre list |
| GET | `/api/movies/{id}` | Full detail fields from the dataset + poster URLs |
| GET | `/api/movies/{id}/recommendations` | Cosine similars; optional filters + `exclude_ids`; each item may include `explanation` |
| GET | `/api/suggestions` | Fuzzy title suggestions for autocomplete |

### New
**POST `/api/recommendations/taste-profile`**
```json
{
  "movie_ids": [157336, 155],
  "limit": 12,
  "exclude_ids": [],
  "liked_ids": [],
  "disliked_ids": []
}
```
Response: `{ "seeds": [...], "total": N, "recommendations": [ ... similarity, explanation ... ] }`

**POST `/api/movies/mood-search`**
```json
{
  "query": "dark sci-fi under 2 hours",
  "limit": 12,
  "exclude_ids": [],
  "liked_ids": [],
  "disliked_ids": []
}
```
Response: `{ "query", "applied_filters", "matched_terms", "total", "movies": [ ... ] }`

## Tests
```powershell
pytest -v
```
Covers classic recommendation cases plus taste profile (seed exclusion, sorted scores), mood parsing (runtime/decade/rating/negated genre), feedback exclusion, and explanations that only contain genuinely shared metadata.

## Frontend checks
```powershell
cd Frontend
npm run lint
npm run build
```

## Project structure
```
app.py                  Streamlit UI (still supported)
Backend/main.py         FastAPI app
Frontend/src/App.jsx    React SPA (primary UI)
model/preprocess.py     load, merge, clean, feature engineering
model/train_model.py    TF-IDF training + saving artifacts
model/recommender.py    search, filters, recommend, taste, mood, explanations
utils/api.py            TMDB posters/backdrops, placeholders, failure back-off
utils/movie_details.py  Streamlit display formatting helpers
tests/                  pytest suite
docker-compose.yml      frontend :5173 + backend :8000
```

## Credits
Data: TMDB 5000 Movie Dataset (Kaggle). This product uses the TMDB API but is not endorsed or certified by TMDB.
