// The winter room behind the site. Blender rendered it once per light source (see art/), and this
// adds the images together live, so the fire, the TV and the tree lights each change on their own.

const VERTEX = "attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }";
// Positions are directions from the camera: 0,0 is straight ahead, and 1 is 45 degrees.
const FRAGMENT = `precision highp float;
uniform vec2 size, look, shift, flicker; uniform float time, fire, lights, mixTv, fov, frame;
uniform sampler2D tvA, tvB, base, fireA, fireB, tv, tree, depth, flames; uniform vec3 tvGlow;
const vec2 LOW = vec2(-1.05, -0.7), SPAN = vec2(1.7, 1.16875);
const float PIVOT = 0.23;

float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
vec3 light(sampler2D t, vec2 u, float top){ return pow(texture2D(t, u).rgb, vec3(2.2)) * top; }
vec3 flameFrame(vec2 u, float n){ n = mod(n, 64.0); vec2 c = vec2(mod(n, 8.0), 7.0 - floor(n / 8.0));
  return pow(texture2D(flames, (c + clamp(u, 0.01, 0.99)) / 8.0).rgb, vec3(2.2)); }
vec3 flame(vec2 u, float n){ if (u.x < 0.0 || u.x > 1.0 || u.y < 0.0 || u.y > 1.0) return vec3(0.0);
  return smoothstep(0.08, 0.24, u.y) * mix(flameFrame(u, floor(n)), flameFrame(u, floor(n) + 1.0), fract(n)); }

void main(){
  vec2 uv = ((gl_FragCoord.xy * 2.0 - size) / size.y - shift) / fov;
  // Move each point by how near it is, which gives the room its depth.
  vec2 at = uv, u; float near = 0.0;
  for (int i = 0; i < 5; i++) { u = clamp((at - LOW) / SPAN, 0.001, 0.999); near = texture2D(depth, u).r * 0.6; at = uv + look * (near - PIVOT); }
  u = clamp((at - LOW) / SPAN, 0.001, 0.999);

  vec3 still = light(base, u, 0.6), bulbs = light(tree, u, 3.0), shine = light(tv, u, 0.9);
  float twinkle = 0.8 + 0.35 * sin(time * 1.7 + hash(floor(at * 70.0)) * 40.0);
  bulbs *= mix(1.0, twinkle, smoothstep(0.4, 1.5, max(bulbs.r, bulbs.b)));
  vec3 color = still * 1.5 + (light(fireA, u, 2.5) * flicker.x + light(fireB, u, 2.5) * flicker.y) * fire * 1.7 + bulbs * lights;
  float screen = smoothstep(0.86, 0.95, texture2D(tv, u).g);
  color += shine * tvGlow * 1.5 * (1.0 - screen);

  // Snow falls behind the glass, which is the only bright blue part of the still image.
  if (at.x < -0.35 && at.x > -0.62 && at.y > -0.06 && at.y < 0.25) { float glass = smoothstep(0.02, 0.06, still.b);
    for (int i = 0; i < 3; i++) { float k = 34.0 + float(i) * 22.0; vec2 g = at * k + vec2(sin(time * 0.4 + float(i) * 2.0) * 0.6, time * (1.1 + float(i) * 0.4));
      vec2 c = floor(g), q = fract(g) - 0.5 - (vec2(hash(c), hash(c + 9.0)) - 0.5) * 0.6; color += glass * 0.55 * smoothstep(0.12, 0.02, length(q)); } }

  // Two sheets of simulated flames stand among the logs.
  vec2 hole = abs(at - vec2(0.0, -0.222)) - vec2(0.135, 0.090);
  float inside = smoothstep(0.002, -0.002, max(hole.x, hole.y)) * smoothstep(0.2235, 0.2215, near - 0.004);
  float open = smoothstep(0.002, -0.002, max(hole.x, hole.y));
  if (open > 0.0) {
    float tall = 0.72 + 0.30 * fire;
    vec2 a = (uv + look * (1.0 / 4.86 - PIVOT)) * 4.86, b = (uv + look * (1.0 / 4.70 - PIVOT)) * 4.70;
    vec3 back = flame(vec2(a.x / 1.12 + 0.5, (a.y + 1.33) / (0.84 * tall)), frame);
    vec3 fore = flame(vec2(0.5 - b.x / 0.86, (b.y + 1.33) / (0.60 * tall)), frame + 29.0);
    color += (back * 1.9 + fore * 0.9) * vec3(1.0, 0.86, 0.72) * open * mix(0.6, 1.0, inside);
    for (int i = 0; i < 2; i++) { vec2 g = vec2(a.x * 22.0 + sin(time * 1.3 + a.y * 9.0 + float(i) * 3.0) * 0.8, a.y * 12.0 - time * (2.0 + float(i))), c = floor(g);
      color += vec3(2.4, 0.7, 0.10) * open * smoothstep(-0.13, -0.24, at.y) * step(0.985 - fire * 0.02, hash(c + float(i) * 7.0)) * smoothstep(0.09, 0.02, length((fract(g) - 0.5) * vec2(1.0, 0.8))); }
  }

  color = 1.0 - exp(-color * 1.5);
  color = pow(color, vec3(1.0 / 2.2));
  if (screen > 0.0) { vec2 t = ((uv + look * (0.23171 - PIVOT)) - vec2(-0.2567, 0.0063)) / vec2(0.5134, 0.2887);
    color = mix(color, mix(texture2D(tvA, t).rgb, texture2D(tvB, t).rgb, mixTv) * 0.96 + color * 0.10, screen); }
  color += (hash(gl_FragCoord.xy + fract(time)) - 0.5) * 0.014;
  gl_FragColor = vec4(color, 1.0);
}`;
const IMAGES = ["base", "fireA", "fireB", "tv", "tree", "depth", "flames"];
const FILES = ["base.webp", "fire_a.webp", "fire_b.webp", "tv.webp", "lights.webp", "depth.png", "flames.webp"];

export function startRoom(canvas, { reduced }) {
  const gl = canvas.getContext("webgl", { alpha: false, antialias: false, powerPreference: "low-power" });
  if (!gl || gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS) < 9) return null;
  let pictures = null, sides = [[1, 1]];
  let uniforms, textures;
  const setup = () => {
    const prog = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source); gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) console.warn("Room shader:", gl.getShaderInfoLog(shader));
      gl.attachShader(prog, shader);
    }
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return false;
    gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const at = gl.getAttribLocation(prog, "p");
    gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
    uniforms = Object.fromEntries(["size", "look", "shift", "time", "fire", "lights", "mixTv", "fov", "tvA", "tvB", "tvGlow", "frame", "flicker", ...IMAGES].map((n) => [n, gl.getUniformLocation(prog, n)]));
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    textures = [0, 1].map((unit) => {
      const texture = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([24, 26, 48, 255]));
      for (const [key, value] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, key, value);
      return texture;
    });
    gl.uniform1i(uniforms.tvA, 0); gl.uniform1i(uniforms.tvB, 1);
    IMAGES.forEach((name, i) => {
      gl.activeTexture(gl.TEXTURE2 + i); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      for (const [key, value] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, key, value);
      gl.uniform1i(uniforms[name], 2 + i);
      if (pictures) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, pictures[i]);
    });
    return true;
  };
  if (!setup()) return null;

  const probe = document.createElement("canvas");
  probe.width = probe.height = 4;
  const pen = probe.getContext("2d", { willReadFrequently: true });
  let front = 0, mix = 0, glow = [0.1, 0.1, 0.2], glowTo = glow;
  let look = [0, 0], lookTo = [0, 0], fire = 1, fireTo = 1, lights = 1, lightsTo = 1;
  let scale = Math.min(1, 1920 / innerWidth), slow = 0, running = false, handle = 0, last = 0, clock = 20, view = { fov: 2.1, shift: [0, 0] }, current = null;

  const resize = () => {
    const wide = innerWidth > 860;
    // Leave room for text: beside the fireplace on wide screens, below it on phones.
    view = wide ? { fov: 2.4, shift: [Math.min(0.6, innerWidth / innerHeight * 0.36), 0] } : { fov: Math.min(1.75, innerWidth / innerHeight * 3.5), shift: [0, 0.2] };
    canvas.width = Math.max(2, innerWidth * scale); canvas.height = Math.max(2, innerHeight * scale);
    gl.viewport(0, 0, canvas.width, canvas.height);
    if (!running) draw();
  };
  const draw = () => {
    if (gl.isContextLost() || !pictures) return;
    const n = clock * 24 % 64, now = sides[Math.floor(n) % sides.length], next = sides[Math.ceil(n) % sides.length];
    gl.uniform1f(uniforms.frame, n); gl.uniform2f(uniforms.flicker, ...now.map((v, i) => 0.35 + 0.65 * (v + (next[i] - v) * (n % 1))));
    gl.uniform2f(uniforms.size, canvas.width, canvas.height); gl.uniform2f(uniforms.look, look[0] * 0.34, look[1] * 0.14); gl.uniform2f(uniforms.shift, ...view.shift);
    gl.uniform1f(uniforms.time, clock % 600); gl.uniform1f(uniforms.fire, fire); gl.uniform1f(uniforms.lights, lights);
    gl.uniform1f(uniforms.mixTv, mix); gl.uniform1f(uniforms.fov, view.fov); gl.uniform3f(uniforms.tvGlow, ...glow);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
  const ease = (from, to, k) => from + (to - from) * k;
  const settle = (k) => {
    look = look.map((v, i) => ease(v, lookTo[i], k)); fire = ease(fire, fireTo, k); lights = ease(lights, lightsTo, k);
    mix = ease(mix, front, Math.min(1, k * 2)); glow = glow.map((v, i) => ease(v, glowTo[i], k));
    fireTo = Math.max(1, fireTo - k * 0.03);
  };
  const frame = (now) => {
    handle = requestAnimationFrame(frame);
    const gap = now - last;
    if (gap < 31) return; // about 30 frames a second is plenty for a fire
    last = now;
    clock += Math.min(gap, 100) / 1000;
    settle(Math.min(1, gap / 260)); draw();
    // Lower the resolution on slow graphics chips.
    slow = gap > 48 && gap < 400 ? slow + 1 : Math.max(0, slow - 0.5);
    if (slow > 24 && scale > 0.28) { scale *= 0.75; slow = 0; resize(); }
  };
  const still = () => { for (let i = 0; i < 40; i++) settle(0.3); draw(); };

  /* Which part of the room is at this point of the window? */
  const hit = (x, y) => {
    const u = ((x * 2 - innerWidth) / innerHeight - view.shift[0]) / view.fov, v = ((innerHeight - y * 2) / innerHeight - view.shift[1]) / view.fov;
    if (Math.abs(u) < 0.262 && v > 0 && v < 0.3) return "tv";
    if (Math.abs(u) < 0.14 && v > -0.32 && v < -0.13) return "fire";
    if (u > 0.37 && v > -0.35 && v < 0.27) return "lights";
    return null;
  };

  addEventListener("resize", resize);
  addEventListener("pointermove", (e) => { if (e.pointerType === "mouse" && !reduced()) lookTo = [e.clientX / innerWidth * 2 - 1, 1 - e.clientY / innerHeight * 2]; }, { passive: true });
  canvas.addEventListener("webglcontextlost", (e) => e.preventDefault());
  canvas.addEventListener("webglcontextrestored", () => { if (setup()) { resize(); if (current) api.show(current); } });

  const api = {
    hit,
    run(on) {
      const go = on && !document.hidden && !reduced();
      if (go && !running) { running = true; last = performance.now(); handle = requestAnimationFrame(frame); }
      else if (!go && running) { running = false; cancelAnimationFrame(handle); }
      if (on && reduced()) still();
    },
    show(source) { // an image or canvas for the TV
      current = source; front = 1 - front;
      gl.activeTexture(gl.TEXTURE0 + front); gl.bindTexture(gl.TEXTURE_2D, textures[front]);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
      pen.drawImage(source, 0, 0, 4, 4);
      const data = pen.getImageData(0, 0, 4, 4).data;
      glowTo = [0, 1, 2].map((c) => { let sum = 0; for (let i = c; i < 64; i += 4) sum += data[i]; return sum / 16 / 255; });
      if (!running) still();
    },
    stoke() { fireTo = 2; if (!running) still(); },
    toggleLights() { lightsTo = lightsTo ? 0 : 1; if (!running) still(); return Boolean(lightsTo); },
  };
  resize();
  const load = (file) => new Promise((done, fail) => { const img = new Image(); img.onload = () => done(img); img.onerror = fail; img.src = `/static/room/${file}`; });
  Promise.all([fetch("/static/room/flames.json").then((r) => r.json()), ...FILES.map(load)]).then(([light, ...images]) => {
    sides = light; pictures = images;
    if (!gl.isContextLost()) images.forEach((img, i) => { gl.activeTexture(gl.TEXTURE2 + i); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img); });
    canvas.classList.add("lit");
    if (!running) still();
  }).catch(() => console.warn("The fireplace room could not be loaded"));
  return api;
}
