"""Extract distinct image colors and export a reusable palette."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from src.oklab import rgb_array_to_oklab


# Euclidean OKlab distance: increase to group more colors, decrease for detail.
COLOR_DISTANCE_THRESHOLD = 0.0005


def extract_palette(image_path: str | Path) -> list[str]:
    """Return actual image colors, most frequent first, separated by the threshold.

    Fully transparent pixels are ignored. Other pixels use their stored RGB.
    Equal frequencies are resolved by RGB order, making extraction deterministic.
    No resizing or fixed color count is used; small distinct regions are retained.
    """
    with Image.open(image_path) as image:
        pixels = np.asarray(image.convert("RGBA")).reshape(-1, 4)
    visible = pixels[pixels[:, 3] > 0, :3]
    if not len(visible):
        raise ValueError("Image must contain at least one visible pixel.")

    colors, counts = np.unique(visible, axis=0, return_counts=True)
    order = np.argsort(-counts, kind="stable")
    colors = colors[order]
    points = rgb_array_to_oklab(colors[np.newaxis, :, :] / 255.0)[0]
    remaining = np.ones(len(colors), dtype=bool)
    palette = []
    for index, color in enumerate(colors):
        if not remaining[index]:
            continue
        palette.append("#{:02x}{:02x}{:02x}".format(*color))
        distances_squared = np.sum((points - points[index]) ** 2, axis=1)
        remaining &= distances_squared > COLOR_DISTANCE_THRESHOLD ** 2
    return palette
