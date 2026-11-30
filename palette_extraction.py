"""Extract distinct image colors and export a reusable palette."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from oklab import rgb_array_to_oklab
from utils import save_palette_outputs


# Euclidean OKlab distance: increase to group more colors, decrease for detail.
COLOR_DISTANCE_THRESHOLD = 0.005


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_image", type=Path,
                        help="Filename under inputs/palettes/, or an absolute path.")
    parser.add_argument("-o", "--output", type=Path,
                        help="Output PNG path (default: palettes/{input_stem}.png).")
    args = parser.parse_args()
    source = Path("inputs/palettes") / args.input_image
    output = args.output or Path("palettes") / f"{source.stem}.png"
    try:
        palette = extract_palette(source)
        png, metadata = save_palette_outputs(palette, palette[0], len(palette), output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Extracted {len(palette)} colors. Saved to {png} and {metadata}")


if __name__ == "__main__":
    main()
