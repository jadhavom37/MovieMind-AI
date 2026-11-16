# MovieMind AI

MovieMind AI is a content-based movie recommendation system built with Python, scikit-learn, and Streamlit. Users can search the TMDB 5000 catalog, inspect movie details, and receive similar-title recommendations from TF-IDF vectors and cosine similarity.

The project is structured so the machine learning pipeline lives in `model/` and the web interface lives in `app.py`.

## Features

- Search movies by full or partial title
- Movie details: overview, year, genres, rating, runtime, director, and main cast
- Top 5–10 similar-movie recommendations with similarity percentages
- Genre filters (Action, Adventure, Comedy, Drama, Horror, Romance, Science Fiction, Thriller, Animation)
- Featured titles on the home page and a random “Surprise me” pick
- Favorites and watchlist stored in Streamlit session state
- Optional TMDB API posters and backdrops, with placeholders if the key is missing
- Dark, streaming-inspired interface

## Technologies

- Python
- Pandas and NumPy
- scikit-learn (`TfidfVectorizer`, cosine similarity)
- Streamlit
- Requests + python-dotenv for TMDB image lookups
- TMDB 5000 Movie Dataset

## Machine learning methodology

1. Merge `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` on movie ID.
2. Extract genres, keywords, overview, top cast, and director.
3. Clean text and combine those fields into a single `soup` feature.
4. Vectorize the soup with TF-IDF (unigrams and bigrams, English stop words).
5. For a selected movie, compute cosine similarity against the rest of the catalog.
6. Drop the selected title, optionally filter by genre, and return the top matches.

This is content-based filtering: recommendations come from movie metadata, not from other users’ ratings.

## Dataset

Source: [TMDB 5000 Movie Dataset on Kaggle](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata)

Required files (place them in `data/`):

- `tmdb_5000_movies.csv`
- `tmdb_5000_credits.csv`

If those files are not present, the app explains how to add them and does not invent movie records.

## Installation (Windows PowerShell)

```powershell
cd $env:USERPROFILE\MovieMind-AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks script activation:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### Optional TMDB posters

1. Create a free API key at [The Movie Database](https://www.themoviedb.org/settings/api).
2. Copy the example env file and add your key:

```powershell
Copy-Item .env.example .env
notepad .env
```

The recommendation engine works without an API key. Posters fall back to a placeholder image.

## Run the application

```powershell
cd $env:USERPROFILE\MovieMind-AI
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

Then open the local URL Streamlit prints (usually `http://localhost:8501`).

## Project structure

| Path | Purpose |
| --- | --- |
| `app.py` | Streamlit UI: search, details, recommendations, favorites, watchlist |
| `model/preprocess.py` | Load CSVs, merge, clean, build the combined text feature |
| `model/train_model.py` | Fit TF-IDF once and keep the matrix in memory |
| `model/recommender.py` | Search, similarity ranking, genre filtering, error handling |
| `utils/api.py` | TMDB poster/backdrop lookup with safe fallbacks |
| `utils/movie_details.py` | Format movie records for the UI |
| `data/` | TMDB CSV files |
| `assets/logo.png` | Branding |
| `tests/test_recommender.py` | Engine smoke tests on well-known titles |

## Screenshots

Run the app locally and capture:

1. Home page with featured movies
2. Search results
3. Movie details plus similar titles
4. Favorites / watchlist

Add those images to an `assets/screenshots/` folder and embed them here for your GitHub portfolio.

## Testing the recommendation engine

```powershell
.\.venv\Scripts\Activate.ps1
python tests\test_recommender.py
```

The script checks Interstellar, Titanic, The Dark Knight, Finding Nemo, and The Conjuring, confirms distinct recommendation lists, and verifies invalid titles fail gracefully.

## Future improvements

- Collaborative filtering or a hybrid model
- Persist favorites and watchlist in a database
- User accounts and rating history
- Trailer embeds from TMDB
- Approximate nearest neighbors for larger catalogs

## License

This project is intended for education and portfolio use. Movie metadata belongs to [TMDB](https://www.themoviedb.org/documentation/api). Please follow TMDB and Kaggle terms when redistributing data.
