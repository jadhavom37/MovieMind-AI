// Movie battle: choose between two films. Elo scores turn the choices into a personal top 10.
import { esc, poster } from "./art.js";
import * as store from "./store.js";

const START = 1000, SWING = 48;

export async function battle({ api, toast, hydrate, reduced, dialogOpen, onLeave }) {
  let scores = store.load("battle", {}); // id -> [score, battles]
  const films = new Map();
  const add = (movies) => movies.forEach((m) => films.set(m.id, m));
  const known = [...new Set([...Object.keys(scores).map(Number).sort((a, b) => scores[b][0] - scores[a][0]).slice(0, 150), ...store.list("liked").slice(0, 100)])];
  const [deck, mine] = await Promise.all([api("deck"), known.length ? api(`movies?ids=${known}`) : { movies: [] }]);
  add(deck.movies); add(mine.movies);
  const score = (id) => scores[id]?.[0] ?? START;
  const fought = (id) => scores[id]?.[1] ?? 0;
  const ranking = () => [...films.values()].filter((m) => fought(m.id)).sort((a, b) => score(b.id) - score(a.id) || a.id - b.id);
  const rounds = () => Object.values(scores).reduce((sum, [, n]) => sum + n, 0) / 2;

  return {
    title: "Movie battle",
    html: `<section class="band first arena"><div class="head"><h1>Which is better?</h1><p class="rounds"></p></div>
      <div class="ring"></div>
      <div class="actions"><button type="button" class="ghost" id="skip-pair">Skip this pair</button><p>Or use the left, right and down arrow keys.</p></div></section>
      <section class="band"><div class="head"><h2>Your top 10</h2><button type="button" class="ghost" id="reset-battle">Start over</button></div><ol class="podium"></ol></section>`,
    ready(alive) {
      const $ = (selector) => document.querySelector(selector);
      const ring = $(".ring"), podium = $(".podium");
      let pair = [], last = [], busy = false;

      const choose = () => {
        const all = [...films.values()].filter((m) => !last.includes(m.id));
        const any = (list) => list[Math.floor(Math.random() * list.length)];
        const top = ranking().slice(0, 15).filter((m) => !last.includes(m.id));
        // Half the time a leader defends its place, otherwise a film with few battles gets a turn.
        const fewest = Math.min(...all.map((m) => fought(m.id)));
        const first = top.length > 3 && Math.random() < 0.5 ? any(top) : any(all.filter((m) => fought(m.id) === fewest));
        const near = all.filter((m) => m !== first).sort((a, b) => Math.abs(score(a.id) - score(first.id)) - Math.abs(score(b.id) - score(first.id)) || Math.random() - 0.5);
        pair = [first, any(near.slice(0, 8))];
        if (Math.random() < 0.5) pair.reverse();
      };
      const showPair = () => {
        choose();
        ring.innerHTML = pair.map((m, i) => `<button type="button" class="fighter" data-side="${i}">${poster(m, "big")}<b>${esc(m.title)}</b><span>${esc(m.year)}</span></button>`).join('<span class="versus" aria-hidden="true">or</span>');
        hydrate(ring);
      };
      const showTop = () => {
        const before = new Map([...podium.children].map((el) => [el.dataset.id, el.getBoundingClientRect()]));
        const top = ranking().slice(0, 10);
        podium.innerHTML = top.map((m, i) => `<li data-id="${m.id}"><a href="/movie/${m.id}"><i>${i + 1}</i>${poster(m)}<span><b>${esc(m.title)}</b>${esc(m.year)}</span></a></li>`).join("") || '<li class="empty">Pick a winner above to start your list.</li>';
        hydrate(podium);
        const n = Math.round(rounds());
        $(".rounds").textContent = n ? `${n} ${n === 1 ? "battle" : "battles"} so far` : "";
        $("#reset-battle").hidden = !n;
        if (reduced()) return;
        for (const el of podium.children) {
          const old = before.get(el.dataset.id), now = el.getBoundingClientRect();
          if (old && (old.top !== now.top || old.left !== now.left)) el.animate([{ transform: `translate(${old.left - now.left}px, ${old.top - now.top}px)` }, { transform: "none" }], { duration: 500, easing: "cubic-bezier(.22,1,.36,1)" });
          else if (!old && before.size) el.animate([{ opacity: 0, transform: "scale(.8)" }, { opacity: 1, transform: "none" }], { duration: 500, easing: "cubic-bezier(.22,1,.36,1)" });
        }
      };
      const next = async (winner) => {
        if (busy) return;
        busy = true;
        const [a, b] = pair;
        if (winner !== null) {
          const win = pair[winner], lose = pair[1 - winner];
          const expected = 1 / (1 + 10 ** ((score(lose.id) - score(win.id)) / 400));
          const gain = SWING * (1 - expected);
          const [w, l] = [score(win.id) + gain, score(lose.id) - gain];
          scores[win.id] = [Math.round(w * 10) / 10, fought(win.id) + 1];
          scores[lose.id] = [Math.round(l * 10) / 10, fought(lose.id) + 1];
          store.keep("battle", scores);
          showTop();
        }
        if (!reduced()) {
          const ease = { duration: 500, easing: "cubic-bezier(.22,1,.36,1)", fill: "forwards" };
          await Promise.all([...ring.querySelectorAll(".fighter")].map((el, i) => {
            const frames = winner === null ? { opacity: 0, transform: "translateY(30px)" }
              : i === winner ? [{ transform: "none" }, { transform: "scale(1.07)", offset: .4 }, { transform: "scale(1.07)", opacity: 1, offset: .8 }, { transform: "scale(1.07)", opacity: 0 }]
                : { opacity: 0, transform: `translateY(90px) rotate(${i ? 14 : -14}deg)` };
            return el.animate(frames, ease).finished.catch(() => {});
          }));
        }
        busy = false;
        if (!alive()) return;
        last = [a.id, b.id];
        showPair();
        if (Math.round(rounds()) % 15 === 14) api("deck").then(({ movies }) => add(movies), () => {});
      };

      ring.addEventListener("click", (e) => { const el = e.target.closest(".fighter"); if (el) next(Number(el.dataset.side)); });
      $("#skip-pair").addEventListener("click", () => next(null));
      const reset = $("#reset-battle");
      reset.addEventListener("click", () => {
        if (!reset.dataset.sure) { reset.dataset.sure = "1"; reset.textContent = "Click again to erase"; return; }
        delete reset.dataset.sure; reset.textContent = "Start over";
        scores = {}; store.keep("battle", scores); showTop(); toast("Your top 10 is cleared");
      });
      const keys = (e) => {
        const move = { ArrowLeft: 0, ArrowRight: 1, ArrowDown: null }[e.key];
        if (move === undefined || e.repeat || e.ctrlKey || e.metaKey || e.altKey || dialogOpen() || ring.getBoundingClientRect().bottom < 0) return;
        e.preventDefault();
        next(move);
      };
      addEventListener("keydown", keys);
      onLeave(() => removeEventListener("keydown", keys));
      showPair();
      showTop();
    },
  };
}
