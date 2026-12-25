"""Convert the EXR renders in a folder to NumPy files. Run: blender -b --python art/exr_to_npy.py -- FOLDER"""
import pathlib
import sys

import bpy
import numpy as np

for path in pathlib.Path(sys.argv[-1]).glob("*.exr"):
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = "Non-Color"
    w, h = image.size
    data = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(data)
    np.save(path.with_suffix(".npy"), data.reshape(h, w, 4)[::-1, :, :3])
