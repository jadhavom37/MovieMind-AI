// The film map: similar films orbit the chosen one, closer means more alike. Nodes can be dragged.
import { esc, poster } from "./art.js";

export function filmMap(root, center, { movies, links }, { reduced, onOpen, hydrate }) {
  const films = [center, ...movies];
  root.innerHTML = `
    <div class="map-stage">
      <svg aria-hidden="true"></svg>
      ${films.map((m, i) => `<button type="button" class="node${i ? "" : " center"}" data-i="${i}" aria-label="${esc(m.title)}, ${esc(m.year)}">${poster(m)}<span>${esc(m.title)}</span></button>`).join("")}
    </div>
    <div class="map-info" aria-live="polite"></div>`;
  const stage = root.querySelector(".map-stage");
  const svg = root.querySelector("svg");
  const info = root.querySelector(".map-info");
  const els = [...root.querySelectorAll(".node")];

  const edges = [...movies.map((_, i) => [0, i + 1]), ...links.map(([a, b]) => [a + 1, b + 1])];
  svg.innerHTML = edges.map(([a]) => `<line class="${a ? "side" : "spoke"}"/>`).join("");
  const lines = [...svg.children];

  const scores = movies.map((m) => m.score);
  const high = Math.max(...scores), low = Math.min(...scores);
  const nodes = films.map((_, i) => {
    const angle = i * 2.39996 - 0.6;
    const reach = i ? 0.66 + 0.32 * ((high - scores[i - 1]) / (high - low || 1)) : 0;
    return { u: Math.cos(angle) * reach * 0.2, v: Math.sin(angle) * reach * 0.2, angle, reach, du: 0, dv: 0 };
  });

  let width = 1, height = 1, frame = 0, energy = 1, dragging = null, moved = false, visible = true;
  const spanX = () => width / 2 - 52, spanY = () => height / 2 - 78;

  function step() {
    energy = 0;
    nodes.forEach((n, i) => {
      if (n === dragging) return;
      let fu, fv;
      if (!i) { fu = -n.u * 0.08; fv = -n.v * 0.08; }
      else {
        fu = (nodes[0].u + Math.cos(n.angle) * n.reach - n.u) * 0.03;
        fv = (nodes[0].v + Math.sin(n.angle) * n.reach - n.v) * 0.03;
      }
      nodes.forEach((o) => {
        if (o === n) return;
        const x = (n.u - o.u) * spanX(), y = (n.v - o.v) * spanY();
        const tall = i && o !== nodes[0] ? 142 : 172;
        const gap = Math.hypot(x / 96, y / tall) || 0.01;
        if (gap < 1) { fu += (x / gap / 96) * (1 - gap) * 34 / spanX(); fv += (y / gap / tall) * (1 - gap) * 34 / spanY(); }
      });
      n.du = (n.du + fu) * 0.8; n.dv = (n.dv + fv) * 0.8;
      n.u = Math.max(-1, Math.min(1, n.u + n.du)); n.v = Math.max(-1, Math.min(1, n.v + n.dv));
      energy += Math.abs(n.du) + Math.abs(n.dv);
    });
  }
  function draw() {
    const at = nodes.map((n) => [width / 2 + n.u * spanX(), height / 2 + n.v * spanY()]);
    els.forEach((el, i) => { el.style.transform = `translate(${at[i][0]}px,${at[i][1]}px) translate(-50%,-50%)`; });
    edges.forEach(([a, b], i) => {
      const line = lines[i];
      line.setAttribute("x1", at[a][0]); line.setAttribute("y1", at[a][1]);
      line.setAttribute("x2", at[b][0]); line.setAttribute("y2", at[b][1]);
    });
  }
  function tick() {
    step(); draw();
    frame = visible && (energy > 0.002 || dragging) ? requestAnimationFrame(tick) : 0;
  }
  function wake() {
    if (reduced) { for (let i = 0; i < 300; i++) step(); draw(); }
    else if (!frame && visible) frame = requestAnimationFrame(tick);
  }

  function select(i) {
    els.forEach((el, j) => el.classList.toggle("on", i === j));
    edges.forEach(([a, b], j) => lines[j].classList.toggle("on", i > 0 && (a === i || b === i)));
    const m = films[i];
    info.innerHTML = i
      ? `<h3>${esc(m.title)} <small>${esc(m.year)}</small></h3><ul>${m.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul><button type="button" class="solid" data-open>Open this film</button>`
      : `<h3>${esc(m.title)}</h3><p>Closer films are more alike. Pick one to see what connects them, or drag them around.</p>`;
    info.querySelector("[data-open]")?.addEventListener("click", () => onOpen(m, els[i].querySelector(".poster")));
  }

  els.forEach((el, i) => {
    const node = nodes[i];
    let from = null;
    el.addEventListener("pointerdown", (e) => { if (e.button === 0) { from = [e.clientX, e.clientY]; moved = false; el.setPointerCapture(e.pointerId); } });
    el.addEventListener("pointermove", (e) => {
      if (!from) return;
      if (!moved && Math.hypot(e.clientX - from[0], e.clientY - from[1]) < 5) return;
      moved = true; dragging = node;
      const box = stage.getBoundingClientRect();
      node.u = Math.max(-1, Math.min(1, (e.clientX - box.left - width / 2) / spanX()));
      node.v = Math.max(-1, Math.min(1, (e.clientY - box.top - height / 2) / spanY()));
      node.du = node.dv = 0;
      if (reduced) draw(); else wake();
    });
    const drop = () => { from = null; if (dragging === node) { dragging = null; wake(); } };
    el.addEventListener("pointerup", drop);
    el.addEventListener("pointercancel", drop);
    el.addEventListener("click", () => { if (!moved) select(i); moved = false; });
  });

  const resize = new ResizeObserver(() => { width = stage.clientWidth; height = stage.clientHeight; wake(); });
  resize.observe(stage);
  const seen = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) wake(); });
  seen.observe(stage);
  select(movies.length ? 1 : 0);
  hydrate(root);
  return () => { cancelAnimationFrame(frame); visible = false; resize.disconnect(); seen.disconnect(); };
}
