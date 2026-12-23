// Illustrated posters, drawn from a film's genre and id. The same film always gets the same poster.

export const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

function random(seed) {
  let state = (seed * 2654435761) >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), state | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const range = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join("");
const circle = (x, y, r, fill, extra = "") => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${extra}/>`;
const path = (d, fill, extra = "") => `<path d="${d}" fill="${fill}" ${extra}/>`;
const ring = (x, y, r, color, width) => circle(x, y, r, "none", `stroke="${color}" stroke-width="${width}"`);

// Every scene draws on a 200 x 300 canvas and leaves the bottom third calm for the title.
const scenes = {
  "Science Fiction": {
    colors: [["#101a4d", "#3c5be0", "#ff9d6c", "#dfe8ff"], ["#0a2f3f", "#1d8a99", "#ffcf70", "#e2fbff"], ["#2b1055", "#7a3fe0", "#ff7eb6", "#f3e8ff"]],
    draw: (r, [, a, b, light]) =>
      range(26, () => circle(r() * 200, r() * 190, 0.5 + r(), light)) +
      circle(70 + r() * 60, 105, 52, a) + circle(82 + r() * 40, 92, 34, b, 'opacity=".85"') +
      `<ellipse cx="100" cy="108" rx="92" ry="17" fill="none" stroke="${light}" stroke-width="3" transform="rotate(${-25 + r() * 50} 100 108)"/>`,
  },
  Horror: {
    colors: [["#190a14", "#5e1027", "#e33a3a", "#ffd9c9"], ["#0d1a17", "#1f4a3d", "#c4e86b", "#efffd0"]],
    draw: (r, [bg, a, b]) =>
      path("M0 0H200V210H0Z", a) + circle(60 + r() * 80, 80, 40, b) +
      range(7, (i) => { const x = i * 32 + r() * 12 - 6, top = 60 + r() * 70; return path(`M${x} 220L${x + 5} ${top}L${x + 11} 220ZM${x + 5} ${top + 45}L${x + 24} ${top + 22}L${x + 8} ${top + 58}ZM${x + 6} ${top + 70}L${x - 14} ${top + 48}L${x + 3} ${top + 84}Z`, bg); }),
  },
  Romance: {
    colors: [["#7a1f4b", "#ff8fa8", "#ffd0a8", "#fff0ea"], ["#3d2a6b", "#ff9eb5", "#9fc2ff", "#f7efff"]],
    draw: (r, [, a, b, light]) => {
      const y = 95 + r() * 20;
      return circle(74, y, 48, a) + circle(126, y, 48, b, 'opacity=".85"') + circle(100, y, 6, light) +
        range(3, (i) => ring(100, y, 70 + i * 16, light, 1));
    },
  },
  Action: {
    colors: [["#7c1f0d", "#ff5a1f", "#ffc83d", "#fff3d6"], ["#14213d", "#e5383b", "#ffb703", "#ffffff"]],
    draw: (r, [, a, b, light]) => {
      const x = 60 + r() * 80, y = 85 + r() * 30;
      return range(12, (i) => { const t = (i / 12) * 6.283 + r() * 0.2; return path(`M${x} ${y}L${x + 260 * Math.cos(t)} ${y + 260 * Math.sin(t)}L${x + 260 * Math.cos(t + 0.24)} ${y + 260 * Math.sin(t + 0.24)}Z`, a); }) +
        circle(x, y, 34, b) + circle(x, y, 17, light);
    },
  },
  Adventure: {
    colors: [["#134a5a", "#f08a4b", "#ffd98a", "#fff5dc"], ["#274690", "#576ca8", "#ffb997", "#fdf0e6"]],
    draw: (r, [bg, a, b, light]) =>
      path("M0 0H200V220H0Z", b) + circle(50 + r() * 100, 70, 26, light) +
      path(`M0 170L${40 + r() * 30} 90L100 160L${140 + r() * 25} 75L200 165V300H0Z`, a) +
      path(`M0 200L${60 + r() * 30} 140L130 195L200 150V300H0Z`, bg),
  },
  Comedy: {
    colors: [["#0b5d6b", "#ffd23f", "#ff6f59", "#ffffff"], ["#8c2f8f", "#ffe066", "#4cc9f0", "#ffffff"], ["#c8412f", "#ffe8a3", "#2ec4b6", "#ffffff"]],
    draw: (r, [, a, b, light]) =>
      range(14, () => { const x = r() * 200, y = r() * 200; return `<rect x="${x}" y="${y}" width="14" height="6" rx="3" fill="${r() > 0.5 ? b : light}" transform="rotate(${r() * 180} ${x} ${y})"/>`; }) +
      circle(100, 100, 56, a) + path("M66 104H134A34 34 0 0 1 66 104Z", b) +
      path(`M70 84q10 -14 20 0M110 84q10 -14 20 0`, "none", 'stroke="#1d1836" stroke-width="5" stroke-linecap="round"'),
  },
  Animation: {
    colors: [["#1b6ca8", "#ffd166", "#ef476f", "#eafff7"], ["#5a3fc0", "#7ae582", "#ffb3c6", "#ffffff"]],
    draw: (r, [, a, b, light]) =>
      circle(150, 60, 24, a) + range(3, (i) => circle(24 + i * 22 + r() * 8, 56 + (i % 2) * 8, 18, light)) +
      circle(40 + r() * 20, 235, 95, b) + circle(165, 250, 90, a) + circle(100, 270, 80, light, 'opacity=".35"'),
  },
  Thriller: {
    colors: [["#1d2430", "#e8c547", "#5c80bc", "#f7f5e6"], ["#26151f", "#ff6b35", "#8a5a83", "#ffe9dc"]],
    draw: (r, [bg, a, b, light]) => {
      const x = 80 + r() * 40;
      return range(6, (i) => ring(x + i * 3, 100, 92 - i * 14, i % 2 ? b : a, 6)) + path(`M${x - 40} 100Q${x + 15} 55 ${x + 70} 100Q${x + 15} 145 ${x - 40} 100Z`, light) + circle(x + 15, 100, 17, bg);
    },
  },
  Crime: {
    colors: [["#20242e", "#d1495b", "#edae49", "#f5efe0"], ["#132a2e", "#d98e04", "#4f7f86", "#f2e9d8"]],
    draw: (r, [bg, a, b, light]) =>
      path("M0 0H200V210H0Z", b) + circle(60 + r() * 80, 90, 44, light) +
      range(9, (i) => `<rect y="${i * 24}" width="200" height="${8 + r() * 6}" fill="${bg}"/>`) +
      path("M0 210L200 185V215H0Z", a),
  },
  Drama: {
    colors: [["#3a2e52", "#c97b84", "#f2c6a0", "#fff4e8"], ["#24485a", "#d0a98f", "#8fb8c4", "#f4f1ea"], ["#5a2a2a", "#d9a05b", "#a8c0a8", "#fff6e5"]],
    draw: (r, [bg, a, b, light]) => {
      const x = 45 + r() * 30;
      return path("M0 0H200V215H0Z", a) + `<rect x="${x}" y="35" width="86" height="135" fill="${light}"/>` +
        circle(x + 28 + r() * 30, 82, 19, b) + path(`M${x} 128Q${x + 40} 100 ${x + 86} 132V170H${x}Z`, b) +
        `<path d="M${x + 43} 35V170M${x} 100H${x + 86}" stroke="${bg}" stroke-width="5"/>` +
        path(`M${x} 170H${x + 86}L${x + 120} 215H${x + 18}Z`, light, 'opacity=".35"');
    },
  },
  Fantasy: {
    colors: [["#1e3d59", "#7fb7be", "#ffc13b", "#f5f0e1"], ["#43235c", "#b784d9", "#ffd97d", "#fdf4ff"]],
    draw: (r, [bg, a, b, light]) =>
      circle(100, 95, 80, a) + circle(100, 95, 58, light) +
      path(`M50 215V130L62 100L74 130V150H88V95L100 ${50 + r() * 12}L112 95V150H126V125L138 98L150 125V215Z`, bg) +
      range(6, () => circle(r() * 200, r() * 80, 2 + r() * 2, b)) + circle(100, 118, 5, b),
  },
  Documentary: {
    colors: [["#264653", "#2a9d8f", "#e9c46a", "#f7f3e3"]],
    draw: (r, [, a, b, light]) =>
      circle(100, 100, 68, a) + range(4, (i) => `<ellipse cx="100" cy="100" rx="${15 + i * 18}" ry="68" fill="none" stroke="${light}" stroke-width="2"/>`) +
      `<path d="M32 100H168M42 66H158M42 134H158" stroke="${light}" stroke-width="2"/>` + circle(70 + r() * 60, 75 + r() * 50, 9, b),
  },
};
Object.assign(scenes, {
  Family: scenes.Animation, Mystery: scenes.Thriller, War: scenes.Action,
  Western: scenes.Adventure, Music: scenes.Comedy, History: scenes.Drama,
});
// The most telling genre wins, so a "Drama, Science Fiction" film gets a planet.
const order = ["Animation", "Horror", "Science Fiction", "Fantasy", "Western", "War", "Romance", "Documentary", "Crime", "Mystery", "Adventure", "Action", "Comedy", "Music", "Family", "Thriller", "History", "Drama"];

/* WCAG relative luminance of an HSL colour (saturation and lightness 0-1). */
function luminance(hue, sat, light) {
  const channel = (n) => {
    const k = (n + hue / 30) % 12;
    const c = light - sat * Math.min(light, 1 - light) * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(8) + 0.0722 * channel(4);
}

/* Turns a hex colour around the colour wheel. Grounds are darkened until white text reads on them. */
function shift(hex, degrees, ground) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const max = Math.max(r, g, b), min = Math.min(r, g, b), span = max - min;
  let light = (max + min) / 2;
  const base = !span ? 0 : max === r ? ((g - b) / span) % 6 : max === g ? (b - r) / span + 2 : (r - g) / span + 4;
  const sat = span ? span / (1 - Math.abs(2 * light - 1)) : 0;
  const hue = (base * 60 + degrees + 720) % 360;
  while (ground && luminance(hue, sat, light) > 0.1) light -= 0.02;
  return `hsl(${hue.toFixed(0)} ${(sat * 100).toFixed(0)}% ${(light * 100).toFixed(0)}%)`;
}

function design(movie) {
  const r = random(movie.id);
  const known = order.filter((genre) => movie.genres.includes(genre));
  // Usually the most telling genre, sometimes the second, so one genre doesn't fill a whole shelf.
  const scene = scenes[(known[1] && r() < 0.4 ? known[1] : known[0]) || "Drama"];
  const turn = (r() - 0.5) * 110;
  const colors = scene.colors[Math.floor(r() * scene.colors.length)].map((hex, i) => shift(hex, turn, i === 0));
  return { r, scene, colors, flip: r() < 0.5, zoom: 1 + r() * 0.35 };
}

export const palette = (movie) => design(movie).colors;

export function poster(movie, extra = "") {
  const { r, scene, colors, flip, zoom } = design(movie);
  const longest = Math.max(...movie.title.split(/\s+/).map((word) => word.length));
  const size = Math.min(17, 170 / Math.max(longest, 7), 62 / Math.sqrt(movie.title.length));
  return `<div class="poster ${extra}" data-poster="${movie.id}" style="--bg:${colors[0]};--fg:${colors[3]};--size:${size.toFixed(1)}cqw">
    <svg viewBox="0 0 200 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><g transform="translate(100 100) scale(${flip ? -zoom : zoom} ${zoom}) translate(-100 -100)">${scene.draw(r, colors)}</g>${path("M0 212H200V300H0Z", colors[0])}</svg>
    <span aria-hidden="true">${esc(movie.title)}</span></div>`;
}
