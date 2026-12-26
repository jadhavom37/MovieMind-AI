// The poster wall: every film in one endless grid, with a lens that follows the pointer.
import { esc } from "./art.js";
import { icons } from "./icons.js";

const HI = { columns: 9, rows: 7, width: 154, height: 231 };
const VERTEX = `#version 300 es
in vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }`;
// The same warp is written in JavaScript below, so clicks land on what you see.
const FRAGMENT = `#version 300 es
precision highp float; out vec4 color;
uniform vec2 size, grid, pan, lens; uniform float cell, radius, squeeze, ratio;
uniform sampler2D sheet, sharp, info; uniform vec2 picked;
void main(){
  vec2 p = vec2(gl_FragCoord.x, size.y - gl_FragCoord.y) / ratio, d = p - lens;
  float t = min(length(d) / radius, 1.0);
  vec2 g = (lens + d * mix(squeeze, 1.0, t * t) - pan) / vec2(cell, cell * 1.5);
  vec2 dx = dFdx(g), dy = dFdy(g), slot = mod(floor(g), grid), f = fract(g);
  vec4 data = texelFetch(info, ivec2(slot), 0);
  vec2 gx = dx / grid, gy = dy / grid;
  vec3 c = textureGrad(sheet, (slot + clamp(f, 0.02, 0.98)) / grid, gx, gy).rgb;
  float n = floor(data.r * 255.0 + 0.5);
  if (n > 0.0) { vec2 hi = vec2(${HI.columns}.0, ${HI.rows}.0), s = vec2(mod(n - 1.0, hi.x), floor((n - 1.0) / hi.x)); c = textureGrad(sharp, (s + clamp(f, 0.01, 0.99)) / hi, dx / hi, dy / hi).rgb; }
  float wide = 1.0 / max(length(dx) * ratio, 1e-4);
  vec2 q = abs(f - 0.5) * vec2(1.0, 1.5) - vec2(0.44, 0.69) + 0.07; float edge = length(max(q, 0.0)) - 0.07;
  c *= smoothstep(1.0, -1.0, edge * wide);
  c *= mix(0.42, 1.0, smoothstep(1.0, 0.55, t)) * mix(0.10, 1.0, data.g);
  if (picked.x >= 0.0) c = slot == picked ? c + vec3(1.0, 0.64, 0.36) * smoothstep(1.5, 0.0, abs(edge * wide)) : c * 0.6;
  color = vec4(c, 1.0);
}`;

export async function wall({ api, toggle, facts, go, reduced, dialogOpen, onLeave, toast }) {
  const { columns, rows, films: raw } = await api("wall");
  const films = raw.map(([id, title, year, genres, path]) => ({ id, title, year, genres, path }));
  const genres = [...new Set(films.flatMap((f) => f.genres))].sort();
  return {
    title: "Poster wall",
    html: `<section class="wall"><h1 class="hidden">Poster wall</h1>
      <canvas tabindex="0" aria-label="An endless wall of film posters. Arrow keys move, plus and minus zoom, Enter opens the film in the middle."></canvas>
      <div class="wall-tools"><label class="hidden" for="wall-genre">Genre</label><select id="wall-genre"><option value="">All genres</option>${genres.map((g) => `<option>${esc(g)}</option>`).join("")}</select>
        <button type="button" class="ghost" id="wall-random">Pick for me</button><button type="button" class="round" data-zoom="1.35" aria-label="Zoom in">${icons.plus}</button><button type="button" class="round" data-zoom="0.74" aria-label="Zoom out">${icons.minus}</button></div>
      <p class="wall-name" aria-hidden="true"></p><aside class="star" aria-live="polite" hidden></aside></section>`,
    ready(alive) {
      const root = document.querySelector(".wall"), $ = (s) => root.querySelector(s);
      const canvas = $("canvas"), name = $(".wall-name"), panel = $(".star");
      const gl = canvas.getContext("webgl2", { alpha: false, antialias: false });
      if (!gl) { root.innerHTML = '<p class="empty">Your browser can\'t draw the poster wall. Try turning on hardware acceleration in its settings.</p>'; return; }
      let uniforms, sheet, sharp, info, sheetImage = null, width = 1, height = 1, ratio = 1;
      const infoData = new Uint8Array(columns * rows * 4).fill(255);
      for (let i = 0; i < infoData.length; i += 4) infoData[i] = 0;
      const texture = (unit, filter) => {
        const t = gl.createTexture();
        gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        return t;
      };
      const sendInfo = () => { gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, info); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, columns, rows, 0, gl.RGBA, gl.UNSIGNED_BYTE, infoData); };
      const sendSheet = () => {
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, sheet);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, sheetImage);
        gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      };
      const setup = () => {
        const prog = gl.createProgram();
        for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) { const s = gl.createShader(type); gl.shaderSource(s, source); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(s)); gl.attachShader(prog, s); }
        gl.linkProgram(prog); gl.useProgram(prog);
        gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
        const at = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
        uniforms = Object.fromEntries(["size", "grid", "pan", "lens", "cell", "radius", "squeeze", "ratio", "sheet", "sharp", "info", "picked"].map((n) => [n, gl.getUniformLocation(prog, n)]));
        ["sheet", "sharp", "info"].forEach((n, i) => gl.uniform1i(uniforms[n], i));
        sheet = texture(0, gl.LINEAR); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, 1, 1, 0, gl.RGB, gl.UNSIGNED_BYTE, new Uint8Array([27, 23, 56]));
        sharp = texture(1, gl.LINEAR); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, HI.columns * HI.width, HI.rows * HI.height, 0, gl.RGB, gl.UNSIGNED_BYTE, null);
        info = texture(2, gl.NEAREST); sendInfo();
        if (sheetImage) sendSheet();
      };
      setup();

      let pan = null, panTo = [0, 0], lens = [0, 0], lensTo = [0, 0], cell = 20, cellTo = 20, power = 0, powerTo = 1;
      let picked = -1, hover = -1, handle = 0, visible = true, drift = !reduced(), genre = "";
      const base = () => (width < 700 ? 15 : 20);
      const magnified = () => Math.max(cell, Math.min(width, height) * (picked >= 0 ? 0.30 : 0.19));
      const radius = () => Math.min(width, height) * 0.5;
      const squeeze = () => 1 / (1 + (magnified() / cell - 1) * power);
      const locate = (x, y) => {
        const dx = x - lens[0], dy = y - lens[1], t = Math.min(Math.hypot(dx, dy) / radius(), 1), k = squeeze() + (1 - squeeze()) * t * t;
        return [Math.floor((lens[0] + dx * k - pan[0]) / cell), Math.floor((lens[1] + dy * k - pan[1]) / (cell * 1.5))];
      };
      const wrap = ([c, r]) => ((r % rows) + rows) % rows * columns + ((c % columns) + columns) % columns;

      /* Sharp posters for the cells under the lens. The oldest one gives up its place. */
      const places = Array.from({ length: HI.columns * HI.rows }, () => ({ slot: -1, used: 0 }));
      const loading = new Set(); let stamp = 0;
      const sharpen = () => {
        if (!pan) return;
        stamp++;
        const [c, r] = locate(...lens);
        const wanted = [];
        for (let y = -2; y <= 2; y++) for (let x = -3; x <= 3; x++) wanted.push([x * x + y * y * 2, wrap([c + x, r + y])]);
        for (const [, slot] of wanted.sort((a, b) => a[0] - b[0])) {
          const have = places.find((p) => p.slot === slot);
          if (have) { have.used = stamp; continue; }
          if (loading.has(slot) || loading.size > 10 || !films[slot].path) continue;
          loading.add(slot);
          const img = new Image(); img.crossOrigin = "anonymous";
          img.onerror = () => setTimeout(() => loading.delete(slot), 5000);
          img.onload = () => {
            loading.delete(slot);
            if (!alive() || gl.isContextLost()) return;
            const n = places.reduce((old, p, i) => (p.used < places[old].used ? i : old), 0), place = places[n];
            if (place.slot >= 0) infoData[place.slot * 4] = 0;
            Object.assign(place, { slot, used: stamp });
            gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, sharp);
            const small = document.createElement("canvas"); small.width = HI.width; small.height = HI.height;
            small.getContext("2d").drawImage(img, 0, 0, HI.width, HI.height);
            gl.texSubImage2D(gl.TEXTURE_2D, 0, n % HI.columns * HI.width, Math.floor(n / HI.columns) * HI.height, gl.RGB, gl.UNSIGNED_BYTE, small);
            infoData[slot * 4] = n + 1; sendInfo(); wake();
          };
          img.src = `https://image.tmdb.org/t/p/w154${films[slot].path}`;
        }
      };

      const draw = () => {
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.uniform2f(uniforms.size, canvas.width, canvas.height); gl.uniform2f(uniforms.grid, columns, rows); gl.uniform2f(uniforms.lens, ...lens);
        // Keep numbers small so the shader stays precise after long journeys.
        const span = [columns * cell, rows * cell * 1.5];
        gl.uniform2f(uniforms.pan, pan[0] % span[0], pan[1] % span[1]);
        gl.uniform1f(uniforms.cell, cell); gl.uniform1f(uniforms.radius, radius()); gl.uniform1f(uniforms.squeeze, squeeze()); gl.uniform1f(uniforms.ratio, ratio);
        gl.uniform2f(uniforms.picked, picked < 0 ? -1 : picked % columns, picked < 0 ? -1 : Math.floor(picked / columns));
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      };
      let lastSharpen = 0, lastTime = 0;
      const tick = (now) => {
        handle = 0;
        const step = Math.min(50, now - (lastTime || now - 16)), k = reduced() ? 1 : 1 - Math.exp(-step / 110); lastTime = now;
        if (drift && picked < 0) { panTo[0] -= step * 0.006; panTo[1] -= step * 0.003; }
        let moving = drift && picked < 0;
        const ease = (from, to) => { if (Math.abs(to - from) > 0.02) { moving = true; return from + (to - from) * k; } return to; };
        const old = cell; cell = ease(cell, cellTo);
        if (old !== cell) for (const p of [pan, panTo]) { p[0] = lens[0] - (lens[0] - p[0]) * cell / old; p[1] = lens[1] - (lens[1] - p[1]) * cell / old; }
        pan = pan.map((v, i) => ease(v, panTo[i])); lens = lens.map((v, i) => ease(v, lensTo[i]));
        if (Math.abs(powerTo - power) > 0.002) { power += (powerTo - power) * k * 0.6; moving = true; } else power = powerTo;
        if (!gl.isContextLost()) draw();
        const over = wrap(locate(...lens));
        if (over !== hover) { hover = over; name.textContent = `${films[over].title} (${films[over].year})`; }
        if (now - lastSharpen > 120) { lastSharpen = now; sharpen(); } else moving = true;
        if (moving && visible) wake(); else lastTime = 0;
      };
      const wake = () => { if (!handle && visible && pan) handle = requestAnimationFrame(tick); };

      const close = () => { picked = -1; panel.hidden = true; name.hidden = false; wake(); };
      const open = async (slot) => {
        picked = slot; drift = false; name.hidden = true;
        const f = films[slot]; panel.hidden = false;
        panel.innerHTML = `<button type="button" class="round" data-close aria-label="Close">${icons.close}</button><div><h2>${esc(f.title)}</h2><p>${esc(f.year)}</p></div>`;
        wake();
        try {
          const m = await api(`movies/${f.id}`);
          if (!alive() || picked !== slot) return;
          panel.innerHTML = `<button type="button" class="round" data-close aria-label="Close">${icons.close}</button><div><h2>${esc(m.title)}</h2><ul class="facts">${facts(m)}</ul><p class="blurb">${esc(m.overview)}</p><div class="actions"><button type="button" class="solid" data-open>Open this film</button>${toggle("liked", m)}${toggle("watch", m)}</div></div>`;
        } catch (error) { toast(error.message); }
      };
      panel.addEventListener("click", (e) => { if (e.target.closest("[data-close]")) close(); else if (e.target.closest("[data-open]")) go(`/movie/${films[picked].id}`); });
      const flyTo = (slot) => { // move the wall so this film sits under a centred lens
        lensTo = [width / 2, height / 2];
        panTo = [lensTo[0] - (slot % columns + 0.5) * cellTo, lensTo[1] - (Math.floor(slot / columns) + 0.5) * cellTo * 1.5];
        const span = [columns * cellTo, rows * cellTo * 1.5];
        panTo = panTo.map((v, i) => v + Math.round((pan[i] - v) / span[i]) * span[i]);
        open(slot);
      };
      const zoom = (by) => { cellTo = Math.max(base() * 0.6, Math.min(90, cellTo * by)); wake(); };

      const pointers = new Map(); let travelled = 0, pinch = 0;
      const place = (e) => { const box = canvas.getBoundingClientRect(); return [e.clientX - box.left, e.clientY - box.top]; };
      canvas.addEventListener("pointerdown", (e) => { canvas.setPointerCapture(e.pointerId); pointers.set(e.pointerId, place(e)); if (pointers.size === 1) travelled = 0; pinch = 0; drift = false; });
      canvas.addEventListener("pointermove", (e) => {
        const at = place(e), was = pointers.get(e.pointerId);
        if (!was) { if (e.pointerType === "mouse" && picked < 0) { drift = false; lensTo = at; wake(); } return; }
        pointers.set(e.pointerId, at);
        const dx = at[0] - was[0], dy = at[1] - was[1]; travelled += Math.abs(dx) + Math.abs(dy);
        if (pointers.size === 1 && travelled > 5) { if (picked >= 0) close(); panTo = [panTo[0] + dx, panTo[1] + dy]; if (e.pointerType === "mouse") lensTo = at; wake(); }
        else if (pointers.size === 2) { const [a, b] = [...pointers.values()], gap = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(gap / pinch); pinch = gap; }
      });
      const lift = (e) => {
        const single = pointers.size === 1; pointers.delete(e.pointerId); pinch = 0;
        if (e.type !== "pointerup" || !single || travelled > 5) return;
        const at = place(e), slot = wrap(locate(...at));
        if (picked === slot) { go(`/movie/${films[slot].id}`); return; }
        lensTo = at; open(slot);
      };
      canvas.addEventListener("pointerup", lift); canvas.addEventListener("pointercancel", lift);
      canvas.addEventListener("wheel", (e) => { e.preventDefault(); drift = false; zoom(Math.exp(-Math.max(-120, Math.min(120, e.deltaY * (e.deltaMode ? 30 : 1))) * 0.002)); }, { passive: false });
      canvas.addEventListener("keydown", (e) => {
        const move = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1.5], ArrowDown: [0, -1.5] }[e.key];
        if (move) { if (picked >= 0) close(); panTo = [panTo[0] + move[0] * cellTo, panTo[1] + move[1] * cellTo]; wake(); }
        else if (e.key === "Enter") open(wrap(locate(...lens))); else if (e.key === "+" || e.key === "=") zoom(1.2); else if (e.key === "-") zoom(1 / 1.2); else return;
        e.preventDefault(); drift = false;
      });
      const escape = (e) => { if (e.key === "Escape" && !dialogOpen() && picked >= 0) close(); };
      addEventListener("keydown", escape);
      root.querySelectorAll("[data-zoom]").forEach((b) => b.addEventListener("click", () => zoom(Number(b.dataset.zoom))));
      $("#wall-genre").addEventListener("change", (e) => {
        genre = e.target.value;
        films.forEach((f, i) => { infoData[i * 4 + 1] = !genre || f.genres.includes(genre) ? 255 : 0; });
        sendInfo(); wake();
      });
      $("#wall-random").addEventListener("click", () => {
        const pool = films.map((_, i) => i).filter((i) => !genre || films[i].genres.includes(genre));
        flyTo(pool[Math.floor(Math.random() * pool.length)]);
      });

      const image = new Image();
      image.onload = () => { sheetImage = image; if (alive() && !gl.isContextLost()) { sendSheet(); wake(); } };
      image.onerror = () => toast("The posters could not be loaded");
      image.src = "/static/wall.jpg";
      canvas.addEventListener("webglcontextlost", (e) => e.preventDefault());
      canvas.addEventListener("webglcontextrestored", () => { places.forEach((p) => { if (p.slot >= 0) infoData[p.slot * 4] = 0; p.slot = -1; }); setup(); wake(); });
      const resize = new ResizeObserver(() => {
        width = canvas.clientWidth || 1; height = canvas.clientHeight || 1; ratio = Math.min(devicePixelRatio || 1, 2);
        canvas.width = width * ratio; canvas.height = height * ratio;
        if (!pan) { cell = cellTo = base(); lens = [width / 2, height / 2]; lensTo = [...lens]; pan = [width / 2 - columns * cell / 2, height / 2 - rows * cell * 0.75]; panTo = [...pan]; }
        wake();
      });
      resize.observe(canvas);
      const seen = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; wake(); });
      seen.observe(canvas);
      onLeave(() => { cancelAnimationFrame(handle); visible = false; resize.disconnect(); seen.disconnect(); removeEventListener("keydown", escape); gl.getExtension("WEBGL_lose_context")?.loseContext(); });
    },
  };
}
