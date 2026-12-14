
import { useEffect, useState } from "react";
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
} from "lucide-react";
import { motion } from "framer-motion";
import "./App.css";

const API = "http://127.0.0.1:8000/api";
const WATCHLIST_KEY = "moviemind-watchlist";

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

  const [watchlist, setWatchlist] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(WATCHLIST_KEY)) || [];
    } catch {
      return [];
    }
  });

  // Check backend connection and dataset.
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
  }, []);

  // Save watchlist locally.
  useEffect(() => {
    localStorage.setItem(WATCHLIST_KEY, JSON.stringify(watchlist));
  }, [watchlist]);

  // Load movies from the backend.
  useEffect(() => {
    if (
      activePage === "watchlist" ||
      activePage === "recommendations"
    ) {
      return;
    }

    let cancelled = false;

    const loadMovies = async () => {
      setLoading(true);
      setError("");

      try {
        let url;

        if (activePage === "trending" && search.trim()) {
          url = `${API}/movies/search?q=${encodeURIComponent(
            search.trim()
          )}&limit=48`;
        } else {
          const limit = activePage === "discover" ? 12 : 48;
          url = `${API}/movies/popular?limit=${limit}`;
        }

        const response = await fetch(url);

        if (!response.ok) {
          throw new Error("Could not load movies.");
        }

        const data = await response.json();

        if (!cancelled) {
          setMovies(data.movies || []);
        }
      } catch (err) {
        if (!cancelled) {
          setMovies([]);
          setError(err.message || "Something went wrong.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    const timer = setTimeout(loadMovies, 300);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [activePage, search]);

  const toggleWatchlist = (movie) => {
    setWatchlist((current) =>
      current.some((item) => item.id === movie.id)
        ? current.filter((item) => item.id !== movie.id)
        : [...current, movie]
    );
  };

  const isSaved = (movie) =>
    watchlist.some((item) => item.id === movie.id);

  // Normal navigation.
  const navigate = (page) => {
    setActivePage(page);
    setSearch("");
    setMenuOpen(false);
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  // Select a random movie using the existing backend.
  const surpriseMe = async () => {
    setMenuOpen(false);
    setLoading(true);
    setError("");
    setRecommendations([]);

    try {
      const response = await fetch(`${API}/movies/random`);

      const movie = await response.json();

      if (!response.ok) {
        throw new Error("Could not select a random movie.");
      }

      await findRecommendations(movie);
    } catch (err) {
      setError(err.message || "Could not select a random movie.");
      setLoading(false);
    }
  };

  // Use the existing cosine-similarity recommendation model.
  const findRecommendations = async (movie) => {
    setSelectedMovie(movie);
    setActivePage("recommendations");
    setMenuOpen(false);
    setLoading(true);
    setError("");
    setRecommendations([]);

    window.scrollTo({ top: 0, behavior: "smooth" });

    try {
      const response = await fetch(
        `${API}/movies/${movie.id}/recommendations?limit=12`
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

  const displayedMovies =
    activePage === "watchlist" ? watchlist : movies;

  // Submit search without clearing the entered text.
  const submitSearch = (event) => {
    event.preventDefault();
    setActivePage("trending");
    setMenuOpen(false);
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <div className="app">
      {/* Navigation */}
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

      {/* Discover page */}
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

                <form
                  className="hero-search"
                  onSubmit={submitSearch}
                >
                  <Search size={21} />

                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search across 4,803 movies..."
                  />

                  <button type="submit">
                    Search <ChevronRight size={17} />
                  </button>
                </form>

                <div className="hero-tags">
                  <span>Try searching:</span>

                  {["Batman", "Avatar", "Interstellar"].map((tag) => (
                    <button
                      key={tag}
                      onClick={() => {
                        setSearch(tag);
                        setActivePage("trending");
                        setMenuOpen(false);
                      }}
                    >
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
              watchlist={watchlist}
              onToggle={toggleWatchlist}
              onRecommend={findRecommendations}
              loading={loading}
              error={error}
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

      {/* Trending, watchlist and recommendations pages */}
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
                  : selectedMovie
                  ? `Movies similar to ${selectedMovie.title}`
                  : "Choose a movie to discover recommendations powered by AI."}
              </p>
            </div>
          </div>

          {/* Search */}
          {activePage === "trending" && (
            <form
              className="hero-search page-search"
              onSubmit={(e) => e.preventDefault()}
            >
              <Search size={21} />

              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search movie titles..."
              />

              {search && (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                >
                  <X size={17} />
                </button>
              )}
            </form>
          )}

          {/* Watchlist */}
          {activePage === "watchlist" && (
            <MovieGrid
              movies={displayedMovies}
              watchlist={watchlist}
              onToggle={toggleWatchlist}
              onRecommend={findRecommendations}
            />
          )}

          {/* Trending and search */}
          {activePage === "trending" && (
            <MovieGrid
              movies={displayedMovies}
              watchlist={watchlist}
              onToggle={toggleWatchlist}
              onRecommend={findRecommendations}
              loading={loading}
              error={error}
            />
          )}

          {/* AI recommendations */}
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
                      {selectedMovie.genres?.join(" · ") ||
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
                  watchlist={watchlist}
                  onToggle={toggleWatchlist}
                  onRecommend={findRecommendations}
                  loading={loading}
                  error={error}
                />
              )}
            </>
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
        <span>© 2026 MovieMind AI</span>
      </footer>
    </div>
  );
}

// Reusable movie cards.
function MovieGrid({
  movies,
  watchlist,
  onToggle,
  onRecommend,
  loading = false,
  error = "",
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
        <p>Try another search or explore other movies.</p>
      </div>
    );
  }

  return (
    <div className="movie-grid">
      {movies.map((movie, index) => {
        const saved = watchlist.some(
          (item) => item.id === movie.id
        );

        const genres = Array.isArray(movie.genres)
          ? movie.genres.join(" · ")
          : movie.genres || "";

        return (
          <motion.article
            className="movie-card"
            key={movie.id}
            initial={{ opacity: 0, y: 25 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ delay: Math.min(index * 0.04, 0.3) }}
            whileHover={{ y: -8 }}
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

              <button
                className={`favorite-button ${
                  saved ? "saved" : ""
                }`}
                aria-label={
                  saved ? "Remove from watchlist" : "Add to watchlist"
                }
                title={
                  saved ? "Remove from watchlist" : "Add to watchlist"
                }
                onClick={() => onToggle(movie)}
              >
                <Heart
                  size={18}
                  fill={saved ? "currentColor" : "none"}
                />
              </button>
            </div>

            <div className="movie-info">
              <h3>{movie.title}</h3>

              <p>
                {movie.release_year || "Year unknown"}
                <span> · </span>
                {genres || "Movie"}
              </p>

              <button
                className="recommend-button"
                onClick={() => onRecommend(movie)}
              >
                <Sparkles size={14} /> Find Similar
              </button>

              {saved && (
                <span className="saved-label">
                  Saved to Watchlist
                </span>
              )}
            </div>
          </motion.article>
        );
      })}
    </div>
  );
}

export default App;
