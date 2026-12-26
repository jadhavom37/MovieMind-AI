import { esc, poster } from "./art.js";
import { battle } from "./battle.js";
import { galaxy } from "./galaxy.js";
import { guess } from "./guess.js";
import { icons } from "./icons.js";
import { filmMap } from "./map.js";
import { startRoom } from "./room.js";
import { wall } from "./wall.js";
import * as store from "./store.js";

const $ = (selector, root = document) => root.querySelector(selector);
const main = $("#main");
const motion = matchMedia("(prefers-reduced-motion: reduce)");
let meta = null;
let cleanup = [];
let visit = 0;

/* ---------- Helpers ---------- */

async function api(path, options) {
  let response;
  try { response = await fetch(`/api/${path}`, options); }
  catch { throw new Error("The MovieMind server isn't responding. Check that it is still running."); }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw Object.assign(new Error(body.error || "Something went wrong on the server."), { missing: response.status === 404 });
  return body;
}

const labels = {
  liked: ["Like", "Liked"],
  watch: ["Add to watchlist", "On watchlist"],
};
function toggle(list, movie, text = false) {
  const on = store.has(list, movie.id);
  return `<button type="button" class="${text ? "ghost" : "round"} toggle" data-toggle="${list}" data-id="${movie.id}" data-title="${esc(movie.title)}" aria-pressed="${on}" ${text ? "" : `aria-label="${labels[list][0]}: ${esc(movie.title)}"`}>${list === "liked" ? icons.heart : icons.mark}${text ? `<span>${labels[list][+on]}</span>` : ""}</button>`;
}
const card = (m, note = "") => `<article class="card">
  <a href="/movie/${m.id}">${poster(m)}<h3>${esc(m.title)}</h3><p>${esc(m.year)}${m.rating ? ` · ${m.rating.toFixed(1)}/10` : ""}</p></a>
  ${note ? `<p class="note">${esc(note)}</p>` : ""}
  <div class="quick">${toggle("liked", m)}${toggle("watch", m)}</div></article>`;
const grid = (movies, note = () => "") => `<div class="grid">${movies.map((m) => card(m, note(m))).join("")}</div>`;

const runtime = (minutes) => minutes ? [Math.floor(minutes / 60) && `${Math.floor(minutes / 60)}h`, minutes % 60 && `${minutes % 60}m`].filter(Boolean).join(" ") : "";
const facts = (m) => [m.year, runtime(m.runtime), m.genres.slice(0, 3).join(", "), m.votes && `${m.rating.toFixed(1)}/10 from ${m.votes.toLocaleString()} votes`].filter(Boolean).map((f) => `<li>${esc(f)}</li>`).join("");

const localDate = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const parseDate = (text) => { const [y, m, d] = text.split("-").map(Number); return new Date(y, m - 1, d); };

let toastTimer;
function toast(text) {
  $("#toast").textContent = text;
  $("#toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("#toast").classList.remove("show"), 2200);
}

/* Real posters, when a TMDB key is set, fade in over the drawn ones as they scroll into view. */
const pictures = new Map();
const picture = (id) => {
  if (!pictures.has(id)) {
    const request = api(`movies/${id}/images`);
    request.catch(() => pictures.delete(id));
    pictures.set(id, request);
  }
  return pictures.get(id);
};
function addImage(host, url) {
  if (!url || !host.isConnected) return;
  const img = new Image();
  img.alt = "";
  img.draggable = false;
  img.onload = () => { host.append(img); requestAnimationFrame(() => img.classList.add("ready")); };
  img.src = url;
}
const posterWatch = new IntersectionObserver((entries) => {
  for (const { isIntersecting, target } of entries) {
    if (!isIntersecting) continue;
    posterWatch.unobserve(target);
    picture(target.dataset.poster).then((urls) => addImage(target, urls.poster), () => {});
  }
}, { rootMargin: "200px" });
function hydrate(root) {
  if (meta?.images) root.querySelectorAll("[data-poster]").forEach((el) => posterWatch.observe(el));
}

function tilt(el) {
  if (motion.matches || !el) return;
  el.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse") return;
    const box = el.getBoundingClientRect();
    el.style.setProperty("--ry", `${((e.clientX - box.left) / box.width - 0.5) * 16}deg`);
    el.style.setProperty("--rx", `${(0.5 - (e.clientY - box.top) / box.height) * 12}deg`);
  });
  el.addEventListener("pointerleave", () => { el.style.setProperty("--ry", "0deg"); el.style.setProperty("--rx", "0deg"); });
}

/* ---------- The fireplace room behind every page ---------- */

const room = startRoom($("#room"), { reduced: () => motion.matches });
let roomOn = Boolean(room) && store.load("room", true);
let channels = [], channel = -1, tvRun = 0;
const roomPage = () => !["/galaxy", "/wall"].includes(location.pathname);
function setRoom() {
  document.body.classList.toggle("no-room", !roomOn);
  room?.run(roomOn && roomPage());
  dim();
  const button = $("#room-toggle");
  button.hidden = !room;
  button.setAttribute("aria-pressed", roomOn);
  button.textContent = roomOn ? "Turn off the fireplace room" : "Turn on the fireplace room";
}
/* The room is bright at the top of the home page and dimmed behind everything you read. */
function dim() {
  const home = location.pathname === "/";
  $("#veil").style.opacity = home ? Math.min(0.84, scrollY / innerHeight * 1.5) : 0.84;
}
function tvCard(text) {
  const card = document.createElement("canvas");
  card.width = 640; card.height = 360;
  const pen = card.getContext("2d");
  pen.fillStyle = "#1f1f1f"; pen.fillRect(0, 0, 640, 360);
  pen.fillStyle = "#fff"; pen.textAlign = "center"; pen.textBaseline = "middle";
  pen.font = '600 48px Manrope, sans-serif';
  pen.fillText(text, 320, 180, 580);
  return card;
}
async function tune(movie) {
  if (!room || !roomOn) return;
  const mine = ++tvRun;
  const urls = await picture(movie.id).catch(() => ({}));
  if (mine !== tvRun) return;
  if (!urls.backdrop) { room.show(tvCard(movie.title)); return; }
  const img = new Image();
  img.crossOrigin = "anonymous";
  img.onload = () => mine === tvRun && room.show(img);
  img.onerror = () => mine === tvRun && room.show(tvCard(movie.title));
  img.src = urls.backdrop.replace("/w1280/", "/w780/");
}
function nextChannel() {
  if (!channels.length) return;
  channel = (channel + 1) % channels.length;
  tune(channels[channel]);
  const label = $("#on-tv");
  if (label) { label.href = `/movie/${channels[channel].id}`; label.textContent = `On TV: ${channels[channel].title}`; }
}
const roomActions = {
  tv: nextChannel,
  fire: () => { room.stoke(); toast("You stoked the fire"); },
  lights: () => toast(room.toggleLights() ? "Lights on" : "Lights off"),
};
const bare = (e) => roomOn && location.pathname === "/" && scrollY < innerHeight * 0.5 && e.target.closest?.("main") && !e.target.closest("a, button, input, .today-text > *");
/* The film-leader countdown, played on the TV on the first visit of the day. */
function leader(day, then) {
  if (store.load("leader", "") === day || motion.matches || !roomOn) { then(); return; }
  store.keep("leader", day);
  const card = document.createElement("canvas");
  card.width = 640; card.height = 360;
  const pen = card.getContext("2d"), begin = performance.now();
  tvRun++;
  const timer = setInterval(() => {
    const t = (performance.now() - begin) / 650;
    if (t >= 3) { clearInterval(timer); then(); return; }
    pen.fillStyle = "#d9d2c0"; pen.fillRect(0, 0, 640, 360);
    pen.fillStyle = "rgb(34 28 20 / .3)"; pen.beginPath(); pen.moveTo(320, 180); pen.arc(320, 180, 400, -Math.PI / 2, -Math.PI / 2 + (t % 1) * Math.PI * 2); pen.fill();
    pen.strokeStyle = "#221c14"; pen.lineWidth = 3;
    for (const r of [120, 138]) { pen.beginPath(); pen.arc(320, 180, r, 0, 7); pen.stroke(); }
    pen.beginPath(); pen.moveTo(0, 180); pen.lineTo(640, 180); pen.moveTo(320, 0); pen.lineTo(320, 360); pen.stroke();
    pen.fillStyle = "#221c14"; pen.font = '600 180px Manrope, sans-serif'; pen.textAlign = "center"; pen.textBaseline = "middle";
    pen.fillText(3 - Math.floor(t), 320, 192);
    room.show(card);
  }, 60);
  cleanup.push(() => clearInterval(timer));
}

/* Loads a film's neighbours into a map, with one filter chip per genre. */
async function mapSection(root, movie, alive, onData = () => {}) {
  let stop = () => {};
  let request = 0;
  cleanup.push(() => stop());
  const load = async (genre) => {
    const mine = ++request;
    try {
      const data = await api(`movies/${movie.id}/similar?limit=${innerWidth < 620 ? 8 : 12}${genre ? `&genre=${encodeURIComponent(genre)}` : ""}`);
      if (!alive() || mine !== request) return;
      stop();
      stop = filmMap($(".map", root), movie, data, { reduced: motion.matches, hydrate, onOpen: (m, el) => go(`/movie/${m.id}`, el) });
      onData(data);
    } catch (error) {
      if (alive() && mine === request) $(".map", root).innerHTML = `<p class="empty">${esc(error.message)}</p>`;
    }
  };
  $(".chips", root)?.addEventListener("change", (e) => load(e.target.value));
  await load("");
}
const chips = (name, options, chosen = "") => `<fieldset class="chips"><legend class="hidden">${name}</legend>${options.map(([value, text]) => `<label><input type="radio" name="${name}" value="${esc(value)}" ${value === chosen ? "checked" : ""}><span>${esc(text)}</span></label>`).join("")}</fieldset>`;

/* ---------- Views: each returns { title, html, ready } ---------- */

const PROMISE = "Tell it one film you love. It reads the plot, the themes, the cast and the director, then shows you what to watch next and why.";

async function home() {
  const day = localDate();
  const [today, popular] = await Promise.all([api(`today?date=${day}`), api("browse")]);
  const m = today.movie;
  const long = parseDate(day).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
  return {
    title: "Movie of the day",
    html: `
    <section class="today">
      <div class="today-text">
        <p class="kicker">Movie of the day, ${esc(long)}</p>
        <h1 class="${m.title.length > 24 ? "long" : ""}">${esc(m.title)}</h1>
        ${m.tagline ? `<p class="tagline">${esc(m.tagline)}</p>` : ""}
        <ul class="facts">${facts(m)}</ul>
        <p class="overview">${esc(m.overview)}</p>
        <div class="actions"><a class="solid" href="/movie/${m.id}">See the film</a>${toggle("watch", m, true)}${toggle("liked", m, true)}</div>
        <p class="next">Next film in <time id="countdown"></time></p>
      </div>
      <div class="screen">${poster(m, "big")}</div>
      <div class="remote" role="group" aria-label="Fireplace room"><a class="ghost" id="on-tv" href="/movie/${m.id}">On TV: ${esc(m.title)}</a><button type="button" class="ghost" data-room="tv">Change channel</button><button type="button" class="ghost" data-room="fire">Stoke the fire</button><button type="button" class="ghost" data-room="lights">Lights</button></div>
    </section>
    <section class="band"><h2>Earlier this week</h2>
      <div class="strip" tabindex="0" role="group" aria-label="Earlier movies of the day">${today.previous.map((p) => `<a href="/movie/${p.id}">${poster(p)}<b>${esc(parseDate(p.date).toLocaleDateString(undefined, { weekday: "long" }))}</b><span>${esc(p.title)}</span></a>`).join("")}</div>
    </section>
    <section class="band" id="around"><h2>Films around ${esc(m.title)}</h2><div class="map"></div></section>
    <section class="band promise"><p>${PROMISE.split(" ").map((word) => `<span>${word}</span>`).join(" ")}</p></section>
    <section class="band play"><h2>Play</h2><div class="doors">
      <a href="/guess" class="door"><img src="/static/doors/guess.webp" alt="" width="480" height="320" loading="lazy"><b>Guess the movie</b><span>Six tries, one blurred poster, a new puzzle every day.</span></a>
      <a href="/battle" class="door"><img src="/static/doors/battle.webp" alt="" width="480" height="320" loading="lazy"><b>Movie battle</b><span>Pick the better film and build your own top 10.</span></a>
      <a href="/galaxy" class="door"><img src="/static/doors/galaxy.webp" alt="" width="480" height="320" loading="lazy"><b>Movie galaxy</b><span>Fly through ${meta.count.toLocaleString()} films in 3D.</span></a>
      <a href="/wall" class="door"><img src="/static/doors/wall.webp" alt="" width="480" height="320" loading="lazy"><b>Poster wall</b><span>Nothing to watch? Look at everything at once.</span></a></div></section>
    <section class="band" id="reel"><div class="head"><h2>Popular films</h2><a href="/browse">Browse all ${meta.count.toLocaleString()}</a></div>
      ${chips("Genre", [["", "All"], ...["Action", "Adventure", "Animation", "Comedy", "Drama", "Horror", "Romance", "Science Fiction", "Thriller"].map((g) => [g, g])])}
      <div class="reel">${grid(popular.movies.slice(0, 12))}</div></section>
    <section class="band invite"><div><div><h2>${store.list("liked").length ? "Your picks are ready" : "Teach it your taste"}</h2><p>Swipe through a few films you know. Every like changes what comes next.</p></div><a class="solid" href="/for-you">${store.list("liked").length ? "See your picks" : "Start swiping"}</a></div></section>`,
    ready(alive) {
      channels = [m, ...popular.movies.slice(0, 20)]; channel = 0;
      leader(day, () => tune(m));
      const clock = $("#countdown");
      const tick = () => {
        const now = new Date();
        if (localDate(now) !== day) return render(false);
        const left = Math.max(0, Math.floor((new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1) - now) / 1000));
        clock.textContent = [left / 3600, (left / 60) % 60, left % 60].map((n) => String(Math.floor(n)).padStart(2, "0")).join(":");
      };
      tick();
      const timer = setInterval(tick, 1000);
      cleanup.push(() => clearInterval(timer));
      mapSection($("#around"), m, alive);
      let latest = 0;
      $("#reel .chips").addEventListener("change", async (e) => {
        const mine = ++latest;
        try {
          const { movies } = await api(`browse?genre=${encodeURIComponent(e.target.value)}`);
          if (!alive() || mine !== latest) return;
          $(".reel").innerHTML = grid(movies.slice(0, 12));
          hydrate($(".reel"));
        } catch (error) { toast(error.message); }
      });
    },
  };
}

async function film(id) {
  const m = await api(`movies/${id}`);
  return {
    title: m.title,
    html: `
    <section class="film">
      <div class="backdrop" aria-hidden="true"></div>
      <div class="screen">${poster(m, "big hero-poster")}</div>
      <div class="film-text">
        <h1 class="${m.title.length > 24 ? "long" : ""}">${esc(m.title)}</h1>
        ${m.tagline ? `<p class="tagline">${esc(m.tagline)}</p>` : ""}
        <ul class="facts">${facts(m)}</ul>
        <p class="overview">${esc(m.overview || "No description is available for this film.")}</p>
        <dl>${m.director ? `<dt>Director</dt><dd>${esc(m.director)}</dd>` : ""}${m.cast.length ? `<dt>Cast</dt><dd>${esc(m.cast.join(", "))}</dd>` : ""}${m.keywords.length ? `<dt>Themes</dt><dd>${esc(m.keywords.join(", "))}</dd>` : ""}</dl>
        <div class="actions">${toggle("liked", m, true)}${toggle("watch", m, true)}</div>
      </div>
    </section>
    <section class="band" id="around"><h2>Films around ${esc(m.title)}</h2>
      ${m.genres.length > 1 ? chips("Only show", [["", "All similar films"], ...m.genres.map((g) => [g, g])]) : ""}
      <div class="map"></div></section>
    <section class="band"><h2>Why these films</h2><div id="why"></div></section>`,
    ready(alive) {
      tilt($(".film .screen"));
      if (meta.images) picture(m.id).then((urls) => alive() && addImage($(".backdrop"), urls.backdrop), () => {});
      mapSection($("#around"), m, alive, ({ movies }) => {
        $("#why").innerHTML = movies.length ? grid(movies, (s) => s.reasons[0]) : '<p class="empty">No similar films found.</p>';
        hydrate($("#why"));
      });
    },
  };
}

async function browse(params) {
  const genre = meta.genres.includes(params.get("genre")) ? params.get("genre") : "";
  const decade = meta.decades.includes(Number(params.get("decade"))) ? params.get("decade") : "";
  const sorts = [["popular", "Most popular"], ["rated", "Highest rated"], ["newest", "Newest"], ["oldest", "Oldest"]];
  const sort = sorts.some(([key]) => key === params.get("sort")) ? params.get("sort") : "popular";
  const query = new URLSearchParams({ sort, ...(genre && { genre }), ...(decade && { decade }) });
  const first = await api(`browse?${query}`);
  const select = (name, label, options, value) => `<label>${label}<select name="${name}" id="filter-${name}">${options.map(([v, t]) => `<option value="${esc(v)}" ${String(v) === value ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`;
  return {
    title: "Browse",
    html: `<section class="band first"><h1>Browse</h1>
      <form class="filters">${select("genre", "Genre", [["", "Any genre"], ...meta.genres.map((g) => [g, g])], genre)}${select("decade", "Decade", [["", "Any decade"], ...meta.decades.map((d) => [d, `${d}s`])], decade)}${select("sort", "Sort by", sorts, sort)}</form>
      <p class="count">${first.total.toLocaleString()} ${first.total === 1 ? "film" : "films"}</p>
      ${first.total ? grid(first.movies) : '<p class="empty">No films match. Try another decade or genre.</p>'}
      <button type="button" class="ghost more" ${first.more ? "" : "hidden"}>Show more films</button></section>`,
    ready(alive) {
      $(".filters").addEventListener("change", (e) => {
        const next = new URLSearchParams([...new FormData(e.currentTarget)].filter(([, value]) => value));
        const field = e.target.id;
        go(`/browse?${next}`, null, { replace: true, keep: true }).then(() => document.getElementById(field)?.focus());
      });
      let page = 0;
      $(".more").addEventListener("click", async (e) => {
        const button = e.currentTarget;
        button.disabled = true;
        try {
          const next = await api(`browse?${query}&page=${page + 1}`);
          if (!alive()) return;
          page += 1;
          $(".grid").insertAdjacentHTML("beforeend", next.movies.map((m) => card(m)).join(""));
          hydrate($(".grid"));
          button.hidden = !next.more;
        } catch (error) { toast(error.message); }
        button.disabled = false;
      });
    },
  };
}

async function forYou() {
  const rated = () => new Set([...store.list("liked"), ...store.list("disliked")]);
  let deck = (await api("deck")).movies.filter((m) => !rated().has(m.id));
  return {
    title: "For you",
    html: `<section class="band first taste">
      <div class="taste-text"><h1>For you</h1><p>Swipe right on films you love and left on films you don't. Skip the ones you haven't seen.</p>
        <p class="tally" role="status"></p>
        <div class="actions"><button type="button" class="ghost" data-rate="disliked">Not for me</button><button type="button" class="ghost" data-rate="skip">Haven't seen it</button><button type="button" class="solid" data-rate="liked">Love it</button></div>
        <p class="hint">Keyboard: left arrow, down arrow, right arrow.</p></div>
      <div class="deck"></div></section>
      <section class="band"><h2>Your picks</h2><div id="picks"></div></section>`,
    ready(alive) {
      const stack = $(".deck");
      const picks = $("#picks");
      let request = 0;

      const tally = () => {
        const count = store.list("liked").length;
        $(".tally").textContent = count ? `${count} ${count === 1 ? "film" : "films"} loved, ${store.list("disliked").length} passed` : "Love at least one film to get picks.";
      };
      const refresh = async () => {
        tally();
        const mine = ++request;
        if (!store.list("liked").length) { picks.innerHTML = '<p class="empty">Your picks appear here after your first like.</p>'; return; }
        const recent = (name) => store.list(name).slice(0, 300);
        try {
          const { movies } = await api("for-you", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ liked: recent("liked"), disliked: recent("disliked"), exclude: recent("watch") }),
          });
          if (!alive() || mine !== request) return;
          picks.innerHTML = grid(movies, (m) => `Because you like ${m.because}`);
          hydrate(picks);
        } catch (error) { if (alive()) picks.innerHTML = `<p class="empty">${esc(error.message)}</p>`; }
      };
      const show = async () => {
        if (!deck.length) {
          try { deck = (await api("deck")).movies.filter((m) => !rated().has(m.id)); } catch (error) { toast(error.message); }
          if (!alive()) return;
        }
        stack.innerHTML = deck.length
          ? deck.slice(0, 3).reverse().map((m) => `<div class="swipe">${poster(m, "big")}<p><b>${esc(m.title)}</b> ${esc(m.year)}</p><em class="yes">Love it</em><em class="no">Not for me</em></div>`).join("")
          : '<p class="empty">You have rated every film in this round.</p>';
        hydrate(stack);
        const top = stack.lastElementChild;
        if (deck.length) drag(top);
      };
      let busy = false;
      const rate = async (choice) => {
        if (busy || !deck.length) return;
        busy = true;
        const [m] = deck.splice(0, 1);
        if (choice !== "skip") store.set(choice, m.id, true);
        const top = stack.lastElementChild;
        if (!motion.matches) {
          const way = { liked: "130%, 0", disliked: "-130%, 0", skip: "0, 60%" }[choice];
          const spin = { liked: 24, disliked: -24, skip: 0 }[choice];
          top.classList.add(choice === "liked" ? "is-yes" : choice === "disliked" ? "is-no" : "is-skip");
          await top.animate({ transform: `translate(${way}) rotate(${spin}deg)`, opacity: 0 }, { duration: 500, easing: "cubic-bezier(.22,1,.36,1)", fill: "forwards" }).finished.catch(() => {});
        }
        busy = false;
        if (!alive()) return;
        if (choice !== "skip") refresh();
        await show();
      };
      function drag(el) {
        let start = null, dx = 0;
        el.addEventListener("pointerdown", (e) => { if (e.button === 0 && !busy) { start = e.clientX; el.setPointerCapture(e.pointerId); el.classList.add("held"); } });
        el.addEventListener("pointermove", (e) => {
          if (start === null) return;
          dx = e.clientX - start;
          el.style.transform = `translateX(${dx}px) rotate(${dx / 18}deg)`;
          el.classList.toggle("is-yes", dx > 60);
          el.classList.toggle("is-no", dx < -60);
        });
        const end = (cancelled) => {
          if (start === null) return;
          start = null;
          el.classList.remove("held");
          if (!cancelled && Math.abs(dx) > 100) rate(dx > 0 ? "liked" : "disliked");
          else { el.style.transform = ""; el.classList.remove("is-yes", "is-no"); }
          dx = 0;
        };
        el.addEventListener("pointerup", () => end(false));
        el.addEventListener("pointercancel", () => end(true));
      }
      const keys = (e) => {
        const choice = { ArrowRight: "liked", ArrowLeft: "disliked", ArrowDown: "skip" }[e.key];
        if (!choice || e.repeat || e.ctrlKey || e.metaKey || e.altKey || dialog.open || e.target.closest("input, select")) return;
        if (stack.getBoundingClientRect().bottom < 0) return;
        e.preventDefault();
        rate(choice);
      };
      addEventListener("keydown", keys);
      cleanup.push(() => removeEventListener("keydown", keys));
      main.querySelectorAll("[data-rate]").forEach((b) => b.addEventListener("click", () => rate(b.dataset.rate)));
      onChange = refresh;
      cleanup.push(() => { onChange = () => {}; });
      show();
      refresh();
    },
  };
}

async function saved() {
  const lists = [["watch", "Watchlist", "Your watchlist is empty. Use the bookmark on any film to save it here."], ["liked", "Liked", "No likes yet. Use the heart on any film, or swipe on the For you page."]];
  const loaded = await Promise.all(lists.map(async ([name]) => {
    const ids = store.list(name);
    const parts = [];
    for (let i = 0; i < ids.length; i += 200) parts.push(...(await api(`movies?ids=${ids.slice(i, i + 200)}`)).movies);
    return parts;
  }));
  return {
    title: "Saved",
    html: `<section class="band first"><h1>Saved</h1></section>${lists.map(([name, title, none], i) => `<section class="band"><div class="head"><h2>${title}</h2>${loaded[i].length ? `<button type="button" class="ghost" data-clear="${name}">Clear ${title.toLowerCase()}</button>` : ""}</div>${loaded[i].length ? grid(loaded[i]) : `<p class="empty">${none}</p>`}</section>`).join("")}`,
    ready() {
      main.querySelectorAll("[data-clear]").forEach((b) => b.addEventListener("click", () => {
        if (b.dataset.sure) { store.clear(b.dataset.clear); render(false); return; }
        b.dataset.sure = "1";
        b.textContent = "Click again to clear";
      }));
    },
  };
}

/* ---------- Routing ---------- */

/* What the game and galaxy pages need from this file. */
const kit = {
  api, toast, hydrate, localDate, toggle, facts, dialogOpen: () => dialog.open,
  reduced: () => motion.matches,
  go: (...args) => go(...args),
  onLeave: (fn) => cleanup.push(fn),
};

function route() {
  const { pathname, search } = location;
  const id = pathname.match(/^\/movie\/(\d+)$/);
  if (id) return film(id[1]);
  if (pathname === "/") return home();
  if (pathname === "/browse") return browse(new URLSearchParams(search));
  if (pathname === "/for-you") return forYou();
  if (pathname === "/saved") return saved();
  if (pathname === "/guess") return guess(kit);
  if (pathname === "/battle") return battle(kit);
  if (pathname === "/galaxy") return galaxy(kit);
  if (pathname === "/wall") return wall(kit);
  return Promise.reject(Object.assign(new Error("There is no page at this address."), { missing: true }));
}

/* Sections rise into view once. The promise on the home page lights up word by word as it scrolls up the screen. */
const risers = new IntersectionObserver((entries) => {
  for (const { isIntersecting, boundingClientRect, target } of entries) {
    if (!isIntersecting && boundingClientRect.top > 0) continue;
    risers.unobserve(target);
    target.classList.add("in");
  }
}, { rootMargin: "0px 0px -8% 0px" });
function reveal() {
  risers.disconnect();
  main.querySelectorAll(".band:not(.first)").forEach((el) => { el.classList.add("reveal"); risers.observe(el); });
  lightWords();
}
function lightWords() {
  const text = $(".promise p");
  if (!text) return;
  const words = text.children, { top, height } = text.getBoundingClientRect();
  const read = motion.matches ? 1 : (innerHeight * 0.85 - top) / (innerHeight * 0.4 + height);
  for (let i = 0; i < words.length && i < read * words.length; i++) words[i].classList.add("lit");
}

/* On small screens the links live in a full height panel. */
function setMenu(open) {
  document.body.classList.toggle("menu-open", open);
  $("#menu").setAttribute("aria-expanded", open);
  main.inert = $("footer").inert = open;
}
$("#menu").addEventListener("click", () => setMenu(!document.body.classList.contains("menu-open")));
addEventListener("keydown", (e) => { if (e.key === "Escape" && document.body.classList.contains("menu-open")) { setMenu(false); $("#menu").focus(); } });
matchMedia("(min-width: 1101px)").addEventListener("change", () => setMenu(false));

let onChange = () => {};
let scrollTimer;

async function render(animate = true, { source = null, y = 0, focus = false } = {}) {
  const mine = ++visit;
  const alive = () => mine === visit;
  document.body.classList.add("busy");
  let view;
  try {
    meta ||= await api("meta");
    view = await route();
  } catch (error) {
    view = { title: "Not available", html: `<section class="band first"><h1>${error.missing ? "This one isn't in the catalog" : "That didn't load"}</h1><p>${esc(error.message)}</p><div class="actions">${error.missing ? '<a class="solid" href="/">See today\'s film</a><a class="ghost" href="/browse">Browse films</a>' : '<button type="button" class="solid" id="retry">Try again</button><a class="ghost" href="/">See today\'s film</a>'}</div></section>`, ready: () => $("#retry")?.addEventListener("click", () => render()) };
  }
  if (!alive()) return;
  document.body.classList.remove("busy");
  const swap = () => {
    if (!alive()) return;
    cleanup.forEach((fn) => fn());
    cleanup = [];
    main.innerHTML = view.html;
    document.title = `${view.title} | MovieMind AI`;
    document.querySelectorAll(".top nav a").forEach((a) => {
      if (a.pathname === location.pathname) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    setMenu(false);
    scrollTo({ top: y, behavior: "instant" });
    setRoom();
    if (focus) main.focus({ preventScroll: true });
    hydrate(main);
    reveal();
    view.ready?.(alive);
  };
  if (animate && document.startViewTransition && !motion.matches) {
    if (source?.isConnected) {
      // Only one element may hold the name, and a film page's own poster already does.
      main.querySelectorAll(".hero-poster").forEach((el) => { el.style.viewTransitionName = "none"; });
      source.style.viewTransitionName = "film-poster";
    }
    const change = document.startViewTransition(swap);
    change.ready.catch(() => {});
    await change.updateCallbackDone.catch((error) => console.error(error));
  } else swap();
}

function go(url, source = null, { replace = false, keep = false } = {}) {
  clearTimeout(scrollTimer);
  const y = keep ? scrollY : 0;
  if (!replace) history.replaceState({ y: scrollY }, "");
  history[replace ? "replaceState" : "pushState"]({ y }, "", url);
  return render(true, { source, y, focus: !keep });
}

history.scrollRestoration = "manual";
addEventListener("popstate", (e) => { clearTimeout(scrollTimer); dialog.close(); render(true, { y: e.state?.y || 0 }); });
let scrollFrame = 0;
addEventListener("scroll", () => {
  scrollFrame ||= requestAnimationFrame(() => { scrollFrame = 0; dim(); lightWords(); });
  clearTimeout(scrollTimer);
  scrollTimer = setTimeout(() => history.replaceState({ y: scrollY }, ""), 200);
}, { passive: true });

document.addEventListener("visibilitychange", () => room?.run(roomOn && roomPage()));
motion.addEventListener("change", setRoom);
$("#room-toggle").addEventListener("click", () => { roomOn = !roomOn; store.keep("room", roomOn); setRoom(); if (roomOn && channels[channel]) tune(channels[channel]); });
document.addEventListener("pointermove", (e) => { if (e.pointerType === "mouse") document.body.style.cursor = bare(e) && room.hit(e.clientX, e.clientY) ? "pointer" : ""; }, { passive: true });

document.addEventListener("click", (e) => {
  const control = e.target.closest("[data-room]");
  if (control) { if (roomOn) roomActions[control.dataset.room](); else toast("Turn the fireplace room on at the bottom of the page"); return; }
  if (bare(e)) roomActions[room.hit(e.clientX, e.clientY)]?.();
  const button = e.target.closest("[data-toggle]");
  if (button) {
    const { toggle: list, title } = button.dataset;
    const id = Number(button.dataset.id);
    const on = !store.has(list, id);
    store.set(list, id, on);
    document.querySelectorAll(`[data-toggle="${list}"][data-id="${id}"]`).forEach((b) => {
      b.setAttribute("aria-pressed", on);
      const text = $("span", b);
      if (text) text.textContent = labels[list][+on];
    });
    toast(list === "liked" ? (on ? `You like ${title}` : `Removed your like for ${title}`) : on ? `${title} is on your watchlist` : `${title} is off your watchlist`);
    if (list === "liked") onChange();
    return;
  }
  const link = e.target.closest("a[href^='/']");
  if (!link || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  dialog.close();
  setMenu(false);
  if (link.pathname + link.search === location.pathname + location.search) { scrollTo({ top: 0, behavior: motion.matches ? "instant" : "smooth" }); return; }
  go(link.pathname + link.search, $(".poster", link));
});

$("#surprise").addEventListener("click", async () => {
  try { go(`/movie/${(await api("random")).id}`); } catch (error) { toast(error.message); }
});

/* ---------- Search ---------- */

const dialog = $("#search");
const query = $("#query");
const results = $("#results");
let searchTimer, searchRun = 0;

function openSearch() {
  if (dialog.open) return;
  dialog.showModal();
  query.select();
}
$("#open-search").addEventListener("click", openSearch);
addEventListener("keydown", (e) => {
  if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.target.closest("input, select, textarea")) { e.preventDefault(); openSearch(); }
});
dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
async function runSearch() {
  const text = query.value.trim();
  const mine = ++searchRun;
  if (!text) { results.innerHTML = ""; return; }
  try {
    const { movies } = await api(`search?limit=12&q=${encodeURIComponent(text)}`);
    if (mine !== searchRun) return;
    results.innerHTML = movies.length
      ? movies.map((m) => `<a href="/movie/${m.id}">${poster(m)}<span><b>${esc(m.title)}</b>${esc(m.year)}${m.genres.length ? `, ${esc(m.genres.slice(0, 2).join(", "))}` : ""}</span></a>`).join("")
      : `<p class="empty">Nothing matches "${esc(text)}". The catalog covers films up to 2017.</p>`;
    hydrate(results);
  } catch (error) { if (mine === searchRun) results.innerHTML = `<p class="empty">${esc(error.message)}</p>`; }
}
query.addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(runSearch, 140); });
dialog.addEventListener("keydown", async (e) => {
  const links = [...results.querySelectorAll("a")];
  if (e.key === "Enter" && e.target === query) {
    e.preventDefault();
    clearTimeout(searchTimer);
    await runSearch();
    $("a", results)?.click();
  } else if ((e.key === "ArrowDown" || e.key === "ArrowUp") && links.length) {
    e.preventDefault();
    const next = links.indexOf(document.activeElement) + (e.key === "ArrowDown" ? 1 : -1);
    (next < 0 ? query : links[Math.min(next, links.length - 1)]).focus();
  }
});

render(false, { y: history.state?.y || 0 });
