"""Download Lospec swatches and extract palettes using the shared pipeline."""

from __future__ import annotations

import io
import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PIL import Image

from src.palette_extraction import extract_palette
from src.utils import save_palette_outputs


BASE_URL = "https://lospec.com/palette-list"


def _fetch(url: str) -> bytes:
    """Space requests and retry temporary network/server failures."""
    for attempt in range(3):
        time.sleep(0.5 if attempt == 0 else 2 ** attempt)
        try:
            request = Request(url, headers={"User-Agent": "ColorPaletteChanger/1.0"})
            with urlopen(request, timeout=30) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
    raise RuntimeError("Request retries exhausted")


def scrape_palettes(
    palette_size: int,
    *,
    limit: int | None = None,
    input_dir: Path = Path("inputs/palettes/lospec"),
    output_dir: Path = Path("palettes"),
) -> dict[str, int]:
    """Import all matching palettes (or the first limit), in Lospec default order.

    Slugs preserve Lospec names in filesystem-safe form, without the PNG's -1x
    suffix. Existing downloads and complete exports are retained on reruns.
    """
    if palette_size < 1 or (limit is not None and limit < 1):
        raise ValueError("Palette size and limit must be positive")
    stats = dict(selected=0, downloaded=0, extracted=0, skipped=0)
    seen: set[str] = set()
    page = 0
    while limit is None or stats["selected"] < limit:
        query = urlencode(dict(colorNumberFilterType="exact", colorNumber=palette_size,
                               page=page, tag="", sortingType="default"))
        data = json.loads(_fetch(f"{BASE_URL}/load?{query}"))
        entries = data.get("palettes")
        if not isinstance(entries, list):
            raise ValueError("Unexpected Lospec response: missing palettes list")
        if not entries:
            break
        new_entries = 0
        for entry in entries:
            slug = entry.get("slug", "")
            # Reject unsafe identifiers rather than silently creating collisions.
            if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
                raise ValueError(f"Invalid Lospec slug: {slug!r}")
            if slug.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}:
                filename = f"lospec-{slug}"
            else:
                filename = slug
            if slug in seen:
                continue
            seen.add(slug)
            new_entries += 1
            if entry.get("numberOfColors") != palette_size:
                raise ValueError(f"Lospec returned an unexpected palette size for {slug}")
            stats["selected"] += 1
            source = input_dir / f"{filename}.png"
            output = output_dir / f"{filename}.png"
            if not source.is_file():
                payload = _fetch(f"{BASE_URL}/{slug}-1x.png")
                with Image.open(io.BytesIO(payload)) as image:
                    if image.format != "PNG":
                        raise ValueError(f"Lospec did not return a PNG for {slug}")
                    image.verify()
                source.parent.mkdir(parents=True, exist_ok=True)
                temporary = source.with_suffix(".png.part")
                temporary.write_bytes(payload)
                temporary.replace(source)
                stats["downloaded"] += 1
            if output.is_file() and output.with_suffix(".json").is_file():
                stats["skipped"] += 1
            else:
                colors = extract_palette(source)
                save_palette_outputs(colors, colors[0], len(colors), output)
                stats["extracted"] += 1
            print(f"[{stats['selected']}] {filename}", flush=True)
            if limit is not None and stats["selected"] >= limit:
                break
        if not new_entries:
            raise ValueError("Lospec pagination repeated a page; stopping to avoid an endless loop")
        page += 1
    return stats
