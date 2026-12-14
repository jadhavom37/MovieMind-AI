
"""MovieMind AI - Streamlit movie recommendation application."""

from __future__ import annotations

import streamlit as st

from model.recommender import MovieRecommender
from model.preprocess import DatasetNotFoundError
from utils.api import (
    fetch_many,
    is_api_configured,
    placeholder_poster,
)
from utils.movie_details import get_movie_details


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="MovieMind AI",
    page_icon="🎬",
    layout="wide",
)

st.markdown("""
<style>
    .stApp {
        background-color: #090914;
        color: white;
    }
    h1, h2, h3 {
        color: #f4edff;
    }
    .movie-title {
        font-size: 17px;
        font-weight: 700;
        margin-top: 8px;
    }
    .subtitle {
        color: #b9a9d9;
    }
    div.stButton > button {
        border-radius: 10px;
        background-color: #21183b;
        color: white;
        border: 1px solid #7051b8;
    }
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# LOAD RECOMMENDATION ENGINE
# --------------------------------------------------

@st.cache_resource(show_spinner="Loading MovieMind AI...")
def load_engine():
    return MovieRecommender.from_artifacts()


@st.cache_data(ttl=3600, show_spinner=False)
def load_posters(movie_ids):
    return fetch_many(list(movie_ids))


def get_poster(movie_id, title, posters):
    image_data = posters.get(int(movie_id), {})
    return image_data.get("poster") or placeholder_poster(title)


def get_backdrop(movie_id):
    images = load_posters((int(movie_id),))
    return images.get(int(movie_id), {}).get("backdrop")


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

def initialize_state():
    defaults = {
        "page": "Home",
        "selected_id": None,
        "favorites": [],
        "watchlist": [],
        "genre": "All",
        "recommendation_count": 10,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def open_movie(movie_id):
    st.session_state.selected_id = int(movie_id)
    st.session_state.page = "Movie Details"


def toggle_saved(list_name, movie_id):
    saved = list(st.session_state[list_name])

    if int(movie_id) in saved:
        saved.remove(int(movie_id))
    else:
        saved.append(int(movie_id))

    st.session_state[list_name] = saved


# --------------------------------------------------
# FILTERING
# --------------------------------------------------

def filter_genre(movies):
    genre = st.session_state.genre

    if genre == "All":
        return movies

    return movies[
        movies["genres"].apply(
            lambda genres: genre in genres
        )
    ]


# --------------------------------------------------
# MOVIE CARDS
# --------------------------------------------------

def render_movies(engine, movies, section):
    movies = list(movies)

    if not movies:
        st.info("No movies found.")
        return

    ids = tuple(int(movie["id"]) for movie in movies)
    posters = load_posters(ids)

    for start in range(0, len(movies), 5):
        columns = st.columns(5)

        for offset, movie in enumerate(movies[start:start + 5]):
            movie_id = int(movie["id"])
            title = movie["title"]

            poster = get_poster(movie_id, title, posters)

            with columns[offset]:
                st.image(poster, use_container_width=True)

                st.markdown(
                    f'<div class="movie-title">{title}</div>',
                    unsafe_allow_html=True,
                )

                year = movie.get("release_year")
                rating = movie.get("vote_average", 0)

                year_text = str(year) if year else "N/A"

                st.caption(
                    f"{year_text} · ⭐ {float(rating):.1f}/10"
                )

                if "similarity" in movie.index:
                    match = float(movie["similarity"]) * 100
                    st.caption(f"{match:.1f}% match")

                if st.button(
                    "View Details",
                    key=f"{section}_details_{movie_id}",
                    use_container_width=True,
                ):
                    open_movie(movie_id)
                    st.rerun()

                favorite_label = (
                    "★ Favorited"
                    if movie_id in st.session_state.favorites
                    else "☆ Favorite"
                )

                if st.button(
                    favorite_label,
                    key=f"{section}_fav_{movie_id}",
                    use_container_width=True,
                ):
                    toggle_saved("favorites", movie_id)
                    st.rerun()

                watch_label = (
                    "✓ In Watchlist"
                    if movie_id in st.session_state.watchlist
                    else "+ Watchlist"
                )

                if st.button(
                    watch_label,
                    key=f"{section}_watch_{movie_id}",
                    use_container_width=True,
                ):
                    toggle_saved("watchlist", movie_id)
                    st.rerun()


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

def render_sidebar(engine):
    with st.sidebar:
        st.title("🎬 MovieMind AI")
        st.caption("Discover your next favorite movie.")

        pages = [
            "Home",
            "Search",
            "Favorites",
            "Watchlist",
        ]

        st.session_state.page = st.radio(
            "Navigation",
            pages,
            index=pages.index(st.session_state.page)
            if st.session_state.page in pages else 0,
        )

        st.divider()

        all_genres = sorted({
            genre
            for genres in engine.movies["genres"]
            for genre in genres
        })

        st.session_state.genre = st.selectbox(
            "Filter by genre",
            ["All"] + all_genres,
        )

        st.session_state.recommendation_count = st.slider(
            "Number of recommendations",
            5,
            10,
            st.session_state.recommendation_count,
        )

        st.divider()

        st.caption(f"Movies available: {len(engine.movies):,}")
        st.caption(f"★ Favorites: {len(st.session_state.favorites)}")
        st.caption(f"▶ Watchlist: {len(st.session_state.watchlist)}")

        if is_api_configured():
            st.success("TMDB posters connected")
        else:
            st.warning("TMDB API key not configured")


# --------------------------------------------------
# HOME PAGE
# --------------------------------------------------

def home_page(engine):
    st.title("🎬 MovieMind AI")
    st.markdown(
        '<p class="subtitle">Discover movies you will love, '
        'powered by artificial intelligence.</p>',
        unsafe_allow_html=True,
    )

    query = st.text_input(
        "Find a movie",
        placeholder="Search Interstellar, Titanic, Finding Nemo...",
    )

    if st.button("Search Movies", use_container_width=False):
        if query.strip():
            st.session_state.search_query = query
            st.session_state.page = "Search"
            st.rerun()

    st.divider()

    st.subheader("🔥 Popular Movies")

    popular = filter_genre(engine.popular(30))
    render_movies(engine, popular.head(15).to_dict("records"), "popular")

    st.divider()

    if st.button("🎲 Surprise Me"):
        movie = engine.random_movie()
        open_movie(int(movie["id"]))
        st.rerun()


# --------------------------------------------------
# SEARCH PAGE
# --------------------------------------------------

def search_page(engine):
    st.title("🔎 Search Movies")

    query = st.text_input(
        "Enter movie title",
        value=st.session_state.get("search_query", ""),
        placeholder="Try Dark Knight or Avatar",
    )

    if not query.strip():
        st.info("Enter a movie title to search the catalog.")
        return

    results = engine.search(query, limit=30)
    results = filter_genre(results)

    st.caption(f"{len(results)} movies found")

    render_movies(
        engine,
        results.to_dict("records"),
        "search",
    )


# --------------------------------------------------
# MOVIE DETAILS PAGE
# --------------------------------------------------

def details_page(engine):
    movie_id = st.session_state.selected_id

    if movie_id is None:
        st.info("Choose a movie from Home or Search first.")
        return

    try:
        movie = engine.get_movie(movie_id)
    except ValueError:
        st.error("Movie not found.")
        return

    details = get_movie_details(movie)

    st.title(details["title"])

    backdrop = get_backdrop(movie_id)

    if backdrop:
        st.image(backdrop, use_container_width=True)

    left, right = st.columns([1, 2])

    with left:
        images = load_posters((movie_id,))
        poster = get_poster(
            movie_id,
            details["title"],
            images,
        )
        st.image(poster, use_container_width=True)

    with right:
        st.subheader(details["title"])

        st.write(
            f"⭐ {details['rating']}  ·  "
            f"{details['year']}  ·  "
            f"{details['runtime']}"
        )

        st.write("Genres: " + ", ".join(details["genres"]))
        st.write("Director: " + details["director"])
        st.write("Cast: " + ", ".join(details["cast"]))

        if details["tagline"]:
            st.markdown(f"*{details['tagline']}*")

        st.write(details["overview"])

        col1, col2 = st.columns(2)

        with col1:
            label = (
                "★ Remove Favorite"
                if movie_id in st.session_state.favorites
                else "☆ Add Favorite"
            )

            if st.button(label, use_container_width=True):
                toggle_saved("favorites", movie_id)
                st.rerun()

        with col2:
            label = (
                "Remove from Watchlist"
                if movie_id in st.session_state.watchlist
                else "+ Add to Watchlist"
            )

            if st.button(label, use_container_width=True):
                toggle_saved("watchlist", movie_id)
                st.rerun()

    st.divider()
    st.subheader("🤖 AI Recommended Movies")

    recommendations = engine.recommend(
        movie_id=movie_id,
        top_n=st.session_state.recommendation_count,
    )

    recommendations = filter_genre(recommendations)

    render_movies(
        engine,
        recommendations.to_dict("records"),
        "recommendations",
    )


# --------------------------------------------------
# FAVORITES AND WATCHLIST
# --------------------------------------------------

def saved_page(engine, list_name, heading):
    st.title(heading)

    ids = st.session_state[list_name]

    if not ids:
        st.info("Your list is empty.")
        return

    movies = engine.get_movies(ids)

    render_movies(
        engine,
        movies.to_dict("records"),
        list_name,
    )


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():
    initialize_state()

    try:
        engine = load_engine()

    except DatasetNotFoundError as error:
        st.error(str(error))
        st.info(
            "Check that both TMDB CSV files are inside your data folder."
        )
        return

    render_sidebar(engine)

    page = st.session_state.page

    if page == "Home":
        home_page(engine)

    elif page == "Search":
        search_page(engine)

    elif page == "Movie Details":
        details_page(engine)

    elif page == "Favorites":
        saved_page(engine, "favorites", "★ My Favorites")

    elif page == "Watchlist":
        saved_page(engine, "watchlist", "▶ My Watchlist")


if __name__ == "__main__":
    main()
