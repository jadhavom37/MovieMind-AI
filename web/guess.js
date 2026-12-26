// Guess the movie: six tries at a blurred poster, with a clue after every miss.
import { esc, poster } from "./art.js";
import * as store from "./store.js";

const BLUR = [30, 24, 18, 13, 9, 6];
const yearText = { same: "Same year", later: "It came out later", earlier: "It came out earlier" };

function streak(results, today) {
  const [y, m, d] = today.split("-").map(Number);
  let count = 0;
  // Today only counts once it is solved, but not playing yet doesn't break a streak.
  for (let back = results[today]?.done ? 0 : 1; ; back++) {
    const day = new Date(y, m - 1, d - back);
    const key = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;
    if (!results[key]?.solved) return count;
    count++;
  }
}

export async function guess({ api, toast, hydrate, localDate, reduced }) {
  const day = localDate();
  const results = store.load("guess", {});
  let ids = Array.isArray(results[day]?.ids) ? results[day].ids : [];
  const ask = (list) => api(`guess?date=${day}&ids=${list.join(",")}`);
  let state = await ask(ids);

  return {
    title: "Guess the movie",
    html: `<section class="band first puzzle">
      <div class="mystery"></div>
      <div class="puzzle-text"><h1>Guess the movie</h1>
        <div class="tries" role="img"></div>
        <form autocomplete="off"><label for="guess-input">Your guess</label>
          <div class="guess-row"><input id="guess-input" type="search" placeholder="Start typing a title" maxlength="100"><button type="button" class="ghost" id="skip-turn">Skip</button></div>
          <div class="options"></div></form>
        <div class="verdict" aria-live="polite"></div>
        <h2>Clues</h2><dl class="clues"></dl>
        <ol class="guesses"></ol></div></section>`,
    ready(alive) {
      const $ = (selector) => document.querySelector(`.puzzle ${selector}`);
      const input = $("#guess-input"), options = $(".options"), form = $("form");
      let shown = 0, busy = false, timer, run = 0;

      const draw = () => {
        const over = Boolean(state.answer), used = state.guesses.length;
        const box = $(".mystery");
        if (!box.firstChild) box.innerHTML = state.poster ? '<img alt="A blurred film poster" draggable="false">' : '<p>?</p>';
        const img = box.querySelector("img");
        if (img && !img.src) img.src = state.poster;
        if (img) img.style.filter = over ? "none" : `blur(${BLUR[used]}px)`;
        if (!img && over) { box.innerHTML = poster(state.answer, "big"); hydrate(box); }
        const tries = $(".tries");
        tries.innerHTML = Array.from({ length: state.max }, (_, i) => `<i class="${state.guesses[i] ? (state.guesses[i].correct ? "hit" : "miss") : ""}"></i>`).join("");
        tries.setAttribute("aria-label", `${used} of ${state.max} tries used`);
        $(".clues").innerHTML = state.clues.map((c, i) => `<div class="${i >= shown ? "fresh" : ""}"><dt>${esc(c.label)}</dt><dd>${esc(c.text)}</dd></div>`).join("");
        shown = state.clues.length;
        $(".guesses").innerHTML = state.guesses.map((g) => {
          if (g.skipped) return "<li><b>Skipped</b></li>";
          if (g.correct) return `<li class="hit"><b>${esc(g.title)}</b> Correct</li>`;
          const same = [g.director && "Same director", g.cast.length && `Shares ${g.cast.join(", ")}`, g.genres.length && `Also ${g.genres.join(", ")}`, yearText[g.year]].filter(Boolean);
          return `<li><b>${esc(g.title)}</b> ${esc(same.join(". ") || "Nothing in common")}</li>`;
        }).reverse().join("");
        form.hidden = over;
        if (over) {
          const run = streak(store.load("guess", {}), day);
          $(".verdict").innerHTML = `<h2>${state.solved ? `Got it in ${used}` : "Not this time"}</h2>
            <p>It was <b>${esc(state.answer.title)}</b> (${esc(state.answer.year)}). ${run ? `Your streak is ${run} ${run === 1 ? "day" : "days"}. ` : ""}A new puzzle arrives at midnight.</p>
            <div class="actions"><a class="solid" href="/movie/${state.answer.id}">See the film</a><button type="button" class="ghost" id="share">Copy result</button></div>`;
          $("#share").addEventListener("click", async () => {
            const squares = state.guesses.map((g) => (g.correct ? "🟩" : g.skipped ? "⬜" : "🟥")).join("");
            try { await navigator.clipboard.writeText(`MovieMind, ${day}: ${state.solved ? used : "X"}/${state.max}\n${squares}`); toast("Result copied"); }
            catch { toast("Your browser blocked copying"); }
          });
        }
      };

      const play = async (id) => {
        if (busy || state.answer) return;
        if (id && ids.includes(id)) { toast("You already tried that one"); return; }
        busy = true;
        try {
          const next = await ask([...ids, id]);
          ids = [...ids, id];
          state = next;
          const saved = store.load("guess", {});
          saved[day] = { ids, solved: state.solved, done: Boolean(state.answer) };
          store.keep("guess", saved);
          if (!alive()) return;
          clearTimeout(timer); run++;
          input.value = ""; options.innerHTML = "";
          draw();
          if (!state.answer) {
            input.focus({ preventScroll: true });
            if (!reduced()) $(".mystery").animate([{ transform: "translateX(0)" }, { transform: "translateX(-9px)" }, { transform: "translateX(8px)" }, { transform: "translateX(0)" }], { duration: 500, easing: "cubic-bezier(.22,1,.36,1)" });
          }
        } catch (error) { toast(error.message); }
        finally { busy = false; }
      };

      const suggest = async () => {
        const text = input.value.trim(), mine = ++run;
        if (!text) { options.innerHTML = ""; return; }
        try {
          const { movies } = await api(`search?limit=6&q=${encodeURIComponent(text)}`);
          if (!alive() || mine !== run) return;
          options.innerHTML = movies.map((m) => `<button type="button" data-id="${m.id}">${esc(m.title)} <span>${esc(m.year)}</span></button>`).join("") || "<p>No film with that title.</p>";
        } catch (error) { toast(error.message); }
      };
      input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(suggest, 140); });
      form.addEventListener("submit", (e) => { e.preventDefault(); options.querySelector("button")?.focus(); });
      form.addEventListener("keydown", (e) => {
        const items = [...options.querySelectorAll("button")];
        if (!items.length || (e.key !== "ArrowDown" && e.key !== "ArrowUp")) return;
        e.preventDefault();
        const next = items.indexOf(document.activeElement) + (e.key === "ArrowDown" ? 1 : -1);
        (next < 0 ? input : items[Math.min(next, items.length - 1)]).focus();
      });
      options.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) play(Number(b.dataset.id)); });
      $("#skip-turn").addEventListener("click", () => play(0));
      draw();
    },
  };
}
