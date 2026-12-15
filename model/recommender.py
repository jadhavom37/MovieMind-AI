"""Content-based recommendation engine (no Streamlit code in here)."""
from __future__ import annotations

import difflib
import re
import sys
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

from model.preprocess import CREDITS_CSV, MOVIES_CSV
from model.train_model import ARTIFACT_PATH, load_artifacts, train

# Feedback re-rank: match % still shows base cosine similarity; this blend only
# reorders results. score = 0.85 * base + 0.15 * liked_centroid - 0.10 * disliked_centroid
LIKED_BLEND_WEIGHT = 0.15
DISLIKED_PENALTY_WEIGHT = 0.10
BASE_SIM_WEIGHT = 0.85

# Mood synonym expansion (query words -> dataset-friendly tokens).
MOOD_SYNONYMS: dict[str, list[str]] = {
    "dark": ["gritty", "noir", "bleak", "dark"],
    "gritty": ["gritty", "dark", "bleak"],
    "funny": ["comedy", "humor", "funny", "hilarious"],
    "hilarious": ["comedy", "funny", "hilarious"],
    "scary": ["horror", "thriller", "scary", "terror"],
    "frightening": ["horror", "scary", "terror"],
    "romantic": ["romance", "love", "romantic"],
    "love": ["romance", "love", "romantic"],
    "space": ["space", "alien", "astronaut", "spaceship"],
    "alien": ["alien", "space", "extraterrestrial"],
    "family": ["family", "kids", "children"],
    "action": ["action", "adventure", "fight"],
    "epic": ["epic", "adventure", "grand"],
    "feel-good": ["heartwarming", "uplifting", "feelgood"],
    "feelgood": ["heartwarming", "uplifting", "feelgood"],
    "mind-bending": ["mindbending", "twist", "complex"],
    "violent": ["violent", "blood", "brutal"],
    "wholesome": ["family", "heartwarming", "wholesome"],
    "suspense": ["thriller", "suspense", "mystery"],
    "mystery": ["mystery", "detective", "thriller"],
    "war": ["war", "battle", "military"],
    "fantasy": ["fantasy", "magic", "wizard"],
    "crime": ["crime", "gangster", "heist"],
    "animated": ["animation", "animated", "cartoon"],
    "animation": ["animation", "animated"],
}

KNOWN_GENRES = [
    "Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary",
    "Drama", "Family", "Fantasy", "History", "Horror", "Music", "Mystery",
    "Romance", "Science Fiction", "TV Movie", "Thriller", "War", "Western",
]


class MovieNotFoundError(ValueError):
    """Raised for unknown / empty titles or ids. Carries close-match suggestions."""

    def __init__(self, message: str, suggestions: list[str] | None = None):
        super().__init__(message)
        self.suggestions = suggestions or []


def apply_filters(
    df: pd.DataFrame,
    *,
    genres: list[str] | None = None,
    exclude_genres: list[str] | None = None,
    min_rating: float | None = None,
    max_runtime: float | None = None,
    year_min: int | None = None,
    year_max: int | None = None,
) -> pd.DataFrame:
    """Filter a movies DataFrame. Applied before result limits."""
    if df.empty:
        return df

    out = df
    if genres:
        wanted = set(genres)
        mask = out["genres"].apply(
            lambda g: bool(set(g if isinstance(g, list) else []) & wanted)
        )
        out = out[mask]

    if exclude_genres:
        banned = set(exclude_genres)
        mask = out["genres"].apply(
            lambda g: not bool(set(g if isinstance(g, list) else []) & banned)
        )
        out = out[mask]

    if min_rating is not None:
        out = out[out["vote_average"] >= float(min_rating)]

    if max_runtime is not None:
        out = out[out["runtime"].notna() & (out["runtime"] <= float(max_runtime))]

    if year_min is not None:
        out = out[out["release_year"].notna() & (out["release_year"] >= int(year_min))]

    if year_max is not None:
        out = out[out["release_year"].notna() & (out["release_year"] <= int(year_max))]

    return out


def apply_sort(df: pd.DataFrame, sort_by: str = "relevance") -> pd.DataFrame:
    """Sort movies. 'relevance' keeps the current row order."""
    if df.empty or sort_by in (None, "", "relevance"):
        return df

    out = df.copy()
    if sort_by == "popularity":
        return out.sort_values("popularity", ascending=False)
    if sort_by in ("rating", "highest_rated"):
        return out.sort_values("vote_average", ascending=False)
    if sort_by == "newest":
        return out.sort_values("release_year", ascending=False, na_position="last")
    if sort_by == "oldest":
        return out.sort_values("release_year", ascending=True, na_position="last")
    if sort_by in ("shortest", "shortest_runtime"):
        return out.sort_values("runtime", ascending=True, na_position="last")
    return out


def build_explanation(
    candidate: pd.Series,
    sources: list[pd.Series],
    *,
    seed_title: str | None = None,
    mood_terms: list[str] | None = None,
    applied_filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministic explanation from real metadata only — never invented."""
    cand_genres = set(candidate["genres"] if isinstance(candidate.get("genres"), list) else [])
    cand_cast = set(candidate["cast"] if isinstance(candidate.get("cast"), list) else [])
    cand_keywords = set(
        candidate["keywords"] if isinstance(candidate.get("keywords"), list) else []
    )
    cand_director = str(candidate.get("director") or "").strip()

    shared_genres: set[str] = set()
    shared_cast: set[str] = set()
    shared_keywords: set[str] = set()
    shared_director: str | None = None
    closest_seed = seed_title

    for src in sources:
        src_genres = set(src["genres"] if isinstance(src.get("genres"), list) else [])
        src_cast = set(src["cast"] if isinstance(src.get("cast"), list) else [])
        src_keywords = set(src["keywords"] if isinstance(src.get("keywords"), list) else [])
        src_director = str(src.get("director") or "").strip()

        shared_genres |= cand_genres & src_genres
        shared_cast |= cand_cast & src_cast
        shared_keywords |= cand_keywords & src_keywords
        if cand_director and cand_director == src_director:
            shared_director = cand_director

    genre_list = sorted(shared_genres)
    cast_list = sorted(shared_cast)[:5]
    keyword_list = sorted(shared_keywords)[:8]

    parts: list[str] = []
    if mood_terms:
        parts.append(f"matched mood terms ({', '.join(mood_terms[:6])})")
    if applied_filters:
        filter_bits = []
        if applied_filters.get("genres"):
            filter_bits.append("genres: " + ", ".join(applied_filters["genres"]))
        if applied_filters.get("exclude_genres"):
            filter_bits.append("excluding " + ", ".join(applied_filters["exclude_genres"]))
        if applied_filters.get("max_runtime") is not None:
            filter_bits.append(f"under {int(applied_filters['max_runtime'])} min")
        if applied_filters.get("min_rating") is not None:
            filter_bits.append(f"rating ≥ {applied_filters['min_rating']}")
        if applied_filters.get("year_min") is not None or applied_filters.get("year_max") is not None:
            ymin = applied_filters.get("year_min", "?")
            ymax = applied_filters.get("year_max", "?")
            filter_bits.append(f"years {ymin}–{ymax}")
        if filter_bits:
            parts.append("filters: " + "; ".join(filter_bits))

    if genre_list:
        if len(genre_list) == 1:
            parts.append(f"shares {genre_list[0]}")
        else:
            parts.append("shares " + " and ".join([", ".join(genre_list[:-1]), genre_list[-1]]))
    if shared_director:
        parts.append(f"same director, {shared_director}")
    if cast_list:
        parts.append("shared cast: " + ", ".join(cast_list[:3]))
    if keyword_list and not mood_terms:
        parts.append("keywords: " + ", ".join(keyword_list[:3]))
    if closest_seed and sources and len(sources) > 1:
        parts.append(f"closest to your pick {closest_seed}")

    if parts:
        summary = "Because it " + ", and ".join(parts) + "."
        if mood_terms or applied_filters:
            summary = "Because it " + ", and ".join(parts) + "."
    else:
        summary = "Because its content tags are similar in the TF-IDF model."

    return {
        "shared_genres": genre_list,
        "shared_director": shared_director,
        "shared_cast": cast_list,
        "shared_keywords": keyword_list,
        "summary": summary,
        "seed_title": closest_seed,
        "matched_terms": list(mood_terms or []),
    }


def parse_mood_query(text: str) -> dict[str, Any]:
    """Parse natural-language mood query into expanded text + structured filters."""
    raw = str(text or "").strip()
    lower = raw.lower()
    filters: dict[str, Any] = {
        "genres": [],
        "exclude_genres": [],
        "min_rating": None,
        "max_runtime": None,
        "year_min": None,
        "year_max": None,
    }
    matched_terms: list[str] = []

    # Runtime: under 2 hours / less than N minutes / under N min
    m = re.search(r"under\s+2\s+hours?", lower)
    if m:
        filters["max_runtime"] = 120
        matched_terms.append("under 2 hours")
        lower = lower.replace(m.group(0), " ")

    m = re.search(r"(?:less than|under|below)\s+(\d+)\s*(?:minutes?|mins?|min)?", lower)
    if m and filters["max_runtime"] is None:
        val = int(m.group(1))
        # If bare number without unit and large, treat as minutes; if 1-3 maybe hours
        if "hour" in m.group(0):
            filters["max_runtime"] = val * 60
        else:
            filters["max_runtime"] = val if val > 5 else val * 60
        matched_terms.append(m.group(0).strip())
        lower = lower.replace(m.group(0), " ")

    m = re.search(r"under\s+(\d+)\s+hours?", lower)
    if m and filters["max_runtime"] is None:
        filters["max_runtime"] = int(m.group(1)) * 60
        matched_terms.append(m.group(0).strip())
        lower = lower.replace(m.group(0), " ")

    # Decade: 90s, 1980s
    m = re.search(r"\b(\d{2})s\b", lower)
    if m:
        two = int(m.group(1))
        # 90s -> 1990s, 00s -> 2000s, 10s -> 2010s
        century = 1900 if two >= 30 else 2000
        start = century + two
        filters["year_min"] = start
        filters["year_max"] = start + 9
        matched_terms.append(m.group(0))
        lower = lower.replace(m.group(0), " ")

    m = re.search(r"\b(19\d0|20\d0)s\b", lower)
    if m and filters["year_min"] is None:
        start = int(m.group(1))
        filters["year_min"] = start
        filters["year_max"] = start + 9
        matched_terms.append(m.group(0))
        lower = lower.replace(m.group(0), " ")

    m = re.search(r"before\s+(\d{4})", lower)
    if m:
        filters["year_max"] = int(m.group(1)) - 1
        matched_terms.append(m.group(0))
        lower = lower.replace(m.group(0), " ")

    m = re.search(r"after\s+(\d{4})", lower)
    if m:
        filters["year_min"] = int(m.group(1)) + 1
        matched_terms.append(m.group(0))
        lower = lower.replace(m.group(0), " ")

    m = re.search(r"from the\s+(\d{2,4})s", lower)
    if m and filters["year_min"] is None:
        token = m.group(1)
        if len(token) == 2:
            two = int(token)
            century = 1900 if two >= 30 else 2000
            start = century + two
        else:
            start = int(token)
            if start % 10 != 0:
                start = start - (start % 10)
        filters["year_min"] = start
        filters["year_max"] = start + 9
        matched_terms.append(m.group(0))
        lower = lower.replace(m.group(0), " ")

    # Rating
    if re.search(r"highly\s+rated|top\s+rated|high\s+rating", lower):
        filters["min_rating"] = 7.0
        matched_terms.append("highly rated")
        lower = re.sub(r"highly\s+rated|top\s+rated|high\s+rating", " ", lower)

    m = re.search(r"(?:above|over|at least|rating\s*[≥>=]+)\s*(\d+(?:\.\d+)?)", lower)
    if m:
        filters["min_rating"] = float(m.group(1))
        matched_terms.append(m.group(0).strip())
        lower = lower.replace(m.group(0), " ")

    # Negated genres: not horror, no romance
    for genre in KNOWN_GENRES:
        g_lower = genre.lower()
        # also match "sci-fi" for Science Fiction
        aliases = [g_lower]
        if genre == "Science Fiction":
            aliases += ["sci-fi", "scifi", "science fiction"]
        for alias in aliases:
            pat = rf"(?:not|no|without)\s+{re.escape(alias)}"
            m = re.search(pat, lower)
            if m:
                if genre not in filters["exclude_genres"]:
                    filters["exclude_genres"].append(genre)
                matched_terms.append(m.group(0).strip())
                lower = re.sub(pat, " ", lower)

    # Positive genres
    for genre in KNOWN_GENRES:
        g_lower = genre.lower()
        aliases = [g_lower]
        if genre == "Science Fiction":
            aliases += ["sci-fi", "scifi", "science fiction"]
        for alias in aliases:
            if re.search(rf"\b{re.escape(alias)}\b", lower):
                if genre not in filters["genres"]:
                    filters["genres"].append(genre)
                matched_terms.append(alias)
                lower = re.sub(rf"\b{re.escape(alias)}\b", " ", lower)
                break

    # Synonym expansion on remaining tokens
    tokens = re.findall(r"[a-z0-9\-]+", lower)
    expanded: list[str] = []
    for tok in tokens:
        if tok in MOOD_SYNONYMS:
            expanded.extend(MOOD_SYNONYMS[tok])
            if tok not in matched_terms:
                matched_terms.append(tok)
        elif len(tok) > 2:
            expanded.append(tok)

    # Also expand original raw for synonyms that were genre-stripped
    for word in re.findall(r"[a-z0-9\-]+", raw.lower()):
        if word in MOOD_SYNONYMS:
            expanded.extend(MOOD_SYNONYMS[word])
            if word not in matched_terms:
                matched_terms.append(word)

    # Include named genres in expanded text for TF-IDF
    for g in filters["genres"]:
        expanded.append(re.sub(r"[^a-z0-9]", "", g.lower()))

    expanded_text = " ".join(dict.fromkeys(expanded))  # preserve order, unique
    if not expanded_text.strip():
        expanded_text = re.sub(r"[^a-z0-9\s]", " ", raw.lower()).strip()

    # Clean empty filter lists for cleaner API responses
    clean_filters = {
        "genres": filters["genres"] or None,
        "exclude_genres": filters["exclude_genres"] or None,
        "min_rating": filters["min_rating"],
        "max_runtime": filters["max_runtime"],
        "year_min": filters["year_min"],
        "year_max": filters["year_max"],
    }

    return {
        "expanded_text": expanded_text,
        "filters": clean_filters,
        "matched_terms": list(dict.fromkeys(matched_terms)),
    }


class MovieRecommender:
    def __init__(self, movies: pd.DataFrame, matrix, vectorizer=None):
        self.movies = movies.reset_index(drop=True)
        self.matrix = matrix
        self.vectorizer = vectorizer
        self._titles_lower = self.movies["title"].str.lower().str.strip().to_numpy()
        self._id_to_idx = {int(i): n for n, i in enumerate(self.movies["id"])}
        self._genre_sets = [set(g) for g in self.movies["genres"]]

    @classmethod
    def from_artifacts(cls, rebuild: bool = False) -> "MovieRecommender":
        """Load the saved model, (re)training if missing or older than the CSVs."""
        stale = True
        if ARTIFACT_PATH.exists() and not rebuild:
            newest_csv = max(p.stat().st_mtime for p in (MOVIES_CSV, CREDITS_CSV) if p.exists()) \
                if MOVIES_CSV.exists() and CREDITS_CSV.exists() else 0
            stale = ARTIFACT_PATH.stat().st_mtime < newest_csv
        art = train(save=True) if stale else load_artifacts()
        return cls(art["movies"], art["matrix"], art.get("vectorizer"))

    # ---------- lookup ----------
    def get_movie(self, movie_id: int) -> pd.Series:
        try:
            return self.movies.iloc[self._id_to_idx[int(movie_id)]]
        except (KeyError, TypeError, ValueError):
            raise MovieNotFoundError(f"No movie with id {movie_id!r}.")

    def get_movies(self, ids: list[int]) -> pd.DataFrame:
        idx = [self._id_to_idx[int(i)] for i in ids if int(i) in self._id_to_idx]
        return self.movies.iloc[idx]

    def _title_of(self, lowered: str) -> str:
        return self.movies.iloc[int(np.flatnonzero(self._titles_lower == lowered)[0])]["title"]

    def get_index(self, title: str) -> int:
        if not isinstance(title, str) or not title.strip():
            raise MovieNotFoundError("Please enter a movie title.")
        t = title.lower().strip()
        hits = np.flatnonzero(self._titles_lower == t)
        if hits.size == 0:
            close = difflib.get_close_matches(t, list(self._titles_lower), n=5, cutoff=0.6)
            raise MovieNotFoundError(f"Movie '{title}' was not found in the dataset.",
                                     [self._title_of(c) for c in close])
        return int(hits[np.argmax(self.movies["popularity"].to_numpy()[hits])])  # most popular if duplicates

    def search(
        self,
        query: str,
        limit: int = 20,
        *,
        genres: list[str] | None = None,
        min_rating: float | None = None,
        max_runtime: float | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        sort_by: str = "relevance",
    ) -> pd.DataFrame:
        """Partial, case-insensitive title search. Empty query -> empty result."""
        if not isinstance(query, str) or not query.strip():
            return self.movies.iloc[0:0]
        q = query.lower().strip()
        mask = pd.Series(self._titles_lower).str.contains(q, regex=False).to_numpy()
        found = self.movies[mask].copy()
        found["_starts"] = [t.startswith(q) for t in self._titles_lower[mask]]
        found = found.sort_values(["_starts", "popularity"], ascending=[False, False])
        found = found.drop(columns="_starts")
        found = apply_filters(
            found,
            genres=genres,
            min_rating=min_rating,
            max_runtime=max_runtime,
            year_min=year_min,
            year_max=year_max,
        )
        # Default relevance = search ranking; other sorts override
        if sort_by and sort_by != "relevance":
            found = apply_sort(found, sort_by)
        return found.head(limit)

    def suggest_titles(self, query: str, n: int = 5) -> list[str]:
        close = difflib.get_close_matches(str(query).lower().strip(), list(self._titles_lower), n=n, cutoff=0.5)
        return [self._title_of(c) for c in close]

    def popular(
        self,
        n: int = 10,
        *,
        genres: list[str] | None = None,
        min_rating: float | None = None,
        max_runtime: float | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        sort_by: str = "relevance",
    ) -> pd.DataFrame:
        df = apply_filters(
            self.movies,
            genres=genres,
            min_rating=min_rating,
            max_runtime=max_runtime,
            year_min=year_min,
            year_max=year_max,
        )
        # relevance for popular == popularity
        effective = "popularity" if sort_by in (None, "", "relevance") else sort_by
        df = apply_sort(df, effective)
        return df.head(n)

    def random_movie(self) -> pd.Series:
        return self.movies.iloc[int(np.random.randint(len(self.movies)))]

    def _centroid(self, ids: list[int]):
        idxs = [self._id_to_idx[int(i)] for i in ids if int(i) in self._id_to_idx]
        if not idxs:
            return None
        vec = self.matrix[idxs].mean(axis=0)
        return normalize(np.asarray(vec))

    def _feedback_adjusted_scores(
        self,
        base_scores: np.ndarray,
        liked_ids: list[int] | None = None,
        disliked_ids: list[int] | None = None,
    ) -> np.ndarray:
        """Reorder helper. Displayed similarity stays as base_scores.

        adjusted = 0.85 * base + 0.15 * sim(liked_centroid) - 0.10 * sim(disliked_centroid)
        """
        adjusted = BASE_SIM_WEIGHT * base_scores.copy()
        liked = self._centroid(liked_ids or [])
        disliked = self._centroid(disliked_ids or [])
        if liked is not None:
            liked_sims = cosine_similarity(liked, self.matrix).ravel()
            adjusted = adjusted + LIKED_BLEND_WEIGHT * liked_sims
        if disliked is not None:
            disliked_sims = cosine_similarity(disliked, self.matrix).ravel()
            adjusted = adjusted - DISLIKED_PENALTY_WEIGHT * disliked_sims
        return np.maximum(adjusted, 0.0)

    def _exclude_mask(self, exclude_ids: list[int] | None) -> np.ndarray:
        mask = np.ones(len(self.movies), dtype=bool)
        for eid in exclude_ids or []:
            idx = self._id_to_idx.get(int(eid))
            if idx is not None:
                mask[idx] = False
        return mask

    def _attach_explanations(
        self,
        result: pd.DataFrame,
        sources: list[pd.Series],
        *,
        source_indices: list[int] | None = None,
        mood_terms: list[str] | None = None,
        applied_filters: dict | None = None,
    ) -> pd.DataFrame:
        explanations = []
        for _, row in result.iterrows():
            seed_title = None
            use_sources = sources
            if source_indices and len(source_indices) > 1:
                # Closest seed by cosine for taste-profile
                cand_idx = self._id_to_idx.get(int(row["id"]))
                if cand_idx is not None:
                    sims = [
                        float(cosine_similarity(self.matrix[si], self.matrix[cand_idx])[0, 0])
                        for si in source_indices
                    ]
                    best = int(np.argmax(sims))
                    seed_title = str(self.movies.iloc[source_indices[best]]["title"])
                    use_sources = [self.movies.iloc[source_indices[best]]]
            elif sources:
                seed_title = str(sources[0].get("title", "")) or None

            explanations.append(
                build_explanation(
                    row,
                    use_sources,
                    seed_title=seed_title,
                    mood_terms=mood_terms,
                    applied_filters=applied_filters,
                )
            )
        out = result.copy()
        out["explanation"] = explanations
        return out

    # ---------- recommendation ----------
    def recommend(
        self,
        title: str | None = None,
        movie_id: int | None = None,
        top_n: int = 10,
        genres: list[str] | None = None,
        *,
        min_rating: float | None = None,
        max_runtime: float | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        sort_by: str = "relevance",
        exclude_ids: list[int] | None = None,
        with_explanations: bool = True,
    ) -> pd.DataFrame:
        """Return the top_n most similar movies (selected movie excluded) with a
        `similarity` column in [0, 1], sorted high -> low. `genres` keeps only
        movies having at least one of the given genres."""
        if movie_id is not None:
            selected = self.get_movie(movie_id)
            idx = self._id_to_idx[int(movie_id)]
        else:
            idx = self.get_index(title)
            selected = self.movies.iloc[idx]

        scores = cosine_similarity(self.matrix[idx], self.matrix).ravel()
        scores[idx] = -1.0  # never recommend the selected movie

        # Exclusion (watched/disliked etc.) before selecting top_n
        if exclude_ids:
            for eid in exclude_ids:
                eidx = self._id_to_idx.get(int(eid))
                if eidx is not None:
                    scores[eidx] = -1.0

        # Genre + metadata filters applied by zeroing scores so limit is post-filter
        allowed = np.ones(len(self.movies), dtype=bool)
        if genres:
            wanted = set(genres)
            allowed &= np.array([bool(g & wanted) for g in self._genre_sets])
        if min_rating is not None:
            allowed &= (self.movies["vote_average"].to_numpy() >= float(min_rating))
        if max_runtime is not None:
            runtimes = self.movies["runtime"].to_numpy()
            allowed &= ~pd.isna(runtimes) & (runtimes <= float(max_runtime))
        if year_min is not None:
            years = self.movies["release_year"].to_numpy(dtype=float)
            allowed &= ~pd.isna(years) & (years >= int(year_min))
        if year_max is not None:
            years = self.movies["release_year"].to_numpy(dtype=float)
            allowed &= ~pd.isna(years) & (years <= int(year_max))

        scores = np.where(allowed, scores, -1.0)

        # Pull a generous candidate pool then sort if needed
        pool = max(int(top_n) * 5, int(top_n), 50)
        order = np.argsort(-scores)[:pool]
        order = [i for i in order if scores[i] > 0]
        result = self.movies.iloc[order].copy()
        result["similarity"] = scores[order]

        if sort_by and sort_by != "relevance":
            result = apply_sort(result, sort_by)

        result = result.head(max(int(top_n), 0)).reset_index(drop=True)

        if with_explanations and len(result):
            result = self._attach_explanations(result, [selected])
        return result

    def taste_profile(
        self,
        movie_ids: list[int],
        top_n: int = 12,
        *,
        exclude_ids: list[int] | None = None,
        liked_ids: list[int] | None = None,
        disliked_ids: list[int] | None = None,
        genres: list[str] | None = None,
        min_rating: float | None = None,
        max_runtime: float | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        sort_by: str = "relevance",
    ) -> pd.DataFrame:
        """Average TF-IDF vectors of seed movies and rank the catalogue by cosine."""
        if not movie_ids:
            raise MovieNotFoundError("Provide at least 1 seed movie id.")
        if len(movie_ids) > 10:
            raise MovieNotFoundError("At most 10 seed movie ids are allowed.")

        unknown = [int(i) for i in movie_ids if int(i) not in self._id_to_idx]
        if unknown:
            raise MovieNotFoundError(f"Unknown movie id(s): {unknown}.")

        seed_idxs = [self._id_to_idx[int(i)] for i in movie_ids]
        profile = self.matrix[seed_idxs].mean(axis=0)
        profile = normalize(np.asarray(profile))
        base_scores = cosine_similarity(profile, self.matrix).ravel()

        # Exclude seeds
        for si in seed_idxs:
            base_scores[si] = -1.0

        all_exclude = list(exclude_ids or [])
        # Also exclude watched/disliked via exclude_ids; liked/disliked used for blend
        for eid in all_exclude:
            eidx = self._id_to_idx.get(int(eid))
            if eidx is not None:
                base_scores[eidx] = -1.0

        allowed = np.ones(len(self.movies), dtype=bool)
        if genres:
            wanted = set(genres)
            allowed &= np.array([bool(g & wanted) for g in self._genre_sets])
        if min_rating is not None:
            allowed &= self.movies["vote_average"].to_numpy() >= float(min_rating)
        if max_runtime is not None:
            runtimes = self.movies["runtime"].to_numpy()
            allowed &= ~pd.isna(runtimes) & (runtimes <= float(max_runtime))
        if year_min is not None:
            years = self.movies["release_year"].to_numpy(dtype=float)
            allowed &= ~pd.isna(years) & (years >= int(year_min))
        if year_max is not None:
            years = self.movies["release_year"].to_numpy(dtype=float)
            allowed &= ~pd.isna(years) & (years <= int(year_max))

        base_scores = np.where(allowed, base_scores, -1.0)
        adjusted = self._feedback_adjusted_scores(base_scores, liked_ids, disliked_ids)
        # Keep excluded / invalid rows out of ranking
        adjusted = np.where(base_scores > 0, adjusted, -1.0)

        pool = max(int(top_n) * 5, int(top_n), 50)
        order = np.argsort(-adjusted)[:pool]
        order = [i for i in order if base_scores[i] > 0]
        result = self.movies.iloc[order].copy()
        result["similarity"] = base_scores[order]  # display base cosine
        if sort_by and sort_by != "relevance":
            result = apply_sort(result, sort_by)
        result = result.head(max(int(top_n), 0)).reset_index(drop=True)

        seeds = [self.movies.iloc[i] for i in seed_idxs]
        return self._attach_explanations(result, seeds, source_indices=seed_idxs)

    def mood_search(
        self,
        query: str,
        top_n: int = 12,
        *,
        exclude_ids: list[int] | None = None,
        liked_ids: list[int] | None = None,
        disliked_ids: list[int] | None = None,
        sort_by: str = "relevance",
    ) -> tuple[pd.DataFrame, dict[str, Any]]:
        """TF-IDF query search with synonym expansion and parsed constraints."""
        if self.vectorizer is None:
            raise RuntimeError("Vectorizer is not loaded; retrain the model artifacts.")

        if not isinstance(query, str) or not query.strip():
            return self.movies.iloc[0:0], {
                "expanded_text": "",
                "filters": {},
                "matched_terms": [],
            }

        parsed = parse_mood_query(query)
        q_vec = self.vectorizer.transform([parsed["expanded_text"]])
        base_scores = cosine_similarity(q_vec, self.matrix).ravel()

        for eid in exclude_ids or []:
            eidx = self._id_to_idx.get(int(eid))
            if eidx is not None:
                base_scores[eidx] = -1.0

        f = parsed["filters"]
        filtered_df = apply_filters(
            self.movies.assign(_score=base_scores),
            genres=f.get("genres"),
            exclude_genres=f.get("exclude_genres"),
            min_rating=f.get("min_rating"),
            max_runtime=f.get("max_runtime"),
            year_min=f.get("year_min"),
            year_max=f.get("year_max"),
        )
        allowed_ids = set(int(i) for i in filtered_df["id"])
        allowed = np.array([int(i) in allowed_ids for i in self.movies["id"]])
        base_scores = np.where(allowed, base_scores, -1.0)

        adjusted = self._feedback_adjusted_scores(base_scores, liked_ids, disliked_ids)
        adjusted = np.where(base_scores > 0, adjusted, -1.0)

        pool = max(int(top_n) * 5, int(top_n), 50)
        order = np.argsort(-adjusted)[:pool]
        order = [i for i in order if base_scores[i] > 0]
        result = self.movies.iloc[order].copy()
        result["similarity"] = base_scores[order]
        if sort_by and sort_by != "relevance":
            result = apply_sort(result, sort_by)
        result = result.head(max(int(top_n), 0)).reset_index(drop=True)

        # Mood explanations: matched terms + applied filters (no fake shared cast)
        applied = {k: v for k, v in f.items() if v is not None}
        explanations = [
            build_explanation(
                row,
                [],
                mood_terms=parsed["matched_terms"],
                applied_filters=applied,
            )
            for _, row in result.iterrows()
        ]
        if len(result):
            result = result.copy()
            result["explanation"] = explanations

        return result.reset_index(drop=True), parsed


if __name__ == "__main__":
    rec = MovieRecommender.from_artifacts()
    titles = sys.argv[1:] or ["Interstellar", "Titanic", "The Dark Knight", "Finding Nemo", "The Conjuring"]
    for t in titles:
        try:
            out = rec.recommend(title=t, top_n=5)
            print(f"\n== {t} ==")
            for _, r in out.iterrows():
                print(f"  {r['similarity']*100:5.1f}%  {r['title']} ({r['release_year']})")
        except MovieNotFoundError as e:
            print(f"\n== {t} ==\n  {e} Suggestions: {e.suggestions}")
