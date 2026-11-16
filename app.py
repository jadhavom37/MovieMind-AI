"""MovieMind AI — Streamlit frontend for content-based movie recommendations."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from model.preprocess import DatasetNotFoundError, GENRE_OPTIONS
from model.recommender import MovieRecommender, Recommendation, load_recommender
from utils.api import api_is_configured
from utils.movie_details import format_runtime, movie_to_dict, similarity_percent

ROOT = Path(__file__).resolve().parent
LOGO_PNG = ROOT / "assets" / "logo.png"
LOGO_JPG = ROOT / "assets" / "logo.jpg"
LOGO_PATH = LOGO_PNG if LOGO_PNG.exists() else LOGO_JPG

PAGES = ["Home", "Search", "Movie Details", "Favorites", "Watchlist"]


def inject_theme() -> None:
    st.markdown(
        """
        <style>
            @import url("https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap");

            html, body, [class*="css"] {
                font-family: "Outfit", "Segoe UI", sans-serif;
            }
            .stApp {
                background:
                    radial-gradient(1200px 500px at 10% -10%, rgba(124, 92, 255, 0.22), transparent 55%),
                    radial-gradient(900px 400px at 100% 0%, rgba(88, 28, 135, 0.18), transparent 50%),
                    #07070d;
                color: #f4f1ff;
            }
            [data-testid="stSidebar"] {
                background: linear-gradient(180deg, #0d0d18 0%, #0a0a12 100%);
                border-right: 1px solid rgba(124, 92, 255, 0.25);
            }
            [data-testid="stHeader"] { background: rgba(7, 7, 13, 0.7); }
            .hero-title {
                font-size: 2.6rem;
                font-weight: 700;
                letter-spacing: 0.02em;
                margin-bottom: 0.2rem;
            }
            .hero-sub {
                color: #c9b6ff;
                font-size: 1.05rem;
                margin-bottom: 1.4rem;
            }
            .movie-card {
                background: #141422;
                border: 1px solid rgba(124, 92, 255, 0.18);
                border-radius: 16px;
                padding: 0.7rem 0.7rem 0.9rem;
                height: 100%;
                transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
            }
            .movie-card:hover {
                transform: translateY(-4px);
                border-color: rgba(201, 182, 255, 0.6);
                box-shadow: 0 12px 28px rgba(124, 92, 255, 0.18);
            }
            .movie-card img, .stImage img {
                border-radius: 12px;
            }
            .pill {
                display: inline-block;
                background: rgba(124, 92, 255, 0.16);
                color: #d7cbff;
                border: 1px solid rgba(124, 92, 255, 0.35);
                border-radius: 999px;
                padding: 0.15rem 0.7rem;
                font-size: 0.8rem;
                margin-right: 0.35rem;
            }
            .metric-strip {
                background: rgba(20, 20, 34, 0.9);
                border: 1px solid rgba(124, 92, 255, 0.2);
                border-radius: 16px;
                padding: 0.9rem 1rem;
            }
            .stButton > button {
                border-radius: 12px;
                border: 1px solid rgba(124, 92, 255, 0.45);
                background: linear-gradient(180deg, #1d1733 0%, #141225 100%);
                color: #f4f1ff;
            }
            .stButton > button:hover {
                border-color: #c9b6ff;
                background: linear-gradient(180deg, #2a2150 0%, #191532 100%);
            }
            .stTextInput input, .stSelectbox div[data-baseweb="select"] {
                border-radius: 12px !important;
            }
            div[data-testid="stCaption"] { color: #b7abc9; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_state() -> None:
    st.session_state.setdefault("favorites", [])
    st.session_state.setdefault("watchlist", [])
    st.session_state.setdefault("selected_id", None)
    st.session_state.setdefault("page", "Home")
    st.session_state.setdefault("genre_filter", "All")
    st.session_state.setdefault("top_n", 10)


@st.cache_resource(show_spinner="Training MovieMind AI recommendation engine...")
def get_engine() -> MovieRecommender:
    return load_recommender()


def go_to_movie(movie_id: int) -> None:
    st.session_state.selected_id = int(movie_id)
    st.session_state.page = "Movie Details"


def toggle_list(list_key: str, movie_id: int) -> None:
    movie_id = int(movie_id)
    current = list(st.session_state[list_key])
    if movie_id in current:
        current.remove(movie_id)
    else:
        current.append(movie_id)
    st.session_state[list_key] = current


def in_list(list_key: str, movie_id: int) -> bool:
    return int(movie_id) in st.session_state[list_key]


def render_logo() -> None:
    cols = st.columns([1, 5])
    with cols[0]:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), use_container_width=True)
        else:
            st.markdown("### 🎬")
    with cols[1]:
        st.markdown('<div class="hero-title">MovieMind AI</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="hero-sub">Content-based movie recommendations powered by TF-IDF and cosine similarity.</div>',
            unsafe_allow_html=True,
        )


def movie_card(engine: MovieRecommender, row, key_prefix: str, similarity: float | None = None) -> None:
    details = movie_to_dict(row, include_images=True)
    movie_id = details["movie_id"]
    with st.container():
        st.markdown('<div class="movie-card">', unsafe_allow_html=True)
        st.image(details["poster"], use_container_width=True)
        st.markdown(f"**{details['title']}**")
        meta = f"{details['year']} · ⭐ {details['rating']:.1f}"
        if similarity is not None:
            meta += f" · {similarity_percent(similarity)} match"
        st.caption(meta)
        st.caption(details["genres"])
        if st.button("View details", key=f"{key_prefix}_view_{movie_id}", use_container_width=True):
            go_to_movie(movie_id)
            st.rerun()
        action_cols = st.columns(2)
        with action_cols[0]:
            fav_label = "★ Saved" if in_list("favorites", movie_id) else "☆ Favorite"
            if st.button(fav_label, key=f"{key_prefix}_fav_{movie_id}", use_container_width=True):
                toggle_list("favorites", movie_id)
                st.rerun()
        with action_cols[1]:
            watch_label = "In list" if in_list("watchlist", movie_id) else "+ Watch"
            if st.button(watch_label, key=f"{key_prefix}_watch_{movie_id}", use_container_width=True):
                toggle_list("watchlist", movie_id)
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)


def render_grid(engine: MovieRecommender, rows, key_prefix: str, similarities: list[float] | None = None) -> None:
    rows = list(rows)
    if not rows:
        st.info("No movies to display.")
        return
    for start in range(0, len(rows), 5):
        chunk = rows[start : start + 5]
        cols = st.columns(5)
        for offset, row in enumerate(chunk):
            similarity = None
            if similarities is not None:
                similarity = similarities[start + offset]
            with cols[offset]:
                movie_card(engine, row, f"{key_prefix}_{start}", similarity)


def sidebar(engine: MovieRecommender) -> None:
    with st.sidebar:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), use_container_width=True)
        st.markdown("## MovieMind AI")
        st.caption("Discover films that feel alike — plot, genre, cast, and director.")
        page = st.radio("Navigate", PAGES, index=PAGES.index(st.session_state.page))
        st.session_state.page = page
        st.divider()
        st.session_state.genre_filter = st.selectbox(
            "Genre filter",
            ["All", *GENRE_OPTIONS],
            index=(["All", *GENRE_OPTIONS].index(st.session_state.genre_filter)
                   if st.session_state.genre_filter in ["All", *GENRE_OPTIONS] else 0),
        )
        st.session_state.top_n = st.slider("Recommendations", min_value=5, max_value=10, value=int(st.session_state.top_n))
        st.divider()
        st.caption(f"Catalog size: {len(engine.movies):,} movies")
        if api_is_configured():
            st.success("TMDB posters enabled")
        else:
            st.warning("No TMDB API key — placeholders will be used. Set TMDB_API_KEY in a .env file.")
        st.caption(f"★ {len(st.session_state.favorites)} favorites")
        st.caption(f"▶ {len(st.session_state.watchlist)} watchlist")


def page_home(engine: MovieRecommender) -> None:
    render_logo()
    with st.form("home_search"):
        search_cols = st.columns([4, 1, 1])
        with search_cols[0]:
            query = st.text_input(
                "Search movies",
                placeholder="Try Interstellar, Titanic, Finding Nemo...",
                label_visibility="collapsed",
            )
        with search_cols[1]:
            search_clicked = st.form_submit_button("Search", use_container_width=True)
        with search_cols[2]:
            surprise = st.form_submit_button("Surprise me", use_container_width=True)

    if surprise:
        pick = engine.random_movie(None if st.session_state.genre_filter == "All" else st.session_state.genre_filter)
        go_to_movie(int(pick["movie_id"]))
        st.rerun()

    if search_clicked and query.strip():
        st.session_state.page = "Search"
        st.session_state["home_query"] = query
        st.rerun()

    st.markdown("### Featured on MovieMind")
    featured = engine.featured_movies(12)
    if st.session_state.genre_filter != "All":
        featured = engine.filter_by_genre(featured, st.session_state.genre_filter)
        if featured.empty:
            featured = engine.filter_by_genre(engine.movies, st.session_state.genre_filter).sort_values(
                by=["popularity"], ascending=False
            ).head(12)
    render_grid(engine, [row for _, row in featured.iterrows()], "home_feat")


def page_search(engine: MovieRecommender, preset_query: str | None = None) -> None:
    st.markdown("## Search the catalog")
    default = preset_query or st.session_state.get("home_query", "")
    query = st.text_input("Movie title", value=default, placeholder="Partial titles work — e.g. Dark Knight")
    if not query.strip():
        st.info("Start typing a movie title to see matches.")
        return
    results = engine.search_titles(query, limit=30)
    if st.session_state.genre_filter != "All":
        results = engine.filter_by_genre(results, st.session_state.genre_filter)
    if results.empty:
        st.warning(f'No movies matched "{query}". Check the spelling or try a shorter phrase.')
        return
    st.caption(f"{len(results)} matching movies")
    render_grid(engine, [row for _, row in results.iterrows()], "search")


def page_details(engine: MovieRecommender) -> None:
    selected_id = st.session_state.selected_id
    if selected_id is None:
        st.info("Select a movie from Home or Search to see details and AI recommendations.")
        titles = engine.movies["title"].sort_values()
        picked = st.selectbox("Or choose a title", ["", *titles.tolist()])
        if picked:
            movie = engine.get_movie_by_title(picked)
            if movie is not None:
                go_to_movie(int(movie["movie_id"]))
                st.rerun()
        return

    movie = engine.get_movie_by_id(int(selected_id))
    if movie is None:
        st.error("That movie is no longer in the catalog.")
        return

    details = movie_to_dict(movie)
    left, right = st.columns([1.1, 2])
    with left:
        st.image(details["poster"], use_container_width=True)
    with right:
        st.markdown(f"# {details['title']}")
        st.markdown(
            f'<span class="pill">{details["year"]}</span>'
            f'<span class="pill">⭐ {details["rating"]:.1f} ({details["vote_count"]:,} votes)</span>'
            f'<span class="pill">{format_runtime(details["runtime"])}</span>',
            unsafe_allow_html=True,
        )
        st.write("")
        st.write(details["genres"])
        if details["tagline"]:
            st.markdown(f"*{details['tagline']}*")
        st.write(details["overview"])
        st.markdown(f"**Director:** {details['director'] or 'Unknown'}")
        st.markdown(f"**Main cast:** {details['cast']}")
        b1, b2, b3 = st.columns(3)
        with b1:
            fav_label = "Remove favorite" if in_list("favorites", details["movie_id"]) else "Add to favorites"
            if st.button(fav_label, use_container_width=True):
                toggle_list("favorites", details["movie_id"])
                st.rerun()
        with b2:
            watch_label = "Remove from watchlist" if in_list("watchlist", details["movie_id"]) else "Add to watchlist"
            if st.button(watch_label, use_container_width=True):
                toggle_list("watchlist", details["movie_id"])
                st.rerun()
        with b3:
            if st.button("Random similar pick", use_container_width=True):
                _, recs, _ = engine.recommend(movie_id=details["movie_id"], top_n=10)
                if recs:
                    go_to_movie(recs[0].movie_id)
                    st.rerun()

    st.markdown("### Because you picked this title")
    genre = None if st.session_state.genre_filter == "All" else st.session_state.genre_filter
    _, recs, error = engine.recommend(
        movie_id=details["movie_id"],
        top_n=int(st.session_state.top_n),
        genre=genre,
    )
    if error and not recs:
        st.warning(error)
        return
    rows = []
    scores = []
    for rec in recs:
        row = engine.get_movie_by_id(rec.movie_id)
        if row is not None:
            rows.append(row)
            scores.append(rec.similarity)
    render_grid(engine, rows, "recs", scores)


def page_saved(engine: MovieRecommender, list_key: str, heading: str, empty_message: str) -> None:
    st.markdown(f"## {heading}")
    ids = list(st.session_state[list_key])
    if not ids:
        st.info(empty_message)
        return
    rows = []
    for movie_id in ids:
        row = engine.get_movie_by_id(int(movie_id))
        if row is not None:
            rows.append(row)
    render_grid(engine, rows, list_key)
    if st.button(f"Clear {heading.lower()}", type="secondary"):
        st.session_state[list_key] = []
        st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="MovieMind AI",
        page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🎬",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_theme()
    init_state()

    try:
        engine = get_engine()
    except DatasetNotFoundError as exc:
        st.error(str(exc))
        st.markdown(
            """
            **How to add the dataset**
            1. Download the TMDB 5000 Movie Dataset from [Kaggle](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata).
            2. Place `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` in the `data/` folder.
            3. Restart the app.
            """
        )
        return

    sidebar(engine)
    page = st.session_state.page
    if page == "Home":
        page_home(engine)
    elif page == "Search":
        page_search(engine)
    elif page == "Movie Details":
        page_details(engine)
    elif page == "Favorites":
        page_saved(engine, "favorites", "Favorites", "You have not favorited any movies yet.")
    else:
        page_saved(engine, "watchlist", "Watchlist", "Your watchlist is empty. Save a title to watch later.")


if __name__ == "__main__":
    main()
