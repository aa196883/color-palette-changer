import io
import json
import sys
from urllib.parse import parse_qs, urlparse

import pytest
from PIL import Image

import main
from src import palette_scraping as scraping
from src.utils import load_palette_json


def test_cli_pagination_exports_and_resumes(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    requests = []
    buffer = io.BytesIO()
    image = Image.new("RGB", (2, 1))
    image.putdata([(0, 0, 0), (255, 255, 255)])
    image.save(buffer, format="PNG")

    def fetch(url):
        requests.append(url)
        if "/load?" in url:
            query = parse_qs(urlparse(url).query)
            assert query["colorNumberFilterType"] == ["exact"]
            assert query["colorNumber"] == ["2"]
            assert query["sortingType"] == ["default"]
            page = int(query["page"][0])
            entries = [{"slug": ["nice-palette", "another-palette"][page],
                        "numberOfColors": 2}] if page < 2 else []
            return json.dumps({"palettes": entries}).encode()
        return buffer.getvalue()

    monkeypatch.setattr(scraping, "_fetch", fetch)
    monkeypatch.setattr(sys, "argv", ["main.py", "--scrape-palettes", "-p", "2"])
    main.main()
    output = tmp_path / "palettes/nice-palette.json"
    assert load_palette_json(output).palette_size == 2
    assert (tmp_path / "inputs/palettes/lospec/nice-palette.png").is_file()
    assert len(list((tmp_path / "palettes").glob("*.json"))) == 2
    before = output.stat().st_mtime_ns
    requests.clear()
    # Missing exports are rebuilt without downloading the PNG again.
    (tmp_path / "palettes/another-palette.json").unlink()
    main.main()
    assert all("/load?" in url for url in requests)
    assert output.stat().st_mtime_ns == before
    assert (tmp_path / "palettes/another-palette.json").is_file()
    requests.clear()
    monkeypatch.setattr(sys, "argv", ["main.py", "--scrape-palettes", "-p", "2", "--limit", "1"])
    main.main()
    assert len(requests) == 1


def test_rejects_unsafe_slug_and_invalid_png(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    entry = {"slug": "../escape", "numberOfColors": 2}
    monkeypatch.setattr(scraping, "_fetch", lambda url:
                        json.dumps({"palettes": [entry]}).encode() if "/load?" in url else b"not PNG")
    with pytest.raises(ValueError, match="slug"):
        scraping.scrape_palettes(2)
    entry["slug"] = "valid-name"
    with pytest.raises(OSError):
        scraping.scrape_palettes(2)
    assert not list(tmp_path.rglob("*.png"))


def test_cli_requires_explicit_size(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py", "--scrape-palettes"])
    with pytest.raises(SystemExit) as error:
        main.main()
    assert error.value.code == 2
