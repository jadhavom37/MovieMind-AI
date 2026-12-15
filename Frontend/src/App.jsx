import { useCallback, useEffect, useRef, useState } from "react";
import {
  Search,
  Sparkles,
  Film,
  Heart,
  Compass,
  TrendingUp,
  Star,
  Clapperboard,
  ChevronRight,
  Menu,
  X,
  ArrowLeft,
  LoaderCircle,
  WandSparkles,
  ThumbsUp,
  ThumbsDown,
  Eye,
  UserRound,
  MessageSquareQuote,
  RotateCcw,
} from "lucide-react";
import { motion } from "framer-motion";
import "./App.css";

const API = "http://127.0.0.1:8000/api";
const WATCHLIST_KEY = "moviemind-watchlist";
const TASTE_KEY = "moviemind-taste-seeds";
const LIKED_KEY = "moviemind-liked";
const DISLIKED_KEY = "moviemind-disliked";
const WATCHED_KEY = "moviemind-watched";

const DEFAULT_FILTERS = {
  genres: [],
  min_rating: "",
  max_runtime: "",
  decade: "",
  sort_by: "relevance",
};

function loadJson(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) || fallback;
  } catch {
    return fallback;
  }
}

function filtersToParams(filters) {
  const params = new URLSearchParams();
  for (const g of filters.genres || []) {
    params.append("genres", g);
  }
  if (filters.min_rating !== "" && filters.min_rating != null) {
    params.set("min_rating", String(filters.min_rating));
  }
  if (filters.max_runtime !== "" && filters.max_runtime != null) {
    params.set("max_runtime", String(filters.max_runtime));
  }
  if (filters.decade) {
    const start = Number(filters.decade);
    params.set("year_min", String(start));
    params.set("year_max", String(start + 9));
  }
  if (filters.sort_by && filters.sort_by !== "relevance") {
    params.set("sort_by", filters.sort_by);
  }
  return params;
}

function hasActiveFilters(filters) {
  return (
    (filters.genres && filters.genres.length > 0) ||
    filters.min_rating !== "" ||
    filters.max_runtime !== "" ||
    Boolean(filters.decade) ||
    (filters.sort_by && filters.sort_by !== "relevance")
  );
}

function App() {
  const [backendStatus, setBackendStatus] = useState("Checking...");
  const [datasetCount, setDatasetCount] = useState(0);
  const [search, setSearch] = useState("");
  const [activePage, setActivePage] = useState("discover");
  const [movies, setMovies] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [selectedMovie, setSelectedMovie] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [allGenres, setAllGenres] = useState([]);
  const [filters, setFilters] = useState(DEFAULT_FILTERS);

  const [detailMovie, setDetailMovie] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [tasteSeeds, setTasteSeeds] = useState(() => loadJson(TASTE_KEY, []));
  const [tasteResults, setTasteResults] = useState([]);
  const [tasteQuery, setTasteQuery] = useState("");

  const [moodQuery, setMoodQuery] = useState("");
  const [moodResults, setMoodResults] = useState([]);
  const [moodFilters, setMoodFilters] = useState({});
  const [moodTerms, setMoodTerms] = useState([]);

  const [watchlist, setWatchlist] = useState(() => loadJson(WATCHLIST_KEY, []));
  const [liked, setLiked] = useState(() => loadJson(LIKED_KEY, []));
  const [disliked, setDisliked] = useState(() => loadJson(DISLIKED_KEY, []));
  const [watched, setWatched] = useState(() => loadJson(WATCHED_KEY, []));

  useEffect(() => {
    fetch(`${API}/health`)
      .then((response) => {
        if (!response.ok) throw new Error("Backend unavailable");
        return response.json();
      })
      .then((data) => {
        setBackendStatus(data.status);
        setDatasetCount(data.dataset_count || 0);
      })
      .catch(() => setBackendStatus("Disconnected"));

    fetch(`${API}/movies/genres`)
      .then((r) => (r.ok ? r.json() : { genres: [] }))
      .then((data) => setAllGenres(data.genres || []))
      .catch(() => setAllGenres([]));
  }, []);

  useEffect(() => {
    localStorage.setItem(WATCHLIST_KEY, JSON.stringify(watchlist));
  }, [watchlist]);

  useEffect(() => {
    localStorage.setItem(TASTE_KEY, JSON.stringify(tasteSeeds));
  }, [tasteSeeds]);

  useEffect(() => {
    localStorage.setItem(LIKED_KEY, JSON.stringify(liked));
  }, [liked]);

  useEffect(() => {
    localStorage.setItem(DISLIKED_KEY, JSON.stringify(disliked));
  }, [disliked]);

  useEffect(() => {
    localStorage.setItem(WATCHED_KEY, JSON.stringify(watched));
  }, [watched]);

  const excludeIds = [
    ...new Set([...watched.map((m) => m.id), ...disliked.map((m) => m.id)]),
  ];
  const likedIds = liked.map((m) => m.id);
  const dislikedIds = disliked.map((m) => m.id);

  const feedbackPayload = () => ({
    exclude_ids: excludeIds,
    liked_ids: likedIds,
    disliked_ids: dislikedIds,
  });

  // Load movies for discover / trending (with filters on trending).
  useEffect(() => {
    if (
      activePage === "watchlist" ||
      activePage === "recommendations" ||
      activePage === "taste" ||
      activePage === "mood"
    ) {
      return;
    }

    let cancelled = false;

    const loadMovies = async () => {
      setLoading(true);
      setError("");

      try {
        let url;
        const params = filtersToParams(
          activePage === "trending" ? filters : DEFAULT_FILTERS
        );

        if (activePage === "trending" && search.trim()) {
          params.set("q", search.trim());
          params.set("limit", "48");
          url = `${API}/movies/search?${params.toString()}`;
        } else {
          const limit = activePage === "discover" ? 12 : 48;
          params.set("limit", String(limit));
          url = `${API}/movies/popular?${params.toString()}`;
        }

        const response = await fetch(url);
        if (!response.ok) throw new Error("Could not load movies.");
        const data = await response.json();
        if (!cancelled) setMovies(data.movies || []);
      } catch (err) {
        if (!cancelled) {
          setMovies([]);
          setError(err.message || "Something went wrong.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    const timer = setTimeout(loadMovies, 300);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [activePage, search, filters]);

  // Reload recommendations when filters change on recommendations page.
  useEffect(() => {
    if (activePage !== "recommendations" || !selectedMovie) return;

    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError("");
      try {
        const params = filtersToParams(filters);
        params.set("limit", "12");
        for (const id of excludeIds) {
          params.append("exclude_ids", String(id));
        }
        const response = await fetch(
          `${API}/movies/${selectedMovie.id}/recommendations?${params.toString()}`
        );
        const data = await response.json();
        if (!response.ok) {
          throw new Error(
            data.detail?.message || "Could not generate recommendations."
          );
        }
        if (!cancelled) setRecommendations(data.recommendations || []);
      } catch (err) {
        if (!cancelled) {
          setRecommendations([]);
          setError(err.message || "Recommendation request failed.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
    // excludeIds intentionally as joined string to avoid identity churn
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activePage, selectedMovie?.id, filters, excludeIds.join(",")]);

  const toggleWatchlist = (movie) => {
    setWatchlist((current) =>
      current.some((item) => item.id === movie.id)
        ? current.filter((item) => item.id !== movie.id)
        : [...current, movie]
    );
  };

  const isSaved = (movie) => watchlist.some((item) => item.id === movie.id);

  const toggleIdList = (setter, movie) => {
    setter((current) =>
      current.some((item) => item.id === movie.id)
        ? current.filter((item) => item.id !== movie.id)
        : [...current, { id: movie.id, title: movie.title, poster_url: movie.poster_url }]
    );
  };

  const toggleLike = (movie) => {
    setDisliked((current) => current.filter((item) => item.id !== movie.id));
    toggleIdList(setLiked, movie);
  };

  const toggleDislike = (movie) => {
    setLiked((current) => current.filter((item) => item.id !== movie.id));
    toggleIdList(setDisliked, movie);
  };

  const toggleWatched = (movie) => toggleIdList(setWatched, movie);

  const clearFeedback = (movie) => {
    setLiked((c) => c.filter((i) => i.id !== movie.id));
    setDisliked((c) => c.filter((i) => i.id !== movie.id));
    setWatched((c) => c.filter((i) => i.id !== movie.id));
  };

  const feedbackState = (movie) => ({
    liked: liked.some((i) => i.id === movie.id),
    disliked: disliked.some((i) => i.id === movie.id),
    watched: watched.some((i) => i.id === movie.id),
  });

  const navigate = (page) => {
    setActivePage(page);
    setSearch("");
    setMenuOpen(false);
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const surpriseMe = async () => {
    setMenuOpen(false);
    setLoading(true);
    setError("");
    setRecommendations([]);
    try {
      const response = await fetch(`${API}/movies/random`);
      const movie = await response.json();
      if (!response.ok) throw new Error("Could not select a random movie.");
      await findRecommendations(movie);
    } catch (err) {
      setError(err.message || "Could not select a random movie.");
      setLoading(false);
    }
  };

  const findRecommendations = async (movie) => {
    setSelectedMovie(movie);
    setActivePage("recommendations");
    setMenuOpen(false);
    setLoading(true);
    setError("");
    setRecommendations([]);
    setDetailMovie(null);
    window.scrollTo({ top: 0, behavior: "smooth" });

    try {
      const params = filtersToParams(filters);
      params.set("limit", "12");
      for (const id of excludeIds) {
        params.append("exclude_ids", String(id));
      }
      const response = await fetch(
        `${API}/movies/${movie.id}/recommendations?${params.toString()}`
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(
          data.detail?.message || "Could not generate recommendations."
        );
      }
      setRecommendations(data.recommendations || []);
    } catch (err) {
      setError(err.message || "Recommendation request failed.");
    } finally {
      setLoading(false);
    }
  };

  const openDetail = async (movie) => {
    setDetailMovie(movie);
    setDetailLoading(true);
    try {
      const response = await fetch(`${API}/movies/${movie.id}`);
      if (response.ok) {
        const data = await response.json();
        setDetailMovie(data);
      }
    } catch {
      // keep interim movie data
    } finally {
      setDetailLoading(false);
    }
  };

  const closeDetail = useCallback(() => setDetailMovie(null), []);

  useEffect(() => {
    if (!detailMovie) return;
    const onKey = (e) => {
      if (e.key === "Escape") closeDetail();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [detailMovie, closeDetail]);

  const runSearch = (title) => {
    setSearch(title);
    setActivePage("trending");
    setMenuOpen(false);
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const submitSearch = (event) => {
    event.preventDefault();
    if (!search.trim()) return;
    runSearch(search.trim());
  };

  const resetFilters = () => setFilters(DEFAULT_FILTERS);

  const toggleGenreFilter = (genre) => {
    setFilters((f) => ({
      ...f,
      genres: f.genres.includes(genre)
        ? f.genres.filter((g) => g !== genre)
        : [...f.genres, genre],
    }));
  };

  const addTasteSeed = (movie) => {
    setTasteSeeds((current) => {
      if (current.some((m) => m.id === movie.id)) return current;
      if (current.length >= 5) return current;
      return [...current, movie];
    });
  };

  const removeTasteSeed = (id) => {
    setTasteSeeds((current) => current.filter((m) => m.id !== id));
  };

  const generateTaste = async () => {
    if (tasteSeeds.length < 1) {
      setError("Pick at least one favourite movie.");
      return;
    }
    setLoading(true);
    setError("");
    setTasteResults([]);
    try {
      const response = await fetch(`${API}/recommendations/taste-profile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          movie_ids: tasteSeeds.map((m) => m.id),
          limit: 12,
          ...feedbackPayload(),
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(
          data.detail?.message || data.detail || "Taste profile failed."
        );
      }
      setTasteResults(data.recommendations || []);
    } catch (err) {
      setError(err.message || "Taste profile failed.");
    } finally {
      setLoading(false);
    }
  };

  const runMoodSearch = async (queryText) => {
    const q = (queryText ?? moodQuery).trim();
    if (!q) return;
    setMoodQuery(q);
    setLoading(true);
    setError("");
    setMoodResults([]);
    try {
      const response = await fetch(`${API}/movies/mood-search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: q,
          limit: 12,
          ...feedbackPayload(),
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail?.message || "Mood search failed.");
      }
      setMoodResults(data.movies || []);
      setMoodFilters(data.applied_filters || {});
      setMoodTerms(data.matched_terms || []);
      if (!(data.movies || []).length) {
        setError("");
      }
    } catch (err) {
      setError(err.message || "Mood search failed.");
    } finally {
      setLoading(false);
    }
  };

  const displayedMovies =
    activePage === "watchlist" ? watchlist : movies;

  const showFilterBar =
    activePage === "trending" || activePage === "recommendations";

  const gridProps = {
    watchlist,
    onToggle: toggleWatchlist,
    onRecommend: findRecommendations,
    onOpen: openDetail,
    feedbackState,
    onLike: toggleLike,
    onDislike: toggleDislike,
    onWatched: toggleWatched,
    onClearFeedback: clearFeedback,
    showExplanations:
      activePage === "recommendations" ||
      activePage === "taste" ||
      activePage === "mood",
  };

  return (
    <div className="app">
      <nav className="navbar">
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            navigate("discover");
          }}
        >
          <span className="brand-icon">
            <Film size={23} />
          </span>
          <span>
            MovieMind<span className="brand-ai"> AI</span>
          </span>
        </a>

        <div className={`nav-links ${menuOpen ? "show-menu" : ""}`}>
          <button
            className={activePage === "discover" ? "active" : ""}
            onClick={surpriseMe}
          >
            <Compass size={17} /> Discover
          </button>
          <button
            className={activePage === "taste" ? "active" : ""}
            onClick={() => navigate("taste")}
          >
            <UserRound size={17} /> Taste
          </button>
          <button
            className={activePage === "mood" ? "active" : ""}
            onClick={() => navigate("mood")}
          >
            <MessageSquareQuote size={17} /> Mood
          </button>
          <button
            className={activePage === "watchlist" ? "active" : ""}
            onClick={() => navigate("watchlist")}
          >
            <Heart size={17} /> Watchlist ({watchlist.length})
          </button>
        </div>

        <div className="nav-right">
          <span className="api-status">
            <span
              className={`status-dot ${
                backendStatus === "healthy" ? "online" : ""
              }`}
            />
            {backendStatus === "healthy" ? "AI Connected" : backendStatus}
          </span>
          <button
            className="menu-button"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? <X /> : <Menu />}
          </button>
        </div>
      </nav>

      {activePage === "discover" && (
        <>
          <section className="hero">
            <div className="hero-overlay" />
            <div className="hero-content">
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.7 }}
              >
                <span className="eyebrow">
                  <Sparkles size={15} /> YOUR PERSONAL MOVIE UNIVERSE
                </span>
                <h1>
                  Find your next
                  <br />
                  <span>favorite story.</span>
                </h1>
                <p>
                  Discover movies you'll love. Powered by AI, inspired by
                  your taste.
                </p>

                <SearchBox
                  value={search}
                  onChange={setSearch}
                  onSubmit={submitSearch}
                  onSelectSuggestion={runSearch}
                  placeholder={`Search across ${
                    datasetCount || 4803
                  } movies...`}
                  showButton
                />

                <div className="hero-tags">
                  <span>Try searching:</span>
                  {["Batman", "Avatar", "Interstellar"].map((tag) => (
                    <button key={tag} onClick={() => runSearch(tag)}>
                      {tag}
                    </button>
                  ))}
                </div>
              </motion.div>
            </div>
            <div className="hero-bottom">
              <span>
                <span className="status-dot online" /> DISCOVER SOMETHING
                AMAZING
              </span>
              <span>AI POWERED</span>
            </div>
          </section>

          <section className="content-section">
            <div className="section-heading">
              <div>
                <span className="section-kicker">
                  WHAT EVERYONE IS WATCHING
                </span>
                <h2>
                  <TrendingUp size={23} /> Trending Now
                </h2>
                <p>
                  Popular picks from our collection of{" "}
                  {datasetCount.toLocaleString()} movies.
                </p>
              </div>
              <button
                className="view-all"
                onClick={() => navigate("trending")}
              >
                View all <ChevronRight size={17} />
              </button>
            </div>
            <MovieGrid
              movies={movies}
              loading={loading}
              error={error}
              {...gridProps}
              showExplanations={false}
            />
          </section>

          <section className="recommendation-banner">
            <div className="banner-icon">
              <Sparkles size={28} />
            </div>
            <div>
              <span className="section-kicker">MADE FOR YOUR TASTE</span>
              <h2>Your next obsession is one search away.</h2>
              <p>
                Choose a movie and let our AI find similar movies based on
                genres, cast, keywords and more.
              </p>
            </div>
            <button onClick={() => navigate("trending")}>
              Explore movies <ChevronRight size={17} />
            </button>
          </section>
        </>
      )}

      {activePage !== "discover" && (
        <section className="content-section page-section">
          <button
            className="view-all"
            onClick={() => navigate("discover")}
          >
            <ArrowLeft size={17} /> Back to Discover
          </button>

          <div className="section-heading">
            <div>
              <span className="section-kicker">
                {activePage === "watchlist"
                  ? "YOUR SAVED COLLECTION"
                  : activePage === "trending"
                  ? "EXPLORE THE MOVIE DATABASE"
                  : activePage === "taste"
                  ? "BUILD YOUR TASTE PROFILE"
                  : activePage === "mood"
                  ? "DESCRIBE THE VIBE"
                  : "PERSONALIZED AI DISCOVERY"}
              </span>
              <h2>
                {activePage === "watchlist" ? (
                  <>
                    <Heart size={23} /> My Watchlist
                  </>
                ) : activePage === "trending" ? (
                  <>
                    <TrendingUp size={23} />{" "}
                    {search ? "Search Results" : "Trending Movies"}
                  </>
                ) : activePage === "taste" ? (
                  <>
                    <UserRound size={23} /> Your Taste Profile
                  </>
                ) : activePage === "mood" ? (
                  <>
                    <MessageSquareQuote size={23} /> Mood Search
                  </>
                ) : (
                  <>
                    <Sparkles size={23} /> For You
                  </>
                )}
              </h2>
              <p>
                {activePage === "watchlist"
                  ? `${watchlist.length} movie${
                      watchlist.length === 1 ? "" : "s"
                    } saved`
                  : activePage === "trending"
                  ? search
                    ? `Searching the full movie dataset for "${search}"`
                    : "Explore the most popular movies."
                  : activePage === "taste"
                  ? "Pick 3–5 favourites. We average their TF-IDF vectors for personalised picks."
                  : activePage === "mood"
                  ? 'Try "dark sci-fi under 2 hours" or "funny family movie from the 90s".'
                  : selectedMovie
                  ? `Movies similar to ${selectedMovie.title}`
                  : "Choose a movie to discover recommendations powered by AI."}
              </p>
            </div>
          </div>

          {activePage === "trending" && (
            <SearchBox
              value={search}
              onChange={setSearch}
              onSubmit={(e) => e.preventDefault()}
              onSelectSuggestion={runSearch}
              placeholder="Search movie titles..."
              className="page-search"
              showClear
            />
          )}

          {showFilterBar && (
            <FilterBar
              genres={allGenres}
              filters={filters}
              onToggleGenre={toggleGenreFilter}
              onChange={(patch) => setFilters((f) => ({ ...f, ...patch }))}
              onReset={resetFilters}
            />
          )}

          {activePage === "watchlist" && (
            <MovieGrid movies={displayedMovies} {...gridProps} />
          )}

          {activePage === "trending" && (
            <MovieGrid
              movies={displayedMovies}
              loading={loading}
              error={error}
              emptyHint={
                hasActiveFilters(filters)
                  ? "No movies match these filters. Try Reset filters."
                  : undefined
              }
              {...gridProps}
              showExplanations={false}
            />
          )}

          {activePage === "recommendations" && (
            <>
              {selectedMovie && (
                <div className="recommendation-banner">
                  <div className="banner-icon">
                    <WandSparkles size={28} />
                  </div>
                  <div>
                    <span className="section-kicker">
                      YOUR SELECTED MOVIE
                    </span>
                    <h2>{selectedMovie.title}</h2>
                    <p>
                      {selectedMovie.genres?.join?.(" · ") ||
                        (Array.isArray(selectedMovie.genres)
                          ? selectedMovie.genres.join(" · ")
                          : selectedMovie.genres) ||
                        "Discover similar movies"}
                    </p>
                  </div>
                </div>
              )}

              {!selectedMovie && (
                <div className="empty-state">
                  <Sparkles size={42} />
                  <h3>Let's find your next favorite movie</h3>
                  <p>
                    Browse movies and click Find Similar to get AI-powered
                    recommendations.
                  </p>
                  <button onClick={() => navigate("trending")}>
                    Explore movies <ChevronRight size={17} />
                  </button>
                </div>
              )}

              {selectedMovie && (
                <MovieGrid
                  movies={recommendations}
                  loading={loading}
                  error={error}
                  emptyHint={
                    hasActiveFilters(filters)
                      ? "No similar movies match these filters. Try Reset filters."
                      : undefined
                  }
                  {...gridProps}
                />
              )}
            </>
          )}

          {activePage === "taste" && (
            <TastePanel
              seeds={tasteSeeds}
              query={tasteQuery}
              onQueryChange={setTasteQuery}
              onAdd={addTasteSeed}
              onRemove={removeTasteSeed}
              onGenerate={generateTaste}
              results={tasteResults}
              loading={loading}
              error={error}
              gridProps={gridProps}
            />
          )}

          {activePage === "mood" && (
            <MoodPanel
              query={moodQuery}
              onQueryChange={setMoodQuery}
              onSearch={runMoodSearch}
              results={moodResults}
              appliedFilters={moodFilters}
              matchedTerms={moodTerms}
              loading={loading}
              error={error}
              gridProps={gridProps}
            />
          )}
        </section>
      )}

      <section className="bottom-note">
        <Clapperboard size={19} />
        <span>Your movie journey starts here.</span>
      </section>

      <footer>
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            navigate("discover");
          }}
        >
          <Film size={20} /> MovieMind
          <span className="brand-ai"> AI</span>
        </a>
        <p>Discover. Explore. Experience cinema.</p>
        <span>© 2026 MovieMind AI · Aniruddha Rath & Om Jadhav</span>
      </footer>

      {detailMovie && (
        <DetailModal
          movie={detailMovie}
          loading={detailLoading}
          saved={isSaved(detailMovie)}
          feedback={feedbackState(detailMovie)}
          onClose={closeDetail}
          onToggleWatchlist={() => toggleWatchlist(detailMovie)}
          onRecommend={() => {
            closeDetail();
            findRecommendations(detailMovie);
          }}
          onLike={() => toggleLike(detailMovie)}
          onDislike={() => toggleDislike(detailMovie)}
          onWatched={() => toggleWatched(detailMovie)}
          onClearFeedback={() => clearFeedback(detailMovie)}
        />
      )}
    </div>
  );
}

function SearchBox({
  value,
  onChange,
  onSubmit,
  onSelectSuggestion,
  placeholder,
  className = "",
  showButton = false,
  showClear = false,
}) {
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);
  const [highlight, setHighlight] = useState(-1);
  const seqRef = useRef(0);
  const wrapRef = useRef(null);

  useEffect(() => {
    const q = value.trim();
    if (!q) {
      // Empty query: hide via derived `visibleSuggestions` below (no sync setState).
      return;
    }

    const seq = ++seqRef.current;
    const timer = setTimeout(async () => {
      try {
        const response = await fetch(
          `${API}/suggestions?q=${encodeURIComponent(q)}`
        );
        if (!response.ok) return;
        const data = await response.json();
        if (seq !== seqRef.current) return;
        setSuggestions(data.suggestions || []);
        setOpen((data.suggestions || []).length > 0);
        setHighlight(-1);
      } catch {
        if (seq === seqRef.current) {
          setSuggestions([]);
          setOpen(false);
        }
      }
    }, 250);

    return () => clearTimeout(timer);
  }, [value]);

  const visibleSuggestions = value.trim() ? suggestions : [];
  const dropdownOpen = open && visibleSuggestions.length > 0;

  useEffect(() => {
    const onDoc = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  const select = (title) => {
    onChange(title);
    setOpen(false);
    setSuggestions([]);
    setHighlight(-1);
    onSelectSuggestion(title);
  };

  const onKeyDown = (e) => {
    if (e.key === "Escape") {
      setOpen(false);
      setHighlight(-1);
      return;
    }
    if (!dropdownOpen || !visibleSuggestions.length) return;

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlight((h) => (h + 1) % visibleSuggestions.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlight((h) =>
        h <= 0 ? visibleSuggestions.length - 1 : h - 1
      );
    } else if (e.key === "Enter" && highlight >= 0) {
      e.preventDefault();
      select(visibleSuggestions[highlight]);
    }
  };

  return (
    <form
      className={`hero-search search-wrap ${className}`}
      onSubmit={onSubmit}
      ref={wrapRef}
    >
      <Search size={21} />
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onFocus={() => visibleSuggestions.length && setOpen(true)}
        onKeyDown={onKeyDown}
        placeholder={placeholder}
        autoComplete="off"
        aria-autocomplete="list"
        aria-expanded={dropdownOpen}
      />
      {showClear && value && (
        <button type="button" onClick={() => onChange("")}>
          <X size={17} />
        </button>
      )}
      {showButton && (
        <button type="submit">
          Search <ChevronRight size={17} />
        </button>
      )}
      {dropdownOpen && (
        <ul className="suggestions-dropdown" role="listbox">
          {visibleSuggestions.map((title, i) => (
            <li key={title}>
              <button
                type="button"
                className={`suggestion-item ${
                  i === highlight ? "active" : ""
                }`}
                onMouseDown={(e) => {
                  e.preventDefault();
                  select(title);
                }}
                onMouseEnter={() => setHighlight(i)}
              >
                {title}
              </button>
            </li>
          ))}
        </ul>
      )}
    </form>
  );
}

function FilterBar({ genres, filters, onToggleGenre, onChange, onReset }) {
  return (
    <div className="filter-bar">
      <div className="filter-chips">
        {genres.slice(0, 16).map((g) => (
          <button
            key={g}
            type="button"
            className={`chip ${filters.genres.includes(g) ? "active" : ""}`}
            onClick={() => onToggleGenre(g)}
          >
            {g}
          </button>
        ))}
      </div>
      <div className="filter-controls">
        <label>
          Min rating
          <select
            value={filters.min_rating}
            onChange={(e) => onChange({ min_rating: e.target.value })}
          >
            <option value="">Any</option>
            <option value="6">6+</option>
            <option value="7">7+</option>
            <option value="8">8+</option>
          </select>
        </label>
        <label>
          Runtime
          <select
            value={filters.max_runtime}
            onChange={(e) => onChange({ max_runtime: e.target.value })}
          >
            <option value="">Any</option>
            <option value="90">Under 90 min</option>
            <option value="120">Under 2 hours</option>
            <option value="150">Under 2.5 hours</option>
          </select>
        </label>
        <label>
          Decade
          <select
            value={filters.decade}
            onChange={(e) => onChange({ decade: e.target.value })}
          >
            <option value="">Any</option>
            <option value="1970">1970s</option>
            <option value="1980">1980s</option>
            <option value="1990">1990s</option>
            <option value="2000">2000s</option>
            <option value="2010">2010s</option>
          </select>
        </label>
        <label>
          Sort
          <select
            value={filters.sort_by}
            onChange={(e) => onChange({ sort_by: e.target.value })}
          >
            <option value="relevance">Relevance / Popularity</option>
            <option value="rating">Highest rated</option>
            <option value="newest">Newest</option>
            <option value="oldest">Oldest</option>
            <option value="shortest">Shortest runtime</option>
          </select>
        </label>
        <button type="button" className="reset-filters" onClick={onReset}>
          <RotateCcw size={14} /> Reset filters
        </button>
      </div>
    </div>
  );
}

function TastePanel({
  seeds,
  query,
  onQueryChange,
  onAdd,
  onRemove,
  onGenerate,
  results,
  loading,
  error,
  gridProps,
}) {
  const [hits, setHits] = useState([]);
  const visibleHits = query.trim() ? hits : [];

  useEffect(() => {
    const q = query.trim();
    if (!q) return;
    let cancelled = false;
    const t = setTimeout(async () => {
      try {
        const response = await fetch(
          `${API}/movies/search?q=${encodeURIComponent(q)}&limit=8`
        );
        const data = await response.json();
        if (!cancelled) setHits(data.movies || []);
      } catch {
        if (!cancelled) setHits([]);
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [query]);

  return (
    <div className="taste-panel">
      <div className="taste-picker">
        <SearchBox
          value={query}
          onChange={onQueryChange}
          onSubmit={(e) => e.preventDefault()}
          onSelectSuggestion={(title) => onQueryChange(title)}
          placeholder="Search to add a favourite..."
          className="page-search"
        />
        {visibleHits.length > 0 && (
          <div className="taste-hits">
            {visibleHits.map((m) => (
              <button
                key={m.id}
                type="button"
                className="chip"
                disabled={seeds.length >= 5 || seeds.some((s) => s.id === m.id)}
                onClick={() => onAdd(m)}
              >
                + {m.title}
              </button>
            ))}
          </div>
        )}
        <div className="seed-list">
          {seeds.map((m) => (
            <span key={m.id} className="seed-chip">
              {m.title}
              <button type="button" onClick={() => onRemove(m.id)}>
                <X size={14} />
              </button>
            </span>
          ))}
          {!seeds.length && (
            <p className="hint">Add 3–5 favourites (max 5 in the UI).</p>
          )}
        </div>
        <button
          type="button"
          className="primary-action"
          onClick={onGenerate}
          disabled={seeds.length < 1 || loading}
        >
          <Sparkles size={16} /> Generate recommendations
        </button>
      </div>
      <MovieGrid
        movies={results}
        loading={loading}
        error={error}
        emptyHint="Generate a profile to see personalised picks."
        {...gridProps}
      />
    </div>
  );
}

function MoodPanel({
  query,
  onQueryChange,
  onSearch,
  results,
  appliedFilters,
  matchedTerms,
  loading,
  error,
  gridProps,
}) {
  const examples = [
    "dark sci-fi under 2 hours",
    "funny family movie from the 90s",
    "romantic drama, highly rated, not horror",
  ];

  const filterChips = [];
  if (appliedFilters.genres) {
    filterChips.push(...appliedFilters.genres.map((g) => `Genre: ${g}`));
  }
  if (appliedFilters.exclude_genres) {
    filterChips.push(
      ...appliedFilters.exclude_genres.map((g) => `Not ${g}`)
    );
  }
  if (appliedFilters.max_runtime != null) {
    filterChips.push(`Under ${appliedFilters.max_runtime} min`);
  }
  if (appliedFilters.min_rating != null) {
    filterChips.push(`Rating ≥ ${appliedFilters.min_rating}`);
  }
  if (appliedFilters.year_min != null || appliedFilters.year_max != null) {
    filterChips.push(
      `${appliedFilters.year_min ?? "…"}–${appliedFilters.year_max ?? "…"}`
    );
  }

  return (
    <div className="mood-panel">
      <form
        className="hero-search page-search"
        onSubmit={(e) => {
          e.preventDefault();
          onSearch();
        }}
      >
        <Search size={21} />
        <input
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          placeholder='e.g. "dark sci-fi under 2 hours"'
        />
        <button type="submit">Search</button>
      </form>
      <div className="hero-tags mood-examples">
        <span>Try:</span>
        {examples.map((ex) => (
          <button key={ex} type="button" onClick={() => onSearch(ex)}>
            {ex}
          </button>
        ))}
      </div>
      {(filterChips.length > 0 || matchedTerms.length > 0) && (
        <div className="mood-understood">
          {matchedTerms.length > 0 && (
            <p>
              Understood: {matchedTerms.join(", ")}
            </p>
          )}
          <div className="filter-chips">
            {filterChips.map((c) => (
              <span key={c} className="chip active">
                {c}
              </span>
            ))}
          </div>
        </div>
      )}
      <MovieGrid
        movies={results}
        loading={loading}
        error={error}
        emptyHint="No matches — try loosening a constraint (runtime, decade, or negated genre)."
        {...gridProps}
      />
    </div>
  );
}

function DetailModal({
  movie,
  loading,
  saved,
  feedback,
  onClose,
  onToggleWatchlist,
  onRecommend,
  onLike,
  onDislike,
  onWatched,
  onClearFeedback,
}) {
  const genres = Array.isArray(movie.genres) ? movie.genres : [];
  const keywords = Array.isArray(movie.keywords) ? movie.keywords : [];
  const cast = Array.isArray(movie.cast) ? movie.cast : [];
  const explanation = movie.explanation;

  return (
    <div className="modal-backdrop" onClick={onClose} role="presentation">
      <div
        className="modal-panel"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label={movie.title}
      >
        <button type="button" className="modal-close" onClick={onClose}>
          <X size={20} />
        </button>
        <div
          className="modal-hero"
          style={{
            backgroundImage: movie.backdrop_url
              ? `linear-gradient(90deg,#09080e 0%,rgba(9,8,14,.85) 45%,rgba(9,8,14,.4)), url(${movie.backdrop_url})`
              : undefined,
          }}
        >
          <img
            className="modal-poster"
            src={movie.poster_url || movie.backdrop_url}
            alt=""
            onError={(e) => {
              e.currentTarget.style.visibility = "hidden";
            }}
          />
          <div className="modal-hero-text">
            <h2>{movie.title}</h2>
            {movie.tagline ? <p className="tagline">{movie.tagline}</p> : null}
            <p className="modal-meta">
              {[
                movie.release_year || null,
                movie.runtime ? `${movie.runtime} min` : null,
                movie.vote_average != null
                  ? `★ ${Number(movie.vote_average).toFixed(1)}`
                  : null,
                movie.vote_count != null
                  ? `${movie.vote_count} votes`
                  : null,
              ]
                .filter(Boolean)
                .join(" · ")}
            </p>
            {loading && <p className="hint">Loading details…</p>}
          </div>
        </div>

        <div className="modal-body">
          {movie.overview && <p className="overview">{movie.overview}</p>}

          {genres.length > 0 && (
            <div className="meta-block">
              <h4>Genres</h4>
              <div className="filter-chips">
                {genres.map((g) => (
                  <span key={g} className="chip">
                    {g}
                  </span>
                ))}
              </div>
            </div>
          )}

          {movie.director && (
            <div className="meta-block">
              <h4>Director</h4>
              <p>{movie.director}</p>
            </div>
          )}

          {cast.length > 0 && (
            <div className="meta-block">
              <h4>Cast</h4>
              <p>{cast.join(", ")}</p>
            </div>
          )}

          {keywords.length > 0 && (
            <div className="meta-block">
              <h4>Keywords</h4>
              <div className="filter-chips">
                {keywords.slice(0, 12).map((k) => (
                  <span key={k} className="chip">
                    {k}
                  </span>
                ))}
              </div>
            </div>
          )}

          {movie.popularity != null && (
            <p className="hint">Popularity: {Number(movie.popularity).toFixed(1)}</p>
          )}

          {explanation?.summary && (
            <div className="why-block">
              <h4>Why this movie?</h4>
              <p>{explanation.summary}</p>
            </div>
          )}

          <div className="modal-actions">
            <button type="button" onClick={onToggleWatchlist}>
              <Heart size={16} fill={saved ? "currentColor" : "none"} />
              {saved ? "Remove Watchlist" : "Add Watchlist"}
            </button>
            <button type="button" onClick={onRecommend}>
              <Sparkles size={16} /> Find Similar
            </button>
            <button
              type="button"
              className={feedback.liked ? "active-feedback" : ""}
              onClick={onLike}
            >
              <ThumbsUp size={16} /> Like
            </button>
            <button
              type="button"
              className={feedback.disliked ? "active-feedback" : ""}
              onClick={onDislike}
            >
              <ThumbsDown size={16} /> Dislike
            </button>
            <button
              type="button"
              className={feedback.watched ? "active-feedback" : ""}
              onClick={onWatched}
            >
              <Eye size={16} /> {feedback.watched ? "Watched" : "Mark Watched"}
            </button>
            {(feedback.liked || feedback.disliked || feedback.watched) && (
              <button type="button" onClick={onClearFeedback}>
                <RotateCcw size={16} /> Clear feedback
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function MovieGrid({
  movies,
  watchlist,
  onToggle,
  onRecommend,
  onOpen,
  feedbackState,
  onLike,
  onDislike,
  onWatched,
  onClearFeedback,
  loading = false,
  error = "",
  emptyHint,
  showExplanations = false,
}) {
  if (loading) {
    return (
      <div className="empty-state">
        <LoaderCircle size={35} className="loading-icon" />
        <h3>Loading movies...</h3>
        <p>Connecting to the MovieMind AI database.</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="empty-state">
        <Film size={42} />
        <h3>Unable to load movies</h3>
        <p>{error}</p>
        <p>Make sure your FastAPI backend is running.</p>
      </div>
    );
  }

  if (!movies || movies.length === 0) {
    return (
      <div className="empty-state">
        <Film size={42} />
        <h3>No movies found</h3>
        <p>{emptyHint || "Try another search or explore other movies."}</p>
      </div>
    );
  }

  return (
    <div className="movie-grid">
      {movies.map((movie, index) => {
        const saved = watchlist.some((item) => item.id === movie.id);
        const fb = feedbackState ? feedbackState(movie) : {};
        const genres = Array.isArray(movie.genres)
          ? movie.genres.join(" · ")
          : movie.genres || "";
        const explanation = movie.explanation;

        return (
          <motion.article
            className={`movie-card ${fb.watched ? "is-watched" : ""} ${
              fb.disliked ? "is-disliked" : ""
            } ${fb.liked ? "is-liked" : ""}`}
            key={movie.id}
            initial={{ opacity: 0, y: 25 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ delay: Math.min(index * 0.04, 0.3) }}
            whileHover={{ y: -8 }}
            onClick={() => onOpen && onOpen(movie)}
          >
            <div className="poster">
              <img
                src={movie.poster_url || movie.backdrop_url}
                alt={movie.title}
                loading="lazy"
                onError={(e) => {
                  e.currentTarget.style.visibility = "hidden";
                }}
              />
              <span className="movie-rating">
                <Star size={13} fill="currentColor" />
                {movie.vote_average
                  ? Number(movie.vote_average).toFixed(1)
                  : "N/A"}
              </span>
              {movie.similarity != null && (
                <span className="match-badge">
                  {Math.round(Number(movie.similarity) * 100)}% match
                </span>
              )}
              <button
                className={`favorite-button ${saved ? "saved" : ""}`}
                aria-label={
                  saved ? "Remove from watchlist" : "Add to watchlist"
                }
                title={
                  saved ? "Remove from watchlist" : "Add to watchlist"
                }
                onClick={(e) => {
                  e.stopPropagation();
                  onToggle(movie);
                }}
              >
                <Heart size={18} fill={saved ? "currentColor" : "none"} />
              </button>
            </div>

            <div className="movie-info">
              <h3>{movie.title}</h3>
              <p>
                {movie.release_year || "Year unknown"}
                <span> · </span>
                {genres || "Movie"}
              </p>

              {showExplanations && explanation?.summary && (
                <p className="why-line" title={explanation.summary}>
                  {explanation.summary}
                </p>
              )}
              {showExplanations && explanation?.shared_genres?.length > 0 && (
                <div className="why-chips">
                  {explanation.shared_genres.slice(0, 3).map((g) => (
                    <span key={g} className="chip tiny">
                      {g}
                    </span>
                  ))}
                </div>
              )}

              <div className="card-actions">
                <button
                  className="recommend-button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onRecommend(movie);
                  }}
                >
                  <Sparkles size={14} /> Find Similar
                </button>
                <button
                  type="button"
                  className={`icon-fb ${fb.liked ? "active-feedback" : ""}`}
                  title="Like"
                  onClick={(e) => {
                    e.stopPropagation();
                    onLike(movie);
                  }}
                >
                  <ThumbsUp size={14} />
                </button>
                <button
                  type="button"
                  className={`icon-fb ${fb.disliked ? "active-feedback" : ""}`}
                  title="Dislike"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDislike(movie);
                  }}
                >
                  <ThumbsDown size={14} />
                </button>
                <button
                  type="button"
                  className={`icon-fb ${fb.watched ? "active-feedback" : ""}`}
                  title="Mark watched"
                  onClick={(e) => {
                    e.stopPropagation();
                    onWatched(movie);
                  }}
                >
                  <Eye size={14} />
                </button>
              </div>

              {saved && <span className="saved-label">Saved to Watchlist</span>}
              {(fb.liked || fb.disliked || fb.watched) && (
                <button
                  type="button"
                  className="clear-fb"
                  onClick={(e) => {
                    e.stopPropagation();
                    onClearFeedback(movie);
                  }}
                >
                  Clear feedback
                </button>
              )}
            </div>
          </motion.article>
        );
      })}
    </div>
  );
}

export default App;
