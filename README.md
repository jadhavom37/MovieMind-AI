# 🎬 MovieMind AI

An AI-powered, content-based movie recommendation system with a Netflix-inspired Streamlit interface.
Search any movie, view its details and get similar-movie recommendations with similarity percentages.

## Features
- Search by (partial) title, popular movies on the home page, 🎲 random movie
- Movie details: poster, year, genres, overview, rating, runtime, director, main cast
- Top 5-10 AI recommendations with posters, genres, years and match %
- "Discover similar" on any recommendation to keep exploring
- Genre filter (Action, Adventure, Comedy, Drama, Horror, Romance, Science Fiction, Thriller, Animation)
- Favorites and watchlist (session state, no duplicates, removable)
- Works without a TMDB API key (clean SVG placeholder posters); never crashes on API failure

## Technologies
Python · Pandas · NumPy · Scikit-learn (TF-IDF, cosine similarity) · Streamlit · TMDB dataset + API

## Machine learning methodology
1. **Merge** `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` on movie id.
2. **Extract** genres, keywords, overview, top-5 cast and director (JSON columns parsed safely).
3. **Clean** text (lowercase, strip punctuation). Names/genres become single tokens (`Sam Worthington` → `samworthington`) so people and genres are not split into words. Directors are repeated twice for extra weight.
4. **Combine** everything into one `tags` column per movie.
5. **TF-IDF** (`TfidfVectorizer`, English stop-words, 20k features, sublinear TF) turns each movie into a sparse vector.
6. **Cosine similarity** between the selected movie's vector and all others; the movie itself is excluded, results are sorted, and the top N are returned with scores (shown as percentages).
Similarity is computed on demand for one row (fast, low memory) instead of storing a 4800×4800 matrix.

## Dataset
Download **TMDB 5000 Movie Dataset**: https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata
Unzip and place `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` inside `data/`.

## Installation (Windows PowerShell)
```powershell
cd MovieMind-AI
python -m venv venv
.\venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
```

### Optional: TMDB poster API key
Get a free key at https://www.themoviedb.org/settings/api, then:
```powershell
Copy-Item .env.example .env
notepad .env                     # set TMDB_API_KEY=your_key
```

## Run
```powershell
python -m model.train_model      # optional: builds the model (the app also does this automatically)
streamlit run app.py
```
Quick terminal test of the engine: `python -m model.recommender "Interstellar" "Titanic"`

## Tests
```powershell
pytest -v
```
Covers Interstellar, Titanic, The Dark Knight, Finding Nemo and The Conjuring: relevance, excluded self, sorted
scores, manual cosine check, genre filter, different results per movie, invalid titles.

## Project structure
```
app.py                  Streamlit UI (pages, cards, session state)
model/preprocess.py     load, merge, clean, feature engineering
model/train_model.py    TF-IDF training + saving artifacts
model/recommender.py    search + cosine-similarity recommendations (no UI code)
utils/api.py            TMDB posters/backdrops, placeholders, failure back-off
utils/movie_details.py  display formatting helpers
assets/logo.png         logo
tests/                  pytest suite
```

## Screenshots
_Add screenshots here (e.g. `docs/home.png`, `docs/details.png`)._

## Future improvements
Hybrid collaborative filtering · sentence-embedding (BERT) similarity · user accounts with persistent
watchlists (SQLite) · trailers and streaming availability · evaluation metrics · Docker + cloud deployment.

## Credits
Data: TMDB 5000 Movie Dataset (Kaggle). This product uses the TMDB API but is not endorsed or certified by TMDB.
