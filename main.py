"""Command-line interface for palette generation and image mapping."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.image_processing import DEFAULT_IMAGE_MAPPING_NAME, create_image_mapping, image_mapping_names, map_image_with_palette
from src.palette_generation import augment_palette, generate_palette, generate_random_hex_color, normalize_hex_color
from src.palette_extraction import extract_palette
from src.palette_scraping import scrape_palettes
from src.utils import load_palette_json, save_palette_outputs


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("value must be at least 1")
    return parsed


class StepArgumentAction(argparse.Action):
    """Keep the legacy zero defaults while recording explicit step options."""

    def __call__(self, parser, namespace, values, option_string=None):
        setattr(namespace, self.dest, values)
        provided = getattr(namespace, "_provided_steps", set())
        provided.add(self.dest)
        setattr(namespace, "_provided_steps", provided)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate palettes and map input images to generated palettes.",
        allow_abbrev=False,
        epilog=(
            "Examples:\n"
            "  .venv/bin/python main.py --generate-palette -c '#336699' -L 0.0 -a 0.1 -b 0.0 -p 10 -o palettes/test.png\n"
            "  .venv/bin/python main.py --map --input-image lenna.png --palette palettes/test.json --image-mapping=oklab-clusters -o outputs/lenna.png"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--generate-palette",
        action="store_true",
        help="Generate a color palette PNG preview and same-name JSON metadata.",
    )
    mode.add_argument(
        "--map",
        action="store_true",
        help="Map an input image to a palette JSON using the default posterisation technique.",
    )

    mode.add_argument("--extract-palette", action="store_true",
                      help="Extract image colors as a PNG preview and JSON palette.")
    mode.add_argument("--scrape-palettes", action="store_true",
                      help="Download Lospec palettes of exactly -p colors and extract PNG/JSON outputs.")
    parser.add_argument("--limit", type=positive_int,
                        help="Maximum Lospec results to process, including existing files (default: all).")

    parser.add_argument(
        "--mode",
        choices=("complementary", "analogous"),
        default="analogous",
        help=(
            "Palette generation strategy (default: analogous). Complementary samples a random "
            "a/b line at the seed lightness and ignores -L, -a, and -b."
        ),
    )
    mode.add_argument(
        "--palette_augmentation",
        "--palette-augmentation",
        action="store_true",
        help="Augment every color in a palette with a small analogous sub-palette.",
    )
    parser.add_argument(
        "-c",
        "--colors",
        "--color",
        dest="color",
        default=None,
        help="Seed color encoded as hexadecimal #RRGGBB. If omitted during palette generation, a random seed is used.",
    )
    parser.add_argument(
        "-L",
        "--lightness-step",
        type=float,
        default=0.0,
        action=StepArgumentAction,
        help="OKlab L step between neighboring colors.",
    )
    parser.add_argument(
        "-a",
        "--green-red-step",
        type=float,
        default=0.0,
        action=StepArgumentAction,
        help="OKlab a step between neighboring colors. May be negative.",
    )
    parser.add_argument(
        "-b",
        "--blue-yellow-step",
        type=float,
        default=0.0,
        action=StepArgumentAction,
        help="OKlab b step between neighboring colors. May be negative.",
    )
    parser.add_argument(
        "-f",
        "--augmentation-factor",
        "--factor",
        type=positive_int,
        default=None,
        help="Number of nearby colors generated for each source color with --palette_augmentation.",
    )
    parser.add_argument(
        "-p",
        "--palette-size",
        type=positive_int,
        default=None,
        help="Number of colors to generate (default: 5), or required exact size for --scrape-palettes.",
    )
    parser.add_argument(
        "--input-image",
        type=Path,
        default=None,
        help="Image path relative to inputs/images/ for --map or inputs/palettes/ for --extract-palette; absolute paths also work.",
    )
    parser.add_argument(
        "--palette",
        type=Path,
        default=None,
        help="Palette JSON path used with --map.",
    )
    parser.add_argument(
        "--image-mapping",
        choices=image_mapping_names(),
        default=DEFAULT_IMAGE_MAPPING_NAME,
        help=(
            "Image mapper used with --map. "
            f"Defaults to {DEFAULT_IMAGE_MAPPING_NAME}."
        ),
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help=(
            "Output path. Defaults to palettes/palette.png for --generate-palette and "
            "outputs/{input_image}--{palette}--{image_mapping}.png for --map. "
            "For --scrape-palettes, an output directory (default: palettes/)."
        ),
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print generation or mapping details.",
    )
    return parser


def generate_palette_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    palette_size = args.palette_size or 5
    output_path = args.output or Path("palettes/palette.png")

    try:
        seed_color = normalize_hex_color(args.color) if args.color else generate_random_hex_color()
        palette = generate_palette(
            seed_color=seed_color,
            lightness_step=args.lightness_step,
            green_red_step=args.green_red_step,
            blue_yellow_step=args.blue_yellow_step,
            palette_size=palette_size,
            mode=args.mode,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))

    if args.verbose:
        print(
            f"{args.mode.capitalize()} color palette from seed "
            f"{seed_color}, OKlab L step {args.lightness_step}, a step {args.green_red_step}, "
            f"b step {args.blue_yellow_step}, and size {palette_size}"
        )

    image_path, json_path = save_palette_outputs(
        palette=palette,
        seed_color=seed_color,
        palette_size=palette_size,
        output_path=output_path,
        lightness_step=args.lightness_step,
        green_red_step=args.green_red_step,
        blue_yellow_step=args.blue_yellow_step,
    )

    if args.verbose:
        print(f"Color palette generated = {palette}. Saved to {image_path} and {json_path}")


def augment_palette_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    if args.palette is None:
        parser.error("--palette_augmentation requires --palette")
    if args.augmentation_factor is None:
        parser.error("--palette_augmentation requires --augmentation-factor")
    if not args.palette.is_file():
        parser.error(f"palette missing: {args.palette}")

    try:
        source = load_palette_json(args.palette)
        provided_steps = getattr(args, "_provided_steps", set())
        augmented, steps = augment_palette(
            source.colors,
            args.augmentation_factor,
            lightness_step=args.lightness_step if "lightness_step" in provided_steps else None,
            green_red_step=args.green_red_step if "green_red_step" in provided_steps else None,
            blue_yellow_step=args.blue_yellow_step if "blue_yellow_step" in provided_steps else None,
        )
        output_path = args.output or Path("palettes") / f"{args.palette.stem}--augmented-{args.augmentation_factor}.png"
        image_path, json_path = save_palette_outputs(
            palette=augmented,
            seed_color=source.colors[0],
            palette_size=len(augmented),
            output_path=output_path,
            lightness_step=steps[0],
            green_red_step=steps[1],
            blue_yellow_step=steps[2],
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))

    if args.verbose:
        print(
            f"Augmented {args.palette} by factor {args.augmentation_factor}; "
            f"steps L={steps[0]}, a={steps[1]}, b={steps[2]}. "
            f"Saved to {image_path} and {json_path}"
        )


def default_mapped_output_path(input_image: Path, palette: Path, image_mapping: str) -> Path:
    return Path("outputs") / f"{input_image.stem}--{palette.stem}--{image_mapping}.png"


def map_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    if args.input_image is None:
        parser.error("--map requires --input-image")
    args.input_image = Path("inputs/images") / args.input_image
    if not args.input_image.is_file():
        parser.error(f"input image missing: {args.input_image}")
    if args.palette is None:
        parser.error("--map requires --palette")
    if not args.palette.is_file():
        parser.error(f"palette missing: {args.palette}")
    try:
        palette_data = load_palette_json(args.palette)
        palette_size = palette_data.palette_size

        output_path = args.output or default_mapped_output_path(args.input_image, args.palette, args.image_mapping)
        mapped_path = map_image_with_palette(
            input_image=args.input_image,
            palette=palette_data,
            output_path=output_path,
            image_mapping=create_image_mapping(args.image_mapping),
            palette_json_path=args.palette,
        )
    except ValueError as error:
        parser.error(str(error))

    if args.verbose:
        print(
            f"Mapped {args.input_image} with palette {args.palette}, "
            f"palette size {palette_size}, image mapping {args.image_mapping}. Saved to {mapped_path}"
        )


def extract_palette_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    if args.input_image is None:
        parser.error("--extract-palette requires --input-image")
    source = Path("inputs/palettes") / args.input_image
    output = args.output or Path("palettes") / f"{source.stem}.png"
    try:
        palette = extract_palette(source)
        png, metadata = save_palette_outputs(palette, palette[0], len(palette), output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Extracted {len(palette)} colors. Saved to {png} and {metadata}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.scrape_palettes:
        if args.palette_size is None:
            parser.error("--scrape-palettes requires --palette-size")
        try:
            stats = scrape_palettes(args.palette_size, limit=args.limit,
                                    output_dir=args.output or Path("palettes"))
        except (OSError, ValueError) as error:
            parser.error(str(error))
        print("Lospec: " + ", ".join(f"{key}={value}" for key, value in stats.items()))
    elif args.generate_palette:
        generate_palette_command(args, parser)
    elif args.palette_augmentation:
        augment_palette_command(args, parser)
    elif args.extract_palette:
        extract_palette_command(args, parser)
    elif args.map:
        map_command(args, parser)


if __name__ == "__main__":
    main()
