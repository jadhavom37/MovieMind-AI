// Likes, passes and the watchlist, kept in this browser.

const KEY = "moviemind";
const empty = () => ({ liked: [], disliked: [], watch: [] });

function read() {
  const data = empty();
  try {
    const saved = JSON.parse(localStorage.getItem(KEY)) || {};
    for (const list of Object.keys(data)) {
      if (Array.isArray(saved[list])) data[list] = saved[list].filter(Number.isInteger);
    }
  } catch { /* Storage is blocked or damaged: start fresh. */ }
  return data;
}

let data = read();
addEventListener("storage", (event) => { if (event.key === KEY) data = read(); });

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(data)); } catch { /* Keep working for this visit. */ }
}

/* Small separate records, such as puzzle results and battle scores. */
export function load(name, fallback) {
  try { return JSON.parse(localStorage.getItem(`${KEY}-${name}`)) ?? fallback; } catch { return fallback; }
}
export function keep(name, value) {
  try { localStorage.setItem(`${KEY}-${name}`, JSON.stringify(value)); } catch { /* Not saved. */ }
}

export const list = (name) => [...data[name]];
export const has = (name, id) => data[name].includes(id);

export function set(name, id, on) {
  data[name] = data[name].filter((other) => other !== id);
  if (on) data[name].unshift(id);
  const opposite = { liked: "disliked", disliked: "liked" }[name];
  if (on && opposite) data[opposite] = data[opposite].filter((other) => other !== id);
  save();
}

export function clear(name) {
  data[name] = [];
  save();
}
