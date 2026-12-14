"""MovieMind AI - Streamlit front-end. All ML logic lives in model/."""
from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from model.preprocess import DatasetNotFoundError
from model.recommender import MovieNotFoundError, MovieRecommender
from utils import api
from utils.movie_details import chips_html, format_year, get_movie_details

LOGO_PATH = Path(__file__).parent / "assets" / "logo.png"
GENRE_OPTIONS = ["Action", "Adventure", "Comedy", "Drama", "Horror",
                 "Romance", "Science Fiction", "Thriller", "Animation"]

CSS = """
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {padding-top: 1.5rem; max-width: 1300px;}
.stApp {background: radial-gradient(1200px 600px at 10% -10%, #1a1245 0%, #05060f 55%);}
h1, h2, h3 {letter-spacing: -0.02em;}
.mm-brand {font-size: 2rem; font-weight: 800; background: linear-gradient(90deg,#fff,#a78bfa);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;}
.mm-hero {padding: 2.2rem 2rem; border-radius: 20px; margin: .5rem 0 1.2rem;
  background: linear-gradient(120deg, rgba(139,92,246,.35), rgba(15,18,38,.9)); border: 1px solid #2a2560;}
.mm-hero h1 {margin: 0; font-size: 2.4rem;} .mm-hero p {margin: .4rem 0 0; color: #b8b9d4;}
.mm-card {position: relative; margin-bottom: .4rem; border-radius: 14px; transition: transform .25s, box-shadow .25s;}
.mm-card:hover {transform: translateY(-6px); box-shadow: 0 12px 30px rgba(139,92,246,.35);}
.mm-poster {position: relative; aspect-ratio: 2/3; overflow: hidden; border-radius: 14px; background: #0f1226;}
.mm-poster img {width: 100%; height: 100%; object-fit: cover; display: block;}
.mm-badge {position: absolute; top: 8px; right: 8px; padding: 3px 9px; border-radius: 999px;
  background: rgba(139,92,246,.95); color: #fff; font-size: .75rem; font-weight: 700;}
.mm-title {margin-top: .5rem; font-weight: 700; font-size: .95rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
.mm-meta {color: #9a9bb8; font-size: .8rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-bottom: .3rem;}
.mm-chip {display: inline-block; margin: 0 6px 6px 0; padding: 4px 12px; border-radius: 999px;
  background: #1a1745; border: 1px solid #3b3590; color: #d9d6ff; font-size: .82rem;}
.mm-chip-soft {display: inline-block; margin: 0 6px 6px 0; padding: 4px 12px; border-radius: 999px;
  background: #0f1226; border: 1px solid #2a2d52; color: #b8b9d4; font-size: .82rem;}
.mm-backdrop {height: 220px; border-radius: 18px; background-size: cover; background-position: center; margin-bottom: 1rem;}
.mm-tagline {color: #a78bfa; font-style: italic; margin-bottom: .6rem;}
.stButton > button {border-radius: 12px; border: 1px solid #3b3590; background: #12142e; color: #e8e9f3; transition: all .2s;}
.stButton > button:hover {border-color: #8b5cf6; background: #1d1a4d; color: #fff;}
.stButton > button[kind="primary"] {background: linear-gradient(90deg,#7c3aed,#8b5cf6); border: none;}
.stTextInput input {border-radius: 14px; background: #0f1226; border: 1px solid #3b3590; padding: .8rem 1rem; font-size: 1.05rem;}
</style>
"""


# ---------------------------------------------------------------- state & callbacks
def init_state() -> None:
    for key, value in {"page": "home", "selected_id": None, "favorites": [], "watchlist": []}.items():
        st.session_state.setdefault(key, value)


def go(page: str) -> None:
    st.session_state.page = page


def open_movie(movie_id) -> None:
    st.session_state.selected_id = int(movie_id)
    st.session_state.page = "details"


def surprise_me(rec: MovieRecommender) -> None:
    open_movie(rec.random_movie()["id"])


def toggle(list_name: str, movie_id) -> None:
    """Add if absent, remove if present -> duplicates are impossible."""
    items = st.session_state[list_name]
    movie_id = int(movie_id)
    if movie_id in items:
        items.remove(movie_id)
    else:
        items.append(movie_id)


# ---------------------------------------------------------------- cached resources
@st.cache_resource(show_spinner="Loading the MovieMind AI engine...")
def get_recommender() -> MovieRecommender:
    return MovieRecommender.from_artifacts()


@st.cache_data(ttl=600, show_spinner=False)
def cached_images(tmdb_ids: tuple) -> dict:
    return api.fetch_many(list(tmdb_ids))


# ---------------------------------------------------------------- UI building blocks
def card_html(row: dict, images: dict, badge: str = "") -> str:
    poster = images.get(int(row["id"]), {}).get("poster") or api.placeholder_poster(row["title"])
    genres = ", ".join(row["genres"][:2]) if row["genres"] else "-"
    meta = f"{format_year(row['release_year'])} · {genres}"
    title = html.escape(row["title"])
    return (
        f'<div class="mm-card"><div class="mm-poster">'
        f'<img src="{html.escape(poster, quote=True)}" alt="{title}" loading="lazy"/>{badge}</div>'
        f'<div class="mm-title" title="{title}">{title}</div>'
        f'<div class="mm-meta">{html.escape(meta)}</div></div>'
    )


def render_grid(df, prefix: str, per_row: int = 5, show_similarity: bool = False,
                button_label: str = "View details", remove_from: str | None = None) -> None:
    if df.empty:
        return
    images = cached_images(tuple(int(i) for i in df["id"]))
    rows = df.to_dict("records")
    for start in range(0, len(rows), per_row):
        cols = st.columns(per_row)
        for col, row in zip(cols, rows[start:start + per_row]):
            with col:
                badge = f'<span class="mm-badge">{row["similarity"] * 100:.0f}% match</span>' if show_similarity else ""
                st.markdown(card_html(row, images, badge), unsafe_allow_html=True)
                st.button(button_label, key=f"{prefix}_open_{row['id']}", on_click=open_movie,
                          args=(row["id"],), use_container_width=True)
                if remove_from:
                    st.button("Remove", key=f"{prefix}_rm_{row['id']}", on_click=toggle,
                              args=(remove_from, row["id"]), use_container_width=True)


def render_header() -> None:
    left, right = st.columns([2, 5])
    with left:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), width=190)
        else:
            st.markdown('<div class="mm-brand">🎬 MovieMind AI</div>', unsafe_allow_html=True)
    with right:
        nav = st.columns(3)
        items = [("home", "🏠 Home"),
                 ("favorites", f"❤️ Favorites ({len(st.session_state.favorites)})"),
                 ("watchlist", f"📌 Watchlist ({len(st.session_state.watchlist)})")]
        for col, (page, label) in zip(nav, items):
            col.button(label, key=f"nav_{page}", on_click=go, args=(page,), use_container_width=True,
                       type="primary" if st.session_state.page == page else "secondary")
    if not api.is_api_configured():
        st.caption("ℹ️ TMDB_API_KEY not set - showing placeholder posters. Recommendations work normally.")


def render_setup_help(error: Exception) -> None:
    st.error("Dataset not found")
    st.markdown(f"{error}\n\n**Steps:** download from Kaggle, unzip, put `tmdb_5000_movies.csv` and "
                "`tmdb_5000_credits.csv` into the `data/` folder, then refresh this page.")


# ---------------------------------------------------------------- pages
def render_home(rec: MovieRecommender) -> None:
    st.markdown('<div class="mm-hero"><h1>Find your next favorite movie</h1>'
                '<p>Content-based recommendations powered by TF-IDF and cosine similarity.</p></div>',
                unsafe_allow_html=True)
    c1, c2 = st.columns([5, 1])
    query = c1.text_input("Search", key="query", label_visibility="collapsed",
                          placeholder="🔍  Search movies by title, e.g. Interstellar")
    c2.button("🎲 Surprise me", on_click=surprise_me, args=(rec,), use_container_width=True)

    if query.strip():
        results = rec.search(query, limit=10)
        if results.empty:
            st.info(f"No movies match '{query}'.")
            hints = rec.suggest_titles(query)
            if hints:
                st.write("Did you mean: " + ", ".join(f"**{h}**" for h in hints) + "?")
        else:
            st.subheader(f"Results for “{query.strip()}”")
            render_grid(results, "search")
    else:
        st.subheader("🔥 Popular right now")
        render_grid(rec.popular(10), "popular")


def render_details(rec: MovieRecommender) -> None:
    try:
        row = rec.get_movie(st.session_state.selected_id)
    except MovieNotFoundError:
        st.warning("That movie could not be found.")
        st.button("← Back to home", on_click=go, args=("home",))
        return

    d = get_movie_details(row)
    images = cached_images((d["id"],)).get(d["id"], {})
    st.button("← Back", on_click=go, args=("home",))
    if images.get("backdrop"):
        st.markdown(
            f'<div class="mm-backdrop" style="background-image:linear-gradient(180deg,rgba(5,6,15,.1),#05060f),'
            f'url(\'{html.escape(images["backdrop"], quote=True)}\')"></div>', unsafe_allow_html=True)

    poster_col, info_col = st.columns([1, 2.4])
    with poster_col:
        poster = images.get("poster") or api.placeholder_poster(d["title"])
        st.markdown(f'<div class="mm-poster"><img src="{html.escape(poster, quote=True)}" '
                    f'alt="{html.escape(d["title"])}"/></div>', unsafe_allow_html=True)
    with info_col:
        st.markdown(f"# {d['title']}")
        if d["tagline"]:
            st.markdown(f'<div class="mm-tagline">{html.escape(d["tagline"])}</div>', unsafe_allow_html=True)
        st.markdown(chips_html([f"📅 {d['year']}", f"⏱ {d['runtime']}", f"⭐ {d['rating']}"], "mm-chip-soft"),
                    unsafe_allow_html=True)
        st.markdown(chips_html(d["genres"]), unsafe_allow_html=True)
        st.write(d["overview"])
        st.markdown(f"**Director:** {d['director']}")
        st.markdown(f"**Main cast:** {', '.join(d['cast']) if d['cast'] else 'Not available'}")
        b1, b2, _ = st.columns([1.3, 1.3, 2])
        in_fav = d["id"] in st.session_state.favorites
        in_watch = d["id"] in st.session_state.watchlist
        b1.button("💔 Remove favorite" if in_fav else "❤️ Add to favorites", key="fav_btn",
                  on_click=toggle, args=("favorites", d["id"]), use_container_width=True)
        b2.button("✖ Remove from watchlist" if in_watch else "📌 Add to watchlist", key="watch_btn",
                  on_click=toggle, args=("watchlist", d["id"]), use_container_width=True)

    st.divider()
    st.subheader("🤖 AI recommendations")
    f1, f2 = st.columns([3, 1])
    genres = f1.multiselect("Filter by genre", GENRE_OPTIONS, placeholder="All genres")
    top_n = f2.select_slider("How many?", options=[5, 6, 7, 8, 9, 10], value=10)
    try:
        recs = rec.recommend(movie_id=d["id"], top_n=top_n, genres=genres)
    except MovieNotFoundError as exc:
        st.warning(str(exc))
        return
    if recs.empty:
        st.info("No similar movies match those genres. Try removing a filter.")
    else:
        render_grid(recs, "rec", show_similarity=True, button_label="Discover similar")


def render_saved(rec: MovieRecommender, list_name: str, title: str, empty_msg: str) -> None:
    st.subheader(title)
    movies = rec.get_movies(st.session_state[list_name])
    if movies.empty:
        st.info(empty_msg)
    else:
        render_grid(movies, list_name, remove_from=list_name)


# ---------------------------------------------------------------- main
def main() -> None:
    st.set_page_config(page_title="MovieMind AI", page_icon="🎬", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    init_state()
    try:
        rec = get_recommender()
    except DatasetNotFoundError as exc:
        render_setup_help(exc)
        st.stop()
    except Exception as exc:  # corrupt files etc. - never show a raw traceback
        st.error(f"Could not start the recommendation engine: {exc}")
        st.stop()

    render_header()
    page = st.session_state.page
    if page == "details":
        render_details(rec)
    elif page == "favorites":
        render_saved(rec, "favorites", "❤️ Your favorites", "No favorites yet - open a movie and tap ❤️.")
    elif page == "watchlist":
        render_saved(rec, "watchlist", "📌 Your watchlist", "Your watchlist is empty.")
    else:
        render_home(rec)


main()
