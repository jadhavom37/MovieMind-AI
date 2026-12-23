# MovieMind AI

MovieMind AI is an animated movie discovery website. It picks a movie of the day, maps the films around it, and recommends more based on what you like. It is built with Python, scikit-learn, Starlette, and plain JavaScript, with no build step.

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

The site works without a key: it draws its own illustrated poster for every film. Restart the server after adding one.

## Run the website

```powershell
.\.venv\Scripts\python.exe server.py
```

Then open http://localhost:8000. Set the `PORT` environment variable to use another port.

The original Streamlit interface still works and uses the same engine:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

After changing the catalog or the feature weights, rebuild the galaxy with `python -m model.galaxy`. It takes a few minutes.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest
```

The tests need the dataset files but no API key.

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
| `tests/` | Engine, server, Streamlit and TMDB client tests |

## Ideas for later

- Collaborative filtering with MovieLens ratings
- Sentence embeddings for plot similarity
- A newer catalog from the TMDB API (the dataset ends in 2017)

## License

This project is intended for education and portfolio use. Movie metadata belongs to [TMDB](https://www.themoviedb.org/documentation/api). Please follow TMDB and Kaggle terms when redistributing data.
