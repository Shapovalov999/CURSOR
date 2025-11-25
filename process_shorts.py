from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def build_ffmpeg_command(
    input_path: Path,
    output_path: Path,
    upscale_4k: bool,
    overwrite: bool,
) -> list[str]:
    """Construct the ffmpeg command for a single video."""
    video_filters = [
        "scale=iw*1.1:ih*1.1",
        "crop=iw/1.1:ih/1.1:(iw-iw/1.1)/2:(ih-ih/1.1)/2",
    ]
    if upscale_4k:
        video_filters.append("scale=3840:2160")
    video_filters.extend(
        [
            "eq=contrast=1.15:saturation=1.10",
            "noise=alls=5:allf=t",
        ]
    )
    video_filter_str = ",".join(video_filters)

    audio_filter = (
        "[0:a:0]"
        "bass=g=6,"
        "asetrate=44100*0.8909,"
        "atempo=1.1225,"
        "aresample=44100"
        "[a_proc];"
        "anoisesrc=color=white:amplitude=0.001:d=0:sample_rate=44100"
        "[a_noise];"
        "[a_proc][a_noise]amix=inputs=2:weights=1 0.1:normalize=1[aout]"
    )

    cmd: list[str] = ["ffmpeg"]
    if overwrite:
        cmd.append("-y")
    cmd.extend(
        [
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(input_path),
            "-vf",
            video_filter_str,
            "-filter_complex",
            audio_filter,
            "-map",
            "0:v:0",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-map_metadata",
            "-1",
            str(output_path),
        ]
    )
    return cmd


def process_video(
    input_path: Path,
    output_dir: Path,
    upscale_4k: bool,
    overwrite: bool,
) -> None:
    """Run ffmpeg for one file and report progress."""
    output_path = output_dir / input_path.name

    if output_path.exists() and not overwrite:
        print(
            f"Skipping {input_path.name}: "
            "output already exists (use --overwrite to replace)."
        )
        return

    print(f"Processing {input_path.name} -> {output_path}")
    cmd = build_ffmpeg_command(input_path, output_path, upscale_4k, overwrite)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        print("FFmpeg not found. Please install it via Homebrew: brew install ffmpeg")
        sys.exit(1)

    if result.returncode != 0:
        stderr = result.stderr.strip() or "Unknown ffmpeg error."
        print(f"Error processing {input_path.name}: {stderr}")
    else:
        print(f"Finished {input_path.name}")


def parse_extensions(raw: str) -> set[str]:
    extensions: set[str] = set()
    for chunk in raw.split(","):
        cleaned = chunk.strip().lower()
        if not cleaned:
            continue
        if not cleaned.startswith("."):
            cleaned = f".{cleaned}"
        extensions.add(cleaned)
    if not extensions:
        raise argparse.ArgumentTypeError("No valid extensions were provided.")
    return extensions


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Batch process YouTube Shorts-style videos with FFmpeg."
    )
    parser.add_argument(
        "-i",
        "--input-dir",
        required=True,
        type=Path,
        help="Directory containing the source videos.",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        required=True,
        type=Path,
        help="Directory to store processed videos.",
    )
    parser.add_argument(
        "--upscale-4k",
        action="store_true",
        help="Apply a final upscale to 3840x2160 after the static zoom.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite processed files if they already exist.",
    )
    parser.add_argument(
        "--ext",
        default=".mp4,.mov,.mkv",
        help="Comma-separated list of file extensions to process (default: .mp4,.mov,.mkv).",
    )

    args = parser.parse_args()

    input_dir: Path = args.input_dir
    output_dir: Path = args.output_dir
    extensions = parse_extensions(args.ext)

    if not input_dir.is_dir():
        print(f"Input directory does not exist or is not a directory: {input_dir}")
        sys.exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)

    files = sorted(
        path
        for path in input_dir.iterdir()
        if path.is_file() and path.suffix.lower() in extensions
    )

    if not files:
        print("No matching video files found; nothing to do.")
        return

    for file_path in files:
        process_video(file_path, output_dir, args.upscale_4k, args.overwrite)


if __name__ == "__main__":
    main()
