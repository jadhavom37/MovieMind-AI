// Movie galaxy: every film is a star in 3D, drawn with WebGL. Similar films cluster together.
import { esc, poster } from "./art.js";
import { icons } from "./icons.js";

const COLORS = {
  Horror: "#ff4d4d", "Science Fiction": "#4da3ff", Animation: "#ffd84d", Fantasy: "#c77dff", Romance: "#ff8fc7",
  Action: "#ff8a3d", Crime: "#9fb4c7", Adventure: "#4fd1a5", Comedy: "#fff07a", Documentary: "#7be0e0", Thriller: "#b0785a", Drama: "#a99cf0",
};
const GROUPS = { Family: "Animation", Mystery: "Thriller", War: "Action", Western: "Adventure", Music: "Comedy", History: "Drama" };
const genreOf = (names) => Object.keys(COLORS).find((g) => names.includes(g)) || GROUPS[names[0]] || "Drama";
const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
const HOME = { x: 0, y: 0, z: 0, dist: 2.7 };

const VERTEX = `attribute vec3 p; attribute vec3 c; attribute float s; attribute float on;
uniform mat4 m; uniform float scale; varying vec3 color; varying float glow;
void main(){ gl_Position = m * vec4(p, 1.0); color = c;
  float size = scale * s / max(gl_Position.w, 0.05); gl_PointSize = clamp(size, 2.0, 90.0);
  glow = mix(0.07, 1.0, on) * clamp(size / 2.0, 0.35, 1.0) * smoothstep(0.03, 0.2, gl_Position.w); }`;
const FRAGMENT = `precision mediump float; varying vec3 color; varying float glow;
void main(){ float d = length(gl_PointCoord - 0.5) * 2.0; if (d > 1.0) discard;
  float core = smoothstep(0.34, 0.2, d); float halo = pow(1.0 - d, 2.0) * 0.55;
  gl_FragColor = vec4(mix(color, vec3(1.0), core * 0.12) * glow * (core * 0.6 + halo * 0.7), 1.0); }`;
const LINE_VERTEX = "attribute vec3 p; uniform mat4 m; void main(){ gl_Position = m * vec4(p, 1.0); }";
const LINE_FRAGMENT = "precision mediump float; void main(){ gl_FragColor = vec4(0.8, 0.51, 0.29, 1.0); }";

function program(gl, vertex, fragment) {
  const result = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source); gl.compileShader(shader); gl.attachShader(result, shader);
  }
  gl.linkProgram(result);
  if (!gl.getProgramParameter(result, gl.LINK_STATUS)) throw new Error("The galaxy could not start on this graphics card.");
  return result;
}

export async function galaxy({ api, hydrate, go, reduced, dialogOpen, onLeave, toast }) {
  const { films: rows } = await api("galaxy");
  const films = rows.map(([id, title, year, genres, votes, x, y, z]) => ({ id, title, year, genres, votes, x, y, z, rating: 0, group: genreOf(genres) }));
  const index = new Map(films.map((f, i) => [f.id, i]));
  const famous = films.map((_, i) => i).sort((a, b) => films[b].votes - films[a].votes).slice(0, 700);

  return {
    title: "Movie galaxy",
    html: `<section class="galaxy"><h1 class="hidden">Movie galaxy</h1>
      <canvas tabindex="0" aria-label="A 3D galaxy of ${films.length} films. Arrow keys turn it, plus and minus zoom. Use the search box to fly to a film."></canvas>
      <div class="names" aria-hidden="true"></div>
      <div class="fly"><form><input id="fly-to" type="search" placeholder="Fly to a film" aria-label="Fly to a film" autocomplete="off" maxlength="100"><div class="options"></div></form>
        <div class="legend" role="group" aria-label="Highlight a genre">${Object.entries(COLORS).map(([g, c]) => `<button type="button" aria-pressed="false" data-genre="${g}"><i style="background:${c}"></i>${g}</button>`).join("")}</div></div>
      <div class="zoom"><button type="button" class="round" data-zoom="0.6" aria-label="Zoom in">${icons.plus}</button><button type="button" class="round" data-zoom="1.6" aria-label="Zoom out">${icons.minus}</button><button type="button" class="ghost" id="recenter">Whole galaxy</button></div>
      <aside class="star" aria-live="polite" hidden></aside>
      <p class="how">Drag to turn, scroll or pinch to fly, click a star to visit it.</p></section>`,
    ready(alive) {
      const root = document.querySelector(".galaxy");
      const $ = (selector) => root.querySelector(selector);
      const canvas = $("canvas"), names = $(".names"), panel = $(".star");
      const gl = canvas.getContext("webgl", { alpha: false, antialias: true });
      if (!gl) { root.innerHTML = '<p class="empty">Your browser has 3D graphics turned off, so the galaxy can\'t be drawn. Try turning on hardware acceleration in its settings.</p>'; return; }

      const n = films.length;
      const positions = new Float32Array(films.flatMap((f) => [f.x, f.y, f.z]));
      const lit = new Float32Array(n).fill(1);
      let stars, lines, buffers, lineCount = 0, linePoints = new Float32Array(0);
      const fill = (buffer, data) => { gl.bindBuffer(gl.ARRAY_BUFFER, buffer); gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW); };
      const setup = () => {
        stars = program(gl, VERTEX, FRAGMENT); lines = program(gl, LINE_VERTEX, LINE_FRAGMENT);
        buffers = Object.fromEntries(["p", "c", "s", "on", "line"].map((key) => [key, gl.createBuffer()]));
        fill(buffers.p, positions);
        fill(buffers.c, new Float32Array(films.flatMap((f) => rgb(COLORS[f.group]))));
        fill(buffers.s, new Float32Array(films.map((f) => 0.011 + 0.028 * Math.min(1, f.votes / 6000) ** 0.6)));
        fill(buffers.on, lit); fill(buffers.line, linePoints);
      };
      setup();

      const cam = { ...HOME, yaw: 0.5, pitch: 0.3 };
      let matrix = new Float32Array(16), width = 1, height = 1, ratio = 1;
      let frame = 0, flight = null, spin = !reduced(), visible = true, chosen = -1, hover = -1, genre = "", neighbours = [], lastTime = 0;
      const axes = () => {
        const [sy, cy, sp, cp] = [Math.sin(cam.yaw), Math.cos(cam.yaw), Math.sin(cam.pitch), Math.cos(cam.pitch)];
        return { right: [cy, 0, -sy], up: [-sy * sp, cp, -cy * sp], back: [sy * cp, sp, cy * cp] };
      };
      const updateMatrix = () => {
        const { right, up, back } = axes();
        const eye = [cam.x + back[0] * cam.dist, cam.y + back[1] * cam.dist, cam.z + back[2] * cam.dist];
        const dot = (a) => -(a[0] * eye[0] + a[1] * eye[1] + a[2] * eye[2]);
        const f = 1.6, fx = f / Math.max(width / height, 0.75), fy = fx * (width / height), near = 0.01, far = 20;
        const a = (far + near) / (near - far), b = (2 * far * near) / (near - far);
        const [tr, tu, tb] = [dot(right), dot(up), dot(back)];
        matrix = new Float32Array([
          fx * right[0], fy * up[0], a * back[0], -back[0], fx * right[1], fy * up[1], a * back[1], -back[1],
          fx * right[2], fy * up[2], a * back[2], -back[2], fx * tr, fy * tu, a * tb + b, -tb]);
      };
      const project = (i) => {
        const { x, y, z } = films[i], m = matrix;
        const w = m[3] * x + m[7] * y + m[11] * z + m[15];
        if (w < 0.05) return null;
        return [((m[0] * x + m[4] * y + m[8] * z + m[12]) / w + 1) * width / 2, (1 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / w) * height / 2, w];
      };
      const attribute = (prog, name, buffer, size) => {
        const at = gl.getAttribLocation(prog, name);
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, size, gl.FLOAT, false, 0, 0);
      };

      const drawNames = () => {
        const taken = [], html = [];
        const label = (i, always) => {
          const at = project(i);
          if (!at || at[0] < 10 || at[0] > width - 10 || at[1] < 10 || at[1] > height - 10) return;
          const half = films[i].title.length * 3.6 + 6;
          if (!always && taken.some(([x, y, h]) => Math.abs(x - at[0]) < h + half && Math.abs(y - at[1]) < 20)) return;
          taken.push([at[0], at[1], half]);
          html.push(`<span class="${always ? "main" : ""}" style="transform:translate(${at[0].toFixed(1)}px,${(at[1] + 8).toFixed(1)}px) translateX(-50%)">${esc(films[i].title)}</span>`);
        };
        for (const i of new Set([hover, chosen, ...neighbours])) if (i >= 0) label(i, i === hover || i === chosen);
        const limit = width < 700 ? 10 : 22;
        // Only stars near the camera, or the most famous ones, get a name.
        for (const i of famous) {
          if (html.length >= limit) break;
          if (lit[i] < 1 || i === chosen || i === hover) continue;
          const at = project(i);
          if (at && (at[2] < cam.dist * 1.15)) label(i, false);
        }
        names.innerHTML = html.join("");
      };

      const draw = () => {
        updateMatrix();
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
        gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
        if (lineCount) {
          gl.useProgram(lines); gl.uniformMatrix4fv(gl.getUniformLocation(lines, "m"), false, matrix);
          attribute(lines, "p", buffers.line, 3); gl.drawArrays(gl.LINES, 0, lineCount);
        }
        gl.useProgram(stars);
        gl.uniformMatrix4fv(gl.getUniformLocation(stars, "m"), false, matrix);
        gl.uniform1f(gl.getUniformLocation(stars, "scale"), Math.min(height, 900) * ratio * 1.5);
        attribute(stars, "p", buffers.p, 3); attribute(stars, "c", buffers.c, 3); attribute(stars, "s", buffers.s, 1); attribute(stars, "on", buffers.on, 1);
        gl.drawArrays(gl.POINTS, 0, n);
        drawNames();
      };
      const tick = (now) => {
        frame = 0;
        const step = Math.min(50, now - (lastTime || now)); lastTime = now;
        if (flight) {
          flight.t = Math.min(1, flight.t + step / 1100);
          const k = 1 - (1 - flight.t) ** 3;
          for (const key of ["x", "y", "z", "dist"]) cam[key] = flight.from[key] + (flight.to[key] - flight.from[key]) * k;
          if (flight.t === 1) flight = null;
        }
        if (spin) cam.yaw += step * 0.00006;
        if (!gl.isContextLost()) draw();
        if (visible && (flight || spin)) frame = requestAnimationFrame(tick); else lastTime = 0;
      };
      const wake = () => { if (!frame && visible) frame = requestAnimationFrame(tick); };
      const fly = (to) => {
        if (reduced()) Object.assign(cam, to);
        else flight = { t: 0, from: { x: cam.x, y: cam.y, z: cam.z, dist: cam.dist }, to };
        wake();
      };
      const zoom = (by) => {
        flight = null;
        const wanted = cam.dist * by;
        cam.dist = Math.max(0.18, Math.min(5, wanted));
        if (wanted < 0.18) { // Already close: keep moving forward through the stars.
          const { back } = axes(), push = 0.18 - wanted;
          cam.x = Math.max(-1.6, Math.min(1.6, cam.x - back[0] * push)); cam.y = Math.max(-1.6, Math.min(1.6, cam.y - back[1] * push)); cam.z = Math.max(-1.6, Math.min(1.6, cam.z - back[2] * push));
        }
        wake();
      };

      const relight = () => {
        const near = new Set([chosen, ...neighbours]);
        films.forEach((f, i) => { lit[i] = genre ? +(f.group === genre || i === chosen) : chosen >= 0 && neighbours.length ? (near.has(i) ? 1 : 0.35) : 1; });
        fill(buffers.on, lit); wake();
      };
      const setLines = () => {
        const a = films[chosen];
        linePoints = new Float32Array(neighbours.flatMap((i) => [a.x, a.y, a.z, films[i].x, films[i].y, films[i].z]));
        lineCount = neighbours.length * 2; fill(buffers.line, linePoints);
      };
      const leave = () => { chosen = -1; neighbours = []; lineCount = 0; panel.hidden = true; relight(); };
      const visit = async (i) => {
        chosen = i; spin = false; neighbours = []; lineCount = 0;
        const f = films[i];
        panel.hidden = false;
        panel.innerHTML = `<button type="button" class="round" data-close aria-label="Close">${icons.close}</button>${poster(f)}<div><h2>${esc(f.title)}</h2><p>${esc(f.year)}${f.genres.length ? `, ${esc(f.genres.slice(0, 3).join(", "))}` : ""}</p><button type="button" class="solid" data-open>Open this film</button><h3>Closest films</h3><ul></ul></div>`;
        hydrate(panel);
        relight();
        fly({ x: f.x, y: f.y, z: f.z, dist: 0.55 });
        try {
          const { movies } = await api(`movies/${f.id}/similar?limit=6`);
          if (!alive() || chosen !== i) return;
          neighbours = movies.map((m) => index.get(m.id)).filter((j) => j !== undefined);
          panel.querySelector("ul").innerHTML = neighbours.map((j) => `<li><button type="button" data-star="${j}">${esc(films[j].title)}</button></li>`).join("");
          setLines(); relight();
        } catch (error) { toast(error.message); }
      };
      panel.addEventListener("click", (e) => {
        if (e.target.closest("[data-close]")) leave();
        else if (e.target.closest("[data-open]")) go(`/movie/${films[chosen].id}`, panel.querySelector(".poster"));
        else if (e.target.closest("[data-star]")) visit(Number(e.target.closest("[data-star]").dataset.star));
      });

      const pick = (e, reach) => {
        const box = canvas.getBoundingClientRect(), px = e.clientX - box.left, py = e.clientY - box.top;
        let best = -1, bestScore = 1;
        for (let i = 0; i < n; i++) {
          if (genre && lit[i] < 1) continue;
          const at = project(i);
          if (!at) continue;
          const score = Math.hypot(at[0] - px, at[1] - py) / reach + at[2] * 0.05;
          if (score < bestScore) { bestScore = score; best = i; }
        }
        return best;
      };
      const pointers = new Map();
      let travelled = 0, pinch = 0;
      canvas.addEventListener("pointerdown", (e) => { canvas.setPointerCapture(e.pointerId); pointers.set(e.pointerId, [e.clientX, e.clientY]); if (pointers.size === 1) travelled = 0; pinch = 0; spin = false; });
      canvas.addEventListener("pointermove", (e) => {
        const was = pointers.get(e.pointerId);
        if (!was) {
          if (e.pointerType !== "mouse") return;
          const over = pick(e, 14);
          canvas.style.cursor = over >= 0 ? "pointer" : "grab";
          if (over !== hover) { hover = over; wake(); }
          return;
        }
        pointers.set(e.pointerId, [e.clientX, e.clientY]);
        const [dx, dy] = [e.clientX - was[0], e.clientY - was[1]];
        travelled += Math.abs(dx) + Math.abs(dy);
        if (pointers.size === 1) {
          cam.yaw -= dx * 0.005; cam.pitch = Math.max(-1.5, Math.min(1.5, cam.pitch + dy * 0.005)); wake();
        } else if (pointers.size === 2) {
          const [a, b] = [...pointers.values()], gap = Math.hypot(a[0] - b[0], a[1] - b[1]);
          if (pinch && gap) zoom(pinch / gap);
          pinch = gap;
        }
      });
      const lift = (e) => {
        const single = pointers.size === 1;
        pointers.delete(e.pointerId); pinch = 0;
        if (e.type === "pointerup" && single && travelled < 6) { const i = pick(e, e.pointerType === "mouse" ? 14 : 26); if (i >= 0) visit(i); }
      };
      canvas.addEventListener("pointerup", lift);
      canvas.addEventListener("pointercancel", lift);
      canvas.addEventListener("pointerleave", () => { if (hover >= 0) { hover = -1; wake(); } });
      canvas.addEventListener("wheel", (e) => { e.preventDefault(); spin = false; zoom(Math.exp(Math.max(-120, Math.min(120, e.deltaY * (e.deltaMode ? 30 : 1))) * 0.0016)); }, { passive: false });
      canvas.addEventListener("keydown", (e) => {
        const turn = { ArrowLeft: [-0.1, 0], ArrowRight: [0.1, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1] }[e.key];
        if (turn) { cam.yaw += turn[0]; cam.pitch = Math.max(-1.5, Math.min(1.5, cam.pitch + turn[1])); }
        else if (e.key === "+" || e.key === "=") zoom(0.8);
        else if (e.key === "-") zoom(1.25);
        else return;
        e.preventDefault(); spin = false; wake();
      });
      const escape = (e) => { if (e.key === "Escape" && !dialogOpen() && chosen >= 0) leave(); };
      addEventListener("keydown", escape);

      $(".zoom").addEventListener("click", (e) => {
        const by = e.target.dataset.zoom;
        if (by) { spin = false; fly({ x: cam.x, y: cam.y, z: cam.z, dist: Math.max(0.18, Math.min(5, cam.dist * by)) }); }
      });
      $("#recenter").addEventListener("click", () => { leave(); spin = !reduced(); fly({ ...HOME }); });
      $(".legend").addEventListener("click", (e) => {
        const button = e.target.closest("button");
        if (!button) return;
        genre = genre === button.dataset.genre ? "" : button.dataset.genre;
        root.querySelectorAll(".legend button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.genre === genre));
        relight();
      });

      const input = $("#fly-to"), options = $(".fly .options");
      let timer, run = 0;
      const suggest = async () => {
        const text = input.value.trim(), mine = ++run;
        if (!text) { options.innerHTML = ""; return; }
        try {
          const { movies } = await api(`search?limit=6&q=${encodeURIComponent(text)}`);
          if (alive() && mine === run) options.innerHTML = movies.map((m) => `<button type="button" data-id="${m.id}">${esc(m.title)} <span>${esc(m.year)}</span></button>`).join("") || "<p>No film with that title.</p>";
        } catch (error) { toast(error.message); }
      };
      const land = (button) => { if (!button) return; clearTimeout(timer); run++; input.value = ""; options.innerHTML = ""; visit(index.get(Number(button.dataset.id))); };
      input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(suggest, 140); });
      options.addEventListener("click", (e) => land(e.target.closest("button")));
      $(".fly form").addEventListener("submit", async (e) => { e.preventDefault(); clearTimeout(timer); await suggest(); land(options.querySelector("button")); });

      canvas.addEventListener("webglcontextlost", (e) => e.preventDefault());
      canvas.addEventListener("webglcontextrestored", () => { setup(); wake(); });
      const resize = new ResizeObserver(() => {
        width = canvas.clientWidth || 1; height = canvas.clientHeight || 1; ratio = Math.min(devicePixelRatio || 1, 2);
        canvas.width = width * ratio; canvas.height = height * ratio; wake();
      });
      resize.observe(canvas);
      const seen = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) wake(); });
      seen.observe(canvas);
      onLeave(() => {
        cancelAnimationFrame(frame); visible = false; resize.disconnect(); seen.disconnect(); clearTimeout(timer);
        removeEventListener("keydown", escape);
        gl.getExtension("WEBGL_lose_context")?.loseContext();
      });
    },
  };
}
