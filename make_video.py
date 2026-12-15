import argparse
import asyncio
import subprocess
import tempfile
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

from make_audio import VOICE, RATE, clean


def output_path(src: Path, name: str | None) -> Path:
    if not name:
        return src.with_suffix(".mp4")
    if not name.lower().endswith(".mp4"):
        name += ".mp4"
    out = Path(name)
    if out.parent == Path("."):
        out = src.parent / out.name
    return out


def parse_resolution(value: str) -> tuple[int, int]:
    try:
        width_text, height_text = value.lower().split("x", 1)
        width, height = int(width_text), int(height_text)
    except (ValueError, AttributeError):
        raise argparse.ArgumentTypeError("resolution must use WIDTHxHEIGHT, for example 1920x1080")
    if width < 320 or height < 240 or width % 2 or height % 2:
        raise argparse.ArgumentTypeError("resolution must be at least 320x240 with even dimensions")
    return width, height


def font(size: int) -> ImageFont.ImageFont:
    candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    )
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default(size=size)


def wrap_text(text: str, draw: ImageDraw.ImageDraw, typeface: ImageFont.ImageFont,
              max_width: int) -> list[str]:
    words = " ".join(text.split()).split()
    lines: list[str] = []
    line = ""
    for word in words:
        candidate = word if not line else f"{line} {word}"
        if draw.textbbox((0, 0), candidate, font=typeface)[2] <= max_width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def render_frame(script: str, title: str, width: int, height: int,
                 background: Path | None) -> Image.Image:
    if background:
        frame = Image.open(background).convert("RGB")
        frame.thumbnail((width, height), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (width, height), "#111827")
        left = (width - frame.width) // 2
        top = (height - frame.height) // 2
        canvas.paste(frame, (left, top))
    else:
        canvas = Image.new("RGB", (width, height), "#111827")

    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle(
        (width * 0.08, height * 0.12, width * 0.92, height * 0.88),
        radius=28,
        fill=(17, 24, 39, 220),
    )
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")

    draw = ImageDraw.Draw(canvas)
    title_font = font(max(40, width // 28))
    body_font = font(max(28, width // 46))

    title_lines = wrap_text(title, draw, title_font, int(width * 0.76))
    y = int(height * 0.19)
    for line in title_lines[:2]:
        box = draw.textbbox((0, 0), line, font=title_font)
        x = (width - (box[2] - box[0])) // 2
        draw.text((x, y), line, font=title_font, fill="#FFFFFF")
        y += title_font.size + 14

    preview = " ".join(script.split())
    preview = preview.replace("...", " ")
    preview_lines = wrap_text(preview[:900], draw, body_font, int(width * 0.72))
    y = max(y + 20, int(height * 0.38))
    for line in preview_lines[:8]:
        draw.text((int(width * 0.14), y), line, font=body_font, fill="#D1D5DB")
        y += body_font.size + 12
        if y > height * 0.79:
            break
    return canvas


async def generate_audio(script_path: Path, audio_path: Path, voice: str, rate: str) -> None:
    text = clean(script_path.read_text(encoding="utf-8"))
    await edge_tts.Communicate(text, voice, rate=rate).save(str(audio_path))


def make_video(source: str, output: str | None, audio: str | None,
               background: str | None, title: str | None, voice: str,
               rate: str, resolution: str) -> Path:
    src = Path(source)
    if not src.is_file():
        raise FileNotFoundError(f"Source text file not found: {src}")

    out = output_path(src, output)
    out.parent.mkdir(parents=True, exist_ok=True)
    width, height = parse_resolution(resolution)

    script = src.read_text(encoding="utf-8")
    bg = Path(background) if background else None
    if bg and not bg.is_file():
        raise FileNotFoundError(f"Background image not found: {bg}")

    if audio:
        audio_path = Path(audio)
        if not audio_path.is_file():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        temporary = None
    else:
        temporary = tempfile.TemporaryDirectory(prefix="protostudio-video-")
        audio_path = Path(temporary.name) / f"{src.stem}.mp3"
        asyncio.run(generate_audio(src, audio_path, voice, rate))

    try:
        frame = render_frame(clean(script), title or src.stem, width, height, bg)
        with tempfile.TemporaryDirectory(prefix="protostudio-frame-") as frame_dir:
            frame_path = Path(frame_dir) / "frame.png"
            frame.save(frame_path)

            command = [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-y",
                "-loop", "1",
                "-framerate", "30",
                "-i", str(frame_path),
                "-i", str(audio_path),
                "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:({width}-iw)/2:({height}-ih)/2",
                "-c:v", "libx264",
                "-tune", "stillimage",
                "-c:a", "aac",
                "-b:a", "192k",
                "-pix_fmt", "yuv420p",
                "-shortest",
                "-movflags", "+faststart",
                str(out),
            ]
            result = subprocess.run(command, capture_output=True, text=True)
            if result.returncode != 0:
                raise RuntimeError(result.stderr.strip()[-4000:] or "FFmpeg failed")
    finally:
        if temporary is not None:
            temporary.cleanup()

    print(f"Saved: {out}")
    return out


def cli() -> None:
    parser = argparse.ArgumentParser(description="Create an MP4 from text, narration, and an optional image.")
    parser.add_argument("source", help="text file, e.g. audiobooks/episodeStory.txt")
    parser.add_argument("output", nargs="?", help="MP4 name (optional)")
    parser.add_argument("--audio", help="use an existing MP3 instead of generating narration")
    parser.add_argument("--background", help="PNG or JPG background image")
    parser.add_argument("--title", help="title displayed on the video")
    parser.add_argument("--voice", default=VOICE, help=f"Edge TTS voice (default: {VOICE})")
    parser.add_argument("--rate", default=RATE, help=f"narration rate (default: {RATE.replace('%', '%%')})")
    parser.add_argument("--resolution", default="1920x1080", help="WIDTHxHEIGHT (default: 1920x1080)")
    args = parser.parse_args()
    make_video(
        args.source,
        args.output,
        args.audio,
        args.background,
        args.title,
        args.voice,
        args.rate,
        args.resolution,
    )


if __name__ == "__main__":
    cli()
