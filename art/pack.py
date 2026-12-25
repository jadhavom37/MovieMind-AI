"""Pack the renders into web/room/. Run: python art/pack.py ROOM_FOLDER FIRE_FOLDER

ROOM_FOLDER holds the .npy files from exr_to_npy.py, FIRE_FOLDER the frames from fire.py.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

room, fire = Path(sys.argv[1]), Path(sys.argv[2])
out = Path(__file__).resolve().parent.parent / "web" / "room"
out.mkdir(exist_ok=True)
LOOP, FADE = 64, 24
# The brightest value kept in each image. The screen of the TV must end up pure white: the site uses it as a mask.
LIMIT = {"base": 0.6, "fire_a": 2.5, "fire_b": 2.5, "tv": 0.9, "lights": 3.0}


def encode(linear):
    return Image.fromarray((np.clip(linear, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype("uint8"))


def bloom(linear, limit, strength):
    """Bright things glow a little, as they do in a camera."""
    bright = encode(np.clip(linear - 0.35 * limit, 0, None) / limit)
    size = bright.width / 2304
    total = 0
    for radius, weight in ((6, 0.5), (22, 0.3), (70, 0.2)):
        total = total + (np.asarray(bright.filter(ImageFilter.GaussianBlur(radius * size)), np.float32) / 255) ** 2.2 * weight
    return linear + total * limit * strength


depth_map = np.load(room / "depth.npy")[..., 0]
rows, columns = np.load(room / "base.npy").shape[:2]
near = np.asarray(Image.fromarray(depth_map).resize((columns, rows), Image.BILINEAR))
x = -1.05 + (np.arange(columns) + 0.5) / columns * 1.7
y = 0.46875 - (np.arange(rows) + 0.5) / rows * 1.16875
# The firebox is far brighter than the room, so it gets its own exposure and the flames stay visible.
firebox = (np.abs(x)[None] < 0.139) & (y[:, None] > -0.325) & (y[:, None] < -0.13) & (near < 0.2262)
firebox = np.asarray(Image.fromarray((firebox * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(columns / 1500)), np.float32)[..., None] / 255

for name, limit in LIMIT.items():
    image = np.load(room / f"{name}.npy")
    if name.startswith("fire"):
        inside = image * 0.04
        inside = inside / (1 + inside.max(axis=2, keepdims=True) / 0.09)  # hold back the hottest spots
        image = image * (1 - firebox) + inside * firebox
    if name == "lights":
        image = bloom(np.minimum(image, 6), limit, 0.5)
    encode(image / limit).save(out / f"{name}.webp", quality=86, method=6)

inverse = np.load(room / "depth.npy")[..., 0] / 0.6
depth = Image.fromarray((np.clip(inverse, 0, 1) * 255 + 0.5).astype("uint8"))
# Widen near things slightly so their edges move with them, not with the wall behind.
depth.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2)).save(out / "depth.png", optimize=True)

frames = [np.asarray(Image.open(p).convert("RGB"), np.float32) / 255 for p in sorted(fire.glob("fire_*.png"))[: LOOP + FADE]]
frames = [np.clip((f**2.2), 0, 1) for f in frames]
loop = [frames[i] if i >= FADE else frames[i] * (i / FADE) + frames[LOOP + i] * (1 - i / FADE) for i in range(LOOP)]
h, w = loop[0].shape[:2]
sheet = np.zeros((h * 8, w * 8, 3), np.float32)
for i, frame in enumerate(loop):
    sheet[i // 8 * h : (i // 8 + 1) * h, i % 8 * w : (i % 8 + 1) * w] = frame
encode(sheet).save(out / "flames.webp", quality=84, method=6)
sides = np.array([[f[:, : w // 2].mean(), f[:, w // 2 :].mean()] for f in loop])
sides = sides / sides.mean()
(out / "flames.json").write_text(json.dumps([[round(float(a), 3), round(float(b), 3)] for a, b in sides], separators=(",", ":")))
print({p.name: p.stat().st_size // 1024 for p in sorted(out.iterdir())}, "flicker", sides.min().round(2), sides.max().round(2))
