import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from src.image_processing import OKlabClustersImageMapping
from main import build_parser, default_mapped_output_path, generate_palette_command, map_command
from src.palette import Pallette
from src.utils import load_palette_json


def test_augmentation_cli_exports_palette_without_changing_source(tmp_path):
    source = tmp_path / "source.json"
    original = '{"colors": ["#336699", "#aabbcc"], "palette_size": 2}'
    source.write_text(original, encoding="utf-8")
    subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parents[1] / "main.py"),
         "--palette-augmentation", "--palette", str(source), "-f", "3",
         "-L", "0", "-a", "0", "-b", "0"],
        cwd=tmp_path, check=True, capture_output=True,
    )
    output = tmp_path / "palettes" / "source--augmented-3.png"
    palette = load_palette_json(output.with_suffix(".json"))
    assert list(palette.colors) == ["#336699"] * 3 + ["#aabbcc"] * 3
    assert palette.palette_size == 6
    with Image.open(output) as image:
        assert image.size == (720, 120)
    assert source.read_text(encoding="utf-8") == original


def test_augmentation_cli_distinguishes_omitted_steps_from_zero(tmp_path, monkeypatch):
    from main import augment_palette_command

    source = tmp_path / "source.json"
    source.write_text('{"colors": ["#336699"], "palette_size": 1}', encoding="utf-8")
    output = tmp_path / "augmented.png"
    monkeypatch.setattr("src.palette_generation.random.uniform", lambda low, high: high)
    parser = build_parser()
    args = parser.parse_args([
        "--palette_augmentation", "--palette", str(source), "-f", "3",
        "-L", "0", "-o", str(output),
    ])
    augment_palette_command(args, parser)
    data = json.loads(output.with_suffix(".json").read_text(encoding="utf-8"))
    assert data["step_values"] == {"lightness": 0, "a": 0.075, "b": 0.075}
    assert data["colors"][1] == "#336699"
    assert len(set(data["colors"])) == 3


def test_generate_palette_cli_inputs() -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "--generate-palette",
            "-c",
            "#336699",
            "-L",
            "0.0",
            "-a",
            "-0.1",
            "-b",
            "0.05",
            "-p",
            "7",
        ]
    )

    assert args.generate_palette is True
    assert args.map is False
    assert args.color == "#336699"
    assert args.lightness_step == 0.0
    assert args.green_red_step == -0.1
    assert args.blue_yellow_step == 0.05
    assert args.palette_size == 7
    assert args.image_mapping == "grayscaled"
    assert args.mode == "analogous"


def test_invalid_generation_mode_is_rejected() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--generate-palette", "--mode", "unknown"])


def test_complementary_cli_writes_loadable_palette(tmp_path) -> None:
    parser = build_parser()
    output = tmp_path / "complementary.png"
    args = parser.parse_args([
        "--generate-palette", "--mode", "complementary",
        "-c", "#336699", "-p", "4", "-o", str(output),
    ])
    generate_palette_command(args, parser)

    palette = load_palette_json(output.with_suffix(".json"))
    assert palette.palette_size == 4
    assert len(set(palette.colors)) > 1
    with Image.open(output) as preview:
        assert preview.size == (480, 120)


def test_map_image_mapping_cli_inputs() -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "--map",
            "--input-image",
            "input.png",
            "--palette",
            "palette.json",
            "--image-mapping=oklab-clusters",
        ]
    )

    assert args.image_mapping == "oklab-clusters"


def test_help_lists_image_mapping_option(capsys) -> None:
    parser = build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["--help"])

    help_text = capsys.readouterr().out
    assert "--image-mapping" in help_text
    assert "--lightness-step" in help_text
    assert "grayscaled" in help_text
    assert "oklab-clusters" in help_text
    assert "outputs/{input_image}--{palette}--{image_mapping}.png" in help_text


def test_default_mapped_output_path_uses_input_palette_and_mapping_stems() -> None:
    output_path = default_mapped_output_path(
        input_image=Path("images/lenna.png"),
        palette=Path("palettes/warm.json"),
        image_mapping="oklab-clusters",
    )

    assert output_path == Path("outputs/lenna--warm--oklab-clusters.png")


def test_generate_palette_command_writes_png_and_json(tmp_path) -> None:
    parser = build_parser()
    output = tmp_path / "palette.png"
    args = parser.parse_args(
        [
            "--generate-palette",
            "-c",
            "#336699",
            "-L",
            "0.0",
            "-p",
            "5",
            "-o",
            str(output),
        ]
    )

    generate_palette_command(args, parser)

    json_path = tmp_path / "palette.json"
    assert output.is_file()
    assert json_path.is_file()
    metadata = json.loads(json_path.read_text(encoding="utf-8"))
    assert metadata["seed"] == "#336699"
    assert metadata["color_space"] == "OKlab"
    assert metadata["palette_size"] == 5
    assert len(metadata["colors"]) == 5


def test_generate_palette_command_writes_signed_steps_to_json(tmp_path) -> None:
    parser = build_parser()
    output = tmp_path / "palette.png"
    args = parser.parse_args(
        [
            "--generate-palette",
            "-c",
            "#336699",
            "-L",
            "0.0",
            "-a",
            "-0.1",
            "-b",
            "0.05",
            "-p",
            "5",
            "-o",
            str(output),
        ]
    )

    generate_palette_command(args, parser)

    metadata = json.loads((tmp_path / "palette.json").read_text(encoding="utf-8"))
    assert metadata["color_space"] == "OKlab"
    assert metadata["step_values"] == {"lightness": 0.0, "a": -0.1, "b": 0.05}
    assert len(metadata["colors"]) == 5


def test_load_palette_json_returns_pallette(tmp_path) -> None:
    palette_path = tmp_path / "palette.json"
    palette_path.write_text(
        json.dumps({"colors": ["#000000", "#ffffff"], "palette_size": 2}),
        encoding="utf-8",
    )

    palette = load_palette_json(palette_path)

    assert palette == Pallette(palette_size=2, colors=("#000000", "#ffffff"))


def test_map_requires_existing_palette(tmp_path) -> None:
    parser = build_parser()
    image_path = tmp_path / "input.png"
    Image.new("RGB", (2, 2), (128, 128, 128)).save(image_path)
    args = parser.parse_args(
        [
            "--map",
            "--input-image",
            str(image_path),
            "--palette",
            str(tmp_path / "missing.json"),
        ]
    )

    with pytest.raises(SystemExit):
        map_command(args, parser)


def test_map_rejects_palette_size_that_does_not_match_colors(tmp_path) -> None:
    parser = build_parser()
    image_path = tmp_path / "input.png"
    palette_path = tmp_path / "palette.json"
    Image.new("RGB", (2, 2), (128, 128, 128)).save(image_path)
    palette_path.write_text(
        json.dumps(
            {
                "colors": ["#000000", "#ffffff"],
                "seed": "#336699",
                "step_values": {"lightness": 0.0, "a": 0.0, "b": 0.1},
                "palette_size": 3,
            }
        ),
        encoding="utf-8",
    )
    args = parser.parse_args(
        [
            "--map",
            "--input-image",
            str(image_path),
            "--palette",
            str(palette_path),
        ]
    )

    with pytest.raises(SystemExit):
        map_command(args, parser)


@pytest.mark.parametrize("relative_input", [False, True])
def test_map_command_writes_output_image(tmp_path, monkeypatch, relative_input) -> None:
    monkeypatch.chdir(tmp_path)
    parser = build_parser()
    (tmp_path / "inputs" / "images").mkdir(parents=True)
    image_path = tmp_path / "inputs" / "images" / "input.png"
    palette_path = tmp_path / "palette.json"
    output_path = tmp_path / "mapped.png"
    Image.new("RGB", (2, 2), (128, 128, 128)).save(image_path)
    palette_path.write_text(
        json.dumps(
            {
                "colors": ["#000000", "#808080", "#ffffff"],
                "seed": "#336699",
                "step_values": {"lightness": 0.0, "a": 0.0, "b": 0.1},
                "palette_size": 3,
            }
        ),
        encoding="utf-8",
    )
    args = parser.parse_args(
        [
            "--map",
            "--input-image",
            image_path.name if relative_input else str(image_path),
            "--palette",
            str(palette_path),
            "-o",
            str(output_path),
        ]
    )

    map_command(args, parser)

    assert output_path.is_file()


def test_map_command_uses_selected_image_mapping(tmp_path, monkeypatch) -> None:
    parser = build_parser()
    image_path = tmp_path / "input.png"
    palette_path = tmp_path / "palette.json"
    output_path = tmp_path / "mapped.png"
    Image.new("RGB", (2, 2), (128, 128, 128)).save(image_path)
    palette_path.write_text(
        json.dumps(
            {
                "colors": ["#000000", "#808080", "#ffffff"],
                "seed": "#336699",
                "step_values": {"lightness": 0.0, "a": 0.0, "b": 0.1},
                "palette_size": 3,
            }
        ),
        encoding="utf-8",
    )
    args = parser.parse_args(
        [
            "--map",
            "--input-image",
            str(image_path),
            "--palette",
            str(palette_path),
            "--image-mapping=oklab-clusters",
            "-o",
            str(output_path),
        ]
    )
    captured = {}

    def fake_map_image_with_palette(**kwargs):
        captured.update(kwargs)
        return output_path

    monkeypatch.setattr("main.map_image_with_palette", fake_map_image_with_palette)

    map_command(args, parser)

    assert isinstance(captured["image_mapping"], OKlabClustersImageMapping)
    assert captured["palette"] == Pallette(
        palette_size=3,
        colors=("#000000", "#808080", "#ffffff"),
    )
    assert captured["palette_json_path"] == palette_path
    assert "palette_size" not in captured
