from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image

from palette_extraction import extract_palette
from utils import load_palette_json


@pytest.fixture
def seaside():
    path = Path(__file__).resolve().parents[1] / "inputs/palettes/seaside_serenity.png"
    if not path.is_file():
        pytest.skip("Local seaside_serenity.png sample is not installed (inputs are ignored).")
    return path


def test_seaside_extracts_five_original_colors(seaside):
    colors = extract_palette(seaside)
    assert len(colors) == 5
    assert set(colors) == {"#b5b682", "#7c9885", "#28666e", "#fedc97", "#033f63"}
    assert extract_palette(seaside) == colors


def test_seaside_command_exports_compatible_palette(seaside, tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "extracted.png"
    subprocess.run([sys.executable, str(root / "palette_extraction.py"), seaside.name,
                    "-o", str(output)], cwd=root, check=True, capture_output=True)
    palette = load_palette_json(output.with_suffix(".json"))
    assert palette.palette_size == 5
    assert list(palette.colors) == extract_palette(seaside)
    with Image.open(output) as preview:
        assert preview.size == (600, 120)


def test_similar_colors_group_but_small_distinct_regions_remain(tmp_path):
    path = tmp_path / "colors.png"
    image = Image.new("RGB", (10, 1))
    image.putdata([(200, 20, 20)] * 6 + [(201, 21, 21)] * 3 + [(0, 0, 255)])
    image.save(path)
    assert extract_palette(path) == ["#c81414", "#0000ff"]


def test_transparent_pixels_are_ignored(tmp_path):
    path = tmp_path / "transparent.png"
    image = Image.new("RGBA", (2, 1))
    image.putdata([(255, 0, 0, 0), (0, 0, 255, 255)])
    image.save(path)
    assert extract_palette(path) == ["#0000ff"]
    Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(path)
    with pytest.raises(ValueError, match="visible pixel"):
        extract_palette(path)
